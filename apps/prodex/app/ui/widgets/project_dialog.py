"""ProjectDialog - add / edit a project (name, path, description, categories)."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk

from app.i18n import t
from app.ui.theme import Spacing, Typography
from app.db import Project
from app.ui.widgets.dialog import BaseDialog
from app.ui.widgets.category_input import CategoryInput


class ProjectDialog(BaseDialog):
    """Add/Edit project dialog."""
    def __init__(self, parent, project: Project = None, all_keys: list = None, all_values: dict = None):
        title = t("dialog_edit_project" if project else "dialog_add_project")
        super().__init__(parent, title, width=500, height=500)

        self.project = project
        self.all_keys = all_keys or []
        self.all_values = all_values or {}

        # Name
        ttk.Label(self.main, text=t("dialog_name"), style="Title.TLabel").pack(anchor=tk.W)
        self.name_var = tk.StringVar(value=project.name if project else "")
        self.name_entry = ttk.Entry(self.main, textvariable=self.name_var,
                                    font=(Typography.get_font_family(), 13))
        self.name_entry.pack(fill=tk.X, pady=(Spacing.s2, Spacing.s3))

        # Path
        ttk.Label(self.main, text=t("dialog_path"), style="Title.TLabel").pack(anchor=tk.W)
        path_frame = ttk.Frame(self.main)
        path_frame.pack(fill=tk.X, pady=(Spacing.s2, Spacing.s3))

        self.path_var = tk.StringVar(value=project.path if project else "")
        ttk.Entry(path_frame, textvariable=self.path_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(path_frame, text=t("dialog_browse"), style="Ghost.TButton",
                  command=self._browse_path).pack(side=tk.LEFT, padx=(Spacing.s2, 0))

        # Categories
        ttk.Label(self.main, text=t("dialog_categories"), style="Title.TLabel").pack(anchor=tk.W)

        existing_cats = project.categories if project else []

        self.cat_input = CategoryInput(
            self.main,
            get_keys=lambda: self.all_keys,
            get_values=lambda k: self.all_values.get(k, []),
            on_change=self._on_cat_change
        )
        self.cat_input.pack(fill=tk.X, pady=(Spacing.s2, Spacing.s3))

        if existing_cats:
            self.cat_input.set_categories(existing_cats)

        # Description
        ttk.Label(self.main, text=t("dialog_description"), style="Title.TLabel").pack(anchor=tk.W)
        self.desc_text = tk.Text(self.main, height=4, wrap=tk.WORD,
                                font=(Typography.get_font_family(), 13))
        self.desc_text.pack(fill=tk.X, pady=(Spacing.s2, Spacing.s3))
        if project and project.description:
            self.desc_text.insert("1.0", project.description)

        # Buttons (the footer is pinned - the body scrolls behind it)
        btn_frame = ttk.Frame(self.footer)
        btn_frame.pack(fill=tk.X, pady=(Spacing.s5, 0))

        ttk.Button(btn_frame, text=t("dialog_cancel"), command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text=t("dialog_save"), style="Accent.TButton", command=self._save).pack(side=tk.RIGHT, padx=Spacing.s2)

        # Focus name field
        self.name_entry.focus_set()

    def _on_cat_change(self, cats: list[str]):
        pass  # Categories stored in cat_input

    def _browse_path(self):
        from tkinter import filedialog
        path = filedialog.askdirectory(title=t("dialog_select_directory"))
        if path:
            self.path_var.set(path)
            if not self.name_var.get():
                import os
                self.name_var.set(os.path.basename(path))

    def _save(self):
        name = self.name_var.get().strip()
        path = self.path_var.get().strip()
        if not name or not path:
            return

        self.result = {
            "name": name,
            "path": path,
            "description": self.desc_text.get("1.0", "end-1c").strip(),
            "categories": self.cat_input.get_categories()
        }
        self.ok()
