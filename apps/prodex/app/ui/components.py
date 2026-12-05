"""Prodex UI Components - Reusable Tkinter widgets."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, Literal
from dataclasses import dataclass

from app.ui.theme import get_colors, get_icon, Spacing, Typography, ICONS
from app.db import Group, Tag, Project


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


class Separator(ttk.Separator):
    """Styled separator."""
    def __init__(self, parent, orient: Literal["horizontal", "vertical"] = "horizontal", **kwargs):
        super().__init__(parent, orient=orient, **kwargs)


class Card(ttk.Frame):
    """Card container with hover effect."""
    def __init__(self, parent, **kwargs):
        super().__init__(parent, style="Card.TFrame", **kwargs)
        self.bind("<Enter>", lambda e: self.configure(style="Card.TFrame"))
        self.bind("<Leave>", lambda e: self.configure(style="Card.TFrame"))


# ==================== Input Components ====================

class SearchEntry(ttk.Entry):
    """Search input with icon and clear button."""
    def __init__(self, parent, placeholder: str = "Search...", 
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


class TagInput(ttk.Frame):
    """Tag input with autocomplete and chip display."""
    def __init__(self, parent, get_suggestions: Callable[[str], list[Tag]],
                 on_change: Callable[[list[int]], None] = None, **kwargs):
        super().__init__(parent, **kwargs)
        
        self.get_suggestions = get_suggestions
        self.on_change = on_change
        self.selected_tags: list[Tag] = []
        self.suggestion_window: Optional[tk.Toplevel] = None
        
        # Entry
        self.entry = ttk.Entry(self)
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entry.bind("<KeyRelease>", self._on_key_release)
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.entry.bind("<Down>", self._on_down)
        self.entry.bind("<Return>", self._on_return)
        self.entry.bind("<Escape>", lambda e: self._hide_suggestions())
        
        # Chips container
        self.chips_frame = ttk.Frame(self)
        self.chips_frame.pack(side=tk.LEFT, fill=tk.X, padx=(Spacing.sm, 0))
    
    def _on_key_release(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape"):
            return
        query = self.entry.get()
        if len(query) >= 1:
            self._show_suggestions(query)
        else:
            self._hide_suggestions()
    
    def _show_suggestions(self, query: str):
        tags = self.get_suggestions(query)
        if not tags:
            self._hide_suggestions()
            return
        
        self._hide_suggestions()
        
        self.suggestion_window = tk.Toplevel(self)
        self.suggestion_window.wm_overrideredirect(True)
        self.suggestion_window.wm_attributes("-topmost", True)
        
        x = self.entry.winfo_rootx()
        y = self.entry.winfo_rooty() + self.entry.winfo_height()
        self.suggestion_window.wm_geometry(f"+{x}+{y}")
        
        colors = get_colors()
        frame = ttk.Frame(self.suggestion_window, style="Card.TFrame")
        frame.pack()
        
        for tag in tags[:10]:
            if any(t.id == tag.id for t in self.selected_tags):
                continue
            btn = ttk.Button(frame, text=f"{get_icon('tag')} {tag.name}",
                           style="Ghost.TButton",
                           command=lambda t=tag: self._select_tag(t))
            btn.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.xs)
    
    def _hide_suggestions(self):
        if self.suggestion_window:
            self.suggestion_window.destroy()
            self.suggestion_window = None
    
    def _on_focus_in(self, event):
        if self.entry.get():
            self._show_suggestions(self.entry.get())
    
    def _on_focus_out(self, event):
        self.after(200, self._hide_suggestions)
    
    def _on_down(self, event):
        if self.suggestion_window:
            children = self.suggestion_window.winfo_children()
            if children:
                children[0].focus_set()
    
    def _on_return(self, event):
        query = self.entry.get().strip()
        if query:
            # Create or get tag
            from app.db import get_or_create_tag
            tag = get_or_create_tag(query)
            self._select_tag(tag)
        return "break"
    
    def _select_tag(self, tag: Tag):
        if not any(t.id == tag.id for t in self.selected_tags):
            self.selected_tags.append(tag)
            self._add_chip(tag)
            self.entry.delete(0, tk.END)
            if self.on_change:
                self.on_change([t.id for t in self.selected_tags])
        self._hide_suggestions()
    
    def _add_chip(self, tag: Tag):
        colors = get_colors()
        chip = ttk.Frame(self.chips_frame, style="Card.TFrame")
        chip.pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)
        
        lbl = ttk.Label(chip, text=f"{get_icon('tag')} {tag.name}", 
                       foreground=tag.color, background=tag.color + "33",
                       font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                       padding=(Spacing.sm, Spacing.xs))
        lbl.pack(side=tk.LEFT)
        
        btn = ttk.Button(chip, text=get_icon("close"), style="Ghost.TButton",
                        width=2, command=lambda: self._remove_chip(tag, chip))
        btn.pack(side=tk.LEFT, padx=(0, Spacing.xs))
    
    def _remove_chip(self, tag: Tag, chip: ttk.Frame):
        self.selected_tags = [t for t in self.selected_tags if t.id != tag.id]
        chip.destroy()
        if self.on_change:
            self.on_change([t.id for t in self.selected_tags])
    
    def get_tag_ids(self) -> list[int]:
        return [t.id for t in self.selected_tags]
    
    def set_tags(self, tags: list[Tag]):
        for chip in self.chips_frame.winfo_children():
            chip.destroy()
        self.selected_tags = tags
        for tag in tags:
            self._add_chip(tag)


# ==================== Display Components ====================

def _lighten_color(hex_color: str, factor: float = 0.15) -> str:
    """Lighten a hex color for background use."""
    hex_color = hex_color.lstrip('#')
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    # Blend with white
    r = int(r + (255 - r) * factor)
    g = int(g + (255 - g) * factor)
    b = int(b + (255 - b) * factor)
    return f"#{r:02x}{g:02x}{b:02x}"


class TagChip(ttk.Label):
    """Colored tag chip."""
    def __init__(self, parent, tag: Tag, on_click: Callable[[Tag], None] = None, **kwargs):
        super().__init__(parent, **kwargs)
        self.tag = tag
        
        colors = get_colors()
        bg_color = _lighten_color(tag.color, 0.12)
        self.configure(
            text=f"{get_icon('flag' if tag.is_flag else 'tag')} {tag.name}",
            foreground=tag.color,
            background=bg_color,
            font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
            padding=(Spacing.sm, Spacing.xs),
            cursor="hand2" if on_click else ""
        )
        
        if on_click:
            self.bind("<Button-1>", lambda e: on_click(tag))
            ToolTip(self, f"Click to filter by {tag.name}")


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
        
        # Group badge
        if project.group_name:
            group_lbl = ttk.Label(self, text=f"{get_icon('folder')} {project.group_name}",
                                foreground=project.group_color or colors["accent"],
                                background=(project.group_color or colors["accent"]) + "33",
                                font=(Typography.get_font_family(), Typography.get_sizes()["caption"]),
                                padding=(Spacing.sm, Spacing.xs))
            group_lbl.pack(side=tk.LEFT, padx=(0, Spacing.md))
        
        # Tags
        tags_frame = ttk.Frame(self)
        tags_frame.pack(side=tk.LEFT)
        for tag in project.tags[:3]:
            TagChip(tags_frame, tag).pack(side=tk.LEFT, padx=Spacing.xs)
        if len(project.tags) > 3:
            more = ttk.Label(tags_frame, text=f"+{len(project.tags) - 3}",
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


class GroupTreeItem(ttk.Frame):
    """Group item in sidebar tree."""
    def __init__(self, parent, group: Group, level: int = 0,
                 on_click: Callable[[Group], None] = None,
                 on_expand: Callable[[Group], None] = None,
                 is_expanded: bool = False, **kwargs):
        super().__init__(parent, **kwargs)
        self.group = group
        self.level = level
        self.is_expanded = is_expanded
        self.on_click = on_click
        self.on_expand = on_expand
        
        colors = get_colors()
        self.configure(style="TFrame")
        
        # Indent
        indent = ttk.Frame(self, width=level * Spacing.lg)
        indent.pack(side=tk.LEFT)
        
        # Expand/collapse button
        if group.children:
            self.expand_btn = ttk.Button(self, 
                text=get_icon("chevron_down" if is_expanded else "chevron_right"),
                style="Ghost.TButton", width=2,
                command=self._toggle_expand)
            self.expand_btn.pack(side=tk.LEFT)
        else:
            spacer = ttk.Frame(self, width=Spacing.lg)
            spacer.pack(side=tk.LEFT)
        
        # Group icon + name
        name_frame = ttk.Frame(self)
        name_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        icon_lbl = ttk.Label(name_frame, text=get_icon(group.icon), foreground=group.color,
                           font=(Typography.get_font_family(), 14))
        icon_lbl.pack(side=tk.LEFT, padx=(Spacing.xs, Spacing.sm))
        
        name_lbl = ttk.Label(name_frame, text=group.name, style="TLabel", cursor="hand2")
        name_lbl.pack(side=tk.LEFT)
        
        # Project count
        if group.project_count > 0:
            count_lbl = ttk.Label(name_frame, text=str(group.project_count),
                                style="Caption.TLabel")
            count_lbl.pack(side=tk.RIGHT, padx=Spacing.md)
        
        # Bindings
        for widget in [self, name_frame, name_lbl, icon_lbl]:
            if on_click:
                widget.bind("<Button-1>", lambda e, g=group: on_click(g))
    
    def _toggle_expand(self):
        self.is_expanded = not self.is_expanded
        self.expand_btn.configure(text=get_icon("chevron_down" if self.is_expanded else "chevron_right"))
        if self.on_expand:
            self.on_expand(self.group)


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
    def __init__(self, parent, project: Project = None, groups: list[Group] = None):
        title = "Edit Project" if project else "Add Project"
        super().__init__(parent, title, width=500, height=420)
        
        self.project = project
        self.groups = groups or []
        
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
        
        # Group
        ttk.Label(self.main, text="Group", style="Title.TLabel").pack(anchor=tk.W)
        self.group_var = tk.StringVar(value=str(project.group_id) if project and project.group_id else "")
        group_combo = ttk.Combobox(self.main, textvariable=self.group_var, state="readonly")
        group_combo["values"] = [""] + [f"{g.id}: {g.name}" for g in self.groups]
        group_combo.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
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
        ttk.Button(btn_frame, text="Save", style="Accent.TCommand", command=self._save).pack(side=tk.RIGHT, padx=Spacing.sm)
        
        self.name_entry = self.main.winfo_children()[1]
        self.name_entry.focus_set()
    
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
        
        group_id = None
        if self.group_var.get():
            group_id = int(self.group_var.get().split(":")[0])
        
        self.result = {
            "name": name,
            "path": path,
            "group_id": group_id,
            "description": self.desc_text.get("1.0", "end-1c").strip()
        }
        self.ok()


class TagDialog(BaseDialog):
    """Add/Edit tag dialog."""
    def __init__(self, parent, tag: Tag = None):
        title = "Edit Tag" if tag else "Add Tag"
        super().__init__(parent, title, width=400, height=300)
        
        self.tag = tag
        
        # Name
        ttk.Label(self.main, text="Name", style="Title.TLabel").pack(anchor=tk.W)
        self.name_var = tk.StringVar(value=tag.name if tag else "")
        ttk.Entry(self.main, textvariable=self.name_var).pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
        # Category
        ttk.Label(self.main, text="Type", style="Title.TLabel").pack(anchor=tk.W)
        self.category_var = tk.StringVar(value=tag.category if tag else "tag")
        cat_frame = ttk.Frame(self.main)
        cat_frame.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        ttk.Radiobutton(cat_frame, text="Tag", variable=self.category_var, value="tag").pack(side=tk.LEFT)
        ttk.Radiobutton(cat_frame, text="Flag", variable=self.category_var, value="flag").pack(side=tk.LEFT, padx=Spacing.lg)
        
        # Color
        ttk.Label(self.main, text="Color", style="Title.TLabel").pack(anchor=tk.W)
        self.color_var = tk.StringVar(value=tag.color if tag else "#8E8E93")
        colors = ["#8E8E93", "#FF3B30", "#FF9F0A", "#FFCC00", "#34C759", "#007AFF", "#AF52DE", "#FF2D92"]
        color_frame = ttk.Frame(self.main)
        color_frame.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        for c in colors:
            btn = tk.Button(color_frame, bg=c, width=3, height=1,
                          command=lambda col=c: self.color_var.set(col),
                          relief="flat" if c != self.color_var.get() else "solid",
                          bd=2 if c == self.color_var.get() else 0)
            btn.pack(side=tk.LEFT, padx=2)
        
        # Buttons
        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))
        ttk.Button(btn_frame, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Save", style="Accent.TButton", command=self._save).pack(side=tk.RIGHT, padx=Spacing.sm)
    
    def _save(self):
        name = self.name_var.get().strip()
        if not name:
            return
        self.result = {
            "name": name,
            "category": self.category_var.get(),
            "color": self.color_var.get()
        }
        self.ok()


class GroupDialog(BaseDialog):
    """Add/Edit group dialog."""
    def __init__(self, parent, group: Group = None, groups: list[Group] = None):
        title = "Edit Group" if group else "Add Group"
        super().__init__(parent, title, width=400, height=300)
        
        self.group = group
        self.groups = groups or []
        
        # Name
        ttk.Label(self.main, text="Name", style="Title.TLabel").pack(anchor=tk.W)
        self.name_var = tk.StringVar(value=group.name if group else "")
        ttk.Entry(self.main, textvariable=self.name_var).pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
        # Parent
        ttk.Label(self.main, text="Parent Group", style="Title.TLabel").pack(anchor=tk.W)
        self.parent_var = tk.StringVar(value=str(group.parent_id) if group and group.parent_id else "")
        parent_combo = ttk.Combobox(self.main, textvariable=self.parent_var, state="readonly")
        parent_combo["values"] = [""] + [f"{g.id}: {g.name}" for g in self.groups if g.id != (group.id if group else -1)]
        parent_combo.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        
        # Color & Icon
        ttk.Label(self.main, text="Color", style="Title.TLabel").pack(anchor=tk.W)
        self.color_var = tk.StringVar(value=group.color if group else "#007AFF")
        colors = ["#007AFF", "#34C759", "#FF9F0A", "#AF52DE", "#FF3B30", "#FF2D92", "#8E8E93"]
        color_frame = ttk.Frame(self.main)
        color_frame.pack(fill=tk.X, pady=(Spacing.xs, Spacing.md))
        for c in colors:
            btn = tk.Button(color_frame, bg=c, width=3, height=1,
                          command=lambda col=c: self.color_var.set(col))
            btn.pack(side=tk.LEFT, padx=2)
        
        # Buttons
        btn_frame = ttk.Frame(self.main)
        btn_frame.pack(fill=tk.X, pady=(Spacing.lg, 0))
        ttk.Button(btn_frame, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Save", style="Accent.TButton", command=self._save).pack(side=tk.RIGHT, padx=Spacing.sm)
    
    def _save(self):
        name = self.name_var.get().strip()
        if not name:
            return
        parent_id = int(self.parent_var.get().split(":")[0]) if self.parent_var.get() else None
        self.result = {
            "name": name,
            "parent_id": parent_id,
            "color": self.color_var.get()
        }
        self.ok()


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