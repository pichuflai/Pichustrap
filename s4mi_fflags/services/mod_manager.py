"""Safe local mod-package library for Pichustrap.

This module imports ZIP packages into Pichustrap-managed storage only. It does
not discover Sober internals, install into the game, or modify Sober files.
"""
from __future__ import annotations

import hashlib
import fcntl
import json
import ctypes
import errno
import os
import re
import secrets
import shutil
import stat
import tempfile
import unicodedata
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

MAX_ARCHIVE_BYTES = 200 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_FILES = 2000
MAX_ARCHIVE_ENTRIES = 4000
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_REGISTRY_BYTES = 4 * 1024 * 1024
MAX_INSTALLED_MODS = 1000
MAX_RATIO = 1000
MAX_PATH_COMPONENTS = 64
MAX_PATH_BYTES = 4096
MANIFEST = "pichustrap-mod.json"

_DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
_FILE_READ_FLAGS = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)


def _open_absolute_dir(path: str | Path, *, create: bool = False, mode: int = 0o700) -> int:
    """Open an absolute directory one component at a time without following symlinks.

    The returned descriptor pins the final directory. Every lookup is relative to
    an already-open directory descriptor, avoiding pathname re-resolution races.
    """
    candidate = Path(os.path.abspath(Path(path).expanduser()))
    if not candidate.is_absolute():
        raise ValueError("La ruta debe ser absoluta.")
    fd = os.open(candidate.anchor, _DIR_FLAGS)
    try:
        for component in candidate.parts[1:]:
            try:
                next_fd = os.open(component, _DIR_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                try:
                    os.mkdir(component, mode, dir_fd=fd)
                except FileExistsError:
                    pass
                next_fd = os.open(component, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except Exception:
        os.close(fd)
        raise


def _open_child_dir(parent_fd: int, name: str, *, create: bool = False, mode: int = 0o700) -> int:
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ValueError("Componente de directorio inválido.")
    try:
        return os.open(name, _DIR_FLAGS, dir_fd=parent_fd)
    except FileNotFoundError:
        if not create:
            raise
        try:
            os.mkdir(name, mode, dir_fd=parent_fd)
        except FileExistsError:
            pass
        return os.open(name, _DIR_FLAGS, dir_fd=parent_fd)


def _open_relative_parent(root_fd: int, parts: tuple[str, ...], *, create: bool = False) -> tuple[int, str]:
    if not parts or any(part in ("", ".", "..") or "/" in part or "\\" in part for part in parts):
        raise ValueError("Ruta relativa insegura.")
    current = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            next_fd = _open_child_dir(current, part, create=create)
            os.close(current)
            current = next_fd
        return current, parts[-1]
    except Exception:
        os.close(current)
        raise


def _open_regular_at(parent_fd: int, name: str, *, max_bytes: int | None = None) -> int:
    fd = os.open(name, _FILE_READ_FLAGS, dir_fd=parent_fd)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode):
        os.close(fd)
        raise ValueError(f"No es un archivo regular: {name}")
    if max_bytes is not None and info.st_size > max_bytes:
        os.close(fd)
        raise ValueError(f"El archivo supera el límite permitido: {name}")
    return fd


def _read_fd_limited(fd: int, limit: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = os.read(fd, min(1024 * 1024, limit + 1 - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > limit:
            raise ValueError("El archivo supera el límite permitido.")
    return b"".join(chunks)


def _json_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Clave JSON duplicada: {key}")
        result[key] = value
    return result


def _hash_fd(fd: int) -> str:
    digest = hashlib.sha256()
    os.lseek(fd, 0, os.SEEK_SET)
    while True:
        chunk = os.read(fd, 1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
    os.lseek(fd, 0, os.SEEK_SET)
    return digest.hexdigest()


def _atomic_write_at(directory_fd: int, name: str, data: bytes, *, mode: int = 0o600) -> None:
    temporary = f".{name}.{secrets.token_hex(12)}.tmp"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0), mode, dir_fd=directory_fd)
    try:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            view = view[written:]
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(temporary, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
        os.fsync(directory_fd)
    except Exception:
        if fd >= 0:
            os.close(fd)
        try:
            os.unlink(temporary, dir_fd=directory_fd)
        except OSError:
            pass
        raise


def library_directory() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")).expanduser()
    return base / "pichustrap" / "mod-library"


def _safe_name(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._ -]+", "_", value).strip(" ._")
    return (value or "Mod package")[:80]


def _rename_noreplace_at(source_fd: int, source_name: str, destination_fd: int, destination_name: str) -> None:
    """Linux renameat2(RENAME_NOREPLACE), refusing unsafe fallback semantics."""
    libc = ctypes.CDLL(None, use_errno=True)
    renameat2 = getattr(libc, "renameat2", None)
    if renameat2 is None:
        raise OSError(errno.ENOSYS, "renameat2(RENAME_NOREPLACE) no está disponible")
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    result = renameat2(source_fd, os.fsencode(source_name), destination_fd,
                       os.fsencode(destination_name), 1)  # RENAME_NOREPLACE
    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), destination_name)


def _write_new_at(directory_fd: int, name: str, data: bytes, *, mode: int = 0o600) -> None:
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0), mode, dir_fd=directory_fd)
    try:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)


