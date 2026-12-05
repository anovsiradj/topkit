"""Prodex Main Window - Primary application window."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess
import os
from pathlib import Path
from typing import Optional, Callable

from config import CONFIG
from app.db import (
    get_groups, get_group_tree, get_tags, get_projects, get_recent_projects,
    create_project, update_project, delete_project, record_open,
    create_group, update_group, delete_group,
    create_tag, get_or_create_tag, set_tags, get_project_tags,
    get_stats, Group, Tag, Project
)
from app.ui.theme import setup_theme, get_colors, get_icon, Spacing, Typography, ICONS, detect_system_theme
from app.ui.components import (
    SearchEntry, TagChip, ProjectRow, GroupTreeItem, EmptyState,
    ProjectDialog, TagDialog, GroupDialog, ContextMenu, ToolTip, Card
)


class ProdexApp:
    """Main Prodex application window."""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Prodex")
        self.root.geometry(f"{CONFIG.window_width}x{CONFIG.window_height}")
        self.root.minsize(CONFIG.window_min_width, CONFIG.window_min_height)
        self._center_window()
        
        # State
        self.current_group_id: Optional[int] = None
        self.current_tag_ids: list[int] = []
        self.current_flag_ids: list[int] = []
        self.search_query = ""
        self.projects: list[Project] = []
        self.selected_project: Optional[Project] = None
        self.groups: list[Group] = []
        self.tags: list[Tag] = []
        self.filtered_tags: list[Tag] = []
        self.filtered_flags: list[Tag] = []
        
        # Setup theme
        self.style = setup_theme(root)
        self.colors = get_colors(self.style)
        
        # Build UI
        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()
        
        # Load data
        self._refresh_all()
    
    def _center_window(self):
        """Center window on screen."""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f"+{x}+{y}")
    
    def _build_menu(self):
        """Build application menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="New Project", accelerator="Cmd+N", command=self._new_project)
        file_menu.add_command(label="New Group", accelerator="Cmd+Shift+N", command=self._new_group)
        file_menu.add_separator()
        file_menu.add_command(label="Import Folder...", command=self._import_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Preferences...", accelerator="Cmd+,", command=self._show_preferences)
        file_menu.add_separator()
        file_menu.add_command(label="Quit", accelerator="Cmd+Q", command=self.root.quit)
        
        # Edit menu
        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Edit", menu=edit_menu)
        edit_menu.add_command(label="Search", accelerator="Cmd+F", command=self._focus_search)
        edit_menu.add_command(label="Clear Filters", accelerator="Cmd+Shift+F", command=self._clear_filters)
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="View", menu=view_menu)
        view_menu.add_command(label="Toggle Sidebar", accelerator="Cmd+\\", command=self._toggle_sidebar)
        view_menu.add_separator()
        view_menu.add_radiobutton(label="Light Mode", command=lambda: self._set_theme("light"))
        view_menu.add_radiobutton(label="Dark Mode", command=lambda: self._set_theme("dark"))
        view_menu.add_radiobutton(label="System", command=lambda: self._set_theme("system"))
        
        # Project menu
        proj_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Project", menu=proj_menu)
        proj_menu.add_command(label="Open in Editor", accelerator="Cmd+O", command=self._open_in_editor)
        proj_menu.add_command(label="Open in Terminal", accelerator="Cmd+T", command=self._open_in_terminal)
        proj_menu.add_command(label="Open in Sublime Merge", command=self._open_in_sublime_merge)
        proj_menu.add_separator()
        proj_menu.add_command(label="Pin/Unpin", accelerator="Cmd+P", command=self._toggle_pin)
        proj_menu.add_command(label="Archive", accelerator="Cmd+Delete", command=self._archive_project)
        proj_menu.add_command(label="Delete", command=self._delete_project)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Keyboard Shortcuts", command=self._show_shortcuts)
        help_menu.add_command(label="About Prodex", command=self._show_about)
    
    def _build_layout(self):
        """Build main window layout."""
        # Main paned window
        self.paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True)
        
        # ==== Sidebar ====
        self.sidebar = ttk.Frame(self.paned, width=CONFIG.sidebar_width)
        self.paned.add(self.sidebar, weight=0)
        self.sidebar.pack_propagate(False)
        self._build_sidebar()
        
        # ==== Main Content ====
        self.content = ttk.Frame(self.paned)
        self.paned.add(self.content, weight=1)
        self._build_content()
        
        # ==== Status Bar ====
        self.status_bar = ttk.Frame(self.root, height=28)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar.pack_propagate(False)
        self._build_status_bar()
    
    def _build_sidebar(self):
        """Build sidebar with groups, tags, filters."""
        # Header
        header = ttk.Frame(self.sidebar)
        header.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        ttk.Label(header, text="Prodex", style="Title.TLabel").pack(side=tk.LEFT)
        
        # Search
        self.search_entry = SearchEntry(self.sidebar, placeholder="Search projects...",
                                       on_change=self._on_search_change)
        self.search_entry.pack(fill=tk.X, padx=Spacing.md, pady=(0, Spacing.md))
        
        # Notebook for sections
        self.sidebar_notebook = ttk.Notebook(self.sidebar)
        self.sidebar_notebook.pack(fill=tk.BOTH, expand=True, padx=Spacing.sm, pady=(0, Spacing.sm))
        
        # --- Groups Tab ---
        self.groups_frame = ttk.Frame(self.sidebar_notebook)
        self.sidebar_notebook.add(self.groups_frame, text="Groups")
        self._build_groups_tree()
        
        # --- Tags Tab ---
        self.tags_frame = ttk.Frame(self.sidebar_notebook)
        self.sidebar_notebook.add(self.tags_frame, text="Tags")
        self._build_tags_list()
        
        # --- Filters Tab ---
        self.filters_frame = ttk.Frame(self.sidebar_notebook)
        self.sidebar_notebook.add(self.filters_frame, text="Filters")
        self._build_filters()
    
    def _build_groups_tree(self):
        """Build hierarchical groups tree."""
        # Toolbar
        toolbar = ttk.Frame(self.groups_frame)
        toolbar.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.sm)
        
        ttk.Button(toolbar, text=get_icon("plus"), style="Ghost.TButton", width=3,
                  command=self._new_group).pack(side=tk.LEFT)
        ttk.Button(toolbar, text=get_icon("edit"), style="Ghost.TButton", width=3,
                  command=self._edit_selected_group).pack(side=tk.LEFT)
        ttk.Button(toolbar, text=get_icon("delete"), style="Ghost.TButton", width=3,
                  command=self._delete_selected_group).pack(side=tk.LEFT)
        
        # Tree container with scroll
        tree_container = ttk.Frame(self.groups_frame)
        tree_container.pack(fill=tk.BOTH, expand=True, padx=Spacing.sm, pady=(0, Spacing.sm))
        
        self.groups_canvas = tk.Canvas(tree_container, highlightthickness=0, bg=self.colors["bg_primary"])
        self.groups_scrollbar = ttk.Scrollbar(tree_container, orient=tk.VERTICAL, command=self.groups_canvas.yview)
        self.groups_inner = ttk.Frame(self.groups_canvas)
        
        self.groups_inner.bind("<Configure>", lambda e: self.groups_canvas.configure(scrollregion=self.groups_canvas.bbox("all")))
        self.groups_canvas.create_window((0, 0), window=self.groups_inner, anchor=tk.NW)
        self.groups_canvas.configure(yscrollcommand=self.groups_scrollbar.set)
        
        self.groups_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.groups_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Mouse wheel scrolling
        self.groups_canvas.bind("<Enter>", lambda e: self.groups_canvas.bind_all("<MouseWheel>", self._on_groups_scroll))
        self.groups_canvas.bind("<Leave>", lambda e: self.groups_canvas.unbind_all("<MouseWheel>"))
    
    def _on_groups_scroll(self, event):
        self.groups_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def _build_tags_list(self):
        """Build tags list with tag/flag separation."""
        # Tag filter
        filter_frame = ttk.Frame(self.tags_frame)
        filter_frame.pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.sm)
        
        self.tag_filter_var = tk.StringVar(value="all")
        ttk.Radiobutton(filter_frame, text="All", variable=self.tag_filter_var, value="all",
                       command=self._refresh_tags_list).pack(side=tk.LEFT)
        ttk.Radiobutton(filter_frame, text="Tags", variable=self.tag_filter_var, value="tag",
                       command=self._refresh_tags_list).pack(side=tk.LEFT, padx=Spacing.md)
        ttk.Radiobutton(filter_frame, text="Flags", variable=self.tag_filter_var, value="flag",
                       command=self._refresh_tags_list).pack(side=tk.LEFT)
        
        # New tag button
        ttk.Button(self.tags_frame, text=f"{get_icon('plus')} New Tag",
                  command=self._new_tag).pack(fill=tk.X, padx=Spacing.sm, pady=(0, Spacing.sm))
        
        # Tags container
        self.tags_canvas = tk.Canvas(self.tags_frame, highlightthickness=0, bg=self.colors["bg_primary"])
        self.tags_scrollbar = ttk.Scrollbar(self.tags_frame, orient=tk.VERTICAL, command=self.tags_canvas.yview)
        self.tags_inner = ttk.Frame(self.tags_canvas)
        
        self.tags_inner.bind("<Configure>", lambda e: self.tags_canvas.configure(scrollregion=self.tags_canvas.bbox("all")))
        self.tags_canvas.create_window((0, 0), window=self.tags_inner, anchor=tk.NW)
        self.tags_canvas.configure(yscrollcommand=self.tags_scrollbar.set)
        
        self.tags_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=Spacing.sm)
        self.tags_scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=Spacing.sm)
        
        self.tags_canvas.bind("<Enter>", lambda e: self.tags_canvas.bind_all("<MouseWheel>", self._on_tags_scroll))
        self.tags_canvas.bind("<Leave>", lambda e: self.tags_canvas.unbind_all("<MouseWheel>"))
    
    def _on_tags_scroll(self, event):
        self.tags_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def _build_filters(self):
        """Build quick filters panel."""
        ttk.Label(self.filters_frame, text="Quick Filters", style="Title.TLabel").pack(
            anchor=tk.W, padx=Spacing.md, pady=Spacing.md)
        
        # Pinned
        self.pinned_var = tk.BooleanVar()
        ttk.Checkbutton(self.filters_frame, text=f"{get_icon('pin')} Pinned Only",
                       variable=self.pinned_var, command=self._apply_filters).pack(
            anchor=tk.W, padx=Spacing.md, pady=Spacing.xs)
        
        # Archived
        self.archived_var = tk.BooleanVar()
        ttk.Checkbutton(self.filters_frame, text=f"{get_icon('archive')} Show Archived",
                       variable=self.archived_var, command=self._apply_filters).pack(
            anchor=tk.W, padx=Spacing.md, pady=Spacing.xs)
        
        ttk.Separator(self.filters_frame).pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        # Sort options
        ttk.Label(self.filters_frame, text="Sort By", style="Title.TLabel").pack(
            anchor=tk.W, padx=Spacing.md, pady=Spacing.md)
        
        self.sort_var = tk.StringVar(value="recent")
        sorts = [
            ("Recent", "recent"),
            ("Name (A-Z)", "name_asc"),
            ("Name (Z-A)", "name_desc"),
            ("Group", "group"),
        ]
        for label, value in sorts:
            ttk.Radiobutton(self.filters_frame, text=label, variable=self.sort_var, value=value,
                           command=self._apply_filters).pack(anchor=tk.W, padx=Spacing.md, pady=Spacing.xs)
        
        ttk.Separator(self.filters_frame).pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        # Clear filters
        ttk.Button(self.filters_frame, text=f"{get_icon('close')} Clear All Filters",
                  style="Ghost.TButton", command=self._clear_filters).pack(
            fill=tk.X, padx=Spacing.md, pady=Spacing.md)
    
    def _build_content(self):
        """Build main content area."""
        # Toolbar
        toolbar = ttk.Frame(self.content)
        toolbar.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        ttk.Button(toolbar, text=f"{get_icon('plus')} New Project", style="Accent.TButton",
                  command=self._new_project).pack(side=tk.LEFT)
        
        ttk.Button(toolbar, text=f"{get_icon('folder')} Add Folder",
                  command=self._import_folder).pack(side=tk.LEFT, padx=Spacing.sm)
        
        # View mode
        self.view_mode = tk.StringVar(value="list")
        ttk.Radiobutton(toolbar, text=get_icon("list"), variable=self.view_mode, value="list",
                       style="Ghost.TButton", command=self._refresh_projects).pack(side=tk.RIGHT)
        ttk.Radiobutton(toolbar, text=get_icon("grid"), variable=self.view_mode, value="grid",
                       style="Ghost.TButton", command=self._refresh_projects).pack(side=tk.RIGHT)
        
        # Project list container
        self.list_container = ttk.Frame(self.content)
        self.list_container.pack(fill=tk.BOTH, expand=True, padx=Spacing.md, pady=(0, Spacing.md))
        
        # Canvas for project list
        self.projects_canvas = tk.Canvas(self.list_container, highlightthickness=0, bg=self.colors["bg_primary"])
        self.projects_scrollbar = ttk.Scrollbar(self.list_container, orient=tk.VERTICAL, command=self.projects_canvas.yview)
        self.projects_inner = ttk.Frame(self.projects_canvas)
        
        self.projects_inner.bind("<Configure>", lambda e: self.projects_canvas.configure(scrollregion=self.projects_canvas.bbox("all")))
        self.projects_canvas.create_window((0, 0), window=self.projects_inner, anchor=tk.NW)
        self.projects_canvas.configure(yscrollcommand=self.projects_scrollbar.set)
        
        self.projects_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.projects_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.projects_canvas.bind("<Enter>", lambda e: self.projects_canvas.bind_all("<MouseWheel>", self._on_projects_scroll))
        self.projects_canvas.bind("<Leave>", lambda e: self.projects_canvas.unbind_all("<MouseWheel>"))
        
        # Empty state
        self.empty_state = EmptyState(self.projects_inner, "folder", "No Projects",
                                     "Create a new project or add a folder to get started",
                                     "New Project", self._new_project)
        self.empty_state.pack(fill=tk.BOTH, expand=True)
    
    def _on_projects_scroll(self, event):
        self.projects_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def _build_status_bar(self):
        """Build status bar."""
        self.status_label = ttk.Label(self.status_bar, text="Ready", style="Caption.TLabel")
        self.status_label.pack(side=tk.LEFT, padx=Spacing.md)
        
        self.stats_label = ttk.Label(self.status_bar, text="", style="Caption.TLabel")
        self.stats_label.pack(side=tk.RIGHT, padx=Spacing.md)
    
    def _bind_shortcuts(self):
        """Bind keyboard shortcuts."""
        import platform
        system = platform.system()
        is_mac = system == "Darwin"
        mod = "Command" if is_mac else "Control"
        
        self.root.bind(f"<{mod}-n>", lambda e: self._new_project())
        self.root.bind(f"<{mod}-f>", lambda e: self._focus_search())
        self.root.bind(f"<{mod}-o>", lambda e: self._open_in_editor())
        self.root.bind(f"<{mod}-t>", lambda e: self._open_in_terminal())
        self.root.bind(f"<{mod}-p>", lambda e: self._toggle_pin())
        self.root.bind(f"<{mod}-Shift-N>", lambda e: self._new_group())
        self.root.bind(f"<{mod}-Shift-F>", lambda e: self._clear_filters())
        self.root.bind(f"<{mod}-backslash>", lambda e: self._toggle_sidebar())
        self.root.bind("<Escape>", lambda e: self._clear_selection())
        
        # Arrow keys for navigation
        self.root.bind("<Up>", lambda e: self._navigate_projects(-1))
        self.root.bind("<Down>", lambda e: self._navigate_projects(1))
        self.root.bind("<Return>", lambda e: self._activate_selected())
    
    # ==================== Data Loading ====================
    
    def _refresh_all(self):
        """Refresh all data from database."""
        self._refresh_groups()
        self._refresh_tags()
        self._refresh_projects()
        self._update_status()
    
    def _refresh_groups(self):
        """Refresh groups tree."""
        # Clear
        for widget in self.groups_inner.winfo_children():
            widget.destroy()
        
        # Load
        self.groups = get_group_tree()
        
        def add_group_items(groups: list[Group], level: int = 0):
            for group in groups:
                item = GroupTreeItem(self.groups_inner, group, level=level,
                                    on_click=self._on_group_click,
                                    on_expand=self._on_group_expand,
                                    is_expanded=group.id in getattr(self, '_expanded_groups', set()))
                item.pack(fill=tk.X, pady=1)
                if group.children and group.id in getattr(self, '_expanded_groups', set()):
                    add_group_items(group.children, level + 1)
        
        if not hasattr(self, '_expanded_groups'):
            self._expanded_groups = set()
            # Auto-expand first level
            for g in self.groups:
                self._expanded_groups.add(g.id)
        
        add_group_items(self.groups)
        
        # Highlight current group
        self._highlight_current_group()
    
    def _highlight_current_group(self):
        """Highlight the currently selected group."""
        for widget in self.groups_inner.winfo_children():
            self._highlight_widget(widget)
    
    def _highlight_widget(self, widget):
        """Recursively highlight widget if it matches current group."""
        if isinstance(widget, GroupTreeItem):
            if widget.group.id == self.current_group_id:
                widget.configure(style="Card.TFrame")
            else:
                widget.configure(style="TFrame")
        for child in widget.winfo_children():
            self._highlight_widget(child)
    
    def _refresh_tags(self):
        """Refresh tags list."""
        self.tags = get_tags()
        self._refresh_tags_list()
    
    def _refresh_tags_list(self):
        """Refresh tags list display."""
        for widget in self.tags_inner.winfo_children():
            widget.destroy()
        
        filter_val = self.tag_filter_var.get()
        filtered = self.tags
        if filter_val != "all":
            filtered = [t for t in self.tags if t.category == filter_val]
        
        # Separate tags and flags
        tag_items = [t for t in filtered if t.category == "tag"]
        flag_items = [t for t in filtered if t.category == "flag"]
        
        if flag_items:
            ttk.Label(self.tags_inner, text="Flags", style="Subtitle.TLabel").pack(
                anchor=tk.W, padx=Spacing.sm, pady=(Spacing.sm, Spacing.xs))
            for tag in flag_items:
                self._create_tag_item(tag).pack(fill=tk.X, padx=Spacing.sm, pady=1)
        
        if tag_items:
            if flag_items:
                ttk.Separator(self.tags_inner).pack(fill=tk.X, padx=Spacing.sm, pady=Spacing.sm)
            ttk.Label(self.tags_inner, text="Tags", style="Subtitle.TLabel").pack(
                anchor=tk.W, padx=Spacing.sm, pady=(Spacing.sm, Spacing.xs))
            for tag in tag_items:
                self._create_tag_item(tag).pack(fill=tk.X, padx=Spacing.sm, pady=1)
    
    def _create_tag_item(self, tag: Tag) -> ttk.Frame:
        """Create a tag item widget."""
        frame = ttk.Frame(self.tags_inner, style="TFrame", cursor="hand2")
        
        is_selected = tag.id in self.current_tag_ids or tag.id in self.current_flag_ids
        if is_selected:
            frame.configure(style="Card.TFrame")
        
        # Color indicator
        color_indicator = tk.Frame(frame, width=12, height=12, bg=tag.color)
        color_indicator.pack(side=tk.LEFT, padx=(Spacing.md, Spacing.sm), pady=Spacing.sm)
        color_indicator.pack_propagate(False)
        
        # Name
        name_lbl = ttk.Label(frame, text=tag.name, style="TLabel")
        name_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=Spacing.sm)
        
        # Count
        if tag.project_count > 0:
            count_lbl = ttk.Label(frame, text=str(tag.project_count), style="Caption.TLabel")
            count_lbl.pack(side=tk.RIGHT, padx=Spacing.md, pady=Spacing.sm)
        
        # Click handler
        def on_click(e, t=tag):
            if t.category == "flag":
                if t.id in self.current_flag_ids:
                    self.current_flag_ids.remove(t.id)
                else:
                    self.current_flag_ids.append(t.id)
            else:
                if t.id in self.current_tag_ids:
                    self.current_tag_ids.remove(t.id)
                else:
                    self.current_tag_ids.append(t.id)
            self._refresh_tags_list()
            self._apply_filters()
        
        for w in [frame, name_lbl]:
            w.bind("<Button-1>", on_click)
        
        # Right-click context menu
        frame.bind("<Button-3>", lambda e, t=tag: self._show_tag_context_menu(t, e.x_root, e.y_root))
        
        return frame
    
    def _refresh_projects(self):
        """Refresh project list."""
        # Clear (but keep empty_state)
        for widget in self.projects_inner.winfo_children():
            if widget is not self.empty_state:
                widget.destroy()
        
        # Get projects
        self.projects = get_projects(
            group_id=self.current_group_id,
            tag_ids=self.current_tag_ids,
            flag_ids=self.current_flag_ids,
            search=self.search_query,
            include_archived=self.archived_var.get(),
            pinned_only=self.pinned_var.get(),
            limit=500
        )
        
        # Apply sorting
        sort = self.sort_var.get()
        if sort == "name_asc":
            self.projects.sort(key=lambda p: p.name.lower())
        elif sort == "name_desc":
            self.projects.sort(key=lambda p: p.name.lower(), reverse=True)
        elif sort == "group":
            self.projects.sort(key=lambda p: (p.group_name or "", p.name.lower()))
        # Default: recent (already sorted by DB)
        
        if not self.projects:
            self.empty_state.pack(fill=tk.BOTH, expand=True)
        else:
            self.empty_state.pack_forget()
            for project in self.projects:
                row = ProjectRow(self.projects_inner, project,
                               on_click=lambda p: self._on_project_click(p),
                               on_double_click=lambda p: self._open_in_editor(p),
                               on_context_menu=lambda p, x, y: self._show_project_context_menu(p, x, y))
                row.pack(fill=tk.X, pady=1)
        
        self._update_status()
    
    def _update_status(self):
        """Update status bar."""
        stats = get_stats()
        self.stats_label.configure(
            text=f"{stats['total_projects']} projects  |  {stats['total_groups']} groups  |  {stats['total_tags']} tags"
        )
        
        filter_parts = []
        if self.current_group_id:
            group = next((g for g in self.groups if g.id == self.current_group_id), None)
            if group:
                filter_parts.append(f"Group: {group.name}")
        if self.current_tag_ids:
            tag_names = [t.name for t in self.tags if t.id in self.current_tag_ids]
            filter_parts.append(f"Tags: {', '.join(tag_names)}")
        if self.current_flag_ids:
            flag_names = [t.name for t in self.tags if t.id in self.current_flag_ids]
            filter_parts.append(f"Flags: {', '.join(flag_names)}")
        if self.search_query:
            filter_parts.append(f"Search: {self.search_query}")
        
        if filter_parts:
            self.status_label.configure(text="Filters: " + "  |  ".join(filter_parts))
        else:
            self.status_label.configure(text=f"Showing {len(self.projects)} projects")
    
    # ==================== Event Handlers ====================
    
    def _on_search_change(self, query: str):
        self.search_query = query
        self._refresh_projects()
    
    def _focus_search(self):
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)
    
    def _on_group_click(self, group: Group):
        if self.current_group_id == group.id:
            self.current_group_id = None
        else:
            self.current_group_id = group.id
        self._refresh_groups()
        self._refresh_projects()
    
    def _on_group_expand(self, group: Group):
        if group.id in self._expanded_groups:
            self._expanded_groups.remove(group.id)
        else:
            self._expanded_groups.add(group.id)
        self._refresh_groups()
    
    def _on_project_click(self, project: Project):
        self.selected_project = project
        # Highlight selected row
        for widget in self.projects_inner.winfo_children():
            if isinstance(widget, ProjectRow):
                if widget.project.id == project.id:
                    widget.configure(style="Card.TFrame")
                else:
                    widget.configure(style="TFrame")
    
    def _clear_selection(self):
        self.selected_project = None
        for widget in self.projects_inner.winfo_children():
            if isinstance(widget, ProjectRow):
                widget.configure(style="TFrame")
    
    def _navigate_projects(self, direction: int):
        if not self.projects:
            return
        if self.selected_project:
            idx = next((i for i, p in enumerate(self.projects) if p.id == self.selected_project.id), -1)
            idx = max(0, min(len(self.projects) - 1, idx + direction))
        else:
            idx = 0 if direction > 0 else len(self.projects) - 1
        self._on_project_click(self.projects[idx])
        # Scroll to visible
        self.projects_canvas.yview_moveto(idx / max(1, len(self.projects)))
    
    def _activate_selected(self):
        if self.selected_project:
            self._open_in_editor(self.selected_project)
    
    def _apply_filters(self):
        self._refresh_projects()
    
    def _clear_filters(self):
        self.current_group_id = None
        self.current_tag_ids = []
        self.current_flag_ids = []
        self.search_query = ""
        self.search_entry.set_value("")
        self.pinned_var.set(False)
        self.archived_var.set(False)
        self.sort_var.set("recent")
        self._refresh_groups()
        self._refresh_tags_list()
        self._refresh_projects()
    
    # ==================== Actions ====================
    
    def _new_project(self):
        dialog = ProjectDialog(self.root, groups=self.groups)
        self.root.wait_window(dialog)
        if dialog.result:
            project = create_project(**dialog.result)
            self._refresh_all()
            self._on_project_click(project)
    
    def _import_folder(self):
        path = filedialog.askdirectory(title="Select Folder to Import")
        if not path:
            return
        
        # Scan for project folders (folders with .git, package.json, etc.)
        project_indicators = ['.git', 'package.json', 'pyproject.toml', 'Cargo.toml', 'go.mod', 'pom.xml', 'build.gradle', '.sln']
        
        projects_found = []
        for item in Path(path).iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                has_indicator = any((item / ind).exists() for ind in project_indicators)
                if has_indicator or True:  # Import all folders for now
                    projects_found.append(item)
        
        if not projects_found:
            messagebox.showinfo("No Projects", "No project folders found in selected directory.")
            return
        
        # Show selection dialog
        from tkinter import simpledialog
        selected = []
        
        class ImportDialog(tk.Toplevel):
            def __init__(self, parent, folders):
                super().__init__(parent)
                self.title("Import Projects")
                self.geometry("500x400")
                self.transient(parent)
                self.grab_set()
                
                self.folders = folders
                self.selected = []
                
                ttk.Label(self, text="Select folders to import:", style="Title.TLabel").pack(padx=20, pady=10, anchor=tk.W)
                
                canvas = tk.Canvas(self, highlightthickness=0)
                scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=canvas.yview)
                inner = ttk.Frame(canvas)
                
                inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
                canvas.create_window((0, 0), window=inner, anchor=tk.NW)
                canvas.configure(yscrollcommand=scrollbar.set)
                
                self.vars = {}
                for folder in folders:
                    var = tk.BooleanVar(value=True)
                    self.vars[folder] = var
                    cb = ttk.Checkbutton(inner, text=folder.name, variable=var)
                    cb.pack(anchor=tk.W, padx=20, pady=2)
                    ToolTip(cb, str(folder))
                
                canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(20, 0), pady=10)
                scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=10, padx=(0, 20))
                
                btn_frame = ttk.Frame(self)
                btn_frame.pack(fill=tk.X, padx=20, pady=10)
                ttk.Button(btn_frame, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
                ttk.Button(btn_frame, text="Import", style="Accent.TButton", command=self.ok).pack(side=tk.RIGHT, padx=10)
                
                self.bind("<Escape>", lambda e: self.cancel())
            
            def ok(self):
                self.selected = [f for f, v in self.vars.items() if v.get()]
                self.grab_release()
                self.destroy()
            
            def cancel(self):
                self.selected = []
                self.grab_release()
                self.destroy()
        
        dialog = ImportDialog(self.root, projects_found)
        self.root.wait_window(dialog)
        
        if dialog.selected:
            group_id = self.current_group_id
            for folder in dialog.selected:
                try:
                    create_project(name=folder.name, path=str(folder), group_id=group_id)
                except Exception as e:
                    print(f"Failed to import {folder}: {e}")
            self._refresh_all()
    
    def _new_group(self):
        dialog = GroupDialog(self.root, groups=self.groups)
        self.root.wait_window(dialog)
        if dialog.result:
            create_group(**dialog.result)
            self._refresh_groups()
    
    def _edit_selected_group(self):
        if self.current_group_id:
            group = next((g for g in self.groups if g.id == self.current_group_id), None)
            if group:
                dialog = GroupDialog(self.root, group=group, groups=self.groups)
                self.root.wait_window(dialog)
                if dialog.result:
                    update_group(group.id, **dialog.result)
                    self._refresh_groups()
    
    def _delete_selected_group(self):
        if self.current_group_id:
            if messagebox.askyesno("Delete Group", "Delete this group? Projects will be moved to Inbox."):
                delete_group(self.current_group_id, reassign_to=1)  # Inbox
                self.current_group_id = None
                self._refresh_all()
    
    def _new_tag(self):
        dialog = TagDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result:
            create_tag(**dialog.result)
            self._refresh_tags()
    
    def _show_tag_context_menu(self, tag: Tag, x: int, y: int):
        menu = ContextMenu(self.root, [
            {"label": f"Edit {tag.name}", "command": lambda: self._edit_tag(tag)},
            {"label": f"Delete {tag.name}", "command": lambda: self._delete_tag(tag)},
            {"separator": True},
            {"label": "Filter by this tag", "command": lambda: self._filter_by_tag(tag)},
        ])
        menu.show(x, y)
    
    def _edit_tag(self, tag: Tag):
        dialog = TagDialog(self.root, tag=tag)
        self.root.wait_window(dialog)
        if dialog.result:
            from app.db import update_tag
            update_tag(tag.id, **dialog.result)
            self._refresh_tags()
        
    def _delete_tag(self, tag: Tag):
        if messagebox.askyesno("Delete Tag", f"Delete tag '{tag.name}'?"):
            from app.db import delete_tag
            delete_tag(tag.id)
            if tag.id in self.current_tag_ids:
                self.current_tag_ids.remove(tag.id)
            if tag.id in self.current_flag_ids:
                self.current_flag_ids.remove(tag.id)
            self._refresh_tags()
            self._refresh_projects()
    
    def _filter_by_tag(self, tag: Tag):
        if tag.category == "flag":
            self.current_flag_ids = [tag.id] if tag.id not in self.current_flag_ids else []
        else:
            self.current_tag_ids = [tag.id] if tag.id not in self.current_tag_ids else []
        self._refresh_tags_list()
        self._refresh_projects()
    
    def _show_project_context_menu(self, project: Project, x: int, y: int):
        menu = ContextMenu(self.root, [
            {"label": f"Open in Editor", "command": lambda: self._open_in_editor(project)},
            {"label": f"Open in Terminal", "command": lambda: self._open_in_terminal(project)},
            {"label": f"Open in Sublime Merge", "command": lambda: self._open_in_sublime_merge(project)},
            {"separator": True},
            {"label": f"{'Unpin' if project.is_pinned else 'Pin'} Project", "command": lambda: self._toggle_pin(project)},
            {"label": "Archive", "command": lambda: self._archive_project(project)},
            {"label": "Delete", "command": lambda: self._delete_project(project)},
            {"separator": True},
            {"label": "Edit Tags...", "command": lambda: self._edit_project_tags(project)},
            {"label": "Move to Group...", "command": lambda: self._move_project_to_group(project)},
        ])
        menu.show(x, y)
    
    def _edit_project_tags(self, project: Project):
        # Simple tag editor dialog
        class TagEditorDialog(tk.Toplevel):
            def __init__(self, parent, project: Project, all_tags: list[Tag]):
                super().__init__(parent)
                self.title(f"Tags for {project.name}")
                self.geometry("400x500")
                self.transient(parent)
                self.grab_set()
                
                self.project = project
                self.all_tags = all_tags
                self.current_tag_ids = [t.id for t in project.tags]
                
                ttk.Label(self, text="Select tags:", style="Title.TLabel").pack(padx=20, pady=10, anchor=tk.W)
                
                canvas = tk.Canvas(self, highlightthickness=0)
                scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=canvas.yview)
                inner = ttk.Frame(canvas)
                
                inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
                canvas.create_window((0, 0), window=inner, anchor=tk.NW)
                canvas.configure(yscrollcommand=scrollbar.set)
                
                self.vars = {}
                for tag in all_tags:
                    var = tk.BooleanVar(value=tag.id in self.current_tag_ids)
                    self.vars[tag.id] = var
                    cb = ttk.Checkbutton(inner, text=f"{get_icon('flag' if tag.is_flag else 'tag')} {tag.name}",
                                       variable=var)
                    cb.pack(anchor=tk.W, padx=20, pady=2)
                
                canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(20, 0), pady=10)
                scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=10, padx=(0, 20))
                
                btn_frame = ttk.Frame(self)
                btn_frame.pack(fill=tk.X, padx=20, pady=10)
                ttk.Button(btn_frame, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
                ttk.Button(btn_frame, text="Save", style="Accent.TButton", command=self.ok).pack(side=tk.RIGHT, padx=10)
            
            def ok(self):
                self.current_tag_ids = [tid for tid, var in self.vars.items() if var.get()]
                self.grab_release()
                self.destroy()
            
            def cancel(self):
                self.grab_release()
                self.destroy()
        
        dialog = TagEditorDialog(self.root, project, self.tags)
        self.root.wait_window(dialog)
        if hasattr(dialog, 'current_tag_ids'):
            set_tags(project.id, dialog.current_tag_ids)
            self._refresh_all()
    
    def _move_project_to_group(self, project: Project):
        from tkinter import simpledialog
        group_names = ["Inbox"] + [g.name for g in self.groups if g.id != project.group_id]
        # Simple combobox dialog
        class MoveDialog(tk.Toplevel):
            def __init__(self, parent, groups):
                super().__init__(parent)
                self.title("Move to Group")
                self.geometry("300x150")
                self.transient(parent)
                self.grab_set()
                
                self.groups = groups
                self.result = None
                
                ttk.Label(self, text="Select group:", style="Title.TLabel").pack(padx=20, pady=10, anchor=tk.W)
                
                self.combo = ttk.Combobox(self, values=[g.name for g in groups], state="readonly")
                self.combo.pack(fill=tk.X, padx=20, pady=10)
                self.combo.current(0)
                
                btn_frame = ttk.Frame(self)
                btn_frame.pack(fill=tk.X, padx=20, pady=10)
                ttk.Button(btn_frame, text="Cancel", command=self.cancel).pack(side=tk.RIGHT)
                ttk.Button(btn_frame, text="Move", style="Accent.TButton", command=self.ok).pack(side=tk.RIGHT, padx=10)
            
            def ok(self):
                idx = self.combo.current()
                if idx >= 0:
                    self.result = self.groups[idx].id
                self.grab_release()
                self.destroy()
            
            def cancel(self):
                self.grab_release()
                self.destroy()
        
        dialog = MoveDialog(self.root, self.groups)
        self.root.wait_window(dialog)
        if dialog.result:
            update_project(project.id, group_id=dialog.result)
            self._refresh_all()
    
    def _toggle_pin(self, project: Project = None):
        project = project or self.selected_project
        if project:
            update_project(project.id, is_pinned=not project.is_pinned)
            self._refresh_all()
    
    def _archive_project(self, project: Project = None):
        project = project or self.selected_project
        if project:
            if messagebox.askyesno("Archive Project", f"Archive '{project.name}'?"):
                delete_project(project.id, hard=False)
                self._refresh_all()
    
    def _delete_project(self, project: Project = None):
        project = project or self.selected_project
        if project:
            if messagebox.askyesno("Delete Project", f"Permanently delete '{project.name}'? This cannot be undone."):
                delete_project(project.id, hard=True)
                self._refresh_all()
    
    def _open_in_editor(self, project: Project = None):
        project = project or self.selected_project
        if not project:
            return
        
        record_open(project.id)
        
        # Try Sublime Text first
        editor_path = CONFIG.sublime_text_path or self._find_sublime_text()
        if editor_path:
            try:
                subprocess.Popen([editor_path, project.path])
                return
            except Exception:
                pass
        
        # Try VS Code
        try:
            subprocess.Popen(["code", project.path])
            return
        except Exception:
            pass
        
        # Fallback to system default
        try:
            if os.name == 'posix':
                subprocess.Popen(["open", project.path] if __import__('platform').system() == 'Darwin' else ["xdg-open", project.path])
            else:
                os.startfile(project.path)
        except Exception as e:
            messagebox.showerror("Error", f"Could not open project: {e}")
    
    def _open_in_terminal(self, project: Project = None):
        project = project or self.selected_project
        if not project:
            return
        
        import platform
        system = platform.system()
        
        try:
            if system == "Darwin":
                subprocess.Popen(["osascript", "-e", f'tell app "Terminal" to do script "cd {project.path}"'])
            elif system == "Windows":
                subprocess.Popen(["wt", "-d", project.path])
            else:
                subprocess.Popen(["gnome-terminal", "--working-directory", project.path])
        except Exception as e:
            messagebox.showerror("Error", f"Could not open terminal: {e}")
    
    def _open_in_sublime_merge(self, project: Project = None):
        project = project or self.selected_project
        if not project:
            return
        
        merge_path = CONFIG.sublime_merge_path or self._find_sublime_merge()
        if merge_path:
            try:
                subprocess.Popen([merge_path, project.path])
            except Exception as e:
                messagebox.showerror("Error", f"Could not open Sublime Merge: {e}")
        else:
            messagebox.showinfo("Not Found", "Sublime Merge not found. Set path in Preferences.")
    
    def _find_sublime_text(self) -> Optional[str]:
        import platform
        system = platform.system()
        if system == "Darwin":
            paths = [
                "/Applications/Sublime Text.app/Contents/SharedSupport/bin/subl",
                "/usr/local/bin/subl",
            ]
        elif system == "Windows":
            paths = [
                r"C:\Program Files\Sublime Text\subl.exe",
                r"C:\Program Files (x86)\Sublime Text\subl.exe",
            ]
        else:
            paths = ["/usr/bin/subl", "/usr/local/bin/subl", "/snap/bin/subl"]
        
        for path in paths:
            if os.path.exists(path):
                return path
        return None
    
    def _find_sublime_merge(self) -> Optional[str]:
        import platform
        system = platform.system()
        if system == "Darwin":
            paths = [
                "/Applications/Sublime Merge.app/Contents/SharedSupport/bin/smerge",
                "/usr/local/bin/smerge",
            ]
        elif system == "Windows":
            paths = [
                r"C:\Program Files\Sublime Merge\smerge.exe",
            ]
        else:
            paths = ["/usr/bin/smerge", "/usr/local/bin/smerge"]
        
        for path in paths:
            if os.path.exists(path):
                return path
        return None
    
    def _toggle_sidebar(self):
        if self.sidebar.winfo_viewable():
            self.paned.forget(self.sidebar)
        else:
            self.paned.insert(0, self.sidebar, weight=0)
    
    def _set_theme(self, theme: str):
        from app.ui.theme import apply_theme
        apply_theme(self.root, theme)
        self.colors = get_colors(self.style)
        # Refresh UI colors
        self._refresh_all()
    
    def _show_preferences(self):
        messagebox.showinfo("Preferences", "Preferences dialog coming soon!")
    
    def _show_shortcuts(self):
        shortcuts = """
Keyboard Shortcuts:

⌘N / Ctrl+N        New Project
⌘Shift+N / Ctrl+Shift+N  New Group
⌘F / Ctrl+F        Focus Search
⌘O / Ctrl+O        Open in Editor
⌘T / Ctrl+T        Open in Terminal
⌘P / Ctrl+P        Toggle Pin
⌘Delete / Ctrl+Delete  Archive Project
⌘Shift+F / Ctrl+Shift+F  Clear Filters
⌘\\ / Ctrl+\\      Toggle Sidebar
⌘, / Ctrl+,        Preferences
⌘Q / Ctrl+Q        Quit

↑/↓                Navigate Projects
Enter              Open Selected Project
Escape             Clear Selection
        """
        messagebox.showinfo("Keyboard Shortcuts", shortcuts)
    
    def _show_about(self):
        messagebox.showinfo("About Prodex", 
            "Prodex v0.1.0\n\n"
            "Proyek Index - Project Manager\n\n"
            "Built with Python + Tkinter\n"
            "Design: Apple HIG + Microsoft Fluent 2\n"
            "Database: SQLite\n\n"
            "© 2026 topkit"
        )


def main():
    """Application entry point."""
    root = tk.Tk()
    app = ProdexApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()