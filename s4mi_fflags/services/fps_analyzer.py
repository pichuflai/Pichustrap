"""Analyze imported per-frame CSV telemetry without pretending to capture it."""
from __future__ import annotations

import csv
import hashlib
import math
import statistics
from pathlib import Path

MAX_LOG_BYTES = 20 * 1024 * 1024
MAX_ROWS = 1_000_000
MIN_SAMPLES_FOR_ONE_PERCENT_LOW = 1000
FPS_COLUMNS = ("fps", "framerate", "frame_rate", "frames_per_second")
FRAME_TIME_COLUMNS = ("frametime", "frame_time", "frametime_ms", "frame_time_ms", "frame_ms")


def _number(value) -> float | None:
    if value is None:
        return None
    text = str(value).strip().replace("\u00a0", "")
    if not text or text.lower() in {"n/a", "na", "nan", "none", "null", "-"}:
        return None
    # Accept decimal-comma exports only when no decimal point is present.
    if "," in text and "." not in text and text.count(",") == 1:
        text = text.replace(",", ".")
    try:
        result = float(text)
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _find_column(fieldnames: list[str], aliases: tuple[str, ...]) -> str | None:
    normalized = {str(name).strip().lower().replace(" ", "_"): name for name in fieldnames if name}
    for alias in aliases:
        if alias in normalized:
            return normalized[alias]
    return None


def analyze_fps_csv(path: str | Path) -> dict:
    """Analyze MangoHud-style CSV samples; the user must supply the actual log."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"No existe el archivo: {source}")
    size = source.stat().st_size
    if size <= 0:
        raise ValueError("El CSV está vacío.")
    if size > MAX_LOG_BYTES:
        raise ValueError(f"El CSV supera el límite seguro de {MAX_LOG_BYTES // (1024 * 1024)} MiB.")

    digest = hashlib.sha256()
    with source.open("rb") as binary_stream:
        for chunk in iter(lambda: binary_stream.read(1024 * 1024), b""):
            digest.update(chunk)
    source_sha256 = digest.hexdigest()

    fps_samples: list[float] = []
    frame_times: list[float] = []
    with source.open("r", encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(8192)
        stream.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(stream, dialect=dialect)
        headers = None
        # MangoHud can prepend machine/driver metadata when log_versioning is enabled.
        # Find the actual per-sample CSV header instead of assuming it is line one.
        for _ in range(1000):
            try:
                candidate = next(reader)
            except StopIteration:
                break
            if not candidate:
                continue
            if _find_column(candidate, FPS_COLUMNS) or _find_column(candidate, FRAME_TIME_COLUMNS):
                headers = candidate
                break
        if headers is None:
            raise ValueError("No encontré una fila de encabezados con FPS o frametime en el CSV.")
        fps_column = _find_column(headers, FPS_COLUMNS)
        frame_column = _find_column(headers, FRAME_TIME_COLUMNS)
        fps_index = headers.index(fps_column) if fps_column is not None else None
        frame_index = headers.index(frame_column) if frame_column is not None else None

        for index, row in enumerate(reader, start=1):
            if index > MAX_ROWS:
                raise ValueError(f"El CSV supera el límite de {MAX_ROWS:,} filas.")
            if not row:
                continue
            fps = _number(row[fps_index]) if fps_index is not None and fps_index < len(row) else None
            frame_ms = _number(row[frame_index]) if frame_index is not None and frame_index < len(row) else None
            if fps is not None and 0 < fps <= 2000:
                fps_samples.append(fps)
            if frame_ms is not None and 0 < frame_ms <= 10000:
                frame_times.append(frame_ms)

    if not fps_samples and not frame_times:
        raise ValueError("No hay muestras numéricas válidas de FPS o frametime.")
    if not fps_samples:
        fps_samples = [1000.0 / value for value in frame_times]
        fps_source = "derivado de frametime"
    else:
        fps_source = "columna FPS del registro"
    if not frame_times:
        frame_times = [1000.0 / value for value in fps_samples]
        frametime_source = "derivado de FPS"
    else:
        frametime_source = "columna frametime del registro"

    count = len(fps_samples)
    if len(frame_times) >= MIN_SAMPLES_FOR_ONE_PERCENT_LOW:
        slow_count = max(1, math.ceil(len(frame_times) * 0.01))
        slowest_frame_times = sorted(frame_times, reverse=True)[:slow_count]
        one_percent_low = round(1000.0 / statistics.fmean(slowest_frame_times), 2)
        one_percent_low_method = "1000 / promedio del 1% de frametimes más altos"
    else:
        one_percent_low = None
        one_percent_low_method = f"no calculado: se requieren al menos {MIN_SAMPLES_FOR_ONE_PERCENT_LOW} muestras"
    return {
        "source_file": source.name,
        "file_size_bytes": size,
        "source_sha256": source_sha256,
        "sample_count": count,
        "frametime_sample_count": len(frame_times),
        "average_fps": round(statistics.fmean(fps_samples), 2),
        "minimum_fps": round(min(fps_samples), 2),
        "one_percent_low_fps": one_percent_low,
        "one_percent_low_method": one_percent_low_method,
        "average_frametime_ms": round(statistics.fmean(frame_times), 3),
        "p95_frametime_ms": round(_percentile(frame_times, 0.95), 3),
        "p99_frametime_ms": round(_percentile(frame_times, 0.99), 3),
        "fps_source": fps_source,
        "frametime_source": frametime_source,
        "method": "imported-csv-samples-v1",
        "notes": [
            "Análisis de muestras presentes en el CSV importado; Pichustrap no captura FPS por sí mismo.",
            "El 1% low solo se calcula con al menos 1.000 muestras válidas; usa 1000 dividido por el promedio del 1% de frametimes más altos.",
            "Compará registros tomados en el mismo juego, escena, resolución y condiciones similares.",
        ],
    }
