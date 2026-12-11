"""Bounded, local synthetic benchmarks. Results describe this test run only."""
from __future__ import annotations

import json
import os
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

CPU_ITERATIONS = 250_000
CPU_RUNS = 3
MEMORY_BYTES = 16 * 1024 * 1024
DISK_BYTES = 8 * 1024 * 1024


def _cpu_once(iterations: int) -> tuple[float, int]:
    checksum = 0
    started = time.perf_counter()
    for number in range(iterations):
        checksum = (checksum + ((number * 2654435761) ^ (number >> 3))) & 0xFFFFFFFF
    return time.perf_counter() - started, checksum


def _memory_once(size: int) -> tuple[float, int]:
    started = time.perf_counter()
    block = bytearray(size)
    # Touch each page so the measurement includes committed memory, not only allocation.
    page_size = max(1, getattr(os, "getpagesize", lambda: 4096)())
    checksum = 0
    for offset in range(0, size, page_size):
        block[offset] = (offset // page_size) & 0xFF
        checksum += block[offset]
    elapsed = time.perf_counter() - started
    return elapsed, checksum


def _disk_once(size: int, directory: str | Path | None = None) -> dict:
    payload = bytes(1024 * 1024)
    started = time.perf_counter()
    fd, name = tempfile.mkstemp(prefix="pichustrap-bench-", suffix=".tmp", dir=directory)
    write_seconds = read_seconds = 0.0
    checksum = 0
    try:
        with os.fdopen(fd, "w+b") as stream:
            remaining = size
            write_start = time.perf_counter()
            while remaining:
                chunk = payload[:min(len(payload), remaining)]
                stream.write(chunk)
                remaining -= len(chunk)
            stream.flush()
            os.fsync(stream.fileno())
            write_seconds = time.perf_counter() - write_start
            stream.seek(0)
            read_start = time.perf_counter()
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                checksum += len(chunk)
            read_seconds = time.perf_counter() - read_start
    finally:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass
    return {
        "total_seconds": round(time.perf_counter() - started, 6),
        "write_seconds": round(write_seconds, 6),
        "read_seconds": round(read_seconds, 6),
        "bytes_written": size,
        "bytes_read": checksum,
    }


def run_benchmarks(*, cpu_iterations: int = CPU_ITERATIONS, cpu_runs: int = CPU_RUNS,
                   memory_bytes: int = MEMORY_BYTES, disk_bytes: int = DISK_BYTES,
                   temp_directory: str | Path | None = None) -> dict:
    """Run CPU, RAM-touch and temporary-file disk tests with strict resource bounds."""
    if not 10_000 <= int(cpu_iterations) <= 2_000_000:
        raise ValueError("CPU iterations must be between 10,000 and 2,000,000")
    if not 1 <= int(cpu_runs) <= 5:
        raise ValueError("CPU runs must be between 1 and 5")
    if not 1024 * 1024 <= int(memory_bytes) <= 64 * 1024 * 1024:
        raise ValueError("Memory test size must be between 1 and 64 MiB")
    if not 1024 * 1024 <= int(disk_bytes) <= 32 * 1024 * 1024:
        raise ValueError("Disk test size must be between 1 and 32 MiB")

    cpu_samples, checksums = [], []
    for _ in range(int(cpu_runs)):
        elapsed, checksum = _cpu_once(int(cpu_iterations))
        cpu_samples.append(elapsed)
        checksums.append(checksum)
    cpu_median = statistics.median(cpu_samples)

    memory_seconds, memory_checksum = _memory_once(int(memory_bytes))
    disk = _disk_once(int(disk_bytes), temp_directory)
    return {
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "method": "synthetic-local-v1",
        "cpu": {
            "iterations": int(cpu_iterations), "runs": int(cpu_runs),
            "samples_seconds": [round(value, 6) for value in cpu_samples],
            "median_seconds": round(cpu_median, 6),
            "iterations_per_second": round(int(cpu_iterations) / cpu_median, 2) if cpu_median > 0 else None,
            "checksum": checksums[-1],
        },
        "memory": {
            "bytes_touched": int(memory_bytes), "seconds": round(memory_seconds, 6),
            "mib_per_second": round((int(memory_bytes) / (1024 * 1024)) / memory_seconds, 2) if memory_seconds > 0 else None,
            "checksum": memory_checksum,
        },
        "disk": {
            **disk,
            "write_mib_per_second": round((int(disk_bytes) / (1024 * 1024)) / disk["write_seconds"], 2) if disk["write_seconds"] > 0 else None,
            "read_mib_per_second": round((int(disk_bytes) / (1024 * 1024)) / disk["read_seconds"], 2) if disk["read_seconds"] > 0 else None,
        },
        "notes": [
            "Synthetic local tests; not Roblox FPS or in-game performance.",
            "Results vary with background load, thermal state, filesystem cache and storage device.",
            "Disk test uses a temporary file and removes it after the test.",
        ],
    }


class BenchmarkHistory:
    def __init__(self, path: str | Path | None = None):
        root = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))).expanduser()
        self.path = Path(path).expanduser() if path else root / "pichustrap" / "benchmark-history.json"

    def _load(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                raise ValueError("Invalid benchmark history format")
            return [item for item in data["results"] if isinstance(item, dict)]
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"Could not read benchmark history: {exc}") from exc

    def add(self, result: dict) -> None:
        items = (self._load() + [dict(result)])[-100:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".benchmark-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"schema": 1, "results": items}, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def recent(self, limit: int = 20) -> list[dict]:
        return list(reversed(self._load()[-max(1, min(int(limit), 100)):]))
