#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Pichustrap requiere Python 3.10 o superior.")
try:
    import tkinter
except Exception as exc:
    raise SystemExit("Falta Tkinter. En Linux Mint instalá: sudo apt install python3-tk") from exc
PY
if ! command -v gcc >/dev/null 2>&1 && [[ ! -d .venv ]]; then
  echo "Aviso: no se detectó gcc. Si pip necesita compilar Pillow, instalá build-essential."
fi
if [[ ! -d .venv ]]; then
  "$PYTHON" -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
chmod +x run.sh
printf '\nInstalación lista. Ejecutá: ./run.sh\n'
