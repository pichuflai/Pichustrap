# PICHUSTRAP 5.0.0-dev.43 — MAX FPS Performance Engine

## Cambios
- Nuevo motor de análisis previo a aplicar perfiles: separa cambios de FastFlags y ajustes Sober.
- Distingue un subconjunto conservador de FastFlags conocidas de flags que no están verificadas en ese subconjunto.
- Expone eliminaciones de flags administradas por perfiles integrados sin tocar flags personalizados ajenos al perfil.
- Identifica cambios con posibles compromisos visuales, especialmente calidad de textura, MSAA y distancia de césped.
- La confirmación de aplicación muestra cantidad de flags conocidas/no verificadas y advertencias antes de escribir config.json.
- El motor no aplica cambios, no consulta sensores, no predice FPS y no declara compatibilidad definitiva.

## Seguridad y límites
- La lista de flags es un subconjunto conservador y puede quedar desactualizada; Roblox puede modificar su allowlist.
- Las flags no verificadas se informan, no se bloquean automáticamente, para conservar compatibilidad con perfiles personalizados del usuario.
- La aplicación continúa requiriendo confirmación, comprobación de Sober cerrado y backup existente según el flujo previo.
- No se modifica VSync, backend gráfico, procesos, prioridades, governor ni kernel.

## Validación
- Pruebas automatizadas, compilación, CLI, importación y smoke test de GUI ejecutados en el entorno de desarrollo.
- No se realizaron mediciones de FPS en una partida real ni pruebas en hardware físico.
