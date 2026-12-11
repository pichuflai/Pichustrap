# Manual — Pichustrap 4.0

## Start

1. Install Python 3, Tkinter and the project dependencies using `./install.sh`.
2. Launch with `./run.sh`.
3. Do not run Pichustrap with `sudo`.
4. The Dashboard summarizes Sober detection, CPU, available RAM, selected profile, GPU and config audit.

## Visual design

Pichustrap 3.2 uses a fixed dark glass-inspired appearance: graphite/blue-green layered surfaces, subtle borders, emerald accents and hover feedback. Tkinter does not provide native backdrop blur, so the interface approximates glass with lightweight layered colors rather than requiring a heavyweight GUI framework. There is no theme selector.

## Navigation

- **Dashboard:** system overview and quick access.
- **Performance:** profile selection, simulation, comparison and application.
- **FFlags Studio:** JSON editor, arbitrary custom flag names, validation, import/export and backup-before-save.
- **Performance Extras:** Sober native configuration options.
- **Texture Lab:** image conversion utility.
- **Theme Studio:** five interface palettes.
- **Mod Manager:** ZIP validation and safe install/uninstall through Sober asset_overlay.
  The current implementation rejects symlinked path components, validates archive path depth and size, publishes without replacing existing assets, and stages uninstall with registry rollback. Interrupted uninstall staging is reconciled the next time an install/uninstall operation runs for that overlay. The Pichustrap interprocess lock coordinates Pichustrap instances only; it is not a lock against arbitrary external programs.
- **System Monitor:** read-only telemetry.
- **Backup Manager:** backup history and restoration.
- **Hardware Advisor:** hardware recommendations and GPU diagnostics.

## Profile System 4.0

Seven built-in profiles plus CUSTOM are available: LOW, BALANCED, EXTREME, COMPETITIVE, VISUAL, POTATO PC, MAX FPS and CUSTOM. Each includes an ID, description, version, modification date, validated Sober settings and FFlags. CUSTOM is an empty template; create a custom profile or duplicate an existing preset to define values.

The profile manager supports creating, duplicating, editing custom profiles, renaming, deleting custom profiles, importing/exporting JSON, validation, comparing two profiles and comparing a profile against the current Sober config. Built-in profiles are immutable and cannot be deleted.

Quick Switch on Dashboard previews the differences first. Applying a profile requires confirmation, refuses to write while Sober/Roblox is running, creates a backup when config.json exists, validates values and writes atomically. The last selected profile is stored in the local Pichustrap settings directory. Hardware recommendations remain suggestions only.

The presets use Sober native settings and locally validated FFlags. Roblox only applies FFlags on its official allowlist, and Sober documents FFlags as experimental. No profile guarantees a particular FPS result. VISUAL may increase graphics cost; EXTREME and POTATO PC intentionally reduce visual quality. MAX FPS additionally forces `DFIntDebugFRMQualityLevelOverride=1`, which reduces render distance and overrides the in-game graphics slider until another built-in profile is applied. MAX FPS preserves the user-selected Vulkan/OpenGL backend because the faster backend is hardware- and driver-dependent. Switching to another built-in profile removes this preset-owned override while preserving unrelated custom flags.

## FFlags Studio

