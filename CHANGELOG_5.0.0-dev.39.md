# PICHUSTRAP 5.0.0-dev.39 — MAX FPS Adaptive Runtime

- Cachea durante 120 segundos los datos de hardware que cambian lentamente (CPU, topología, GPU/driver y disponibilidad de herramientas).
- Mantiene en vivo CPU, RAM, carga, disco y presencia de procesos; no reutiliza métricas dinámicas como si fueran actuales.
- Durante una sesión Sober detectada, el refresco automático omite el barrido de sensores térmicos para reducir consultas periódicas.
- System Monitor conserva un botón de escaneo completo manual que fuerza la actualización del hardware y los sensores.
- No modifica procesos, prioridades, servicios, VSync, backend gráfico ni límites FPS.
