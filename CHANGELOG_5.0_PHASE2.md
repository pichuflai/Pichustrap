# PICHUSTRAP 5.0 — Fase 2

## Estabilidad y validación
- Parser de configuración JSON acotado, con rechazo de claves duplicadas y valores no estándar.
- Avisos explícitos para FFlags que no tienen esquema tipado local, sin confundirlo con compatibilidad real de Roblox.
- Bloqueo por archivo para serializar cambios de configuración y evitar actualizaciones concurrentes perdidas.
- Importación y exportación de perfiles más estrictas frente a JSON no estándar y symlinks.
- Pruebas de regresión para concurrencia, parser estricto, límites y protección de lock files.

La entrega no incluye todavía MAX FPS adaptativo, pruebas de FPS reales ni AppImage.
