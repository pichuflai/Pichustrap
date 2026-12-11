# Build report — PICHUSTRAP 5.0.0-dev.7

## Scope
Sober Doctor 2.0: read-only inspection of Sober Flatpak effective permissions.

## Changes
- Added `flatpak info --show-permissions org.vinegarhq.Sober` inspection through the existing injected subprocess runner.
- Reports whether `devices=dri` is present. Missing/incomplete permission output is classified as unknown rather than a confirmed GPU failure.
- Summarizes only device and socket permissions. Does not expose unrelated Flatpak permission details.
- No automatic repair or permission mutation was added.
- Updated package, GUI, Update Center and README version to 5.0.0-dev.7.

## Validation
- `python -m compileall -q .`: passed.
- `python -m unittest discover -s tests -v`: 204 tests passed.
- CLI profile listing and recommendation smoke tests: passed.
- Source scan for `shell=True`, `os.system`, `pkill` and `killall`: no matches in Python/shell sources.
- ZIP integrity: passed (`unzip -t`).

## Limitations
- Flatpak permission behavior was tested with mocked command outputs; not on a live Sober installation.
- `devices=dri` is a useful permission signal, not proof that the game uses hardware acceleration or a particular renderer.
- No live Roblox/Sober gameplay or FPS gain was measured.
- AppImageTool/PyInstaller availability has not changed; no AppImage was generated or tested.
