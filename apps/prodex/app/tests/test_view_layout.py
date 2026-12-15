"""Tests for view layout - sidebar view toggle, Bootstrap grid/card-row cards.

Every test here is a regression for a defect found by manually inspecting the
running app:
  - the view toggle was unclickable (clam buttons collapse when a ttk style
    uses "transparent" as background, which is not a Tk color),
  - the mainbar cards ignored the canvas width, so they were far too small
    and the list/grid views looked identical,
  - the grid column count was a hard-coded width heuristic,
  - card action buttons were tiny and the "open" one did not open,
  - the card lead icon rendered as garbage (malformed \\u escape),
  - category chips had almost no foreground/background contrast.
"""

from __future__ import annotations
import sys
import os
import unittest
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.mainbar import (Mainbar, Card, GRID_ASPECT_RATIO,
                            DESCRIPTION_MAX_LINES)
from app.ui.sidebar import Sidebar
from app.ui.widgets import EllipsisLabel, WrapEllipsisLabel
from app.ui.theme import setup_theme, Spacing, ICONS
from app.ui.color import category_colors, hex_to_rgb
from app.db import Project, get_conn, create_project, get_setting, set_setting


class FakeEvent:
    """Minimal event stub for the canvas <Configure> handler."""

    def __init__(self, width):
        self.width = width


def _luminance(hex_color: str) -> float:
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class TestClickableButtons(unittest.TestCase):
    """REGRESSION: ttk buttons collapsed to a few pixels."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.style = setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def _req_size(self, style_name):
        btn = ttk.Button(self.root, text="XX", style=style_name, width=3)
        btn.pack()
        self.root.update_idletasks()
        size = (btn.winfo_reqwidth(), btn.winfo_reqheight())
        btn.destroy()
        return size

    def test_ghost_button_is_not_collapsed(self):
        """A ghost button must have a usable click target (>= 24px tall)."""
        width, height = self._req_size("Ghost.TButton")
        self.assertGreaterEqual(height, 24, "Ghost.TButton collapsed - check for "
                            "'transparent' background which is not a Tk color")
        self.assertGreaterEqual(width, 24)

    def test_card_ghost_button_is_not_collapsed(self):
        for style in ("Card.TGhost.TButton", "CardHover.TGhost.TButton",
                      "CardSelected.TGhost.TButton"):
            self.assertGreaterEqual(self._req_size(style)[1], 24,
                                    f"{style} collapsed")

    def test_toggle_buttons_are_not_collapsed(self):
        """Sidebar view toggle must be comfortably clickable."""
        for style in ("Toggle.TButton", "Accent.Toggle.TButton"):
            self.assertGreaterEqual(self._req_size(style)[1], 24,
                                    f"{style} collapsed")
        # Both segments must have the same target size
        self.assertEqual(self._req_size("Toggle.TButton"),
                         self._req_size("Accent.Toggle.TButton"))

    def test_no_style_uses_transparent_background(self):
        """REGRESSION: 'transparent' is not a Tk color (clam swallows the error
        and the button collapses). No style may resolve to it."""
        checked = 0
        for name in ("TButton", "Ghost.TButton", "Card.TGhost.TButton",
                     "CardHover.TGhost.TButton", "CardSelected.TGhost.TButton",
                     "Toggle.TButton", "Accent.Toggle.TButton",
                     "Accent.Ghost.TButton", "Card.TFrame"):
            background = self.style.lookup(name, "background")
            if background:
                checked += 1
                self.assertNotEqual(background, "transparent",
                                    f"{name} uses 'transparent'")
        self.assertGreater(checked, 8)

    def test_icons_are_single_codepoints(self):
        """REGRESSION: "\\u1F4C1" is U+1F4C plus a literal '1', so the icon
        rendered as garbage. Supplementary-plane icons need \\U escapes."""
        for name, icon in ICONS.items():
            self.assertEqual(len(icon), 1,
                             f"icon {name!r} is {icon!r} (malformed escape?)")


class TestCardActions(unittest.TestCase):
    """Card action buttons must fire the right callback."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def _card(self, **kw):
        project = Project(id=1, name="Prodex", path="/home/anoop/prodex")
        return Card(self.root, project, **kw)

    def test_open_button_calls_on_open(self):
        opened = []
        card = self._card(on_open=lambda p: opened.append(p.name))
        buttons = self._buttons(card)
        buttons[0].invoke()
        self.assertEqual(opened, ["Prodex"])

    def test_more_button_calls_on_context_menu(self):
        shown = []
        card = self._card(on_context_menu=lambda p, x, y: shown.append((p.id, x, y)))
        buttons = self._buttons(card)
        buttons[1].invoke()
        self.assertEqual(len(shown), 1)
        self.assertEqual(shown[0][0], 1)

    def test_card_has_two_action_buttons(self):
        buttons = self._buttons(self._card())
        self.assertEqual(len(buttons), 2)

    def test_action_buttons_are_usable(self):
        buttons = self._buttons(self._card())
        for btn in buttons:
            self.assertGreaterEqual(btn.winfo_reqheight(), 24)

    def test_hover_updates_card_and_actions(self):
        card = self._card()
        buttons = self._buttons(card)
        card.event_generate("<Enter>")
        self.assertEqual(card.cget("style"), "CardHover.TFrame")
        self.assertEqual(buttons[0].cget("style"), "CardHover.TGhost.TButton")
        card.event_generate("<Leave>")
        self.assertEqual(card.cget("style"), "Card.TFrame")
        self.assertEqual(buttons[0].cget("style"), "Card.TGhost.TButton")

    def test_selection_updates_card_and_actions(self):
        card = self._card()
        buttons = self._buttons(card)
        card.set_selected(True)
        self.assertEqual(card.cget("style"), "CardSelected.TFrame")
        self.assertEqual(buttons[0].cget("style"), "CardSelected.TGhost.TButton")

    @staticmethod
    def _buttons(card):
        buttons = []

        def find(widget):
            if widget.winfo_class() == "TButton":
                buttons.append(widget)
            for child in widget.winfo_children():
                find(child)

        find(card)
        return buttons


