"""Per-application Mesa presentation overrides for Sober Flatpak."""
from __future__ import annotations
import shutil
import subprocess

APP_ID = "org.vinegarhq.Sober"
MANAGED_VARS = ("vblank_mode", "MESA_VK_WSI_PRESENT_MODE")


def _flatpak() -> str:
    exe = shutil.which("flatpak")
    if not exe:
        raise RuntimeError("Flatpak no está instalado o no está en PATH.")
    return exe


def _run(args, runner=subprocess.run):
    result = runner(args, capture_output=True, text=True, timeout=20, check=False)
    if result.returncode:
        detail = (result.stderr or result.stdout or "Flatpak devolvió un error.").strip()
        raise RuntimeError(detail)
    return result


def disable_sober_vsync(*, runner=subprocess.run) -> str:
    """Set user-level Flatpak env overrides scoped only to Sober."""
    flatpak = _flatpak()
    info = runner([flatpak, "info", APP_ID], capture_output=True, text=True, timeout=20, check=False)
    if info.returncode:
        raise RuntimeError("No se encontró Sober instalado. No se modificó nada.")
    _run([flatpak, "override", "--user", "--env=vblank_mode=0",
          "--env=MESA_VK_WSI_PRESENT_MODE=immediate", APP_ID], runner)
    return ("Overrides aplicados únicamente a Sober. OpenGL: vblank_mode=0; "
            "Vulkan: presentación immediate (si el driver/backend lo admite). "
            "Cerrá Sober completamente y volvé a abrirlo. Puede aparecer tearing.")


def restore_sober_vsync(*, runner=subprocess.run) -> str:
    """Unset only the two environment variables managed by Pichustrap."""
    flatpak = _flatpak()
    _run([flatpak, "override", "--user", "--unset-env=vblank_mode",
          "--unset-env=MESA_VK_WSI_PRESENT_MODE", APP_ID], runner)
    return "Se quitaron los overrides de PICHUSTRAP. Sober vuelve al comportamiento predeterminado del driver/Mesa."
