# PICHUSTRAP 5.0 — Fase 2: estabilidad y validación

**Base:** instantánea de auditoría 4.8.16 / Fase 1 de PICHUSTRAP 5.0.  
**Estado:** correcciones de estabilidad implementadas y verificadas mediante pruebas automatizadas y smoke tests locales. No constituye una auditoría formal ni una prueba en Sober real.

## Cambios implementados

### 1. Parser JSON estricto y limitado
- La validación del editor ahora comparte el parser acotado del núcleo.
- Rechaza claves JSON duplicadas.
- Rechaza constantes no estándar como `NaN` e `Infinity`.
- Limita el texto de configuración a 16 MiB antes de procesarlo.
- Mantiene la compatibilidad con los comentarios iniciales que Sober agrega a `config.json`.

### 2. Clasificación explícita de FFlags
- Las flags con entrada en el esquema local se identifican como `schema_known`.
- Las demás se identifican como `unverified`.
- El editor muestra una advertencia para flags sin esquema local.
- Esta clasificación **no afirma** que una flag sea aceptada por Roblox/Sober ni que produzca un efecto en ejecución.
- No se bloquean perfiles existentes ni se borran flags del usuario por esta clasificación.

### 3. Escrituras concurrentes de configuración
- Se agregó un bloqueo exclusivo por archivo de configuración usando `flock`.
- Las operaciones `apply_profile`, `apply_custom`, restauración de backup, guardado desde el editor y guardado de opciones nativas de Sober serializan sus transacciones.
- El lock se crea junto a la configuración, con permisos restrictivos, y rechaza un lock file que sea symlink.
- Se agregó una prueba concurrente que verifica que dos actualizaciones simultáneas no pierdan las flags de la otra.

### 4. Exportación e importación más estrictas
- La importación de perfiles rechaza constantes JSON no estándar.
- La exportación evita seguir un destino symlink y no sobrescribe un temporal preexistente.

## Archivos modificados

- `s4mi_fflags/core.py`
- `s4mi_fflags/services/validators.py`
- `s4mi_fflags/services/profile_manager.py`
- `s4mi_fflags/services/sober_manager.py`
- `s4mi_fflags/gui.py`
- `tests/test_core.py`
- `tests/test_profile_manager.py`

## Verificación ejecutada

- `python3 -m pytest -q`: **181 passed, 20 subtests passed**.
- `python3 -m compileall -q app.py s4mi_fflags`: OK.
- `python3 -m s4mi_fflags.cli --help`: OK.
- `python3 -m s4mi_fflags.cli profiles`: OK; enumera los 8 perfiles existentes.
- Smoke test Tkinter bajo Xvfb: OK; inicializa las 18 páginas y cierra la aplicación.
- Escaneo de `shell=True`, `os.system`, `pkill`, `killall` en Python y shell: sin coincidencias.

## Pendiente / límites

- No se probó Sober ni Roblox en una sesión real.
- No se midieron FPS ni frametimes.
- No se ejecutó una matriz de concurrencia multiproceso en distintos sistemas de archivos; la prueba cubre concurrencia de hilos en este entorno Linux.
- No se construyó ni validó AppImage.
- No se modificó VSync ni se cambió el backend gráfico.
- MAX FPS adaptativo y cielo gris reversible siguen siendo trabajo de la Fase 3.

La versión visible del programa y el canal de actualización permanecen en 4.8.16 durante este desarrollo; esta entrega es una rama de trabajo 5.0, no un release público 5.0.
