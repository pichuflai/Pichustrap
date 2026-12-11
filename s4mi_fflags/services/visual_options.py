"""Reversible, opt-in visual options stored in Sober's own config."""
from __future__ import annotations

import json
from pathlib import Path

from ..core import CONFIG_PATH, atomic_write, config_file_lock, create_backup, load_config

FLAG = "FFlagDebugSkyGray"


def set_gray_sky(enabled: bool, path: str | Path = CONFIG_PATH) -> dict:
    """Enable gray sky and restore the exact previous flag state on disable.

    A sidecar stores only this one flag's previous value, never the whole config.
    Other config fields changed while the option is enabled are preserved.
    """
    if type(enabled) is not bool:
        raise ValueError("enabled debe ser booleano.")
    target = Path(path)
    state_path = target.with_name(f".{target.name}.pichustrap-gray-sky.json")
    with config_file_lock(target):
        if state_path.is_symlink():
            raise ValueError("El estado de cielo gris es un enlace simbólico; no se modificará.")
        config = load_config(target)
        flags = config.get("fflags", {})
        if not isinstance(flags, dict):
            raise ValueError("La sección fflags no es un objeto; no se modificó la configuración.")
        if enabled:
            if not state_path.exists():
                state = {"had_value": FLAG in flags, "previous_value": flags.get(FLAG)}
                state_path.parent.mkdir(parents=True, exist_ok=True)
                atomic_write(state_path, state)
            create_backup(target)
            flags[FLAG] = True
            config["fflags"] = flags
            atomic_write(target, config)
            return {"enabled": True, "flag": FLAG, "backup_created": True,
                    "verification": flags.get(FLAG) is True,
                    "note": "Configuración guardada; el efecto visual requiere reiniciar Sober y depende del juego."}
        if not state_path.exists():
            return {"enabled": False, "flag": FLAG, "restored": False,
                    "note": "No había una activación de Pichustrap para revertir."}
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"No se pudo leer el estado de cielo gris: {exc}") from exc
        if not isinstance(state, dict) or type(state.get("had_value")) is not bool:
            raise ValueError("El estado de cielo gris está dañado; no se modificó la configuración.")
        create_backup(target)
        if state["had_value"]:
            flags[FLAG] = state.get("previous_value")
        else:
            flags.pop(FLAG, None)
        config["fflags"] = flags
        atomic_write(target, config)
        state_path.unlink()
        return {"enabled": False, "flag": FLAG, "restored": True,
                "verification": flags.get(FLAG) == state.get("previous_value") if state["had_value"] else FLAG not in flags,
                "note": "Se restauró el valor previo de esta flag sin revertir otros cambios de configuración."}
