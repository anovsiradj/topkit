"""Tests for app.ui.windows - Main application window."""

from __future__ import annotations
import sys
import os
import time
import unittest
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.windows import ProdexApp, main, shortcut_mod
from app.ui.theme import setup_theme
from app.ui.widgets import CategoryInput
from app.db import Project, get_conn, create_project, add_category, get_project
from app.i18n import set_language
from app.tests import tolerant_grab


class TestProdexApp(unittest.TestCase):
    """Test ProdexApp main window."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        # Clean db for fresh state
        from app.db import get_conn
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_instantiation(self):
        app = ProdexApp(self.root)
        self.assertIsInstance(app, ProdexApp)
        self.assertEqual(app.root.title(), "Prodex")
        
        # Check geometry - need to update first
        self.root.update_idletasks()
        geom = self.root.geometry()
        self.assertIn("x", geom)
        
        # Check minimum size (after update)
        self.assertGreaterEqual(self.root.winfo_width(), 800)
        self.assertGreaterEqual(self.root.winfo_height(), 600)

    def test_initial_state(self):
        app = ProdexApp(self.root)
        self.assertEqual(app.search_query, "")
        self.assertEqual(app.projects, [])
        self.assertIsNone(app.selected_project)
        self.assertEqual(app.category_filter, {})

    def test_center_window(self):
        app = ProdexApp(self.root)
        # Window should be centered (hard to test precisely)
        self.assertTrue(app.root.winfo_x() >= 0)
        self.assertTrue(app.root.winfo_y() >= 0)


class TestAppShortcuts(unittest.TestCase):
    """Test keyboard shortcuts binding."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_shortcuts_bound(self):
        app = ProdexApp(self.root)
        # Check that shortcuts are bound
        # This is a basic check - actual key events hard to test
        bindings = self.root.bind()
        # Check for some key bindings
        self.assertTrue(len(bindings) > 0)


