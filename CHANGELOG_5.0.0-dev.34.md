# PICHUSTRAP 5.0.0-dev.34

## Low-Impact Diagnostics
- Runtime diagnostics are now an explicit, one-shot operation rather than a suggested gameplay monitor.
- The GUI uses a 2-second, two-read CPU snapshot and a single memory read.
- Optional GPU and thermal sysfs polling is disabled in the low-impact GUI mode.
- The confirmation dialog instructs users to close Roblox/Sober before collecting a sample.
- Telemetry output declares its sampling budget, optional-sensor state, and non-continuous behavior.
- GPU/thermal fields are explicitly reported as omitted when disabled, not as zero or unsupported.
- No continuous polling, process inspection, game-time monitoring, profile application, or system configuration changes were added.
