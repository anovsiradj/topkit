"""Tests for app.ui.color - Color utilities."""

from __future__ import annotations
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.color import (
    lighten_color, darken_color, hex_to_rgb, rgb_to_hex,
    consistent_color, category_colors, contrasting_text_color,
    get_theme_colors, LIGHT_COLORS, DARK_COLORS,
    hash_to_hue, hue_to_hex, alpha_blend
)


class TestColorConversion(unittest.TestCase):
    """Test basic color conversion functions."""

    def test_hex_to_rgb(self):
        self.assertEqual(hex_to_rgb("#FF3B30"), (255, 59, 48))
        self.assertEqual(hex_to_rgb("FF3B30"), (255, 59, 48))
        self.assertEqual(hex_to_rgb("#000000"), (0, 0, 0))
        self.assertEqual(hex_to_rgb("#FFFFFF"), (255, 255, 255))

    def test_rgb_to_hex(self):
        self.assertEqual(rgb_to_hex(255, 59, 48), "#ff3b30")
        self.assertEqual(rgb_to_hex(0, 0, 0), "#000000")
        self.assertEqual(rgb_to_hex(255, 255, 255), "#ffffff")

    def test_roundtrip(self):
        original = "#FF3B30"
        rgb = hex_to_rgb(original)
        hex_result = rgb_to_hex(*rgb)
        self.assertEqual(original.lower(), hex_result)


class TestColorManipulation(unittest.TestCase):
    """Test color lightening/darkening."""

    def test_lighten_color(self):
        # Lighten red
        self.assertEqual(lighten_color("#FF3B30", 0.12), "#ff5248")
        
        # Lighten blue - actual implementation
        self.assertEqual(lighten_color("#007AFF", 0.12), "#1e89ff")
        
        # Lighten gray - actual implementation
        self.assertEqual(lighten_color("#8E8E93", 0.12), "#9b9b9f")

    def test_lighten_color_zero_factor(self):
        self.assertEqual(lighten_color("#FF3B30", 0.0), "#ff3b30")

    def test_lighten_color_max_factor(self):
        # Factor of 1.0 should give white
        self.assertEqual(lighten_color("#FF3B30", 1.0), "#ffffff")

    def test_darken_color(self):
        # Actual implementation values
        self.assertEqual(darken_color("#FF3B30", 0.12), "#e0332a")
        self.assertEqual(darken_color("#007AFF", 0.12), "#006be0")

    def test_alpha_blend(self):
        # alpha_blend is alias for lighten_color
        self.assertEqual(alpha_blend("#FF3B30", 0.12), lighten_color("#FF3B30", 0.12))


class TestConsistentColors(unittest.TestCase):
    """Test consistent color generation from strings."""

    def test_consistent_color_deterministic(self):
        c1 = consistent_color("language")
        c2 = consistent_color("language")
        self.assertEqual(c1, c2)

    def test_different_strings_different_colors(self):
        c1 = consistent_color("language")
        c2 = consistent_color("database")
        c3 = consistent_color("framework")
        self.assertNotEqual(c1, c2)
        self.assertNotEqual(c2, c3)
        self.assertNotEqual(c1, c3)

    def test_color_format(self):
        color = consistent_color("test")
        self.assertTrue(color.startswith("#"))
        self.assertEqual(len(color), 7)

    def test_category_colors(self):
        fg, bg = category_colors("language")
        self.assertTrue(fg.startswith("#"))
        self.assertTrue(bg.startswith("#"))
        self.assertEqual(len(fg), 7)
        self.assertEqual(len(bg), 7)
        
        # Background should be lighter than foreground
        fg_rgb = hex_to_rgb(fg)
        bg_rgb = hex_to_rgb(bg)
        self.assertGreater(bg_rgb[0], fg_rgb[0])  # bg red component lighter
        self.assertGreater(bg_rgb[1], fg_rgb[1])
        self.assertGreater(bg_rgb[2], fg_rgb[2])

    def test_same_key_same_colors(self):
        fg1, bg1 = category_colors("language")
        fg2, bg2 = category_colors("language")
        self.assertEqual(fg1, fg2)
        self.assertEqual(bg1, bg2)


