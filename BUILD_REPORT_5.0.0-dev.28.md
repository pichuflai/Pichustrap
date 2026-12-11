# Build report — PICHUSTRAP 5.0.0-dev.28

## Funcionalidad

Profile Laboratory compara dos CSV importados de telemetría MangoHud: FPS promedio, 1% low, frametime promedio, P95 y P99. Métricas ausentes permanecen como no disponibles. Solo emite un veredicto direccional cuando se declara el contexto y el usuario confirma que las condiciones son equivalentes. La lectura y comparación se ejecutan en un worker; el cierre de la aplicación espera a que termine. No aplica perfiles ni cambia FFlags, VSync o backend.

## Archivos principales

- `s4mi_fflags/services/profile_laboratory.py` — lógica A/B y límites de interpretación.
- `s4mi_fflags/gui.py` — acción Profile Lab en Performance, ejecución en segundo plano y protección del ciclo de vida.
- `tests/test_profile_laboratory.py` — seis pruebas del servicio.
- `tests/test_ui_contract.py` — contrato de integración UI/worker.

## Validaciones ejecutadas

- `python -m unittest discover -s tests -q`: **294 tests OK**.
- `python -m compileall -q .`: OK.
- Importación de GUI y servicio Profile Lab: OK.
- `python -m s4mi_fflags.cli --help`: OK.
- Smoke test de GUI con Xvfb: OK (inicio, actualización y cierre).
- Escaneo de `shell=True`, `os.system`, `pkill`, `killall`: sin coincidencias en archivos Python.
- Integridad del ZIP final: pendiente de empaquetado/verificación.

## Límites

No se ejecutó Roblox/Sober real ni prueba física de rendimiento. La equivalencia de escena y carga se basa en la confirmación del usuario. No se construyó AppImage. Los resultados A/B no prueban causalidad ni garantizan rendimiento futuro.
