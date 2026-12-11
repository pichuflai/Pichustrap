"""Explainable, non-applying profile guidance from hardware facts and user goals."""
from __future__ import annotations

import math
from typing import Any

VALID_GOALS = {"fps", "stability", "quality"}
PROFILE_ORDER = ("low", "balanced", "potato_pc", "max_fps_extreme")
REQUIRED_CONTEXT_FIELDS = ("game", "scene", "resolution", "display_hz")


def _clean_goal(goal: str) -> str:
    if not isinstance(goal, str) or goal not in VALID_GOALS:
        raise ValueError("Objetivo inválido: elegí fps, stability o quality.")
    return goal


def _finite_non_negative_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _normalize_context_value(key: str, value: Any) -> str | None:
    if isinstance(value, str):
        cleaned = " ".join(value.split())
        return cleaned if cleaned else None
    if key == "display_hz" and not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            number = float(value)
        except (OverflowError, ValueError):
            return None
        if math.isfinite(number) and number > 0:
            return str(int(number)) if number.is_integer() else str(number)
    return None


def _parse_context(raw: Any) -> tuple[dict[str, str], dict[str, str]] | None:
    if not isinstance(raw, dict):
        return None
    normalized: dict[str, str] = {}
    display: dict[str, str] = {}
    for key in REQUIRED_CONTEXT_FIELDS:
        cleaned = _normalize_context_value(key, raw.get(key))
        if cleaned is None:
            return None
        display[key] = cleaned
        normalized[key] = cleaned.casefold()
    return normalized, display


