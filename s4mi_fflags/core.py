from __future__ import annotations
import json, os, shutil, tempfile, math, re, fcntl
from pathlib import Path
from datetime import datetime
from contextlib import contextmanager
from typing import Any

APP_ID = "org.vinegarhq.Sober"
FPS_TARGET_FLAG = "DFIntTaskSchedulerTargetFps"
# Flags owned by built-in graphics presets. They are replaced/removed when
# switching built-in profiles so an old preset cannot silently remain active.
PROFILE_MANAGED_FFLAGS = frozenset({
    "DFFlagTextureQualityOverrideEnabled", "DFIntTextureQualityOverride",
    "FIntFRMMinGrassDistance", "FIntFRMMaxGrassDistance",
    "FIntDebugForceMSAASamples", "DFIntDebugFRMQualityLevelOverride",
})
DEFAULT_CONFIG = Path.home()/".var/app"/APP_ID/"config/sober/config.json"
CONFIG_PATH = Path(os.environ.get("SOBER_CONFIG", str(DEFAULT_CONFIG))).expanduser()

# Known Fast Flag types are used for additional type/range checks only.
# Unknown FFlags are accepted when they use a recognized Roblox flag prefix.
FLAG_SCHEMA = {
    "DFIntCSGLevelOfDetailSwitchingDistance": int,
    "DFIntCSGLevelOfDetailSwitchingDistanceL12": int,
    "DFIntCSGLevelOfDetailSwitchingDistanceL23": int,
    "DFIntCSGLevelOfDetailSwitchingDistanceL34": int,
    "FFlagHandleAltEnterFullscreenManually": bool,
    "DFFlagTextureQualityOverrideEnabled": bool,
    "DFIntTextureQualityOverride": int,
    "FIntDebugForceMSAASamples": int,
    "DFFlagDisableDPIScale": bool,
    "FFlagDebugGraphicsPreferD3D11": bool,
    "FFlagDebugSkyGray": bool,
    "DFFlagDebugPauseVoxelizer": bool,
    "DFIntDebugFRMQualityLevelOverride": int,
    "FIntFRMMaxGrassDistance": int,
    "FIntFRMMinGrassDistance": int,
    "FFlagDebugGraphicsPreferVulkan": bool,
    "FFlagDebugGraphicsPreferOpenGL": bool,
    "FIntGrassMovementReducedMotionFactor": int,
}
# FFlags are intentionally not restricted to a local allowlist or vendor prefix.
# The editor accepts any simple JSON object key; Roblox/Sober decide whether it is
# recognized. Known flags retain type/range checks where their schema is reliable.
_FLAG_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Conservative built-in presets. They reuse only settings/FFlags already
# understood by the local validator; no undocumented flags are introduced.
PROFILES = {
    "low": {"id": "low", "name": "LOW", "label": "LOW — reduced graphics load",
        "description": "Reduce selected graphics costs on constrained hardware.", "version": 1, "modified_at": "2026-12-09",
        "settings": {"graphics_optimization_mode": "performance", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 1,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 0, "FIntDebugForceMSAASamples": 1}},
    "balanced": {"id": "balanced", "name": "BALANCED", "label": "BALANCED — quality and performance",
        "description": "General-purpose starting point with moderate visual settings.", "version": 1, "modified_at": "2026-12-09",
        "settings": {"graphics_optimization_mode": "balanced", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 2,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 100, "FIntDebugForceMSAASamples": 1}},
    "extreme": {"id": "extreme", "name": "EXTREME", "label": "EXTREME — minimum visual overhead",
        "description": "Prioritize lower visual overhead; image quality may be reduced.", "version": 1, "modified_at": "2026-12-09",
        "settings": {"graphics_optimization_mode": "performance", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 0,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 0, "FIntDebugForceMSAASamples": 1}},
    "competitive": {"id": "competitive", "name": "COMPETITIVE", "label": "COMPETITIVE — reduced visual overhead",
        "description": "A low-visual-overhead preset for users who prefer a less decorative presentation. It does not guarantee lower latency or higher FPS.", "version": 1, "modified_at": "2026-12-09",
        "settings": {"graphics_optimization_mode": "performance", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 1,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 0, "FIntDebugForceMSAASamples": 1}},
    "visual": {"id": "visual", "name": "VISUAL", "label": "VISUAL — prioritize image quality",
        "description": "Use Sober's quality graphics mode and higher local texture/MSAA values where accepted.", "version": 1, "modified_at": "2026-12-09",
        "settings": {"graphics_optimization_mode": "quality", "enable_hidpi": True, "enable_gamemode": False},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 3,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 100, "FIntDebugForceMSAASamples": 4}},
    "potato_pc": {"id": "potato_pc", "name": "POTATO PC", "label": "POTATO PC — minimal graphics",
        "description": "Most conservative built-in graphics preset for very constrained systems; visual quality is intentionally sacrificed.", "version": 1, "modified_at": "2026-12-09",
        "settings": {"graphics_optimization_mode": "performance", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 0,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 0, "FIntDebugForceMSAASamples": 1}},
    "max_fps_extreme": {"id": "max_fps_extreme", "name": "MAX FPS EXTREME", "label": "MAX FPS EXTREME — most aggressive supported graphics preset",
        "description": "Applies the lowest supported local graphics workload. It does not force a graphics backend, FPS cap, VSync change, or system-wide tweak.", "version": 1, "modified_at": "2026-12-11",
        "settings": {"graphics_optimization_mode": "performance", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 0,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 0,
            "FIntDebugForceMSAASamples": 1, "DFIntDebugFRMQualityLevelOverride": 0}},
    "max_fps": {"id": "max_fps", "name": "MAX FPS", "label": "MAX FPS — minimum render workload",
        "description": "Most aggressive supported graphics preset: Sober performance mode, GameMode enabled, HiDPI disabled, minimum texture quality, grass distance zero, MSAA 1x and graphics quality level 1. Does not change VSync, the selected Vulkan/OpenGL backend, or any explicit FPS limiter choice. Image quality is intentionally sacrificed; Roblox may ignore flags outside its current allowlist.", "version": 2, "modified_at": "2026-12-11",
        "settings": {"graphics_optimization_mode": "performance", "enable_hidpi": False, "enable_gamemode": True},
        "fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 0,
            "FIntFRMMinGrassDistance": 0, "FIntFRMMaxGrassDistance": 0,
            "FIntDebugForceMSAASamples": 1, "DFIntDebugFRMQualityLevelOverride": 1}},
    "custom": {"id": "custom", "name": "CUSTOM", "label": "CUSTOM — user-defined settings",
        "description": "A user-defined profile. Edit its settings and FFlags before applying.", "version": 1, "modified_at": "2026-12-09",
        "settings": {}, "fflags": {}},
}
# Backwards-compatible aliases from previous releases.
PROFILE_ALIASES = {
    "ultra_low": "low", "performance": "low", "celeron": "low", "potato": "low",
    "quality": "balanced", "potato-pc": "potato_pc", "potato pc": "potato_pc",
}


