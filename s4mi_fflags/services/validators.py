import json
from pathlib import Path
from ..core import validate_flags, validate_sober_settings, parse_json_object_text

MAX_CONFIG_TEXT_BYTES = 16 * 1024 * 1024

def validate_config_text(raw: str) -> tuple[dict, list[str]]:
    try:
        data = parse_json_object_text(raw, max_bytes=MAX_CONFIG_TEXT_BYTES)
    except ValueError as exc:
        return {}, [str(exc)]
    flags=data.get("fflags",{})
    if not isinstance(flags,dict):
        return data,["fflags debe ser un objeto."]
    settings={k:v for k,v in data.items() if k!="fflags" and k in {"graphics_optimization_mode","enable_gamemode","enable_hidpi","use_opengl","discord_rpc_enabled","discord_rpc_show_join_button","close_on_leave","server_location_indicator_enabled","enable_mobile_home_screen","use_console_experience","use_libsecret","allow_gamepad_permission","touch_mode"}}
    return data, validate_flags(flags)+validate_sober_settings(settings)

def safe_export(data: dict, target: str | Path):
    path=Path(target).expanduser()
    if path.suffix.lower()!=".json": raise ValueError("El perfil debe exportarse como .json")
    if path.is_symlink(): raise ValueError("No se exportará sobre un enlace simbólico.")
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.parent.is_symlink(): raise ValueError("El directorio de exportación no puede ser un enlace simbólico.")
    tmp=path.with_name(f".{path.name}.tmp")
    if tmp.exists() or tmp.is_symlink(): raise FileExistsError("Ya existe un archivo temporal de exportación; no se sobrescribirá.")
    try:
        with tmp.open("x", encoding="utf-8") as stream:
            json.dump(data,stream,ensure_ascii=False,indent=2,allow_nan=False)
            stream.write("\n"); stream.flush()
        tmp.replace(path)
    except Exception:
        try: tmp.unlink()
        except FileNotFoundError: pass
        raise
    return path
