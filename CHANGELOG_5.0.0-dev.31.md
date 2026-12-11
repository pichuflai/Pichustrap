# PICHUSTRAP 5.0.0-dev.31

## Hardware Intelligence 2.0
- Añade un informe de capacidades con CPU (núcleos físicos cuando Linux expone IDs), procesadores lógicos, frecuencia máxima disponible, RAM y evidencia de GPU/controlador/VRAM.
- Distingue datos conocidos de datos ausentes; VRAM desconocida no se interpreta como GPU integrada.
- Mantiene neutralidad de fabricante: Intel/AMD/NVIDIA no reciben puntuaciones de potencia por marca.
- Genera recomendaciones locales de solo lectura y adaptadas a limitaciones detectadas.
- Integra el informe en Hardware Advisor.
- No modifica perfiles, FFlags, drivers, backend gráfico, VSync, governor, kernel, procesos ni servicios.

## Limitaciones
- No incluye benchmark de GPU/CPU ni predicción de FPS.
- La topología física puede quedar desconocida en plataformas que no exponen IDs de socket/core.
- No se realizaron pruebas dentro de Roblox/Sober ni se generó AppImage en esta entrega.
