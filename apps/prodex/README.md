# Prodex

**Proyek Index** - Desktop application for project management with dynamic key:val categories, full-text search, and IDE integration.

Built with Python + Tkinter + SQLite.

## Features

- **Project CRUD** - Add, edit, pin, archive, delete projects
- **Dynamic Categories** - Per-project `key:val` pairs (e.g., `language:php`, `database:sqlite`, `framework:yii2`)
- **Multiple values per key** - e.g., `database:sqlite`, `database:mariadb` on same project
- **Full-text Search** - SQLite FTS5 across name, description, path
- **Category Filtering** - OR within key, AND across keys
- **Recent Projects** - Track and quickly access recently opened
- **IDE Integration** - Open in Sublime Text, Sublime Merge, VS Code, Terminal
- **Keyboard Shortcuts** - Full keyboard-driven workflow

## Screenshots

*(Add screenshots here)*

## Installation

### Requirements
- Python 3.11+
- Tkinter (usually included with Python)
- SQLite3 (stdlib)

### Setup

```bash
# Clone
cd /home/anoop/topkit/apps/prodex

# Create venv with system packages (needed for tkinter)
python3 -m venv venv --system-site-packages
source venv/bin/activate

# Run
python main.py
```

## Usage

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `⌘N` / `Ctrl+N` | New Project |
| `⌘F` / `Ctrl+F` | Focus Search |
| `⌘O` / `Ctrl+O` | Open in Editor |
| `⌘T` / `Ctrl+T` | Open in Terminal |
| `⌘P` / `Ctrl+P` | Toggle Pin |
| `⌘Delete` / `Ctrl+Delete` | Archive Project |
| `⌘Shift+F` / `Ctrl+Shift+F` | Clear Filters |
| `⌘\` / `Ctrl+\` | Toggle Sidebar |
| `⌘,` / `Ctrl+,` | Preferences |
| `↑/↓` | Navigate Projects |
| `Enter` | Open Selected |
| `Escape` | Clear Selection |

### Adding Categories

Categories are dynamic `key:value` pairs. Type in the sidebar filter input:
- Key autocomplete from existing keys
- Value autocomplete per key
- Press Enter or click + to add
- Multiple values per key supported

### Filtering

- Click category chips in sidebar to add filters
- OR logic for same key: `database: [sqlite, mariadb]`
- AND logic across keys: `language:python` + `framework:django`
- Search box filters name/description/path
- Clear all with `⌘Shift+F` or "Clear All" button

### Importing Projects

`File → Import Folder...` scans for project indicators (`.git`, `package.json`, `pyproject.toml`, etc.) and lets you bulk import.

## Configuration

Config stored in XDG directories:
- Data: `~/.local/share/topkit/prodex/prodex.db`
- Config: `~/.config/topkit/prodex/`
- Cache: `~/.cache/topkit/prodex/`

Editor paths configurable in Preferences (coming soon):
- Sublime Text
- Sublime Merge
- VS Code
- Cursor

## Architecture

```
prodex/
├── main.py              # Entry point
├── config.py            # Frozen dataclass config (XDG paths)
├── app/
│   ├── db/              # Database layer (SSoT)
│   │   ├── __init__.py  # All DB ops: projects, categories, FTS
│   │   ├── models.py    # Project, Category dataclasses
│   │   └── schema.py    # SQL reference
│   ├── ui/              # UI layer
│   │   ├── color.py     # Color utilities (hashing, lighten/darken)
│   │   ├── theme.py     # Apple HIG + Fluent 2 design system
│   │   ├── components.py # Reusable widgets
│   │   └── windows.py   # Main ProdexApp
│   └── tests/           # 132 tests
```

### Database Schema

- **projects**: id, name, path, description, is_pinned, is_archived, timestamps
- **categories**: id, project_id (FK), key, value (UNIQUE project_id, key, value)
- **recent_projects**: project_id (PK, FK), opened_at
- **projects_fts**: FTS5 virtual table with triggers

## Testing

```bash
# All tests (132)
python -m app.tests

# Specific modules
python -m app.tests.test_database
python -m app.tests.test_color
python -m app.tests.test_theme
python -m app.tests.test_components
python -m app.tests.test_windows
python -m app.tests.test_business_logic

# With pytest
python -m pytest app/tests/ -v
```

## Design System

Based on **Apple Human Interface Guidelines** + **Microsoft Fluent 2**:

- 4px base spacing unit
- System fonts (San Francisco / Segoe UI)
- Semantic colors with light/dark mode
- Consistent category colors via MD5 hash
- Tkinter-safe color handling (no alpha in hex)

## License

MIT License - see LICENSE file.

---

*Prodex v0.1.0 - Built with Python + Tkinter + SQLite*