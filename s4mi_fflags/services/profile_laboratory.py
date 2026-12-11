"""Compare real imported game telemetry for two profile sessions.

This module never applies profiles or treats synthetic system benchmarks as game FPS.
"""
from __future__ import annotations

from typing import Any

REQUIRED_CONTEXT = ("game", "scene", "resolution", "display_hz")
METRICS = (
    ("average_fps", "FPS promedio", "higher"),
    ("one_percent_low_fps", "1% low", "higher"),
    ("average_frametime_ms", "Frametime promedio", "lower"),
    ("p95_frametime_ms", "Frametime P95", "lower"),
    ("p99_frametime_ms", "Frametime P99", "lower"),
)


def _valid_context_text(key: str, value: Any) -> str:
    if isinstance(value, str):
        return " ".join(value.split())
    if key == "display_hz" and not isinstance(value, bool) and isinstance(value, (int, float)):
        number = float(value)
        if number == number and abs(number) != float("inf") and number > 0:
            return str(int(number)) if number.is_integer() else str(number)
    return ""
def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if value == value and abs(value) != float("inf") else None


def compare_profile_sessions(before: dict, after: dict, *,
                              before_profile: str = "Perfil A",
                              after_profile: str = "Perfil B",
                              context: dict | None = None) -> dict:
    """Compare two imported MangoHud reports and disclose comparability limits."""
    for label, report in (("A", before), ("B", after)):
        if not isinstance(report, dict) or report.get("method") != "imported-csv-samples-v1":
            raise ValueError(f"La sesión {label} debe provenir de un CSV importado real.")
        avg_fps = _number(report.get("average_fps"))
        if avg_fps is None or avg_fps <= 0:
            raise ValueError(f"La sesión {label} no contiene FPS promedio válidos.")

    context = context if isinstance(context, dict) else {}
    cleaned_context = {key: _valid_context_text(key, context.get(key))[:120] for key in REQUIRED_CONTEXT}
    missing = [key for key in REQUIRED_CONTEXT if not cleaned_context[key]]
    comparable = not missing and context.get("conditions_confirmed") is True

    # A tiny capture can produce misleading averages. Keep the raw metrics visible,
    # but do not let a short or duplicated capture produce a positive verdict.
    minimum_samples = 60
    sample_counts = []
    for report in (before, after):
        count = report.get("sample_count", 0)
        sample_counts.append(count if type(count) is int and count >= 0 else 0)
    quality_reasons = []
    if any(count < minimum_samples for count in sample_counts):
        comparable = False
        quality_reasons.append(f"Cada captura necesita al menos {minimum_samples} muestras FPS válidas.")
    before_hash, after_hash = before.get("source_sha256"), after.get("source_sha256")
    if (isinstance(before_hash, str) and len(before_hash) == 64
            and isinstance(after_hash, str) and len(after_hash) == 64
            and before_hash.lower() == after_hash.lower()):
        comparable = False
        quality_reasons.append("Los dos CSV tienen el mismo SHA-256; no son dos capturas independientes.")
    if sample_counts[0] and sample_counts[1]:
        imbalance = abs(sample_counts[0] - sample_counts[1]) / max(sample_counts)
        if imbalance > 0.50:
            quality_reasons.append("La cantidad de muestras difiere más del 50%; interpretá la comparación con cautela.")
    comparisons = []
    for key, label, direction in METRICS:
        a, b = _number(before.get(key)), _number(after.get(key))
        if a is None or b is None:
            comparisons.append({"metric": key, "label": label, "before": a, "after": b,
                                "delta": None, "change_percent": None, "interpretation": "unavailable"})
            continue
        delta = b - a
        change = (delta / abs(a) * 100.0) if a != 0 else None
        if abs(delta) < 1e-9:
            interpretation = "unchanged"
        else:
            improved = delta > 0 if direction == "higher" else delta < 0
            interpretation = "improved" if improved else "regressed"
        comparisons.append({"metric": key, "label": label, "before": a, "after": b,
                            "delta": round(delta, 3),
                            "change_percent": round(change, 2) if change is not None else None,
                            "interpretation": interpretation})

    evidence = [item for item in comparisons if item["interpretation"] in {"improved", "regressed"}]
    improved = sum(item["interpretation"] == "improved" for item in evidence)
    regressed = sum(item["interpretation"] == "regressed" for item in evidence)
    verdict = "inconclusive"
    if comparable and evidence:
        if improved > regressed:
            verdict = "better_in_measured_metrics"
        elif regressed > improved:
            verdict = "worse_in_measured_metrics"
        else:
            verdict = "mixed_results"

    return {
        "schema": 1,
        "method": "two-imported-csv-sessions-v1",
        "before_profile": str(before_profile)[:80],
        "after_profile": str(after_profile)[:80],
        "before_source": str(before.get("source_file") or "CSV A")[:180],
        "after_source": str(after.get("source_file") or "CSV B")[:180],
        "before_samples": sample_counts[0],
        "after_samples": sample_counts[1],
        "before_source_sha256": before.get("source_sha256"),
        "after_source_sha256": after.get("source_sha256"),
        "context": cleaned_context,
        "conditions_confirmed": comparable,
        "minimum_samples_per_capture": minimum_samples,
        "sample_quality": "insufficient" if any(count < minimum_samples for count in sample_counts) else ("caution" if quality_reasons else "acceptable"),
        "quality_reasons": quality_reasons,
        "missing_context": missing,
        "comparisons": comparisons,
        "verdict": verdict,
        "limitations": [
            "La comparación solo representa las muestras de los dos CSV importados.",
            "La equivalencia de escena y condiciones fue declarada por el usuario, no verificada automáticamente.",
            "No demuestra causalidad ni garantiza que el perfil produzca el mismo resultado en otras sesiones o equipos.",
            "Los valores ausentes se conservan como no disponibles; no se estiman.",
            "Una comparación con menos de 60 muestras FPS válidas por captura no puede producir un veredicto positivo.",
            "Si ambos hashes están disponibles y son idénticos, las capturas se consideran duplicadas.",
        ],
    }
