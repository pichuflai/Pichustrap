import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from s4mi_fflags.services.session_tracker import SessionTracker


class SessionTrackerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.tracker = SessionTracker(Path(self.temp.name) / "sessions.json")

    def tearDown(self):
        self.temp.cleanup()

    def test_detects_start_and_records_profile_and_resource_snapshot(self):
        start = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        result = self.tracker.update(True, "competitive", {
            "cpu_count": 8, "ram_total_mb": 16000, "ram_available_mb": 9000,
            "gpu": ["GPU 0"],
        }, now=start)
        self.assertIsNotNone(result["active"])
        self.assertEqual(result["active"]["profile"], "competitive")
        self.assertEqual(result["active"]["resources_at_start"]["ram_total_mb"], 16000)

    def test_closes_session_and_persists_duration(self):
        start = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        end = start + timedelta(minutes=17, seconds=12)
        self.tracker.update(True, "low", {"cpu_count": 4}, now=start)
        result = self.tracker.update(False, now=end)
        self.assertIsNone(result["active"])
        self.assertEqual(result["completed_count"], 1)
        self.assertEqual(result["sessions"][0]["duration_seconds"], 1032)
        self.assertEqual(result["sessions"][0]["profile"], "low")
        reopened = SessionTracker(self.tracker.path).get_history()
        self.assertEqual(reopened["total_duration_seconds"], 1032)

    def test_repeated_running_poll_does_not_create_duplicate_sessions(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.tracker.update(True, "balanced", {}, now=now)
        self.tracker.update(True, "visual", {}, now=now + timedelta(minutes=1))
        self.assertEqual(self.tracker.get_history()["session_count"], 1)
        self.assertEqual(self.tracker.get_history()["active"]["profile"], "balanced")

    def test_no_sober_process_does_not_create_history(self):
        result = self.tracker.update(False)
        self.assertEqual(result["session_count"], 0)
        self.assertFalse(self.tracker.path.exists())

    def test_corrupt_history_is_reported(self):
        self.tracker.path.parent.mkdir(parents=True, exist_ok=True)
        self.tracker.path.write_text("{bad", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.tracker.get_history()


if __name__ == "__main__":
    unittest.main()
