# Build report — PICHUSTRAP 5.0.0-dev.5

## Scope
Phase 4 hardware telemetry expansion. All new collection is read-only and depends on values exposed by the Linux kernel and installed drivers.

## Changes
- `system_monitor.snapshot()` now exposes `gpu_details` alongside the existing GPU names.
- GPU details include DRM card name, PCI vendor/device IDs, bound kernel driver, PCI class, boot-VGA indicator and dedicated VRAM when exported by sysfs.
- Hardware Advisor and GPU Diagnostics display the additional information.
- Discrete classification is conservative: only a positive dedicated-VRAM sysfs value yields `discrete`; missing data remains `unknown`. Integrated graphics are not inferred from vendor or missing VRAM.
- No driver, graphics backend, VSync, power governor, system service or process changes.

## Validation
- Python compilation passed.
- Full automated suite: 197 tests passed.
- Added fixture tests for PCI IDs/driver/8 GiB VRAM and for unknown device type when VRAM is not exported.
- CLI profile and recommendation smoke tests passed.
- Safety scan found no `shell=True`, `os.system`, `pkill` or `killall` patterns in Python/shell sources.
- ZIP integrity check passed.

## Limitations
- GPU driver, PCI class and VRAM values are not available on every kernel/driver combination. Missing values are reported as unavailable, not guessed.
- No real Roblox/Sober session or FPS gain was measured. The FPS analyzer still analyzes user-imported CSV samples only.
- AppImage was not built or tested in this increment.
