# Pichustrap 4.8.15

- MAX FPS v2 formaliza el ajuste gráfico mínimo: Sober performance, GameMode activado, HiDPI apagado, texturas al mínimo, distancia de hierba cero, MSAA 1x y calidad gráfica 1.
- Aplicar MAX FPS desde la interfaz también solicita desactivar VSync únicamente para Sober mediante overrides Flatpak/Mesa ya gestionados por Sober Doctor.
- Si Flatpak no permite aplicar los overrides, el perfil gráfico permanece aplicado y la interfaz informa que VSync debe configurarse desde Sober Doctor.
- Se preservan el backend Vulkan/OpenGL elegido, los flags ajenos al perfil y el límite FPS explícito del usuario. No se inventan FastFlags ni se promete una cifra de FPS.
