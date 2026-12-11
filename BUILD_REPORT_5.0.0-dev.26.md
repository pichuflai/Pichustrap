# Build report — PICHUSTRAP 5.0.0-dev.26

## Implementación

- Añadido `services/ecosystem_audit.py`, auditoría local y de solo lectura.
- Verifica presencia de 10 componentes esenciales, tipo regular, rechazo de symlinks y tamaño máximo conservador.
- Advierte sobre carpeta raíz escribible globalmente.
- Detecta Pillow y cryptography como dependencias opcionales; no las instala.
- Valida la configuración Sober cuando se proporciona una ruta, sin escribirla.
- Integrado en Sober Doctor mediante `AUDIT PICHUSTRAP`.
- La salida explicita que no existe verificación criptográfica de autenticidad de los archivos instalados.

## Validaciones ejecutadas

- `python -m unittest discover -s tests -q`: 281 tests OK.
- `python -m compileall -q .`: OK.
- `python -m s4mi_fflags.cli --help`: OK.
- Importación GUI: OK.
- Auditoría sobre el árbol de desarrollo: 4 OK, 0 warning, 0 error, 0 unknown.
- Escaneo de `shell=True`, `os.system`, `pkill`, `killall`: sin coincidencias.
- ZIP integrity test: pendiente de empaquetado; se ejecutará al crear el archivo.

## Límites

- No se implementó reparación automática; esta etapa es estrictamente diagnóstica.
- No existe aún manifiesto firmado de cada archivo instalado; el auditor no declara autenticidad.
- No se probó en un equipo externo ni con Sober/Roblox real.
- No se generó AppImage.
