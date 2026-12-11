# Build report — PICHUSTRAP 5.0.0-dev.3

## Scope
Phase 3 initial MAX FPS Engine milestone, based on the verified Phase 2 ZIP source tree.

## Changes
- New `hardware_intelligence` service: PCI vendor detection and transparent capability tiering.
- Hardware Advisor now reports tier, confidence and GPU vendor class.
- Profile recommendation consumes RAM, logical CPU count and GPU presence; vendor name never acts as a performance score.
- New `max_fps_extreme` profile.
- New `visual_options` service: opt-in `FFlagDebugSkyGray`, backed up and restored to its exact previous value without reverting unrelated config changes.
- GUI controls for enabling/restoring gray sky; it requires Sober to be closed.
- MAX FPS application no longer changes VSync or forces a graphics backend.

## Tests
- `python -m compileall -q .`: passed.
- `python -m unittest discover -s tests -v`: 186 tests passed.
- CLI profile listing and hardware recommendation smoke checks: passed.
- ZIP integrity check: to be recorded in delivery package verification.

## Not tested / limitations
- No real Roblox/Sober gameplay benchmark in this environment.
- No FPS/frametime capture from an actual game session yet.
- Gray-sky visual effect requires manual validation after restarting Sober and depends on the experience's sky implementation.
- AppImage not built or tested in a clean Linux environment in this milestone.
- Hardware tiers are heuristics, not GPU performance benchmarks.
- Update Center version comparison now treats SemVer prereleases below the corresponding final release.
