# Build report — PICHUSTRAP 5.0.0-dev.39

## Cambios
- Snapshot dividido entre hechos de hardware cacheados (TTL de 120 segundos) y métricas dinámicas consultadas en cada refresco.
- El refresco automático mientras Sober está detectado omite el barrido de sensores térmicos.
- System Monitor incluye un escaneo completo manual que fuerza actualización de hardware y sensores.
- El escaneo no altera procesos, prioridades, servicios, VSync, backend gráfico ni límites FPS.

## Validación ejecutada
- `python -m unittest discover -s tests -q`: 355 tests aprobados.
- `python -m compileall -q .`: correcto.
- Importación de GUI: correcta.
- Smoke test con Xvfb: inicio, navegación por las 18 páginas y cierre correctos.
- Escaneo de Python por `shell=True`, `os.system`, `pkill` y `killall`: sin coincidencias.
- Integridad ZIP: comprobada.

## No verificado
- No se midió ahorro real de CPU, RAM, energía ni FPS en hardware físico.
- No se probó una partida real de Roblox/Sober.
- No se generó AppImage.
- `app.py` es el lanzador gráfico, no un CLI: `--help` intenta iniciar Tk y requiere display.
