"""Prodex Main Window - Simplified with i18n, dynamic categories, and badges."""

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
    get_stats, get_language_setting, set_language_setting, Project
)
from app.i18n import set_language, t
from app.ui.theme import setup_theme, get_colors, get_icon, Spacing, Typography, ICONS, detect_system_theme
from app.ui.color import category_colors, lighten_color
from app.ui.components import (
    SearchEntry, CategoryChip, CategoryInput, ProjectRow, EmptyState,
    ProjectDialog, CategoryDialog, ContextMenu, ToolTip
)


class ProdexApp:
    """Main Prodex application window."""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        
        # Load language from db
        self.lang = get_language_setting()
        set_language(self.lang)
        
        self.root.title(t("app_title"))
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
        menubar.add_cascade(label=t("menu_file"), menu=file_menu)
        file_menu.add_command(label=t("file_import_folder"), command=self._import_folder)
        file_menu.add_separator()
        file_menu.add_command(label=t("file_manage_categories"), command=self._manage_categories)
        file_menu.add_separator()
        file_menu.add_command(label=t("file_preferences"), accelerator="Cmd+,",
                             command=self._show_preferences)
        file_menu.add_separator()
        file_menu.add_command(label=t("file_quit"), accelerator="Cmd+Q", command=self.root.quit)
        
        # Edit menu
        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_edit"), menu=edit_menu)
        edit_menu.add_command(label=t("edit_search"), accelerator="Cmd+F", command=self._focus_search)
        edit_menu.add_command(label=t("edit_clear_filters"), accelerator="Cmd+Shift+F",
                             command=self._clear_filters)
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_view"), menu=view_menu)
        view_menu.add_command(label=t("view_toggle_sidebar"), accelerator="Cmd+\\",
                             command=self._toggle_sidebar)
        view_menu.add_separator()
        view_menu.add_radiobutton(label=t("view_light_mode"), command=lambda: self._set_theme("light"))
        view_menu.add_radiobutton(label=t("view_dark_mode"), command=lambda: self._set_theme("dark"))
        view_menu.add_radiobutton(label=t("view_system"), command=lambda: self._set_theme("system"))
        
        # Project menu
        proj_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_project"), menu=proj_menu)
        proj_menu.add_command(label=t("project_open_editor"), accelerator="Cmd+O",
                             command=self._open_in_editor)
        proj_menu.add_command(label=t("project_open_terminal"), accelerator="Cmd+T",
                             command=self._open_in_terminal)
        proj_menu.add_command(label=t("project_open_sublime_merge"),
                             command=self._open_in_sublime_merge)
        proj_menu.add_separator()
        proj_menu.add_command(label=t("project_pin"), accelerator="Cmd+P", command=self._toggle_pin)
        proj_menu.add_command(label=t("project_archive"), accelerator="Cmd+Delete",
                             command=self._archive_project)
        proj_menu.add_command(label=t("project_delete"), command=self._delete_project)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_help"), menu=help_menu)
        
        # Language submenu
        lang_menu = tk.Menu(help_menu, tearoff=0)
        help_menu.add_cascade(label=t("help_language"), menu=lang_menu)
        lang_menu.add_radiobutton(label=t("help_language_english"),
                                 command=lambda: self._set_language("en"))
        lang_menu.add_radiobutton(label=t("help_language_indonesian"),
                                 command=lambda: self._set_language("id"))
        
        help_menu.add_separator()
        help_menu.add_command(label=t("help_shortcuts"), command=self._show_shortcuts)
        help_menu.add_command(label=t("help_about"), command=self._show_about)
    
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
        """Build simplified sidebar: search + category badges only."""
        # Search (no header)
        self.search_entry = SearchEntry(self.sidebar, placeholder=t("search_placeholder"),
                                       on_change=self._on_search_change)
        self.search_entry.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        # Active filters display (if any)
        self.active_filters_frame = ttk.Frame(self.sidebar)
        self.active_filters_frame.pack(fill=tk.X, padx=Spacing.md)
        
        # Categories badges container
        self.categories_frame = ttk.Frame(self.sidebar)
        self.categories_frame.pack(fill=tk.BOTH, expand=True, padx=Spacing.md, pady=Spacing.sm)
        
        # Quick stats at bottom
        ttk.Separator(self.sidebar).pack(fill=tk.X, padx=Spacing.md, pady=Spacing.sm)
        self.stats_label = ttk.Label(self.sidebar, text="", style="Caption.TLabel")
        self.stats_label.pack(fill=tk.X, padx=Spacing.md, pady=(0, Spacing.md))
        self._update_sidebar_stats()
    
    def _build_content(self):
        """Build main content area - just project list, no buttons."""
        # Project list container
        self.list_container = ttk.Frame(self.content)
        self.list_container.pack(fill=tk.BOTH, expand=True, padx=Spacing.md, pady=Spacing.md)
        
        # Canvas for project list
        self.projects_canvas = tk.Canvas(self.list_container, highlightthickness=0, 
                                        bg=self.colors["bg_primary"])
        self.projects_scrollbar = ttk.Scrollbar(self.list_container, orient=tk.VERTICAL,
                                               command=self.projects_canvas.yview)
        self.projects_inner = ttk.Frame(self.projects_canvas)
        
        self.projects_inner.bind("<Configure>", lambda e: self.projects_canvas.configure(
            scrollregion=self.projects_canvas.bbox("all")))
        self.projects_canvas.create_window((0, 0), window=self.projects_inner, anchor=tk.NW)
        self.projects_canvas.configure(yscrollcommand=self.projects_scrollbar.set)
        
        self.projects_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.projects_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.projects_canvas.bind("<Enter>", lambda e: self.projects_canvas.bind_all(
            "<MouseWheel>", self._on_projects_scroll))
        self.projects_canvas.bind("<Leave>", lambda e: self.projects_canvas.unbind_all(
            "<MouseWheel>"))
        
        # Empty state
        self.empty_state = EmptyState(self.projects_inner, "folder",
                                     t("content_no_projects"),
                                     t("content_no_projects_msg"))
        self.empty_state.pack(fill=tk.BOTH, expand=True)
    
    def _on_projects_scroll(self, event):
        self.projects_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def _build_status_bar(self):
        """Build status bar."""
        self.status_label = ttk.Label(self.status_bar, text=t("status_ready"),
                                     style="Caption.TLabel")
        self.status_label.pack(side=tk.LEFT, padx=Spacing.md)
        
        self.stats_label_bar = ttk.Label(self.status_bar, text="", style="Caption.TLabel")
        self.stats_label_bar.pack(side=tk.RIGHT, padx=Spacing.md)
    
    def _bind_shortcuts(self):
        """Bind keyboard shortcuts."""
        import platform
        system = platform.system()
        is_mac = system == "Darwin"
        mod = "Command" if is_mac else "Control"
        
        self.root.bind(f"<{mod}-f>", lambda e: self._focus_search())
        self.root.bind(f"<{mod}-o>", lambda e: self._open_in_editor())
        self.root.bind(f"<{mod}-t>", lambda e: self._open_in_terminal())
        self.root.bind(f"<{mod}-p>", lambda e: self._toggle_pin())
        self.root.bind(f"<{mod}-Shift-F>", lambda e: self._clear_filters())
        self.root.bind(f"<{mod}-backslash>", lambda e: self._toggle_sidebar())
        self.root.bind("<Escape>", lambda e: self._clear_selection())
        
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
        """Refresh category badges display."""
        # Clear existing
        for widget in self.categories_frame.winfo_children():
            widget.destroy()
        
        # Get all unique categories
        all_cats = get_all_categories()
        if not all_cats:
            return
        
        # Render as badges, grouped by key
        for key in sorted(all_cats.keys()):
            # Key header
            key_frame = ttk.Frame(self.categories_frame)
            key_frame.pack(fill=tk.X, pady=(Spacing.sm, 0))
            
            # Key label
            ttk.Label(key_frame, text=key + ":", style="Subtitle.TLabel").pack(side=tk.LEFT)
            
            # Values as badges
            values_frame = ttk.Frame(key_frame)
            values_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
            
            for value in sorted(all_cats[key]):
                cat = f"{key}:{value}"
                chip = CategoryChip(values_frame, cat, on_click=lambda c=cat: self._toggle_category_filter(c))
                chip.pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)
    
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
        self._update_active_filters_display()
        self._update_sidebar_stats()
    
    def _update_active_filters_display(self):
        """Update active filters display in sidebar."""
        for widget in self.active_filters_frame.winfo_children():
            widget.destroy()
        
        if not self.category_filter:
            return
        
        # Active filters label
        ttk.Label(self.active_filters_frame, text=t("sidebar_active_filters"),
                style="Subtitle.TLabel").pack(anchor=tk.W, pady=(Spacing.sm, Spacing.xs))
        
        # Filter chips
        chips_frame = ttk.Frame(self.active_filters_frame)
        chips_frame.pack(fill=tk.X)
        
        for key, values in self.category_filter.items():
            for value in values:
                frame = ttk.Frame(chips_frame)
                frame.pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)
                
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
        ttk.Button(self.active_filters_frame, text=t("sidebar_clear_all"),
                  style="Ghost.TButton", command=self._clear_filters).pack(fill=tk.X, pady=Spacing.sm)
    
    def _update_sidebar_stats(self):
        """Update stats in sidebar."""
        stats = get_stats()
        text = t("sidebar_stats",
                 projects=stats['total_projects'],
                 keys=stats['category_keys'],
                 values=stats['total_categories'])
        self.stats_label.configure(text=text)
    
    def _update_status(self):
        """Update status bar."""
        stats = get_stats()
        self.stats_label_bar.configure(
            text=t("sidebar_stats",
                   projects=stats['total_projects'],
                   keys=stats['category_keys'],
                   values=stats['total_categories'])
        )
        
        filter_parts = []
        if self.category_filter:
            for key, values in self.category_filter.items():
                filter_parts.append(f"{key}: {', '.join(values)}")
        if self.search_query:
            filter_parts.append(t("status_search", query=self.search_query))
        
        if filter_parts:
            self.status_label.configure(text=t("status_filters", filters="  |  ".join(filter_parts)))
        else:
            self.status_label.configure(text=t("status_showing", count=len(self.projects)))
    
    # ==================== Event Handlers ====================
    
    def _on_search_change(self, query: str):
        self.search_query = query
        self._refresh_projects()
    
    def _focus_search(self):
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)
    
    def _toggle_category_filter(self, cat: str):
        """Toggle category filter on/off when badge clicked."""
        if ':' not in cat:
            return
        key, value = cat.split(':', 1)
        
        if key in self.category_filter:
            if value in self.category_filter[key]:
                # Remove if already active
                self.category_filter[key].remove(value)
                if not self.category_filter[key]:
                    del self.category_filter[key]
            else:
                # Add to existing key
                self.category_filter[key].append(value)
        else:
            # New key
            self.category_filter[key] = [value]
        
        self._refresh_projects()
    
    def _remove_filter(self, key: str, value: str):
        """Remove a single filter value."""
        if key in self.category_filter:
            self.category_filter[key] = [v for v in self.category_filter[key] if v != value]
            if not self.category_filter[key]:
                del self.category_filter[key]
            self._refresh_projects()
    
    def _clear_filters(self):
        self.category_filter = {}
        self.search_query = ""
        self.search_entry.set_value("")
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
    
    def _import_folder(self):
        path = filedialog.askdirectory(title=t("dialog_import_projects"))
        if not path:
            return
        
        project_indicators = ['.git', 'package.json', 'pyproject.toml', 'Cargo.toml',
                              'go.mod', 'pom.xml', 'build.gradle', '.sln']
        
        projects_found = []
        for item in Path(path).iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                projects_found.append(item)
        
        if not projects_found:
            messagebox.showinfo(t("content_no_projects"), t("msg_no_projects_found"))
            return
        
        class ImportDialog(tk.Toplevel):
            def __init__(self, parent, folders):
                super().__init__(parent)
                self.title(t("dialog_import_projects"))
                self.geometry("500x400")
                self.transient(parent)
                self.grab_set()
                
                self.folders = folders
                self.selected = []
                
                ttk.Label(self, text=t("dialog_select_folders"), style="Title.TLabel").pack(
                    padx=20, pady=10, anchor=tk.W)
                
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
                ttk.Button(btn_frame, text=t("dialog_cancel"), command=self.cancel).pack(side=tk.RIGHT)
                ttk.Button(btn_frame, text=t("dialog_import"), style="Accent.TButton",
                          command=self.ok).pack(side=tk.RIGHT, padx=10)
                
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
                    print(t("msg_failed_import", folder=folder, error=e))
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
            if messagebox.askyesno(t("project_archive"),
                                   t("msg_confirm_archive_project", name=project.name)):
                delete_project(project.id, hard=False)
                self._refresh_all()
    
    def _delete_project(self, project: Project = None):
        project = project or self.selected_project
        if project:
            if messagebox.askyesno(t("project_delete"),
                                   t("msg_confirm_delete_project", name=project.name)):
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
                subprocess.Popen(["open", project.path] if __import__('platform').system() == 'Darwin'
                                 else ["xdg-open", project.path])
            else:
                os.startfile(project.path)
        except Exception as e:
            messagebox.showerror(t("app_title"), t("msg_error_open_project", error=e))
    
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
            messagebox.showerror(t("app_title"), t("msg_error_open_terminal", error=e))
    
    def _open_in_sublime_merge(self, project: Project = None):
        project = project or self.selected_project
        if not project:
            return
        
        merge_path = CONFIG.sublime_merge_path or self._find_sublime_merge()
        if merge_path:
            try:
                subprocess.Popen([merge_path, project.path])
            except Exception as e:
                messagebox.showerror(t("app_title"), t("msg_error_open_merge", error=e))
        else:
            messagebox.showinfo(t("app_title"), t("msg_sublime_not_found"))
    
    def _find_sublime_text(self) -> Optional[str]:
        import platform
        system = platform.system()
        if system == "Darwin":
            paths = ["/Applications/Sublime Text.app/Contents/SharedSupport/bin/subl",
                     "/usr/local/bin/subl"]
        elif system == "Windows":
            paths = [r"C:\Program Files\Sublime Text\subl.exe",
                     r"C:\Program Files (x86)\Sublime Text\subl.exe"]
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
            paths = ["/Applications/Sublime Merge.app/Contents/SharedSupport/bin/smerge",
                     "/usr/local/bin/smerge"]
        elif system == "Windows":
            paths = [r"C:\Program Files\Sublime Merge\smerge.exe"]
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
    
    def _set_language(self, lang: str):
        """Set app language and save to db."""
        self.lang = lang
        set_language(lang)
        set_language_setting(lang)
        # Rebuild UI to apply translations
        self._rebuild_ui()
    
    def _rebuild_ui(self):
        """Rebuild entire UI with new language."""
        # Destroy all widgets
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # Rebuild
        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()
        self._refresh_all()
    
    def _show_preferences(self):
        messagebox.showinfo(t("file_preferences"), t("msg_preferences_soon"))
    
    def _show_shortcuts(self):
        messagebox.showinfo(t("shortcuts_title"), t("shortcuts_content"))
    
    def _show_about(self):
        from config import CONFIG
        messagebox.showinfo(t("about_title"), t("about_content", version=CONFIG.version))
    
    def _show_project_context_menu(self, project: Project, x: int, y: int):
        menu = ContextMenu(self.root, [
            {"label": t("project_open_editor"), "command": lambda: self._open_in_editor(project)},
            {"label": t("project_open_terminal"), "command": lambda: self._open_in_terminal(project)},
            {"label": t("project_open_sublime_merge"), "command": lambda: self._open_in_sublime_merge(project)},
            {"separator": True},
            {"label": t("project_pin"), "command": lambda: self._toggle_pin(project)},
            {"label": t("project_archive"), "command": lambda: self._archive_project(project)},
            {"label": t("project_delete"), "command": lambda: self._delete_project(project)},
            {"separator": True},
            {"label": t("project_edit_categories"), "command": lambda: self._edit_project_categories(project)},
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