# Build report — PICHUSTRAP 5.0.0-dev.25

## Cambios

- Parser JSON estricto para manifiestos de actualización: rechaza claves duplicadas en cualquier nivel y constantes no estándar (`NaN`, `Infinity`).
- Errores controlados para UTF-8/JSON inválido y anidamiento excesivo.
- Los IDs de claves públicas Ed25519 confiables quedan fijados: no se puede reemplazar silenciosamente una clave por otra bajo el mismo ID. Para rotar, se debe publicar y verificar un ID nuevo.
- Se mantiene la separación entre firma Ed25519 (autenticidad) y SHA-256 (integridad del ZIP).

## Validaciones ejecutadas

- `python -m unittest discover -s tests -q`: 275 tests OK.
- `python -m compileall -q .`: OK.
- `python -m s4mi_fflags.cli --help`: OK.
- Importación de `s4mi_fflags.gui`: OK.
- Ciclo Tk básico bajo Xvfb: OK (no equivale a prueba funcional completa de toda la GUI).
- Escaneo de `shell=True`, `os.system`, `pkill`, `killall`: sin coincidencias.

## Límites conocidos

- No se probó con una instalación real de Sober/Roblox ni se midieron FPS.
- No se generó ni probó un AppImage.
- No se publicó una clave oficial de releases: el usuario debe verificar la huella de la clave del publicador por un canal independiente antes de confiarla.
- La descarga de actualizaciones continúa siendo manual; el programa no instala ni ejecuta el ZIP descargado.
