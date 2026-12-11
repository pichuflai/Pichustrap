import tempfile
import unittest
from pathlib import Path

from s4mi_fflags.services.benchmark_center import BenchmarkHistory, compare_benchmark_results, run_benchmarks


class BenchmarkCenterTests(unittest.TestCase):
    def test_runs_bounded_cpu_memory_and_disk_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_benchmarks(
                cpu_iterations=10_000, cpu_runs=1,
                memory_bytes=1024 * 1024, disk_bytes=1024 * 1024,
                temp_directory=directory,
            )
            self.assertEqual(result["method"], "synthetic-local-v1")
            self.assertEqual(result["cpu"]["iterations"], 10_000)
            self.assertGreater(result["cpu"]["median_seconds"], 0)
            self.assertEqual(result["memory"]["bytes_touched"], 1024 * 1024)
            self.assertEqual(result["disk"]["bytes_written"], 1024 * 1024)
            self.assertEqual(result["disk"]["bytes_read"], 1024 * 1024)
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertTrue(any("not Roblox FPS" in note for note in result["notes"]))

    def test_rejects_unbounded_resource_requests(self):
        with self.assertRaises(ValueError):
            run_benchmarks(cpu_iterations=2_000_001)
        with self.assertRaises(ValueError):
            run_benchmarks(cpu_runs=6)
        with self.assertRaises(ValueError):
            run_benchmarks(memory_bytes=128 * 1024 * 1024)
        with self.assertRaises(ValueError):
            run_benchmarks(disk_bytes=128 * 1024 * 1024)

    def test_comparison_only_compares_identical_workloads_and_marks_improvement(self):
        before = {
            "method": "synthetic-local-v1",
            "cpu": {"iterations": 10000, "runs": 3, "median_seconds": 2.0},
            "memory": {"bytes_touched": 1024 * 1024, "mib_per_second": 100.0},
            "disk": {"bytes_written": 1024 * 1024, "write_mib_per_second": 50.0},
        }
        after = {
            "method": "synthetic-local-v1",
            "cpu": {"iterations": 10000, "runs": 3, "median_seconds": 1.8},
            "memory": {"bytes_touched": 1024 * 1024, "mib_per_second": 110.0},
            "disk": {"bytes_written": 1024 * 1024, "write_mib_per_second": 45.0},
        }
        result = compare_benchmark_results(before, after)
        self.assertTrue(result["comparable"])
        self.assertEqual(result["metrics"]["cpu"]["status"], "improved")
        self.assertEqual(result["metrics"]["memory"]["status"], "improved")
        self.assertEqual(result["metrics"]["disk"]["status"], "regressed")
        self.assertIn("no representa FPS", result["policy"])

    def test_comparison_rejects_different_workloads(self):
        before = {"method": "synthetic-local-v1", "cpu": {"iterations": 10000, "runs": 3},
                  "memory": {"bytes_touched": 1024 * 1024}, "disk": {"bytes_written": 1024 * 1024}}
        after = {"method": "synthetic-local-v1", "cpu": {"iterations": 20000, "runs": 3},
                 "memory": {"bytes_touched": 1024 * 1024}, "disk": {"bytes_written": 1024 * 1024}}
        result = compare_benchmark_results(before, after)
        self.assertFalse(result["comparable"])
        self.assertIn("cpu.iterations", result["reason"])
        self.assertEqual(result["metrics"], {})

    def test_history_persists_and_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            history = BenchmarkHistory(Path(directory) / "history.json")
            for index in range(105):
                history.add({"timestamp": str(index)})
            self.assertEqual([item["timestamp"] for item in history.recent(2)], ["104", "103"])
            self.assertEqual(len(history.recent(100)), 100)


if __name__ == "__main__":
    unittest.main()
