# Build report — PICHUSTRAP 5.0.0-dev.37

## Lightweight Core
Se movieron imports especializados desde el nivel de módulo a los métodos que realmente los utilizan. La prueba `tests/test_gui_lazy_loading.py` importa la GUI en un proceso limpio y comprueba que los servicios diferidos no estén en `sys.modules`.

## Alcance
Se mantienen las 18 páginas y sus handlers. La construcción de widgets continúa al inicio, por lo que no se atribuye a este cambio una reducción cuantificada de memoria o tiempo de arranque.

## Validación
- `python -m unittest discover -s tests -q`: 351 tests aprobados.
- `python -m compileall -q .`: aprobado.
- Importación de `s4mi_fflags.gui`: aprobada.
- Smoke test de creación, actualización y cierre de la GUI bajo Xvfb: aprobado.
- La ejecución directa sin servidor gráfico falla como se espera en un entorno headless; no es un fallo del smoke test bajo Xvfb.
- Escaneo de Python por `shell=True`, `os.system`, `pkill` y `killall`: sin coincidencias.
- No se probaron sesiones reales de Roblox/Sober ni se generó AppImage.
