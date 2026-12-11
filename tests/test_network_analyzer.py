import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from s4mi_fflags.services.network_analyzer import NetworkHistory, run_probe, validate_target


class NetworkAnalyzerTests(unittest.TestCase):
    def test_rejects_option_injection_and_invalid_host(self):
        for value in ("-c", "", "bad host", "host;rm -rf /", "bad..host", "-bad.example"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_target(value)

    def test_accepts_ipv4_ipv6_and_dns_names(self):
        self.assertEqual(validate_target("192.0.2.1"), "192.0.2.1")
        self.assertEqual(validate_target("2001:db8::1"), "2001:db8::1")
        self.assertEqual(validate_target("example.com"), "example.com")

    @patch("s4mi_fflags.services.network_analyzer.subprocess.run")
    def test_parses_icmp_statistics(self, run):
        run.return_value = SimpleNamespace(
            stdout="4 packets transmitted, 3 received, 25% packet loss, time 3000ms\nrtt min/avg/max/mdev = 10.1/20.2/30.3/4.0 ms",
            stderr="", returncode=1,
        )
        result = run_probe("example.com", ping_executable="/usr/bin/ping")
        self.assertEqual(result["status"], "online")
        self.assertEqual(result["packet_loss_percent"], 25.0)
        self.assertEqual(result["avg_ms"], 20.2)
        self.assertIn("no representa", result["message"])
        args = run.call_args.args[0]
        self.assertEqual(args[:6], ["/usr/bin/ping", "-n", "-c", "4", "-W", "2"])

    @patch("s4mi_fflags.services.network_analyzer.subprocess.run")
    def test_no_replies_is_offline_without_fake_latency(self, run):
        run.return_value = SimpleNamespace(stdout="4 packets transmitted, 0 received, 100% packet loss", stderr="", returncode=1)
        result = run_probe("192.0.2.1", ping_executable="/usr/bin/ping")
        self.assertEqual(result["status"], "offline")
        self.assertEqual(result["packet_loss_percent"], 100.0)
        self.assertIsNone(result["avg_ms"])

    @patch("s4mi_fflags.services.network_analyzer.shutil.which", return_value=None)
    def test_missing_ping_is_unavailable_not_fake_online(self, _which):
        result = run_probe("example.com")
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["packet_loss_percent"])

    def test_history_persists_and_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            history = NetworkHistory(Path(directory) / "history.json")
            for index in range(205):
                history.add({"target": f"host-{index}"})
            recent = history.recent(3)
            self.assertEqual([item["target"] for item in recent], ["host-204", "host-203", "host-202"])
            self.assertEqual(len(history.recent(200)), 200)

    def test_count_and_timeout_are_bounded(self):
        with self.assertRaises(ValueError):
            run_probe("example.com", count=100, ping_executable="ping")
        with self.assertRaises(ValueError):
            run_probe("example.com", timeout=0, ping_executable="ping")


if __name__ == "__main__":
    unittest.main()
