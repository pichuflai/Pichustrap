# Build report — Pichustrap 4.8.16

## Cambios
- Se agregó limpieza segura de backups antiguos desde Backup Manager.
- La operación conserva las 3 copias más recientes y requiere confirmación en la interfaz.
- La limpieza está confinada al directorio de backups administrado por Pichustrap.

## Validación
- Pruebas unitarias y compilación Python ejecutadas en el entorno de construcción.
- No se borró ningún archivo de la computadora del usuario; la limpieza solo se ejecuta cuando el usuario pulsa el botón y confirma.