class TestViewTogglePlacement(unittest.TestCase):
    """The view toggle lives in the sidebar, above the search box."""

    def setUp(self):
        self.root = tk.Tk()
        # Positions are only computed for a mapped window
        self.root.geometry("400x600+60+60")
        self.root.deiconify()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute("DELETE FROM categories")
        conn.execute("DELETE FROM projects")
        conn.commit()
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def test_sidebar_has_view_buttons(self):
        sidebar = Sidebar(self.root)
        self.assertTrue(hasattr(sidebar, "view_list_btn"))
        self.assertTrue(hasattr(sidebar, "view_grid_btn"))

    def test_toggle_is_above_search(self):
        sidebar = Sidebar(self.root)
        self.root.update_idletasks()
        self.assertTrue(sidebar.view_frame.winfo_y() < sidebar.search_entry.winfo_y(),
                        "view toggle must sit above the search box")

    def test_toggle_button_style_reflects_view(self):
        sidebar = Sidebar(self.root, view_mode="list")
        self.assertEqual(sidebar.view_list_btn.cget("style"), "Accent.Toggle.TButton")
        self.assertEqual(sidebar.view_grid_btn.cget("style"), "Toggle.TButton")
        sidebar.set_view_mode("grid")
        self.assertEqual(sidebar.view_list_btn.cget("style"), "Toggle.TButton")
        self.assertEqual(sidebar.view_grid_btn.cget("style"), "Accent.Toggle.TButton")

    def test_toggle_notifies_app(self):
        changes = []
        sidebar = Sidebar(self.root, on_view_change=changes.append)
        sidebar.view_grid_btn.invoke()
        self.assertEqual(changes, ["grid"])
        self.assertEqual(sidebar.view_mode, "grid")

    def test_clicking_the_active_view_does_not_re_notify(self):
        changes = []
        sidebar = Sidebar(self.root, view_mode="grid", on_view_change=changes.append)
        sidebar.view_grid_btn.invoke()
        self.assertEqual(changes, [])

    def test_mainbar_has_no_toolbar(self):
        """Mainbar renders project cards only."""
        mainbar = Mainbar(self.root)
        self.assertFalse(hasattr(mainbar, "view_list_btn"))
        self.assertFalse(hasattr(mainbar, "view_grid_btn"))


