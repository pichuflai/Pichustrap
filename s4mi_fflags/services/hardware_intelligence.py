"""Conservative, vendor-neutral hardware capability classification.

This module only interprets locally available facts. It never changes drivers,
render backends, power settings, processes, or system services.
"""
from __future__ import annotations

from typing import Any

GPU_VENDORS = {
    "0x8086": "Intel",
    "0x1002": "AMD",
    "0x10de": "NVIDIA",
}


def classify_gpu(gpu_items: list[str] | None) -> dict[str, Any]:
    raw_items = gpu_items if isinstance(gpu_items, (list, tuple)) else []
    items = [item.strip() for item in raw_items if isinstance(item, str) and item.strip()]
    vendors: list[str] = []
    for item in items:
        lowered = item.lower()
        found = None
        for pci_id, name in GPU_VENDORS.items():
            if pci_id in lowered:
                found = name
                break
        if found is None:
            if "intel" in lowered:
                found = "Intel"
            elif "amd" in lowered or "radeon" in lowered:
                found = "AMD"
            elif "nvidia" in lowered or "geforce" in lowered:
                found = "NVIDIA"
            else:
                found = "Unknown"
        if found not in vendors:
            vendors.append(found)
    known = [vendor for vendor in vendors if vendor != "Unknown"]
    if not items:
        vendor = "unknown"
        confidence = "low"
    elif len(known) == 1:
        vendor = known[0].lower()
        confidence = "medium" if "PCI " in " ".join(items) else "high"
    elif len(known) > 1:
        vendor = "hybrid"
        confidence = "medium"
    else:
        vendor = "unknown"
        confidence = "low"
    return {"devices": items, "vendors": vendors, "vendor_class": vendor,
            "device_count": len(items), "confidence": confidence,
            "note": "El fabricante no determina por sí solo el rendimiento ni el perfil adecuado."}


def assess_capability(info: dict[str, Any]) -> dict[str, Any]:
    """Return a transparent tier from RAM, logical CPUs and GPU evidence."""
    if not isinstance(info, dict):
        raise ValueError("La información de hardware debe ser un objeto.")
    ram = _valid_positive(info.get("ram_total_mb"))
    logical_raw = info.get("cpu_count")
    logical = logical_raw if type(logical_raw) is int and logical_raw > 0 else None
    gpu = classify_gpu(info.get("gpu"))
    known_inputs = 0
    constraints: list[str] = []
    score = 0
    if ram is not None:
        known_inputs += 1
        if ram <= 3072:
            score += 2; constraints.append("RAM total muy limitada")
        elif ram <= 6144:
            score += 1; constraints.append("RAM total limitada")
    if logical is not None:
        known_inputs += 1
        if logical <= 2:
            score += 2; constraints.append("Hasta 2 CPU lógicas")
        elif logical <= 4:
            score += 1; constraints.append("Hasta 4 CPU lógicas")
    if gpu["device_count"]:
        known_inputs += 1
        # Vendor is reported, not used as a performance score: Intel/AMD/NVIDIA
        # each make both integrated and discrete products.
    if known_inputs == 0:
        tier, confidence = "unknown", "low"
    elif score >= 3:
        tier, confidence = "entry", "medium" if known_inputs < 3 else "high"
    elif score >= 1:
        tier, confidence = "modest", "medium" if known_inputs < 3 else "high"
    else:
        tier, confidence = "capable", "medium" if known_inputs < 3 else "high"
    return {"tier": tier, "confidence": confidence, "known_inputs": known_inputs,
            "ram_total_mb": ram, "logical_cpus": logical, "gpu": gpu,
            "constraints": constraints,
            "policy": "Se priorizan capacidades medidas; el fabricante de GPU no fuerza ajustes."}


# Capability-aware guidance deliberately avoids vendor-name performance guesses.
CPU_CLASS_LABELS = {
    "intel_celeron": "Intel Celeron", "low_power": "CPU de bajo consumo",
    "amd_ryzen": "AMD Ryzen", "amd_epyc": "AMD EPYC",
    "entry_core": "Intel Core de entrada", "intel_core": "Intel Core",
    "detected": "CPU detectada", "unknown": "CPU desconocida",
}

