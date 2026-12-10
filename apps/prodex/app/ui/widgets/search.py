"""SearchEntry - a text input with a placeholder."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable

from app.ui.theme import get_colors


class SearchEntry(ttk.Entry):
    """Search input with placeholder.

    The change callback is debounced: the app re-queries the database and
    rebuilds every card on each change, so reporting every keystroke makes
    typing lag on a long project list. Only the last value of a burst is
    reported.
    """

    def __init__(self, parent, placeholder: str = "Search projects...",
                 on_change: Callable[[str], None] = None,
                 debounce_ms: int = 250, **kwargs):
        self.on_change = on_change
        self.placeholder = placeholder
        self.debounce_ms = debounce_ms
        self.var = tk.StringVar()
        self._debounce_timer = None

        super().__init__(parent, textvariable=self.var, style="Search.TEntry", **kwargs)

        self.var.trace_add("write", self._on_var_change)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Destroy>", self._on_destroy)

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
            self._schedule_change()

    def _schedule_change(self):
        """Debounce: cancel the pending report and wait for the pause."""
        self._cancel_timer()
        self._debounce_timer = self.after(self.debounce_ms, self._emit_change)

    def _emit_change(self):
        self._debounce_timer = None
        if self.on_change:
            # get_value() maps the placeholder back to an empty query
            self.on_change(self.get_value())

    def _cancel_timer(self):
        if self._debounce_timer:
            try:
                self.after_cancel(self._debounce_timer)
            except tk.TclError:
                pass
            self._debounce_timer = None

    def _on_destroy(self, event=None):
        """Drop the pending timer - it would run after the widget is gone."""
        self._cancel_timer()

    def get_value(self) -> str:
        val = self.var.get()
        return "" if val == self.placeholder else val

    def set_value(self, value: str):
        self.var.set(value)
        if not value:
            self._show_placeholder()