def _read_manifest_fd(folder_fd: int, folder_name: str) -> dict[str, Any]:
    fd = _open_regular_at(folder_fd, MANIFEST, max_bytes=MAX_MANIFEST_BYTES)
    try:
        raw = _read_fd_limited(fd, MAX_MANIFEST_BYTES)
    finally:
        os.close(fd)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_no_duplicates)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Paquete inválido ({folder_name}): {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"Manifiesto incompatible: {folder_name}")
    if "files_sha256" in data:
        hashes = data["files_sha256"]
        if not isinstance(hashes, dict) or len(hashes) > MAX_FILES:
            raise ValueError("El manifiesto contiene una tabla de hashes inválida.")
        for name, digest in hashes.items():
            parts = PurePosixPath(name).parts if isinstance(name, str) else ()
            if (not isinstance(name, str) or not name or "\\" in name
                    or PurePosixPath(name).is_absolute() or not parts or PurePosixPath(name).as_posix() != name
                    or ".." in parts or "." in parts
                    or len(parts) > MAX_PATH_COMPONENTS or len(name.encode("utf-8", errors="surrogatepass")) > MAX_PATH_BYTES
                    or any(not part or len(part.encode("utf-8", errors="surrogatepass")) > 255 for part in parts)
                    or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
                raise ValueError("El manifiesto contiene una ruta o hash inválido.")
    return data


def _read_manifest(folder: Path) -> dict[str, Any]:
    folder_fd = _open_absolute_dir(folder, create=False)
    try:
        return _read_manifest_fd(folder_fd, folder.name)
    except OSError as exc:
        raise ValueError(f"Paquete inválido ({folder.name}): {exc}") from exc
    finally:
        os.close(folder_fd)


def classify_package_paths(paths: list[str]) -> list[str]:
    """Classify assets from their paths/extensions; never infer game-version support."""
    categories: set[str] = set()
    for value in paths:
        path = PurePosixPath(value)
        parts = {part.casefold() for part in path.parts}
        suffix = path.suffix.casefold()
        if parts & {"cursor", "cursors"} or "cursor" in path.name.casefold():
            categories.add("Cursors")
        if parts & {"sound", "sounds", "audio"} or suffix in {".ogg", ".mp3", ".wav", ".flac"}:
            categories.add("Sounds")
        if parts & {"font", "fonts"} or suffix in {".ttf", ".otf", ".woff", ".woff2"}:
            categories.add("Fonts")
        if parts & {"texture", "textures", "image", "images", "decals"} or suffix in {".png", ".jpg", ".jpeg", ".webp", ".dds"}:
            categories.add("Textures / Images")
        if parts & {"model", "models", "mesh", "meshes"} or suffix in {".obj", ".fbx", ".mesh"}:
            categories.add("Models / Meshes")
    return sorted(categories) if categories else ["General / Unclassified"]


def list_packages(root: str | Path | None = None) -> list[dict[str, Any]]:
    base = Path(root) if root is not None else library_directory()
    if not base.exists():
        return []
    if base.is_symlink() or not base.is_dir():
        raise ValueError("La biblioteca de mods no es un directorio seguro.")
    result = []
    for folder in sorted(base.iterdir(), key=lambda item: item.name.casefold()):
        if not folder.is_dir() or folder.is_symlink() or folder.name.startswith("."):
            continue
        try:
            data = _read_manifest(folder)
            result.append({
                "id": folder.name,
                "name": str(data.get("name", folder.name)),
                "imported_at": str(data.get("imported_at", "")),
                "file_count": int(data.get("file_count", 0)),
                "size_bytes": int(data.get("size_bytes", 0)),
                "source": str(data.get("source", "ZIP")),
                "paths": sorted(list(data.get("files_sha256", {}).keys()), key=str.casefold),
                "categories": classify_package_paths(list(data.get("files_sha256", {}).keys())),
                "community_source": data.get("community_source") if isinstance(data.get("community_source"), dict) else None,
                "archive_sha256": data.get("archive_sha256", ""),
                "compatibility": "Asset Overlay · versión del juego no verificada",
            })
        except (ValueError, TypeError):
            continue
    return result


_REVIEW_EXECUTABLE_SUFFIXES = {".exe", ".dll", ".so", ".dylib", ".appimage", ".bin", ".desktop"}
_REVIEW_SCRIPT_SUFFIXES = {".js", ".mjs", ".cjs", ".lua", ".rb", ".ps1", ".bat", ".cmd", ".service", ".socket", ".sh", ".bash", ".py"}

def _review_package_files(files: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Produce conservative review hints; this is not malware detection."""
    findings: list[dict[str, str]] = []
    executable = [item["path"] for item in files if PurePosixPath(item["path"]).suffix.casefold() in _REVIEW_EXECUTABLE_SUFFIXES]
    scripts = [item["path"] for item in files if PurePosixPath(item["path"]).suffix.casefold() in _REVIEW_SCRIPT_SUFFIXES]
    hidden = [item["path"] for item in files if any(part.startswith(".") for part in PurePosixPath(item["path"]).parts)]
    if executable:
        findings.append({"level": "warning", "code": "executable_payload",
                         "message": f"Contiene {len(executable)} archivo(s) ejecutable(s) o de sistema. No se ejecutan; verificá si son necesarios.",
                         "examples": ", ".join(executable[:5])})
    if scripts:
        findings.append({"level": "warning", "code": "script_payload",
                         "message": f"Contiene {len(scripts)} script(s) o archivos de automatización. Pichustrap no los ejecuta.",
                         "examples": ", ".join(scripts[:5])})
    if hidden:
        findings.append({"level": "review", "code": "hidden_paths",
                         "message": f"Contiene {len(hidden)} ruta(s) oculta(s); revisá que sean esperadas.",
                         "examples": ", ".join(hidden[:5])})
    if len(files) > 500:
        findings.append({"level": "review", "code": "large_package",
                         "message": f"Paquete grande: {len(files)} archivos. Confirmá que incluya solo los assets que buscás.",
                         "examples": ""})
    if not findings:
        findings.append({"level": "info", "code": "no_obvious_flags",
                         "message": "No se detectaron extensiones que requieran revisión adicional. Esto no garantiza que el contenido sea seguro.",
                         "examples": ""})
    return findings


def inspect_package(package_id: str, root: str | Path | None = None) -> dict[str, Any]:
    """Return a read-only, integrity-checked package preview for the GUI."""
    if not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id):
        raise ValueError("Identificador de paquete inválido.")
    base = Path(root) if root is not None else library_directory()
    base_fd = _open_absolute_dir(base, create=False)
    package_fd = content_fd = -1
    try:
        package_fd = _open_child_dir(base_fd, package_id, create=False)
        manifest = _read_manifest_fd(package_fd, package_id)
        content_fd = _open_child_dir(package_fd, "content", create=False)
        entries = _iter_regular_files(content_fd)
        actual = {"/".join(parts): size for parts, size in entries}
        expected_hashes = manifest.get("files_sha256", {})
        if not isinstance(expected_hashes, dict) or set(actual) != set(expected_hashes):
            raise ValueError("El contenido del paquete no coincide con su manifiesto.")
        files = []
        for name in sorted(actual, key=str.casefold):
            parts = tuple(PurePosixPath(name).parts)
            parent_fd, leaf = _open_relative_parent(content_fd, parts, create=False)
            try:
                file_fd = _open_regular_at(parent_fd, leaf, max_bytes=MAX_FILE_BYTES)
                try:
                    actual_hash = _hash_fd(file_fd)
                finally:
                    os.close(file_fd)
            finally:
                os.close(parent_fd)
            if actual_hash != expected_hashes[name]:
                raise ValueError(f"El archivo fue modificado después de importarlo: {name}")
            files.append({"path": name, "size_bytes": actual[name], "sha256": actual_hash})
        return {"id": package_id, "name": str(manifest.get("name", package_id)),
                "imported_at": str(manifest.get("imported_at", "")),
                "file_count": len(files), "size_bytes": sum(item["size_bytes"] for item in files),
                "content_sha256": str(manifest.get("content_sha256", "")), "files": files,
                "review_findings": _review_package_files(files),
                "review_notice": "Revisión heurística de nombres/extensiones; no es un antivirus ni certifica seguridad."}
    finally:
        if content_fd >= 0:
            os.close(content_fd)
        if package_fd >= 0:
            os.close(package_fd)
        os.close(base_fd)


def import_package(archive: str | Path, root: str | Path | None = None, *, source_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    """Import a bounded ZIP using no-follow source and dirfd-relative staging."""
    source = Path(os.path.abspath(Path(archive).expanduser()))
    source_fd = os.open(source, _FILE_READ_FLAGS)
    source_info = os.fstat(source_fd)
    if not stat.S_ISREG(source_info.st_mode):
        os.close(source_fd)
        raise FileNotFoundError(f"No se encontró un ZIP regular: {source}")
    if source_info.st_size > MAX_ARCHIVE_BYTES:
        os.close(source_fd)
        raise ValueError("El ZIP supera el límite de 200 MiB.")
    provenance = None
    if source_metadata is not None:
        if not isinstance(source_metadata, dict):
            os.close(source_fd)
            raise ValueError("Metadatos de procedencia inválidos.")
        allowed = {"catalog_name", "publisher", "mod_id", "version", "sha256"}
        if set(source_metadata) != allowed or any(not isinstance(source_metadata.get(k), str) or not source_metadata[k].strip() for k in allowed):
            os.close(source_fd)
            raise ValueError("Metadatos de procedencia incompletos.")
        if not re.fullmatch(r"[a-f0-9]{64}", source_metadata["sha256"]):
            os.close(source_fd)
            raise ValueError("Hash de procedencia inválido.")
        if source_metadata["sha256"] != _hash_fd(source_fd):
            os.close(source_fd)
            raise ValueError("El hash del ZIP no coincide con la procedencia declarada.")
        provenance = {key: source_metadata[key] for key in sorted(allowed)}

    base = Path(os.path.abspath(Path(root) if root is not None else library_directory()))
    base_fd = -1
    staging_name = f".import-{secrets.token_hex(12)}"
    staging_fd = -1
    content_fd = -1
    try:
        base_fd = _open_absolute_dir(base, create=True)
        os.mkdir(staging_name, 0o700, dir_fd=base_fd)
        staging_fd = _open_child_dir(base_fd, staging_name, create=False)
        os.mkdir("content", 0o700, dir_fd=staging_fd)
        content_fd = _open_child_dir(staging_fd, "content", create=False)
        package_id = uuid.uuid4().hex

        archive_stream = os.fdopen(os.dup(source_fd), "rb")
        try:
            with zipfile.ZipFile(archive_stream, "r") as bundle:
                entries = bundle.infolist()
                if not entries or len(entries) > MAX_ARCHIVE_ENTRIES:
                    raise ValueError(f"El ZIP debe contener entre 1 y {MAX_ARCHIVE_ENTRIES} entradas.")
                files = [item for item in entries if not item.is_dir()]
                if not files:
                    raise ValueError("El ZIP no contiene archivos.")
                if len(files) > MAX_FILES:
                    raise ValueError(f"El ZIP supera el límite de {MAX_FILES} archivos.")
                total = 0
                records = []
                nodes: dict[str, str] = {}
                normalized_names: set[str] = set()
                for item in entries:
                    raw = item.filename
                    is_dir = item.is_dir()
                    name = raw[:-1] if is_dir and raw.endswith("/") else raw
                    components = name.split("/")
                    if (not name or name.startswith("/") or "\\" in raw or "\x00" in raw
                            or any(part in ("", ".", "..") for part in components)
                            or len(components) > MAX_PATH_COMPONENTS
                            or len(raw.encode("utf-8", errors="surrogatepass")) > MAX_PATH_BYTES
                            or any(len(part.encode("utf-8", errors="surrogatepass")) > 255 for part in components)
                            or re.match(r"^[A-Za-z]:", name)):
                        raise ValueError(f"Ruta insegura o demasiado profunda dentro del ZIP: {raw!r}")
                    path = PurePosixPath(name)
                    if path.is_absolute():
                        raise ValueError(f"Ruta absoluta dentro del ZIP: {raw!r}")
                    canonical = "/".join(unicodedata.normalize("NFC", part).casefold() for part in components)
                    if canonical in normalized_names:
                        raise ValueError(f"Ruta duplicada o ambigua dentro del ZIP: {raw!r}")
                    normalized_names.add(canonical)
                    mode = (item.external_attr >> 16) & 0xFFFF
                    file_type = stat.S_IFMT(mode)
                    expected_type = stat.S_IFDIR if is_dir else stat.S_IFREG
                    if file_type not in (0, expected_type):
                        raise ValueError(f"No se permiten archivos especiales o tipos inconsistentes dentro del ZIP: {raw}")
                    if item.flag_bits & 0x1:
                        raise ValueError("No se admiten archivos ZIP cifrados.")
                    if item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                        raise ValueError(f"Método de compresión no permitido: {raw}")
                    for index in range(1, len(components)):
                        ancestor = "/".join(components[:index])
                        ancestor_key = "/".join(unicodedata.normalize("NFC", part).casefold() for part in components[:index])
                        if nodes.get(ancestor_key) == "file":
                            raise ValueError(f"Colisión archivo/directorio dentro del ZIP: {raw!r}")
                        nodes.setdefault(ancestor_key, "dir")
                    if canonical in nodes:
                        if not (is_dir and nodes[canonical] == "dir"):
                            raise ValueError(f"Ruta duplicada o ambigua dentro del ZIP: {raw!r}")
                    elif not is_dir and any(key.startswith(canonical + "/") for key in nodes):
                        raise ValueError(f"Colisión archivo/directorio dentro del ZIP: {raw!r}")
                    nodes[canonical] = "dir" if is_dir else "file"
                    if is_dir:
                        continue
                    if item.file_size > MAX_FILE_BYTES:
                        raise ValueError(f"Archivo demasiado grande: {raw}")
                    total += item.file_size
                    if total > MAX_ARCHIVE_BYTES:
                        raise ValueError("El contenido descomprimido supera 200 MiB.")
                    if item.file_size and item.compress_size == 0:
                        raise ValueError(f"Ratio de compresión no válido: {raw}")
                    if item.compress_size and item.file_size / item.compress_size > MAX_RATIO:
                        raise ValueError(f"Ratio de compresión sospechoso: {raw}")
                    records.append((item, path))

                digest = hashlib.sha256()
                actual_total = 0
                file_hashes: dict[str, str] = {}
                for item, relative in records:
                    parts = tuple(relative.parts)
                    target_parent, target_name = _open_relative_parent(content_fd, parts, create=True)
                    try:
                        target_fd = os.open(target_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=target_parent)
                        actual_file_size = 0
                        file_digest = hashlib.sha256()
                        try:
                            with bundle.open(item, "r") as reader:
                                while True:
                                    chunk = reader.read(1024 * 1024)
                                    if not chunk:
                                        break
                                    actual_file_size += len(chunk)
                                    actual_total += len(chunk)
                                    if actual_file_size > MAX_FILE_BYTES or actual_total > MAX_ARCHIVE_BYTES:
                                        raise ValueError("El contenido real descomprimido supera los límites permitidos.")
                                    view = memoryview(chunk)
                                    while view:
                                        written = os.write(target_fd, view)
                                        view = view[written:]
                                    digest.update(chunk)
                                    file_digest.update(chunk)
                            os.fsync(target_fd)
                        finally:
                            os.close(target_fd)
                        if actual_file_size != item.file_size:
                            raise ValueError(f"Tamaño inconsistente en el ZIP: {item.filename}")
                        file_hashes[relative.as_posix()] = file_digest.hexdigest()
                    finally:
                        os.close(target_parent)
                if actual_total != total:
                    raise ValueError("El tamaño descomprimido del ZIP no coincide con su índice.")
        finally:
            archive_stream.close()

        after_info = os.fstat(source_fd)
        if (after_info.st_dev, after_info.st_ino, after_info.st_size, after_info.st_mtime_ns, after_info.st_ctime_ns) != (
                source_info.st_dev, source_info.st_ino, source_info.st_size, source_info.st_mtime_ns, source_info.st_ctime_ns):
            raise ValueError("El ZIP de origen cambió durante la importación.")

        manifest = {
            "schema_version": 1,
            "id": package_id,
            "name": _safe_name(source.stem),
            "source": "ZIP",
            "original_filename": source.name,
            "imported_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "file_count": len(records),
            "size_bytes": total,
            "content_sha256": digest.hexdigest(),
            "archive_sha256": _hash_fd(source_fd),
            "community_source": provenance,
            "files_sha256": file_hashes,
            "activation": "not_supported_pending_verified_sober_mod_path",
        }
        _write_new_at(staging_fd, MANIFEST, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        os.fsync(staging_fd)
        os.close(content_fd)
        content_fd = -1
        os.close(staging_fd)
        staging_fd = -1
        _rename_noreplace_at(base_fd, staging_name, base_fd, package_id)
        os.fsync(base_fd)
        final = base / package_id
        return {"id": package_id, "name": manifest["name"], "file_count": len(records), "size_bytes": total,
                "imported_at": manifest["imported_at"], "content_sha256": manifest["content_sha256"],
                "path": str(final)}
    except Exception:
        if staging_fd >= 0:
            os.close(staging_fd)
            staging_fd = -1
        if content_fd >= 0:
            os.close(content_fd)
            content_fd = -1
        if base_fd >= 0:
            try:
                _remove_tree_at(base_fd, staging_name)
            except OSError:
                pass
        raise
    finally:
        os.close(source_fd)
        if base_fd >= 0:
            os.close(base_fd)


def _remove_package_locked(package_id: str, root: str | Path | None = None) -> None:
    if not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id):
        raise ValueError("Identificador de paquete inválido.")
    base = Path(root) if root is not None else library_directory()
    base_fd = _open_absolute_dir(base, create=False)
    quarantine = f".remove-{secrets.token_hex(12)}"
    try:
        try:
            package_fd = _open_child_dir(base_fd, package_id, create=False)
        except FileNotFoundError as exc:
            raise FileNotFoundError("No se encontró el paquete solicitado.") from exc
        try:
            package_info = os.fstat(package_fd)
            _read_manifest(base / package_id)
        finally:
            os.close(package_fd)
        installed = _load_installed(base)
        if package_id in installed["mods"]:
            raise ValueError("Primero desinstalá este paquete de Sober; no se eliminará la fuente mientras siga instalado.")
        # Move the directory to a unique quarantine name first. Verify its inode
        # after the rename before recursively deleting anything.
        _rename_noreplace_at(base_fd, package_id, base_fd, quarantine)
        moved_info = os.stat(quarantine, dir_fd=base_fd, follow_symlinks=False)
        if (not stat.S_ISDIR(moved_info.st_mode) or moved_info.st_dev != package_info.st_dev
                or moved_info.st_ino != package_info.st_ino):
            raise RuntimeError(
                f"El paquete cambió durante la eliminación; no se borró. Revisá el elemento conservado: {base / quarantine}"
            )
        _remove_tree_at(base_fd, quarantine)
    finally:
        os.close(base_fd)


def remove_package(package_id: str, root: str | Path | None = None) -> None:
    base = Path(root) if root is not None else library_directory()
    with _manager_lock(base):
        _remove_package_locked(package_id, base)


def sober_overlay_directory() -> Path:
    """Default documented Sober asset overlay for a per-user Flatpak install."""
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")).expanduser()
    # Flatpak's per-app data normally lives under ~/.var/app, independent of XDG_DATA_HOME.
    return Path.home() / ".var" / "app" / "org.vinegarhq.Sober" / "data" / "sober" / "asset_overlay"


def _state_file(base: Path) -> Path:
    return base / ".installed-mods.json"


@contextmanager
def _manager_lock(base: Path):
    """Serialize Pichustrap operations using a no-follow, dirfd-relative lock.

    This lock coordinates Pichustrap instances only; it is not a lock against
    arbitrary processes modifying the same overlay.
    """
    base_fd = _open_absolute_dir(base, create=False)
    lock_fd = -1
    try:
        lock_fd = os.open(".mod-manager.lock", os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=base_fd)
        info = os.fstat(lock_fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("El bloqueo del Mod Manager no es un archivo regular.")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise ValueError("El bloqueo del Mod Manager pertenece a otro usuario.")
        # A hard-linked lock can alias an unrelated file; permissive modes can
        # expose or allow tampering with synchronization metadata.
        if info.st_nlink != 1:
            raise ValueError("El bloqueo del Mod Manager tiene enlaces duros; se rechaza por seguridad.")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError("Los permisos del bloqueo del Mod Manager deben ser privados (0600).")
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        yield
    finally:
        if lock_fd >= 0:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
            finally:
                os.close(lock_fd)
        os.close(base_fd)


def _load_installed(base: Path) -> dict[str, Any]:
    base_fd = _open_absolute_dir(base, create=False)
    try:
        try:
            fd = _open_regular_at(base_fd, ".installed-mods.json", max_bytes=MAX_REGISTRY_BYTES)
        except FileNotFoundError:
            return {"schema_version": 1, "mods": {}}
        try:
            raw = _read_fd_limited(fd, MAX_REGISTRY_BYTES)
        finally:
            os.close(fd)
    finally:
        os.close(base_fd)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_no_duplicates)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"No se pudo leer el registro de mods: {exc}") from exc
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("mods"), dict)
            or len(data["mods"]) > MAX_INSTALLED_MODS):
        raise ValueError("El registro de mods tiene un formato inválido o supera el límite permitido.")
    for package_id, record in data["mods"].items():
        if not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id) or not isinstance(record, dict):
            raise ValueError("El registro contiene un identificador o entrada inválida.")
        files = record.get("files")
        overlay = record.get("overlay")
        if not isinstance(files, dict) or not files or len(files) > MAX_FILES:
            raise ValueError("El registro contiene una lista de archivos inválida.")
        if not isinstance(overlay, str) or len(overlay) > MAX_PATH_BYTES or not Path(overlay).is_absolute():
            raise ValueError("El registro contiene una ruta de overlay inválida.")
        for relative_name, digest in files.items():
            if not isinstance(relative_name, str):
                raise ValueError("El registro contiene una ruta inválida.")
            relative = PurePosixPath(relative_name)
            parts = relative.parts
            if (not parts or relative.is_absolute() or relative.as_posix() != relative_name
                    or ".." in parts or "." in parts or "\\" in relative_name or relative_name.startswith("/")
                    or len(parts) > MAX_PATH_COMPONENTS
                    or len(relative_name.encode("utf-8", errors="surrogatepass")) > MAX_PATH_BYTES
                    or any(not part or len(part.encode("utf-8", errors="surrogatepass")) > 255 for part in parts)
                    or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
                raise ValueError("El registro contiene una ruta o hash inválido.")
    return data


def _save_installed(base: Path, data: dict[str, Any]) -> None:
    if not isinstance(data.get("mods"), dict) or len(data["mods"]) > MAX_INSTALLED_MODS:
        raise ValueError("El registro de mods supera la cantidad máxima permitida.")
    serialized = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(serialized) > MAX_REGISTRY_BYTES:
        raise ValueError("El registro de mods superaría el límite de 4 MiB.")
    base_fd = _open_absolute_dir(base, create=False)
    try:
        _atomic_write_at(base_fd, ".installed-mods.json", serialized)
    finally:
        os.close(base_fd)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_overlay_path(path: Path, *, create: bool) -> Path:
    path = path.expanduser()
    if not path.is_absolute():
        raise ValueError("La ruta asset_overlay debe ser absoluta.")
    try:
        fd = _open_absolute_dir(path, create=create)
    except OSError as exc:
        raise ValueError(f"La ruta asset_overlay contiene un componente inseguro o no disponible: {exc}") from exc
    os.close(fd)
    return Path(os.path.abspath(path))


def list_installed_packages(root: str | Path | None = None) -> list[dict[str, Any]]:
    base = Path(root) if root is not None else library_directory()
    if not base.exists():
        return []
    data = _load_installed(base)
    result = []
    for package_id, record in data["mods"].items():
        if not isinstance(record, dict):
            continue
        result.append({"id": package_id, "name": str(record.get("name", package_id)),
                       "file_count": len(record.get("files", {})), "overlay": str(record.get("overlay", ""))})
    return sorted(result, key=lambda item: item["name"].casefold())


def _iter_regular_files(directory_fd: int, prefix: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], int]]:
    """Iteratively enumerate regular files, rejecting links and special nodes."""
    found: list[tuple[tuple[str, ...], int]] = []
    stack: list[tuple[int, tuple[str, ...]]] = [(os.dup(directory_fd), prefix)]
    seen_nodes = 0
    try:
        while stack:
            current_fd, current_prefix = stack.pop()
            try:
                for name in sorted(os.listdir(current_fd)):
                    if name in (".", "..") or "/" in name or "\\" in name:
                        raise ValueError("Nombre de archivo inseguro en el paquete.")
                    seen_nodes += 1
                    if seen_nodes > MAX_ARCHIVE_ENTRIES:
                        raise ValueError("El paquete contiene demasiadas entradas de directorio/archivo.")
                    relative = current_prefix + (name,)
                    if (len(relative) > MAX_PATH_COMPONENTS
                            or len("/".join(relative).encode("utf-8", errors="surrogatepass")) > MAX_PATH_BYTES
                            or len(name.encode("utf-8", errors="surrogatepass")) > 255):
                        raise ValueError("El paquete contiene una ruta demasiado larga o profunda.")
                    info = os.stat(name, dir_fd=current_fd, follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        stack.append((_open_child_dir(current_fd, name, create=False), relative))
                    elif stat.S_ISREG(info.st_mode):
                        found.append((relative, info.st_size))
                        if len(found) > MAX_FILES:
                            raise ValueError(f"El paquete supera el límite de {MAX_FILES} archivos.")
                    else:
                        raise ValueError(f"El paquete contiene un enlace o archivo especial: {'/'.join(relative)}")
            finally:
                os.close(current_fd)
        return found
    except Exception:
        for pending_fd, _pending_prefix in stack:
            try:
                os.close(pending_fd)
            except OSError:
                pass
        raise


def _install_journal_write(stage_fd: int, journal: dict[str, Any]) -> None:
    payload = (json.dumps(journal, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    if len(payload) > MAX_REGISTRY_BYTES:
        raise ValueError("El journal de instalación supera el límite permitido.")
    _atomic_write_at(stage_fd, "journal.json", payload)


def _recover_install_staging(base: Path, overlay_fd: int, state: dict[str, Any], overlay_path: Path) -> None:
    """Recover interrupted installs using inode-pinned, durable operation journals."""
    for stage_name in sorted(os.listdir(overlay_fd)):
        if not stage_name.startswith(".pichustrap-install-"):
            continue
        stage_fd = _open_child_dir(overlay_fd, stage_name, create=False)
        try:
            entries = os.listdir(stage_fd)
            if entries != ["journal.json"] and set(entries) != {"journal.json"}:
                raise RuntimeError(f"Staging de instalación inesperado; se conserva: {stage_name}")
            journal_fd = _open_regular_at(stage_fd, "journal.json", max_bytes=MAX_REGISTRY_BYTES)
            try:
                raw = _read_fd_limited(journal_fd, MAX_REGISTRY_BYTES)
            finally:
                os.close(journal_fd)
            try:
                journal = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_no_duplicates)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                raise RuntimeError(f"Journal de instalación inválido en {stage_name}: {exc}") from exc
            package_id = journal.get("package_id") if isinstance(journal, dict) else None
            files = journal.get("files") if isinstance(journal, dict) else None
            if (not isinstance(journal, dict) or journal.get("schema_version") != 1
                    or not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id)
                    or not isinstance(files, list) or len(files) > MAX_FILES
                    or journal.get("overlay") != str(overlay_path)):
                raise RuntimeError(f"Journal de instalación incompatible; se conserva: {stage_name}")
            parsed = []
            seen = set()
            for item in files:
                if not isinstance(item, dict):
                    raise RuntimeError(f"Entrada inválida en journal; se conserva: {stage_name}")
                parts = _journal_path_parts(item.get("path"))
                temp = item.get("temporary")
                digest = item.get("sha256")
                device, inode = item.get("device"), item.get("inode")
                if (parts in seen or not isinstance(temp, str) or not re.fullmatch(r"\.pichustrap-mod-[a-f0-9]{24}\.tmp", temp)
                        or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)
                        or not isinstance(device, int) or not isinstance(inode, int) or device < 0 or inode <= 0):
                    raise RuntimeError(f"Ruta/hash/inodo inválido en journal; se conserva: {stage_name}")
                seen.add(parts)
                parsed.append((parts, temp, digest, device, inode))
            installed_record = state["mods"].get(package_id)
            committed = isinstance(installed_record, dict) and Path(os.path.abspath(str(installed_record.get("overlay", "")))) == Path(os.path.abspath(overlay_path))
            if committed:
                expected = {PurePosixPath(*parts).as_posix(): digest for parts, _temp, digest, _dev, _ino in parsed}
                if installed_record.get("files") != expected:
                    raise RuntimeError(f"Journal no coincide con el registro instalado; se conserva: {stage_name}")
            for parts, temp, digest, device, inode in parsed:
                parent_fd, leaf = _open_relative_parent(overlay_fd, parts)
                try:
                    for name, keep in ((leaf, committed), (temp, False)):
                        try:
                            info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
                        except FileNotFoundError:
                            if keep:
                                raise RuntimeError(f"Falta un asset registrado tras el commit: {'/'.join(parts)}")
                            continue
                        if not stat.S_ISREG(info.st_mode) or (info.st_dev, info.st_ino) != (device, inode):
                            raise RuntimeError(f"Archivo de recuperación reemplazado; se conserva: {'/'.join(parts)}")
                        if keep:
                            fd = _open_regular_at(parent_fd, name, max_bytes=MAX_FILE_BYTES)
                            try:
                                if _hash_fd(fd) != digest:
                                    raise RuntimeError(f"Asset instalado no coincide con journal: {'/'.join(parts)}")
                            finally:
                                os.close(fd)
                        else:
                            os.unlink(name, dir_fd=parent_fd)
                    os.fsync(parent_fd)
                finally:
                    os.close(parent_fd)
            os.close(stage_fd)
            stage_fd = -1
            _remove_tree_at(overlay_fd, stage_name)
        finally:
            if stage_fd >= 0:
                os.close(stage_fd)


def _install_package_locked(package_id: str, root: str | Path | None = None,
                    overlay: str | Path | None = None) -> dict[str, Any]:
    """Install using dirfd-relative, no-follow lookups and no-replace publication.

    Pichustrap's lock serializes its own instances. A separate process running as
    the same user can still race namespace changes; inode checks and dirfds reduce
    exposure but do not claim kernel-enforced isolation from arbitrary processes.
    """
    if not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id):
        raise ValueError("Identificador de paquete inválido.")
    base = Path(root) if root is not None else library_directory()
    base_fd = _open_absolute_dir(base, create=False)
    overlay_path = Path(overlay) if overlay is not None else sober_overlay_directory()
    overlay_fd = -1
    package_fd = -1
    content_fd = -1
    stage_fd = -1
    stage_name = ""
    journal: dict[str, Any] | None = None
    committed = False
    created: list[tuple[tuple[str, ...], int, int]] = []
    try:
        try:
            package_fd = _open_child_dir(base_fd, package_id, create=False)
        except FileNotFoundError as exc:
            raise FileNotFoundError("No se encontró el paquete solicitado.") from exc
        manifest = _read_manifest_fd(package_fd, package_id)
        content_fd = _open_child_dir(package_fd, "content", create=False)
        expected_hashes = manifest.get("files_sha256")
        source_entries = _iter_regular_files(content_fd)
        if not source_entries:
            raise ValueError("El paquete no contiene archivos instalables.")
        if expected_hashes is not None:
            actual_names = {PurePosixPath(*parts).as_posix() for parts, _ in source_entries}
            if actual_names != set(expected_hashes):
                raise ValueError("El contenido del paquete no coincide con el manifiesto importado.")

        state = _load_installed(base)
        if package_id in state["mods"]:
            raise ValueError("Este paquete ya está instalado.")

        prepared: list[tuple[tuple[str, ...], str, int]] = []
        for parts, size in source_entries:
            source_parent, source_name = _open_relative_parent(content_fd, parts)
            try:
                source_fd = _open_regular_at(source_parent, source_name, max_bytes=MAX_FILE_BYTES)
                try:
                    info = os.fstat(source_fd)
                    if info.st_size != size:
                        raise ValueError(f"El paquete cambió durante la inspección: {'/'.join(parts)}")
                    digest = _hash_fd(source_fd)
                    rel_name = PurePosixPath(*parts).as_posix()
                    if expected_hashes is not None and digest != expected_hashes[rel_name]:
                        raise ValueError(f"El paquete fue modificado después de importarlo: {rel_name}")
                    prepared.append((parts, digest, size))
                finally:
                    os.close(source_fd)
            finally:
                os.close(source_parent)

        requested_overlay = overlay_path.expanduser()
        if not requested_overlay.is_absolute():
            raise ValueError("La ruta asset_overlay debe ser absoluta.")
        target_root = Path(os.path.abspath(requested_overlay))
        if overlay is None and not target_root.parent.parent.parent.exists():
            raise FileNotFoundError("Sober no parece estar instalado para este usuario. Instalá Sober o elegí una ruta asset_overlay existente.")
        try:
            overlay_fd = _open_absolute_dir(target_root, create=True)
        except OSError as exc:
            raise ValueError(f"La ruta asset_overlay contiene un componente inseguro o no disponible: {exc}") from exc
        _recover_uninstall_staging(base, overlay_fd, state, target_root)
        state = _load_installed(base)
        _recover_install_staging(base, overlay_fd, state, target_root)
        state = _load_installed(base)
        if package_id in state["mods"]:
            raise ValueError("Este paquete ya está instalado.")

        # Validate the complete destination set before publishing any file.
        for parts, _digest, _size in prepared:
            parent_fd, leaf = _open_relative_parent(overlay_fd, parts, create=True)
            try:
                try:
                    os.stat(leaf, dir_fd=parent_fd, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise FileExistsError(f"El asset ya existe y no se sobrescribirá: {'/'.join(parts)}")
            finally:
                os.close(parent_fd)

        stage_name = f".pichustrap-install-{uuid.uuid4().hex}"
        os.mkdir(stage_name, 0o700, dir_fd=overlay_fd)
        stage_fd = _open_child_dir(overlay_fd, stage_name, create=False)
        journal = {"schema_version": 1, "package_id": package_id, "overlay": str(target_root), "files": []}
        _install_journal_write(stage_fd, journal)
        os.fsync(overlay_fd)

        for parts, expected_digest, expected_size in prepared:
            source_parent, source_name = _open_relative_parent(content_fd, parts)
            destination_parent, destination_name = _open_relative_parent(overlay_fd, parts, create=True)
            temporary = f".pichustrap-mod-{secrets.token_hex(12)}.tmp"
            try:
                source_fd = _open_regular_at(source_parent, source_name, max_bytes=MAX_FILE_BYTES)
                temp_fd = -1
                try:
                    temp_fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=destination_parent)
                    temp_info = os.fstat(temp_fd)
                    journal["files"].append({"path": PurePosixPath(*parts).as_posix(), "temporary": temporary,
                                             "sha256": expected_digest, "device": temp_info.st_dev, "inode": temp_info.st_ino})
                    _install_journal_write(stage_fd, journal)
                    digest = hashlib.sha256()
                    copied = 0
                    while True:
                        chunk = os.read(source_fd, 1024 * 1024)
                        if not chunk:
                            break
                        copied += len(chunk)
                        if copied > MAX_FILE_BYTES:
                            raise ValueError("El archivo cambió y superó el límite permitido durante la instalación.")
                        digest.update(chunk)
                        view = memoryview(chunk)
                        while view:
                            written = os.write(temp_fd, view)
                            view = view[written:]
                    os.fsync(temp_fd)
                    if copied != expected_size or digest.hexdigest() != expected_digest:
                        raise ValueError(f"El contenido del mod cambió durante la instalación: {'/'.join(parts)}")
                    temp_info = os.fstat(temp_fd)
                    # Track the temp inode before publication. If publication or
                    # cleanup fails, rollback can remove only this exact inode.
                    created.append((parts, temp_info.st_dev, temp_info.st_ino))
                    os.link(temporary, destination_name, src_dir_fd=destination_parent,
                            dst_dir_fd=destination_parent, follow_symlinks=False)
                    published = os.stat(destination_name, dir_fd=destination_parent, follow_symlinks=False)
                    if (not stat.S_ISREG(published.st_mode) or published.st_dev != temp_info.st_dev
                            or published.st_ino != temp_info.st_ino):
                        raise ValueError("El destino publicado no coincide con el archivo temporal.")
                    os.unlink(temporary, dir_fd=destination_parent)
                finally:
                    os.close(source_fd)
                    if temp_fd >= 0:
                        os.close(temp_fd)
            except Exception:
                try:
                    os.unlink(temporary, dir_fd=destination_parent)
                except OSError:
                    pass
                raise
            finally:
                os.close(source_parent)
                os.close(destination_parent)

        state["mods"][package_id] = {
            "name": str(manifest.get("name", package_id)),
            "overlay": str(target_root),
            "files": {PurePosixPath(*parts).as_posix(): digest for parts, digest, _size in prepared},
            "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        _save_installed(base, state)
        committed = True
        if stage_fd >= 0:
            os.close(stage_fd)
            stage_fd = -1
            _remove_tree_at(overlay_fd, stage_name)
            stage_name = ""
        return {"id": package_id, "name": str(manifest.get("name", package_id)),
                "file_count": len(prepared), "overlay": str(target_root)}
    except Exception:
        # Once the registry commit is durable, preserve assets and let the next
        # operation finish journal cleanup. Before commit, rollback only exact inodes.
        for parts, device, inode in (reversed(created) if not committed else ()):
            parent_fd = -1
            try:
                parent_fd, leaf = _open_relative_parent(overlay_fd, parts)
                current = os.stat(leaf, dir_fd=parent_fd, follow_symlinks=False)
                if current.st_dev == device and current.st_ino == inode:
                    os.unlink(leaf, dir_fd=parent_fd)
            except (OSError, ValueError):
                pass
            finally:
                if parent_fd >= 0:
                    os.close(parent_fd)
        if stage_fd >= 0:
            os.close(stage_fd)
            stage_fd = -1
            if not committed:
                try:
                    _remove_tree_at(overlay_fd, stage_name)
                except OSError:
                    pass
        raise
    finally:
        if stage_fd >= 0:
            os.close(stage_fd)
        if content_fd >= 0:
            os.close(content_fd)
        if package_fd >= 0:
            os.close(package_fd)
        if overlay_fd >= 0:
            os.close(overlay_fd)
        os.close(base_fd)


def install_package(package_id: str, root: str | Path | None = None,
                    overlay: str | Path | None = None) -> dict[str, Any]:
    base = Path(root) if root is not None else library_directory()
    with _manager_lock(base):
        return _install_package_locked(package_id, base, overlay)


def _remove_tree_at(parent_fd: int, name: str) -> None:
    """Remove a tree iteratively without following symlinks or recursing."""
    root_fd = _open_child_dir(parent_fd, name, create=False)
    stack: list[tuple[int, str, int, bool]] = [(parent_fd, name, root_fd, False)]
    try:
        while stack:
            current_parent_fd, current_name, current_fd, visited = stack.pop()
            if not visited:
                stack.append((current_parent_fd, current_name, current_fd, True))
                for child in os.listdir(current_fd):
                    info = os.stat(child, dir_fd=current_fd, follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        child_fd = _open_child_dir(current_fd, child, create=False)
                        stack.append((current_fd, child, child_fd, False))
                    else:
                        os.unlink(child, dir_fd=current_fd)
            else:
                os.close(current_fd)
                os.rmdir(current_name, dir_fd=current_parent_fd)
    except Exception:
        for _parent, _name, pending_fd, _visited in stack:
            try:
                os.close(pending_fd)
            except OSError:
                pass
        raise


def _journal_path_parts(value: Any) -> tuple[str, ...]:
    if not isinstance(value, str):
        raise ValueError("El journal de desinstalación contiene una ruta inválida.")
    relative = PurePosixPath(value)
    parts = relative.parts
    if (not parts or relative.is_absolute() or relative.as_posix() != value
            or ".." in parts or "." in parts or "\\" in value
            or len(parts) > MAX_PATH_COMPONENTS or len(value.encode("utf-8", errors="surrogatepass")) > MAX_PATH_BYTES
            or any(not part or len(part.encode("utf-8", errors="surrogatepass")) > 255 for part in parts)):
        raise ValueError("El journal de desinstalación contiene una ruta insegura.")
    return tuple(parts)


def _cleanup_committed_stage(stage_fd: int, parsed: list[tuple[tuple[str, ...], str]]) -> None:
    """Delete verified staged payloads first and the journal last.

    If interrupted, the journal remains available for the next recovery pass.
    After the journal is removed, only empty directories may remain.
    """
    for parts, expected_hash in parsed:
        try:
            parent_fd, leaf = _open_relative_parent(stage_fd, parts)
        except FileNotFoundError:
            continue
        try:
            try:
                file_fd = _open_regular_at(parent_fd, leaf, max_bytes=MAX_FILE_BYTES)
            except FileNotFoundError:
                continue
            try:
                if _hash_fd(file_fd) != expected_hash:
                    raise RuntimeError(f"Staging alterado; no se elimina: {'/'.join(parts)}")
            finally:
                os.close(file_fd)
            os.unlink(leaf, dir_fd=parent_fd)
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    os.unlink("journal.json", dir_fd=stage_fd)
    os.fsync(stage_fd)


def _recover_uninstall_staging(base: Path, overlay_fd: int, state: dict[str, Any], overlay_path: Path) -> None:
    """Recover interrupted uninstalls from their durable per-operation journal.

    If the registry still contains the package, restore staged assets without
    replacing anything. If the registry no longer contains it, the registry
    commit completed and the staged copies can be safely discarded.
    """
    for stage_name in sorted(os.listdir(overlay_fd)):
        if not stage_name.startswith(".pichustrap-uninstall-"):
            continue
        stage_fd = _open_child_dir(overlay_fd, stage_name, create=False)
        try:
            entries = os.listdir(stage_fd)
            if not entries:
                os.close(stage_fd)
                stage_fd = -1
                _remove_tree_at(overlay_fd, stage_name)
                continue
            if "journal.json" not in entries:
                # A committed cleanup may have removed its journal last, leaving
                # only empty directories. Any remaining regular/special entry is
                # ambiguous and is deliberately preserved.
                if not _iter_regular_files(stage_fd):
                    os.close(stage_fd)
                    stage_fd = -1
                    _remove_tree_at(overlay_fd, stage_name)
                    continue
                raise RuntimeError(f"Staging sin journal y con archivos; se conserva: {stage_name}")
            journal_fd = _open_regular_at(stage_fd, "journal.json", max_bytes=MAX_REGISTRY_BYTES)
            try:
                raw = _read_fd_limited(journal_fd, MAX_REGISTRY_BYTES)
            finally:
                os.close(journal_fd)
            try:
                journal = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_no_duplicates)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                raise RuntimeError(f"Journal de recuperación inválido en {stage_name}: {exc}") from exc
            package_id = journal.get("package_id") if isinstance(journal, dict) else None
            files = journal.get("files") if isinstance(journal, dict) else None
            if (not isinstance(journal, dict) or journal.get("schema_version") != 1
                    or not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id)
                    or not isinstance(files, list) or len(files) > MAX_FILES
                    or not isinstance(journal.get("overlay"), str)
                    or Path(os.path.abspath(journal["overlay"])) != Path(os.path.abspath(overlay_path))):
                raise RuntimeError(f"Journal de recuperación incompatible en {stage_name}; staging conservado.")
            parsed: list[tuple[tuple[str, ...], str]] = []
            seen: set[tuple[str, ...]] = set()
            for item in files:
                if not isinstance(item, dict):
                    raise RuntimeError(f"Entrada inválida en journal {stage_name}; staging conservado.")
                parts = _journal_path_parts(item.get("path"))
                digest = item.get("sha256")
                if parts in seen or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
                    raise RuntimeError(f"Ruta/hash duplicado o inválido en journal {stage_name}; staging conservado.")
                seen.add(parts)
                parsed.append((parts, digest))

            # Never recursively delete an unexpected file that appeared in the
            # private staging directory. Empty directories are harmless.
            staged_entries = _iter_regular_files(stage_fd)
            staged_paths = {parts for parts, _size in staged_entries}
            allowed_paths = seen | {("journal.json",)}
            if ("journal.json",) not in staged_paths or not staged_paths.issubset(allowed_paths):
                raise RuntimeError(f"El staging contiene archivos inesperados; se conserva: {stage_name}")

            installed_record = state["mods"].get(package_id)
            still_installed_here = (isinstance(installed_record, dict)
                                    and Path(os.path.abspath(str(installed_record.get("overlay", ""))))
                                    == Path(os.path.abspath(overlay_path)))
            if still_installed_here:
                # The journal must describe exactly the package recorded as installed.
                registered_files = installed_record.get("files")
                journal_files = {PurePosixPath(*parts).as_posix(): digest for parts, digest in parsed}
                if not isinstance(registered_files, dict) or registered_files != journal_files:
                    raise RuntimeError(f"Journal no coincide con el registro instalado; staging conservado: {stage_name}")
                # Registry was not committed: restore any file already moved.
                for parts, expected_hash in parsed:
                    try:
                        staged_parent, staged_leaf = _open_relative_parent(stage_fd, parts)
                    except FileNotFoundError:
                        staged_parent = -1
                    try:
                        staged_info = None
                        if staged_parent >= 0:
                            try:
                                staged_fd = _open_regular_at(staged_parent, staged_leaf, max_bytes=MAX_FILE_BYTES)
                            except FileNotFoundError:
                                staged_fd = -1
                            if staged_fd >= 0:
                                try:
                                    staged_info = os.fstat(staged_fd)
                                    if _hash_fd(staged_fd) != expected_hash:
                                        raise RuntimeError(f"Archivo staged alterado; se conserva: {stage_name}/{'/'.join(parts)}")
                                finally:
                                    os.close(staged_fd)
                        else:
                            staged_info = None
                        original_parent, original_leaf = _open_relative_parent(overlay_fd, parts, create=True)
                        try:
                            try:
                                original_fd = _open_regular_at(original_parent, original_leaf, max_bytes=MAX_FILE_BYTES)
                            except FileNotFoundError:
                                original_fd = -1
                            if original_fd >= 0:
                                try:
                                    if _hash_fd(original_fd) != expected_hash:
                                        raise RuntimeError(f"Destino ocupado por contenido distinto; staging conservado: {'/'.join(parts)}")
                                finally:
                                    os.close(original_fd)
                                if staged_parent >= 0 and staged_info is not None:
                                    os.unlink(staged_leaf, dir_fd=staged_parent)
                            elif staged_parent >= 0 and staged_info is not None:
                                os.link(staged_leaf, original_leaf, src_dir_fd=staged_parent,
                                        dst_dir_fd=original_parent, follow_symlinks=False)
                                restored = os.stat(original_leaf, dir_fd=original_parent, follow_symlinks=False)
                                if (restored.st_dev, restored.st_ino) != (staged_info.st_dev, staged_info.st_ino):
                                    raise RuntimeError(f"No se pudo verificar la restauración de {'/'.join(parts)}")
                                os.unlink(staged_leaf, dir_fd=staged_parent)
                            else:
                                raise RuntimeError(f"Falta el asset original y su copia staged: {'/'.join(parts)}")
                            os.fsync(original_parent)
                        finally:
                            os.close(original_parent)
                    finally:
                        if staged_parent >= 0:
                            os.close(staged_parent)
                os.close(stage_fd)
                stage_fd = -1
                _remove_tree_at(overlay_fd, stage_name)
            else:
                # Registry commit completed: only delete staged copies whose hashes match.
                for parts, expected_hash in parsed:
                    try:
                        staged_parent, staged_leaf = _open_relative_parent(stage_fd, parts)
                    except FileNotFoundError:
                        continue
                    try:
                        try:
                            staged_file_fd = _open_regular_at(staged_parent, staged_leaf, max_bytes=MAX_FILE_BYTES)
                        except FileNotFoundError:
                            continue
                        try:
                            if _hash_fd(staged_file_fd) != expected_hash:
                                raise RuntimeError(f"Staging alterado; no se elimina: {stage_name}/{'/'.join(parts)}")
                        finally:
                            os.close(staged_file_fd)
                    finally:
                        os.close(staged_parent)
                _cleanup_committed_stage(stage_fd, parsed)
                os.close(stage_fd)
                stage_fd = -1
                _remove_tree_at(overlay_fd, stage_name)
        finally:
            if stage_fd >= 0:
                os.close(stage_fd)


def _restore_staged_file(stage_fd: int, overlay_fd: int, parts: tuple[str, ...]) -> None:
    staged_parent, staged_leaf = _open_relative_parent(stage_fd, parts)
    original_parent, original_leaf = _open_relative_parent(overlay_fd, parts, create=True)
    try:
        # link() is no-replace: never overwrite a file created at the original path.
        os.link(staged_leaf, original_leaf, src_dir_fd=staged_parent,
                dst_dir_fd=original_parent, follow_symlinks=False)
        os.unlink(staged_leaf, dir_fd=staged_parent)
    finally:
        os.close(staged_parent)
        os.close(original_parent)


def _uninstall_package_locked(package_id: str, root: str | Path | None = None,
                              overlay_override: str | Path | None = None) -> None:
    """Uninstall only matching assets, staging via dirfd-relative renames.

    Staged assets are restored with no-replace hard links if registry publication
    fails. If an external process occupies an original path during recovery, the
    staged copy is deliberately retained and its recovery location is reported.
    """
    if not isinstance(package_id, str) or not re.fullmatch(r"[a-f0-9]{32}", package_id):
        raise ValueError("Identificador de paquete inválido.")
    base = Path(root) if root is not None else library_directory()
    base_fd = _open_absolute_dir(base, create=False)
    stage_name: str | None = None
    overlay_fd = -1
    stage_fd = -1
    moved: list[tuple[str, ...]] = []
    registry_committed = False
    try:
        state = _load_installed(base)
        record = state["mods"].get(package_id)
        if not isinstance(record, dict) or not isinstance(record.get("files"), dict):
            raise FileNotFoundError("El paquete no figura como instalado.")
        if not record["files"] or len(record["files"]) > MAX_FILES:
            raise ValueError("El registro de archivos instalados está vacío o supera el límite permitido.")
        recorded_overlay = Path(str(record.get("overlay", ""))).expanduser()
        if not recorded_overlay.is_absolute():
            raise ValueError("La ruta registrada de Sober no es válida.")
        expected_overlay = Path(overlay_override).expanduser() if overlay_override is not None else sober_overlay_directory()
        if not expected_overlay.is_absolute():
            raise ValueError("La ruta asset_overlay autorizada debe ser absoluta.")
        if Path(os.path.abspath(recorded_overlay)) != Path(os.path.abspath(expected_overlay)):
            raise ValueError("El registro apunta a un overlay distinto del autorizado; no se eliminarán archivos.")
        overlay_fd = _open_absolute_dir(recorded_overlay, create=False)
        _recover_uninstall_staging(base, overlay_fd, state, recorded_overlay)
        state = _load_installed(base)
        record = state["mods"].get(package_id)
        if not isinstance(record, dict) or not isinstance(record.get("files"), dict):
            raise FileNotFoundError("El paquete dejó de figurar como instalado después de recuperar el staging.")

        # Validate every asset before moving any of them.
        targets: list[tuple[tuple[str, ...], int, int]] = []
        for rel_key, expected_hash in record["files"].items():
            if not isinstance(rel_key, str):
                raise ValueError("El registro contiene una ruta insegura.")
            relative = PurePosixPath(rel_key)
            parts = tuple(relative.parts)
            if (not parts or relative.is_absolute() or ".." in parts
                    or any(part in ("", ".") for part in parts) or "\\" in rel_key
                    or rel_key.startswith("/")):
                raise ValueError("El registro contiene una ruta insegura.")
            if not isinstance(expected_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_hash):
                raise ValueError("El registro contiene un hash inválido.")
            try:
                parent_fd, leaf = _open_relative_parent(overlay_fd, parts)
            except FileNotFoundError:
                continue
            try:
                try:
                    asset_fd = _open_regular_at(parent_fd, leaf, max_bytes=MAX_FILE_BYTES)
                except FileNotFoundError:
                    continue
                try:
                    info = os.fstat(asset_fd)
                    if _hash_fd(asset_fd) != expected_hash:
                        raise ValueError(f"El archivo fue modificado desde su instalación; se conserva: {rel_key}")
                    targets.append((parts, info.st_dev, info.st_ino))
                finally:
                    os.close(asset_fd)
            finally:
                os.close(parent_fd)

        stage_name = f".pichustrap-uninstall-{secrets.token_hex(12)}"
        os.mkdir(stage_name, 0o700, dir_fd=overlay_fd)
        stage_fd = _open_child_dir(overlay_fd, stage_name, create=False)
        journal = {
            "schema_version": 1,
            "package_id": package_id,
            "overlay": str(recorded_overlay),
            "files": [
                {"path": PurePosixPath(*parts).as_posix(), "sha256": record["files"][PurePosixPath(*parts).as_posix()]}
                for parts, _device, _inode in targets
            ],
        }
        _write_new_at(stage_fd, "journal.json", (json.dumps(journal, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        os.fsync(stage_fd)
        os.fsync(overlay_fd)
        for parts, expected_device, expected_inode in targets:
            original_parent, original_leaf = _open_relative_parent(overlay_fd, parts)
            staged_parent, staged_leaf = _open_relative_parent(stage_fd, parts, create=True)
            try:
                # Confirm the path still refers to the inode validated above.
                current = os.stat(original_leaf, dir_fd=original_parent, follow_symlinks=False)
                if (not stat.S_ISREG(current.st_mode) or current.st_dev != expected_device
                        or current.st_ino != expected_inode):
                    raise ValueError(f"El archivo cambió durante la desinstalación; se conserva: {'/'.join(parts)}")
                _rename_noreplace_at(original_parent, original_leaf, staged_parent, staged_leaf)
                staged_info = os.stat(staged_leaf, dir_fd=staged_parent, follow_symlinks=False)
                os.fsync(original_parent)
                os.fsync(staged_parent)
                if (not stat.S_ISREG(staged_info.st_mode) or staged_info.st_dev != expected_device
                        or staged_info.st_ino != expected_inode):
                    # The namespace changed between check and rename. Restore without replacing.
                    try:
                        os.link(staged_leaf, original_leaf, src_dir_fd=staged_parent,
                                dst_dir_fd=original_parent, follow_symlinks=False)
                        os.unlink(staged_leaf, dir_fd=staged_parent)
                    except OSError:
                        moved.append(parts)
                    raise ValueError(f"El archivo cambió durante la operación; se requiere recuperación: {'/'.join(parts)}")
                moved.append(parts)
            finally:
                os.close(original_parent)
                os.close(staged_parent)

        del state["mods"][package_id]
        try:
            _save_installed(base, state)
        except Exception as registry_error:
            recovery_errors: list[str] = []
            for parts in reversed(moved):
                try:
                    _restore_staged_file(stage_fd, overlay_fd, parts)
                except OSError as restore_error:
                    recovery_errors.append(f"{'/'.join(parts)}: {restore_error}")
            if recovery_errors:
                recovery_path = str(Path(recorded_overlay) / stage_name)
                raise RuntimeError(
                    "Falló la actualización del registro y no se pudieron restaurar todos los archivos. "
                    f"Los archivos restantes se conservaron en {recovery_path}: {'; '.join(recovery_errors)}"
                ) from registry_error
            moved.clear()
            raise

        registry_committed = True
        # Registry commit succeeded; delete staged payloads, then the journal.
        _cleanup_committed_stage(stage_fd, [(parts, record["files"][PurePosixPath(*parts).as_posix()])
                                            for parts, _device, _inode in targets])
        os.close(stage_fd)
        stage_fd = -1
        _remove_tree_at(overlay_fd, stage_name)
        stage_name = None
        # Remove only empty parent directories created/used by this package.
        for parts, _device, _inode in reversed(targets):
            for depth in range(len(parts) - 1, 0, -1):
                try:
                    parent_fd, directory_name = _open_relative_parent(overlay_fd, parts[:depth])
                except OSError:
                    break
                try:
                    try:
                        os.rmdir(directory_name, dir_fd=parent_fd)
                    except OSError:
                        break
                finally:
                    os.close(parent_fd)
    except Exception:
        # If failure happened before registry commit, restore any staged assets.
        if not registry_committed and stage_fd >= 0 and moved:
            recovery_errors: list[str] = []
            for parts in reversed(moved):
                try:
                    _restore_staged_file(stage_fd, overlay_fd, parts)
                except OSError as restore_error:
                    recovery_errors.append(f"{'/'.join(parts)}: {restore_error}")
            if recovery_errors and stage_name:
                raise RuntimeError(
                    f"No se pudo completar el rollback. Los archivos se conservaron en "
                    f"{Path(overlay_override or sober_overlay_directory()) / stage_name}: {'; '.join(recovery_errors)}"
                )
            moved.clear()
        if registry_committed and stage_name:
            raise RuntimeError(
                f"La desinstalación quedó registrada, pero no se pudo limpiar el staging. "
                f"Los archivos retirados se conservan en {Path(overlay_override or sober_overlay_directory()) / stage_name}"
            )
        if stage_fd >= 0:
            os.close(stage_fd)
            stage_fd = -1
        if stage_name and overlay_fd >= 0:
            try:
                _remove_tree_at(overlay_fd, stage_name)
            except OSError:
                pass
        raise
    finally:
        if stage_fd >= 0:
            os.close(stage_fd)
        if overlay_fd >= 0:
            os.close(overlay_fd)
        os.close(base_fd)


def uninstall_package(package_id: str, root: str | Path | None = None,
                      overlay: str | Path | None = None) -> None:
    base = Path(root) if root is not None else library_directory()
    with _manager_lock(base):
        _uninstall_package_locked(package_id, base, overlay)


_COLLECTIONS_FILE = ".mod-collections.json"
_MAX_COLLECTIONS = 200
_MAX_COLLECTION_NAME = 80


def _read_collections_at(base_fd: int) -> list[dict[str, Any]]:
    try:
        fd = _open_regular_at(base_fd, _COLLECTIONS_FILE, max_bytes=MAX_REGISTRY_BYTES)
    except FileNotFoundError:
        return []
    try:
        raw = _read_fd_limited(fd, MAX_REGISTRY_BYTES)
    finally:
        os.close(fd)
    try:
        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_no_duplicates)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Registro de colecciones inválido: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 1 or not isinstance(payload.get("collections"), list):
        raise ValueError("Formato de colecciones incompatible.")
    collections = payload["collections"]
    if len(collections) > _MAX_COLLECTIONS:
        raise ValueError("El registro supera el límite de colecciones.")
    seen: set[str] = set()
    for item in collections:
        if not isinstance(item, dict):
            raise ValueError("Entrada de colección inválida.")
        cid, name, package_ids = item.get("id"), item.get("name"), item.get("package_ids")
        if (not isinstance(cid, str) or not re.fullmatch(r"[a-f0-9]{32}", cid) or cid in seen
                or not isinstance(name, str) or not name.strip() or len(name) > _MAX_COLLECTION_NAME
                or not isinstance(package_ids, list) or len(package_ids) > MAX_INSTALLED_MODS
                or any(not isinstance(pid, str) or not re.fullmatch(r"[a-f0-9]{32}", pid) for pid in package_ids)
                or len(set(package_ids)) != len(package_ids)):
            raise ValueError("Una colección contiene datos inválidos.")
        seen.add(cid)
    return collections


def list_collections(root: str | Path | None = None) -> list[dict[str, Any]]:
    """List user-defined local collections; this does not install or activate them."""
    base = Path(root) if root is not None else library_directory()
    if not base.exists():
        return []
    base_fd = _open_absolute_dir(base, create=False)
    try:
        collections = _read_collections_at(base_fd)
        packages = {item["id"]: item for item in list_packages(base)}
        result = []
        for item in collections:
            resolved = [packages[pid] for pid in item["package_ids"] if pid in packages]
            result.append({**item, "package_count": len(item["package_ids"]),
                           "available_count": len(resolved),
                           "missing_package_ids": [pid for pid in item["package_ids"] if pid not in packages],
                           "packages": resolved})
        return result
    finally:
        os.close(base_fd)


def save_collection(name: str, package_ids: list[str], root: str | Path | None = None,
                    collection_id: str | None = None) -> dict[str, Any]:
    """Create/update a named collection of imported packages without installing them."""
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > _MAX_COLLECTION_NAME:
        raise ValueError(f"El nombre debe tener entre 1 y {_MAX_COLLECTION_NAME} caracteres.")
    if not isinstance(package_ids, list) or not package_ids or len(package_ids) > MAX_INSTALLED_MODS:
        raise ValueError("Seleccioná entre 1 y el máximo permitido de paquetes.")
    if any(not isinstance(pid, str) or not re.fullmatch(r"[a-f0-9]{32}", pid) for pid in package_ids):
        raise ValueError("La colección contiene un identificador inválido.")
    if len(set(package_ids)) != len(package_ids):
        raise ValueError("La colección contiene paquetes repetidos.")
    if collection_id is not None and (not isinstance(collection_id, str) or not re.fullmatch(r"[a-f0-9]{32}", collection_id)):
        raise ValueError("Identificador de colección inválido.")
    base = Path(root) if root is not None else library_directory()
    base_fd = _open_absolute_dir(base, create=True)
    try:
        with _manager_lock(base):
            collections = _read_collections_at(base_fd)
            available = {item["id"] for item in list_packages(base)}
            missing = [pid for pid in package_ids if pid not in available]
            if missing:
                raise ValueError("No se puede guardar: uno o más paquetes ya no están en la biblioteca.")
            target_id = collection_id or uuid.uuid4().hex
            existing = next((item for item in collections if item["id"] == target_id), None)
            if collection_id and existing is None:
                raise ValueError("La colección que intentás actualizar ya no existe.")
            record = {"id": target_id, "name": name.strip(), "package_ids": list(package_ids),
                      "updated_at": datetime.now(timezone.utc).isoformat()}
            if existing is None:
                if len(collections) >= _MAX_COLLECTIONS:
                    raise ValueError("Se alcanzó el máximo de colecciones.")
                collections.append(record)
            else:
                collections = [record if item["id"] == target_id else item for item in collections]
            payload = json.dumps({"schema_version": 1, "collections": collections}, ensure_ascii=False,
                                 sort_keys=True, indent=2).encode("utf-8")
            if len(payload) > MAX_REGISTRY_BYTES:
                raise ValueError("El registro de colecciones supera el tamaño permitido.")
            _atomic_write_at(base_fd, _COLLECTIONS_FILE, payload)
            return {**record, "package_count": len(package_ids)}
    finally:
        os.close(base_fd)


def remove_collection(collection_id: str, root: str | Path | None = None) -> None:
    """Remove collection metadata only; imported/installed packages are untouched."""
    if not isinstance(collection_id, str) or not re.fullmatch(r"[a-f0-9]{32}", collection_id):
        raise ValueError("Identificador de colección inválido.")
    base = Path(root) if root is not None else library_directory()
    base_fd = _open_absolute_dir(base, create=False)
    try:
        with _manager_lock(base):
            collections = _read_collections_at(base_fd)
            filtered = [item for item in collections if item["id"] != collection_id]
            if len(filtered) == len(collections):
                raise ValueError("La colección no existe.")
            payload = json.dumps({"schema_version": 1, "collections": filtered}, ensure_ascii=False,
                                 sort_keys=True, indent=2).encode("utf-8")
            _atomic_write_at(base_fd, _COLLECTIONS_FILE, payload)
    finally:
        os.close(base_fd)
