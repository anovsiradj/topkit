"""SearchEntry - a text input with a placeholder."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable

from app.ui.theme import get_colors


class SearchEntry(ttk.Entry):
    """Search input with placeholder."""
    def __init__(self, parent, placeholder: str = "Search projects...",
                 on_change: Callable[[str], None] = None, **kwargs):
        self.on_change = on_change
        self.placeholder = placeholder
        self.var = tk.StringVar()

        super().__init__(parent, textvariable=self.var, style="Search.TEntry", **kwargs)

        self.var.trace_add("write", self._on_var_change)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)

        self._has_focus = False
        self._show_placeholder()

    def _show_placeholder(self):
        if not self.var.get() and not self._has_focus:
            colors = get_colors()
            self.configure(foreground=colors["text_muted"])
            self.delete(0, tk.END)
            self.insert(0, self.placeholder)

    def _on_focus_in(self, event):
        self._has_focus = True
        if self.var.get() == self.placeholder:
            colors = get_colors()
            self.configure(foreground=colors["text_primary"])
            self.delete(0, tk.END)

    def _on_focus_out(self, event):
        self._has_focus = False
        self._show_placeholder()

    def _on_var_change(self, *args):
        if self._has_focus and self.var.get() != self.placeholder:
            if self.on_change:
                self.on_change(self.var.get())

    def get_value(self) -> str:
        val = self.var.get()
        return "" if val == self.placeholder else val

    def set_value(self, value: str):
        self.var.set(value)
        if not value:
            self._show_placeholder()
