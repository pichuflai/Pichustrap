from __future__ import annotations

import tempfile
import unittest
import zipfile
import stat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from s4mi_fflags.services.mod_manager import import_package, list_packages, remove_package


class ModManagerTests(unittest.TestCase):
    def _zip(self, path: Path, entries: dict[str, bytes]):
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in entries.items():
                archive.writestr(name, content)

    def test_import_lists_and_removes_inside_managed_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "Cool Mod.zip"
            self._zip(archive, {"textures/stone.png": b"fake-image", "readme.txt": b"hello"})
            imported = import_package(archive, root)
            self.assertEqual(imported["file_count"], 2)
            self.assertEqual(len(list_packages(root)), 1)
            package = root / imported["id"]
            self.assertEqual((package / "content" / "readme.txt").read_bytes(), b"hello")
            self.assertTrue((package / "pichustrap-mod.json").is_file())
            remove_package(imported["id"], root)
            self.assertEqual(list_packages(root), [])

    def test_community_provenance_is_persisted_and_archive_hash_checked(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "community.zip"
            self._zip(archive, {"textures/stone.png": b"fake-image"})
            metadata = {"catalog_name": "Pack", "publisher": "Publisher", "mod_id": "stone",
                        "version": "1.0.0", "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
            imported = import_package(archive, root, source_metadata=metadata)
            self.assertEqual(list_packages(root)[0]["community_source"], metadata)
            self.assertEqual(list_packages(root)[0]["archive_sha256"], metadata["sha256"])
            with self.assertRaisesRegex(ValueError, "no coincide"):
                import_package(archive, root, source_metadata={**metadata, "sha256": "0" * 64})

    def test_rejects_parent_traversal_without_writing_outside_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "bad.zip"
            self._zip(archive, {"../../escape.txt": b"bad"})
            with self.assertRaises(ValueError):
                import_package(archive, root)
            self.assertFalse((Path(tmp) / "escape.txt").exists())
            self.assertEqual(list(root.iterdir()), [])

    def test_rejects_windows_drive_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "drive.zip"
            self._zip(archive, {"C:/Windows/escape.txt": b"bad"})
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")

    def test_rejects_absolute_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "absolute.zip"
            self._zip(archive, {"/tmp/escape.txt": b"bad"})
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")

    def test_rejects_duplicate_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "duplicate.zip"
            with self.assertWarns(UserWarning):
                with zipfile.ZipFile(archive, "w") as bundle:
                    bundle.writestr("same.txt", b"one")
                    bundle.writestr("same.txt", b"two")
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")


    def test_rejects_repeated_separators_and_dot_components(self):
        for member in ("textures//item.bin", "textures/./item.bin", "textures\\item.bin"):
            with self.subTest(member=member), tempfile.TemporaryDirectory() as tmp:
                archive = Path(tmp) / "ambiguous.zip"
                self._zip(archive, {member: b"payload"})
                with self.assertRaises(ValueError):
                    import_package(archive, Path(tmp) / "library")

    def test_rejects_unicode_and_casefold_path_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "aliases.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("Textures/item.bin", b"one")
                bundle.writestr("textures/ITEM.BIN", b"two")
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")

    def test_accepts_explicit_directory_entry_after_child_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "directory-order.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("assets/item.bin", b"payload")
                bundle.writestr("assets/", b"")
            imported = import_package(archive, Path(tmp) / "library")
            self.assertEqual(imported["file_count"], 1)

    def test_rejects_file_directory_collisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "collision.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("assets", b"file")
                bundle.writestr("assets/item.bin", b"nested")
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")

    def test_install_rejects_package_content_tampering_after_import(self):
        from s4mi_fflags.services.mod_manager import install_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            archive = Path(tmp) / "trusted.zip"
            self._zip(archive, {"sounds/test.ogg": b"sound-data", "textures/item.png": b"image-data"})
            package = import_package(archive, base)
            content_file = base / package["id"] / "content" / "sounds" / "test.ogg"
            content_file.write_bytes(b"tampered payload")
            with self.assertRaisesRegex(ValueError, "modificado después de importarlo"):
                install_package(package["id"], base, overlay)
            self.assertFalse(overlay.exists())

    def test_manifest_records_per_file_hashes(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            archive = Path(tmp) / "trusted.zip"
            self._zip(archive, {"sounds/test.ogg": b"sound-data", "textures/item.png": b"image-data"})
            package = import_package(archive, base)
            manifest = json.loads((base / package["id"] / "pichustrap-mod.json").read_text())
            self.assertEqual(set(manifest["files_sha256"]), {"sounds/test.ogg", "textures/item.png"})
            self.assertTrue(all(len(value) == 64 for value in manifest["files_sha256"].values()))

    def test_remove_rejects_invalid_identifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                remove_package("../../outside", tmp)

    def test_empty_zip_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "empty.zip"
            with zipfile.ZipFile(archive, "w"):
                pass
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")

    def test_rejects_special_unix_file_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "fifo.zip"
            info = zipfile.ZipInfo("payload.pipe")
            info.external_attr = (stat.S_IFIFO | 0o600) << 16
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr(info, b"not-a-regular-file")
            with self.assertRaises(ValueError):
                import_package(archive, Path(tmp) / "library")

    def test_inspection_warns_about_executable_and_script_extensions_without_claiming_malware(self):
        from s4mi_fflags.services.mod_manager import inspect_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            archive = Path(tmp) / "review.zip"
            self._zip(archive, {"assets/texture.png": b"png", "tools/install.sh": b"echo no", "bin/helper.so": b"binary"})
            package = import_package(archive, base)
            report = inspect_package(package["id"], base)
            codes = {finding["code"] for finding in report["review_findings"]}
            self.assertIn("executable_payload", codes)
            self.assertIn("script_payload", codes)
            self.assertIn("no es un antivirus", report["review_notice"])
            self.assertEqual((base / package["id"] / "content" / "tools" / "install.sh").read_bytes(), b"echo no")

    def test_inspection_reports_no_obvious_flags_with_explicit_limit(self):
        from s4mi_fflags.services.mod_manager import inspect_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            archive = Path(tmp) / "assets.zip"
            self._zip(archive, {"textures/item.png": b"image"})
            package = import_package(archive, base)
            report = inspect_package(package["id"], base)
            self.assertEqual(report["review_findings"][0]["code"], "no_obvious_flags")
            self.assertIn("no garantiza", report["review_findings"][0]["message"])


if __name__ == "__main__":
    unittest.main()

class ModInstallationTests(unittest.TestCase):
    def _zip(self, path: Path, entries: dict[str, bytes]):
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in entries.items():
                archive.writestr(name, content)

    def _package(self, tmp: Path, root: Path, name: str = "Cursor Mod"):
        archive = tmp / f"{name}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("textures/Cursors/ArrowCursor.png", b"cursor-png-data")
            bundle.writestr("sounds/test.ogg", b"sound-data")
        return import_package(archive, root)

    def test_install_and_uninstall_sober_overlay(self):
        from s4mi_fflags.services.mod_manager import install_package, uninstall_package, list_installed_packages
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "sober" / "asset_overlay"
            package = self._package(Path(tmp), base)
            result = install_package(package["id"], base, overlay)
            self.assertEqual(result["file_count"], 2)
            self.assertEqual((overlay / "textures/Cursors/ArrowCursor.png").read_bytes(), b"cursor-png-data")
            self.assertEqual(len(list_installed_packages(base)), 1)
            uninstall_package(package["id"], base, overlay)
            self.assertFalse((overlay / "textures/Cursors/ArrowCursor.png").exists())
            self.assertEqual(list_installed_packages(base), [])

    def test_cannot_remove_package_from_library_while_installed(self):
        from s4mi_fflags.services.mod_manager import install_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            install_package(package["id"], base, overlay)
            with self.assertRaisesRegex(ValueError, "Primero desinstalá"):
                remove_package(package["id"], base)
            self.assertTrue((base / package["id"] / "pichustrap-mod.json").is_file())

    def test_install_refuses_to_overwrite_existing_asset(self):
        from s4mi_fflags.services.mod_manager import install_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            existing = overlay / "textures/Cursors/ArrowCursor.png"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"user-file")
            with self.assertRaises(FileExistsError):
                install_package(package["id"], base, overlay)
            self.assertEqual(existing.read_bytes(), b"user-file")
            self.assertFalse((overlay / "sounds/test.ogg").exists())

    def test_uninstall_preserves_user_modified_asset_and_is_all_or_nothing(self):
        from s4mi_fflags.services.mod_manager import install_package, uninstall_package, list_installed_packages
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            install_package(package["id"], base, overlay)
            modified = overlay / "sounds/test.ogg"
            modified.write_bytes(b"user-modified")
            with self.assertRaises(ValueError):
                uninstall_package(package["id"], base, overlay)
            self.assertTrue((overlay / "textures/Cursors/ArrowCursor.png").exists())
            self.assertEqual(modified.read_bytes(), b"user-modified")
            self.assertEqual(len(list_installed_packages(base)), 1)

    def test_install_rejects_symlinked_overlay_component(self):
        from s4mi_fflags.services.mod_manager import install_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            real = Path(tmp) / "real"
            real.mkdir()
            link = Path(tmp) / "link"
            link.symlink_to(real, target_is_directory=True)
            package = self._package(Path(tmp), base)
            with self.assertRaises(ValueError):
                install_package(package["id"], base, link / "overlay")


    def test_uninstall_refuses_registry_redirect_to_unrelated_directory(self):
        import json
        from s4mi_fflags.services.mod_manager import install_package, uninstall_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            unrelated = Path(tmp) / "important-user-data"
            unrelated.mkdir()
            protected = unrelated / "keep.txt"
            protected.write_bytes(b"user data")
            archive = Path(tmp) / "package.zip"
            self._zip(archive, {"keep.txt": b"user data"})
            package = import_package(archive, base)
            install_package(package["id"], base, overlay)
            registry = base / ".installed-mods.json"
            state = json.loads(registry.read_text())
            state["mods"][package["id"]]["overlay"] = str(unrelated)
            state["mods"][package["id"]]["files"] = {"keep.txt": __import__("hashlib").sha256(b"user data").hexdigest()}
            registry.write_text(json.dumps(state))
            with self.assertRaisesRegex(ValueError, "overlay distinto del autorizado"):
                uninstall_package(package["id"], base, overlay)
            self.assertEqual(protected.read_bytes(), b"user data")

    def test_uninstall_defaults_to_canonical_sober_overlay(self):
        from s4mi_fflags.services.mod_manager import install_package, uninstall_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            custom_overlay = Path(tmp) / "overlay"
            archive = Path(tmp) / "package.zip"
            self._zip(archive, {"asset.bin": b"asset"})
            package = import_package(archive, base)
            install_package(package["id"], base, custom_overlay)
            with self.assertRaisesRegex(ValueError, "overlay distinto del autorizado"):
                uninstall_package(package["id"], base)
            self.assertEqual((custom_overlay / "asset.bin").read_bytes(), b"asset")

    def test_concurrent_installs_preserve_both_registry_entries(self):
        from s4mi_fflags.services.mod_manager import install_package, list_installed_packages
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            packages = []
            for name in ("First", "Second"):
                archive = Path(tmp) / f"{name}.zip"
                with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                    bundle.writestr(f"assets/{name.lower()}/item.bin", name.encode())
                packages.append(import_package(archive, base))
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(install_package, item["id"], base, overlay) for item in packages]
                for future in futures:
                    future.result()
            installed = list_installed_packages(base)
            self.assertEqual({item["id"] for item in installed}, {item["id"] for item in packages})

    def test_install_publication_does_not_replace_racing_user_file(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            original_link = mod_manager.os.link
            raced = {}

            def race_create_destination(source, destination, **kwargs):
                target = Path(destination)
                if kwargs.get("dst_dir_fd") is not None:
                    fd = __import__("os").open(destination, __import__("os").O_WRONLY | __import__("os").O_CREAT | __import__("os").O_EXCL, 0o600, dir_fd=kwargs["dst_dir_fd"])
                    __import__("os").write(fd, b"created-by-another-process")
                    __import__("os").close(fd)
                    raced["path"] = overlay / "textures" / "Cursors" / destination
                else:
                    target.write_bytes(b"created-by-another-process")
                    raced["path"] = target
                return original_link(source, destination, **kwargs)

            with patch.object(mod_manager.os, "link", side_effect=race_create_destination):
                with self.assertRaises(FileExistsError):
                    mod_manager.install_package(package["id"], base, overlay)
            self.assertEqual(raced["path"].read_bytes(), b"created-by-another-process")
            self.assertEqual((overlay / "textures/Cursors/ArrowCursor.png").read_bytes(), b"created-by-another-process")
            self.assertFalse((overlay / "sounds/test.ogg").exists())
            self.assertEqual(mod_manager.list_installed_packages(base), [])


class ModManagerDirfdHardeningTests(unittest.TestCase):
    def _zip(self, path: Path, entries: dict[str, bytes]):
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name, payload in entries.items():
                bundle.writestr(name, payload)

    def _package(self, tmp: Path, root: Path):
        archive = tmp / "dirfd-mod.zip"
        self._zip(archive, {"textures/item.bin": b"trusted-asset", "sounds/item.ogg": b"trusted-sound"})
        return import_package(archive, root)

    def test_registry_rejects_duplicate_json_keys(self):
        from s4mi_fflags.services.mod_manager import _load_installed
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            base.mkdir()
            (base / ".installed-mods.json").write_text(
                '{"schema_version":1,"mods":{},"mods":{}}', encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicada"):
                _load_installed(base)

    def test_uninstall_restores_assets_if_registry_commit_fails(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            mod_manager.install_package(package["id"], base, overlay)
            asset = overlay / "textures/item.bin"
            original = asset.read_bytes()
            with patch.object(mod_manager, "_save_installed", side_effect=OSError("simulated registry failure")):
                with self.assertRaisesRegex(OSError, "simulated registry failure"):
                    mod_manager.uninstall_package(package["id"], base, overlay)
            self.assertEqual(asset.read_bytes(), original)
            self.assertEqual(len(mod_manager.list_installed_packages(base)), 1)
            self.assertFalse(any(p.name.startswith(".pichustrap-uninstall-") for p in overlay.iterdir()))

    def test_uninstall_refuses_symlinked_asset_without_following_it(self):
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            outside = Path(tmp) / "outside.txt"
            outside.write_bytes(b"user-data")
            package = self._package(Path(tmp), base)
            mod_manager.install_package(package["id"], base, overlay)
            asset = overlay / "textures/item.bin"
            asset.unlink()
            asset.symlink_to(outside)
            with self.assertRaises(OSError):
                mod_manager.uninstall_package(package["id"], base, overlay)
            self.assertEqual(outside.read_bytes(), b"user-data")
            self.assertTrue(asset.is_symlink())
            self.assertEqual(len(mod_manager.list_installed_packages(base)), 1)

    def test_remove_package_uses_quarantine_and_removes_only_target(self):
        from s4mi_fflags.services.mod_manager import remove_package
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            package = self._package(Path(tmp), base)
            unrelated = base / "unrelated.txt"
            unrelated.write_bytes(b"keep")
            remove_package(package["id"], base)
            self.assertFalse((base / package["id"]).exists())
            self.assertEqual(unrelated.read_bytes(), b"keep")
            self.assertFalse(any(p.name.startswith(".remove-") for p in base.iterdir()))

    def test_import_rejects_symlinked_archive_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "real.zip"
            link = Path(tmp) / "linked.zip"
            self._zip(archive, {"asset.bin": b"asset"})
            link.symlink_to(archive)
            with self.assertRaises(OSError):
                import_package(link, Path(tmp) / "library")

    def test_import_rejects_excessively_deep_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "deep.zip"
            name = "/".join(f"d{i}" for i in range(66)) + "/asset.bin"
            self._zip(archive, {name: b"asset"})
            with self.assertRaisesRegex(ValueError, "profunda"):
                import_package(archive, Path(tmp) / "library")

    def test_install_failure_rolls_back_only_files_created_by_operation(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            original_link = mod_manager.os.link
            calls = {"count": 0}

            def fail_second_link(*args, **kwargs):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("simulated publication failure")
                return original_link(*args, **kwargs)

            with patch.object(mod_manager.os, "link", side_effect=fail_second_link):
                with self.assertRaisesRegex(OSError, "simulated publication failure"):
                    mod_manager.install_package(package["id"], base, overlay)
            self.assertFalse((overlay / "textures/item.bin").exists())
            self.assertFalse((overlay / "sounds/test.ogg").exists())
            self.assertEqual(mod_manager.list_installed_packages(base), [])

    def test_registry_symlink_is_rejected(self):
        from s4mi_fflags.services.mod_manager import _load_installed
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            base.mkdir()
            outside = Path(tmp) / "outside.json"
            outside.write_text('{"schema_version":1,"mods":{}}', encoding="utf-8")
            (base / ".installed-mods.json").symlink_to(outside)
            with self.assertRaises(OSError):
                _load_installed(base)

    def test_concurrent_installs_across_processes_preserve_registry(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            packages = []
            for label in ("ProcessOne", "ProcessTwo"):
                archive = Path(tmp) / f"{label}.zip"
                self._zip(archive, {f"assets/{label.lower()}.bin": label.encode()})
                packages.append(import_package(archive, base))
            code = (
                "from s4mi_fflags.services.mod_manager import install_package; "
                "import sys; install_package(sys.argv[1], sys.argv[2], sys.argv[3])"
            )
            env = dict(__import__("os").environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
            processes = [
                subprocess.Popen([sys.executable, "-c", code, item["id"], str(base), str(overlay)], env=env)
                for item in packages
            ]
            results = [process.wait(timeout=15) for process in processes]
            self.assertEqual(results, [0, 0])
            from s4mi_fflags.services.mod_manager import list_installed_packages
            self.assertEqual({item["id"] for item in list_installed_packages(base)}, {item["id"] for item in packages})

    def test_interrupted_uninstall_is_recovered_before_next_install(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            first = self._package(Path(tmp), base)
            mod_manager.install_package(first["id"], base, overlay)
            second_archive = Path(tmp) / "second.zip"
            self._zip(second_archive, {"other/asset.bin": b"second"})
            second = import_package(second_archive, base)
            with patch.object(mod_manager, "_save_installed", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.uninstall_package(first["id"], base, overlay)
            self.assertTrue(any(p.name.startswith(".pichustrap-uninstall-") for p in overlay.iterdir()))
            self.assertFalse((overlay / "textures/item.bin").exists())
            mod_manager.install_package(second["id"], base, overlay)
            self.assertEqual((overlay / "textures/item.bin").read_bytes(), b"trusted-asset")
            self.assertEqual((overlay / "sounds/item.ogg").read_bytes(), b"trusted-sound")
            self.assertFalse(any(p.name.startswith(".pichustrap-uninstall-") for p in overlay.iterdir()))

    def test_interrupted_install_is_rolled_back_before_next_install(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            first = self._package(Path(tmp), base)
            second_archive = Path(tmp) / "second-install.zip"
            self._zip(second_archive, {"other/asset.bin": b"second-asset"})
            second = import_package(second_archive, base)
            with patch.object(mod_manager, "_save_installed", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.install_package(first["id"], base, overlay)
            self.assertTrue(any(p.name.startswith(".pichustrap-install-") for p in overlay.iterdir()))
            self.assertTrue((overlay / "textures/item.bin").exists())
            mod_manager.install_package(second["id"], base, overlay)
            self.assertFalse((overlay / "textures/item.bin").exists())
            self.assertEqual((overlay / "other/asset.bin").read_bytes(), b"second-asset")
            self.assertFalse(any(p.name.startswith(".pichustrap-install-") for p in overlay.iterdir()))
            self.assertEqual({item["id"] for item in mod_manager.list_installed_packages(base)}, {second["id"]})

    def test_mid_install_interruption_recovers_only_published_assets(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            first = self._package(Path(tmp), base)
            second_archive = Path(tmp) / "second-mid.zip"
            self._zip(second_archive, {"other/asset.bin": b"second-asset"})
            second = import_package(second_archive, base)
            original_link = mod_manager.os.link
            calls = {"count": 0}

            def interrupt_second_publish(*args, **kwargs):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise KeyboardInterrupt
                return original_link(*args, **kwargs)

            with patch.object(mod_manager.os, "link", side_effect=interrupt_second_publish):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.install_package(first["id"], base, overlay)
            self.assertTrue(any(p.name.startswith(".pichustrap-install-") for p in overlay.iterdir()))
            mod_manager.install_package(second["id"], base, overlay)
            self.assertFalse((overlay / "textures/item.bin").exists())
            self.assertFalse((overlay / "sounds/item.ogg").exists())
            self.assertTrue((overlay / "other/asset.bin").exists())
            self.assertFalse(any(p.name.startswith(".pichustrap-install-") for p in overlay.iterdir()))

    def test_committed_install_journal_cleanup_recovers_without_removing_assets(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            first = self._package(Path(tmp), base)
            second_archive = Path(tmp) / "second-committed.zip"
            self._zip(second_archive, {"other/asset.bin": b"second-asset"})
            second = import_package(second_archive, base)
            original_remove = mod_manager._remove_tree_at

            def interrupt_cleanup(parent_fd, name):
                if name.startswith(".pichustrap-install-"):
                    raise KeyboardInterrupt
                return original_remove(parent_fd, name)

            with patch.object(mod_manager, "_remove_tree_at", side_effect=interrupt_cleanup):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.install_package(first["id"], base, overlay)
            self.assertEqual(len(mod_manager.list_installed_packages(base)), 1)
            self.assertTrue((overlay / "textures/item.bin").exists())
            with patch.object(mod_manager, "_remove_tree_at", side_effect=original_remove):
                mod_manager.install_package(second["id"], base, overlay)
            self.assertTrue((overlay / "textures/item.bin").exists())
            self.assertTrue((overlay / "other/asset.bin").exists())
            self.assertFalse(any(p.name.startswith(".pichustrap-install-") for p in overlay.iterdir()))

    def test_committed_install_recovery_preserves_journal_if_registered_asset_is_missing(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            package = self._package(Path(tmp), base)
            with patch.object(mod_manager, "_remove_tree_at", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.install_package(package["id"], base, overlay)
            (overlay / "textures/item.bin").unlink()
            second_archive = Path(tmp) / "second-missing.zip"
            self._zip(second_archive, {"other/asset.bin": b"second"})
            second = import_package(second_archive, base)
            with self.assertRaisesRegex(RuntimeError, "Falta un asset registrado"):
                mod_manager.install_package(second["id"], base, overlay)
            self.assertTrue(any(p.name.startswith(".pichustrap-install-") for p in overlay.iterdir()))
            self.assertEqual(len(mod_manager.list_installed_packages(base)), 1)

    def test_committed_uninstall_staging_is_cleaned_after_interruption(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            first = self._package(Path(tmp), base)
            mod_manager.install_package(first["id"], base, overlay)
            second_archive = Path(tmp) / "second.zip"
            self._zip(second_archive, {"other/asset.bin": b"second"})
            second = import_package(second_archive, base)
            original_remove = mod_manager._remove_tree_at

            def interrupt_after_commit(parent_fd, name):
                if name.startswith(".pichustrap-uninstall-"):
                    raise KeyboardInterrupt
                return original_remove(parent_fd, name)

            with patch.object(mod_manager, "_remove_tree_at", side_effect=interrupt_after_commit):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.uninstall_package(first["id"], base, overlay)
            self.assertEqual(mod_manager.list_installed_packages(base), [])
            self.assertTrue(any(p.name.startswith(".pichustrap-uninstall-") for p in overlay.iterdir()))
            mod_manager.install_package(second["id"], base, overlay)
            self.assertFalse(any(p.name.startswith(".pichustrap-uninstall-") for p in overlay.iterdir()))
            self.assertFalse((overlay / "textures/item.bin").exists())

    def test_partial_committed_stage_cleanup_recovers_on_next_operation(self):
        from unittest.mock import patch
        from s4mi_fflags.services import mod_manager
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            overlay = Path(tmp) / "overlay"
            first = self._package(Path(tmp), base)
            mod_manager.install_package(first["id"], base, overlay)
            second_archive = Path(tmp) / "second.zip"
            self._zip(second_archive, {"other/asset.bin": b"second"})
            second = import_package(second_archive, base)

            def interrupt_during_cleanup(stage_fd, parsed):
                parts, _digest = parsed[0]
                parent_fd, leaf = mod_manager._open_relative_parent(stage_fd, parts)
                try:
                    __import__("os").unlink(leaf, dir_fd=parent_fd)
                finally:
                    __import__("os").close(parent_fd)
                raise KeyboardInterrupt

            with patch.object(mod_manager, "_cleanup_committed_stage", side_effect=interrupt_during_cleanup):
                with self.assertRaises(KeyboardInterrupt):
                    mod_manager.uninstall_package(first["id"], base, overlay)
            self.assertEqual(mod_manager.list_installed_packages(base), [])
            mod_manager.install_package(second["id"], base, overlay)
            self.assertFalse(any(p.name.startswith(".pichustrap-uninstall-") for p in overlay.iterdir()))
            self.assertTrue((overlay / "other/asset.bin").is_file())


class ModInspectionTests(unittest.TestCase):
    def test_inspection_lists_paths_and_sizes_without_extracting(self):
        from s4mi_fflags.services.mod_manager import inspect_package
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "preview.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("textures/item.png", b"12345")
                bundle.writestr("sounds/theme.ogg", b"1234567")
            package = import_package(archive, root)
            details = inspect_package(package["id"], root)
            self.assertEqual(details["file_count"], 2)
            self.assertEqual(details["size_bytes"], 12)
            self.assertEqual({entry["path"] for entry in details["files"]},
                             {"textures/item.png", "sounds/theme.ogg"})

    def test_inspection_detects_added_or_removed_content(self):
        from s4mi_fflags.services.mod_manager import inspect_package
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "preview.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("asset.bin", b"data")
            package = import_package(archive, root)
            (root / package["id"] / "content" / "extra.bin").write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "no coincide"):
                inspect_package(package["id"], root)

    def test_inspection_detects_modified_file_hash(self):
        from s4mi_fflags.services.mod_manager import inspect_package
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "preview.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("asset.bin", b"original")
            package = import_package(archive, root)
            (root / package["id"] / "content" / "asset.bin").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "modificado después"):
                inspect_package(package["id"], root)


class ModCatalogClassificationTests(unittest.TestCase):
    def test_classifies_multiple_asset_categories_from_real_paths(self):
        from s4mi_fflags.services.mod_manager import classify_package_paths
        self.assertEqual(classify_package_paths([
            "textures/stone.png", "sounds/theme.ogg", "fonts/ui.ttf",
            "textures/Cursors/ArrowCursor.png", "models/item.obj",
        ]), ["Cursors", "Fonts", "Models / Meshes", "Sounds", "Textures / Images"])

    def test_unknown_paths_are_not_claimed_as_supported_mod_types(self):
        from s4mi_fflags.services.mod_manager import classify_package_paths
        self.assertEqual(classify_package_paths(["misc/data.dat"]), ["General / Unclassified"])

    def test_catalog_exposes_categories_and_unverified_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "cursor.zip"
            self._zip(archive, {"textures/Cursors/ArrowCursor.png": b"image"})
            imported = import_package(archive, root)
            listed = list_packages(root)[0]
            self.assertEqual(listed["id"], imported["id"])
            self.assertIn("Cursors", listed["categories"])
            self.assertIn("no verificada", listed["compatibility"])

    def _zip(self, path: Path, entries: dict[str, bytes]):
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in entries.items():
                archive.writestr(name, content)


class ModCollectionTests(unittest.TestCase):
    def test_create_list_and_remove_collection_without_installing(self):
        from s4mi_fflags.services.mod_manager import save_collection, list_collections, remove_collection, list_installed_packages
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "pack.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("textures/item.png", b"asset")
            package = import_package(archive, root)
            saved = save_collection("Mi colección", [package["id"]], root)
            self.assertEqual(saved["package_count"], 1)
            listed = list_collections(root)
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0]["available_count"], 1)
            self.assertEqual(list_installed_packages(root), [])
            remove_collection(saved["id"], root)
            self.assertEqual(list_collections(root), [])
            self.assertTrue((root / package["id"] / "pichustrap-mod.json").exists())

    def test_collection_rejects_missing_or_duplicate_packages(self):
        from s4mi_fflags.services.mod_manager import save_collection
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "ya no está"):
                save_collection("Inválida", ["a" * 32], Path(tmp) / "library")
            archive = Path(tmp) / "pack.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("sounds/a.ogg", b"sound")
            package = import_package(archive, Path(tmp) / "library")
            with self.assertRaisesRegex(ValueError, "repetidos"):
                save_collection("Duplicada", [package["id"], package["id"]], Path(tmp) / "library")

    def test_update_collection_requires_existing_id(self):
        from s4mi_fflags.services.mod_manager import save_collection
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            archive = Path(tmp) / "pack.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("fonts/a.ttf", b"font")
            package = import_package(archive, root)
            with self.assertRaisesRegex(ValueError, "ya no existe"):
                save_collection("Renombrada", [package["id"]], root, "f" * 32)


class ModCollectionBatchTests(unittest.TestCase):
    def test_collection_accepts_multiple_distinct_packages_and_updates_atomically(self):
        from s4mi_fflags.services.mod_manager import save_collection, list_collections
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            ids = []
            for filename, payload in (("one.zip", "textures/a.png"), ("two.zip", "sounds/b.ogg")):
                archive = Path(tmp) / filename
                with zipfile.ZipFile(archive, "w") as bundle:
                    bundle.writestr(payload, b"asset")
                ids.append(import_package(archive, root)["id"])
            created = save_collection("Colección inicial", ids, root)
            updated = save_collection("Colección revisada", ids[::-1], root, created["id"])
            current = list_collections(root)
            self.assertEqual(len(current), 1)
            self.assertEqual(current[0]["name"], "Colección revisada")
            self.assertEqual(current[0]["package_count"], 2)
            self.assertEqual(updated["id"], created["id"])


class ModManagerLockHardeningTests(unittest.TestCase):
    def test_rejects_hardlinked_lock_file(self):
        from s4mi_fflags.services.mod_manager import _manager_lock
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            base.mkdir()
            lock = base / ".mod-manager.lock"
            lock.write_bytes(b"")
            alias = Path(tmp) / "alias"
            __import__("os").link(lock, alias)
            with self.assertRaisesRegex(ValueError, "enlaces duros"):
                with _manager_lock(base):
                    pass

    def test_rejects_group_or_world_accessible_lock_file(self):
        from s4mi_fflags.services.mod_manager import _manager_lock
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            base.mkdir()
            lock = base / ".mod-manager.lock"
            lock.write_bytes(b"")
            lock.chmod(0o664)
            with self.assertRaisesRegex(ValueError, "privados"):
                with _manager_lock(base):
                    pass

    def test_lock_file_is_created_private(self):
        import stat
        from s4mi_fflags.services.mod_manager import _manager_lock
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "library"
            base.mkdir()
            with _manager_lock(base):
                mode = stat.S_IMODE((base / ".mod-manager.lock").stat().st_mode)
                self.assertEqual(mode, 0o600)
