"""Tests for simplified import folder (folder IS the project)."""

from __future__ import annotations
import sys
import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.ui.windows import ProdexApp
from app.ui.theme import setup_theme
from app.db import get_conn, create_project, get_project, get_projects


class TestImportFolder(unittest.TestCase):
    """Test simplified folder import - picked folder IS the project."""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        setup_theme(self.root)
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def tearDown(self):
        self.root.destroy()

    def test_import_creates_project_from_folder(self):
        """Picked folder becomes a project directly."""
        app = ProdexApp(self.root)
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            # Simulate askdirectory returning the folder
            with patch('tkinter.filedialog.askdirectory', return_value=str(folder)):
                app._import_folder()
            # Project should exist with folder name/path
            projects = get_projects()
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0].name, folder.name)
            self.assertEqual(projects[0].path, str(folder.resolve()))

    def test_import_no_dialog(self):
        """REGRESSION: Import must NOT show subfolder selection dialog."""
        app = ProdexApp(self.root)
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            # Create subfolders - they must be IGNORED
            for name in ['sub1', 'sub2']:
                (folder / name).mkdir()
            
            with patch('tkinter.filedialog.askdirectory', return_value=str(folder)):
                # If a dialog opened, wait_window would hang; patch it to detect
                with patch.object(app.root, 'wait_window') as mock_wait:
                    app._import_folder()
                    # wait_window must NOT be called (no dialog)
                    mock_wait.assert_not_called()
            
            # Only the picked folder, NOT subfolders
            projects = get_projects()
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0].name, folder.name)

    def test_import_cancelled(self):
        """Cancelling picker does nothing."""
        app = ProdexApp(self.root)
        with patch('tkinter.filedialog.askdirectory', return_value=""):
            app._import_folder()
        self.assertEqual(len(get_projects()), 0)

    def test_import_duplicate_ignored(self):
        """Importing same folder twice doesn't crash."""
        app = ProdexApp(self.root)
        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            with patch('tkinter.filedialog.askdirectory', return_value=str(folder)):
                app._import_folder()
                app._import_folder()  # duplicate
            # Still just one project
            self.assertEqual(len(get_projects()), 1)

    def test_import_uses_folder_basename(self):
        """Project name is the folder's basename."""
        app = ProdexApp(self.root)
        with tempfile.TemporaryDirectory() as tmpdir:
            project_dir = Path(tmpdir) / "my-cool-project"
            project_dir.mkdir()
            with patch('tkinter.filedialog.askdirectory', return_value=str(project_dir)):
                app._import_folder()
            projects = get_projects()
            self.assertEqual(projects[0].name, "my-cool-project")


if __name__ == '__main__':
    unittest.main(verbosity=2)