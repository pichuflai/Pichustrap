"""Read-only hardware assessment and conservative profile recommendation."""
from __future__ import annotations
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any
from .system_monitor import snapshot
from .hardware_intelligence import assess_capability


def _finite_number(value: Any, *, positive_only: bool = False, allow_negative: bool = False) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    if positive_only and number <= 0:
        return None
    if not allow_negative and number < 0:
        return None
    return number


def cpu_flags() -> set[str]:
    try:
        for line in Path('/proc/cpuinfo').read_text(errors='ignore').splitlines():
            if line.lower().startswith(('flags', 'features')):
                return set(line.split(':', 1)[1].lower().split())
    except OSError:
        pass
    return set()


def gpu_diagnostics() -> dict:
    result = {'detected': [], 'vulkan': 'no comprobado', 'opengl': 'no comprobado', 'notes': []}
    gpu_snapshot = snapshot()
    result['detected'] = gpu_snapshot.get('gpu', [])
    result['details'] = gpu_snapshot.get('gpu_details', [])
    for command, key, args in (
        ('vulkaninfo', 'vulkan', ['--summary']),
        ('glxinfo', 'opengl', ['-B']),
    ):
        exe = shutil.which(command)
        if not exe:
            result[key] = 'herramienta no instalada'
            continue
        try:
            proc = subprocess.run([exe, *args], capture_output=True, text=True, timeout=5, check=False)
            output = (proc.stdout + '\n' + proc.stderr).strip()
            result[key] = ('disponible' if proc.returncode == 0 else 'error al consultar')
            if output:
                result[key + '_summary'] = '\n'.join(output.splitlines()[:12])[:1800]
        except (OSError, subprocess.TimeoutExpired):
            result[key] = 'consulta no disponible'
    if not result['detected']:
        result['notes'].append('No se pudo identificar la GPU por sysfs; esto no significa que no exista.')
    result['notes'].append('La detección no cambia controladores ni fuerza Vulkan/OpenGL.')
    return result


def recommend_profile(info: dict | None = None) -> dict:
    info = snapshot() if info is None else info
    if not isinstance(info, dict):
        raise ValueError("La información de hardware debe ser un objeto.")
    capability = assess_capability(info)
    tier = capability["tier"]
    ram = _finite_number(info.get("ram_total_mb"), positive_only=True)
    raw_cpu_class = info.get("cpu_class")
    cpu_class = raw_cpu_class if isinstance(raw_cpu_class, str) and raw_cpu_class.strip() else "unknown"
    very_low_ram = ram is not None and ram <= 2304
    low_cpu = cpu_class in {"intel_celeron", "low_power"}
    low_end = low_cpu or (ram is not None and ram <= 4096)
    profile = "low" if very_low_ram or low_end or tier == "modest" else ("potato_pc" if tier == "entry" else "balanced")
    mode = "2gb" if very_low_ram else tier
    reasons = []
    if very_low_ram:
        reasons.append("RAM total igual o inferior a 2.25 GiB: se recomienda LOW como punto de partida conservador.")
    elif low_end or tier == "modest":
        reasons.append("Se detectó al menos una limitación de capacidad; se recomienda LOW.")
    elif tier == "entry":
        reasons.append("Se detectaron varias limitaciones de capacidad; se recomienda POTATO PC.")
    elif tier == "capable":
        reasons.append("Los recursos detectados no cruzan los umbrales conservadores de gama baja; se recomienda BALANCED.")
    else:
        reasons.append("Datos insuficientes para clasificar el equipo; BALANCED es una opción inicial conservadora.")
    if capability["constraints"]:
        reasons.extend(capability["constraints"])
    flags = cpu_flags()
    sse42 = 'sse4_2' in flags
    return {
        'mode': mode, 'hardware_tier': tier, 'confidence': capability['confidence'],
        'capability': capability, 'recommended_profile': profile,
        'ram_total_mb': ram, 'cpu_class': cpu_class,
        'cpu_model': info.get('cpu_model') if isinstance(info.get('cpu_model'), str) else None, 'sse4_2_detected': sse42 if flags else None,
        'sober_cpu_compatibility': 'SSE4.2 detectado' if sse42 else ('SSE4.2 no detectado' if flags else 'No se pudo comprobar'),
        'reasons': reasons,
        'caveats': [
            'La clasificación es orientativa y usa RAM, CPU lógicas y presencia de GPU; no mide FPS ni potencia real de GPU.',
            'Intel, AMD y NVIDIA no reciben ajustes distintos por marca: cada fabricante tiene productos integrados y dedicados.',
            'La recomendación no garantiza compatibilidad de Sober ni aumentos de FPS.',
            'No se modifican swap, kernel, servicios, governor, controladores, backend gráfico ni procesos.',
        ],
    }


