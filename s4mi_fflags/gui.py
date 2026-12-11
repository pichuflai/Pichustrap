from __future__ import annotations

import json
import base64
import hashlib
import queue
import threading
import tempfile
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path

from . import __version__
from .core import (
    CONFIG_PATH, PROFILES, load_config, atomic_write, apply_profile, apply_custom,
    audit, list_backups, restore_backup, compare_with_profile, create_backup, prune_backups, verify_backup,
    FLAG_SCHEMA, sober_processes, classify_flags, config_file_lock,
    validate_flags, validate_sober_settings,
)
from .services.texture_lab import potato_texture, batch_process, OUTPUT_DIR
from .services.theme_manager import THEMES, get_theme, get_palette, set_theme
from .services.mod_catalog import MAX_CATALOG_BYTES, validate_catalog_document, search_catalog
from .services.community_download import download_catalog_package
from .services.community_sources import add_or_update_source, list_sources, remove_source
from .services.mod_updates import compare_catalog_with_library
from .services.mod_manager import (list_packages, import_package, remove_package,
    install_package, uninstall_package, list_installed_packages, sober_overlay_directory, inspect_package, save_collection, list_collections, remove_collection)
from .services.sober_manager import detect, apply_settings
from .services import launcher as sober_launcher
from .services.system_monitor import snapshot
from .services.session_tracker import SessionTracker
from .services.fps_analyzer import analyze_fps_csv
from .services.optimization_history import OptimizationHistory
from .services.refresh_policy import (
    IDLE_REFRESH_INTERVAL_MS, resource_aware_refresh_interval_ms,
)
from .services.network_analyzer import NetworkHistory, run_probe
from .services.benchmark_center import BenchmarkHistory, compare_benchmark_results, run_benchmarks
from .services.visual_options import set_gray_sky
from .services.validators import validate_config_text, safe_export
from .services.update_center import (CURRENT_VERSION, load_manifest_url, save_manifest_url,
    load_trusted_public_keys, save_trusted_public_key)
from .services.profile_manager import (
    export_profile, import_profile, import_profile_to_library, list_profiles,
    create_profile, duplicate_profile, rename_profile, update_profile,
    delete_profile, get_last_selected_profile, set_last_selected_profile,
    validate_profile, compare_profiles, get_profile,
)


def _fps_selector_state(flags):
    """Return the FPS selector state without inventing a default cap."""
    current = flags.get("DFIntTaskSchedulerTargetFps") if isinstance(flags, dict) else None
    if current is None:
        return "Sin límite", "120"
    if type(current) is int:
        if 15 <= current <= 500:
            return str(current), str(current)
        return "Personalizado", str(current)
    # Invalid non-integer values are not converted into an invented FPS cap.
    return "Sin límite", "120"


# Default palette; Theme Studio loads the selected palette before creating widgets.
C = {
    # Glass-inspired layered surfaces (Tk has no native backdrop blur).
    "bg": "#0B0D12", "sidebar": "#10131B", "panel": "#171B25",
    "panel2": "#202635", "panel3": "#293246", "border": "#30394B",
    "border2": "#3B465B", "green": "#9BAEFF", "green_hi": "#C1CCFF",
    "green_dim": "#252D49", "text": "#F1F3FA", "muted": "#A7AEC0",
    "subtle": "#747E94", "field": "#111621", "red": "#F08A98",
    "amber": "#E6C58A", "blue": "#9CCBFA", "glass": "#171E2B",
}
FONT = "DejaVu Sans"
MONO = "DejaVu Sans Mono"
NAV = [
    ("Dashboard", "⌂"), ("Performance", "ϟ"), ("FFlags Studio", "⌘"),
    ("Performance Extras", "◈"), ("Texture Lab", "▧"), ("Theme Studio", "◐"), ("Mod Manager", "⬡"),
    ("System Monitor", "▤"), ("Session Tracker", "◉"), ("Network Analyzer", "⌁"), ("Benchmark Center", "◫"), ("Backup Manager", "◷"),
    ("Hardware Advisor", "⌁"), ("Smart Optimizer", "ϟ"), ("Crash Analyzer", "⚠"), ("Sober Doctor", "✚"),
    ("Game Center", "⌂"), ("Update Center", "⇧"),
]
PROFILES = PROFILES

