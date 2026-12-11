import unittest

from s4mi_fflags.services.profile_intelligence import analyze_profile_intelligence


class ProfileIntelligenceTests(unittest.TestCase):
    def test_detects_conflicting_backend_preferences(self):
        report = analyze_profile_intelligence({"fflags": {
            "FFlagDebugGraphicsPreferVulkan": True,
            "FFlagDebugGraphicsPreferOpenGL": True,
        }})
        self.assertIn("backend_preference_conflict", [x["code"] for x in report["issues"]])

    def test_detects_inverted_grass_range(self):
        report = analyze_profile_intelligence({"fflags": {
            "FIntFRMMinGrassDistance": 200, "FIntFRMMaxGrassDistance": 100,
        }})
        self.assertIn("grass_range_inverted", [x["code"] for x in report["issues"]])

    def test_detects_incomplete_texture_override(self):
        report = analyze_profile_intelligence({"fflags": {
            "DFFlagTextureQualityOverrideEnabled": True,
        }})
        self.assertIn("texture_override_incomplete", [x["code"] for x in report["issues"]])

    def test_reports_visual_tradeoffs_without_claiming_fps(self):
        report = analyze_profile_intelligence({"fflags": {
            "DFIntTextureQualityOverride": 0,
            "FIntDebugForceMSAASamples": 4,
            "FIntFRMMaxGrassDistance": 0,
        }})
        self.assertEqual(report["fps_verdict"], "not_measured")
        self.assertEqual(report["configuration_written"], False)
        self.assertEqual(len(report["visual_tradeoffs"]), 3)

    def test_unknown_flags_are_reported_as_unverified_not_invalid(self):
        report = analyze_profile_intelligence({"fflags": {"FFlagExampleUnverified": True}})
        self.assertEqual(report["unverified_flags"], ["FFlagExampleUnverified"])
        issue = next(x for x in report["issues"] if x["code"] == "unverified_flags")
        self.assertIn("no demuestra", issue["detail"])

    def test_analysis_does_not_mutate_profile(self):
        profile = {"id": "custom", "settings": {"graphics_optimization_mode": "performance"},
                   "fflags": {"DFIntTextureQualityOverride": 3}}
        before = {key: (value.copy() if isinstance(value, dict) else value) for key, value in profile.items()}
        analyze_profile_intelligence(profile)
        self.assertEqual(profile, before)

    def test_rejects_nested_values_and_non_object_sections(self):
        with self.assertRaisesRegex(ValueError, "no escalar"):
            analyze_profile_intelligence({"fflags": {"FFlagBad": {"nested": True}}})
        with self.assertRaisesRegex(ValueError, "debe ser un objeto"):
            analyze_profile_intelligence({"settings": []})

    def test_profile_quality_mismatch_is_explanatory(self):
        report = analyze_profile_intelligence({
            "settings": {"graphics_optimization_mode": "performance"},
            "fflags": {"DFIntTextureQualityOverride": 3},
        })
        self.assertIn("performance_quality_mismatch", [x["code"] for x in report["issues"]])


if __name__ == "__main__":
    unittest.main()
