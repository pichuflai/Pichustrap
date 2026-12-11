"""Local Game Center data aggregation; no private Roblox services are queried."""
from __future__ import annotations

from datetime import datetime
from typing import Any

APP_TITLE = "Roblox / Sober"


def build_game_center_snapshot(*, sober: dict[str, Any], profiles: list[dict[str, Any]],
                               active_profile: str, sessions: dict[str, Any]) -> dict[str, Any]:
    """Build a display-safe snapshot from locally available Pichustrap data."""
    selected = next((p for p in profiles if p.get("id") == active_profile), None)
    recent = sessions.get("sessions", []) if isinstance(sessions, dict) else []
    active = sessions.get("active") if isinstance(sessions, dict) else None
    version = sober.get("version") or "No disponible"
    return {
        "title": APP_TITLE,
        "sober_installed": bool(sober.get("sober_installed")),
        "sober_version": str(version),
        "flatpak_available": bool(sober.get("flatpak_available")),
        "config_exists": bool(sober.get("config_exists")),
        "config_path": str(sober.get("config_path") or ""),
        "active_profile": str(active_profile or ""),
        "active_profile_name": str((selected or {}).get("name") or active_profile or "Sin perfil"),
        "profile_count": len(profiles),
        "session_count": int(sessions.get("session_count", 0)) if isinstance(sessions, dict) else 0,
        "active_session": active,
        "recent_sessions": list(recent[:5]) if isinstance(recent, list) else [],
        "observed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "private_roblox_data_accessed": False,
    }
