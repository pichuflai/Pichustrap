import json, tempfile, unittest
from pathlib import Path
from s4mi_fflags.core import (PROFILES, FLAG_SCHEMA, apply_profile, apply_custom,
                              validate_flags, restore_backup, list_backups,
                              compare_with_profile)
from s4mi_fflags.services.profile_manager import export_profile, import_profile
from s4mi_fflags.services.validators import validate_config_text
from s4mi_fflags.services.sober_manager import apply_settings
from s4mi_fflags.services.system_monitor import snapshot

class V26Tests(unittest.TestCase):
    def test_required_profiles_exist_and_use_valid_flag_syntax(self):
        self.assertEqual(set(PROFILES), {"low", "balanced", "extreme", "competitive", "visual", "potato_pc", "max_fps", "max_fps_extreme", "custom"})
        for name in PROFILES:
            self.assertEqual(validate_flags(PROFILES[name]["fflags"]), [])
            self.assertTrue(set(PROFILES[name]["fflags"]).issubset(FLAG_SCHEMA))

    def test_flags_outside_old_allowlist_and_without_prefix_are_accepted(self):
        self.assertEqual(validate_flags({"DFIntTaskSchedulerTargetFps": 240}), [])
        self.assertEqual(validate_flags({"FFlagNotReal": True}), [])
        self.assertEqual(validate_flags({"DisablePostFx": True, "FLogRobloxTelemetry": False}), [])

    def test_flag_validation_matches_current_sober_documentation(self):
        self.assertEqual(validate_flags({"FIntGrassMovementReducedMotionFactor": 1}), [])
        self.assertTrue(validate_flags({"FIntGrassMovementReducedMotionFactor": True}))
        self.assertEqual(validate_flags({"FIntDebugForceMSAASamples": 4}), [])
        self.assertTrue(validate_flags({"FIntDebugForceMSAASamples": 8}))
        self.assertEqual(validate_flags({"DFIntDebugFRMQualityLevelOverride": 0}), [])
        self.assertTrue(validate_flags({"DFIntDebugFRMQualityLevelOverride": 22}))
        self.assertTrue(validate_flags({"FIntFRMMaxGrassDistance": 1001}))

    def test_max_fps_extreme_is_a_valid_low_workload_profile_without_backend_or_fps_cap(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "config.json"
            result = apply_profile("max_fps_extreme", target, dry_run=True)
            self.assertEqual(result["profile"], "max_fps_extreme")
            self.assertEqual(result["settings"]["graphics_optimization_mode"], "performance")
            self.assertNotIn("FFlagDebugGraphicsPreferVulkan", result["flags"])
            self.assertNotIn("FFlagDebugGraphicsPreferOpenGL", result["flags"])
            self.assertNotIn("DFIntTaskSchedulerTargetFps", result["flags"])
            self.assertFalse(target.exists())

    def test_extreme_sets_sober_native_performance_and_dry_run_is_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"config.json"
            result=apply_profile("extreme", target, dry_run=True)
            self.assertEqual(result["settings"]["graphics_optimization_mode"], "performance")
            self.assertFalse(target.exists())

    def test_custom_apply_preserves_existing_fields_and_creates_backup(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"config.json"
            target.write_text(json.dumps({"custom_sober_option": 7, "fflags": {"DFFlagTextureQualityOverrideEnabled": True}}))
            result=apply_custom({"DFIntTextureQualityOverride": 1}, {"graphics_optimization_mode": "performance"}, target)
            data=json.loads(target.read_text())
            self.assertEqual(data["custom_sober_option"], 7)
            self.assertEqual(data["fflags"]["DFIntTextureQualityOverride"], 1)
            self.assertTrue(result["backup"])
            self.assertEqual(len(list_backups(target)), 1)

    def test_custom_accepts_flags_outside_old_allowlist_and_backs_up(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"config.json"
            target.write_text(json.dumps({"keep": "yes", "fflags": {}}))
            result=apply_custom({"DFIntTaskSchedulerTargetFps": 240, "FFlagCustomTest": True}, {}, target)
            data=json.loads(target.read_text())
            self.assertEqual(data["fflags"]["DFIntTaskSchedulerTargetFps"], 240)
            self.assertTrue(result["backup"])
            self.assertEqual(len(list_backups(target)), 1)

    def test_profile_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"low.json"
            export_profile("low", out)
            loaded=import_profile(out)
            self.assertEqual(loaded["name"], "low")
            self.assertEqual(validate_flags(loaded["fflags"]), [])

    def test_validator_checks_native_sober_mode(self):
        _, errors=validate_config_text(json.dumps({"graphics_optimization_mode":"turbo", "fflags":{}}))
        self.assertTrue(errors)

    def test_restore_backup_is_confined_to_backup_folder(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"config.json"
            target.write_text(json.dumps({"fflags": {}}))
            apply_profile("balanced", target)
            backup=list_backups(target)[0]
            target.write_text(json.dumps({"changed": True}))
            restore_backup(backup, target)
            self.assertIn("fflags", json.loads(target.read_text()))
            outside=Path(d)/"outside.json"
            outside.write_text("{}")
            with self.assertRaises(ValueError): restore_backup(outside, target)

    def test_sober_native_settings_are_backed_up_and_require_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"config.json"
            target.write_text(json.dumps({"keep": True}))
            with self.assertRaises(PermissionError):
                apply_settings({"graphics_optimization_mode":"performance"}, path=target)
            result=apply_settings({"graphics_optimization_mode":"performance"}, confirmed=True, path=target)
            self.assertTrue(result["backup"])
            self.assertTrue(json.loads(target.read_text())["keep"])

    def test_system_monitor_reports_read_only_resource_fields(self):
        result=snapshot()
        for key in ("cpu_usage_percent","ram_available_mb","gpu","sober_processes","gamemode_available","vulkaninfo_available"):
            self.assertIn(key,result)

    def test_compare_includes_native_settings(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"config.json"
            rows=compare_with_profile("balanced", target)
            self.assertTrue(any(row[0] == "graphics_optimization_mode" for row in rows))

if __name__ == "__main__": unittest.main()
