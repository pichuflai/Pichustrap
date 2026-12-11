import unittest
from s4mi_fflags.services.profile_laboratory import compare_profile_sessions


class ProfileLaboratoryTests(unittest.TestCase):
    def report(self, **changes):
        data = {"method": "imported-csv-samples-v1", "source_file": "session.csv",
                "sample_count": 1500, "average_fps": 60.0,
                "one_percent_low_fps": 35.0, "average_frametime_ms": 16.7,
                "p95_frametime_ms": 25.0, "p99_frametime_ms": 40.0}
        data.update(changes)
        return data

    def context(self, **changes):
        data = {"game": "Roblox", "scene": "same map", "resolution": "1280x720",
                "display_hz": "60", "conditions_confirmed": True}
        data.update(changes)
        return data

    def test_reports_improvement_only_when_context_confirmed(self):
        result = compare_profile_sessions(self.report(), self.report(average_fps=70), context=self.context())
        self.assertEqual(result["verdict"], "better_in_measured_metrics")

    def test_missing_context_keeps_verdict_inconclusive(self):
        result = compare_profile_sessions(self.report(), self.report(average_fps=70))
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertFalse(result["conditions_confirmed"])

    def test_detects_frametime_regression(self):
        result = compare_profile_sessions(self.report(), self.report(p99_frametime_ms=80), context=self.context())
        metric = next(x for x in result["comparisons"] if x["metric"] == "p99_frametime_ms")
        self.assertEqual(metric["interpretation"], "regressed")
        self.assertEqual(result["verdict"], "worse_in_measured_metrics")

    def test_does_not_invent_missing_metrics(self):
        result = compare_profile_sessions(self.report(one_percent_low_fps=None), self.report(one_percent_low_fps=None), context=self.context())
        metric = next(x for x in result["comparisons"] if x["metric"] == "one_percent_low_fps")
        self.assertIsNone(metric["delta"])
        self.assertEqual(metric["interpretation"], "unavailable")

    def test_rejects_synthetic_benchmarks(self):
        with self.assertRaises(ValueError):
            compare_profile_sessions({"method": "synthetic-local-v1", "average_fps": 999}, self.report())

    def test_context_confirmation_must_be_literal_true(self):
        result = compare_profile_sessions(self.report(), self.report(average_fps=70), context=self.context(conditions_confirmed="yes"))
        self.assertFalse(result["conditions_confirmed"])
        self.assertEqual(result["verdict"], "inconclusive")

    def test_short_captures_cannot_produce_positive_verdict(self):
        result = compare_profile_sessions(
            self.report(sample_count=20), self.report(average_fps=70, sample_count=20),
            context=self.context())
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertEqual(result["sample_quality"], "insufficient")
        self.assertTrue(any("60 muestras" in reason for reason in result["quality_reasons"]))

    def test_identical_csv_hashes_are_rejected_as_duplicate_capture(self):
        digest = "a" * 64
        result = compare_profile_sessions(
            self.report(source_sha256=digest), self.report(average_fps=70, source_sha256=digest),
            context=self.context())
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertTrue(any("mismo SHA-256" in reason for reason in result["quality_reasons"]))

    def test_large_sample_count_imbalance_is_flagged(self):
        result = compare_profile_sessions(
            self.report(sample_count=1500), self.report(average_fps=70, sample_count=600),
            context=self.context())
        self.assertEqual(result["verdict"], "better_in_measured_metrics")
        self.assertEqual(result["sample_quality"], "caution")

    def test_none_context_fields_and_non_int_sample_count_are_handled_safely(self):
        result = compare_profile_sessions(
            self.report(sample_count=None),
            self.report(average_fps=70, sample_count="bad"),
            context=self.context(game=None, scene=["Lobby"]),
        )
        self.assertFalse(result["conditions_confirmed"])
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertIn("game", result["missing_context"])
        self.assertIn("scene", result["missing_context"])
        self.assertEqual(result["before_samples"], 0)
        self.assertEqual(result["after_samples"], 0)


if __name__ == "__main__":
    unittest.main()
