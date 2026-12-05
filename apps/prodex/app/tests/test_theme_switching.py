"""Tests for theme switching via ProdexApp._set_theme."""

from __future__ import annotations
import sys
import os
import unittest
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.windows import ProdexApp
from app.ui.theme import setup_theme, get_colors, apply_theme, Colors
from app.db import get_conn, get_setting, set_setting, set_language_setting


class TestThemeSwitching(unittest.TestCase):
    """Test runtime theme switching in ProdexApp."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        # Clean settings
        set_setting("theme", "system")
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_initial_theme_from_db(self):
        """Theme should load from db on startup."""
        set_setting("theme", "dark")
        app = ProdexApp(self.root)
        self.assertEqual(app.theme, "dark")

        set_setting("theme", "light")
        app2 = ProdexApp(self.root)
        self.assertEqual(app2.theme, "light")

    def test_switch_to_dark(self):
        """Switching to dark updates colors."""
        app = ProdexApp(self.root)
        app._set_theme("dark")
        self.assertEqual(app.theme, "dark")
        self.assertEqual(app.colors["bg_primary"], "#080a0c")
        self.assertEqual(app.colors["text_primary"], "#f1f2f3")

    def test_switch_to_light(self):
        """Switching to light updates colors."""
        app = ProdexApp(self.root)
        app._set_theme("light")
        self.assertEqual(app.theme, "light")
        self.assertEqual(app.colors["bg_primary"], "#ffffff")
        self.assertEqual(app.colors["text_primary"], "#171a1d")

    def test_switch_to_system(self):
        """Switching to system uses detected theme."""
        app = ProdexApp(self.root)
        app._set_theme("system")
        self.assertEqual(app.theme, "system")

    def test_theme_persists_to_db(self):
        """Theme choice is saved to db."""
        app = ProdexApp(self.root)
        app._set_theme("dark")
        self.assertEqual(get_setting("theme"), "dark")

        app._set_theme("light")
        self.assertEqual(get_setting("theme"), "light")

    def test_style_reference_updates(self):
        """self.style must update after theme switch."""
        app = ProdexApp(self.root)
        old_style = app.style
        app._set_theme("dark")
        # Style object should reflect new colors
        self.assertEqual(app.style.colors["bg_primary"], "#080a0c")
        self.assertEqual(app.colors["bg_primary"], "#080a0c")

    def test_all_themes_roundtrip(self):
        """Switch through all themes without crash."""
        app = ProdexApp(self.root)
        for theme in ["light", "dark", "system", "light", "dark"]:
            app._set_theme(theme)
            self.assertEqual(app.theme, theme)
            self.assertIn("bg_primary", app.colors)

    def test_colors_consistency(self):
        """get_colors style and app.colors stay in sync."""
        app = ProdexApp(self.root)
        app._set_theme("dark")
        # Both must agree
        self.assertEqual(app.colors["bg_primary"], app.style.colors["bg_primary"])
        self.assertEqual(app.colors["accent"], app.style.colors["accent"])


class TestThemePersistence(unittest.TestCase):
    """Test theme persistence across app restarts."""

    def setUp(self):
        set_setting("theme", "system")
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_restart_remembers_theme(self):
        """App restart loads saved theme."""
        # First session: set dark
        app = ProdexApp(self.root)
        app._set_theme("dark")
        self.assertEqual(get_setting("theme"), "dark")
        # Simulate restart by destroying and creating new app
        self.root.destroy()
        self.root = None  # prevent tearDown from re-destroying

        root2 = tk.Tk()
        root2.withdraw()
        app2 = ProdexApp(root2)
        self.assertEqual(app2.theme, "dark")
        self.assertEqual(app2.colors["bg_primary"], "#080a0c")
        app2.root.destroy()


class TestSetupTheme(unittest.TestCase):
    """Test setup_theme function directly."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_setup_dark(self):
        style = setup_theme(self.root, "dark")
        self.assertEqual(style.colors["bg_primary"], "#080a0c")

    def test_setup_light(self):
        style = setup_theme(self.root, "light")
        self.assertEqual(style.colors["bg_primary"], "#ffffff")

    def test_setup_system(self):
        style = setup_theme(self.root, "system")
        self.assertIn("bg_primary", style.colors)

    def test_colors_get(self):
        dark = Colors.get("dark")
        light = Colors.get("light")
        self.assertEqual(dark["bg_primary"], "#080a0c")
        self.assertEqual(light["bg_primary"], "#ffffff")
        self.assertNotEqual(dark["text_primary"], light["text_primary"])

    def test_apply_theme_returns_style(self):
        style = apply_theme(self.root, "dark")
        self.assertEqual(style.colors["bg_primary"], "#080a0c")

    def test_apply_theme_saves_db(self):
        apply_theme(self.root, "dark")
        self.assertEqual(get_setting("theme"), "dark")


