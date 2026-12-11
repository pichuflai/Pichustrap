"""Low-overhead scheduling policy for passive GUI refresh work."""
from __future__ import annotations

IDLE_REFRESH_INTERVAL_MS = 15_000
SOBER_RUNNING_REFRESH_INTERVAL_MS = 45_000
MINIMIZED_REFRESH_INTERVAL_MS = 60_000
MAX_ERROR_BACKOFF_MS = 120_000

def refresh_interval_ms(sober_processes, *, minimized=False, consecutive_errors=0) -> int:
    """Choose a bounded refresh interval without probing the system here.

    Minimized windows back off to one minute. Consecutive refresh failures use
    capped exponential backoff so an unavailable subsystem is not hammered.
    """
    if minimized:
        base = MINIMIZED_REFRESH_INTERVAL_MS
    elif isinstance(sober_processes, (list, tuple, set)) and sober_processes:
        base = SOBER_RUNNING_REFRESH_INTERVAL_MS
    else:
        base = IDLE_REFRESH_INTERVAL_MS
    if type(consecutive_errors) is not int or consecutive_errors <= 0:
        return base
    exponent = min(consecutive_errors, 4)
    return min(base * (2 ** exponent), MAX_ERROR_BACKOFF_MS)


def resource_aware_refresh_interval_ms(
    sober_processes, *, ram_total_mb=None, cpu_count=None, minimized=False,
    consecutive_errors=0,
) -> int:
    """Choose a low-overhead refresh cadence from already collected facts.

    This policy performs no probes. While Sober is running, modest or
    resource-constrained machines receive a longer interval so Pichustrap's
    own dashboard work is less frequent. Unknown hardware keeps the
    established conservative cadence; idle and minimized behavior is stable.
    """
    if minimized:
        base = MINIMIZED_REFRESH_INTERVAL_MS
    elif isinstance(sober_processes, (list, tuple, set)) and sober_processes:
        valid_ram = type(ram_total_mb) in (int, float) and ram_total_mb > 0
        valid_cpu = type(cpu_count) is int and cpu_count > 0
        constrained = (valid_ram and ram_total_mb <= 4096) or (valid_cpu and cpu_count <= 2)
        moderate = (valid_ram and ram_total_mb <= 8192) or (valid_cpu and cpu_count <= 4)
        if constrained:
            base = 60_000
        elif moderate:
            base = 50_000
        else:
            base = SOBER_RUNNING_REFRESH_INTERVAL_MS
    else:
        base = IDLE_REFRESH_INTERVAL_MS
    if type(consecutive_errors) is not int or consecutive_errors <= 0:
        return base
    exponent = min(consecutive_errors, 4)
    return min(base * (2 ** exponent), MAX_ERROR_BACKOFF_MS)
