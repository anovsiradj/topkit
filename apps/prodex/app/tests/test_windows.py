"""Tests for app.ui.windows - Main application window."""

from __future__ import annotations
import sys
import os
import unittest
import tkinter as tk
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.windows import ProdexApp, main, shortcut_mod
from app.ui.theme import setup_theme
from app.ui.components import CategoryInput
from app.db import Project
from app.tests import tolerant_grab
from unittest.mock import MagicMock, patch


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
        from app.ui.components import ProjectDialog
        from app.db import get_all_categories, get_category_keys, get_category_values
        
        all_keys = get_category_keys()
        all_values = {}
        for key in all_keys:
            all_values[key] = get_category_values(key)
        
        dialog = ProjectDialog(self.root, all_keys=all_keys, all_values=all_values)
        
        # Check category input exists
        self.assertIsInstance(dialog.cat_input, CategoryInput)
        dialog.cancel()


if __name__ == '__main__':
    unittest.main(verbosity=2)