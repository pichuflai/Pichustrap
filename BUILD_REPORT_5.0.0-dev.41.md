# Build report — PICHUSTRAP 5.0.0-dev.41

## Cambios
- Se añade una evaluación conservadora de calidad de evidencia por perfil/contexto en Performance Intelligence.
- Estados: `insufficient_data`, `high_variability` y `repeatable_observation`.
- Para considerar una observación repetible exige el mínimo configurado de comparaciones y métricas FPS centrales disponibles; dispersión superior al 25% se marca variable.
- La GUI presenta la guía y su explicación sin declarar un perfil ganador.
- No se aplican perfiles, no se modifica FFlags, VSync, backend, procesos ni prioridades.

## Validación ejecutada
- `python -m unittest discover -s tests -q`: 364 tests aprobados.
- `python -m compileall -q .`: correcto.
- CLI help: correcto (`python -m s4mi_fflags.cli --help`).
- Importación del paquete, GUI y versiones: correcta.
- Smoke test Xvfb: inicio, actualización y cierre correctos.
- Escaneo Python por `shell=True`, `os.system`, `pkill` y `killall`: sin coincidencias.
- Integridad ZIP: verificada al empaquetar.

## No verificado
- No se midieron FPS de una partida real ni ahorro de CPU/RAM.
- No se probó causalidad entre perfiles y cambios de rendimiento.
- No se generó AppImage.
