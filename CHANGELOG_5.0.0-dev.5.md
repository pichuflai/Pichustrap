# PICHUSTRAP 5.0.0-dev.5

## Hardware telemetry expansion
- Added read-only per-GPU sysfs details: PCI vendor/device IDs, driver, PCI class, boot VGA indicator and dedicated VRAM when the kernel exports it.
- Hardware Advisor and GPU Diagnostics expose the additional details.
- A GPU is marked discrete only when the kernel reports dedicated VRAM; otherwise its device type remains unknown. No integrated-GPU guess is made.
- No changes to drivers, graphics backend, VSync, power governor, services or running processes.

## Validation
- Added sysfs fixture tests for confirmed dedicated VRAM and unknown device type when VRAM is unavailable.
- This release does not claim in-game FPS gains or automatic FPS capture.
