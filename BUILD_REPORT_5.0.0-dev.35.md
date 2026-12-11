# Build report — PICHUSTRAP 5.0.0-dev.35

## Scope
Low-overhead scheduling for passive GUI refresh and launcher queue polling.

## Validation results
- Baseline dev.34 suite: 343 tests passed before changes.
- dev.35 suite: **347 tests passed**.
- Python compileall: passed.
- CLI help (`python -m s4mi_fflags.cli --help`): passed.
- GUI module import: passed.
- GUI startup/update/destroy under Xvfb: passed.
- Safety scan for `shell=True`, `os.system`, `pkill`, and `killall` in Python source: no matches.
- ZIP integrity: recorded after packaging.

## Not tested
- Real Sober/Roblox gameplay FPS impact.
- AppImage build or distribution.