class TestGridColumns(unittest.TestCase):
    """Grid view uses a configurable column count (View > Grid)."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        self.mainbar = Mainbar(self.root, view_mode="grid", grid_columns=3)
        self.projects = [Project(id=i + 1, name=f"P{i}", path=f"/x/{i}")
                         for i in range(10)]
        self.mainbar.refresh(self.projects)
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def _rows(self):
        return [w for w in self.mainbar.inner.winfo_children()
                if isinstance(w, ttk.Frame) and w is not self.mainbar.empty_state]

    def test_default_is_three_columns(self):
        mainbar = Mainbar(self.root, view_mode="grid")
        self.assertEqual(mainbar.grid_columns, 3)

    def test_all_projects_rendered(self):
        self.assertEqual(len(list(self.mainbar._all_cards())), len(self.projects))

    def test_three_columns(self):
        self.mainbar.set_grid_columns(3)
        self.assertEqual([len(r.winfo_children()) for r in self._rows()], [3, 3, 3, 3])

    def test_four_columns(self):
        self.mainbar.set_grid_columns(4)
        self.assertEqual([len(r.winfo_children()) for r in self._rows()], [4, 4, 4])

    def test_six_columns(self):
        self.mainbar.set_grid_columns(6)
        self.assertEqual([len(r.winfo_children()) for r in self._rows()], [6, 6])

    def test_eight_columns(self):
        self.mainbar.set_grid_columns(8)
        self.assertEqual([len(r.winfo_children()) for r in self._rows()], [8, 8])

    def test_partial_last_row_keeps_its_columns(self):
        """A partially filled row still reserves every column (grid alignment)."""
        self.mainbar.refresh(self.projects[:4])
        self.assertEqual([len(r.winfo_children()) for r in self._rows()], [3, 3])

    def test_grid_columns_render_vertical_cards(self):
        cards = list(self.mainbar._all_cards())
        self.assertTrue(all(c.layout == "column" for c in cards))


class TestCardWidth(unittest.TestCase):
    """REGRESSION: the scrollable frame ignored the canvas width."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("900x600+50+50")
        self.root.deiconify()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def _mainbar(self, **kw):
        mainbar = Mainbar(self.root, view_mode="list", **kw)
        mainbar.refresh([Project(id=i + 1, name=f"P{i}", path=f"/x/{i}")
                         for i in range(5)])
        self.root.update()
        self.root.update_idletasks()
        self.root.lift()
        self.root.update()
        return mainbar

    def test_inner_frame_tracks_canvas_width(self):
        mainbar = self._mainbar()
        self.assertEqual(mainbar.inner.winfo_width(), mainbar.canvas.winfo_width())

    def test_list_cards_use_full_width(self):
        """Bootstrap card row: the card fills the row (card fills the parent)."""
        mainbar = self._mainbar()
        cards = list(mainbar._all_cards())
        self.assertTrue(all(c.winfo_width() == mainbar.canvas.winfo_width()
                            for c in cards))

    def test_list_cards_are_much_wider_than_before(self):
        """The cards used to collapse to their natural (~160px) width."""
        mainbar = self._mainbar()
        self.assertGreater(list(mainbar._all_cards())[0].winfo_width(), 300)

    def test_canvas_resize_keeps_inner_in_sync(self):
        mainbar = self._mainbar()
        mainbar.canvas.configure(width=500)
        self.root.update()
        # The canvas <Configure> handler keeps the window item width in sync
        self.assertEqual(mainbar.canvas.winfo_width(), mainbar.inner.winfo_width())


