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
        
        # Menubar
        "menu_file": "File",
        "menu_edit": "Edit",
        "menu_view": "View",
        "menu_project": "Project",
        "menu_help": "Help",
        
        # File menu
        "file_import_folder": "Import Folder...",
        "file_bulk_import_folder": "Bulk Import Folder...",
        "file_preferences": "Preferences...",
        "file_quit": "Quit",
        "file_manage_categories": "Manage Categories...",
        
        # Edit menu
        "edit_search": "Search",
        "edit_clear_filters": "Clear Filters",
        
        # View menu
        "view_toggle_sidebar": "Toggle Sidebar",
        "view_list_view": "List View",
        "view_grid_view": "Grid View",
        "view_grid_columns": "Grid",
        "view_grid_3": "3 Columns",
        "view_grid_4": "4 Columns",
        "view_grid_6": "6 Columns",
        "view_grid_8": "8 Columns",
        "view_light_mode": "Light Mode",
        "view_dark_mode": "Dark Mode",
        "view_system": "System",
        
        # Project menu
        "project_open_sublime_text": "Open in Sublime Text",
        "project_open_sublime_merge": "Open in Sublime Merge",
        "project_open_terminal": "Open in Terminal",
        "project_pin": "Pin/Unpin",
        "project_archive": "Archive",
        "project_delete": "Delete",
        "project_edit": "Edit Project...",
        "project_bulk_edit_categories": "Edit Categories ({count})...",
        
        # Help menu
        "help_language": "Language",
        "help_language_english": "English",
        "help_language_indonesian": "Bahasa Indonesia",
        "help_shortcuts": "Keyboard Shortcuts",
        "help_about": "About Prodex",
        
        # Sidebar
        "search_placeholder": "Search ...",
        "sidebar_active_filters": "Active Filters",
        "sidebar_clear_all": "Clear All",
        "sidebar_selected_items": "Selected Items ({count})",
        "sidebar_clear_selection": "Clear",
        "sidebar_stats": "{projects} projects | {keys} keys | {values} values",
        
        # Content
        "content_no_projects": "No Projects",
        "content_no_projects_msg": "Import a folder to get started",
        
        # Dialogs
        "dialog_import_projects": "Import Projects",
        "dialog_select_root_folder": "Select Root Folder",
        "dialog_add_project": "Add Project",
        "dialog_edit_project": "Edit Project",
        "dialog_manage_categories": "Manage Categories",
        "dialog_category_keys_values": "Category Keys & Values",
        "dialog_select_directory": "Select Project Directory",
        "dialog_name": "Name",
        "dialog_path": "Path",
        "dialog_categories": "Categories (key:value)",
        "dialog_description": "Description",
        "dialog_browse": "Browse...",
        "dialog_cancel": "Cancel",
        "dialog_save": "Save",
        "dialog_close": "Close",
        "dialog_apply": "Apply",
        "dialog_bulk_edit_instructions": "Categories shared by all selected projects are listed. Checked ones are added to every selected project, unchecking a shared one removes it from all of them. Add new categories below.",
        "dialog_categories_to_apply": "Categories to apply:",
        "dialog_key": "Key",
        "dialog_value": "Value",

        # Actions
        "action_open": "Open in editor",
        "action_more": "More actions",
        "action_filter_by": "Filter by {category}",
        "action_select_project": "Select project",
        
        # Messages
        "msg_confirm_delete_project": "Permanently delete '{name}'? This cannot be undone.",
        "msg_confirm_archive_project": "Archive '{name}'?",
        "msg_error_open_project": "Could not open project: {error}",
        "msg_error_duplicate_path": "Another project already uses this path.",
        "msg_error_open_terminal": "Could not open terminal: {error}",
        "msg_error_open_merge": "Could not open Sublime Merge: {error}",
        "msg_sublime_not_found": "Sublime Merge not found. Set path in Preferences.",
        "msg_failed_import": "Failed to import {folder}: {error}",
        "msg_bulk_import_done": "Found {total} folder(s) with .git in {folder}: {added} added, {skipped} already in the list.",
        "msg_bulk_import_none": "No folder with .git found in {folder}.",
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
        "status_search": "Search: {query}",
    },
    
    "id": {
        # App
        "app_title": "Prodex",
        
        # Menubar
        "menu_file": "Berkas",
        "menu_edit": "Sunting",
        "menu_view": "Tampilan",
        "menu_project": "Proyek",
        "menu_help": "Bantuan",
        
        # File menu
        "file_import_folder": "Impor Folder...",
        "file_bulk_import_folder": "Impor Folder Massal...",
        "file_preferences": "Preferensi...",
        "file_quit": "Keluar",
        "file_manage_categories": "Kelola Kategori...",
        
        # Edit menu
        "edit_search": "Pencarian",
        "edit_clear_filters": "Hapus Filter",
        
        # View menu
        "view_toggle_sidebar": "Tampilkan/Sembunyikan Sidebar",
        "view_list_view": "Tampilan Daftar",
        "view_grid_view": "Tampilan Grid",
        "view_grid_columns": "Grid",
        "view_grid_3": "3 Kolom",
        "view_grid_4": "4 Kolom",
        "view_grid_6": "6 Kolom",
        "view_grid_8": "8 Kolom",
        "view_light_mode": "Mode Terang",
        "view_dark_mode": "Mode Gelap",
        "view_system": "Sistem",
        
        # Project menu
        "project_open_sublime_text": "Buka di Sublime Text",
        "project_open_sublime_merge": "Buka di Sublime Merge",
        "project_open_terminal": "Buka di Terminal",
        "project_pin": "Sematkan/Lepas",
        "project_archive": "Arsipkan",
        "project_delete": "Hapus",
        "project_edit": "Sunting Proyek...",
        "project_bulk_edit_categories": "Sunting Kategori ({count})...",
        
        # Help menu
        "help_language": "Bahasa",
        "help_language_english": "English",
        "help_language_indonesian": "Bahasa Indonesia",
        "help_shortcuts": "Pintasan Keyboard",
        "help_about": "Tentang Prodex",
        
        # Sidebar
        "search_placeholder": "Pencarian ...",
        "sidebar_active_filters": "Filter Aktif",
        "sidebar_clear_all": "Hapus Semua",
        "sidebar_selected_items": "Item Terpilih ({count})",
        "sidebar_clear_selection": "Hapus",
        "sidebar_stats": "{projects} proyek | {keys} kunci | {values} nilai",
        
        # Content
        "content_no_projects": "Tidak Ada Proyek",
        "content_no_projects_msg": "Impor folder untuk memulai",
        
        # Dialogs
        "dialog_import_projects": "Impor Proyek",
        "dialog_select_root_folder": "Pilih Folder Root",
        "dialog_add_project": "Tambah Proyek",
        "dialog_edit_project": "Sunting Proyek",
        "dialog_manage_categories": "Kelola Kategori",
        "dialog_category_keys_values": "Kunci & Nilai Kategori",
        "dialog_select_directory": "Pilih Direktori Proyek",
        "dialog_name": "Nama",
        "dialog_path": "Lokasi",
        "dialog_categories": "Kategori (kunci:nilai)",
        "dialog_description": "Deskripsi",
        "dialog_browse": "Telusuri...",
        "dialog_cancel": "Batal",
        "dialog_save": "Simpan",
        "dialog_close": "Tutup",
        "dialog_apply": "Terapkan",
        "dialog_bulk_edit_instructions": "Kategori yang dimiliki bersama semua proyek terpilih ditampilkan. Yang dicentang ditambahkan ke semua proyek terpilih, mengosongkan yang bersama menghapus dari semuanya. Tambah kategori baru di bawah.",
        "dialog_categories_to_apply": "Kategori yang diterapkan:",
        "dialog_key": "Kunci",
        "dialog_value": "Nilai",

        # Actions
        "action_open": "Buka di editor",
        "action_more": "Aksi lainnya",
        "action_filter_by": "Filter berdasarkan {category}",
        "action_select_project": "Pilih proyek",
        
        # Messages
        "msg_confirm_delete_project": "Hapus permanen '{name}'? Tidak dapat dibatalkan.",
        "msg_confirm_archive_project": "Arsipkan '{name}'?",
        "msg_error_open_project": "Tidak dapat membuka proyek: {error}",
        "msg_error_duplicate_path": "Proyek lain sudah memakai lokasi ini.",
        "msg_error_open_terminal": "Tidak dapat membuka terminal: {error}",
        "msg_error_open_merge": "Tidak dapat membuka Sublime Merge: {error}",
        "msg_sublime_not_found": "Sublime Merge tidak ditemukan. Atur lokasi di Preferensi.",
        "msg_failed_import": "Gagal mengimpor {folder}: {error}",
        "msg_bulk_import_done": "Ditemukan {total} folder ber-.git di {folder}: {added} ditambahkan, {skipped} sudah ada di daftar.",
        "msg_bulk_import_none": "Tidak ada folder ber-.git di {folder}.",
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