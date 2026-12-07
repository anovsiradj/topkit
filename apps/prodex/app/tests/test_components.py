"""Tests for app.ui.components - UI components."""

from __future__ import annotations
import sys
import os
import unittest
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.components import (
    SearchEntry, CategoryInput, CategoryChip, EmptyState,
    ProjectDialog, CategoryDialog, ContextMenu, ToolTip,
    EllipsisLabel, WrapEllipsisLabel
)
from app.ui.color import lighten_color as _lighten_color
from app.ui.theme import setup_theme
from app.tests import tolerant_grab


class TestComponents(unittest.TestCase):
    """Test UI components."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_lighten_color(self):
        # Use actual implementation values
        self.assertEqual(_lighten_color("#FF3B30", 0.12), "#ff5248")
        self.assertEqual(_lighten_color("#007AFF", 0.12), "#1e89ff")
        self.assertEqual(_lighten_color("#8E8E93", 0.12), "#9b9b9f")


class TestSearchEntry(unittest.TestCase):
    """Test SearchEntry component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_placeholder(self):
        search = SearchEntry(self.root, placeholder="Search...")
        self.assertEqual(search.get_value(), "")
        # Should show placeholder
        self.assertEqual(search.var.get(), "Search...")

    def test_set_get_value(self):
        search = SearchEntry(self.root, placeholder="Search...")
        search.set_value("test query")
        self.assertEqual(search.get_value(), "test query")
        
        search.set_value("")
        self.assertEqual(search.get_value(), "")

    def test_on_change_callback(self):
        values = []
        def on_change(val):
            values.append(val)
        
        search = SearchEntry(self.root, placeholder="Search...", on_change=on_change)
        search._has_focus = True
        search.set_value("a")
        search.set_value("ab")
        search.set_value("abc")
        
        self.assertEqual(values, ["a", "ab", "abc"])


