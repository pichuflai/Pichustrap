# PICHUSTRAP 5.0.0-dev.15

## Fase 6 — Base de catálogo comunitario seguro

- Nuevo `services/mod_catalog.py` para validar catálogos JSON comunitarios sin ejecutar ni instalar contenido.
- Esquema versionado y limitado a 2 MiB / 500 entradas.
- Rechaza claves JSON duplicadas, IDs duplicados (case-insensitive), categorías desconocidas y tamaños fuera del límite.
- Exige URL HTTPS sin credenciales, fragmentos ni puertos alternativos; rechaza hosts locales e IPs no públicas.
- Exige SHA-256 de 64 caracteres y tamaño declarado de hasta 200 MiB.
- La compatibilidad declarada queda marcada como no verificada; si falta versión, queda desconocida.
- Todas las entradas se etiquetan `unverified`: HTTPS + SHA-256 no certifican al publicador ni hacen seguro el archivo.
- Búsqueda local por texto/categoría sobre catálogos ya validados.
- No se descargan archivos, no hay marketplace remoto activo y no se instala nada automáticamente.

## Validación

- 232 pruebas automatizadas aprobadas.
- Compilación Python y CLI verificadas.
- Escaneo de patrones peligrosos sin coincidencias.
- Sin prueba visual de GUI ni prueba real en Sober/Roblox.
