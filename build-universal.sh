#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -lt 1 ]]; then
  echo "Uso: $0 <Pichustrap-source.zip|carpeta-fuente> [-o carpeta-salida]"
  exit 2
fi
if ! command -v python3 >/dev/null 2>&1; then echo "Falta Python 3"; exit 1; fi
exec python3 "$HERE/build_universal_appimage.py" "$@"
