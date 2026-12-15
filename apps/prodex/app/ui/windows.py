"""Prodex Main Window - Orchestrates Sidebar + Mainbar."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Optional

from config import CONFIG
from app.db import (
    get_all_categories, get_category_keys, get_category_values,
    get_projects, get_project_by_path,
    create_project, update_project, delete_project, record_open,
    update_project_categories, apply_bulk_categories,
    get_stats, get_language_setting, set_language_setting,
    get_setting, set_setting, Project
)
from app.i18n import set_language, t
from app.ui.theme import setup_theme, get_colors, Spacing
from app.ui.sidebar import Sidebar
from app.ui.mainbar import Mainbar
from app.ui.widgets import (
    CategoryInput, ProjectDialog, CategoryDialog, ContextMenu, ToolTip,
    BulkCategoryDialog
)

# Grid column options offered in View > Grid
GRID_COLUMN_OPTIONS = (3, 4, 6, 8)

# Widgets that must never take the focus away from the search entry:
# a native menu (the menubar, a context menu) and the scrollbars - clicking
# them is not a "click somewhere else".
CLICK_IGNORE_CLASSES = ("Menu", "TScrollbar", "Scrollbar")


def shortcut_mod() -> tuple[str, str]:
    """Return (Tk event modifier, display label) for the primary shortcut key.

    macOS uses Command, every other platform uses Control.
    """
    import platform
    if platform.system() == "Darwin":
        return "Command", "Cmd"
    return "Control", "Ctrl"


def scan_git_child_folders(root: str) -> list[Path]:
    """Immediate child folders of *root* that contain a ``.git`` directory.

    ``.git`` is normally a directory; in submodules/worktrees it is a file, so
    ``exists()`` accepts both. The root itself is never returned.
    """
    root_path = Path(root)
    if not root_path.is_dir():
        return []

    found: list[Path] = []
    for child in sorted(root_path.iterdir()):
        if child.is_dir() and (child / ".git").exists():
            found.append(child)
    return found


class ProdexApp:
    """Main Prodex application window."""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        
        # Load language + theme from db
        self.lang = get_language_setting()
        set_language(self.lang)
        self.theme = get_setting("theme", "system")
        
        self.root.title(t("app_title"))
        self.root.geometry(f"{CONFIG.window_width}x{CONFIG.window_height}")
        self.root.minsize(CONFIG.window_min_width, CONFIG.window_min_height)
        
        # Set window icon from logo.png
        self._set_window_icon()
        
        self._center_window()
        
        # State
        self.search_query = ""
        self.category_filter: dict = {}
        self.projects: list[Project] = []
        self.selected_project: Optional[Project] = None
        self.view_mode: str = get_setting("view_mode", "list") or "list"
        self.grid_columns: int = int(get_setting("grid_columns", "3") or 3)
        
        # Menu radiobutton state (shared variables drive the radio indicators)
        self._view_mode_var = tk.StringVar(value=self.view_mode)
        self._grid_cols_var = tk.StringVar(value=str(self.grid_columns))
        self._theme_var = tk.StringVar(value=self.theme)
        self._lang_var = tk.StringVar(value=self.lang)
        
        # Setup theme
        self.style = setup_theme(root, self.theme)
        self.colors = get_colors(self.style)
        
        # Build UI
        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()
        self._bind_click_outside()
        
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

    def _set_window_icon(self):
        """Set application window icon from logo.png."""
        try:
            # Path to logo.png relative to this file
            logo_path = Path(__file__).parent.parent / "assets" / "logo.png"
            if logo_path.exists():
                # Load icon at multiple sizes for better display
                # Tkinter's iconphoto accepts multiple PhotoImage objects
                icon = tk.PhotoImage(file=str(logo_path))
                self.root.iconphoto(True, icon)
                # Keep reference to prevent garbage collection
                self._icon_ref = icon
        except Exception:
            # Silently ignore icon loading errors (e.g., missing file, unsupported format)
            pass
    
    def _build_menu(self):
        """Build application menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        _, mod = shortcut_mod()
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_file"), menu=file_menu)
        file_menu.add_command(label=t("file_import_folder"), accelerator=f"{mod}+N",
                             command=self._import_folder)
        file_menu.add_command(label=t("file_bulk_import_folder"),
                             command=self._bulk_import_folder)
        file_menu.add_separator()
        file_menu.add_command(label=t("file_manage_categories"), command=self._manage_categories)
        file_menu.add_separator()
        file_menu.add_command(label=t("file_preferences"), accelerator=f"{mod}+,",
                             command=self._show_preferences)
        file_menu.add_separator()
        file_menu.add_command(label=t("file_quit"), accelerator=f"{mod}+Q", command=self.root.quit)
        
        # Edit menu
        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_edit"), menu=edit_menu)
        edit_menu.add_command(label=t("edit_search"), accelerator=f"{mod}+F", command=self._focus_search)
        edit_menu.add_command(label=t("edit_clear_filters"), accelerator=f"{mod}+Shift+F",
                             command=self._clear_filters)
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_view"), menu=view_menu)
        view_menu.add_command(label=t("view_toggle_sidebar"), accelerator=f"{mod}+\\",
                             command=self._toggle_sidebar)
        view_menu.add_separator()
        view_menu.add_radiobutton(label=t("view_list_view"),
                                  variable=self._view_mode_var, value="list",
                                  command=lambda: self._set_view_mode("list"))
        view_menu.add_radiobutton(label=t("view_grid_view"),
                                  variable=self._view_mode_var, value="grid",
                                  command=lambda: self._set_view_mode("grid"))
        
        # Grid > columns submenu
        grid_menu = tk.Menu(view_menu, tearoff=0)
        view_menu.add_cascade(label=t("view_grid_columns"), menu=grid_menu)
        for cols in GRID_COLUMN_OPTIONS:
            grid_menu.add_radiobutton(label=t(f"view_grid_{cols}"),
                                      variable=self._grid_cols_var, value=str(cols),
                                      command=lambda c=cols: self._set_grid_columns(c))
        
        view_menu.add_separator()
        view_menu.add_radiobutton(label=t("view_light_mode"), variable=self._theme_var,
                                  value="light", command=lambda: self._set_theme("light"))
        view_menu.add_radiobutton(label=t("view_dark_mode"), variable=self._theme_var,
                                  value="dark", command=lambda: self._set_theme("dark"))
        view_menu.add_radiobutton(label=t("view_system"), variable=self._theme_var,
                                  value="system", command=lambda: self._set_theme("system"))
        
        # Project menu
        proj_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_project"), menu=proj_menu)

        self._proj_menu = proj_menu  # Store reference for dynamic updates

        proj_menu.add_command(label=t("project_edit"),
                             command=self._edit_project_from_menu)
        # Bulk category edit - enabled as soon as cards are checked
        proj_menu.add_command(label=t("project_bulk_edit_categories", count=0),
                              command=self._bulk_edit_categories_from_menu)
        self._bulk_edit_index = 1   # the entry right after "Edit Project..."
        proj_menu.add_separator()
        proj_menu.add_command(label=t("project_open_sublime_text"), accelerator=f"{mod}+O",
                             command=self._open_in_sublime_text)
        proj_menu.add_command(label=t("project_open_sublime_merge"),
                             command=self._open_in_sublime_merge)
        proj_menu.add_command(label=t("project_open_terminal"), accelerator=f"{mod}+T",
                             command=self._open_in_terminal)
        proj_menu.add_separator()
        proj_menu.add_command(label=t("project_pin"), accelerator=f"{mod}+P", command=self._toggle_pin)
        proj_menu.add_command(label=t("project_archive"), accelerator=f"{mod}+Delete",
                             command=self._archive_project)
        proj_menu.add_command(label=t("project_delete"), command=self._delete_project)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label=t("menu_help"), menu=help_menu)
        
        # Language submenu
        lang_menu = tk.Menu(help_menu, tearoff=0)
        help_menu.add_cascade(label=t("help_language"), menu=lang_menu)
        lang_menu.add_radiobutton(label=t("help_language_english"),
                                 variable=self._lang_var, value="en",
                                 command=lambda: self._set_language("en"))
        lang_menu.add_radiobutton(label=t("help_language_indonesian"),
                                 variable=self._lang_var, value="id",
                                 command=lambda: self._set_language("id"))
        
        help_menu.add_separator()
        help_menu.add_command(label=t("help_shortcuts"), command=self._show_shortcuts)
        help_menu.add_command(label=t("help_about"), command=self._show_about)
    
    def _build_layout(self):
        """Build main window layout with sidebar + mainbar."""
        # Main paned window
        self.paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True)
        
        # ==== SIDEBAR ====
        self.sidebar_frame = ttk.Frame(self.paned, width=CONFIG.sidebar_width)
        self.paned.add(self.sidebar_frame, weight=0)
        self.sidebar_frame.pack_propagate(False)
        
        self.sidebar = Sidebar(
            self.sidebar_frame,
            on_search_change=self._on_search_change,
            on_category_toggle=self._on_category_toggle,
            on_filter_remove=self._on_filter_remove,
            on_clear_filters=self._on_clear_filters,
            on_clear_selection=self._clear_selection,
            on_view_change=self._set_view_mode,
            view_mode=self.view_mode
        )
        
        # ==== MAINBAR ====
        self.mainbar_frame = ttk.Frame(self.paned)
        self.paned.add(self.mainbar_frame, weight=1)
        
        self.mainbar = Mainbar(
            self.mainbar_frame,
            on_project_click=self._on_project_click,
            on_project_context_menu=self._show_project_context_menu,
            on_project_open=self._on_project_open,
            on_selection_change=self._on_selection_change,
            on_view_change=self._on_view_mode_change,
            view_mode=self.view_mode,
            grid_columns=self.grid_columns
        )
        
        # ==== Status Bar ====
        self.status_bar = ttk.Frame(self.root, height=28)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar.pack_propagate(False)
        self._build_status_bar()
    
    def _build_status_bar(self):
        """Build status bar."""
        self.status_label = ttk.Label(self.status_bar, text=t("status_ready"),
                                     style="Caption.TLabel")
        self.status_label.pack(side=tk.LEFT, padx=Spacing.s4)
        
        self.stats_label = ttk.Label(self.status_bar, text="", style="Caption.TLabel")
        self.stats_label.pack(side=tk.RIGHT, padx=Spacing.s4)
    
    def _bind_shortcuts(self):
        """Bind keyboard shortcuts."""
        mod, _ = shortcut_mod()
        
        self.root.bind(f"<{mod}-n>", lambda e: self._run(self._import_folder))
        self.root.bind(f"<{mod}-f>", lambda e: self._run(self._focus_search))
        self.root.bind(f"<{mod}-o>", lambda e: self._run(self._open_in_sublime_text))
        self.root.bind(f"<{mod}-t>", lambda e: self._run(self._open_in_terminal))
        self.root.bind(f"<{mod}-p>", lambda e: self._run(self._toggle_pin))
        self.root.bind(f"<{mod}-Shift-F>", lambda e: self._run(self._clear_filters))
        self.root.bind(f"<{mod}-backslash>", lambda e: self._run(self._toggle_sidebar))
        self.root.bind(f"<{mod}-comma>", lambda e: self._run(self._show_preferences))
        self.root.bind(f"<{mod}-q>", lambda e: self._run(self.root.quit))
        self.root.bind(f"<{mod}-Delete>", lambda e: self._run(self._archive_project))
        self.root.bind("<Escape>", lambda e: self._run(self._clear_selection))
        
        self.root.bind("<Up>", lambda e: self._run(lambda: self._navigate_projects(-1)))
        self.root.bind("<Down>", lambda e: self._run(lambda: self._navigate_projects(1)))
        self.root.bind("<Return>", lambda e: self._run(self._activate_selected))
    
    def _bind_click_outside(self):
        """Blur the search entry when the click lands outside of it.

        Tk only moves the keyboard focus when the clicked widget can take
        it - a click on a label, a frame or the canvas leaves the focus in
        the entry, so typing still goes into the search box. The web
        behaviour is to blur it.
        """
        self.root.bind_all("<Button-1>", self._on_click_outside, add="+")

    def _on_click_outside(self, event):
        """Move the focus away from the search entry (web-style blur).

        Only the search box is handled: the dialogs already keep their
        focus (Tk does not move it either), and a global blur would take
        the focus out of their inputs.
        """
        widget = event.widget
        if not isinstance(widget, tk.Widget):
            return
        try:
            if widget.winfo_class() in CLICK_IGNORE_CLASSES:
                return
            entry = self.sidebar.search_entry
            focused = self.root.focus_get()
            if focused is not entry:
                # Nothing to blur - and a widget that already took the focus
                # (a button) does not need our help.
                return
            if widget is entry or str(widget).startswith(str(entry)):
                return
            # The clicked widget takes the focus, the search entry gets its
            # <FocusOut> and blurs.
            widget.focus_set()
        except tk.TclError:
            # The widget vanished between the click and this callback.
            pass

    @staticmethod
    def _run(action):
        """Run a shortcut action and swallow the key event."""
        action()
        return "break"
    
    # ==================== Data Loading ====================
    
    def _refresh_all(self):
        """Refresh all data from database."""
        self._refresh_projects()
    
    def _refresh_projects(self):
        """Refresh project list in mainbar."""
        self.projects = get_projects(
            category_filter=self.category_filter,
            search=self.search_query,
            include_archived=False,
            limit=500
        )
        
        self.mainbar.refresh(self.projects)
        self.sidebar.refresh_categories()
        self.sidebar.set_filters(self.category_filter)
        self._update_status()
    
    def _update_status(self):
        """Update status bar."""
        stats = get_stats()
        self.stats_label.configure(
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
        if query == self.search_query:
            # the same query - the cards are already filtered that way, so
            # there is no need to rebuild them
            return
        self.search_query = query
        self._refresh_projects()
    
    def _on_category_toggle(self, cat: str):
        """Toggle category filter when badge clicked."""
        if ':' not in cat:
            return
        key, value = cat.split(':', 1)
        
        if key in self.category_filter:
            if value in self.category_filter[key]:
                self.category_filter[key].remove(value)
                if not self.category_filter[key]:
                    del self.category_filter[key]
            else:
                self.category_filter[key].append(value)
        else:
            self.category_filter[key] = [value]
        
        self._refresh_projects()
    
    def _on_filter_remove(self, key: str, value: str):
        """Remove a single filter value."""
        if key in self.category_filter:
            self.category_filter[key] = [v for v in self.category_filter[key] if v != value]
            if not self.category_filter[key]:
                del self.category_filter[key]
            self._refresh_projects()
    
    def _on_clear_filters(self):
        self.category_filter = {}
        self.search_query = ""
        self.sidebar.clear_search()
        self._refresh_projects()
    
    def _clear_filters(self):
        self._on_clear_filters()
    
    def _focus_search(self):
        self.sidebar.focus_search()
    
    def _clear_selection(self):
        self.selected_project = None
        self.mainbar.clear_selection()

    def _navigate_projects(self, direction: int):
        if not self.projects:
            return
        if self.selected_project:
            idx = next((i for i, p in enumerate(self.projects) if p.id == self.selected_project.id), -1)
            idx = max(0, min(len(self.projects) - 1, idx + direction))
        else:
            idx = 0 if direction > 0 else len(self.projects) - 1
        self.mainbar.focus_project(self.projects[idx])
    
    def _activate_selected(self):
        if self.selected_project:
            self._open_in_sublime_text(self.selected_project)
    
    def _on_project_click(self, project: Project):
        # The card body click focuses the project (the menu / shortcuts act on
        # it). The bulk selection is the checkbox.
        self.selected_project = project

    def _on_selection_change(self, projects: list[Project]):
        """The card checkboxes changed - keep the menu and the sidebar in sync."""
        self.sidebar.set_selected_count(len(projects))
        self._update_project_menu()

    def _update_project_menu(self):
        """Enable / label the bulk entry from the current checkbox selection."""
        if not getattr(self, "_proj_menu", None):
            return
        count = self.mainbar.get_selected_count()
        self._proj_menu.entryconfig(
            self._bulk_edit_index,
            label=t("project_bulk_edit_categories", count=count),
            state=tk.NORMAL if count else tk.DISABLED)

    def _bulk_edit_categories_from_menu(self):
        """Bulk edit the categories of every checked card."""
        selected = self.mainbar.get_selected_projects()
        if selected:
            self._bulk_edit_categories(selected)
    
    def _edit_project_from_menu(self):
        """Edit the currently selected project from the Project menu."""
        self._edit_project_categories(self.selected_project)
    
    def _on_project_open(self, project: Project):
        """Open a project from its card action button."""
        self._open_in_sublime_text(project)
    
    def _on_view_mode_change(self, mode: str):
        """Persist mainbar view mode so it survives UI rebuilds."""
        self.view_mode = mode
        self._view_mode_var.set(mode)
        set_setting("view_mode", mode)
        self.sidebar.set_view_mode(mode)
    
    def _set_view_mode(self, mode: str):
        """Switch between list and grid view (sidebar toggle / View menu)."""
        self.view_mode = mode
        self._view_mode_var.set(mode)
        set_setting("view_mode", mode)
        self.sidebar.set_view_mode(mode)
        self.mainbar.set_view_mode(mode)
    
    def _set_grid_columns(self, columns: int):
        """Set the number of grid columns (View > Grid)."""
        self.grid_columns = int(columns)
        self._grid_cols_var.set(str(self.grid_columns))
        set_setting("grid_columns", str(self.grid_columns))
        self.mainbar.set_grid_columns(self.grid_columns)
    
    # ==================== Actions ====================
    
    def _import_folder(self):
        """Pick a folder → that folder IS the project. No subfolder scanning."""
        path = filedialog.askdirectory(title=t("dialog_import_projects"))
        if not path:
            return
        
        folder = Path(path)
        try:
            create_project(name=folder.name, path=str(folder))
        except Exception as e:
            # Likely duplicate path (UNIQUE constraint) - silently ignore
            print(t("msg_failed_import", folder=folder, error=e))
            return
        self._refresh_all()

    def _bulk_import_folder(self):
        """Pick a root folder, then add every child folder that has .git.

        One transaction per project, so a duplicate path skips that folder
        instead of aborting the whole batch (UNIQUE constraint on path).
        """
        root_dir = filedialog.askdirectory(title=t("dialog_select_root_folder"))
        if not root_dir:
            return

        folders = scan_git_child_folders(root_dir)
        if not folders:
            messagebox.showinfo(t("app_title"),
                                t("msg_bulk_import_none", folder=root_dir))
            return

        added = 0
        skipped = 0
        imported_projects = []
        for folder in folders:
            try:
                p = create_project(name=folder.name, path=str(folder))
                added += 1
                imported_projects.append(p)
            except sqlite3.IntegrityError:
                skipped += 1        # path already in the db
                # Keep the existing project in the batch: a repeated import
                # must still open the bulk category editor.
                existing = get_project_by_path(str(folder))
                if existing:
                    imported_projects.append(existing)
            except Exception as e:
                print(t("msg_failed_import", folder=folder, error=e))
        self._refresh_all()

        # Batch summary (added / already known)
        messagebox.showinfo(
            t("app_title"),
            t("msg_bulk_import_done", total=len(folders), folder=root_dir,
              added=added, skipped=skipped))

        # After bulk import, auto-select the imported projects and open the
        # bulk category editor - also when every folder was already known.
        if imported_projects:
            self.mainbar.selected_projects = {p.id for p in imported_projects}
            self.mainbar._update_highlight()
            self._on_selection_change(self.mainbar.get_selected_projects())
            self._bulk_edit_categories(imported_projects)

    def _manage_categories(self):
        all_cats = get_all_categories()
        dialog = CategoryDialog(self.root, all_cats)
        self.root.wait_window(dialog)
        self._refresh_all()
    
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
    
    def _open_in_sublime_text(self, project: Project = None):
        """Open project in Sublime Text. First tries to find *.sublime-project file."""
        project = project or self.selected_project
        if not project:
            return
        
        record_open(project.id)
        
        # Look for *.sublime-project file first
        project_path = Path(project.path)
        sublime_project_files = list(project_path.glob("*.sublime-project"))
        target = sublime_project_files[0] if sublime_project_files else project_path
        
        editor_path = CONFIG.sublime_text_path or self._find_sublime_text()
        if editor_path:
            try:
                subprocess.Popen([editor_path, str(target)])
                return
            except Exception:
                pass
        
        # Fallback to VS Code
        try:
            subprocess.Popen(["code", str(target)])
            return
        except Exception:
            pass
        
        # Fallback to system default
        try:
            if os.name == 'posix':
                subprocess.Popen(["open", str(target)] if __import__('platform').system() == 'Darwin'
                                 else ["xdg-open", str(target)])
            else:
                os.startfile(str(target))
        except Exception as e:
            messagebox.showerror(t("app_title"), t("msg_error_open_project", error=e))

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
    
    def _open_in_terminal(self, project: Project = None):
        """Open the project folder in a terminal (advertised as Ctrl/Cmd+T)."""
        project = project or self.selected_project
        if not project:
            return

        record_open(project.id)

        import platform
        system = platform.system()
        try:
            if system == "Darwin":
                subprocess.Popen(["open", "-a", "Terminal", project.path])
                return
            if system == "Windows":
                subprocess.Popen(["cmd", "/c", "start", "cmd", "/k",
                                  f"cd /d {project.path}"])
                return
            # Linux: the first terminal emulator found opens in the cwd
            for term in ("x-terminal-emulator", "gnome-terminal", "konsole",
                         "xfce4-terminal", "xterm", "alacritty", "kitty"):
                exe = shutil.which(term)
                if exe:
                    subprocess.Popen([exe], cwd=project.path)
                    return
        except Exception as e:
            messagebox.showerror(t("app_title"),
                                 t("msg_error_open_terminal", error=e))
            return
        messagebox.showerror(t("app_title"),
                             t("msg_error_open_terminal",
                               error="no terminal emulator found"))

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
        if self.sidebar_frame.winfo_viewable():
            self.paned.forget(self.sidebar_frame)
        else:
            self.paned.insert(0, self.sidebar_frame, weight=0)
    
    def _set_theme(self, theme: str):
        from app.ui.theme import apply_theme
        self.theme = theme
        self._theme_var.set(theme)
        self.style = apply_theme(self.root, theme)
        self.colors = get_colors(self.style)
        self._refresh_all()
    
    def _set_language(self, lang: str):
        """Set app language and save to db."""
        self.lang = lang
        self._lang_var.set(lang)
        set_language(lang)
        set_language_setting(lang)
        self._rebuild_ui()
    
    def _rebuild_ui(self):
        """Rebuild entire UI with new language - search, filters, the focused
        project and the checked cards survive the rebuild."""
        selected_ids = set(self.mainbar.selected_projects)
        focused = self.mainbar.focused_project

        for widget in self.root.winfo_children():
            widget.destroy()

        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()

        # restore the state the old widgets held
        self.mainbar.selected_projects = selected_ids
        self._refresh_all()
        if self.search_query:
            self.sidebar.search_entry.set_value(self.search_query)
        if focused is not None:
            match = next((p for p in self.mainbar.projects if p.id == focused.id), None)
            if match:
                self.mainbar.focus_project(match)
        self._on_selection_change(self.mainbar.get_selected_projects())
    
    def _show_preferences(self):
        messagebox.showinfo(t("file_preferences"), t("msg_preferences_soon"))
    
    def _show_shortcuts(self):
        messagebox.showinfo(t("shortcuts_title"), t("shortcuts_content"))
    
    def _show_about(self):
        messagebox.showinfo(t("about_title"), t("about_content", version=CONFIG.version))
    
    def _show_project_context_menu(self, project: Project, x: int, y: int):
        """Right-click menu of a project card.

        "Edit Project..." is always the first entry. When more than one card
        is checked, the bulk entries act on every checked project.
        """
        selected = self.mainbar.get_selected_projects()
        is_multi = len(selected) > 1

        items = [{"label": t("project_edit"),
                  "command": lambda: self._edit_project_categories(project)}]

        if is_multi:
            items.append({"label": t("project_bulk_edit_categories", count=len(selected)),
                          "command": lambda: self._bulk_edit_categories(selected)})

        items.append({"separator": True})
        items.extend([
            {"label": t("project_open_sublime_text"),
             "command": lambda: self._open_in_sublime_text(project)},
            {"label": t("project_open_sublime_merge"),
             "command": lambda: self._open_in_sublime_merge(project)},
            {"separator": True},
        ])

        if is_multi:
            # Pin / archive / delete apply to every checked project
            items.extend([
                {"label": t("project_pin"), "command": lambda: self._bulk_toggle_pin(selected)},
                {"label": t("project_archive"), "command": lambda: self._bulk_archive(selected)},
                {"label": t("project_delete"), "command": lambda: self._bulk_delete(selected)},
            ])
        else:
            items.extend([
                {"label": t("project_pin"), "command": lambda: self._toggle_pin(project)},
                {"label": t("project_archive"), "command": lambda: self._archive_project(project)},
                {"label": t("project_delete"), "command": lambda: self._delete_project(project)},
            ])

        menu = ContextMenu(self.root, items)
        menu.show(x, y)
    
    def _edit_project_categories(self, project: Project):
        all_keys = get_category_keys()
        all_values = {}
        for key in all_keys:
            all_values[key] = get_category_values(key)
        
        dialog = ProjectDialog(self.root, project=project, all_keys=all_keys, all_values=all_values)
        self.root.wait_window(dialog)
        if dialog.result:
            # The dialog edits the whole project, not just its categories
            try:
                update_project(
                    project.id,
                    name=dialog.result["name"],
                    path=dialog.result["path"],
                    description=dialog.result["description"],
                )
            except sqlite3.IntegrityError:
                # UNIQUE constraint on projects.path - the rename failed, so
                # the categories must not be rewritten either
                messagebox.showerror(t("app_title"),
                                     t("msg_error_duplicate_path"))
                return
            update_project_categories(project.id, dialog.result["categories"])
            self._refresh_all()

    def _bulk_edit_categories(self, projects: list[Project]):
        """Bulk edit categories for multiple selected projects.

        The dialog lists the categories every selected project has in
        common. The checked ones are added to all of them, the unchecked
        shared ones are removed from all of them - the categories a project
        already has on its own are never touched.
        """
        all_keys = get_category_keys()
        all_values = {}
        for key in all_keys:
            all_values[key] = get_category_values(key)

        # The categories shared by every selected project.
        common = set.intersection(*(set(p.categories) for p in projects)) if projects else set()

        dialog = BulkCategoryDialog(self.root, sorted(common), all_keys,
                                     all_values, count=len(projects))
        self.root.wait_window(dialog)
        if dialog.result is None:
            return
        checked = set(dialog.result)
        # A shared category that is not checked anymore is removed everywhere,
        # a checked one is applied to every project.
        to_remove = common - checked
        apply_bulk_categories([p.id for p in projects],
                              sorted(checked), sorted(to_remove))
        self._refresh_all()

    def _bulk_toggle_pin(self, projects: list[Project]):
        for p in projects:
            update_project(p.id, is_pinned=not p.is_pinned)
        self._refresh_all()

    def _bulk_archive(self, projects: list[Project]):
        if messagebox.askyesno(t("app_title"), 
                               t("msg_confirm_archive_project", name=f"{len(projects)} projects")):
            for p in projects:
                update_project(p.id, is_archived=True)
            self._refresh_all()

    def _bulk_delete(self, projects: list[Project]):
        if messagebox.askyesno(t("app_title"),
                               t("msg_confirm_delete_project", name=f"{len(projects)} projects")):
            for p in projects:
                delete_project(p.id, hard=True)
            self._refresh_all()


def main():
    """Application entry point."""
    # Set className for WM_CLASS so Xfce docklike plugin can match .desktop file
    # Tkinter automatically capitalizes the first letter (e.g., "prodex" -> "Prodex")
    root = tk.Tk(className="prodex")
    try:
        root.attributes("-zoomed", True)  # Linux (some WMs)
    except tk.TclError:
        try:
            root.state("zoomed")  # Windows
        except tk.TclError:
            pass  # Fallback: use default size
    app = ProdexApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()