class TestStyleReference(unittest.TestCase):
    """Regression tests for ttk.Style reference bug."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_setup_theme_returns_new_style_object(self):
        """REGRESSION: ttk.Style(root) may return new object each call.
        _set_theme must re-capture the returned style or colors go stale.
        """
        style1 = setup_theme(self.root, "light")
        style2 = setup_theme(self.root, "dark")
        # Whether same or different object, the LATEST must have dark colors
        self.assertEqual(style2.colors["bg_primary"], "#080a0c")

    def test_app_set_theme_updates_style_ref(self):
        """REGRESSION: After _set_theme, app.style must reflect new colors."""
        app = ProdexApp(self.root)
        app._set_theme("dark")
        # app.style.colors AND app.colors must both be dark
        self.assertEqual(app.style.colors["bg_primary"], "#080a0c")
        self.assertEqual(app.colors["bg_primary"], "#080a0c")

    def test_no_stale_style_after_multiple_switches(self):
        """REGRESSION: Multiple switches must not leave stale style ref."""
        app = ProdexApp(self.root)
        for theme, expected_bg in [("dark", "#080a0c"), ("light", "#ffffff"),
                                   ("dark", "#080a0c"), ("light", "#ffffff")]:
            app._set_theme(theme)
            self.assertEqual(app.colors["bg_primary"], expected_bg,
                           f"Style went stale after switch to {theme}")


class TestGetColorsThemeState(unittest.TestCase):
    """REGRESSION: get_colors() must read active theme, not frozen CONFIG.theme."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()
        import app.ui.theme as theme_mod
        theme_mod._current_theme = "system"

    def test_get_colors_uses_active_theme_not_frozen_config(self):
        """REGRESSION: after switching theme, get_colors() (no args) must reflect it."""
        import app.ui.theme as theme_mod
        from app.ui.theme import get_colors, apply_theme

        apply_theme(self.root, "dark")
        # get_colors() with no style must return DARK colors
        self.assertEqual(get_colors()["bg_primary"], "#080a0c",
                        "get_colors() still reads frozen CONFIG.theme")
        self.assertEqual(theme_mod._current_theme, "dark")

        apply_theme(self.root, "light")
        self.assertEqual(get_colors()["bg_primary"], "#ffffff")

    def test_get_current_theme(self):
        import app.ui.theme as theme_mod
        apply_theme(self.root, "dark")
        self.assertEqual(theme_mod.get_current_theme(), "dark")


