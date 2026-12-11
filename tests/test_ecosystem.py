import base64
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from s4mi_fflags import __version__
from s4mi_fflags.services.game_center import build_game_center_snapshot
from s4mi_fflags.services.update_center import (
    CURRENT_VERSION, check_for_updates, download_verified_release, load_manifest_url, save_manifest_url,
    _version_tuple, _version_key, _HTTPSOnlyRedirectHandler, canonical_manifest_payload,
)


class FakeResponse(io.BytesIO):
    def __init__(self, data, url="https://updates.example.test/manifest.json"):
        super().__init__(data)
        self._url = url
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.close()
    def geturl(self):
        return self._url


class EcosystemTests(unittest.TestCase):
    def test_update_center_version_tracks_application_version(self):
        self.assertEqual(CURRENT_VERSION, __version__)

    @classmethod
    def setUpClass(cls):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        cls.private_key = Ed25519PrivateKey.generate()
        public = cls.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        cls.public_keys = {"test-release": base64.b64encode(public).decode("ascii")}

    def signed_manifest(self, payload):
        payload = dict(payload)
        signature = self.private_key.sign(canonical_manifest_payload(payload))
        payload["signature"] = {"algorithm": "Ed25519", "key_id": "test-release",
                                "value": base64.b64encode(signature).decode("ascii")}
        return payload

    def test_game_center_uses_only_supplied_local_data(self):
        result = build_game_center_snapshot(
            sober={"sober_installed": True, "flatpak_available": True, "version": "1.2", "config_exists": True},
            profiles=[{"id": "balanced", "name": "Balanced"}], active_profile="balanced",
            sessions={"session_count": 3, "sessions": [{"duration_seconds": 90}]})
        self.assertEqual(result["active_profile_name"], "Balanced")
        self.assertEqual(result["session_count"], 3)
        self.assertFalse(result["private_roblox_data_accessed"])

    def test_manifest_rejects_missing_or_unknown_trust_key(self):
        payload = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip", "sha256": "a" * 64})
        with self.assertRaisesRegex(ValueError, "no está en la lista"):
            from s4mi_fflags.services.update_center import verify_manifest_signature
            verify_manifest_signature(payload, {})

    def test_manifest_signature_detects_tampering(self):
        payload = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip", "sha256": "a" * 64})
        payload["version"] = "9.9.9"
        with self.assertRaisesRegex(ValueError, "Firma Ed25519 incorrecta"):
            from s4mi_fflags.services.update_center import verify_manifest_signature
            verify_manifest_signature(payload, self.public_keys)

    def test_download_rechecks_signature_and_signed_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip", "sha256": "a" * 64})
            update = {"download_url": "https://updates.example.test/other.zip", "sha256": "a" * 64, "manifest_data": manifest}
            with self.assertRaisesRegex(ValueError, "no coinciden"):
                download_verified_release(update, Path(tmp) / "release.zip", trusted_public_keys=self.public_keys)

    def test_download_refuses_unverified_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            update = {"download_url": "https://updates.example.test/release.zip", "sha256": "a" * 64}
            with self.assertRaisesRegex(ValueError, "manifiesto firmado original"):
                download_verified_release(update, Path(tmp) / "release.zip", trusted_public_keys=self.public_keys)

    def test_semver_parser_and_invalid_values(self):
        self.assertEqual(_version_tuple("v4.8.1"), (4, 8, 1))
        self.assertGreater(_version_key("5.0.0"), _version_key("5.0.0-dev.3"))
        self.assertGreater(_version_key("5.0.0-dev.6"), _version_key("5.0.0-dev.5"))
        self.assertLess(_version_key("5.0.0-dev.4"), _version_key("5.0.0"))
        with self.assertRaises(ValueError):
            _version_tuple("latest")

    def test_manifest_requires_https_and_sha256(self):
        with self.assertRaises(ValueError):
            check_for_updates("http://updates.example.test/manifest.json")
        payload = self.signed_manifest({"version": "4.9.0", "download_url": "https://updates.example.test/release.zip",
                   "sha256": "bad", "notes": "test"})
        with patch("s4mi_fflags.services.update_center._open_https", return_value=FakeResponse(json.dumps(payload).encode())):
            with self.assertRaises(ValueError):
                check_for_updates("https://updates.example.test/manifest.json", trusted_public_keys=self.public_keys)

    def test_check_updates_compares_versions(self):
        payload = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip",
                   "sha256": "a" * 64, "notes": "New features"})
        with patch("s4mi_fflags.services.update_center._open_https", return_value=FakeResponse(json.dumps(payload).encode())):
            result = check_for_updates("https://updates.example.test/manifest.json", CURRENT_VERSION,
                                       trusted_public_keys=self.public_keys)
        self.assertTrue(result["update_available"])
        self.assertTrue(result["signature_verified"])
        self.assertEqual(result["latest_version"], "5.0.1")

    def test_download_verifies_hash_and_zip_and_does_not_overwrite(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("README.txt", "release")
        content = buffer.getvalue()
        manifest_data = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip",
                  "sha256": hashlib.sha256(content).hexdigest()})
        update = {"download_url": manifest_data["download_url"], "sha256": manifest_data["sha256"],
                  "manifest_data": manifest_data}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "release.zip"
            with patch("s4mi_fflags.services.update_center._open_https", return_value=FakeResponse(content, "https://cdn.example.test/release.zip")):
                result = download_verified_release(update, target, trusted_public_keys=self.public_keys)
            self.assertTrue(result["verified"])
            self.assertTrue(zipfile.is_zipfile(target))
            with self.assertRaises(FileExistsError):
                download_verified_release(update, target, trusted_public_keys=self.public_keys)

    def _download_archive(self, archive_bytes, tmp):
        content = archive_bytes.getvalue()
        manifest_data = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip",
                  "sha256": hashlib.sha256(content).hexdigest()})
        update = {"download_url": manifest_data["download_url"], "sha256": manifest_data["sha256"],
                  "manifest_data": manifest_data}
        target = Path(tmp) / "release.zip"
        with patch("s4mi_fflags.services.update_center._open_https",
                   return_value=FakeResponse(content, "https://cdn.example.test/release.zip")):
            return download_verified_release(update, target, trusted_public_keys=self.public_keys)

    def test_release_zip_rejects_path_traversal(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("../outside.txt", "unsafe")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "ruta|componentes"):
                self._download_archive(buffer, tmp)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_release_zip_rejects_unicode_case_aliases(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("Assets/Item.txt", "one")
            archive.writestr("assets/item.TXT", "two")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "duplicados|colisiones|alias"):
                self._download_archive(buffer, tmp)

    def test_release_zip_rejects_aliases_in_implicit_directories(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("Assets/first.txt", "one")
            archive.writestr("assets/second.txt", "two")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "alias"):
                self._download_archive(buffer, tmp)

    def test_release_zip_rejects_file_directory_collision(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("assets", "file")
            archive.writestr("assets/item.txt", "child")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "colisión"):
                self._download_archive(buffer, tmp)

    def test_release_zip_rejects_symlink_entries(self):
        buffer = io.BytesIO()
        info = zipfile.ZipInfo("link")
        info.create_system = 3
        info.external_attr = (0o120777 << 16)
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(info, "../../outside")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "enlaces|especiales"):
                self._download_archive(buffer, tmp)

    def test_publish_does_not_overwrite_target_created_during_download(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("README.txt", "release")
        content = buffer.getvalue()
        manifest_data = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip",
                  "sha256": hashlib.sha256(content).hexdigest()})
        update = {"download_url": manifest_data["download_url"], "sha256": manifest_data["sha256"],
                  "manifest_data": manifest_data}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "release.zip"
            real_link = __import__("os").link
            def race_link(source, destination):
                Path(destination).write_text("user data", encoding="utf-8")
                return real_link(source, destination)
            with patch("s4mi_fflags.services.update_center._open_https",
                       return_value=FakeResponse(content, "https://cdn.example.test/release.zip")), \
                 patch("s4mi_fflags.services.update_center.os.link", side_effect=race_link):
                with self.assertRaises(FileExistsError):
                    download_verified_release(update, target, trusted_public_keys=self.public_keys)
            self.assertEqual(target.read_text(encoding="utf-8"), "user data")
            self.assertEqual([item.name for item in Path(tmp).iterdir()], ["release.zip"])

    def test_https_redirect_handler_blocks_http_before_following(self):
        handler = _HTTPSOnlyRedirectHandler()
        request = __import__("urllib.request", fromlist=["Request"]).Request(
            "https://updates.example.test/manifest.json"
        )
        with self.assertRaises(Exception) as caught:
            handler.redirect_request(
                request, io.BytesIO(b""), 302, "Found", {},
                "http://insecure.example.test/release.zip",
            )
        self.assertIn("Blocked redirect", str(caught.exception))

    def test_https_redirect_handler_allows_https_redirect(self):
        handler = _HTTPSOnlyRedirectHandler()
        request = __import__("urllib.request", fromlist=["Request"]).Request(
            "https://updates.example.test/manifest.json"
        )
        redirected = handler.redirect_request(
            request, io.BytesIO(b""), 302, "Found", {},
            "https://cdn.example.test/manifest.json",
        )
        self.assertEqual(redirected.full_url, "https://cdn.example.test/manifest.json")

    def test_manifest_url_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "update-center.json"
            with patch("s4mi_fflags.services.update_center.settings_path", return_value=target):
                save_manifest_url("https://updates.example.test/manifest.json")
                self.assertEqual(load_manifest_url(), "https://updates.example.test/manifest.json")
                with self.assertRaises(ValueError):
                    save_manifest_url("file:///etc/passwd")

    def test_download_rejects_hash_mismatch_and_cleans_partial(self):
        content = b"not the expected content"
        manifest_data = self.signed_manifest({"version": "5.0.1", "download_url": "https://updates.example.test/release.zip", "sha256": "0" * 64})
        update = {"download_url": manifest_data["download_url"], "sha256": manifest_data["sha256"], "manifest_data": manifest_data}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "release.zip"
            with patch("s4mi_fflags.services.update_center._open_https", return_value=FakeResponse(content)):
                with self.assertRaises(ValueError):
                    download_verified_release(update, target, trusted_public_keys=self.public_keys)
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [])


    def test_manifest_rejects_duplicate_json_keys_before_signature(self):
        raw = b'{"version":"5.0.1","version":"9.9.9","download_url":"https://updates.example.test/release.zip","sha256":"' + b'a' * 64 + b'"}'
        with patch("s4mi_fflags.services.update_center._open_https", return_value=FakeResponse(raw)):
            with self.assertRaisesRegex(ValueError, "duplicada"):
                check_for_updates("https://updates.example.test/manifest.json", trusted_public_keys=self.public_keys)

    def test_manifest_rejects_nested_duplicate_and_nonstandard_numbers(self):
        from s4mi_fflags.services.update_center import _strict_json_loads
        with self.assertRaisesRegex(ValueError, "duplicada"):
            _strict_json_loads(b'{"metadata":{"channel":"stable","channel":"nightly"}}')
        with self.assertRaisesRegex(ValueError, "constante JSON"):
            _strict_json_loads(b'{"version":"5.0.1","extra":NaN}')

    def test_trusted_key_id_cannot_be_silently_rebound(self):
        from s4mi_fflags.services.update_center import save_trusted_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
        other = Ed25519PrivateKey.generate().public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "update-center.json"
            with patch("s4mi_fflags.services.update_center.settings_path", return_value=target):
                save_trusted_public_key("release-pinned", self.public_keys["test-release"])
                with self.assertRaisesRegex(ValueError, "no se permite sustituirla"):
                    save_trusted_public_key("release-pinned", base64.b64encode(other).decode("ascii"))

    def test_trusted_key_storage_round_trip_and_validation(self):
        from s4mi_fflags.services.update_center import load_trusted_public_keys, save_trusted_public_key
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "update-center.json"
            with patch("s4mi_fflags.services.update_center.settings_path", return_value=target):
                save_trusted_public_key("release-2026", self.public_keys["test-release"])
                self.assertEqual(load_trusted_public_keys()["release-2026"], self.public_keys["test-release"])
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(ValueError):
                    save_trusted_public_key("bad id", self.public_keys["test-release"])


if __name__ == "__main__":
    unittest.main()