# These flags remain true until the Tk-thread queue poller consumes the result.
# This prevents closing the window while a worker or its completion callback is active.
BACKGROUND_OPERATION_FLAGS = (
    ("_launcher_busy", "Launcher"),
    ("_doctor_busy", "Sober Doctor"),
    ("_network_busy", "Network Analyzer"),
    ("_benchmark_busy", "Benchmark Center"),
    ("_refresh_busy", "System refresh"),
    ("_game_center_busy", "Game Center"),
    ("_update_busy", "Update Center"),
    ("_profile_lab_busy", "Profile Laboratory"),
    ("_runtime_telemetry_busy", "Runtime Telemetry"),
)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        C.update(get_palette(get_theme()))
        self.title("Pichustrap 5.0 — MAX FPS Engine")
        self.geometry("1280x760")
        self.minsize(1000, 620)
        self.configure(bg=C["bg"])
        self.protocol("WM_DELETE_WINDOW", self.exit_app)
        self.current_page = "Dashboard"
        self._busy = False
        self._launcher_queue = queue.Queue()
        self._launcher_busy = False
        self._doctor_queue = queue.Queue()
        self._doctor_busy = False
        self._network_queue = queue.Queue()
        self._network_busy = False
        self.network_history = NetworkHistory()
        self._benchmark_queue = queue.Queue()
        self._benchmark_busy = False
        self.benchmark_history = BenchmarkHistory()
        self.benchmark_latest = None
        self.session_tracker = SessionTracker()
        self.optimization_history = OptimizationHistory()
        self._refresh_queue = queue.Queue()
        self._refresh_busy = False
        self._refresh_interval_ms = IDLE_REFRESH_INTERVAL_MS
        self._refresh_failures = 0
        self._last_sober_processes = []
        # Initialize every worker lifecycle flag before any page can start a task.
        self._game_center_busy = False
        self._update_busy = False
        self._profile_lab_busy = False
        self._runtime_telemetry_busy = False
        self.profile = tk.StringVar(value=get_last_selected_profile())
        self.texture_path = tk.StringVar()
        self.texture_files = []
        self.texture_output = tk.StringVar(value=str(OUTPUT_DIR))
        self.texture_preset = tk.StringVar(value="Potato 24×24")
        self.theme_choice = tk.StringVar(value=get_theme())
        self.colors = tk.IntVar(value=4)
        self.width = tk.IntVar(value=24)
        self.height = tk.IntVar(value=24)
        self.gray = tk.BooleanVar(value=False)
        self.graphics_mode = tk.StringVar(value="balanced")
        self.gamemode = tk.BooleanVar(value=True)
        self.hidpi = tk.BooleanVar(value=False)
        self.opengl = tk.BooleanVar(value=False)
        self.fps_limit = tk.StringVar(value="Sin límite")
        self.fps_custom = tk.StringVar(value="120")
        self._configure_styles()
        self._build_shell()
        self._build_pages()
        self.show_page("Dashboard")
        self.refresh_all()
        self.after(1500, self._poll_launcher_queue)
        self.after(1200, self._schedule_refresh)

    # ---------- Design primitives ----------
    def _on_nav_mousewheel(self, event):
        """Scroll the sidebar navigation with the mouse wheel / touchpad."""
        if getattr(event, "delta", 0):
            self.nav_canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def _configure_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Pichu.TCombobox", fieldbackground=C["field"], background=C["panel2"],
            foreground=C["text"], arrowcolor=C["green"], bordercolor=C["border"],
            lightcolor=C["border"], darkcolor=C["border"], padding=(9, 7),
        )
        style.map(
            "Pichu.TCombobox",
            fieldbackground=[("readonly", C["field"]), ("focus", C["field"])],
            foreground=[("readonly", C["text"])],
            selectbackground=[("readonly", C["green_dim"])],
            selectforeground=[("readonly", C["text"])],
        )
        style.configure(
            "Pichu.Vertical.TScrollbar", background=C["panel3"],
            troughcolor=C["bg"], bordercolor=C["bg"], arrowcolor=C["green"],
            lightcolor=C["panel3"], darkcolor=C["panel3"], relief="flat",
        )
        style.map(
            "Pichu.Vertical.TScrollbar",
            background=[("active", C["green_dim"]), ("pressed", C["green_dim"])],
        )
        style.configure(
            "Pichu.Horizontal.TProgressbar", troughcolor=C["panel3"],
            background=C["green"], bordercolor=C["panel3"], lightcolor=C["green"],
            darkcolor=C["green"],
        )

    def label(self, parent, text, *, size=10, color=None, weight="normal", **kwargs):
        return tk.Label(
            parent, text=text, bg=kwargs.pop("bg", parent.cget("bg")),
            fg=color or C["text"], font=(FONT, size, weight),
            anchor=kwargs.pop("anchor", "w"), **kwargs,
        )

    def button(self, parent, text, command, *, primary=False, danger=False, compact=False, **kwargs):
        bg = C["green"] if primary else (C["panel3"] if not danger else "#3A2028")
        fg = "#101522" if primary else (C["red"] if danger else C["text"])
        active = C["green_hi"] if primary else (C["panel2"] if not danger else "#512934")
        widget = tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg,
            activebackground=active, activeforeground=fg, relief="flat",
            bd=0, highlightthickness=1, highlightbackground=C["border2"],
            highlightcolor=C["green"], padx=11 if compact else 14,
            pady=6 if compact else 9, font=(FONT, 8 if compact else 9, "bold"),
            cursor="hand2", **kwargs,
        )
        widget.bind("<Enter>", lambda _e, w=widget, c=active: w.configure(bg=c))
        widget.bind("<Leave>", lambda _e, w=widget, c=bg: w.configure(bg=c))
        return widget

    def card(self, parent, *, padding=14, **kwargs):
        frame = tk.Frame(
            parent, bg=C["glass"], padx=padding, pady=padding,
            highlightthickness=1, highlightbackground=C["border2"], **kwargs,
        )
        return frame

    def section_heading(self, parent, title, subtitle=None):
        self.label(parent, title.upper(), size=9, color=C["green"], weight="bold").pack(anchor="w")
        if subtitle:
            self.label(parent, subtitle, size=9, color=C["muted"]).pack(anchor="w", pady=(4, 0))

    def _build_shell(self):
        shell = tk.Frame(self, bg=C["bg"])
        shell.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(shell, bg=C["sidebar"], width=216, highlightthickness=1, highlightbackground=C["border"])
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=C["sidebar"], padx=17, pady=20)
        brand.pack(fill="x")
        mark = tk.Frame(brand, bg=C["green_dim"], width=37, height=37)
        mark.pack(side="left", padx=(0, 10))
        mark.pack_propagate(False)
        self.label(mark, "P", size=19, color=C["green_hi"], weight="bold", anchor="center").pack(expand=True)
        brand_text = tk.Frame(brand, bg=C["sidebar"])
        brand_text.pack(side="left", fill="x")
        self.label(brand_text, "PICHUSTRAP", size=11, weight="bold").pack(anchor="w")
        self.label(brand_text, "SOBER PERFORMANCE", size=7, color=C["muted"], weight="bold").pack(anchor="w", pady=(3, 0))

        self.label(self.sidebar, "WORKSPACE", size=8, color=C["subtle"], weight="bold").pack(anchor="w", padx=18, pady=(15, 8))

        # The navigation has more entries than fit on shorter displays. Keep it
        # in its own scrollable viewport so every page remains reachable.
        nav_area = tk.Frame(self.sidebar, bg=C["sidebar"])
        nav_area.pack(fill="both", expand=True)
        self.nav_canvas = tk.Canvas(nav_area, bg=C["sidebar"], highlightthickness=0, bd=0)
        nav_scroll = ttk.Scrollbar(nav_area, orient="vertical", command=self.nav_canvas.yview,
                                   style="Pichu.Vertical.TScrollbar")
        self.nav_canvas.configure(yscrollcommand=nav_scroll.set)
        nav_scroll.pack(side="right", fill="y")
        self.nav_canvas.pack(side="left", fill="both", expand=True)
        self.nav_frame = tk.Frame(self.nav_canvas, bg=C["sidebar"])
        self._nav_window = self.nav_canvas.create_window((0, 0), window=self.nav_frame, anchor="nw")
        self.nav_frame.bind("<Configure>", lambda _e: self.nav_canvas.configure(
            scrollregion=self.nav_canvas.bbox("all")))
        self.nav_canvas.bind("<Configure>", lambda e: self.nav_canvas.itemconfigure(
            self._nav_window, width=e.width))
        self.nav_canvas.bind("<Enter>", lambda _e: self.nav_canvas.bind_all(
            "<MouseWheel>", self._on_nav_mousewheel))
        self.nav_canvas.bind("<Leave>", lambda _e: self.nav_canvas.unbind_all("<MouseWheel>"))
        self.nav_canvas.bind("<Button-4>", lambda _e: self.nav_canvas.yview_scroll(-1, "units"))
        self.nav_canvas.bind("<Button-5>", lambda _e: self.nav_canvas.yview_scroll(1, "units"))

        self.nav_buttons = {}
        for name, glyph in NAV:
            b = tk.Button(
                self.nav_frame, text=f"  {glyph}    {name}", anchor="w",
                command=lambda n=name: self.show_page(n), bg=C["sidebar"],
                fg=C["muted"], activebackground=C["panel2"], activeforeground=C["green_hi"],
                relief="flat", bd=0, padx=13, pady=10, font=(FONT, 9, "bold"),
                cursor="hand2", highlightthickness=0,
            )
            b.pack(fill="x", padx=9, pady=2)
            self.nav_buttons[name] = b

        self.label(self.sidebar, "●  ENGINE READY", size=8, color=C["green"], weight="bold").pack(anchor="w", padx=18, pady=(8, 5))
        self.label(self.sidebar, f"Pichustrap {__version__}  •  Linux", size=8, color=C["subtle"]).pack(anchor="w", padx=18, pady=(0, 17))

        self.main = tk.Frame(shell, bg=C["bg"])
        self.main.pack(side="left", fill="both", expand=True)

        top = tk.Frame(self.main, bg=C["bg"], padx=22, pady=14)
        top.pack(fill="x")
        title_area = tk.Frame(top, bg=C["bg"])
        title_area.pack(side="left", fill="x", expand=True)
        self.page_title = self.label(title_area, "Dashboard", size=18, weight="bold")
        self.page_title.pack(anchor="w")
        self.label(title_area, "GRAPHITE PERFORMANCE STUDIO   /   SOBER CONFIGURATION", size=8, color=C["muted"]).pack(anchor="w", pady=(3, 0))

        top_right = tk.Frame(top, bg=C["bg"])
        top_right.pack(side="right")
        self.label(top_right, "ACTIVE PROFILE", size=7, color=C["muted"], weight="bold").pack(anchor="w")
        self.profile_box = ttk.Combobox(
            top_right, textvariable=self.profile,
            values=[item["id"] for item in list_profiles() if item["id"] != "custom"],
            state="readonly", width=15, style="Pichu.TCombobox",
        )
        self.profile_box.pack(anchor="e", pady=(4, 0))
        self.profile_box.bind("<<ComboboxSelected>>", lambda _e: self._select_profile(self.profile.get()))

        self.status_strip = tk.Frame(self.main, bg=C["glass"], padx=13, pady=8, highlightthickness=1, highlightbackground=C["border2"])
        self.status_strip.pack(fill="x", padx=22, pady=(0, 10))
        self.status_dot = self.label(self.status_strip, "●", size=9, color=C["green"])
        self.status_dot.pack(side="left")
        self.status_text = self.label(self.status_strip, "PICHUSTRAP ENGINE  /  READY", size=8, color=C["muted"], weight="bold")
        self.status_text.pack(side="left", padx=(7, 0))
        self.status_path = self.label(self.status_strip, str(CONFIG_PATH), size=7, color=C["subtle"])
        self.status_path.pack(side="right")

        self.page_host = tk.Frame(self.main, bg=C["bg"])
        self.page_host.pack(fill="both", expand=True, padx=22)
        self._active_canvas = None
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind_all("<Button-4>", lambda _e: self._scroll_active(-1))
        self.bind_all("<Button-5>", lambda _e: self._scroll_active(1))
        self.pages = {}

        self.action_bar = tk.Frame(
            self.main, bg=C["glass"], padx=12, pady=9,
            highlightthickness=1, highlightbackground=C["border2"],
        )
        self.action_bar.pack(fill="x", padx=22, pady=(9, 13))
        self.label(self.action_bar, "QUICK ACTIONS", size=7, color=C["muted"], weight="bold").pack(side="left", padx=(2, 10))
        self.button(self.action_bar, "SAVE CONFIGURATION", self.save_configuration, primary=True, compact=True).pack(side="left", padx=3)
        self.button(self.action_bar, "▶  SAVE & LAUNCH SOBER", self.launch_from_dashboard, compact=True).pack(side="left", padx=3)
        self.button(self.action_bar, "EXIT", self.exit_app, danger=True, compact=True).pack(side="right", padx=3)

    def _new_page(self, name):
        outer = tk.Frame(self.page_host, bg=C["bg"])
        canvas = tk.Canvas(outer, bg=C["bg"], highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview, style="Pichu.Vertical.TScrollbar")
        body = tk.Frame(canvas, bg=C["bg"])
        body.bind("<Configure>", lambda _e, c=canvas: c.configure(scrollregion=c.bbox("all")))
        window = canvas.create_window((0, 0), window=body, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.bind("<Configure>", lambda e, c=canvas, w=window: c.itemconfigure(w, width=e.width))
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        canvas.bind("<Enter>", lambda _e, c=canvas: setattr(self, "_active_canvas", c))
        self.pages[name] = (outer, body)
        return body

    def _build_pages(self):
        """Build only the landing page; register the rest for first-use creation."""
        self.page_builders = {
            "Performance": self._build_performance,
            "FFlags Studio": self._build_fflags,
            "Performance Extras": self._build_extras,
            "Texture Lab": self._build_texture,
            "Theme Studio": self._build_theme_studio,
            "Mod Manager": self._build_mod_manager,
            "System Monitor": self._build_monitor,
            "Session Tracker": self._build_session_tracker,
            "Network Analyzer": self._build_network_analyzer,
            "Benchmark Center": self._build_benchmark_center,
            "Backup Manager": self._build_backups,
            "Hardware Advisor": self._build_advisor,
            "Smart Optimizer": self._build_smart_optimizer,
            "Crash Analyzer": self._build_crash_analyzer,
            "Sober Doctor": self._build_sober_doctor,
            "Game Center": self._build_game_center,
            "Update Center": self._build_update_center,
        }
        self._built_pages = {"Dashboard"}
        self._build_dashboard(self._new_page("Dashboard"))

    # ---------- Game Center ----------
    def _build_game_center(self, body):
        self.section_heading(body, "Game Center", "Centro local de Roblox y Sober: accesos, perfiles, sesiones e instalación detectada.")
        actions = tk.Frame(body, bg=C["bg"])
        actions.pack(fill="x", pady=(12, 9))
        self.button(actions, "▶  LAUNCH SOBER", self.launch_from_dashboard, primary=True, compact=True).pack(side="left")
        self.button(actions, "REFRESH STATUS", self.refresh_game_center, compact=True).pack(side="left", padx=7)
        self.game_center_status = self.label(actions, "Datos locales; esperando actualización…", size=8, color=C["muted"])
        self.game_center_status.pack(side="left", padx=8)
        cards = tk.Frame(body, bg=C["bg"])
        cards.pack(fill="x", pady=(2, 9))
        self.game_center_cards = {}
        for key, title in (("sober", "SOBER"), ("profile", "ACTIVE PROFILE"), ("sessions", "SESSIONS"), ("config", "CONFIGURATION")):
            card = self.card(cards, padding=12)
            card.pack(side="left", fill="both", expand=True, padx=(0, 7))
            self.label(card, title, size=7, color=C["muted"], weight="bold").pack(anchor="w")
            value = self.label(card, "—", size=12, weight="bold")
            value.pack(anchor="w", pady=(6, 2))
            self.game_center_cards[key] = value
        profile_row = tk.Frame(body, bg=C["bg"])
        profile_row.pack(fill="x", pady=(3, 9))
        self.label(profile_row, "QUICK PROFILE", size=8, color=C["muted"], weight="bold").pack(side="left", padx=(0, 10))
        self.game_center_profile_var = tk.StringVar(value=self.profile.get())
        self.game_center_profile_box = ttk.Combobox(profile_row, textvariable=self.game_center_profile_var,
            values=[item["id"] for item in list_profiles()], state="readonly", width=22, style="Pichu.TCombobox")
        self.game_center_profile_box.pack(side="left")
        self.game_center_profile_box.bind("<<ComboboxSelected>>", lambda _e: self._select_profile(self.game_center_profile_var.get()))
        self.label(body, "RECENT SESSIONS", size=8, color=C["muted"], weight="bold").pack(anchor="w", pady=(8, 5))
        panel = self.card(body, padding=10)
        panel.pack(fill="both", expand=True)
        self.game_center_output = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
            font=(MONO, 9), wrap="word", height=11, state="disabled", relief="flat", bd=0)
        self.game_center_output.pack(fill="both", expand=True)
        self.label(body, "El centro no accede a cuentas, partidas, amigos ni servicios privados de Roblox. El historial refleja únicamente la presencia observada del proceso Sober.",
            size=8, color=C["subtle"], wraplength=900).pack(anchor="w", pady=(7, 2))

    def refresh_game_center(self):
        from .services.game_center import build_game_center_snapshot
        if getattr(self, "_game_center_busy", False):
            return
        self._game_center_busy = True
        self.game_center_status.configure(text="Consultando estado local…")
        selected_profile = self.profile.get()
        def worker():
            try:
                sober = detect()
                profiles = list_profiles()
                sessions = self.session_tracker.get_history()
                snapshot_data = build_game_center_snapshot(sober=sober, profiles=profiles,
                    active_profile=selected_profile, sessions=sessions)
                self._game_center_queue.put((True, snapshot_data))
            except Exception as exc:
                self._game_center_queue.put((False, str(exc)))
        self._game_center_queue = queue.Queue()
        threading.Thread(target=worker, name="pichustrap-game-center", daemon=True).start()
        self.after(150, self._poll_game_center)

    def _poll_game_center(self):
        try:
            success, result = self._game_center_queue.get_nowait()
        except queue.Empty:
            self.after(150, self._poll_game_center)
            return
        self._game_center_busy = False
        if not success:
            self.game_center_status.configure(text=f"Error: {result}")
            return
        self.game_center_cards["sober"].configure(text=(f"Installed · {result['sober_version']}" if result["sober_installed"] else "Not detected"))
        self.game_center_cards["profile"].configure(text=result["active_profile_name"])
        self.game_center_cards["sessions"].configure(text=str(result["session_count"]))
        self.game_center_cards["config"].configure(text="Found" if result["config_exists"] else "Not found")
        self.game_center_profile_var.set(self.profile.get())
        self.game_center_profile_box.configure(values=[item["id"] for item in list_profiles()])
        lines = [f"Sober: {'installed' if result['sober_installed'] else 'not detected'} | Flatpak: {'available' if result['flatpak_available'] else 'missing'}",
            f"Sober version: {result['sober_version']}", f"Active profile: {result['active_profile_name']}",
            f"Config: {result['config_path']}", f"Completed/active sessions: {result['session_count']}", ""]
        active = result.get("active_session")
        if active:
            lines.append(f"ACTIVE · since {active.get('started_at', 'N/D')} · profile {active.get('profile', 'N/D')}")
        for item in result["recent_sessions"]:
            lines.append(f"{item.get('started_at', 'N/D')} · {int(item.get('duration_seconds', 0)) // 60} min · {item.get('profile', 'N/D')}")
        if not result["recent_sessions"] and not active:
            lines.append("No recorded sessions yet.")
        self.game_center_output.configure(state="normal")
        self.game_center_output.delete("1.0", "end")
        self.game_center_output.insert("1.0", "\n".join(lines))
        self.game_center_output.configure(state="disabled")
        self.game_center_status.configure(text=f"Updated {result['observed_at']}")

    # ---------- Update Center ----------
    def _build_update_center(self, body):
        self.section_heading(body, "Update Center", "Comprobación opt-in, notas de versión y descarga ZIP validada. No instala ni reemplaza archivos automáticamente.")
        version_card = self.card(body, padding=13)
        version_card.pack(fill="x", pady=(12, 9))
        self.label(version_card, "INSTALLED VERSION", size=8, color=C["muted"], weight="bold").pack(anchor="w")
        self.label(version_card, CURRENT_VERSION, size=22, weight="bold", color=C["green_hi"]).pack(anchor="w", pady=(3, 0))
        self.label(version_card, "Manifest HTTPS (URL del JSON de releases)", size=8, color=C["muted"]).pack(anchor="w", pady=(10, 4))
        self.update_manifest_var = tk.StringVar(value=load_manifest_url())
        self.update_manifest_entry = tk.Entry(version_card, textvariable=self.update_manifest_var, bg=C["field"], fg=C["text"],
            insertbackground=C["green"], relief="flat", font=(MONO, 9))
        self.update_manifest_entry.pack(fill="x", ipady=7)
        self.label(version_card, "TRUSTED ED25519 KEY · ID", size=8, color=C["muted"]).pack(anchor="w", pady=(10, 4))
        self.update_key_id_var = tk.StringVar()
        self.update_key_id_entry = tk.Entry(version_card, textvariable=self.update_key_id_var, bg=C["field"], fg=C["text"],
            insertbackground=C["green"], relief="flat", font=(MONO, 9))
        self.update_key_id_entry.pack(fill="x", ipady=6)
        self.label(version_card, "PUBLIC KEY · Base64 (32 bytes)", size=8, color=C["muted"]).pack(anchor="w", pady=(7, 4))
        self.update_public_key_var = tk.StringVar()
        self.update_public_key_entry = tk.Entry(version_card, textvariable=self.update_public_key_var, bg=C["field"], fg=C["text"],
            insertbackground=C["green"], relief="flat", font=(MONO, 9))
        self.update_public_key_entry.pack(fill="x", ipady=6)
        self.button(version_card, "SAVE TRUSTED KEY", self.save_update_trusted_key, compact=True).pack(anchor="w", pady=(7, 0))
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(2, 9))
        self.update_check_button = self.button(toolbar, "CHECK FOR UPDATES", self.check_updates, primary=True, compact=True)
        self.update_check_button.pack(side="left")
        self.update_download_button = self.button(toolbar, "DOWNLOAD VERIFIED ZIP", self.download_update, compact=True)
        self.update_download_button.pack(side="left", padx=7)
        self.update_download_button.configure(state="disabled")
        self.update_status = self.label(toolbar, "No se configuró una fuente de releases.", size=8, color=C["muted"])
        self.update_status.pack(side="left", padx=7)
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True)
        self.label(panel, "RELEASE NOTES", size=8, color=C["muted"], weight="bold").pack(anchor="w", pady=(0, 7))
        self.update_notes = tk.Text(panel, bg=C["field"], fg=C["text"], font=(MONO, 9), wrap="word", height=15, state="disabled", relief="flat", bd=0)
        self.update_notes.pack(fill="both", expand=True)
        self.label(body, "El manifiesto debe incluir signature: {algorithm: Ed25519, key_id, value}. La clave pública se obtiene del publicador por un canal independiente y se contrasta antes de guardarla. SHA-256 comprueba integridad; la firma autentica el manifiesto. Sin firma válida no se descarga.",
            size=8, color=C["subtle"], wraplength=900).pack(anchor="w", pady=(7, 2))
        self.update_latest = None

    def save_update_trusted_key(self):
        key_id = self.update_key_id_var.get().strip()
        encoded = self.update_public_key_var.get().strip()
        if not key_id or not encoded:
            messagebox.showwarning("Update Center", "Ingresá el ID y la clave pública Ed25519 en Base64.")
            return
        try:
            raw = base64.b64decode(encoded, validate=True)
            if len(raw) != 32:
                raise ValueError("La clave debe tener exactamente 32 bytes.")
            fingerprint = hashlib.sha256(raw).hexdigest()
            if not messagebox.askyesno("Confirmar clave de confianza",
                    f"Huella SHA-256 de la clave pública:\n{fingerprint}\n\nComparala con la huella publicada por el proyecto mediante un canal independiente. ¿Guardar esta clave como confiable?"):
                return
            save_trusted_public_key(key_id, encoded)
            self.update_public_key_var.set("")
            messagebox.showinfo("Update Center", f"Clave '{key_id}' guardada. Huella SHA-256:\n{fingerprint}")
        except Exception as exc:
            messagebox.showerror("Update Center", str(exc))

    def check_updates(self):
        from .services.update_center import check_for_updates
        if getattr(self, "_update_busy", False):
            return
        manifest = self.update_manifest_var.get().strip()
        if not manifest:
            messagebox.showwarning("Update Center", "Ingresá la URL HTTPS del manifiesto de releases.")
            return
        try:
            save_manifest_url(manifest)
        except Exception as exc:
            messagebox.showerror("Update Center", str(exc))
            return
        trusted_keys = load_trusted_public_keys()
        if not trusted_keys:
            messagebox.showwarning("Update Center", "No hay claves públicas de confianza. Configurá primero una clave Ed25519 publicada por el proyecto y verificá su huella por un canal independiente.")
            return
        self._update_busy = True
        self.update_check_button.configure(state="disabled")
        self.update_status.configure(text="Consultando releases en segundo plano…")
        self._update_queue = queue.Queue()
        def worker():
            try:
                self._update_queue.put((True, check_for_updates(manifest, trusted_public_keys=trusted_keys)))
            except Exception as exc:
                self._update_queue.put((False, str(exc)))
        threading.Thread(target=worker, name="pichustrap-update-check", daemon=True).start()
        self.after(150, self._poll_update_check)

    def _poll_update_check(self):
        try:
            success, result = self._update_queue.get_nowait()
        except queue.Empty:
            self.after(150, self._poll_update_check)
            return
        self._update_busy = False
        self.update_check_button.configure(state="normal")
        if not success:
            self.update_status.configure(text="No se pudo comprobar.")
            messagebox.showerror("Update Center", result)
            return
        self.update_latest = result
        if result["update_available"]:
            self.update_status.configure(text=f"Nueva versión: {result['latest_version']}")
        else:
            self.update_status.configure(text=f"Actualizado · última {result['latest_version']}")
        self.update_notes.configure(state="normal")
        self.update_notes.delete("1.0", "end")
        self.update_notes.insert("1.0", f"Versión actual: {result['current_version']}\nVersión publicada: {result['latest_version']}\nFirma: {result['signature_algorithm']} · clave {result['signature_key_id']} · VÁLIDA\n\n{result['notes']}\n\nSHA-256: {result['sha256']}\nDescarga: {result['download_url']}")
        self.update_notes.configure(state="disabled")
        self.update_download_button.configure(state="normal" if result["update_available"] and result.get("signature_verified") else "disabled")

    def download_update(self):
        from .services.update_center import download_verified_release
        if not self.update_latest or not self.update_latest.get("update_available") or not self.update_latest.get("signature_verified"):
            messagebox.showinfo("Update Center", "Primero comprobá una actualización disponible.")
            return
        destination = filedialog.asksaveasfilename(title="Guardar actualización verificada", defaultextension=".zip",
            filetypes=[("ZIP", "*.zip")], initialfile=f"PICHUSTRAP_{self.update_latest['latest_version']}.zip")
        if not destination:
            return
        if Path(destination).exists():
            messagebox.showwarning("Update Center", "El archivo ya existe. Elegí otro destino para no sobrescribirlo.")
            return
        if not messagebox.askyesno("Confirmar descarga", "Se descargará un ZIP por HTTPS y se verificará su SHA-256 e integridad. No se instalará automáticamente. ¿Continuar?"):
            return
        self.update_download_button.configure(state="disabled")
        self.update_status.configure(text="Descargando y verificando…")
        self._update_queue = queue.Queue()
        def worker():
            try:
                result = download_verified_release(self.update_latest, destination,
                                                   trusted_public_keys=load_trusted_public_keys())
                self._update_queue.put((True, result))
            except Exception as exc:
                self._update_queue.put((False, str(exc)))
        self._update_busy = True
        threading.Thread(target=worker, name="pichustrap-update-download", daemon=True).start()
        self.after(150, self._poll_update_download)

    def _poll_update_download(self):
        try:
            success, result = self._update_queue.get_nowait()
        except queue.Empty:
            self.after(150, self._poll_update_download)
            return
        self._update_busy = False
        self.update_download_button.configure(state="normal" if self.update_latest and self.update_latest.get("update_available") and self.update_latest.get("signature_verified") else "disabled")
        if success:
            self.update_status.configure(text="ZIP descargado y verificado.")
            messagebox.showinfo("Update Center", f"Descarga verificada correctamente:\n{result['path']}\nFirma Ed25519: válida ({result['signature_key_id']})\nSHA-256: {result['sha256']}\n\nInstalación manual; Pichustrap no reemplazó archivos.")
        else:
            self.update_status.configure(text="Falló la descarga/verificación.")
            messagebox.showerror("Update Center", str(result))

    def _build_sober_doctor(self, body):
        self.section_heading(body, "Sober Doctor", "Diagnóstico local y de solo lectura. No ejecuta reparaciones ni modifica archivos.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(12, 8))
        self.doctor_run_button = self.button(toolbar, "RUN DIAGNOSTICS", self._run_sober_doctor, primary=True)
        self.doctor_run_button.pack(side="left")
        self.ecosystem_audit_button = self.button(toolbar, "AUDIT PICHUSTRAP", self._run_ecosystem_audit)
        self.ecosystem_audit_button.pack(side="left", padx=(8, 0))
        self.vsync_off_button = self.button(toolbar, "DESACTIVAR VSYNC EN SOBER", self._disable_sober_vsync)
        self.vsync_off_button.pack(side="left", padx=(8, 0))
        self.vsync_restore_button = self.button(toolbar, "RESTAURAR VSYNC", self._restore_sober_vsync)
        self.vsync_restore_button.pack(side="left", padx=(8, 0))
        self.doctor_status = self.label(body, "Esperando diagnóstico…", size=8, color=C["muted"])
        self.doctor_status.pack(anchor="w", pady=(2, 8))
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True)
        self.doctor_output = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                                     font=(MONO, 9), wrap="word", height=20, state="disabled")
        self.doctor_output.pack(fill="both", expand=True)
        self.label(body, "Las recomendaciones son informativas. Revisá cada solución antes de ejecutarla manualmente.",
                   size=8, color=C["subtle"]).pack(anchor="w", pady=(8, 0))

    def _run_ecosystem_audit(self):
        from .services.ecosystem_audit import audit_installation
        """Run a bounded, read-only audit of the installed project tree."""
        try:
            result = audit_installation(config_path=CONFIG_PATH)
            summary = result["summary"]
            lines = ["PICHUSTRAP / ECOSYSTEM AUDIT", "READ ONLY: true",
                     f"ROOT: {result['root']}",
                     f"SUMMARY: OK {summary['ok']} · WARNING {summary['warning']} · ERROR {summary['error']} · UNKNOWN {summary['unknown']}", ""]
            for check in result["checks"]:
                lines.append(f"[{check['status'].upper()}] {check['key']}: {check['message']}")
                if check.get("details"):
                    lines.append(f"  Detalles: {check['details']}")
                lines.append("")
            lines.extend(["AUTENTICIDAD: NO VERIFICADA", result["limitation"]])
            self.doctor_output.configure(state="normal")
            self.doctor_output.delete("1.0", "end")
            self.doctor_output.insert("1.0", "\n".join(lines))
            self.doctor_output.configure(state="disabled")
            self.doctor_status.configure(text=f"Auditoría · OK {summary['ok']} · WARNING {summary['warning']} · ERROR {summary['error']}")
        except Exception as exc:
            messagebox.showerror("Auditoría PICHUSTRAP", str(exc))

    def _change_sober_vsync(self, disable: bool):
        from .services.vsync import disable_sober_vsync, restore_sober_vsync
        if sober_processes():
            messagebox.showwarning("Cerrá Sober/Roblox", "Cerrá Sober y Roblox por completo antes de cambiar la sincronización.")
            return
        if disable:
            title = "Desactivar VSync en Sober"
            prompt = ("Se aplicarán overrides de entorno de Flatpak SOLO a Sober: "
                      "vblank_mode=0 y MESA_VK_WSI_PRESENT_MODE=immediate. "
                      "No se cambia la configuración global de Linux Mint. "
                      "Puede aparecer tearing y Vulkan puede ignorar el modo solicitado. ¿Continuar?")
            action = disable_sober_vsync
        else:
            title = "Restaurar VSync"
            prompt = ("Se quitarán únicamente los dos overrides de VSync administrados por PICHUSTRAP. "
                      "No se borrarán otros overrides de Sober. ¿Continuar?")
            action = restore_sober_vsync
        if not messagebox.askyesno(title, prompt):
            return
        try:
            result = action()
            self.doctor_status.configure(text=result)
            messagebox.showinfo(title, result + "\n\nReiniciá Sober para que el cambio tenga efecto.")
        except Exception as exc:
            messagebox.showerror(title, str(exc))

    def _disable_sober_vsync(self):
        self._change_sober_vsync(True)

    def _restore_sober_vsync(self):
        self._change_sober_vsync(False)

    def _run_sober_doctor(self):
        from .services.sober_doctor import run_diagnostics as run_sober_diagnostics
        if self._doctor_busy:
            return
        self._doctor_busy = True
        self.doctor_run_button.configure(state="disabled")
        self.doctor_status.configure(text="Ejecutando comprobaciones de solo lectura…")
        def worker():
            try:
                self._doctor_queue.put((True, run_sober_diagnostics()))
            except Exception as exc:
                self._doctor_queue.put((False, str(exc)))
        threading.Thread(target=worker, name="pichustrap-sober-doctor", daemon=True).start()
        self.after(150, self._poll_sober_doctor)

    def _poll_sober_doctor(self):
        try:
            success, result = self._doctor_queue.get_nowait()
        except queue.Empty:
            self.after(150, self._poll_sober_doctor)
            return
        self._doctor_busy = False
        self.doctor_run_button.configure(state="normal")
        if not success:
            self.doctor_status.configure(text="Diagnóstico fallido")
            messagebox.showerror("Sober Doctor", result)
            return
        summary = result["summary"]
        self.doctor_status.configure(text=f"OK {summary['ok']}  ·  WARNING {summary['warning']}  ·  ERROR {summary['error']}")
        lines = ["PICHUSTRAP / SOBER DOCTOR", f"READ ONLY: {result['read_only']}", f"CONFIG: {result['config_path']}", ""]
        for check in result["checks"]:
            lines.append(f"[{check['status'].upper()}] {check['key']}: {check['message']}")
            if check.get("recommendation"):
                lines.append(f"  Recomendación: {check['recommendation']}")
            if check.get("details"):
                lines.append(f"  Detalles: {check['details']}")
            lines.append("")
        self.doctor_output.configure(state="normal")
        self.doctor_output.delete("1.0", "end")
        self.doctor_output.insert("1.0", "\n".join(lines))
        self.doctor_output.configure(state="disabled")

    def _scroll_active(self, direction):
        canvas = getattr(self, "_active_canvas", None)
        if canvas is not None:
            canvas.yview_scroll(direction, "units")

    def _on_mousewheel(self, event):
        delta = int(-1 * (event.delta / 120)) if event.delta else 0
        if delta:
            self._scroll_active(delta)

    def show_page(self, name):
        if name not in self.pages and name not in getattr(self, "page_builders", {}):
            return
        # First visit pays the construction cost; subsequent visits reuse the
        # same widget tree and preserve user-entered values and scroll position.
        if name not in self.pages:
            body = self._new_page(name)
            self.page_builders[name](body)
            self._built_pages.add(name)
        for page_name, (outer, _body) in self.pages.items():
            outer.pack_forget()
        self.pages[name][0].pack(fill="both", expand=True)
        self.current_page = name
        self.page_title.configure(text=name)
        for key, btn in self.nav_buttons.items():
            selected = key == name
            btn.configure(
                bg=C["green_dim"] if selected else C["sidebar"],
                fg=C["green_hi"] if selected else C["muted"],
            )
        if name == "Backup Manager":
            self.show_backups()
        elif name == "FFlags Studio" and not self._editor_loaded:
            self.load_editor()
        elif name == "Game Center":
            self.refresh_game_center()

    # ---------- Dashboard ----------
    def _build_dashboard(self, body):
        intro = tk.Frame(body, bg=C["bg"])
        intro.pack(fill="x", pady=(3, 13))
        left = tk.Frame(intro, bg=C["bg"])
        left.pack(side="left", fill="x", expand=True)
        self.label(left, "Tu centro de rendimiento.", size=17, weight="bold").pack(anchor="w")
        self.label(left, "Estado de Sober, hardware y configuración en un solo lugar.", size=9, color=C["muted"]).pack(anchor="w", pady=(4, 0))
        self.dashboard_status = self.label(intro, "●  SYSTEM READY", size=8, color=C["green"], weight="bold", bg=C["green_dim"], padx=11, pady=8)
        self.dashboard_status.pack(side="right", anchor="center")

        metric_grid = tk.Frame(body, bg=C["bg"])
        metric_grid.pack(fill="x", pady=(0, 12))
        self.metrics = {}
        for idx, (key, title, accent) in enumerate([
            ("sober", "SOBER STATUS", C["green"]),
            ("cpu", "CPU LOAD", C["blue"]),
            ("ram", "AVAILABLE RAM", "#B99AEF"),
            ("gpu", "GRAPHICS", C["blue"]),
            ("profile", "ACTIVE PROFILE", C["amber"]),
        ]):
            card = self.card(metric_grid, padding=12)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 7, 0))
            metric_grid.grid_columnconfigure(idx, weight=1, uniform="metric")
            self.label(card, title, size=7, color=C["muted"], weight="bold").pack(anchor="w")
            value = self.label(card, "Detecting…", size=14, color=accent, weight="bold")
            value.pack(anchor="w", pady=(10, 2))
            detail = self.label(card, "—", size=8, color=C["muted"])
            detail.pack(anchor="w")
            self.metrics[key] = (value, detail)

        row = tk.Frame(body, bg=C["bg"])
        row.pack(fill="both", expand=True)
        hw = self.card(row, padding=14)
        hw.pack(side="left", fill="both", expand=True, padx=(0, 7))
        quick = self.card(row, padding=14)
        quick.pack(side="left", fill="both", expand=True, padx=(7, 0))
        self.section_heading(hw, "Hardware overview", "Resumen detectado en este equipo")
        self.hardware_summary = self.label(hw, "Recolectando información del sistema…", size=9, color=C["text"], justify="left", wraplength=450)
        self.hardware_summary.pack(anchor="nw", fill="both", expand=True, pady=(12, 4))
        self.section_heading(quick, "Quick access", "Herramientas principales")
        for title, target, hint in [
            ("Performance profiles", "Performance", "Elegí o simulá un perfil"),
            ("FFlags Studio", "FFlags Studio", "Editar y validar config.json"),
            ("System Monitor", "System Monitor", "Telemetría de solo lectura"),
            ("Backup Manager", "Backup Manager", "Restaurar una copia segura"),
        ]:
            line = tk.Frame(quick, bg=C["panel"])
            line.pack(fill="x", pady=4)
            txt = tk.Frame(line, bg=C["panel"])
            txt.pack(side="left", fill="x", expand=True)
            self.label(txt, title, size=9, weight="bold").pack(anchor="w")
            self.label(txt, hint, size=7, color=C["muted"]).pack(anchor="w", pady=(2, 0))
            self.button(line, "OPEN", lambda t=target: self.show_page(t), compact=True).pack(side="right")
        self.section_heading(quick, "Quick profile switch", "Previsualizá diferencias antes de aplicar")
        profile_row = tk.Frame(quick, bg=C["glass"])
        profile_row.pack(fill="x", pady=(8, 3))
        self.quick_profile_var = tk.StringVar(value=self.profile.get())
        profile_values = [item["id"] for item in list_profiles() if item["id"] != "custom"]
        self.quick_profile_box = ttk.Combobox(profile_row, textvariable=self.quick_profile_var,
            values=profile_values, state="readonly", style="Pichu.TCombobox", width=18)
        self.quick_profile_box.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.quick_profile_box.bind("<<ComboboxSelected>>", lambda _e: self._select_profile(self.quick_profile_var.get()))
        self.button(profile_row, "PREVIEW", self._quick_switch_preview, compact=True).pack(side="left", padx=2)
        self.button(profile_row, "APPLY", self._quick_switch_apply, primary=True, compact=True).pack(side="left", padx=2)
        launch_card = self.card(body, padding=15)
        launch_card.pack(fill="x", pady=(0, 12))
        launch_head = tk.Frame(launch_card, bg=C["glass"])
        launch_head.pack(fill="x")
        launch_info = tk.Frame(launch_head, bg=C["glass"])
        launch_info.pack(side="left", fill="x", expand=True)
        self.section_heading(launch_info, "Roblox launcher", "Inicio y cierre controlado de Sober mediante Flatpak")
        self.launcher_status = self.label(launch_info, "Comprobando instalación…", size=9, color=C["muted"])
        self.launcher_status.pack(anchor="w", pady=(8, 0))
        launch_actions = tk.Frame(launch_head, bg=C["glass"])
        launch_actions.pack(side="right", padx=(12, 0))
        self.launch_button = self.button(launch_actions, "▶  PLAY", self.launch_from_dashboard, primary=True)
        self.launch_button.pack(side="left", padx=3)
        self.stop_button = self.button(launch_actions, "■  STOP", self.stop_from_dashboard, danger=True)
        self.stop_button.pack(side="left", padx=3)
        self.button(launch_actions, "↻", self.refresh_launcher_status, compact=True).pack(side="left", padx=3)

        self.label(body, "PICHUSTRAP NO GARANTIZA AUMENTOS DE FPS. Los perfiles ajustan opciones permitidas de Sober y reducen calidad visual cuando corresponde.", size=8, color=C["subtle"], wraplength=900).pack(anchor="w", pady=(11, 3))

    # ---------- Performance ----------
    def _build_performance(self, body):
        self.section_heading(body, "Profile System 5.0",
            "Perfiles gráficos reversibles. MAX FPS no modifica VSync ni fuerza Vulkan/OpenGL.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(10, 8))
        actions = [
            ("NEW CUSTOM", self._new_profile), ("DUPLICATE", self._duplicate_selected_profile),
            ("EDIT JSON", self._edit_selected_profile), ("RENAME", self._rename_selected_profile),
            ("DELETE", self._delete_selected_profile), ("IMPORT", self._import_profile_file),
            ("EXPORT", self._export_selected_profile), ("RESTORE DEFAULTS", self._restore_default_profiles),
        ]
        for text, callback in actions:
            self.button(toolbar, text, callback, compact=True).pack(side="left", padx=(0, 4))
        self.profile_grid = tk.Frame(body, bg=C["bg"])
        self.profile_grid.pack(fill="x", pady=(4, 10))
        self._refresh_profile_cards()
        self.profile_detail = self.card(body, padding=14)
        self.profile_detail.pack(fill="x", pady=(4, 9))
        self.section_heading(self.profile_detail, "Profile engineering")
        self.label(self.profile_detail,
            "MAX FPS y MAX FPS EXTREME reducen carga gráfica mediante opciones locales permitidas. El cielo gris es opcional y reversible. No se cambia VSync ni se fuerza backend. Roblox puede ignorar cualquier flag que retire de su allowlist; ningún perfil garantiza FPS concretos.",
            size=8, color=C["muted"], wraplength=900, justify="left").pack(anchor="w", pady=(7, 0))
        controls = tk.Frame(body, bg=C["bg"])
        controls.pack(fill="x", pady=(2, 8))
        self.button(controls, "SIMULATE SELECTED", self.simulate, compact=True).pack(side="left", padx=(0, 5))
        self.button(controls, "COMPARE WITH CURRENT", self.compare, compact=True).pack(side="left", padx=5)
        self.button(controls, "COMPARE PROFILES", self._compare_profiles_dialog, compact=True).pack(side="left", padx=5)
        self.button(controls, "FPS COACH · IMPORT CSV", self.open_performance_coach, compact=True).pack(side="left", padx=5)
        self.button(controls, "PROFILE LAB · A/B CSV", self.open_profile_laboratory, compact=True).pack(side="left", padx=5)
        self.button(controls, "PROFILE INTELLIGENCE · READ ONLY", self.open_profile_intelligence, compact=True).pack(side="left", padx=5)
        self.button(controls, "OPTIMIZATION HISTORY", self.open_optimization_history, compact=True).pack(side="left", padx=5)
        self.button(controls, "PERFORMANCE INTELLIGENCE", self.open_performance_intelligence, compact=True).pack(side="left", padx=5)
        self.button(controls, "LOW-IMPACT DIAGNOSTIC · 2s", self.open_runtime_telemetry, compact=True).pack(side="left", padx=5)
        self.button(controls, "APPLY SELECTED", self.apply, primary=True, compact=True).pack(side="right")
        visual_row = tk.Frame(body, bg=C["bg"])
        visual_row.pack(fill="x", pady=(8, 4))
        self.section_heading(visual_row, "Optional visual reduction", "Cielo gris: cambio cosmético opcional, no una mejora de FPS garantizada.")
        self.button(visual_row, "ENABLE GRAY SKY", lambda: self._set_gray_sky(True), compact=True).pack(side="left", padx=(0, 5))
        self.button(visual_row, "RESTORE PREVIOUS SKY", lambda: self._set_gray_sky(False), compact=True).pack(side="left")
        self._build_fps_limiter(body)

    def open_performance_coach(self):
        from .services.performance_coach import build_performance_coach
        path = filedialog.askopenfilename(
            parent=self, title="Importar telemetría real de Roblox/Sober",
            filetypes=[("CSV de MangoHud", "*.csv"), ("Todos los archivos", "*.*")],
        )
        if not path:
            return
        try:
            report = analyze_fps_csv(path)
            hardware = snapshot()
            coach = build_performance_coach(report, hardware)
            lines = [
                f"Archivo: {coach['source_file']}",
                f"Muestras: {coach['sample_count']}",
                f"FPS promedio: {coach['average_fps']:.2f}",
                f"1% low: {coach['one_percent_low_fps'] if coach['one_percent_low_fps'] is not None else 'No disponible'}",
                f"Frametime P95/P99: {coach['p95_frametime_ms']} / {coach['p99_frametime_ms']} ms",
                "", "HALLAZGOS",
            ]
            for finding in coach["findings"]:
                lines.extend([
                    f"[{finding['severity'].upper()}] {finding['area']}",
                    f"Evidencia: {finding['evidence']}",
                    f"Siguiente paso: {finding['recommendation']}", "",
                ])
            lines.extend(["LIMITACIONES", *[f"• {item}" for item in coach["limitations"]],
                          "", coach["policy"]])
            messagebox.showinfo("PICHUSTRAP · FPS Coach", "\n".join(lines), parent=self)
        except Exception as exc:
            messagebox.showerror("FPS Coach", str(exc), parent=self)

    def open_runtime_telemetry(self):
        from .services.runtime_telemetry import collect_runtime_telemetry
        """Run a short read-only system telemetry sample off the Tk thread."""
        if self._runtime_telemetry_busy:
            messagebox.showinfo("System Telemetry", "Ya hay una captura de telemetría en curso.", parent=self)
            return
        if not messagebox.askyesno(
            "Diagnóstico puntual de bajo impacto · 2 segundos",
            "Esta captura es manual y puntual; no queda ejecutándose en segundo plano. "
            "Para evitar competir con Roblox/Sober, cerrá el juego antes de medir. "
            "Se consultarán CPU y RAM con dos lecturas separadas por 2 segundos; "
            "no se consultarán sensores GPU/térmicos en este modo. "
            "No se leen procesos ni se modifica ninguna configuración. ¿Continuar?",
            parent=self,
        ):
            return
        self._runtime_telemetry_busy = True

        def worker():
            try:
                result = collect_runtime_telemetry(
                    duration_seconds=2.0,
                    sample_interval=2.0,
                    include_optional_sensors=False,
                )
                self.after(0, lambda: self._show_runtime_telemetry(result, None))
            except Exception as exc:
                self.after(0, lambda error=str(exc): self._show_runtime_telemetry(None, error))

        threading.Thread(target=worker, name="pichustrap-runtime-telemetry", daemon=True).start()

    def _show_runtime_telemetry(self, result, error):
        self._runtime_telemetry_busy = False
        if error:
            messagebox.showerror("System Telemetry", error, parent=self)
            return
        if not result:
            return
        cpu = result["cpu"]
        memory = result["memory"]
        gpu = result["gpu"]
        thermal = result["thermal"]
        load = result["load"]
        lines = [
            f"Duración: {result['duration_seconds']:.1f} s",
            f"CPU agregada: {cpu['average_percent'] if cpu['average_percent'] is not None else 'No disponible'}% "
            f"({cpu['samples']} muestras)",
            f"RAM disponible: {memory['available_mb']} MB / {memory['total_mb']} MB ({memory['available_percent']}%)" if memory else "RAM disponible: No disponible",
            f"Load average 1m: {load['average_1m']} · por CPU lógica: {load['per_logical_cpu']}" if load['average_1m'] is not None else "Load average: No disponible",
            f"GPU ocupación: {gpu['average_busy_percent']}% ({gpu['samples']} lecturas)" if gpu['available'] else ("GPU ocupación: Omitida para reducir impacto" if not result["sampling"]["optional_sensors_enabled"] else "GPU ocupación: No expuesta por este controlador"),
            f"Máxima zona térmica: {thermal['maximum_exposed_celsius']} °C" if thermal['maximum_exposed_celsius'] is not None else ("Temperatura: Omitida para reducir impacto" if not result["sampling"]["optional_sensors_enabled"] else "Temperatura: No expuesta"),
            "", f"Estado: {result['status'].replace('_', ' ').upper()}", "", "HALLAZGOS",
        ]
        for finding in result["findings"]:
            lines.append(f"[{finding['level'].upper()}] {finding['area']}: {finding['evidence']}")
            lines.append(f"Interpretación: {finding['meaning']}")
        lines.extend(["", "LIMITACIONES", *[f"• {item}" for item in result["limitations"]], "", result["policy"]])
        messagebox.showinfo("PICHUSTRAP · System Telemetry", "\n".join(lines), parent=self)

    def open_profile_intelligence(self):
        """Show the existing static profile analyzer in a read-only GUI view."""
        from .services.profile_intelligence import analyze_profile_intelligence
        try:
            selected_id = self.profile.get()
            profile_data = get_profile(selected_id)
            report = analyze_profile_intelligence(profile_data)
        except Exception as exc:
            messagebox.showerror("Profile Intelligence", str(exc), parent=self)
            return

        window = tk.Toplevel(self)
        window.title(f"Profile Intelligence · {report.get('profile_name') or selected_id}")
        window.geometry("760x560")
        window.minsize(560, 400)
        window.configure(bg=C["bg"])
        window.transient(self)

        header = tk.Frame(window, bg=C["bg"])
        header.pack(fill="x", padx=16, pady=(14, 8))
        self.label(header, "PROFILE INTELLIGENCE", size=12, weight="bold").pack(anchor="w")
        self.label(
            header,
            f"Perfil: {report.get('profile_name') or selected_id} · "
            f"{report['issue_count']} hallazgo(s) · análisis estático",
            size=9, color=C["muted"],
        ).pack(anchor="w", pady=(4, 0))

        content = self.card(window, padding=10)
        content.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        output = tk.Text(
            content, bg=C["field"], fg=C["text"], insertbackground=C["text"],
            font=(MONO, 9), wrap="word", relief="flat", bd=0,
            padx=12, pady=10, height=18, state="normal",
        )
        scrollbar = ttk.Scrollbar(content, orient="vertical", command=output.yview,
                                  style="Pichu.Vertical.TScrollbar")
        output.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        output.pack(side="left", fill="both", expand=True)

        severity_labels = {"error": "ERROR", "warning": "ADVERTENCIA", "info": "INFORMACIÓN"}
        lines = []
        if report["issues"]:
            lines.append("HALLAZGOS")
            lines.append("=" * 52)
            for issue in report["issues"]:
                lines.extend([
                    f"[{severity_labels.get(issue['severity'], issue['severity'].upper())}] {issue['title']}",
                    issue["detail"],
                ])
                if issue.get("items"):
                    lines.append("Elementos: " + ", ".join(issue["items"]))
                if issue.get("recommendation"):
                    lines.append("Recomendación: " + issue["recommendation"])
                lines.append("")
        else:
            lines.extend(["SIN HALLAZGOS ESTÁTICOS DETECTADOS", "No se detectaron conflictos contemplados por este analizador.", ""])

        if report["visual_tradeoffs"]:
            lines.extend(["COMPROMISOS VISUALES", "=" * 52])
            for item in report["visual_tradeoffs"]:
                lines.append(f"- {item['detail']}")
            lines.append("")

        if report["unverified_flags"]:
            lines.extend(["FLAGS SIN VERIFICACIÓN LOCAL", "=" * 52])
            lines.extend(report["unverified_flags"])
            lines.append("")

        lines.extend([
            "LÍMITES Y SEGURIDAD",
            "=" * 52,
            report["policy"],
            "FPS: no medidos. Hardware: no consultado.",
            "Perfil modificado: no. Configuración escrita: no.",
        ])
        output.insert("1.0", "\n".join(lines))
        output.configure(state="disabled")

        footer = tk.Frame(window, bg=C["bg"])
        footer.pack(fill="x", padx=16, pady=(0, 14))
        self.button(footer, "CERRAR", window.destroy, compact=True).pack(side="right")

    def open_profile_laboratory(self):
        from .services.profile_laboratory import compare_profile_sessions
        """Compare two user-supplied in-game telemetry logs without blocking Tk."""
        if self._profile_lab_busy:
            messagebox.showinfo("Profile Laboratory", "Ya hay una comparación en curso.", parent=self)
            return
        before_path = filedialog.askopenfilename(
            parent=self, title="Elegir CSV de la sesión A (antes)",
            filetypes=[("CSV de MangoHud", "*.csv"), ("Todos los archivos", "*.*")],
        )
        if not before_path:
            return
        after_path = filedialog.askopenfilename(
            parent=self, title="Elegir CSV de la sesión B (después)",
            filetypes=[("CSV de MangoHud", "*.csv"), ("Todos los archivos", "*.*")],
        )
        if not after_path:
            return
        before_name = simpledialog.askstring("Profile Lab", "Nombre del perfil A:", initialvalue="Perfil A", parent=self)
        if before_name is None:
            return
        after_name = simpledialog.askstring("Profile Lab", "Nombre del perfil B:", initialvalue="Perfil B", parent=self)
        if after_name is None:
            return
        game = simpledialog.askstring("Profile Lab", "Juego (ej. Roblox):", initialvalue="Roblox", parent=self)
        if not game:
            return
        scene = simpledialog.askstring("Profile Lab", "Mapa/escena usada en ambas sesiones:", parent=self)
        if not scene:
            return
        resolution = simpledialog.askstring("Profile Lab", "Resolución (ej. 1280x720):", parent=self)
        if not resolution:
            return
        refresh = simpledialog.askstring("Profile Lab", "Frecuencia de pantalla en Hz (ej. 60):", parent=self)
        if not refresh:
            return
        confirmed = messagebox.askyesno(
            "Profile Lab · Control de condiciones",
            "¿Confirmás que ambas capturas se hicieron en la misma escena, resolución, frecuencia, "
            "condiciones de carga y configuración de juego? Si no estás seguro, elegí No.", parent=self,
        )
        context = {"game": game, "scene": scene, "resolution": resolution,
                   "display_hz": refresh, "conditions_confirmed": confirmed}
        self._profile_lab_busy = True

        def worker():
            try:
                before = analyze_fps_csv(before_path)
                after = analyze_fps_csv(after_path)
                result = compare_profile_sessions(before, after, before_profile=before_name,
                                                  after_profile=after_name, context=context)
                self.after(0, lambda: self._show_profile_laboratory_result(result, None))
            except Exception as exc:
                self.after(0, lambda error=str(exc): self._show_profile_laboratory_result(None, error))

        threading.Thread(target=worker, name="pichustrap-profile-lab", daemon=True).start()

    def _show_profile_laboratory_result(self, result, error):
        self._profile_lab_busy = False
        if error:
            messagebox.showerror("Profile Laboratory", error, parent=self)
            return
        verdicts = {
            "better_in_measured_metrics": "B muestra más métricas mejoradas que empeoradas.",
            "worse_in_measured_metrics": "B muestra más métricas empeoradas que mejoradas.",
            "mixed_results": "B presenta resultados mixtos.",
            "inconclusive": "Resultado inconcluso: no se confirmaron condiciones comparables o faltan datos.",
        }
        try:
            self.optimization_history.record_comparison(result)
        except Exception as exc:
            messagebox.showwarning("Optimization History", f"La comparación terminó, pero no se pudo guardar: {exc}", parent=self)
        lines = [f"A: {result['before_profile']} · {result['before_source']} · {result['before_samples']} muestras",
                 f"B: {result['after_profile']} · {result['after_source']} · {result['after_samples']} muestras",
                 "", f"Calidad de captura: {result['sample_quality'].upper()}",
                 f"Mínimo requerido: {result['minimum_samples_per_capture']} muestras por CSV",
                 *[f"Aviso: {reason}" for reason in result["quality_reasons"]],
                 "", verdicts[result["verdict"]], "", "COMPARACIÓN (B frente a A)"]
        for item in result["comparisons"]:
            if item["delta"] is None:
                lines.append(f"{item['label']}: No disponible")
            else:
                sign = "+" if item["delta"] > 0 else ""
                lines.append(f"{item['label']}: {item['before']:.2f} → {item['after']:.2f} ({sign}{item['delta']:.2f}; {item['interpretation']})")
        lines.extend(["", "LIMITACIONES", *[f"• {item}" for item in result["limitations"]],
                      "", "El laboratorio analiza CSV reales; no aplica cambios ni garantiza resultados futuros."])
        messagebox.showinfo("PICHUSTRAP · Profile Laboratory", "\n".join(lines), parent=self)

    def _refresh_profile_cards(self):
        for child in self.profile_grid.winfo_children():
            child.destroy()
        items = list_profiles()
        profile_ids = [item["id"] for item in items if item["id"] != "custom"]
        if hasattr(self, "quick_profile_box"):
            self.quick_profile_box.configure(values=profile_ids)
        if hasattr(self, "profile_box"):
            self.profile_box.configure(values=profile_ids)
        for idx, profile in enumerate(items):
            row, col = divmod(idx, 3)
            card = self.card(self.profile_grid, padding=13)
            card.grid(row=row, column=col, sticky="nsew", padx=(0 if col == 0 else 7, 0), pady=5)
            self.profile_grid.grid_columnconfigure(col, weight=1, uniform="profiles")
            accent = C["amber"] if profile.get("kind") == "custom" else C["green"]
            self.label(card, f"{idx + 1:02d}  /  {'CUSTOM' if not profile.get('is_builtin') else 'BUILT-IN'}",
                       size=7, color=C["muted"], weight="bold").pack(anchor="w")
            self.label(card, profile.get("name", profile["id"]).upper(), size=13,
                       color=accent, weight="bold").pack(anchor="w", pady=(7, 4))
            self.label(card, profile.get("description") or profile.get("label", ""), size=8,
                       color=C["muted"], wraplength=245, justify="left", height=3).pack(anchor="w", fill="x")
            self.label(card, f"v{profile.get('version', 1)}  ·  {profile.get('modified_at') or 'built-in'}",
                       size=7, color=C["subtle"]).pack(anchor="w", pady=(7, 8))
            buttons = tk.Frame(card, bg=C["glass"])
            buttons.pack(fill="x")
            if profile["id"] == "custom":
                self.button(buttons, "CREATE", lambda: self._new_profile(), primary=True, compact=True).pack(side="right")
            else:
                self.button(buttons, "SELECT", lambda p=profile["id"]: self._select_profile(p), compact=True).pack(side="left")
                self.button(buttons, "SIMULATE", lambda p=profile["id"]: self._simulate_profile(p), compact=True).pack(side="left", padx=3)
                self.button(buttons, "APPLY", lambda p=profile["id"]: self._apply_profile(p), primary=True, compact=True).pack(side="right")

    def _selected_profile(self):
        return self.profile.get().strip() or "balanced"

    def _new_profile(self):
        name = simpledialog.askstring("New custom profile", "Nombre del perfil:", parent=self)
        if not name:
            return
        description = simpledialog.askstring("New custom profile", "Descripción (opcional):", parent=self) or "Perfil personalizado."
        try:
            profile = create_profile(name, description=description)
            self.profile.set(profile["id"])
            set_last_selected_profile(profile["id"])
            self._refresh_profile_cards()
            self._update_profile_badge()
            messagebox.showinfo("Profile created", f"Se creó {profile['name']}. Editá sus ajustes con EDIT JSON.")
        except Exception as exc:
            messagebox.showerror("No se pudo crear el perfil", str(exc))

    def _duplicate_selected_profile(self):
        name = simpledialog.askstring("Duplicate profile", "Nombre de la copia:", parent=self)
        if not name:
            return
        try:
            profile = duplicate_profile(self._selected_profile(), name)
            self.profile.set(profile["id"])
            set_last_selected_profile(profile["id"])
            self._refresh_profile_cards()
            self._update_profile_badge()
            messagebox.showinfo("Profile duplicated", f"Creado: {profile['name']}")
        except Exception as exc:
            messagebox.showerror("No se pudo duplicar", str(exc))

    def _edit_selected_profile(self):
        try:
            profile = get_profile(self._selected_profile())
            if profile.get("is_builtin"):
                messagebox.showinfo("Perfil protegido", "Los perfiles predeterminados no se editan directamente. Usá DUPLICATE para crear una copia editable.")
                return
            payload = {"description": profile.get("description", ""), "settings": profile["settings"], "fflags": profile["fflags"]}
            window = tk.Toplevel(self)
            window.title(f"Edit profile — {profile['name']}")
            window.geometry("680x540")
            window.configure(bg=C["bg"])
            self.label(window, "PROFILE JSON · description / settings / fflags", color=C["green"], weight="bold").pack(anchor="w", padx=12, pady=10)
            editor = tk.Text(window, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                             font=(MONO, 9), wrap="none", undo=True)
            editor.pack(fill="both", expand=True, padx=12, pady=(0, 10))
            editor.insert("1.0", json.dumps(payload, ensure_ascii=False, indent=2))
            def save_changes():
                try:
                    updated = json.loads(editor.get("1.0", "end-1c"))
                    candidate = {"name": profile["name"], "description": updated.get("description", ""),
                                 "settings": updated.get("settings", {}), "fflags": updated.get("fflags", {}),
                                 "version": profile.get("version", 1) + 1}
                    errors = validate_profile(candidate)
                    if errors:
                        raise ValueError("\n".join(errors))
                    update_profile(profile["id"], description=candidate["description"],
                                   settings=candidate["settings"], fflags=candidate["fflags"])
                    self._refresh_profile_cards()
                    window.destroy()
                    messagebox.showinfo("Profile saved", "El perfil fue validado y guardado.")
                except Exception as exc:
                    messagebox.showerror("Perfil inválido", str(exc), parent=window)
            self.button(window, "VALIDATE & SAVE", save_changes, primary=True).pack(anchor="e", padx=12, pady=(0, 12))
        except Exception as exc:
            messagebox.showerror("No se pudo abrir el perfil", str(exc))

    def _rename_selected_profile(self):
        name = simpledialog.askstring("Rename profile", "Nuevo nombre:", parent=self)
        if not name:
            return
        try:
            updated = rename_profile(self._selected_profile(), name)
            self.profile.set(updated["id"])
            self._refresh_profile_cards()
            self._update_profile_badge()
        except Exception as exc:
            messagebox.showerror("No se pudo renombrar", str(exc))

    def _delete_selected_profile(self):
        selected = self._selected_profile()
        if not messagebox.askyesno("Delete profile", f"¿Eliminar el perfil personalizado '{selected}'? Los perfiles integrados están protegidos."):
            return
        try:
            delete_profile(selected)
            self.profile.set("balanced")
            self._refresh_profile_cards()
            self._update_profile_badge()
        except Exception as exc:
            messagebox.showerror("No se pudo eliminar", str(exc))

    def _import_profile_file(self):
        source = filedialog.askopenfilename(title="Import profile", filetypes=[("JSON profile", "*.json"), ("All files", "*")])
        if not source:
            return
        try:
            profile = import_profile_to_library(source)
            self.profile.set(profile["id"])
            set_last_selected_profile(profile["id"])
            self._refresh_profile_cards()
            self._update_profile_badge()
            messagebox.showinfo("Profile imported", f"Importado y validado: {profile['name']}. No se aplicó a Sober.")
        except Exception as exc:
            messagebox.showerror("Import failed", str(exc))

    def _export_selected_profile(self):
        target = filedialog.asksaveasfilename(title="Export profile", defaultextension=".json", filetypes=[("JSON profile", "*.json")])
        if not target:
            return
        try:
            export_profile(self._selected_profile(), target)
            messagebox.showinfo("Profile exported", target)
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def _restore_default_profiles(self):
        ids = ", ".join([p["name"] for p in list_profiles(include_custom=False)])
        messagebox.showinfo("Built-in profiles", f"Los perfiles predeterminados son inmutables y ya están disponibles:\n{ids}\n\nLos perfiles personalizados no se eliminaron.")

    def _compare_profiles_dialog(self):
        other = simpledialog.askstring("Compare profiles", "ID o nombre del segundo perfil:", parent=self)
        if not other:
            return
        try:
            rows = compare_profiles(self._selected_profile(), other)
            body = "\n".join(f"{key}: {left} → {right}" for key, left, right in rows[:50])
            if len(rows) > 50:
                body += f"\n… y {len(rows) - 50} diferencias más"
            messagebox.showinfo("Profile comparison",
                f"{self._selected_profile()} vs {other}\nDiferencias: {len(rows)}\n\n{body or 'Los perfiles son iguales.'}")
        except Exception as exc:
            messagebox.showerror("Profile comparison", str(exc))

    def _quick_switch_preview(self):
        selected = self.quick_profile_var.get()
        try:
            result = apply_profile(selected, dry_run=True)
            rows = compare_with_profile(selected)
            summary = "\n".join(f"{key}: {old} → {new}" for key, old, new in rows[:30])
            if len(rows) > 30:
                summary += f"\n… y {len(rows) - 30} cambios más"
            messagebox.showinfo("Quick Switch · Preview",
                f"Perfil: {result['label']}\nCambios detectados: {len(rows)}\n\n{summary or 'La configuración ya coincide.'}\n\nNo se modificó ningún archivo.")
        except Exception as exc:
            messagebox.showerror("No se pudo previsualizar", str(exc))

    def _quick_switch_apply(self):
        selected = self.quick_profile_var.get()
        self.profile.set(selected)
        self._apply_profile(selected)

    def _build_fps_limiter(self, parent):
        card = self.card(parent, padding=16)
        card.pack(fill="x", pady=(8, 12))
        self.section_heading(card, "FPS Limiter", "Elegí un objetivo de cuadros por segundo para Roblox/Sober")
        try:
            current_flags = load_config().get("fflags", {})
        except (OSError, ValueError):
            current_flags = {}
        # Missing FastFlag means unlimited; do not synthesize a 120 FPS cap.
        initial, custom = _fps_selector_state(current_flags)
        self.fps_limit.set(initial)
        self.fps_custom.set(custom)
        row = tk.Frame(card, bg=C["glass"])
        row.pack(fill="x", pady=(12, 4))
        self.label(row, "FPS TARGET", size=8, color=C["muted"], weight="bold").pack(side="left", padx=(0, 14))
        choices = ["30", "60", "90", "120", "144", "165", "240", "Personalizado", "Sin límite"]
        self.fps_box = ttk.Combobox(row, textvariable=self.fps_limit, values=choices, state="readonly", width=18, style="Pichu.TCombobox")
        self.fps_box.pack(side="left")
        self.label(row, "Valor manual (15–500):", size=8, color=C["muted"]).pack(side="left", padx=(18, 7))
        self.fps_entry = tk.Entry(row, textvariable=self.fps_custom, width=7, bg=C["field"], fg=C["text"], insertbackground=C["text"], relief="flat", highlightthickness=1, highlightbackground=C["border2"], font=(MONO, 10))
        self.fps_entry.pack(side="left", ipady=6)
        self.label(card, "Por defecto no se establece ningún límite. Solo se aplica un objetivo si lo elegís explícitamente aquí y guardás la configuración. ‘Sin límite’ elimina DFIntTaskSchedulerTargetFps. Es una FFlag no garantizada: Roblox/Sober puede ignorarla o cambiar su compatibilidad.", size=8, color=C["amber"], wraplength=880, justify="left").pack(anchor="w", pady=(10, 0))

    def _fps_flag_value(self):
        choice = self.fps_limit.get().strip()
        if choice == "Sin límite":
            return None
        raw = self.fps_custom.get().strip() if choice == "Personalizado" else choice
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise ValueError("El límite FPS debe ser un número entero entre 15 y 500.")
        if not 15 <= value <= 500:
            raise ValueError("El límite FPS debe estar entre 15 y 500.")
        return value

    def _select_profile(self, name):
        self.profile.set(name)
        try:
            set_last_selected_profile(name)
        except Exception as exc:
            messagebox.showwarning("Profile selection", f"No se pudo guardar la selección: {exc}")
        if hasattr(self, "quick_profile_var"):
            self.quick_profile_var.set(name)
        self._update_profile_badge()

    def _update_profile_badge(self):
        if hasattr(self, "metrics"):
            self.metrics["profile"][0].configure(text=self.profile.get().replace("_", " ").upper())

    def _simulate_profile(self, name):
        try:
            result = apply_profile(name, dry_run=True)
            messagebox.showinfo("Simulation", f"Perfil: {result['label']}\nFlags: {len(result['flags'])}\n\nNo se modificó ningún archivo.")
        except Exception as exc:
            messagebox.showerror("Simulation failed", str(exc))

    def _record_successful_profile_apply(self, name, result, before_config):
        """Persist a history event only after core.apply_profile completed successfully."""
        try:
            after_config = load_config()
            profile = get_profile(name)
            self.optimization_history.record_apply(
                profile, before_config, after_config, result.get("backup"), CONFIG_PATH, CURRENT_VERSION
            )
            return None
        except Exception as exc:
            # Applying the profile already succeeded; never misreport it as failed.
            return str(exc)

    def open_performance_intelligence(self):
        """Show repeated, context-matched evidence from imported MangoHud CSVs."""
        window = tk.Toplevel(self)
        window.title("PICHUSTRAP · Performance Intelligence")
        window.geometry("920x600")
        window.configure(bg=C["bg"])
        self.section_heading(window, "Performance Intelligence 2.0",
            "Tendencias por juego, escena, resolución y Hz. No existe un ganador universal.")
        listing = tk.Listbox(window, bg=C["field"], fg=C["text"], selectbackground=C["green_dim"],
                             relief="flat", font=(MONO, 9), height=22)
        listing.pack(fill="both", expand=True, padx=14, pady=10)
        try:
            report = build_performance_intelligence(self.optimization_history.comparisons())
            listing.insert("end", f"Comparaciones aceptadas: {report['accepted_comparisons']} · descartadas: {report['rejected_comparisons']}")
            listing.insert("end", f"Evidencia repetida mínima: {report['minimum_sessions']} comparaciones por perfil/contexto")
            listing.insert("end", "─" * 92)
            if not report["groups"]:
                listing.insert("end", "Todavía no hay suficientes comparaciones A/B CSV con condiciones confirmadas.")
            for group in report["groups"]:
                context = group["context"]
                listing.insert("end", f"CONTEXTO: {context['game']} | {context['scene']} | {context['resolution']} | {context['display_hz']} Hz")
                for profile in group["profiles"]:
                    status = "TENDENCIA PRELIMINAR" if profile["confidence"] == "preliminary_repeated_evidence" else "EVIDENCIA INSUFICIENTE"
                    listing.insert("end", f"  {profile['profile']} · {profile['sessions']} comparaciones · {status}")
                    guidance_labels = {
                        "insufficient_data": "DATOS INSUFICIENTES",
                        "high_variability": "RESULTADOS VARIABLES",
                        "repeatable_observation": "OBSERVACIÓN REPETIBLE (NO ES GANADOR)",
                    }
                    listing.insert("end", f"    Guía: {guidance_labels.get(profile.get('guidance'), 'SIN EVALUAR')} — {profile.get('guidance_reason', '')}")
                    for metric in profile["metrics"].values():
                        median = metric.get("median")
                        if metric.get("samples") and isinstance(median, (int, float)) and not isinstance(median, bool):
                            spread_val = metric.get("spread_percent")
                            spread = f" · dispersión {spread_val:.1f}%" if isinstance(spread_val, (int, float)) and not isinstance(spread_val, bool) else ""
                            listing.insert("end", f"    {metric.get('label', 'Métrica')}: mediana {median:.2f} · n={metric['samples']}{spread}")
                        else:
                            listing.insert("end", f"    {metric.get('label', 'Métrica')}: no disponible")
                listing.insert("end", "")
            listing.insert("end", "LIMITACIONES")
            for limitation in report["limitations"]:
                listing.insert("end", f"• {limitation}")
        except Exception as exc:
            listing.insert("end", f"No se pudo analizar el historial: {exc}")
        self.button(window, "CERRAR", window.destroy, compact=True).pack(anchor="e", padx=14, pady=(0, 12))

    def open_optimization_history(self):
        window = tk.Toplevel(self)
        window.title("PICHUSTRAP · Optimization History")
        window.geometry("900x560")
        window.configure(bg=C["bg"])
        self.section_heading(window, "Optimization History 2.0",
            "Aplicaciones reales, cambios antes/después y rollback validado mediante backups administrados.")
        listing = tk.Listbox(window, bg=C["field"], fg=C["text"], selectbackground=C["green_dim"],
                             relief="flat", font=(MONO, 9), height=15)
        listing.pack(fill="both", expand=True, padx=14, pady=10)
        events = []
        try:
            events = self.optimization_history.recent()
            comparisons = self.optimization_history.comparisons()
            regressions = self.optimization_history.regressions()
            self.label(window, f"{len(events)} aplicaciones · {len(comparisons)} comparaciones CSV reales · {len(regressions)} regresiones medidas", size=8, color=C['muted']).pack(anchor="w", padx=16)
            for event in events:
                backup = event.get("backup_name") or "SIN BACKUP · NO REVERSIBLE"
                listing.insert("end", f"{event['timestamp']}  |  {event['profile_name']}  |  {backup}")
            if not events:
                listing.insert("end", "Todavía no hay perfiles aplicados registrados.")
        except Exception as exc:
            listing.insert("end", f"No se pudo leer el historial: {exc}")
        toolbar = tk.Frame(window, bg=C["bg"])
        toolbar.pack(fill="x", padx=14, pady=(0, 12))
        def export_history(kind):
            ext = "json" if kind == "json" else "csv"
            destination = filedialog.asksaveasfilename(parent=window, title="Exportar Optimization History",
                defaultextension=f".{ext}", filetypes=[(ext.upper(), f"*.{ext}")],
                initialfile=f"pichustrap-optimization-history.{ext}")
            if not destination:
                return
            try:
                (self.optimization_history.export_json if kind == "json" else self.optimization_history.export_csv)(destination)
                messagebox.showinfo("Optimization History", "Historial exportado.", parent=window)
            except Exception as exc:
                messagebox.showerror("Exportación", str(exc), parent=window)
        def rollback_selected():
            selected = listing.curselection()
            if not selected or selected[0] >= len(events):
                messagebox.showwarning("Rollback", "Seleccioná un evento válido.", parent=window)
                return
            event = events[selected[0]]
            try:
                backup = self.optimization_history.validate_rollback_backup(event["id"], CONFIG_PATH)
                integrity = verify_backup(backup)
            except Exception as exc:
                messagebox.showerror("Rollback no disponible", str(exc), parent=window)
                return
            if sober_processes():
                messagebox.showwarning("Cerrá Sober", "Cerrá Sober/Roblox antes de revertir.", parent=window)
                return
            prompt = (f"Revertir la aplicación de {event['profile_name']}?\n\n"
                      f"Se restaurará el estado anterior desde {backup.name}.\n"
                      f"SHA-256 verificado: {integrity['sha256']}\n"
                      "La configuración actual se respaldará antes de restaurar.")
            if not messagebox.askyesno("Confirmar rollback", prompt, parent=window):
                return
            try:
                restore_backup(backup)
                self.refresh_all()
                messagebox.showinfo("Rollback", "Configuración anterior restaurada correctamente.", parent=window)
                window.destroy()
            except Exception as exc:
                messagebox.showerror("Rollback", str(exc), parent=window)
        self.button(toolbar, "EXPORT JSON", lambda: export_history("json"), compact=True).pack(side="left")
        self.button(toolbar, "EXPORT CSV", lambda: export_history("csv"), compact=True).pack(side="left", padx=6)
        self.button(toolbar, "ROLLBACK SELECTED", rollback_selected, primary=True, compact=True).pack(side="right")

    def _apply_profile(self, name):
        try:
            preview = apply_profile(name, dry_run=True)
            changes = compare_with_profile(name)
            from .services.profile_manager import get_profile
            from .services.performance_engine import analyze_profile_changes
            from .core import PROFILE_MANAGED_FFLAGS
            target_profile = get_profile(name)
            engine_report = analyze_profile_changes(
                load_config(), {"fflags": target_profile.get("fflags", {}),
                                "settings": target_profile.get("settings", {})},
                managed_flags=PROFILE_MANAGED_FFLAGS if target_profile.get("is_builtin") else frozenset())
            if sober_processes():
                messagebox.showwarning("Sober en ejecución", "Cerrá Sober y Roblox antes de modificar config.json.")
                return
            diff = "\n".join(f"{key}: {old} → {new}" for key, old, new in changes[:20])
            if len(changes) > 20:
                diff += f"\n… y {len(changes) - 20} cambios más"
            runtime_note = "\n\nNo se modificará VSync ni se forzará Vulkan/OpenGL." if preview["profile"].startswith("max_fps") else ""
            engine_notes = "\n".join(f"• {item}" for item in engine_report["warnings"])
            known_count = sum(1 for item in engine_report["flag_changes"]
                              if item["allowlist_status"] == "known_subset")
            warning = (f"Perfil: {preview['label']}\nCambios detectados: {len(changes)}"
                       f"\nFastFlags modificadas en subconjunto conocido: {known_count}"
                       f"\nFastFlags sin verificar: {len(engine_report['unverified_flags'])}\n\n"
                       f"{diff or 'La configuración ya coincide.'}\n\n{engine_notes}\n\n"
                       "Se creará una copia de seguridad si existe config.json. No se garantizan más FPS."
                       f"{runtime_note}\n\n¿Aplicar estos cambios?")
            if not messagebox.askyesno("Quick Switch · Confirmar cambios", warning):
                return
            before_config = load_config()
            result = apply_profile(name)
            history_error = self._record_successful_profile_apply(name, result, before_config)
            runtime_note = " Reiniciá Sober para que los ajustes gráficos tengan efecto."
            self.profile.set(name)
            if hasattr(self, "quick_profile_var"):
                self.quick_profile_var.set(name)
            self.refresh_all()
            history_note = f"\nAviso: no se pudo registrar el historial: {history_error}" if history_error else "\nRegistrado en Optimization History."
            messagebox.showinfo("Perfil aplicado", f"{result['label']}\nBackup: {result['backup'] or 'No existía configuración previa'}{runtime_note}{history_note}")
        except Exception as exc:
            messagebox.showerror("No se pudo aplicar", str(exc))

    def _set_gray_sky(self, enabled):
        action = "activar" if enabled else "restaurar"
        prompt = ("El cielo gris es cosmético y solo puede verse en experiencias con cielo predeterminado. "
                  "No garantiza más FPS. Se hará backup y se guardará la configuración. ¿Continuar?" if enabled
                  else "Se restaurará el valor previo de FFlagDebugSkyGray sin revertir otros cambios. ¿Continuar?")
        if not messagebox.askyesno("Cielo gris", prompt):
            return
        if sober_processes():
            messagebox.showwarning("Cerrá Sober", "Cerrá Sober/Roblox antes de modificar su configuración. Reiniciá el juego después del cambio.")
            return
        try:
            result = set_gray_sky(enabled)
            messagebox.showinfo("Cielo gris", f"{action.capitalize()} correctamente.\n{result['note']}\nReiniciá Sober para comprobar el cambio.")
        except Exception as exc:
            messagebox.showerror("Cielo gris", str(exc))

    def apply(self):
        self._apply_profile(self.profile.get())

    def simulate(self):
        self._simulate_profile(self.profile.get())

    def compare(self):
        try:
            rows = compare_with_profile(self.profile.get())
            messagebox.showinfo("Comparación", "\n".join(f"{k}: {a} → {b}" for k, a, b in rows) or "Sin diferencias.")
        except Exception as exc:
            messagebox.showerror("Comparación", str(exc))

    # ---------- FFlags Studio ----------
    def _build_fflags(self, body):
        self.section_heading(body, "FFlags Studio", "Editor de config.json · validación JSON segura · Roblox aplica una allowlist oficial de FFlags")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(11, 7))
        for text, fn, primary in [
            ("LOAD CONFIG", self.load_editor, False), ("VALIDATE", self.validate_editor, False),
            ("IMPORT JSON", self.import_json, False), ("EXPORT JSON", self.export_json, False),
            ("CUSTOM FLAGS INFO", self.custom_flags_info, False), ("SAVE WITH BACKUP", self.save_editor, True),
        ]:
            self.button(toolbar, text, fn, primary=primary, compact=True).pack(side="left", padx=(0, 5))
        editor_card = self.card(body, padding=8)
        editor_card.pack(fill="both", expand=True, pady=(0, 8))
        self.editor = tk.Text(
            editor_card, bg=C["field"], fg=C["text"], insertbackground=C["green"],
            selectbackground=C["green_dim"], relief="flat", bd=0,
            font=(MONO, 9), padx=12, pady=12, undo=True,
            height=18, wrap="word", highlightthickness=1, highlightbackground=C["border"],
        )
        self.editor.pack(fill="both", expand=True)
        self._editor_loaded = False
        self.editor_status = self.label(body, "Editor listo. Cargá la configuración para comenzar.", size=8, color=C["muted"])
        self.editor_status.pack(anchor="w", pady=(0, 6))

    def load_editor(self):
        try:
            data = load_config()
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", json.dumps(data, indent=2, ensure_ascii=False))
            self._editor_loaded = True
            self.editor_status.configure(text=f"Configuración cargada · {len(data.get('fflags', {}))} FFlags")
        except Exception as exc:
            messagebox.showerror("Load failed", str(exc))

    def validate_editor(self):
        data, errors = validate_config_text(self.editor.get("1.0", "end-1c"))
        if errors:
            self.editor_status.configure(text=f"Validación: {len(errors)} error(es)", fg=C["red"])
            messagebox.showerror("Validation failed", "\n".join(errors))
        else:
            flags = data.get("fflags", {})
            unverified = [name for name, status in classify_flags(flags).items() if status == "unverified"]
            outside_allowlist = sorted(set(flags) - ROBLOX_LOCAL_ALLOWLIST)
            summary = (f"JSON válido · {len(flags)} FFlags · {len(unverified)} sin esquema · "
                       f"{len(outside_allowlist)} fuera de allowlist")
            has_warnings = bool(unverified or outside_allowlist)
            self.editor_status.configure(text=summary, fg=C["amber"] if has_warnings else C["green"])
            detail = f"JSON válido. {len(flags)} FFlags."
            if unverified:
                preview = ", ".join(unverified[:8])
                suffix = f" y {len(unverified) - 8} más" if len(unverified) > 8 else ""
                detail += ("\n\nAviso: estas flags no tienen esquema tipado en Pichustrap. "
                           "Esto no confirma que Roblox/Sober las acepte ni que tengan efecto.\n" + preview + suffix)
            if outside_allowlist:
                preview = ", ".join(outside_allowlist[:8])
                suffix = f" y {len(outside_allowlist) - 8} más" if len(outside_allowlist) > 8 else ""
                detail += ("\n\nADVERTENCIA: estas flags no aparecen en la instantánea local de la allowlist "
                           "publicada por Roblox y podrían ser ignoradas. La lista puede cambiar. "
                           "Pichustrap no las borrará ni modificará automáticamente.\n" + preview + suffix)
            messagebox.showinfo("Validación", detail)
        return data, errors

    def save_editor(self):
        data, errors = self.validate_editor()
        if errors:
            return
        if sober_processes():
            messagebox.showwarning("Sober en ejecución", "Cerrá Sober y Roblox antes de guardar.")
            return
        if not messagebox.askyesno("Guardar config", "Se creará un backup antes de guardar. ¿Continuar?"):
            return
        try:
            with config_file_lock(CONFIG_PATH):
                backup = create_backup(CONFIG_PATH) if CONFIG_PATH.exists() else None
                atomic_write(CONFIG_PATH, data)
            self.refresh_all()
            messagebox.showinfo("Guardado", f"Configuración guardada.\nBackup: {backup or 'No existía configuración previa'}")
        except Exception as exc:
            messagebox.showerror("Save failed", str(exc))

    def import_json(self):
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            data = import_profile(path)
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", json.dumps(data, indent=2, ensure_ascii=False))
            self._editor_loaded = True
            self.editor_status.configure(text="Perfil importado y validado. Revisalo antes de guardar.")
        except Exception as exc:
            messagebox.showerror("Import failed", str(exc))

    def export_json(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            data, errors = validate_config_text(self.editor.get("1.0", "end-1c"))
            if errors:
                raise ValueError("\n".join(errors))
            safe_export(data, path)
            messagebox.showinfo("Export", "JSON exportado correctamente.")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def custom_flags_info(self):
        messagebox.showinfo(
            "Custom Fast Flags",
            "Pichustrap puede almacenar FFlags personalizadas si tienen un nombre simple y un valor JSON escalar. "
            "Pero Roblox aplica una allowlist oficial: las flags que no estén permitidas se ignoran aunque estén bien escritas. "
            "Sober considera las FFlags una configuración experimental y no recomienda depender de ellas. "
            "Usá solo flags documentadas, revisá la compatibilidad y conservá un backup antes de probarlas.",
        )

    # ---------- Sober native settings ----------
    def _build_extras(self, body):
        self.section_heading(body, "Performance Extras", "Opciones nativas documentadas de Sober. No modifica parámetros del sistema operativo.")
        card = self.card(body, padding=16)
        card.pack(fill="x", pady=(13, 9))
        self.label(card, "GRAPHICS OPTIMIZATION MODE", size=8, color=C["muted"], weight="bold").pack(anchor="w")
        ttk.Combobox(
            card, textvariable=self.graphics_mode, values=["performance", "balanced", "quality"],
            state="readonly", width=22, style="Pichu.TCombobox",
        ).pack(anchor="w", pady=(7, 15))
        for title, var, desc in [
            ("GameMode integration", self.gamemode, "Permite que Sober use su integración nativa con GameMode."),
            ("HiDPI scaling", self.hidpi, "Activa escalado de alta densidad de píxeles."),
            ("OpenGL compatibility backend", self.opengl, "Alternativa de compatibilidad; no implica más FPS."),
        ]:
            line = tk.Frame(card, bg=C["panel"])
            line.pack(fill="x", pady=5)
            tk.Checkbutton(
                line, text=title, variable=var, bg=C["panel"], fg=C["text"],
                activebackground=C["panel"], activeforeground=C["text"],
                selectcolor=C["field"], font=(FONT, 9, "bold"),
            ).pack(anchor="w")
            self.label(line, desc, size=8, color=C["muted"]).pack(anchor="w", padx=(25, 0))
        self.button(card, "APPLY SOBER OPTIONS  ·  BACKUP FIRST", self.apply_extras, primary=True).pack(anchor="w", pady=(12, 0))
        info = self.card(body, padding=13)
        info.pack(fill="x", pady=5)
        self.section_heading(info, "Read-only diagnostics")
        self.label(info, "Pichustrap detecta la disponibilidad de GameMode y Vulkan. No cambia governors, kernel parameters, servicios, controladores, swap ni permisos.", size=8, color=C["muted"], wraplength=850).pack(anchor="w", pady=(7, 0))

    def apply_extras(self):
        settings = {
            "graphics_optimization_mode": self.graphics_mode.get(),
            "enable_gamemode": self.gamemode.get(),
            "enable_hidpi": self.hidpi.get(),
            "use_opengl": self.opengl.get(),
        }
        if sober_processes():
            messagebox.showwarning("Sober en ejecución", "Cerrá Sober y Roblox antes de aplicar opciones.")
            return
        if not messagebox.askyesno("Confirmar opciones Sober", "Se creará un backup si existe config.json. ¿Aplicar?"):
            return
        try:
            result = apply_settings(settings, confirmed=True)
            self.refresh_all()
            messagebox.showinfo("Opciones aplicadas", f"Backup: {result['backup'] or 'No existía configuración previa'}")
        except Exception as exc:
            messagebox.showerror("Sober options", str(exc))

    # ---------- Texture Lab 4.0 ----------
    def _build_texture(self, body):
        self.section_heading(body, "Texture Lab 4.0", "Procesamiento individual o por lotes, presets y salida elegible. Los originales nunca se sobrescriben.")
        card = self.card(body, padding=16)
        card.pack(fill="x", pady=(13, 9))
        self.label(card, "SOURCE IMAGES", size=8, color=C["muted"], weight="bold").pack(anchor="w")
        pathrow = tk.Frame(card, bg=C["panel"])
        pathrow.pack(fill="x", pady=(6, 14))
        entry = tk.Entry(pathrow, textvariable=self.texture_path, bg=C["field"], fg=C["text"], insertbackground=C["green"], relief="flat", font=(FONT, 9))
        entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self.button(pathrow, "SELECT IMAGES", self.choose_image, compact=True).pack(side="right")
        options = tk.Frame(card, bg=C["panel"])
        options.pack(fill="x")
        for title, var, values in [
            ("PRESET", self.texture_preset, ["Potato 24×24", "Low 32×32", "Balanced 64×64", "Custom"]),
            ("PALETTE COLORS", self.colors, [2, 4, 8, 16, 32, 64, 128, 256]),
            ("WIDTH", self.width, [8, 16, 24, 32, 48, 64, 96, 128, 256]),
            ("HEIGHT", self.height, [8, 16, 24, 32, 48, 64, 96, 128, 256]),
        ]:
            group = tk.Frame(options, bg=C["panel"])
            group.pack(side="left", padx=(0, 15))
            self.label(group, title, size=7, color=C["muted"], weight="bold").pack(anchor="w")
            combo = ttk.Combobox(group, textvariable=var, values=values, state="readonly", width=13 if title == "PRESET" else 9, style="Pichu.TCombobox")
            combo.pack(anchor="w", pady=(5, 0))
            if title == "PRESET":
                combo.bind("<<ComboboxSelected>>", lambda _e: self._apply_texture_preset())
        tk.Checkbutton(card, text="Convert to grayscale", variable=self.gray, bg=C["panel"],
            fg=C["text"], activebackground=C["panel"], selectcolor=C["field"], font=(FONT, 9)).pack(anchor="w", pady=12)
        outrow = tk.Frame(card, bg=C["panel"])
        outrow.pack(fill="x", pady=(0, 12))
        self.label(outrow, "OUTPUT DIRECTORY", size=7, color=C["muted"], weight="bold").pack(anchor="w")
        outline = tk.Frame(outrow, bg=C["panel"])
        outline.pack(fill="x", pady=(5, 0))
        tk.Entry(outline, textvariable=self.texture_output, bg=C["field"], fg=C["text"], relief="flat", font=(FONT, 8)).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self.button(outline, "BROWSE", self.choose_texture_output, compact=True).pack(side="right")
        self.button(card, "GENERATE TEXTURE PACK(S)", self.generate_texture, primary=True).pack(anchor="w")
        self.texture_status = self.label(body, "Seleccioná una o varias imágenes para empezar.", size=8, color=C["muted"], wraplength=850)
        self.texture_status.pack(anchor="w", pady=8)

    def _apply_texture_preset(self):
        presets = {"Potato 24×24": (24, 24, 4), "Low 32×32": (32, 32, 16), "Balanced 64×64": (64, 64, 64)}
        values = presets.get(self.texture_preset.get())
        if values:
            self.width.set(values[0]); self.height.set(values[1]); self.colors.set(values[2])

    def choose_image(self):
        paths = filedialog.askopenfilenames(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"), ("All files", "*")])
        if paths:
            self.texture_files = list(paths)
            self.texture_path.set(f"{len(paths)} imagen(es) seleccionada(s): " + ", ".join(Path(p).name for p in paths[:3]))
            if len(paths) > 3:
                self.texture_path.set(self.texture_path.get() + f" y {len(paths)-3} más")

    def choose_texture_output(self):
        folder = filedialog.askdirectory(initialdir=self.texture_output.get() or str(OUTPUT_DIR), mustexist=False)
        if folder:
            self.texture_output.set(folder)

    def generate_texture(self):
        try:
            paths = self.texture_files or ([self.texture_path.get()] if self.texture_path.get() and Path(self.texture_path.get()).is_file() else [])
            if not paths:
                raise ValueError("Seleccioná una o varias imágenes primero.")
            results = batch_process(paths, size=(self.width.get(), self.height.get()),
                colors=self.colors.get(), grayscale=self.gray.get(), output_dir=self.texture_output.get())
            self.texture_status.configure(text=f"{len(results)} PNG creado(s). Originales preservados. Salida: {self.texture_output.get()}", fg=C["green"])
            messagebox.showinfo("Texture Lab 4.0", "Archivos generados:\n" + "\n".join(str(path) for path in results))
        except Exception as exc:
            messagebox.showerror("Texture Lab", str(exc))

    # ---------- Theme Studio ----------
    def _build_theme_studio(self, body):
        self.section_heading(body, "Theme Studio", "Elegí la identidad visual de Pichustrap. El tema se guarda aparte de la configuración de Sober.")
        card = self.card(body, padding=16)
        card.pack(fill="x", pady=(13, 9))
        self.label(card, "AVAILABLE THEMES", size=8, color=C["muted"], weight="bold").pack(anchor="w")
        for theme_id, theme in THEMES.items():
            row = tk.Frame(card, bg=C["panel"])
            row.pack(fill="x", pady=7)
            tk.Radiobutton(row, text=theme["name"], variable=self.theme_choice, value=theme_id,
                bg=C["panel"], fg=C["text"], activebackground=C["panel"], activeforeground=C["green_hi"],
                selectcolor=C["field"], font=(FONT, 9, "bold")).pack(side="left")
            self.label(row, theme["description"], size=8, color=C["muted"]).pack(side="left", padx=12)
            swatches = tk.Frame(row, bg=C["panel"])
            swatches.pack(side="right")
            for color in (theme["palette"]["bg"], theme["palette"]["panel"], theme["palette"]["green"], theme["palette"]["text"]):
                tk.Frame(swatches, bg=color, width=22, height=18, highlightthickness=1, highlightbackground=C["border"]).pack(side="left", padx=2)
        current = THEMES[get_theme()]
        self.theme_current = self.label(body, f"Tema activo al iniciar: {current['name']}", size=8, color=C["muted"])
        self.theme_current.pack(anchor="w", pady=(4, 8))
        self.button(body, "SAVE & APPLY THEME", self.apply_selected_theme, primary=True).pack(anchor="w")
        self.label(body, "Por estabilidad, el cambio se aplica al reiniciar Pichustrap. No modifica colores ni archivos de Roblox/Sober.",
            size=8, color=C["subtle"], wraplength=850).pack(anchor="w", pady=(9, 0))

    def apply_selected_theme(self):
        theme_id = self.theme_choice.get()
        try:
            target = set_theme(theme_id)
        except Exception as exc:
            messagebox.showerror("Theme Studio", f"No se pudo guardar el tema: {exc}")
            return
        name = THEMES[theme_id]["name"]
        if messagebox.askyesno("Tema guardado", f"{name} se guardó correctamente en:\n{target}\n\n¿Cerrar Pichustrap para aplicar el tema al próximo inicio?"):
            self.destroy()
        else:
            self.theme_current.configure(text=f"Tema guardado para el próximo inicio: {name}")

    # ---------- Mod Manager: safe local package library ----------
    def _build_mod_manager(self, body):
        self.section_heading(body, "Mod Manager", "Instalación segura de assets mediante el asset_overlay documentado de Sober.")
        info = self.card(body, padding=13)
        info.pack(fill="x", pady=(12, 9))
        self.label(info, "SOBER ASSET OVERLAY · INSTALACIÓN CON PROTECCIONES", size=8, color=C["green"], weight="bold").pack(anchor="w")
        self.label(info, "Los ZIP se validan primero y se instalan en asset_overlay, el mecanismo documentado por VinegarHQ. Pichustrap nunca sobrescribe assets existentes; la desinstalación comprueba hashes y conserva archivos que hayan sido modificados después.", size=8, color=C["muted"], wraplength=850).pack(anchor="w", pady=(6, 0))
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(3, 8))
        self.button(toolbar, "IMPORT MOD ZIP", self.import_mod_zip, primary=True).pack(side="left", padx=(0, 6))
        self.button(toolbar, "INSTALL SELECTED", self.install_selected_mod, primary=True).pack(side="left", padx=6)
        self.button(toolbar, "UNINSTALL SELECTED", self.uninstall_selected_mod, danger=True).pack(side="left", padx=6)
        self.button(toolbar, "REMOVE FROM LIBRARY", self.remove_selected_mod, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "VIEW CONTENT", self.inspect_selected_mod, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "SAVE AS COLLECTION · MULTI-SELECT", self.save_selected_mod_collection, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "VIEW COLLECTIONS · MANAGE", self.manage_mod_collections, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "REFRESH", self.refresh_mod_packages, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "LOAD COMMUNITY CATALOG JSON", self.load_community_catalog, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "BROWSE CATALOG", self.browse_community_catalog, compact=True).pack(side="left", padx=6)
        self.button(toolbar, "MANAGE CATALOG SOURCES", self.manage_community_sources, compact=True).pack(side="left", padx=6)
        panel = self.card(body, padding=10)
        panel.pack(fill="both", expand=True)
        search_row = tk.Frame(panel, bg=C["bg"])
        search_row.pack(fill="x", pady=(0, 7))
        self.mod_search_var = tk.StringVar()
        self.mod_search_var.trace_add("write", lambda *_: self.filter_mod_packages())
        self.mod_search_entry = tk.Entry(search_row, textvariable=self.mod_search_var, bg=C["field"], fg=C["text"],
            insertbackground=C["text"], relief="flat", font=(MONO, 9))
        self.mod_search_entry.pack(fill="x", ipady=7)
        self.mod_search_entry.insert(0, "")
        self.mod_list = tk.Listbox(panel, bg=C["field"], fg=C["text"], selectbackground=C["green_dim"],
            selectforeground=C["text"], relief="flat", highlightthickness=1, highlightbackground=C["border"],
            font=(MONO, 9), height=12, activestyle="none", selectmode=tk.EXTENDED)
        self.mod_list.pack(fill="both", expand=True)
        self.mod_status = self.label(body, "Biblioteca lista para importar paquetes ZIP.", size=8, color=C["muted"])
        self.mod_status.pack(anchor="w", pady=(8, 4))
        self.label(body, "Categorías inferidas por rutas/extensiones. La compatibilidad con una versión concreta de Roblox no se puede confirmar automáticamente.", size=8, color=C["subtle"], wraplength=850).pack(anchor="w", pady=(0, 5))
        self.label(body, f"Destino Sober: {sober_overlay_directory()}\nInstalación sin sobrescrituras: si un asset ya existe, se cancela. La desinstalación solo borra archivos cuyo hash siga coincidiendo con el instalado; los archivos modificados se conservan.", size=8, color=C["subtle"], wraplength=850).pack(anchor="w", pady=(3, 8))
        self._mod_packages = []
        self._visible_mod_packages = []
        self._community_catalog = None
        self.refresh_mod_packages()

    def load_community_catalog(self):
        """Load and validate a user-selected local JSON catalog; never fetch or install."""
        path = filedialog.askopenfilename(
            title="Cargar catálogo comunitario (JSON)",
            filetypes=[("JSON catalogs", "*.json"), ("All files", "*")],
        )
        if not path:
            return
        try:
            with Path(path).open("rb") as stream:
                raw = stream.read(MAX_CATALOG_BYTES + 1)
            catalog = validate_catalog_document(raw)
            source = add_or_update_source(raw, origin=path)
            self._community_catalog = catalog
            self.mod_status.configure(
                text=(f'Catálogo cargado: {catalog["name"]} · {catalog["publisher"]} · '
                      f'{len(catalog["mods"])} mods · TODOS NO VERIFICADOS'),
                fg=C["green"],
            )
            messagebox.showinfo(
                "Catálogo cargado",
                f'Catálogo: {catalog["name"]}\nPublicador declarado: {catalog["publisher"]}\n'
                f'Entradas: {len(catalog["mods"])}\n\n'
                f"Fuente local {'actualizada' if source['updated'] else 'guardada'} en el registro.\n"
                "Los metadatos no están verificados. Cargar el catálogo no descarga ni instala archivos.\n\n"
                + catalog["notice"],
            )
        except Exception as exc:
            self._community_catalog = None
            messagebox.showerror("Catálogo inválido", str(exc))

    def manage_community_sources(self):
        """Manage validated local catalog snapshots; removal never touches mod packages."""
        try:
            sources = list_sources()
        except Exception as exc:
            messagebox.showerror("Fuentes comunitarias", str(exc))
            return
        window = tk.Toplevel(self)
        window.title("Fuentes comunitarias")
        window.geometry("760x430")
        window.configure(bg=C["bg"])
        window.transient(self)
        self.label(window, "CATÁLOGOS LOCALES GUARDADOS", size=11, weight="bold").pack(anchor="w", padx=14, pady=(14, 5))
        self.label(window, "Se guardan copias de metadatos validados. No se consultan automáticamente ni se consideran fuentes confiables.",
                   size=8, color=C["muted"], wraplength=710).pack(anchor="w", padx=14, pady=(0, 10))
        columns = ("name", "publisher", "mods", "origin", "trust")
        tree = ttk.Treeview(window, columns=columns, show="headings", height=12, selectmode="browse")
        for col, title, width in (("name", "CATÁLOGO", 180), ("publisher", "PUBLICADOR DECLARADO", 170),
                                  ("mods", "MODS", 55), ("origin", "ARCHIVO DE ORIGEN", 180), ("trust", "CONFIANZA", 90)):
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor="w")
        tree.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        for source in sources:
            catalog = source["catalog"]
            tree.insert("", "end", iid=source["id"], values=(catalog["name"], catalog["publisher"],
                len(catalog["mods"]), source["origin"] or "Importado", "NO VERIFICADO"))
        footer = tk.Frame(window, bg=C["bg"])
        footer.pack(fill="x", padx=14, pady=(0, 14))

        def selected_source():
            selected = tree.selection()
            return next((item for item in sources if selected and item["id"] == selected[0]), None)

        def open_source():
            source = selected_source()
            if not source:
                messagebox.showwarning("Fuentes", "Seleccioná una fuente.", parent=window)
                return
            self._community_catalog = source["catalog"]
            window.destroy()
            self.browse_community_catalog()

        def delete_source():
            source = selected_source()
            if not source:
                messagebox.showwarning("Fuentes", "Seleccioná una fuente.", parent=window)
                return
            catalog = source["catalog"]
            if not messagebox.askyesno("Eliminar fuente", f'¿Quitar "{catalog["name"]}" del registro local?\n\nLos paquetes de la biblioteca no se modificarán.', parent=window):
                return
            try:
                remove_source(source["id"])
                sources.remove(source)
                tree.delete(source["id"])
            except Exception as exc:
                messagebox.showerror("Fuentes", str(exc), parent=window)

        self.button(footer, "ABRIR CATÁLOGO", open_source, primary=True).pack(side="left")
        self.button(footer, "QUITAR FUENTE", delete_source, danger=True).pack(side="left", padx=8)
        self.button(footer, "CERRAR", window.destroy, compact=True).pack(side="right")

    def browse_community_catalog(self):
        catalog = getattr(self, "_community_catalog", None)
        if not catalog:
            messagebox.showwarning("Catálogo", "Primero cargá un catálogo JSON local y válido.")
            return
        window = tk.Toplevel(self)
        window.title(f'Catálogo · {catalog["name"]}')
        window.geometry("920x560")
        window.configure(bg=C["bg"])
        window.transient(self)
        header = tk.Frame(window, bg=C["bg"])
        header.pack(fill="x", padx=14, pady=(14, 8))
        self.label(header, f'{catalog["name"]} · Publicador declarado: {catalog["publisher"]}',
                   size=11, weight="bold").pack(anchor="w")
        self.label(header, "NO VERIFICADO · La identidad del publicador no está comprobada. La descarga requiere confirmación y solo importa a la biblioteca; nunca instala automáticamente.",
                   size=8, color=C["red"], wraplength=870).pack(anchor="w", pady=(5, 8))
        filters = tk.Frame(window, bg=C["bg"])
        filters.pack(fill="x", padx=14, pady=(0, 8))
        query_var = tk.StringVar()
        query = tk.Entry(filters, textvariable=query_var, bg=C["field"], fg=C["text"],
                         insertbackground=C["text"], relief="flat", font=(MONO, 9))
        query.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        category_var = tk.StringVar(value="Todas")
        categories = ["Todas"] + sorted({item["category"] for item in catalog["mods"]})
        combo = ttk.Combobox(filters, textvariable=category_var, values=categories,
                             state="readonly", width=24)
        combo.pack(side="left")
        columns = ("name", "version", "author", "category", "size", "compat")
        tree = ttk.Treeview(window, columns=columns, show="headings", height=16)
        headings = {"name": "MOD", "version": "VERSIÓN", "author": "AUTOR DECLARADO",
                    "category": "CATEGORÍA", "size": "TAMAÑO", "compat": "COMPATIBILIDAD"}
        widths = {"name": 190, "version": 75, "author": 130, "category": 150, "size": 90, "compat": 170}
        for col in columns:
            tree.heading(col, text=headings[col])
            tree.column(col, width=widths[col], anchor="w")
        tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        footer = tk.Frame(window, bg=C["bg"])
        footer.pack(fill="x", padx=14, pady=(0, 12))
        status = self.label(footer, "", size=8, color=C["muted"])
        status.pack(side="left", fill="x", expand=True)

        def download_selected():
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("Catálogo", "Seleccioná un mod de la lista.", parent=window)
                return
            entry = next((item for item in catalog["mods"] if item["id"] == selected[0]), None)
            if entry is None:
                messagebox.showerror("Catálogo", "La selección ya no está disponible.", parent=window)
                return
            if not messagebox.askyesno(
                "Descargar paquete comunitario",
                f'¿Descargar e importar "{entry["name"]}" ({entry["size_bytes"] / (1024 * 1024):.2f} MiB)?\n\n'
                "Se comprobarán tamaño y SHA-256 antes de importarlo. El ZIP pasará por el validador local.\n"
                "No se instalará ni ejecutará. HTTPS/hash no verifican al autor ni garantizan que el mod sea seguro.",
                parent=window,
            ):
                return
            try:
                with tempfile.TemporaryDirectory(prefix="pichustrap-community-") as temporary:
                    archive_path = Path(temporary) / "community-mod.zip"
                    result = download_catalog_package(entry, archive_path)
                    imported = import_package(archive_path, source_metadata={
                        "catalog_name": catalog["name"], "publisher": catalog["publisher"],
                        "mod_id": entry["id"], "version": entry["version"], "sha256": result["sha256"],
                    })
                self.refresh_mod_packages()
                self.mod_status.configure(
                    text=f'Descargado e importado: {imported["name"]} · {imported["file_count"]} archivos · SHA-256 correcto · solo biblioteca local.',
                    fg=C["green"],
                )
                messagebox.showinfo(
                    "Paquete agregado",
                    f'Paquete: {imported["name"]}\nTamaño: {result["size_bytes"]:,} bytes\nSHA-256: {result["sha256"]}\n\n'
                    "El ZIP fue validado e importado a la biblioteca local. No se instaló ni ejecutó.\n"
                    "El autor y la seguridad del contenido siguen sin verificarse.",
                    parent=window,
                )
            except Exception as exc:
                messagebox.showerror("Descarga comunitaria", str(exc), parent=window)

        def refresh(*_):
            selected_category = "" if category_var.get() == "Todas" else category_var.get()
            try:
                rows = search_catalog(catalog, query_var.get(), selected_category)
            except ValueError as exc:
                status.configure(text=str(exc), fg=C["red"])
                return
            tree.delete(*tree.get_children())
            for item in rows:
                compatibility = (f'Declarada: {item["game_version"]} (sin verificar)'
                                  if item["game_version"] else "Desconocida")
                tree.insert("", "end", iid=item["id"], values=(item["name"], item["version"], item["author"],
                    item["category"], f'{item["size_bytes"] / (1024 * 1024):.2f} MiB', compatibility))
            status.configure(text=f"{len(rows)} de {len(catalog['mods'])} entradas · URLs y hashes aún no comprobados")

        query_var.trace_add("write", refresh)
        category_var.trace_add("write", refresh)
        def compare_library():
            try:
                rows = compare_catalog_with_library(catalog, list_packages())
                labels = {
                    "not_imported": "NO IMPORTADO", "current_hash_present": "HASH ACTUAL YA IMPORTADO",
                    "update_available": "ACTUALIZACIÓN DISPONIBLE", "hash_changed_same_version": "ALERTA: HASH CAMBIÓ EN LA MISMA VERSIÓN",
                    "comparison_unknown": "COMPARACIÓN DESCONOCIDA", "catalog_not_newer": "CATÁLOGO NO MÁS NUEVO",
                }
                lines = [f'{row["name"]} · {row["catalog_version"]}: {labels[row["status"]]}' for row in rows]
                messagebox.showinfo("Comparación con biblioteca", "\n".join(lines) + "\n\nNo se descargó ni instaló nada. Las versiones anteriores permanecen en la biblioteca. Todas las fuentes y compatibilidades siguen sin verificar.", parent=window)
            except Exception as exc:
                messagebox.showerror("Comparación", str(exc), parent=window)

        self.button(footer, "COMPARE LIBRARY", compare_library, compact=True).pack(side="right", padx=(8, 0))
        self.button(footer, "DESCARGAR E IMPORTAR", download_selected, primary=True).pack(side="right", padx=(8, 0))
        self.button(footer, "CERRAR", window.destroy, compact=True).pack(side="right")
        refresh()

    def filter_mod_packages(self):
        if not hasattr(self, "mod_list"):
            return
        query = self.mod_search_var.get().strip().casefold()
        installed_ids = {item["id"] for item in list_installed_packages()}
        self._visible_mod_packages = [item for item in self._mod_packages
            if not query or query in item["name"].casefold()
            or query in " ".join(item.get("categories", [])).casefold()
            or any(query in path.casefold() for path in item.get("paths", []))]
        self.mod_list.delete(0, tk.END)
        for item in self._visible_mod_packages:
            size_mb = item["size_bytes"] / (1024 * 1024)
            status = "INSTALADO" if item["id"] in installed_ids else "BIBLIOTECA"
            category = ", ".join(item.get("categories", ["Sin categoría"]))
            self.mod_list.insert(tk.END, f'{item["name"]}  |  {category}  |  {item["file_count"]} archivos  |  {size_mb:.2f} MiB  |  {status}')

    def refresh_mod_packages(self):
        if not hasattr(self, "mod_list"):
            return
        try:
            self._mod_packages = list_packages()
            installed_ids = {item["id"] for item in list_installed_packages()}
            self.filter_mod_packages()
            self.mod_status.configure(text=f"{len(self._mod_packages)} paquete(s) en biblioteca · {len(installed_ids)} instalado(s). Los cambios se aplican al reiniciar Sober.", fg=C["muted"])
        except Exception as exc:
            self.mod_status.configure(text=f"No se pudo leer la biblioteca: {exc}", fg=C["red"])

    def import_mod_zip(self):
        archive = filedialog.askopenfilename(title="Importar paquete de mod", filetypes=[("ZIP archives", "*.zip"), ("All files", "*")])
        if not archive:
            return
        try:
            item = import_package(archive)
            self.refresh_mod_packages()
            self.mod_status.configure(text=f'Importado: {item["name"]} · {item["file_count"]} archivos. Guardado solo en la biblioteca local.', fg=C["green"])
            messagebox.showinfo("Mod Manager", "Paquete importado y validado.\n\nNo se instaló ni activó en Sober/Roblox.")
        except Exception as exc:
            messagebox.showerror("Mod Manager", str(exc))

    def inspect_selected_mod(self):
        selection = self.mod_list.curselection() if hasattr(self, "mod_list") else ()
        if not selection:
            messagebox.showwarning("Mod Manager", "Seleccioná un paquete de la biblioteca.")
            return
        item = self._visible_mod_packages[selection[0]]
        try:
            details = inspect_package(item["id"])
            lines = [f'Paquete: {details["name"]}', f'Archivos: {details["file_count"]}',
                     f'Tamaño: {details["size_bytes"] / (1024 * 1024):.2f} MiB', "",
                     "CONTENIDO (ruta · tamaño)"]
            lines.extend(f'{entry["path"]} · {entry["size_bytes"]:,} bytes' for entry in details["files"][:60])
            if len(details["files"]) > 60:
                lines.append(f'… y {len(details["files"]) - 60} archivo(s) más.')
            lines.extend(["", "REVISIÓN PREVIA"])
            for finding in details["review_findings"]:
                lines.append(f'[{finding["level"].upper()}] {finding["message"]}')
                if finding.get("examples"):
                    lines.append(f'  Ejemplos: {finding["examples"]}')
            lines.extend(["", details["review_notice"],
                          "La vista verifica hashes e inventario; revisá el contenido y confiá en el origen antes de instalar."])
            messagebox.showinfo("Contenido del mod", "\n".join(lines))
        except Exception as exc:
            messagebox.showerror("Mod Manager", f"No se pudo inspeccionar el paquete: {exc}")

    def save_selected_mod_collection(self):
        selection = self.mod_list.curselection() if hasattr(self, "mod_list") else ()
        if not selection:
            messagebox.showwarning("Mod Manager", "Seleccioná uno o más paquetes de la biblioteca.")
            return
        selected = [self._visible_mod_packages[index] for index in selection]
        package_ids = [item["id"] for item in selected]
        name = simpledialog.askstring(
            "Guardar colección",
            f"Nombre para la colección ({len(package_ids)} paquetes seleccionados):",
            parent=self,
        )
        if name is None:
            return
        try:
            saved = save_collection(name, package_ids)
            self.mod_status.configure(
                text=f'Colección guardada: {saved["name"]} · {saved["package_count"]} paquete(s). No se instaló nada.',
                fg=C["green"],
            )
            messagebox.showinfo(
                "Mod Manager",
                f'Colección "{saved["name"]}" guardada con {saved["package_count"]} paquetes. '
                "Guardar una colección no instala ni activa mods.",
            )
        except Exception as exc:
            messagebox.showerror("Mod Manager", str(exc))

    def view_mod_collections(self):
        # Backwards-compatible entry point for the collection manager.
        self.manage_mod_collections()

    def manage_mod_collections(self):
        """Manage collection metadata and membership; never installs packages."""
        try:
            collections = list_collections()
        except Exception as exc:
            messagebox.showerror("Colecciones", f"No se pudieron leer las colecciones: {exc}")
            return
        if not collections:
            messagebox.showinfo("Colecciones", "Todavía no hay colecciones guardadas.")
            return

        window = tk.Toplevel(self)
        window.title("Administrar colecciones de mods")
        window.geometry("760x500")
        window.configure(bg=C["bg"])
        window.transient(self)
        window.grab_set()
        self.label(window, "COLECCIONES LOCALES", size=10, color=C["green"], weight="bold").pack(anchor="w", padx=14, pady=(14, 6))
        body = tk.Frame(window, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=14, pady=6)
        left = tk.Frame(body, bg=C["bg"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = tk.Frame(body, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)
        listing = tk.Listbox(left, bg=C["field"], fg=C["text"], selectbackground=C["green_dim"],
            relief="flat", font=(MONO, 9), activestyle="none", height=15)
        listing.pack(fill="both", expand=True)
        details = tk.Text(right, bg=C["field"], fg=C["text"], relief="flat", wrap="word",
            font=(MONO, 9), height=15, state="disabled")
        details.pack(fill="both", expand=True)
        current = {"items": collections}

        def render_list():
            listing.delete(0, tk.END)
            for item in current["items"]:
                listing.insert(tk.END, f'{item["name"]}  [{item["available_count"]}/{item["package_count"]}]')
            if current["items"]:
                listing.selection_set(0)
                render_details()

        def selected():
            indexes = listing.curselection()
            return current["items"][indexes[0]] if indexes else None

        def render_details(_event=None):
            item = selected()
            details.configure(state="normal")
            details.delete("1.0", tk.END)
            if item:
                details.insert(tk.END, f'{item["name"]}\n{item["available_count"]}/{item["package_count"]} paquetes disponibles\n\n')
                for package in item["packages"]:
                    details.insert(tk.END, f'• {package["name"]}\n')
                if item["missing_package_ids"]:
                    details.insert(tk.END, f'\nATENCIÓN: {len(item["missing_package_ids"])} paquete(s) faltante(s).')
                details.insert(tk.END, "\n\nEditar solo cambia esta lista guardada. No instala ni desinstala nada.")
            details.configure(state="disabled")

        def edit_collection():
            item = selected()
            if not item:
                return
            packages = list_packages()
            editor = tk.Toplevel(window)
            editor.title("Editar colección")
            editor.geometry("620x520")
            editor.configure(bg=C["bg"])
            editor.transient(window)
            editor.grab_set()
            self.label(editor, "NOMBRE DE LA COLECCIÓN", size=8, color=C["muted"]).pack(anchor="w", padx=12, pady=(12, 4))
            name_var = tk.StringVar(value=item["name"])
            name_entry = tk.Entry(editor, textvariable=name_var, bg=C["field"], fg=C["text"], insertbackground=C["text"], relief="flat")
            name_entry.pack(fill="x", padx=12, ipady=6)
            self.label(editor, "PAQUETES INCLUIDOS · SELECCIÓN MÚLTIPLE", size=8, color=C["muted"]).pack(anchor="w", padx=12, pady=(12, 4))
            choices = tk.Listbox(editor, bg=C["field"], fg=C["text"], selectbackground=C["green_dim"],
                relief="flat", font=(MONO, 9), selectmode=tk.EXTENDED, activestyle="none")
            choices.pack(fill="both", expand=True, padx=12, pady=(0, 10))
            selected_ids = set(item["package_ids"])
            for package in packages:
                choices.insert(tk.END, package["name"])
                if package["id"] in selected_ids:
                    choices.selection_set(tk.END)
            def save_changes():
                indexes = choices.curselection()
                ids = [packages[index]["id"] for index in indexes]
                try:
                    saved = save_collection(name_var.get(), ids, collection_id=item["id"])
                    current["items"] = list_collections()
                    render_list()
                    for index, candidate in enumerate(current["items"]):
                        if candidate["id"] == saved["id"]:
                            listing.selection_clear(0, tk.END)
                            listing.selection_set(index)
                            render_details()
                            break
                    editor.destroy()
                except Exception as exc:
                    messagebox.showerror("Editar colección", str(exc), parent=editor)
            controls = tk.Frame(editor, bg=C["bg"])
            controls.pack(fill="x", padx=12, pady=(0, 12))
            self.button(controls, "CANCELAR", editor.destroy, compact=True).pack(side="right", padx=4)
            self.button(controls, "GUARDAR CAMBIOS", save_changes, primary=True).pack(side="right", padx=4)

        def rename_collection():
            item = selected()
            if not item:
                return
            value = simpledialog.askstring("Renombrar colección", "Nuevo nombre:", initialvalue=item["name"], parent=window)
            if value is None:
                return
            try:
                save_collection(value, item["package_ids"], collection_id=item["id"])
                current["items"] = list_collections()
                render_list()
            except Exception as exc:
                messagebox.showerror("Renombrar colección", str(exc), parent=window)

        def delete_collection():
            item = selected()
            if not item:
                return
            if not messagebox.askyesno("Eliminar colección", f'¿Eliminar la colección "{item["name"]}"?\n\nLos paquetes de la biblioteca y los mods instalados no se modificarán.', parent=window):
                return
            try:
                remove_collection(item["id"])
                current["items"] = list_collections()
                if current["items"]:
                    render_list()
                else:
                    window.destroy()
            except Exception as exc:
                messagebox.showerror("Eliminar colección", str(exc), parent=window)

        listing.bind("<<ListboxSelect>>", render_details)
        actions = tk.Frame(window, bg=C["bg"])
        actions.pack(fill="x", padx=14, pady=(4, 14))
        self.button(actions, "EDITAR CONTENIDO", edit_collection, primary=True).pack(side="left", padx=4)
        self.button(actions, "RENOMBRAR", rename_collection, compact=True).pack(side="left", padx=4)
        self.button(actions, "ELIMINAR COLECCIÓN", delete_collection, danger=True).pack(side="left", padx=4)
        self.button(actions, "CERRAR", window.destroy, compact=True).pack(side="right", padx=4)
        render_list()

    def install_selected_mod(self):
        selection = self.mod_list.curselection() if hasattr(self, "mod_list") else ()
        if not selection:
            messagebox.showwarning("Mod Manager", "Seleccioná un paquete de la biblioteca.")
            return
        item = self._visible_mod_packages[selection[0]]
        if not messagebox.askyesno("Instalar modificación", f'¿Instalar "{item["name"]}" en el asset_overlay de Sober?\n\nNo se sobrescribirán archivos existentes. Reiniciá Sober para aplicar los cambios.'):
            return
        try:
            result = install_package(item["id"])
            self.refresh_mod_packages()
            self.mod_status.configure(text=f'Instalado: {result["name"]} · {result["file_count"]} archivos. Reiniciá Sober para aplicar.', fg=C["green"])
            messagebox.showinfo("Mod Manager", f'Mod instalado en:\n{result["overlay"]}\n\nCerrá y volvé a abrir Sober para aplicar los cambios.')
        except Exception as exc:
            messagebox.showerror("Mod Manager", str(exc))

    def uninstall_selected_mod(self):
        selection = self.mod_list.curselection() if hasattr(self, "mod_list") else ()
        if not selection:
            messagebox.showwarning("Mod Manager", "Seleccioná un paquete de la biblioteca.")
            return
        item = self._visible_mod_packages[selection[0]]
        installed_ids = {entry["id"] for entry in list_installed_packages()}
        if item["id"] not in installed_ids:
            messagebox.showinfo("Mod Manager", "Este paquete no está instalado.")
            return
        if not messagebox.askyesno("Desinstalar modificación", f'¿Quitar "{item["name"]}" del asset_overlay?\n\nLos archivos modificados manualmente se conservarán y bloquearán la desinstalación completa.'):
            return
        try:
            uninstall_package(item["id"])
            self.refresh_mod_packages()
            self.mod_status.configure(text=f'Desinstalado: {item["name"]}. El paquete sigue en la biblioteca.', fg=C["green"])
        except Exception as exc:
            messagebox.showerror("Mod Manager", str(exc))

    def remove_selected_mod(self):
        selection = self.mod_list.curselection() if hasattr(self, "mod_list") else ()
        if not selection:
            messagebox.showwarning("Mod Manager", "Seleccioná un paquete de la biblioteca.")
            return
        item = self._visible_mod_packages[selection[0]]
        if not messagebox.askyesno("Eliminar paquete", f'¿Eliminar "{item["name"]}" de la biblioteca local?\n\nEsto no modifica Roblox ni Sober.'):
            return
        try:
            remove_package(item["id"])
            self.refresh_mod_packages()
            self.mod_status.configure(text=f'Paquete eliminado: {item["name"]}.', fg=C["green"])
        except Exception as exc:
            messagebox.showerror("Mod Manager", str(exc))

    # ---------- System Monitor ----------
    def _build_monitor(self, body):
        self.section_heading(body, "System Monitor", "Telemetría local de solo lectura · no inspecciona memoria interna del juego.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(10, 8))
        self.button(toolbar, "REFRESH TELEMETRY", self.refresh_all, compact=True).pack(side="left")
        self.button(toolbar, "FULL HARDWARE SCAN", lambda: self.refresh_all(force_diagnostics=True), compact=True).pack(side="left", padx=7)
        self.monitor_grid = tk.Frame(body, bg=C["bg"])
        self.monitor_grid.pack(fill="x")
        self.monitor_values = {}
        for idx, (key, title) in enumerate([
            ("cpu_usage_percent", "CPU LOAD"), ("ram_available_mb", "RAM AVAILABLE"),
            ("ram_total_mb", "TOTAL RAM"), ("disk_free_gb", "DISK FREE"),
            ("cpu_max_mhz", "CPU MAX MHz"), ("cpu_count", "CPU THREADS"),
        ]):
            card = self.card(self.monitor_grid, padding=12)
            card.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=(0, 7), pady=4)
            self.monitor_grid.grid_columnconfigure(idx % 3, weight=1, uniform="monitor")
            self.label(card, title, size=7, color=C["muted"], weight="bold").pack(anchor="w")
            value = self.label(card, "—", size=16, color=C["green"], weight="bold")
            value.pack(anchor="w", pady=(8, 2))
            self.monitor_values[key] = value
        details = self.card(body, padding=13)
        details.pack(fill="both", expand=True, pady=(8, 5))
        self.section_heading(details, "Hardware & runtime details")
        self.monitor_text = tk.Text(
            details, bg=C["field"], fg=C["text"], insertbackground=C["green"],
            relief="flat", bd=0, font=(MONO, 8), padx=10, pady=10,
            height=8, wrap="word", state="disabled",
        )
        self.monitor_text.pack(fill="both", expand=True, pady=(8, 0))

    def _set_text(self, widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    # ---------- Session Tracker ----------
    def _build_session_tracker(self, body):
        self.section_heading(body, "Session Tracker", "Historial basado en la presencia real del proceso Sober; no registra partidas ni datos internos de Roblox.")
        self.session_status = self.label(body, "Estado: esperando telemetría…", size=10, color=C["muted"])
        self.session_status.pack(anchor="w", pady=(12, 8))
        cards = tk.Frame(body, bg=C["bg"])
        cards.pack(fill="x")
        self.session_count_value = self.label(self.card(cards, padding=12), "0", size=18, color=C["green"], weight="bold")
        self.session_count_value.master.pack(side="left", fill="x", expand=True, padx=(0, 7))
        self.label(self.session_count_value.master, "SESSIONS", size=7, color=C["muted"], weight="bold").pack(anchor="w")
        self.session_total_value = self.label(self.card(cards, padding=12), "0 min", size=18, color=C["green"], weight="bold")
        self.session_total_value.master.pack(side="left", fill="x", expand=True, padx=(7, 0))
        self.label(self.session_total_value.master, "TOTAL OBSERVED TIME", size=7, color=C["muted"], weight="bold").pack(anchor="w")
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True, pady=(12, 8))
        self.section_heading(panel, "Recent sessions", "Perfil y recursos disponibles al inicio de cada sesión.")
        self.session_history = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                                       relief="flat", bd=0, font=(MONO, 8), padx=10, pady=10,
                                       height=14, wrap="word", state="disabled")
        self.session_history.pack(fill="both", expand=True, pady=(8, 0))
        self.label(body, "La duración se calcula entre la primera y última detección del proceso. Si Pichustrap no está abierto, no puede detectar cambios ocurridos durante ese intervalo.", size=8, color=C["subtle"]).pack(anchor="w")
        fps_panel = self.card(body, padding=12)
        fps_panel.pack(fill="x", pady=(10, 0))
        self.section_heading(fps_panel, "FPS Stability · CSV import", "Analiza registros reales exportados por MangoHud; no inicia una captura automática.")
        fps_toolbar = tk.Frame(fps_panel, bg=C["panel"])
        fps_toolbar.pack(fill="x", pady=(8, 4))
        self.button(fps_toolbar, "IMPORTAR CSV DE MANGOHUD", self._import_fps_log, primary=True).pack(side="left")
        self.fps_analysis_text = self.label(fps_panel, "Sin registro importado. Promedio, mínimo, 1% low y frametime aparecerán cuando cargues un CSV compatible.", size=9, color=C["muted"], wraplength=900)
        self.fps_analysis_text.pack(anchor="w", pady=(7, 0))

    def _import_fps_log(self):
        path = filedialog.askopenfilename(
            title="Seleccionar registro CSV de MangoHud",
            filetypes=(("CSV", "*.csv"), ("Todos los archivos", "*")),
        )
        if not path:
            return
        try:
            result = analyze_fps_csv(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("FPS Stability", f"No se pudo analizar el registro:\n{exc}")
            return
        self.last_fps_analysis = result
        low_line = (f"1% LOW {result['one_percent_low_fps']:.2f} FPS\n"
                    if result["one_percent_low_fps"] is not None
                    else "1% LOW N/D (se requieren al menos 1.000 muestras)\n")
        self.fps_analysis_text.configure(
            text=(
                f"{result['source_file']} · {result['sample_count']:,} muestras\n"
                f"AVG {result['average_fps']:.2f} FPS   ·   MIN {result['minimum_fps']:.2f} FPS\n"
                + low_line
                + f"Frametime AVG {result['average_frametime_ms']:.3f} ms   ·   "
                f"P95 {result['p95_frametime_ms']:.3f} ms   ·   P99 {result['p99_frametime_ms']:.3f} ms\n"
                f"Fuentes: {result['fps_source']} / {result['frametime_source']}. "
                "Son métricas del registro importado, no una captura en vivo."
            ), fg=C["green"])

    def _refresh_session_tracker(self, summary):
        if not hasattr(self, "session_status"):
            return
        active = summary.get("active")
        if active:
            self.session_status.configure(text=f'SOBER DETECTADO · inicio {active.get("started_at", "N/D")} · perfil {active.get("profile", "N/D")}', fg=C["green"])
        else:
            self.session_status.configure(text="SOBER NO DETECTADO · sin sesión activa", fg=C["muted"])
        self.session_count_value.configure(text=str(summary.get("session_count", 0)))
        seconds = int(summary.get("total_duration_seconds", 0))
        self.session_total_value.configure(text=f"{seconds // 3600} h {(seconds % 3600) // 60} min")
        lines = []
        if active:
            lines.append(f'EN CURSO  |  {active.get("started_at", "N/D")}  |  Perfil: {active.get("profile", "N/D")}')
        for item in summary.get("sessions", []):
            duration = int(item.get("duration_seconds", 0))
            lines.append(f'{item.get("started_at", "N/D")} → {item.get("ended_at", "N/D")}\n  {duration // 3600}h {(duration % 3600) // 60}m {duration % 60}s · Perfil: {item.get("profile", "N/D")}')
        self._set_text(self.session_history, "\n\n".join(lines) if lines else "Todavía no hay sesiones registradas.")

    # ---------- Network Analyzer ----------
    def _build_network_analyzer(self, body):
        self.section_heading(body, "Network Analyzer", "Pruebas ICMP puntuales a destinos externos · nunca representan el ping real de Roblox.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(12, 8))
        self.network_target = tk.StringVar(value="1.1.1.1")
        self.network_target_box = ttk.Combobox(
            toolbar, textvariable=self.network_target, state="normal", width=24,
            values=("1.1.1.1", "8.8.8.8", "example.com"), style="Pichu.TCombobox",
        )
        self.network_target_box.pack(side="left", padx=(0, 8))
        self.network_run_button = self.button(toolbar, "RUN 4-PACKET TEST", self._run_network_probe, primary=True)
        self.network_run_button.pack(side="left")
        self.network_status = self.label(body, "Sin pruebas ejecutadas.", size=10, color=C["muted"])
        self.network_status.pack(anchor="w", pady=(8, 10))
        cards = tk.Frame(body, bg=C["bg"])
        cards.pack(fill="x")
        self.network_values = {}
        for idx, (key, title) in enumerate((("avg_ms", "AVG RTT"), ("packet_loss_percent", "ICMP LOSS"), ("status", "DESTINATION"))):
            card = self.card(cards, padding=12)
            card.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 6, 0))
            self.label(card, title, size=7, color=C["muted"], weight="bold").pack(anchor="w")
            value = self.label(card, "N/D", size=16, color=C["green"], weight="bold")
            value.pack(anchor="w", pady=(7, 0))
            self.network_values[key] = value
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True, pady=(12, 8))
        self.section_heading(panel, "Recent diagnostic history", "Se guardan hasta 200 pruebas locales; no se envían a ningún servicio de Pichustrap.")
        self.network_history_text = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                                            relief="flat", bd=0, font=(MONO, 8), padx=10, pady=10,
                                            height=12, wrap="word", state="disabled")
        self.network_history_text.pack(fill="both", expand=True, pady=(8, 0))
        self.label(body, "La pérdida de paquetes solo se informa cuando ping (iputils) está disponible. ICMP puede estar filtrado aunque otros servicios funcionen. La prueba es manual y acotada; no se ejecuta continuamente.", size=8, color=C["subtle"]).pack(anchor="w")
        self._refresh_network_history()

    def _run_network_probe(self):
        if self._network_busy:
            return
        target = self.network_target.get().strip()
        self._network_busy = True
        self.network_run_button.configure(state="disabled")
        self.network_status.configure(text=f"Ejecutando prueba ICMP hacia {target}…", fg=C["muted"])

        def worker():
            try:
                result = run_probe(target, count=4, timeout=2)
                self.network_history.add(result)
                self._network_queue.put((True, result))
            except Exception as exc:
                self._network_queue.put((False, str(exc)))
        threading.Thread(target=worker, name="pichustrap-network-probe", daemon=True).start()
        self.after(150, self._poll_network_queue)

    def _poll_network_queue(self):
        try:
            success, result = self._network_queue.get_nowait()
        except queue.Empty:
            if self.winfo_exists():
                self.after(150, self._poll_network_queue)
            return
        self._network_busy = False
        self.network_run_button.configure(state="normal")
        if not success:
            self.network_status.configure(text=f"Error: {result}", fg=C["red"])
            return
        self.network_values["status"].configure(text=result.get("status", "N/D").upper())
        avg = result.get("avg_ms")
        loss = result.get("packet_loss_percent")
        self.network_values["avg_ms"].configure(text=f"{avg:.2f} ms" if isinstance(avg, (int, float)) else "N/D")
        self.network_values["packet_loss_percent"].configure(text=f"{loss:.1f}%" if isinstance(loss, (int, float)) else "N/D")
        self.network_status.configure(text=f"{result.get('target')} · {result.get('message', '')}", fg=C["green"] if result.get("status") == "online" else C["amber"])
        self._refresh_network_history()

    def _refresh_network_history(self):
        if not hasattr(self, "network_history_text"):
            return
        lines = []
        try:
            for item in self.network_history.recent(30):
                avg = item.get("avg_ms")
                loss = item.get("packet_loss_percent")
                avg_text = f"{avg:.2f} ms" if isinstance(avg, (int, float)) else "RTT N/D"
                loss_text = f"{loss:.1f}% loss" if isinstance(loss, (int, float)) else "loss N/D"
                lines.append(f"{item.get('timestamp', 'N/D')} | {item.get('target', 'N/D')} | {item.get('status', 'N/D')} | {avg_text} | {loss_text}")
        except ValueError as exc:
            lines.append(f"Historial no disponible: {exc}")
        self._set_text(self.network_history_text, "\n".join(lines) if lines else "Todavía no hay pruebas guardadas.")

    # ---------- Benchmark Center ----------
    def _build_benchmark_center(self, body):
        self.section_heading(body, "Benchmark Center", "Pruebas sintéticas locales de CPU, RAM y almacenamiento · no miden FPS ni Roblox.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(12, 8))
        self.benchmark_run_button = self.button(toolbar, "RUN BENCHMARK", self._run_benchmarks, primary=True)
        self.benchmark_run_button.pack(side="left")
        self.benchmark_export_button = self.button(toolbar, "EXPORT LATEST JSON", self._export_benchmark, compact=True)
        self.benchmark_export_button.pack(side="left", padx=8)
        self.benchmark_status = self.label(body, "Las pruebas usan límites fijos y un archivo temporal de hasta 8 MiB.", size=9, color=C["muted"])
        self.benchmark_status.pack(anchor="w", pady=(4, 10))
        cards = tk.Frame(body, bg=C["bg"])
        cards.pack(fill="x")
        self.benchmark_values = {}
        for idx, (key, title) in enumerate((("cpu", "CPU MEDIAN"), ("memory", "RAM TOUCH"), ("disk", "DISK WRITE"))):
            card = self.card(cards, padding=12)
            card.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 6, 0))
            self.label(card, title, size=7, color=C["muted"], weight="bold").pack(anchor="w")
            value = self.label(card, "N/D", size=15, color=C["green"], weight="bold")
            value.pack(anchor="w", pady=(7, 0))
            self.benchmark_values[key] = value
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True, pady=(12, 8))
        self.section_heading(panel, "Benchmark history", "Se conservan hasta 100 ejecuciones localmente.")
        self.benchmark_history_text = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                                              relief="flat", bd=0, font=(MONO, 8), padx=10, pady=10,
                                              height=12, wrap="word", state="disabled")
        self.benchmark_history_text.pack(fill="both", expand=True, pady=(8, 0))
        self.label(body, "CPU: bucle entero repetido. RAM: asignación y escritura por páginas. Disco: escritura, fsync y lectura de un archivo temporal que se elimina al finalizar. Los resultados dependen de carga, temperatura, caché y sistema de archivos; no son comparables como puntuación universal.", size=8, color=C["subtle"], wraplength=850, justify="left").pack(anchor="w")
        self._refresh_benchmark_history()

    def _run_benchmarks(self):
        if self._benchmark_busy:
            return
        self._benchmark_busy = True
        self.benchmark_run_button.configure(state="disabled")
        self.benchmark_status.configure(text="Ejecutando pruebas locales… la interfaz seguirá respondiendo.", fg=C["muted"])
        def worker():
            try:
                result = run_benchmarks()
                self.benchmark_history.add(result)
                self._benchmark_queue.put((True, result))
            except Exception as exc:
                self._benchmark_queue.put((False, str(exc)))
        threading.Thread(target=worker, name="pichustrap-benchmark", daemon=True).start()
        self.after(150, self._poll_benchmark_queue)

    def _poll_benchmark_queue(self):
        try:
            success, result = self._benchmark_queue.get_nowait()
        except queue.Empty:
            if self.winfo_exists():
                self.after(150, self._poll_benchmark_queue)
            return
        self._benchmark_busy = False
        self.benchmark_run_button.configure(state="normal")
        if not success:
            self.benchmark_status.configure(text=f"Error: {result}", fg=C["red"])
            return
        self.benchmark_latest = result
        cpu = result["cpu"].get("median_seconds")
        memory = result["memory"].get("mib_per_second")
        disk = result["disk"].get("write_mib_per_second")
        self.benchmark_values["cpu"].configure(text=f"{cpu:.4f} s" if isinstance(cpu, (int, float)) else "N/D")
        self.benchmark_values["memory"].configure(text=f"{memory:.1f} MiB/s" if isinstance(memory, (int, float)) else "N/D")
        self.benchmark_values["disk"].configure(text=f"{disk:.1f} MiB/s" if isinstance(disk, (int, float)) else "N/D")
        status = f"Completado · {result.get('timestamp', 'N/D')} · pruebas sintéticas; no son FPS."
        try:
            recent = self.benchmark_history.recent(2)
            if len(recent) == 2:
                comparison = compare_benchmark_results(recent[1], recent[0])
                if comparison["comparable"]:
                    parts = []
                    for key, label in (("cpu", "CPU"), ("memory", "RAM"), ("disk", "Disco")):
                        metric = comparison["metrics"].get(key)
                        if metric:
                            parts.append(f"{label} {metric['change_percent']:+.1f}% {metric['status']}")
                    if parts:
                        status += " · vs. anterior: " + " / ".join(parts)
                else:
                    status += " · sin comparación: cargas distintas"
        except (ValueError, TypeError, KeyError):
            status += " · comparación anterior no disponible"
        self.benchmark_status.configure(text=status, fg=C["green"])
        self._refresh_benchmark_history()

    def _refresh_benchmark_history(self):
        if not hasattr(self, "benchmark_history_text"):
            return
        lines = []
        try:
            for item in self.benchmark_history.recent(30):
                cpu = item.get("cpu", {}).get("median_seconds")
                mem = item.get("memory", {}).get("mib_per_second")
                disk = item.get("disk", {}).get("write_mib_per_second")
                lines.append(f"{item.get('timestamp', 'N/D')} | CPU {cpu if cpu is not None else 'N/D'} s | RAM {mem if mem is not None else 'N/D'} MiB/s | DISK write {disk if disk is not None else 'N/D'} MiB/s")
        except ValueError as exc:
            lines.append(f"Historial no disponible: {exc}")
        self._set_text(self.benchmark_history_text, "\n".join(lines) if lines else "Todavía no hay benchmarks guardados.")

    def _export_benchmark(self):
        if not self.benchmark_latest:
            messagebox.showinfo("Benchmark Center", "Ejecutá un benchmark antes de exportar.")
            return
        destination = filedialog.asksaveasfilename(title="Export benchmark result", defaultextension=".json", filetypes=[("JSON", "*.json")], initialfile="pichustrap-benchmark.json")
        if not destination:
            return
        try:
            Path(destination).write_text(json.dumps(self.benchmark_latest, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Benchmark Center", f"No se pudo exportar el resultado: {exc}")
            return
        messagebox.showinfo("Benchmark Center", "Resultado exportado correctamente.")

    # ---------- Backup Manager ----------
    def _build_backups(self, body):
        self.section_heading(body, "Backup Manager", "Copias automáticas de config.json · restauración con respaldo previo.")
        card = self.card(body, padding=12)
        card.pack(fill="both", expand=True, pady=(12, 8))
        header = tk.Frame(card, bg=C["panel"])
        header.pack(fill="x")
        self.label(header, "AVAILABLE BACKUPS", size=8, color=C["muted"], weight="bold").pack(side="left")
        self.button(header, "REFRESH", self.show_backups, compact=True).pack(side="right")
        self.backup_list = tk.Listbox(
            card, bg=C["field"], fg=C["text"], selectbackground=C["green_dim"],
            selectforeground=C["text"], relief="flat", bd=0,
            font=(MONO, 9), activestyle="none", height=12,
            highlightthickness=1, highlightbackground=C["border"],
        )
        self.backup_list.pack(fill="both", expand=True, pady=(9, 10))
        row = tk.Frame(card, bg=C["panel"])
        row.pack(fill="x")
        self.button(row, "RESTORE SELECTED", self.restore_selected, primary=True, compact=True).pack(side="left")
        self.button(row, "SAFE RESTORE LATEST", self.safe_restore, compact=True).pack(side="left", padx=6)
        self.button(row, "CLEAN OLD BACKUPS", self.clean_old_backups, compact=True).pack(side="right")
        self.backup_hint = self.label(body, "Backups are stored beside config.json in s4mi-backups/.", size=8, color=C["muted"])
        self.backup_hint.pack(anchor="w", pady=(0, 5))

    def show_backups(self):
        if not hasattr(self, "backup_list"):
            return
        self.backup_list.delete(0, "end")
        items = list_backups()
        for item in items:
            try:
                report = verify_backup(item)
                self.backup_list.insert("end", f"{item.name}    ·    {report['size']:,} bytes    ·    SHA256 OK")
            except OSError:
                continue
        if hasattr(self, "backup_hint"):
            self.backup_hint.configure(text=f"{len(items)} backup(s) · {Path(CONFIG_PATH).parent / 's4mi-backups'}")

    def clean_old_backups(self):
        items = list_backups()
        if len(items) <= 3:
            messagebox.showinfo("Backup Manager", f"Hay {len(items)} backup(s). Ya se conservan como máximo 3; no hay copias antiguas para borrar.")
            return
        obsolete = items[3:]
        if not messagebox.askyesno(
            "Limpiar backups antiguos",
            f"Se eliminarán {len(obsolete)} copias antiguas y se conservarán las 3 más recientes.\n\n"
            "La configuración activa no se toca. Esta acción no se puede deshacer. ¿Continuar?"
        ):
            return
        try:
            removed = prune_backups(keep=3)
            self.show_backups()
            messagebox.showinfo(
                "Limpieza completada",
                f"Se eliminaron {len(removed)} backup(s). Se conservaron las 3 copias más recientes."
            )
        except Exception as exc:
            messagebox.showerror("Backup Manager", f"No se pudieron limpiar los backups: {exc}")

    def restore_selected(self):
        selection = self.backup_list.curselection()
        items = list_backups()
        if not selection or selection[0] >= len(items):
            messagebox.showwarning("Backup", "Seleccioná una copia.")
            return
        item = items[selection[0]]
        try:
            integrity = verify_backup(item)
        except Exception as exc:
            messagebox.showerror("Backup inválido", f"No se restaurará esta copia.\n\n{exc}")
            return
        if sober_processes():
            messagebox.showwarning("Sober en ejecución", "Cerrá Sober y Roblox antes de restaurar.")
            return
        if not messagebox.askyesno("Restaurar backup", f"Restaurar {item.name}?\n\nSHA-256: {integrity['sha256']}\nLa configuración actual se respaldará antes."):
            return
        try:
            restore_backup(item)
            self.refresh_all()
            messagebox.showinfo("Restore", f"Restaurado: {item.name}")
        except Exception as exc:
            messagebox.showerror("Restore failed", str(exc))

    # ---------- Smart Optimizer ----------
    def _build_smart_optimizer(self, body):
        self.section_heading(body, "Smart Optimizer", "Plan explicable y de solo lectura. No cierra procesos ni aplica cambios.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(12, 8))
        self.button(toolbar, "GENERATE SAFE PLAN", self.refresh_smart_optimizer, primary=True, compact=True).pack(side="left")
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True)
        self.smart_output = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                                    font=(MONO, 9), wrap="word", height=22, state="disabled")
        self.smart_output.pack(fill="both", expand=True)
        self.refresh_smart_optimizer()

    def refresh_smart_optimizer(self):
        from .services.smart_optimizer import build_optimization_plan
        try:
            plan = build_optimization_plan(snapshot())
            counts = {level: sum(1 for item in plan["suggestions"] if item["priority"] == level)
                      for level in ("high", "medium", "low", "info")}
            lines = ["PICHUSTRAP / SMART OPTIMIZER 2.0", "MODE: READ ONLY", "AUTOMATIC CHANGES: NO",
                     f"FINDINGS: {len(plan['suggestions'])} · HIGH {counts['high']} · MEDIUM {counts['medium']} · LOW {counts['low']} · INFO {counts['info']}", ""]
            for item in plan["suggestions"]:
                lines.extend([f"[{item['priority'].upper()}] {item['area']}", f"Hallazgo: {item['finding']}",
                              f"Acción sugerida: {item['action']}", f"Impacto esperado: {item['impact']}", ""])
            lines.extend([plan["data_quality"], "", plan["disclaimer"]])
            self._set_text(self.smart_output, "\n".join(lines))
        except Exception as exc:
            messagebox.showerror("Smart Optimizer", str(exc))

    # ---------- Crash Analyzer ----------
    def _build_crash_analyzer(self, body):
        self.section_heading(body, "Crash Analyzer", "Analiza únicamente el archivo de log que selecciones. No recopila ni sube información.")
        toolbar = tk.Frame(body, bg=C["bg"])
        toolbar.pack(fill="x", pady=(12, 8))
        self.button(toolbar, "SELECT LOG FILE", self.select_crash_log, primary=True, compact=True).pack(side="left")
        self.crash_status = self.label(toolbar, "Sin archivo seleccionado · máximo 5 MiB", size=8, color=C["muted"])
        self.crash_status.pack(side="left", padx=12)
        panel = self.card(body, padding=12)
        panel.pack(fill="both", expand=True)
        self.crash_output = tk.Text(panel, bg=C["field"], fg=C["text"], insertbackground=C["green"],
                                    font=(MONO, 9), wrap="word", height=22, state="disabled")
        self.crash_output.pack(fill="both", expand=True)

    def select_crash_log(self):
        from .services.crash_analyzer import analyze_file as analyze_crash_file
        path = filedialog.askopenfilename(title="Seleccionar log de Sober/Roblox", filetypes=[("Logs y texto", "*.log *.txt *.out"), ("Todos los archivos", "*")])
        if not path:
            return
        try:
            result = analyze_crash_file(path)
            lines = ["PICHUSTRAP / CRASH ANALYZER", f"Archivo: {result['file_name']}",
                     f"Tamaño: {result['bytes']} bytes · Líneas: {result['lines']}", "", result["note"], ""]
            if result["findings"]:
                for finding in result["findings"]:
                    lines.extend([f"[{finding['category'].upper()}] {finding['summary']}",
                                  f"Coincidencias: {', '.join(finding['matches'])}",
                                  f"Recomendación: {finding['recommendation']}", ""])
            else:
                lines.append("No se encontraron patrones conocidos. Esto no demuestra que el log esté libre de errores.")
            self._set_text(self.crash_output, "\n".join(lines))
            self.crash_status.configure(text=f"Analizado: {result['file_name']} · solo lectura")
        except Exception as exc:
            messagebox.showerror("Crash Analyzer", str(exc))

    # ---------- Hardware Advisor ----------
    def _build_advisor(self, body):
        self.section_heading(body, "Hardware Advisor", "Recomendaciones conservadoras basadas en CPU, RAM y GPU detectadas.")
        row = tk.Frame(body, bg=C["bg"])
        row.pack(fill="x", pady=(11, 8))
        self.button(row, "ANALYZE HARDWARE", self.refresh_advisor, primary=True, compact=True).pack(side="left")
        self.button(row, "LOW-END AUTO", self.apply_auto_profile, compact=True).pack(side="left", padx=5)
        self.button(row, "2 GB MODE", self.apply_2gb_mode, compact=True).pack(side="left")
        self.button(row, "GPU DIAGNOSTICS", self.show_gpu_diagnostics, compact=True).pack(side="left", padx=5)
        self.button(row, "SAFE RESTORE", self.safe_restore, compact=True).pack(side="left")
        self.advisor_summary = self.card(body, padding=14)
        self.advisor_summary.pack(fill="x", pady=(0, 8))
        self.advisor_title = self.label(self.advisor_summary, "Awaiting hardware analysis", size=13, color=C["green"], weight="bold")
        self.advisor_title.pack(anchor="w")
        self.advisor_text = tk.Text(
            body, bg=C["field"], fg=C["text"], insertbackground=C["green"],
            relief="flat", bd=0, font=(MONO, 8), padx=12, pady=10,
            height=10, wrap="word", state="disabled",
        )
        self.advisor_text.pack(fill="both", expand=True, pady=(0, 6))

    def refresh_advisor(self):
        from .services.resource_advisor import recommend_profile, hardware_assessment
        from .services.hardware_intelligence import build_hardware_intelligence
        from .services.adaptive_engine import build_adaptive_plan
        from .services.performance_intelligence import build_performance_intelligence
        try:
            info = snapshot()
            advice = recommend_profile(info)
            assessment = hardware_assessment(info)
            intelligence = build_hardware_intelligence(info)
            try:
                performance_report = build_performance_intelligence(self.optimization_history.comparisons())
            except Exception:
                performance_report = None
            adaptive_plan = build_adaptive_plan(intelligence, advice, goal="fps", performance_report=performance_report)
            self.advisor_title.configure(text=f"RECOMMENDED PROFILE  ·  {advice['recommended_profile'].upper()}  ·  {intelligence['tier'].upper()}")
            os_info = intelligence.get("os", {})
            display_info = intelligence.get("display", {})
            bottlenecks = intelligence.get("bottlenecks", {})
            refresh_hz = display_info.get("refresh_hz")
            refresh_label = f"{refresh_hz:g} Hz" if refresh_hz is not None else "Hz N/D"
            lines = [
                f"OS / Distro: {os_info.get('distro') or os_info.get('platform') or 'N/D'} ({os_info.get('architecture') or 'N/D'})",
                f"Entorno gráfico: {os_info.get('desktop_environment') or 'N/D'} · servidor: {os_info.get('display_server') or 'unknown'}",
                f"Pantalla: {display_info.get('resolution') or 'N/D'} · {refresh_label}",
                f"CPU: {info.get('cpu_model') or 'No detectado'}",
                f"CPU class: {info.get('cpu_class')} · {intelligence['cpu']['physical_cores'] if intelligence['cpu']['physical_cores'] is not None else 'N/D'} núcleos físicos / {intelligence['cpu']['logical_processors'] if intelligence['cpu']['logical_processors'] is not None else 'N/D'} lógicos",
                f"Hardware tier: {intelligence['tier']} · confianza: {intelligence['confidence']} · datos conocidos: {intelligence['known_inputs']}",
                f"CPU max frequency: {intelligence['cpu']['max_frequency_mhz'] if intelligence['cpu']['max_frequency_mhz'] is not None else 'N/D'} MHz",
                f"GPU vendor class: {advice.get('capability', {}).get('gpu', {}).get('vendor_class')}",
                f"RAM total / disponible: {info.get('ram_total_mb')} / {info.get('ram_available_mb')} MB",
                f"GPU: {', '.join(item for item in (info.get('gpu') if isinstance(info.get('gpu'), (list, tuple)) else []) if isinstance(item, str)) or 'No detectada'}",
                "GPU details: " + ("; ".join(
                    f"{item.get('card', 'GPU')}: driver={item.get('driver') or 'N/D'}, "
                    f"VRAM dedicada={item.get('dedicated_vram_mb') if item.get('dedicated_vram_mb') is not None else 'N/D'} MB, "
                    f"tipo={item.get('device_type', 'unknown')}"
                    for item in (info.get('gpu_details') if isinstance(info.get('gpu_details'), (list, tuple)) else [])
                    if isinstance(item, dict)
                ) or "No exportados por el sistema"),
                f"SSE4.2: {advice['sober_cpu_compatibility']}",
                "", "HARDWARE ASSESSMENT", *[f"[{x['status'].upper()}] {x['area']}: {x['detail']}" for x in assessment["findings"]],
                "", "BOTTLENECK DIAGNOSTICS (EVIDENCE-ONLY · READ-ONLY)",
                *[
                    f"[{x['status_label'].upper()}] {x['area']}: {x['summary']} ({x['evidence']})"
                    for x in bottlenecks.get("findings", [])
                ],
                "", "ADAPTIVE OPTIMIZATION ENGINE · OBJETIVO FPS (SOLO RECOMENDACIÓN)",
                f"Perfiles candidatos: {' → '.join(adaptive_plan['candidate_profiles'])}",
                adaptive_plan["rationale"],
                "No aplica cambios automáticamente ni estima FPS.",
                "", "ADAPTIVE RECOMMENDATIONS (EXPLICABLES · READ-ONLY)",
                *[
                    (
                        f"[{x['priority'].upper()} · conf={x.get('confidence', 'N/D')}] {x['area']}: {x['action']}\n"
                        f"  Motivo: {x['reason']}\n"
                        f"  Evidencia: {x.get('available_evidence', 'N/D')}\n"
                        f"  Beneficio esperado: {x.get('expected_benefit', 'N/D')}\n"
                        f"  Compatibilidad: {x.get('compatibility', 'N/D')} | Desventajas: {x.get('tradeoffs', 'N/D')}\n"
                        f"  Revertir: {x.get('revert_instructions', 'N/D')}"
                    )
                    for x in intelligence["recommendations"]
                ],
                "", "LIMITATIONS", *[f"• {x}" for x in intelligence["limitations"]],
                *[f"• {x}" for x in adaptive_plan["limitations"]],
                "", "REASONS", *[f"• {x}" for x in advice["reasons"]],
                "", "CAVEATS", *[f"• {x}" for x in advice["caveats"]],
            ]
            self._set_text(self.advisor_text, "\n".join(lines))
        except Exception as exc:
            messagebox.showerror("Hardware Advisor", str(exc))

    def apply_auto_profile(self):
        advice = recommend_profile()
        if sober_processes():
            messagebox.showwarning("Cerrá Sober", "Cerrá Sober/Roblox antes de cambiar su configuración.")
            return
        profile = advice["recommended_profile"]
        if not messagebox.askyesno("LOW-END AUTO", f"Perfil sugerido: {profile.upper()}.\nSe creará backup si existe config.json. ¿Aplicar?"):
            return
        try:
            before_config = load_config()
            result = apply_profile(profile)
            history_error = self._record_successful_profile_apply(profile, result, before_config)
            self.profile.set(profile)
            self.refresh_all()
            self.refresh_advisor()
            suffix = f"\nHistorial: {history_error}" if history_error else "\nGuardado en Optimization History."
            messagebox.showinfo("LOW-END AUTO", f"Aplicado: {result['label']}\nBackup: {result['backup'] or 'No había configuración previa'}{suffix}")
        except Exception as exc:
            messagebox.showerror("LOW-END AUTO", str(exc))

    def apply_2gb_mode(self):
        if sober_processes():
            messagebox.showwarning("Cerrá Sober", "Cerrá Sober/Roblox antes de cambiar su configuración.")
            return
        if not messagebox.askyesno("2 GB RAM MODE", "Aplica LOW. No cambia RAM, swap ni servicios del sistema. ¿Continuar?"):
            return
        try:
            before_config = load_config()
            result = apply_profile("low")
            history_error = self._record_successful_profile_apply("low", result, before_config)
            self.profile.set("low")
            self.refresh_all()
            self.refresh_advisor()
            suffix = f"\nHistorial: {history_error}" if history_error else "\nGuardado en Optimization History."
            messagebox.showinfo("2 GB RAM MODE", f"Perfil aplicado.\nBackup: {result['backup'] or 'No había configuración previa'}{suffix}")
        except Exception as exc:
            messagebox.showerror("2 GB RAM MODE", str(exc))

    def show_gpu_diagnostics(self):
        from .services.resource_advisor import gpu_diagnostics
        try:
            data = gpu_diagnostics()
            lines = [
                "GPU DIAGNOSTICS (READ ONLY)",
                "GPU: " + (", ".join(data["detected"]) or "No detectada"),
                "Vulkan: " + data["vulkan"], "OpenGL: " + data["opengl"],
            ]
            for item in data.get("details", []):
                lines.append(
                    f"{item.get('card', 'GPU')}: PCI {item.get('vendor_id') or 'N/D'}:{item.get('device_id') or 'N/D'}; "
                    f"driver={item.get('driver') or 'N/D'}; "
                    f"VRAM dedicada={item.get('dedicated_vram_mb') if item.get('dedicated_vram_mb') is not None else 'N/D'} MB; "
                    f"tipo={item.get('device_type', 'unknown')}"
                )
            for key in ("vulkan_summary", "opengl_summary"):
                if data.get(key):
                    lines.extend(["", key.upper(), data[key]])
            lines.extend(["", *data["notes"]])
            messagebox.showinfo("GPU Diagnostics", "\n".join(lines)[:4000])
        except Exception as exc:
            messagebox.showerror("GPU Diagnostics", str(exc))

    def safe_restore(self):
        backups = list_backups()
        if not backups:
            messagebox.showinfo("Safe Restore", "No hay copias de seguridad para restaurar.")
            return
        latest = backups[0]
        if sober_processes():
            messagebox.showwarning("Cerrá Sober", "Cerrá Sober/Roblox antes de restaurar.")
            return
        if not messagebox.askyesno("SAFE RESTORE", f"Restaurar la copia más reciente?\n{latest.name}\nLa configuración actual se respaldará antes."):
            return
        try:
            restore_backup(latest)
            self.refresh_all()
            messagebox.showinfo("SAFE RESTORE", f"Configuración restaurada: {latest.name}")
        except Exception as exc:
            messagebox.showerror("SAFE RESTORE", str(exc))

    # ---------- Persistent actions ----------
    def _configuration_payload(self):
        if self.current_page == "FFlags Studio":
            raw = self.editor.get("1.0", "end-1c").strip()
            if not raw:
                raise ValueError("El editor está vacío. Cargá config.json antes de guardar.")
            data, errors = validate_config_text(raw)
            if errors:
                raise ValueError("Configuración inválida:\n" + "\n".join(errors))
            data = dict(data)
            flags = data.get("fflags", {})
            if not isinstance(flags, dict):
                raise ValueError("fflags debe ser un objeto JSON.")
            flags = dict(flags)
            fps_value = self._fps_flag_value()
            if fps_value is None:
                flags.pop("DFIntTaskSchedulerTargetFps", None)
            else:
                flags["DFIntTaskSchedulerTargetFps"] = fps_value
            data["fflags"] = flags
            return data, "editor"

        current = load_config()
        merged = dict(current)
        settings = {
            "graphics_optimization_mode": self.graphics_mode.get(),
            "enable_gamemode": self.gamemode.get(),
            "enable_hidpi": self.hidpi.get(),
            "use_opengl": self.opengl.get(),
        }
        merged.update(settings)
        flags = merged.get("fflags", {})
        if not isinstance(flags, dict):
            raise ValueError("fflags debe ser un objeto JSON.")
        flags = dict(flags)
        fps_value = self._fps_flag_value()
        if fps_value is None:
            flags.pop("DFIntTaskSchedulerTargetFps", None)
        else:
            flags["DFIntTaskSchedulerTargetFps"] = fps_value
        merged["fflags"] = flags
        return merged, "sober-controls"

    def _persist_configuration(self):
        # Snapshot all Tk widgets/variables on the UI thread before persistence.
        data, source = self._configuration_payload()
        return self._persist_configuration_payload(data, source)

    def _persist_configuration_payload(self, data, source):
        """Validate and persist a UI-thread snapshot; safe to call in a worker."""
        if sober_processes():
            raise RuntimeError("Cerrá Sober y Roblox antes de escribir config.json.")
        data = dict(data)
        flags = data.get("fflags", {})
        settings_keys = {
            "graphics_optimization_mode", "enable_gamemode", "enable_hidpi", "use_opengl",
            "discord_rpc_enabled", "discord_rpc_show_join_button", "close_on_leave",
            "server_location_indicator_enabled", "enable_mobile_home_screen",
            "use_console_experience", "use_libsecret", "allow_gamepad_permission", "touch_mode",
        }
        settings = {k: v for k, v in data.items() if k in settings_keys}
        errors = validate_flags(flags) + validate_sober_settings(settings)
        if errors:
            raise ValueError("Configuración inválida:\n" + "\n".join(errors))
        with config_file_lock(CONFIG_PATH):
            backup = create_backup(CONFIG_PATH) if CONFIG_PATH.exists() else None
            atomic_write(CONFIG_PATH, data)
        return {"path": str(CONFIG_PATH), "backup": str(backup) if backup else None, "source": source}

    def save_configuration(self):
        if self._busy:
            messagebox.showwarning("Operación en curso", "Esperá a que termine la operación actual.")
            return
        if not messagebox.askyesno("Guardar configuración", "Se validará config.json y se creará un backup antes de guardar. ¿Continuar?"):
            return
        self._busy = True
        try:
            result = self._persist_configuration()
            self.refresh_all()
            messagebox.showinfo("Configuración guardada", f"Guardado correctamente.\nArchivo: {result['path']}\nBackup: {result['backup'] or 'No existía configuración previa'}")
        except Exception as exc:
            messagebox.showerror("No se pudo guardar", str(exc))
        finally:
            self._busy = False

    def save_and_launch_sober(self):
        """Backward-compatible action routed through the non-blocking launcher."""
        return self.launch_from_dashboard()

    def _set_launcher_ui(self, snapshot=None, message=None):
        if not hasattr(self, "launcher_status"):
            return
        if snapshot is None:
            self.launcher_status.configure(text=message or "Estado no disponible", fg=C["muted"])
            return
        state = snapshot.state.value
        if state == "RUNNING":
            detail = f"Sober en ejecución · PID(s): {', '.join(map(str, snapshot.running_pids))}"
            color = C["green"]
            self.launch_button.configure(state="disabled")
            self.stop_button.configure(state="normal")
        elif state == "READY":
            detail = f"Sober listo · instalación {snapshot.installation_scope or 'detectada'}"
            if snapshot.version:
                detail += f" · versión {snapshot.version}"
            color = C["green"]
            self.launch_button.configure(state="normal")
            self.stop_button.configure(state="disabled")
        else:
            detail = snapshot.message or "Sober/Flatpak no detectado"
            color = C["amber"]
            self.launch_button.configure(state="disabled")
            self.stop_button.configure(state="disabled")
        self.launcher_status.configure(text=detail, fg=color)

    def refresh_launcher_status(self):
        # Flatpak inspection can block; route it through the shared refresh worker.
        self.refresh_all()

    def _run_launcher_task(self, action):
        if self._launcher_busy:
            return
        self._launcher_busy = True
        self._busy = True
        self.launch_button.configure(state="disabled")
        self.stop_button.configure(state="disabled")
        self.launcher_status.configure(text="Ejecutando operación…", fg=C["amber"])
        def worker():
            try:
                result = action()
                self._launcher_queue.put((True, result))
            except Exception as exc:
                self._launcher_queue.put((False, str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def launch_from_dashboard(self):
        if self._launcher_busy or self._busy:
            return
        if not messagebox.askyesno("Iniciar Sober", "Se guardará y validará config.json antes de iniciar Sober. ¿Continuar?"):
            return
        try:
            # Tkinter widgets and Tk variables must only be read on the UI thread.
            payload = self._configuration_payload()
        except Exception as exc:
            messagebox.showerror("Configuración", str(exc))
            return
        def action():
            saved = self._persist_configuration_payload(*payload)
            process = sober_launcher.launch()
            return ("launch", process.pid, saved.get("backup"))
        self._run_launcher_task(action)

    def stop_from_dashboard(self):
        if self._launcher_busy:
            return
        if not messagebox.askyesno("Cerrar Sober", "Esto enviará a Flatpak la orden de cerrar únicamente la aplicación Sober. Roblox puede cerrarse junto con Sober. ¿Continuar?"):
            return
        self._run_launcher_task(lambda: ("stop", sober_launcher.stop()))

    def _poll_launcher_queue(self):
        if not self.winfo_exists():
            return
        try:
            while True:
                success, result = self._launcher_queue.get_nowait()
                self._launcher_busy = False
                self._busy = False
                if success:
                    if result[0] == "launch":
                        _kind, pid, backup = result
                        messagebox.showinfo("Sober iniciado", f"Sober se inició correctamente.\nPID inicial: {pid}\nBackup: {backup or 'No había configuración previa'}")
                    else:
                        messagebox.showinfo("Sober", "Se envió la orden de cierre a Flatpak." if result[1] else "Sober ya estaba cerrado.")
                else:
                    messagebox.showerror("Launcher", result)
                self.refresh_launcher_status()
        except queue.Empty:
            pass
        self.after(150 if self._launcher_busy else 1500, self._poll_launcher_queue)

    def _background_operations_in_progress(self):
        """Return labels for workers whose results have not yet been consumed on Tk."""
        return [label for attribute, label in BACKGROUND_OPERATION_FLAGS
                if getattr(self, attribute, False)]

    def exit_app(self):
        active = self._background_operations_in_progress()
        if self._busy or active:
            details = ", ".join(active) if active else "escritura de configuración"
            messagebox.showwarning(
                "Operación en curso",
                "No se puede cerrar Pichustrap todavía. Esperá a que terminen "
                "las tareas y se procesen sus resultados.\n\nActivas: " + details,
            )
            return
        if messagebox.askyesno("Salir de Pichustrap", "¿Querés cerrar Pichustrap?"):
            self.destroy()

    # ---------- Refresh / telemetry ----------
    def refresh_all(self, *, force_diagnostics=False):
        """Collect system/Flatpak state off the Tk thread, then render on Tk."""
        if self._refresh_busy:
            return
        self._refresh_busy = True
        selected_profile = self.profile.get()

        def worker():
            try:
                config_audit = audit()
                # Once Sober is observed, skip repeated thermal-sensor enumeration.
                # The System Monitor page can still request a full manual refresh.
                ps = snapshot(
                    include_diagnostics=force_diagnostics or not bool(self._last_sober_processes),
                    force_hardware_refresh=force_diagnostics,
                )
                session_summary = self.session_tracker.update(
                    bool(ps.get("sober_processes")), selected_profile, ps
                )
                sober = detect()
                launcher_state = sober_launcher.inspect()
                current = load_config()
                self._refresh_queue.put((True, (
                    config_audit, ps, session_summary, sober, launcher_state, current
                )))
            except Exception as exc:
                self._refresh_queue.put((False, str(exc)))

        threading.Thread(target=worker, name="pichustrap-system-refresh", daemon=True).start()
        self.after(100, self._poll_refresh_queue)

    def _poll_refresh_queue(self):
        if not self.winfo_exists():
            return
        try:
            success, result = self._refresh_queue.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_refresh_queue)
            return
        self._refresh_busy = False
        if not success:
            self._refresh_failures = min(self._refresh_failures + 1, 8)
            self._refresh_interval_ms = resource_aware_refresh_interval_ms(
                self._last_sober_processes,
                ram_total_mb=getattr(self, "_last_ram_total_mb", None),
                cpu_count=getattr(self, "_last_cpu_count", None),
                consecutive_errors=self._refresh_failures,
            )
            if hasattr(self, "status_text"):
                self.status_text.configure(text=f"REFRESH WARNING  /  {result}")
            return
        self._refresh_failures = 0
        self._apply_refresh_data(*result)

    def _apply_refresh_data(self, config_audit, ps, session_summary, sober, launcher_state, current):
        """Update Tk widgets; this method is called only by the main thread."""
        self._last_sober_processes = ps.get("sober_processes") or []
        self._last_ram_total_mb = ps.get("ram_total_mb")
        self._last_cpu_count = ps.get("cpu_count")
        self._refresh_interval_ms = resource_aware_refresh_interval_ms(
            self._last_sober_processes, ram_total_mb=self._last_ram_total_mb,
            cpu_count=self._last_cpu_count,
        )
        self._refresh_session_tracker(session_summary)
        self._set_launcher_ui(launcher_state)
        if hasattr(self, "dashboard_status"):
            ready = bool(sober.get("sober_installed"))
            self.dashboard_status.configure(
                text="●  SOBER INSTALLED" if ready else "●  SOBER NOT DETECTED",
                fg=C["green"] if ready else C["amber"],
            )
            self.metrics["sober"][0].configure(text="INSTALLED" if ready else "NOT FOUND")
            sober_version = launcher_state.version or "versión N/D"
            sober_scope = launcher_state.installation_scope or "ámbito N/D"
            self.metrics["sober"][1].configure(
                text=f"{sober_version} · {sober_scope}" if ready else
                ("Flatpak disponible" if sober.get("flatpak_available") else "Flatpak no disponible")
            )
            cpu = ps.get("cpu_model") or "No detectado"
            cpu_load = ps.get("cpu_usage_percent")
            self.metrics["cpu"][0].configure(
                text=f"{cpu_load:.1f}%" if isinstance(cpu_load, (int, float)) else "N/D"
            )
            self.metrics["cpu"][1].configure(text=f"{cpu[:24]} · {ps.get('cpu_count', 'N/D')} hilos")
            ram_available = ps.get("ram_available_mb")
            ram_total = ps.get("ram_total_mb")
            self.metrics["ram"][0].configure(
                text=f"{ram_available} MB" if isinstance(ram_available, (int, float)) else "N/D"
            )
            self.metrics["ram"][1].configure(
                text=f"de {ram_total} MB totales" if isinstance(ram_total, (int, float)) else "Memoria total N/D"
            )
            gpu_names = ps.get("gpu") or []
            gpu_label = gpu_names[0] if gpu_names else "N/D"
            self.metrics["gpu"][0].configure(text=gpu_label[:19] + ("…" if len(gpu_label) > 19 else ""))
            self.metrics["gpu"][1].configure(
                text=f"{len(gpu_names)} dispositivo(s) detectado(s)" if gpu_names else "GPU no detectada"
            )
            self.metrics["profile"][0].configure(text=self.profile.get().replace("_", " ").upper())
            self.metrics["profile"][1].configure(text="Perfil seleccionado")
            gpu = ", ".join(gpu_names) or "No detectada"
            self.hardware_summary.configure(text=(
                f"PROCESSOR\n{cpu}\n\nGRAPHICS\n{gpu}\n\n"
                f"SOber CONFIG\n{'Encontrada' if sober.get('config_exists') else 'Todavía no existe'}\n\n"
                f"FFLAGS\n{len(config_audit.get('known', []))} reconocidas  ·  {len(config_audit.get('unknown', []))} desconocidas\n\n"
                f"CONFIG PATH\n{CONFIG_PATH}"
            ))
        if hasattr(self, "monitor_values"):
            for key, widget in self.monitor_values.items():
                value = ps.get(key)
                suffix = "%" if key == "cpu_usage_percent" and value is not None else (
                    " GB" if key == "disk_free_gb" and value is not None else (
                        " MB" if key in ("ram_available_mb", "ram_total_mb") and value is not None else (
                            " MHz" if key == "cpu_max_mhz" and value is not None else ""
                        )
                    )
                )
                widget.configure(text=f"{value if value is not None else 'N/D'}{suffix}")
            details = [
                f"CPU MODEL       {ps.get('cpu_model') or 'N/D'}",
                f"CPU CLASS       {ps.get('cpu_class')}",
                f"ARCHITECTURE    {ps.get('architecture')}",
                f"CPU GOVERNOR    {ps.get('cpu_governor') or 'N/D'}  (read-only)",
                f"RAM             {ps.get('ram_available_mb')} / {ps.get('ram_total_mb')} MB available/total",
                f"SWAP            {ps.get('swap_free_mb')} / {ps.get('swap_total_mb')} MB free/total",
                f"LOAD AVERAGE    {ps.get('load_average')}",
                f"DISK FREE       {ps.get('disk_free_gb')} GB",
                f"GPU             {', '.join(ps.get('gpu') or []) or 'No detectada'}",
                f"TEMPERATURES    {ps.get('temperatures') or 'Sensores no disponibles'}",
                f"GAMEMODE        {ps.get('gamemode_available')}",
                f"VULKANINFO      {ps.get('vulkaninfo_available')}",
                f"SOBER PROCESSES {ps.get('sober_processes')}",
            ]
            self._set_text(self.monitor_text, "\n".join(details))
        if hasattr(self, "backup_list"):
            self.show_backups()
        if hasattr(self, "graphics_mode"):
            self.graphics_mode.set(current.get("graphics_optimization_mode", "balanced"))
            self.gamemode.set(current.get("enable_gamemode", True))
            self.hidpi.set(current.get("enable_hidpi", False))
            self.opengl.set(current.get("use_opengl", False))

    def _schedule_refresh(self):
        if not self.winfo_exists():
            return
        try:
            minimized = self.state() == "iconic"
        except tk.TclError:
            minimized = False
        if minimized:
            self._refresh_interval_ms = resource_aware_refresh_interval_ms(
                self._last_sober_processes,
                ram_total_mb=getattr(self, "_last_ram_total_mb", None),
                cpu_count=getattr(self, "_last_cpu_count", None),
                minimized=True, consecutive_errors=self._refresh_failures,
            )
        else:
            self.refresh_all()
        self.after(self._refresh_interval_ms, self._schedule_refresh)


if __name__ == "__main__":
    App().mainloop()
