# Pichustrap 5.0.0-dev.9

## Phase 6 — Mod Manager: inspección previa

- Se agregó `inspect_package()` para mostrar rutas, tamaños y metadatos de un paquete importado.
- La inspección valida con descriptores de directorio que el contenido siga siendo regular y que sus rutas coincidan con los hashes registrados en el manifiesto.
- La GUI incorpora **VIEW CONTENT** y limita la vista a 60 entradas para evitar ventanas excesivas.
- La vista previa es de solo lectura: no instala, activa ni modifica assets.
- Se agregaron pruebas para el inventario y la detección de contenido agregado tras la importación.

La instalación continúa limitada al `asset_overlay` de Sober; no se promete compatibilidad universal de mods ni mejoras de FPS.
