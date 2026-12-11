import tempfile
import unittest
from pathlib import Path
from s4mi_fflags.core import prune_backups, list_backups

class BackupCleanupTests(unittest.TestCase):
    def test_keeps_three_newest_and_removes_only_managed_backups(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            config = base / "config.json"
            config.write_text('{"active":true}')
            folder = base / "s4mi-backups"
            folder.mkdir()
            backups = []
            for i in range(5):
                item = folder / f"config-{i}.json"
                item.write_text(str(i))
                backups.append(item)
            unrelated = folder / "notes.txt"
            unrelated.write_text("keep")
            removed = prune_backups(config, keep=3)
            remaining = list_backups(config)
            self.assertEqual(len(removed), 2)
            self.assertEqual(len(remaining), 3)
            self.assertTrue(config.exists())
            self.assertTrue(unrelated.exists())

    def test_rejects_zero_retention(self):
        with self.assertRaises(ValueError):
            prune_backups(keep=0)

    def test_refuses_symlinked_backup_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            outside = base / "outside"
            outside.mkdir()
            (outside / "config-old.json").write_text("keep")
            (base / "s4mi-backups").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "enlace simbólico"):
                prune_backups(base / "config.json")
            self.assertTrue((outside / "config-old.json").exists())

if __name__ == "__main__":
    unittest.main()
