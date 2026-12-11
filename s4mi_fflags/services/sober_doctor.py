"""Read-only diagnostics for Flatpak, Sober and its configuration."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from ..core import APP_ID, CONFIG_PATH, load_config, validate_flags, validate_sober_settings, sober_processes
from .launcher import detect_installation

Runner = Callable[..., subprocess.CompletedProcess]

# Roblox's published local Fast Flag allowlist (Rendering/Geometry/UI).
# This is a conservative snapshot, not a promise that Roblox will never change it.
ROBLOX_LOCAL_ALLOWLIST = frozenset({
    "DFIntCSGLevelOfDetailSwitchingDistance",
    "DFIntCSGLevelOfDetailSwitchingDistanceL12",
    "DFIntCSGLevelOfDetailSwitchingDistanceL23",
    "DFIntCSGLevelOfDetailSwitchingDistanceL34",
    "FFlagHandleAltEnterFullscreenManually",
    "DFFlagTextureQualityOverrideEnabled",
    "DFIntTextureQualityOverride",
    "FIntDebugForceMSAASamples",
    "DFFlagDisableDPIScale",
    "FFlagDebugGraphicsPreferD3D11",
    "FFlagDebugSkyGray",
    "DFFlagDebugPauseVoxelizer",
    "DFIntDebugFRMQualityLevelOverride",
    "FIntFRMMaxGrassDistance",
    "FIntFRMMinGrassDistance",
    "FFlagDebugGraphicsPreferVulkan",
    "FFlagDebugGraphicsPreferOpenGL",
    "FIntGrassMovementReducedMotionFactor",
})


def _hardware_diagnostics(*, runner: Runner = subprocess.run) -> list[dict]:
    """Read host renderer information; never changes graphics settings."""
    checks: list[dict] = []
    glxinfo = shutil.which("glxinfo")
    if glxinfo:
        try:
            result = runner([glxinfo, "-B"], capture_output=True, text=True, timeout=8, check=False)
            output = (result.stdout or "") + "\n" + (result.stderr or "")
            renderer = next((line.split(":", 1)[1].strip() for line in output.splitlines()
                             if line.strip().lower().startswith("opengl renderer string:")), None)
            accelerated = next((line.split(":", 1)[1].strip() for line in output.splitlines()
                                if line.strip().lower().startswith("accelerated:")), None)
            if renderer:
                software = any(token in renderer.lower() for token in ("llvmpipe", "softpipe", "swrast"))
                checks.append(_check("gpu_opengl", "warning" if software else "ok",
                                     f"Renderizador OpenGL: {renderer}.",
                                     "Se detectó renderizado por software; revisá el controlador gráfico." if software else None,
                                     f"Aceleración: {accelerated or 'no informada'}."))
            else:
                checks.append(_check("gpu_opengl", "unknown", "No se pudo identificar el renderizador OpenGL.",
                                     "La ausencia de glxinfo no demuestra un fallo gráfico."))
        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(_check("gpu_opengl", "unknown", "No se pudo consultar OpenGL.", details=str(exc)))
    else:
        checks.append(_check("gpu_opengl", "unknown", "glxinfo no está disponible; no se consultó OpenGL.",
                             "Instalar herramientas de diagnóstico es opcional; no afecta al juego."))

    vulkaninfo = shutil.which("vulkaninfo")
    if vulkaninfo:
        try:
            result = runner([vulkaninfo, "--summary"], capture_output=True, text=True, timeout=12, check=False)
            output = (result.stdout or "") + "\n" + (result.stderr or "")
            devices = re.findall(r"deviceName\s*=\s*(.+)", output)
            devices = [item.strip() for item in devices]
            has_hw = any("llvmpipe" not in item.lower() and "lavapipe" not in item.lower()
                          and "cpu" not in item.lower() for item in devices)
            if devices:
                has_haswell = any("haswell" in item.lower() or "hd graphics 4600" in item.lower() for item in devices)
                checks.append(_check("gpu_vulkan", "warning" if has_haswell else ("ok" if has_hw else "warning"),
                                     "Dispositivos Vulkan: " + "; ".join(devices) + ".",
                                     "Haswell/Intel HD 4600 tiene soporte Vulkan incompleto en Mesa; comparar Vulkan y OpenGL es específico de este equipo." if has_haswell else
                                     ("No se detectó una GPU Vulkan de hardware." if not has_hw else None)))
            else:
                checks.append(_check("gpu_vulkan", "unknown", "vulkaninfo no informó dispositivos físicos.",
                                     "No se infiere que Sober esté usando llvmpipe."))
        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(_check("gpu_vulkan", "unknown", "No se pudo consultar Vulkan.", details=str(exc)))
    else:
        checks.append(_check("gpu_vulkan", "unknown", "vulkaninfo no está disponible; no se consultó Vulkan."))
    return checks


def _check(key: str, status: str, message: str, recommendation: str | None = None, details: str | None = None) -> dict:
    return {"key": key, "status": status, "message": message,
            "recommendation": recommendation, "details": details}


def _display_diagnostics(*, runner: Runner = subprocess.run) -> list[dict]:
    """Inspect the active display mode and common sync hints without changing them."""
    checks: list[dict] = []
    session = os.environ.get("XDG_SESSION_TYPE", "unknown").lower()
    checks.append(_check("display_session", "ok" if session in {"x11", "wayland"} else "unknown",
                         f"Sesión gráfica detectada: {session}.",
                         "La sesión por sí sola no determina el rendimiento." if session == "unknown" else None))

    commands = []
    if session == "wayland":
        commands = [("wlr-randr", ["wlr-randr"]), ("kscreen-doctor", ["kscreen-doctor", "-o"])]
    else:
        commands = [("xrandr", ["xrandr", "--current"])]
    display_output = None
    for command, args in commands:
        executable = shutil.which(command)
        if not executable:
            continue
        try:
            result = runner([executable, *args[1:]], capture_output=True, text=True, timeout=5, check=False)
            if result.returncode == 0 and result.stdout.strip():
                display_output = result.stdout
                break
        except (OSError, subprocess.TimeoutExpired):
            continue
    if display_output:
        rates = []
        for line in display_output.splitlines():
            if "*" not in line:
                continue
            # xrandr marks the active mode with '*'; wlr-randr prints current mode.
            rates.extend(float(x) for x in re.findall(r"(?<![\w.])(\d{2,3}(?:\.\d+)?)\s*\*", line))
        if rates:
            rate = max(rates)
            status = "warning" if rate <= 60 else "ok"
            recommendation = ("La pantalla está en 60 Hz o menos. Si VSync/medio refresco está activo, el juego podría quedar cerca de 30 FPS; comprobá la sincronización antes de cambiar flags." if rate <= 60 else None)
            checks.append(_check("display_refresh", status, f"Frecuencia activa detectada: {rate:g} Hz.", recommendation,
                                 "La frecuencia del escritorio no confirma la frecuencia usada por Roblox/Sober."))
        else:
            checks.append(_check("display_refresh", "unknown", "No se pudo identificar la frecuencia activa de la pantalla.",
                                 "Consultá la frecuencia en la configuración de pantalla de Linux Mint."))
    else:
        checks.append(_check("display_refresh", "unknown", "No se pudo consultar el modo de pantalla (xrandr/wlr-randr no disponible o sesión no accesible).",
                             "Consultá la frecuencia en la configuración de pantalla de Linux Mint."))

    sync_vars = {key: os.environ.get(key) for key in ("vblank_mode", "__GL_SYNC_TO_VBLANK", "MESA_VK_WSI_PRESENT_MODE")}
    active = {key: value for key, value in sync_vars.items() if value is not None}
    if active:
        checks.append(_check("sync_environment", "warning", "Se detectaron variables de entorno relacionadas con sincronización gráfica.",
                             "No las cambies a ciegas; revisá si fueron configuradas por el usuario o por el lanzador.",
                             "; ".join(f"{key}={value}" for key, value in active.items())))
    else:
        checks.append(_check("sync_environment", "ok", "No se detectaron variables de entorno comunes que fuercen sincronización gráfica.",
                             "Esto no descarta VSync configurado dentro del driver, compositor o juego."))
    return checks


def _flatpak_permission_diagnostics(executable: str, *, runner: Runner = subprocess.run) -> list[dict]:
    """Inspect Sober's effective Flatpak permissions without changing them."""
    try:
        result = runner([executable, "info", "--show-permissions", APP_ID],
                        capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [_check("flatpak_permissions", "unknown",
                       "No se pudieron consultar los permisos efectivos de Sober.",
                       "La consulta es opcional y no modifica permisos.", str(exc))]

    output = (result.stdout or "").strip()
    if result.returncode != 0 or not output:
        detail = (result.stderr or output or "Flatpak no devolvió información.").strip()
        return [_check("flatpak_permissions", "unknown",
                       "Flatpak no informó los permisos efectivos de Sober.",
                       "No se infiere un problema de GPU cuando esta consulta no está disponible.", detail)]

    # Flatpak emits key/value lists such as `devices=dri;` inside [Context].
    devices_match = re.search(r"(?m)^devices\s*=\s*([^\n]*)", output)
    sockets_match = re.search(r"(?m)^sockets\s*=\s*([^\n]*)", output)
    devices = [item.strip() for item in (devices_match.group(1) if devices_match else "").split(";") if item.strip()]
    sockets = [item.strip() for item in (sockets_match.group(1) if sockets_match else "").split(";") if item.strip()]
    if devices_match:
        dri = "dri" in devices
        status = "ok" if dri else "warning"
        message = "Sober tiene permiso Flatpak devices=dri." if dri else "Los permisos efectivos no muestran devices=dri para Sober."
        recommendation = None if dri else (
            "La ausencia de devices=dri puede limitar el acceso directo a GPU. Revisá el manifiesto y los permisos de Flatpak antes de cambiar nada; no se aplicó ninguna modificación."
        )
    else:
        status = "unknown"
        message = "Flatpak no publicó una entrada devices en los permisos efectivos."
        recommendation = "No se puede concluir si Sober tiene acceso directo a la GPU con esta salida."
    details = "devices=" + (", ".join(devices) if devices else "no informado")
    details += "; sockets=" + (", ".join(sockets) if sockets else "no informado")
    return [_check("flatpak_permissions", status, message, recommendation, details)]


def run_diagnostics(*, config_path: str | Path = CONFIG_PATH,
                    flatpak_path: str | None = None,
                    runner: Runner = subprocess.run) -> dict:
    """Collect local, read-only diagnostics. This function never repairs files."""
    checks: list[dict] = _display_diagnostics(runner=runner)
    checks.extend(_hardware_diagnostics(runner=runner))
    executable = flatpak_path or shutil.which("flatpak")
    if not executable:
        checks.append(_check("flatpak", "error", "Flatpak no está disponible en PATH.",
                             "Instalá Flatpak desde los repositorios de tu distribución."))
        installation = None
    else:
        try:
            version = runner([executable, "--version"], capture_output=True, text=True,
                             timeout=8, check=False)
            if version.returncode == 0:
                checks.append(_check("flatpak", "ok", "Flatpak está disponible.", details=(version.stdout or "").strip()))
            else:
                checks.append(_check("flatpak", "warning", "Flatpak respondió con un error.",
                                     "Revisá la instalación de Flatpak.", (version.stderr or version.stdout or "").strip()))
        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(_check("flatpak", "error", "No se pudo consultar Flatpak.", details=str(exc)))
        try:
            _, installation, message = detect_installation(flatpak_path=executable, runner=runner)
            if installation.installed:
                checks.append(_check("sober", "ok", f"Sober está instalado en ámbito {installation.scope}.",
                                     details=f"Versión: {installation.version or 'no informada'}"))
            else:
                checks.append(_check("sober", "warning", "No se detectó Sober en instalaciones user/system.",
                                     "Instalá Sober desde una fuente Flatpak confiable.", message or installation.error))
        except (OSError, subprocess.TimeoutExpired) as exc:
            installation = None
            checks.append(_check("sober", "unknown", "No se pudo completar la detección de Sober.", details=str(exc)))
        checks.extend(_flatpak_permission_diagnostics(executable, runner=runner))

    config = Path(config_path).expanduser()
    if config.is_file():
        try:
            data = load_config(config)
            flags = data.get("fflags", {})
            if isinstance(flags, dict):
                ignored = sorted(set(flags) - ROBLOX_LOCAL_ALLOWLIST)
                if ignored:
                    checks.append(_check("fflag_allowlist", "warning",
                        f"{len(ignored)} FastFlag(s) configurada(s) no están en la allowlist local publicada.",
                        "Roblox ignora las FastFlags locales que no están permitidas. No las borres automáticamente: podrían ser ajustes personales y se conservan hasta que autorices una limpieza.",
                        ", ".join(ignored)))
                else:
                    checks.append(_check("fflag_allowlist", "ok",
                        "Todas las FastFlags configuradas están en la allowlist local conocida.",
                        "La allowlist puede cambiar; este chequeo es una instantánea y no verifica el comportamiento dentro del juego."))
            settings_keys = {"graphics_optimization_mode", "enable_gamemode", "enable_hidpi", "use_opengl",
                "discord_rpc_enabled", "discord_rpc_show_join_button", "close_on_leave",
                "server_location_indicator_enabled", "enable_mobile_home_screen", "use_console_experience",
                "use_libsecret", "allow_gamepad_permission", "touch_mode"}
            settings = {key: value for key, value in data.items() if key in settings_keys}
            errors = validate_flags(flags) + validate_sober_settings(settings)
            if errors:
                checks.append(_check("config_validation", "warning", "La configuración contiene valores que no pasan la validación local.",
                                     "Revisá los errores antes de aplicar cambios.", "\n".join(errors)))
            else:
                checks.append(_check("config_validation", "ok", "La estructura y los valores reconocidos pasan la validación local."))
            if os.access(config, os.R_OK):
                checks.append(_check("config_read", "ok", "config.json es legible."))
            else:
                checks.append(_check("config_read", "error", "No hay permiso de lectura sobre config.json.",
                                     "Revisá permisos como usuario actual; no ejecutes Pichustrap con sudo."))
        except (OSError, ValueError) as exc:
            checks.append(_check("config_validation", "error", "No se pudo leer o analizar config.json.",
                                 "Conservá una copia antes de intentar cualquier reparación.", str(exc)))
    else:
        checks.append(_check("config_validation", "warning", "Todavía no existe config.json.",
                             "Sober puede crearla al iniciar por primera vez."))

    parent = config.parent
    if parent.exists() and os.access(parent, os.W_OK):
        checks.append(_check("config_permissions", "ok", "La carpeta de configuración permite escritura al usuario actual."))
    elif parent.exists():
        checks.append(_check("config_permissions", "error", "La carpeta de configuración no permite escritura.",
                             "Revisá el propietario y permisos de la carpeta."))
    else:
        checks.append(_check("config_permissions", "warning", "La carpeta de configuración todavía no existe.",
                             "Se creará cuando una función autorizada necesite escribir la configuración."))

    active = sober_processes()
    if active:
        checks.append(_check("processes", "warning", f"Se detectaron {len(active)} proceso(s) relacionados con Sober/Roblox.",
                             "Cerrá Sober normalmente antes de modificar config.json.",
                             "\n".join(f"PID {pid}: {command}" for pid, command in active)))
    else:
        checks.append(_check("processes", "ok", "No se detectaron procesos Sober/Roblox por /proc."))

    gamemode = shutil.which("gamemoderun")
    checks.append(_check("gamemode", "ok" if gamemode else "warning",
                         "GameMode está disponible." if gamemode else "GameMode no está instalado o no está en PATH.",
                         None if gamemode else "Es opcional; Pichustrap no lo instalará ni activará automáticamente."))

    counts = {status: sum(1 for item in checks if item["status"] == status)
              for status in ("ok", "warning", "error", "unknown")}
    return {"application_id": APP_ID, "config_path": str(config), "read_only": True,
            "checks": checks, "summary": counts}