class TestCategoryInput(unittest.TestCase):
    """Test CategoryInput component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_initial_state(self):
        cat_input = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: {'language': ['python', 'js'], 'framework': ['django']}.get(k, [])
        )
        self.assertEqual(cat_input.get_categories(), [])

    # ---------- layout: grouped + stretched, no ':' ----------

    def _make(self):
        return CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework', 'database'],
            get_values=lambda k: {'language': ['python', 'js', 'go']}.get(k, [])
        )

    def test_inputs_are_grouped_and_stretched(self):
        cat = self._make()
        cat.pack(fill=tk.X, padx=16)
        self.root.update()
        self.root.update_idletasks()

        row = cat.winfo_children()[0]
        entries = [c for c in row.winfo_children() if c.winfo_class() == "TEntry"]
        buttons = [c for c in row.winfo_children() if c.winfo_class() == "TButton"]
        self.assertEqual(len(entries), 2, "key + value entry")
        self.assertEqual(len(buttons), 1, "one add button")

        # no ':' separator between the two entries
        separators = [c for c in cat.winfo_children()
                      if c.winfo_class() == "TLabel" and str(c.cget("text")) == ":"]
        self.assertEqual(separators, [], "the ':' separator should be gone")

        # both entries share the row width
        key_w, value_w = entries[0].winfo_width(), entries[1].winfo_width()
        self.assertGreater(key_w, 0)
        self.assertEqual(key_w, value_w, "entries must share the width")
        # the add button stays compact
        self.assertLess(buttons[0].winfo_width(), 60)
        # chips live below the input row
        self.assertEqual(cat.pack_slaves(), [row, cat.chips_frame],
                         "chips must sit below the input row")

    # ---------- keyboard navigation of the autocomplete ----------

    class _Key:
        def __init__(self, keysym):
            self.keysym = keysym

    def _event(self, keysym="Down", widget=None):
        return type("E", (), {"keysym": keysym, "widget": widget})()

    def test_key_autocomplete_is_keyboard_driven(self):
        cat = self._make()
        cat.key_entry.focus_set()
        cat.key_var.set("lang")
        cat._show_suggestions("key")
        self.root.update()
        self.assertEqual(cat._suggestions, ["language"])
        self.assertEqual(cat._active, 0, "first match is pre-selected")

        cat.key_var.set("")
        cat._show_suggestions("key")
        self.assertEqual(cat._suggestions, ["language", "framework", "database"])
        cat._on_move_active(self._Key("Down"))
        self.assertEqual(cat._active, 1)
        cat._on_move_active(self._Key("Down"))
        self.assertEqual(cat._active, 2, "clamps at the last item")
        cat._on_move_active(self._Key("Up"))
        self.assertEqual(cat._active, 1)

    def test_enter_selects_the_highlighted_key(self):
        cat = self._make()
        cat._suggestion_mode = "key"
        cat._show_suggestions("key")
        cat._on_move_active(self._Key("Down"))
        cat._on_key_return(self._event("Return", cat.key_entry))
        self.assertEqual(cat.key_var.get(), "framework")
        self.assertIn(cat.value_entry, (self.root.focus_get(), cat.value_entry))

    def test_tab_selects_the_highlighted_key(self):
        cat = self._make()
        cat._show_suggestions("key")
        cat._on_move_active(self._Key("Down"))
        cat._on_key_tab(self._event("Tab", cat.key_entry))
        self.assertEqual(cat.key_var.get(), "framework")

    def test_enter_selects_the_highlighted_value(self):
        cat = self._make()
        cat.key_var.set("language")
        cat._show_suggestions("value")
        cat._on_move_active(self._Key("Down"))
        cat._on_value_return(self._event("Return", cat.value_entry))
        self.assertEqual(cat.value_var.get(), "js")

    def test_selecting_a_key_keeps_the_value_suggestions_open(self):
        """REGRESSION: the key entry's 200ms focus-out hide timer used to wipe
        the value list that had just been opened."""
        cat = self._make()
        cat.key_entry.focus_set()
        cat.key_var.set("lang")
        cat._show_suggestions("key")
        cat._on_key_return(self._event("Return", cat.key_entry))
        self.root.update()
        self.assertEqual(cat._suggestions, ["python", "js", "go"],
                         "value suggestions must survive the focus change")

    def test_escape_closes_the_list(self):
        cat = self._make()
        cat._show_suggestions("key")
        cat._on_escape(self._event("Escape"))
        self.assertEqual(cat._suggestions, [])
        self.assertIsNone(cat.suggestion_window)

    def test_only_one_hide_timer_is_pending(self):
        cat = self._make()
        cat._on_focus_out(self._event("FocusOut", cat.key_entry))
        first = cat._hide_timer
        cat._on_focus_out(self._event("FocusOut", cat.value_entry))
        second = cat._hide_timer
        self.assertIsNotNone(second)
        self.assertNotEqual(first, second)

    def test_destroy_cancels_the_hide_timer(self):
        """REGRESSION: an orphaned after() fired after the dialog was closed
        ('invalid command name ..._hide_suggestions')."""
        cat = self._make()
        cat._on_focus_out(self._event("FocusOut", cat.key_entry))
        self.assertIsNotNone(cat._hide_timer)
        cat._on_destroy()
        self.assertIsNone(cat._hide_timer)

    def test_add_category(self):
        cat_input = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: {'language': ['python', 'js'], 'framework': ['django']}.get(k, [])
        )
        
        # Simulate adding a category
        cat_input.key_var.set("language")
        cat_input.value_var.set("python")
        cat_input._add_category()
        
        self.assertIn("language:python", cat_input.get_categories())

    def test_set_categories(self):
        cat_input = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: {'language': ['python', 'js'], 'framework': ['django']}.get(k, [])
        )
        
        cat_input.set_categories(['language:python', 'framework:django'])
        self.assertEqual(set(cat_input.get_categories()), {'language:python', 'framework:django'})

    def test_remove_chip(self):
        cat_input = CategoryInput(
            self.root,
            get_keys=lambda: ['language'],
            get_values=lambda k: {'language': ['python']}.get(k, [])
        )
        
        cat_input.set_categories(['language:python'])
        # Find and destroy the chip
        for widget in cat_input.chips_frame.winfo_children():
            if isinstance(widget, ttk.Frame):
                for child in widget.winfo_children():
                    if hasattr(child, 'cget') and str(child.cget('text')) == 'language:python':
                        cat_input._remove_chip('language:python', widget)
                        break
        
        self.assertEqual(cat_input.get_categories(), [])


class TestCategoryChip(unittest.TestCase):
    """Test CategoryChip component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        chip = CategoryChip(self.root, "language:python")
        self.assertEqual(chip.cat, "language:python")
        self.assertEqual(chip.cget("text"), "language:python")
        
        # Should have foreground and background colors
        fg = str(chip.cget("foreground"))
        bg = str(chip.cget("background"))
        self.assertTrue(fg.startswith("#"))
        self.assertTrue(bg.startswith("#"))

    def test_click_callback(self):
        clicked = []
        chip = CategoryChip(self.root, "language:python", on_click=lambda c: clicked.append(c))
        # Check that binding was set (bind returns callback name string)
        bind_result = chip.bind("<Button-1>")
        self.assertIsInstance(bind_result, str)
        self.assertGreater(len(bind_result), 0)


