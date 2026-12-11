# Pichustrap 5.0.0-dev.8

## Smart Optimizer 2.0 — evidence-backed planning

- Expanded the read-only optimization planner with RAM/swap pressure correlation, CPU sample quality, load average, disk headroom and GPU driver metadata checks.
- Added severity summary and data-quality disclaimer to the Smart Optimizer page.
- Recommendations cite the observed Linux source where available and distinguish warning signals from confirmed bottlenecks.
- Missing telemetry remains unknown; the planner never applies changes or closes processes.
- Explicitly excludes automatic changes to VSync, graphics backend, drivers, kernel, governor, services and Sober configuration.

## Validation

- Full automated test suite: 207 tests passed.
- Python compileall: passed.
- GUI runtime on a real display and Sober/game performance: not tested in this build environment.
- AppImage: not generated or validated in this milestone.
