# Build report — Pichustrap 5.0.0-dev.8

## Scope

Incremental update from the verified 5.0.0-dev.7 source archive. Implements the next Smart Optimizer 2.0 read-only planning increment.

## Changed files

- `s4mi_fflags/services/smart_optimizer.py`: evidence-based recommendations for memory/swap pressure, CPU telemetry, load average, disk headroom, GPU driver metadata and temperature thresholds.
- `s4mi_fflags/gui.py`: severity counts and data-quality disclaimer in Smart Optimizer.
- `tests/test_phase4_intelligence.py`: regression tests for swap pressure, first CPU sample semantics and disk recommendation wording.
- `s4mi_fflags/__init__.py`, `s4mi_fflags/services/update_center.py`, `pyproject.toml`, `README.md`: version bump.
- `CHANGELOG_5.0.0-dev.8.md`.

## Validation performed

- `python -m compileall -q .`: passed.
- `python -m unittest discover -s tests -v`: 207 tests passed.
- GUI real-display smoke test: not run (no confirmed display session).
- Sober/Roblox real-game test: not run.
- AppImage: not built or tested.
- No FPS gain is claimed or measured.

## Safety boundaries

Planner is read-only. No process termination, service changes, swap changes, kernel/governor/driver changes, VSync changes, backend forcing or automatic Sober config edits.
