"""Evidence-aware, non-applying analysis of Sober graphics profile changes.

This module deliberately separates configuration compatibility from performance
claims. It never writes config.json, probes hardware, or predicts FPS.
"""
from __future__ import annotations

from typing import Any
import re

_FLAG_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,127}$")

def _validate_scalar_map(value: Any, section: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"La sección {section} debe ser un objeto.")
    for name, item in value.items():
        if not isinstance(name, str) or not _FLAG_NAME_RE.fullmatch(name):
            raise ValueError(f"Nombre inválido en {section}: {name!r}.")
        # JSON scalar values only; nested structures/null are never valid config values.
        if item is not None and not isinstance(item, (bool, int, str)):
            raise ValueError(f"Valor no compatible para {section}.{name}.")
        if isinstance(item, str) and len(item) > 4096:
            raise ValueError(f"Valor demasiado largo para {section}.{name}.")
    return value

# Conservative subset of Roblox's published local-client Fast Flag allowlist.
# This is intentionally not advertised as the complete/current list: Roblox can
# revise it. Unknown flags remain visible for review rather than being called safe.
KNOWN_ALLOWLIST_SUBSET = frozenset({
    "FFlagDebugSkyGray",
    "DFFlagTextureQualityOverrideEnabled",
    "DFIntTextureQualityOverride",
    "FIntDebugForceMSAASamples",
    "DFIntDebugFRMQualityLevelOverride",
    "FIntFRMMinGrassDistance",
    "FIntFRMMaxGrassDistance",
})

PERFORMANCE_SETTINGS = frozenset({
    "graphics_optimization_mode", "enable_hidpi", "enable_gamemode",
})


def analyze_profile_changes(current: dict[str, Any], target: dict[str, Any], *,
                            allowlist: frozenset[str] = KNOWN_ALLOWLIST_SUBSET,
                            managed_flags: frozenset[str] = frozenset()) -> dict[str, Any]:
    """Return a transparent change/risk report without applying anything."""
    if not isinstance(current, dict) or not isinstance(target, dict):
        raise ValueError("La configuración actual y el perfil deben ser objetos.")
    current_flags = _validate_scalar_map(current.get("fflags", {}), "fflags actuales")
    target_flags = _validate_scalar_map(target.get("fflags", {}), "fflags del perfil")
    current_settings = {key: current[key] for key in PERFORMANCE_SETTINGS if key in current}
    target_settings = target.get("settings", {})
    target_settings = _validate_scalar_map(target_settings, "settings del perfil")

    flag_changes = []
    unchanged = []
    unverified = []
    for name, value in sorted(target_flags.items()):
        if name in current_flags and current_flags[name] == value:
            unchanged.append(name)
            continue
        item = {"name": name, "before": current_flags.get(name), "after": value,
                "operation": "set",
                "allowlist_status": "known_subset" if name in allowlist else "not_verified"}
        flag_changes.append(item)
        if name not in allowlist:
            unverified.append(name)
    # Built-in profiles clear only their documented managed namespace. Report
    # those removals explicitly; custom profiles never clear unrelated flags.
    for name in sorted((set(current_flags) & set(managed_flags)) - set(target_flags)):
        flag_changes.append({"name": name, "before": current_flags[name], "after": None,
                             "operation": "remove",
                             "allowlist_status": "known_subset" if name in allowlist else "not_verified"})
        if name not in allowlist:
            unverified.append(name)

    setting_changes = []
    for name, value in sorted(target_settings.items()):
        before = current.get(name)
        if before != value:
            setting_changes.append({"name": name, "before": before, "after": value,
                                    "category": "performance" if name in PERFORMANCE_SETTINGS else "other"})

    quality_flags = {"DFIntTextureQualityOverride", "FIntDebugForceMSAASamples",
                     "DFIntDebugFRMQualityLevelOverride", "FIntFRMMinGrassDistance",
                     "FIntFRMMaxGrassDistance"}
    visual_tradeoffs = sorted({item["name"] for item in flag_changes if item["name"] in quality_flags})
    return {
        "schema": 1,
        "flag_changes": sorted(flag_changes, key=lambda item: item["name"]),
        "setting_changes": setting_changes,
        "unchanged_flags": unchanged,
        "unverified_flags": sorted(unverified),
        "visual_tradeoff_flags": visual_tradeoffs,
        "change_count": len(flag_changes) + len(setting_changes),
        "requires_sober_restart": bool(flag_changes or setting_changes),
        "automatic_changes": False,
        "performance_verdict": "not_measured",
        "warnings": [
            "El análisis describe cambios de configuración; no predice ni garantiza FPS.",
            "La lista conocida es un subconjunto conservador, no la allowlist completa ni una garantía de vigencia.",
            *(["Hay FastFlags que no están verificadas contra el subconjunto conocido: " + ", ".join(sorted(unverified))]
              if unverified else []),
            *(["El perfil modifica opciones con posibles compromisos visuales: " + ", ".join(visual_tradeoffs)]
              if visual_tradeoffs else []),
        ],
    }
