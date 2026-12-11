# Pichustrap 2.7 — Build and test report

Date: 2026-12-09

## Source audit

- Opened and inspected the supplied `S4MI_2.5_CELERON_UNIVERSAL.zip` archive.
- Preserved the existing `s4mi_fflags` package architecture, CLI, Tkinter GUI, Pillow Texture Lab, Sober detection, backup logic, tests and packaging scripts.
- Extended core profiles, validation, services, GUI, CLI and documentation.

## Automated verification

- `python -m compileall -q .`: passed.
- `python -m unittest discover -s tests -v`: 30 tests passed.
- Imported `s4mi_fflags.core`, `s4mi_fflags.gui` and `s4mi_fflags.cli`: passed.
- CLI profile listing: passed.
- EXTREME profile dry-run: passed; no config file written.
- GUI smoke test under Xvfb: passed; Tk window initialized and all 8 tabs were created, including Temas. All 6 themes (Oscuro, Claro, Azul océano, Violeta, Rojo, Ámbar) were applied in sequence and persisted successfully.

## Not verified

- The GUI smoke test used a virtual X server; visual appearance, user-driven interaction, and behavior on a physical Linux Mint XFCE desktop still need a real-device check.
- No AppImage artifact was produced: neither `appimagetool` nor PyInstaller is installed in this environment, and external downloads are unavailable. The AppImage build therefore remains pending; no AppImage runtime smoke test was possible.
- No physical Linux Mint XFCE machine, actual Sober installation, GPU driver matrix, or in-game FPS benchmark was available. Do not interpret passing unit tests as proof of an FPS increase or Sober runtime compatibility.

## Fast Flag provenance

The local schema is based on Roblox's official allowlist announcement dated 2025-09-29, rechecked against the accessible official announcement on 2026-12-09. Roblox explicitly says the allowlist may change. Sober's own docs caution that FFlags are experimental and recommend using its settings menu where possible. See README for source URLs and limitations.

## Cambio posterior: botón MAX FPS
- Añadido botón dedicado `⚡ MAX FPS` en la barra superior.
- Aplica el perfil `extreme` mediante la misma ruta validada del core; bloquea la escritura si detecta procesos Sober/Roblox activos y requiere confirmación.
- Conserva el backup automático existente. Se documenta el sacrificio visual del nivel de textura 0 y la ausencia de garantías de FPS.

## Cambio posterior: marca y temas
- La interfaz, el paquete de distribución, el nombre CLI y el acceso de escritorio pasan a llamarse Pichustrap. Se conserva el nombre interno `s4mi_fflags` para mantener compatibilidad de imports y pruebas.
- Nueva pestaña Temas con seis paletas completas, cambio instantáneo y persistencia independiente en `~/.config/pichustrap/ui.json`.
- Texture Lab guarda ahora sus resultados en `~/Pichustrap-Texture-Packs/`.
- Verificación: `compileall`, 30/30 tests y smoke test Xvfb con los seis temas y las ocho pestañas.
- Verificación tras el cambio: `compileall` y 30/30 tests pasan.


## Cambio posterior: Hardware Advisor 2.7
- Añadido asesor de hardware de solo lectura: CPU, RAM y presencia de SSE4.2. Recomienda ULTRA LOW para CPU de entrada o RAM <= 4 GiB y modo 2 GB para aproximadamente 2 GiB.
- Añadido 2 GB RAM MODE (perfil ULTRA LOW), GPU Diagnostics (consultas opcionales a `vulkaninfo`/`glxinfo`) y SAFE MODE para restaurar el backup más reciente con backup previo.
- Añadidos comandos CLI `recommend` y `gpu-diagnostics`.
- Verificación 2.7: `compileall` correcto, 33/33 pruebas aprobadas, CLI `recommend` y `gpu-diagnostics` ejecutados, GUI inicializada bajo Xvfb con 9 pestañas y Hardware Advisor visible.
- El asesor no promete FPS, no libera RAM mágicamente y no cambia swap, drivers, servicios, kernel, governor ni procesos.