BOTTLENECK_STATUS_LABELS = {
    "confirmed_issue": "Problema confirmado",
    "possible_limitation": "Posible limitación",
    "insufficient_evidence": "Indicio insuficiente",
    "information_unavailable": "Información no disponible",
}


def _valid_positive(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if number == number and 0 < number < 10**12 else None


def _valid_non_negative(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if number == number and 0 <= number < 10**12 else None


def _clean_text(value: Any, *, default: str | None = None, limit: int = 120) -> str | None:
    if not isinstance(value, str):
        return default
    cleaned = " ".join(value.split())
    return cleaned[:limit] if cleaned else default


def _parse_resolution_pixels(resolution: Any) -> tuple[int, int] | None:
    if not isinstance(resolution, str) or "x" not in resolution.lower():
        return None
    parts = resolution.lower().strip().split("x", 1)
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        return None
    width, height = int(parts[0]), int(parts[1])
    if width <= 0 or height <= 0 or width > 16384 or height > 16384:
        return None
    return width, height


def _bottleneck_entry(area: str, status: str, summary: str, evidence: str) -> dict[str, Any]:
    confidence_map = {
        "confirmed_issue": "high",
        "possible_limitation": "medium",
        "insufficient_evidence": "low",
        "information_unavailable": "unavailable",
    }
    return {
        "area": area,
        "status": status,
        "status_label": BOTTLENECK_STATUS_LABELS[status],
        "confidence": confidence_map[status],
        "summary": summary,
        "evidence": evidence,
        "read_only": True,
    }


def diagnose_bottlenecks(info: dict[str, Any]) -> dict[str, Any]:
    """Evaluate 9 system areas without fabricating bottlenecks when evidence is missing."""
    if not isinstance(info, dict):
        raise ValueError("La información de hardware debe ser un objeto.")

    logical_raw = info.get("cpu_count")
    logical = logical_raw if type(logical_raw) is int and logical_raw > 0 else None
    cpu_usage = _valid_non_negative(info.get("cpu_usage_percent"))
    cpu_class = _clean_text(info.get("cpu_class"), default="unknown", limit=48) or "unknown"
    load_avg = info.get("load_average")
    load_1m = _valid_non_negative(load_avg[0]) if isinstance(load_avg, (list, tuple)) and load_avg else None

    ram_total = _valid_positive(info.get("ram_total_mb"))
    ram_available = _valid_non_negative(info.get("ram_available_mb"))
    gpu = classify_gpu(info.get("gpu"))
    raw_details = info.get("gpu_details") if isinstance(info.get("gpu_details"), list) else []
    gpu_details = [item for item in raw_details[:8] if isinstance(item, dict)]

    findings: list[dict[str, Any]] = []

    # 1. CPU
    if logical is None and cpu_usage is None and cpu_class == "unknown":
        findings.append(_bottleneck_entry(
            "cpu", "information_unavailable",
            "No hay datos suficientes de CPU para evaluar limitaciones.",
            "Núcleos lógicos, clase de CPU y uso porcentual no disponibles.",
        ))
    elif (logical is not None and logical <= 2) or (
        cpu_usage is not None and cpu_usage >= 95.0 and logical is not None and load_1m is not None and load_1m > logical * 1.5
    ):
        findings.append(_bottleneck_entry(
            "cpu", "confirmed_issue",
            "Capacidad o saturación de CPU observada con impacto probable en fluidez.",
            f"CPU lógicas={logical}, uso={cpu_usage if cpu_usage is not None else 'N/D'}%, carga 1m={load_1m if load_1m is not None else 'N/D'}.",
        ))
    elif (logical is not None and logical <= 4) or cpu_class in {"intel_celeron", "low_power"} or (cpu_usage is not None and cpu_usage >= 85.0):
        findings.append(_bottleneck_entry(
            "cpu", "possible_limitation",
            "La CPU presenta margen reducido por cantidad de hilos, gama de entrada o carga puntual.",
            f"CPU lógicas={logical if logical is not None else 'N/D'}, clase={cpu_class}, uso={cpu_usage if cpu_usage is not None else 'N/D'}%.",
        ))
    else:
        findings.append(_bottleneck_entry(
            "cpu", "insufficient_evidence",
            "La instantánea de CPU no evidencia saturación ni restricción severa de hilos.",
            f"CPU lógicas={logical if logical is not None else 'N/D'}, uso={cpu_usage if cpu_usage is not None else 'N/D'}%.",
        ))

    # 2. GPU (vendor-neutral)
    if gpu["device_count"] == 0:
        findings.append(_bottleneck_entry(
            "gpu", "information_unavailable",
            "No se identificó GPU mediante sysfs o herramientas locales.",
            "0 dispositivos GPU reportados; ausencia de detección no prueba ausencia de GPU.",
        ))
    else:
        findings.append(_bottleneck_entry(
            "gpu", "insufficient_evidence",
            "GPU detectada; sin telemetría de uso en tiempo real no se atribuye cuello de botella de GPU.",
            f"Dispositivos={gpu['device_count']}, clase de fabricante={gpu['vendor_class']} (sin puntuación por marca).",
        ))

    # 3. RAM
    if ram_total is None:
        findings.append(_bottleneck_entry(
            "ram", "information_unavailable",
            "No se pudo leer la memoria RAM total del sistema.",
            "MemTotal ausente o inválido.",
        ))
    elif ram_total <= 3072 or (ram_available is not None and ram_available < 1024 and (ram_available / ram_total) < 0.10):
        findings.append(_bottleneck_entry(
            "ram", "confirmed_issue",
            "Memoria RAM total muy ajustada o disponible críticamente baja.",
            f"RAM total={int(ram_total)} MB, disponible={int(ram_available) if ram_available is not None else 'N/D'} MB.",
        ))
    elif ram_total <= 6144 or (ram_available is not None and (ram_available / ram_total) < 0.20):
        findings.append(_bottleneck_entry(
            "ram", "possible_limitation",
            "Margen de memoria RAM moderado o reducido bajo aplicaciones abiertas.",
            f"RAM total={int(ram_total)} MB, disponible={int(ram_available) if ram_available is not None else 'N/D'} MB.",
        ))
    else:
        findings.append(_bottleneck_entry(
            "ram", "insufficient_evidence",
            "La capacidad y disponibilidad observadas no indican presión de RAM en esta muestra.",
            f"RAM total={int(ram_total)} MB, disponible={int(ram_available) if ram_available is not None else 'N/D'} MB.",
        ))

    # 4. VRAM
    vram_values = [int(v) for item in gpu_details for v in (_valid_positive(item.get("dedicated_vram_mb")),) if v is not None]
    if not vram_values:
        findings.append(_bottleneck_entry(
            "vram", "information_unavailable",
            "VRAM dedicada no expuesta por sysfs; no se asume GPU integrada ni falta de VRAM.",
            "Ningún dispositivo reportó mem_info_vram_total.",
        ))
    elif max(vram_values) <= 1024:
        findings.append(_bottleneck_entry(
            "vram", "confirmed_issue",
            "VRAM dedicada reportada <= 1024 MB; puede limitar texturas y buffers gráficos.",
            f"VRAM dedicada reportada={max(vram_values)} MB.",
        ))
    elif max(vram_values) <= 2048:
        findings.append(_bottleneck_entry(
            "vram", "possible_limitation",
            "VRAM dedicada moderada (<= 2048 MB); texturas altas pueden elevar presión gráfica.",
            f"VRAM dedicada reportada={max(vram_values)} MB.",
        ))
    else:
        findings.append(_bottleneck_entry(
            "vram", "insufficient_evidence",
            "La VRAM dedicada estática supera 2048 MB; sin uso en vivo no se infiere saturación.",
            f"VRAM dedicada reportada={max(vram_values)} MB.",
        ))

    # 5. Temperature
    raw_temps = info.get("temperatures") if isinstance(info.get("temperatures"), (list, tuple)) else []
    temps = [
        val for item in raw_temps if isinstance(item, dict)
        for val in (_valid_non_negative(item.get("celsius")),) if val is not None
    ]
    if not temps:
        findings.append(_bottleneck_entry(
            "temperature", "information_unavailable",
            "No hay sensores térmicos legibles en esta lectura.",
            "0 lecturas hwmon válidas; no se estiman temperaturas.",
        ))
    elif max(temps) >= 90.0:
        findings.append(_bottleneck_entry(
            "temperature", "confirmed_issue",
            "Temperatura elevada (>= 90 °C); riesgo alto de reducción de frecuencia térmica.",
            f"Lectura máxima={max(temps):.1f} °C ({len(temps)} sensores).",
        ))
    elif max(temps) >= 80.0:
        findings.append(_bottleneck_entry(
            "temperature", "possible_limitation",
            "Temperatura en zona alta (80–89.9 °C); conviene vigilarla durante sesiones largas.",
            f"Lectura máxima={max(temps):.1f} °C ({len(temps)} sensores).",
        ))
    else:
        findings.append(_bottleneck_entry(
            "temperature", "insufficient_evidence",
            "Las temperaturas actuales están debajo de los umbrales de alerta.",
            f"Lectura máxima={max(temps):.1f} °C ({len(temps)} sensores).",
        ))

    # 6. Graphics driver
    if not gpu_details:
        findings.append(_bottleneck_entry(
            "graphics_driver", "information_unavailable",
            "No hay detalles de controlador gráfico exportados en sysfs.",
            "gpu_details vacío o no disponible.",
        ))
    else:
        drivers = [_clean_text(item.get("driver"), limit=64) for item in gpu_details]
        present_drivers = [drv for drv in drivers if drv]
        if any((drv or "").lower() in {"llvmpipe", "softpipe", "swrast"} for drv in present_drivers):
            findings.append(_bottleneck_entry(
                "graphics_driver", "confirmed_issue",
                "Se detectó renderizado por software en el controlador reportado.",
                f"Controladores: {', '.join(present_drivers)}.",
            ))
        elif any(drv is None for drv in drivers):
            findings.append(_bottleneck_entry(
                "graphics_driver", "possible_limitation",
                "Al menos un dispositivo GPU no expone controlador enlazado en sysfs.",
                f"Controladores detectados: {', '.join(present_drivers) or 'ninguno'}.",
            ))
        else:
            findings.append(_bottleneck_entry(
                "graphics_driver", "insufficient_evidence",
                "Controlador de kernel presente en sysfs; su rendimiento real requiere verificación gráfica.",
                f"Controladores: {', '.join(present_drivers)}.",
            ))

    # 7. Resolution
    resolution = _clean_text(info.get("display_resolution"), limit=32)
    refresh_hz = _valid_positive(info.get("display_refresh_hz"))
    parsed_res = _parse_resolution_pixels(resolution)
    if parsed_res is None:
        findings.append(_bottleneck_entry(
            "resolution", "information_unavailable",
            "No se pudo determinar la resolución activa de pantalla.",
            f"Resolución={resolution or 'N/D'}, frecuencia={f'{refresh_hz:g} Hz' if refresh_hz else 'N/D'}.",
        ))
    elif parsed_res[0] * parsed_res[1] >= 3840 * 2160:
        findings.append(_bottleneck_entry(
            "resolution", "possible_limitation",
            "Resolución 4K o superior; aumenta la carga de relleno de píxeles en GPU.",
            f"Resolución={resolution}, frecuencia={f'{refresh_hz:g} Hz' if refresh_hz else 'N/D'}.",
        ))
    else:
        findings.append(_bottleneck_entry(
            "resolution", "insufficient_evidence",
            "Resolución estándar detectada; no implica cuello de botella sin mediciones de juego.",
            f"Resolución={resolution}, frecuencia={f'{refresh_hz:g} Hz' if refresh_hz else 'N/D'}.",
        ))

    # 8. Graphical environment
    display_server = _clean_text(info.get("display_server"), default="unknown", limit=32) or "unknown"
    desktop_env = _clean_text(info.get("desktop_environment"), limit=80)
    if display_server == "unknown" and desktop_env is None:
        findings.append(_bottleneck_entry(
            "graphical_environment", "information_unavailable",
            "No se detectó servidor gráfico ni entorno de escritorio en las variables de sesión.",
            "display_server=unknown, desktop_environment=N/D.",
        ))
    else:
        findings.append(_bottleneck_entry(
            "graphical_environment", "insufficient_evidence",
            "Entorno gráfico identificado; el impacto del compositor o VSync no se infiere sin pruebas.",
            f"Servidor={display_server}, escritorio={desktop_env or 'N/D'}.",
        ))

    # 9. External processes
    raw_external = info.get("external_heavy_processes")
    if not isinstance(raw_external, (list, tuple)) or info.get("diagnostics_included") is False:
        findings.append(_bottleneck_entry(
            "external_processes", "information_unavailable",
            "No se incluyó lectura de procesos externos en esta instantánea.",
            "diagnostics_included=False o lista no proporcionada.",
        ))
    else:
        heavy = [
            {"name": _clean_text(proc.get("name"), default="proceso", limit=32), "rss_mb": rss}
            for proc in raw_external if isinstance(proc, dict)
            for rss in (_valid_positive(proc.get("rss_mb")),) if rss is not None
        ]
        total_heavy = sum(item["rss_mb"] for item in heavy)
        if heavy and (total_heavy >= 2048.0 or (ram_total is not None and (total_heavy / ram_total) >= 0.35)):
            names = ", ".join(f"{item['name']} ({item['rss_mb']:.0f} MB)" for item in heavy[:3])
            findings.append(_bottleneck_entry(
                "external_processes", "possible_limitation",
                "Hay procesos externos consumiendo memoria significativa mientras se evalúa el sistema.",
                f"Total procesos pesados={total_heavy:.0f} MB ({names}).",
            ))
        else:
            findings.append(_bottleneck_entry(
                "external_processes", "insufficient_evidence",
                "No se detectaron procesos externos con consumo elevado de RAM en esta muestra.",
                f"Procesos >=250 MB detectados={len(heavy)}.",
            ))

    summary = {key: sum(1 for item in findings if item["status"] == key) for key in BOTTLENECK_STATUS_LABELS}
    return {
        "schema": 1,
        "read_only": True,
        "automatic_changes": False,
        "summary": summary,
        "findings": findings,
        "policy": (
            "Los diagnósticos diferencian entre problema confirmado, posible limitación, "
            "indicio insuficiente e información no disponible. No se atribuyen cuellos de botella sin evidencia."
        ),
    }


def _explainable_recommendation(
    *,
    area: str,
    priority: str,
    action: str,
    reason: str,
    expected_benefit: str,
    available_evidence: str,
    compatibility: str,
    tradeoffs: str,
    confidence: str,
    revert_instructions: str,
) -> dict[str, Any]:
    return {
        "area": area,
        "priority": priority,
        "action": action,
        "reason": reason,
        "expected_benefit": expected_benefit,
        "available_evidence": available_evidence,
        "compatibility": compatibility,
        "tradeoffs": tradeoffs,
        "confidence": confidence,
        "revert_instructions": revert_instructions,
        "automatic": False,
    }


def build_hardware_intelligence(info: dict[str, Any]) -> dict[str, Any]:
    """Build a transparent hardware capability report and safe, read-only guidance.

    Tier is intentionally based on measurable memory/CPU constraints only. GPU
    vendor, driver and VRAM are described but never treated as a benchmark.
    """
    if not isinstance(info, dict):
        raise ValueError("La información de hardware debe ser un objeto.")
    ram = _valid_positive(info.get("ram_total_mb"))
    available = _valid_positive(info.get("ram_available_mb"))
    logical = _valid_positive(info.get("cpu_count"))
    physical = _valid_positive(info.get("cpu_physical_cores"))
    max_mhz = _valid_positive(info.get("cpu_max_mhz"))
    gpu = classify_gpu(info.get("gpu"))
    details = info.get("gpu_details") if isinstance(info.get("gpu_details"), list) else []
    gpu_rows = []
    for item in details[:8]:
        if not isinstance(item, dict):
            continue
        vram = _valid_positive(item.get("dedicated_vram_mb"))
        gpu_rows.append({
            "vendor_id": str(item.get("vendor_id") or "unknown")[:16],
            "device_id": str(item.get("device_id") or "unknown")[:16],
            "driver": str(item.get("driver") or "unknown")[:64],
            "dedicated_vram_mb": int(vram) if vram is not None else None,
            "device_type": "discrete_evidence" if vram is not None else "unknown",
        })
    known = sum(value is not None for value in (ram, logical)) + bool(gpu["device_count"])
    constraints = []
    if ram is not None and ram <= 3072:
        constraints.append("Memoria total muy limitada")
    elif ram is not None and ram <= 6144:
        constraints.append("Memoria total moderada/limitada")
    if logical is not None and logical <= 2:
        constraints.append("Solo hasta 2 procesadores lógicos")
    elif logical is not None and logical <= 4:
        constraints.append("Hasta 4 procesadores lógicos")
    if ram is None and logical is None and not gpu["device_count"]:
        tier, confidence = "unknown", "low"
    elif len(constraints) >= 2:
        tier, confidence = "entry", "medium" if known < 3 else "high"
    elif constraints:
        tier, confidence = "modest", "medium" if known < 3 else "high"
    else:
        tier, confidence = "capable", "medium" if known < 3 else "high"

    bottlenecks = diagnose_bottlenecks(info)
    bottleneck_by_area = {item["area"]: item for item in bottlenecks["findings"]}

    recommendations = []
    if ram is not None and ram <= 4096:
        recommendations.append(_explainable_recommendation(
            area="RAM", priority="high",
            action="Preferí LOW o POTATO PC y cerrá aplicaciones que no uses antes de jugar.",
            reason="La memoria total detectada es limitada.",
            expected_benefit="Puede reducir presión de memoria y paginación; no promete más FPS por sí solo.",
            available_evidence=f"RAM total={int(ram)} MB, disponible={int(available) if available is not None else 'N/D'} MB.",
            compatibility="Compatible con cualquier instalación de Sober sin cambiar el backend gráfico.",
            tradeoffs="Reduce calidad visual de texturas y distancia de vegetación en perfiles conservadores.",
            confidence="high",
            revert_instructions="Restaurá el respaldo previo desde Backup Manager o aplicá el perfil BALANCED.",
        ))
    if logical is not None and logical <= 2:
        recommendations.append(_explainable_recommendation(
            area="CPU", priority="high",
            action="Evitá ejecutar tareas pesadas en paralelo durante la partida.",
            reason="Hay hasta dos procesadores lógicos disponibles.",
            expected_benefit="Puede disminuir contención de CPU en segundo plano; el impacto depende de la carga.",
            available_evidence=f"Procesadores lógicos detectados={int(logical)}.",
            compatibility="Aplica a todo entorno Linux sin modificar servicios ni gobernadores.",
            tradeoffs="Requiere cerrar manualmente navegador u otras aplicaciones mientras jugás.",
            confidence="high",
            revert_instructions="No modifica archivos ni ajustes; simplemente volvé a abrir tus aplicaciones al terminar.",
        ))
    temp_finding = bottleneck_by_area.get("temperature", {})
    if temp_finding.get("status") in {"confirmed_issue", "possible_limitation"}:
        recommendations.append(_explainable_recommendation(
            area="Temperatura",
            priority="high" if temp_finding["status"] == "confirmed_issue" else "medium",
            action="Revisá ventilación y reducí carga gráfica sostenida antes de exigir perfiles pesados.",
            reason=temp_finding["summary"],
            expected_benefit="Puede ayudar a evitar reducción térmica de frecuencia bajo sesiones prolongadas.",
            available_evidence=temp_finding["evidence"],
            compatibility="Diagnóstico informativo; no toca ventiladores, kernel ni perfil de energía.",
            tradeoffs="Si elegís un perfil más liviano para bajar carga, disminuirá el detalle visual.",
            confidence=temp_finding["confidence"],
            revert_instructions="No realiza cambios automáticos; cualquier cambio manual de perfil puede revertirse con Backup Manager.",
        ))
    if not gpu["device_count"]:
        recommendations.append(_explainable_recommendation(
            area="GPU", priority="info",
            action="Volvé a ejecutar el análisis si instalás/actualizás el controlador o si la GPU no aparece.",
            reason="No hay evidencia suficiente para identificar la GPU.",
            expected_benefit="Permite obtener diagnóstico completo de controlador y VRAM cuando el sistema los exponga.",
            available_evidence="0 dispositivos GPU reportados por sysfs/nvidia-smi.",
            compatibility="Solo lectura; no instala ni modifica controladores.",
            tradeoffs="Sin impacto en el sistema; mantiene la clasificación conservadora.",
            confidence="low",
            revert_instructions="No modifica configuración.",
        ))
    if gpu["device_count"] and not any(row["dedicated_vram_mb"] is not None for row in gpu_rows):
        recommendations.append(_explainable_recommendation(
            area="GPU", priority="info",
            action="La VRAM dedicada no está expuesta; no se puede concluir si la GPU es integrada o dedicada.",
            reason="Ausencia de telemetría no equivale a ausencia de VRAM.",
            expected_benefit="Evita aplicar recortes innecesarios de texturas basados en suposiciones.",
            available_evidence=f"Dispositivos detectados={gpu['device_count']}, VRAM dedicada expuesta=N/D.",
            compatibility="Compatible con cualquier GPU; solo requiere validar con sesiones reales si cambiás texturas.",
            tradeoffs="Debés validar manualmente si tu equipo tolera niveles de textura medios o altos.",
            confidence="low",
            revert_instructions="No realiza cambios automáticos.",
        ))
    if not recommendations:
        recommendations.append(_explainable_recommendation(
            area="General", priority="info",
            action="Usá BALANCED como punto de partida y validá cambios con sesiones reales.",
            reason="No se detectaron limitaciones claras con los datos disponibles.",
            expected_benefit="Ofrece un equilibrio conservador como línea base antes de probar ajustes específicos.",
            available_evidence=f"Tier={tier}, RAM total={int(ram) if ram is not None else 'N/D'} MB, CPU lógicas={int(logical) if logical is not None else 'N/D'}.",
            compatibility="Compatible con Sober sin alterar VSync, backend gráfico ni límite de FPS.",
            tradeoffs="No busca reducción agresiva de calidad; podés compararlo contra LOW o MAX FPS en Profile Lab.",
            confidence=confidence,
            revert_instructions="Restaurá el respaldo creado automáticamente desde Backup Manager.",
        ))

    refresh_hz = _valid_positive(info.get("display_refresh_hz"))
    return {
        "schema": 2, "tier": tier, "confidence": confidence, "known_inputs": int(known),
        "os": {
            "platform": _clean_text(info.get("platform"), default="unknown", limit=160),
            "architecture": _clean_text(info.get("architecture"), default="unknown", limit=48),
            "distro": _clean_text(info.get("os_distro"), default=None, limit=120),
            "desktop_environment": _clean_text(info.get("desktop_environment"), default=None, limit=80),
            "display_server": _clean_text(info.get("display_server"), default="unknown", limit=32),
        },
        "display": {
            "resolution": _clean_text(info.get("display_resolution"), default=None, limit=32),
            "refresh_hz": round(refresh_hz, 2) if refresh_hz is not None else None,
        },
        "cpu": {"model": str(info.get("cpu_model") or "unknown")[:160],
                "class": str(info.get("cpu_class") or "unknown")[:48],
                "class_label": CPU_CLASS_LABELS.get(str(info.get("cpu_class") or "unknown"), "CPU detectada"),
                "logical_processors": int(logical) if logical is not None else None,
                "physical_cores": int(physical) if physical is not None else None,
                "max_frequency_mhz": int(max_mhz) if max_mhz is not None else None},
        "memory": {"total_mb": int(ram) if ram is not None else None,
                   "available_mb": int(available) if available is not None else None},
        "gpu": {**gpu, "devices": gpu_rows},
        "constraints": constraints,
        "bottlenecks": bottlenecks,
        "recommendations": recommendations,
        "read_only": True,
        "limitations": [
            "No se ejecuta un benchmark de GPU/CPU y no se predicen FPS.",
            "El fabricante de GPU no determina la potencia: no se asigna puntuación por marca.",
            "La ausencia de VRAM, sensores o datos de CPU se conserva como desconocida.",
            "No se cambian drivers, backend gráfico, VSync, governor, kernel ni servicios.",
        ],
    }