def _canonical_profile(name: str) -> str:
    canonical = PROFILE_ALIASES.get(name, name)
    if canonical not in PROFILES:
        raise ValueError(f"Perfil inexistente: {name}")
    return canonical


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON contiene una clave duplicada: {key!r}")
        result[key] = value
    return result


def parse_json_object_text(raw: str, *, max_bytes: int = 16 * 1024 * 1024) -> dict:
    """Parse a bounded JSON object, rejecting duplicate keys and non-finite numbers."""
    if not isinstance(raw, str):
        raise ValueError("El contenido JSON debe ser texto UTF-8.")
    if len(raw.encode("utf-8")) > max_bytes:
        raise ValueError(f"El JSON supera el límite de {max_bytes // (1024 * 1024)} MiB.")
    def reject_constant(value):
        raise ValueError(f"Constante JSON no válida: {value}")
    try:
        data = json.loads(raw, object_pairs_hook=_unique_json_object, parse_constant=reject_constant)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido línea {exc.lineno}, columna {exc.colno}: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError("La raíz debe ser un objeto JSON.")
    return data


def classify_flags(flags: dict) -> dict[str, str]:
    """Classify local schema knowledge without claiming Roblox runtime support."""
    if not isinstance(flags, dict):
        raise ValueError("fflags debe ser un objeto JSON.")
    return {key: ("schema_known" if key in FLAG_SCHEMA else "unverified") for key in flags}


