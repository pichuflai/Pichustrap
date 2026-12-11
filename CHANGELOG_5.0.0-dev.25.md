# 5.0.0-dev.25 — Update Center: parser estricto y claves fijadas

- El parser de manifiestos ahora rechaza claves JSON duplicadas, incluso en objetos anidados.
- Se rechazan constantes no estándar como `NaN` e `Infinity`.
- Se manejan manifiestos con anidamiento excesivo como errores controlados.
- Un ID de clave Ed25519 confiable ya no puede reasignarse silenciosamente a otra clave pública; la rotación requiere un ID nuevo.
- Se agregaron pruebas para estas condiciones adversariales.

La firma Ed25519 sigue requiriendo una clave pública cuya huella haya sido verificada fuera de banda. No se incluye una clave oficial inventada.
