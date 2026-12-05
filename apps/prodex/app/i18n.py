"""Prodex i18n - Internationalization (English + Bahasa Indonesia)."""

from __future__ import annotations
import locale
import os
from typing import Optional


# ==================== Translation Dictionaries ====================

TRANSLATIONS = {
    "en": {
        # App
        "app_title": "Prodex",
        "app_name": "Prodex - Proyek Index",
        
        # Menubar
        "menu_file": "File",
        "menu_edit": "Edit",
        "menu_view": "View",
        "menu_project": "Project",
        "menu_help": "Help",
        
        # File menu
        "file_import_folder": "Import Folder...",
        "file_preferences": "Preferences...",
        "file_quit": "Quit",
        "file_manage_categories": "Manage Categories...",
        
        # Edit menu
        "edit_search": "Search",
        "edit_clear_filters": "Clear Filters",
        
        # View menu
        "view_toggle_sidebar": "Toggle Sidebar",
        "view_light_mode": "Light Mode",
        "view_dark_mode": "Dark Mode",
        "view_system": "System",
        
        # Project menu
        "project_open_editor": "Open in Editor",
        "project_open_terminal": "Open in Terminal",
        "project_open_sublime_merge": "Open in Sublime Merge",
        "project_pin": "Pin/Unpin",
        "project_archive": "Archive",
        "project_delete": "Delete",
        "project_edit_categories": "Edit Categories...",
        "project_open_reveal": "Open in File Explorer",
        
        # Help menu
        "help_language": "Language",
        "help_language_english": "English",
        "help_language_indonesian": "Bahasa Indonesia",
        "help_shortcuts": "Keyboard Shortcuts",
        "help_about": "About Prodex",
        
        # Sidebar
        "search_placeholder": "Search ...",
        "sidebar_categories": "Categories",
        "sidebar_active_filters": "Active Filters",
        "sidebar_clear_all": "Clear All",
        "sidebar_show_archived": "Show Archived",
        "sidebar_pinned_only": "Pinned Only",
        "sidebar_sort_recent": "Recent",
        "sidebar_sort_name_asc": "Name (A-Z)",
        "sidebar_sort_name_desc": "Name (Z-A)",
        "sidebar_sort_group": "Group",
        "sidebar_stats": "{projects} projects | {keys} keys | {values} values",
        
        # Content
        "content_no_projects": "No Projects",
        "content_no_projects_msg": "Import a folder to get started",
        "content_new_project": "New Project",
        "content_add_folder": "Add Folder",
        "content_import_folder": "Import Folder",
        "content_manage_categories": "Manage Categories",
        "content_projects_count": "{count} projects",
        "content_pinned": "Pinned",
        "content_archived": "Archived",
        
        # Dialogs
        "dialog_add_project": "Add Project",
        "dialog_edit_project": "Edit Project",
        "dialog_manage_categories": "Manage Categories",
        "dialog_import_projects": "Import Projects",
        "dialog_category_keys_values": "Category Keys & Values",
        "dialog_select_folders": "Select folders to import:",
        "dialog_name": "Name",
        "dialog_path": "Path",
        "dialog_categories": "Categories (key:value)",
        "dialog_description": "Description",
        "dialog_browse": "Browse...",
        "dialog_cancel": "Cancel",
        "dialog_save": "Save",
        "dialog_import": "Import",
        "dialog_close": "Close",
        "dialog_move_group": "Move to Group",
        "dialog_select_group": "Select group:",

        # Actions
        "action_open": "Open in editor",
        "action_filter_by": "Filter by {category}",
        "action_edit": "Edit",
        "action_delete": "Delete",
        "action_pin": "Pin",
        "action_unpin": "Unpin",
        
        # Messages
        "msg_confirm_delete_project": "Permanently delete '{name}'? This cannot be undone.",
        "msg_confirm_archive_project": "Archive '{name}'?",
        "msg_confirm_delete_group": "Delete this group? Projects will be moved to Inbox.",
        "msg_error_open_project": "Could not open project: {error}",
        "msg_error_open_terminal": "Could not open terminal: {error}",
        "msg_error_open_merge": "Could not open Sublime Merge: {error}",
        "msg_sublime_not_found": "Sublime Merge not found. Set path in Preferences.",
        "msg_no_projects_found": "No project folders found in selected directory.",
        "msg_failed_import": "Failed to import {folder}: {error}",
        "msg_preferences_soon": "Preferences dialog coming soon!",
        
        # Shortcuts
        "shortcuts_title": "Keyboard Shortcuts",
        "shortcuts_content": """Keyboard Shortcuts:

⌘N / Ctrl+N        Import Folder
⌘F / Ctrl+F        Focus Search
⌘O / Ctrl+O        Open in Editor
⌘T / Ctrl+T        Open in Terminal
⌘P / Ctrl+P        Toggle Pin
⌘Delete / Ctrl+Delete  Archive Project
⌘Shift+F / Ctrl+Shift+F  Clear Filters
⌘\\ / Ctrl+\\      Toggle Sidebar
⌘, / Ctrl+,        Preferences
⌘Q / Ctrl+Q        Quit

↑/↓                Navigate Projects
Enter              Open Selected Project
Escape             Clear Selection""",
        
        # About
        "about_title": "About Prodex",
        "about_content": """Prodex v{version}

Proyek Index - Project Manager

Built with Python + Tkinter
Design: Apple HIG + Microsoft Fluent 2
Database: SQLite

© 2026 topkit""",
        
        # Status bar
        "status_ready": "Ready",
        "status_showing": "Showing {count} projects",
        "status_filters": "Filters: {filters}",
        "status_group": "Group: {name}",
        "status_tags": "Tags: {tags}",
        "status_search": "Search: {query}",
    },
    
    "id": {
        # App
        "app_title": "Prodex",
        "app_name": "Prodex - Proyek Index",
        
        # Menubar
        "menu_file": "Berkas",
        "menu_edit": "Sunting",
        "menu_view": "Tampilan",
        "menu_project": "Proyek",
        "menu_help": "Bantuan",
        
        # File menu
        "file_import_folder": "Impor Folder...",
        "file_preferences": "Preferensi...",
        "file_quit": "Keluar",
        "file_manage_categories": "Kelola Kategori...",
        
        # Edit menu
        "edit_search": "Pencarian",
        "edit_clear_filters": "Hapus Filter",
        
        # View menu
        "view_toggle_sidebar": "Tampilkan/Sembunyikan Sidebar",
        "view_light_mode": "Mode Terang",
        "view_dark_mode": "Mode Gelap",
        "view_system": "Sistem",
        
        # Project menu
        "project_open_editor": "Buka di Editor",
        "project_open_terminal": "Buka di Terminal",
        "project_open_sublime_merge": "Buka di Sublime Merge",
        "project_pin": "Sematkan/Lepas",
        "project_archive": "Arsipkan",
        "project_delete": "Hapus",
        "project_edit_categories": "Sunting Kategori...",
        "project_open_reveal": "Buka di File Explorer",
        
        # Help menu
        "help_language": "Bahasa",
        "help_language_english": "English",
        "help_language_indonesian": "Bahasa Indonesia",
        "help_shortcuts": "Pintasan Keyboard",
        "help_about": "Tentang Prodex",
        
        # Sidebar
        "search_placeholder": "Pencarian ...",
        "sidebar_categories": "Kategori",
        "sidebar_active_filters": "Filter Aktif",
        "sidebar_clear_all": "Hapus Semua",
        "sidebar_show_archived": "Tampilkan Arsip",
        "sidebar_pinned_only": "Hanya Disematkan",
        "sidebar_sort_recent": "Terbaru",
        "sidebar_sort_name_asc": "Nama (A-Z)",
        "sidebar_sort_name_desc": "Nama (Z-A)",
        "sidebar_sort_group": "Grup",
        "sidebar_stats": "{projects} proyek | {keys} kunci | {values} nilai",
        
        # Content
        "content_no_projects": "Tidak Ada Proyek",
        "content_no_projects_msg": "Impor folder untuk memulai",
        "content_new_project": "Proyek Baru",
        "content_add_folder": "Tambah Folder",
        "content_import_folder": "Impor Folder",
        "content_manage_categories": "Kelola Kategori",
        "content_projects_count": "{count} proyek",
        "content_pinned": "Disematkan",
        "content_archived": "Diarsipkan",
        
        # Dialogs
        "dialog_add_project": "Tambah Proyek",
        "dialog_edit_project": "Sunting Proyek",
        "dialog_manage_categories": "Kelola Kategori",
        "dialog_import_projects": "Impor Proyek",
        "dialog_category_keys_values": "Kunci & Nilai Kategori",
        "dialog_select_folders": "Pilih folder untuk diimpor:",
        "dialog_name": "Nama",
        "dialog_path": "Lokasi",
        "dialog_categories": "Kategori (kunci:nilai)",
        "dialog_description": "Deskripsi",
        "dialog_browse": "Telusuri...",
        "dialog_cancel": "Batal",
        "dialog_save": "Simpan",
        "dialog_import": "Impor",
        "dialog_close": "Tutup",
        "dialog_move_group": "Pindah ke Grup",
        "dialog_select_group": "Pilih grup:",

        # Actions
        "action_open": "Buka di editor",
        "action_filter_by": "Filter berdasarkan {category}",
        "action_edit": "Sunting",
        "action_delete": "Hapus",
        "action_pin": "Sematkan",
        "action_unpin": "Lepas",
        
        # Messages
        "msg_confirm_delete_project": "Hapus permanen '{name}'? Tidak dapat dibatalkan.",
        "msg_confirm_archive_project": "Arsipkan '{name}'?",
        "msg_confirm_delete_group": "Hapus grup ini? Proyek akan dipindahkan ke Inbox.",
        "msg_error_open_project": "Tidak dapat membuka proyek: {error}",
        "msg_error_open_terminal": "Tidak dapat membuka terminal: {error}",
        "msg_error_open_merge": "Tidak dapat membuka Sublime Merge: {error}",
        "msg_sublime_not_found": "Sublime Merge tidak ditemukan. Atur lokasi di Preferensi.",
        "msg_no_projects_found": "Tidak ada folder proyek di direktori yang dipilih.",
        "msg_failed_import": "Gagal mengimpor {folder}: {error}",
        "msg_preferences_soon": "Dialog preferensi segera hadir!",
        
        # Shortcuts
        "shortcuts_title": "Pintasan Keyboard",
        "shortcuts_content": """Pintasan Keyboard:

⌘N / Ctrl+N        Impor Folder
⌘F / Ctrl+F        Fokus Pencarian
⌘O / Ctrl+O        Buka di Editor
⌘T / Ctrl+T        Buka di Terminal
⌘P / Ctrl+P        Sematkan/Lepas
⌘Delete / Ctrl+Delete  Arsipkan Proyek
⌘Shift+F / Ctrl+Shift+F  Hapus Filter
⌘\\ / Ctrl+\\      Tampilkan/Sembunyikan Sidebar
⌘, / Ctrl+,        Preferensi
⌘Q / Ctrl+Q        Keluar

↑/↓                Navigasi Proyek
Enter              Buka Proyek Terpilih
Escape             Hapus Pilihan""",
        
        # About
        "about_title": "Tentang Prodex",
        "about_content": """Prodex v{version}

Proyek Index - Manajer Proyek

Dibuat dengan Python + Tkinter
Desain: Apple HIG + Microsoft Fluent 2
Database: SQLite

© 2026 topkit""",
        
        # Status bar
        "status_ready": "Siap",
        "status_showing": "Menampilkan {count} proyek",
        "status_filters": "Filter: {filters}",
        "status_group": "Grup: {name}",
        "status_tags": "Tag: {tags}",
        "status_search": "Pencarian: {query}",
    },
}


