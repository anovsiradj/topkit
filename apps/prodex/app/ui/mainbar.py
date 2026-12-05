"""Prodex Mainbar - Project cards in list/grid view (Bootstrap card style)."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, Literal

from app.db import Project
from app.i18n import t
from app.ui.theme import get_colors, get_icon, Spacing, Typography
from app.ui.color import category_colors
from app.ui.components import CategoryChip, ToolTip


# ==================== Card Component ====================

class Card(ttk.Frame):
    """Bootstrap-style card component.
    
    Structure:
    ┌─────────────────────────┐
    │ [icon] Title            │  ← card title + actions
    │ Path                    │  ← subtitle
    │ [badge][badge][badge]   │  ← category badges
    └─────────────────────────┘
    """
    
    def __init__(self, parent, project: Project,
                 on_click: Callable[[Project], None] = None,
                 on_double_click: Callable[[Project], None] = None,
                 on_context_menu: Callable[[Project, int, int], None] = None,
                 **kwargs):
        super().__init__(parent, style="Card.TFrame", padding=(Spacing.md, Spacing.md), **kwargs)
        self.project = project
        
        self.configure(cursor="hand2")
        
        # === Header Row: icon + title + actions ===
        header = ttk.Frame(self)
        header.pack(fill=tk.X)
        
        # Pin icon
        if project.is_pinned:
            pin = ttk.Label(header, text=get_icon("pin"), foreground=self._get_colors()["accent"],
                          font=(Typography.get_font_family(), 12))
            pin.pack(side=tk.LEFT, padx=(0, Spacing.sm))
        
        # Title
        title_lbl = ttk.Label(header, text=project.name, style="CardTitle.TLabel")
        title_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # Actions (appear on hover in real card design)
        actions = ttk.Frame(header)
        actions.pack(side=tk.RIGHT)
        
        open_btn = ttk.Button(actions, text=get_icon("external_link"),
                            style="Ghost.TButton", width=3,
                            command=lambda: on_click(project) if on_click else None)
        open_btn.pack(side=tk.LEFT, padx=Spacing.xs)
        ToolTip(open_btn, t("action_open"))
        
        # === Body Row: path ===
        path_lbl = ttk.Label(self, text=project.display_path, style="CardSubtitle.TLabel")
        path_lbl.pack(fill=tk.X, pady=(Spacing.xs, Spacing.sm))
        
        # === Footer Row: category badges ===
        if project.categories:
            cats_frame = ttk.Frame(self)
            cats_frame.pack(fill=tk.X)
            
            for cat in project.categories[:4]:
                CategoryChip(cats_frame, cat).pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)
            if len(project.categories) > 4:
                more = ttk.Label(cats_frame, text=f"+{len(project.categories) - 4}",
                               style="Caption.TLabel", padding=(Spacing.sm, Spacing.xs))
                more.pack(side=tk.LEFT, padx=Spacing.xs)
        
        # === Bindings ===
        for widget in [self, title_lbl, path_lbl]:
            if on_click:
                widget.bind("<Button-1>", lambda e, p=project: on_click(p))
            if on_double_click:
                widget.bind("<Double-Button-1>", lambda e, p=project: on_double_click(p))
            if on_context_menu:
                widget.bind("<Button-3>", lambda e, p=project: on_context_menu(p, e.x_root, e.y_root))
        
        # Hover effects
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
    
    def _get_colors(self):
        return get_colors()
    
    def _on_enter(self, event=None):
        self.configure(style="CardHover.TFrame")
    
    def _on_leave(self, event=None):
        self.configure(style="Card.TFrame")
    
    def set_selected(self, selected: bool):
        """Highlight card as selected."""
        if selected:
            self.configure(style="CardSelected.TFrame")
        else:
            self.configure(style="Card.TFrame")


# ==================== Mainbar Class ====================

class Mainbar:
    """Main content area with list/grid view."""
    
    def __init__(self, parent,
                 on_project_click: Callable[[Project], None] = None,
                 on_project_double_click: Callable[[Project], None] = None,
                 on_project_context_menu: Callable[[Project, int, int], None] = None,
                 on_view_change: Callable[[str], None] = None,
                 view_mode: Literal["list", "grid"] = "list"):
        self.parent = parent
        self.on_project_click = on_project_click
        self.on_project_double_click = on_project_double_click
        self.on_project_context_menu = on_project_context_menu
        self.on_view_change = on_view_change
        
        self.projects: list[Project] = []
        self.selected_project: Optional[Project] = None
        self.view_mode: Literal["list", "grid"] = view_mode
        
        # Build UI
        self._build()
    
    def _build(self):
        """Build mainbar UI."""
        # Toolbar (view toggle)
        self._build_toolbar()
        
        # Content container (canvas for scrolling)
        self.list_container = ttk.Frame(self.parent)
        self.list_container.pack(fill=tk.BOTH, expand=True, padx=Spacing.md, pady=(0, Spacing.md))
        
        self.canvas = tk.Canvas(self.list_container, highlightthickness=0,
                               bg=self._get_colors()["bg_primary"])
        self.scrollbar = ttk.Scrollbar(self.list_container, orient=tk.VERTICAL,
                                      command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.inner, anchor=tk.NW)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.canvas.bind("<Enter>", self._on_canvas_enter)
        self.canvas.bind("<Leave>", self._on_canvas_leave)
        
        # Empty state
        self.empty_state = EmptyState(self.inner)
        self.empty_state.pack(fill=tk.BOTH, expand=True)
    
    def _build_toolbar(self):
        """Build toolbar with view toggle."""
        toolbar = ttk.Frame(self.parent)
        toolbar.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        # Spacer (no buttons, just view toggle on right)
        spacer = ttk.Frame(toolbar)
        spacer.pack(side=tk.LEFT, expand=True)
        
        # View mode toggle
        self.view_list_btn = ttk.Button(toolbar, text=get_icon("list"), style="Ghost.TButton",
                                       width=3, command=lambda: self.set_view_mode("list"))
        self.view_list_btn.pack(side=tk.RIGHT)
        ToolTip(self.view_list_btn, "List view")
        
        self.view_grid_btn = ttk.Button(toolbar, text=get_icon("grid"), style="Ghost.TButton",
                                      width=3, command=lambda: self.set_view_mode("grid"))
        self.view_grid_btn.pack(side=tk.RIGHT)
        ToolTip(self.view_grid_btn, "Grid view")
    
    def _get_colors(self):
        return get_colors()
    
    def set_view_mode(self, mode: Literal["list", "grid"]):
        """Set view mode and refresh."""
        self.view_mode = mode
        # Notify app so it survives UI rebuilds (e.g. language switch)
        if self.on_view_change:
            self.on_view_change(mode)
        # Update toggle button styles
        self.view_list_btn.configure(style="Accent.Ghost.TButton" if mode == "list" else "Ghost.TButton")
        self.view_grid_btn.configure(style="Accent.Ghost.TButton" if mode == "grid" else "Ghost.TButton")
        self.refresh()
    
    def refresh(self, projects: list[Project] = None):
        """Refresh project display."""
        if projects is not None:
            self.projects = projects

        # Keep canvas bg in sync with current theme (canvas bg is not a ttk
        # style, so it must be updated manually on theme change)
        self.canvas.configure(bg=get_colors()["bg_primary"])

        # Clear existing (keep empty_state)
        for widget in self.inner.winfo_children():
            if widget is not self.empty_state:
                widget.destroy()
        
        if not self.projects:
            self.empty_state.pack(fill=tk.BOTH, expand=True)
            return
        
        self.empty_state.pack_forget()
        
        if self.view_mode == "grid":
            self._render_grid()
        else:
            self._render_list()
    
    def _render_list(self):
        """Render full-width card rows."""
        for project in self.projects:
            card = Card(self.inner, project,
                       on_click=self._on_project_clicked,
                       on_double_click=self._on_project_double_clicked,
                       on_context_menu=self._on_project_context_menu)
            card.pack(fill=tk.X, pady=Spacing.xs)
    
    def _render_grid(self):
        """Render cards in responsive grid."""
        # Calculate columns based on available width
        self.canvas.update_idletasks()
        canvas_width = self.canvas.winfo_width() or 800
        
        # Target card width
        card_min_width = 240 + Spacing.md * 2
        cols = max(1, canvas_width // card_min_width)
        
        # Create rows
        for i in range(0, len(self.projects), cols):
            row = ttk.Frame(self.inner)
            row.pack(fill=tk.X, pady=Spacing.xs)
            
            for j in range(cols):
                idx = i + j
                if idx >= len(self.projects):
                    break
                project = self.projects[idx]
                card = Card(row, project,
                           on_click=self._on_project_clicked,
                           on_double_click=self._on_project_double_clicked,
                           on_context_menu=self._on_project_context_menu)
                card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=Spacing.xs)
    
    def _on_project_clicked(self, project: Project):
        self.selected_project = project
        if self.on_project_click:
            self.on_project_click(project)
    
    def _on_project_double_clicked(self, project: Project):
        if self.on_project_double_click:
            self.on_project_double_click(project)
    
    def _on_project_context_menu(self, project: Project, x: int, y: int):
        if self.on_project_context_menu:
            self.on_project_context_menu(project, x, y)
    
    def _on_canvas_enter(self, event):
        self.canvas.bind_all("<MouseWheel>", self._on_scroll)
    
    def _on_canvas_leave(self, event):
        self.canvas.unbind_all("<MouseWheel>")
    
    def _on_scroll(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def highlight_selected(self, project: Project):
        """Highlight the selected card."""
        for widget in self._all_cards():
            if widget.project.id == project.id:
                widget.set_selected(True)
            else:
                widget.set_selected(False)
    
    def clear_selection(self):
        """Clear all card selections."""
        for card in self._all_cards():
            card.set_selected(False)
    
    def _all_cards(self):
        """Iterate all Card widgets in inner."""
        for child in self.inner.winfo_children():
            if isinstance(child, Card):
                yield child
            elif isinstance(child, ttk.Frame) and not isinstance(child, Card):
                for subchild in child.winfo_children():
                    if isinstance(subchild, Card):
                        yield subchild


# ==================== Empty State ====================

class EmptyState(ttk.Frame):
    """Empty state when no projects."""
    
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        
        container = ttk.Frame(self)
        container.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        
        ttk.Label(container, text=get_icon("folder"),
                font=(Typography.get_font_family(), 48),
                foreground=get_colors()["text_muted"]).pack(pady=Spacing.lg)
        
        ttk.Label(container, text=t("content_no_projects"),
                style="Title.TLabel").pack()
        
        ttk.Label(container, text=t("content_no_projects_msg"),
                style="Secondary.TLabel",
                wraplength=300, justify=tk.CENTER).pack(pady=Spacing.md)