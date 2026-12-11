# PICHUSTRAP 5.0.0-dev.52 — Release Consistency & CI Hardening

- Fixed Update Center's built-in current-version value: it now imports the canonical package version instead of remaining pinned to an old development release.
- Added a regression test ensuring Update Center and the application always report the same version.
- Updated the README's release heading to dev.52.
- Expanded GitHub Actions validation to compile the project and smoke-test CLI help before running the unit suite.
- Preserved opt-in update checks, HTTPS-only downloads, Ed25519 manifest verification, SHA-256 checks, and manual installation.

No user profiles, Roblox settings, Fast Flags, Sober permissions, drivers, services, or system configuration are modified.
