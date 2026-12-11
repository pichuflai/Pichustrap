"""HTTPS-only, opt-in update manifest checks and verified ZIP downloads."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import stat
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from .. import __version__

# Keep update checks aligned with the version shown by the application/package.
CURRENT_VERSION = __version__
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024
_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?$")
_SHA_RE = re.compile(r"^[a-fA-F0-9]{64}$")
_KEY_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
_SIGNATURE_ALGORITHM = "Ed25519"


class _HTTPSOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject insecure redirects before urllib sends a follow-up request."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise urllib.error.HTTPError(
                newurl, code, "Blocked redirect outside HTTPS", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_https(request: urllib.request.Request, *, timeout: float):
    opener = urllib.request.build_opener(_HTTPSOnlyRedirectHandler)
    return opener.open(request, timeout=timeout)


def _https_url(value: str, field: str) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError(f"{field}: URL no válida.")
    parsed = urllib.parse.urlparse(value.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError(f"{field}: solo se permiten URLs HTTPS válidas.")
    return value.strip()


def _version_tuple(value: str) -> tuple[int, int, int]:
    match = _VERSION_RE.fullmatch(value.strip()) if isinstance(value, str) else None
    if not match:
        raise ValueError("Versión inválida; se espera MAJOR.MINOR.PATCH.")
    return tuple(int(part) for part in match.groups())


def _version_key(value: str) -> tuple:
    """Compare SemVer prereleases below the matching final release."""
    if not isinstance(value, str) or not _VERSION_RE.fullmatch(value.strip()):
        raise ValueError("Versión inválida; se espera MAJOR.MINOR.PATCH.")
    without_build = value.strip().lstrip("v").split("+", 1)[0]
    base, separator, prerelease = without_build.partition("-")
    numbers = tuple(int(part) for part in base.split("."))
    if not separator:
        return numbers, 1, ()
    identifiers = []
    for item in prerelease.split("."):
        identifiers.append((0, int(item)) if item.isdigit() else (1, item))
    return numbers, 0, tuple(identifiers)


def _reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"El manifiesto contiene una clave JSON duplicada: {key!r}.")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError(f"El manifiesto contiene una constante JSON no válida: {value}.")


def _strict_json_loads(raw: bytes) -> dict[str, Any]:
    """Decode JSON without duplicate keys or non-standard NaN/Infinity values."""
    try:
        text = raw.decode("utf-8")
        data = json.loads(text, object_pairs_hook=_reject_duplicate_json_keys,
                          parse_constant=_reject_json_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("El manifiesto no contiene JSON UTF-8 válido o está anidado en exceso.") from exc
    if not isinstance(data, dict):
        raise ValueError("El manifiesto debe ser un objeto JSON.")
    return data


def canonical_manifest_payload(data: dict[str, Any]) -> bytes:
    """Return deterministic UTF-8 bytes covered by the detached manifest signature."""
    if not isinstance(data, dict):
        raise ValueError("El manifiesto debe ser un objeto JSON.")
    payload = {key: value for key, value in data.items() if key != "signature"}
    try:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("El manifiesto contiene valores no canonizables.") from exc


def verify_manifest_signature(data: dict[str, Any], trusted_public_keys: dict[str, str] | None) -> dict[str, Any]:
    """Verify an Ed25519 signature against explicitly trusted raw public keys (base64)."""
    signature = data.get("signature")
    if not isinstance(signature, dict):
        raise ValueError("El manifiesto no incluye una firma Ed25519; se rechaza por seguridad.")
    if set(signature) != {"algorithm", "key_id", "value"}:
        raise ValueError("El bloque de firma tiene campos inválidos.")
    if signature.get("algorithm") != _SIGNATURE_ALGORITHM:
        raise ValueError("Algoritmo de firma no admitido; se requiere Ed25519.")
    key_id = signature.get("key_id")
    encoded_signature = signature.get("value")
    if not isinstance(key_id, str) or not _KEY_ID_RE.fullmatch(key_id):
        raise ValueError("Identificador de clave de firma inválido.")
    if not isinstance(encoded_signature, str) or len(encoded_signature) > 256:
        raise ValueError("Firma Ed25519 inválida.")
    if not isinstance(trusted_public_keys, dict) or key_id not in trusted_public_keys:
        raise ValueError(f"La clave pública '{key_id}' no está en la lista de confianza local.")
    encoded_key = trusted_public_keys[key_id]
    if not isinstance(encoded_key, str):
        raise ValueError("La clave pública configurada no es válida.")
    try:
        public_key = base64.b64decode(encoded_key, validate=True)
        raw_signature = base64.b64decode(encoded_signature, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("La clave pública o la firma no usan Base64 válido.") from exc
    if len(public_key) != 32 or len(raw_signature) != 64:
        raise ValueError("Longitud inválida de clave pública o firma Ed25519.")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise RuntimeError("Falta la dependencia cryptography para verificar firmas Ed25519.") from exc
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            raw_signature, canonical_manifest_payload(data)
        )
    except InvalidSignature as exc:
        raise ValueError("Firma Ed25519 incorrecta: el manifiesto pudo ser manipulado.") from exc
    return {"signature_verified": True, "signature_algorithm": _SIGNATURE_ALGORITHM,
            "signature_key_id": key_id}


def check_for_updates(manifest_url: str, current_version: str = CURRENT_VERSION,
                      *, timeout: float = 12.0,
                      trusted_public_keys: dict[str, str] | None = None) -> dict[str, Any]:
    url = _https_url(manifest_url, "Manifest")
    request = urllib.request.Request(url, headers={"User-Agent": "Pichustrap-UpdateCenter/2", "Accept": "application/json"})
    try:
        with _open_https(request, timeout=timeout) as response:
            if urllib.parse.urlparse(response.geturl()).scheme != "https":
                raise ValueError("El servidor redirigió fuera de HTTPS.")
            raw = response.read(MAX_MANIFEST_BYTES + 1)
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"No se pudo consultar el manifiesto: {exc}") from exc
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("El manifiesto supera 1 MiB.")
    data = _strict_json_loads(raw)
    signature_result = verify_manifest_signature(data, trusted_public_keys)
    version = data.get("version")
    latest = _version_key(version)
    current = _version_key(current_version)
    download_url = _https_url(data.get("download_url"), "Download")
    sha256 = data.get("sha256")
    if not isinstance(sha256, str) or not _SHA_RE.fullmatch(sha256):
        raise ValueError("El manifiesto debe incluir SHA-256 hexadecimal de 64 caracteres.")
    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 20000:
        raise ValueError("Las notas deben ser texto de hasta 20.000 caracteres.")
    release_url = data.get("release_url", "")
    if release_url:
        release_url = _https_url(release_url, "Release")
    return {
        "current_version": current_version,
        "latest_version": version,
        "update_available": latest > current,
        "download_url": download_url,
        "sha256": sha256.lower(),
        "notes": notes,
        "release_url": release_url,
        "manifest_url": url,
        "manifest_data": data,
        **signature_result,
    }


def download_verified_release(update: dict[str, Any], destination: str | Path,
                              *, trusted_public_keys: dict[str, str] | None = None,
                              timeout: float = 30.0) -> dict[str, Any]:
    """Re-verify the signed manifest, then download and verify its ZIP artifact."""
    if not isinstance(update, dict) or not isinstance(update.get("manifest_data"), dict):
        raise ValueError("Descarga bloqueada: falta el manifiesto firmado original.")
    manifest_data = update["manifest_data"]
    verify_manifest_signature(manifest_data, trusted_public_keys)
    signed_url = _https_url(manifest_data.get("download_url"), "Download")
    signed_hash = manifest_data.get("sha256")
    if update.get("download_url") != signed_url or update.get("sha256") != signed_hash:
        raise ValueError("Descarga bloqueada: los datos no coinciden con el manifiesto firmado.")
    url = _https_url(update.get("download_url"), "Download")
    expected = update.get("sha256")
    if not isinstance(expected, str) or not _SHA_RE.fullmatch(expected):
        raise ValueError("No hay un SHA-256 válido para verificar la descarga.")
    target = Path(destination).expanduser()
    if target.suffix.lower() != ".zip":
        raise ValueError("El destino debe tener extensión .zip.")
    if target.exists() or target.is_symlink():
        raise FileExistsError("El archivo de destino ya existe; elegí otro nombre para evitar sobrescribirlo.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".pichustrap-update-", suffix=".part", dir=target.parent)
    digest = hashlib.sha256()
    total = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Pichustrap-UpdateCenter/1"})
        with os.fdopen(fd, "wb") as output:
            with _open_https(request, timeout=timeout) as response:
                if urllib.parse.urlparse(response.geturl()).scheme != "https":
                    raise ValueError("La descarga redirigió fuera de HTTPS.")
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ValueError("La descarga supera el límite de 500 MiB.")
                    digest.update(chunk)
                    output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        if digest.hexdigest().lower() != expected.lower():
            raise ValueError("SHA-256 incorrecto: el archivo descargado no coincide con el manifiesto.")
        with zipfile.ZipFile(temporary, "r") as archive:
            _validate_release_archive(archive)
        # Publish atomically without replacing a file created after the initial
        # exists() check. The temporary file is in the same directory/filesystem.
        os.link(temporary, target)
        os.unlink(temporary)
        return {"path": str(target), "size_bytes": total, "sha256": digest.hexdigest(),
                "verified": True, "signature_verified": True,
                "signature_key_id": manifest_data["signature"]["key_id"]}
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise



def _validate_release_archive(archive: zipfile.ZipFile) -> None:
    """Validate a downloaded release ZIP without extracting it.

    Validation uses both central-directory metadata and bounded streaming reads,
    so a malformed archive cannot bypass limits with inconsistent size fields.
    """
    members = archive.infolist()
    if not members or len(members) > 5000:
        raise ValueError("El ZIP está vacío o contiene demasiados elementos.")

    # normalized path -> (is_directory, explicitly listed in central directory)
    seen: dict[str, tuple[bool, bool]] = {}
    seen_spellings: dict[str, str] = {}
    declared_total = 0
    actual_total = 0
    allowed_compression = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}

    for member in members:
        raw_name = member.filename
        if (not isinstance(raw_name, str) or not raw_name or "\x00" in raw_name
                or "\\" in raw_name or raw_name.startswith("/")
                or re.match(r"^[A-Za-z]:", raw_name)):
            raise ValueError("El ZIP contiene una ruta absoluta o ambigua.")

        is_directory = member.is_dir()
        name = raw_name[:-1] if is_directory else raw_name
        parts = name.split("/")
        if (not name or any(part in ("", ".", "..") for part in parts)
                or any(":" in part for part in parts)):
            raise ValueError("El ZIP contiene componentes de ruta no permitidos.")

        normalized_parts = [unicodedata.normalize("NFKC", part).casefold() for part in parts]
        normalized = "/".join(normalized_parts)
        for index in range(1, len(parts)):
            parent = "/".join(normalized_parts[:index])
            raw_parent = "/".join(parts[:index])
            existing_parent = seen.get(parent)
            if existing_parent is not None and not existing_parent[0]:
                raise ValueError("El ZIP contiene una colisión entre archivo y directorio.")
            if parent in seen_spellings and seen_spellings[parent] != raw_parent:
                raise ValueError("El ZIP contiene alias Unicode/mayúsculas en directorios.")
            if existing_parent is None:
                seen[parent] = (True, False)  # implicit directory
                seen_spellings[parent] = raw_parent

        existing = seen.get(normalized)
        if existing is not None:
            if seen_spellings.get(normalized) != name:
                raise ValueError("El ZIP contiene alias Unicode/mayúsculas en rutas.")
            # An explicit directory entry may follow a child that implied it.
            if not (is_directory and existing == (True, False)):
                raise ValueError("El ZIP contiene nombres duplicados o colisiones Unicode/mayúsculas.")
        if not is_directory and existing is not None:
            raise ValueError("El ZIP contiene una colisión entre archivo y directorio.")

        mode = (member.external_attr >> 16) & 0xFFFF
        file_type = stat.S_IFMT(mode)
        if file_type and file_type not in (stat.S_IFREG, stat.S_IFDIR):
            raise ValueError("El ZIP contiene enlaces o archivos especiales.")
        if file_type == stat.S_IFDIR and not is_directory:
            raise ValueError("El ZIP contiene metadatos de directorio inconsistentes.")
        if file_type == stat.S_IFREG and is_directory:
            raise ValueError("El ZIP contiene metadatos de archivo inconsistentes.")
        if member.flag_bits & 0x1:
            raise ValueError("No se permiten entradas ZIP cifradas.")
        if member.compress_type not in allowed_compression:
            raise ValueError("El ZIP usa un método de compresión no permitido.")
        if member.file_size < 0 or member.compress_size < 0:
            raise ValueError("El ZIP declara tamaños inválidos.")
        if member.file_size > 128 * 1024 * 1024:
            raise ValueError("El ZIP contiene un archivo descomprimido demasiado grande.")
        declared_total += member.file_size
        if declared_total > 1024 * 1024 * 1024:
            raise ValueError("El tamaño descomprimido del ZIP supera 1 GiB.")
        if member.file_size and (member.compress_size == 0 or member.file_size / member.compress_size > 1000):
            raise ValueError("El ZIP contiene una relación de compresión sospechosa.")

        seen[normalized] = (is_directory, True)
        seen_spellings[normalized] = name

    # Stream each entry with hard bounds and let zipfile verify CRC at EOF.
    for member in members:
        if member.is_dir():
            if member.file_size != 0:
                raise ValueError("Una entrada de directorio ZIP contiene datos.")
            continue
        actual_size = 0
        with archive.open(member, "r") as source:
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                actual_size += len(chunk)
                actual_total += len(chunk)
                if actual_size > 128 * 1024 * 1024 or actual_total > 1024 * 1024 * 1024:
                    raise ValueError("El contenido real del ZIP supera los límites permitidos.")
                if actual_size > member.file_size:
                    raise ValueError("El ZIP declara un tamaño menor al contenido real.")
        if actual_size != member.file_size:
            raise ValueError("El tamaño real de una entrada no coincide con el declarado.")

def settings_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    return base / "pichustrap" / "update-center.json"


def _load_settings() -> dict[str, Any]:
    path = settings_path()
    try:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_manifest_url() -> str:
    value = _load_settings().get("manifest_url", "")
    return value if isinstance(value, str) else ""


def save_manifest_url(value: str) -> None:
    url = _https_url(value, "Manifest")
    data = _load_settings()
    data["manifest_url"] = url
    _save_settings(data)


def load_trusted_public_keys() -> dict[str, str]:
    keys = _load_settings().get("trusted_public_keys", {})
    if not isinstance(keys, dict):
        return {}
    return {key: value for key, value in keys.items()
            if isinstance(key, str) and _KEY_ID_RE.fullmatch(key)
            and isinstance(value, str) and len(value) <= 128}


def save_trusted_public_key(key_id: str, public_key_base64: str) -> None:
    if not isinstance(key_id, str) or not _KEY_ID_RE.fullmatch(key_id):
        raise ValueError("El ID de clave solo admite letras, números, punto, guion y guion bajo (1-80).")
    if not isinstance(public_key_base64, str):
        raise ValueError("La clave pública debe estar codificada en Base64.")
    try:
        decoded = base64.b64decode(public_key_base64.strip(), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("La clave pública no es Base64 válido.") from exc
    if len(decoded) != 32:
        raise ValueError("Una clave pública Ed25519 debe contener exactamente 32 bytes.")
    data = _load_settings()
    keys = data.get("trusted_public_keys", {})
    if not isinstance(keys, dict):
        keys = {}
    normalized = base64.b64encode(decoded).decode("ascii")
    existing = keys.get(key_id)
    if existing is not None and existing != normalized:
        raise ValueError("Ese ID ya identifica otra clave. Para rotar la clave, usá un ID nuevo; no se permite sustituirla silenciosamente.")
    keys[key_id] = normalized
    data["trusted_public_keys"] = keys
    _save_settings(data)


def _save_settings(data: dict[str, Any]) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError("El directorio de configuración no puede ser un enlace simbólico.")
    fd, temporary = tempfile.mkstemp(prefix=".update-center-", suffix=".tmp", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False, sort_keys=True, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
