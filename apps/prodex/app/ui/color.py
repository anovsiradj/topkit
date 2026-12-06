"""Prodex Color Utilities - Centralized color handling for Tkinter."""

from __future__ import annotations
import colorsys
import hashlib
from typing import Tuple


# ==================== Core Color Functions ====================

def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert hex color to RGB tuple."""
    hex_color = hex_color.lstrip('#')
    return (
        int(hex_color[0:2], 16),
        int(hex_color[2:4], 16),
        int(hex_color[4:6], 16)
    )


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """Convert RGB tuple to hex color."""
    return f"#{r:02x}{g:02x}{b:02x}"


def lighten_color(hex_color: str, factor: float = 0.15) -> str:
    """Lighten a hex color by blending with white.
    
    Args:
        hex_color: Hex color string (e.g., "#FF3B30")
        factor: Blend factor 0-1 (0.1 = 10% lighter, 0.5 = 50% lighter)
    
    Returns:
        Lightened hex color string
    """
    r, g, b = hex_to_rgb(hex_color)
    r = int(r + (255 - r) * factor)
    g = int(g + (255 - g) * factor)
    b = int(b + (255 - b) * factor)
    return rgb_to_hex(r, g, b)


def darken_color(hex_color: str, factor: float = 0.15) -> str:
    """Darken a hex color by blending with black."""
    r, g, b = hex_to_rgb(hex_color)
    r = int(r * (1 - factor))
    g = int(g * (1 - factor))
    b = int(b * (1 - factor))
    return rgb_to_hex(r, g, b)


def alpha_blend(hex_color: str, alpha: float) -> str:
    """Blend color with white at given alpha (0-1).
    Returns opaque hex color that simulates transparency over white.
    """
    return lighten_color(hex_color, alpha)


def contrasting_text_color(hex_color: str) -> str:
    """Get contrasting text color (black or white) for a background color."""
    r, g, b = hex_to_rgb(hex_color)
    # Calculate luminance
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#1A1A1A" if luminance > 0.5 else "#FFFFFF"


# ==================== Semantic Color Generation ====================

def hash_to_hue(text: str) -> int:
    """Generate consistent hue (0-359) from string."""
    hash_val = int(hashlib.md5(text.encode()).hexdigest(), 16)
    return hash_val % 360


def hue_to_hex(hue: int, saturation: float = 0.6, lightness: float = 0.5) -> str:
    """Convert HSL to hex color."""
    r, g, b = colorsys.hls_to_rgb(hue / 360, lightness, saturation)
    return rgb_to_hex(int(r * 255), int(g * 255), int(b * 255))


def consistent_color(text: str, saturation: float = 0.6, lightness: float = 0.5) -> str:
    """Generate consistent color from text string."""
    hue = hash_to_hue(text)
    return hue_to_hex(hue, saturation, lightness)


def consistent_color_pair(text: str) -> Tuple[str, str]:
    """Get (foreground, background) color pair for a category.

    A deep shade of the hue as foreground on a pale tint of the same hue as
    background. Keeps the label readable on light *and* dark surfaces
    (Bootstrap-style badge contrast).
    """
    base = consistent_color(text)
    fg = darken_color(base, 0.45)
    bg = lighten_color(base, 0.85)
    return fg, bg


# ==================== Tkinter-Safe Color Helpers ====================

def tk_safe_bg(fg_color: str, alpha_factor: float = 0.12) -> str:
    """Get Tkinter-safe background color for a foreground color.
    Tkinter doesn't support alpha in hex, so we blend with white.
    """
    return lighten_color(fg_color, alpha_factor)


def category_colors(key: str) -> Tuple[str, str]:
    """Get (fg, bg) colors for a category key."""
    return consistent_color_pair(key)


# ==================== Theme-Aware Colors ====================
# Single source of truth lives in app.ui.theme.Colors (Bootstrap 6 tokens).
# These re-export it so callers of color.py get the same palette.

def get_theme_colors(theme: str = "system") -> dict:
    """Get color palette for theme (delegates to theme.Colors)."""
    from app.ui.theme import Colors
    return Colors.get(theme)


# Backwards-compatible aliases (evaluated lazily to avoid import cycle at load)
def __getattr__(name: str):
    if name in ("LIGHT_COLORS", "DARK_COLORS"):
        from app.ui.theme import Colors
        return Colors.get("dark" if name == "DARK_COLORS" else "light")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ==================== Export All ====================

__all__ = [
    # Core
    "hex_to_rgb",
    "rgb_to_hex",
    "lighten_color",
    "darken_color",
    "alpha_blend",
    "contrasting_text_color",
    # Semantic
    "hash_to_hue",
    "hue_to_hex",
    "consistent_color",
    "consistent_color_pair",
    "category_colors",
    # Tkinter
    "tk_safe_bg",
    # Theme
    "LIGHT_COLORS",
    "DARK_COLORS",
    "get_theme_colors",
]