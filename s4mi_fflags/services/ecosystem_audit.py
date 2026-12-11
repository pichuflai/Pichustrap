"""Read-only audit of the PICHUSTRAP installation and runtime prerequisites.

This checks presence, file type, conservative size bounds, permissions and
optional Python dependencies. It is not a cryptographic integrity verifier:
without a separately published signed file manifest, hashes cannot prove that
an installed file is authentic.
"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
from pathlib import Path
from typing import Any

MAX_COMPONENT_BYTES = 32 * 1024 * 1024
REQUIRED_COMPONENTS = (
    "app.py",
    "s4mi_fflags/__init__.py",
    "s4mi_fflags/core.py",
    "s4mi_fflags/gui.py",
    "s4mi_fflags/services/launcher.py",
    "s4mi_fflags/services/sober_doctor.py",
    "profiles/balanced.json",
    "profiles/extreme.json",
    "README.md",
    "LICENSE",
)
OPTIONAL_MODULES = {
    "Pillow": "PIL",
    "cryptography (firmas Ed25519)": "cryptography",
}


def _item(key: str, status: str, message: str, details: str | None = None) -> dict[str, Any]:
    return {"key": key, "status": status, "message": message, "details": details}


def audit_installation(root: str | Path | None = None,
                       config_path: str | Path | None = None) -> dict[str, Any]:
    """Inspect a project tree without writing, importing project modules or executing files."""
    base = Path(root).expanduser() if root is not None else Path(__file__).resolve().parents[2]
    checks: list[dict[str, Any]] = []
    try:
        base_lstat = base.lstat()
    except OSError as exc:
        checks.append(_item("project_root", "error", "No se puede acceder a la carpeta del proyecto.", str(exc)))
        return _result(base, checks)

    if stat.S_ISLNK(base_lstat.st_mode) or not stat.S_ISDIR(base_lstat.st_mode):
        checks.append(_item("project_root", "error", "La ruta del proyecto no es una carpeta real o es un enlace simbólico."))
        return _result(base, checks)
    checks.append(_item("project_root", "ok", "Carpeta raíz accesible y sin enlace simbólico."))

    missing: list[str] = []
    unsafe: list[str] = []
    for relative in REQUIRED_COMPONENTS:
        path = base / relative
        try:
            info = path.lstat()
        except FileNotFoundError:
            missing.append(relative)
            continue
        except OSError as exc:
            unsafe.append(f"{relative}: {exc}")
            continue
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            unsafe.append(f"{relative}: no es un archivo regular o es un enlace simbólico")
        elif info.st_size > MAX_COMPONENT_BYTES:
            unsafe.append(f"{relative}: supera {MAX_COMPONENT_BYTES // (1024 * 1024)} MiB")
    if missing:
        checks.append(_item("required_components", "error", f"Faltan {len(missing)} componentes obligatorios.", ", ".join(missing)))
    elif unsafe:
        checks.append(_item("required_components", "error", "Hay componentes con tipo o tamaño inesperado.", "; ".join(unsafe)))
    else:
        checks.append(_item("required_components", "ok", f"Los {len(REQUIRED_COMPONENTS)} componentes obligatorios están presentes."))

    try:
        mode = stat.S_IMODE(base_lstat.st_mode)
        if mode & stat.S_IWOTH:
            checks.append(_item("root_permissions", "warning", "La carpeta del proyecto permite escritura a cualquier usuario.", oct(mode)))
        else:
            checks.append(_item("root_permissions", "ok", "La carpeta del proyecto no es escribible por cualquier usuario.", oct(mode)))
    except OSError as exc:
        checks.append(_item("root_permissions", "unknown", "No se pudieron revisar los permisos de la carpeta.", str(exc)))

    dependency_missing = []
    for label, module in OPTIONAL_MODULES.items():
        try:
            available = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            available = False
        if not available:
            dependency_missing.append(label)
    if dependency_missing:
        checks.append(_item("optional_dependencies", "warning", "Faltan dependencias opcionales.", ", ".join(dependency_missing)))
    else:
        checks.append(_item("optional_dependencies", "ok", "Dependencias opcionales detectadas."))

    if config_path is not None:
        config = Path(config_path).expanduser()
        try:
            info = config.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                checks.append(_item("sober_config", "error", "La configuración no es un archivo regular o es un enlace simbólico."))
            elif info.st_size > 2 * 1024 * 1024:
                checks.append(_item("sober_config", "error", "La configuración supera el límite de 2 MiB."))
            else:
                from .validators import validate_config_text
                document, errors = validate_config_text(config.read_text(encoding="utf-8"))
                if errors:
                    checks.append(_item("sober_config", "error", "La configuración de Sober contiene errores.", "; ".join(errors[:20])))
                else:
                    checks.append(_item("sober_config", "ok", "La configuración de Sober se pudo validar."))
        except FileNotFoundError:
            checks.append(_item("sober_config", "unknown", "Todavía no existe una configuración de Sober en la ruta indicada."))
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
            checks.append(_item("sober_config", "error", "No se pudo validar la configuración de Sober.", str(exc)))

    return _result(base, checks)


def _result(root: Path, checks: list[dict[str, Any]]) -> dict[str, Any]:
    summary = {status: sum(1 for check in checks if check["status"] == status)
               for status in ("ok", "warning", "error", "unknown")}
    return {"root": str(root), "read_only": True, "checks": checks, "summary": summary,
            "authenticity_verified": False,
            "limitation": "La presencia y los permisos no prueban autenticidad criptográfica; se necesita un manifiesto de archivos firmado y una clave de confianza independiente."}
