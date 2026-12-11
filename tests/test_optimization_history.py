import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from s4mi_fflags.core import create_backup
from s4mi_fflags.services.optimization_history import OptimizationHistory, MAX_EVENTS


class OptimizationHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.history_path = self.root / "state" / "history.json"
        self.config_path = self.root / "config.json"
        self.config_path.write_text(json.dumps({"fflags": {"OldFlag": True}}), encoding="utf-8")
        self.history = OptimizationHistory(self.history_path)

    def tearDown(self):
        self.temp.cleanup()

    def record(self, backup=None, profile_id="max_fps"):
        return self.history.record_apply(
            {"id": profile_id, "label": "MAX FPS"},
            {"fflags": {"OldFlag": True}, "graphics_optimization_mode": "balanced"},
            {"fflags": {"NewFlag": True}, "graphics_optimization_mode": "performance"}, backup, self.config_path, "5.0.0-dev.29")

    def test_records_before_after_hashes_and_restrictive_permissions(self):
        event = self.record()
        self.assertEqual(event["before"]["fflags"], {"OldFlag": True})
        self.assertEqual(event["after"]["fflags"], {"NewFlag": True})
        self.assertEqual(event["before"]["settings"]["graphics_optimization_mode"], "balanced")
        self.assertEqual(event["after"]["settings"]["graphics_optimization_mode"], "performance")
        self.assertEqual(len(event["before_sha256"]), 64)
        self.assertEqual(stat.S_IMODE(self.history_path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.history_path.parent.stat().st_mode), 0o700)

    def test_caps_history_at_one_hundred_events(self):
        for index in range(MAX_EVENTS + 7):
            self.record(profile_id=f"profile-{index}")
        events = self.history.recent()
        self.assertEqual(len(events), MAX_EVENTS)
        self.assertEqual(events[0]["profile_id"], f"profile-{MAX_EVENTS + 6}")

    def test_malformed_json_is_rejected(self):
        self.history_path.parent.mkdir(parents=True)
        self.history_path.write_text('{"schema": 1, "events": [', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.history.recent()

    def test_symlink_is_rejected(self):
        target = self.root / "target.json"
        target.write_text('{"schema":1,"events":[],"comparisons":[]}', encoding="utf-8")
        self.history_path.parent.mkdir(parents=True)
        self.history_path.symlink_to(target)
        with self.assertRaises(ValueError):
            self.history.recent()

    def test_hardlink_is_rejected(self):
        self.record()
        second = self.root / "hardlink.json"
        os.link(self.history_path, second)
        with self.assertRaises(ValueError):
            self.history.recent()

    def test_invalid_schema_and_oversize_are_rejected(self):
        self.history_path.parent.mkdir(parents=True)
        self.history_path.write_text('{"schema":2,"events":[]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.history.recent()
        self.history_path.write_bytes(b" " * (2 * 1024 * 1024 + 1))
        with self.assertRaises(ValueError):
            self.history.recent()

    def test_rollback_refuses_event_without_backup(self):
        event = self.record()
        with self.assertRaises(ValueError):
            self.history.validate_rollback_backup(event["id"], self.config_path)

    def test_rollback_returns_only_verified_managed_backup(self):
        backup = create_backup(self.config_path)
        event = self.record(backup)
        resolved = self.history.validate_rollback_backup(event["id"], self.config_path)
        self.assertEqual(resolved, backup)

    def test_missing_or_corrupt_backup_is_rejected(self):
        backup = create_backup(self.config_path)
        event = self.record(backup)
        backup.write_text("not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.history.validate_rollback_backup(event["id"], self.config_path)

    def test_backup_outside_managed_directory_is_rejected(self):
        outside = self.root / "outside.json"
        outside.write_text('{"fflags":{}}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.record(outside)

    def test_comparison_only_accepts_known_verdict_and_stores_measured_source(self):
        result = {"verdict": "worse_in_measured_metrics", "before_profile": "balanced",
                  "after_profile": "max_fps", "conditions_confirmed": True,
                  "comparisons": [{"metric": "average_fps", "delta": -4.2, "interpretation": "regressed"}]}
        item = self.history.record_comparison(result)
        self.assertEqual(item["source"], "imported-csv-samples-v1")
        self.assertEqual(item["verdict"], "worse_in_measured_metrics")
        with self.assertRaises(ValueError):
            self.history.record_comparison({"verdict": "guessed"})

    def test_comparison_persists_context_and_metric_measurements_for_intelligence(self):
        result = {"verdict": "better_in_measured_metrics", "before_profile": "balanced",
                  "after_profile": "max_fps", "conditions_confirmed": True,
                  "context": {"game": "Roblox", "scene": "map A", "resolution": "1280x720", "display_hz": "60"},
                  "before_samples": 1500, "after_samples": 1600,
                  "before_source_sha256": "a" * 64, "after_source_sha256": "b" * 64,
                  "comparisons": [{"metric": "average_fps", "before": 40.0, "after": 50.0,
                                   "delta": 10.0, "interpretation": "improved"}]}
        item = self.history.record_comparison(result)
        self.assertEqual(item["context"]["scene"], "map A")
        self.assertEqual(item["measurements"]["average_fps"], {"before": 40.0, "after": 50.0})
        self.assertEqual(item["before_samples"], 1500)
        self.assertEqual(item["before_csv_sha256"], "a" * 64)

    def test_measured_comparison_links_matching_profile_events_and_flags_regression(self):
        self.record(profile_id="balanced")
        self.record(profile_id="max_fps")
        result = {"verdict": "worse_in_measured_metrics", "before_profile": "balanced",
                  "after_profile": "max_fps", "conditions_confirmed": True,
                  "comparisons": [{"metric": "p99_frametime_ms", "delta": 8.0, "interpretation": "regressed"}]}
        item = self.history.record_comparison(result)
        self.assertEqual(len(item["related_event_ids"]), 2)
        self.assertEqual(len(self.history.regressions()), 1)

    def test_json_and_csv_exports(self):
        self.record()
        json_path, csv_path = self.root / "out.json", self.root / "out.csv"
        self.history.export_json(json_path)
        self.history.export_csv(csv_path)
        self.assertEqual(json.loads(json_path.read_text())["schema"], 1)
        self.assertIn("profile_id", csv_path.read_text())

    def test_export_refuses_symlink_destination(self):
        self.record()
        target = self.root / "target"
        target.write_text("safe", encoding="utf-8")
        link = self.root / "link"
        link.symlink_to(target)
        with self.assertRaises(ValueError):
            self.history.export_json(link)

    def test_no_raw_config_path_is_stored(self):
        event = self.record()
        serialized = json.dumps(event)
        self.assertNotIn(str(self.config_path), serialized)


if __name__ == "__main__":
    unittest.main()
