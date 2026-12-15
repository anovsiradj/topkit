"""Prodex UI Theme - Design system for ttk.

Color modes follow Bootstrap 6's token structure (bg-body→1..4 elevation ramp,
fg-body→1..4 foreground ramp, semantic primary/success/danger/warning/info),
with hex values converted from Bootstrap's OKLCH tokens.
Spacing follows Bootstrap 6's spacing utilities (padding / margin / gap / space
on a 1rem base).
See: https://getbootstrap.com/docs/6.0/customize/color-modes/
"""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Literal

from config import CONFIG
from app.vendors.ttkbootstrap import StyleHost, build_checkbutton_style


# ==================== Current Theme State ====================
# CONFIG is frozen, so the active theme lives here (updated by setup/apply_theme).
# get_colors() reads THIS, not CONFIG.theme, so theme switches propagate everywhere.

_current_theme: Literal["light", "dark", "system"] = "system"


def get_current_theme() -> Literal["light", "dark", "system"]:
    """Get the currently active theme."""
    return _current_theme


# ==================== Colors ====================

class Colors:
    """Semantic color palette based on Bootstrap 6 color modes.

    Derived from Bootstrap 6 OKLCH tokens (gray-025..975, blue/green/red/
    yellow/cyan scales) converted to sRGB hex. See:
    https://getbootstrap.com/docs/6.0/customize/color-modes/
    """

    # Semantic color tokens, mapped from Bootstrap's --bg-*/--fg-*/--border-*
    # tokens so the elevation scale mirrors Bootstrap's body→1→2→3→4 ramp.
    _LIGHT = {
        # Backgrounds (bg-body → bg-1..4)
        "bg_primary": "#ffffff",
        "bg_secondary": "#f6f7f8",
        "bg_tertiary": "#f1f2f3",
        "bg_hover": "#e2e5e7",
        "bg_active": "#c6cbcf",
        "bg_selected": "#c9eaff",
        "bg_input": "#ffffff",
        # Borders
        "border": "#c6cbcf",
        "border_focus": "#006ac9",
        # Foregrounds (fg-body, fg-2, fg-3)
        "text_primary": "#171a1d",
        "text_secondary": "#444b51",
        "text_muted": "#77828c",
        "text_inverse": "#ffffff",
        # Accent (primary)
        "accent": "#006ac9",
        "accent_hover": "#004e97",
        # Semantic (success/danger/warning/info fg)
        "success": "#008c45",
        "warning": "#a87700",
        "error": "#b61e35",
        "info": "#008ec4",
        # Default tag color (gray-500)
        "tag_default": "#77828c",
    }

    _DARK = {
        # Backgrounds (bg-body → bg-1..4)
        "bg_primary": "#080a0c",
        "bg_secondary": "#0f1214",
        "bg_tertiary": "#171a1d",
        "bg_hover": "#2d3136",
        "bg_active": "#444b51",
        "bg_selected": "#001c3d",
        "bg_input": "#2d3136",
        # Borders
        "border": "#444b51",
        "border_focus": "#00a3ff",
        # Foregrounds (fg-body, fg-1, fg-3)
        "text_primary": "#f1f2f3",
        "text_secondary": "#abb2b8",
        "text_muted": "#77828c",
        "text_inverse": "#171a1d",
        # Accent (primary)
        "accent": "#00a3ff",
        "accent_hover": "#49bcff",
        # Semantic
        "success": "#00c27b",
        "warning": "#ffd600",
        "error": "#f1626a",
        "info": "#00c6fb",
        # Default tag color
        "tag_default": "#77828c",
    }

    # Base semantic colors (auto-adapt to theme)
    @staticmethod
    def get(theme: Literal["light", "dark", "system"] = "system") -> dict:
        if theme == "system":
            # one cross-platform detector (macOS/Windows/Linux), not a
            # per-call `defaults read` subprocess here
            theme = detect_system_theme()

        if theme == "dark":
            return dict(Colors._DARK)
        return dict(Colors._LIGHT)


# ==================== Spacing ====================

class Spacing:
    """Bootstrap 6 spacing scale (``$spacers``).

    Bootstrap's ``$spacer`` is ``1rem`` (16px) and its spacing utilities run
    from ``0`` to ``12``. Every token here is the pixel value of the matching
    Bootstrap utility, so ``Spacing.s4`` is the value of ``.p-4``, ``.m-4``,
    ``.gap-4`` and ``.space-y-4`` alike - one scale for padding, margin, gap
    and space.

    See: https://getbootstrap.com/docs/6.0/utilities/space/
    """

    s0 = 0
    s1 = 4
    s2 = 6
    s3 = 8
    s4 = 12
    s5 = 16
    s6 = 20
    s7 = 24
    s8 = 28
    s9 = 32
    s10 = 36
    s11 = 40
    s12 = 48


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

