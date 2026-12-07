# Prodex

**Proyek Index** - Desktop application for project management with dynamic key:val categories, full-text search, and IDE integration.

Built with Python + Tkinter + SQLite.

## Features

- **Project CRUD** - Add, edit, pin, archive, delete projects
- **Bulk Import Folder** - pick a root folder, import every child folder with `.git`
- **Dynamic Categories** - Per-project `key:val` pairs (e.g., `language:php`, `database:sqlite`, `framework:yii2`)
- **Multiple values per key** - e.g., `database:sqlite`, `database:mariadb` on same project
- **Search** - substring match across name, description, path (works while you type)
- **Category Filtering** - OR within key, AND across keys
- **Recent Projects** - Track and quickly access recently opened
- **IDE Integration** - Open in Sublime Text, Sublime Merge, VS Code, Terminal
- **List / Grid card views** - configurable grid columns (3, 4, 6, 8)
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
| `⌘N` / `Ctrl+N` | Import Folder |
| `⌘F` / `Ctrl+F` | Focus Search |
| `⌘O` / `Ctrl+O` | Open in Editor |
| `⌘T` / `Ctrl+T` | Open in Terminal |
| `⌘P` / `Ctrl+P` | Toggle Pin |
| `⌘Delete` / `Ctrl+Delete` | Archive Project |
| `⌘Shift+F` / `Ctrl+Shift+F` | Clear Filters |
| `⌘\` / `Ctrl+\` | Toggle Sidebar |
| `⌘,` / `Ctrl+,` | Preferences |
| `⌘Q` / `Ctrl+Q` | Quit |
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

- Click category chips in sidebar to add filters (the badge shows the value, the key
  heads the group - badges wrap onto multiple rows to fit the 240px sidebar)
- OR logic for same key: `database: [sqlite, mariadb]`
- AND logic across keys: `language:python` + `framework:django`
- Search box filters name/description/path
- Clear all with `⌘Shift+F` or "Clear All" button

### Importing Projects

`File → Import Folder...` picks a folder - that folder **is** the project. No subfolder scanning, no selection dialog.

### Bulk Import Folder

`File → Bulk Import Folder...` picks a **root** folder, then imports every **child folder that contains a `.git` directory** as its own project:

```
~/projects/              ← pick this
├── prodex/      (.git)  → imported
├── notes-api/   (.git)  → imported
├── vendor-lib/          → skipped (no .git)
└── README.md            → skipped (a file)
```

- Only immediate children are scanned (no recursion), and the root itself is not added.
- `.git` may be a directory (normal clone) or a *file* (submodule/worktree) - both count.
- Projects already in the list are skipped, one transaction per folder, so a
  duplicate path never aborts the batch.
- A summary dialog reports how many were added and how many already existed.

### Project Cards

Projects are rendered as [Bootstrap 6 cards](https://getbootstrap.com/docs/6.0/components/card/):

- **List view** - horizontal card rows (`.card.card-row`): leading icon, project body, and
  an action group (`↗` open in editor, `⋮` more actions) on the trailing edge.
- **Grid view** - `.row.row-cols-N`: N equal-width columns per row, every card fills its
  column so a row's cards share one height.
- Category badges (sidebar and card) wrap onto a new row instead of being clipped when the
  column is narrow.

The view toggle sits at the **top of the sidebar, above the search box**. The grid column
count is configurable via `View → Grid → 3 / 4 / 6 / 8 Columns` (default 3) and is
remembered in the database.

Both the selected view mode and the column count are stored in the `settings` table, so
they survive restarts and UI rebuilds (e.g. a language switch).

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
│   │   ├── __init__.py  # All DB ops: projects, categories, search, stats
│   │   ├── models.py    # Project, Category dataclasses
│   │   └── schema.py    # SQL reference
│   ├── ui/              # UI layer
│   │   ├── color.py     # Color utilities (hashing, lighten/darken)
│   │   ├── theme.py     # Apple HIG + Fluent 2 design system
│   │   ├── components.py # Reusable widgets
│   │   ├── sidebar.py   # Sidebar: view toggle, search, category badges
│   │   ├── mainbar.py   # Mainbar: Bootstrap project cards (list / grid)
│   │   └── windows.py   # Main ProdexApp
│   └── tests/           # 319 tests
```

### Database Schema

- **projects**: id, name, path, description, is_pinned, is_archived, timestamps
- **categories**: id, project_id (FK), key, value (UNIQUE project_id, key, value)
- **recent_projects**: project_id (PK, FK), opened_at

## Testing

```bash
# All tests (319)
python -m app.tests

# Specific modules
python -m app.tests.test_database
python -m app.tests.test_color
python -m app.tests.test_theme
python -m app.tests.test_components
python -m app.tests.test_windows
python -m app.tests.test_view_layout
python -m app.tests.test_business_logic

# With pytest
python -m pytest app/tests/ -v
```

## Design System

Based on **Apple Human Interface Guidelines** + **Microsoft Fluent 2**:

- 4px base spacing unit
- System fonts (San Francisco / Segoe UI)
- Semantic colors with light/dark mode, following **Bootstrap 6 color modes**
  (`bg-body→1..4` elevation ramp, `fg-body→1..4` foreground ramp)
- Consistent category colors via MD5 hash
- Tkinter-safe color handling (no alpha in hex)

### A note on ghost buttons

`background="transparent"` is **not** a valid Tk color. The `clam` theme swallows
the resulting error and collapses the ttk button to a few pixels, so every "ghost"
/ icon button style instead uses the background color of the surface it sits on
(`Ghost.TButton` = `bg_primary`, `Card.TGhost.TButton` = `bg_secondary`, ...).

## License

MIT License - see LICENSE file.

---

*Prodex v0.1.0 - Built with Python + Tkinter + SQLite*