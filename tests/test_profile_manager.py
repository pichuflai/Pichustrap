import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from s4mi_fflags.core import PROFILES, apply_profile, compare_with_profile
from s4mi_fflags.services import profile_manager as manager


class ProfileManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.profile_dir = Path(self.temp.name) / "profiles"
        self.env = patch.dict(os.environ, {"PICHUSTRAP_PROFILE_DIR": str(self.profile_dir)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_nine_profile_entries_have_metadata_and_valid_payloads(self):
        self.assertEqual(set(PROFILES), {"low", "balanced", "extreme", "competitive", "visual", "potato_pc", "max_fps", "max_fps_extreme", "custom"})
        for profile in manager.list_profiles(include_custom=False):
            self.assertTrue(profile["id"])
            self.assertTrue(profile["name"])
            self.assertIn("description", profile)
            self.assertIn("version", profile)
            self.assertEqual(manager.validate_profile(profile), [])

    def test_max_fps_uses_minimum_supported_graphics_workload(self):
        profile = manager.get_profile("max_fps")
        self.assertEqual(profile["version"], 2)
        self.assertEqual(profile["settings"], {
            "graphics_optimization_mode": "performance",
            "enable_hidpi": False,
            "enable_gamemode": True,
        })
        self.assertEqual(profile["fflags"], {
            "DFFlagTextureQualityOverrideEnabled": True,
            "DFIntTextureQualityOverride": 0,
            "FIntFRMMinGrassDistance": 0,
            "FIntFRMMaxGrassDistance": 0,
            "FIntDebugForceMSAASamples": 1,
            "DFIntDebugFRMQualityLevelOverride": 1,
        })
        self.assertEqual(manager.validate_profile(profile), [])

    def test_max_fps_apply_preserves_user_fps_cap_and_unrelated_flags(self):
        config = Path(self.temp.name) / "sober.json"
        config.write_text(json.dumps({"fflags": {
            "DFIntTaskSchedulerTargetFps": 144,
            "DisablePostFx": True,
            "DFIntTextureQualityOverride": 3,
        }, "use_opengl": True}))
        apply_profile("max_fps", config)
        saved = json.loads(config.read_text())
        self.assertEqual(saved["fflags"]["DFIntTaskSchedulerTargetFps"], 144)
        self.assertIs(saved["fflags"]["DisablePostFx"], True)
        self.assertEqual(saved["fflags"]["DFIntTextureQualityOverride"], 0)
        self.assertIs(saved["use_opengl"], True)
        self.assertEqual(saved["fflags"]["DFIntDebugFRMQualityLevelOverride"], 1)

    def test_create_duplicate_rename_update_and_delete_custom_profile(self):
        created = manager.create_profile("My Setup", description="Personal preset", settings={"enable_hidpi": False}, fflags={"DisablePostFx": True})
        self.assertEqual(created["id"], "my_setup")
        copied = manager.duplicate_profile("low", "Low Copy")
        self.assertEqual(copied["fflags"], PROFILES["low"]["fflags"])
        renamed = manager.rename_profile(copied["id"], "Renamed Copy")
        self.assertEqual(renamed["name"], "Renamed Copy")
        updated = manager.update_profile(renamed["id"], description="Changed", fflags={"DisablePostFx": False})
        self.assertEqual(updated["version"], 3)
        self.assertEqual(updated["fflags"], {"DisablePostFx": False})
        self.assertTrue(manager.delete_profile(updated["id"]))
        with self.assertRaises(ValueError):
            manager.get_profile(updated["id"])

    def test_empty_custom_template_cannot_be_saved_as_last_selection(self):
        with self.assertRaisesRegex(ValueError, "plantilla"):
            manager.set_last_selected_profile("custom")

    def test_empty_custom_template_cannot_be_applied(self):
        config = Path(self.temp.name) / "sober.json"
        with self.assertRaisesRegex(ValueError, "plantilla vacía"):
            apply_profile("custom", config)
        self.assertFalse(config.exists())

    def test_builtins_cannot_be_edited_or_deleted(self):
        with self.assertRaises(ValueError):
            manager.rename_profile("low", "Changed")
        with self.assertRaises(ValueError):
            manager.delete_profile("balanced")

    def test_import_export_roundtrip_does_not_apply_profile(self):
        source = manager.create_profile("Portable", settings={"graphics_optimization_mode": "balanced"}, fflags={"DisablePostFx": True})
        exported = Path(self.temp.name) / "portable.json"
        manager.export_profile(source["id"], exported)
        data = manager.import_profile(exported)
        self.assertEqual(data["name"], source["id"])
        imported = manager.import_profile_to_library(exported, new_name="Imported Portable")
        self.assertEqual(imported["name"], "Imported Portable")
        self.assertFalse((Path(self.temp.name) / "sober.json").exists())

    def test_invalid_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            manager.create_profile("Bad", settings={"not_a_sober_setting": True})
        with self.assertRaises(ValueError):
            manager.create_profile("Bad Flag", fflags={"DFIntTextureQualityOverride": False})

    def test_legacy_custom_template_selection_falls_back_to_balanced(self):
        state = self.profile_dir.parent / "profile_state.json"
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"last_selected_profile": "custom"}))
        self.assertEqual(manager.get_last_selected_profile(), "balanced")

    def test_last_selected_profile_persists_and_falls_back_after_delete(self):
        profile = manager.create_profile("Persistent")
        manager.set_last_selected_profile(profile["id"])
        self.assertEqual(manager.get_last_selected_profile(), profile["id"])
        manager.delete_profile(profile["id"])
        self.assertEqual(manager.get_last_selected_profile(), "balanced")

    def test_custom_profile_can_be_simulated_applied_and_compared(self):
        profile = manager.create_profile("Custom Apply", settings={"graphics_optimization_mode": "quality"}, fflags={"DisablePostFx": True})
        config = Path(self.temp.name) / "sober.json"
        preview = apply_profile(profile["id"], config, dry_run=True)
        self.assertTrue(preview["dry_run"])
        self.assertFalse(config.exists())
        self.assertGreater(len(compare_with_profile(profile["id"], config)), 0)
        result = apply_profile(profile["id"], config)
        self.assertFalse(result["dry_run"])
        self.assertEqual(json.loads(config.read_text())["fflags"]["DisablePostFx"], True)
        self.assertEqual(manager.get_last_selected_profile(), profile["id"])



    def test_import_rejects_symlinked_profile(self):
        from s4mi_fflags.services.profile_manager import import_profile
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "profile.json"
            target = Path(tmp) / "actual.json"
            target.write_text(json.dumps({"name": "Imported", "settings": {}, "fflags": {}}))
            source.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "archivo regular"):
                import_profile(source)

    def test_import_rejects_oversized_profile(self):
        from s4mi_fflags.services.profile_manager import import_profile
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "large.json"
            source.write_bytes(b" " * (1024 * 1024 + 1))
            with self.assertRaisesRegex(ValueError, "hasta 1 MiB"):
                import_profile(source)


    def test_import_profile_rejects_non_finite_json_constant(self):
        from s4mi_fflags.services.profile_manager import import_profile
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / "profile.json"
            source.write_text('{"name":"Bad","fflags":{"FIntBad":NaN}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Constante JSON no válida"):
                import_profile(source)

if __name__ == "__main__":
    unittest.main()
