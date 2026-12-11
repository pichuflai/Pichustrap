# PICHUSTRAP 5.0.0-dev.50 — MAX FPS Engine: Bottleneck Diagnostics & Explainable Recommendations

- **Hardware Telemetry Expansion (`system_monitor.py`)**:
  - Added cached read-only detection for Linux distribution (`/etc/os-release`), desktop environment (`XDG_CURRENT_DESKTOP` / `DESKTOP_SESSION`), display server (`x11` / `wayland` / `unknown`), and best-effort active screen resolution and refresh rate (`xrandr` / `wlr-randr` when a display session is active).
  - Added diagnostic-only detection of external heavy RAM consumers (`_external_heavy_processes`) reading only `/proc/<pid>/comm` (never command-line arguments) and skipping Sober/Roblox processes.
- **Bottleneck Diagnostics (`hardware_intelligence.py`)**:
  - Implemented `diagnose_bottlenecks(info)` across 9 areas (`cpu`, `gpu`, `ram`, `vram`, `temperature`, `graphics_driver`, `resolution`, `graphical_environment`, `external_processes`).
  - Differentiates strictly between `confirmed_issue`, `possible_limitation`, `insufficient_evidence`, and `information_unavailable`, never attributing bottlenecks without evidence or scoring GPUs by vendor.
- **Explainable Recommendations (`hardware_intelligence.py` & `gui.py`)**:
  - Enriched `build_hardware_intelligence` recommendations with all 7 explainability fields (`reason`, `expected_benefit`, `available_evidence`, `compatibility`, `tradeoffs`, `confidence`, `revert_instructions`), keeping `automatic: False` and avoiding FPS promises.
  - Wired OS/distro, display server/environment, display mode, bottleneck diagnostics, and explainable recommendation details into Hardware Advisor (`refresh_advisor`) in `gui.py`.
- Added unit tests in `tests/test_services.py`, `tests/test_hardware_intelligence_v2.py`, and `tests/test_ui_contract.py`, and advanced package/project version to `5.0.0-dev.50`.

No Roblox settings, Fast Flags, Sober permissions, profiles, or user configuration are changed.
