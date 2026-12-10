"""Tests for app.ui.sidebar - Sidebar component."""

from __future__ import annotations
import sys
import os
import unittest
import tempfile
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.sidebar import Sidebar, CategoryBadge
from app.ui.theme import setup_theme
from app.db import get_conn, create_project, add_category


class TestSidebar(unittest.TestCase):
    """Test Sidebar component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        # Clean db
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_instantiation(self):
        sidebar = Sidebar(self.root)
        self.assertIsInstance(sidebar, Sidebar)
        self.assertEqual(sidebar.search_query, "")
        self.assertEqual(sidebar.category_filter, {})

    def test_search_exists(self):
        sidebar = Sidebar(self.root)
        # Search entry should exist
        self.assertTrue(hasattr(sidebar, 'search_entry'))

    def test_categories_frame_exists(self):
        sidebar = Sidebar(self.root)
        self.assertTrue(hasattr(sidebar, 'categories_frame'))
        self.assertTrue(hasattr(sidebar, 'filters_frame'))

    def test_set_filters(self):
        sidebar = Sidebar(self.root)
        sidebar.set_filters({'language': ['python']})
        self.assertEqual(sidebar.category_filter, {'language': ['python']})

    def test_clear_search(self):
        sidebar = Sidebar(self.root)
        sidebar.search_entry.set_value("test")
        sidebar.clear_search()
        self.assertEqual(sidebar.search_query, "")
        self.assertEqual(sidebar.search_entry.get_value(), "")

    def test_focus_search(self):
        sidebar = Sidebar(self.root)
        sidebar.focus_search()
        # Should not crash (focus may not work on withdrawn root)
        self.assertTrue(hasattr(sidebar, 'search_entry'))

    def test_refresh_categories_empty(self):
        sidebar = Sidebar(self.root)
        sidebar.refresh_categories()
        # Should not crash with empty db

    def test_refresh_categories_with_data(self):
        sidebar = Sidebar(self.root)
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'framework', 'django')
            sidebar.refresh_categories()
            # Should not crash


class TestSidebarReadjust(unittest.TestCase):
    """REGRESSION: clearing the filters left a gap the sidebar never closed."""

    def setUp(self):
        self.root = tk.Tk()
        # Positions are only computed for a mapped window
        self.root.geometry("800x600+40+40")
        self.root.deiconify()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute("DELETE FROM categories")
        conn.execute("DELETE FROM projects")
        conn.commit()
        project = create_project("alpha", "/tmp/test-readjust/alpha")
        add_category(project.id, "language", "python")
        self.sidebar = Sidebar(self.root, width:=None) if False else None
        frame = ttk.Frame(self.root, width=240)
        frame.pack_propagate(False)
        frame.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar = Sidebar(frame)
        self.root.update()
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def test_layout_readjusts_after_clearing_filters(self):
        sidebar = self.sidebar
        empty_height = sidebar.filters_frame.winfo_height()
        empty_categories_y = sidebar.categories_frame.winfo_y()

        sidebar.set_filters({"language": ["python"]})
        self.root.update()
        shown_height = sidebar.filters_frame.winfo_height()
        shown_categories_y = sidebar.categories_frame.winfo_y()
        self.assertGreater(shown_height, empty_height + 20)
        self.assertGreater(shown_categories_y, empty_categories_y + 20)

        sidebar.set_filters({})            # what "Clear All" does
        self.root.update()
        self.assertEqual(sidebar.filters_frame.winfo_children(), [])
        self.assertLessEqual(sidebar.filters_frame.winfo_height(),
                             empty_height + 1,
                             "the empty section must not keep its old height")
        self.assertLessEqual(sidebar.categories_frame.winfo_y(),
                             empty_categories_y + 1,
                             "the categories must move back up")


class TestSidebarBadgeWrapping(unittest.TestCase):
    """REGRESSION: category badges overflowed the 240px sidebar."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("600x600+40+40")
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        # The sidebar pane is 240px wide in the app
        self.frame = ttk.Frame(self.root, width=240)
        self.frame.pack_propagate(False)
        self.frame.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar = Sidebar(self.frame)
        self.root.update()
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def _badges(self):
        """Every value badge in the sidebar (one FlowFrame per key)."""
        badges = []
        for child in self.sidebar.categories_frame.winfo_children():
            if child.winfo_class() == "TFrame":
                badges.extend(child.winfo_children())
        return badges

    def _add_values(self, key, values):
        with tempfile.TemporaryDirectory() as tmpdir:
            project = create_project('Test', tmpdir)
            for value in values:
                add_category(project.id, key, value)

    def test_badges_stay_inside_the_sidebar(self):
        self._add_values("language", ["python", "javascript", "typescript",
                                       "rust", "go", "java"])
        self.sidebar.refresh_categories()
        self.root.update()
        self.root.update_idletasks()

        badges = self._badges()
        self.assertEqual(len(badges), 6)
        sidebar_left = self.frame.winfo_rootx()
        for badge in badges:
            left = badge.winfo_rootx() - sidebar_left
            right = left + badge.winfo_width()
            self.assertLessEqual(right, self.frame.winfo_width(),
                                 f"badge {badge.cget('text')!r} overflows the sidebar")

    def test_badges_wrap_onto_multiple_rows(self):
        self._add_values("language", ["python", "javascript", "typescript",
                                       "rust", "go", "java"])
        self.sidebar.refresh_categories()
        self.root.update()
        self.root.update_idletasks()

        rows = {badge.winfo_rooty() for badge in self._badges()}
        self.assertGreater(len(rows), 1, "badges must wrap onto multiple rows")

    def test_badge_shows_only_the_value(self):
        """The key is the group label - repeating it in every badge overflowed."""
        self._add_values("language", ["python", "go"])
        self.sidebar.refresh_categories()
        self.root.update()

        texts = sorted(str(badge.cget("text")) for badge in self._badges())
        self.assertEqual(texts, ["go", "python"])

    def test_badge_still_filters_the_full_category(self):
        """The compact label must not change what the badge filters on."""
        clicked = []
        self.sidebar.on_category_toggle = clicked.append
        self._add_values("language", ["python"])
        self.sidebar.refresh_categories()
        badge = self._badges()[0]
        badge.event_generate("<Button-1>")
        self.root.update()
        self.assertEqual(clicked, ["language:python"])


