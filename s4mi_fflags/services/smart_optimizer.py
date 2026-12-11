"""Explainable, read-only optimization planning from observed system facts."""
from __future__ import annotations

import math


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def build_optimization_plan(info: dict | None = None) -> dict:
    """Return evidence-backed recommendations; this function never mutates the host."""
    from .system_monitor import snapshot
    info = info if isinstance(info, dict) else snapshot()
    suggestions: list[dict] = []

    def add(priority, area, finding, action, impact, evidence=None):
        item = {"priority": priority, "area": area, "finding": finding,
                "action": action, "impact": impact}
        if evidence:
            item["evidence"] = evidence
        suggestions.append(item)

    total, available = _number(info.get("ram_total_mb")), _number(info.get("ram_available_mb"))
    if total is not None and total > 0 and total <= 4096:
        add("high", "Memoria", f"RAM total detectada: {int(total)} MB.",
            "Antes de abrir Sober, cerrá aplicaciones que no uses y pestañas innecesarias.",
            "Puede reducir presión de memoria; no aumenta la RAM física.", "MemTotal")
    if total and total > 0 and available is not None and available / total < 0.15:
        add("high", "Memoria", f"Memoria disponible baja: {int(available)} MB ({available/total:.0%}).",
            "Guardá tu trabajo y revisá qué aplicaciones consumen memoria desde el monitor del sistema.",
            "Libera recursos solo si cerrás aplicaciones que realmente no necesitás.", "MemAvailable / MemTotal")

    swap_total, swap_free = _number(info.get("swap_total_mb")), _number(info.get("swap_free_mb"))
    if swap_total and swap_total > 0 and swap_free is not None:
        used_pct = max(0.0, min(100.0, (swap_total - swap_free) / swap_total * 100))
        if used_pct >= 80 and available is not None and total and available / total < 0.20:
            add("medium", "Memoria / Swap", f"Swap utilizada: {used_pct:.0f}% y RAM disponible por debajo del 20%.",
                "Identificá aplicaciones con consumo elevado; no desactives ni vacíes la swap durante una sesión.",
                "Puede ayudar a localizar presión de memoria; la swap usada por sí sola no demuestra un problema.",
                "SwapTotal / SwapFree / MemAvailable")

    raw_temps = info.get("temperatures")
    temps = [_number(x.get("celsius")) for x in (raw_temps if isinstance(raw_temps, (list, tuple)) else [])
             if isinstance(x, dict) and _number(x.get("celsius")) is not None]
    if temps and max(temps) >= 90:
        add("high", "Temperatura", f"Sensor disponible con lectura máxima de {max(temps):.1f} °C.",
            "Revisá ventilación, polvo y superficie de apoyo; evitá forzar el equipo si la temperatura sigue alta.",
            "Ayuda a investigar posible limitación térmica; Pichustrap no modifica ventiladores ni governor.", "hwmon")
    elif temps and max(temps) >= 85:
        add("medium", "Temperatura", f"Sensor disponible con lectura máxima de {max(temps):.1f} °C.",
            "Observá si la temperatura aumenta durante el juego y revisá la ventilación.",
            "Es una señal para investigar, no una confirmación de throttling.", "hwmon")
    elif not temps:
        add("info", "Temperatura", "No hay lecturas térmicas disponibles.",
            "Si necesitás temperaturas, verificá sensores compatibles con lm-sensors/hwmon.",
            "No se infiere una temperatura cuando el sensor no está disponible.")

    cpu = _number(info.get("cpu_usage_percent"))
    if cpu is not None and cpu >= 90:
        add("medium", "CPU", f"Uso total de CPU elevado en la muestra: {cpu:.1f}%.",
            "Repetí la lectura durante el juego y revisá qué procesos consumen CPU.",
            "Una muestra aislada no identifica el proceso limitante ni demuestra un cuello de botella.", "/proc/stat")
    elif cpu is None:
        add("info", "CPU", "Todavía no hay una muestra válida de uso de CPU.",
            "Actualizá el monitor una vez más para obtener una segunda muestra.",
            "La primera lectura establece la referencia y no se interpreta como 0%.")

    load = info.get("load_average")
    count = _number(info.get("cpu_count"))
    if isinstance(load, (list, tuple)) and load and count and _number(load[0]) is not None:
        if load[0] > count * 1.5:
            add("medium", "Carga del sistema", f"Carga de 1 minuto: {load[0]:.2f} para {int(count)} CPU lógicas.",
                "Revisá procesos activos y repetí la medición cuando el equipo esté en reposo.",
                "La carga incluye tareas en ejecución y espera; no equivale directamente al uso de CPU.", "/proc/loadavg")

    disk = _number(info.get("disk_free_gb"))
    if disk is not None and disk < 2:
        add("high", "Almacenamiento", f"Espacio libre en el volumen personal: {disk:.2f} GB.",
            "Liberá espacio de forma manual y conservá copias de seguridad antes de borrar archivos.",
            "Evita problemas de escritura; no implica una mejora directa de FPS.", "shutil.disk_usage(home)")
    elif disk is not None and disk < 8:
        add("low", "Almacenamiento", f"Espacio libre en el volumen personal: {disk:.2f} GB.",
            "Considerá liberar espacio si vas a descargar actualizaciones o guardar registros grandes.",
            "Mejora el margen de almacenamiento, no el rendimiento gráfico.", "shutil.disk_usage(home)")

    raw_gpu = info.get("gpu")
    has_gpu = isinstance(raw_gpu, (list, tuple)) and any(isinstance(item, str) and item.strip() for item in raw_gpu)
    gpu_details = info.get("gpu_details")
    if isinstance(gpu_details, list) and gpu_details:
        missing = [g for g in gpu_details if isinstance(g, dict) and not g.get("driver")]
        if missing:
            add("medium", "Controlador gráfico", "Hay una GPU detectada sin nombre de controlador asociado en sysfs.",
                "Verificá el controlador desde las herramientas de tu distribución antes de cambiar paquetes.",
                "La ausencia del enlace no confirma que falte el driver.", "GPU sysfs device/driver")
    elif not has_gpu:
        add("info", "GPU", "No se pudo identificar una GPU mediante las fuentes disponibles.",
            "Consultá la información de hardware de tu distribución y volvé a ejecutar el diagnóstico.",
            "No se recomienda instalar ni cambiar drivers sin identificar el dispositivo.")

    if info.get("gamemode_available") is False:
        add("low", "GameMode", "No se detectó gamemoded en PATH.",
            "Si querés usar GameMode, consultá su documentación y decidí si instalarlo desde los repositorios de tu distribución.",
            "La ausencia no demuestra que sea la causa de bajo rendimiento.", "PATH lookup")

    if not suggestions:
        add("info", "General", "No se detectaron condiciones que justifiquen una recomendación automática.",
            "Mantené el perfil actual y compará mediciones locales antes de cambiar ajustes.",
            "No se promete una mejora de FPS.")

    return {"read_only": True, "automatic_changes": False, "suggestions": suggestions,
            "disclaimer": "Plan informativo. No se aplicó ningún cambio. Pichustrap no cierra procesos, cambia servicios, swap, kernel, governor, drivers, backend, VSync ni configuración de Sober.",
            "data_quality": "Las recomendaciones dependen de los sensores y datos que el sistema realmente expone; los datos ausentes permanecen desconocidos."}