def load_config(path=CONFIG_PATH):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("La configuración de Sober no puede ser un enlace simbólico.")
    if not path.exists(): return {}
    if not path.is_file():
        raise ValueError("La configuración de Sober no es un archivo regular.")
    try:
        with path.open("rb") as stream:
            raw_bytes = stream.read(16 * 1024 * 1024 + 1)
    except OSError as exc:
        raise ValueError(f"No se pudo leer la configuración: {exc}") from exc
    if len(raw_bytes) > 16 * 1024 * 1024:
        raise ValueError("La configuración de Sober supera 16 MiB.")
    try:
        raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("La configuración de Sober no es UTF-8 válido.") from exc
    # Sober prepends a human-readable // comment header to config.json.
    # Ignore only leading blank/comment lines; keep validating the JSON body.
    lines = raw.splitlines()
    first_json_line = 0
    while first_json_line < len(lines):
        line = lines[first_json_line].strip()
        if line and not line.startswith("//"):
            break
        first_json_line += 1
    json_text = "\n".join(lines[first_json_line:])
    try:
        return parse_json_object_text(json_text)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc


def validate_flags(flags):
    """Validate FFlag structure without enforcing a Roblox allowlist.

    Known flags receive their known type/range checks. Unknown flags are
    accepted when their names use a recognized Roblox FFlag prefix and their
    values are JSON scalars. Roblox/Sober may ignore unsupported flags.
    """
    errors=[]
    if not isinstance(flags,dict):
        return ["fflags debe ser un objeto JSON."]
    for key, value in flags.items():
        if not isinstance(key, str) or not _FLAG_NAME_RE.fullmatch(key):
            errors.append(f"{key}: nombre inválido; usá letras, números o guion bajo y no comiences con un número.")
            continue
        known_type=FLAG_SCHEMA.get(key)
        if known_type is not None:
            if known_type is bool and type(value) is not bool:
                errors.append(f"{key}: debe ser true/false.")
            elif known_type is int and type(value) is not int:
                errors.append(f"{key}: debe ser entero.")
        elif not (type(value) in (bool, int, str) or
                  (type(value) is float and math.isfinite(value))):
            errors.append(f"{key}: el valor debe ser booleano, número finito o texto.")
    for key in ("DFIntCSGLevelOfDetailSwitchingDistance", "DFIntCSGLevelOfDetailSwitchingDistanceL12",
                "DFIntCSGLevelOfDetailSwitchingDistanceL23", "DFIntCSGLevelOfDetailSwitchingDistanceL34",
                "FIntFRMMaxGrassDistance", "FIntFRMMinGrassDistance"):
        if key in flags and type(flags[key]) is int and not 0 <= flags[key] <= 1000:
            errors.append(f"{key}: el rango local recomendado es 0–1000.")
    if "DFIntTextureQualityOverride" in flags and type(flags["DFIntTextureQualityOverride"]) is int and flags["DFIntTextureQualityOverride"] not in range(4):
        errors.append("DFIntTextureQualityOverride: rango local recomendado 0–3; 0 es último recurso para VRAM.")
    if "FIntDebugForceMSAASamples" in flags and type(flags["FIntDebugForceMSAASamples"]) is int and flags["FIntDebugForceMSAASamples"] not in (1,2,4):
        errors.append("FIntDebugForceMSAASamples: Pichustrap admite 1, 2 o 4.")
    if "DFIntDebugFRMQualityLevelOverride" in flags and type(flags["DFIntDebugFRMQualityLevelOverride"]) is int and flags["DFIntDebugFRMQualityLevelOverride"] not in range(0,22):
        errors.append("DFIntDebugFRMQualityLevelOverride: rango local 0–21.")
    return errors


