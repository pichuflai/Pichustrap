import tempfile, unittest
from pathlib import Path
from s4mi_fflags.services.validators import validate_config_text
from s4mi_fflags.services.sober_manager import detect, install_from_flathub, launch_sober
from unittest.mock import patch, Mock

class ServiceTests(unittest.TestCase):
    def test_invalid_json_is_reported(self):
        data, errors=validate_config_text("{bad")
        self.assertTrue(errors)
    def test_non_object_rejected(self):
        data, errors=validate_config_text("[]")
        self.assertTrue(errors)
    def test_install_requires_confirmation(self):
        with self.assertRaises(PermissionError): install_from_flathub(confirmed=False)
    def test_launch_requires_flatpak(self):
        with patch("s4mi_fflags.services.launcher.shutil.which", return_value=None):
            with self.assertRaises(RuntimeError):
                launch_sober()
    def test_legacy_launch_api_delegates_to_scope_aware_launcher(self):
        process = Mock(pid=4321)
        with patch("s4mi_fflags.services.launcher.launch", return_value=process) as launch:
            self.assertIs(launch_sober(flatpak_path="/usr/bin/flatpak"), process)
            launch.assert_called_once_with(flatpak_path="/usr/bin/flatpak")
    def test_detection_has_expected_keys(self):
        result=detect()
        self.assertIn("flatpak_available",result)
        self.assertIn("sober_installed",result)
    def test_cpu_classification_does_not_mistake_amd_epyc_core_count_for_intel_core(self):
        from s4mi_fflags.services.system_monitor import _classify_cpu
        self.assertEqual(_classify_cpu("AMD EPYC 9V74 80-Core Processor", "AuthenticAMD"), "amd_epyc")
        self.assertEqual(_classify_cpu("Intel(R) Core(TM) i5-4340M", "GenuineIntel"), "intel_core")
        self.assertEqual(_classify_cpu("AMD Ryzen 5 5600", "AuthenticAMD"), "amd_ryzen")

    def test_system_monitor_reports_celeron_telemetry_fields(self):
        from s4mi_fflags.services.system_monitor import snapshot
        result=snapshot()
        self.assertIn("cpu_model",result)
        self.assertIn("cpu_class",result)
        self.assertIn("ram_available_mb",result)
        self.assertIn("gpu_details",result)


    def test_static_hardware_facts_are_cached_between_snapshots(self):
        from s4mi_fflags.services import system_monitor as monitor
        with patch.object(monitor, "_gpu_names", return_value=["GPU test"]) as gpu_names, \
             patch.object(monitor, "_gpu_details", return_value=[]) as gpu_details, \
             patch.object(monitor, "_cpu_details", return_value={"cpu_model": "CPU test", "cpu_class": "detected"}), \
             patch.object(monitor, "_cpu_topology", return_value=4), \
             patch.object(monitor, "_temperatures", return_value=[]), \
             patch.object(monitor, "_processes", return_value=[]), \
             patch.object(monitor.shutil, "which", return_value=None):
            monitor._STATIC_CACHE.update({"expires_at": 0.0, "data": None})
            first = monitor.snapshot()
            second = monitor.snapshot()
            self.assertEqual(first["gpu"], ["GPU test"])
            self.assertEqual(second["cpu_physical_cores"], 4)
            gpu_names.assert_called_once()
            gpu_details.assert_called_once()
            monitor.snapshot(force_hardware_refresh=True)
            self.assertEqual(gpu_names.call_count, 2)

    def test_diagnostic_mode_skips_temperature_enumeration(self):
        from s4mi_fflags.services import system_monitor as monitor
        with patch.object(monitor, "_temperatures", return_value=[{"celsius": 50}]) as temperatures, \
             patch.object(monitor, "_processes", return_value=[]):
            monitor._STATIC_CACHE.update({"expires_at": float("inf"), "data": {
                "platform": "test", "architecture": "test", "cpu_count": 1,
                "cpu_physical_cores": 1, "gpu": [], "gpu_details": [],
                "gamemode_available": False, "vulkaninfo_available": False,
                "cpu_model": "test", "cpu_vendor": None, "cpu_governor": None,
                "cpu_max_mhz": None, "cpu_class": "unknown"}})
            result = monitor.snapshot(include_diagnostics=False)
            self.assertEqual(result["temperatures"], [])
            self.assertFalse(result["diagnostics_included"])
            temperatures.assert_not_called()

    def test_gpu_sysfs_reports_driver_and_only_confirmed_dedicated_vram(self):
        from s4mi_fflags.services.system_monitor import _gpu_details
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "card0" / "device"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x10de")
            (device / "device").write_text("0x2684")
            (device / "class").write_text("0x030000")
            (device / "mem_info_vram_total").write_text(str(8 * 1024**3))
            driver = root / "drivers" / "nvidia"
            driver.mkdir(parents=True)
            (device / "driver").symlink_to(driver, target_is_directory=True)
            result = _gpu_details(root)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["vendor_id"], "0x10de")
            self.assertEqual(result[0]["driver"], "nvidia")
            self.assertEqual(result[0]["dedicated_vram_mb"], 8192)
            self.assertEqual(result[0]["device_type"], "discrete")

    def test_gpu_without_vram_export_is_not_guessed_integrated(self):
        from s4mi_fflags.services.system_monitor import _gpu_details
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "card0" / "device"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x8086")
            (device / "device").write_text("0x0412")
            result = _gpu_details(root)
            self.assertIsNone(result[0]["dedicated_vram_mb"])
            self.assertEqual(result[0]["device_type"], "unknown")

    def test_linux_distro_and_display_parsers(self):
        from s4mi_fflags.services.system_monitor import _linux_distro, _parse_display_output
        with tempfile.TemporaryDirectory() as tmp:
            os_rel = Path(tmp) / "os-release"
            os_rel.write_text('NAME="Linux Mint"\nVERSION_ID="22"\nPRETTY_NAME="Linux Mint 22"\n', encoding="utf-8")
            self.assertEqual(_linux_distro(os_rel), "Linux Mint 22")
            self.assertIsNone(_linux_distro(Path(tmp) / "missing"))
        self.assertEqual(_parse_display_output("   1920x1080     60.00*+  50.00\n"), ("1920x1080", 60.0))
        self.assertEqual(_parse_display_output("  2560x1440 px, 144.000 Hz (preferred, current)\n"), ("2560x1440", 144.0))
        self.assertEqual(_parse_display_output("no active mode"), (None, None))

    def test_external_heavy_processes_uses_comm_and_skips_sober(self):
        from s4mi_fflags.services.system_monitor import _external_heavy_processes
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for pid, comm, rss_kb in ((999991, "firefox", 600 * 1024), (999992, "sober", 800 * 1024), (999993, "tiny", 10 * 1024)):
                p = root / str(pid)
                p.mkdir()
                (p / "comm").write_text(comm + "\n", encoding="utf-8")
                (p / "status").write_text(f"Name:\t{comm}\nVmRSS:\t{rss_kb} kB\n", encoding="utf-8")
                (p / "cmdline").write_text("secret-token-should-not-be-read", encoding="utf-8")
            found = _external_heavy_processes(root, min_rss_mb=250.0)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["name"], "firefox")
            self.assertEqual(found[0]["rss_mb"], 600.0)
            self.assertNotIn("cmdline", found[0])
if __name__=="__main__": unittest.main()
