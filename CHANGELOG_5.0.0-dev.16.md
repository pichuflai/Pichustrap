# PICHUSTRAP 5.0.0-dev.16

## Fase 6 — Catálogo comunitario integrado en Mod Manager

- Mod Manager permite cargar un catálogo JSON local mediante selector de archivos.
- El documento se valida con el esquema estricto de `mod_catalog`; se lee con límite de tamaño antes de parsearlo.
- Nueva vista de catálogo con búsqueda por texto y filtro por categoría.
- La tabla muestra versión, autor declarado, categoría, tamaño y compatibilidad declarada (siempre no verificada).
- Avisos explícitos de confianza: cargar/ver un catálogo no descarga ni instala paquetes.
- No se agregó descarga remota ni instalación desde el catálogo.

## Validación

- 233 pruebas automatizadas aprobadas.
- `compileall` aprobado.
- CLI verificada.
- Escaneo de patrones peligrosos pendiente de ejecutar en empaquetado final.
- No se realizó prueba visual en escritorio ni prueba real dentro de Sober/Roblox.
