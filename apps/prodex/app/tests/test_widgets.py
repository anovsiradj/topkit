"""Tests for app.ui.widgets - reusable UI widgets."""

from __future__ import annotations
import sys
import os
import unittest
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.widgets import (
    SearchEntry, CategoryInput, CategoryChip, EmptyState,
    ProjectDialog, CategoryDialog, ContextMenu, ToolTip,
    EllipsisLabel, WrapEllipsisLabel, Debouncer, FlowFrame
)
from app.ui.color import lighten_color as _lighten_color
from app.ui.theme import setup_theme, Spacing
from app.tests import tolerant_grab


class TestFlowFrame(unittest.TestCase):
    """The flow lays its children out with the Bootstrap gap."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("400x300+40+40")
        setup_theme(self.root)
        self.flow = FlowFrame(self.root)
        # placed (not packed): the flow needs a known width to lay the
        # children out on its own
        self.flow.place(x=0, y=0, width=400, height=200)

    def tearDown(self):
        self.root.destroy()

    def _labels(self, texts):
        labels = []
        for text in texts:
            label = ttk.Label(self.flow, text=text)
            label.pack()
            self.flow.add(label)
            labels.append(label)
        self.root.update()
        return labels

    def test_the_gap_is_the_bootstrap_gap(self):
        self.assertEqual(self.flow.gap, Spacing.s2)

    def test_the_children_are_separated_by_the_gap(self):
        first, second = self._labels(["one", "two"])[:2]
        distance = second.winfo_x() - (first.winfo_x() + first.winfo_width())
        self.assertEqual(distance, Spacing.s2)

    def test_the_wrapped_rows_are_separated_by_the_gap(self):
        """A wrapped row starts one gap below the previous one."""
        labels = self._labels(["one", "two", "three"])
        # only the first label fits, so the second one starts a new row
        self.flow.place_configure(width=labels[0].winfo_reqwidth() + Spacing.s2)
        self.root.update()
        self.assertGreater(labels[1].winfo_y(), labels[0].winfo_y(),
                           "the second label did not wrap")
        distance = labels[1].winfo_y() - (labels[0].winfo_y()
                                          + labels[0].winfo_height())
        self.assertEqual(distance, Spacing.s2)

    def test_a_removed_child_leaves_no_gap(self):
        """A destroyed child is taken out of the flow."""
        labels = self._labels(["one", "two", "three"])
        labels[1].destroy()
        self.root.update()
        remaining = [w for w in self.flow.winfo_children() if w.winfo_exists()]
        self.assertEqual(len(remaining), 2, "the destroyed child is still there")
        distance = (remaining[1].winfo_x()
                    - (remaining[0].winfo_x() + remaining[0].winfo_width()))
        self.assertEqual(distance, Spacing.s2,
                         "the gap of the removed child is still there")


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

    def test_on_change_is_debounced(self):
        """The callback reports the last value of a burst, not every keystroke."""
        values = []
        def on_change(val):
            values.append(val)

        search = SearchEntry(self.root, placeholder="Search...",
                             on_change=on_change, debounce_ms=10)
        search._has_focus = True
        search.set_value("a")
        search.set_value("ab")
        search.set_value("abc")

        self.assertEqual(values, [], "the callback must not fire per keystroke")
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(values, ["abc"])

    def test_a_programmatic_value_is_reported_without_the_focus(self):
        """The click-outside blur makes the unfocused state the normal one -
        a programmatic change still has to reach the app."""
        values = []
        search = SearchEntry(self.root, placeholder="Search...",
                             on_change=values.append, debounce_ms=10)
        search.set_value("abc")
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(values, ["abc"])

    def test_the_placeholder_is_not_reported(self):
        values = []
        search = SearchEntry(self.root, placeholder="Search...",
                             on_change=values.append, debounce_ms=10)
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(values, [])

    def test_the_placeholder_is_not_reported_when_the_focus_leaves(self):
        """Focusing and leaving the empty entry shows the placeholder again -
        that is not a change of the query."""
        values = []
        search = SearchEntry(self.root, placeholder="Search...",
                             on_change=values.append, debounce_ms=10)
        search._on_focus_in(None)
        search._on_focus_out(None)
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(values, [])

    def test_on_change_waits_for_the_debounce_window(self):
        values = []
        search = SearchEntry(self.root, placeholder="Search...",
                             on_change=values.append, debounce_ms=5000)
        search._has_focus = True
        search.set_value("abc")
        self.root.update()
        self.assertEqual(values, [])

    def test_clearing_the_search_reports_an_empty_query(self):
        """The placeholder is shown again when the box is emptied - that must
        not be reported as the query."""
        values = []
        search = SearchEntry(self.root, placeholder="Search...",
                             on_change=values.append, debounce_ms=10)
        search._has_focus = True
        search.set_value("abc")
        search.set_value("")
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(values, [""])


class TestDebouncer(unittest.TestCase):
    """Debouncer - one callback per burst of input."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_only_the_last_call_is_delivered(self):
        calls = []
        debouncer = Debouncer(self.root, calls.append, delay_ms=10)
        for value in ("a", "ab", "abc"):
            debouncer.schedule(value)
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(calls, ["abc"])

    def test_cancel_drops_the_pending_call(self):
        calls = []
        debouncer = Debouncer(self.root, calls.append, delay_ms=10)
        debouncer.schedule("a")
        debouncer.cancel()
        time.sleep(0.05)
        self.root.update()
        self.assertEqual(calls, [])


