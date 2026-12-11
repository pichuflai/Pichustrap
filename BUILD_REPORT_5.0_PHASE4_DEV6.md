# Build report — PICHUSTRAP 5.0.0-dev.6

## Scope
Fast Flag allowlist visibility, MAX FPS metadata correction, and AppImage builder hardening.

## Changes
- FFlags Studio reports both locally untyped flags and flags outside the local snapshot of Roblox's published allowlist.
- Warnings explicitly state that Roblox may ignore flags outside the allowlist; no flags are automatically removed or rewritten.
- Corrected the MAX FPS profile description so it accurately states that VSync, renderer backend and explicit FPS limiter choice are not changed.
- AppImage builder limits downloaded AppImageTool to 80 MiB, uses a 30-second timeout, validates ELF headers for downloaded and supplied tools, and writes a conventional AppDir desktop entry with `Exec=AppRun`.
- Added safe-extraction tests for normal source archives and ZIP path traversal.

## Validation
- `python -m compileall -q .`: passed.
- `python -m unittest discover -s tests -v`: 201 tests passed.
- CLI profile listing and recommendation smoke tests: passed.
- Source scan for `shell=True`, `os.system`, `pkill` and `killall`: no matches in Python/shell sources.
- Version consistency across `pyproject.toml` and Update Center: `5.0.0-dev.6`.

## Limitations
- AppImageTool is not installed in the current environment and PyInstaller is unavailable. The AppImage build was not run; output must not be described as generated or tested.
- No live Roblox/Sober gameplay or FPS gain was measured.
