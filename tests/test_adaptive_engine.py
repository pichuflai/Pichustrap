import copy
import unittest
from s4mi_fflags.services.adaptive_engine import build_adaptive_plan
from s4mi_fflags.services.performance_intelligence import build_performance_intelligence


class AdaptiveEngineTests(unittest.TestCase):
    def setUp(self):
        self.hardware = {"constraints": ["RAM limitada"]}
        self.baseline = {"hardware_tier": "entry", "confidence": "medium", "recommended_profile": "low"}
        self.valid_context = {"game": "Roblox", "scene": "Lobby", "resolution": "1280x720", "display_hz": "60"}

    def test_low_end_fps_goal_starts_with_low_not_aggressive(self):
        plan = build_adaptive_plan(self.hardware, self.baseline, goal="fps")
        self.assertEqual(plan["candidate_profiles"][0], "low")
        self.assertFalse(plan["automatic_changes"])

    def test_unknown_hardware_uses_balanced_first(self):
        plan = build_adaptive_plan({}, {"hardware_tier": "unknown", "confidence": "low", "recommended_profile": "low"})
        self.assertEqual(plan["candidate_profiles"][0], "balanced")

    def test_goal_order_is_explicit(self):
        stability = build_adaptive_plan({}, {"hardware_tier": "capable", "confidence": "high", "recommended_profile": "balanced"}, goal="stability")
        quality = build_adaptive_plan({}, {"hardware_tier": "capable", "confidence": "high", "recommended_profile": "balanced"}, goal="quality")
        self.assertEqual(stability["candidate_profiles"][0], "balanced")
        self.assertEqual(quality["goal"], "quality")

    def test_exact_context_evidence_only(self):
        report = {"groups": [{"context": {"game": "Roblox", "scene": "Lobby", "resolution": "1280x720", "display_hz": "60"},
                              "profiles": [{"profile": "low", "sessions": 3, "confidence": "preliminary_repeated_evidence", "metrics": {}}]}]}
        context = {"game": "roblox", "scene": "lobby", "resolution": "1280x720", "display_hz": "60"}
        plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=context)
        self.assertEqual(plan["measured_evidence"]["status"], "exact_context_only")
        context["resolution"] = "1920x1080"
        other = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=context)
        self.assertEqual(other["measured_evidence"]["status"], "not_available")

    def test_exact_valid_context_normalizes_whitespace_and_preserves_valid_metrics(self):
        report = {
            "groups": [{
                "context": {"game": "  Roblox  ", "scene": "Main   Lobby", "resolution": "1280x720", "display_hz": 60, "extra": "ignored"},
                "profiles": [{
                    "profile": "low",
                    "sessions": 4,
                    "confidence": "preliminary_repeated_evidence",
                    "metrics": {
                        "average_fps": {"label": "FPS promedio", "median": 72.5, "samples": 4, "spread_percent": 5.2, "direction": "higher"},
                        "one_percent_low_fps": {"label": "1% low", "median": None, "samples": 0, "spread_percent": None, "direction": "higher"},
                    },
                    "extra_row_field": "ignored",
                }],
            }]
        }
        context = {"game": "roblox", "scene": "main lobby", "resolution": "1280x720", "display_hz": "60"}
        plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=context)
        evidence = plan["measured_evidence"]
        self.assertEqual(evidence["status"], "exact_context_only")
        self.assertEqual(evidence["context"], {"game": "Roblox", "scene": "Main Lobby", "resolution": "1280x720", "display_hz": "60"})
        self.assertEqual(len(evidence["profiles"]), 1)
        self.assertEqual(evidence["profiles"][0]["metrics"]["average_fps"]["median"], 72.5)
        self.assertIsNone(evidence["profiles"][0]["metrics"]["one_percent_low_fps"]["median"])
        self.assertNotIn("extra_row_field", evidence["profiles"][0])

    def test_malformed_groups_are_ignored_safely(self):
        for bad_groups in (None, "groups", 123, {"context": self.valid_context}):
            report = {"groups": bad_groups}
            plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=self.valid_context)
            self.assertEqual(plan["measured_evidence"], {"status": "not_available", "context": None, "profiles": []})

        mixed_report = {
            "groups": [
                None,
                "not-a-dict",
                42,
                ["list"],
                {"context": "not-a-dict", "profiles": []},
                {"context": self.valid_context, "profiles": "not-a-list"},
                {"context": self.valid_context, "profiles": None},
                {"context": self.valid_context, "profiles": [
                    {"profile": "balanced", "sessions": 3, "confidence": "preliminary_repeated_evidence", "metrics": {}}
                ]},
            ]
        }
        plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=mixed_report, context=self.valid_context)
        self.assertEqual(plan["measured_evidence"]["status"], "exact_context_only")
        self.assertEqual(len(plan["measured_evidence"]["profiles"]), 1)
        self.assertEqual(plan["measured_evidence"]["profiles"][0]["profile"], "balanced")

    def test_malformed_profiles_are_ignored(self):
        report = {
            "groups": [{
                "context": self.valid_context,
                "profiles": [
                    None,
                    "low",
                    123,
                    [],
                    {"profile": "", "sessions": 3, "confidence": "preliminary_repeated_evidence", "metrics": {}},
                    {"profile": 99, "sessions": 3, "confidence": "preliminary_repeated_evidence", "metrics": {}},
                    {"profile": "low", "sessions": "3", "confidence": "preliminary_repeated_evidence", "metrics": {}},
                    {"profile": "low", "sessions": True, "confidence": "preliminary_repeated_evidence", "metrics": {}},
                    {"profile": "low", "sessions": -1, "confidence": "preliminary_repeated_evidence", "metrics": {}},
                    {"profile": "low", "sessions": 3.5, "confidence": "preliminary_repeated_evidence", "metrics": {}},
                    {"profile": "low", "sessions": 3, "confidence": None, "metrics": {}},
                    {"profile": "low", "sessions": 3, "confidence": "   ", "metrics": {}},
                    {"profile": "low", "sessions": 3, "confidence": "preliminary_repeated_evidence", "metrics": {}},
                ],
            }]
        }
        plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=self.valid_context)
        self.assertEqual(plan["measured_evidence"]["status"], "exact_context_only")
        self.assertEqual(len(plan["measured_evidence"]["profiles"]), 1)
        self.assertEqual(plan["measured_evidence"]["profiles"][0]["profile"], "low")

    def test_incorrect_metrics_are_sanitized_without_crashing(self):
        report = {
            "groups": [{
                "context": self.valid_context,
                "profiles": [
                    {
                        "profile": "balanced",
                        "sessions": 3,
                        "confidence": "preliminary_repeated_evidence",
                        "metrics": "not-a-dict",
                    },
                    {
                        "profile": "low",
                        "sessions": 3,
                        "confidence": "preliminary_repeated_evidence",
                        "metrics": {
                            "": {"median": 50.0, "samples": 3},
                            "not_a_dict": "invalid",
                            "nan_fps": {"median": float("nan"), "samples": 3},
                            "inf_fps": {"median": float("inf"), "samples": 3},
                            "bool_fps": {"median": True, "samples": 3},
                            "neg_fps": {"median": -10, "samples": 3},
                            "str_fps": {"median": "60 fps", "samples": 3},
                            "bad_samples": {"median": 60.0, "samples": "3"},
                            "bool_samples": {"median": 60.0, "samples": False},
                            "neg_samples": {"median": 60.0, "samples": -1},
                            "bad_spread": {"median": 60.0, "samples": 3, "spread_percent": "high"},
                            "bad_direction": {"median": 60.0, "samples": 3, "direction": "sideways"},
                            "bad_label": {"label": 123, "median": 60.0, "samples": 3},
                            "unknown_only": {"foo": "bar"},
                            "average_fps": {"label": "FPS promedio", "median": 64.0, "samples": 3, "spread_percent": 4.0, "direction": "higher"},
                        },
                    },
                ],
            }]
        }
        plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=self.valid_context)
        profiles = plan["measured_evidence"]["profiles"]
        self.assertEqual(len(profiles), 2)
        self.assertEqual(profiles[0]["metrics"], {})
        self.assertEqual(list(profiles[1]["metrics"].keys()), ["average_fps"])
        self.assertEqual(profiles[1]["metrics"]["average_fps"]["median"], 64.0)

    def test_unhashable_metric_directions_and_extreme_numbers_are_ignored(self):
        huge_integer = 10 ** 10000
        report = {
            "groups": [{
                "context": self.valid_context,
                "profiles": [{
                    "profile": "low",
                    "sessions": 3,
                    "confidence": "preliminary_repeated_evidence",
                    "metrics": {
                        "list_direction": {"median": 60.0, "samples": 3, "direction": ["higher"]},
                        "dict_direction": {"median": 60.0, "samples": 3, "direction": {"value": "higher"}},
                        "huge_median": {"median": huge_integer, "samples": 3},
                        "huge_spread": {"median": 60.0, "samples": 3, "spread_percent": huge_integer},
                        "average_fps": {"median": 60.0, "samples": 3, "direction": "higher"},
                    },
                }],
            }]
        }
        plan = build_adaptive_plan(
            self.hardware, self.baseline, performance_report=report, context=self.valid_context
        )
        metrics = plan["measured_evidence"]["profiles"][0]["metrics"]
        self.assertEqual(list(metrics), ["average_fps"])
        self.assertEqual(metrics["average_fps"]["median"], 60.0)

        invalid_context = dict(self.valid_context)
        invalid_context["display_hz"] = huge_integer
        plan = build_adaptive_plan(
            self.hardware,
            self.baseline,
            performance_report={"groups": [{"context": self.valid_context, "profiles": []}]},
            context=invalid_context,
        )
        self.assertEqual(
            plan["measured_evidence"],
            {"status": "not_available", "context": None, "profiles": []},
        )

    def test_incomplete_or_invalid_contexts_do_not_match(self):
        report = {
            "groups": [
                {"context": {"game": "Roblox", "scene": "Lobby", "resolution": "1280x720"}, "profiles": []},
                {"context": {"game": None, "scene": "Lobby", "resolution": "1280x720", "display_hz": "60"}, "profiles": []},
                {"context": {"game": "Roblox", "scene": "   ", "resolution": "1280x720", "display_hz": "60"}, "profiles": []},
                {"context": {"game": "Roblox", "scene": "Lobby", "resolution": ["1280x720"], "display_hz": "60"}, "profiles": []},
                {"context": {"game": "Roblox", "scene": "Lobby", "resolution": "1280x720", "display_hz": True}, "profiles": []},
                {"context": {"game": "Roblox", "scene": "Lobby", "resolution": "1280x720", "display_hz": 0}, "profiles": []},
            ]
        }
        for query_ctx in (
            {"game": "None", "scene": "Lobby", "resolution": "1280x720", "display_hz": "60"},
            {"game": "Roblox", "scene": "Lobby", "resolution": "1280x720"},
            {"game": "Roblox", "scene": "", "resolution": "1280x720", "display_hz": "60"},
            {"game": None, "scene": "Lobby", "resolution": "1280x720", "display_hz": "60"},
            self.valid_context,
        ):
            plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=query_ctx)
            self.assertEqual(plan["measured_evidence"], {"status": "not_available", "context": None, "profiles": []})

    def test_mismatched_contexts_return_not_available(self):
        report = {
            "groups": [{
                "context": self.valid_context,
                "profiles": [{"profile": "low", "sessions": 3, "confidence": "preliminary_repeated_evidence", "metrics": {}}],
            }]
        }
        for key, value in (("game", "Other"), ("scene", "Arena"), ("resolution", "1920x1080"), ("display_hz", "144")):
            ctx = dict(self.valid_context)
            ctx[key] = value
            plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=ctx)
            self.assertEqual(plan["measured_evidence"], {"status": "not_available", "context": None, "profiles": []})

    def test_empty_lists_and_unexpected_top_level_data(self):
        for bad_report in (None, [], "invalid", 123, {}, {"groups": []}):
            plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=bad_report, context=self.valid_context)
            self.assertEqual(plan["measured_evidence"], {"status": "not_available", "context": None, "profiles": []})

        for bad_context in (None, [], "Roblox", 60):
            report = {"groups": [{"context": self.valid_context, "profiles": []}]}
            plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=report, context=bad_context)
            self.assertEqual(plan["measured_evidence"], {"status": "not_available", "context": None, "profiles": []})

        empty_profiles_report = {"groups": [{"context": self.valid_context, "profiles": []}]}
        plan = build_adaptive_plan(self.hardware, self.baseline, performance_report=empty_profiles_report, context=self.valid_context)
        self.assertEqual(plan["measured_evidence"]["status"], "exact_context_only")
        self.assertEqual(plan["measured_evidence"]["profiles"], [])

    def test_imported_metrics_do_not_alter_hardware_recommendations(self):
        baseline_plan = build_adaptive_plan(self.hardware, self.baseline, goal="fps")
        comparisons = [
            {
                "id": f"cmp-{i}",
                "source": "imported-csv-samples-v1",
                "conditions_confirmed": True,
                "before_profile": "low",
                "after_profile": "max_fps_extreme",
                "context": self.valid_context,
                "before_csv_sha256": f"{i:064x}",
                "after_csv_sha256": f"{i + 100:064x}",
                "measurements": {
                    "average_fps": {"before": 30.0, "after": 240.0},
                    "one_percent_low_fps": {"before": 20.0, "after": 180.0},
                },
            }
            for i in range(1, 4)
        ]
        report = build_performance_intelligence(comparisons)
        with_report = build_adaptive_plan(
            self.hardware, self.baseline, goal="fps", performance_report=report, context=self.valid_context
        )
        malformed_report = {
            "groups": [{
                "context": self.valid_context,
                "profiles": "corrupt",
            }]
        }
        with_malformed = build_adaptive_plan(
            self.hardware, self.baseline, goal="fps", performance_report=malformed_report, context=self.valid_context
        )
        for key in ("hardware_tier", "confidence", "baseline_profile", "candidate_profiles", "rationale", "hardware_constraints", "automatic_changes"):
            self.assertEqual(with_report[key], baseline_plan[key])
            self.assertEqual(with_malformed[key], baseline_plan[key])
        self.assertEqual(with_report["measured_evidence"]["status"], "exact_context_only")
        self.assertEqual(with_malformed["measured_evidence"]["status"], "not_available")

    def test_original_input_data_is_preserved_without_mutation(self):
        report = {
            "groups": [{
                "context": dict(self.valid_context),
                "profiles": [{
                    "profile": "low",
                    "sessions": 3,
                    "confidence": "preliminary_repeated_evidence",
                    "metrics": {
                        "average_fps": {"label": "FPS promedio", "median": 60.0, "samples": 3, "spread_percent": 2.0, "direction": "higher"}
                    },
                }],
            }]
        }
        hardware = {"constraints": ["RAM limitada", 123]}
        baseline = dict(self.baseline)
        context = dict(self.valid_context)

        report_snapshot = copy.deepcopy(report)
        hardware_snapshot = copy.deepcopy(hardware)
        baseline_snapshot = copy.deepcopy(baseline)
        context_snapshot = copy.deepcopy(context)

        plan = build_adaptive_plan(hardware, baseline, performance_report=report, context=context)

        self.assertEqual(report, report_snapshot)
        self.assertEqual(hardware, hardware_snapshot)
        self.assertEqual(baseline, baseline_snapshot)
        self.assertEqual(context, context_snapshot)

        plan["measured_evidence"]["context"]["game"] = "Tampered"
        plan["measured_evidence"]["profiles"][0]["metrics"]["average_fps"]["median"] = 999.0
        plan["hardware_constraints"].append("Tampered")
        self.assertEqual(report, report_snapshot)
        self.assertEqual(hardware, hardware_snapshot)

    def test_rejects_invalid_goal(self):
        with self.assertRaises(ValueError):
            build_adaptive_plan(self.hardware, self.baseline, goal="overclock")

    def test_rejects_non_objects(self):
        with self.assertRaises(ValueError):
            build_adaptive_plan([], self.baseline)


if __name__ == "__main__":
    unittest.main()
