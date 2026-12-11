# PICHUSTRAP 5.0.0-dev.40 — Resource-Aware MAX FPS

- Añade una política de refresco adaptativa basada únicamente en RAM total y CPU lógicas ya detectadas.
- Durante Sober: equipos con <= 4 GiB de RAM o <= 2 CPU lógicas usan 60 s; equipos dentro de <= 8 GiB o <= 4 CPU lógicas usan 50 s; hardware capaz o desconocido conserva 45 s.
- En reposo se conserva el intervalo de 15 s; ventana minimizada conserva 60 s. Los errores mantienen backoff exponencial acotado a 120 s.
- La política es pura: no ejecuta comandos, no consulta sensores y no altera procesos, prioridades, VSync, backend ni límites FPS.
- Los datos de hardware se toman del snapshot existente; no se agregan sondeos.
