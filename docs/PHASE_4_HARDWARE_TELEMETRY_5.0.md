# Phase 4 — Hardware telemetry

Pichustrap now supplements GPU PCI detection with read-only Linux sysfs details. When exposed by the kernel it reports the bound driver, PCI class, boot VGA status and dedicated VRAM.

**Classification policy:** a GPU is called `discrete` only when a positive dedicated-VRAM value is exported. Missing VRAM does not imply integrated graphics; the type stays `unknown`. This avoids misleading classifications across Intel, AMD and NVIDIA hardware.

The data is diagnostic only. It does not select a graphics API, change drivers, alter VSync, set power governors, stop processes or promise FPS gains. Driver and VRAM availability vary by kernel and GPU driver.
