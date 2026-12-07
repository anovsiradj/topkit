"""Prodex UI Components - Simplified with dynamic categories."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
from typing import Callable, Optional, Literal
from dataclasses import dataclass

from app.i18n import t
from app.ui.theme import get_colors, get_icon, Spacing, Typography, ICONS
from app.ui.color import category_colors, tk_safe_bg
from app.db import Project, Category


# ==================== Base Components ====================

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
                        font=("system", 11), padx=8, pady=4)
        label.pack()
    
    def _hide(self, event=None):
        self._unschedule()
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None


# ==================== Input Components ====================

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


# ==================== Layout Components ====================

class EllipsisLabel(ttk.Label):
    """One-line label: '...' when the text does not fit its width.

    A card does not know its final width when it is built (a full-width list
    card vs. a narrow grid column), so the text is re-fitted on every
    ``<Configure>``. The full text is always exposed as a tooltip - HTML
    ``title`` semantics - so hovering a truncated line shows everything.
    """

    ELLIPSIS = "..."

    def __init__(self, parent, text: str = "", **kwargs):
        self.full_text = text
        super().__init__(parent, text=text, **kwargs)
        self._font = tkfont.Font(self, font=self.cget("font") or "TkDefaultFont")
        self.bind("<Configure>", self._on_configure)
        self.tip = ToolTip(self, text)

    def _fit_one_line(self, text: str, width: int) -> str:
        if self._font.measure(text) <= width:
            return text
        room = width - self._font.measure(self.ELLIPSIS)
        cut = len(text)
        while cut > 0 and self._font.measure(text[:cut]) > room:
            cut -= 1
        return text[:cut].rstrip() + self.ELLIPSIS

    def _on_configure(self, event):
        if event.width <= 1:
            return
        fitted = self._fit_one_line(self.full_text, event.width)
        if self.cget("text") != fitted:
            self.configure(text=fitted)


class WrapEllipsisLabel(ttk.Label):
    """Multi-line label: wraps, then clamps to ``max_lines`` with '...'.

    Same hover-``title`` behaviour as :class:`EllipsisLabel`.
    """

    ELLIPSIS = "..."

    def __init__(self, parent, text: str = "", max_lines: int = 3, **kwargs):
        self.full_text = text
        self.max_lines = max(1, max_lines)
        kwargs.setdefault("justify", tk.LEFT)
        super().__init__(parent, text=text, **kwargs)
        self._font = tkfont.Font(self, font=self.cget("font") or "TkDefaultFont")
        self.bind("<Configure>", self._on_configure)
        self.tip = ToolTip(self, text)

    def _wrap(self, text: str, width: int) -> list[str]:
        """Split text into lines that fit `width`, breaking long words."""
        lines: list[str] = []
        for paragraph in text.split("\n"):
            current = ""
            for word in paragraph.split(" "):
                while len(word) > 1 and self._font.measure(word) > width:
                    take = len(word)
                    while take > 1 and self._font.measure(word[:take]) > width:
                        take -= 1
                    if current:
                        lines.append(current)
                        current = ""
                    lines.append(word[:take])
                    word = word[take:]
                candidate = f"{current} {word}" if current else word
                if current and self._font.measure(candidate) > width:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            lines.append(current)
        return lines or [""]

    def _clamp_last_line(self, line: str, width: int) -> str:
        room = width - self._font.measure(self.ELLIPSIS)
        trimmed = line
        while trimmed and self._font.measure(trimmed) > room:
            trimmed = trimmed[:-1]
        return trimmed.rstrip() + self.ELLIPSIS

    def _on_configure(self, event):
        if event.width <= 1:
            return
        lines = self._wrap(self.full_text, event.width)
        if len(lines) > self.max_lines:
            kept = lines[:self.max_lines]
            kept[-1] = self._clamp_last_line(kept[-1], event.width)
            lines = kept
        fitted = "\n".join(lines)
        if self.cget("text") != fitted:
            self.configure(text=fitted)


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


class CategoryInput(ttk.Frame):
    """Category input: a stretched [key][value][+] group with keyboard-driven
    autocomplete (arrow keys + Enter/Tab, not only mouse clicks)."""

    def __init__(self, parent, get_keys: Callable[[], list[str]],
                 get_values: Callable[[str], list[str]],
                 on_change: Callable[[list[str]], None] = None, **kwargs):
        super().__init__(parent, **kwargs)

        self.get_keys = get_keys
        self.get_values = get_values
        self.on_change = on_change
        self.categories: list[str] = []
        self.suggestion_window: Optional[tk.Toplevel] = None
        self._suggestions: list[str] = []
        self._suggestion_buttons: list[ttk.Button] = []
        self._suggestion_mode = "key"
        self._active = -1
        self._hide_timer: Optional[str] = None
        # the dialog can be closed while the hide timer is pending
        self.bind("<Destroy>", self._on_destroy)

        # Input row - one group that fills the dialog; both entries share the
        # width (uniform) and there is no ':' separator between them.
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
        self.value_entry.bind("<Down>", self._on_move_active)
        self.value_entry.bind("<Up>", self._on_move_active)
        self.value_entry.bind("<Escape>", self._on_escape)

        ttk.Button(row, text=get_icon("plus"), style="Ghost.TButton", width=3,
                   command=self._add_category).grid(row=0, column=2)

        # Chips container
        self.chips_frame = ttk.Frame(self)
        self.chips_frame.pack(fill=tk.X, pady=(Spacing.xs, 0))

    # ==================== Suggestion list ====================

    def _on_key_release(self, event):
        if event.keysym in ("Return", "Tab", "Escape", "Up", "Down"):
            return
        self._show_suggestions("key")

    def _on_value_release(self, event):
        if event.keysym in ("Return", "Escape", "Up", "Down"):
            return
        self._show_suggestions("value")

    def _show_suggestions(self, mode: str):
        """Build the autocomplete popup for the given entry."""
        # Cancel a pending focus-out hide first: selecting a key focuses the
        # value entry, and the 200ms timer used to wipe the value list that
        # had just been opened.
        self._cancel_hide_timer()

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
        self._active = 0                       # first match is pre-selected

        self.suggestion_window = tk.Toplevel(self)
        self.suggestion_window.wm_overrideredirect(True)
        self.suggestion_window.wm_attributes("-topmost", True)
        self.suggestion_window.wm_geometry(
            f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height()}")

        frame = ttk.Frame(self.suggestion_window, style="Card.TFrame")
        frame.pack()
        for index, item in enumerate(self._suggestions):
            btn = ttk.Button(frame, text=item, style="Ghost.TButton",
                             command=lambda i=index: self._pick(i))
            btn.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.xs)
            btn.bind("<Enter>", lambda e, i=index: self._set_active(i))
            self._suggestion_buttons.append(btn)
        self._highlight()

    def _highlight(self):
        """Mark the active suggestion (arrow keys drive this)."""
        for index, btn in enumerate(self._suggestion_buttons):
            btn.configure(style="Accent.Ghost.TButton" if index == self._active
                          else "Ghost.TButton")

    def _set_active(self, index: int):
        if 0 <= index < len(self._suggestions):
            self._active = index
            self._highlight()

    def _on_move_active(self, event):
        if not self._suggestions:
            return
        step = 1 if event.keysym == "Down" else -1
        self._set_active(self._active + step)
        return "break"

    def _select_active(self) -> bool:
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
            self._select_key(value)
        else:
            self._select_value(value)

    def _on_escape(self, event):
        self._hide_suggestions()
        return "break"

    def _hide_suggestions(self):
        if self.suggestion_window:
            self.suggestion_window.destroy()
            self.suggestion_window = None
        self._suggestions = []
        self._suggestion_buttons = []
        self._active = -1

    def _on_focus_in(self, event):
        widget = event.widget
        if widget == self.key_entry:
            self._show_suggestions("key")
        elif widget == self.value_entry:
            self._show_suggestions("value")

    def _on_focus_out(self, event):
        # only one hide timer may be pending, otherwise an orphaned one fires
        # after the dialog is gone ("invalid command name")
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

    def _on_key_return(self, event):
        if self._select_active():
            return "break"
        self._focus_value()
        return "break"

    def _on_key_tab(self, event):
        if self._select_active():
            return "break"
        self._focus_value()
        return "break"

    def _focus_value(self):
        self.value_entry.focus_set()
        self._show_suggestions("value")

    def _on_value_return(self, event):
        if self._select_active():
            return "break"
        self._add_category()
        return "break"

    def _select_key(self, key: str):
        self.key_var.set(key)
        self._hide_suggestions()
        self._focus_value()

    def _select_value(self, value: str):
        self.value_var.set(value)
        self._hide_suggestions()

    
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
        chip.destroy()
        if self.on_change:
            self.on_change(self.categories)
    
    def get_categories(self) -> list[str]:
        return self.categories
    
    def set_categories(self, categories: list[str]):
        for chip in self.chips_frame.winfo_children():
            chip.destroy()
        self.categories = categories
        for cat in categories:
            self._add_chip(cat)


# ==================== Display Components ====================

class CategoryChip(ttk.Label):
    """Colored category chip."""
    def __init__(self, parent, cat: str, on_click: Callable[[str], None] = None, **kwargs):
        super().__init__(parent, **kwargs)
        self.cat = cat
        key, value = cat.split(':', 1) if ':' in cat else (cat, "")
        
        # Use color utility for consistent colors
        fg_color, bg_color = category_colors(key)
        
        self.configure(
            text=cat,
            foreground=fg_color,
            background=bg_color,
            font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
            padding=(Spacing.sm, Spacing.xs),
            cursor="hand2" if on_click else ""
        )
        
        if on_click:
            self.bind("<Button-1>", lambda e: on_click(cat))
            ToolTip(self, t("action_filter_by", category=cat))


class EmptyState(ttk.Frame):
    """Empty state illustration."""
    def __init__(self, parent, icon: str, title: str, message: str,
                 action_text: str = None, action_callback: Callable = None, **kwargs):
        super().__init__(parent, **kwargs)
        
        colors = get_colors()
        
        container = ttk.Frame(self)
        container.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        
        ttk.Label(container, text=get_icon(icon), font=(Typography.get_font_family(), 48),
                 foreground=colors["text_muted"]).pack(pady=Spacing.lg)
        
        ttk.Label(container, text=title, style="Title.TLabel").pack()
        
        ttk.Label(container, text=message, style="Secondary.TLabel",
                 wraplength=300, justify=tk.CENTER).pack(pady=Spacing.md)
        
        if action_text and action_callback:
            ttk.Button(container, text=action_text, style="Accent.TButton",
                      command=action_callback).pack(pady=Spacing.lg)


# ==================== Dialogs ====================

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
        ttk.Entry(self.main, textvariable=self.name_var, font=(Typography.get_font_family(), 13)).pack(
            fill=tk.X, pady=(Spacing.xs, Spacing.md))

        # Path
        ttk.Label(self.main, text=t("dialog_path"), style="Title.TLabel").pack(anchor=tk.W)
        path_frame = ttk.Frame(self.main)
        path_frame.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))

        self.path_var = tk.StringVar(value=project.path if project else "")
        ttk.Entry(path_frame, textvariable=self.path_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(path_frame, text=t("dialog_browse"), style="Ghost.TButton",
                  command=self._browse_path).pack(side=tk.LEFT, padx=(Spacing.sm, 0))

        # Categories
        ttk.Label(self.main, text=t("dialog_categories"), style="Title.TLabel").pack(anchor=tk.W)
        
        existing_cats = project.categories if project else []
        
        self.cat_input = CategoryInput(
            self.main,
            get_keys=lambda: self.all_keys,
            get_values=lambda k: self.all_values.get(k, []),
            on_change=self._on_cat_change
        )
        self.cat_input.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
        if existing_cats:
            self.cat_input.set_categories(existing_cats)
        
        # Description
        ttk.Label(self.main, text=t("dialog_description"), style="Title.TLabel").pack(anchor=tk.W)
        self.desc_text = tk.Text(self.main, height=4, wrap=tk.WORD,
                                font=(Typography.get_font_family(), 13))
        self.desc_text.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        if project and project.description:
            self.desc_text.insert("1.0", project.description)

        # Buttons
        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))

        ttk.Button(btn_frame, text=t("dialog_cancel"), command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text=t("dialog_save"), style="Accent.TButton", command=self._save).pack(side=tk.RIGHT, padx=Spacing.sm)
        
        # Focus name field
        self.main.winfo_children()[1].focus_set()
    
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
            
            values_frame = ttk.Frame(frame)
            values_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
            
            for value in values:
                # Centralized color utility (stable MD5 hue, readable contrast)
                fg, bg = category_colors(key)
                lbl = ttk.Label(values_frame, text=value,
                              foreground=fg,
                              background=bg,
                              font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                              padding=(Spacing.sm, Spacing.xs))
                lbl.pack(side=tk.LEFT, padx=Spacing.xs)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))
        ttk.Button(btn_frame, text=t("dialog_close"), command=self.ok).pack(side=tk.RIGHT)


# ==================== Context Menu ====================

class ContextMenu(tk.Menu):
    """Right-click context menu."""
    def __init__(self, parent, items: list[dict]):
        super().__init__(parent, tearoff=0)
        colors = get_colors()
        self.configure(
            bg=colors["bg_secondary"],
            fg=colors["text_primary"],
            activebackground=colors["bg_hover"],
            activeforeground=colors["text_primary"],
            borderwidth=1,
            relief="solid"
        )
        
        for item in items:
            if item.get("separator"):
                self.add_separator()
            else:
                self.add_command(
                    label=item["label"],
                    command=item.get("command"),
                    accelerator=item.get("accelerator", "")
                )
    
    def show(self, x: int, y: int):
        """Post the menu at (x, y).

        ``tk_popup`` installs a **global grab** on the menu, so every click is
        delivered to the menu and Tk's ``bind Menu <Button>`` / ``<ButtonRelease>``
        handlers can unpost it. That grab must be kept: releasing it here (which
        this method used to do) makes the popup undismissable - a click anywhere
        else goes to the window under the pointer, the menu never receives it,
        and the popup stays on screen (only Escape still closes it).
        """
        self.tk_popup(x, y)