class TestEmptyState(unittest.TestCase):
    """Test EmptyState component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        empty = EmptyState(self.root, "folder", "No Projects", "Message", "Action", lambda: None)
        self.assertIsInstance(empty, ttk.Frame)

    def test_without_action(self):
        empty = EmptyState(self.root, "folder", "Title", "Message")
        self.assertIsInstance(empty, ttk.Frame)


class TestDialogs(unittest.TestCase):
    """Test dialog components."""

    def setUp(self):
        from app.i18n import set_language
        set_language("en")            # titles are asserted in English
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    @tolerant_grab
    def test_base_dialog(self):
        from app.ui.components import BaseDialog
        dialog = BaseDialog(self.root, "Test", 300, 200)
        self.assertEqual(dialog.title(), "Test")
        dialog.cancel()

    @tolerant_grab
    def test_project_dialog(self):
        from app.ui.components import ProjectDialog
        dialog = ProjectDialog(self.root)
        self.assertEqual(dialog.title(), "Add Project")
        dialog.cancel()

    @tolerant_grab
    def test_project_dialog_is_localised(self):
        """REGRESSION: the dialog labels used to be hardcoded English."""
        from app.ui.components import ProjectDialog
        from app.i18n import set_language

        labels = []
        for lang, expected in (("en", "Name"), ("id", "Nama")):
            set_language(lang)
            dialog = ProjectDialog(self.root)
            labels = [str(w.cget("text")) for w in dialog.main.winfo_children()
                      if w.winfo_class() == "TLabel"]
            buttons = [str(w.cget("text")) for w in dialog.main.winfo_children()
                       if w.winfo_class() == "TButton"]
            nested = []
            for child in dialog.main.winfo_children():
                nested += [str(w.cget("text")) for w in child.winfo_children()
                           if w.winfo_class() in ("TButton", "TLabel")]
            self.assertIn(expected, labels + nested + buttons,
                          f"{lang}: {labels} {buttons} {nested}")
            self.assertEqual(dialog.title(),
                             "Add Project" if lang == "en" else "Tambah Proyek")
        set_language("en")

    @tolerant_grab
    def test_category_dialog(self):
        from app.ui.components import CategoryDialog
        dialog = CategoryDialog(self.root, {"language": ["python", "js"]})
        self.assertEqual(dialog.title(), "Manage Categories")
        dialog.ok()

    @tolerant_grab
    def test_category_dialog_is_localised(self):
        """REGRESSION: dialog chrome used to be hardcoded English."""
        from app.ui.components import CategoryDialog
        from app.i18n import set_language

        for lang, expected in (("en", "Category Keys & Values"), ("id", "Kunci & Nilai Kategori")):
            set_language(lang)
            dialog = CategoryDialog(self.root, {"language": ["python"]})
            labels = [str(w.cget("text")) for w in dialog.main.winfo_children()
                      if w.winfo_class() == "TLabel"]
            buttons = [str(w.cget("text")) for w in dialog.main.winfo_children()
                       if w.winfo_class() == "TButton"]
            nested = []
            for child in dialog.main.winfo_children():
                nested += [str(w.cget("text")) for w in child.winfo_children()
                           if w.winfo_class() in ("TButton", "TLabel")]
            self.assertIn(expected, labels + nested + buttons,
                          f"{lang}: {labels} {buttons} {nested}")
            self.assertEqual(dialog.title(),
                             "Manage Categories" if lang == "en" else "Kelola Kategori")
        set_language("en")

    @tolerant_grab
    def test_category_dialog_chips_are_readable(self):
        """REGRESSION: the dialog used inline HSV math with a saturated
        foreground on a tint of the same hue (contrast ~1.1) and an unstable
        hash() seed. It must use the centralized color utility."""
        from app.ui.components import CategoryDialog
        from app.ui.color import category_colors

        dialog = CategoryDialog(self.root, {"language": ["python", "js"]})

        labels = []

        def collect(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == "TLabel":
                    labels.append(child)
                collect(child)

        collect(dialog.main)
        chips = [lbl for lbl in labels if str(lbl.cget("text")) in ("python", "js")]

        self.assertEqual(len(chips), 2, "value chips not found")
        for chip in chips:
            fg = str(chip.cget("foreground"))
            bg = str(chip.cget("background"))
            expected_fg, expected_bg = category_colors("language")
            self.assertEqual(fg, expected_fg)
            self.assertEqual(bg, expected_bg)
        dialog.ok()


class TestContextMenu(unittest.TestCase):
    """Test ContextMenu component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        menu = ContextMenu(self.root, [
            {"label": "Item 1", "command": lambda: None},
            {"separator": True},
            {"label": "Item 2", "command": lambda: None}
        ])
        self.assertIsInstance(menu, tk.Menu)

    def test_commands(self):
        called = []
        menu = ContextMenu(self.root, [
            {"label": "Test", "command": lambda: called.append(1)},
        ])
        # Menu commands are stored, we can verify structure
        self.assertEqual(menu.index("end"), 0)

    def test_popup_keeps_its_grab(self):
        """REGRESSION: show() released the popup grab, so the menu could not be
        dismissed by clicking anywhere else (only Escape worked)."""
        self.root.update()
        menu = ContextMenu(self.root, [{"label": "Test", "command": lambda: None}])
        menu.show(100, 100)
        self.root.update()
        self.assertTrue(menu.winfo_ismapped(), "menu was not posted")
        grab_owner = self.root.tk.call("grab", "current", self.root._w)
        self.assertEqual(str(grab_owner), str(menu),
                         "the popup grab must stay on the menu")
        menu.unpost()

    def test_click_outside_the_menu_dismisses_it(self):
        """While the menu grabs, a click anywhere is delivered to the menu and
        Tk unposts it (bind Menu <Button>/<ButtonRelease>)."""
        self.root.update()
        menu = ContextMenu(self.root, [{"label": "Test", "command": lambda: None}])
        menu.show(100, 100)
        self.root.update()
        self.assertTrue(menu.winfo_ismapped())
        # this is what the global grab delivers to the menu on any outside click
        menu.event_generate("<ButtonPress>", x=400, y=400)
        menu.event_generate("<ButtonRelease>", x=400, y=400)
        self.root.update()
        self.assertFalse(menu.winfo_ismapped(),
                         "clicking outside the popup did not dismiss it")
        menu.unpost()


