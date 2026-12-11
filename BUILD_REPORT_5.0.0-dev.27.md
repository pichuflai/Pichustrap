# Build report — PICHUSTRAP 5.0.0-dev.27

## Base

- Continuación directa del ZIP `PICHUSTRAP_5.0.0-dev.26_ECOSYSTEM_AUDIT.zip` recuperado de la Library.
- Se conservaron las 18 páginas de navegación y las funciones existentes.

## Implementación

- Nuevo `s4mi_fflags/services/performance_coach.py`.
- Interpreta CSV de FPS/frametime importados mediante el analizador existente.
- Detecta diferencias promedio/1% low solo cuando el análisis original dispone de muestras suficientes.
- Señala picos de frametime comparando P99 con P95.
- Puede agregar una observación de presión de RAM desde una instantánea local.
- Integra `FPS COACH · IMPORT CSV` en la página Performance.
- Solo lectura: no aplica perfiles, no modifica FFlags, VSync, backend, procesos ni servicios.
- Distingue telemetría importada de benchmarks sintéticos; no atribuye un cuello de botella sin evidencia.

## Validaciones ejecutadas

- `python -m unittest discover -s tests -q`: 287 tests OK.
- `python -m compileall -q .`: OK.
- `python -m s4mi_fflags.cli --help`: OK.
- Importación GUI y del nuevo servicio: OK.
- Smoke test GUI con Xvfb: OK; 18 páginas detectadas y cierre limpio.
- ZIP: se valida con `unzip -t` después del empaquetado.
- SHA-256: se calcula sobre el ZIP final.

## Limitaciones

- No se ejecutó Roblox/Sober real ni se midieron FPS físicos en un equipo de juego.
- El coach interpreta archivos CSV que el usuario aporta; no captura telemetría de juego automáticamente.
- Las recomendaciones no demuestran causalidad ni prometen mejoras de FPS.
- No se generó AppImage en esta etapa.
