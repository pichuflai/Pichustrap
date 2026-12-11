"""Local, atomic registry for user-selected community catalog files.

The registry stores validated metadata only. It never fetches catalog URLs or
installs packages. Catalog publishers and entries remain unverified.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .mod_catalog import MAX_CATALOG_BYTES, validate_catalog_document

MAX_SOURCES = 50
MAX_REGISTRY_BYTES = 12 * 1024 * 1024


def registry_path() -> Path:
    root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return root / "pichustrap" / "community_catalog_sources.json"


def _identity(catalog: dict[str, Any]) -> str:
    value = f"{catalog['publisher'].casefold()}\0{catalog['name'].casefold()}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def _read_registry(path: Path) -> list[dict[str, Any]]:
    if path.is_symlink():
        raise ValueError("El registro de catálogos no puede ser un enlace simbólico.")
    if not path.exists():
        return []
    if not path.is_file() or path.stat().st_size > MAX_REGISTRY_BYTES:
        raise ValueError("El registro local no es válido o supera 12 MiB.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"No se pudo leer el registro local: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("sources"), list):
        raise ValueError("El registro local tiene un esquema inválido.")
    if len(data["sources"]) > MAX_SOURCES:
        raise ValueError("El registro contiene demasiadas fuentes.")
    result = []
    seen = set()
    for item in data["sources"]:
        if not isinstance(item, dict) or not isinstance(item.get("catalog"), dict):
            raise ValueError("Hay una fuente corrupta en el registro.")
        catalog = item["catalog"]
        # Revalidate persisted data instead of trusting a mutable local JSON file.
        normalized = validate_catalog_document(json.dumps({
            "schema_version": catalog.get("schema_version"), "name": catalog.get("name"),
            "publisher": catalog.get("publisher"), "mods": catalog.get("mods"),
        }, ensure_ascii=False))
        source_id = _identity(normalized)
        if source_id in seen:
            raise ValueError("El registro contiene fuentes duplicadas.")
        seen.add(source_id)
        result.append({"id": source_id, "catalog": normalized,
                       "origin": str(item.get("origin", ""))[:255],
                       "content_sha256": str(item.get("content_sha256", ""))[:64]})
    return result


def list_sources(path: str | Path | None = None) -> list[dict[str, Any]]:
    return _read_registry(Path(path) if path is not None else registry_path())


def _write_registry(sources: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("El registro de catálogos no puede ser un enlace simbólico.")
    payload = json.dumps({"schema_version": 1, "sources": sources}, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_REGISTRY_BYTES:
        raise ValueError("El registro superaría el límite de 12 MiB.")
    fd, temporary = tempfile.mkstemp(prefix=".catalog-sources-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def add_or_update_source(document: bytes | str, *, origin: str = "",
                         path: str | Path | None = None) -> dict[str, Any]:
    raw = document.encode("utf-8") if isinstance(document, str) else document
    if not isinstance(raw, bytes) or len(raw) > MAX_CATALOG_BYTES:
        raise ValueError("El catálogo supera el límite de 2 MiB o no es válido.")
    catalog = validate_catalog_document(raw)
    target = Path(path) if path is not None else registry_path()
    sources = _read_registry(target)
    source_id = _identity(catalog)
    record = {"id": source_id, "catalog": catalog, "origin": Path(origin).name[:255] if origin else "",
              "content_sha256": hashlib.sha256(raw).hexdigest()}
    replaced = any(item["id"] == source_id for item in sources)
    if replaced:
        sources = [item for item in sources if item["id"] != source_id]
    elif len(sources) >= MAX_SOURCES:
        raise ValueError(f"Se alcanzó el límite de {MAX_SOURCES} fuentes comunitarias.")
    sources.append(record)
    _write_registry(sources, target)
    return {"id": source_id, "catalog": catalog, "origin": record["origin"],
            "updated": replaced, "content_sha256": record["content_sha256"]}


def remove_source(source_id: str, *, path: str | Path | None = None) -> bool:
    if not isinstance(source_id, str) or len(source_id) != 24 or any(c not in "0123456789abcdef" for c in source_id):
        raise ValueError("Identificador de fuente inválido.")
    target = Path(path) if path is not None else registry_path()
    sources = _read_registry(target)
    remaining = [item for item in sources if item["id"] != source_id]
    if len(remaining) == len(sources):
        return False
    _write_registry(remaining, target)
    return True
