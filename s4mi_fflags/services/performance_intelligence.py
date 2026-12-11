"""Evidence-based, context-specific summaries of repeated imported game sessions.

No synthetic benchmark is accepted. No profile is ranked as universally best.
"""
from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Any

CONTEXT_KEYS = ("game", "scene", "resolution", "display_hz")
METRICS = (
    ("average_fps", "FPS promedio", "higher"),
    ("one_percent_low_fps", "1% low", "higher"),
    ("average_frametime_ms", "Frametime promedio", "lower"),
    ("p95_frametime_ms", "Frametime P95", "lower"),
    ("p99_frametime_ms", "Frametime P99", "lower"),
)
MIN_REPEATED_SESSIONS = 3


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if number == number and abs(number) != float("inf") and number >= 0 else None


def _context_value(key: str, value: Any) -> str | None:
    if isinstance(value, str):
        cleaned = " ".join(value.split())
        return cleaned if cleaned else None
    if key == "display_hz" and not isinstance(value, bool) and isinstance(value, (int, float)):
        number = float(value)
        if number == number and abs(number) != float("inf") and number > 0:
            return str(int(number)) if number.is_integer() else str(number)
    return None


def _context_key(context: dict) -> tuple[str, ...]:
    return tuple((_context_value(key, context.get(key)) or "").casefold() for key in CONTEXT_KEYS)


def build_performance_intelligence(comparisons: list[dict], *, min_sessions: int = MIN_REPEATED_SESSIONS) -> dict:
    """Aggregate only confirmed, imported-CSV A/B comparisons by exact context.

    A profile gets one observation per comparison. The output reports medians and
    observed spread; it does not infer causality or extrapolate to other hardware.
    """
    if type(min_sessions) is not int or not 2 <= min_sessions <= 20:
        raise ValueError("El mínimo de sesiones debe estar entre 2 y 20.")
    if not isinstance(comparisons, list):
        raise ValueError("La colección de comparaciones debe ser una lista.")

    cohorts: dict[tuple[str, ...], dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    accepted = 0
    rejected = 0
    seen_pairs: set[tuple[str, str]] = set()
    for item in comparisons:
        if not isinstance(item, dict) or item.get("source") != "imported-csv-samples-v1" or item.get("conditions_confirmed") is not True:
            rejected += 1
            continue
        context = item.get("context")
        if not isinstance(context, dict) or any(_context_value(key, context.get(key)) is None for key in CONTEXT_KEYS):
            rejected += 1
            continue
        raw_before = item.get("before_profile")
        raw_after = item.get("after_profile")
        before = raw_before.strip()[:100] if isinstance(raw_before, str) else ""
        after = raw_after.strip()[:100] if isinstance(raw_after, str) else ""
        if not before or not after or before.casefold() == after.casefold():
            rejected += 1
            continue
        metric_rows = item.get("measurements")
        if not isinstance(metric_rows, dict):
            rejected += 1
            continue
        hashes = (item.get("before_csv_sha256"), item.get("after_csv_sha256"))
        if any(not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value.lower()) for value in hashes):
            rejected += 1
            continue
        pair = tuple(sorted(value.lower() for value in hashes))
        if pair[0] == pair[1] or pair in seen_pairs:
            rejected += 1
            continue
        seen_pairs.add(pair)
        key = _context_key(context)
        added = False
        for profile, side in ((before, "before"), (after, "after")):
            observation = {"comparison_id": str(item.get("id", ""))[:40]}
            for metric, _, _direction in METRICS:
                values = metric_rows.get(metric)
                value = _number(values.get(side)) if isinstance(values, dict) else None
                observation[metric] = value
            if any(observation[metric] is not None for metric, _, _ in METRICS):
                cohorts[key][profile].append(observation)
                added = True
        if added:
            accepted += 1
        else:
            rejected += 1

    groups = []
    for key, profiles in sorted(cohorts.items()):
        profile_rows = []
        for profile, observations in sorted(profiles.items(), key=lambda pair: pair[0].casefold()):
            metrics = {}
            for metric, label, direction in METRICS:
                values = [row[metric] for row in observations if row.get(metric) is not None]
                if not values:
                    metrics[metric] = {"label": label, "median": None, "samples": 0, "spread_percent": None, "direction": direction}
                    continue
                center = median(values)
                spread = ((max(values) - min(values)) / abs(center) * 100.0) if center else None
                metrics[metric] = {"label": label, "median": round(center, 3), "samples": len(values),
                                   "spread_percent": round(spread, 2) if spread is not None else None,
                                   "direction": direction}
            session_count = len(observations)
            core = [metrics[key] for key in ("average_fps", "one_percent_low_fps")]
            usable_core = [item for item in core if item["samples"] >= min_sessions]
            if session_count < min_sessions or not usable_core:
                guidance = "insufficient_data"
                guidance_reason = "Se necesitan más comparaciones repetidas con métricas FPS disponibles."
            elif any(item["spread_percent"] is not None and item["spread_percent"] > 25.0 for item in usable_core):
                guidance = "high_variability"
                guidance_reason = "Las métricas FPS varían más del 25%; repetí las pruebas antes de elegir este perfil."
            else:
                guidance = "repeatable_observation"
                guidance_reason = "Hay una observación repetida relativamente consistente; no demuestra superioridad ni causalidad."
            profile_rows.append({"profile": profile, "sessions": session_count,
                                 "confidence": "preliminary_repeated_evidence" if session_count >= min_sessions else "insufficient_evidence",
                                 "guidance": guidance, "guidance_reason": guidance_reason,
                                 "metrics": metrics})
        groups.append({"context": dict(zip(CONTEXT_KEYS, key)), "profiles": profile_rows})

    return {
        "schema": 1,
        "method": "confirmed-imported-csv-median-v1",
        "minimum_sessions": min_sessions,
        "accepted_comparisons": accepted,
        "rejected_comparisons": rejected,
        "groups": groups,
        "policy": "No universal winner, no hardware extrapolation, no causal claim, no automatic profile changes.",
        "guidance_policy": "La guía evalúa cantidad y dispersión de observaciones; no ordena perfiles ni afirma que uno sea más rápido.",
        "limitations": [
            "Solo se incluyen comparaciones A/B de CSV importados con condiciones declaradas equivalentes.",
            "Cada comparación aporta como máximo una observación por perfil; sesiones repetidas no garantizan independencia.",
            "Las medianas y dispersiones describen las muestras disponibles, no predicen FPS futuros.",
            "La agrupación usa juego, escena, resolución y Hz; no representa una cohorte de hardware.",
            "Se descartan pares de CSV idénticos o ya usados para evitar inflar artificialmente la cantidad de sesiones.",
        ],
    }