class TestCategoryInput(unittest.TestCase):
    """Test CategoryInput component (datalist-like: free text with filtered suggestions)."""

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

    # ---------- datalist-like suggestions (no keyboard navigation) ----------

    class _Event:
        def __init__(self, keysym="", widget=None):
            self.keysym = keysym
            self.widget = widget

    def test_suggestions_filter_as_you_type(self):
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework', 'database', 'runtime'],
            get_values=lambda k: {'language': ['python', 'javascript', 'go', 'rust']}.get(k, [])
        )
        cat.key_entry.focus_set()
        cat.key_var.set("lang")
        cat._show_suggestions("key")
        self.root.update()
        # suggestions filter by substring match
        self.assertEqual(cat._suggestions, ["language"])
        
        cat.key_var.set("frame")
        cat._show_suggestions("key")
        self.root.update()
        self.assertEqual(cat._suggestions, ["framework"])
        
        cat.key_var.set("")
        cat._show_suggestions("key")
        self.root.update()
        # all keys shown when empty query
        self.assertEqual(set(cat._suggestions), {"language", "framework", "database", "runtime"})

    def test_suggestions_are_debounced(self):
        """The suggestion popup waits for the typing to settle."""
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: [],
        )
        cat.key_var.set("lang")
        for keysym in ("l", "a", "n", "g"):
            cat._on_key_release(self._Event(keysym=keysym))
        self.root.update()
        self.assertIsNone(cat.suggestion_window,
                          "the popup must not be rebuilt per keystroke")

        time.sleep(0.25)
        self.root.update()
        self.assertIsNotNone(cat.suggestion_window)
        self.assertEqual(cat._suggestions, ["language"])

    def test_value_suggestions_filter_by_key(self):
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: {'language': ['python', 'javascript', 'go', 'rust']}.get(k, [])
        )
        cat.key_var.set("language")
        cat.value_var.set("py")
        cat._show_suggestions("value")
        self.root.update()
        self.assertEqual(cat._suggestions, ["python"])
        
        cat.value_var.set("ja")
        cat._show_suggestions("value")
        self.root.update()
        self.assertEqual(cat._suggestions, ["javascript"])
        
        cat.value_var.set("")
        cat._show_suggestions("value")
        self.root.update()
        self.assertEqual(set(cat._suggestions), {"python", "javascript", "go", "rust"})

    def test_click_suggestion_fills_entry(self):
        """Clicking a suggestion fills the entry (datalist-like)."""
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: {'language': ['python', 'javascript']}.get(k, [])
        )
        cat.key_var.set("lang")
        cat._show_suggestions("key")
        self.root.update()
        
        # Simulate clicking the "language" suggestion (index 0)
        cat._pick(0)
        self.assertEqual(cat.key_var.get(), "language")
        # After picking key, focus moves to value entry and mode changes to "value"
        self.assertEqual(cat._suggestion_mode, "value")
        self.root.update()

    def test_clicking_a_suggestion_button_fills_the_entry(self):
        """REGRESSION: the button command passed the suggestion *label* to
        _pick(index), which raised TypeError ('<=' not supported between
        instances of 'int' and 'str')."""
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: []
        )
        cat.key_var.set("lang")
        cat._show_suggestions("key")
        self.root.update()

        cat._suggestion_buttons[0].invoke()
        self.assertEqual(cat.key_var.get(), "language")

    def test_focus_out_gives_the_suggestion_click_a_grace_period(self):
        """REGRESSION: blur hid the popup immediately, so the click on a
        suggestion button never landed (the 200ms timer was dead code)."""
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: []
        )
        cat._show_suggestions("key")
        self.root.update()
        self.assertIsNotNone(cat.suggestion_window)

        cat._on_focus_out(type("E", (), {"widget": cat.key_entry})())
        self.root.update()
        self.assertIsNotNone(cat.suggestion_window,
                             "the popup must survive the blur briefly")
        time.sleep(0.3)
        self.root.update()
        self.assertIsNone(cat.suggestion_window)

    def test_chips_wrap_in_a_flow_frame(self):
        cat = self._make()
        self.assertIsInstance(cat.chips_frame, FlowFrame)
        cat.set_categories(['language:python', 'framework:django', 'database:sqlite'])
        self.assertEqual(len(cat.chips_frame.winfo_children()), 3)
        self.assertEqual(cat.get_categories(),
                         ['language:python', 'framework:django', 'database:sqlite'])

    def test_escape_closes_suggestions(self):
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: []
        )
        cat._show_suggestions("key")
        self.root.update()
        self.assertIsNotNone(cat.suggestion_window)
        
        cat._on_escape(type("E", (), {"keysym": "Escape"})())
        self.root.update()
        self.assertEqual(cat._suggestions, [])
        self.assertIsNone(cat.suggestion_window)

    def test_only_one_hide_timer_is_pending(self):
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: []
        )
        cat._on_focus_out(type("E", (), {"widget": cat.key_entry})())
        first = cat._hide_timer
        cat._on_focus_out(type("E", (), {"widget": cat.value_entry})())
        second = cat._hide_timer
        self.assertIsNotNone(second)
        self.assertNotEqual(first, second)

    def test_destroy_cancels_the_hide_timer(self):
        """REGRESSION: an orphaned after() fired after the dialog was closed
        ('invalid command name ..._hide_suggestions')."""
        cat = CategoryInput(
            self.root,
            get_keys=lambda: ['language', 'framework'],
            get_values=lambda k: []
        )
        cat._on_focus_out(type("E", (), {"widget": cat.key_entry})())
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

    def test_the_empty_state_has_a_size(self):
        """REGRESSION: the content was *placed*, so the widget collapsed to
        1x1 - the empty state stayed invisible in the mainbar."""
        empty = EmptyState(self.root, "folder", "Title", "Message")
        self.root.update()
        self.assertGreater(empty.winfo_reqwidth(), 50)
        self.assertGreater(empty.winfo_reqheight(), 50)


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
        from app.ui.widgets import BaseDialog
        dialog = BaseDialog(self.root, "Test", 300, 200)
        self.assertEqual(dialog.title(), "Test")
        dialog.cancel()

    @tolerant_grab
    def test_project_dialog(self):
        from app.ui.widgets import ProjectDialog
        dialog = ProjectDialog(self.root)
        self.assertEqual(dialog.title(), "Add Project")
        dialog.cancel()

    @tolerant_grab
    def test_the_dialog_grows_to_fit_its_content(self):
        """The spacing between the fields is part of the content.

        A fixed dialog height cut the content off once the spacing grew.
        """
        from app.ui.widgets import ProjectDialog
        # the dialog needs a real geometry to be measured
        self.root.deiconify()
        self.root.geometry("900x700+40+40")
        self.root.update()
        dialog = ProjectDialog(self.root)
        self.root.update()
        self.assertGreaterEqual(dialog.winfo_height(),
                                dialog.main.winfo_reqheight(),
                                "the dialog is shorter than its content")
        dialog.cancel()

    @tolerant_grab
    def test_the_dialog_never_grows_taller_than_the_screen(self):
        """A project with many categories grows the body past the screen.

        The dialog stops at the screen height and the body scrolls - the
        buttons have to stay reachable.
        """
        from app.ui.widgets import BulkCategoryDialog
        self.root.deiconify()
        self.root.geometry("900x700+40+40")
        self.root.update()
        categories = [f"key{i}:value{i}" for i in range(80)]
        dialog = BulkCategoryDialog(self.root, categories, [], {}, count=3)
        self.root.update()
        self.assertLessEqual(dialog.winfo_height(),
                             dialog.winfo_screenheight(),
                             "the dialog is taller than the screen")
        # the buttons are pinned in the footer, inside the dialog
        buttons = dialog.footer.winfo_children()[0]
        bottom = (buttons.winfo_rooty() + buttons.winfo_height()
                  - dialog.winfo_rooty())
        self.assertLessEqual(bottom, dialog.winfo_height(),
                             "the buttons are outside the dialog")
        dialog.cancel()

    @tolerant_grab
    def test_the_body_scrolls_when_the_content_does_not_fit(self):
        """The content that does not fit is scrollable, not cut off."""
        from app.ui.widgets import BulkCategoryDialog
        self.root.deiconify()
        self.root.geometry("900x700+40+40")
        self.root.update()
        categories = [f"key{i}:value{i}" for i in range(80)]
        dialog = BulkCategoryDialog(self.root, categories, [], {}, count=3)
        self.root.update()
        content = dialog.main.winfo_reqheight()
        self.assertGreater(content, dialog.canvas.winfo_height(),
                           "the content should not fit")
        self.assertTrue(dialog.scrollbar.winfo_ismapped(),
                        "the scrollbar is missing")
        # the scroll region is the whole content
        region = dialog.canvas.cget("scrollregion").split()
        self.assertEqual(int(region[3]), content,
                         "the scroll region is shorter than the content")
        # the chips are not squeezed into nothing
        chips = dialog.cat_input.chips_frame
        self.assertGreaterEqual(chips.winfo_height(),
                                chips.winfo_reqheight() - 1,
                                "the chips are squeezed")
        dialog.cancel()

    @tolerant_grab
    def test_project_dialog_is_localised(self):
        """REGRESSION: the dialog labels used to be hardcoded English."""
        from app.ui.widgets import ProjectDialog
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
        from app.ui.widgets import CategoryDialog
        dialog = CategoryDialog(self.root, {"language": ["python", "js"]})
        self.assertEqual(dialog.title(), "Manage Categories")
        dialog.ok()

    @tolerant_grab
    def test_category_dialog_is_localised(self):
        """REGRESSION: dialog chrome used to be hardcoded English."""
        from app.ui.widgets import CategoryDialog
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
    def test_category_dialog_values_wrap_in_a_flow_frame(self):
        """REGRESSION: the value badges were packed side=LEFT and clipped."""
        from app.ui.widgets import CategoryDialog
        dialog = CategoryDialog(self.root, {"language": ["python", "js", "go"]})

        flows = []

        def collect(widget):
            for child in widget.winfo_children():
                if isinstance(child, FlowFrame):
                    flows.append(child)
                collect(child)

        collect(dialog.main)
        self.assertTrue(flows, "the value badges must live in a FlowFrame")
        texts = sorted(str(c.cget("text")) for c in flows[0].winfo_children())
        self.assertEqual(texts, ["go", "js", "python"])
        dialog.ok()

    @tolerant_grab
    def test_the_category_dialog_values_are_visible(self):
        """REGRESSION: the values were squeezed into a column of nothing.

        The list inside the dialog did not follow the width of its canvas,
        so the badges had no room at all.
        """
        from app.ui.widgets import CategoryDialog
        self.root.deiconify()
        self.root.geometry("900x700+40+40")
        self.root.update()
        dialog = CategoryDialog(self.root, {"language": ["python", "js"]})
        self.root.update()
        flows = []

        def collect(widget):
            for child in widget.winfo_children():
                if isinstance(child, FlowFrame):
                    flows.append(child)
                collect(child)

        collect(dialog.main)
        self.assertTrue(flows, "the value badges must live in a FlowFrame")
        self.assertGreater(flows[0].winfo_width(), 50,
                           "the badges have no room")
        for badge in flows[0].winfo_children():
            self.assertLessEqual(badge.winfo_x() + badge.winfo_width(),
                                 flows[0].winfo_width(),
                                 "a badge is outside of the flow")
        dialog.ok()

    @tolerant_grab
    def test_project_dialog_focuses_the_name_entry(self):
        """REGRESSION: the initial focus went to winfo_children()[1], a
        fragile index into the dialog layout."""
        from app.ui.widgets import ProjectDialog
        dialog = ProjectDialog(self.root)
        self.assertIsInstance(dialog.name_entry, ttk.Entry)
        dialog.cancel()

    @tolerant_grab
    def test_category_dialog_chips_are_readable(self):
        """REGRESSION: the dialog used inline HSV math with a saturated
        foreground on a tint of the same hue (contrast ~1.1) and an unstable
        hash() seed. It must use the centralized color utility."""
        from app.ui.widgets import CategoryDialog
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


