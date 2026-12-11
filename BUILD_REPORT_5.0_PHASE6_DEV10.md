# Build report — Pichustrap 5.0.0-dev.10

Incremento: revisión preventiva de paquetes en Mod Manager.

## Cambios

- `inspect_package()` devuelve `review_findings` y una nota explícita sobre los límites de la revisión.
- La GUI muestra indicadores de ejecutables/bibliotecas, scripts, rutas ocultas y paquetes voluminosos.
- Los indicadores son heurísticos y no se presentan como antivirus ni certificación de seguridad.
- Se agregaron pruebas para paquetes con payload ejecutable/script y para paquetes sin indicadores obvios.

## Pruebas

- Compilación Python: OK.
- Suite completa: 212 tests OK.
- Prueba visual Tkinter: no realizada.
- Prueba real en Sober/Roblox: no realizada.
- AppImage: pendiente.
