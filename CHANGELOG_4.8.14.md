# Pichustrap 4.8.14

- Limpieza del paquete: se retiraron reportes y changelogs históricos redundantes, prompts internos y archivos generados/cachés.
- Nuevo lanzador ejecutable `./pichustrap`.
- `./run.sh` ejecuta directamente con Python del sistema y verifica Python, Tkinter y Pillow; ya no crea un entorno virtual ni instala paquetes automáticamente.
- El AppImage queda como opción de empaquetado, nunca como requisito para ejecutar la aplicación.
- Se conservan los controles de VSync de Sober añadidos en 4.8.13.
