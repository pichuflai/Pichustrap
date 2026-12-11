"""Strict, non-executing parser for community mod catalog documents.

Catalog entries are untrusted metadata. This module deliberately does not fetch,
install, execute, or certify packages.
"""
from __future__ import annotations

import ipaddress
import json
import re
from typing import Any
from urllib.parse import urlsplit

MAX_CATALOG_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 500
MAX_TEXT = 2000
_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")
_SHA_RE = re.compile(r"^[a-f0-9]{64}$")
_ALLOWED_CATEGORIES = {
    "Cursors", "Sounds", "Fonts", "Textures / Images",
    "Models / Meshes", "General / Unclassified",
}


def _text(value: Any, field: str, *, required: bool = True, limit: int = MAX_TEXT) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"El campo {field} debe ser texto.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"El campo {field} es obligatorio.")
    if len(value) > limit or any(ord(char) < 32 and char not in "\t\n\r" for char in value):
        raise ValueError(f"El campo {field} es demasiado largo o contiene caracteres de control.")
    return value


def _https_url(value: Any, field: str) -> str:
    url = _text(value, field, limit=2048)
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"URL inválida en {field}.") from exc
    if (parsed.scheme.lower() != "https" or not host or parsed.username is not None
            or parsed.password is not None or parsed.fragment or port not in (None, 443)):
        raise ValueError(f"{field} debe ser una URL HTTPS pública, sin credenciales, fragmentos ni puertos alternativos.")
    if host.casefold() in {"localhost", "localhost.localdomain"} or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError(f"{field} no puede apuntar a un host local.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError(f"{field} no puede apuntar a una dirección IP no pública.")
    if address is None:
        labels = host.rstrip(".").split(".")
        if (not re.fullmatch(r"[A-Za-z0-9.-]+", host) or not labels
                or any(not label or len(label) > 63
                       or label.startswith("-") or label.endswith("-")
                       for label in labels)):
            raise ValueError(f"Host inválido en {field}.")
    return url


def validate_catalog_document(document: str | bytes) -> dict[str, Any]:
    """Validate a catalog schema; every item remains explicitly unverified."""
    if isinstance(document, bytes):
        if len(document) > MAX_CATALOG_BYTES:
            raise ValueError("El catálogo supera el límite de 2 MiB.")
        try:
            document = document.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("El catálogo debe estar codificado en UTF-8.") from exc
    elif not isinstance(document, str):
        raise ValueError("El catálogo debe ser texto JSON o bytes UTF-8.")
    if len(document.encode("utf-8")) > MAX_CATALOG_BYTES:
        raise ValueError("El catálogo supera el límite de 2 MiB.")
    try:
        data = json.loads(document, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"JSON de catálogo inválido: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Versión de esquema de catálogo no compatible.")
    entries = data.get("mods")
    if not isinstance(entries, list) or not entries or len(entries) > MAX_ENTRIES:
        raise ValueError(f"El catálogo debe contener entre 1 y {MAX_ENTRIES} mods.")
    publisher = _text(data.get("publisher"), "publisher", limit=120)
    catalog_name = _text(data.get("name"), "name", limit=120)
    normalized = []
    seen = set()
    for index, item in enumerate(entries):
        prefix = f"mods[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{prefix} debe ser un objeto.")
        mod_id = _text(item.get("id"), f"{prefix}.id", limit=80)
        if not _ID_RE.fullmatch(mod_id) or mod_id.casefold() in seen:
            raise ValueError(f"Identificador inválido o duplicado: {mod_id!r}.")
        seen.add(mod_id.casefold())
        category = _text(item.get("category"), f"{prefix}.category", limit=64)
        if category not in _ALLOWED_CATEGORIES:
            raise ValueError(f"Categoría no reconocida en {mod_id}.")
        digest = _text(item.get("sha256"), f"{prefix}.sha256", limit=64).lower()
        if not _SHA_RE.fullmatch(digest):
            raise ValueError(f"SHA-256 inválido en {mod_id}.")
        size = item.get("size_bytes")
        if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= 200 * 1024 * 1024:
            raise ValueError(f"size_bytes inválido en {mod_id}; el límite es 200 MiB.")
        game_version = _text(item.get("game_version"), f"{prefix}.game_version", required=False, limit=80)
        normalized.append({
            "id": mod_id,
            "name": _text(item.get("name"), f"{prefix}.name", limit=120),
            "version": _text(item.get("version"), f"{prefix}.version", limit=40),
            "description": _text(item.get("description", ""), f"{prefix}.description", required=False, limit=1000),
            "author": _text(item.get("author"), f"{prefix}.author", limit=120),
            "category": category,
            "download_url": _https_url(item.get("download_url"), f"{prefix}.download_url"),
            "sha256": digest,
            "size_bytes": size,
            "game_version": game_version or None,
            "trust_status": "unverified",
            "compatibility_status": "declared_unverified" if game_version else "unknown",
        })
    return {
        "schema_version": 1,
        "name": catalog_name,
        "publisher": publisher,
        "trust_status": "unverified",
        "mods": normalized,
        "notice": "Metadatos comunitarios no verificados. HTTPS y SHA-256 no certifican al autor ni garantizan que el archivo sea seguro.",
    }


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Clave JSON duplicada: {key}")
        result[key] = value
    return result


def search_catalog(catalog: dict[str, Any], query: str = "", category: str = "") -> list[dict[str, Any]]:
    """Filter an already validated catalog without changing trust/compatibility labels."""
    if (not isinstance(catalog, dict) or catalog.get("schema_version") != 1
            or not isinstance(catalog.get("mods"), list)
            or any(not isinstance(item, dict) for item in catalog["mods"])):
        raise ValueError("Catálogo no validado.")
    query = _text(query, "query", required=False, limit=200).casefold()
    category = _text(category, "category", required=False, limit=64)
    if category and category not in _ALLOWED_CATEGORIES:
        raise ValueError("Categoría no reconocida.")
    matches = []
    for item in catalog["mods"]:
        haystack = " ".join(str(item.get(key, "")) for key in ("name", "description", "author", "id")).casefold()
        if (not query or query in haystack) and (not category or item.get("category") == category):
            matches.append(dict(item))
    return matches