def _sanitize_metric_entry(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None
    cleaned: dict[str, Any] = {}
    if "label" in payload:
        label = payload["label"]
        if not isinstance(label, str) or not label.strip():
            return None
        cleaned["label"] = label.strip()[:100]
    if "median" in payload:
        median_val = payload["median"]
        if median_val is None:
            cleaned["median"] = None
        else:
            parsed = _finite_non_negative_number(median_val)
            if parsed is None:
                return None
            cleaned["median"] = parsed
    if "samples" in payload:
        samples = payload["samples"]
        if type(samples) is not int or samples < 0:
            return None
        cleaned["samples"] = samples
    if "spread_percent" in payload:
        spread = payload["spread_percent"]
        if spread is None:
            cleaned["spread_percent"] = None
        else:
            parsed_spread = _finite_non_negative_number(spread)
            if parsed_spread is None:
                return None
            cleaned["spread_percent"] = parsed_spread
    if "direction" in payload:
        direction = payload["direction"]
        # Check the type before set membership: lists/dicts are unhashable and
        # must be treated as malformed imported data, not allowed to raise.
        if not isinstance(direction, str) or direction not in {"higher", "lower"}:
            return None
        cleaned["direction"] = direction
    return cleaned if cleaned else None


def _sanitize_metrics(raw_metrics: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw_metrics, dict):
        return {}
    sanitized: dict[str, dict[str, Any]] = {}
    for name, payload in raw_metrics.items():
        if not isinstance(name, str) or not name.strip():
            continue
        cleaned = _sanitize_metric_entry(payload)
        if cleaned is not None:
            sanitized[name.strip()[:80]] = cleaned
    return sanitized


def _sanitize_profile_row(row: Any) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    profile = row.get("profile")
    if not isinstance(profile, str) or not profile.strip():
        return None
    sessions = row.get("sessions")
    if type(sessions) is not int or sessions < 0:
        return None
    confidence = row.get("confidence")
    if not isinstance(confidence, str) or not confidence.strip():
        return None
    return {
        "profile": profile.strip()[:100],
        "sessions": sessions,
        "confidence": confidence.strip()[:100],
        "metrics": _sanitize_metrics(row.get("metrics")),
    }


def _extract_exact_context_evidence(
    performance_report: Any,
    context: Any,
) -> dict[str, Any]:
    empty_evidence = {"status": "not_available", "context": None, "profiles": []}
    if not isinstance(performance_report, dict):
        return empty_evidence
    parsed_wanted = _parse_context(context)
    if parsed_wanted is None:
        return empty_evidence
    wanted, _ = parsed_wanted
    groups = performance_report.get("groups")
    if not isinstance(groups, list):
        return empty_evidence
    for group in groups:
        if not isinstance(group, dict):
            continue
        parsed_found = _parse_context(group.get("context"))
        if parsed_found is None:
            continue
        normalized, clean_context = parsed_found
        if normalized != wanted:
            continue
        raw_profiles = group.get("profiles")
        if not isinstance(raw_profiles, list):
            continue
        sanitized_profiles = []
        for row in raw_profiles:
            cleaned_row = _sanitize_profile_row(row)
            if cleaned_row is not None:
                sanitized_profiles.append(cleaned_row)
        return {
            "status": "exact_context_only",
            "context": clean_context,
            "profiles": sanitized_profiles,
        }
    return empty_evidence


def build_adaptive_plan(hardware: dict[str, Any], baseline: dict[str, Any], *, goal: str = "fps",
                        performance_report: dict[str, Any] | None = None,
                        context: dict[str, str] | None = None) -> dict[str, Any]:
    """Create a recommendation plan; never writes configuration or predicts FPS.

    Imported-session evidence is shown only for an exact game/scene/resolution/Hz
    context. It is not used to extrapolate results to other machines.
    """
    goal = _clean_goal(goal)
    if not isinstance(hardware, dict) or not isinstance(baseline, dict):
        raise ValueError("Hardware y recomendación base deben ser objetos.")
    tier = str(baseline.get("hardware_tier", "unknown"))
    confidence = str(baseline.get("confidence", "low"))
    recommended = str(baseline.get("recommended_profile", "balanced"))
    if recommended not in PROFILE_ORDER:
        recommended = "balanced"

    if goal == "fps":
        rationale = "Prioriza reducir carga gráfica, sujeto a compatibilidad y medición real."
        alternatives = ["max_fps_extreme", "low", "potato_pc", "balanced"]
    elif goal == "stability":
        rationale = "Prioriza una base conservadora y consistencia; no modifica límites de FPS ni VSync."
        alternatives = ["balanced", "low", "potato_pc", "max_fps_extreme"]
    else:
        rationale = "Prioriza conservar calidad visual; el rendimiento debe validarse en el juego."
        alternatives = ["balanced", "max_fps_extreme", "low", "potato_pc"]

    # On constrained devices, never put an aggressive preset ahead of a safe
    # starting point solely because the user selected FPS as a goal.
    if tier in {"entry", "modest"}:
        alternatives = ["low", "potato_pc", "max_fps_extreme", "balanced"] if goal == "fps" else alternatives
    if tier == "unknown" or confidence == "low":
        recommended = "balanced"
        alternatives = ["balanced", "low", "potato_pc", "max_fps_extreme"]
        rationale += " Datos insuficientes: BALANCED queda como punto inicial prudente."

    # Avoid duplicate and preserve a transparent candidate list.
    candidates = []
    for profile in [recommended, *alternatives]:
        if profile not in candidates:
            candidates.append(profile)
    candidates = candidates[:4]

    evidence = _extract_exact_context_evidence(performance_report, context)
    raw_constraints = hardware.get("constraints")
    constraints = [item for item in raw_constraints if isinstance(item, str)][:12] if isinstance(raw_constraints, list) else []
    return {
        "schema": 1, "goal": goal, "hardware_tier": tier, "confidence": confidence,
        "baseline_profile": recommended, "candidate_profiles": candidates,
        "rationale": rationale, "hardware_constraints": constraints,
        "measured_evidence": evidence,
        "automatic_changes": False,
        "policy": "La recomendación no aplica perfiles, no promete FPS y no extrapola mediciones entre equipos o contextos.",
        "limitations": [
            "Los perfiles candidatos son opciones para revisión del usuario, no un ranking de rendimiento medido.",
            "Las mediciones solo se muestran cuando juego, escena, resolución y Hz coinciden exactamente.",
            "La inteligencia de hardware no sustituye pruebas reales ni identifica potencia de GPU por fabricante.",
            "No se alteran backend gráfico, VSync, governor, kernel, servicios ni procesos.",
        ],
    }