def validate_sober_settings(settings):
    if not isinstance(settings, dict): return ["La configuración nativa debe ser un objeto."]
    errors=[]
    allowed={"graphics_optimization_mode": str, "enable_gamemode": bool, "enable_hidpi": bool,
             "use_opengl": bool, "discord_rpc_enabled": bool, "discord_rpc_show_join_button": bool,
             "close_on_leave": bool, "server_location_indicator_enabled": bool,
             "enable_mobile_home_screen": bool, "use_console_experience": bool,
             "use_libsecret": bool, "allow_gamepad_permission": bool, "touch_mode": str}
    for key,value in settings.items():
        typ=allowed.get(key)
        if typ is None: errors.append(f"Opción Sober no reconocida por el validador: {key}")
        elif not isinstance(value,typ) or (typ is bool and type(value) is not bool): errors.append(f"{key}: tipo inválido")
    if settings.get("graphics_optimization_mode") not in (None,"quality","balanced","performance"):
        errors.append("graphics_optimization_mode debe ser quality, balanced o performance")
    if settings.get("touch_mode") not in (None,"off","on","fake-off"):
        errors.append("touch_mode debe ser off, on o fake-off")
    return errors


def backup_dir(path=CONFIG_PATH): return Path(path).parent/"s4mi-backups"

def list_backups(path=CONFIG_PATH):
    d=backup_dir(path)
    if d.is_symlink() or not d.is_dir():
        return []
    items = []
    for item in d.glob("config-*.json"):
        try:
            if item.is_symlink() or not item.is_file():
                continue
            items.append((item.stat().st_mtime, item))
        except OSError:
            continue
    return [item for _, item in sorted(items, key=lambda pair: pair[0], reverse=True)]

def prune_backups(path=CONFIG_PATH, keep=3):
    """Delete only older managed config backups, retaining the newest `keep` copies."""
    if not isinstance(keep, int) or isinstance(keep, bool) or keep < 1:
        raise ValueError("Debe conservarse al menos un backup.")
    directory = backup_dir(path)
    if directory.is_symlink():
        raise ValueError("La carpeta de respaldos es un enlace simbólico; no se modificará.")
    if not directory.exists():
        return []
    if not directory.is_dir():
        raise ValueError("La ruta de respaldos no es una carpeta.")
    backups = list_backups(path)
    removed = []
    # list_backups returns newest first and filters symlinks/non-regular files.
    for item in backups[keep:]:
        try:
            item.unlink()
            removed.append(item)
        except OSError:
            continue
    return removed


def create_backup(path=CONFIG_PATH):
    path=Path(path)
    if path.is_symlink():
        raise ValueError("La configuración es un enlace simbólico; no se creará un respaldo ambiguo.")
    if not path.exists(): return None
    if not path.is_file():
        raise ValueError("La configuración no es un archivo regular.")
    d=backup_dir(path)
    if d.is_symlink():
        raise ValueError("La carpeta de respaldos no puede ser un enlace simbólico.")
    d.mkdir(parents=True,exist_ok=True)
    target=d/f"config-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.json"
    fd,tmp=tempfile.mkstemp(prefix=".backup-",suffix=".tmp",dir=d)
    try:
        with os.fdopen(fd,"wb") as stream, path.open("rb") as source:
            shutil.copyfileobj(source,stream)
            stream.flush(); os.fsync(stream.fileno())
        shutil.copystat(path,tmp,follow_symlinks=False)
        # Atomic publication without replacing a pre-existing backup.
        os.link(tmp,target)
        os.unlink(tmp)
    except Exception:
        try: os.unlink(tmp)
        except FileNotFoundError: pass
        raise
    return target

