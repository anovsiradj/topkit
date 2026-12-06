"""Tests for config - Configuration system."""

from __future__ import annotations
import sys
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import AppConfig, DatabaseConfig, CONFIG, get_db_config


class TestAppConfig(unittest.TestCase):
    """Test AppConfig dataclass."""

    def test_defaults(self):
        config = AppConfig()
        self.assertEqual(config.name, "Prodex")
        self.assertEqual(config.version, "0.1.0")
        self.assertEqual(config.organization, "topkit")
        self.assertEqual(config.theme, "system")
        self.assertEqual(config.font_size, 13)
        self.assertEqual(config.window_width, 1024)
        self.assertEqual(config.window_height, 768)

    def test_xdg_data_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict(os.environ, {"XDG_DATA_HOME": tmpdir}):
                config = AppConfig()
                expected = Path(tmpdir) / "topkit" / "prodex"
                self.assertEqual(config.data_dir, expected)

    def test_xdg_config_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": tmpdir}):
                config = AppConfig()
                expected = Path(tmpdir) / "topkit" / "prodex"
                self.assertEqual(config.config_dir, expected)

    def test_xdg_cache_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict(os.environ, {"XDG_CACHE_HOME": tmpdir}):
                config = AppConfig()
                expected = Path(tmpdir) / "topkit" / "prodex"
                self.assertEqual(config.cache_dir, expected)

    def test_fallback_dirs(self):
        with patch.dict(os.environ, {}, clear=True):
            config = AppConfig()
            self.assertEqual(config.data_dir, Path.home() / ".local" / "share" / "topkit" / "prodex")
            self.assertEqual(config.config_dir, Path.home() / ".config" / "topkit" / "prodex")
            self.assertEqual(config.cache_dir, Path.home() / ".cache" / "topkit" / "prodex")

    def test_db_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict(os.environ, {"XDG_DATA_HOME": tmpdir}):
                config = AppConfig()
                expected = Path(tmpdir) / "topkit" / "prodex" / "prodex.db"
                self.assertEqual(config.db_path, expected)

    def test_ensure_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict(os.environ, {
                "XDG_DATA_HOME": tmpdir,
                "XDG_CONFIG_HOME": tmpdir,
                "XDG_CACHE_HOME": tmpdir
            }):
                config = AppConfig()
                config.ensure_dirs()
                
                self.assertTrue(config.data_dir.exists())
                self.assertTrue(config.config_dir.exists())
                self.assertTrue(config.cache_dir.exists())


class TestDatabaseConfig(unittest.TestCase):
    """Test DatabaseConfig."""

    def test_defaults(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            config = DatabaseConfig(path=db_path)
            
            self.assertEqual(config.path, db_path)
            self.assertEqual(config.timeout, 5.0)
            self.assertEqual(config.check_same_thread, True)
            self.assertEqual(config.isolation_level, "IMMEDIATE")
            
            # Check pragmas
            self.assertEqual(config.pragmas["journal_mode"], "WAL")
            self.assertEqual(config.pragmas["synchronous"], "NORMAL")
            self.assertEqual(config.pragmas["foreign_keys"], "ON")


class TestGlobalConfig(unittest.TestCase):
    """Test global CONFIG instance."""

    def test_singleton(self):
        self.assertIsInstance(CONFIG, AppConfig)
        self.assertEqual(CONFIG.name, "Prodex")

    def test_get_db_config(self):
        db_config = get_db_config()
        self.assertIsInstance(db_config, DatabaseConfig)
        self.assertTrue(db_config.path.name.endswith(".db"))

    def test_tests_use_an_isolated_database(self):
        """The suite must never touch the user's real database.

        ``app/tests/__init__.py`` redirects the XDG directories before
        ``config`` is imported - if that ever stops working, the tests would
        wipe the real project list again.
        """
        self.assertIn("XDG_DATA_HOME", os.environ)
        self.assertTrue(
            str(CONFIG.db_path).startswith(os.environ["XDG_DATA_HOME"]),
            f"{CONFIG.db_path} is outside {os.environ['XDG_DATA_HOME']}")


if __name__ == '__main__':
    unittest.main(verbosity=2)