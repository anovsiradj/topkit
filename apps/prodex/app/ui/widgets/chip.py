"""CategoryChip - a colored category badge."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable

from app.i18n import t
from app.ui.theme import Spacing, Typography
from app.ui.color import category_colors
from app.ui.widgets.tooltip import ToolTip


class CategoryChip(ttk.Label):
    """Colored category chip."""
    def __init__(self, parent, cat: str, on_click: Callable[[str], None] = None, **kwargs):
        super().__init__(parent, **kwargs)
        self.cat = cat
        key, value = cat.split(':', 1) if ':' in cat else (cat, "")

        # Use color utility for consistent colors
        fg_color, bg_color = category_colors(key)

        self.configure(
            text=cat,
            foreground=fg_color,
            background=bg_color,
            font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
            padding=(Spacing.sm, Spacing.xs),
            cursor="hand2" if on_click else ""
        )

        if on_click:
            self.bind("<Button-1>", lambda e: on_click(cat))
            ToolTip(self, t("action_filter_by", category=cat))
