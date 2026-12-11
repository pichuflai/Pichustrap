"""Contract tests for first-use GUI page construction."""
import unittest

from s4mi_fflags.gui import App, NAV


class LazyPagesTests(unittest.TestCase):
    def test_only_dashboard_is_built_during_page_registration(self):
        app = App.__new__(App)
        app.pages = {}
        app._new_page = lambda name: name
        built = []
        app._build_dashboard = lambda body: built.append(("Dashboard", body))
        for _name, _glyph in NAV:
            if _name == "Dashboard":
                continue
            setattr(app, {
                "Performance": "_build_performance",
                "FFlags Studio": "_build_fflags",
                "Performance Extras": "_build_extras",
                "Texture Lab": "_build_texture",
                "Theme Studio": "_build_theme_studio",
                "Mod Manager": "_build_mod_manager",
                "System Monitor": "_build_monitor",
                "Session Tracker": "_build_session_tracker",
                "Network Analyzer": "_build_network_analyzer",
                "Benchmark Center": "_build_benchmark_center",
                "Backup Manager": "_build_backups",
                "Hardware Advisor": "_build_advisor",
                "Smart Optimizer": "_build_smart_optimizer",
                "Crash Analyzer": "_build_crash_analyzer",
                "Sober Doctor": "_build_sober_doctor",
                "Game Center": "_build_game_center",
                "Update Center": "_build_update_center",
            }[_name], lambda body, name=_name: built.append((name, body)))
        app._build_pages()
        self.assertEqual([name for name, _ in built], ["Dashboard"])
        self.assertEqual(set(app.page_builders), {name for name, _ in NAV} - {"Dashboard"})
        self.assertEqual(app._built_pages, {"Dashboard"})

    def test_page_builder_registry_covers_all_navigation_entries(self):
        self.assertEqual(len(NAV), 18)
        self.assertEqual(len({name for name, _ in NAV}), 18)


if __name__ == "__main__":
    unittest.main()
