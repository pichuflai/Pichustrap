from __future__ import annotations
import shutil, subprocess
from pathlib import Path
from ..core import CONFIG_PATH, load_config, atomic_write, create_backup, validate_sober_settings, config_file_lock

APP_ID = "org.vinegarhq.Sober"
CONFIG = CONFIG_PATH

def detect() -> dict:
    flatpak = shutil.which("flatpak")
    result = {"flatpak_available": bool(flatpak), "sober_installed": False,
              "config_exists": CONFIG.is_file(), "config_path": str(CONFIG),
              "package_id": APP_ID, "version": None, "error": None}
    if flatpak:
        try:
            p = subprocess.run([flatpak, "info", APP_ID], capture_output=True, text=True, timeout=8, check=False)
            result["sober_installed"] = p.returncode == 0
            if p.returncode == 0:
                result["version"] = next((line.split(":",1)[1].strip() for line in p.stdout.splitlines() if line.lower().startswith("version:")), None)
        except (OSError, subprocess.TimeoutExpired) as exc: result["error"] = str(exc)
    return result

def apply_settings(settings: dict, *, confirmed: bool = False, path=CONFIG):
    errors=validate_sober_settings(settings)
    if errors: raise ValueError("\n".join(errors))
    if not confirmed: raise PermissionError("La escritura requiere confirmación explícita.")
    with config_file_lock(path):
        current=load_config(path)
        merged=dict(current); merged.update(settings)
        backup=create_backup(path) if Path(path).exists() else None
        atomic_write(path,merged)
    return {"path":str(path),"backup":str(backup) if backup else None,"settings":settings}

def install_from_flathub(*, confirmed: bool = False) -> subprocess.CompletedProcess:
    if not confirmed: raise PermissionError("La instalación requiere confirmación explícita del usuario.")
    flatpak = shutil.which("flatpak")
    if not flatpak: raise RuntimeError("Flatpak no está instalado. Instalalo desde los repositorios de tu distribución.")
    return subprocess.run([flatpak, "install", "--user", "--noninteractive", "flathub", APP_ID],
                          text=True, capture_output=True, timeout=900, check=False)


def launch_sober(*, flatpak_path: str | None = None):
    """Launch Sober through the single scope-aware, duplicate-safe launcher."""
    # Keep the legacy service API, but do not maintain a second launch path:
    # the shared launcher checks user/system installation scope and running
    # instances before starting Sober.
    from .launcher import launch
    return launch(flatpak_path=flatpak_path)
