# Pichustrap 5.0.0-dev.17 — Descarga comunitaria controlada

## Nuevo
- El navegador del catálogo comunitario permite descargar una entrada seleccionada e importarla a la biblioteca local.
- Descargas HTTPS con resolución DNS validada y conexión fijada a una IP pública para cada solicitud y redirección.
- Redirecciones limitadas a cinco; se rechazan destinos HTTP, locales, privados, credenciales, puertos alternativos y fragmentos.
- Límite de 200 MiB, validación del tamaño declarado/recibido y SHA-256 antes de publicar el archivo.
- Publicación atómica sin sobrescritura; archivos parciales eliminados ante cualquier error.
- El ZIP se procesa después mediante el importador endurecido de la biblioteca. Nunca se ejecuta ni instala automáticamente.

## Seguridad y límites
- HTTPS y SHA-256 solo prueban transporte/correspondencia con los metadatos del catálogo; no autentican al autor ni garantizan que el mod sea seguro.
- La compatibilidad declarada continúa sin verificar.
- La operación de red es síncrona en esta versión; una conexión lenta puede mantener ocupada la ventana durante el timeout configurado.
- No se hizo prueba real contra un servidor comunitario externo ni instalación real en Sober/Roblox.
