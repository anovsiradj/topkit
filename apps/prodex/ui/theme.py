"""Prodex UI Theme - Apple HIG + Fluent 2 design system for ttk."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Literal

from config import CONFIG


# ==================== Colors ====================

class Colors:
    """Semantic color palette - supports light/dark mode."""
    
    # Base semantic colors (auto-adapt to theme)
    @staticmethod
    def get(theme: Literal["light", "dark", "system"] = "system") -> dict:
        import sys
        if theme == "system":
            # Detect system theme on macOS/Windows
            try:
                import subprocess
                result = subprocess.run(
                    ["defaults", "read", "-g", "AppleInterfaceStyle"],
                    capture_output=True, text=True
                )
                theme = "dark" if "Dark" in result.stdout else "light"
            except Exception:
                theme = "light"
        
        if theme == "dark":
            return {
                # Backgrounds
                "bg_primary": "#1E1E1E",
                "bg_secondary": "#252526",
                "bg_tertiary": "#2D2D2D",
                "bg_hover": "#333333",
                "bg_active": "#3E3E42",
                "bg_selected": "#094771",
                "bg_input": "#3C3C3C",
                
                # Borders
                "border": "#3E3E42",
                "border_focus": "#007ACC",
                
                # Text
                "text_primary": "#FFFFFF",
                "text_secondary": "#CCCCCC",
                "text_muted": "#888888",
                "text_inverse": "#1E1E1E",
                
                # Accent
                "accent": "#007ACC",
                "accent_hover": "#005F9E",
                "accent_light": "#007ACC33",
                
                # Semantic
                "success": "#4EC9B0",
                "warning": "#DCDCAA",
                "error": "#F44747",
                "info": "#9CDCFE",
                
                # Tag colors (preserved)
                "tag_default": "#8E8E93",
                "tag_red": "#FF3B30",
                "tag_orange": "#FF9F0A",
                "tag_yellow": "#FFCC00",
                "tag_green": "#34C759",
                "tag_blue": "#007AFF",
                "tag_purple": "#AF52DE",
                "tag_pink": "#FF2D92",
            }
        else:
            return {
                # Backgrounds
                "bg_primary": "#FFFFFF",
                "bg_secondary": "#F3F3F3",
                "bg_tertiary": "#E8E8E8",
                "bg_hover": "#E0E0E0",
                "bg_active": "#D4D4D4",
                "bg_selected": "#0078D7",
                "bg_input": "#FFFFFF",
                
                # Borders
                "border": "#D1D1D1",
                "border_focus": "#0078D7",
                
                # Text
                "text_primary": "#1A1A1A",
                "text_secondary": "#404040",
                "text_muted": "#808080",
                "text_inverse": "#FFFFFF",
                
                # Accent
                "accent": "#0078D7",
                "accent_hover": "#005A9E",
                "accent_light": "#0078D733",
                
                # Semantic
                "success": "#107C10",
                "warning": "#B8860B",
                "error": "#D13438",
                "info": "#0078D7",
                
                # Tag colors
                "tag_default": "#8E8E93",
                "tag_red": "#FF3B30",
                "tag_orange": "#FF9F0A",
                "tag_yellow": "#FFCC00",
                "tag_green": "#34C759",
                "tag_blue": "#007AFF",
                "tag_purple": "#AF52DE",
                "tag_pink": "#FF2D92",
            }


# ==================== Spacing ====================

class Spacing:
    """4px base unit spacing system."""
    xs = 2
    sm = 4
    md = 8
    lg = 12
    xl = 16
    xxl = 24
    xxxl = 32


# ==================== Typography ====================

class Typography:
    """System font stack with clear hierarchy."""
    
    @staticmethod
    def get_font_family() -> str:
        import platform
        system = platform.system()
        if system == "Darwin":
            return ".AppleSystemUIFont"
        elif system == "Windows":
            return "Segoe UI"
        return "system"
    
    @staticmethod
    def get_sizes(base: int = 13) -> dict:
        return {
            "caption": base - 2,      # 11
            "body": base,              # 13
            "body_strong": base,       # 13 bold
            "subtitle": base + 1,      # 14
            "title": base + 3,         # 16
            "title_strong": base + 3,  # 16 bold
            "heading": base + 5,       # 18
            "display": base + 8,       # 21
        }


# ==================== Theme Application ====================

def setup_theme(root: tk.Tk) -> ttk.Style:
    """Configure ttk style with Prodex design system."""
    style = ttk.Style(root)
    
    # Use native theme as base
    try:
        style.theme_use("clam")  # Most customizable
    except tk.TclError:
        pass
    
    colors = Colors.get(CONFIG.theme)
    fonts = Typography.get_sizes(CONFIG.font_size)
    family = Typography.get_font_family()
    
    # ==== Configure base styles ====
    
    # Frame
    style.configure("TFrame", background=colors["bg_primary"])
    style.configure("Card.TFrame", background=colors["bg_secondary"], 
                    borderwidth=1, relief="solid")
    style.map("Card.TFrame", background=[("active", colors["bg_hover"])])
    
    # Label
    style.configure("TLabel", background=colors["bg_primary"], 
                    foreground=colors["text_primary"], font=(family, fonts["body"]))
    style.configure("Secondary.TLabel", foreground=colors["text_secondary"])
    style.configure("Muted.TLabel", foreground=colors["text_muted"], 
                    font=(family, fonts["caption"]))
    style.configure("Title.TLabel", font=(family, fonts["title_strong"], "bold"),
                    foreground=colors["text_primary"])
    style.configure("Subtitle.TLabel", font=(family, fonts["subtitle"]),
                    foreground=colors["text_secondary"])
    style.configure("Caption.TLabel", font=(family, fonts["caption"]),
                    foreground=colors["text_muted"])
    
    # Button
    style.configure("TButton", font=(family, fonts["body"]), padding=(Spacing.md, Spacing.sm))
    style.map("TButton",
        background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])],
        foreground=[("disabled", colors["text_muted"])]
    )
    
    style.configure("Accent.TButton", 
        background=colors["accent"], foreground=colors["text_inverse"],
        font=(family, fonts["body"], "bold"), padding=(Spacing.md, Spacing.sm),
        borderwidth=0
    )
    style.map("Accent.TButton",
        background=[("active", colors["accent_hover"]), ("pressed", colors["accent"])]
    )
    
    style.configure("Ghost.TButton",
        background="transparent", foreground=colors["text_primary"],
        padding=(Spacing.sm, Spacing.xs), borderwidth=0
    )
    style.map("Ghost.TButton",
        background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])]
    )
    
    style.configure("Danger.TButton",
        background=colors["error"], foreground=colors["text_inverse"],
        padding=(Spacing.md, Spacing.sm), borderwidth=0
    )
    style.map("Danger.TButton",
        background=[("active", "#E03030"), ("pressed", "#C02020")]
    )
    
    # Entry
    style.configure("TEntry", 
        fieldbackground=colors["bg_input"], 
        foreground=colors["text_primary"],
        bordercolor=colors["border"],
        lightcolor=colors["border"],
        darkcolor=colors["border"],
        borderwidth=1,
        padding=(Spacing.md, Spacing.sm),
        font=(family, fonts["body"])
    )
    style.map("TEntry",
        bordercolor=[("focus", colors["border_focus"])],
        lightcolor=[("focus", colors["border_focus"])],
        darkcolor=[("focus", colors["border_focus"])]
    )
    
    style.configure("Search.TEntry", padding=(Spacing.lg, Spacing.md))
    
    # Combobox
    style.configure("TCombobox",
        fieldbackground=colors["bg_input"],
        foreground=colors["text_primary"],
        bordercolor=colors["border"],
        padding=(Spacing.md, Spacing.sm),
        font=(family, fonts["body"])
    )
    
    # Treeview (list/table)
    style.configure("Treeview",
        background=colors["bg_primary"],
        foreground=colors["text_primary"],
        fieldbackground=colors["bg_primary"],
        borderwidth=0,
        font=(family, fonts["body"]),
        rowheight=28
    )
    style.configure("Treeview.Heading",
        background=colors["bg_secondary"],
        foreground=colors["text_secondary"],
        font=(family, fonts["caption"], "bold"),
        padding=(Spacing.md, Spacing.sm),
        borderwidth=0
    )
    style.map("Treeview",
        background=[("selected", colors["bg_selected"])],
        foreground=[("selected", colors["text_inverse"])]
    )
    style.map("Treeview.Heading",
        background=[("active", colors["bg_hover"])]
    )
    
    # Scrollbar
    style.configure("Vertical.TScrollbar",
        background=colors["bg_tertiary"],
        troughcolor=colors["bg_primary"],
        borderwidth=0,
        arrowsize=0,
        width=8
    )
    style.map("Vertical.TScrollbar",
        background=[("active", colors["border"]), ("pressed", colors["text_muted"])]
    )
    
    # Separator
    style.configure("TSeparator", background=colors["border"])
    
    # Notebook (tabs)
    style.configure("TNotebook", background=colors["bg_primary"], borderwidth=0)
    style.configure("TNotebook.Tab",
        background=colors["bg_primary"],
        foreground=colors["text_secondary"],
        padding=(Spacing.lg, Spacing.md),
        font=(family, fonts["body"]),
        borderwidth=0
    )
    style.map("TNotebook.Tab",
        background=[("selected", colors["bg_secondary"]), ("active", colors["bg_hover"])],
        foreground=[("selected", colors["accent"])],
        expand=[("selected", (1, 1, 1, 0))]
    )
    
    # Checkbutton/Radiobutton
    style.configure("TCheckbutton", background=colors["bg_primary"],
                    foreground=colors["text_primary"], font=(family, fonts["body"]))
    style.configure("TRadiobutton", background=colors["bg_primary"],
                    foreground=colors["text_primary"], font=(family, fonts["body"]))
    
    # Progressbar
    style.configure("TProgressbar",
        background=colors["accent"],
        troughcolor=colors["bg_tertiary"],
        borderwidth=0,
        thickness=4
    )
    
    # PanedWindow
    style.configure("TPanedWindow", background=colors["bg_primary"])
    style.configure("Sash", background=colors["border"], sashthickness=1)
    
    # Store colors on style for access
    style.colors = colors
    style.fonts = fonts
    style.font_family = family
    
    # Configure root window
    root.configure(bg=colors["bg_primary"])
    root.option_add("*TCombobox*Listbox.font", (family, fonts["body"]))
    root.option_add("*TCombobox*Listbox.background", colors["bg_input"])
    root.option_add("*TCombobox*Listbox.foreground", colors["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", colors["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", colors["text_inverse"])
    
    return style


def get_colors(style: ttk.Style = None) -> dict:
    """Get current color palette."""
    if style and hasattr(style, "colors"):
        return style.colors
    return Colors.get(CONFIG.theme)


def create_tag_style(style: ttk.Style, name: str, color: str) -> None:
    """Create a tag label style with specific color."""
    colors = get_colors(style)
    bg = color + "33"  # 20% opacity
    style.configure(f"Tag.{name}.TLabel",
        background=bg, foreground=color,
        font=(style.font_family, style.fonts["caption"], "bold"),
        padding=(Spacing.sm, Spacing.xs),
        borderwidth=0
    )


# ==================== Icon Helpers ====================

# Unicode icons for cross-platform use
ICONS = {
    # Navigation
    "chevron_right": "\u25B6",
    "chevron_down": "\u25BC",
    "chevron_left": "\u25C0",
    "chevron_up": "\u25B2",
    
    # Actions
    "plus": "\u2795",
    "minus": "\u2796",
    "close": "\u2715",
    "check": "\u2713",
    "edit": "\u270E",
    "delete": "\u1F5D1",
    "search": "\u1F50D",
    "filter": "\u2699",
    "settings": "\u2699",
    "menu": "\u2630",
    "more": "\u22EE",
    
    # Items
    "folder": "\u1F4C1",
    "folder_open": "\u1F4C2",
    "file": "\u1F4C4",
    "project": "\u1F4BC",
    "tag": "\u1F3F7",
    "flag": "\u1F6A9",
    "pin": "\u1F4CC",
    "star": "\u2B50",
    "archive": "\u1F5DC",
    "inbox": "\u1F4E5",
    
    # Groups
    "personal": "\u1F464",
    "work": "\u1F4BC",
    "group": "\u1F465",
    
    # Status
    "active": "\u2705",
    "completed": "\u2714",
    "waiting": "\u23F1",
    "error": "\u26A0",
    "info": "\u2139",
    
    # IDE
    "sublime_text": "\u1F4DD",
    "sublime_merge": "\u1F517",
    "vscode": "\u1F4BB",
    "terminal": "\u2328",
    "external_link": "\u2197",
}


def get_icon(name: str, size: int = 16) -> str:
    """Get icon character."""
    return ICONS.get(name, "\u2022")


# ==================== Dark Mode Detection ====================

def detect_system_theme() -> Literal["light", "dark"]:
    """Detect system theme preference."""
    import platform
    system = platform.system()
    
    if system == "Darwin":
        try:
            import subprocess
            result = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True, text=True, timeout=1
            )
            return "dark" if "Dark" in result.stdout else "light"
        except Exception:
            return "light"
    elif system == "Windows":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if value == 1 else "dark"
        except Exception:
            return "light"
    return "light"


def apply_theme(root: tk.Tk, theme: Literal["light", "dark", "system"] = "system") -> ttk.Style:
    """Apply theme to root window."""
    if theme == "system":
        theme = detect_system_theme()
    CONFIG.theme = theme
    return setup_theme(root)