class TestGridCardAspectRatio(unittest.TestCase):
    """Grid cards are pinned to the 3:4 aspect ratio, text fits inside."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("1200x800+40+40")
        self.root.deiconify()          # the ratio needs real geometry
        setup_theme(self.root)
        self.mainbar = Mainbar(self.root, view_mode="grid", grid_columns=3)
        self.long_name = ("project-with-an-extremely-long-name-that-cannot-"
                          "possibly-fit-anywhere-at-all")
        self.long_desc = ("This is a very long description that keeps going and "
                          "going so that it has to wrap across several lines and "
                          "still not fit inside the card.")
        self.projects = [
            Project(id=1, name=self.long_name,
                    path="/tmp/a/very/deeply/nested/directory/structure/that/keeps/going",
                    description=self.long_desc),
            Project(id=2, name="short one", path="/tmp/2", description="short"),
        ]

    def tearDown(self):
        self.root.destroy()

    def _cards(self):
        return list(self.mainbar._all_cards())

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

    def _cells(self):
        cells = []
        for row in self.mainbar.inner.winfo_children():
            if row.winfo_class() != "TFrame" or row is self.mainbar.empty_state:
                continue
            cells.extend(row.winfo_children())
        return cells

    def test_every_card_keeps_the_ratio(self):
        self.mainbar.refresh(self.projects)
        self.root.update()
        for card in self._cards():
            width, height = card.winfo_width(), card.winfo_height()
            self.assertAlmostEqual(height, width * GRID_ASPECT_RATIO, delta=1,
                                   msg=f"{width}x{height} is not 3:4")

    def test_ratio_survives_every_column_count(self):
        for cols in (3, 4, 6, 8):
            self.mainbar.set_grid_columns(cols)
            self.root.update()
            for card in self._cards():
                width, height = card.winfo_width(), card.winfo_height()
                self.assertAlmostEqual(height, width * GRID_ASPECT_RATIO, delta=1,
                                       msg=f"cols={cols}: {width}x{height}")

    def test_ratio_survives_a_resize(self):
        self.mainbar.refresh(self.projects)
        for width in (700, 1000, 1300):
            self.mainbar.canvas.configure(width=width)
            self.root.update()
            for card in self._cards():
                self.assertAlmostEqual(card.winfo_height(),
                                      card.winfo_width() * GRID_ASPECT_RATIO,
                                      delta=1, msg=f"canvas {width}")

    def test_empty_cells_keep_the_ratio_too(self):
        self.mainbar.refresh([self.projects[0]])     # one card, 6 cells
        self.root.update()
        for cell in self._cells():
            self.assertAlmostEqual(cell.winfo_height(),
                                  cell.winfo_width() * GRID_ASPECT_RATIO,
                                  delta=1, msg="empty cell")

    def test_every_category_is_shown_on_a_card(self):
        """REGRESSION: the card dropped every category past the third one.

        Categories are not clamped - the card shows them all, and the grid
        cell grows for them.
        """
        cats = [f"key{i}:value{i}" for i in range(12)]
        project = Project(id=99, name="many", path="/tmp/many",
                          categories=cats)
        self.mainbar.refresh([project])
        self.root.update()
        card = self._cards()[0]
        self.assertEqual(sorted(c.cat for c in self._chips(card)),
                         sorted(cats),
                         "the card does not show every category")

    def test_the_grid_gutter_is_the_bootstrap_gutter(self):
        """The cards of a row are separated by the Bootstrap ``.g-4`` gutter."""
        self.mainbar.set_grid_columns(3)
        self.mainbar.refresh(self.projects)
        self.root.update()
        left, right = self._cards()[:2]
        distance = (right.winfo_rootx()
                    - (left.winfo_rootx() + left.winfo_width()))
        self.assertEqual(distance, Spacing.s4,
                         "the cards are not separated by the .g-4 gutter")

    def test_the_ratio_is_a_minimum_not_a_cap(self):
        """The cell is never shorter than the 3:4 ratio."""
        for cols in (3, 4, 6, 8):
            self.mainbar.set_grid_columns(cols)
            self.mainbar.refresh([self.projects[0]])
            self.root.update()
            card = self._cards()[0]
            ideal = card.winfo_width() * GRID_ASPECT_RATIO
            self.assertGreaterEqual(card.winfo_height(), ideal - 1,
                                    f"cols={cols}: the cell is shorter than the ratio")

    def test_the_grid_cell_grows_for_many_categories(self):
        """The 3:4 ratio is the minimum height - a full chip row needs room."""
        cats = [f"key{i}:value{i}" for i in range(40)]
        project = Project(id=99, name="many", path="/tmp/many",
                          categories=cats)
        for cols in (3, 4, 6, 8):
            self.mainbar.set_grid_columns(cols)
            self.mainbar.refresh([project])
            self.root.update()
            card = self._cards()[0]
            ideal = card.winfo_width() * GRID_ASPECT_RATIO
            self.assertGreater(card.winfo_height(), ideal,
                               f"cols={cols}: the cell did not grow for the chips")

    def test_the_chips_of_a_full_card_stay_inside_it(self):
        """Nothing may be clipped: every chip fits inside the card."""
        cats = [f"key{i}:value{i}" for i in range(40)]
        project = Project(id=99, name="many", path="/tmp/many",
                          categories=cats)
        for cols in (3, 4, 6, 8):
            self.mainbar.set_grid_columns(cols)
            self.mainbar.refresh([project])
            self.root.update()
            card = self._cards()[0]
            for chip in self._chips(card):
                self.assertLessEqual(
                    chip.winfo_y() + chip.winfo_height(), card.winfo_height(),
                    f"cols={cols}: a chip is clipped by the card")
                self.assertGreaterEqual(chip.winfo_width(), 1, "a chip is invisible")


class TestScrollAfterSearch(unittest.TestCase):
    """REGRESSION: the mainbar looked empty after a search.

    Tk keeps the old size of a canvas window item when the content gets
    shorter, so the scrollregion (and the scroll offset) stayed stale and
    the cards ended up outside the viewport.
    """

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("1200x800+40+40")
        self.root.deiconify()
        setup_theme(self.root)
        self.mainbar = Mainbar(self.root, view_mode="grid", grid_columns=3)
        self.projects = [Project(id=i + 1, name=f"P{i}", path=f"/x/{i}")
                         for i in range(30)]
        self.mainbar.refresh(self.projects)
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def _search(self, results=2):
        """Scroll to the last cards, then search (fewer results)."""
        self.mainbar.canvas.yview_moveto(1.0)
        self.root.update()
        self.mainbar.refresh(self.projects[:results])
        self.root.update()

    def test_the_cards_stay_visible_after_the_content_shrinks(self):
        self._search()
        canvas = self.mainbar.canvas
        card = next(iter(self.mainbar._all_cards()))
        self.assertGreaterEqual(card.winfo_rooty(), canvas.winfo_rooty(),
                                "the cards are scrolled out of the viewport")
        self.assertEqual(canvas.yview()[0], 0.0,
                         "the canvas is still scrolled away from the cards")

    def test_the_scrollregion_follows_the_content(self):
        self._search()
        region = [int(v) for v in
                  self.mainbar.canvas.cget("scrollregion").split()]
        self.assertEqual(region[3], self.mainbar.inner.winfo_reqheight(),
                         "the scrollregion is stale")

    def test_the_empty_state_is_visible(self):
        self.mainbar.refresh([])
        self.root.update()
        empty = self.mainbar.empty_state
        self.assertEqual(empty.winfo_manager(), "pack")
        self.assertGreater(empty.winfo_height(), 50,
                           "the empty state is collapsed")


class TestCardTextFitting(unittest.TestCase):
    """Title: ellipsis. Description: wrap + ellipsis. Hover: the full text."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("1200x800+40+40")
        self.root.deiconify()
        setup_theme(self.root)
        self.long_name = ("project-with-an-extremely-long-name-that-cannot-"
                          "possibly-fit-anywhere-at-all")
        self.long_desc = ("This is a very long description that keeps going and "
                          "going so that it has to wrap across several lines and "
                          "still not fit inside the card.")
        self.project = Project(
            id=1, name=self.long_name,
            path="/tmp/a/very/deeply/nested/directory/structure/that/keeps/going",
            description=self.long_desc)

    def tearDown(self):
        self.root.destroy()

    def _parts(self, card):
        labels = []

        def walk(widget):
            for child in widget.winfo_children():
                labels.append(child)
                walk(child)

        walk(card)
        return {
            "title": next(l for l in labels if l.cget("style") == "CardTitle.TLabel"),
            "path": next(l for l in labels if l.cget("style") == "CardSubtitle.TLabel"),
            "desc": [l for l in labels if isinstance(l, WrapEllipsisLabel)],
        }

    def test_long_text_is_truncated_in_a_narrow_grid_card(self):
        mainbar = Mainbar(self.root, view_mode="grid", grid_columns=4)
        mainbar.refresh([self.project])
        self.root.update()
        card = mainbar._all_cards().__next__()
        parts = self._parts(card)

        self.assertIsInstance(parts["title"], EllipsisLabel)
        self.assertTrue(parts["title"].cget("text").endswith("..."),
                        parts["title"].cget("text"))
        self.assertTrue(parts["path"].cget("text").endswith("..."),
                        parts["path"].cget("text"))

    def test_hover_title_shows_the_whole_text(self):
        mainbar = Mainbar(self.root, view_mode="grid", grid_columns=4)
        mainbar.refresh([self.project])
        self.root.update()
        parts = self._parts(mainbar._all_cards().__next__())
        self.assertEqual(parts["title"].tip.text, self.long_name)
        self.assertEqual(parts["path"].tip.text, self.project.path)
        self.assertEqual(parts["desc"][0].tip.text, self.long_desc)

    def test_description_wraps_and_is_clamped(self):
        mainbar = Mainbar(self.root, view_mode="grid", grid_columns=4)
        mainbar.refresh([self.project])
        self.root.update()
        desc = self._parts(mainbar._all_cards().__next__())["desc"][0]
        text = desc.cget("text")
        self.assertGreater(len(text.splitlines()), 1, "must wrap")
        self.assertLessEqual(len(text.splitlines()), DESCRIPTION_MAX_LINES,
                             "must clamp")
        self.assertTrue(text.rstrip().endswith("..."), text)

    def test_text_that_fits_is_not_touched(self):
        mainbar = Mainbar(self.root, view_mode="list")
        mainbar.refresh([Project(id=2, name="short one", path="/tmp/2",
                                  description="short")])
        self.root.update()
        parts = self._parts(mainbar._all_cards().__next__())
        self.assertEqual(parts["title"].cget("text"), "short one")
        self.assertEqual(parts["desc"][0].cget("text"), "short")

    def test_empty_description_has_no_label(self):
        mainbar = Mainbar(self.root, view_mode="list")
        mainbar.refresh([Project(id=3, name="nodesc", path="/tmp/3", description="")])
        self.root.update()
        parts = self._parts(mainbar._all_cards().__next__())
        self.assertEqual(parts["desc"], [])


