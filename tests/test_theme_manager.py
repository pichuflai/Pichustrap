import json
import tempfile
import unittest
from pathlib import Path

from s4mi_fflags.services import theme_manager


class ThemeManagerTests(unittest.TestCase):
    def test_rejects_duplicate_json_keys_and_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ui_state.json"
            path.write_text('{"theme":"emerald","theme":"violet"}', encoding="utf-8")
            self.assertEqual(theme_manager.get_theme(path), "graphite")

    def test_rejects_unknown_fields_and_future_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ui_state.json"
            path.write_text(json.dumps({"schema_version": 1, "theme": "emerald", "extra": True}))
            self.assertEqual(theme_manager.get_theme(path), "graphite")
            path.write_text(json.dumps({"schema_version": 2, "theme": "emerald"}))
            self.assertEqual(theme_manager.get_theme(path), "graphite")

    def test_refuses_symlinked_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            target = folder / "target.json"
            target.write_text(json.dumps({"theme": "emerald"}))
            link = folder / "state.json"
            link.symlink_to(target)
            self.assertEqual(theme_manager.get_theme(link), "graphite")
            with self.assertRaisesRegex(ValueError, "enlace simbólico"):
                theme_manager.set_theme("violet", link)


if __name__ == "__main__":
    unittest.main()
