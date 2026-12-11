"""Bounded, local crash-log triage. No log collection or upload is performed."""
from __future__ import annotations
from pathlib import Path

MAX_LOG_BYTES = 5 * 1024 * 1024

_PATTERNS = (
    ("gpu_driver", ("gpu hang", "device lost", "vulkan error", "vk_error_device_lost", "gpu reset"), "Posible problema de GPU/controlador o API gráfica.", "Comprobá versión del controlador y si el error se repite con otra API compatible; no cambies drivers automáticamente."),
    ("memory", ("out of memory", "oom-kill", "cannot allocate memory", "bad_alloc"), "Posible agotamiento de memoria.", "Revisá RAM disponible y aplicaciones abiertas; no aumentes swap automáticamente."),
    ("permission", ("permission denied", "operation not permitted", "access denied"), "Posible problema de permisos o sandbox.", "Verificá permisos de la ruta mencionada y permisos Flatpak de Sober; no ejecutes Pichustrap con sudo."),
    ("runtime", ("segmentation fault", "segfault", "core dumped", "fatal error", "unhandled exception"), "El proceso registró un fallo o excepción.", "Conservá el log completo y buscá el componente y versión asociados al mensaje."),
    ("network", ("connection timed out", "network is unreachable", "connection reset", "dns"), "Posible fallo de conectividad o resolución DNS.", "Compará con Network Analyzer y comprobá si el problema afecta otras aplicaciones."),
)


def analyze_text(text: str) -> dict:
    if not isinstance(text, str):
        raise TypeError("El contenido del log debe ser texto.")
    findings = []
    lower = text.lower()
    for key, needles, summary, recommendation in _PATTERNS:
        hits = [needle for needle in needles if needle in lower]
        if hits:
            findings.append({"category": key, "summary": summary, "recommendation": recommendation, "matches": hits[:8]})
    return {"findings": findings, "lines": len(text.splitlines()), "characters": len(text),
            "status": "findings" if findings else "no_known_pattern",
            "note": "Coincidencias heurísticas, no un diagnóstico definitivo. Revisá el contexto del log."}


def analyze_file(path: str | Path, *, max_bytes: int = MAX_LOG_BYTES) -> dict:
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise FileNotFoundError("El archivo seleccionado no existe o no es un archivo regular.")
    size = file_path.stat().st_size
    if size > max_bytes:
        raise ValueError(f"El log supera el límite de {max_bytes // (1024 * 1024)} MiB.")
    content = file_path.read_text(encoding="utf-8", errors="replace")
    result = analyze_text(content)
    result["file_name"] = file_path.name
    result["bytes"] = size
    result["read_only"] = True
    return result
