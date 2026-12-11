import unittest,tempfile,json
from unittest.mock import patch
from pathlib import Path
from s4mi_fflags.core import apply_profile,validate_flags,restore_backup,list_backups,load_config,atomic_write,create_backup
class CoreTests(unittest.TestCase):
    def test_atomic_write_refuses_symlinked_config(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            target=folder/"real.json"
            target.write_text('{"safe": true}', encoding="utf-8")
            link=folder/"config.json"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "enlace simbólico"):
                atomic_write(link, {"unsafe": True})
            self.assertEqual(target.read_text(encoding="utf-8"), '{"safe": true}')
            self.assertTrue(link.is_symlink())

    def test_backup_refuses_symlinked_config_and_backup_directory(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            real=folder/"real.json"
            real.write_text('{"safe": true}', encoding="utf-8")
            link=folder/"config.json"
            link.symlink_to(real)
            with self.assertRaisesRegex(ValueError, "enlace simbólico"):
                create_backup(link)
            link.unlink()
            config=folder/"config.json"
            config.write_text('{"safe": true}', encoding="utf-8")
            backup=folder/"s4mi-backups"
            outside=folder/"outside"
            outside.mkdir()
            backup.symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "enlace simbólico"):
                create_backup(config)
            self.assertEqual(list(outside.iterdir()), [])

    def test_load_config_accepts_sober_comment_header(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"
            p.write_text('// !!! STOP !!!\n// Sober config warning\n{\n  "enable_gamemode": true,\n  "fflags": {}\n}\n', encoding="utf-8")
            data=load_config(p)
            self.assertTrue(data["enable_gamemode"])
            self.assertEqual(data["fflags"], {})
    def test_load_config_still_rejects_malformed_json_after_header(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"
            p.write_text('// Sober header\n{ broken json }', encoding="utf-8")
            with self.assertRaises(ValueError): load_config(p)
    def test_custom_flag_outside_old_allowlist_is_accepted(self):
        self.assertEqual(validate_flags({"DFIntTaskSchedulerTargetFps": 240}), [])
        self.assertEqual(validate_flags({"FFlagMyCustomExperiment": True}), [])
        self.assertEqual(validate_flags({"FStringCustomValue": "enabled"}), [])
    def test_unprefixed_custom_names_are_accepted_but_complex_values_are_rejected(self):
        self.assertEqual(validate_flags({"DisablePostFx": True, "FLogRobloxTelemetry": False}), [])
        self.assertTrue(validate_flags({"FFlagNested": {"unsafe": True}}))
    def test_screenshot_regression_flags_validate_without_prefix(self):
        from s4mi_fflags.services.validators import validate_config_text
        sample = {
            "fflags": {
                "DisablePostFx": True,
                "FIntGrassMovementReducedMotionFactor": 1,
                "FLogRobloxTelemetry": False,
            }
        }
        data, errors = validate_config_text(json.dumps(sample))
        self.assertEqual(errors, [])
        self.assertEqual(set(data["fflags"]), set(sample["fflags"]))
    def test_low_and_extreme_have_distinct_texture_quality(self):
        from s4mi_fflags.core import PROFILES
        self.assertEqual(PROFILES["low"]["fflags"]["DFIntTextureQualityOverride"], 1)
        self.assertEqual(PROFILES["extreme"]["fflags"]["DFIntTextureQualityOverride"], 0)
    def test_dry_run_no_write(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"; apply_profile("potato",p,True); self.assertFalse(p.exists())
    def test_profile_preserves_other_fields_and_creates_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"; p.write_text(json.dumps({"keep":1,"fflags":{"other":True}}))
            apply_profile("potato",p)
            data=json.loads(p.read_text()); self.assertEqual(data["keep"],1)
            self.assertIn("other",data["fflags"]); self.assertEqual(len(list_backups(p)),1)
    def test_bad_type(self): self.assertTrue(validate_flags({"DFIntTextureQualityOverride":False}))
    def test_unknown_profile_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): apply_profile("not-a-profile",Path(d)/"c.json")
    def test_nine_profile_entries_are_exposed_and_legacy_alias_works(self):
        from s4mi_fflags.core import PROFILES
        self.assertEqual(set(PROFILES), {"low", "balanced", "extreme", "competitive", "visual", "potato_pc", "max_fps", "max_fps_extreme", "custom"})
        self.assertEqual(validate_flags(PROFILES["low"]["fflags"]), [])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"
            result=apply_profile("celeron",p,dry_run=True)
            self.assertEqual(result["canonical_profile"],"low")
            self.assertTrue(result["dry_run"])


    def test_max_fps_profile_uses_documented_low_graphics_settings(self):
        from s4mi_fflags.core import PROFILES
        profile = PROFILES["max_fps"]
        self.assertEqual(profile["settings"]["graphics_optimization_mode"], "performance")
        self.assertTrue(profile["settings"]["enable_gamemode"])
        self.assertFalse(profile["settings"]["enable_hidpi"])
        self.assertEqual(profile["fflags"]["DFIntDebugFRMQualityLevelOverride"], 1)
        self.assertEqual(profile["fflags"]["DFIntTextureQualityOverride"], 0)
        self.assertEqual(validate_flags(profile["fflags"]), [])


    def test_max_fps_profile_description_does_not_claim_to_change_vsync(self):
        from s4mi_fflags.core import PROFILES
        description = PROFILES["max_fps"]["description"].lower()
        self.assertIn("does not change vsync", description)
        self.assertNotIn("disables mesa vsync", description)

    def test_switching_from_max_fps_removes_only_preset_owned_override(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps({"use_opengl": True, "fflags": {
                "DFIntTaskSchedulerTargetFps": 144,
                "DFIntDebugFRMQualityLevelOverride": 1,
                "FIntDebugForceMSAASamples": 1,
                "FFlagUserCustomExperiment": True,
            }}), encoding="utf-8")
            with patch("s4mi_fflags.services.profile_manager.set_last_selected_profile"):
                apply_profile("max_fps", p)
                apply_profile("balanced", p)
            data = json.loads(p.read_text(encoding="utf-8"))
            flags = data["fflags"]
            self.assertNotIn("DFIntDebugFRMQualityLevelOverride", flags)
            self.assertEqual(flags["FIntDebugForceMSAASamples"], 1)
            self.assertEqual(flags["DFIntTaskSchedulerTargetFps"], 144)
            self.assertTrue(flags["FFlagUserCustomExperiment"])
            self.assertEqual(flags["DFIntTextureQualityOverride"], 2)
            self.assertTrue(data["use_opengl"], "profile must not change the user's renderer choice")

    def test_compare_builtin_profile_reports_stale_managed_flag_removal(self):
        from s4mi_fflags.core import compare_with_profile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps({"fflags": {"DFIntDebugFRMQualityLevelOverride": 1}}), encoding="utf-8")
            rows = compare_with_profile("balanced", p)
            self.assertIn(("fflags.DFIntDebugFRMQualityLevelOverride", 1, "(se quitará: perfil anterior)"), rows)

    def test_profile_application_never_changes_fps_cap(self):
        profile = {
            "id": "custom-fps-test", "name": "CUSTOM FPS TEST", "label": "Custom FPS test",
            "fflags": {"DFIntTaskSchedulerTargetFps": 30, "DFFlagTextureQualityOverrideEnabled": True},
            "settings": {}, "version": 1,
        }
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps({"fflags": {"DFIntTaskSchedulerTargetFps": 144}}), encoding="utf-8")
            with patch("s4mi_fflags.services.profile_manager.get_profile", return_value=profile), \
                 patch("s4mi_fflags.services.profile_manager.set_last_selected_profile"):
                apply_profile("custom-fps-test", p)
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(data["fflags"]["DFIntTaskSchedulerTargetFps"], 144)
            self.assertTrue(data["fflags"]["DFFlagTextureQualityOverrideEnabled"])

    def test_profile_application_does_not_introduce_fps_cap(self):
        profile = {
            "id": "custom-fps-test", "name": "CUSTOM FPS TEST", "label": "Custom FPS test",
            "fflags": {"DFIntTaskSchedulerTargetFps": 30}, "settings": {}, "version": 1,
        }
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            with patch("s4mi_fflags.services.profile_manager.get_profile", return_value=profile), \
                 patch("s4mi_fflags.services.profile_manager.set_last_selected_profile"):
                apply_profile("custom-fps-test", p)
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertNotIn("DFIntTaskSchedulerTargetFps", data.get("fflags", {}))

    def test_malformed_existing_fflags_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"
            p.write_text(json.dumps({"keep":1,"fflags":"broken"}))
            original=p.read_text()
            with self.assertRaises(ValueError):
                apply_profile("celeron",p)
            self.assertEqual(p.read_text(),original)


    def test_config_text_rejects_duplicate_json_keys(self):
        from s4mi_fflags.services.validators import validate_config_text
        data, errors = validate_config_text('{"fflags": {}, "fflags": {"DisablePostFx": true}}')
        self.assertEqual(data, {})
        self.assertTrue(any("clave duplicada" in error for error in errors))

    def test_config_text_rejects_non_finite_json_numbers(self):
        from s4mi_fflags.services.validators import validate_config_text
        data, errors = validate_config_text('{"fflags": {"FIntExample": NaN}}')
        self.assertEqual(data, {})
        self.assertTrue(any("Constante JSON no válida" in error for error in errors))

    def test_config_text_enforces_size_limit(self):
        from s4mi_fflags.services.validators import validate_config_text, MAX_CONFIG_TEXT_BYTES
        data, errors = validate_config_text('{"x":"' + ('a' * MAX_CONFIG_TEXT_BYTES) + '"}')
        self.assertEqual(data, {})
        self.assertTrue(any("supera el límite" in error for error in errors))

    def test_flag_classification_does_not_claim_runtime_support(self):
        from s4mi_fflags.core import classify_flags
        result = classify_flags({"FFlagDebugSkyGray": True, "FFlagMyCustomExperiment": True})
        self.assertEqual(result["FFlagDebugSkyGray"], "schema_known")
        self.assertEqual(result["FFlagMyCustomExperiment"], "unverified")


    def test_concurrent_custom_updates_do_not_lose_flags(self):
        from concurrent.futures import ThreadPoolExecutor
        from s4mi_fflags.core import apply_custom
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps({"fflags": {"ExistingFlag": True}}), encoding="utf-8")
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(apply_custom, {name: True}, {}, p)
                           for name in ("FFlagConcurrentA", "FFlagConcurrentB")]
                for future in futures:
                    future.result()
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertTrue(data["fflags"]["ExistingFlag"])
            self.assertTrue(data["fflags"]["FFlagConcurrentA"])
            self.assertTrue(data["fflags"]["FFlagConcurrentB"])


    def test_config_lock_refuses_symlink_lock_file(self):
        from s4mi_fflags.core import config_file_lock
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            config = folder / "config.json"
            outside = folder / "outside.lock"
            outside.write_text("untouched", encoding="utf-8")
            (folder / ".config.json.pichustrap.lock").symlink_to(outside)
            with self.assertRaises(OSError):
                with config_file_lock(config):
                    pass
            self.assertEqual(outside.read_text(encoding="utf-8"), "untouched")

    def test_load_config_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text('{"fflags": {}, "fflags": {"DisablePostFx": true}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "clave duplicada"):
                load_config(p)

    def test_load_config_rejects_oversized_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_bytes(b" " * (16 * 1024 * 1024 + 1))
            with self.assertRaisesRegex(ValueError, "16 MiB"):
                load_config(p)

if __name__=="__main__": unittest.main()
