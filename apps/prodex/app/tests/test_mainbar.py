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
from unittest.mock import patch


class TestWheelHitTest(unittest.TestCase):
    """The global wheel binding asks which widget is under the pointer."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        self.mainbar = Mainbar(self.root, view_mode="list")

    def tearDown(self):
        self.root.destroy()

    class _Event:
        x_root = 100
        y_root = 100

    def test_a_native_menu_under_the_pointer_is_not_the_mainbar(self):
        """REGRESSION: the pointer was over the menubar - Tk returns the path
        '.#!menu', which tkinter cannot resolve to a Python widget (the menu
        has no wrapper). It must not raise, the wheel event is ignored."""
        with patch.object(self.mainbar.canvas, "winfo_containing",
                          side_effect=KeyError("#!menu")):
            self.assertFalse(self.mainbar._over_mainbar(self._Event()))

    def test_the_wheel_event_over_a_menu_is_ignored(self):
        with patch.object(self.mainbar.canvas, "winfo_containing",
                          side_effect=KeyError("#!menu")):
            with patch.object(self.mainbar.canvas, "yview_scroll") as scroll:
                self.mainbar._on_scroll(self._Event())
        scroll.assert_not_called()

    def test_the_pointer_over_the_canvas_is_the_mainbar(self):
        with patch.object(self.mainbar.canvas, "winfo_containing",
                          return_value=self.mainbar.canvas):
            self.assertTrue(self.mainbar._over_mainbar(self._Event()))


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
        mainbar.focus_project(projects[0])
        # Should not crash

    def test_selection_survives_a_refresh(self):
        """REGRESSION: cards are recreated on every refresh, so the focus
        highlight was lost (and keyboard shortcuts acted on an invisible
        selection) after a view switch, filter change or theme change."""
        mainbar = Mainbar(self.root, view_mode="list")
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        mainbar.focus_project(projects[1])
        self.assertEqual(mainbar.selected_project.id, 2)
        self.assertTrue([c for c in mainbar._all_cards() if c._selected])

        mainbar.set_view_mode("grid")        # triggers refresh()
        selected = [c for c in mainbar._all_cards() if c._selected]
        self.assertEqual(len(selected), 1,
                         "selection highlight was lost after the view switch")
        self.assertEqual(selected[0].project.id, 2)
        self.assertEqual(selected[0].cget("style"), "CardSelected.TFrame")

    def test_checkbox_toggles_the_bulk_selection(self):
        """The card checkbox is the selection control for bulk operations."""
        mainbar = Mainbar(self.root, view_mode="list")
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)

        mainbar._on_project_checked(projects[0], True)
        mainbar._on_project_checked(projects[1], True)
        self.assertEqual(mainbar.get_selected_count(), 2)
        self.assertEqual([p.id for p in mainbar.get_selected_projects()], [1, 2])

        # unchecking removes it again
        mainbar._on_project_checked(projects[0], False)
        self.assertEqual(mainbar.get_selected_count(), 1)
        self.assertEqual(mainbar.get_selected_projects()[0].id, 2)

    def test_the_checkbox_shows_the_selection_state(self):
        """The card carries a real checkbox, left of the editor button."""
        mainbar = Mainbar(self.root, view_mode="list")
        mainbar.refresh([Project(id=1, name="P1", path="/path/1")])
        card = list(mainbar._all_cards())[0]

        self.assertEqual(card._check_var.get(), False)
        card.set_checked(True)
        self.assertEqual(card._check_var.get(), True,
                         "the checkbox must mirror the bulk selection")
        card.set_checked(False)
        self.assertEqual(card._check_var.get(), False)

    def test_clicking_the_checkbox_updates_the_selection(self):
        """Clicking the checkbox calls back into the mainbar."""
        toggled = []
        card = Card(self.root, Project(id=1, name="P1", path="/path/1"),
                    on_check=lambda p, checked: toggled.append((p.id, checked)))
        card._check_var.set(True)
        card._on_check_toggled()
        self.assertEqual(toggled, [(1, True)])

    def test_the_checkbox_sits_left_of_the_editor_button(self):
        """The checkbox is the first widget of the action group, the editor
        button comes after it."""
        card = Card(self.root, Project(id=1, name="P1", path="/path/1"))
        actions = card._action_buttons[0].master
        children = actions.winfo_children()
        self.assertEqual(children[0], card._check_button,
                         "the checkbox must be the leftmost widget")
        self.assertEqual(children[1], card._action_buttons[0],
                         "the editor button comes right after the checkbox")

    def test_a_card_click_focuses_but_does_not_open(self):
        """The double-click-to-open binding was removed: a card click only
        focuses the card, the open button opens the editor."""
        mainbar = Mainbar(self.root, view_mode="list")
        projects = [Project(id=1, name="P1", path="/path/1")]
        mainbar.refresh(projects)

        opened = []
        mainbar.on_project_open = lambda p: opened.append(p.id)
        mainbar._on_project_clicked(projects[0])
        self.assertEqual(opened, [], "a card click must not open the editor")
        self.assertEqual(mainbar.selected_project.id, 1)

    def test_a_checked_card_shows_the_selected_style(self):
        """The checked card is the checked indicator on the card itself."""
        mainbar = Mainbar(self.root, view_mode="list")
        mainbar.refresh([Project(id=1, name="P1", path="/path/1")])
        card = list(mainbar._all_cards())[0]

        self.assertEqual(card.cget("style"), "Card.TFrame")
        card.set_checked(True)
        self.assertEqual(card.cget("style"), "CardSelected.TFrame")
        self.assertEqual(card._check_button.cget("style"),
                         "CardSelected.TCheckbutton")

        card.set_checked(False)
        self.assertEqual(card.cget("style"), "Card.TFrame")

    def test_checking_a_card_marks_it_as_selected(self):
        mainbar = Mainbar(self.root, view_mode="list")
        projects = [Project(id=1, name="P1", path="/path/1")]
        mainbar.refresh(projects)
        mainbar._on_project_checked(projects[0], True)
        card = list(mainbar._all_cards())[0]
        self.assertEqual(card.cget("style"), "CardSelected.TFrame")

    def test_clear_selection(self):
        mainbar = Mainbar(self.root)
        projects = [
            Project(id=1, name="P1", path="/path/1"),
            Project(id=2, name="P2", path="/path/2"),
        ]
        mainbar.refresh(projects)
        mainbar.clear_selection()
        # Should not crash


class TestCardCategories(unittest.TestCase):
    """A card shows every category of the project - no cap, no "+N".

    The old card rendered only the first three chips and hid the rest behind
    a "+N" label (the grid cell is 3:4, so the chips were squeezed out).
    """

    _CATS = [f"key{i}:value{i}" for i in range(10)]

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    @staticmethod
    def _chips(card):
        """Every CategoryChip on the card (they all carry a ``cat``)."""
        found = []

        def walk(widget):
            for child in widget.winfo_children():
                if hasattr(child, "cat"):
                    found.append(child)
                walk(child)

        walk(card)
        return found

    def test_the_row_card_shows_every_category(self):
        project = Project(id=1, name="many", path="/tmp/many",
                          categories=self._CATS)
        card = Card(self.root, project, layout="row")
        self.root.update()
        shown = sorted(chip.cat for chip in self._chips(card))
        self.assertEqual(shown, sorted(self._CATS),
                         f"the card shows {len(shown)} of {len(self._CATS)}")

    def test_the_column_card_shows_every_category(self):
        project = Project(id=1, name="many", path="/tmp/many",
                          categories=self._CATS)
        card = Card(self.root, project, layout="column")
        self.root.update()
        shown = sorted(chip.cat for chip in self._chips(card))
        self.assertEqual(shown, sorted(self._CATS),
                         f"the card shows {len(shown)} of {len(self._CATS)}")

    def test_no_overflow_label_is_left(self):
        """REGRESSION: the card ended with a '+7' label that hid categories."""
        project = Project(id=1, name="many", path="/tmp/many",
                          categories=self._CATS)
        card = Card(self.root, project, layout="row")
        self.root.update()
        texts = [str(w.cget("text")) for w in card.winfo_children()
                 if w.winfo_class() == "TLabel"]
        self.assertFalse([t for t in texts if t.startswith("+")],
                         f"an overflow label is still there: {texts}")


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

    def test_card_has_no_double_click_binding(self):
        """REGRESSION: double-clicking a card opened the editor, which was
        removed - only the explicit open button opens the project."""
        project = Project(id=1, name="Test", path="/path")
        card = Card(self.root, project, on_click=lambda p: None)
        self.assertEqual(card.bind("<Double-Button-1>"), "",
                         "the card must not open the editor on double click")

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

    def test_empty_state_is_the_shared_widget(self):
        """REGRESSION: mainbar used to duplicate the EmptyState widget."""
        from app.ui.widgets import EmptyState as WidgetsEmptyState
        self.assertTrue(issubclass(EmptyState, WidgetsEmptyState))


if __name__ == '__main__':
    unittest.main(verbosity=2)