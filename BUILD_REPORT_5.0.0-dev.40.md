# Build report — PICHUSTRAP 5.0.0-dev.40

## Cambios
- Cadencia de refresco adaptativa a recursos ya detectados mientras Sober está activo.
- Equipos con <= 4 GiB de RAM o <= 2 CPU lógicas: 60 s; equipos dentro de <= 8 GiB o <= 4 CPU lógicas: 50 s; hardware capaz o desconocido: 45 s.
- En reposo se conserva el intervalo de 15 s; ventana minimizada conserva 60 s.
- El backoff por errores continúa limitado a 120 s.
- La política es pura: no ejecuta comandos, no consulta sensores y no altera procesos, prioridades, VSync, backend ni límites FPS.
- Se usan únicamente datos del snapshot ya existente; no se agregan sondeos ni telemetría continua.

## Validación ejecutada
- `python -m unittest discover -s tests -q`: 361 tests aprobados.
- `python -m compileall -q .`: correcto.
- Importación de GUI: correcta.
- Smoke test con Xvfb: inicio, actualización y cierre correctos.
- Versiones del paquete y Update Center: ambas `5.0.0-dev.40`.
- Escaneo de Python por `shell=True`, `os.system`, `pkill` y `killall`: sin coincidencias.
- Integridad ZIP: verificada al empaquetar.

## No verificado
- No se midió ahorro real de CPU/RAM ni FPS en hardware físico.
- No se probó una partida real de Roblox/Sober.
- No se generó AppImage.
