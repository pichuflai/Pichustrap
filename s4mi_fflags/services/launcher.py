"""Safe Flatpak/Sober launcher inspection and launch primitives.

This service intentionally does not kill processes. Flatpak's application
instance metadata is used for detection; stopping a game requires a separate,
user-confirmed implementation that can prove process ownership.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Sequence

from ..core import APP_ID, CONFIG_PATH


class LauncherState(str, Enum):
    CHECKING = "CHECKING"
    READY = "READY"
    NOT_INSTALLED = "NOT INSTALLED"
    LAUNCHING = "LAUNCHING"
    RUNNING = "RUNNING"
    ERROR = "ERROR"
    REPAIR_REQUIRED = "REPAIR REQUIRED"


@dataclass(frozen=True)
class Installation:
    installed: bool
    scope: str | None = None
    version: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class LauncherSnapshot:
    state: LauncherState
    flatpak_available: bool
    sober_installed: bool
    installation_scope: str | None
    version: str | None
    config_exists: bool
    config_path: str
    running_pids: tuple[int, ...] = ()
    message: str | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["state"] = self.state.value
        data["running_pids"] = list(self.running_pids)
        return data


Runner = Callable[..., subprocess.CompletedProcess]


def _completed(runner: Runner, args: Sequence[str], *, timeout: int = 10):
    return runner(list(args), capture_output=True, text=True, timeout=timeout, check=False)


def detect_installation(*, flatpak_path: str | None = None, runner: Runner = subprocess.run) -> tuple[str | None, Installation, str | None]:
    """Return executable, installation metadata, and a diagnostic message.

    User and system scopes are checked separately. A non-zero `flatpak info`
    for one scope is normal when the app is installed in the other scope.
    """
    executable = flatpak_path or shutil.which("flatpak")
    if not executable:
        return None, Installation(False, error="Flatpak no está instalado o no está disponible en PATH."), "Flatpak no está disponible."

    errors: list[str] = []
    for scope in ("user", "system"):
        try:
            result = _completed(runner, [executable, "info", f"--{scope}", APP_ID], timeout=12)
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"{scope}: {exc}")
            continue
        if result.returncode == 0:
            version = next((line.split(":", 1)[1].strip() for line in result.stdout.splitlines()
                            if line.lower().startswith("version:")), None)
            return executable, Installation(True, scope=scope, version=version), None
        detail = (result.stderr or result.stdout or "No instalado en este ámbito.").strip()
        errors.append(f"{scope}: {detail}")

    # Both scopes were queried successfully but the application was absent.
    return executable, Installation(False, error="; ".join(errors)), "Sober no está instalado en los ámbitos Flatpak de usuario ni de sistema."


def running_instances(*, flatpak_path: str | None = None, runner: Runner = subprocess.run) -> tuple[int, ...]:
    """Return host PIDs reported by `flatpak ps` for the Sober app only."""
    executable = flatpak_path or shutil.which("flatpak")
    if not executable:
        return ()
    try:
        result = _completed(runner, [executable, "ps", "--columns=application,pid"], timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        return ()
    if result.returncode != 0:
        return ()

    pids: list[int] = []
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[0] != APP_ID:
            continue
        try:
            pid = int(fields[-1])
        except ValueError:
            continue
        if pid > 0:
            pids.append(pid)
    return tuple(sorted(set(pids)))


def inspect(*, flatpak_path: str | None = None, config_path: str | Path = CONFIG_PATH,
            runner: Runner = subprocess.run) -> LauncherSnapshot:
    executable, installation, message = detect_installation(flatpak_path=flatpak_path, runner=runner)
    config = Path(config_path).expanduser()
    if executable is None:
        state = LauncherState.NOT_INSTALLED
        pids: tuple[int, ...] = ()
    elif installation.installed:
        pids = running_instances(flatpak_path=executable, runner=runner)
        state = LauncherState.RUNNING if pids else LauncherState.READY
    else:
        pids = ()
        state = LauncherState.NOT_INSTALLED
    return LauncherSnapshot(
        state=state,
        flatpak_available=executable is not None,
        sober_installed=installation.installed,
        installation_scope=installation.scope,
        version=installation.version,
        config_exists=config.is_file(),
        config_path=str(config),
        running_pids=pids,
        message=message or installation.error,
    )


def launch(*, flatpak_path: str | None = None, runner: Runner = subprocess.run,
           popen: Callable = subprocess.Popen):
    """Launch Sober in its detected installation scope; never use a shell."""
    executable, installation, message = detect_installation(flatpak_path=flatpak_path, runner=runner)
    if executable is None:
        raise RuntimeError(message or "Flatpak no está disponible.")
    if not installation.installed or not installation.scope:
        raise RuntimeError(message or "Sober no está instalado.")
    if running_instances(flatpak_path=executable, runner=runner):
        raise RuntimeError("Sober ya tiene una instancia activa. No se inició otra.")
    try:
        return popen(
            [executable, "run", f"--{installation.scope}", APP_ID],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as exc:
        raise RuntimeError(f"No se pudo iniciar Sober: {exc}") from exc


def stop(*, flatpak_path: str | None = None, runner: Runner = subprocess.run):
    """Stop only the Sober Flatpak application, never unrelated processes."""
    executable, installation, message = detect_installation(flatpak_path=flatpak_path, runner=runner)
    if executable is None or not installation.installed or not installation.scope:
        raise RuntimeError(message or "Sober no está instalado.")
    if not running_instances(flatpak_path=executable, runner=runner):
        return False
    try:
        result = _completed(runner, [executable, "kill", f"--{installation.scope}", APP_ID], timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"No se pudo cerrar Sober: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "Flatpak no pudo cerrar Sober.").strip()
        raise RuntimeError(detail)
    return True
