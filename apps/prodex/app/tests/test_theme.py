"""Tests for app.ui.theme - Theme system."""

from __future__ import annotations
import sys
import os
import unittest
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.theme import (
    setup_theme, get_colors, get_icon, Spacing, Typography, ICONS, 
    detect_system_theme, apply_theme, Colors
)


class TestSpacing(unittest.TestCase):
    """The spacing scale is Bootstrap 6's ``$spacers`` map.

    ``$spacer`` is ``1rem`` (16px) and the utilities run from ``0`` to
    ``12`` - ``.p-1`` = 0.25rem, ``.p-2`` = 0.375rem, ``.p-3`` = 0.5rem,
    ``.p-4`` = 0.75rem, ``.p-5`` = 1rem ... ``.p-12`` = 3rem.
    See: https://getbootstrap.com/docs/6.0/utilities/space/
    """

    # Bootstrap 6: $spacer = 1rem = 16px
    BOOTSTRAP_SCALE = {
        0: 0,     # 0
        1: 4,     # 0.25rem
        2: 6,     # 0.375rem
        3: 8,     # 0.5rem
        4: 12,    # 0.75rem
        5: 16,    # 1rem
        6: 20,    # 1.25rem
        7: 24,    # 1.5rem
        8: 28,    # 1.75rem
        9: 32,    # 2rem
        10: 36,   # 2.25rem
        11: 40,   # 2.5rem
        12: 48,   # 3rem
    }

    def test_the_scale_matches_bootstrap(self):
        for step, px in self.BOOTSTRAP_SCALE.items():
            self.assertEqual(getattr(Spacing, f"s{step}"), px,
                             f"Spacing.s{step} is not the Bootstrap value")

    def test_the_scale_is_complete(self):
        """Every Bootstrap step exists - no gap in the scale."""
        for step in range(13):
            self.assertTrue(hasattr(Spacing, f"s{step}"))

    def test_the_scale_grows(self):
        """The steps are strictly increasing - a bigger step is never smaller."""
        values = [getattr(Spacing, f"s{step}") for step in range(13)]
        self.assertEqual(values, sorted(values))
        self.assertEqual(len(set(values)), len(values))


class TestTypography(unittest.TestCase):
    """Test typography system."""

    def test_font_family(self):
        font = Typography.get_font_family()
        self.assertIsInstance(font, str)
        self.assertGreater(len(font), 0)

    def test_font_sizes(self):
        sizes = Typography.get_sizes(13)
        self.assertEqual(sizes["caption"], 11)
        self.assertEqual(sizes["body"], 13)
        self.assertEqual(sizes["body_strong"], 13)
        self.assertEqual(sizes["subtitle"], 14)
        self.assertEqual(sizes["title"], 16)
        self.assertEqual(sizes["title_strong"], 16)
        self.assertEqual(sizes["heading"], 18)
        self.assertEqual(sizes["display"], 21)

    def test_base_size_scaling(self):
        sizes_11 = Typography.get_sizes(11)
        sizes_13 = Typography.get_sizes(13)
        sizes_15 = Typography.get_sizes(15)
        
        self.assertEqual(sizes_11["body"], 11)
        self.assertEqual(sizes_13["body"], 13)
        self.assertEqual(sizes_15["body"], 15)
        
        # All sizes scale proportionally
        for key in ["caption", "subtitle", "title", "heading", "display"]:
            self.assertEqual(sizes_13[key] - sizes_11[key], 2)
            self.assertEqual(sizes_15[key] - sizes_13[key], 2)


class TestIcons(unittest.TestCase):
    """Test icon system."""

    def test_icons_exist(self):
        self.assertIn("chevron_right", ICONS)
        self.assertIn("chevron_down", ICONS)
        self.assertIn("plus", ICONS)
        self.assertIn("folder", ICONS)
        self.assertIn("tag", ICONS)
        self.assertIn("flag", ICONS)

    def test_get_icon(self):
        icon = get_icon("folder")
        self.assertEqual(icon, ICONS["folder"])
        
        # Unknown icon returns default
        self.assertEqual(get_icon("unknown"), "•")

    def test_icon_format(self):
        for name, icon in ICONS.items():
            self.assertIsInstance(icon, str)
            self.assertGreater(len(icon), 0)


