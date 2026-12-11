# PICHUSTRAP 5.0.0-dev.29

## Optimization History 2.0
- Added a bounded local history of successfully applied profiles, with timestamps, profile identity, before/after FFlags and selected graphics settings, and SHA-256 fingerprints.
- History is stored under the user's XDG state directory with restrictive permissions, atomic replacement, schema/size limits, and symlink/hardlink checks.
- Successful profile application through Quick Switch, LOW-END AUTO, and 2 GB RAM MODE is recorded only after the core configuration write succeeds. Simulations are not recorded.
- Each event references only the managed backup filename. Rollback requires a valid event backup, re-verifies integrity, checks Sober is stopped, asks for explicit confirmation, and uses the existing safe restore path.
- Added JSON and CSV export without automatically opening exported files.
- Profile Laboratory comparisons from imported MangoHud CSVs are retained as measured evidence, linked to matching profile events when names/IDs match. Regression counts include only explicit measured `worse_in_measured_metrics` results.
- No automatic profile selection, performance claim, VSync/backend change, or process termination was introduced.

## Validation
- Automated tests, static compilation, GUI smoke test, and archive integrity results are recorded in `BUILD_REPORT_5.0.0-dev.29.md`.
- No real Roblox/Sober gameplay test or AppImage build is claimed.
