# Pichustrap 5.0.0-dev.13

## Phase 6 — Colecciones por selección múltiple

- El Mod Manager permite seleccionar varios paquetes a la vez (Ctrl/Shift en la lista).
- `SAVE AS COLLECTION · MULTI-SELECT` guarda todos los paquetes seleccionados en una sola colección.
- Se conserva el guardado local: no instala, activa ni desinstala paquetes.
- El servicio existente permite actualizar una colección usando su ID estable; se añade prueba de actualización con varios paquetes.

## Validación

- 220 pruebas automatizadas aprobadas.
- `compileall` aprobado.
- CLI `--help` aprobado.
- Escaneo de patrones peligrosos sin coincidencias.
- No se realizó prueba visual de Tk ni prueba real dentro de Sober/Roblox.
