from __future__ import annotations

import unittest
from s4mi_fflags.services.mod_updates import compare_catalog_with_library


class ModUpdateComparisonTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {"name": "Pack", "publisher": "Publisher", "mods": [{
            "id": "texture", "name": "Texture", "version": "1.2.0", "sha256": "b" * 64,
        }]}
        self.package = {"id": "a" * 32, "name": "Texture ZIP", "community_source": {
            "catalog_name": "Pack", "publisher": "Publisher", "mod_id": "texture",
            "version": "1.0.0", "sha256": "a" * 64,
        }}

    def test_newer_version_available(self):
        self.assertEqual(compare_catalog_with_library(self.catalog, [self.package])[0]["status"], "update_available")

    def test_same_version_changed_hash_is_flagged(self):
        self.package["community_source"]["version"] = "1.2.0"
        self.assertEqual(compare_catalog_with_library(self.catalog, [self.package])[0]["status"], "hash_changed_same_version")

    def test_same_hash_is_current(self):
        self.package["community_source"]["sha256"] = "b" * 64
        self.assertEqual(compare_catalog_with_library(self.catalog, [self.package])[0]["status"], "current_hash_present")

    def test_opaque_versions_are_not_ordered(self):
        self.package["community_source"]["version"] = "latest"
        self.catalog["mods"][0]["version"] = "next"
        self.assertEqual(compare_catalog_with_library(self.catalog, [self.package])[0]["status"], "comparison_unknown")

    def test_different_catalog_identity_does_not_match(self):
        self.catalog["publisher"] = "Other"
        self.assertEqual(compare_catalog_with_library(self.catalog, [self.package])[0]["status"], "not_imported")

    def test_compares_against_newest_of_multiple_preserved_versions(self):
        older = {"id": "c" * 32, "name": "Older", "community_source": {**self.package["community_source"], "version": "0.9.0", "sha256": "c" * 64}}
        newest = {"id": "d" * 32, "name": "Newest", "community_source": {**self.package["community_source"], "version": "2.0.0", "sha256": "d" * 64}}
        self.assertEqual(compare_catalog_with_library(self.catalog, [older, newest])[0]["status"], "catalog_not_newer")

    def test_no_package_is_not_imported(self):
        self.assertEqual(compare_catalog_with_library(self.catalog, [])[0]["status"], "not_imported")

    def test_malformed_catalog_entries_and_unhashable_sha256_do_not_crash(self):
        catalog = {
            "name": "Pack",
            "publisher": "Publisher",
            "mods": [
                None,
                "not-a-dict",
                {"id": "", "name": "Empty", "version": "1.0.0", "sha256": "a" * 64},
                {"id": "texture", "name": "Texture", "version": "1.2.0", "sha256": ["unhashable"]},
            ],
        }
        results = compare_catalog_with_library(catalog, [self.package, None, "bad"])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["status"], "update_available")
        self.assertIsNone(results[0]["catalog_sha256"])

    def test_rejects_non_list_packages_and_blank_identity(self):
        with self.assertRaises(ValueError):
            compare_catalog_with_library(self.catalog, "not-a-list")
        with self.assertRaises(ValueError):
            compare_catalog_with_library({"name": " ", "publisher": "Pub", "mods": []}, [])


if __name__ == "__main__":
    unittest.main()
