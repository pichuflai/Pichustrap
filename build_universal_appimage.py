#!/usr/bin/env python3
"""Build an AppImage from a Pichustrap source ZIP or extracted directory."""
from __future__ import annotations
import argparse, os, platform, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

APPIMAGE_URL = "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"
APPIMAGETOOL_MAX_BYTES = 80 * 1024 * 1024
RESOURCE_DIRS = {"assets", "profiles", "themes", "resources", "data", "locales"}
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "dist", "build", ".pytest_cache", ".mypy_cache", ".build-venv", "node_modules"}


def run(cmd, cwd=None):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(list(map(str, cmd)), cwd=cwd, check=True)


def safe_extract(archive: Path, destination: Path):
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            target = (destination / info.filename).resolve()
            if destination.resolve() not in target.parents and target != destination.resolve():
                raise RuntimeError(f"ZIP con ruta insegura: {info.filename}")
        z.extractall(destination)


def download_appimagetool(destination: Path):
    """Download the official x86_64 AppImageTool with a size cap and ELF check."""
    request = urllib.request.Request(APPIMAGE_URL, headers={"User-Agent": "Pichustrap-AppImage-Builder"})
    total = 0
    with urllib.request.urlopen(request, timeout=30) as response, destination.open("wb") as output:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > APPIMAGETOOL_MAX_BYTES:
                raise RuntimeError("La descarga de appimagetool supera el límite de 80 MiB.")
            output.write(chunk)
    with destination.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            destination.unlink(missing_ok=True)
            raise RuntimeError("La descarga no parece ser un ejecutable ELF válido de appimagetool.")
    destination.chmod(0o755)


def locate_project(path: Path) -> Path:
    candidates = [path] + [p for p in path.iterdir() if p.is_dir()]
    for p in candidates:
        if (p / "app.py").is_file() and any(x.is_dir() for x in p.iterdir()):
            return p
    for p in path.rglob("app.py"):
        if not any(part in SKIP_DIRS for part in p.parts):
            return p.parent
    raise RuntimeError("No encuentro app.py. Se necesita el código fuente de Pichustrap, no un ejecutable ya compilado.")


def detect_version(root: Path) -> str:
    for name in ("pyproject.toml", "setup.cfg", "setup.py"):
        f = root / name
        if f.exists():
            data = f.read_text(errors="ignore")
            m = re.search(r'^version\s*=\s*[\"\']([^\"\']+)', data, re.M)
            if m: return m.group(1)
    for name in ("__init__.py", "core.py"):
        for f in root.rglob(name):
            if any(x in SKIP_DIRS for x in f.parts): continue
            m = re.search(r'__version__\s*=\s*[\"\']([^\"\']+)', f.read_text(errors="ignore"))
            if m: return m.group(1)
    return "source"


def detect_packages(root: Path):
    result=[]
    for p in root.iterdir():
        if p.is_dir() and (p / "__init__.py").exists() and p.name not in SKIP_DIRS:
            result.append(p.name)
    return sorted(result)


def collect_requirements(root: Path):
    files=[root/n for n in ("requirements.txt", "requirements-build.txt") if (root/n).is_file()]
    lines=[]
    for f in files:
        for raw in f.read_text(errors="ignore").splitlines():
            s=raw.strip()
            if not s or s.startswith(("#", "-r ", "--")): continue
            if s.startswith(("-e ", "git+", "http://", "https://")):
                print(f"Aviso: dependencia no estándar omitida de {f.name}: {s}")
                continue
            lines.append(s)
    return sorted(set(lines), key=str.lower)


