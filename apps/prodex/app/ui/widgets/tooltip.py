"""Tooltip - a small hover hint for any widget."""

from __future__ import annotations
import tkinter as tk
from typing import Optional

from app.ui.theme import get_colors, Spacing, Typography


class ToolTip:
    """Simple tooltip for any widget."""
    def __init__(self, widget: tk.Widget, text: str, delay: int = 500):
        self.widget = widget
        self.text = text
        self.delay = delay
        self.tip_window: Optional[tk.Toplevel] = None
        self.id: Optional[str] = None
        widget.bind("<Enter>", self._schedule)
        widget.bind("<Leave>", self._hide)
        widget.bind("<ButtonPress>", self._hide)
        # A badge can be destroyed (sidebar refresh) while the tip is pending
        widget.bind("<Destroy>", self._unschedule)

    def _schedule(self, event=None):
        self._unschedule()
        self.id = self.widget.after(self.delay, self._show)

    def _unschedule(self, event=None):
        if self.id:
            try:
                self.widget.after_cancel(self.id)
            except tk.TclError:
                pass          # widget already gone
            self.id = None

    def _show(self):
        if self.tip_window:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")

        colors = get_colors()
        label = tk.Label(tw, text=self.text, background=colors["bg_tertiary"],
                        foreground=colors["text_primary"], relief="solid", borderwidth=1,
                        font=(Typography.get_font_family(), Typography.get_sizes()["caption"]),
                        padx=Spacing.s3, pady=Spacing.s1)
        label.pack()

    def _hide(self, event=None):
        self._unschedule()
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None
