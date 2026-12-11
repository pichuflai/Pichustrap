# PICHUSTRAP 5.0 — Fase 1: auditoría de la base

**Base auditada:** `PICHUSTRAP_4.8.16_BACKUP_CLEANUP.zip`  
**Versión declarada por el proyecto:** 4.8.16  
**Fecha de auditoría:** 2026-12-10/11 (entorno de construcción)  
**Estado:** auditoría inicial completada; no es un release funcional 5.0.

## 1. Integridad y alcance

- ZIP de entrada: 331,813 bytes.
- Integridad ZIP: `unzip -t` sin errores.
- SHA-256 de la base: `d4b74289f8001db37073d4bf99592b4e5ed639558e45865d5720029d047f8b7d`.
- Código Python: 26 archivos bajo `s4mi_fflags`.
- Páginas Tkinter encontradas y construidas: 18.
- Perfiles integrados: LOW, BALANCED, EXTREME, COMPETITIVE, VISUAL, POTATO PC, MAX FPS y CUSTOM.
- No se reconstruyó el proyecto ni se eliminó funcionalidad.

## 2. Pruebas ejecutadas

| Comprobación | Resultado |
|---|---|
| `unzip -t` sobre la base | OK |
| `python3 -m pytest -q` | 174 passed, 20 subtests passed |
| `python3 -m compileall -q app.py s4mi_fflags` | OK |
| Parseo AST de los módulos Python | 26 archivos OK |
| `python3 -m s4mi_fflags.cli --help` | OK |
| `python3 -m s4mi_fflags.cli profiles` | OK; lista los 8 perfiles |
| Smoke de GUI con `xvfb-run` | OK; inicializa y destruye la app, 18 páginas |
| Escaneo de `shell=True`, `os.system`, `pkill`, `killall` en Python/shell | Sin coincidencias |
| AppImage | No construido: `appimagetool`/`linuxdeploy` no están instalados en este entorno |
| Prueba en Sober real y FPS dentro de un juego | No ejecutada; requiere entorno real y sesión de juego |

Nota: `python -m s4mi_fflags` es el entrypoint gráfico y necesita display; el CLI correcto es `python -m s4mi_fflags.cli` o `./run.sh --cli ...`.

## 3. Hallazgos prioritarios

### P0 — MAX FPS aún no es un motor adaptativo

`max_fps` es un preset fijo: activa el modo de rendimiento de Sober/GameMode, desactiva HiDPI, fuerza textura mínima, distancias de césped a cero, MSAA 1x y nivel gráfico 1. No calcula un plan distinto según GPU, VRAM, CPU, RAM disponible, compositor, resolución o driver. El Hardware Advisor usa umbrales simples de RAM/CPU y no usa la GPU para elegir perfil.

**Acción Fase 3:** construir una evaluación por capacidades detectadas, con explicación de cada ajuste, modo de simulación, consentimiento, verificación y rollback. No imponer API gráfica ni cambios de sistema.

### P0 — Cielo gris está reconocido por el esquema, pero no integrado al perfil

`FFlagDebugSkyGray` existe en `FLAG_SCHEMA`, pero no está en `PROFILES['max_fps']` ni en `PROFILE_MANAGED_FFLAGS`. Por tanto, la versión auditada no ofrece un control integrado y reversible desde MAX FPS. La lista oficial publicada por Roblox incluye esta flag; Roblox también aclara que las flags fuera de la allowlist se ignoran y que la lista puede cambiar.

**Acción Fase 3:** añadir control explícito, opt-in y reversible; incluirlo en el conjunto de flags administradas por el perfil; verificar que el valor quedó escrito en la configuración. Informar que eso verifica la configuración, no que todos los juegos cambien su skybox ni que aumenten los FPS. No aplicar ni prometer un aumento de rendimiento por el cielo gris.

Fuente oficial: https://devforum.roblox.com/t/allowlist-for-local-client-configuration-via-fast-flags/3966569/

### P0 — El editor acepta FFlags arbitrarias

`validate_flags` aplica validación de formato/tipo, pero no una allowlist de Roblox. El código y los comentarios aclaran que flags desconocidas se aceptan y Roblox/Sober podrían ignorarlas. Esto contradice el requisito de no presentar flags no verificadas como funcionales.

**Acción Fase 2/3:** diferenciar flags presentes en la allowlist publicada, flags desconocidas y flags con estado no confirmado; advertir antes de exportar/aplicar valores no verificados. Mantener compatibilidad con perfiles importados sin afirmar que sus flags funcionen.

### P1 — El FPS Limiter usa una flag ausente de la allowlist publicada

La interfaz escribe `DFIntTaskSchedulerTargetFps`, pero esa clave no aparece en la lista publicada por Roblox consultada durante esta auditoría. La interfaz ya advierte que no está garantizada. Según la política oficial, una flag no incluida en la allowlist no tiene efecto en el cliente.

