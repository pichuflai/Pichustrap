# PICHUSTRAP 5.0.0-dev.37 — Lightweight Core

## Cambios
- Diferida la importación de servicios especializados hasta abrir/ejecutar su herramienta: Performance Coach, Runtime Telemetry, Profile Laboratory, Hardware Advisor avanzado, Smart Optimizer, Crash Analyzer, Sober Doctor, Ecosystem Audit, VSync y Game Center.
- El módulo GUI deja de importar esos servicios durante el arranque inicial.
- Se conserva la navegación y las funciones existentes; los servicios se cargan al invocar la operación correspondiente.
- Se agrega una prueba aislada que impide regresiones de importación anticipada.

## Límites
- La construcción de las 18 páginas y sus widgets sigue siendo eager; esta versión difiere módulos de servicio, no toda la interfaz.
- No se afirma una reducción concreta de RAM ni un aumento de FPS sin mediciones comparables.
- No se realizaron pruebas dentro de Roblox/Sober real.
