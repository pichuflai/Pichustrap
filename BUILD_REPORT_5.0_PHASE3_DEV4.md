# Build report — PICHUSTRAP 5.0.0-dev.4

## Scope
Phase 3 continuation: imported frame telemetry analysis. This is not a live capture engine.

## Changes
- Added `fps_analyzer` for bounded, user-selected CSV analysis with FPS/frametime column detection, including metadata preambles used by versioned logs.
- Calculates average FPS, minimum FPS, average frametime and P95/P99 frametime; 1% low is only reported with at least 1,000 valid samples.
- Derives FPS from frametime or frametime from FPS only when the corresponding column is absent, and labels the derivation.
- Added CSV import and results to Session Tracker.
- Added input limits: 20 MiB and 1,000,000 rows.
- Updated project version to 5.0.0-dev.4.
- Corrected README statements that previously described automatic VSync changes; profiles do not alter VSync.
- Corrected CPU model classification so AMD EPYC model names containing “80-Core” are not misclassified as Intel Core CPUs.

## Validation
Passed: `python -m compileall -q .`; `python -m unittest discover -s tests -v` (195 tests); CLI profile listing and recommendation smoke tests; safety scan for `shell=True`, `os.system`, `pkill` and `killall`. Package ZIP integrity check: passed (`unzip -t`).

## Limitations
- No live FPS capture is performed. User must import a compatible CSV containing per-frame FPS or frametime samples.
- A CSV from another overlay or exporter may need compatible column names (`fps`, `framerate`, `frame_rate`, `frametime`, `frame_time`, etc.).
- 1% low is calculated as 1000 divided by the mean of the slowest 1% frametime samples; it is withheld below 1,000 valid samples.
- No real Roblox/Sober game session was available for validation.
- No AppImage built or tested in this increment.
