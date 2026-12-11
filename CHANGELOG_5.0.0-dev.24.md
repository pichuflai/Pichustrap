# 5.0.0-dev.24 — Update Center: autenticidad criptográfica

- Se agregó verificación de manifiestos firmados con Ed25519.
- La firma cubre el manifiesto JSON completo salvo el propio bloque `signature`, usando JSON UTF-8 canónico (claves ordenadas, separadores compactos y sin NaN/Infinity).
- El usuario puede registrar una clave pública Ed25519 de 32 bytes en Base64, con ID explícito y confirmación de su huella SHA-256.
- Las claves confiables se guardan localmente con permisos `0600`; se conserva la URL del manifiesto.
- Un manifiesto sin firma, con firma inválida o con ID de clave desconocido se rechaza.
- La descarga vuelve a verificar la firma contra las claves confiables y compara URL/hash con los campos firmados; no confía en un simple booleano `signature_verified`. También exige HTTPS, SHA-256 y validación estructural del ZIP.
- No se incluye ni se inventa una clave oficial. La autenticidad depende de contrastar la clave/huella con el publicador por un canal independiente.
- La descarga sigue siendo manual: no se ejecuta ni instala el ZIP.
