"""Versioned built-in and user profile lifecycle for Pichustrap 4.0.

Built-in profiles are immutable. User profiles live in the XDG config directory
(or PICHUSTRAP_PROFILE_DIR for tests/portable installs). Importing a profile
never applies it to Sober; application is a separate, confirmed operation.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..core import PROFILES, PROFILE_ALIASES, validate_flags, validate_sober_settings

_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
PROFILE_SCHEMA_VERSION = 1
MAX_PROFILE_FILE_BYTES = 1024 * 1024
_ALLOWED_PROFILE_KEYS = frozenset({
    "schema_version", "id", "name", "label", "display_name", "description",
    "version", "created_at", "modified_at", "kind", "is_builtin", "settings", "fflags",
})


def _json_object_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON contiene una clave duplicada: {key!r}")
        result[key] = value
    return result


def _read_bounded_json(path: Path, *, limit: int = MAX_PROFILE_FILE_BYTES) -> Any:
    """Read a regular, non-symlink JSON file with a hard byte limit."""
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError("El origen debe ser un archivo regular, no un enlace simbólico.")
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
    except OSError as exc:
        raise ValueError(f"No se pudo leer el archivo: {exc}") from exc
    if len(raw) > limit:
        raise ValueError(f"El archivo debe ser regular y de hasta {limit // (1024 * 1024)} MiB.")
    try:
        def reject_constant(value):
            raise ValueError(f"Constante JSON no válida: {value}")
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_json_object_no_duplicates,
                          parse_constant=reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc


def _validate_profile_schema(profile: Any) -> list[str]:
    if not isinstance(profile, dict):
        return ["El perfil debe ser un objeto JSON."]
    unknown = sorted(set(profile) - _ALLOWED_PROFILE_KEYS)
    errors = [f"Campo de perfil desconocido: {key}" for key in unknown]
    schema_version = profile.get("schema_version", PROFILE_SCHEMA_VERSION)
    if type(schema_version) is not int or schema_version < 1:
        errors.append("schema_version debe ser un entero positivo.")
    elif schema_version > PROFILE_SCHEMA_VERSION:
        errors.append(f"Versión de esquema no compatible: {schema_version}.")
    return errors


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def profile_directory() -> Path:
    configured = os.environ.get("PICHUSTRAP_PROFILE_DIR")
    if configured:
        return Path(configured).expanduser()
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return xdg / "pichustrap" / "profiles"


def _state_path() -> Path:
    return profile_directory().parent / "profile_state.json"


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    if not slug or not slug[0].isalpha():
        slug = f"profile_{slug}" if slug else "profile"
    return slug[:48]


def _atomic_json(path: Path, payload: dict[str, Any], *, replace: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("No se escribirá a través de enlaces simbólicos.")
    fd, temporary = tempfile.mkstemp(prefix=".pichustrap-profile-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
            os.unlink(temporary)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def validate_profile(profile: Any) -> list[str]:
    if not isinstance(profile, dict):
        return ["El perfil debe ser un objeto JSON."]
    errors: list[str] = _validate_profile_schema(profile)
    name = profile.get("name") or profile.get("label") or profile.get("display_name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 64:
        errors.append("El nombre debe contener entre 1 y 64 caracteres.")
    description = profile.get("description", "")
    if not isinstance(description, str) or len(description) > 500:
        errors.append("La descripción debe ser texto de hasta 500 caracteres.")
    version = profile.get("version", 1)
    if type(version) is not int or version < 1:
        errors.append("La versión del perfil debe ser un entero positivo.")
    flags = profile.get("fflags", {})
    settings = profile.get("settings", {})
    errors.extend(validate_flags(flags))
    errors.extend(validate_sober_settings(settings))
    return errors


def _normalize_profile(profile: dict[str, Any], *, profile_id: str | None = None,
                       kind: str = "custom") -> dict[str, Any]:
    errors = validate_profile(profile)
    if errors:
        raise ValueError("\n".join(errors))
    name = str(profile.get("name") or profile.get("label")).strip()
    identifier = profile_id or profile.get("id") or _slug(name)
    if not isinstance(identifier, str) or not _ID_RE.fullmatch(identifier):
        raise ValueError("Identificador de perfil inválido.")
    now = _now()
    return {
        "schema_version": PROFILE_SCHEMA_VERSION,
        "id": identifier,
        "name": name,
        "label": str(profile.get("label") or name),
        "description": str(profile.get("description", "")),
        "version": int(profile.get("version", 1)),
        "created_at": str(profile.get("created_at") or now),
        "modified_at": now,
        "kind": kind,
        "settings": deepcopy(profile.get("settings", {})),
        "fflags": deepcopy(profile.get("fflags", {})),
    }


def _read_custom(path: Path) -> dict[str, Any]:
    data = _read_bounded_json(path)
    normalized = _normalize_profile(data, profile_id=path.stem)
    normalized["created_at"] = str(data.get("created_at") or normalized["created_at"])
    normalized["modified_at"] = str(data.get("modified_at") or normalized["modified_at"])
    return normalized


def list_profiles(*, include_custom: bool = True) -> list[dict[str, Any]]:
    items = []
    for identifier, profile in PROFILES.items():
        item = deepcopy(profile)
        item.update({"schema_version": PROFILE_SCHEMA_VERSION, "kind": "builtin",
                     "created_at": profile.get("modified_at"), "is_builtin": True})
        items.append(item)
    if include_custom:
        directory = profile_directory()
        if directory.is_symlink():
            return items
        if directory.is_dir():
            for path in sorted(directory.glob("*.json")):
                if path.is_symlink():
                    continue
                try:
                    item = _read_custom(path)
                except ValueError:
                    continue
                item["is_builtin"] = False
                items.append(item)
    return items


def get_profile(name_or_id: str) -> dict[str, Any]:
    if not isinstance(name_or_id, str) or not name_or_id.strip():
        raise ValueError("Indicá un perfil válido.")
    key = name_or_id.strip().lower()
    key = PROFILE_ALIASES.get(key, key)
    if key in PROFILES:
        item = deepcopy(PROFILES[key])
        item.update({"schema_version": PROFILE_SCHEMA_VERSION, "kind": "builtin", "is_builtin": True})
        return item
    directory = profile_directory()
    direct = directory / f"{key}.json"
    if not directory.is_symlink() and not direct.is_symlink() and direct.is_file():
        item = _read_custom(direct)
        item["is_builtin"] = False
        return item
    for item in list_profiles():
        if item["name"].strip().lower() == key or item["label"].strip().lower() == key:
            return item
    raise ValueError(f"Perfil inexistente: {name_or_id}")


def _write_custom(profile: dict[str, Any], *, replace: bool = False) -> dict[str, Any]:
    normalized = _normalize_profile(profile)
    if normalized["id"] in PROFILES:
        raise ValueError("No se puede reemplazar un perfil predeterminado.")
    _atomic_json(profile_directory() / f"{normalized['id']}.json", normalized, replace=replace)
    normalized["is_builtin"] = False
    return normalized


def create_profile(name: str, *, description: str = "", settings: dict | None = None,
                   fflags: dict | None = None, profile_id: str | None = None) -> dict[str, Any]:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("El nombre del perfil es obligatorio.")
    identifier = profile_id or _slug(name)
    if not _ID_RE.fullmatch(identifier) or identifier in PROFILES:
        raise ValueError("El identificador elegido no es válido o está reservado.")
    target = profile_directory() / f"{identifier}.json"
    if target.exists():
        raise FileExistsError(f"Ya existe un perfil con identificador '{identifier}'.")
    return _write_custom({"id": identifier, "name": name.strip(), "label": name.strip(),
        "description": description, "version": 1, "settings": settings or {}, "fflags": fflags or {}})


def duplicate_profile(name_or_id: str, new_name: str) -> dict[str, Any]:
    source = get_profile(name_or_id)
    return create_profile(new_name, description=source.get("description", ""),
                          settings=source["settings"], fflags=source["fflags"])


def update_profile(name_or_id: str, *, name: str | None = None, description: str | None = None,
                   settings: dict | None = None, fflags: dict | None = None) -> dict[str, Any]:
    profile = get_profile(name_or_id)
    if profile.get("is_builtin"):
        raise ValueError("Los perfiles predeterminados son de solo lectura. Duplicalo para personalizarlo.")
    if name is not None:
        profile["name"] = name.strip()
        profile["label"] = name.strip()
    if description is not None:
        profile["description"] = description
    if settings is not None:
        profile["settings"] = settings
    if fflags is not None:
        profile["fflags"] = fflags
    profile["version"] = int(profile.get("version", 1)) + 1
    return _write_custom(profile, replace=True)


def rename_profile(name_or_id: str, new_name: str) -> dict[str, Any]:
    if not isinstance(new_name, str) or not new_name.strip():
        raise ValueError("El nuevo nombre no puede estar vacío.")
    return update_profile(name_or_id, name=new_name.strip())


def delete_profile(name_or_id: str) -> bool:
    profile = get_profile(name_or_id)
    if profile.get("is_builtin"):
        raise ValueError("No se pueden eliminar perfiles predeterminados.")
    path = profile_directory() / f"{profile['id']}.json"
    path.unlink()
    if get_last_selected_profile() == profile["id"]:
        set_last_selected_profile("balanced")
    return True


def restore_default_profiles() -> list[str]:
    """Return built-in IDs; built-ins are code-defined and cannot be overwritten."""
    return list(PROFILES)


def set_last_selected_profile(name_or_id: str) -> str:
    profile = get_profile(name_or_id)
    identifier = profile["id"]
    if identifier == "custom":
        raise ValueError("CUSTOM es una plantilla, no un perfil seleccionable.")
    state_path = _state_path()
    try:
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    except (OSError, json.JSONDecodeError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    state["last_selected_profile"] = identifier
    _atomic_json(state_path, state)
    return identifier


def get_last_selected_profile(default: str = "balanced") -> str:
    state_path = _state_path()
    try:
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        candidate = state.get("last_selected_profile", default) if isinstance(state, dict) else default
        resolved = get_profile(candidate)["id"]
        return default if resolved == "custom" else resolved
    except (OSError, ValueError, json.JSONDecodeError):
        return default


def export_profile(name: str, destination: str | Path) -> Path:
    profile = get_profile(name)
    payload = {key: profile[key] for key in (
        "schema_version", "id", "label", "description", "version",
        "created_at", "modified_at", "settings", "fflags") if key in profile}
    # Keep the legacy export contract: `name` is the stable machine ID.
    payload["name"] = profile["id"]
    payload["display_name"] = profile["name"]
    target = Path(destination).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    _atomic_json(target, payload, replace=False)
    return target


def import_profile(source: str | Path) -> dict:
    path = Path(source).expanduser()
    data = _read_bounded_json(path)
    errors = validate_profile(data)
    if errors:
        raise ValueError("\n".join(errors))
    return data


def import_profile_to_library(source: str | Path, *, new_name: str | None = None) -> dict[str, Any]:
    data = import_profile(source)
    return create_profile(new_name or str(data.get("display_name") or data.get("label") or data.get("name") or "Imported profile"),
                          description=str(data.get("description", "")),
                          settings=data.get("settings", {}), fflags=data.get("fflags", {}))


def compare_profiles(first: str, second: str) -> list[tuple[str, Any, Any]]:
    """Return field-level differences between two built-in/custom profiles."""
    left = get_profile(first)
    right = get_profile(second)
    differences: list[tuple[str, Any, Any]] = []
    for section in ("settings", "fflags"):
        left_values = left.get(section, {})
        right_values = right.get(section, {})
        for key in sorted(set(left_values) | set(right_values)):
            old = left_values.get(key, "(sin definir)")
            new = right_values.get(key, "(sin definir)")
            if old != new:
                differences.append((f"{section}.{key}", old, new))
    return differences