class TestAdvertisedShortcuts(unittest.TestCase):
    """REGRESSION: menu accelerators were advertised but never bound."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        self.app = ProdexApp(self.root)

    def tearDown(self):
        self.root.destroy()

    def _accelerators(self):
        """Every accelerator shown in the menu bar."""
        found = []

        def walk(menu):
            for index in range(menu.index("end") + 1):
                kind = menu.type(index)
                if kind == "separator":
                    continue
                if kind == "cascade":
                    walk(menu.nametowidget(menu.entrycget(index, "menu")))
                    continue
                try:
                    accelerator = str(menu.entrycget(index, "accelerator"))
                except tk.TclError:
                    continue
                if accelerator:
                    found.append(accelerator)

        walk(self.root.nametowidget(self.root.cget("menu")))
        return found

    @staticmethod
    def _to_sequence(accelerator: str) -> str:
        """Translate a menu accelerator into a Tk event sequence."""
        parts = accelerator.split("+")
        tk_mod = {"Cmd": "Command", "Ctrl": "Control"}[parts[0]]
        key = {"\\": "backslash", ",": "comma"}.get(parts[-1], parts[-1])
        return "<" + "-".join([tk_mod] + parts[1:-1] + [key]) + ">"

    def test_accelerators_use_the_platform_modifier(self):
        _, label = shortcut_mod()
        accelerators = self._accelerators()
        self.assertTrue(accelerators)
        for accelerator in accelerators:
            self.assertTrue(accelerator.startswith(label + "+"), accelerator)

    def test_every_advertised_accelerator_is_bound(self):
        bound = {seq.replace("-Key-", "-").lower() for seq in self.root.bind()}
        for accelerator in self._accelerators():
            sequence = self._to_sequence(accelerator).lower()
            self.assertIn(sequence, bound,
                          f"{accelerator} is advertised but not bound")

    def test_new_shortcuts_invoke_their_actions(self):
        self.root.deiconify()
        self.root.geometry("600x400+40+40")
        self.root.update()
        self.root.focus_force()

        mod, _ = shortcut_mod()
        called = []
        self.app._import_folder = lambda: called.append("import")
        self.app._show_preferences = lambda: called.append("preferences")
        self.app._archive_project = lambda: called.append("archive")

        for sequence in (f"<{mod}-n>", f"<{mod}-comma>", f"<{mod}-Delete>"):
            self.root.event_generate(sequence)
            self.root.update()

        self.assertEqual(called, ["import", "preferences", "archive"])


class TestAppRefresh(unittest.TestCase):
    """Test data refresh methods."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        
        # Clean database
        from app.db import get_conn
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_refresh_all(self):
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        
        # Should not crash
        app._refresh_all()
        self.assertIsInstance(app.projects, list)
        self.assertIsInstance(app.category_filter, dict)

    def test_refresh_projects(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project
        import tempfile
        
        app = ProdexApp(self.root)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            create_project('Test', tmpdir)
            app._refresh_projects()
            
            # Should have at least one project
            self.assertGreaterEqual(len(app.projects), 1)

    def test_refresh_categories(self):
        app = ProdexApp(self.root)
        app.sidebar.refresh_categories()
        # Should not crash


class TestBulkSelection(unittest.TestCase):
    """The bulk selection round trip: check a card -> the sidebar shows it
    -> Clear removes it again."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self.app = ProdexApp(self.root)
        create_project("alpha", "/tmp/prodex-bulk/alpha")
        self.app._refresh_all()

    def tearDown(self):
        self.root.destroy()

    def test_checking_a_card_shows_the_count_in_the_sidebar(self):
        self.app.mainbar._on_project_checked(self.app.projects[0], True)
        self.assertEqual(self.app.sidebar.selected_count, 1)
        self.assertIsNotNone(self.app.sidebar.selection_frame)

    def test_the_clear_button_clears_the_checked_cards(self):
        self.app.mainbar._on_project_checked(self.app.projects[0], True)
        self.app.sidebar._on_clear_selection_clicked()
        self.assertEqual(self.app.mainbar.get_selected_count(), 0)
        self.assertEqual(self.app.sidebar.selected_count, 0)
        self.assertIsNone(self.app.sidebar.selection_frame)


class TestBulkCategoryEdit(unittest.TestCase):
    """The bulk category editor.

    The dialog lists the categories shared by every selected project. The
    checked ones are added to all of them, the unchecked shared ones are
    removed - the categories a single project has are never overridden.
    """

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self.app = ProdexApp(self.root)
        self.alpha = create_project("alpha", "/tmp/prodex-bulk/alpha")
        self.beta = create_project("beta", "/tmp/prodex-bulk/beta")
        add_category(self.alpha.id, "language", "python")
        add_category(self.alpha.id, "framework", "django")
        add_category(self.beta.id, "language", "python")
        add_category(self.beta.id, "language", "rust")
        self.app._refresh_all()

    def tearDown(self):
        self.root.destroy()

    def _edit(self, result):
        """Run the bulk edit with a mocked dialog that returns *result*."""
        projects = [get_project(self.alpha.id), get_project(self.beta.id)]
        with patch("app.ui.windows.BulkCategoryDialog") as dialog:
            dialog.return_value.result = result
            self.app.root.wait_window = lambda w: None
            self.app._bulk_edit_categories(projects)
        return dialog

    def _categories(self, project_id):
        return sorted(get_project(project_id).categories)

    def test_only_the_shared_categories_are_listed(self):
        dialog = self._edit(["language:python"])
        listed = dialog.call_args.args[1]
        self.assertEqual(listed, ["language:python"])

    def test_checked_categories_are_added_to_every_project(self):
        self._edit(["language:python", "framework:django"])
        self.assertEqual(self._categories(self.alpha.id),
                         ["framework:django", "language:python"])
        self.assertEqual(self._categories(self.beta.id),
                         ["framework:django", "language:python", "language:rust"])

    def test_the_own_categories_of_a_project_are_not_overridden(self):
        """framework:django belongs to alpha only - beta keeps language:rust."""
        self._edit(["language:python"])
        self.assertEqual(self._categories(self.alpha.id),
                         ["framework:django", "language:python"])
        self.assertEqual(self._categories(self.beta.id),
                         ["language:python", "language:rust"])

    def test_an_unchecked_shared_category_is_removed_from_every_project(self):
        self._edit([])
        self.assertEqual(self._categories(self.alpha.id), ["framework:django"])
        self.assertEqual(self._categories(self.beta.id), ["language:rust"])

    def test_cancelling_changes_nothing(self):
        self._edit(None)
        self.assertEqual(self._categories(self.alpha.id),
                         ["framework:django", "language:python"])
        self.assertEqual(self._categories(self.beta.id),
                         ["language:python", "language:rust"])


class TestClickOutsideBlur(unittest.TestCase):
    """Clicking outside the search box blurs it (web-style).

    Tk only moves the keyboard focus when the clicked widget can take it -
    a click on a label, a frame or the canvas leaves the focus in the entry.
    """

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self.app = ProdexApp(self.root)
        self.entry = self.app.sidebar.search_entry
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    class _Event:
        """A click event on *widget*."""

        def __init__(self, widget):
            self.widget = widget

    def _search_has_the_focus(self):
        """Pretend the search entry holds the keyboard focus."""
        return patch.object(self.root, "focus_get", return_value=self.entry)

    def test_the_click_binding_is_registered(self):
        self.assertTrue(self.root.bind_all("<Button-1>"))

    def test_a_click_on_a_neutral_widget_blurs_the_search(self):
        label = ttk.Label(self.root, text="neutral")
        with self._search_has_the_focus(), \
                patch.object(label, "focus_set") as focus_set:
            self.app._on_click_outside(self._Event(label))
        focus_set.assert_called_once()

    def test_a_click_on_the_search_keeps_the_focus(self):
        with self._search_has_the_focus(), \
                patch.object(self.entry, "focus_set") as focus_set:
            self.app._on_click_outside(self._Event(self.entry))
        focus_set.assert_not_called()

    def test_a_click_on_a_menu_keeps_the_focus(self):
        """The menubar and the context menu are not a 'click somewhere else'."""
        menu = tk.Menu(self.root)
        with self._search_has_the_focus(), \
                patch.object(menu, "focus_set") as focus_set:
            self.app._on_click_outside(self._Event(menu))
        focus_set.assert_not_called()

    def test_a_click_on_a_scrollbar_keeps_the_focus(self):
        scrollbar = ttk.Scrollbar(self.root)
        with self._search_has_the_focus(), \
                patch.object(scrollbar, "focus_set") as focus_set:
            self.app._on_click_outside(self._Event(scrollbar))
        focus_set.assert_not_called()

    def test_a_click_elsewhere_does_not_touch_a_focused_input(self):
        """Only the search entry is blurred - a dialog input keeps its focus."""
        entry = ttk.Entry(self.root)
        label = ttk.Label(self.root, text="neutral")
        with patch.object(self.root, "focus_get", return_value=entry), \
                patch.object(entry, "focus_set") as focus_set:
            self.app._on_click_outside(self._Event(label))
        focus_set.assert_not_called()

    def test_a_real_click_on_a_neutral_widget_blurs_the_search(self):
        """The integration check: Tk really moves the focus."""
        self.root.deiconify()
        self.root.update()
        label = ttk.Label(self.root, text="neutral")
        label.pack()
        self.root.update()
        try:
            self.root.focus_force()
        except tk.TclError as exc:
            self.skipTest(f"the display cannot give the keyboard focus: {exc}")
        self.entry.focus_set()
        self.root.update()
        if self.root.focus_get() is not self.entry:
            self.skipTest("the display does not give the keyboard focus")

        label.event_generate("<Button-1>", x=2, y=2)
        self.root.update()
        # the clicked widget takes the focus, the search entry gets its
        # <FocusOut> and blurs
        self.assertIs(self.root.focus_get(), label)


class TestSearchAndFilter(unittest.TestCase):
    """Test search and filter functionality."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        
        from app.db import get_conn
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_search_change(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project
        import tempfile
        
        app = ProdexApp(self.root)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            create_project('Python Project', tmpdir + '/1')
            create_project('Java Project', tmpdir + '/2')
            
            app._on_search_change('Python')
            app._refresh_projects()
            
            # Should filter to Python project
            self.assertEqual(len(app.projects), 1)
            self.assertEqual(app.projects[0].name, 'Python Project')

    def test_clear_filters(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project, add_category
        import tempfile

        app = ProdexApp(self.root)

        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')

            app.category_filter = {'language': ['python']}
            app._apply_filters = MagicMock()  # We'll mock the filter apply

            app._clear_filters()

            self.assertEqual(app.category_filter, {})
            self.assertEqual(app.search_query, "")

    def test_the_same_query_does_not_rebuild_the_cards(self):
        from app.ui.windows import ProdexApp

        app = ProdexApp(self.root)
        app.search_query = "alpha"
        app._refresh_projects = MagicMock()

        app._on_search_change("alpha")
        app._refresh_projects.assert_not_called()

    def test_a_new_query_rebuilds_the_cards(self):
        from app.ui.windows import ProdexApp

        app = ProdexApp(self.root)
        app.search_query = "alpha"
        app._refresh_projects = MagicMock()

        app._on_search_change("beta")
        app._refresh_projects.assert_called_once()
        self.assertEqual(app.search_query, "beta")

    def test_a_cleared_search_box_clears_the_query(self):
        """The click-outside blur makes the unfocused state the normal one -
        a programmatic clear still has to reach the app."""
        from app.ui.windows import ProdexApp

        app = ProdexApp(self.root)
        entry = app.sidebar.search_entry

        entry.set_value("alpha")
        time.sleep(0.3)
        self.root.update()
        self.assertEqual(app.search_query, "alpha")

        # the entry does not have the focus here - the clear still counts
        entry.set_value("")
        time.sleep(0.3)
        self.root.update()
        self.assertEqual(app.search_query, "")


class TestProjectActions(unittest.TestCase):
    """Test project actions (pin, archive, delete)."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        
        from app.db import get_conn
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_toggle_pin(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project, get_project
        import tempfile
        
        app = ProdexApp(self.root)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            self.assertFalse(p.is_pinned)
            
            app._toggle_pin(p)
            p = get_project(p.id)
            self.assertTrue(p.is_pinned)
            
            app._toggle_pin(p)
            p = get_project(p.id)
            self.assertFalse(p.is_pinned)

    def test_archive_project(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project, get_project
        import tempfile
        
        app = ProdexApp(self.root)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            
            # Mock messagebox to auto-confirm
            with patch('tkinter.messagebox.askyesno', return_value=True):
                app._archive_project(p)
            
            p = get_project(p.id)
            self.assertTrue(p.is_archived)

    def test_delete_project(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project, get_project
        import tempfile
        
        app = ProdexApp(self.root)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            
            with patch('tkinter.messagebox.askyesno', return_value=True):
                app._delete_project(p)
            
            p = get_project(p.id)
            self.assertIsNone(p)


class TestCategoryFiltering(unittest.TestCase):
    """Test category filter logic."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        
        from app.db import get_conn
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_toggle_category_filter(self):
        from app.ui.windows import ProdexApp
        from app.db import create_project, add_category
        import tempfile
        
        app = ProdexApp(self.root)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = create_project('P1', tmpdir + '/1')
            p2 = create_project('P2', tmpdir + '/2')
            
            add_category(p1.id, 'language', 'python')
            add_category(p2.id, 'language', 'javascript')
            
            # Toggle filter on
            app._on_category_toggle('language:python')
            
            self.assertEqual(app.category_filter, {'language': ['python']})
            
            # Toggle filter off
            app._on_category_toggle('language:python')
            
            self.assertEqual(app.category_filter, {})

    def test_remove_filter(self):
        from app.ui.windows import ProdexApp
        
        app = ProdexApp(self.root)
        app.category_filter = {'language': ['python', 'javascript'], 'framework': ['django']}
        
        app._on_filter_remove('language', 'python')
        
        self.assertEqual(app.category_filter, {
            'language': ['javascript'],
            'framework': ['django']
        })
        
        app._on_filter_remove('language', 'javascript')
        
        self.assertEqual(app.category_filter, {'framework': ['django']})
        
        app._on_filter_remove('framework', 'django')
        
        self.assertEqual(app.category_filter, {})


class TestCategoryInputIntegration(unittest.TestCase):
    """Test CategoryInput integration in dialogs."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    @tolerant_grab
    def test_project_dialog_categories(self):
        from app.ui.widgets import ProjectDialog
        from app.db import get_all_categories, get_category_keys, get_category_values
        
        all_keys = get_category_keys()
        all_values = {}
        for key in all_keys:
            all_values[key] = get_category_values(key)
        
        dialog = ProjectDialog(self.root, all_keys=all_keys, all_values=all_values)

        # Check category input exists
        self.assertIsInstance(dialog.cat_input, CategoryInput)
        dialog.cancel()


class TestEditProject(unittest.TestCase):
    """REGRESSION: 'Edit Project' > Save only persisted the categories."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self.project = create_project('alpha', '/tmp/test-edit/alpha',
                                      description='old description')
        add_category(self.project.id, 'language', 'python')

    def tearDown(self):
        self.root.destroy()

    def _edit(self, mutate):
        """Run the real edit flow, applying a 'user' edit inside wait_window."""
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        project = [p for p in app.projects if p.id == self.project.id][0]

        def fake_wait(dialog):
            mutate(dialog)
            dialog._save()

        app.root.wait_window = fake_wait
        with patch('tkinter.messagebox.showerror') as error:
            app._edit_project_categories(project)
            return error.called

    @tolerant_grab
    def test_save_persists_every_field(self):
        def mutate(dialog):
            dialog.name_var.set('alpha-renamed')
            dialog.path_var.set('/tmp/test-edit/alpha-renamed')
            dialog.desc_text.delete('1.0', tk.END)
            dialog.desc_text.insert('1.0', 'new description')
            dialog.cat_input.set_categories(['language:go', 'framework:django'])

        self._edit(mutate)
        saved = get_project(self.project.id)
        self.assertEqual(saved.name, 'alpha-renamed')
        self.assertEqual(saved.path, '/tmp/test-edit/alpha-renamed')
        self.assertEqual(saved.description, 'new description')
        self.assertEqual(sorted(saved.categories), ['framework:django', 'language:go'])

    @tolerant_grab
    def test_duplicate_path_is_reported_not_raised(self):
        other = create_project('beta', '/tmp/test-edit/beta')
        shown = self._edit(lambda d: d.path_var.set(other.path))
        self.assertTrue(shown, "a duplicate path must be reported")
        self.assertEqual(get_project(self.project.id).path, self.project.path)

    @tolerant_grab
    def test_duplicate_path_keeps_the_categories_untouched(self):
        """REGRESSION: a failed rename still rewrote the categories."""
        other = create_project('beta', '/tmp/test-edit/beta')
        before = sorted(get_project(self.project.id).categories)

        def mutate(dialog):
            dialog.path_var.set(other.path)
            dialog.cat_input.set_categories(['language:rust'])

        shown = self._edit(mutate)
        self.assertTrue(shown)
        self.assertEqual(sorted(get_project(self.project.id).categories), before)

    @tolerant_grab
    def test_cancel_changes_nothing(self):
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        project = [p for p in app.projects if p.id == self.project.id][0]
        app.root.wait_window = lambda dialog: dialog.cancel()
        app._edit_project_categories(project)
        self.assertEqual(get_project(self.project.id).name, 'alpha')

    def test_context_menu_labels_the_edit_entry_as_a_project(self):
        """REGRESSION: the menu said 'Edit Categories...' while the dialog
        edits the whole project (name, path, description, categories)."""
        from app.ui.windows import ProdexApp
        from app.ui.widgets import context_menu as context_menu_module
        from app.i18n import set_language

        app = ProdexApp(self.root)
        project = app.projects[0]
        posted = []
        original_show = context_menu_module.ContextMenu.show

        def capture(self, x, y):
            posted.append(self)
            return None                      # do not really pop it up

        def command_labels(menu):
            return [str(menu.entrycget(i, 'label'))
                    for i in range(menu.index('end') + 1)
                    if menu.type(i) == 'command']

        context_menu_module.ContextMenu.show = capture
        try:
            for lang, expected in (('en', 'Edit Project...'),
                                   ('id', 'Sunting Proyek...')):
                set_language(lang)
                posted.clear()
                app._show_project_context_menu(project, 0, 0)
                self.assertEqual(len(posted), 1, "one context menu expected")
                labels = command_labels(posted[0])
                self.assertIn(expected, labels, f"{lang}: {labels}")
                self.assertNotIn('Edit Categories...', labels)
        finally:
            context_menu_module.ContextMenu.show = original_show
            set_language('en')
            for menu in posted:
                menu.unpost()

    def test_context_menu_starts_with_edit_project(self):
        """"Edit Project..." is the first entry of the context menu."""
        from app.ui.windows import ProdexApp
        from app.ui.widgets import context_menu as context_menu_module

        app = ProdexApp(self.root)
        project = app.projects[0]
        posted = []
        original_show = context_menu_module.ContextMenu.show

        def capture(self, x, y):
            posted.append(self)
            return None

        def command_labels(menu):
            return [str(menu.entrycget(i, 'label'))
                    for i in range(menu.index('end') + 1)
                    if menu.type(i) == 'command']

        context_menu_module.ContextMenu.show = capture
        try:
            app._show_project_context_menu(project, 0, 0)
            labels = command_labels(posted[0])
            self.assertEqual(labels[0], 'Edit Project...')
            self.assertIn('Open in Sublime Text', labels)
            self.assertNotIn('Open in Terminal', labels)
        finally:
            context_menu_module.ContextMenu.show = original_show
            for menu in posted:
                menu.unpost()


class TestOpenInTerminal(unittest.TestCase):
    """Ctrl/Cmd+T - advertised in the shortcuts dialog, now bound and in the
    Project menu."""

    def setUp(self):
        set_language("en")
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self.app = ProdexApp(self.root)

    def tearDown(self):
        self.root.destroy()
        set_language("en")

    def test_ctrl_t_is_bound(self):
        mod, _ = shortcut_mod()
        bound = {seq.replace("-Key-", "-").lower() for seq in self.root.bind()}
        self.assertIn(f"<{mod}-t>".lower(), bound)

    def test_the_project_menu_advertises_it(self):
        _, label = shortcut_mod()
        menubar = self.root.nametowidget(self.root.cget("menu"))
        found = []

        def walk(menu):
            for index in range(menu.index("end") + 1):
                kind = menu.type(index)
                if kind == "cascade":
                    walk(menu.nametowidget(menu.entrycget(index, "menu")))
                elif kind == "command":
                    accelerator = str(menu.entrycget(index, "accelerator"))
                    if accelerator:
                        found.append((str(menu.entrycget(index, "label")), accelerator))

        walk(menubar)
        self.assertIn(("Open in Terminal", f"{label}+T"), found, str(found))

    def test_ctrl_t_invokes_the_action(self):
        self.root.deiconify()
        self.root.geometry("600x400+40+40")
        self.root.update()
        self.root.focus_force()

        called = []
        self.app._open_in_terminal = lambda project=None: called.append(project)
        mod, _ = shortcut_mod()
        self.root.event_generate(f"<{mod}-t>")
        self.root.update()
        self.assertEqual(len(called), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)