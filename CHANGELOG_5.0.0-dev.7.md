# PICHUSTRAP 5.0.0-dev.7

## Sober Doctor 2.0 — Flatpak permissions
- Added a read-only inspection of Sober effective Flatpak permissions using `flatpak info --show-permissions`.
- Reports whether `devices=dri` is explicitly present in the effective permission output.
- If the permission output is incomplete or unavailable, reports `unknown` rather than assuming a GPU failure.
- Shows only the relevant device/socket permission summary; does not dump unrelated permission data.
- No Flatpak overrides, permissions, drivers, VSync settings or renderer backend are modified.

## Validation
- Added unit tests for DRI-present, DRI-not-listed, and permission-query failure cases.
- Full automated suite: 204 tests passed.
- Python compilation passed.
- CLI, package integrity and source safety scans are reported in the build report.
- No live Sober/Roblox hardware test or FPS measurement was performed.
- AppImage remains unbuilt and untested in this environment.
