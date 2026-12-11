# Pichustrap 5.0.0-dev.10

## Phase 6 — Revisión preventiva de paquetes de mods

- La vista previa del Mod Manager ahora agrega una revisión heurística de extensiones y rutas ocultas.
- Señala ejecutables/bibliotecas, scripts/automatizaciones, rutas ocultas y paquetes de más de 500 archivos para revisión humana.
- No ejecuta scripts, no bloquea assets por extensión y no afirma detectar malware.
- Si no encuentra indicadores por nombre/extensión, aclara que eso no certifica que el paquete sea seguro.
- Se mantiene la validación de inventario y SHA-256 antes de mostrar el contenido.

## Validación

- `python -m compileall -q .`: aprobado.
- `python -m unittest discover -s tests -q`: 212 pruebas aprobadas.
- No se realizó prueba visual de GUI ni prueba de instalación real dentro de Sober/Roblox.
