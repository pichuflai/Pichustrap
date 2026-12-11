import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from s4mi_fflags.services.sober_doctor import run_diagnostics


class SoberDoctorTests(unittest.TestCase):
    def test_doctor_is_read_only_and_reports_missing_flatpak(self):
        with tempfile.TemporaryDirectory() as tmp, patch("s4mi_fflags.services.sober_doctor.shutil.which", return_value=None), patch("s4mi_fflags.services.sober_doctor.sober_processes", return_value=[]):
            config = Path(tmp) / "config.json"
            result = run_diagnostics(config_path=config)
            self.assertTrue(result["read_only"])
            self.assertFalse(config.exists())
            flatpak = next(item for item in result["checks"] if item["key"] == "flatpak")
            self.assertEqual(flatpak["status"], "error")

    def test_doctor_validates_config_without_rewriting_it(self):
        with tempfile.TemporaryDirectory() as tmp, patch("s4mi_fflags.services.sober_doctor.shutil.which", return_value=None), patch("s4mi_fflags.services.sober_doctor.sober_processes", return_value=[]):
            config = Path(tmp) / "config.json"
            original = {"fflags": {"DFIntTextureQualityOverride": False}, "enable_gamemode": True}
            config.write_text(json.dumps(original))
            result = run_diagnostics(config_path=config)
            self.assertEqual(json.loads(config.read_text()), original)
            check = next(item for item in result["checks"] if item["key"] == "config_validation")
            self.assertEqual(check["status"], "warning")
            self.assertIn("DFIntTextureQualityOverride", check["details"])

    def test_display_refresh_detects_60hz_and_warns_about_possible_half_refresh_cap(self):
        from subprocess import CompletedProcess
        with patch.dict("os.environ", {"XDG_SESSION_TYPE": "x11"}, clear=False), \
             patch("s4mi_fflags.services.sober_doctor.shutil.which", side_effect=lambda name: "/usr/bin/xrandr" if name == "xrandr" else None):
            def runner(args, **kwargs):
                if args[-1] == "--version":
                    return CompletedProcess(args, 0, "Flatpak 1.15", "")
                if "--current" in args:
                    return CompletedProcess(args, 0, "Screen 0: ...\n   1920x1080 60.00*+ 59.94", "")
                return CompletedProcess(args, 1, "", "not installed")
            result = run_diagnostics(config_path=Path(tempfile.gettempdir()) / "missing-pichu-config.json", runner=runner)
            check = next(item for item in result["checks"] if item["key"] == "display_refresh")
            self.assertEqual(check["status"], "warning")
            self.assertIn("60 Hz", check["message"])
            self.assertIn("medio refresco", check["recommendation"])

    def test_unrelated_config_keys_do_not_create_false_validation_errors(self):
        with tempfile.TemporaryDirectory() as tmp, patch("s4mi_fflags.services.sober_doctor.shutil.which", return_value=None), patch("s4mi_fflags.services.sober_doctor.sober_processes", return_value=[]):
            config = Path(tmp) / "config.json"
            config.write_text(json.dumps({"fflags": {}, "other_sober_key": "kept"}))
            result = run_diagnostics(config_path=config)
            check = next(item for item in result["checks"] if item["key"] == "config_validation")
            self.assertEqual(check["status"], "ok")

    def test_doctor_reports_flags_outside_published_allowlist_without_removing_them(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch("s4mi_fflags.services.sober_doctor.shutil.which", return_value=None), \
             patch("s4mi_fflags.services.sober_doctor.sober_processes", return_value=[]):
            config = Path(tmp) / "config.json"
            original = {"fflags": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTaskSchedulerTargetFps": 500, "FFlagExample": True}}
            config.write_text(json.dumps(original))
            result = run_diagnostics(config_path=config)
            check = next(item for item in result["checks"] if item["key"] == "fflag_allowlist")
            self.assertEqual(check["status"], "warning")
            self.assertIn("DFIntTaskSchedulerTargetFps", check["details"])
            self.assertIn("FFlagExample", check["details"])
            self.assertEqual(json.loads(config.read_text()), original)


    def test_flatpak_permissions_report_dri_without_mutating_anything(self):
        from subprocess import CompletedProcess
        from s4mi_fflags.services.sober_doctor import _flatpak_permission_diagnostics
        def runner(args, **kwargs):
            return CompletedProcess(args, 0, "[Context]\ndevices=dri;\nsockets=x11;wayland;\n", "")
        checks = _flatpak_permission_diagnostics("/usr/bin/flatpak", runner=runner)
        self.assertEqual(checks[0]["key"], "flatpak_permissions")
        self.assertEqual(checks[0]["status"], "ok")
        self.assertIn("devices=dri", checks[0]["message"])

    def test_flatpak_permissions_warn_when_dri_is_not_listed(self):
        from subprocess import CompletedProcess
        from s4mi_fflags.services.sober_doctor import _flatpak_permission_diagnostics
        def runner(args, **kwargs):
            return CompletedProcess(args, 0, "[Context]\nsockets=x11;wayland;\n", "")
        check = _flatpak_permission_diagnostics("/usr/bin/flatpak", runner=runner)[0]
        self.assertEqual(check["status"], "unknown")
        self.assertIn("no publicó", check["message"])

    def test_flatpak_permission_query_failure_is_unknown_not_gpu_error(self):
        from subprocess import CompletedProcess
        from s4mi_fflags.services.sober_doctor import _flatpak_permission_diagnostics
        def runner(args, **kwargs):
            return CompletedProcess(args, 1, "", "permission query unavailable")
        check = _flatpak_permission_diagnostics("/usr/bin/flatpak", runner=runner)[0]
        self.assertEqual(check["status"], "unknown")
        self.assertIn("no informó", check["message"])

    def test_hardware_diagnostics_distinguish_haswell_vulkan_and_software_renderer(self):
        from subprocess import CompletedProcess
        from s4mi_fflags.services.sober_doctor import _hardware_diagnostics
        with patch("s4mi_fflags.services.sober_doctor.shutil.which",
                   side_effect=lambda name: {"glxinfo": "/usr/bin/glxinfo", "vulkaninfo": "/usr/bin/vulkaninfo"}.get(name)):
            def runner(args, **kwargs):
                if args[0].endswith("glxinfo"):
                    return CompletedProcess(args, 0, "OpenGL renderer string: Mesa Intel HD Graphics 4600\nAccelerated: yes\n", "")
                return CompletedProcess(args, 0, "deviceName = Intel(R) HD Graphics 4600 (HSW GT2)\ndeviceName = llvmpipe (LLVM 20)\n", "")
            checks = _hardware_diagnostics(runner=runner)
            vulkan = next(item for item in checks if item["key"] == "gpu_vulkan")
            opengl = next(item for item in checks if item["key"] == "gpu_opengl")
            self.assertEqual(vulkan["status"], "warning")
            self.assertIn("Haswell", vulkan["recommendation"])
            self.assertEqual(opengl["status"], "ok")


if __name__ == "__main__":
    unittest.main()