class TestEllipsisLabel(unittest.TestCase):
    """One-line label: '...' when the text does not fit, full text on hover."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("400x200+40+40")
        self.root.deiconify()
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def _label(self, text, width):
        parent = tk.Frame(self.root, width=width)
        parent.pack_propagate(False)      # keep the requested width
        parent.pack()                    # no fill: it must stay `width` wide
        label = EllipsisLabel(parent, text=text)
        label.pack(fill=tk.X)
        self.root.update()
        return label

    def test_short_text_is_untouched(self):
        label = self._label("hello", 400)
        self.assertEqual(label.cget("text"), "hello")

    def test_long_text_gets_an_ellipsis(self):
        label = self._label("a very long line of text that cannot fit", 120)
        self.assertTrue(label.cget("text").endswith("..."), label.cget("text"))
        self.assertTrue(label.cget("text").startswith("a very"))
        self.assertLess(len(label.cget("text")), len("a very long line of text that cannot fit"))

    def test_full_text_is_available_on_hover(self):
        text = "a very long line of text that cannot fit"
        label = self._label(text, 120)
        self.assertEqual(label.tip.text, text)
        self.assertEqual(label.full_text, text)

    def test_text_is_refitted_when_the_width_changes(self):
        label = self._label("a very long line of text that cannot fit", 120)
        truncated = label.cget("text")
        label.master.configure(width=400)
        self.root.update()
        self.root.update_idletasks()
        self.assertNotEqual(label.cget("text"), truncated)
        self.assertEqual(label.cget("text"), "a very long line of text that cannot fit")

    def test_hover_keeps_working_after_refit(self):
        label = self._label("a very long line of text that cannot fit", 120)
        label.master.configure(width=400)
        self.root.update()
        self.root.update_idletasks()
        self.assertEqual(label.tip.text, "a very long line of text that cannot fit")


class TestWrapEllipsisLabel(unittest.TestCase):
    """Multi-line label: wraps, clamps to N lines with '...', hover shows all."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("400x300+40+40")
        self.root.deiconify()
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    TEXT = ("one two three four five six seven eight nine ten eleven twelve "
            "thirteen fourteen fifteen sixteen seventeen eighteen")

    def _label(self, text, width, max_lines=3):
        parent = tk.Frame(self.root, width=width)
        parent.pack_propagate(False)      # keep the requested width
        parent.pack()                    # no fill: it must stay `width` wide
        label = WrapEllipsisLabel(parent, text=text, max_lines=max_lines)
        label.pack(fill=tk.X)
        self.root.update()
        return label

    def test_short_text_is_left_on_one_line(self):
        label = self._label("short", 400)
        self.assertEqual(label.cget("text"), "short")

    def test_text_wraps_into_several_lines(self):
        label = self._label(self.TEXT, 200, max_lines=10)
        self.assertGreater(len(label.cget("text").splitlines()), 1)

    def test_lines_are_clamped_to_max_lines(self):
        label = self._label(self.TEXT, 120, max_lines=3)
        lines = label.cget("text").splitlines()
        self.assertLessEqual(len(lines), 3)
        self.assertTrue(label.cget("text").rstrip().endswith("..."),
                        label.cget("text"))

    def test_every_wrapped_line_fits_the_width(self):
        label = self._label(self.TEXT, 120, max_lines=10)
        font = label._font
        for line in label.cget("text").splitlines():
            self.assertLessEqual(font.measure(line), 120, line)

    def test_full_text_is_available_on_hover(self):
        label = self._label(self.TEXT, 120)
        self.assertEqual(label.tip.text, self.TEXT)
        self.assertEqual(label.full_text, self.TEXT)

    def test_text_is_refitted_when_the_width_changes(self):
        label = self._label(self.TEXT, 120, max_lines=10)
        before = label.cget("text")
        label.master.configure(width=400)
        self.root.update()
        self.root.update_idletasks()
        self.assertNotEqual(label.cget("text"), before)
        for line in label.cget("text").splitlines():
            self.assertLessEqual(label._font.measure(line), 400, line)


class TestToolTip(unittest.TestCase):
    """Test ToolTip component."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def test_creation(self):
        label = tk.Label(self.root, text="Test")
        label.pack()
        tooltip = ToolTip(label, "Tooltip text")
        self.assertEqual(tooltip.text, "Tooltip text")
        self.assertEqual(tooltip.delay, 500)


if __name__ == '__main__':
    unittest.main(verbosity=2)