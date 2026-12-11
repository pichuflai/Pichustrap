# Pichustrap Universal AppImage Builder

Empaqueta distintas versiones de **Pichustrap a partir del código fuente**. No queda atado a `3.4.0`: detecta `app.py`, paquetes Python, versión declarada, dependencias y carpetas habituales de recursos.

## Requisitos

- Linux x86_64 (el formato y el ejecutable generado son para esta arquitectura).
- Python 3 con soporte para `venv` (`python3-venv` en Debian/Ubuntu/Mint).
- Tkinter del sistema si la versión de Pichustrap lo necesita (`python3-tk` en Debian/Ubuntu/Mint).
- Internet durante la primera compilación para instalar dependencias y descargar AppImageTool, salvo que se proporcione `--appimagetool`.

En Linux Mint/Ubuntu:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk python3-pip file
```

## Uso

Con un ZIP de código fuente:

```bash
chmod +x build-universal.sh
./build-universal.sh ~/Descargas/Pichustrap-3.x.zip -o ~/Escritorio
```

Con una carpeta ya extraída:

```bash
./build-universal.sh ~/Proyectos/Pichustrap -o ~/Escritorio
```

El builder detecta la versión y genera algo como `Pichustrap-3.4.0-x86_64.AppImage`. `--keep-work` conserva los archivos intermedios para depuración. `--appimagetool /ruta/a/appimagetool` permite usar una copia local.

## Compatibilidad y límites

- Acepta versiones distintas siempre que incluyan código fuente Python y un `app.py` gráfico compatible. No puede convertir un AppImage, un binario cerrado o un ZIP incompleto.
- Reúne dependencias de `requirements.txt` y `requirements-build.txt`, y empaqueta paquetes Python de primer nivel y carpetas `assets`, `profiles`, `themes`, `resources`, `data` y `locales` cuando existen.
- Si una versión usa un arranque distinto, dependencias del sistema especiales o recursos cargados desde rutas no estándar, puede requerir adaptar el detector.
- Compila para x86_64. Para ARM64 se necesita compilar en ARM64 y ajustar la herramienta de empaquetado.
- AppImage no instala Sober/Flatpak, controladores gráficos ni bibliotecas del sistema que el programa necesite. El soporte entre distribuciones depende también de glibc y de las bibliotecas usadas por la app.
- Antes de distribuirlo, prueba el resultado en una instalación limpia de Linux Mint y en las distros que quieras soportar.

## Seguridad

El ZIP se extrae comprobando rutas para bloquear entradas `../`. Las dependencias se instalan dentro de un entorno virtual temporal; el builder no ejecuta el instalador de Pichustrap ni modifica la configuración de Sober.
