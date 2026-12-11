import unittest
from s4mi_fflags.services.hardware_intelligence import build_hardware_intelligence


class HardwareIntelligenceV2Tests(unittest.TestCase):
    def test_celeron_low_ram_is_entry_and_recommends_memory_safety(self):
        result = build_hardware_intelligence({
            "cpu_model": "Intel Celeron N4020", "cpu_class": "intel_celeron",
            "cpu_count": 2, "cpu_physical_cores": 2, "ram_total_mb": 2048,
            "ram_available_mb": 900, "gpu": ["Intel UHD Graphics"]})
        self.assertEqual(result["tier"], "entry")
        self.assertEqual(result["cpu"]["physical_cores"], 2)
        self.assertTrue(any(row["area"] == "RAM" for row in result["recommendations"]))
        self.assertTrue(result["read_only"])

    def test_gpu_vendor_does_not_raise_or_lower_tier(self):
        base = {"ram_total_mb": 8192, "cpu_count": 8}
        intel = build_hardware_intelligence({**base, "gpu": ["GPU PCI 0x8086:0x1234"]})
        nvidia = build_hardware_intelligence({**base, "gpu": ["GPU PCI 0x10de:0x1234"]})
        self.assertEqual(intel["tier"], nvidia["tier"])
        self.assertEqual(intel["gpu"]["vendor_class"], "intel")
        self.assertEqual(nvidia["gpu"]["vendor_class"], "nvidia")

    def test_missing_gpu_and_vram_remain_unknown(self):
        result = build_hardware_intelligence({"ram_total_mb": 8192, "cpu_count": 4,
            "gpu": ["GPU PCI 0x8086:0x1234"], "gpu_details": [{"driver": "i915"}]})
        self.assertEqual(result["gpu"]["devices"][0]["device_type"], "unknown")
        self.assertIsNone(result["gpu"]["devices"][0]["dedicated_vram_mb"])
        self.assertTrue(any("VRAM" in row["action"] for row in result["recommendations"]))

    def test_dedicated_vram_only_marks_evidence_not_gpu_power(self):
        result = build_hardware_intelligence({"ram_total_mb": 16384, "cpu_count": 12,
            "gpu": ["GPU PCI 0x10de:0x1234"], "gpu_details": [{"vendor_id": "0x10de",
            "device_id": "0x1234", "driver": "nvidia", "dedicated_vram_mb": 4096}]})
        self.assertEqual(result["gpu"]["devices"][0]["device_type"], "discrete_evidence")
        self.assertEqual(result["tier"], "capable")

    def test_invalid_numbers_and_bool_are_not_trusted(self):
        result = build_hardware_intelligence({"ram_total_mb": True, "cpu_count": -4,
            "gpu": [], "cpu_physical_cores": float("nan")})
        self.assertEqual(result["tier"], "unknown")
        self.assertIsNone(result["memory"]["total_mb"])
        self.assertIsNone(result["cpu"]["physical_cores"])

    def test_non_dict_input_rejected(self):
        with self.assertRaises(ValueError):
            build_hardware_intelligence([])

    def test_recommendations_never_claim_automatic_changes(self):
        result = build_hardware_intelligence({"ram_total_mb": 2048, "cpu_count": 2, "gpu": []})
        self.assertTrue(all(row["automatic"] is False for row in result["recommendations"]))
        self.assertTrue(any("No se cambian" in text for text in result["limitations"]))

    def test_assess_capability_and_classify_gpu_reject_bool_and_malformed_types(self):
        from s4mi_fflags.services.hardware_intelligence import assess_capability, classify_gpu
        self.assertEqual(classify_gpu("NVIDIA")["device_count"], 0)
        self.assertEqual(classify_gpu([None, "   ", 123])["device_count"], 0)
        cap = assess_capability({"ram_total_mb": True, "cpu_count": True, "gpu": "NVIDIA"})
        self.assertEqual(cap["tier"], "unknown")
        self.assertEqual(cap["known_inputs"], 0)
        inf_cap = assess_capability({"ram_total_mb": float("inf"), "cpu_count": False, "gpu": [None]})
        self.assertEqual(inf_cap["tier"], "unknown")
        with self.assertRaises(ValueError):
            assess_capability([])

    def test_diagnose_bottlenecks_covers_all_areas_and_distinguishes_evidence_levels(self):
        from s4mi_fflags.services.hardware_intelligence import diagnose_bottlenecks
        empty = diagnose_bottlenecks({})
        areas = {item["area"]: item for item in empty["findings"]}
        self.assertEqual(
            set(areas),
            {"cpu", "gpu", "ram", "vram", "temperature", "graphics_driver", "resolution", "graphical_environment", "external_processes"},
        )
        self.assertTrue(all(item["status"] == "information_unavailable" for item in empty["findings"]))

        constrained = diagnose_bottlenecks({
            "cpu_count": 2,
            "cpu_usage_percent": 97.0,
            "load_average": [4.0],
            "ram_total_mb": 2048,
            "ram_available_mb": 300,
            "gpu": ["GPU PCI 0x10de:0x1234"],
            "gpu_details": [{"driver": "nvidia", "dedicated_vram_mb": 1024}],
            "temperatures": [{"celsius": 92.5}],
            "display_resolution": "3840x2160",
            "display_refresh_hz": 60,
            "display_server": "x11",
            "desktop_environment": "XFCE",
            "external_heavy_processes": [{"name": "firefox", "rss_mb": 900.0}],
            "diagnostics_included": True,
        })
        by_area = {item["area"]: item for item in constrained["findings"]}
        self.assertEqual(by_area["cpu"]["status"], "confirmed_issue")
        self.assertEqual(by_area["ram"]["status"], "confirmed_issue")
        self.assertEqual(by_area["vram"]["status"], "confirmed_issue")
        self.assertEqual(by_area["temperature"]["status"], "confirmed_issue")
        self.assertEqual(by_area["resolution"]["status"], "possible_limitation")
        self.assertEqual(by_area["external_processes"]["status"], "possible_limitation")
        self.assertEqual(by_area["gpu"]["status"], "insufficient_evidence")
        self.assertEqual(by_area["graphics_driver"]["status"], "insufficient_evidence")
        self.assertEqual(by_area["graphical_environment"]["status"], "insufficient_evidence")
        self.assertTrue(constrained["read_only"])
        self.assertFalse(constrained["automatic_changes"])

    def test_build_hardware_intelligence_includes_explainable_fields_and_os_context(self):
        result = build_hardware_intelligence({
            "ram_total_mb": 4096, "ram_available_mb": 1200, "cpu_count": 2,
            "gpu": ["GPU PCI 0x8086:0x0412"], "gpu_details": [{"driver": "i915"}],
            "os_distro": "Linux Mint 22", "desktop_environment": "Cinnamon",
            "display_server": "x11", "display_resolution": "1920x1080", "display_refresh_hz": 60.0,
            "temperatures": [{"celsius": 84.0}], "diagnostics_included": True, "external_heavy_processes": [],
        })
        self.assertEqual(result["os"]["distro"], "Linux Mint 22")
        self.assertEqual(result["os"]["desktop_environment"], "Cinnamon")
        self.assertEqual(result["display"]["resolution"], "1920x1080")
        self.assertEqual(result["display"]["refresh_hz"], 60.0)
        self.assertIn("bottlenecks", result)
        required_keys = {
            "area", "priority", "action", "reason", "expected_benefit",
            "available_evidence", "compatibility", "tradeoffs", "confidence",
            "revert_instructions", "automatic",
        }
        for rec in result["recommendations"]:
            self.assertTrue(required_keys.issubset(rec.keys()))
            self.assertFalse(rec["automatic"])
            self.assertTrue(all(isinstance(rec[k], str) and rec[k].strip() for k in required_keys - {"automatic"}))


if __name__ == "__main__":
    unittest.main()
