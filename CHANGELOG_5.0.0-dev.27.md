# PICHUSTRAP 5.0.0-dev.27

## FPS Coach — evidence-based telemetry interpretation

- Added `services/performance_coach.py` to interpret imported MangoHud-compatible CSV reports alongside a local hardware snapshot.
- Detects a large average-FPS vs 1% low gap when the analyzer has enough samples.
- Highlights P95/P99 frametime tail spikes without assigning an unsupported CPU/GPU cause.
- Adds a cautious RAM-pressure correlation when a current system snapshot reports low available memory.
- Integrated `FPS COACH · IMPORT CSV` into the existing Performance page; the 18-page navigation is unchanged.
- The coach is read-only: it does not apply profiles, alter FFlags, change VSync or force a graphics backend.
- Explicitly distinguishes imported in-game telemetry from synthetic local benchmarks and does not invent unavailable metrics.
