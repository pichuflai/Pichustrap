import tempfile
import unittest
import zipfile
from pathlib import Path

from build_universal_appimage import safe_extract


class AppImageBuilderTests(unittest.TestCase):
    def test_safe_extract_accepts_normal_source_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "source.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("project/app.py", "print('ok')\n")
            destination = root / "out"
            destination.mkdir()
            safe_extract(archive, destination)
            self.assertEqual((destination / "project/app.py").read_text(), "print('ok')\n")

    def test_safe_extract_rejects_zip_slip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../escape.txt", "not allowed")
            destination = root / "out"
            destination.mkdir()
            with self.assertRaises(RuntimeError):
                safe_extract(archive, destination)
            self.assertFalse((root / "escape.txt").exists())


if __name__ == "__main__":
    unittest.main()
