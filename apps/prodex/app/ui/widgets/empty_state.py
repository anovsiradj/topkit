"""EmptyState - the illustration shown when a list has no content."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable

from app.ui.theme import get_colors, get_icon, Spacing, Typography


class EmptyState(ttk.Frame):
    """Empty state illustration."""
    def __init__(self, parent, icon: str, title: str, message: str,
                 action_text: str = None, action_callback: Callable = None, **kwargs):
        super().__init__(parent, **kwargs)

        colors = get_colors()

        container = ttk.Frame(self)
        container.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        ttk.Label(container, text=get_icon(icon), font=(Typography.get_font_family(), 48),
                  foreground=colors["text_muted"]).pack(pady=Spacing.lg)

        ttk.Label(container, text=title, style="Title.TLabel").pack()

        ttk.Label(container, text=message, style="Secondary.TLabel",
                  wraplength=300, justify=tk.CENTER).pack(pady=Spacing.md)

        if action_text and action_callback:
            ttk.Button(container, text=action_text, style="Accent.TButton",
                       command=action_callback).pack(pady=Spacing.lg)
