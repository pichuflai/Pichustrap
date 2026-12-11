"""Persistent, privacy-conscious Sober process session history."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def _default_path() -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))).expanduser()
    return root / "pichustrap" / "sessions.json"


def _timestamp(value=None) -> datetime:
    if value is None:
        return datetime.now().astimezone()
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


class SessionTracker:
    """Tracks only observed Sober process presence; it cannot see Roblox match data."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else _default_path()
        self.path = self.path.expanduser()

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("sessions", []), list):
                raise ValueError("Invalid session history format")
            data.setdefault("active", None)
            data.setdefault("sessions", [])
            return data
        except FileNotFoundError:
            return {"schema": 1, "active": None, "sessions": []}
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"No se pudo leer el historial de sesiones: {exc}") from exc

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=".sessions-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def update(self, running: bool, profile: str = "N/D", resources: dict | None = None, now=None) -> dict:
        data = self._load()
        current = data.get("active")
        moment = _timestamp(now)
        if running and current is None:
            data["active"] = {
                "started_at": moment.isoformat(),
                "profile": str(profile or "N/D"),
                "resources_at_start": self._resource_summary(resources or {}),
            }
            self._save(data)
        elif not running and current is not None:
            started = _timestamp(current["started_at"])
            duration = max(0, int((moment - started).total_seconds()))
            data["sessions"].append({
                "started_at": current["started_at"],
                "ended_at": moment.isoformat(),
                "duration_seconds": duration,
                "profile": current.get("profile", "N/D"),
                "resources_at_start": current.get("resources_at_start", {}),
            })
            data["sessions"] = data["sessions"][-500:]
            data["active"] = None
            self._save(data)
        return self.summary(data, now=moment)

    @staticmethod
    def _resource_summary(resources: dict) -> dict:
        keys = ("cpu_count", "ram_total_mb", "ram_available_mb", "gpu")
        return {key: resources.get(key) for key in keys if resources.get(key) is not None}

    @staticmethod
    def summary(data: dict, now=None) -> dict:
        sessions = data.get("sessions", [])
        active = data.get("active")
        total = sum(max(0, int(item.get("duration_seconds", 0))) for item in sessions)
        if active:
            total += max(0, int((_timestamp(now) - _timestamp(active["started_at"])).total_seconds()))
        return {
            "active": active,
            "sessions": list(reversed(sessions[-50:])),
            "session_count": len(sessions) + (1 if active else 0),
            "completed_count": len(sessions),
            "total_duration_seconds": total,
        }

    def get_history(self) -> dict:
        return self.summary(self._load())
