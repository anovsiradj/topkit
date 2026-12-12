"""FlowFrame - lays children out left-to-right and wraps them onto a new row."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk

from app.ui.theme import Spacing


class FlowFrame(ttk.Frame):
    """Frame that lays children out left-to-right and wraps them onto a new
    row when the next child no longer fits the available width.

    The sidebar is only 240px wide, so a key with many values used to push its
    badges out of the window. Children are placed (not packed) so every row can
    be positioned explicitly.
    """

    def __init__(self, parent, gap: int = Spacing.xs, **kwargs):
        super().__init__(parent, **kwargs)
        self.gap = gap
        self._items: list[tk.Widget] = []
        # Height is managed explicitly - placed children do not grow the frame
        self.pack_propagate(False)
        self.bind("<Configure>", self._relayout)

    def add(self, widget: tk.Widget):
        """Add a child to the flow."""
        self._items.append(widget)
        self._relayout()

    def _relayout(self, event=None):
        # drop children that were destroyed directly (set_categories etc.)
        self._items = [w for w in self._items if w.winfo_exists()]
        width = self.winfo_width()
        if width <= 1:
            return

        x = 0
        y = 0
        row_height = 0
        for widget in self._items:
            if widget.winfo_class() == "TLabel":
                # A single item wider than the container wraps onto two lines
                # instead of overflowing the window. Reset first so it can
                # un-wrap again when the container grows.
                widget.configure(wraplength=0)
                if widget.winfo_reqwidth() > width:
                    widget.configure(wraplength=max(1, width - 2))

            w = widget.winfo_reqwidth()
            h = widget.winfo_reqheight()
            if x > 0 and x + w > width:
                y += row_height
                x = 0
                row_height = 0
            widget.place(x=x, y=y)
            x += w + self.gap
            row_height = max(row_height, h)

        self.configure(height=y + row_height)
