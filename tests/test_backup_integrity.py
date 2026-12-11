import json
import tempfile
import unittest
from pathlib import Path
from s4mi_fflags.core import create_backup, restore_backup, verify_backup

class BackupIntegrityTests(unittest.TestCase):
    def test_valid_backup_reports_hash_and_size(self):
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / 'config.json'
            config.write_text(json.dumps({'fflags': {'A': True}}))
            backup = create_backup(config)
            result = verify_backup(backup, config)
            self.assertTrue(result['valid'])
            self.assertEqual(result['size'], backup.stat().st_size)
            self.assertEqual(len(result['sha256']), 64)

    def test_corrupt_backup_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / 'config.json'
            config.write_text(json.dumps({'fflags': {}}))
            backup = create_backup(config)
            backup.write_text('{broken')
            with self.assertRaises(ValueError):
                verify_backup(backup, config)

    def test_hardlinked_backup_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / 'config.json'
            config.write_text(json.dumps({'fflags': {}}))
            backup = create_backup(config)
            alias = backup.with_name('config-alias.json')
            alias.hardlink_to(backup)
            with self.assertRaises(ValueError):
                verify_backup(alias, config)

    def test_restore_rejects_corrupt_backup_without_changing_config(self):
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / 'config.json'
            config.write_text(json.dumps({'fflags': {'CURRENT': True}}))
            backup = create_backup(config)
            backup.write_text('{broken')
            before = config.read_text()
            with self.assertRaises(ValueError):
                restore_backup(backup, config)
            self.assertEqual(config.read_text(), before)

if __name__ == '__main__':
    unittest.main()
