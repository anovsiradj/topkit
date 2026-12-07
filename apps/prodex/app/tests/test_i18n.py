"""Tests for app.i18n - Internationalization."""

from __future__ import annotations
import sys
import os
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.i18n import (
    t, set_language, get_language, detect_language, TRANSLATIONS, _
)
import app.i18n as i18n


class TestDetectLanguage(unittest.TestCase):
    """Test language detection."""

    def test_detect_english(self):
        with patch.dict(os.environ, {"LANG": "en_US.UTF-8", "LC_ALL": ""}):
            lang = detect_language()
            self.assertEqual(lang, "en")

    def test_detect_indonesian(self):
        with patch.dict(os.environ, {"LANG": "id_ID.UTF-8", "LC_ALL": ""}):
            lang = detect_language()
            self.assertEqual(lang, "id")

    def test_detect_no_lang_defaults_english(self):
        with patch.dict(os.environ, {"LANG": "", "LC_ALL": ""}, clear=False):
            # If no LANG, should default to 'en'
            import app.i18n as i18n
            # Reset internal state
            i18n._current_lang = None
            # This should not crash, defaults to en
            lang = i18n.detect_language()
            self.assertIn(lang, ["en", "id"])


class TestSetGetLanguage(unittest.TestCase):
    """Test language state management."""

    def setUp(self):
        # Reset to English
        set_language("en")

    def test_set_and_get(self):
        set_language("en")
        self.assertEqual(get_language(), "en")
        
        set_language("id")
        self.assertEqual(get_language(), "id")

    def test_invalid_language_defaults(self):
        set_language("fr")  # Invalid
        self.assertEqual(get_language(), "en")


class TestTranslations(unittest.TestCase):
    """Test translation dictionaries."""

    def test_both_languages_exist(self):
        self.assertIn("en", TRANSLATIONS)
        self.assertIn("id", TRANSLATIONS)

    def test_key_parity(self):
        """Both languages should have same keys."""
        en_keys = set(TRANSLATIONS["en"].keys())
        id_keys = set(TRANSLATIONS["id"].keys())
        self.assertEqual(en_keys, id_keys)

    def test_placeholder_translation(self):
        set_language("en")
        self.assertEqual(t("search_placeholder"), "Search ...")
        
        set_language("id")
        self.assertEqual(t("search_placeholder"), "Pencarian ...")

    def test_menu_translations(self):
        set_language("en")
        self.assertEqual(t("menu_file"), "File")
        self.assertEqual(t("menu_help"), "Help")
        
        set_language("id")
        self.assertEqual(t("menu_file"), "Berkas")
        self.assertEqual(t("menu_help"), "Bantuan")

    def test_translation_with_args(self):
        set_language("en")
        result = t("msg_confirm_delete_project", name="MyProject")
        self.assertEqual(result, "Permanently delete 'MyProject'? This cannot be undone.")
        
        set_language("id")
        result = t("msg_confirm_delete_project", name="MyProject")
        self.assertEqual(result, "Hapus permanen 'MyProject'? Tidak dapat dibatalkan.")

    def test_unknown_key_falls_back(self):
        set_language("en")
        # Unknown key should return the key itself
        result = t("unknown_key_xyz")
        self.assertEqual(result, "unknown_key_xyz")

    def test_stats_translation(self):
        set_language("en")
        result = t("sidebar_stats", projects=5, keys=3, values=10)
        self.assertEqual(result, "5 projects | 3 keys | 10 values")
        
        set_language("id")
        result = t("sidebar_stats", projects=5, keys=3, values=10)
        self.assertEqual(result, "5 proyek | 3 kunci | 10 nilai")


class TestShortcutAlias(unittest.TestCase):
    """Test underscore alias."""

    def test_alias(self):
        set_language("en")
        self.assertEqual(_("menu_file"), "File")
        self.assertEqual(_("search_placeholder"), "Search ...")
        
        set_language("id")
        self.assertEqual(_("menu_file"), "Berkas")
        self.assertEqual(_("search_placeholder"), "Pencarian ...")


class TestKeyContent(unittest.TestCase):
    """Test that key translations are not empty."""

    def test_no_empty_translations(self):
        for lang, translations in TRANSLATIONS.items():
            for key, text in translations.items():
                self.assertNotEqual(text, "",
                                   f"Empty translation for {lang}/{key}")


def tearDownModule():
    """The language is global - restore it so test order cannot leak it."""
    from app.i18n import set_language
    from app.db import set_language_setting
    set_language("en")
    set_language_setting("en")


if __name__ == '__main__':
    unittest.main(verbosity=2)