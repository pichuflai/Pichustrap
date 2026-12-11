import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from s4mi_fflags.services.ecosystem_audit import REQUIRED_COMPONENTS, audit_installation


class EcosystemAuditTests(unittest.TestCase):
    def make_tree(self, root):
        for relative in REQUIRED_COMPONENTS:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# test component\n", encoding="utf-8")

    def test_complete_tree_is_read_only_and_does_not_claim_authenticity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_tree(root)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            result = audit_installation(root)
            self.assertTrue(result["read_only"])
            self.assertFalse(result["authenticity_verified"])
            self.assertEqual(result["summary"]["error"], 0)
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_missing_required_components_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit_installation(tmp)
            check = next(c for c in result["checks"] if c["key"] == "required_components")
            self.assertEqual(check["status"], "error")
            self.assertIn("app.py", check["details"])

    def test_symlink_component_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            self.make_tree(root)
            target = root / "app.py"
            external = Path(outside) / "app.py"
            external.write_text("# external")
            target.unlink()
            target.symlink_to(external)
            result = audit_installation(root)
            check = next(c for c in result["checks"] if c["key"] == "required_components")
            self.assertEqual(check["status"], "error")
            self.assertIn("enlace simbólico", check["details"])

    def test_invalid_config_is_reported_without_modification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_tree(root)
            config = root / "sober.json"
            config.write_text('{invalid json')
            original = config.read_bytes()
            result = audit_installation(root, config)
            check = next(c for c in result["checks"] if c["key"] == "sober_config")
            self.assertEqual(check["status"], "error")
            self.assertEqual(config.read_bytes(), original)

    def test_missing_config_is_unknown_not_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit_installation(tmp, Path(tmp) / "missing.json")
            check = next(c for c in result["checks"] if c["key"] == "sober_config")
            self.assertEqual(check["status"], "unknown")

    def test_symlink_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            link = Path(tmp) / "link"
            link.symlink_to(other, target_is_directory=True)
            result = audit_installation(link)
            self.assertEqual(result["summary"]["error"], 1)


if __name__ == "__main__":
    unittest.main()
