# PICHUSTRAP 5.0.0-dev.33

## Runtime Telemetry 2.0

- Added a bounded, five-second, read-only Linux telemetry sample for aggregate CPU utilization, available RAM, load average, exposed GPU busy percentage, and exposed thermal zones.
- Added cautious findings for possible system pressure. GPU and thermal readings remain unavailable when the kernel/driver does not expose them.
- Added a non-blocking Performance-page action with a lifecycle guard that prevents closing PICHUSTRAP while sampling is active.
- Telemetry reads only aggregate `/proc` and `/sys` values; it does not inspect process names/command lines, capture FPS, attribute utilization to Roblox, or modify system settings.
- Added validation for sample duration and interval, and tests for missing/optional metrics.

## Limitations

- No real Roblox/Sober session was used for validation.
- GPU utilization and thermal sensors vary by kernel, hardware, and driver.
- A short system-wide sample cannot establish a game bottleneck or causal relationship.
- No AppImage was built in this development milestone.