@contextmanager
def config_file_lock(path=CONFIG_PATH):
    """Serialize Pichustrap read/modify/write transactions for one Sober config."""
    path = Path(path)
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("No se bloqueará una ruta de configuración con enlaces simbólicos.")
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(f".{path.name}.pichustrap.lock")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def atomic_write(path,data):
    path=Path(path)
    if path.parent.is_symlink():
        raise ValueError("El directorio de configuración no puede ser un enlace simbólico.")
    if path.is_symlink():
        raise ValueError("No se escribirá sobre una ruta de configuración que sea un enlace simbólico.")
    if path.exists() and not path.is_file():
        raise ValueError("La ruta de configuración existente no es un archivo regular.")
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".s4mi-",suffix=".tmp",dir=path.parent)
    try:
        if path.exists():
            try: os.fchmod(fd, path.stat().st_mode & 0o777)
            except OSError: pass
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    except Exception:
        try: os.unlink(tmp)
        except FileNotFoundError: pass
        raise

def _apply_profile_unlocked(name,path=CONFIG_PATH,dry_run=False):
    # Import lazily to keep the profile service free to reuse core validators.
    from .services.profile_manager import get_profile, set_last_selected_profile
    profile = get_profile(name)
    canonical = profile["id"]
    if canonical == "custom":
        raise ValueError("CUSTOM es una plantilla vacía. Creá un perfil personalizado o duplicá uno integrado antes de aplicarlo.")
    # FPS is intentionally controlled only by the dedicated FPS Limiter UI.
    # Older/imported custom profiles may contain this key; do not let applying
    # a graphics preset silently impose or change an FPS cap.
    flags = {key: value for key, value in profile["fflags"].items() if key != FPS_TARGET_FLAG}
    settings = profile["settings"]
    errors = validate_flags(flags) + validate_sober_settings(settings)
    if errors:
        raise ValueError("\n".join(errors))
    current = load_config(path)
    oldflags = current.get("fflags", {})
    if not isinstance(oldflags, dict):
        raise ValueError("La propiedad fflags existente no es un objeto JSON. No se modificó el archivo.")
    merged = dict(current)
    merged_flags = dict(oldflags)
    # Built-in presets own a small, documented graphics-flag namespace. Clear
    # stale preset values first (not arbitrary user flags), then apply the target.
    if profile.get("is_builtin"):
        for key in PROFILE_MANAGED_FFLAGS:
            merged_flags.pop(key, None)
    merged_flags.update(flags)
    merged["fflags"] = merged_flags
    merged.update(settings)
    result = {"profile": canonical, "canonical_profile": canonical,
        "requested_profile": name, "label": profile["label"], "path": str(path),
        "flags": list(flags), "settings": settings, "dry_run": dry_run, "backup": None,
        "profile_version": profile.get("version", 1)}
    if not dry_run:
        result["backup"] = str(create_backup(path)) if Path(path).exists() else None
        atomic_write(path, merged)
        set_last_selected_profile(canonical)
    return result

def apply_profile(name, path=CONFIG_PATH, dry_run=False):
    if dry_run:
        return _apply_profile_unlocked(name, path, dry_run=True)
    with config_file_lock(path):
        return _apply_profile_unlocked(name, path, dry_run=False)


def _apply_custom_unlocked(flags, settings=None, path=CONFIG_PATH, dry_run=False):
    settings=settings or {}
    errors=validate_flags(flags)+validate_sober_settings(settings)
    if errors: raise ValueError("\n".join(errors))
    current=load_config(path); oldflags=current.get("fflags",{})
    if not isinstance(oldflags,dict): raise ValueError("La propiedad fflags existente no es un objeto JSON.")
    merged=dict(current); merged["fflags"]={**oldflags,**flags}; merged.update(settings)
    result={"profile":"custom","flags":list(flags),"settings":settings,"dry_run":dry_run,"backup":None,"path":str(path)}
    if not dry_run:
        result["backup"]=str(create_backup(path)) if Path(path).exists() else None
        atomic_write(path,merged)
    return result

def apply_custom(flags, settings=None, path=CONFIG_PATH, dry_run=False):
    if dry_run:
        return _apply_custom_unlocked(flags, settings, path, dry_run=True)
    with config_file_lock(path):
        return _apply_custom_unlocked(flags, settings, path, dry_run=False)


