"""Conservative comparison of imported community packages with catalog snapshots."""
from __future__ import annotations

import re
from typing import Any

_SEMVER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


def _version(value: str) -> tuple[Any, ...] | None:
    if not isinstance(value, str):
        return None
    match = _SEMVER.fullmatch(value.strip())
    if not match:
        return None
    major, minor, patch = (int(match.group(i)) for i in (1, 2, 3))
    pre = match.group(4)
    if pre is None:
        suffix: tuple[Any, ...] = (1,)
    else:
        identifiers = []
        for item in pre.split("."):
            if item.isdigit():
                if len(item) > 1 and item.startswith("0"):
                    return None
                identifiers.append((0, int(item)))
            else:
                identifiers.append((1, item))
        suffix = (0, tuple(identifiers))
    return major, minor, patch, suffix


def compare_catalog_with_library(catalog: dict[str, Any], packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compare only packages with explicit community provenance; never installs anything."""
    if not isinstance(catalog, dict) or not isinstance(catalog.get("mods"), list):
        raise ValueError("Catálogo no validado.")
    if not isinstance(packages, (list, tuple)):
        raise ValueError("La biblioteca de paquetes debe ser una lista.")
    installed: dict[str, list[dict[str, Any]]] = {}
    for package in packages:
        source = package.get("community_source") if isinstance(package, dict) else None
        if not isinstance(source, dict):
            continue
        identity = (source.get("publisher"), source.get("catalog_name"), source.get("mod_id"))
        if any(not isinstance(value, str) or not value.strip() for value in identity):
            continue
        version = source.get("version")
        sha256 = source.get("sha256")
        if not isinstance(version, str) or not version.strip() or not isinstance(sha256, str) or not sha256.strip():
            continue
        key = tuple(value.strip().casefold() for value in identity)
        installed.setdefault("|".join(key), []).append({
            "package_id": package.get("id") if isinstance(package.get("id"), str) else None,
            "version": version,
            "sha256": sha256,
            "name": package.get("name") if isinstance(package.get("name"), str) else None,
        })
    results = []
    publisher = catalog.get("publisher")
    catalog_name = catalog.get("name")
    if not isinstance(publisher, str) or not publisher.strip() or not isinstance(catalog_name, str) or not catalog_name.strip():
        raise ValueError("Identidad del catálogo inválida.")
    for entry in catalog["mods"]:
        if not isinstance(entry, dict):
            continue
        mod_id = entry.get("id")
        if not isinstance(mod_id, str) or not mod_id.strip():
            continue
        entry_sha = entry.get("sha256")
        entry_sha_str = entry_sha if isinstance(entry_sha, str) else None
        entry_version = entry.get("version")
        entry_version_str = entry_version if isinstance(entry_version, str) else None
        entry_name = entry.get("name")
        entry_name_str = entry_name if isinstance(entry_name, str) else None
        key = "|".join((publisher.strip().casefold(), catalog_name.strip().casefold(), mod_id.strip().casefold()))
        prior = installed.get(key, [])
        if not prior:
            status = "not_imported"
        else:
            hashes = {row["sha256"] for row in prior}
            latest = _version(entry_version_str) if entry_version_str is not None else None
            previous_versions = [_version(row.get("version")) for row in prior]
            if entry_sha_str is not None and entry_sha_str in hashes:
                status = "current_hash_present"
            elif latest is None or any(value is None for value in previous_versions):
                status = "comparison_unknown"
            else:
                newest_installed = max(previous_versions)
                if latest > newest_installed:
                    status = "update_available"
                elif latest == newest_installed:
                    status = "hash_changed_same_version"
                else:
                    status = "catalog_not_newer"
        results.append({
            "mod_id": mod_id,
            "name": entry_name_str,
            "catalog_version": entry_version_str,
            "catalog_sha256": entry_sha_str,
            "status": status,
            "previous_packages": prior,
            "trust_status": "unverified",
            "compatibility_status": "unverified",
        })
    return results
