from __future__ import annotations

import json
import unittest

from s4mi_fflags.services.mod_catalog import validate_catalog_document, search_catalog


def catalog_entry(**overrides):
    item = {
        "id": "clean-textures",
        "name": "Clean Textures",
        "version": "1.2.0",
        "description": "A community texture pack",
        "author": "Example Creator",
        "category": "Textures / Images",
        "download_url": "https://downloads.example.org/clean-textures.zip",
        "sha256": "a" * 64,
        "size_bytes": 1024,
        "game_version": "",
    }
    item.update(overrides)
    return item


def catalog_document(entries=None):
    return json.dumps({
        "schema_version": 1,
        "name": "Community Catalog",
        "publisher": "Example Community",
        "mods": entries if entries is not None else [catalog_entry()],
    })


class ModCatalogTests(unittest.TestCase):
    def test_accepts_https_entry_but_marks_trust_unverified(self):
        result = validate_catalog_document(catalog_document())
        self.assertEqual(result["trust_status"], "unverified")
        self.assertEqual(result["mods"][0]["trust_status"], "unverified")
        self.assertEqual(result["mods"][0]["compatibility_status"], "unknown")

    def test_declared_game_version_is_not_verified_compatibility(self):
        result = validate_catalog_document(catalog_document([
            catalog_entry(game_version="Roblox client 2026.12")
        ]))
        self.assertEqual(result["mods"][0]["compatibility_status"], "declared_unverified")

    def test_rejects_http_url(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            validate_catalog_document(catalog_document([catalog_entry(download_url="http://example.org/mod.zip")]))

    def test_rejects_credentials_fragments_and_alternate_ports(self):
        for url in (
            "https://user:pass@example.org/mod.zip",
            "https://example.org/mod.zip#payload",
            "https://example.org:8443/mod.zip",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_catalog_document(catalog_document([catalog_entry(download_url=url)]))

    def test_rejects_local_or_non_public_ip_hosts(self):
        for host in ("localhost", "127.0.0.1", "192.168.1.10", "[::1]"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_catalog_document(catalog_document([catalog_entry(download_url=f"https://{host}/mod.zip")]))

    def test_rejects_invalid_digest_and_size(self):
        for changes in ({"sha256": "abc"}, {"size_bytes": 0}, {"size_bytes": True},
                        {"size_bytes": 200 * 1024 * 1024 + 1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_catalog_document(catalog_document([catalog_entry(**changes)]))

    def test_rejects_duplicate_ids_case_insensitively(self):
        with self.assertRaisesRegex(ValueError, "duplicado"):
            validate_catalog_document(catalog_document([
                catalog_entry(id="same"), catalog_entry(id="SAME")
            ]))

    def test_rejects_duplicate_json_keys(self):
        raw = '{"schema_version":1,"name":"a","publisher":"b","mods":[],"mods":[]}'
        with self.assertRaisesRegex(ValueError, "duplicada"):
            validate_catalog_document(raw)

    def test_rejects_unknown_category_and_schema(self):
        with self.assertRaisesRegex(ValueError, "Categoría"):
            validate_catalog_document(catalog_document([catalog_entry(category="Anything")]))
        with self.assertRaisesRegex(ValueError, "esquema"):
            validate_catalog_document(json.dumps({"schema_version": 99, "mods": []}))

    def test_rejects_oversized_catalog_and_too_many_entries(self):
        with self.assertRaisesRegex(ValueError, "2 MiB"):
            validate_catalog_document(b" " * (2 * 1024 * 1024 + 1))
        entries = [catalog_entry(id=f"mod-{i}") for i in range(501)]
        with self.assertRaisesRegex(ValueError, "500"):
            validate_catalog_document(catalog_document(entries))

    def test_search_filters_by_text_and_category(self):
        catalog = validate_catalog_document(catalog_document([
            catalog_entry(),
            catalog_entry(id="ambient-sound", name="Ambient Sound", category="Sounds"),
        ]))
        self.assertEqual([x["id"] for x in search_catalog(catalog, "ambient")], ["ambient-sound"])
        self.assertEqual([x["id"] for x in search_catalog(catalog, category="Textures / Images")],
                         ["clean-textures"])

    def test_search_refuses_unvalidated_input(self):
        with self.assertRaisesRegex(ValueError, "no validado"):
            search_catalog({"mods": ["not a validated entry"]})


if __name__ == "__main__":
    unittest.main()
