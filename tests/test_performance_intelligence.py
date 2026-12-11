import unittest

from s4mi_fflags.services.performance_intelligence import build_performance_intelligence


class PerformanceIntelligenceTests(unittest.TestCase):
    def comparison(self, index, *, scene="same-map", confirmed=True, before="balanced", after="max_fps", fps=60.0):
        return {
            "id": f"cmp-{index}",
            "source": "imported-csv-samples-v1",
            "conditions_confirmed": confirmed,
            "before_profile": before,
            "after_profile": after,
            "context": {"game": "Roblox", "scene": scene, "resolution": "1280x720", "display_hz": "60"},
            "before_csv_sha256": f"{index:064x}",
            "after_csv_sha256": f"{index + 1000:064x}",
            "measurements": {
                "average_fps": {"before": fps, "after": fps + 5},
                "one_percent_low_fps": {"before": 30, "after": 33},
                "p99_frametime_ms": {"before": 50, "after": 45},
            },
        }

    def test_requires_repeated_comparable_sessions_for_preliminary_trend(self):
        report = build_performance_intelligence([self.comparison(i) for i in range(3)])
        self.assertEqual(report["accepted_comparisons"], 3)
        profiles = {row["profile"]: row for row in report["groups"][0]["profiles"]}
        self.assertEqual(profiles["balanced"]["confidence"], "preliminary_repeated_evidence")
        self.assertEqual(profiles["max_fps"]["confidence"], "preliminary_repeated_evidence")
        self.assertEqual(profiles["max_fps"]["metrics"]["average_fps"]["median"], 65.0)

    def test_single_comparison_is_insufficient(self):
        report = build_performance_intelligence([self.comparison(1)])
        self.assertEqual(report["groups"][0]["profiles"][0]["confidence"], "insufficient_evidence")

    def test_unconfirmed_and_non_csv_comparisons_are_rejected(self):
        rows = [self.comparison(1, confirmed=False), {**self.comparison(2), "source": "synthetic"}]
        report = build_performance_intelligence(rows)
        self.assertEqual(report["accepted_comparisons"], 0)
        self.assertEqual(report["rejected_comparisons"], 2)
        self.assertEqual(report["groups"], [])

    def test_different_scenes_are_not_mixed(self):
        report = build_performance_intelligence([self.comparison(i) for i in range(3)] + [self.comparison(4, scene="other")])
        self.assertEqual(len(report["groups"]), 2)
        counts = sorted(group["profiles"][0]["sessions"] for group in report["groups"])
        self.assertEqual(counts, [1, 3])

    def test_median_and_spread_are_reported_not_best_score(self):
        rows = [self.comparison(1, fps=40), self.comparison(2, fps=60), self.comparison(3, fps=200)]
        report = build_performance_intelligence(rows)
        maxfps = next(row for row in report["groups"][0]["profiles"] if row["profile"] == "max_fps")
        metric = maxfps["metrics"]["average_fps"]
        self.assertEqual(metric["median"], 65.0)
        self.assertGreater(metric["spread_percent"], 0)
        self.assertIn("No universal winner", report["policy"])

    def test_duplicate_csv_pairs_do_not_inflate_repeated_evidence(self):
        first = self.comparison(1)
        duplicate = {**first, "id": "duplicate-id"}
        report = build_performance_intelligence([first, duplicate, self.comparison(2), self.comparison(3)])
        self.assertEqual(report["accepted_comparisons"], 3)
        self.assertEqual(report["rejected_comparisons"], 1)

    def test_same_csv_cannot_be_compared_against_itself(self):
        row = self.comparison(1)
        row["after_csv_sha256"] = row["before_csv_sha256"]
        report = build_performance_intelligence([row])
        self.assertEqual(report["accepted_comparisons"], 0)

    def test_invalid_minimum_sessions_rejected(self):
        with self.assertRaises(ValueError):
            build_performance_intelligence([], min_sessions=1)

    def test_missing_metrics_remain_unavailable(self):
        row = self.comparison(1)
        row["measurements"]["one_percent_low_fps"] = {"before": None, "after": None}
        report = build_performance_intelligence([row])
        maxfps = next(item for item in report["groups"][0]["profiles"] if item["profile"] == "max_fps")
        self.assertIsNone(maxfps["metrics"]["one_percent_low_fps"]["median"])

    def test_guidance_marks_consistent_repeated_observations_without_declaring_winner(self):
        report = build_performance_intelligence([self.comparison(i, fps=60 + (i % 2)) for i in range(3)])
        profiles = {row["profile"]: row for row in report["groups"][0]["profiles"]}
        self.assertEqual(profiles["balanced"]["guidance"], "repeatable_observation")
        self.assertIn("no demuestra superioridad", profiles["balanced"]["guidance_reason"])
        self.assertIn("no ordena perfiles", report["guidance_policy"])

    def test_guidance_flags_high_variability(self):
        report = build_performance_intelligence([
            self.comparison(1, fps=30), self.comparison(2, fps=60), self.comparison(3, fps=120)
        ])
        maxfps = next(row for row in report["groups"][0]["profiles"] if row["profile"] == "max_fps")
        self.assertEqual(maxfps["guidance"], "high_variability")

    def test_guidance_requires_repeated_core_fps_metrics(self):
        report = build_performance_intelligence([self.comparison(1)])
        self.assertEqual(report["groups"][0]["profiles"][0]["guidance"], "insufficient_data")

    def test_rejects_none_context_fields_and_negative_metrics(self):
        bad_ctx = self.comparison(1)
        bad_ctx["context"] = {"game": None, "scene": "Lobby", "resolution": "1280x720", "display_hz": "60"}
        bad_prof = self.comparison(2)
        bad_prof["before_profile"] = None
        neg_metric = self.comparison(3, fps=-10.0)
        neg_metric["measurements"] = {"average_fps": {"before": -10.0, "after": -5.0}}
        report = build_performance_intelligence([bad_ctx, bad_prof, neg_metric])
        self.assertEqual(report["accepted_comparisons"], 0)
        self.assertEqual(report["rejected_comparisons"], 3)
        self.assertEqual(report["groups"], [])


if __name__ == "__main__":
    unittest.main()
