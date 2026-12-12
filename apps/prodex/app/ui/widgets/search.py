"""SearchEntry - a text input with a placeholder."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable

from app.ui.theme import get_colors
from app.ui.widgets.debounce import Debouncer


class SearchEntry(ttk.Entry):
    """Search input with placeholder.

    The change callback is debounced: the app re-queries the database and
    rebuilds every card on each change, so reporting every keystroke makes
    typing lag on a long project list. Only the last value of a burst is
    reported.

    Every real value change is reported - a programmatic ``set_value()`` too,
    even when the entry does not have the focus (the click-outside blur makes
    the unfocused state the normal one). The placeholder itself is not a
    query and is never reported.
    """

    def __init__(self, parent, placeholder: str = "Search projects...",
                 on_change: Callable[[str], None] = None,
                 debounce_ms: int = 250, **kwargs):
        self.on_change = on_change
        self.placeholder = placeholder
        self.debounce_ms = debounce_ms
        self.var = tk.StringVar()
        # set while the placeholder is put in or taken out - that is not a
        # change of the query
        self._suppress = False

        super().__init__(parent, textvariable=self.var, style="Search.TEntry", **kwargs)

        self._debounce = Debouncer(self, self._emit_change, debounce_ms)
        self.var.trace_add("write", self._on_var_change)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Destroy>", self._on_destroy)

        self._has_focus = False
        self._show_placeholder()

    def _set_value(self, value: str):
        """Set the value without reporting it (placeholder handling)."""
        self._suppress = True
        try:
            self.var.set(value)
        finally:
            self._suppress = False

    def _show_placeholder(self):
        if not self.var.get() and not self._has_focus:
            colors = get_colors()
            self.configure(foreground=colors["text_muted"])
            self._set_value(self.placeholder)

    def _on_focus_in(self, event):
        self._has_focus = True
        if self.var.get() == self.placeholder:
            colors = get_colors()
            self.configure(foreground=colors["text_primary"])
            self._set_value("")

    def _on_focus_out(self, event):
        self._has_focus = False
        self._show_placeholder()

    def _on_var_change(self, *args):
        if self._suppress:
            return
        if self.var.get() == self.placeholder:
            # the placeholder is not a query
            return
        self._schedule_change()

    def _schedule_change(self):
        """Debounce: cancel the pending report and wait for the pause."""
        self._debounce.schedule()

    def _emit_change(self):
        if self.on_change:
            # get_value() maps the placeholder back to an empty query
            self.on_change(self.get_value())

    def _on_destroy(self, event=None):
        """Drop the pending timer - it would run after the widget is gone."""
        self._debounce.cancel()

    def get_value(self) -> str:
        val = self.var.get()
        return "" if val == self.placeholder else val

    def set_value(self, value: str):
        """Set the query - it is reported like a typed value."""
        self.var.set(value)
        if not value:
            self._show_placeholder()
