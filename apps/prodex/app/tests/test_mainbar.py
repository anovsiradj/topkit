"""Tests for app.ui.mainbar - Mainbar with list/grid card views."""

from __future__ import annotations
import sys
import os
import unittest
import tempfile
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.mainbar import Mainbar, Card, EmptyState
from app.ui.theme import setup_theme
from app.db import get_conn, create_project, add_category, Project


class TestMainbar(unittest.TestCase):
    """Test Mainbar component."""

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
        mainbar = Mainbar(self.root)
        self.assertIsInstance(mainbar, Mainbar)
        self.assertEqual(mainbar.view_mode, "list")
        self.assertEqual(mainbar.projects, [])
        self.assertIsNone(mainbar.selected_project)

    def test_default_view_is_list(self):
        mainbar = Mainbar(self.root)
        self.assertEqual(mainbar.view_mode, "list")

    def test_set_view_mode(self):
        mainbar = Mainbar(self.root)
        mainbar.set_view_mode("grid")
        self.assertEqual(mainbar.view_mode, "grid")
        mainbar.set_view_mode("list")
        self.assertEqual(mainbar.view_mode, "list")

    def test_default_grid_columns(self):
        mainbar = Mainbar(self.root, view_mode="grid")
        self.assertEqual(mainbar.grid_columns, 3)

    def test_set_grid_columns(self):
        mainbar = Mainbar(self.root, view_mode="grid")
        for cols in (3, 4, 6, 8):
            mainbar.set_grid_columns(cols)
            self.assertEqual(mainbar.grid_columns, cols)

    def test_open_action_uses_on_project_open(self):
        """The card 'open' button routes through on_project_open."""
        opened = []
        mainbar = Mainbar(self.root, on_project_open=lambda p: opened.append(p.name))
        mainbar.refresh([Project(id=1, name="P1", path="/path/1")])
        mainbar._on_project_opened(Project(id=1, name="P1", path="/path/1"))
        self.assertEqual(opened, ["P1"])

    def test_open_action_falls_back_to_double_click(self):
        opened = []
        mainbar = Mainbar(self.root,
                          on_project_double_click=lambda p: opened.append(p.name))
        mainbar._on_project_opened(Project(id=1, name="P1", path="/path/1"))
        self.assertEqual(opened, ["P1"])

    def test_refresh_empty(self):
        mainbar = Mainbar(self.root)
        mainbar.refresh([])
        # Should show empty state, not crash
        self.assertEqual(len(mainbar.projects), 0)

    def test_refresh_with_projects(self):
        mainbar = Mainbar(self.root)
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        self.assertEqual(len(mainbar.projects), 2)

    def test_list_view_renders_cards(self):
        mainbar = Mainbar(self.root)
        projects = [
            Project(id=1, name="P1", path="/path/1", categories=["language:python"]),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        # Count cards
        cards = list(mainbar._all_cards())
        self.assertEqual(len(cards), 2)

    def test_grid_view_renders_cards(self):
        mainbar = Mainbar(self.root)
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
            Project(id=3, name="P3", path="/path/3"),
        ]
        mainbar.set_view_mode("grid")
        mainbar.refresh(projects)
        cards = list(mainbar._all_cards())
        self.assertEqual(len(cards), 3)

    def test_highlight_selected(self):
        mainbar = Mainbar(self.root)
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        mainbar.highlight_selected(projects[0])
        # Should not crash

    def test_selection_survives_a_refresh(self):
        """REGRESSION: cards are recreated on every refresh, so the selection
        highlight was lost (and keyboard shortcuts acted on an invisible
        selection) after a view switch, filter change or theme change."""
        mainbar = Mainbar(self.root, view_mode="list")
        mainbar.on_project_click = mainbar.highlight_selected   # as ProdexApp wires
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        mainbar._on_project_clicked(projects[1])
        self.assertEqual(mainbar.selected_project.id, 2)
        self.assertTrue([c for c in mainbar._all_cards() if c._selected])

        mainbar.set_view_mode("grid")        # triggers refresh()
        selected = [c for c in mainbar._all_cards() if c._selected]
        self.assertEqual(len(selected), 1,
                         "selection highlight was lost after the view switch")
        self.assertEqual(selected[0].project.id, 2)
        self.assertEqual(selected[0].cget("style"), "CardSelected.TFrame")

    def test_clear_selection(self):
        mainbar = Mainbar(self.root)
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        mainbar.clear_selection()
        # Should not crash


class TestCard(unittest.TestCase):
    """Test Card component (Bootstrap-style)."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        project = Project(id=1, name="Test", path="/path")
        card = Card(self.root, project)
        self.assertEqual(card.project.name, "Test")

    def test_card_with_categories(self):
        project = Project(
            id=1, name="Test", path="/path",
            categories=["language:python", "framework:django"]
        )
        card = Card(self.root, project)
        # Should render without crash
        self.assertTrue(card.winfo_children())

    def test_card_pinned(self):
        project = Project(id=1, name="Pinned", path="/path", is_pinned=True)
        card = Card(self.root, project)
        self.assertTrue(card.winfo_children())

    def test_card_click(self):
        clicked = []
        project = Project(id=1, name="Test", path="/path")
        card = Card(self.root, project, on_click=lambda p: clicked.append(p))
        # Binding should be set
        self.assertIsInstance(card.bind("<Button-1>"), str)

    def test_card_double_click(self):
        clicked = []
        project = Project(id=1, name="Test", path="/path")
        card = Card(self.root, project, on_double_click=lambda p: clicked.append(p))
        # Binding should be set
        self.assertIsInstance(card.bind("<Double-Button-1>"), str)

    def test_set_selected(self):
        project = Project(id=1, name="Test", path="/path")
        card = Card(self.root, project)
        card.set_selected(True)
        card.set_selected(False)
        # Should not crash


class TestEmptyState(unittest.TestCase):
    """Test EmptyState component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        empty = EmptyState(self.root)
        self.assertIsInstance(empty, ttk.Frame)


if __name__ == '__main__':
    unittest.main(verbosity=2)