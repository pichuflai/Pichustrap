from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from s4mi_fflags.services.community_sources import add_or_update_source, list_sources, remove_source


def document(name="Textures", publisher="Community", mod_id="one"):
    return json.dumps({"schema_version": 1, "name": name, "publisher": publisher, "mods": [{
        "id": mod_id, "name": "Example Mod", "version": "1.0", "author": "Author",
        "category": "Textures / Images", "download_url": "https://example.org/mod.zip",
        "sha256": "a" * 64, "size_bytes": 100,
    }]})


class CommunitySourcesTests(unittest.TestCase):
    def test_add_and_list_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            added = add_or_update_source(document(), origin="catalog.json", path=path)
            rows = list_sources(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["id"], added["id"])
            self.assertEqual(rows[0]["catalog"]["trust_status"], "unverified")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_same_publisher_and_name_updates_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            first = add_or_update_source(document(), path=path)
            second = add_or_update_source(document(mod_id="two"), path=path)
            self.assertTrue(second["updated"])
            self.assertEqual(first["id"], second["id"])
            self.assertEqual(len(list_sources(path)), 1)
            self.assertEqual(list_sources(path)[0]["catalog"]["mods"][0]["id"], "two")

    def test_distinct_catalogs_coexist(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            add_or_update_source(document(), path=path)
            add_or_update_source(document(name="Sounds"), path=path)
            self.assertEqual(len(list_sources(path)), 2)

    def test_remove_source_does_not_require_package_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            added = add_or_update_source(document(), path=path)
            self.assertTrue(remove_source(added["id"], path=path))
            self.assertFalse(remove_source(added["id"], path=path))
            self.assertEqual(list_sources(path), [])

    def test_invalid_document_is_not_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            with self.assertRaises(ValueError):
                add_or_update_source('{"schema_version":1}', path=path)
            self.assertFalse(path.exists())

    def test_rejects_symlink_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "real.json"
            real.write_text('{"schema_version":1,"sources":[]}', encoding="utf-8")
            link = root / "link.json"
            link.symlink_to(real)
            with self.assertRaisesRegex(ValueError, "simbólico"):
                list_sources(link)


if __name__ == "__main__":
    unittest.main()
