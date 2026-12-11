# PICHUSTRAP 5.0.0-dev.44 — MAX FPS Profile Input Hardening

- El motor de análisis valida nombres de flags antes de procesarlos.
- Rechaza valores anidados, tipos no escalares y cadenas excesivamente largas.
- Valida tanto los flags actuales como los propuestos por un perfil.
- Mantiene el análisis en modo no aplicador: no escribe configuración ni predice FPS.
- Agrega pruebas para entradas malformadas y límites de tamaño.
