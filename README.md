# Pichustrap 5.0.0-dev.52 — MAX FPS Engine

**Pichustrap 5.0.0-dev.52** is a Linux desktop suite for managing Roblox through Sober (Flatpak). It uses Python 3.10+, Tkinter and Pillow, with separate services for launching, configuration, profiles, backups, monitoring and texture processing.

> Pichustrap does not guarantee higher FPS. Fast Flags are experimental: Roblox/Sober may ignore, remove or change their behavior. Keep backups and test changes individually.

## Phase 1 — Launcher and Profile System

- Sober/Flatpak detection for user and system installations, version reporting and running-instance inspection.
- Safe PLAY/STOP actions for the Sober Flatpak application, duplicate-launch prevention and background operations.
- Eight built-in profiles plus CUSTOM: LOW, BALANCED, EXTREME, COMPETITIVE, VISUAL, POTATO PC and MAX FPS.
- Persistent custom profiles with create, duplicate, edit, rename, delete, import, export and validation.
- Profile-to-profile and profile-to-current-config comparison, dry-run preview, Quick Switch and last-selection persistence.
- Read-only Sober Doctor diagnostics for Flatpak, Sober, config validation, permissions and optional GameMode availability.
- Dashboard System Overview with measured CPU load, RAM availability, GPU detection, Sober version/scope and active profile; unavailable metrics remain explicitly unavailable.

Built-in presets use locally validated settings and supported Roblox rendering flags. MAX FPS and MAX FPS EXTREME reduce graphics workload without forcing Vulkan/OpenGL, changing VSync, imposing an FPS cap, changing the CPU governor or terminating processes. The user-selected backend and explicit FPS setting are preserved. Roblox may ignore flags that are not in its current allowlist; no profile guarantees a specific FPS result. CUSTOM is an empty template; create a user profile or duplicate a preset to define its settings.

## Existing features preserved

- Dashboard, Performance Center, FFlags Studio and Performance Extras.
- Texture Lab, System Monitor 4.0, Session Tracker, Network Analyzer, Benchmark Center, Backup Manager and Hardware Advisor.
- LOW/BALANCED/EXTREME settings and legacy profile aliases.
- FFlag and Sober-native-setting validation, import/export and atomic writes.
- Timestamped config backups and constrained backup restoration.
- Read-only CPU/RAM/GPU/process telemetry and hardware recommendations.
- Game Center with local Sober status, profile shortcuts and Session Tracker history.
- Mod Manager community catalog: local JSON validation/search and opt-in HTTPS package downloads with public-IP pinning, size/SHA-256 checks, and hardened ZIP import into the local library only. Community publisher identity and package safety remain unverified; no automatic installation or execution.
- Update Center with opt-in HTTPS manifest checks and SHA-256/ZIP validation before manual installation.
- Texture derivative generation without overwriting source images.
- CLI, AppImage build tooling, existing documentation and tests.

## Requirements

- Linux Mint or another Linux distribution with Python 3.10+.
- Tkinter (`python3-tk` on Linux Mint).
- Pillow 10–12 (installed in the project virtual environment).
- Flatpak and Sober are optional to open Pichustrap; required to launch Sober.

Run as your logged-in user. **Do not use `sudo` to launch Pichustrap.**

