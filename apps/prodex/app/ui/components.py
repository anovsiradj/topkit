"""Prodex UI Components - Simplified with dynamic categories."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, Literal
from dataclasses import dataclass
import colorsys

from app.ui.theme import get_colors, get_icon, Spacing, Typography, ICONS
from app.ui.color import lighten_color, category_colors, tk_safe_bg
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
    
    def _schedule(self, event=None):
        self._unschedule()
        self.id = self.widget.after(self.delay, self._show)
    
    def _unschedule(self):
        if self.id:
            self.widget.after_cancel(self.id)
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


class CategoryInput(ttk.Frame):
    """Category input with key:value format and autocomplete."""
    def __init__(self, parent, get_keys: Callable[[], list[str]],
                 get_values: Callable[[str], list[str]],
                 on_change: Callable[[list[str]], None] = None, **kwargs):
        super().__init__(parent, **kwargs)
        
        self.get_keys = get_keys
        self.get_values = get_values
        self.on_change = on_change
        self.categories: list[str] = []
        self.suggestion_window: Optional[tk.Toplevel] = None
        
        # Key entry (with autocomplete)
        self.key_var = tk.StringVar()
        self.key_entry = ttk.Entry(self, textvariable=self.key_var, width=15)
        self.key_entry.pack(side=tk.LEFT, padx=(0, Spacing.xs))
        self.key_entry.bind("<KeyRelease>", self._on_key_release)
        self.key_entry.bind("<FocusIn>", self._on_focus_in)
        self.key_entry.bind("<FocusOut>", self._on_focus_out)
        self.key_entry.bind("<Return>", self._on_key_return)
        self.key_entry.bind("<Tab>", self._on_key_tab)
        
        # Separator label
        ttk.Label(self, text=":", style="TLabel").pack(side=tk.LEFT)
        
        # Value entry (with autocomplete)
        self.value_var = tk.StringVar()
        self.value_entry = ttk.Entry(self, textvariable=self.value_var, width=15)
        self.value_entry.pack(side=tk.LEFT, padx=(Spacing.xs, 0))
        self.value_entry.bind("<KeyRelease>", self._on_value_release)
        self.value_entry.bind("<FocusIn>", self._on_focus_in)
        self.value_entry.bind("<FocusOut>", self._on_focus_out)
        self.value_entry.bind("<Return>", self._on_value_return)
        self.value_entry.bind("<Escape>", lambda e: self._hide_suggestions())
        
        # Add button
        ttk.Button(self, text=get_icon("plus"), style="Ghost.TButton", width=3,
                  command=self._add_category).pack(side=tk.LEFT, padx=Spacing.xs)
        
        # Chips container
        self.chips_frame = ttk.Frame(self)
        self.chips_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=Spacing.sm)
    
    def _on_key_release(self, event):
        if event.keysym in ("Return", "Tab", "Escape", "Up", "Down"):
            return
        self._show_key_suggestions()
    
    def _on_value_release(self, event):
        if event.keysym in ("Return", "Escape", "Up", "Down"):
            return
        self._show_value_suggestions()
    
    def _show_key_suggestions(self):
        keys = self.get_keys()
        if not keys:
            return
        
        self._hide_suggestions()
        query = self.key_var.get().lower()
        filtered = [k for k in keys if query in k.lower()]
        if not filtered:
            return
        
        self.suggestion_window = tk.Toplevel(self)
        self.suggestion_window.wm_overrideredirect(True)
        self.suggestion_window.wm_attributes("-topmost", True)
        
        x = self.key_entry.winfo_rootx()
        y = self.key_entry.winfo_rooty() + self.key_entry.winfo_height()
        self.suggestion_window.wm_geometry(f"+{x}+{y}")
        
        colors = get_colors()
        frame = ttk.Frame(self.suggestion_window, style="Card.TFrame")
        frame.pack()
        
        for key in filtered[:10]:
            btn = ttk.Button(frame, text=key, style="Ghost.TButton",
                           command=lambda k=key: self._select_key(k))
            btn.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.xs)
    
    def _show_value_suggestions(self):
        key = self.key_var.get().strip()
        if not key:
            return
        values = self.get_values(key)
        if not values:
            return
        
        self._hide_suggestions()
        query = self.value_var.get().lower()
        filtered = [v for v in values if query in v.lower()]
        if not filtered:
            return
        
        self.suggestion_window = tk.Toplevel(self)
        self.suggestion_window.wm_overrideredirect(True)
        self.suggestion_window.wm_attributes("-topmost", True)
        
        x = self.value_entry.winfo_rootx()
        y = self.value_entry.winfo_rooty() + self.value_entry.winfo_height()
        self.suggestion_window.wm_geometry(f"+{x}+{y}")
        
        colors = get_colors()
        frame = ttk.Frame(self.suggestion_window, style="Card.TFrame")
        frame.pack()
        
        for value in filtered[:10]:
            btn = ttk.Button(frame, text=value, style="Ghost.TButton",
                           command=lambda v=value: self._select_value(v))
            btn.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.xs)
    
    def _hide_suggestions(self):
        if self.suggestion_window:
            self.suggestion_window.destroy()
            self.suggestion_window = None
    
    def _on_focus_in(self, event):
        widget = event.widget
        if widget == self.key_entry:
            self._show_key_suggestions()
        elif widget == self.value_entry:
            self._show_value_suggestions()
    
    def _on_focus_out(self, event):
        self.after(200, self._hide_suggestions)
    
    def _on_key_return(self, event):
        self._focus_value()
        return "break"
    
    def _on_key_tab(self, event):
        self._focus_value()
        return "break"
    
    def _focus_value(self):
        self.value_entry.focus_set()
        self._show_value_suggestions()
    
    def _on_value_return(self, event):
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
        
        btn = ttk.Button(chip, text=get_icon("close"), style="Ghost.TButton",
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
            ToolTip(self, f"Click to filter by {cat}")


class ProjectRow(ttk.Frame):
    """Single project row in list view."""
    def __init__(self, parent, project: Project, 
                 on_click: Callable[[Project], None] = None,
                 on_double_click: Callable[[Project], None] = None,
                 on_context_menu: Callable[[Project, int, int], None] = None,
                 **kwargs):
        super().__init__(parent, **kwargs)
        self.project = project
        
        colors = get_colors()
        self.configure(style="TFrame")
        
        # Pin indicator
        if project.is_pinned:
            pin = ttk.Label(self, text=get_icon("pin"), foreground=colors["accent"],
                          font=(Typography.get_font_family(), 14))
            pin.pack(side=tk.LEFT, padx=(Spacing.md, Spacing.sm))
        
        # Project name
        name_lbl = ttk.Label(self, text=project.name, style="Title.TLabel", cursor="hand2")
        name_lbl.pack(side=tk.LEFT, padx=(0, Spacing.md), fill=tk.X, expand=True)
        
        # Path
        path_lbl = ttk.Label(self, text=project.display_path, style="Caption.TLabel")
        path_lbl.pack(side=tk.LEFT, padx=(0, Spacing.md))
        
        # Categories
        cats_frame = ttk.Frame(self)
        cats_frame.pack(side=tk.LEFT)
        for cat in project.categories[:4]:
            CategoryChip(cats_frame, cat).pack(side=tk.LEFT, padx=Spacing.xs)
        if len(project.categories) > 4:
            more = ttk.Label(cats_frame, text=f"+{len(project.categories) - 4}",
                           style="Muted.TLabel", padding=(Spacing.sm, Spacing.xs))
            more.pack(side=tk.LEFT, padx=Spacing.xs)
        
        # Actions
        actions_frame = ttk.Frame(self)
        actions_frame.pack(side=tk.RIGHT, padx=Spacing.md)
        
        open_btn = ttk.Button(actions_frame, text=get_icon("external_link"),
                            style="Ghost.TButton", width=3,
                            command=lambda: on_click(project) if on_click else None)
        open_btn.pack(side=tk.LEFT, padx=Spacing.xs)
        ToolTip(open_btn, "Open in editor")
        
        # Bindings
        for widget in [self, name_lbl, path_lbl]:
            if on_click:
                widget.bind("<Button-1>", lambda e, p=project: on_click(p))
            if on_double_click:
                widget.bind("<Double-Button-1>", lambda e, p=project: on_double_click(p))
            if on_context_menu:
                widget.bind("<Button-3>", lambda e, p=project: on_context_menu(p, e.x_root, e.y_root))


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
        title = "Edit Project" if project else "Add Project"
        super().__init__(parent, title, width=500, height=500)
        
        self.project = project
        self.all_keys = all_keys or []
        self.all_values = all_values or {}
        
        # Name
        ttk.Label(self.main, text="Name", style="Title.TLabel").pack(anchor=tk.W)
        self.name_var = tk.StringVar(value=project.name if project else "")
        ttk.Entry(self.main, textvariable=self.name_var, font=(Typography.get_font_family(), 13)).pack(
            fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
        # Path
        ttk.Label(self.main, text="Path", style="Title.TLabel").pack(anchor=tk.W)
        path_frame = ttk.Frame(self.main)
        path_frame.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
        self.path_var = tk.StringVar(value=project.path if project else "")
        ttk.Entry(path_frame, textvariable=self.path_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(path_frame, text="Browse...", style="Ghost.TButton",
                  command=self._browse_path).pack(side=tk.LEFT, padx=(Spacing.sm, 0))
        
        # Categories
        ttk.Label(self.main, text="Categories (key:value)", style="Title.TLabel").pack(anchor=tk.W)
        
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
        ttk.Label(self.main, text="Description", style="Title.TLabel").pack(anchor=tk.W)
        self.desc_text = tk.Text(self.main, height=4, wrap=tk.WORD,
                                font=(Typography.get_font_family(), 13))
        self.desc_text.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        if project and project.description:
            self.desc_text.insert("1.0", project.description)
        
        # Buttons
        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))
        
        ttk.Button(btn_frame, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Save", style="Accent.TButton", command=self._save).pack(side=tk.RIGHT, padx=Spacing.sm)
        
        # Focus name field
        self.main.winfo_children()[1].focus_set()
    
    def _on_cat_change(self, cats: list[str]):
        pass  # Categories stored in cat_input
    
    def _browse_path(self):
        from tkinter import filedialog
        path = filedialog.askdirectory(title="Select Project Directory")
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
        super().__init__(parent, "Manage Categories", width=400, height=500)
        
        self.all_categories = all_categories
        
        ttk.Label(self.main, text="Category Keys & Values", style="Title.TLabel").pack(anchor=tk.W, pady=(0, Spacing.md))
        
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
                fg = colorsys.hsv_to_rgb(hash(key)%360/360, 0.6, 0.5)
                fg_hex = f"#{int(fg[0]*255):02x}{int(fg[1]*255):02x}{int(fg[2]*255):02x}"
                bg_hex = lighten_color(fg_hex, 0.12)
                lbl = ttk.Label(values_frame, text=value,
                              foreground=fg_hex,
                              background=bg_hex,
                              font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                              padding=(Spacing.sm, Spacing.xs))
                lbl.pack(side=tk.LEFT, padx=Spacing.xs)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))
        ttk.Button(btn_frame, text="Close", command=self.ok).pack(side=tk.RIGHT)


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
        self.tk_popup(x, y)
        self.grab_release()