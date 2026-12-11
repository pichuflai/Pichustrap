# PICHUSTRAP 5.0.0-dev.30

## Performance Intelligence 2.0

- Adds context-specific performance summaries based only on confirmed A/B comparisons of imported MangoHud CSV samples.
- Aggregates per-profile medians and observed spread for average FPS, 1% low, average frametime, P95, and P99.
- Separates results by game, scene, resolution, and display refresh rate; different contexts are never mixed.
- Requires at least three comparable A/B comparisons per profile/context before labeling evidence as a preliminary repeated trend.
- Persists bounded context and before/after metric values with each comparison so the intelligence view can be rebuilt from local history.
- CSV SHA-256 fingerprints prevent the same pair of source logs from inflating repeated-evidence counts; identical A/B inputs are rejected.
- Missing metrics remain unavailable. No universal winner, hardware extrapolation, causal claim, automatic profile selection, or profile application is produced.
- Adds a Performance Intelligence view to the Performance page.

## Validation scope

- Unit tests cover repeated-evidence thresholds, median/spread, context separation, missing metrics, and rejection of unconfirmed or non-CSV records.
- No real-device or in-game Roblox performance claim is made by this development build.
