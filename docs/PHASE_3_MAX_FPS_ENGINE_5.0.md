# PICHUSTRAP 5.0 — Fase 3: MAX FPS Engine (incremento inicial)

## Implementado

- Clasificación de capacidades con entradas observables: RAM total, CPU lógicas y presencia/identidad PCI de GPU.
- Identificación de proveedores Intel (`0x8086`), AMD (`0x1002`) y NVIDIA (`0x10de`) sin inferir rendimiento por marca.
- Recomendación de perfil explicable con nivel de confianza y motivos.
- Nuevo perfil `MAX FPS EXTREME`, sin imponer backend gráfico, VSync, FPS cap, governor ni cierre de procesos.
- Opción `FFlagDebugSkyGray` activable y reversible desde Performance. La reversión restaura el valor previo de esa flag y preserva el resto de la configuración.
- Backups antes de activar/desactivar cielo gris.
- MAX FPS ya no dispara cambios de VSync al aplicar el perfil.

## Límites explícitos

- El tier es una heurística conservadora, no un benchmark de GPU ni una predicción de FPS.
- `FFlagDebugSkyGray` aparece en la allowlist publicada por Roblox, pero Roblox puede modificarla. La aceptación de la flag no garantiza que se vea en todos los juegos ni que mejore FPS.
- El cielo gris es un cambio cosmético; solo se verifica que la configuración local se guardó. La comprobación visual requiere reiniciar Sober y probar una experiencia compatible.
- No se implementó aún captura fiable de FPS/frametime de Roblox/Sober. El benchmark sintético existente no se presenta como FPS de juego.
- No se tocaron drivers, Mesa, Vulkan/OpenGL, compositor, servicios, governor ni procesos.

## Pruebas

Añadidas pruebas para identificación PCI de GPU, clasificación desconocida, activación/reversión del cielo gris, preservación de cambios ajenos y contrato de MAX FPS sin cambios de VSync.