## Install on Linux Mint

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk
chmod +x install.sh run.sh
./install.sh
./run.sh
```

## CLI examples

```bash
./run.sh --cli profiles
./run.sh --cli sober
./run.sh --cli audit
./run.sh --cli recommend
./run.sh --cli gpu-diagnostics
./run.sh --cli apply --profile competitive --dry-run
./run.sh --cli apply --profile low
./run.sh --cli compare --profile visual
./run.sh --cli backups
./run.sh --cli export-profile --profile extreme --output extreme.json
./run.sh --cli validate-profile extreme.json
```

Legacy aliases `ultra_low`, `performance`, `celeron` and `potato` map to LOW; `quality` maps to BALANCED.

## Profile storage

User profiles and the last-selected profile are stored under `${XDG_CONFIG_HOME:-~/.config}/pichustrap/`. Set `PICHUSTRAP_PROFILE_DIR` to use a different profile directory (useful for portable installs and tests). Built-in profiles are immutable and shipped with the application. Importing a profile only adds it to the local library; it does not apply it to Sober.

## VSync controls (4.8.13–5.0.0-dev.8)

MAX FPS does not modify VSync. The manual controls remain available in **Sober Doctor** and are independent of performance profiles.

Open **Sober Doctor** and choose **DESACTIVAR VSYNC EN SOBER** or **RESTAURAR VSYNC**. The change uses per-user Flatpak environment overrides scoped to `org.vinegarhq.Sober`: `vblank_mode=0` for Mesa OpenGL and `MESA_VK_WSI_PRESENT_MODE=immediate` as a Vulkan presentation request. Close Sober/Roblox first and restart Sober after applying. Vulkan behavior depends on the Mesa driver/backend; no FPS increase is guaranteed and tearing may occur. The restore action removes only these two Pichustrap-managed variables. Linux Mint's global compositor/display settings are not changed.

## Sober configuration and safety

Default configuration path:

```text
~/.var/app/org.vinegarhq.Sober/config/sober/config.json
```

For testing or a custom installation:

```bash
SOBER_CONFIG=/path/to/config.json ./run.sh
```

Before writing, Pichustrap validates the JSON object and FFlags, checks that Sober/Roblox are not running, creates a timestamped backup when the target exists, then writes a temporary file and atomically replaces the configuration.

The FFlags validator does not enforce a Roblox allowlist or require a Roblox prefix. It accepts simple identifier keys and JSON scalar values (boolean, integer, finite decimal or string). Known keys retain local type/range checks. A valid custom key is not proof that Roblox or Sober recognizes that flag.

Sober Doctor is read-only. It reports findings and recommendations but does not install packages, alter permissions, repair files or stop processes.

## Inicio rápido (sin AppImage)

No hace falta compilar ni crear un AppImage. En Linux Mint, instalá las dependencias una sola vez:

```bash
sudo apt update
sudo apt install python3 python3-tk python3-pil
```

Extraé la carpeta y ejecutá cualquiera de estos comandos desde ella:

```bash
./pichustrap
# o
./run.sh
# o, directamente
python3 app.py
```

Para usar la interfaz de comandos:

```bash
./pichustrap --cli profiles
./pichustrap --cli sober
```

El AppImage queda como formato opcional de distribución; no es necesario para ejecutar, probar ni usar Pichustrap desde el código fuente.

## Testing

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q .
```

## License

See `LICENSE`.


## Personalization (4.3.0)

- **Theme Studio:** five validated interface palettes (Graphite, Midnight Blue, Emerald, Violet and High Contrast). The choice is stored separately under the user's XDG configuration directory and takes effect on the next launch.
- **Texture Lab 4.0:** batch image conversion, Potato/Low/Balanced presets, grayscale option and selectable output directory. Inputs are prevalidated before batch output is written; source images are never overwritten.
- Theme selection changes only Pichustrap's interface. It does not modify Roblox assets, Sober settings or Fast Flags.


## Mod Manager (4.3.0)

- Imports and validates ZIP packages in `${XDG_DATA_HOME:-~/.local/share}/pichustrap/mod-library/`.
- Installs assets into Sober's documented `~/.var/app/org.vinegarhq.Sober/data/sober/asset_overlay/` tree, preserving relative paths.
- Never overwrites existing files or follows symlinks; failed installs roll back files created by that operation.
- Tracks installed files and SHA-256 hashes. Uninstall preserves any file changed since installation and refuses partial removal.
- Restart Sober after installation or uninstallation. Mod compatibility remains asset- and client-version-specific.


## Monitoring (4.4.0)

