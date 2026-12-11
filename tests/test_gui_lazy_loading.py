"""Guard the GUI's deferred service imports against startup regressions."""
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFERRED_MODULES = (
    "performance_coach",
    "runtime_telemetry",
    "profile_laboratory",
    "performance_intelligence",
    "hardware_intelligence",
    "adaptive_engine",
    "smart_optimizer",
    "crash_analyzer",
    "sober_doctor",
    "ecosystem_audit",
    "vsync",
    "game_center",
)


class GuiLazyLoadingTests(unittest.TestCase):
    def test_page_services_are_not_imported_with_gui_module(self):
        names = ",".join(DEFERRED_MODULES)
        script = f'''\
import sys
import s4mi_fflags.gui
prefix = "s4mi_fflags.services."
expected = {DEFERRED_MODULES!r}
loaded = [name for name in expected if prefix + name in sys.modules]
if loaded:
    raise SystemExit("eagerly imported page services: " + ", ".join(loaded))
'''
        result = subprocess.run(
            [sys.executable, "-c", script], cwd=ROOT,
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