class TestViewsAreDifferent(unittest.TestCase):
    """REGRESSION: list and grid looked identical."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        self.mainbar = Mainbar(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_list_uses_card_rows(self):
        self.mainbar.set_view_mode("list")
        self.mainbar.refresh([Project(id=i + 1, name=f"P{i}", path=f"/x/{i}")
                              for i in range(3)])
        cards = list(self.mainbar._all_cards())
        self.assertTrue(all(c.layout == "row" for c in cards))
        # card row = lead | body | actions
        self.assertEqual(len(cards[0].winfo_children()), 3)

    def test_grid_uses_vertical_cards(self):
        self.mainbar.set_view_mode("grid")
        self.mainbar.refresh([Project(id=i + 1, name=f"P{i}", path=f"/x/{i}")
                              for i in range(3)])
        cards = list(self.mainbar._all_cards())
        self.assertTrue(all(c.layout == "column" for c in cards))

    def test_switching_view_rerenders(self):
        self.mainbar.set_view_mode("list")
        self.mainbar.refresh([Project(id=i + 1, name=f"P{i}", path=f"/x/{i}")
                              for i in range(4)])
        list_layouts = {c.layout for c in self.mainbar._all_cards()}
        self.mainbar.set_view_mode("grid")
        grid_layouts = {c.layout for c in self.mainbar._all_cards()}
        self.assertEqual(list_layouts, {"row"})
        self.assertEqual(grid_layouts, {"column"})


class TestCategoryContrast(unittest.TestCase):
    """REGRESSION: category chips used a hue on a tint of that same hue."""

    def test_category_pair_is_readable(self):
        for key in ("language", "framework", "status", "database", "build", "nope"):
            fg, bg = category_colors(key)
            self.assertGreaterEqual(_contrast(fg, bg), 4.5,
                                    f"{key}: {fg} on {bg} is unreadable")

    def test_category_pair_is_stable(self):
        self.assertEqual(category_colors("language"), category_colors("language"))


class TestViewPreferencePersistence(unittest.TestCase):
    """view_mode / grid_columns are settings (SSoT = db)."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        set_setting("view_mode", "list")
        set_setting("grid_columns", "3")
        conn = get_conn()
        conn.execute("DELETE FROM categories")
        conn.execute("DELETE FROM projects")
        conn.commit()
        for i in range(4):
            create_project(f"P{i}", f"/tmp/view-pref-{i}")
        from app.i18n import set_language
        set_language("en")

    def tearDown(self):
        if self.root is not None:
            self.root.destroy()
        set_setting("view_mode", "list")
        set_setting("grid_columns", "3")

    def _app(self):
        from app.ui.windows import ProdexApp
        self.root.deiconify()
        self.root.update_idletasks()
        return ProdexApp(self.root)

    def test_view_mode_round_trip(self):
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        app._set_view_mode("grid")
        self.assertEqual(get_setting("view_mode"), "grid")
        self.assertEqual(app.mainbar.view_mode, "grid")
        self.assertEqual(app.sidebar.view_mode, "grid")
        self.root.destroy()

        root2 = tk.Tk()
        root2.withdraw()
        app2 = ProdexApp(root2)
        self.assertEqual(app2.view_mode, "grid")
        self.assertEqual(app2.mainbar.view_mode, "grid")
        self.assertEqual(app2.sidebar.view_list_btn.cget("style"), "Toggle.TButton")
        self.assertEqual(app2.sidebar.view_grid_btn.cget("style"), "Accent.Toggle.TButton")
        root2.destroy()
        self.root = None

    def test_grid_columns_round_trip(self):
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        app._set_grid_columns(8)
        self.assertEqual(get_setting("grid_columns"), "8")
        self.assertEqual(app.mainbar.grid_columns, 8)
        self.root.destroy()

        root2 = tk.Tk()
        root2.withdraw()
        app2 = ProdexApp(root2)
        self.assertEqual(app2.grid_columns, 8)
        root2.destroy()
        self.root = None

    def test_sidebar_toggle_drives_app(self):
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        app.sidebar.view_grid_btn.invoke()
        self.assertEqual(app.view_mode, "grid")
        self.assertEqual(app.mainbar.view_mode, "grid")
        self.assertEqual(get_setting("view_mode"), "grid")

    def test_grid_submenu_is_under_view(self):
        from app.ui.windows import ProdexApp, GRID_COLUMN_OPTIONS
        app = ProdexApp(self.root)
        self.assertEqual(GRID_COLUMN_OPTIONS, (3, 4, 6, 8))
        labels = []
        self._collect_grid_labels(app, labels)
        self.assertEqual(sorted(labels), ["3 Columns", "4 Columns",
                                         "6 Columns", "8 Columns"])

    def test_radio_buttons_share_a_variable_and_mark_the_active_one(self):
        """REGRESSION: the menu radios used to be added without a `variable`,
        so no entry ever showed as selected."""
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        app._set_view_mode("grid")
        app._set_grid_columns(6)

        entries = []

        def collect(menu):
            for index in range(menu.index("end") + 1):
                kind = menu.type(index)
                if kind == "separator":
                    continue
                if kind == "cascade":
                    collect(menu.nametowidget(menu.entrycget(index, "menu")))
                elif kind == "radiobutton":
                    entries.append((str(menu.entrycget(index, "label")),
                                    str(menu.entrycget(index, "variable")),
                                    str(menu.entrycget(index, "value"))))

        collect(app.root.nametowidget(app.root.cget("menu")))

        # Every radiobutton is wired to a shared variable
        self.assertTrue(entries)
        self.assertTrue(all(variable for _, variable, _ in entries))
        # ... and the active entry of each group is the selected one
        for var, active, expected in (
                (str(app._view_mode_var), app.view_mode, "Grid View"),
                (str(app._grid_cols_var), str(app.grid_columns), "6 Columns")):
            selected = {label for label, v, value in entries
                        if v == var and value == active}
            self.assertEqual(selected, {expected})

    @staticmethod
    def _collect_grid_labels(app, out):
        """Walk View > Grid and collect the radiobutton labels."""
        menu_bar = app.root.nametowidget(app.root.cget("menu"))
        for index in range(menu_bar.index("end") + 1):
            if menu_bar.type(index) != "cascade":
                continue
            cascade = menu_bar.nametowidget(menu_bar.entrycget(index, "menu"))
            for sub in range(cascade.index("end") + 1):
                if cascade.type(sub) != "cascade":
                    continue
                if cascade.entrycget(sub, "label") != "Grid":
                    continue
                grid_menu = cascade.nametowidget(cascade.entrycget(sub, "menu"))
                for entry in range(grid_menu.index("end") + 1):
                    if grid_menu.type(entry) == "radiobutton":
                        out.append(grid_menu.entrycget(entry, "label"))


if __name__ == "__main__":
    unittest.main(verbosity=2)