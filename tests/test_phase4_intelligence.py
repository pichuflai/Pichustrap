import tempfile
import unittest
from pathlib import Path
from s4mi_fflags.services.resource_advisor import hardware_assessment
from s4mi_fflags.services.smart_optimizer import build_optimization_plan
from s4mi_fflags.services.crash_analyzer import analyze_text, analyze_file, MAX_LOG_BYTES


class Phase4IntelligenceTests(unittest.TestCase):
    def test_hardware_assessment_reports_missing_sensors_as_unknown(self):
        result = hardware_assessment({"ram_total_mb": 8192, "ram_available_mb": 4096,
            "cpu_count": 8, "cpu_model": "Test CPU", "cpu_class": "intel_core",
            "gpu": [], "temperatures": [], "disk_free_gb": 20})
        statuses = {item["area"]: item["status"] for item in result["findings"]}
        self.assertEqual(statuses["Temperatura"], "unknown")
        self.assertEqual(statuses["GPU"], "unknown")
        self.assertTrue(result["read_only"])

    def test_smart_optimizer_is_preview_only(self):
        result = build_optimization_plan({"ram_total_mb": 2048, "ram_available_mb": 200,
            "temperatures": [], "gamemode_available": False})
        self.assertFalse(result["automatic_changes"])
        self.assertTrue(any(item["area"] == "Memoria" for item in result["suggestions"]))
        self.assertTrue(any(item["area"] == "GameMode" for item in result["suggestions"]))

    def test_smart_optimizer_flags_swap_pressure_only_with_low_ram(self):
        result = build_optimization_plan({"ram_total_mb": 4096, "ram_available_mb": 300,
            "swap_total_mb": 2048, "swap_free_mb": 100, "temperatures": [],
            "gamemode_available": True, "cpu_usage_percent": 40, "cpu_count": 4,
            "load_average": [1.0, 1.0, 1.0], "disk_free_gb": 30, "gpu": ["GPU"]})
        self.assertTrue(any(x["area"] == "Memoria / Swap" for x in result["suggestions"]))
        self.assertTrue(result["read_only"])

    def test_smart_optimizer_does_not_call_first_cpu_sample_zero(self):
        result = build_optimization_plan({"ram_total_mb": 8192, "ram_available_mb": 6000,
            "temperatures": [], "gamemode_available": True, "cpu_usage_percent": None,
            "cpu_count": 4, "disk_free_gb": 30, "gpu": ["GPU"]})
        cpu = [x for x in result["suggestions"] if x["area"] == "CPU"]
        self.assertEqual(len(cpu), 1)
        self.assertIn("no hay una muestra válida", cpu[0]["finding"])

    def test_smart_optimizer_high_disk_pressure_is_not_fps_claim(self):
        result = build_optimization_plan({"ram_total_mb": 8192, "ram_available_mb": 6000,
            "temperatures": [], "gamemode_available": True, "cpu_usage_percent": 20,
            "cpu_count": 4, "disk_free_gb": 1.2, "gpu": ["GPU"]})
        disk = next(x for x in result["suggestions"] if x["area"] == "Almacenamiento")
        self.assertIn("no implica una mejora directa de FPS", disk["impact"])

    def test_smart_optimizer_ignores_nan_inf_and_malformed_temperatures(self):
        result = build_optimization_plan({
            "ram_total_mb": float("nan"), "ram_available_mb": float("inf"),
            "temperatures": "not-a-list", "cpu_usage_percent": float("inf"),
            "disk_free_gb": float("nan"), "gpu": "NVIDIA",
        })
        self.assertTrue(result["read_only"])
        areas = {item["area"] for item in result["suggestions"]}
        self.assertIn("Temperatura", areas)
        self.assertIn("CPU", areas)
        self.assertIn("GPU", areas)

    def test_crash_analyzer_classifies_known_patterns(self):
        result = analyze_text("VK_ERROR_DEVICE_LOST\\nOut of memory\\n")
        categories = {item["category"] for item in result["findings"]}
        self.assertIn("gpu_driver", categories)
        self.assertIn("memory", categories)

    def test_crash_analyzer_reads_selected_file_and_rejects_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crash.log"
            path.write_text("segmentation fault", encoding="utf-8")
            result = analyze_file(path)
            self.assertEqual(result["file_name"], "crash.log")
            self.assertTrue(result["read_only"])
            path.write_bytes(b"x" * (MAX_LOG_BYTES + 1))
            with self.assertRaises(ValueError):
                analyze_file(path)


if __name__ == "__main__":
    unittest.main()

class Phase3HardwareAndVisualTests(unittest.TestCase):
    def test_gpu_vendor_classification_uses_pci_vendor_ids(self):
        from s4mi_fflags.services.hardware_intelligence import classify_gpu
        self.assertEqual(classify_gpu(["GPU PCI 0x8086:0x0412"])['vendor_class'], 'intel')
        self.assertEqual(classify_gpu(["GPU PCI 0x1002:0x1234"])['vendor_class'], 'amd')
        self.assertEqual(classify_gpu(["GPU PCI 0x10de:0x1234"])['vendor_class'], 'nvidia')

    def test_unknown_gpu_does_not_infer_vendor_or_force_tier(self):
        from s4mi_fflags.services.hardware_intelligence import assess_capability
        result = assess_capability({'ram_total_mb': 8192, 'cpu_count': 8, 'gpu': []})
        self.assertEqual(result['tier'], 'capable')
        self.assertEqual(result['gpu']['vendor_class'], 'unknown')

    def test_gray_sky_enable_disable_restores_only_original_flag(self):
        import json
        from s4mi_fflags.services.visual_options import set_gray_sky
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config.json'
            config.write_text(json.dumps({'fflags': {'FFlagDebugSkyGray': False, 'KeepMe': 7}, 'custom': True}))
            enabled = set_gray_sky(True, config)
            self.assertTrue(enabled['verification'])
            data = json.loads(config.read_text())
            self.assertIs(data['fflags']['FFlagDebugSkyGray'], True)
            data['custom'] = False
            data['fflags']['KeepMe'] = 8
            config.write_text(json.dumps(data))
            restored = set_gray_sky(False, config)
            final = json.loads(config.read_text())
            self.assertTrue(restored['verification'])
            self.assertIs(final['fflags']['FFlagDebugSkyGray'], False)
            self.assertEqual(final['fflags']['KeepMe'], 8)
            self.assertFalse(final['custom'])

    def test_gray_sky_disable_removes_flag_when_it_was_absent(self):
        import json
        from s4mi_fflags.services.visual_options import set_gray_sky
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config.json'
            config.write_text(json.dumps({'fflags': {'OtherFlag': True}}))
            set_gray_sky(True, config)
            set_gray_sky(False, config)
            data = json.loads(config.read_text())
            self.assertNotIn('FFlagDebugSkyGray', data['fflags'])
            self.assertTrue(data['fflags']['OtherFlag'])
