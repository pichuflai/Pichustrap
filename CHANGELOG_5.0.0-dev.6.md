# PICHUSTRAP 5.0.0-dev.6

## Fast Flags: allowlist warnings
- FFlags Studio now distinguishes flags without a local type schema from flags outside the local snapshot of Roblox's published allowlist.
- Validation warns that out-of-allowlist flags may be ignored by Roblox.
- Flags are preserved; Pichustrap does not silently delete or rewrite user entries.
- The allowlist is explicitly treated as a snapshot that can change, not a live runtime verification.

## MAX FPS consistency
- Corrected the built-in MAX FPS description: applying the profile does not change VSync, renderer backend, or the user's explicit FPS limiter selection.

## AppImage builder hardening
- Added bounded AppImageTool download (80 MiB maximum), a 30-second network timeout and ELF header validation.
- A supplied local AppImageTool is also checked before execution.
- Desktop entry now launches AppRun and is installed in the conventional applications directory inside AppDir.
- Added ZIP path-traversal tests for the source extractor.

## Validation
- Python compilation passed.
- Full automated suite: 201 tests passed.
- AppImageTool is not installed in the build environment and PyInstaller is unavailable; therefore no AppImage was generated or claimed as tested in this increment.
- No real Roblox/Sober FPS measurement was performed.
