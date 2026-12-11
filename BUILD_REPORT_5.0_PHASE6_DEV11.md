# Build report — 5.0.0-dev.11

Fase 6: catálogo local de mods. La clasificación deriva de las rutas/extensiones reales guardadas en el manifiesto de hashes. La GUI permite filtrar por nombre, categoría o ruta. La compatibilidad por versión del cliente se declara no verificada; no se inventan etiquetas de compatibilidad.

Validación ejecutada: `python -m compileall -q .` (OK); `python -m unittest discover -s tests -v` (215 OK); `python -m s4mi_fflags.cli --help` (OK); escaneo de `shell=True`, `os.system`, `pkill` y `killall` (sin coincidencias); `unzip -t` (sin errores). No se realizó prueba visual de Tkinter en escritorio ni prueba dentro de Roblox/Sober.
