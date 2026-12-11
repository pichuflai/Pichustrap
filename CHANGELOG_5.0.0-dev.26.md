# PICHUSTRAP 5.0.0-dev.26

## Ecosystem Audit / Sober Doctor

- Nuevo auditor local de instalación, de solo lectura.
- Comprueba presencia de componentes obligatorios, archivos regulares, enlaces simbólicos inesperados y límites conservadores de tamaño.
- Revisa permisos de escritura globales en la carpeta raíz.
- Detecta dependencias Python opcionales relevantes (Pillow y cryptography).
- Puede validar la configuración de Sober indicada sin modificarla.
- Integración en Sober Doctor mediante el botón **AUDIT PICHUSTRAP**.
- Declara expresamente que presencia/permisos no equivalen a autenticidad criptográfica.

No realiza reparaciones, no descarga ni ejecuta código y no modifica configuraciones. La reparación segura requiere un manifiesto de archivos firmado y una estrategia de rollback, que quedan para una etapa posterior.
