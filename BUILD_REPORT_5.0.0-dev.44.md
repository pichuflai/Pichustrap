# Build report — PICHUSTRAP 5.0.0-dev.44

## Cambios
- Endurecimiento de entradas del MAX FPS Performance Engine.
- Validación de nombres de FastFlags y valores escalares en configuración actual y perfil objetivo.
- Rechazo de estructuras anidadas, tipos no admitidos y cadenas mayores a 4096 caracteres.
- Sin cambios automáticos en config.json, VSync, backend gráfico ni procesos.

## Alcance
El motor informa cambios y riesgos de configuración; no estima ni garantiza FPS. La lista de FastFlags conocidas sigue siendo un subconjunto conservador, no una garantía de vigencia de Roblox.

## Validación ejecutada
- `python -m unittest discover -s tests -q`: 377 tests aprobados.
- `python -m compileall -q .`: correcto.
- CLI `--help`: correcto.
- Importación de GUI: correcta.
- Smoke test GUI con Xvfb: inicio, actualización y cierre correctos.
- Escaneo de Python por `shell=True`, `os.system`, `pkill` y `killall`: sin coincidencias.
- Integridad ZIP: correcta.

## No verificado
- No se midieron FPS de Roblox/Sober en una partida real.
- No se comparó el rendimiento directamente contra Lution.
- No se generó AppImage.
