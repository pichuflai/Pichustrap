import tempfile
import unittest
from pathlib import Path
from s4mi_fflags.services.resource_advisor import recommend_profile
from s4mi_fflags.core import apply_profile, list_backups, restore_backup

class ResourceAdvisorTests(unittest.TestCase):
    def test_celeron_and_two_gb_recommends_low(self):
        result = recommend_profile({'ram_total_mb': 2048, 'cpu_class': 'intel_celeron', 'cpu_model': 'Intel Celeron', 'architecture': 'x86_64'})
        self.assertEqual(result['mode'], '2gb')
        self.assertEqual(result['recommended_profile'], 'low')

    def test_regular_hardware_recommends_balanced(self):
        result = recommend_profile({'ram_total_mb': 8192, 'cpu_class': 'intel_core', 'cpu_model': 'Intel Core', 'architecture': 'x86_64'})
        self.assertEqual(result['recommended_profile'], 'balanced')

    def test_safe_restore_latest_backup_restores_previous_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config.json'
            config.write_text('{"original": true}')
            apply_profile('ultra_low', config)
            backup = list_backups(config)[0]
            config.write_text('{"changed": true}')
            restore_backup(backup, config)
            self.assertIn('original', config.read_text())

    def test_recommend_and_assessment_reject_bool_nan_inf_and_malformed_fields(self):
        from s4mi_fflags.services.resource_advisor import hardware_assessment
        bad_info = {
            'ram_total_mb': False,
            'ram_available_mb': float('nan'),
            'cpu_count': True,
            'cpu_class': 123,
            'gpu': 'NVIDIA',
            'temperatures': [None, {'celsius': True}, {'celsius': float('inf')}],
            'disk_free_gb': True,
        }
        rec = recommend_profile(bad_info)
        self.assertEqual(rec['hardware_tier'], 'unknown')
        self.assertEqual(rec['recommended_profile'], 'balanced')
        self.assertNotEqual(rec['mode'], '2gb')

        assessment = hardware_assessment({**bad_info, 'ram_total_mb': float('inf')})
        statuses = {item['area']: item['status'] for item in assessment['findings']}
        self.assertEqual(statuses['RAM'], 'unknown')
        self.assertEqual(statuses['CPU'], 'unknown')
        self.assertEqual(statuses['GPU'], 'unknown')
        self.assertEqual(statuses['Temperatura'], 'unknown')
        self.assertEqual(statuses['Almacenamiento'], 'unknown')
        with self.assertRaises(ValueError):
            recommend_profile([])

if __name__ == '__main__':
    unittest.main()
