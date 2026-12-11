# Pichustrap 4.0 — Phase 1 progress

## Delivered in this continuation

- Seven built-in profile identities: LOW, BALANCED, EXTREME, COMPETITIVE, VISUAL, POTATO PC and CUSTOM.
- Profile metadata: stable ID, description, version, created/modified timestamps and settings/FFlags payload.
- Persistent custom profile library with create, duplicate, edit, rename, delete, import, export and validation. Built-in profiles are immutable.
- Profile-to-profile comparison and profile-to-current-config comparison.
- Dashboard Quick Switch with dry-run preview, explicit apply confirmation, existing backup/atomic-write pipeline and last-selected profile persistence.
- Performance page profile cards and custom profile management controls.
- Sober Doctor read-only diagnostics for Flatpak, Sober installation, config validation/readability, directory permissions, active processes and optional GameMode.
- Added automated tests for profile lifecycle, import/export, persistence, apply/compare and Doctor read-only behavior.
- Updated project version metadata and Linux installation/documentation guidance.

## Existing functionality preserved

- Existing Launcher service and PLAY/STOP integration.
- Dashboard, FFlags Studio, Performance Extras, Texture Lab, System Monitor, Backup Manager and Hardware Advisor.
- CLI, AppImage scripts, current config format, legacy profile aliases and existing tests.

## Validation

- Initial archive baseline: `python3 -m unittest discover -s tests -v` — 55 tests passed.
- Continuation validation: `python3 -m unittest discover -s tests -v` — 68 tests passed.
- Python compile check: `python3 -m compileall -q .` — passed.
- Tkinter smoke test under Xvfb — all 9 pages constructed successfully.

## Manual validation still required

- Test PLAY/STOP and actual profile application on Linux Mint with Sober installed.
- Verify Flatpak user/system install detection on the target machine.
- Confirm Sober/Roblox behavior for individual FFlags; local validation does not prove that Roblox honors them.
- Verify Tkinter visual layout on the target desktop/display scaling.

## Explicit limitations

- Sober Doctor is read-only and does not attempt automatic repair.
- GPU temperature and in-game FPS/ping remain unavailable unless a trustworthy data source exists.
- Built-in profiles are presets, not benchmark results; no FPS gain is guaranteed.
- CUSTOM is an empty template; create a named custom profile or duplicate a built-in to configure it.

## Dashboard System Overview refinement

- Reworked the dashboard metric cards to show measured CPU load, available RAM, detected GPU, active profile and Sober installation state.
- The Sober card now exposes the installed version and Flatpak scope when available.
- Missing CPU/GPU/RAM values are shown as `N/D` or `No detectada`; no synthetic telemetry is generated.
- The first CPU sample may be unavailable because CPU utilization requires two `/proc/stat` samples.



## Phase 2 progress — 4.1.0

Theme Studio and Texture Lab 4.0 foundations are implemented. Theme persistence is isolated from Sober configuration and takes effect on next launch. Texture Lab now supports batch conversion, presets and a selected output directory with preflight validation. Mod Manager remains pending until Sober mod compatibility and paths can be established safely.
