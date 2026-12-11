"""Static, non-applying intelligence for Sober graphics profiles.

The analyzer reports observable configuration conflicts and visual trade-offs. It
never probes hardware, writes configuration, or claims measured FPS gains.
"""
from __future__ import annotations

from typing import Any

from .performance_engine import KNOWN_ALLOWLIST_SUBSET

_BACKEND_FLAGS = (
    "FFlagDebugGraphicsPreferVulkan",
    "FFlagDebugGraphicsPreferOpenGL",
)
_TEXTURE_ENABLED = "DFFlagTextureQualityOverrideEnabled"
_TEXTURE_LEVEL = "DFIntTextureQualityOverride"
_GRASS_MIN = "FIntFRMMinGrassDistance"
_GRASS_MAX = "FIntFRMMaxGrassDistance"
_MSAA = "FIntDebugForceMSAASamples"
_GRAPHICS_MODE = "graphics_optimization_mode"


def _mapping(value: Any, name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{name} debe ser un objeto.")
    for key, item in value.items():
        if not isinstance(key, str) or not key or len(key) > 128:
            raise ValueError(f"Nombre inválido en {name}.")
        if item is not None and type(item) not in (bool, int, str):
            raise ValueError(f"Valor no escalar en {name}.{key}.")
        if isinstance(item, str) and len(item) > 4096:
            raise ValueError(f"Valor demasiado largo en {name}.{key}.")
    return value


def _issue(code: str, severity: str, title: str, detail: str, *, items=(),
           recommendation: str = "") -> dict[str, Any]:
    return {
        "code": code,
        "severity": severity,
        "title": title,
        "detail": detail,
        "items": list(items),
        "recommendation": recommendation,
    }


def analyze_profile_intelligence(profile: dict[str, Any]) -> dict[str, Any]:
    """Analyze profile settings/FFlags without mutation or runtime assumptions."""
    if not isinstance(profile, dict):
        raise ValueError("El perfil debe ser un objeto.")
    flags = _mapping(profile.get("fflags", {}), "fflags")
    settings = _mapping(profile.get("settings", {}), "settings")
    issues: list[dict[str, Any]] = []
    tradeoffs: list[dict[str, str]] = []

    # Mutually exclusive backend preferences are a conflict only when both are
    # explicitly enabled. The analyzer does not choose or force a backend.
    enabled_backends = [name for name in _BACKEND_FLAGS if flags.get(name) is True]
    if len(enabled_backends) > 1:
        issues.append(_issue(
            "backend_preference_conflict", "warning", "Preferencias de backend en conflicto",
            "El perfil activa simultáneamente preferencias explícitas de Vulkan y OpenGL. "
            "El resultado depende del comportamiento de Sober/Roblox y no se puede inferir aquí.",
            items=enabled_backends,
            recommendation="Dejá ambas preferencias sin definir salvo que tengas una razón y pruebas específicas para elegir una.",
        ))

    grass_min, grass_max = flags.get(_GRASS_MIN), flags.get(_GRASS_MAX)
    if type(grass_min) is int and type(grass_max) is int and grass_min > grass_max:
        issues.append(_issue(
            "grass_range_inverted", "error", "Rango de vegetación invertido",
            f"El mínimo ({grass_min}) supera al máximo ({grass_max}); el rango es inconsistente.",
            items=[_GRASS_MIN, _GRASS_MAX],
            recommendation="Corregí el rango para que el mínimo no supere al máximo.",
        ))

    if flags.get(_TEXTURE_ENABLED) is True and _TEXTURE_LEVEL not in flags:
        issues.append(_issue(
            "texture_override_incomplete", "warning", "Override de texturas incompleto",
            "El override de calidad de texturas está habilitado, pero no define un nivel local.",
            items=[_TEXTURE_ENABLED, _TEXTURE_LEVEL],
            recommendation="Definí un nivel validado o desactivá el override; no se modifica el perfil automáticamente.",
        ))

    texture_level = flags.get(_TEXTURE_LEVEL)
    if type(texture_level) is int and 0 <= texture_level <= 3:
        tradeoffs.append({"code": "texture_quality", "impact": "visual_quality",
                          "detail": f"Nivel local de textura configurado en {texture_level} (rango de validador 0–3)."})
    msaa = flags.get(_MSAA)
    if type(msaa) is int and msaa > 1:
        tradeoffs.append({"code": "msaa_cost", "impact": "possible_render_cost",
                          "detail": f"MSAA configurado en {msaa} muestras; puede aumentar el costo gráfico según GPU y escena."})
    if type(grass_max) is int and grass_max == 0:
        tradeoffs.append({"code": "vegetation_reduction", "impact": "visual_quality",
                          "detail": "La distancia máxima de vegetación está configurada en cero; puede reducir elementos visibles."})

    mode = settings.get(_GRAPHICS_MODE)
    if mode == "performance" and type(texture_level) is int and texture_level >= 3:
        issues.append(_issue(
            "performance_quality_mismatch", "info", "Compromiso de calidad en perfil de rendimiento",
            "El modo de rendimiento convive con un nivel de textura alto; no es necesariamente incorrecto, pero puede contradecir el objetivo de reducir carga gráfica.",
            items=[_GRAPHICS_MODE, _TEXTURE_LEVEL],
            recommendation="Revisá si priorizás calidad visual o menor carga; compará sesiones antes de declarar una mejora.",
        ))
    if mode == "quality" and type(msaa) is int and msaa <= 1:
        issues.append(_issue(
            "quality_mode_low_msaa", "info", "Configuración visual mixta",
            "El modo de calidad está combinado con MSAA desactivado o mínimo.",
            items=[_GRAPHICS_MODE, _MSAA],
            recommendation="Confirmá que la combinación refleja la calidad visual deseada.",
        ))

    unverified = sorted(name for name in flags if name not in KNOWN_ALLOWLIST_SUBSET)
    if unverified:
        issues.append(_issue(
            "unverified_flags", "warning", "Fast Flags fuera del subconjunto local verificado",
            "Estas flags no aparecen en el subconjunto conservador de conocimiento local. Esto no demuestra que sean inválidas ni que Roblox las admita actualmente.",
            items=unverified,
            recommendation="Verificá cada nombre contra la allowlist oficial vigente antes de usarlo.",
        ))

    severity_order = {"error": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda item: (severity_order[item["severity"]], item["code"]))
    return {
        "schema": 1,
        "profile_id": profile.get("id") if isinstance(profile.get("id"), str) else None,
        "profile_name": profile.get("name") if isinstance(profile.get("name"), str) else None,
        "issue_count": len(issues),
        "issues": issues,
        "visual_tradeoffs": tradeoffs,
        "unverified_flags": unverified,
        "analysis": "static_only",
        "hardware_probed": False,
        "profile_modified": False,
        "configuration_written": False,
        "fps_verdict": "not_measured",
        "policy": (
            "El análisis es estático: no detecta compatibilidad real de GPU/controlador, "
            "no confirma soporte de Roblox, no aplica cambios y no predice FPS."
        ),
    }


# Short alias for callers that use the service naming convention.
build_profile_intelligence = analyze_profile_intelligence
