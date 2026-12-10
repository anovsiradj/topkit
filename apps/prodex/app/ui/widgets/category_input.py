"""CategoryInput - free text key:value entry with datalist-like suggestions."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from app.i18n import t
from app.ui.theme import get_colors, get_icon, Spacing, Typography
from app.ui.color import category_colors


class CategoryInput(ttk.Frame):
    """Category input: free text with filtered suggestions (like HTML <datalist>).

    User can type anything. Suggestions appear on focus and filter as you type.
    Click a suggestion to fill the entry. No forced selection - Tab/Enter just
    moves focus or adds the category.
    """

    def __init__(self, parent, get_keys: Callable[[], list[str]],
                 get_values: Callable[[str], list[str]],
                 on_change: Callable[[list[str]], None] = None,
                 checkable: bool = False, **kwargs):
        super().__init__(parent, **kwargs)

        self.get_keys = get_keys
        self.get_values = get_values
        self.on_change = on_change
        # checkable: every chip carries a checkbox; get_categories() then
        # returns only the checked ones (used by the bulk category editor).
        self.checkable = checkable
        self.categories: list[str] = []
        self._check_vars: dict[str, tk.BooleanVar] = {}
        self.suggestion_window: Optional[tk.Toplevel] = None
        self._suggestion_buttons: list[ttk.Button] = []
        self._suggestion_mode = "key"
        self._suggestions: list[str] = []
        self._active = -1
        self._hide_timer: Optional[str] = None
        self._debounce_timer: Optional[str] = None
        # the dialog can be closed while the hide timer is pending
        self.bind("<Destroy>", self._on_destroy)

        # Input row - two entries side by side
        row = ttk.Frame(self)
        row.pack(fill=tk.X, pady=(0, Spacing.xs))
        row.grid_columnconfigure(0, weight=1, uniform="category")
        row.grid_columnconfigure(1, weight=1, uniform="category")
        row.grid_columnconfigure(2, weight=0)

        self.key_var = tk.StringVar()
        self.key_entry = ttk.Entry(row, textvariable=self.key_var)
        self.key_entry.grid(row=0, column=0, sticky="ew", padx=(0, Spacing.xs))
        self.key_entry.bind("<KeyRelease>", self._on_key_release)
        self.key_entry.bind("<FocusIn>", self._on_focus_in)
        self.key_entry.bind("<FocusOut>", self._on_focus_out)
        self.key_entry.bind("<Return>", self._on_key_return)
        self.key_entry.bind("<Tab>", self._on_key_tab)
        self.key_entry.bind("<Down>", self._on_move_active)
        self.key_entry.bind("<Up>", self._on_move_active)
        self.key_entry.bind("<Escape>", self._on_escape)

        self.value_var = tk.StringVar()
        self.value_entry = ttk.Entry(row, textvariable=self.value_var)
        self.value_entry.grid(row=0, column=1, sticky="ew", padx=(0, Spacing.xs))
        self.value_entry.bind("<KeyRelease>", self._on_value_release)
        self.value_entry.bind("<FocusIn>", self._on_focus_in)
        self.value_entry.bind("<FocusOut>", self._on_focus_out)
        self.value_entry.bind("<Return>", self._on_value_return)
        self.value_entry.bind("<Tab>", self._on_value_tab)
        self.value_entry.bind("<Down>", self._on_move_active)
        self.value_entry.bind("<Up>", self._on_move_active)
        self.value_entry.bind("<Escape>", self._on_escape)

        ttk.Button(row, text=get_icon("plus"), style="Ghost.TButton", width=3,
                   command=self._add_category).grid(row=0, column=2)

        # Chips container
        self.chips_frame = ttk.Frame(self)
        self.chips_frame.pack(fill=tk.X, pady=(Spacing.xs, 0))

    # ==================== Suggestion list (datalist-like) ====================

    def _on_key_release(self, event):
        # Debounce: cancel previous timer, only show suggestions after pause
        if event.keysym in ("Return", "Tab", "Escape", "Up", "Down"):
            return
        if self._debounce_timer:
            try:
                self.after_cancel(self._debounce_timer)
            except tk.TclError:
                pass
        self._debounce_timer = self.after(150, lambda: self._show_suggestions("key"))

    def _on_value_release(self, event):
        if event.keysym in ("Return", "Tab", "Escape", "Up", "Down"):
            return
        if self._debounce_timer:
            try:
                self.after_cancel(self._debounce_timer)
            except tk.TclError:
                pass
        self._debounce_timer = self.after(150, lambda: self._show_suggestions("value"))

    def _show_suggestions(self, mode: str):
        """Build the suggestion popup for the given entry (datalist-like)."""
        self._cancel_hide_timer()
        if self._debounce_timer:
            try:
                self.after_cancel(self._debounce_timer)
            except tk.TclError:
                pass
            self._debounce_timer = None

        if mode == "key":
            keys = self.get_keys()
            if not keys:
                return
            query = self.key_var.get().lower()
            filtered = [k for k in keys if query in k.lower()]
            anchor = self.key_entry
        else:
            key = self.key_var.get().strip()
            if not key:
                return
            values = self.get_values(key)
            if not values:
                return
            query = self.value_var.get().lower()
            filtered = [v for v in values if query in v.lower()]
            anchor = self.value_entry

        self._hide_suggestions()
        if not filtered:
            return

        self._suggestion_mode = mode
        self._suggestions = filtered[:10]
        self._active = 0  # first match is pre-selected (like browser)

        self.suggestion_window = tk.Toplevel(self)
        self.suggestion_window.wm_overrideredirect(True)
        self.suggestion_window.wm_attributes("-topmost", True)
        self.suggestion_window.wm_geometry(
            f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height()}")

        frame = ttk.Frame(self.suggestion_window, style="Card.TFrame")
        frame.pack()
        for item in self._suggestions:
            btn = ttk.Button(frame, text=item, style="Ghost.TButton",
                             command=lambda v=item: self._pick(v))
            btn.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.xs)
            self._suggestion_buttons.append(btn)
        self._highlight()

    def _highlight(self):
        """Mark the active suggestion (arrow keys drive this)."""
        for index, btn in enumerate(self._suggestion_buttons):
            btn.configure(style="Accent.Ghost.TButton" if index == self._active
                          else "Ghost.TButton")

    def _on_move_active(self, event):
        if not self._suggestions:
            return
        step = 1 if event.keysym == "Down" else -1
        self._active = max(0, min(len(self._suggestions) - 1, self._active + step))
        self._highlight()
        return "break"

    def _pick_active(self) -> bool:
        """Select the highlighted suggestion. Returns True when one was used."""
        if self._suggestions and 0 <= self._active < len(self._suggestions):
            self._pick(self._active)
            return True
        return False

    def _pick(self, index: int):
        if not (0 <= index < len(self._suggestions)):
            return
        value = self._suggestions[index]
        if self._suggestion_mode == "key":
            self.key_var.set(value)
            self._focus_value()
        else:
            self.value_var.set(value)
        self._hide_suggestions()

    def _on_escape(self, event):
        """Escape closes suggestions only (not the dialog)."""
        self._hide_suggestions()
        return "break"

    def _hide_suggestions(self):
        if self.suggestion_window:
            self.suggestion_window.destroy()
            self.suggestion_window = None
        self._suggestion_buttons = []
        self._suggestions = []
        self._active = -1
        if self._debounce_timer:
            try:
                self.after_cancel(self._debounce_timer)
            except tk.TclError:
                pass
            self._debounce_timer = None

    def _on_focus_in(self, event):
        widget = event.widget
        if widget == self.key_entry:
            self._show_suggestions("key")
        elif widget == self.value_entry:
            self._show_suggestions("value")

    def _on_focus_out(self, event):
        # Blur should destroy suggestions popup immediately
        self._hide_suggestions()
        self._cancel_hide_timer()
        self._hide_timer = self.after(200, self._hide_suggestions)

    def _cancel_hide_timer(self):
        if self._hide_timer:
            try:
                self.after_cancel(self._hide_timer)
            except tk.TclError:
                pass
            self._hide_timer = None

    def _on_destroy(self, event=None):
        """Drop the pending hide timer - it would run after the window is gone."""
        self._cancel_hide_timer()
        if self._debounce_timer:
            try:
                self.after_cancel(self._debounce_timer)
            except tk.TclError:
                pass
            self._debounce_timer = None

    def _on_key_return(self, event):
        if self._pick_active():
            return "break"
        self._focus_value()
        return "break"

    def _on_key_tab(self, event):
        if self._pick_active():
            return "break"
        self._focus_value()
        return "break"

    def _on_value_return(self, event):
        if self._pick_active():
            return "break"
        self._add_category()
        return "break"

    def _on_value_tab(self, event):
        if self._pick_active():
            return "break"
        self._add_category()
        return "break"

    def _focus_value(self):
        self.value_entry.focus_set()
        self._show_suggestions("value")

    # ==================== Category management ====================

    def _add_category(self):
        key = self.key_var.get().strip()
        value = self.value_var.get().strip()
        if not key or not value:
            return
        cat = f"{key}:{value}"
        if cat not in self.categories:
            self.categories.append(cat)
            self._add_chip(cat)
            self.key_var.set("")
            self.value_var.set("")
            if self.on_change:
                self.on_change(self.categories)

    def _add_chip(self, cat: str):
        key, value = cat.split(':', 1)
        chip = ttk.Frame(self.chips_frame, style="Card.TFrame")
        chip.pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)

        # Use color utility for consistent colors
        fg_color, bg_color = category_colors(key)

        if self.checkable:
            # The checkbox is the selection indicator: unchecked = not applied.
            var = tk.BooleanVar(value=True)
            self._check_vars[cat] = var
            ttk.Checkbutton(chip, variable=var, style="Card.TCheckbutton",
                            command=lambda: self._notify_change()).pack(
                side=tk.LEFT, padx=(0, Spacing.xs))

        lbl = ttk.Label(chip, text=cat,
                       foreground=fg_color,
                       background=bg_color,
                       font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                       padding=(Spacing.sm, Spacing.xs))
        lbl.pack(side=tk.LEFT)

        btn = ttk.Button(chip, text=get_icon("close"), style="Card.TGhost.TButton",
                        width=2, command=lambda: self._remove_chip(cat, chip))
        btn.pack(side=tk.LEFT, padx=(0, Spacing.xs))

    def _remove_chip(self, cat: str, chip: ttk.Frame):
        self.categories = [c for c in self.categories if c != cat]
        self._check_vars.pop(cat, None)
        chip.destroy()
        self._notify_change()

    def _notify_change(self):
        if self.on_change:
            self.on_change(self.get_categories())

    def get_categories(self) -> list[str]:
        """Checked categories in checkable mode, all of them otherwise."""
        if not self.checkable:
            return self.categories
        return [c for c in self.categories if self._check_vars.get(c, tk.BooleanVar(value=True)).get()]

    def get_all_categories(self) -> list[str]:
        """Every category shown, regardless of the checkbox state."""
        return self.categories

    def set_categories(self, categories: list[str]):
        for chip in self.chips_frame.winfo_children():
            chip.destroy()
        self._check_vars.clear()
        self.categories = list(categories)
        for cat in self.categories:
            self._add_chip(cat)
