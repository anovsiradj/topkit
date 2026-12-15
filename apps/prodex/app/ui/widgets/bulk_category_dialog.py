"""BulkCategoryDialog - edit the category set of several projects at once.

It reuses :class:`CategoryInput` so the key/value entry has the exact same
autocomplete behaviour as the single-project editor (datalist-like suggestions
with keyboard navigation). The chips carry a checkbox: a checked category is
applied to every selected project, an unchecked shared one is removed from
them.

Only the categories shared by *every* selected project are listed - the ones a
single project has on its own are not shown and never touched.
"""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk

from app.i18n import t
from app.ui.theme import Spacing
from app.ui.widgets.dialog import BaseDialog
from app.ui.widgets.category_input import CategoryInput


class BulkCategoryDialog(BaseDialog):
    """Bulk edit categories for multiple projects."""

    def __init__(self, parent, common_categories: list[str], all_keys: list[str],
                 all_values: dict, count: int = 0):
        super().__init__(parent, t("project_bulk_edit_categories", count=count),
                         width=500, height=460)

        self.common_categories = set(common_categories)
        self.all_keys = all_keys
        self.all_values = all_values
        self.result = None

        # Instructions
        ttk.Label(self.main, text=t("dialog_bulk_edit_instructions"),
                  style="Secondary.TLabel", wraplength=450).pack(anchor=tk.W, pady=(0, Spacing.s3))

        # Same input widget as the single-project editor (autocomplete included)
        self.cat_input = CategoryInput(
            self.main,
            get_keys=lambda: self.all_keys,
            get_values=lambda k: self.all_values.get(k, []),
            on_change=self._on_cat_change,
            checkable=True,
        )
        self.cat_input.pack(fill=tk.X, pady=(0, Spacing.s3))

        # The categories shared by all selected projects start checked
        if self.common_categories:
            self.cat_input.set_categories(sorted(self.common_categories))

        # Buttons (the footer is pinned - the body scrolls behind it)
        btn_frame = ttk.Frame(self.footer)
        btn_frame.pack(fill=tk.X, pady=(Spacing.s5, 0))

        ttk.Button(btn_frame, text=t("dialog_cancel"), command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text=t("dialog_apply"), style="Accent.TButton",
                   command=self._apply).pack(side=tk.RIGHT, padx=Spacing.s2)

    def _on_cat_change(self, cats: list[str]):
        pass  # categories live in cat_input

    def _apply(self):
        # Only the checked categories are applied to every selected project.
        self.result = self.cat_input.get_categories()
        self.ok()
