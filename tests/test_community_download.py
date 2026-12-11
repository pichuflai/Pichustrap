import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from s4mi_fflags.services import community_download as downloader


class FakeResponse:
    def __init__(self, status=200, body=b"zip-bytes", headers=None):
        self.status = status
        self.body = body
        self.headers = headers or {"Content-Length": str(len(body))}
        self.offset = 0

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, amount=-1):
        if amount < 0:
            amount = len(self.body) - self.offset
        chunk = self.body[self.offset:self.offset + amount]
        self.offset += len(chunk)
        return chunk


class FakeConnection:
    response = None
    def __init__(self, *args, **kwargs):
        self.closed = False
    def putrequest(self, *args, **kwargs):
        pass
    def putheader(self, *args, **kwargs):
        pass
    def endheaders(self):
        pass
    def getresponse(self):
        return self.response
    def close(self):
        self.closed = True


class CommunityDownloadTests(unittest.TestCase):
    def entry(self, payload=b"zip-bytes"):
        return {"id": "sample", "download_url": "https://cdn.example.test/mod.zip",
                "sha256": hashlib.sha256(payload).hexdigest(), "size_bytes": len(payload)}

    def test_download_checks_size_hash_and_publishes_without_overwrite(self):
        payload = b"valid-archive-placeholder"
        FakeConnection.response = FakeResponse(body=payload)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "mod.zip"
            with patch.object(downloader, "_validated_target", return_value=("cdn.example.test", 443, "/mod.zip", "8.8.8.8")), \
                 patch.object(downloader, "_PinnedHTTPSConnection", FakeConnection):
                result = downloader.download_catalog_package(self.entry(payload), target)
            self.assertTrue(result["verified"])
            self.assertFalse(result["publisher_verified"])
            self.assertEqual(target.read_bytes(), payload)
            with self.assertRaises(FileExistsError):
                downloader.download_catalog_package(self.entry(payload), target)

    def test_hash_mismatch_removes_partial_file(self):
        FakeConnection.response = FakeResponse(body=b"mismatch")
        entry = self.entry(b"expected")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "mod.zip"
            with patch.object(downloader, "_validated_target", return_value=("cdn.example.test", 443, "/mod.zip", "8.8.8.8")), \
                 patch.object(downloader, "_PinnedHTTPSConnection", FakeConnection):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    downloader.download_catalog_package(entry, target)
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_short_download_is_rejected_and_cleaned(self):
        payload = b"expected-bytes"
        FakeConnection.response = FakeResponse(body=b"short", headers={"Content-Length": str(len(payload))})
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "mod.zip"
            with patch.object(downloader, "_validated_target", return_value=("cdn.example.test", 443, "/mod.zip", "8.8.8.8")), \
                 patch.object(downloader, "_PinnedHTTPSConnection", FakeConnection):
                with self.assertRaisesRegex(ValueError, "incompleta"):
                    downloader.download_catalog_package(self.entry(payload), target)
            self.assertFalse(target.exists())

    def test_rejects_private_dns_answers(self):
        records = [(None, None, None, None, ("127.0.0.1", 443))]
        with patch.object(downloader.socket, "getaddrinfo", return_value=records):
            with self.assertRaisesRegex(ValueError, "no pública"):
                downloader._validated_target("https://cdn.example.test/mod.zip")

    def test_rejects_http_redirect_target(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            downloader._validated_target("http://cdn.example.test/mod.zip")

    def test_rejects_oversized_declared_package(self):
        entry = self.entry()
        entry["size_bytes"] = 200 * 1024 * 1024 + 1
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "200 MiB"):
                downloader.download_catalog_package(entry, Path(directory) / "mod.zip")


if __name__ == "__main__":
    unittest.main()
