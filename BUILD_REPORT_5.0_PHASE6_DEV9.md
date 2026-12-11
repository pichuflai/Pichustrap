# Build report — Pichustrap 5.0.0-dev.9

## Alcance
Inspección previa y de solo lectura del contenido de paquetes del Mod Manager.

## Cambios
- Servicio `inspect_package()` con validación de rutas, tipos de archivo y coincidencia del inventario con el manifiesto.
- Acción GUI **VIEW CONTENT** con listado acotado.
- Pruebas nuevas para inventario y manipulación posterior a la importación.

## Validación
210 pruebas automatizadas aprobadas; `compileall` y `python -m s4mi_fflags.cli --help` ejecutados correctamente. No se ha realizado prueba de GUI en escritorio ni prueba dentro de Roblox/Sober. El escaneo de seguridad no encontró `shell=True`, `os.system`, `pkill` ni `killall`.
