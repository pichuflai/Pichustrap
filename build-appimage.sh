#!/usr/bin/env bash
# Build on Linux x86_64. Requires appimagetool in PATH.
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -m)" == "x86_64" ]] || { echo "Build target must be x86_64"; exit 1; }
command -v appimagetool >/dev/null || { echo "appimagetool no está instalado."; exit 1; }
python3 -m venv .build-venv
.build-venv/bin/python -m pip install --upgrade pip
.build-venv/bin/python -m pip install -r requirements-build.txt
.build-venv/bin/pyinstaller --noconfirm --clean --onefile --windowed --name Pichustrap \
  --collect-all PIL --hidden-import tkinter --hidden-import tkinter.ttk app.py
APPDIR="$PWD/AppDir"; rm -rf "$APPDIR"; mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp dist/Pichustrap "$APPDIR/usr/bin/pichustrap"; cp assets/pichustrap.svg "$APPDIR/pichustrap.svg"; cp assets/pichustrap.svg "$APPDIR/usr/share/icons/hicolor/256x256/apps/pichustrap.svg"
cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/pichustrap" "$@"
EOF
chmod +x "$APPDIR/AppRun"
cat > "$APPDIR/pichustrap.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Pichustrap — Roblox Optimizer
Exec=AppRun
Icon=pichustrap
Categories=Utility;Game;
Terminal=false
EOF
appimagetool "$APPDIR" "Pichustrap-x86_64.AppImage"
chmod +x "Pichustrap-x86_64.AppImage"
echo "AppImage created. Validate it on Linux Mint XFCE x86_64 before distribution."
