import csv
import tempfile
import unittest
from pathlib import Path

from s4mi_fflags.services.fps_analyzer import analyze_fps_csv


class FPSAnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_csv(self, name, rows, headers):
        path = self.root / name
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_analyzes_fps_and_frametime_samples(self):
        path = self.write_csv("mangohud.csv", [
            {"fps": 100, "frametime": 10},
            {"fps": 80, "frametime": 12.5},
            {"fps": 40, "frametime": 25},
            {"fps": 120, "frametime": 8.333},
        ], ["fps", "frametime"])
        result = analyze_fps_csv(path)
        self.assertEqual(result["sample_count"], 4)
        self.assertEqual(result["average_fps"], 85.0)
        self.assertEqual(result["minimum_fps"], 40.0)
        self.assertIsNone(result["one_percent_low_fps"])
        self.assertIn("al menos 1000 muestras", result["one_percent_low_method"])
        self.assertEqual(result["average_frametime_ms"], 13.958)
        self.assertEqual(result["fps_source"], "columna FPS del registro")
        self.assertEqual(len(result["source_sha256"]), 64)
        self.assertTrue(all(ch in "0123456789abcdef" for ch in result["source_sha256"]))

    def test_skips_mangohud_versioned_metadata_preamble(self):
        path = self.root / "versioned.csv"
        path.write_text("MangoHud log\nOS,Linux\nGPU,Example GPU\nfps,frametime,cpu_load\n60,16.667,20\n90,11.111,30\n", encoding="utf-8")
        result = analyze_fps_csv(path)
        self.assertEqual(result["sample_count"], 2)
        self.assertEqual(result["average_fps"], 75.0)

    def test_calculates_one_percent_low_only_with_enough_samples(self):
        rows = [{"fps": 100, "frametime": 10} for _ in range(990)]
        rows.extend({"fps": 40, "frametime": 25} for _ in range(10))
        path = self.write_csv("large-session.csv", rows, ["fps", "frametime"])
        result = analyze_fps_csv(path)
        self.assertEqual(result["sample_count"], 1000)
        self.assertEqual(result["one_percent_low_fps"], 40.0)
        self.assertIn("frametimes más altos", result["one_percent_low_method"])

    def test_derives_fps_from_frametime_when_needed(self):
        path = self.write_csv("frametime.csv", [{"frametime_ms": 10}, {"frametime_ms": 20}], ["frametime_ms"])
        result = analyze_fps_csv(path)
        self.assertEqual(result["average_fps"], 75.0)
        self.assertEqual(result["minimum_fps"], 50.0)
        self.assertEqual(result["fps_source"], "derivado de frametime")

    def test_derives_frametime_from_fps_when_needed(self):
        path = self.write_csv("fps.csv", [{"FPS": 100}, {"FPS": 50}], ["FPS"])
        result = analyze_fps_csv(path)
        self.assertEqual(result["average_fps"], 75.0)
        self.assertEqual(result["average_frametime_ms"], 15.0)
        self.assertEqual(result["frametime_source"], "derivado de FPS")

    def test_rejects_unknown_columns_and_empty_samples(self):
        path = self.write_csv("unknown.csv", [{"gpu": 50}], ["gpu"])
        with self.assertRaisesRegex(ValueError, "No encontré"):
            analyze_fps_csv(path)
        path = self.write_csv("empty.csv", [{"fps": "N/A"}], ["fps"])
        with self.assertRaisesRegex(ValueError, "No hay muestras"):
            analyze_fps_csv(path)

    def test_rejects_oversized_file(self):
        path = self.root / "large.csv"
        path.write_bytes(b"x" * (20 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "límite seguro"):
            analyze_fps_csv(path)

    def test_rejects_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            analyze_fps_csv(self.root / "missing.csv")


if __name__ == "__main__":
    unittest.main()
