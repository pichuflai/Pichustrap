import json
import unittest
from unittest.mock import patch
from s4mi_fflags.gui import App


class Value:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value


class FPSLimiterTests(unittest.TestCase):
    def app(self, choice, custom="120"):
        app = App.__new__(App)
        app.fps_limit = Value(choice)
        app.fps_custom = Value(custom)
        return app

    def test_presets_return_integer_targets(self):
        for value in ("30", "60", "90", "120", "144", "165", "240"):
            with self.subTest(value=value):
                self.assertEqual(self.app(value)._fps_flag_value(), int(value))

    def test_custom_target_is_validated(self):
        self.assertEqual(self.app("Personalizado", "137")._fps_flag_value(), 137)
        for invalid in ("abc", "14", "501", ""):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.app("Personalizado", invalid)._fps_flag_value()

    def test_unlimited_returns_none(self):
        self.assertIsNone(self.app("Sin límite")._fps_flag_value())

    def test_missing_config_flag_defaults_to_unlimited(self):
        from s4mi_fflags.gui import _fps_selector_state
        self.assertEqual(_fps_selector_state({}), ("Sin límite", "120"))

    def test_existing_explicit_limit_is_preserved_in_selector(self):
        from s4mi_fflags.gui import _fps_selector_state
        self.assertEqual(
            _fps_selector_state({"DFIntTaskSchedulerTargetFps": 144}),
            ("144", "144"),
        )


    def test_unlimited_selection_does_not_add_flag_when_saving_other_settings(self):
        app = App.__new__(App)
        app.current_page = "Performance"
        app.graphics_mode = Value("balanced")
        app.gamemode = Value(True)
        app.hidpi = Value(False)
        app.opengl = Value(False)
        app.fps_limit = Value("Sin límite")
        app.fps_custom = Value("120")
        with patch("s4mi_fflags.gui.load_config", return_value={"fflags": {"SomeOtherFlag": True}}):
            payload, source = app._configuration_payload()
        self.assertEqual(source, "sober-controls")
        self.assertNotIn("DFIntTaskSchedulerTargetFps", payload["fflags"])
        self.assertTrue(payload["fflags"]["SomeOtherFlag"])

    def test_explicit_fps_selection_is_written_to_configuration_payload(self):
        app = App.__new__(App)
        app.current_page = "Performance"
        app.graphics_mode = Value("balanced")
        app.gamemode = Value(True)
        app.hidpi = Value(False)
        app.opengl = Value(False)
        app.fps_limit = Value("144")
        app.fps_custom = Value("120")
        with patch("s4mi_fflags.gui.load_config", return_value={"fflags": {}}):
            payload, _source = app._configuration_payload()
        self.assertEqual(payload["fflags"]["DFIntTaskSchedulerTargetFps"], 144)

    def test_invalid_existing_limit_is_not_treated_as_an_integer_preset(self):
        from s4mi_fflags.gui import _fps_selector_state
        self.assertEqual(
            _fps_selector_state({"DFIntTaskSchedulerTargetFps": True}),
            ("Sin límite", "120"),
        )


if __name__ == "__main__":
    unittest.main()
