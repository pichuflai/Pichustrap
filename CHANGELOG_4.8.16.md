# Pichustrap 4.8.16

- Backup Manager: botón CLEAN OLD BACKUPS para eliminar copias antiguas de forma confirmada.
- Conserva siempre los 3 backups más recientes.
- Solo elimina archivos regulares `config-*.json` dentro de `s4mi-backups`; no toca la configuración activa, otros archivos ni enlaces simbólicos.
- La limpieza es opcional y no requiere AppImage.
