# PICHUSTRAP 5.0.0-dev.15

## Phase 6 — Visual collection management

- Replaced the read-only collection listing action with a dedicated collection manager window.
- Added collection membership editing with multi-selection, including removal of packages from a collection and adding currently imported packages.
- Added rename and delete actions.
- Collection deletion removes metadata only; imported packages and installed overlay files remain untouched.
- Collection edits use the existing atomic registry writer and validate package availability before saving.
- No collection action automatically installs, activates, or uninstalls a mod.

## Validation scope

Python compilation, automated test suite, CLI help, safety-pattern scan, and ZIP integrity are checked for this build. GUI behavior still requires a real desktop smoke test; Sober/Roblox runtime behavior is not claimed.
