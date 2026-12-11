import unittest
from s4mi_fflags.services.performance_coach import build_performance_coach


class PerformanceCoachTests(unittest.TestCase):
    def report(self, **changes):
        value = {
            "method": "imported-csv-samples-v1", "source_file": "game.csv",
            "sample_count": 2000, "average_fps": 100.0,
            "one_percent_low_fps": 40.0, "p95_frametime_ms": 12.0,
            "p99_frametime_ms": 30.0,
        }
        value.update(changes)
        return value

    def test_flags_large_average_to_one_percent_low_gap(self):
        result = build_performance_coach(self.report())
        consistency = next(x for x in result["findings"] if x["area"] == "Consistencia de FPS")
        self.assertEqual(consistency["severity"], "high")
        self.assertIn("40.0 FPS", consistency["evidence"])

    def test_does_not_invent_one_percent_low(self):
        result = build_performance_coach(self.report(one_percent_low_fps=None,
            one_percent_low_method="no calculado: se requieren 1.000 muestras", sample_count=300))
        consistency = next(x for x in result["findings"] if x["area"] == "Consistencia de FPS")
        self.assertEqual(consistency["severity"], "unknown")

    def test_detects_frametime_tail_spikes(self):
        result = build_performance_coach(self.report())
        spikes = next(x for x in result["findings"] if x["area"] == "Picos de frametime")
        self.assertEqual(spikes["severity"], "high")

    def test_includes_low_memory_as_correlated_evidence_not_causation(self):
        result = build_performance_coach(self.report(), {"ram_total_mb": 8000, "ram_available_mb": 500})
        memory = next(x for x in result["findings"] if x["area"] == "Presión de memoria del sistema")
        self.assertIn("no prueba", memory["recommendation"])

    def test_rejects_synthetic_benchmark_or_untrusted_shape(self):
        with self.assertRaises(ValueError):
            build_performance_coach({"method": "synthetic-local-v1", "average_fps": 999})

    def test_never_claims_or_applies_optimizations(self):
        result = build_performance_coach(self.report())
        self.assertIn("No aplica perfiles", result["policy"])


if __name__ == "__main__":
    unittest.main()
