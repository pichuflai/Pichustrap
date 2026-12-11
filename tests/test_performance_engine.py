import unittest
from s4mi_fflags.services.performance_engine import analyze_profile_changes


class PerformanceEngineTests(unittest.TestCase):
    def test_reports_known_and_unverified_flags_separately(self):
        report = analyze_profile_changes(
            {"fflags": {"DFFlagTextureQualityOverrideEnabled": False}},
            {"fflags": {"DFFlagTextureQualityOverrideEnabled": True,
                        "FFlagExperimentalUnknown": True}, "settings": {}})
        self.assertEqual(report["unverified_flags"], ["FFlagExperimentalUnknown"])
        self.assertEqual(report["flag_changes"][0]["allowlist_status"], "known_subset")
        self.assertFalse(report["automatic_changes"])
        self.assertEqual(report["performance_verdict"], "not_measured")

    def test_identical_flags_are_not_counted_as_changes(self):
        report = analyze_profile_changes(
            {"fflags": {"FFlagDebugSkyGray": True}},
            {"fflags": {"FFlagDebugSkyGray": True}, "settings": {}})
        self.assertEqual(report["change_count"], 0)
        self.assertEqual(report["unchanged_flags"], ["FFlagDebugSkyGray"])

    def test_visual_tradeoffs_are_explicit(self):
        report = analyze_profile_changes({}, {"fflags": {"DFIntTextureQualityOverride": 0}, "settings": {}})
        self.assertEqual(report["visual_tradeoff_flags"], ["DFIntTextureQualityOverride"])
        self.assertTrue(any("compromisos visuales" in item for item in report["warnings"]))

    def test_settings_are_classified(self):
        report = analyze_profile_changes(
            {"enable_gamemode": False},
            {"settings": {"enable_gamemode": True, "custom_option": "x"}, "fflags": {}})
        categories = {item["name"]: item["category"] for item in report["setting_changes"]}
        self.assertEqual(categories["enable_gamemode"], "performance")
        self.assertEqual(categories["custom_option"], "other")


    def test_builtin_managed_flag_removals_are_reported(self):
        report = analyze_profile_changes(
            {"fflags": {"FIntFRMMaxGrassDistance": 100, "UserCustomFlag": True}},
            {"fflags": {}, "settings": {}},
            managed_flags=frozenset({"FIntFRMMaxGrassDistance"}))
        self.assertEqual(report["flag_changes"][0]["operation"], "remove")
        self.assertEqual(report["flag_changes"][0]["name"], "FIntFRMMaxGrassDistance")
        self.assertNotIn("UserCustomFlag", [item["name"] for item in report["flag_changes"]])

    def test_rejects_malformed_sections(self):
        with self.assertRaises(ValueError):
            analyze_profile_changes({"fflags": []}, {"fflags": {}, "settings": {}})
        with self.assertRaises(ValueError):
            analyze_profile_changes({}, {"fflags": {}, "settings": []})

    def test_rejects_nested_or_non_scalar_flag_values(self):
        for invalid in ([True], {"nested": True}, 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    analyze_profile_changes({}, {"fflags": {"FFlagExample": invalid}, "settings": {}})

    def test_rejects_invalid_flag_names(self):
        with self.assertRaises(ValueError):
            analyze_profile_changes({}, {"fflags": {"../unsafe": True}, "settings": {}})

    def test_rejects_oversized_string_values(self):
        with self.assertRaises(ValueError):
            analyze_profile_changes({}, {"fflags": {"FFlagExample": "x" * 4097}, "settings": {}})

    def test_rejects_malformed_current_flags(self):
        with self.assertRaises(ValueError):
            analyze_profile_changes({"fflags": {"FFlagBad": []}}, {"fflags": {}, "settings": {}})


if __name__ == "__main__":
    unittest.main()
