# Build report — PICHUSTRAP 5.0.0-dev.46

## Base and integrity
- Base: `PICHUSTRAP_5.0.0-dev.45_PROFILE_INTELLIGENCE.zip`.
- Base SHA-256: `89deec004a1caf8317eb584fde1e376fa856e6c4d163cabd1959cc26e15e8411` (matches supplied reference).
- Base ZIP CRC/integrity check: passed; 323 entries.
- The original dev.45 archive was not modified.

## Implemented
- Added a Profile Intelligence read-only action to the Performance/Profile System toolbar.
- Reused `s4mi_fflags.services.profile_intelligence.analyze_profile_intelligence`; no duplicate analyzer was created.
- The view shows findings, severity, affected items, recommendations, visual trade-offs, unverified flags, and analysis limitations.
- The view obtains the selected profile through `get_profile` and does not apply, rewrite, or save any configuration.
- Added a UI contract test for service reuse and the read-only boundary.
- Updated package and project metadata to `5.0.0-dev.46`.

## Validation executed
- Focused Profile Intelligence + Profile Laboratory tests: 17 passed.
- Full unittest suite: 386 passed.
- `python -m compileall -q .`: passed.
- CLI `--help` through `s4mi_fflags.cli.main`: passed (exit 0).
- GUI module import: passed.
- GUI startup and close smoke test under Xvfb: passed.
- Profile Intelligence dialog open smoke test under Xvfb: passed.
- Python source scan for `shell=True`, `os.system(`, `pkill`, and `killall`: no matches in `s4mi_fflags`.

## Not performed / limitations
- No real Roblox gameplay benchmark or FPS gain measurement.
- No current Lution comparison.
- No AppImage build or cross-distribution packaging test.
- No hardware probing was added to Profile Intelligence; it remains static and read-only.
- The GUI smoke tests ran under Xvfb, not on the user's physical Linux Mint desktop.

## Result
This increment completes the first GUI connection for the existing static Profile Intelligence service. It does not claim a MAX FPS improvement or overall superiority over Lution.
