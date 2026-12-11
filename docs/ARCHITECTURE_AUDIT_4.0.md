# Pichustrap 4.0 — Architecture audit and implementation plan

## Audited source

- Archive: `Pichustrap_3.4.0_Graphite_FPS_Limiter(1).zip`
- Baseline: Pichustrap 3.4.0
- Runtime: Python >= 3.10, Tkinter, Pillow
- Existing automated tests at the start of this continuation: 55 passed

## Current architecture

The project is a compact Python desktop application. `app.py` starts `s4mi_fflags.gui.App`; `gui.py` builds the Tkinter shell, navigation, pages, and event handlers. `core.py` owns Sober configuration parsing, FFlag and native-setting validation, three canonical performance profiles, atomic writes, backups, profile application, auditing, comparison, and restore. Services currently cover Sober/Flatpak detection and launch, hardware telemetry, resource advice, profile import/export, backup listing/restoration, texture image processing, and configuration validation. `cli.py` exposes command-line operations. Build/install scripts and a Universal AppImage builder are present.

## Existing capabilities to preserve

- Dashboard, Performance, FFlags Studio, Performance Extras, Texture Lab, System Monitor, Backup Manager, Hardware Advisor.
- LOW, BALANCED, EXTREME profiles and legacy aliases.
- Configurable FPS target and unlimited mode.
- FFlag and Sober-native-setting validation, import/export, and atomic writes.
- Timestamped configuration backups and constrained backup restoration.
- Read-only CPU/RAM/GPU/process telemetry and hardware recommendations.
- Texture derivative generation that does not overwrite source images.
- CLI, AppImage build tooling, existing documentation and tests.

## Baseline validation

Command: `python3 -m unittest discover -s tests -v`

Result: **46 tests passed**. No existing test failed in the audit environment.

## Findings and risks

1. The graphical entry point is Tkinter and most view construction and event handling is concentrated in `s4mi_fflags/gui.py`. New pages should be extracted incrementally rather than replacing the GUI wholesale.
2. `sober_manager.detect()` uses `flatpak info APP_ID`, while `launch_sober()` explicitly invokes `flatpak run --user`. This does not adequately model user-vs-system installation scope.
3. Existing launch flow starts Sober but does not expose a complete lifecycle state machine, duplicate-instance check, or verified Roblox session lifecycle.
4. Existing monitor telemetry is read-only and correctly allows unavailable values. GPU temperature and trustworthy in-game FPS are not universally available and must remain optional.
5. Profiles are currently defined in `core.py` as three built-in presets; JSON profile files mirror those three. Custom profile lifecycle and profile-scoped mods/textures are not yet implemented.
6. Existing services are useful foundations, but Mod Manager, Sober Doctor, session history, network history, theme editor, marketplace, cloud sync, and update center are not present as complete features.
7. Some operations in the GUI currently execute synchronously. New process checks and long-running operations must move off the Tkinter event thread.
8. Flatpak/Sober cannot be assumed to expose reliable in-game FPS, per-game network ping, or arbitrary mod hooks. Such metrics/features must be conditional on a real supported data source.

## Phase 1 implementation plan

### Launcher Foundation

1. Add a dedicated launcher service with explicit states, Flatpak installation-scope detection, running-instance inspection, and safe launch validation.
2. Integrate launcher operations with the GUI asynchronously; do not block Tkinter.
3. Redesign Home as the central launcher dashboard while retaining existing pages and actions.
4. Extend profile management with seven profile identities, custom profile CRUD/import/export, validation, profile comparisons, Quick Switch and backward-compatible resolution of existing names.
5. Add Quick Switch through the existing validation/backup/atomic-write pipeline.
6. Reuse system monitor and hardware advisor data; display unavailable telemetry as unavailable, never fabricated.
7. Extend FFlags and Backup workflows only where current APIs do not already provide the behavior.
8. Add Sober Doctor as read-only diagnostics; no repair actions are exposed in this phase.

### Planned files

- Modify: `s4mi_fflags/gui.py`, `s4mi_fflags/core.py`, `s4mi_fflags/services/sober_manager.py`, `s4mi_fflags/services/profile_manager.py`, `s4mi_fflags/services/backup_manager.py`, `README.md`, `MANUAL.md`, and `pyproject.toml` only if dependencies are justified.
- Add: `s4mi_fflags/services/launcher.py`, `s4mi_fflags/services/sober_doctor.py`, extracted UI modules under `s4mi_fflags/ui/`, profile JSON files for new built-ins, and focused tests.
- Preserve: CLI behavior, existing profile aliases, current config format, AppImage scripts, and existing tests.

## Later phases

- Phase 2: Mod Manager, advanced Texture Lab, Theme Studio.
- Phase 3: System Monitor expansion, Benchmark Center, Network Analyzer, Session Tracker.
- Phase 4: Smart Optimizer, Hardware Advisor expansion, Crash Analyzer.
- Phase 5: Marketplace architecture, optional Config Cloud adapter, Update Center.

Marketplace and cloud features remain offline/local-first until a real trusted service endpoint and distribution model are selected. No mock downloads or fake synchronization will be presented as implemented.