- **System Monitor:** read-only CPU/RAM/disk/GPU/process telemetry plus Linux hwmon temperature channels when exposed by the kernel and hardware driver. Missing sensors are shown as unavailable; sensor labels are hardware-dependent. No FPS or in-game ping is fabricated.
- **Session Tracker:** records Sober process presence transitions, observed start/end timestamps, duration, selected profile and a small resource snapshot at session start. History is stored at `${XDG_STATE_HOME:-~/.local/state}/pichustrap/sessions.json` and retains the latest 500 completed sessions.
- **FPS Stability:** imports user-provided MangoHud-style CSV logs and calculates average/minimum FPS, 1% low (only with at least 1,000 valid samples) and frametime average/P95/P99. Pichustrap does not inject a capture hook or claim live FPS access; metrics are calculated only from valid samples present in the imported file. CSV imports are limited to 20 MiB and 1,000,000 rows.
- Session duration is based on Pichustrap polling. If Pichustrap is closed while Sober starts or stops, the recorded interval can be approximate; no Roblox match metadata is collected.
- Temperature readings use Linux hwmon `temp*_input` channels where available. Hardware drivers do not expose the same sensors on every machine; see the [Linux kernel hwmon ABI](https://www.kernel.org/doc/html/latest/hwmon/sysfs-interface.html).

## FPS Stability (5.0.0-dev.8)

To collect data, MangoHud must already be working in the target application. Configure a writable output folder in `~/.config/MangoHud/MangoHud.conf`, for example:

```ini
output_folder=/home/USER/Documents/mangohud-logs
toggle_logging=Shift_L+F2
log_interval=100
```

Replace `USER` with the local account name and create the folder first. In the game, use MangoHud's logging hotkey to start and stop a recording, then import the generated per-sample CSV in **Session Tracker → FPS Stability**. MangoHud documents `output_folder` as required and `Shift_L+F2` as its default logging toggle. This does not install or inject MangoHud into Sober; verify that the overlay is actually active in the game before recording. [MangoHud FPS logging documentation](https://github.com/flightlessmango/MangoHud#fps-logging).

Pichustrap calculates average/minimum FPS and frametime average/P95/P99 from the imported samples. 1% low is withheld until at least 1,000 valid samples exist. The analyzer supports metadata preambles in versioned logs, limits input to 20 MiB / 1,000,000 rows, and never creates FPS values when the CSV has no valid sample data. It does not capture live FPS and does not modify VSync, FPS limits or graphics backends.

## Network Analyzer (4.5.0)

- Runs an explicit, bounded four-packet ICMP test against a user-entered host. `ping` is invoked with an argument list (never through a shell), no elevated privileges, a bounded packet count and timeout.
- Shows measured RTT and ICMP packet loss only when the local `ping` utility returns parseable statistics. If `ping` is missing, the module reports that the test is unavailable rather than fabricating a result.
- Stores up to 200 local test records at `${XDG_STATE_HOME:-~/.local/state}/pichustrap/network-history.json`.
- ICMP filtering can make a destination appear unreachable even while other services work. These measurements are external diagnostics, not Roblox in-game latency. Tests run only after the user presses the button.


## Benchmark Center (4.6.0)

Benchmark Center runs bounded local synthetic tests: a repeated integer workload for CPU, page-touching allocation for RAM, and a temporary-file write/fsync/read test for storage. The default run uses three CPU samples, 16 MiB of RAM and an 8 MiB temporary disk file. Resource limits prevent oversized requests; the temporary file is removed even when a test fails. Results are stored locally (latest 100) in `${XDG_STATE_HOME:-~/.local/state}/pichustrap/benchmark-history.json` and the latest result can be exported as JSON.

These tests do not measure Roblox FPS, game frame time, in-game network latency or actual game performance. Values vary with background load, thermal state, filesystem cache and storage device. Compare runs on the same machine under similar conditions; do not treat the output as a universal score or a guaranteed performance gain.

## Phase 4 — Hardware Intelligence (4.7.0)

- Hardware Advisor assessment for CPU, RAM, GPU, available hwmon temperatures and free HOME filesystem space.
- Smart Optimizer produces explainable, preview-only recommendations; it does not apply changes or terminate applications.
- Crash Analyzer examines only a log file explicitly selected by the user (maximum 5 MiB); no logs are uploaded.


## Game Center and Update Center

Game Center displays locally observed Sober/Flatpak status, the active profile and recent Pichustrap session records. It does not access private Roblox services or account/game data.

Update Center requires an HTTPS release-manifest URL supplied by the project maintainer; no repository URL is assumed. It checks release metadata and can download a ZIP to a user-selected location after explicit confirmation. The archive is checked against the manifest SHA-256 and ZIP integrity limits, but is never installed automatically. See `MANUAL.md` for the manifest format and security notes.


## Hardware telemetry (5.0.0-dev.8)

Hardware Advisor and GPU Diagnostics can show PCI IDs, the active kernel driver, PCI class, boot-VGA indicator and dedicated VRAM when Linux exports those values. A GPU is only labelled discrete when dedicated VRAM is positively reported; otherwise its type remains unknown rather than guessing integrated graphics. This is read-only diagnostics and does not change drivers, backend, VSync or power settings.

### Community mod version comparison (dev.19)
Community downloads imported from a catalog retain their declared publisher/catalog/mod identity, version and the archive SHA-256 that was checked during download. `COMPARE LIBRARY` compares these records with a selected catalog snapshot. Only strict `major.minor.patch` SemVer values are ordered; opaque versions remain unknown. A same-version hash change is flagged rather than treated as a normal update. Comparisons are read-only: earlier ZIP packages remain separately stored, and no update is installed automatically. Publisher identity and game compatibility remain unverified.
