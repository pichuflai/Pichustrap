"""Evidence-based interpretation of imported in-game telemetry.

The coach is deliberately advisory: it never applies profiles, edits FFlags,
changes display synchronization, or claims synthetic benchmarks are game FPS.
"""
from __future__ import annotations

from typing import Any


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if number == number and abs(number) != float("inf") else None


def build_performance_coach(fps_report: dict, hardware: dict | None = None) -> dict:
    """Create conservative findings from one imported FPS/frametime report."""
    if not isinstance(fps_report, dict) or fps_report.get("method") != "imported-csv-samples-v1":
        raise ValueError("Se requiere un informe FPS generado desde un CSV importado.")

    average = _finite_number(fps_report.get("average_fps"))
    p95 = _finite_number(fps_report.get("p95_frametime_ms"))
    p99 = _finite_number(fps_report.get("p99_frametime_ms"))
    low = _finite_number(fps_report.get("one_percent_low_fps"))
    samples = fps_report.get("sample_count")
    if average is None or average <= 0 or type(samples) is not int or samples < 1:
        raise ValueError("El informe no contiene métricas FPS válidas.")

    findings: list[dict[str, str]] = []
    if low is not None:
        ratio = low / average
        if ratio < 0.50:
            findings.append({
                "severity": "high", "area": "Consistencia de FPS",
                "evidence": f"1% low {low:.1f} FPS frente a {average:.1f} FPS promedio ({ratio:.0%}).",
                "recommendation": "Repetí la captura en la misma escena y revisá frametimes, presión de RAM y procesos competidores antes de cambiar el perfil.",
            })
        elif ratio < 0.75:
            findings.append({
                "severity": "medium", "area": "Consistencia de FPS",
                "evidence": f"1% low {low:.1f} FPS frente a {average:.1f} FPS promedio ({ratio:.0%}).",
                "recommendation": "Hay una diferencia apreciable entre promedio y mínimos; compará una segunda sesión con las mismas condiciones.",
            })
        else:
            findings.append({
                "severity": "info", "area": "Consistencia de FPS",
                "evidence": f"1% low {low:.1f} FPS frente a {average:.1f} FPS promedio ({ratio:.0%}).",
                "recommendation": "La relación promedio/1% low no muestra una caída extrema en esta muestra.",
            })
    else:
        findings.append({
            "severity": "unknown", "area": "Consistencia de FPS",
            "evidence": str(fps_report.get("one_percent_low_method") or "No hay suficientes muestras."),
            "recommendation": "Capturá al menos 1.000 muestras válidas para calcular 1% low; no se estima con muestras insuficientes.",
        })

    if p95 is not None and p99 is not None and p95 > 0:
        tail_ratio = p99 / p95
        if tail_ratio >= 2.0:
            findings.append({
                "severity": "high", "area": "Picos de frametime",
                "evidence": f"P99 {p99:.2f} ms; P95 {p95:.2f} ms (relación {tail_ratio:.2f}×).",
                "recommendation": "Investigá pausas puntuales, carga en segundo plano y actividad de almacenamiento; no atribuyas el pico a la GPU sin telemetría adicional.",
            })
        elif tail_ratio >= 1.35:
            findings.append({
                "severity": "medium", "area": "Picos de frametime",
                "evidence": f"P99 {p99:.2f} ms; P95 {p95:.2f} ms (relación {tail_ratio:.2f}×).",
                "recommendation": "Compará P95/P99 entre sesiones equivalentes para identificar si los picos son reproducibles.",
            })
        else:
            findings.append({
                "severity": "info", "area": "Picos de frametime",
                "evidence": f"P99 {p99:.2f} ms; P95 {p95:.2f} ms (relación {tail_ratio:.2f}×).",
                "recommendation": "La cola de frametime no se separa mucho del P95 en esta muestra.",
            })

    hardware = hardware if isinstance(hardware, dict) else {}
    ram = _finite_number(hardware.get("ram_available_mb"))
    total = _finite_number(hardware.get("ram_total_mb"))
    if ram is not None and total is not None and total > 0 and ram / total < 0.12:
        findings.append({
            "severity": "medium", "area": "Presión de memoria del sistema",
            "evidence": f"RAM disponible al momento del análisis: {ram:.0f}/{total:.0f} MB ({ram/total:.0%}).",
            "recommendation": "Repetí la lectura mientras Roblox está abierto y revisá aplicaciones que puedas cerrar voluntariamente; esta muestra no prueba que la RAM causó los tirones.",
        })

    return {
        "schema": 1,
        "source_file": str(fps_report.get("source_file") or "CSV importado"),
        "sample_count": samples,
        "average_fps": average,
        "one_percent_low_fps": low,
        "p95_frametime_ms": p95,
        "p99_frametime_ms": p99,
        "findings": findings,
        "policy": "Solo recomendaciones. No aplica perfiles, no modifica FFlags/VSync/backend y no promete aumentos de FPS.",
        "limitations": [
            "El análisis describe únicamente las muestras del CSV importado.",
            "No identifica por sí solo si el límite es CPU, GPU, red, temperatura o servidor.",
            "Compará sesiones con el mismo juego, escena, resolución y condiciones.",
            "La telemetría de hardware es una instantánea local, no necesariamente simultánea a toda la captura.",
        ],
    }
