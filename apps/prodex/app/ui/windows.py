"""Prodex Main Window - Simplified with dynamic categories."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess
import os
from pathlib import Path
from typing import Optional, Callable

from config import CONFIG
from app.db import (
    get_all_categories, get_category_keys, get_category_values,
    get_projects, get_recent_projects,
    create_project, update_project, delete_project, record_open,
    update_project_categories, add_category, remove_category,
    get_stats, Project
)
from app.ui.theme import setup_theme, get_colors, get_icon, Spacing, Typography, ICONS, detect_system_theme
from app.ui.color import category_colors
from app.ui.components import (
    SearchEntry, CategoryInput, CategoryChip, ProjectRow, EmptyState,
    ProjectDialog, CategoryDialog, ContextMenu, ToolTip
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
        self.search_query = ""
        self.projects: list[Project] = []
        self.selected_project: Optional[Project] = None
        self.category_filter: dict = {}  # key -> list of values
        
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
        file_menu.add_command(label="Import Folder...", command=self._import_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Manage Categories...", command=self._manage_categories)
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
        """Build simplified sidebar with search and category filters."""
        # Search (no header)
        self.search_entry = SearchEntry(self.sidebar, placeholder="Search projects...",
                                       on_change=self._on_search_change)
        self.search_entry.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        # Category Filters
        filter_frame = ttk.Frame(self.sidebar)
        filter_frame.pack(fill=tk.BOTH, expand=True, padx=Spacing.md, pady=(0, Spacing.md))
        
        ttk.Label(filter_frame, text="Categories", style="Title.TLabel").pack(anchor=tk.W, pady=(0, Spacing.sm))
        
        # Category filter input
        self.filter_input = CategoryInput(
            filter_frame,
            get_keys=lambda: get_category_keys(),
            get_values=lambda k: get_category_values(k),
            on_change=self._on_filter_change
        )
        self.filter_input.pack(fill=tk.X, pady=(0, Spacing.md))
        
        # Active filters display
        self.active_filters_frame = ttk.Frame(filter_frame)
        self.active_filters_frame.pack(fill=tk.X)
        
        # Quick stats
        ttk.Separator(filter_frame).pack(fill=tk.X, pady=Spacing.md)
        self.stats_label = ttk.Label(filter_frame, text="", style="Caption.TLabel")
        self.stats_label.pack(anchor=tk.W)
        self._update_sidebar_stats()
    
    def _build_content(self):
        """Build main content area."""
        # Toolbar
        toolbar = ttk.Frame(self.content)
        toolbar.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        ttk.Button(toolbar, text=f"{get_icon('plus')} New Project", style="Accent.TButton",
                  command=self._new_project).pack(side=tk.LEFT)
        
        ttk.Button(toolbar, text=f"{get_icon('folder')} Add Folder",
                  command=self._import_folder).pack(side=tk.LEFT, padx=Spacing.sm)
        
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
        self._refresh_categories()
        self._refresh_projects()
        self._update_status()
    
    def _refresh_categories(self):
        """Refresh category filter input."""
        self.filter_input.get_keys = lambda: get_category_keys()
        self.filter_input.get_values = lambda k: get_category_values(k)
        self._update_active_filters_display()
        self._update_sidebar_stats()
    
    def _update_sidebar_stats(self):
        """Update stats in sidebar."""
        stats = get_stats()
        self.stats_label.configure(
            text=f"{stats['total_projects']} projects  |  {stats['category_keys']} keys  |  {stats['total_categories']} values"
        )
    
    def _refresh_projects(self):
        """Refresh project list."""
        # Clear (but keep empty_state)
        for widget in self.projects_inner.winfo_children():
            if widget is not self.empty_state:
                widget.destroy()
        
        # Get projects
        self.projects = get_projects(
            category_filter=self.category_filter,
            search=self.search_query,
            include_archived=False,
            limit=500
        )
        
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
    
    def _update_active_filters_display(self):
        """Update active filters display in sidebar."""
        for widget in self.active_filters_frame.winfo_children():
            widget.destroy()
        
        if not self.category_filter:
            return
        
        ttk.Label(self.active_filters_frame, text="Active Filters", style="Subtitle.TLabel").pack(anchor=tk.W, pady=(Spacing.md, Spacing.xs))
        
        for key, values in self.category_filter.items():
            for value in values:
                frame = ttk.Frame(self.active_filters_frame)
                frame.pack(fill=tk.X, pady=1)
                
                # Use color utility for consistent colors
                fg_color, bg_color = category_colors(key)
                
                lbl = ttk.Label(frame, text=f"{key}:{value}",
                              foreground=fg_color,
                              background=bg_color,
                              font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                              padding=(Spacing.sm, Spacing.xs),
                              cursor="hand2")
                lbl.pack(side=tk.LEFT)
                lbl.bind("<Button-1>", lambda e, k=key, v=value: self._remove_filter(k, v))
                
                btn = ttk.Button(frame, text=get_icon("close"), style="Ghost.TButton",
                                width=2, command=lambda k=key, v=value: self._remove_filter(k, v))
                btn.pack(side=tk.LEFT)
        
        # Clear all button
        ttk.Button(self.active_filters_frame, text=f"{get_icon('close')} Clear All",
                  style="Ghost.TButton", command=self._clear_filters).pack(fill=tk.X, pady=Spacing.md)
    
    def _update_status(self):
        """Update status bar."""
        stats = get_stats()
        self.stats_label.configure(
            text=f"{stats['total_projects']} projects  |  {stats['category_keys']} keys  |  {stats['total_categories']} values"
        )
        
        filter_parts = []
        if self.category_filter:
            for key, values in self.category_filter.items():
                filter_parts.append(f"{key}: {', '.join(values)}")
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
    
    def _on_filter_change(self, categories: list[str]):
        """Handle category filter changes from input."""
        self.category_filter = {}
        for cat in categories:
            if ':' in cat:
                key, value = cat.split(':', 1)
                if key not in self.category_filter:
                    self.category_filter[key] = []
                self.category_filter[key].append(value)
        self._update_active_filters_display()
        self._refresh_projects()
    
    def _remove_filter(self, key: str, value: str):
        """Remove a single filter value."""
        if key in self.category_filter:
            self.category_filter[key] = [v for v in self.category_filter[key] if v != value]
            if not self.category_filter[key]:
                del self.category_filter[key]
            self._update_active_filters_display()
            self._refresh_projects()
            # Also update filter input
            self.filter_input.set_categories(
                [f"{k}:{v}" for k, vs in self.category_filter.items() for v in vs]
            )
    
    def _clear_filters(self):
        self.category_filter = {}
        self.search_query = ""
        self.search_entry.set_value("")
        self.filter_input.set_categories([])
        self._update_active_filters_display()
        self._refresh_projects()
    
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
        self.projects_canvas.yview_moveto(idx / max(1, len(self.projects)))
    
    def _activate_selected(self):
        if self.selected_project:
            self._open_in_editor(self.selected_project)
    
    def _on_project_click(self, project: Project):
        self.selected_project = project
        for widget in self.projects_inner.winfo_children():
            if isinstance(widget, ProjectRow):
                if widget.project.id == project.id:
                    widget.configure(style="Card.TFrame")
                else:
                    widget.configure(style="TFrame")
    
    # ==================== Actions ====================
    
    def _new_project(self):
        all_keys = get_category_keys()
        all_values = {}
        for key in all_keys:
            all_values[key] = get_category_values(key)
        
        dialog = ProjectDialog(self.root, all_keys=all_keys, all_values=all_values)
        self.root.wait_window(dialog)
        if dialog.result:
            project = create_project(
                name=dialog.result["name"],
                path=dialog.result["path"],
                description=dialog.result["description"],
                categories=dialog.result["categories"]
            )
            self._refresh_all()
            self._on_project_click(project)
    
    def _import_folder(self):
        path = filedialog.askdirectory(title="Select Folder to Import")
        if not path:
            return
        
        project_indicators = ['.git', 'package.json', 'pyproject.toml', 'Cargo.toml', 'go.mod', 'pom.xml', 'build.gradle', '.sln']
        
        projects_found = []
        for item in Path(path).iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                has_indicator = any((item / ind).exists() for ind in project_indicators)
                if has_indicator or True:
                    projects_found.append(item)
        
        if not projects_found:
            messagebox.showinfo("No Projects", "No project folders found in selected directory.")
            return
        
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
            for folder in dialog.selected:
                try:
                    create_project(name=folder.name, path=str(folder))
                except Exception as e:
                    print(f"Failed to import {folder}: {e}")
            self._refresh_all()
    
    def _manage_categories(self):
        all_cats = get_all_categories()
        dialog = CategoryDialog(self.root, all_cats)
        self.root.wait_window(dialog)
        self._refresh_categories()
    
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
        
        editor_path = CONFIG.sublime_text_path or self._find_sublime_text()
        if editor_path:
            try:
                subprocess.Popen([editor_path, project.path])
                return
            except Exception:
                pass
        
        try:
            subprocess.Popen(["code", project.path])
            return
        except Exception:
            pass
        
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
        self._refresh_all()
    
    def _show_preferences(self):
        messagebox.showinfo("Preferences", "Preferences dialog coming soon!")
    
    def _show_shortcuts(self):
        shortcuts = """
Keyboard Shortcuts:

⌘N / Ctrl+N        New Project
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
            {"label": "Edit Categories...", "command": lambda: self._edit_project_categories(project)},
        ])
        menu.show(x, y)
    
    def _edit_project_categories(self, project: Project):
        all_keys = get_category_keys()
        all_values = {}
        for key in all_keys:
            all_values[key] = get_category_values(key)
        
        dialog = ProjectDialog(self.root, project=project, all_keys=all_keys, all_values=all_values)
        self.root.wait_window(dialog)
        if dialog.result:
            update_project_categories(project.id, dialog.result["categories"])
            self._refresh_all()


def main():
    """Application entry point."""
    root = tk.Tk()
    app = ProdexApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()