def main():
    ap=argparse.ArgumentParser(description="Pichustrap AppImage Builder (Linux x86_64)")
    ap.add_argument("source", help="ZIP de código fuente o carpeta extraída de Pichustrap")
    ap.add_argument("-o", "--output", default=".", help="Carpeta de salida (default: actual)")
    ap.add_argument("--name", default="Pichustrap", help="Nombre del AppImage")
    ap.add_argument("--appimagetool", help="Ruta a appimagetool; si se omite se descarga la versión oficial")
    ap.add_argument("--keep-work", action="store_true", help="Conservar archivos temporales de compilación")
    args=ap.parse_args()
    if platform.system()!="Linux": raise SystemExit("Este builder debe ejecutarse en Linux.")
    if platform.machine() not in ("x86_64", "amd64"): raise SystemExit("Por ahora genera AppImages x86_64; ejecuta el builder en Linux x86_64.")
    source=Path(args.source).expanduser().resolve()
    if not source.exists(): raise SystemExit(f"No existe la fuente: {source}")
    output=Path(args.output).expanduser().resolve(); output.mkdir(parents=True, exist_ok=True)
    work_parent=output if args.keep_work else Path(tempfile.mkdtemp(prefix="pichustrap-appimage-"))
    try:
        unpack=work_parent/"source"; unpack.mkdir(exist_ok=True)
        if source.is_file():
            if not zipfile.is_zipfile(source): raise SystemExit("La fuente debe ser un ZIP de código o una carpeta.")
            safe_extract(source, unpack)
        elif source.is_dir(): shutil.copytree(source, unpack, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS, "*.pyc"))
        else: raise SystemExit("Tipo de fuente no compatible.")
        root=locate_project(unpack); version=detect_version(root); packages=detect_packages(root)
        print(f"Proyecto: {root}\nVersión detectada: {version}\nPaquetes Python: {', '.join(packages) or '(ninguno)'}")
        if not (root/"app.py").exists(): raise SystemExit("Falta app.py, no se puede determinar el arranque gráfico.")
        venv=work_parent/"build-venv"
        run([sys.executable,"-m","venv",venv])
        py=venv/"bin"/"python"; pip=[py,"-m","pip"]
        run([*pip,"install","--upgrade","pip"])
        reqs=collect_requirements(root)
        if reqs: run([*pip,"install",*reqs])
        run([*pip,"install","PyInstaller>=6,<7"])
        dist=work_parent/"pyinstaller-dist"; spec=work_parent/"spec"
        cmd=[venv/"bin"/"pyinstaller","--noconfirm","--clean","--onefile","--windowed","--name",args.name,"--distpath",dist,"--workpath",work_parent/"pyinstaller-work","--specpath",spec,"--hidden-import=tkinter","--hidden-import=tkinter.ttk"]
        for package in packages: cmd += ["--collect-all",package]
        for p in root.iterdir():
            if p.is_dir() and p.name in RESOURCE_DIRS:
                sep=os.pathsep; cmd += ["--add-data",f"{p}{sep}{p.name}"]
        cmd.append(root/"app.py"); run(cmd, cwd=root)
        binary=dist/args.name
        if not binary.exists(): raise RuntimeError("PyInstaller no generó el ejecutable esperado.")
        appdir=work_parent/"AppDir"; (appdir/"usr/bin").mkdir(parents=True); (appdir/"usr/share/applications").mkdir(parents=True)
        shutil.copy2(binary,appdir/"usr/bin/pichustrap"); (appdir/"usr/bin/pichustrap").chmod(0o755)
        icon_candidates=[root/"assets/pichustrap.png",root/"assets/icon.png",root/"assets/pichustrap.svg",root/"assets/s4mi.svg"]
        icon=next((x for x in icon_candidates if x.is_file()),None)
        if icon:
            shutil.copy2(icon,appdir/("pichustrap"+icon.suffix)); icon_name="pichustrap"
        else:
            icon_name="application-x-executable"
        desktop=f"[Desktop Entry]\nType=Application\nName={args.name}\nExec=AppRun\nTryExec=AppRun\nIcon={icon_name}\nCategories=Utility;Game;\nTerminal=false\n"
        (appdir/"pichustrap.desktop").write_text(desktop)
        shutil.copy2(appdir/"pichustrap.desktop", appdir/"usr/share/applications/pichustrap.desktop")
        (appdir/"AppRun").write_text('#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/pichustrap" "$@"\n')
        (appdir/"AppRun").chmod(0o755)
        tool=Path(args.appimagetool).expanduser().resolve() if args.appimagetool else work_parent/"appimagetool"
        if not tool.exists():
            print("Descargando AppImageTool oficial…")
            download_appimagetool(tool)
        else:
            with tool.open("rb") as stream:
                if stream.read(4) != b"\x7fELF":
                    raise RuntimeError("El archivo indicado para --appimagetool no es un ejecutable ELF.")
            tool.chmod(0o755)
        out=output/f"{args.name}-{version}-x86_64.AppImage"
        run([tool,appdir,out])
        out.chmod(0o755)
        print(f"\nOK: {out}\nArquitectura: x86_64\nFuente: {root}\nNota: el AppImage debe probarse en cada distro objetivo; Sober/Flatpak y drivers siguen siendo dependencias del sistema.")
    finally:
        if not args.keep_work: shutil.rmtree(work_parent,ignore_errors=True)

if __name__=="__main__":
    try: main()
    except subprocess.CalledProcessError as e: raise SystemExit(e.returncode)