class TestBulkCategoryDialog(unittest.TestCase):
    """The bulk category editor."""

    def setUp(self):
        from app.i18n import set_language
        set_language("en")
        self.root = tk.Tk()
        self.root.withdraw()
        from app.ui.theme import setup_theme
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    @tolerant_grab
    def test_uses_the_same_input_as_the_project_form(self):
        """REGRESSION: the bulk editor used plain entries - it must reuse
        CategoryInput so the autocomplete is identical to the project form."""
        from app.ui.widgets import BulkCategoryDialog, CategoryInput

        dialog = BulkCategoryDialog(self.root, [], ["language"],
                                    {"language": ["python"]}, count=2)
        self.assertIsInstance(dialog.cat_input, CategoryInput)
        dialog.cancel()

    @tolerant_grab
    def test_the_key_entry_suggests_existing_keys(self):
        from app.ui.widgets import BulkCategoryDialog

        dialog = BulkCategoryDialog(self.root, [], ["language", "framework"],
                                    {"language": ["python"]}, count=2)
        dialog.cat_input.key_var.set("lang")
        dialog.cat_input._show_suggestions("key")
        self.assertEqual(dialog.cat_input._suggestions, ["language"])
        dialog.cancel()

    @tolerant_grab
    def test_the_value_entry_suggests_existing_values(self):
        from app.ui.widgets import BulkCategoryDialog

        dialog = BulkCategoryDialog(self.root, [], ["language"],
                                    {"language": ["python", "go"]}, count=2)
        dialog.cat_input.key_var.set("language")
        dialog.cat_input.value_var.set("py")
        dialog.cat_input._show_suggestions("value")
        self.assertEqual(dialog.cat_input._suggestions, ["python"])
        dialog.cancel()

    @tolerant_grab
    def test_the_shared_categories_are_checked(self):
        from app.ui.widgets import BulkCategoryDialog

        dialog = BulkCategoryDialog(self.root,
                                    ["language:python", "framework:django"],
                                    ["language"], {"language": ["python"]}, count=2)
        self.assertEqual(sorted(dialog.cat_input.get_categories()),
                         ["framework:django", "language:python"])

        # unchecking a category removes it from the result
        dialog.cat_input._check_vars["language:python"].set(False)
        self.assertEqual(dialog.cat_input.get_categories(), ["framework:django"])
        dialog.cancel()

    @tolerant_grab
    def test_apply_returns_the_checked_categories(self):
        from app.ui.widgets import BulkCategoryDialog

        dialog = BulkCategoryDialog(self.root, ["language:python"],
                                    ["language"], {"language": ["python"]}, count=2)
        dialog._apply()
        self.assertEqual(dialog.result, ["language:python"])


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

    def test_the_tip_uses_the_theme_font(self):
        """REGRESSION: the tooltip hardcoded font=("system", 11)."""
        from app.ui.theme import Typography
        label = tk.Label(self.root, text="Test")
        label.pack()
        tip = ToolTip(label, "hint", delay=10 ** 9)
        tip._show()
        self.root.update()
        font = str(tip.tip_window.winfo_children()[0].cget("font"))
        self.assertTrue(font.startswith(Typography.get_font_family()), font)
        tip._hide()


if __name__ == '__main__':
    unittest.main(verbosity=2)