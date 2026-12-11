"""Persistent, validated application themes for Pichustrap's Tk interface."""
from __future__ import annotations

import json
import os
import tempfile
from copy import deepcopy
from pathlib import Path

THEMES = {
    "graphite": {
        "name": "Graphite",
        "description": "La identidad original de Pichustrap: superficies oscuras y acento lavanda.",
        "palette": {"bg":"#0B0D12","sidebar":"#10131B","panel":"#171B25","panel2":"#202635","panel3":"#293246","border":"#30394B","border2":"#3B465B","green":"#9BAEFF","green_hi":"#C1CCFF","green_dim":"#252D49","text":"#F1F3FA","muted":"#A7AEC0","subtle":"#747E94","field":"#111621","red":"#F08A98","amber":"#E6C58A","blue":"#9CCBFA","glass":"#171E2B"},
    },
    "midnight": {
        "name": "Midnight Blue",
        "description": "Azules profundos con acento celeste.",
        "palette": {"bg":"#080E18","sidebar":"#0C1523","panel":"#111E30","panel2":"#192A40","panel3":"#233852","border":"#29415D","border2":"#365574","green":"#73C7F5","green_hi":"#B0E5FF","green_dim":"#17364D","text":"#EDF7FF","muted":"#A4B9CC","subtle":"#718BA3","field":"#0D1928","red":"#FF8F9D","amber":"#F2CA79","blue":"#82C9FF","glass":"#122238"},
    },
    "emerald": {
        "name": "Emerald",
        "description": "Verde esmeralda sobre una base oscura.",
        "palette": {"bg":"#0A100F","sidebar":"#101A17","panel":"#17231F","panel2":"#20332C","panel3":"#2B443A","border":"#345448","border2":"#416957","green":"#64D6A1","green_hi":"#A4F0C8","green_dim":"#1B4032","text":"#EFFAF4","muted":"#A7C2B3","subtle":"#718F80","field":"#101B17","red":"#F08A98","amber":"#E8C77F","blue":"#91C9E8","glass":"#172820"},
    },
    "violet": {
        "name": "Violet",
        "description": "Violeta eléctrico y superficies carbón.",
        "palette": {"bg":"#100B16","sidebar":"#181020","panel":"#21162D","panel2":"#2D1F3D","panel3":"#3B2A50","border":"#4B3563","border2":"#60447B","green":"#C49BFF","green_hi":"#DFC7FF","green_dim":"#39234F","text":"#F8F1FF","muted":"#C1B0D0","subtle":"#8F7BA2","field":"#191122","red":"#FF8C9D","amber":"#EBC783","blue":"#9DCBFF","glass":"#24182F"},
    },
    "high_contrast": {
        "name": "High Contrast",
        "description": "Contraste elevado para mejorar la legibilidad.",
        "palette": {"bg":"#050505","sidebar":"#000000","panel":"#111111","panel2":"#202020","panel3":"#303030","border":"#666666","border2":"#888888","green":"#7CFFB2","green_hi":"#B8FFD8","green_dim":"#16452E","text":"#FFFFFF","muted":"#E0E0E0","subtle":"#BDBDBD","field":"#080808","red":"#FF8585","amber":"#FFE082","blue":"#80D8FF","glass":"#151515"},
    },
}
PALETTE_KEYS = frozenset(next(iter(THEMES.values()))["palette"])


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON contiene una clave duplicada: {key!r}")
        result[key] = value
    return result


def state_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    return base / "pichustrap" / "ui_state.json"


def validate_theme(theme_id: str) -> str:
    if not isinstance(theme_id, str) or theme_id not in THEMES:
        raise ValueError(f"Tema desconocido: {theme_id!r}")
    return theme_id


def get_theme(path: str | Path | None = None) -> str:
    target = Path(path) if path is not None else state_path()
    try:
        if target.is_symlink() or not target.is_file():
            return "graphite"
        with target.open("rb") as stream:
            raw = stream.read(64 * 1024 + 1)
        if len(raw) > 64 * 1024:
            return "graphite"
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(data, dict) or set(data) - {"schema_version", "theme"}:
            return "graphite"
        schema = data.get("schema_version", 1)
        if type(schema) is not int or schema != 1:
            return "graphite"
        return validate_theme(data.get("theme", "graphite"))
    except FileNotFoundError:
        return "graphite"
    except (OSError, json.JSONDecodeError, AttributeError, ValueError):
        return "graphite"


def get_palette(theme_id: str) -> dict[str, str]:
    theme_id = validate_theme(theme_id)
    return deepcopy(THEMES[theme_id]["palette"])


def set_theme(theme_id: str, path: str | Path | None = None) -> Path:
    theme_id = validate_theme(theme_id)
    target = Path(path) if path is not None else state_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.parent.is_symlink() or target.is_symlink():
        raise ValueError("No se guardará el tema a través de un enlace simbólico.")
    fd, temporary = tempfile.mkstemp(prefix=".pichustrap-ui-", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"schema_version": 1, "theme": theme_id}, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    return target