def hardware_assessment(info: dict | None = None) -> dict:
    """Build an explainable hardware report from available local telemetry."""
    info = snapshot() if info is None else info
    if not isinstance(info, dict):
        raise ValueError("La información de hardware debe ser un objeto.")
    ram_total = _finite_number(info.get('ram_total_mb'), positive_only=True)
    ram_available = _finite_number(info.get('ram_available_mb'))
    raw_temps = info.get('temperatures')
    temperatures = [
        temp for item in (raw_temps if isinstance(raw_temps, (list, tuple)) else [])
        if isinstance(item, dict)
        for temp in (_finite_number(item.get('celsius'), allow_negative=True),)
        if temp is not None
    ]
    findings = []
    if ram_total is not None:
        findings.append({'area': 'RAM', 'status': 'limited' if ram_total <= 4096 else 'ok',
                         'detail': f'{int(ram_total)} MB total; {int(ram_available)} MB available' if ram_available is not None else f'{int(ram_total)} MB total; available amount unavailable'})
    else:
        findings.append({'area': 'RAM', 'status': 'unknown', 'detail': 'No se pudo leer MemTotal.'})
    raw_cpu_count = info.get('cpu_count')
    cpu_count = raw_cpu_count if type(raw_cpu_count) is int and raw_cpu_count > 0 else None
    cpu_model = info.get('cpu_model') if isinstance(info.get('cpu_model'), str) and info.get('cpu_model').strip() else 'Modelo no detectado'
    findings.append({'area': 'CPU', 'status': 'ok' if cpu_count is not None and cpu_count >= 4 else ('limited' if cpu_count is not None else 'unknown'),
                     'detail': f"{cpu_model}; {cpu_count if cpu_count is not None else 'núcleos lógicos desconocidos'} lógicos"})
    raw_gpu = info.get('gpu')
    gpu_names = [item.strip() for item in (raw_gpu if isinstance(raw_gpu, (list, tuple)) else []) if isinstance(item, str) and item.strip()]
    findings.append({'area': 'GPU', 'status': 'ok' if gpu_names else 'unknown',
                     'detail': ', '.join(gpu_names) or 'No identificada por las fuentes disponibles.'})
    if temperatures:
        peak = max(temperatures)
        findings.append({'area': 'Temperatura', 'status': 'warning' if peak >= 85 else 'ok', 'detail': f'Lectura máxima disponible: {peak:.1f} °C'})
    else:
        findings.append({'area': 'Temperatura', 'status': 'unknown', 'detail': 'No hay sensores legibles; no se estima el valor.'})
    free_disk = _finite_number(info.get('disk_free_gb'))
    findings.append({'area': 'Almacenamiento', 'status': 'warning' if free_disk is not None and free_disk < 5 else ('ok' if free_disk is not None else 'unknown'),
                     'detail': f'{free_disk:.2f} GB libres en el filesystem de HOME' if free_disk is not None else 'Espacio libre no disponible.'})
    advice = recommend_profile(info)
    return {'findings': findings, 'recommended_profile': advice['recommended_profile'], 'hardware_tier': advice['hardware_tier'],
            'recommendation_reasons': advice['reasons'], 'caveats': advice['caveats'],
            'read_only': True, 'hardware_snapshot': {k: info.get(k) for k in ('platform', 'architecture', 'cpu_count', 'cpu_model', 'cpu_class', 'ram_total_mb', 'ram_available_mb', 'gpu', 'gpu_details', 'disk_free_gb')}}
