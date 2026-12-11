# Pichustrap 5.0.0-dev.12

## Phase 6 — Colecciones locales de mods

- Permite guardar un paquete importado en una colección local con nombre.
- Añade consulta de colecciones y resolución de paquetes disponibles/faltantes.
- El registro usa escritura atómica, límites de tamaño/cantidad, validación estricta de IDs y lectura sin seguir enlaces simbólicos.
- Eliminar una colección elimina solo sus metadatos; no elimina ni instala paquetes.
- La interfaz ofrece `SAVE AS COLLECTION` y `VIEW COLLECTIONS`.
- Las colecciones son listas organizativas: esta versión no promete activación por lote ni cambios automáticos en Sober.

## Validación

- 218 pruebas automatizadas.
- `compileall` y CLI comprobados.
- Escaneo de patrones peligrosos sin coincidencias.
- No se realizó prueba visual de Tk ni prueba real dentro de Sober/Roblox.
