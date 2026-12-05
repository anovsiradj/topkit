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