def _asset_hosts(root: tk.Tk) -> dict:
    """The hosts that own the rendered checkbox images, per root.

    The ttk elements reference the rendered images, so the host that owns
    them has to outlive the style object: a garbage collected PhotoImage
    leaves the indicator blank. The hosts live on the root (the elements
    live in the root's interpreter too) and die with it. One host per theme
    keeps the images of a theme stable - ttk has no ``element delete``, so
    the indicator element of a theme is created once and then reused.
    """
    hosts = getattr(root, "_prodex_asset_hosts", None)
    if hosts is None:
        hosts = {}
        root._prodex_asset_hosts = hosts
    return hosts


def setup_theme(root: tk.Tk, theme: Literal["light", "dark", "system"] = "system") -> ttk.Style:
    """Configure ttk style with Prodex design system."""
    global _current_theme
    _current_theme = theme

    style = ttk.Style(root)

    # Use native theme as base
    try:
        style.theme_use("clam")  # Most customizable
    except tk.TclError:
        pass

    colors = Colors.get(theme)
    fonts = Typography.get_sizes(CONFIG.font_size)
    family = Typography.get_font_family()
    
    # ==== Configure base styles ====
    
    # Frame
    style.configure("TFrame", background=colors["bg_primary"])
    
    # Card styles (Bootstrap-inspired)
    style.configure("Card.TFrame", background=colors["bg_secondary"],
                    borderwidth=1, relief="solid", bordercolor=colors["border"])
    style.configure("CardHover.TFrame", background=colors["bg_tertiary"],
                    borderwidth=1, relief="solid", bordercolor=colors["accent"])
    style.configure("CardSelected.TFrame", background=colors["bg_selected"],
                    borderwidth=2, relief="solid", bordercolor=colors["accent"])
    
    # Card typography
    style.configure("CardTitle.TLabel", font=(family, fonts["title_strong"], "bold"),
                    foreground=colors["text_primary"])
    style.configure("CardSubtitle.TLabel", font=(family, fonts["caption"]),
                    foreground=colors["text_muted"])
    style.configure("CardIcon.TLabel", font=(family, 20), foreground=colors["accent"])
    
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
    
    # Button (.btn: padding .75rem .375rem)
    style.configure("TButton", font=(family, fonts["body"]), padding=(Spacing.s4, Spacing.s2))
    style.map("TButton",
        background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])],
        foreground=[("disabled", colors["text_muted"])]
    )
    
    style.configure("Accent.TButton", 
        background=colors["accent"], foreground=colors["text_inverse"],
        font=(family, fonts["body"], "bold"), padding=(Spacing.s4, Spacing.s2),
        borderwidth=0
    )
    style.map("Accent.TButton",
        background=[("active", colors["accent_hover"]), ("pressed", colors["accent"])]
    )
    
    # Ghost button - flat, blends into the surface it sits on.
    #
    # NOTE: never use "transparent" as a ttk background. Tk has no such color
    # ("unknown color name 'transparent'"), so clam's Button.border element
    # cannot build its 3D border and contributes no size - the button collapses
    # to a few pixels and becomes practically unclickable. Use the real
    # surface color of the parent instead.
    style.configure("Ghost.TButton",
        background=colors["bg_primary"], foreground=colors["text_primary"],
        padding=(Spacing.s3, Spacing.s1), borderwidth=0
    )
    style.map("Ghost.TButton",
        background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])],
        foreground=[("disabled", colors["text_muted"])]
    )

    # Selected toggle state (filled with the accent color)
    style.configure("Accent.Ghost.TButton",
        background=colors["accent"], foreground=colors["text_inverse"],
        font=(family, fonts["body"], "bold"),
        padding=(Spacing.s3, Spacing.s1), borderwidth=0
    )
    style.map("Accent.Ghost.TButton",
        background=[("active", colors["accent_hover"]), ("pressed", colors["accent"])]
    )

    # Segmented toggle (sidebar view switch): inactive segment stays visible
    style.configure("Toggle.TButton",
        background=colors["bg_secondary"], foreground=colors["text_primary"],
        padding=(Spacing.s4, Spacing.s2), borderwidth=0
    )
    style.map("Toggle.TButton",
        background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])]
    )
    style.configure("Accent.Toggle.TButton",
        background=colors["accent"], foreground=colors["text_inverse"],
        font=(family, fonts["body"], "bold"),
        padding=(Spacing.s4, Spacing.s2), borderwidth=0
    )
    style.map("Accent.Toggle.TButton",
        background=[("active", colors["accent_hover"]), ("pressed", colors["accent"])]
    )

    # Ghost buttons living on a card surface (must match the card background)
    #
    # The selection checkbox is drawn with ttkbootstrap's checkbox artwork
    # (app/vendors/ttkbootstrap): clam's default indicator was a small grey
    # square that made the card selection look unfinished.
    hosts = _asset_hosts(root)
    host = hosts.get(theme)
    if host is None:
        host = StyleHost(style)
        hosts[theme] = host
    else:
        host.style = style
    for name, bg in (("Card", "bg_secondary"),
                     ("CardHover", "bg_tertiary"),
                     ("CardSelected", "bg_selected")):
        style.configure(f"{name}.TGhost.TButton",
            background=colors[bg], foreground=colors["text_secondary"],
            padding=(Spacing.s2, Spacing.s1), borderwidth=0
        )
        style.map(f"{name}.TGhost.TButton",
            background=[("active", colors["bg_hover"]), ("pressed", colors["bg_active"])]
        )
        # The selection checkbox sits on the card surface too
        build_checkbutton_style(host, f"{name}.TCheckbutton", tag=theme,
            surface=colors[bg], accent=colors["accent"],
            border=colors["text_muted"], on_accent=colors["text_inverse"],
            font_family=family, font_size=fonts["body"])
    
    style.configure("Danger.TButton",
        background=colors["error"], foreground=colors["text_inverse"],
        padding=(Spacing.s4, Spacing.s2), borderwidth=0
    )
    style.map("Danger.TButton",
        background=[("active", "#E03030"), ("pressed", "#C02020")]
    )
    
    # Entry (.form-control: padding .75rem .375rem)
    style.configure("TEntry", 
        fieldbackground=colors["bg_input"], 
        foreground=colors["text_primary"],
        bordercolor=colors["border"],
        lightcolor=colors["border"],
        darkcolor=colors["border"],
        borderwidth=1,
        padding=(Spacing.s4, Spacing.s2),
        font=(family, fonts["body"])
    )
    style.map("TEntry",
        bordercolor=[("focus", colors["border_focus"])],
        lightcolor=[("focus", colors["border_focus"])],
        darkcolor=[("focus", colors["border_focus"])]
    )
    
    style.configure("Search.TEntry", padding=(Spacing.s5, Spacing.s3))
    
    # Combobox (.form-select: padding .75rem .375rem)
    style.configure("TCombobox",
        fieldbackground=colors["bg_input"],
        foreground=colors["text_primary"],
        bordercolor=colors["border"],
        padding=(Spacing.s4, Spacing.s2),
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
        padding=(Spacing.s3, Spacing.s2),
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
        padding=(Spacing.s4, Spacing.s3),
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
    """Get current color palette (uses active theme, not frozen CONFIG)."""
    if style and hasattr(style, "colors"):
        return style.colors
    return Colors.get(_current_theme)


# ==================== Icon Helpers ====================

# Unicode icons for cross-platform use
# NOTE: supplementary-plane characters need the 8-digit \U escape.
# "\u1F4C1" would be parsed as U+1F4C followed by a literal "1".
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
    "delete": "\U0001F5D1",
    "search": "\U0001F50D",
    "filter": "\u2699",
    "settings": "\u2699",
    "menu": "\u2630",
    "more": "\u22EE",
    
    # Items
    "folder": "\U0001F4C1",
    "folder_open": "\U0001F4C2",
    "file": "\U0001F4C4",
    "project": "\U0001F4BC",
    "tag": "\U0001F3F7",
    "flag": "\U0001F6A9",
    "pin": "\U0001F4CC",
    "star": "\u2B50",
    "archive": "\U0001F5DC",
    "inbox": "\U0001F4E5",
    
    # Groups
    "personal": "\U0001F464",
    "work": "\U0001F4BC",
    "group": "\U0001F465",
    
    # Status
    "active": "\u2705",
    "completed": "\u2714",
    "waiting": "\u23F1",
    "error": "\u26A0",
    "info": "\u2139",
    
    # IDE
    "sublime_text": "\U0001F4DD",
    "sublime_merge": "\U0001F517",
    "vscode": "\U0001F4BB",
    "terminal": "\u2328",
    "external_link": "\u2197",
    
    # View modes
    "list": "\u2630",
    "grid": "\u25A6",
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
    """Apply theme to root window (saves to db)."""
    from app.db import set_setting
    set_setting("theme", theme)
    return setup_theme(root, theme)