class TestContrastingText(unittest.TestCase):
    """Test contrasting text color calculation."""

    def test_white_background(self):
        self.assertEqual(contrasting_text_color("#FFFFFF"), "#1A1A1A")
        self.assertEqual(contrasting_text_color("#F3F3F3"), "#1A1A1A")

    def test_black_background(self):
        self.assertEqual(contrasting_text_color("#000000"), "#FFFFFF")
        self.assertEqual(contrasting_text_color("#1E1E1E"), "#FFFFFF")

    def test_blue_accent(self):
        self.assertEqual(contrasting_text_color("#0078D7"), "#FFFFFF")
        self.assertEqual(contrasting_text_color("#007ACC"), "#FFFFFF")

    def test_green_success(self):
        # Dark green -> light text
        self.assertEqual(contrasting_text_color("#107C10"), "#FFFFFF")
        # Light teal/green -> dark text (it's light enough)
        self.assertEqual(contrasting_text_color("#4EC9B0"), "#1A1A1A")


class TestThemeColors(unittest.TestCase):
    """Test theme color palettes (delegate to theme.Colors = Bootstrap 6)."""

    def test_light_theme_structure(self):
        self.assertIn("bg_primary", LIGHT_COLORS)
        self.assertIn("accent", LIGHT_COLORS)
        self.assertIn("text_primary", LIGHT_COLORS)
        self.assertEqual(LIGHT_COLORS["bg_primary"], "#ffffff")

    def test_dark_theme_structure(self):
        self.assertIn("bg_primary", DARK_COLORS)
        self.assertIn("accent", DARK_COLORS)
        self.assertIn("text_primary", DARK_COLORS)
        self.assertEqual(DARK_COLORS["bg_primary"], "#080a0c")

    def test_get_theme_colors(self):
        light = get_theme_colors("light")
        dark = get_theme_colors("dark")
        self.assertEqual(light["bg_primary"], "#ffffff")
        self.assertEqual(dark["bg_primary"], "#080a0c")


class TestHashToHue(unittest.TestCase):
    """Test hue generation from strings."""

    def test_deterministic(self):
        h1 = hash_to_hue("test")
        h2 = hash_to_hue("test")
        self.assertEqual(h1, h2)

    def test_range(self):
        for s in ["a", "test", "language", "database", "framework", "verylongstring"]:
            hue = hash_to_hue(s)
            self.assertGreaterEqual(hue, 0)
            self.assertLess(hue, 360)

    def test_different_strings(self):
        hues = [hash_to_hue(s) for s in ["a", "b", "c", "language", "database"]]
        self.assertEqual(len(set(hues)), len(hues))  # All unique


class TestHueToHex(unittest.TestCase):
    """Test HSL to hex conversion."""

    def test_basic(self):
        # Red hue
        red = hue_to_hex(0, 1.0, 0.5)
        self.assertEqual(red, "#ff0000")
        
        # Green hue (120)
        green = hue_to_hex(120, 1.0, 0.5)
        self.assertEqual(green, "#00ff00")
        
        # Blue hue (240)
        blue = hue_to_hex(240, 1.0, 0.5)
        self.assertEqual(blue, "#0000ff")

    def test_saturation_lightness(self):
        # Low saturation = gray (actual: #7f7f7f)
        gray = hue_to_hex(0, 0.0, 0.5)
        self.assertEqual(gray, "#7f7f7f")
        
        # Low lightness = dark
        dark = hue_to_hex(0, 1.0, 0.1)
        self.assertEqual(dark, "#330000")


if __name__ == '__main__':
    unittest.main(verbosity=2)