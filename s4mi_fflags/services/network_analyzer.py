"""Explicit, bounded network diagnostics; results are not Roblox match ping."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_TIME_RE = re.compile(r"time[=<]([0-9]+(?:[.,][0-9]+)?)\s*ms", re.IGNORECASE)
_LOSS_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)%\s*packet loss", re.IGNORECASE)
_RTT_RE = re.compile(r"(?:rtt|round-trip).*?=\s*([0-9.,]+)/([0-9.,]+)/([0-9.,]+)", re.IGNORECASE)


def validate_target(target: str) -> str:
    value = str(target or "").strip()
    if not value or value.startswith("-"):
        raise ValueError("Ingresá un nombre de host válido o una dirección IP.")
    try:
        ipaddress.ip_address(value)
        return value
    except ValueError:
        pass
    labels = value.rstrip(".").split(".")
    if len(value) > 253 or not labels or any(not _LABEL_RE.fullmatch(label) for label in labels):
        raise ValueError("Ingresá un nombre de host válido o una dirección IP.")
    return value


def run_probe(target: str, count: int = 4, timeout: int = 2, ping_executable: str | None = None) -> dict:
    """Run a small ICMP probe. No shell, sudo, or background/continuous traffic."""
    host = validate_target(target)
    if not 1 <= int(count) <= 10:
        raise ValueError("La cantidad de paquetes debe estar entre 1 y 10.")
    if not 1 <= int(timeout) <= 5:
        raise ValueError("El tiempo de espera debe estar entre 1 y 5 segundos.")
    executable = ping_executable or shutil.which("ping")
    stamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    if not executable:
        return {
            "timestamp": stamp, "target": host, "status": "unavailable", "method": "ICMP",
            "sent": int(count), "received": None, "packet_loss_percent": None,
            "min_ms": None, "avg_ms": None, "max_ms": None,
            "message": "No se encontró ping (iputils). No se realizó una medición.",
        }
    command = [executable, "-n", "-c", str(int(count)), "-W", str(int(timeout)), host]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=int(count) * int(timeout) + 3,
            check=False, env={**os.environ, "LC_ALL": "C"},
        )
    except subprocess.TimeoutExpired:
        return {
            "timestamp": stamp, "target": host, "status": "timeout", "method": "ICMP",
            "sent": int(count), "received": 0, "packet_loss_percent": 100.0,
            "min_ms": None, "avg_ms": None, "max_ms": None,
            "message": "La prueba excedió el límite de tiempo.",
        }
    except OSError as exc:
        return {
            "timestamp": stamp, "target": host, "status": "error", "method": "ICMP",
            "sent": int(count), "received": None, "packet_loss_percent": None,
            "min_ms": None, "avg_ms": None, "max_ms": None,
            "message": f"No se pudo ejecutar ping: {exc}",
        }

    output = (completed.stdout or "") + "\n" + (completed.stderr or "")
    loss_match = _LOSS_RE.search(output)
    rtt_match = _RTT_RE.search(output)
    times = [float(v.replace(",", ".")) for v in _TIME_RE.findall(output)]
    sent_match = re.search(r"([0-9]+)\s+packets transmitted", output, re.IGNORECASE)
    received_match = re.search(r"([0-9]+)\s+(?:packets )?received", output, re.IGNORECASE)
    sent = int(sent_match.group(1)) if sent_match else int(count)
    received = int(received_match.group(1)) if received_match else len(times)
    loss = float(loss_match.group(1)) if loss_match else (round(100 * (sent - received) / sent, 1) if sent else None)
    if rtt_match:
        minimum, average, maximum = (float(v.replace(",", ".")) for v in rtt_match.groups())
    elif times:
        minimum, average, maximum = min(times), sum(times) / len(times), max(times)
    else:
        minimum = average = maximum = None
    status = "online" if received else ("offline" if completed.returncode == 1 else "error")
    return {
        "timestamp": stamp, "target": host, "status": status, "method": "ICMP",
        "sent": sent, "received": received, "packet_loss_percent": loss,
        "min_ms": round(minimum, 2) if minimum is not None else None,
        "avg_ms": round(average, 2) if average is not None else None,
        "max_ms": round(maximum, 2) if maximum is not None else None,
        "message": "Medición ICMP externa; no representa el ping de una partida de Roblox.",
    }


class NetworkHistory:
    def __init__(self, path: str | Path | None = None):
        root = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))).expanduser()
        self.path = Path(path).expanduser() if path else root / "pichustrap" / "network-history.json"

    def _load(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                raise ValueError("Formato de historial inválido")
            return [item for item in data["results"] if isinstance(item, dict)]
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"No se pudo leer el historial de red: {exc}") from exc

    def add(self, result: dict) -> None:
        items = (self._load() + [dict(result)])[-200:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".network-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"schema": 1, "results": items}, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def recent(self, limit: int = 30) -> list[dict]:
        return list(reversed(self._load()[-max(1, min(int(limit), 200)):]))
