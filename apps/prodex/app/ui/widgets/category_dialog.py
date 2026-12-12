"""CategoryDialog - browse the category keys and values that exist."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk

from app.i18n import t
from app.ui.theme import get_colors, Spacing, Typography
from app.ui.color import category_colors
from app.ui.widgets.dialog import BaseDialog
from app.ui.widgets.flow import FlowFrame


class CategoryDialog(BaseDialog):
    """Manage category key/values dialog."""
    def __init__(self, parent, all_categories: dict):
        super().__init__(parent, t("dialog_manage_categories"), width=400, height=500)

        self.all_categories = all_categories

        ttk.Label(self.main, text=t("dialog_category_keys_values"), style="Title.TLabel").pack(anchor=tk.W, pady=(0, Spacing.md))

        # List of keys with values
        canvas = tk.Canvas(self.main, highlightthickness=0, bg=get_colors()["bg_primary"])
        scrollbar = ttk.Scrollbar(self.main, orient=tk.VERTICAL, command=canvas.yview)
        inner = ttk.Frame(canvas)

        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)

        for key, values in sorted(all_categories.items()):
            frame = ttk.Frame(inner)
            frame.pack(fill=tk.X, pady=Spacing.xs)

            ttk.Label(frame, text=f"{key}:", style="Title.TLabel", width=15).pack(side=tk.LEFT)

            # the badges wrap onto a new row instead of overflowing the dialog
            values_frame = FlowFrame(frame)
            values_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

            for value in values:
                # Centralized color utility (stable MD5 hue, readable contrast)
                fg, bg = category_colors(key)
                lbl = ttk.Label(values_frame, text=value,
                              foreground=fg,
                              background=bg,
                              font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                              padding=(Spacing.sm, Spacing.xs))
                values_frame.add(lbl)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))
        ttk.Button(btn_frame, text=t("dialog_close"), command=self.ok).pack(side=tk.RIGHT)
