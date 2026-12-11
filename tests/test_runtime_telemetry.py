import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from s4mi_fflags.services import runtime_telemetry as telemetry


class RuntimeTelemetryTests(unittest.TestCase):
    def test_cpu_delta_calculation(self):
        self.assertEqual(telemetry._cpu_percent((100, 20), (200, 40)), 80.0)
        self.assertIsNone(telemetry._cpu_percent((100, 20), (100, 20)))
        self.assertIsNone(telemetry._cpu_percent(None, (200, 40)))

    def test_memory_parser_requires_available_and_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "meminfo").write_text("MemTotal: 102400 kB\nMemAvailable: 10240 kB\n")
            self.assertEqual(telemetry._read_memory(root), {
                "total_mb": 100, "available_mb": 10, "available_percent": 10.0})
            (root / "meminfo").write_text("MemTotal: 102400 kB\n")
            self.assertIsNone(telemetry._read_memory(root))

    def test_gpu_and_thermal_are_optional_sysfs_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gpu = root / "class/drm/card0/device"
            gpu.mkdir(parents=True)
            (gpu / "gpu_busy_percent").write_text("93\n")
            thermal = root / "class/thermal/thermal_zone0"
            thermal.mkdir(parents=True)
            (thermal / "temp").write_text("87000\n")
            self.assertEqual(telemetry._read_gpu_busy(root), [93.0])
            self.assertEqual(telemetry._read_thermal_celsius(root), [87.0])

    def test_collect_reports_possible_pressure_without_attributing_game_cause(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proc = base / "proc"
            sysfs = base / "sys"
            proc.mkdir(); sysfs.mkdir()
            (proc / "meminfo").write_text("MemTotal: 102400 kB\nMemAvailable: 5000 kB\n")
            (proc / "loadavg").write_text("3.00 2.00 1.00 1/100 123\n")
            counter_values = iter([(100, 20), (200, 40)])
            with patch.object(telemetry, "_read_cpu_counters", side_effect=lambda _root: next(counter_values)), \
                 patch.object(telemetry.time, "monotonic", side_effect=[0.0, 0.0, 2.0, 2.0]), \
                 patch.object(telemetry.time, "sleep"), \
                 patch.object(telemetry.os, "cpu_count", return_value=2):
                result = telemetry.collect_runtime_telemetry(duration_seconds=2, sample_interval=1,
                                                             proc_root=proc, sys_root=sysfs)
            self.assertEqual(result["status"], "possible_pressure")
            self.assertEqual(result["cpu"]["average_percent"], 80.0)
            self.assertEqual(result["memory"]["available_percent"], 4.9)
            self.assertTrue(any(item["area"] == "RAM" for item in result["findings"]))
            self.assertIn("sistema completo", " ".join(result["limitations"]))
            self.assertNotIn("processes", result)

    def test_invalid_duration_and_interval_rejected(self):
        with self.assertRaises(ValueError):
            telemetry.collect_runtime_telemetry(duration_seconds=1)
        with self.assertRaises(ValueError):
            telemetry.collect_runtime_telemetry(duration_seconds=2, sample_interval=0.01)

    def test_no_gpu_sensor_is_not_reported_as_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            drm = root / "class/drm/card0/device"
            drm.mkdir(parents=True)
            self.assertEqual(telemetry._read_gpu_busy(root), [])

    def test_low_impact_mode_skips_optional_gpu_and_thermal_sensor_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proc = base / "proc"
            sysfs = base / "sys"
            proc.mkdir(); sysfs.mkdir()
            (proc / "meminfo").write_text("MemTotal: 102400 kB\nMemAvailable: 51200 kB\n")
            (proc / "loadavg").write_text("0.10 0.20 0.30 1/100 123\n")
            counter_values = iter([(100, 20), (200, 40)])
            with patch.object(telemetry, "_read_cpu_counters", side_effect=lambda _root: next(counter_values)), \
                 patch.object(telemetry.time, "monotonic", side_effect=[0.0, 0.0, 2.0, 2.0]), \
                 patch.object(telemetry.time, "sleep"), \
                 patch.object(telemetry.os, "cpu_count", return_value=2), \
                 patch.object(telemetry, "_read_gpu_busy", side_effect=AssertionError("GPU sensor queried")), \
                 patch.object(telemetry, "_read_thermal_celsius", side_effect=AssertionError("thermal sensor queried")):
                result = telemetry.collect_runtime_telemetry(
                    duration_seconds=2, sample_interval=2, proc_root=proc,
                    sys_root=sysfs, include_optional_sensors=False)
            self.assertFalse(result["sampling"]["optional_sensors_enabled"])
            self.assertFalse(result["sampling"]["continuous"])
            self.assertIsNone(result["gpu"]["average_busy_percent"])
            self.assertIsNone(result["thermal"]["maximum_exposed_celsius"])
            self.assertEqual(result["cpu"]["samples"], 1)

    def test_optional_sensor_switch_must_be_boolean(self):
        with self.assertRaises(ValueError):
            telemetry.collect_runtime_telemetry(duration_seconds=2, include_optional_sensors="no")


if __name__ == "__main__":
    unittest.main()