# ==================== Language Detection ====================

def detect_language() -> str:
    """Detect system language, default to 'en'."""
    try:
        # Try LOCALE env first (more reliable on Linux)
        env_lang = os.environ.get('LANG') or os.environ.get('LC_ALL') or os.environ.get('LC_MESSAGES')
        if env_lang:
            lang = env_lang.split('.')[0]  # e.g., 'id_ID.UTF-8' -> 'id_ID'
            if lang.startswith('id'):
                return 'id'
            elif lang.startswith('en'):
                return 'en'
        
        # Fallback to locale module
        try:
            system_lang = locale.getlocale()[0]  # e.g., 'id_ID' or 'en_US'
            if system_lang:
                lang_code = system_lang.split('_')[0]
                if lang_code in ('id', 'en'):
                    return lang_code
        except Exception:
            pass
            
    except Exception:
        pass
    
    return 'en'


# ==================== Translation Functions ====================

_current_lang: Optional[str] = None


def set_language(lang: str) -> None:
    """Set current language."""
    global _current_lang
    _current_lang = lang if lang in TRANSLATIONS else "en"


def get_language() -> str:
    """Get current language."""
    global _current_lang
    if _current_lang is None:
        _current_lang = detect_language()
    return _current_lang


def t(key: str, **kwargs) -> str:
    """Translate key with optional format args."""
    lang = get_language()
    translations = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    text = translations.get(key, TRANSLATIONS["en"].get(key, key))
    if kwargs:
        try:
            text = text.format(**kwargs)
        except Exception:
            pass
    return text


# Short alias
_ = t