class TestCanvasBgSync(unittest.TestCase):
    """REGRESSION: canvas bg (non-ttk) must update on theme switch."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        set_setting("theme", "system")
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_mainbar_canvas_bg_updates_on_theme_switch(self):
        """REGRESSION: mainbar canvas bg stays white after dark switch."""
        app = ProdexApp(self.root)
        app._set_theme("dark")
        self.assertEqual(app.mainbar.canvas.cget("bg"), "#080a0c",
                        "Canvas bg went stale on theme switch")
        app._set_theme("light")
        self.assertEqual(app.mainbar.canvas.cget("bg"), "#ffffff")

    def test_canvas_bg_matches_app_colors(self):
        app = ProdexApp(self.root)
        for theme in ["dark", "light", "dark"]:
            app._set_theme(theme)
            self.assertEqual(app.mainbar.canvas.cget("bg"), app.colors["bg_primary"])


class TestUiStateSurvivesRebuild(unittest.TestCase):
    """REGRESSION: UI state (view mode) must survive language-switch rebuild."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        set_setting("theme", "system")
        set_language_setting("en")
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()
        set_language_setting("en")
        from app.i18n import set_language
        set_language("en")

    def test_view_mode_survives_language_switch(self):
        """REGRESSION: grid view resets to list on language switch."""
        app = ProdexApp(self.root)
        app.mainbar.set_view_mode("grid")
        self.assertEqual(app.view_mode, "grid")

        app._set_language("id")  # triggers full UI rebuild
        self.assertEqual(app.view_mode, "grid", "view_mode lost on rebuild")
        self.assertEqual(app.mainbar.view_mode, "grid", "mainbar view_mode reset")

    def test_view_mode_syncs_to_app(self):
        """REGRESSION: mainbar view change must sync back to app."""
        app = ProdexApp(self.root)
        app.mainbar.set_view_mode("grid")
        self.assertEqual(app.view_mode, "grid")


class TestBootstrapPalette(unittest.TestCase):
    """Lock in Bootstrap 6 color-mode hex values."""

    def test_light_bg_elevation_ramp(self):
        """Light mode follows Bootstrap body→1..4 elevation ramp."""
        c = Colors.get("light")
        self.assertEqual(c["bg_primary"], "#ffffff")   # bg-body
        self.assertEqual(c["bg_secondary"], "#f6f7f8")  # bg-1
        self.assertEqual(c["bg_tertiary"], "#f1f2f3")   # bg-2
        self.assertEqual(c["bg_hover"], "#e2e5e7")      # bg-3
        self.assertEqual(c["bg_active"], "#c6cbcf")     # bg-4

    def test_dark_bg_elevation_ramp(self):
        """Dark mode follows Bootstrap body→1..4 elevation ramp."""
        c = Colors.get("dark")
        self.assertEqual(c["bg_primary"], "#080a0c")    # bg-body (gray-975)
        self.assertEqual(c["bg_secondary"], "#0f1214")  # bg-1 (gray-950)
        self.assertEqual(c["bg_tertiary"], "#171a1d")   # bg-2 (gray-900)
        self.assertEqual(c["bg_hover"], "#2d3136")      # bg-3 (gray-800)
        self.assertEqual(c["bg_active"], "#444b51")     # bg-4 (gray-700)

    def test_accent_flips_with_mode(self):
        """Primary accent: blue-600 in light, blue-400 in dark (readable both)."""
        self.assertEqual(Colors.get("light")["accent"], "#006ac9")
        self.assertEqual(Colors.get("dark")["accent"], "#00a3ff")

    def test_text_contrast(self):
        """Text colors flip to maintain contrast in each mode."""
        light, dark = Colors.get("light"), Colors.get("dark")
        self.assertEqual(light["text_primary"], "#171a1d")  # dark text on light bg
        self.assertEqual(dark["text_primary"], "#f1f2f3")   # light text on dark bg

    def test_semantic_colors(self):
        """Semantic colors present in both modes."""
        for mode in ("light", "dark"):
            c = Colors.get(mode)
            for key in ("success", "warning", "error", "info", "accent"):
                self.assertTrue(c[key].startswith("#"), f"{mode}/{key} missing")

    def test_palette_is_immutable_copy(self):
        """Colors.get returns a fresh dict (no shared mutable state)."""
        c1 = Colors.get("dark")
        c1["bg_primary"] = "#MUTATED"
        c2 = Colors.get("dark")
        self.assertNotEqual(c2["bg_primary"], "#MUTATED")


if __name__ == '__main__':
    unittest.main(verbosity=2)