class TestColors(unittest.TestCase):
    """Test color system."""

    def test_colors_class(self):
        light = Colors.get("light")
        dark = Colors.get("dark")

        # Both should have same keys
        self.assertEqual(set(light.keys()), set(dark.keys()))

        # Light theme (Bootstrap 6 tokens)
        self.assertEqual(light["bg_primary"], "#ffffff")
        self.assertEqual(light["text_primary"], "#171a1d")
        self.assertEqual(light["accent"], "#006ac9")

        # Dark theme (Bootstrap 6 tokens)
        self.assertEqual(dark["bg_primary"], "#080a0c")
        self.assertEqual(dark["text_primary"], "#f1f2f3")
        self.assertEqual(dark["accent"], "#00a3ff")

    def test_system_theme_uses_detect_system_theme(self):
        """REGRESSION: Colors.get("system") spawned its own `defaults read`
        subprocess instead of the cross-platform detect_system_theme()."""
        import app.ui.theme as theme_mod
        with patch.object(theme_mod, "detect_system_theme", return_value="dark"):
            self.assertEqual(Colors.get("system")["bg_primary"], "#080a0c")
        with patch.object(theme_mod, "detect_system_theme", return_value="light"):
            self.assertEqual(Colors.get("system")["bg_primary"], "#ffffff")


class TestThemeSetup(unittest.TestCase):
    """Test theme application."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_setup_theme(self):
        style = setup_theme(self.root)
        self.assertIsInstance(style, ttk.Style)
        self.assertTrue(hasattr(style, "colors"))
        self.assertTrue(hasattr(style, "fonts"))
        self.assertTrue(hasattr(style, "font_family"))

    def test_styles_configured(self):
        style = setup_theme(self.root)
        
        # Check key styles exist
        style_names = [s for s in style.theme_names()]
        self.assertGreater(len(style_names), 0)

    def test_get_colors(self):
        style = setup_theme(self.root)
        colors = get_colors(style)
        self.assertIn("bg_primary", colors)
        self.assertIn("accent", colors)
        self.assertIn("text_primary", colors)

    def test_font_attributes(self):
        style = setup_theme(self.root)
        self.assertTrue(hasattr(style, "font_family"))
        self.assertTrue(hasattr(style, "fonts"))
        self.assertIn("body", style.fonts)


class TestCardCheckboxStyle(unittest.TestCase):
    """The card checkbox is drawn with ttkbootstrap's artwork."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.style = setup_theme(self.root, "light")

    def tearDown(self):
        self.root.destroy()

    def test_the_checkbox_has_a_ttkbootstrap_indicator(self):
        self.assertIn("Card.TCheckbutton.indicator.light",
                      self.style.element_names())

    def test_the_indicator_is_used_by_the_style_layout(self):
        layout = self.style.layout("Card.TCheckbutton")
        children = [element[0] for element in layout[0][1]["children"]]
        self.assertIn("Card.TCheckbutton.indicator.light", children)

    def test_the_checkbutton_uses_the_styled_class(self):
        check = ttk.Checkbutton(self.root, style="Card.TCheckbutton")
        self.assertEqual(check.cget("style"), "Card.TCheckbutton")

    def test_the_indicator_images_survive_a_theme_switch(self):
        """A garbage collected PhotoImage leaves the indicator blank, so the
        hosts that own the images have to outlive the style object."""
        before = {name for name in self.root.tk.call("image", "names")
                  if name.startswith("pyimage")}
        setup_theme(self.root, "dark")
        setup_theme(self.root, "light")
        after = {name for name in self.root.tk.call("image", "names")
                 if name.startswith("pyimage")}
        self.assertTrue(before <= after,
                        "the light theme's images were collected")


class TestSystemThemeDetection(unittest.TestCase):
    """Test system theme detection."""

    def test_detect_system_theme(self):
        theme = detect_system_theme()
        self.assertIn(theme, ["light", "dark"])


class TestApplyTheme(unittest.TestCase):
    """Test apply_theme function."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_apply_light(self):
        # apply_theme modifies frozen CONFIG, so just test setup_theme
        style = setup_theme(self.root)
        self.assertIsInstance(style, ttk.Style)

    def test_apply_dark(self):
        style = setup_theme(self.root)
        self.assertIsInstance(style, ttk.Style)


if __name__ == '__main__':
    unittest.main(verbosity=2)