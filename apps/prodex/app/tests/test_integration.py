"""Integration tests - theme + language + view + filter side effects combined."""

from __future__ import annotations
import sys
import os
import unittest
import tempfile
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.windows import ProdexApp
from app.db import get_conn, create_project, add_category, get_setting, set_setting, set_language_setting


class TestSideEffectIntegration(unittest.TestCase):
    """Combined side-effect tests: theme + language + view + filter must not corrupt each other."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        set_setting("theme", "system")
        set_language_setting("en")
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        # Seed test data
        self._tmpdir = tempfile.TemporaryDirectory()
        tmpdir = self._tmpdir.name
        for i, name in enumerate(['alpha', 'beta', 'gamma']):
            p = create_project(name, f'{tmpdir}/{name}')
            add_category(p.id, 'language', 'python' if i % 2 == 0 else 'js')

    def tearDown(self):
        self.root.destroy()
        self._tmpdir.cleanup()
        set_setting("theme", "system")
        set_language_setting("en")
        from app.i18n import set_language
        set_language("en")

    def _make_app(self):
        return ProdexApp(self.root)

    def test_theme_switch_syncs_canvas_and_colors(self):
        """Theme switch must sync BOTH app.colors and canvas bg (non-ttk)."""
        app = self._make_app()
        app._set_theme("dark")
        self.assertEqual(app.colors["bg_primary"], "#080a0c")
        self.assertEqual(app.mainbar.canvas.cget("bg"), "#080a0c")
        app._set_theme("light")
        self.assertEqual(app.colors["bg_primary"], "#ffffff")
        self.assertEqual(app.mainbar.canvas.cget("bg"), "#ffffff")

    def test_grid_theme_language_combined(self):
        """Grid + theme + language switches must not corrupt each other."""
        app = self._make_app()
        app.mainbar.set_view_mode("grid")
        app._set_theme("light")
        self.assertEqual(app.mainbar.view_mode, "grid")
        self.assertEqual(app.colors["bg_primary"], "#ffffff")

        app._set_language("id")
        self.assertEqual(app.mainbar.view_mode, "grid", "view reset on lang")
        self.assertEqual(app.mainbar.canvas.cget("bg"), "#ffffff", "canvas reset on lang")
        self.assertEqual(len(app.projects), 3, "projects lost on lang")

    def test_filter_works_after_rebuilds(self):
        """Category filter must still work after language/theme rebuilds."""
        app = self._make_app()
        app._set_language("id")  # rebuild
        app._set_theme("dark")   # rebuild-ish

        app._on_category_toggle("language:python")
        self.assertEqual(app.category_filter, {"language": ["python"]})
        self.assertEqual(len(app.projects), 2)

    def test_search_works_after_switches(self):
        """Search must work after theme/language switches."""
        app = self._make_app()
        app._set_theme("dark")
        app._set_language("id")
        app._clear_filters()
        app._on_search_change("beta")
        self.assertEqual(len(app.projects), 1)
        self.assertEqual(app.projects[0].name, "beta")

    def test_search_and_selection_survive_a_language_switch(self):
        """REGRESSION: the UI rebuild dropped the search text in the box and
        the checked cards."""
        app = self._make_app()
        app._on_search_change("alpha")
        self.assertEqual(len(app.projects), 1)
        app.mainbar._on_project_checked(app.projects[0], True)

        app._set_language("id")  # full UI rebuild

        self.assertEqual(app.sidebar.search_entry.get_value(), "alpha")
        self.assertEqual(len(app.projects), 1, "the filtered list was lost on rebuild")
        self.assertEqual(app.mainbar.get_selected_count(), 1)
        self.assertEqual(app.sidebar.selected_count, 1)

    def test_full_state_sweep(self):
        """Final sweep: everything together, nothing stale."""
        app = self._make_app()
        app._set_theme("dark")
        app.mainbar.set_view_mode("grid")
        app._set_language("id")
        app._on_category_toggle("language:js")
        app._clear_filters()
        app._on_search_change("gamma")
        app._set_language("en")
        app._set_theme("light")
        # Data intact
        self.assertEqual(len(app.projects), 1)
        self.assertEqual(app.projects[0].name, "gamma")
        self.assertEqual(app.mainbar.view_mode, "grid")
        self.assertEqual(app.colors["bg_primary"], "#ffffff")


def tearDownModule():
    """The language is global - restore it so test order cannot leak it."""
    from app.i18n import set_language
    from app.db import set_language_setting
    set_language("en")
    set_language_setting("en")


if __name__ == '__main__':
    unittest.main(verbosity=2)