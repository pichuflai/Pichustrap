"""Bounded, privacy-conscious history of successfully applied profiles."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import stat
import tempfile
import uuid
import fcntl
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = 1
MAX_EVENTS = 100
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 256 * 1024


def default_history_path() -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))).expanduser()
    return root / "pichustrap" / "optimization-history.json"


def _canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _snapshot(config: dict) -> dict:
    flags = config.get("fflags", {})
    if not isinstance(flags, dict):
        raise ValueError("La configuración no contiene un objeto fflags válido.")
    # Only FFlags and Sober's known display/graphics settings are retained.
    allowed = {"graphics_optimization_mode", "enable_hidpi", "enable_gamemode"}
    settings = {key: config[key] for key in allowed if key in config}
    result = {"fflags": flags, "settings": settings}
    if len(_canonical(result)) > MAX_SNAPSHOT_BYTES:
        raise ValueError("La instantánea de configuración supera el tamaño permitido.")
    return result


class OptimizationHistory:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else default_history_path()

    def _check_existing(self) -> None:
        if self.path.parent.is_symlink() or self.path.is_symlink():
            raise ValueError("El historial no puede usar rutas con enlaces simbólicos.")
        if self.path.exists():
            info = self.path.stat(follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("El historial debe ser un archivo regular sin hardlinks.")
            if info.st_size > MAX_FILE_BYTES:
                raise ValueError("El archivo de historial supera el límite de tamaño.")
            if hasattr(os, "getuid") and info.st_uid != os.getuid():
                raise ValueError("El historial pertenece a otro usuario.")

    @contextmanager
    def _locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.path.parent.is_symlink():
            raise ValueError("El directorio del historial no puede ser un enlace simbólico.")
        lock_path = self.path.with_name(self.path.name + ".lock")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(lock_path, flags, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("El bloqueo del historial no es un archivo regular seguro.")
            if hasattr(os, "getuid") and info.st_uid != os.getuid():
                raise ValueError("El bloqueo del historial pertenece a otro usuario.")
            os.fchmod(fd, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def _load(self) -> dict:
        self._check_existing()
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {"schema": SCHEMA, "events": [], "comparisons": []}
        try:
            data = json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"Historial de optimización inválido: {exc}") from exc
        if not isinstance(data, dict) or data.get("schema") != SCHEMA:
            raise ValueError("Versión o estructura del historial no compatible.")
        if not isinstance(data.get("events"), list) or not isinstance(data.get("comparisons", []), list):
            raise ValueError("Estructura de eventos del historial inválida.")
        if len(data["events"]) > MAX_EVENTS:
            raise ValueError("El historial excede el máximo de eventos permitido.")
        for event in data["events"]:
            if not isinstance(event, dict) or not isinstance(event.get("id"), str) or not isinstance(event.get("profile_id"), str):
                raise ValueError("El historial contiene un evento malformado.")
        data.setdefault("comparisons", [])
        return data

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.path.parent, 0o700)
        self._check_existing()
        payload = _canonical(data) + b"\n"
        if len(payload) > MAX_FILE_BYTES:
            raise ValueError("El historial alcanzó el tamaño máximo permitido.")
        fd, temp_name = tempfile.mkstemp(prefix=".optimization-history-", suffix=".tmp", dir=self.path.parent)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.path)
            os.chmod(self.path, 0o600)
            dir_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def record_apply(self, profile: dict, before: dict, after: dict, backup_path: str | Path | None,
                     config_path: str | Path, app_version: str) -> dict:
        """Record only after the caller's real profile write has succeeded."""
        from ..core import backup_dir, verify_backup
        before_view, after_view = _snapshot(before), _snapshot(after)
        backup_name = None
        if backup_path:
            candidate = Path(backup_path)
            managed = backup_dir(config_path)
            if candidate.is_symlink() or candidate.resolve().parent != managed.resolve():
                raise ValueError("El respaldo asociado no pertenece a la carpeta administrada.")
            verify_backup(candidate, config_path)
            backup_name = candidate.name
        event = {
            "id": uuid.uuid4().hex,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "profile_id": str(profile.get("id", "unknown"))[:80],
            "profile_name": str(profile.get("label") or profile.get("name") or profile.get("id", "Perfil"))[:120],
            "app_version": str(app_version)[:40],
            "before": before_view,
            "after": after_view,
            "before_sha256": hashlib.sha256(_canonical(before_view)).hexdigest(),
            "after_sha256": hashlib.sha256(_canonical(after_view)).hexdigest(),
            "backup_name": backup_name,
        }
        with self._locked():
            data = self._load()
            data["events"] = (data["events"] + [event])[-MAX_EVENTS:]
            self._save(data)
        return event

    def recent(self, limit: int = 100) -> list[dict]:
        if type(limit) is not int or not 1 <= limit <= MAX_EVENTS:
            raise ValueError("Límite de historial inválido.")
        return list(reversed(self._load()["events"][-limit:]))

    def get_event(self, event_id: str) -> dict:
        for event in self._load()["events"]:
            if event["id"] == event_id:
                return event
        raise ValueError("El evento ya no está disponible en el historial.")

    def validate_rollback_backup(self, event_id: str, config_path: str | Path) -> Path:
        from ..core import backup_dir, verify_backup
        event = self.get_event(event_id)
        name = event.get("backup_name")
        if not isinstance(name, str) or not name or Path(name).name != name:
            raise ValueError("Este evento no tiene un respaldo válido asociado; no se puede revertir.")
        candidate = backup_dir(config_path) / name
        verify_backup(candidate, config_path)
        return candidate

    def record_comparison(self, result: dict) -> dict:
        """Keep measured A/B verdicts, explicitly labeled as user-imported evidence."""
        verdict = result.get("verdict")
        allowed = {"better_in_measured_metrics", "worse_in_measured_metrics", "mixed_results", "inconclusive"}
        if verdict not in allowed:
            raise ValueError("Veredicto de comparación no reconocido.")
        context = result.get("context") if isinstance(result.get("context"), dict) else {}
        safe_context = {key: str(context.get(key, ""))[:120] for key in ("game", "scene", "resolution", "display_hz")}
        rows = [row for row in result.get("comparisons", []) if isinstance(row, dict)][:20]
        measurements = {}
        for row in rows:
            metric = str(row.get("metric", ""))[:80]
            if not metric or metric in measurements:
                continue
            measurements[metric] = {side: row.get(side) if isinstance(row.get(side), (int, float)) and not isinstance(row.get(side), bool) else None
                                    for side in ("before", "after")}
        item = {"id": uuid.uuid4().hex, "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": "imported-csv-samples-v1", "before_profile": str(result.get("before_profile", "A"))[:100],
                "after_profile": str(result.get("after_profile", "B"))[:100], "verdict": verdict,
                "conditions_confirmed": result.get("conditions_confirmed") is True,
                "context": safe_context,
                "before_samples": result.get("before_samples") if type(result.get("before_samples")) is int else None,
                "after_samples": result.get("after_samples") if type(result.get("after_samples")) is int else None,
                "before_csv_sha256": result.get("before_source_sha256") if isinstance(result.get("before_source_sha256"), str) and len(result["before_source_sha256"]) == 64 and all(ch in "0123456789abcdef" for ch in result["before_source_sha256"].lower()) else None,
                "after_csv_sha256": result.get("after_source_sha256") if isinstance(result.get("after_source_sha256"), str) and len(result["after_source_sha256"]) == 64 and all(ch in "0123456789abcdef" for ch in result["after_source_sha256"].lower()) else None,
                "measurements": measurements,
                "comparisons": [{"metric": str(row.get("metric", ""))[:80], "delta": row.get("delta"),
                                 "interpretation": str(row.get("interpretation", "unavailable"))[:40]}
                                for row in rows]}
        with self._locked():
            data = self._load()
            before = str(item["before_profile"]).casefold()
            after = str(item["after_profile"]).casefold()
            item["related_event_ids"] = [event["id"] for event in data["events"]
                if str(event.get("profile_id", "")).casefold() in {before, after}
                or str(event.get("profile_name", "")).casefold() in {before, after}]
            data["comparisons"] = (data["comparisons"] + [item])[-MAX_EVENTS:]
            self._save(data)
        return item

    def comparisons(self, limit: int = 100) -> list[dict]:
        if type(limit) is not int or not 1 <= limit <= MAX_EVENTS:
            raise ValueError("Límite de comparaciones inválido.")
        return list(reversed(self._load()["comparisons"][-limit:]))

    def regressions(self) -> list[dict]:
        """Only return explicitly measured, imported-CSV regression verdicts."""
        return [item for item in self.comparisons()
                if item.get("source") == "imported-csv-samples-v1"
                and item.get("verdict") == "worse_in_measured_metrics"]

    def export_json(self, destination: str | Path) -> Path:
        target = Path(destination)
        payload = _canonical(self._load()) + b"\n"
        self._write_export(target, payload)
        return target

    def export_csv(self, destination: str | Path) -> Path:
        target = Path(destination)
        data = self._load()
        rows = ["id,timestamp,profile_id,profile_name,before_sha256,after_sha256,backup_name"]
        import io
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["id", "timestamp", "profile_id", "profile_name", "before_sha256", "after_sha256", "backup_name"])
        for event in data["events"]:
            writer.writerow([event.get(key, "") for key in ("id", "timestamp", "profile_id", "profile_name", "before_sha256", "after_sha256", "backup_name")])
        self._write_export(target, stream.getvalue().encode("utf-8"))
        return target

    @staticmethod
    def _write_export(target: Path, payload: bytes) -> None:
        if target.exists() and target.is_symlink():
            raise ValueError("No se exportará sobre un enlace simbólico.")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=".pichustrap-export-", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, target)
        except Exception:
            try: os.unlink(temp_name)
            except OSError: pass
            raise
