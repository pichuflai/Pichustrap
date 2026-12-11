import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
GUI_PATH = ROOT / "s4mi_fflags" / "gui.py"
SOURCE = GUI_PATH.read_text(encoding="utf-8")


class UIContractTests(unittest.TestCase):
    def test_fixed_navigation_contains_all_current_pages(self):
        expected = [
            "Dashboard", "Performance", "FFlags Studio", "Performance Extras",
            "Texture Lab", "Theme Studio", "Mod Manager", "System Monitor", "Session Tracker", "Network Analyzer", "Benchmark Center", "Backup Manager", "Hardware Advisor", "Smart Optimizer", "Crash Analyzer", "Sober Doctor", "Game Center", "Update Center",
        ]
        for page in expected:
            self.assertIn(f'("{page}"', SOURCE)
        self.assertIn("_build_theme_studio", SOURCE)
        self.assertIn("analyze_fps_csv", SOURCE)
        self.assertIn("_import_fps_log", SOURCE)
        self.assertIn("IMPORTAR CSV DE MANGOHUD", SOURCE)
        self.assertIn("_build_mod_manager", SOURCE)
        self.assertIn("import_package", SOURCE)
        self.assertIn("_apply_texture_preset", SOURCE)

    def test_dashboard_displays_real_cpu_gpu_and_sober_install_metadata(self):
        self.assertIn('("gpu", "GRAPHICS"', SOURCE)
        self.assertIn('("cpu", "CPU LOAD"', SOURCE)
        self.assertIn('cpu_load = ps.get("cpu_usage_percent")', SOURCE)
        self.assertIn('gpu_names = ps.get("gpu") or []', SOURCE)
        self.assertIn('launcher_state.version or "versión N/D"', SOURCE)
        self.assertIn('else "N/D"', SOURCE)

    def test_persistent_actions_are_present(self):
        for action in ("SAVE CONFIGURATION", "SAVE & LAUNCH SOBER", "EXIT"):
            self.assertIn(action, SOURCE)

    def test_launcher_worker_uses_ui_thread_configuration_snapshot(self):
        tree = ast.parse(SOURCE)
        app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App")
        methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
        launch_method = ast.get_source_segment(SOURCE, methods["launch_from_dashboard"])
        self.assertLess(launch_method.index("payload = self._configuration_payload()"), launch_method.index("def action():"))
        self.assertIn("self._persist_configuration_payload(*payload)", launch_method)
        self.assertNotIn("self._persist_configuration()", launch_method)

    def test_periodic_refresh_collects_external_state_off_tk_thread(self):
        tree = ast.parse(SOURCE)
        app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App")
        methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
        refresh = ast.get_source_segment(SOURCE, methods["refresh_all"])
        self.assertIn("threading.Thread", refresh)
        self.assertIn("pichustrap-system-refresh", refresh)
        self.assertIn("self._refresh_queue.put", refresh)
        self.assertIn("def _apply_refresh_data", SOURCE)
        self.assertIn("def _poll_refresh_queue", SOURCE)
        launcher_refresh = ast.get_source_segment(SOURCE, methods["refresh_launcher_status"])
        self.assertIn("self.refresh_all()", launcher_refresh)
        self.assertNotIn("sober_launcher.inspect()", launcher_refresh)

    def test_fflags_editor_warns_for_flags_outside_roblox_allowlist_without_deleting(self):
        self.assertIn("outside_allowlist = sorted(set(flags) - ROBLOX_LOCAL_ALLOWLIST)", SOURCE)
        self.assertIn("no las borrará ni modificará automáticamente", SOURCE)
        self.assertIn("ROBLOX_LOCAL_ALLOWLIST", SOURCE)

    def test_max_fps_apply_does_not_change_vsync_or_backend(self):
        tree = ast.parse(SOURCE)
        app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App")
        methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
        apply_method = ast.get_source_segment(SOURCE, methods["_apply_profile"])
        self.assertIn('preview["profile"].startswith("max_fps")', apply_method)
        self.assertNotIn("disable_sober_vsync()", apply_method)
        self.assertIn("No se modificará VSync", apply_method)


    def test_exit_waits_for_all_background_workers_and_queue_pollers(self):
        tree = ast.parse(SOURCE)
        app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App")
        methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
        exit_source = ast.get_source_segment(SOURCE, methods["exit_app"])
        self.assertIn("_background_operations_in_progress", exit_source)
        self.assertIn("if self._busy or active", exit_source)
        lifecycle = ast.get_source_segment(SOURCE, methods["_background_operations_in_progress"])
        for flag in ("_launcher_busy", "_doctor_busy", "_network_busy", "_benchmark_busy", "_refresh_busy", "_game_center_busy", "_update_busy"):
            self.assertIn(flag, SOURCE)
            self.assertIn("getattr(self, attribute, False)", lifecycle)

    def test_gui_source_compiles_and_exposes_core_workflows(self):
        tree = ast.parse(SOURCE)
        app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App")
        methods = {node.name for node in app.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for method in (
            "_build_dashboard", "_build_performance", "_build_fflags", "_build_extras",
            "_build_texture", "_build_theme_studio", "_build_mod_manager", "_build_benchmark_center", "_run_benchmarks", "_poll_benchmark_queue", "import_mod_zip", "remove_selected_mod", "apply_selected_theme", "_build_monitor", "_build_session_tracker", "_refresh_session_tracker", "_build_backups", "_build_advisor", "_build_smart_optimizer", "_build_crash_analyzer", "_build_sober_doctor", "_build_game_center", "_build_update_center", "refresh_game_center", "check_updates", "download_update",
            "save_configuration", "save_and_launch_sober", "exit_app",
            "save_editor", "validate_editor", "restore_selected", "generate_texture", "choose_texture_output",
        ):
            self.assertIn(method, methods)


if __name__ == "__main__":
    unittest.main()


class Phase4UIContractTests(unittest.TestCase):
    def test_phase4_pages_and_services_are_wired(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        gui = (root / "s4mi_fflags" / "gui.py").read_text()
        self.assertIn('("Smart Optimizer", "ϟ")', gui)
        self.assertIn('("Crash Analyzer", "⚠")', gui)
        self.assertIn('_build_smart_optimizer', gui)
        self.assertIn('_build_crash_analyzer', gui)


class ModCollectionsUIContractTests(unittest.TestCase):
    def test_mod_manager_exposes_local_collection_workflows(self):
        source = Path("s4mi_fflags/gui.py").read_text(encoding="utf-8")
        self.assertIn("SAVE AS COLLECTION", source)
        self.assertIn("VIEW COLLECTIONS", source)
        self.assertIn("def save_selected_mod_collection", source)
        self.assertIn("def view_mod_collections", source)
        self.assertIn("Guardar una colección no instala ni activa mods", source)


class CommunityCatalogUIContractTests(unittest.TestCase):
    def test_mod_manager_exposes_local_catalog_validation_and_browsing(self):
        from pathlib import Path
        source = Path("s4mi_fflags/gui.py").read_text(encoding="utf-8")
        self.assertIn("LOAD COMMUNITY CATALOG JSON", source)
        self.assertIn("BROWSE CATALOG", source)
        self.assertIn("validate_catalog_document", source)
        self.assertIn("search_catalog", source)
        self.assertIn("MAX_CATALOG_BYTES + 1", source)
        self.assertIn("TODOS NO VERIFICADOS", source)
        self.assertIn("descarga requiere confirmación", source.lower())


class CommunityDownloadUIContractTests(unittest.TestCase):
    def test_catalog_download_requires_confirmation_and_uses_verified_import_path(self):
        source = Path("s4mi_fflags/gui.py").read_text(encoding="utf-8")
        self.assertIn("DESCARGAR E IMPORTAR", source)
        self.assertIn("download_catalog_package(entry, archive_path)", source)
        self.assertIn("import_package(archive_path, source_metadata=", source)
        self.assertIn("COMPARE LIBRARY", source)
        self.assertIn("messagebox.askyesno(\n                \"Descargar paquete comunitario\"", source)
        self.assertIn("No se instalará ni ejecutará", source)

class CommunitySourcesUIContractTests(unittest.TestCase):
    def test_mod_manager_exposes_saved_community_source_management(self):
        source = (Path(__file__).resolve().parents[1] / "s4mi_fflags" / "gui.py").read_text(encoding="utf-8")
        self.assertIn("MANAGE CATALOG SOURCES", source)
        self.assertIn("def manage_community_sources(self)", source)
        self.assertIn("add_or_update_source(raw, origin=path)", source)
        self.assertIn("remove_source(source[\"id\"])", source)

class ProfileLaboratoryUIContractTests(unittest.TestCase):
    def test_profile_lab_is_wired_and_shutdown_tracks_its_worker(self):
        self.assertIn('"PROFILE LAB · A/B CSV", self.open_profile_laboratory', SOURCE)
        self.assertIn('def open_profile_laboratory(self):', SOURCE)
        self.assertIn('def _show_profile_laboratory_result(self, result, error):', SOURCE)
        self.assertIn('("_profile_lab_busy", "Profile Laboratory")', SOURCE)
        self.assertIn('compare_profile_sessions(before, after', SOURCE)


class OptimizationHistoryUIContractTests(unittest.TestCase):
    def test_history_is_exposed_and_only_recorded_after_apply_success(self):
        self.assertIn('"OPTIMIZATION HISTORY", self.open_optimization_history', SOURCE)
        apply_start = SOURCE.index('    def _apply_profile(self, name):')
        apply_end = SOURCE.index('    def _set_gray_sky', apply_start)
        apply_source = SOURCE[apply_start:apply_end]
        self.assertLess(apply_source.index('result = apply_profile(name)'), apply_source.index('_record_successful_profile_apply'))
        self.assertIn('validate_rollback_backup', SOURCE)
        self.assertIn('restore_backup(backup)', SOURCE)
        self.assertIn('record_comparison(result)', SOURCE)


class PerformanceIntelligenceUIContractTests(unittest.TestCase):
    def test_performance_intelligence_is_exposed_and_uses_history(self):
        self.assertIn('"PERFORMANCE INTELLIGENCE", self.open_performance_intelligence', SOURCE)
        self.assertIn('def open_performance_intelligence(self):', SOURCE)
        self.assertIn('build_performance_intelligence(self.optimization_history.comparisons())', SOURCE)


class RuntimeTelemetryUIContractTests(unittest.TestCase):
    def test_runtime_telemetry_is_exposed_and_worker_blocks_shutdown(self):
        self.assertIn('"LOW-IMPACT DIAGNOSTIC · 2s", self.open_runtime_telemetry', SOURCE)
        self.assertIn('def open_runtime_telemetry(self):', SOURCE)
        self.assertIn('def _show_runtime_telemetry(self, result, error):', SOURCE)
        self.assertIn('("_runtime_telemetry_busy", "Runtime Telemetry")', SOURCE)
        self.assertIn('duration_seconds=2.0', SOURCE)
        self.assertIn('sample_interval=2.0', SOURCE)
        self.assertIn('include_optional_sensors=False', SOURCE)
        self.assertIn('cerrá el juego antes de medir', SOURCE)


class ProfileIntelligenceUIContractTests(unittest.TestCase):
    def test_profile_intelligence_is_exposed_as_read_only_analysis(self):
        tree = ast.parse(SOURCE)
        app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App")
        methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
        self.assertIn("open_profile_intelligence", methods)
        method_source = ast.get_source_segment(SOURCE, methods["open_profile_intelligence"])
        self.assertIn("analyze_profile_intelligence", method_source)
        self.assertIn("get_profile", method_source)
        self.assertIn("PROFILE INTELLIGENCE · READ ONLY", SOURCE)
        self.assertIn("Perfil modificado: no. Configuración escrita: no.", method_source)
        for forbidden in ("update_profile(", "apply_profile(", "atomic_write("):
            self.assertNotIn(forbidden, method_source)


class ApplicationVersionUIContractTests(unittest.TestCase):
    def test_sidebar_version_comes_from_package_metadata(self):
        import re
        from s4mi_fflags import __version__
        pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.MULTILINE)
        self.assertIsNotNone(match)
        self.assertEqual(__version__, "5.0.0-dev.52")
        self.assertEqual(__version__, match.group(1))
        self.assertIn("from . import __version__", SOURCE)
        self.assertIn('f"Pichustrap {__version__}  •  Linux"', SOURCE)
        self.assertNotIn("Pichustrap 5.0.0-dev.39", SOURCE)

    def test_advisor_exposes_bottlenecks_and_explainable_recommendations(self):
        self.assertIn("BOTTLENECK DIAGNOSTICS (EVIDENCE-ONLY · READ-ONLY)", SOURCE)
        self.assertIn("ADAPTIVE RECOMMENDATIONS (EXPLICABLES · READ-ONLY)", SOURCE)
        self.assertIn("revert_instructions", SOURCE)


