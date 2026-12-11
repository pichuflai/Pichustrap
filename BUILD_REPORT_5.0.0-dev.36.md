# Build report — PICHUSTRAP 5.0.0-dev.36

## Implemented
- Minimized-window dashboard refresh interval: 60 seconds.
- Consecutive refresh failures use bounded exponential backoff, capped at 120 seconds.
- Existing idle (15 seconds) and Sober-running (45 seconds) intervals retained.
- Refresh policy tests cover minimized state, malformed counters, and backoff cap.

## Validation
- Unit tests: 350 passed.
- `python -m compileall -q .`: passed.
- CLI help: passed.
- GUI module import: passed.
- Tk GUI startup/update/destroy under Xvfb: passed.
- Dangerous-command scan (`shell=True`, `os.system`, `pkill`, `killall`): no matches.
- ZIP integrity: verified after packaging.

## Limitations
- No real Roblox/Sober gameplay benchmark was performed.
- No FPS improvement is claimed.
- No AppImage was built.