- **LOAD CONFIG:** loads the existing Sober JSON (including Sober's leading comment header).
- **VALIDATE:** checks JSON structure, Sober settings, FFlag key syntax and scalar JSON values.
- **IMPORT JSON:** imports a validated profile into the editor.
- **EXPORT JSON:** exports valid JSON.
- **CUSTOM FLAGS INFO:** explains custom flag behavior and limitations.
- **SAVE WITH BACKUP:** validates, asks for confirmation, backs up the existing config and writes atomically.

There is no local allowlist and no required Roblox prefix. Simple identifier keys such as `DisablePostFx`, `FLogRobloxTelemetry`, `FFlagExample` or `DFIntExample` are accepted. Values must be JSON scalars: boolean, integer, finite decimal or string. Nested objects, arrays and `null` are rejected as individual flag values. Known flags keep applicable type/range checks.

Acceptance by Pichustrap does **not** mean Roblox or Sober recognizes a flag. Unknown/experimental flags may be ignored, removed or cause unexpected behavior. Use trusted sources, keep a backup and test a small number of changes at a time.

## Performance Extras

Available controls:
- `graphics_optimization_mode`: `performance`, `balanced` or `quality`.
- `enable_gamemode`: Sober's GameMode integration.
- `enable_hidpi`: HiDPI scaling.
- `use_opengl`: compatibility backend. It is not a universal FPS boost.

The Apply action validates settings, checks that Sober is closed, creates a backup if the config exists and writes the settings. It does not change kernel parameters, CPU governors, services, drivers, swap or permissions.

## Persistent action bar

- **SAVE CONFIGURATION:** validates the active FFlags editor when that page is selected; otherwise it saves the native Sober controls. A backup is made before replacing an existing config.
- **SAVE & LAUNCH SOBER:** performs the same validation/backup/write sequence, then starts `org.vinegarhq.Sober` through Flatpak in a detached process.
- **EXIT:** asks for confirmation and closes the application. The application prevents exit during a tracked save/launch operation.

## Texture Lab

Select an image and choose palette size, output width/height and grayscale mode. The result is saved in `~/Pichustrap-Texture-Packs/`. The original image is never overwritten. This tool does not modify Roblox's installed assets.

## System Monitor

Read-only details include CPU model/class, CPU usage, thread count, RAM, swap, load average, free disk space, detected GPU, GameMode/Vulkan tool presence and Sober/Roblox process summaries. It does not inspect game memory, read FPS or terminate processes.

## Backup Manager

Backups are timestamped JSON files in `s4mi-backups/` beside the active config file. Select a backup and choose **RESTORE SELECTED**, or use **SAFE RESTORE LATEST** in Hardware Advisor. The current config is backed up before restoration. Restore is confined to the expected backup directory.

## Hardware Advisor

The advisor uses CPU and RAM heuristics to suggest a starting profile. GPU diagnostics query available system tools in read-only mode. Recommendations are advisory: they do not guarantee compatibility or increased FPS.

## Troubleshooting

- **Tkinter missing:** install `python3-tk` using apt.
- **Flatpak missing:** the GUI can still open; Sober detection/launch will report that Flatpak is unavailable.
- **Sober not installed:** install Sober separately from its official distribution instructions.
- **Config invalid:** use FFlags Studio to inspect the JSON; malformed existing config is not overwritten.
- **Cannot write config:** close Sober/Roblox and check user permissions on the config directory.
- **Restore rejected:** only backups inside the `s4mi-backups` folder for the configured Sober path are accepted.

## FPS Limiter (3.4.0)

En Performance, el selector inicia en **Sin límite** si `DFIntTaskSchedulerTargetFps` no existe en la configuración. Para limitar FPS, elegí explícitamente un preset (30, 60, 90, 120, 144, 165 o 240 FPS), seleccioná Personalizado para ingresar un entero entre 15 y 500, y guardá con SAVE CONFIGURATION o SAVE & LAUNCH SOBER. Elegir **Sin límite** quita el ajuste. Aplicar perfiles gráficos no crea ni modifica el límite FPS. Cerrá Sober/Roblox antes de escribir `config.json`.

El objetivo se guarda como `fflags.DFIntTaskSchedulerTargetFps`. Es una FastFlag no garantizada: Roblox/Sober puede ignorarla o cambiar su compatibilidad. El selector no garantiza alcanzar el valor elegido; el resultado depende del hardware, el monitor y la carga del juego.

## Sober Doctor

Sober Doctor performs read-only checks for Flatpak availability, Sober installation scope/version, config.json readability and local validation, configuration-directory permissions, Sober/Roblox processes and optional GameMode availability. It does not repair, install, change permissions or stop processes. Treat recommendations as guidance and review them before making changes.

## Theme Studio y Texture Lab 4.0

**Theme Studio** permite seleccionar Graphite, Midnight Blue, Emerald, Violet o High Contrast. La selección se guarda en `~/.config/pichustrap/ui_state.json` (o en `$XDG_CONFIG_HOME/pichustrap/ui_state.json`) y se carga al iniciar Pichustrap. El cambio no toca `config.json` de Sober.

**Texture Lab 4.0** acepta una o varias imágenes PNG, JPEG, WebP, BMP o TIFF. Elegí un preset Potato, Low o Balanced, ajustá la paleta/resolución si corresponde, opcionalmente convertí a escala de grises y elegí la carpeta de salida. Los archivos generados usan nombres libres para evitar sobrescrituras; las imágenes originales no se modifican.


## Mod Manager (4.3.0)

1. Use **IMPORT MOD ZIP** to validate and import a package into `${XDG_DATA_HOME:-~/.local/share}/pichustrap/mod-library/`.
2. Select the package and choose **INSTALL SELECTED**. Assets are copied into Sober's documented `~/.var/app/org.vinegarhq.Sober/data/sober/asset_overlay/` directory while preserving their relative paths.
3. Close and reopen Sober for changes to take effect.
4. Choose **UNINSTALL SELECTED** to remove the installed assets while keeping the ZIP package in Pichustrap's library. Choose **REMOVE FROM LIBRARY** only when you also want to delete the imported package.

Safety rules: archive traversal, absolute paths, symlinks, encrypted ZIPs, duplicate paths, excessive sizes and suspicious compression ratios are rejected. Installation never overwrites existing assets and rolls back newly created files if installation fails. The registry stores SHA-256 hashes. If an installed file was changed after installation, uninstall refuses to delete it and preserves the file. Existing assets that conflict with a mod must be handled manually; Pichustrap will not replace them.

Sober documents `asset_overlay` as a mirror of the Android client's asset tree; changes apply after restarting the app. Compatibility is asset-specific. In particular, sound replacements may not work when Android asset paths or formats differ. See the [VinegarHQ Asset Overlay guide](https://vinegarhq.org/Sober/Configuration/TipsAndTricks.html#asset-overlay).

## Session Tracker (4.4.0)

The Session Tracker observes whether a Sober/Roblox process is present while Pichustrap is running. It records the first observed start, the first observed stop, elapsed time, the currently selected profile and a limited snapshot of available system resources at session start. It does not inspect Roblox memory, identify individual experiences, or collect match statistics.

History is stored in `${XDG_STATE_HOME:-~/.local/state}/pichustrap/sessions.json`. The latest 500 completed sessions are retained. The recorded interval is approximate if Pichustrap is closed while Sober starts or exits.

## Temperature sensors

System Monitor reads temperature values from Linux `/sys/class/hwmon` when the kernel driver exposes them. Sensor labels and availability vary by hardware. `N/D` means no usable sensor reading was exposed; Pichustrap does not estimate temperatures.


## Network Analyzer (4.5.0)

1. Open **Network Analyzer** and enter a hostname or IPv4 destination.
2. Press **RUN 4-PACKET TEST**. The test runs in a background worker so the interface remains responsive.
3. Review destination status, average ICMP round-trip time and packet loss, then consult the local history.

The test uses the system `ping` utility (iputils on Linux) with four packets and a two-second per-reply timeout. If `ping` is unavailable, Pichustrap reports that no test was performed. ICMP may be filtered by a network or destination. Results do not represent the ping shown inside a Roblox experience and must not be interpreted as such. The history is local and retains up to 200 tests.


## Benchmark Center (4.6.0)

Open **Benchmark Center** and select **RUN BENCHMARK**. Tests run in a background thread so the interface remains responsive. CPU uses a bounded integer loop with three samples and reports the median duration and iteration rate. RAM allocates and touches 16 MiB by pages. Storage writes, flushes, syncs and reads an 8 MiB temporary file, then removes it. The latest 100 runs are retained locally. **EXPORT LATEST JSON** exports the most recent completed result to a location you choose.

The test is synthetic and does not measure Roblox FPS or game performance. Results are affected by background tasks, thermal throttling, memory pressure, filesystem caching and storage hardware. Avoid comparing numbers across different machines as if they were a standardized score. The test performs no system tuning and changes no persistent system settings.

## Hardware Intelligence 4.7.0

**Hardware Advisor 4.0** shows which readings are available and marks missing telemetry as unknown instead of inventing values. Temperature readings come from Linux hwmon where exposed by the hardware/driver; not every device exposes every sensor.

**Smart Optimizer** creates a read-only plan from the current system snapshot. Recommendations are suggestions to review manually. It does not close applications, change swap, kernel parameters, CPU governor, drivers, services or Sober settings.

**Crash Analyzer** opens a log/text file selected by the user and reads at most 5 MiB. It searches for common GPU, memory, permission, runtime and network error patterns. Matches are heuristic clues, not a definitive diagnosis. The file is not modified, and no content is transmitted.


## Mod Manager safety notes — 4.8.4

Install, uninstall and library-removal operations are serialized across Pichustrap processes. A package cannot be removed from the local library while it remains installed in Sober; uninstall it first. ZIP imports reject symbolic links, special Unix file types, unsafe paths and oversized archives. Existing assets are never overwritten, and uninstall preserves files whose hashes no longer match the installation record.

## Ecosystem 4.8.4

**Game Center** combines locally detected Sober/Flatpak status, the active Pichustrap profile, the configuration-file presence and recent Session Tracker records. The launch button uses the existing Sober launcher. Session records only reflect observed Sober process presence; they do not identify Roblox games, matches, account activity or friends. No private Roblox service is queried.

**Update Center** checks a release manifest only after you enter its HTTPS URL. Pichustrap does not ship with an assumed GitHub repository or release endpoint; configure the URL supplied by the project maintainer. The URL is stored in `${XDG_CONFIG_HOME:-~/.config}/pichustrap/update-center.json`. The manifest is UTF-8 JSON with this shape:

```json
{
  "version": "4.9.0",
  "download_url": "https://example.org/Pichustrap_4.9.0.zip",
  "sha256": "<64 hexadecimal characters>",
  "notes": "Release notes",
  "release_url": "https://example.org/releases/4.9.0"
}
```

`release_url` is optional. Manifest and download URLs must use HTTPS. The ZIP download is limited to 500 MiB and checked against the published SHA-256 plus ZIP integrity/size limits. The file is saved to a path you select and is **not installed or extracted automatically**. A valid hash proves that the bytes match the manifest, not that the publisher is trusted; obtain the manifest from the project's verified release source.

## Mod Manager safety notes — 4.8.4

ZIP import validates raw member paths, limits entry/file/expanded sizes, rejects unsupported compression and ambiguous Unicode/case aliases, and refuses file/directory collisions. Newly imported packages retain per-file SHA-256 values; installation checks the imported content tree before copying assets. Legacy schema-v1 packages remain readable, but packages imported before 4.8.4 do not have per-file hashes.

Uninstall is restricted to the canonical per-user Sober `asset_overlay` path recorded at install time. A registry entry that points elsewhere is rejected. The inter-process lock coordinates Pichustrap instances only; it cannot prevent an unrelated process from modifying the overlay concurrently.

Update Center SHA-256 confirms byte-for-byte consistency with the checksum supplied by the HTTPS manifest. It does not prove who published that manifest. Release signature verification is not configured in this version because no trusted public-key distribution mechanism is present.

Profile JSON imports are limited to 1 MiB and reject symlink/non-regular source files.


## Update Center and UI responsiveness — 4.8.6

### FPS limiter behavior — 4.8.7
The FPS selector defaults to **Sin límite** when `DFIntTaskSchedulerTargetFps` is absent. Applying a built-in or imported profile does not add or modify this flag. FPS caps are controlled from the dedicated FPS Limiter section; choose a preset or custom value and save to apply it, or choose **Sin límite** to remove it. Existing explicit values are preserved until the user changes them.

Update Center validates downloaded release ZIPs before publishing them to the selected destination. It rejects absolute/traversal paths, mixed or repeated separators, Unicode/case aliases, duplicate paths, file/directory collisions, symlinks and special files, encrypted entries, unsupported compression, suspicious compression ratios, and archives whose streamed content exceeds declared or configured size limits. ZIP entries are streamed for CRC validation; no extraction is performed. The verified temporary file is published with an atomic no-replace hard link, so a file created at the destination during the download is not overwritten. If the destination filesystem does not support hard links, publication fails safely.

Periodic system and Flatpak status collection now runs in a worker thread. Tkinter widgets and Tk variables are updated only by the main-thread queue poller. The launcher continues to invoke Flatpak with argument arrays (never a shell) and targets the exact Sober Flatpak application ID.
