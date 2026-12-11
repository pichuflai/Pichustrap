# Build report — Pichustrap 4.8.15

## Cambios
- MAX FPS actualizado a versión 2 con el conjunto gráfico mínimo ya validado por el esquema local.
- Aplicar MAX FPS desde la GUI desactiva VSync solo para Sober; fallo del override se comunica sin deshacer el perfil de gráficos.
- No se fuerza Vulkan/OpenGL ni se modifica el límite FPS explícito del usuario.

## Validación
- Pruebas unitarias, contratos de interfaz y compilación Python ejecutados en el entorno de construcción.
- No se ejecutó Roblox/Sober ni se midieron FPS reales en hardware físico; la mejora debe medirse en el mismo juego y escena.
