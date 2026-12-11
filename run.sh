#!/usr/bin/env bash
# Launch Pichustrap directly from source; an AppImage is not required.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Error: no se encontró Python 3. Instalalo con: sudo apt install python3" >&2
  exit 1
fi

"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Pichustrap requiere Python 3.10 o superior.")
try:
    import tkinter
except Exception:
    raise SystemExit("Falta Tkinter. En Linux Mint: sudo apt install python3-tk")
try:
    import PIL
except Exception:
    raise SystemExit("Falta Pillow. En Linux Mint: sudo apt install python3-pil")
PY

if [[ "${1:-}" == "--cli" ]]; then
  shift
  exec "$PYTHON" -m s4mi_fflags.cli "$@"
fi
exec "$PYTHON" app.py "$@"
