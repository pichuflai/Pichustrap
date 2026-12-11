"""Short, read-only Linux telemetry snapshots for cautious performance diagnosis.

This is system-wide telemetry, not per-game attribution and not an FPS capture.
Only aggregate values are returned; process command lines and user data are never read.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any

_CPU_RE = re.compile(r"^cpu\s+(.+)$")


def _read_cpu_counters(proc_root: Path) -> tuple[int, int] | None:
    try:
        for line in (proc_root / "stat").read_text(encoding="ascii").splitlines():
            match = _CPU_RE.match(line)
            if not match:
                continue
            values = [int(value) for value in match.group(1).split()]
            if len(values) < 4:
                return None
            idle = values[3] + (values[4] if len(values) > 4 else 0)
            return sum(values), idle
    except (OSError, ValueError):
        return None
    return None


def _cpu_percent(first: tuple[int, int] | None, second: tuple[int, int] | None) -> float | None:
    if first is None or second is None:
        return None
    total_delta = second[0] - first[0]
    idle_delta = second[1] - first[1]
    if total_delta <= 0 or idle_delta < 0:
        return None
    return round(max(0.0, min(100.0, (total_delta - idle_delta) * 100.0 / total_delta)), 1)


def _read_memory(proc_root: Path) -> dict[str, int] | None:
    try:
        values = {}
        for line in (proc_root / "meminfo").read_text(encoding="ascii").splitlines():
            key, _, rest = line.partition(":")
            if key in {"MemTotal", "MemAvailable"}:
                token = rest.strip().split()[0]
                values[key] = int(token)
        if "MemTotal" not in values or values["MemTotal"] <= 0:
            return None
        available = values.get("MemAvailable")
        if available is None:
            return None
        return {"total_mb": round(values["MemTotal"] / 1024),
                "available_mb": round(available / 1024),
                "available_percent": round(available * 100.0 / values["MemTotal"], 1)}
    except (OSError, ValueError, IndexError):
        return None


def _read_load(proc_root: Path) -> tuple[float, float, float] | None:
    try:
        parts = (proc_root / "loadavg").read_text(encoding="ascii").split()
        return tuple(float(value) for value in parts[:3])  # type: ignore[return-value]
    except (OSError, ValueError):
        return None


def _read_gpu_busy(sys_root: Path) -> list[float]:
    readings: list[float] = []
    drm = sys_root / "class" / "drm"
    try:
        cards = list(drm.glob("card[0-9]*"))
    except OSError:
        return readings
    for card in cards[:16]:
        path = card / "device" / "gpu_busy_percent"
        try:
            value = float(path.read_text(encoding="ascii").strip())
            if 0 <= value <= 100:
                readings.append(value)
        except (OSError, ValueError):
            continue
    return readings


def _read_thermal_celsius(sys_root: Path) -> list[float]:
    readings: list[float] = []
    zones = sys_root / "class" / "thermal"
    try:
        paths = list(zones.glob("thermal_zone*/temp"))
    except OSError:
        return readings
    for path in paths[:32]:
        try:
            raw = int(path.read_text(encoding="ascii").strip())
            # Linux thermal sysfs convention is millidegrees Celsius.
            value = raw / 1000.0
            if -20 <= value <= 150:
                readings.append(value)
        except (OSError, ValueError):
            continue
    return readings


def collect_runtime_telemetry(*, duration_seconds: float = 5.0,
                              sample_interval: float = 1.0,
                              proc_root: str | Path = "/proc",
                              sys_root: str | Path = "/sys",
                              include_optional_sensors: bool = True) -> dict[str, Any]:
    """Collect a bounded system-wide sample; does not identify the cause of lag.

    Optional GPU and thermal sysfs polling can be disabled for a lower-overhead
    diagnostic snapshot. This function never runs periodically by itself.
    """
    if not isinstance(include_optional_sensors, bool):
        raise ValueError("include_optional_sensors debe ser booleano.")
    if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (int, float)) or not 2 <= duration_seconds <= 15:
        raise ValueError("La duración debe estar entre 2 y 15 segundos.")
    if isinstance(sample_interval, bool) or not isinstance(sample_interval, (int, float)) or not 0.2 <= sample_interval <= 2:
        raise ValueError("El intervalo debe estar entre 0,2 y 2 segundos.")
    proc = Path(proc_root)
    sysfs = Path(sys_root)
    cpu_values: list[float] = []
    gpu_values: list[float] = []
    thermal_values: list[float] = []
    load_values: list[float] = []
    memory = _read_memory(proc)
    start = time.monotonic()
    previous = _read_cpu_counters(proc)
    deadline = start + float(duration_seconds)
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(float(sample_interval), remaining))
        current = _read_cpu_counters(proc)
        usage = _cpu_percent(previous, current)
        if usage is not None:
            cpu_values.append(usage)
        previous = current
        loads = _read_load(proc)
        if loads is not None:
            load_values.append(loads[0])
        if include_optional_sensors:
            gpu_values.extend(_read_gpu_busy(sysfs))
            thermal_values.extend(_read_thermal_celsius(sysfs))

    logical_cpus = os.cpu_count() or None
    load_per_cpu = (load_values[-1] / logical_cpus) if load_values and logical_cpus else None
    cpu_avg = round(sum(cpu_values) / len(cpu_values), 1) if cpu_values else None
    gpu_avg = round(sum(gpu_values) / len(gpu_values), 1) if gpu_values else None
    max_temp = round(max(thermal_values), 1) if thermal_values else None
    findings: list[dict[str, str]] = []
    pressure_areas = []
    if cpu_avg is not None and cpu_avg >= 85:
        pressure_areas.append("CPU")
        findings.append({"area": "CPU", "level": "high", "evidence": f"Uso agregado promedio {cpu_avg:.1f}%.",
                         "meaning": "Hubo alta actividad de CPU durante esta muestra; no identifica qué proceso ni demuestra que Roblox esté limitado por CPU."})
    if memory and memory["available_percent"] <= 10:
        pressure_areas.append("RAM")
        findings.append({"area": "RAM", "level": "high", "evidence": f"Memoria disponible {memory['available_percent']:.1f}% ({memory['available_mb']} MB).",
                         "meaning": "La memoria disponible fue baja; esto no prueba por sí solo que haya causado tirones."})
    if gpu_avg is not None and gpu_avg >= 90:
        pressure_areas.append("GPU")
        findings.append({"area": "GPU", "level": "high", "evidence": f"Uso GPU expuesto por sysfs promedio {gpu_avg:.1f}%.",
                         "meaning": "La GPU reportó actividad alta; la métrica solo está disponible en algunos controladores."})
    if max_temp is not None and max_temp >= 85:
        findings.append({"area": "Temperatura", "level": "warning", "evidence": f"Máxima zona térmica expuesta {max_temp:.1f} °C.",
                         "meaning": "Es una lectura genérica del sistema; no identifica el componente ni confirma thermal throttling."})
    if load_per_cpu is not None and load_per_cpu >= 1.5:
        if "CPU" not in pressure_areas:
            pressure_areas.append("CPU/carga")
        findings.append({"area": "Carga del sistema", "level": "warning", "evidence": f"Load average 1m por CPU lógica: {load_per_cpu:.2f}.",
                         "meaning": "La cola de tareas fue elevada respecto de las CPU lógicas; no equivale directamente a uso de CPU."})
    if not findings:
        findings.append({"area": "General", "level": "info", "evidence": "No se observó presión clara en las métricas disponibles.",
                         "meaning": "Una muestra corta sin alertas no descarta límites de CPU, GPU, red, servidor o temperatura."})
    if not cpu_values and not memory and gpu_avg is None and max_temp is None:
        status = "insufficient_telemetry"
    elif pressure_areas:
        status = "possible_pressure"
    else:
        status = "no_clear_pressure"
    return {
        "schema": 1,
        "method": "linux-proc-sysfs-short-sample-v1",
        "duration_seconds": round(time.monotonic() - start, 2),
        "cpu": {"average_percent": cpu_avg, "samples": len(cpu_values), "logical_cpus": logical_cpus},
        "memory": memory,
        "load": {"average_1m": round(load_values[-1], 2) if load_values else None,
                 "per_logical_cpu": round(load_per_cpu, 2) if load_per_cpu is not None else None},
        "gpu": {"average_busy_percent": gpu_avg, "samples": len(gpu_values), "available": bool(gpu_values)},
        "thermal": {"maximum_exposed_celsius": max_temp, "samples": len(thermal_values)},
        "status": status,
        "findings": findings,
        "sampling": {"duration_seconds": round(float(duration_seconds), 2),
                     "interval_seconds": round(float(sample_interval), 2),
                     "optional_sensors_enabled": include_optional_sensors,
                     "continuous": False},
        "policy": "Telemetría agregada y de solo lectura. No captura FPS, no atribuye carga a un juego/proceso y no aplica cambios. No se ejecuta periódicamente.",
        "limitations": [
            "La muestra es del sistema completo, no exclusiva de Roblox/Sober.",
            "La utilización GPU y temperaturas dependen de lo que exponga el kernel/controlador.",
            "Una muestra de pocos segundos no demuestra causalidad ni descarta problemas intermitentes.",
            "No se leen nombres de procesos, argumentos de comandos ni archivos personales.",
            "La captura es manual y puntual; no existe sondeo continuo ni telemetría durante el juego.",
            "Cuando se desactivan sensores opcionales, GPU y temperatura se omiten deliberadamente.",
        ],
    }
