import subprocess
import unittest
from unittest.mock import Mock

from s4mi_fflags.core import APP_ID
from s4mi_fflags.services.launcher import (
    LauncherState, detect_installation, inspect, launch, running_instances, stop,
)


class LauncherTests(unittest.TestCase):
    @staticmethod
    def result(code=0, stdout="", stderr=""):
        return subprocess.CompletedProcess(args=[], returncode=code, stdout=stdout, stderr=stderr)

    def test_detects_user_install_and_version(self):
        def runner(args, **kwargs):
            if "--user" in args:
                return self.result(stdout="Name: Sober\nVersion: 1.2.3\n")
            return self.result(1, stderr="not installed")
        executable, install, message = detect_installation(flatpak_path="/usr/bin/flatpak", runner=runner)
        self.assertEqual(executable, "/usr/bin/flatpak")
        self.assertTrue(install.installed)
        self.assertEqual(install.scope, "user")
        self.assertEqual(install.version, "1.2.3")
        self.assertIsNone(message)

    def test_detects_system_install(self):
        def runner(args, **kwargs):
            return self.result(stdout="Version: 4.5\n") if "--system" in args else self.result(1)
        _, install, _ = detect_installation(flatpak_path="flatpak", runner=runner)
        self.assertEqual(install.scope, "system")

    def test_missing_flatpak_is_not_installed(self):
        _, install, message = detect_installation(flatpak_path="", runner=Mock())
        self.assertFalse(install.installed)
        self.assertIn("Flatpak", message)

    def test_running_instances_only_accepts_sober_pid(self):
        output = f"{APP_ID} 1234\norg.example.Other 5678\n{APP_ID} 1234\n"
        runner = Mock(return_value=self.result(stdout=output))
        self.assertEqual(running_instances(flatpak_path="flatpak", runner=runner), (1234,))

    def test_inspect_reports_running(self):
        calls = []
        def runner(args, **kwargs):
            calls.append(args)
            if "info" in args:
                return self.result(stdout="Version: 1.0") if "--user" in args else self.result(1)
            return self.result(stdout=f"{APP_ID} 777\n")
        snapshot = inspect(flatpak_path="flatpak", runner=runner)
        self.assertEqual(snapshot.state, LauncherState.RUNNING)
        self.assertEqual(snapshot.running_pids, (777,))

    def test_launch_uses_detected_scope_and_detached_process(self):
        def runner(args, **kwargs):
            if "info" in args and "--system" in args:
                return self.result(stdout="Version: 2")
            if "info" in args:
                return self.result(1)
            return self.result(stdout="")
        process = Mock(pid=456)
        popen = Mock(return_value=process)
        self.assertIs(launch(flatpak_path="flatpak", runner=runner, popen=popen), process)
        self.assertEqual(popen.call_args.args[0], ["flatpak", "run", "--system", APP_ID])
        self.assertTrue(popen.call_args.kwargs["start_new_session"])

    def test_launch_prevents_duplicate_instance(self):
        def runner(args, **kwargs):
            if "info" in args:
                return self.result(stdout="Version: 2")
            return self.result(stdout=f"{APP_ID} 99\n")
        with self.assertRaisesRegex(RuntimeError, "ya tiene una instancia"):
            launch(flatpak_path="flatpak", runner=runner, popen=Mock())

    def test_stop_targets_only_sober_flatpak_app(self):
        calls = []
        def runner(args, **kwargs):
            calls.append(args)
            if "info" in args:
                return self.result(stdout="Version: 3")
            if "ps" in args:
                return self.result(stdout=f"{APP_ID} 4321\n")
            if "kill" in args:
                return self.result(stdout="")
            return self.result(1)
        self.assertTrue(stop(flatpak_path="flatpak", runner=runner))
        kill_call = next(call for call in calls if "kill" in call)
        self.assertEqual(kill_call, ["flatpak", "kill", "--user", APP_ID])

    def test_stop_does_not_issue_kill_when_sober_is_not_running(self):
        calls = []
        def runner(args, **kwargs):
            calls.append(args)
            if "info" in args:
                return self.result(stdout="Version: 3")
            return self.result(stdout="")
        self.assertFalse(stop(flatpak_path="flatpak", runner=runner))
        self.assertFalse(any("kill" in call for call in calls))


if __name__ == "__main__":
    unittest.main()
