"""BaseDialog - the modal dialog shell every project dialog builds on."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk

from app.ui.theme import Spacing


class BaseDialog(tk.Toplevel):
    """Base modal dialog."""
    def __init__(self, parent, title: str, width: int = 480, height: int = 360):
        super().__init__(parent)
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        self.geometry(f"+{x}+{y}")

        self.result = None

        # Main container
        self.main = ttk.Frame(self, padding=Spacing.xl)
        self.main.pack(fill=tk.BOTH, expand=True)

        # Bind Escape
        self.bind("<Escape>", lambda e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)

    def ok(self):
        self.grab_release()
        self.destroy()

    def cancel(self):
        self.result = None
        self.grab_release()
        self.destroy()
