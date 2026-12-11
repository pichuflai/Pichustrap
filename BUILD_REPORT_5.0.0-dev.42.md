# Build report — PICHUSTRAP 5.0.0-dev.42

## Cambios
- Validación de calidad de capturas A/B de MangoHud.
- Hash SHA-256 incremental de CSV en bloques de 1 MiB.
- Bloqueo de veredictos positivos con menos de 60 muestras FPS válidas por captura.
- Detección de CSV duplicados cuando ambos hashes están disponibles.
- Advertencia cuando la cantidad de muestras entre capturas difiere más del 50%.
- La GUI presenta calidad de captura, mínimo requerido y motivos de advertencia.

## Validación ejecutada
- `python -m unittest discover -s tests -q`: 367 tests aprobados.
- `python -m compileall -q .`: correcto.
- CLI help: correcto.
- Importación del paquete y GUI: correcta.
- Smoke test Xvfb: inicio, actualización y cierre correctos.
- Escaneo Python por `shell=True`, `os.system`, `pkill` y `killall`: sin coincidencias.

## No verificado
- No se midieron FPS de una partida real durante esta construcción.
- El umbral de 60 muestras es un filtro mínimo, no una garantía estadística.
- La equivalencia de escena y condiciones sigue siendo declarada por el usuario.
- No se demostró causalidad ni superioridad frente a Lution.
- No se generó AppImage.