class TestSidebarSelectionSection(unittest.TestCase):
    """The 'Selected Items' section of the sidebar."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("800x600+40+40")
        self.root.deiconify()
        setup_theme(self.root)
        frame = ttk.Frame(self.root, width=240)
        frame.pack_propagate(False)
        frame.pack(side=tk.LEFT, fill=tk.Y)
        self.cleared = []
        self.sidebar = Sidebar(frame,
                               on_clear_selection=lambda: self.cleared.append(True))
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def _labels(self):
        """The labels of the selection section."""
        if self.sidebar.selection_frame is None:
            return []
        labels = []
        for child in self.sidebar.selection_frame.winfo_children():
            labels.extend(w for w in child.winfo_children()
                          if w.winfo_class() == "TLabel")
        return labels

    def test_the_section_is_hidden_while_nothing_is_checked(self):
        self.assertIsNone(self.sidebar.selection_frame)

    def test_the_section_shows_the_number_of_checked_cards(self):
        self.sidebar.set_selected_count(3)
        self.root.update()
        self.assertIsNotNone(self.sidebar.selection_frame)
        texts = [str(label.cget("text")) for label in self._labels()]
        self.assertTrue(any("3" in text for text in texts),
                        f"the count is missing from {texts}")

    def test_the_section_disappears_again(self):
        self.sidebar.set_selected_count(2)
        self.root.update()
        self.sidebar.set_selected_count(0)
        self.root.update()
        self.assertIsNone(self.sidebar.selection_frame)

    def test_the_clear_button_clears_the_selection(self):
        self.sidebar.set_selected_count(2)
        self.root.update()
        header = self.sidebar.selection_frame.winfo_children()[0]
        buttons = [w for w in header.winfo_children()
                   if w.winfo_class() == "TButton"]
        self.assertEqual(len(buttons), 1, "the section carries a Clear button")
        buttons[0].invoke()
        self.assertEqual(self.cleared, [True])

    def test_the_section_sits_above_the_active_filters(self):
        self.sidebar.set_selected_count(2)
        self.sidebar.set_filters({"language": ["python"]})
        self.root.update()
        self.assertLess(self.sidebar.selection_frame.winfo_rooty(),
                        self.sidebar.filters_frame.winfo_rooty())


class TestCategoryBadge(unittest.TestCase):
    """Test CategoryBadge component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        badge = CategoryBadge(self.root, "language:python")
        self.assertEqual(badge.cat, "language:python")
        self.assertEqual(badge.cget("text"), "language:python")

    def test_colors(self):
        badge = CategoryBadge(self.root, "language:python")
        fg = str(badge.cget("foreground"))
        bg = str(badge.cget("background"))
        self.assertTrue(fg.startswith("#"))
        self.assertTrue(bg.startswith("#"))

    def test_click_callback(self):
        clicked = []
        badge = CategoryBadge(self.root, "language:python", on_click=lambda c: clicked.append(c))
        # Binding should be set
        self.assertIsInstance(badge.bind("<Button-1>"), str)

    def test_set_active(self):
        badge = CategoryBadge(self.root, "language:python")
        badge.set_active(True)
        # Should not crash
        badge.set_active(False)


if __name__ == '__main__':
    unittest.main(verbosity=2)