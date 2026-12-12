"""Tests for Bulk Import Folder - pick a root, scan children for .git, add."""

from __future__ import annotations
import sys
import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.windows import ProdexApp, scan_git_child_folders
from app.ui.theme import setup_theme
from app.db import get_conn, create_project, get_projects, get_project
from app.i18n import set_language, t


def make_git_folder(base, name):
    """Create <base>/<name> as a git checkout (has .git)."""
    folder = Path(base) / name
    (folder / ".git").mkdir(parents=True)
    (folder / "README.md").write_text(name)
    return folder


class TestScanGitChildFolders(unittest.TestCase):
    """The scan: immediate children of root that contain .git."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_finds_folders_with_a_git_directory(self):
        make_git_folder(self.root, "alpha")
        make_git_folder(self.root, "beta")
        (self.root / "plain").mkdir()            # no .git -> ignored

        found = scan_git_child_folders(str(self.root))
        self.assertEqual([p.name for p in found], ["alpha", "beta"])

    def test_returns_absolute_child_paths(self):
        folder = make_git_folder(self.root, "alpha")
        found = scan_git_child_folders(str(self.root))
        self.assertEqual(found, [folder])
        self.assertTrue(all(p.is_absolute() for p in found))

    def test_ignores_files(self):
        make_git_folder(self.root, "alpha")
        (self.root / "notes.txt").write_text("hi")
        found = scan_git_child_folders(str(self.root))
        self.assertEqual([p.name for p in found], ["alpha"])

    def test_ignores_nested_git_folders(self):
        """Only direct children are scanned, not grandchildren."""
        make_git_folder(self.root, "alpha")
        nested = Path(self.root) / "alpha" / "vendor" / "lib"
        (nested / ".git").mkdir(parents=True)
        found = scan_git_child_folders(str(self.root))
        self.assertEqual([p.name for p in found], ["alpha"],
                         "nested .git folders must not be imported")

    def test_the_root_itself_is_not_a_result(self):
        (self.root / ".git").mkdir()             # root is a repo
        found = scan_git_child_folders(str(self.root))
        self.assertEqual(found, [])

    def test_git_file_counts_as_well_as_git_directory(self):
        """.git is a file in submodules / worktrees."""
        make_git_folder(self.root, "alpha")
        (self.root / "beta").mkdir()
        (self.root / "beta" / ".git").write_text("gitdir: /elsewhere")
        found = scan_git_child_folders(str(self.root))
        self.assertEqual([p.name for p in found], ["alpha", "beta"])

    def test_empty_root_returns_empty_list(self):
        self.assertEqual(scan_git_child_folders(str(self.root)), [])

    def test_missing_root_returns_empty_list(self):
        missing = self.root / "does-not-exist"
        self.assertEqual(scan_git_child_folders(str(missing)), [])

    def test_scan_is_sorted(self):
        for name in ("zeta", "alpha", "mid"):
            make_git_folder(self.root, name)
        found = scan_git_child_folders(str(self.root))
        self.assertEqual([p.name for p in found], ["alpha", "mid", "zeta"])


class TestBulkImport(unittest.TestCase):
    """The app action driven through the folder dialog."""

    def setUp(self):
        self.root_win = tk.Tk()
        self.root_win.withdraw()
        setup_theme(self.root_win)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self._tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self._tmp.name)
        make_git_folder(self.workspace, "alpha")
        make_git_folder(self.workspace, "beta")
        (self.workspace / "notes").mkdir()        # not a git checkout
        # the summary dialog is modal - patched for every test here
        self._info = patch("tkinter.messagebox.showinfo")
        self.info = self._info.start()
        self.addCleanup(self._info.stop)
        # bulk category dialog is modal - patch it to avoid hanging
        self._bulk_dialog = patch("app.ui.windows.BulkCategoryDialog")
        self.bulk_dialog = self._bulk_dialog.start()
        # Mock the dialog instance to avoid Tkinter wait_window issues
        mock_dialog = self.bulk_dialog.return_value
        mock_dialog._w = ".mock_dialog"
        mock_dialog.result = None
        # Also patch wait_window to avoid Tkinter waiting for mock window
        self._wait_window = patch.object(self.root_win, "wait_window", lambda w: None)
        self._wait_window.start()
        self.addCleanup(self._bulk_dialog.stop)
        self.addCleanup(self._wait_window.stop)

    def tearDown(self):
        self.root_win.destroy()
        self._tmp.cleanup()

    def _app(self):
        app = ProdexApp(self.root_win)
        return app

    def test_imports_every_git_child(self):
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        self.root_win.update()

        names = sorted(p.name for p in get_projects(include_archived=True))
        self.assertEqual(names, ["alpha", "beta"])
        # the paths stored point at the child folders
        self.assertEqual(
            sorted(p.path for p in get_projects()),
            sorted(str(self.workspace / name) for name in ("alpha", "beta")))

    def test_bulk_category_dialog_opens_after_import(self):
        """After bulk import, bulk category dialog should open."""
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        self.assertTrue(self.bulk_dialog.called, "bulk category dialog must open after import")

    def test_duplicates_are_skipped_not_fatal(self):
        # 'beta' already exists - the batch must still import 'alpha'
        create_project("beta", str(self.workspace / "beta"))
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        self.root_win.update()

        self.assertEqual(sorted(p.name for p in get_projects()), ["alpha", "beta"])
        self.assertEqual(len(get_projects()), 2)
        self.assertTrue(self.bulk_dialog.called)

    def test_running_twice_adds_nothing_new(self):
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
            self.root_win.update()
            app._bulk_import_folder()
        self.root_win.update()
        self.assertEqual(len(get_projects()), 2)
        self.assertTrue(self.bulk_dialog.called)

    def test_running_twice_opens_the_bulk_dialog_again(self):
        """REGRESSION: the 2nd import found every folder already in the db,
        so the batch was empty and the bulk category editor never opened."""
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
            self.root_win.update()
            self.bulk_dialog.reset_mock()
            app._bulk_import_folder()
        self.root_win.update()
        self.assertTrue(self.bulk_dialog.called,
                        "the bulk category editor must open on every import")

    def test_the_imported_projects_are_checked(self):
        """After the import the imported cards are checked, so the bulk
        editor works on them right away."""
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        self.root_win.update()
        self.assertEqual(app.mainbar.get_selected_count(), 2)
        self.assertEqual(
            sorted(p.name for p in app.mainbar.get_selected_projects()),
            ["alpha", "beta"])

    def test_import_shows_the_batch_summary(self):
        """REGRESSION: the msg_bulk_import_done summary was never shown."""
        set_language("en")
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        self.root_win.update()
        self.assertTrue(self.info.called)
        message = self.info.call_args[0][1]
        self.assertEqual(message, t("msg_bulk_import_done", total=2,
                                     folder=str(self.workspace),
                                     added=2, skipped=0))
        set_language("en")

    def test_no_git_folders_reports_nothing_found(self):
        plain = self.workspace / "plain"
        plain.mkdir()
        app = self._app()
        with patch("tkinter.filedialog.askdirectory", return_value=str(plain)):
            app._bulk_import_folder()
        self.assertEqual(get_projects(), [])
        self.assertTrue(self.info.called)
        self.assertIn(str(plain), self.info.call_args[0][1])

    def test_no_git_folders_uses_the_dedicated_message(self):
        """The 'nothing found' case has its own message, not the batch summary."""
        plain = self.workspace / "plain"
        plain.mkdir()
        app = self._app()
        with patch("tkinter.filedialog.askdirectory", return_value=str(plain)):
            app._bulk_import_folder()
        message = self.info.call_args[0][1]
        self.assertNotIn("already in the list", message)
        self.assertNotIn("sudah ada di daftar", message)

    def test_cancelled_dialog_does_nothing(self):
        app = self._app()
        with patch("tkinter.filedialog.askdirectory", return_value=""):
            app._bulk_import_folder()
        self.assertEqual(get_projects(), [])
        self.assertFalse(self.info.called)

    def test_import_refreshes_the_list(self):
        app = self._app()
        self.assertEqual(len(app.projects), 0)
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        self.root_win.update()
        self.assertEqual(len(app.projects), 2,
                         "the mainbar must show the imported projects")

    def test_fresh_project_is_searchable(self):
        app = self._app()
        with patch("tkinter.filedialog.askdirectory",
                   return_value=str(self.workspace)):
            app._bulk_import_folder()
        app._refresh_projects()
        app._on_search_change("beta")
        self.assertEqual(len(app.projects), 1)
        self.assertEqual(app.projects[0].name, "beta")


class TestBulkImportMenu(unittest.TestCase):
    """The File menu entry that opens the flow."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)

    def tearDown(self):
        self.root.destroy()

    def _menu(self):
        from app.ui.windows import ProdexApp
        app = ProdexApp(self.root)
        menubar = self.root.nametowidget(self.root.cget("menu"))
        return app, menubar

    def test_file_menu_has_the_entry(self):
        app, menubar = self._menu()
        labels = []
        for index in range(menubar.index("end") + 1):
            if menubar.type(index) != "cascade":
                continue
            if menubar.entrycget(index, "label") != "File":
                continue
            file_menu = menubar.nametowidget(menubar.entrycget(index, "menu"))
            for i in range(file_menu.index("end") + 1):
                if file_menu.type(i) == "command":
                    labels.append(str(file_menu.entrycget(i, "label")))
        self.assertIn("Bulk Import Folder...", labels, str(labels))

    def test_entry_label_is_localised(self):
        app, menubar = self._menu()
        found = []
        for index in range(menubar.index("end") + 1):
            if menubar.type(index) != "cascade":
                continue
            if menubar.entrycget(index, "label") != "File":
                continue
            file_menu = menubar.nametowidget(menubar.entrycget(index, "menu"))
            for i in range(file_menu.index("end") + 1):
                if file_menu.type(i) == "command":
                    found.append(str(file_menu.entrycget(i, "label")))

        set_language("id")
        app._build_menu()
        menubar = self.root.nametowidget(self.root.cget("menu"))
        for index in range(menubar.index("end") + 1):
            if menubar.type(index) != "cascade":
                continue
            if menubar.entrycget(index, "label") != "Berkas":
                continue
            file_menu = menubar.nametowidget(menubar.entrycget(index, "menu"))
            for i in range(file_menu.index("end") + 1):
                if file_menu.type(i) == "command":
                    found.append(str(file_menu.entrycget(i, "label")))
        set_language("en")

        self.assertIn("Impor Folder Massal...", found, str(found))


if __name__ == '__main__':
    unittest.main(verbosity=2)