**Acción:** mantener la advertencia visible y revisar la función para no prometer que establece un límite real. No cambiar el comportamiento de VSync como parte de esta auditoría.

### P1 — Detección de GPU insuficiente para la adaptación

En Intel/AMD, el monitor suele registrar IDs PCI (`vendor:device`) en lugar de un nombre/modelo utilizable; el nombre por `nvidia-smi` solo cubre NVIDIA. No se recopilan VRAM/carga de GPU de forma general. La recomendación de perfil se basa principalmente en CPU y RAM y clasifica algunos nombres de CPU de manera muy simple.

**Acción Fase 3:** normalizar fabricante/modelo/driver cuando las fuentes estén disponibles, identificar GPU integrada/dedicada e híbrida, y mantener `unknown` si no se puede detectar. No usar un nombre de fabricante como sustituto de una medición de capacidad.

### P1 — Benchmark actual no mide Roblox

`benchmark_center.py` ejecuta pruebas sintéticas de CPU, RAM y disco. El propio módulo aclara que no son FPS ni rendimiento dentro de Roblox. No se puede demostrar una mejora in-game con el benchmark actual.

**Acción Fase 3/7:** mantener separado el benchmark sintético y añadir captura de métricas reales solo cuando exista una fuente compatible y verificable. No inventar 1% low, 0.1% low ni frametime si no hay muestras suficientes.

### P1 — Smart Optimizer es informativo, no aplica ni verifica optimizaciones

`build_optimization_plan` devuelve recomendaciones de solo lectura. No existe aún el ciclo completo analizar → planificar → pedir autorización → aplicar → verificar → rollback que exige el prompt 5.0.

**Acción Fase 5:** implementar operaciones individuales, con precondiciones, diff, consentimiento, backup y verificación. Mantener el modo informativo como opción segura.

### P1 — Distribución AppImage limitada y no validada

El builder declara explícitamente soporte de construcción solo en `x86_64`; no es todavía una estrategia multi-arquitectura. Descarga `appimagetool` desde una URL continua sin verificar un checksum fijado. No se pudo construir ni probar AppImage en este entorno por falta de la herramienta.

**Acción Fase 10:** fijar versiones/hashes de herramientas de build, documentar arquitecturas reales, construir en entorno limpio y probar el artefacto en distribuciones objetivo. No declarar AppImage listo antes de esos pasos.

### P2 — Funcionalidades del prompt 5.0 que no aparecen como módulos completos

No se encontraron páginas/módulos completos para Marketplace, Account Manager, Region Manager, Sound Studio, Cursor Studio, Font Studio, Emoji Studio, Accessibility Center ni Plugin Architecture. El catálogo actual de 18 páginas sí conserva los módulos existentes de 4.8.16.

**Acción Fases 6–8:** diseñar e implementar por módulos, sin agregar botones decorativos ni simular servicios externos.

## 4. Seguridad y estabilidad observadas

- Los lanzamientos usan listas de argumentos y `subprocess`; el launcher consulta Flatpak por ámbitos y no termina procesos arbitrarios.
- Mod Manager implementa bloqueo con `flock`, operaciones con descriptores de directorio y validación de paquetes ZIP.
- Update Center exige HTTPS, SHA-256, límites de tamaño y validación estructural del ZIP antes de publicar la descarga.
- Core/profile manager usan backups y escrituras temporales/atómicas en operaciones de configuración.
- No se encontraron las llamadas prohibidas `shell=True`, `os.system`, `pkill` o `killall` en el escaneo realizado.

Esto es una revisión estática y de pruebas automatizadas; no constituye una auditoría formal de seguridad ni una prueba de concurrencia exhaustiva. La ruta completa `backup → modificación → rollback` todavía debe probarse con operaciones concurrentes y fallos inducidos.

## 5. Decisiones para continuar

1. Conservar 4.8.16 como base verificada.
2. Resolver primero regresiones, escrituras concurrentes y contrato de FFlags.
3. Después implementar MAX FPS adaptativo y cielo gris reversible.
4. Mantener intactas las 18 páginas y los perfiles existentes, salvo cambios documentados y cubiertos por tests.
5. No tocar VSync en esta fase.
6. No afirmar ganancias de FPS sin pruebas repetibles en Sober real.

## 6. Limitaciones de esta auditoría

- No se ejecutó Roblox/Sober real ni se midieron FPS de juego.
- No se probó AppImage en una distribución limpia.
- No se hizo prueba física con hardware Intel, AMD y NVIDIA.
- No se verificó visualmente el efecto de cielo gris en experiencias con skyboxes personalizados.
- La allowlist consultada es la publicación oficial de Roblox y puede cambiar; debe revisarse nuevamente al implementar la función.
