# Build report — Pichustrap 5.0.0-dev.24

## Cambios
Update Center ahora valida firmas Ed25519 de manifiestos con claves públicas explícitamente confiables. La descarga exige una firma validada y conserva las defensas previas de HTTPS, SHA-256, límites de tamaño, inspección ZIP sin extracción y publicación atómica sin sobrescritura.

## Validación
- `python -m unittest discover -s tests -q`: 272 tests passed.
- `python -m compileall -q .`: OK.
- `python -m s4mi_fflags.cli --help`: OK.
- Importación de `s4mi_fflags.gui`: OK.
- Escaneo de seguridad de llamadas peligrosas (`shell=True`, `os.system`, `pkill`, `killall`): sin coincidencias en código y tests.
- Inicio/cierre GUI bajo Xvfb: OK (inicio y cierre automatizados bajo Xvfb).

## Límites conocidos
- No se configuró una clave oficial: no se inventó una clave privada ni se marcó ningún publicador como autenticado por defecto.
- La huella de la clave debe verificarse por un canal independiente.
- No se probó contra un servidor real de releases ni se realizó una instalación automática (que sigue fuera del alcance).
- No se generó ni validó un AppImage en esta etapa.