def audit(path=CONFIG_PATH):
    data=load_config(path); flags=data.get("fflags",{})
    if not isinstance(flags,dict): return {"path":str(path),"known":[],"unknown":[],"errors":["fflags no es objeto"]}
    known=[k for k in flags if k in FLAG_SCHEMA]; unknown=[k for k in flags if k not in FLAG_SCHEMA]
    return {"path":str(path),"known":known,"custom":unknown,"unknown":unknown,
            "errors":validate_flags(flags)}

def verify_backup(source, path=CONFIG_PATH):
    """Validate a managed backup without modifying the active configuration."""
    source = Path(source)
    folder = backup_dir(path)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("La carpeta de respaldos no existe o no es segura.")
    expected = folder.resolve()
    if source.is_symlink() or not source.is_file() or source.resolve().parent != expected:
        raise ValueError("Elegí un respaldo regular dentro de s4mi-backups.")
    info = source.stat(follow_symlinks=False)
    if not __import__("stat").S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("El respaldo no es un archivo regular independiente.")
    if info.st_size > 16 * 1024 * 1024:
        raise ValueError("El respaldo supera el límite de 16 MiB.")
    raw = source.read_bytes()
    try:
        data = parse_json_object_text(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"Respaldo inválido: {exc}") from exc
    if not isinstance(data.get("fflags", {}), dict):
        raise ValueError("El respaldo contiene fflags que no es un objeto.")
    import hashlib
    return {"valid": True, "sha256": hashlib.sha256(raw).hexdigest(),
            "size": len(raw), "modified": info.st_mtime, "path": str(source)}

def restore_backup(source,path=CONFIG_PATH):
    source=Path(source)
    with config_file_lock(path):
        backup_folder=backup_dir(path)
        if backup_folder.is_symlink():
            raise ValueError("La carpeta de respaldos no puede ser un enlace simbólico.")
        expected=backup_folder.resolve()
        if source.is_symlink() or not source.is_file() or source.resolve().parent != expected:
            raise ValueError("Elegí un respaldo dentro de la carpeta s4mi-backups.")
        verify_backup(source, path)
        try:
            raw = source.read_text(encoding="utf-8")
            data = parse_json_object_text(raw)
        except (OSError, ValueError) as exc:
            raise ValueError(f"El respaldo contiene JSON inválido o no legible: {exc}") from exc
        if not isinstance(data.get("fflags",{}),dict):
            raise ValueError("El respaldo contiene fflags que no es un objeto.")
        create_backup(path); atomic_write(path,data)
        return source

def compare_with_profile(name,path=CONFIG_PATH):
    from .services.profile_manager import get_profile
    target = get_profile(name)
    current = load_config(path)
    rows = []
    current_flags = current.get("fflags", {})
    if not isinstance(current_flags, dict):
        raise ValueError("fflags actual no es un objeto")
    if target.get("is_builtin"):
        for key in sorted(PROFILE_MANAGED_FFLAGS - set(target["fflags"])):
            if key in current_flags:
                rows.append((f"fflags.{key}", current_flags[key], "(se quitará: perfil anterior)"))
    for key, value in target["fflags"].items():
        if key == FPS_TARGET_FLAG:
            continue
        if current_flags.get(key) != value:
            rows.append((f"fflags.{key}", current_flags.get(key, "(sin definir)"), value))
    for key, value in target["settings"].items():
        if current.get(key) != value:
            rows.append((key, current.get(key, "(sin definir)"), value))
    return rows

def sober_processes():
    proc=Path("/proc"); found=[]
    if not proc.exists(): return found
    for p in proc.iterdir():
        if not p.name.isdigit(): continue
        try:
            cmd=(p/"cmdline").read_bytes().replace(b"\0",b" ").decode(errors="ignore").strip()
            if "sober" in cmd.lower() or "roblox" in cmd.lower(): found.append((int(p.name),cmd[:180]))
        except (OSError,ProcessLookupError): pass
    return found
