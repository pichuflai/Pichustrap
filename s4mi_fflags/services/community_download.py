"""Bounded HTTPS downloader for untrusted community mod packages.

Downloads are pinned to a validated public IP for each request/redirect, checked
against catalog-declared size and SHA-256, and atomically published. This does
not authenticate the publisher or certify the package as safe.
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import os
import re
import secrets
import socket
import ssl
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlsplit

MAX_REDIRECTS = 5
MAX_TIMEOUT = 30.0
_SHA_RE = re.compile(r"^[a-fA-F0-9]{64}$")


def _validated_target(url: str) -> tuple[str, int, str, str]:
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("URL de descarga inválida.")
    parsed = urlsplit(url)
    if (parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.fragment or parsed.port not in (None, 443)):
        raise ValueError("Solo se permiten URLs HTTPS públicas, sin credenciales ni puertos alternativos.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local")):
        raise ValueError("No se permiten destinos locales.")
    try:
        literal = ipaddress.ip_address(host)
        addresses = [str(literal)]
    except ValueError:
        try:
            records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError(f"No se pudo resolver el host de descarga: {exc}") from exc
        addresses = list(dict.fromkeys(record[4][0] for record in records))
    if not addresses or any(not ipaddress.ip_address(address.split("%", 1)[0]).is_global for address in addresses):
        raise ValueError("El host resuelve a una dirección no pública; descarga bloqueada.")
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    return host, 443, path, addresses[0]


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str, timeout: float):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._pinned_address = address

    def connect(self):
        raw = socket.create_connection((self._pinned_address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def download_catalog_package(item: dict, destination: str | Path, *, timeout: float = MAX_TIMEOUT) -> dict:
    """Download one validated catalog entry; never extracts or executes it."""
    if not isinstance(item, dict):
        raise ValueError("Entrada de catálogo inválida.")
    url = item.get("download_url")
    expected_hash = item.get("sha256")
    expected_size = item.get("size_bytes")
    if not isinstance(expected_hash, str) or not _SHA_RE.fullmatch(expected_hash):
        raise ValueError("La entrada no contiene un SHA-256 válido.")
    if isinstance(expected_size, bool) or not isinstance(expected_size, int) or not 1 <= expected_size <= 200 * 1024 * 1024:
        raise ValueError("El tamaño declarado no es válido o supera 200 MiB.")
    target = Path(destination).expanduser()
    if target.suffix.lower() != ".zip":
        raise ValueError("El destino debe ser un archivo .zip.")
    if target.exists() or target.is_symlink():
        raise FileExistsError("El destino ya existe; no se sobrescriben archivos.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".pichustrap-community-", suffix=".part", dir=target.parent)
    digest = hashlib.sha256()
    total = 0
    current = url
    try:
        with os.fdopen(fd, "wb") as output:
            for redirect_count in range(MAX_REDIRECTS + 1):
                host, port, path, address = _validated_target(current)
                connection = _PinnedHTTPSConnection(host, address, min(max(float(timeout), 1.0), MAX_TIMEOUT))
                try:
                    host_header = f"[{host}]" if ":" in host else host
                    connection.putrequest("GET", path, skip_host=True)
                    connection.putheader("Host", host_header)
                    connection.putheader("User-Agent", "Pichustrap-CommunityCatalog/1")
                    connection.putheader("Accept", "application/zip, application/octet-stream")
                    connection.endheaders()
                    response = connection.getresponse()
                    if response.status in (301, 302, 303, 307, 308):
                        location = response.getheader("Location")
                        response.read(1024)
                        if not location or redirect_count >= MAX_REDIRECTS:
                            raise ValueError("Redirección ausente o límite de redirecciones alcanzado.")
                        next_url = urljoin(current, location)
                        _validated_target(next_url)
                        current = next_url
                        continue
                    if response.status != 200:
                        raise ValueError(f"El servidor respondió HTTP {response.status}.")
                    content_length = response.getheader("Content-Length")
                    if content_length is not None:
                        try:
                            declared = int(content_length)
                        except ValueError as exc:
                            raise ValueError("Content-Length inválido.") from exc
                        if declared != expected_size:
                            raise ValueError("El tamaño HTTP no coincide con el catálogo.")
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > expected_size or total > 200 * 1024 * 1024:
                            raise ValueError("La descarga superó el tamaño declarado o el límite de 200 MiB.")
                        digest.update(chunk)
                        output.write(chunk)
                    break
                finally:
                    connection.close()
            else:
                raise ValueError("No se pudo completar la descarga.")
            output.flush()
            os.fsync(output.fileno())
        if total != expected_size:
            raise ValueError(f"Descarga incompleta: se recibieron {total} de {expected_size} bytes.")
        actual_hash = digest.hexdigest()
        if actual_hash.casefold() != expected_hash.casefold():
            raise ValueError("SHA-256 incorrecto: el archivo descargado no coincide con el catálogo.")
        # Atomic no-clobber publication on the same filesystem.
        os.link(temporary, target)
        os.unlink(temporary)
        return {"path": str(target), "size_bytes": total, "sha256": actual_hash, "verified": True,
                "publisher_verified": False}
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
