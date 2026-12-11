# PICHUSTRAP 5.0.0-dev.42 — MAX FPS Benchmark & Validation

## Cambios
- El analizador MangoHud calcula SHA-256 del CSV en bloques de 1 MiB, sin cargar el archivo entero en memoria.
- Profile Laboratory exige al menos 60 muestras FPS válidas por captura para emitir un veredicto positivo.
- Detecta dos capturas idénticas cuando ambos hashes están disponibles.
- Advierte cuando la cantidad de muestras entre capturas difiere más del 50%.
- La GUI presenta calidad de captura, mínimo requerido y motivos de advertencia.
- Se mantiene la distinción entre benchmark sintético de sistema y medición real de FPS en juego.
- No aplica perfiles ni modifica FastFlags, VSync, backend, procesos o prioridades.

## Limitaciones
- 60 muestras es un filtro mínimo de calidad, no una garantía estadística ni prueba causal.
- La equivalencia de escena y condiciones sigue siendo declarada por el usuario.
- El análisis de CSV no captura FPS por sí mismo.
