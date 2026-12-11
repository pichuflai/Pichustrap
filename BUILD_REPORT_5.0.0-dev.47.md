# Build report — PICHUSTRAP 5.0.0-dev.47

## Base and integrity
- Base archive: `PICHUSTRAP_5.0.0-dev.46_PROFILE_INTELLIGENCE_GUI.zip`.
- Base SHA-256: `f1be5b458648f5462d4824b694a5a204d246b614ec9b6d4c44b85523a3989f64` (matches the supplied reference).
- Base ZIP CRC/integrity check: passed; 223 entries.
- Work was performed on an extracted copy. The supplied dev.46 archive was not overwritten.

## Inspection findings
- The existing Profile Intelligence service and its GUI integration are present in dev.46.
- Profile Intelligence is static/read-only and already has dedicated service and UI contract tests.
- The GUI sidebar still displayed a hard-coded `5.0.0-dev.39` version despite package metadata being dev.46.

## Implemented
- Replaced the stale sidebar version literal with the package `s4mi_fflags.__version__`.
- Advanced `s4mi_fflags.__version__` and `pyproject.toml` to `5.0.0-dev.47`.
- Added a UI contract test ensuring the sidebar version remains linked to package metadata.
- Added `CHANGELOG_5.0.0-dev.47.md`.

No Roblox flags, profile values, Sober permissions, system services, drivers, or user configuration were modified.

## Validation executed
- Focused Profile Intelligence + Profile Laboratory + UI contract tests: 37 passed.
- Full unittest suite: 387 passed.
- `python -m compileall -q .`: passed.
- CLI help (`python -m s4mi_fflags.cli --help`): passed (exit 0).
- GUI module import: passed.
- GUI startup and close smoke test under Xvfb: passed.
- Profile Intelligence dialog open/close smoke test under Xvfb: passed.
- Python source scan for `shell=True`, `os.system(`, `pkill`, and `killall`: no matches.
- ZIP integrity test: passed.

The Python runtime emitted a third-party `artifact_tool` spreadsheet warmup warning during interpreter startup in this environment; it did not cause the tests, compilation, CLI help, imports, or GUI smoke tests to fail.

## Not performed / limitations
- No real Roblox gameplay benchmark or FPS gain measurement.
- No current Lution comparison.
- No AppImage build or cross-distribution packaging test.
- GUI smoke tests ran under Xvfb, not on the user's physical Linux Mint desktop.

## Result
Dev.47 fixes a real UI versioning inconsistency. It does not claim a MAX FPS improvement or overall superiority over Lution.
