# Prodex - Agent Guidelines

## Project Overview
Prodex (Proyek Index) - Desktop application for project management with dynamic key:val categories, full-text search, and IDE integration.

## Technology Stack
- **Language**: Python 3.15+
- **GUI Framework**: Tkinter (ttk for themed widgets)
- **Database**: SQLite (stdlib sqlite3)
- **Design System**: Apple HIG + Microsoft Fluent 2 principles

## Architecture Principles
- **Polymorphic anti-pattern** for everything
- **High coupling with facade pattern** → Hybrid loose coupling
- **Methodology**: Observe → Imitate → Modify
- **SSoT (Single Source of Truth)** - Database is the only source of truth
- **Idempotent operations** - Use `get_or_create`, `set_*` for safe repetition
- **Full-circle validation** - Every feature tested end-to-end (A→B→C→D→E→F)

## Design System (Apple HIG + Fluent 2)
### Core Principles
1. **Purpose** - Make something meaningful; focus on core features
2. **Agency** - Let users do things their way; freedom to explore
3. **Responsibility** - Act in users' best interest; privacy & safety
4. **Familiarity** - Build on known patterns; consistent visuals/interactions
5. **Flexibility** - Adapt to diverse contexts; accessibility first
6. **Simplicity** - Clear and direct; establish hierarchy
7. **Craft** - Care about every detail; quality sets tone
8. **Delight** - Make it human; satisfying experience

### Fluent 2 Additions
- **Natural on every platform** - Adapt to platform conventions
- **Built for focus** - Less visual clutter, calm & confident
- **One for all, all for one** - Inclusive design
- **Unmistakably Microsoft** - Signature experiences, personality

### Visual Language
- **Spacing**: 4px base unit, logical grouping with proximity
- **Typography**: System fonts (San Francisco / Segoe UI), clear hierarchy
- **Color**: Follows **Bootstrap 6 color modes** token structure — `bg-body→1..4`
  elevation ramp, `fg-body→1..4` foreground ramp, semantic primary/success/danger/
  warning/info. Hex values converted from Bootstrap's OKLCH tokens.
  See: https://getbootstrap.com/docs/6.0/customize/color-modes/
- **Components**: Cards follow Bootstrap's card component
  (https://getbootstrap.com/docs/6.0/components/card/); list view = card rows, grid view = responsive card grid
- **Category colors**: consistent hashing per category key (MD5 → hue)
- **Elevation**: Layered surfaces, subtle shadows
- **Motion**: Reactive, direct, context-appropriate
- **Geometry**: Rounded corners (6-8px), consistent sizing

## Code Style
- Type hints everywhere
- Dataclasses for data models (frozen, slots=True)
- Context managers for resources (db transactions)
- Tight coupling in DB layer (SSoT), loose coupling via facade
- Centralized color utilities (`app/ui/color.py`) - no inline color math
- No global state (use dependency injection)

## File Structure
```
apps/prodex/
├── AGENTS.md
├── main.py              # Entry point
├── config.py            # Configuration (XDG paths, frozen dataclass)
├── app/
│   ├── __init__.py
│   ├── db/              # Database layer (tightly-coupled, SSoT)
│   │   ├── __init__.py  # Main DB ops: projects, categories, FTS, stats
│   │   ├── models.py    # Project, Category dataclasses
│   │   ├── repository.py # Repository pattern (alternative, unused)
│   │   └── schema.py    # SQL schema reference
│   ├── ui/              # UI layer
│   │   ├── __init__.py
│   │   ├── color.py     # Color utilities (consistent hashing, lighten/darken)
│   │   ├── theme.py     # Apple HIG + Fluent 2 design system
│   │   ├── components.py # Reusable UI components
│   │   └── windows.py   # Main ProdexApp window
│   └── tests/           # Test suite (132 tests)
│       ├── __init__.py
│       ├── __main__.py  # Test runner
│       ├── conftest.py  # Pytest fixtures
│       ├── pytest.ini   # Pytest config
│       ├── test_config.py
│       ├── test_color.py
│       ├── test_theme.py
│       ├── test_database.py
│       ├── test_components.py
│       ├── test_windows.py
│       └── test_business_logic.py
```

## Database Schema (Simplified)
- **projects**: id, name, path, description, is_pinned, is_archived, last_opened_at, created_at, updated_at
- **categories**: id, project_id (FK), key, value, created_at (UNIQUE project_id, key, value)
- **recent_projects**: project_id (PK, FK), opened_at
- **projects_fts**: Virtual FTS5 table (name, description, path) with triggers
- **Views**: v_projects_detailed (projects + concatenated categories)

## Key Features
1. **Project CRUD** - Add/remove/edit projects with path, description, pin, archive
2. **Dynamic Categories** - Per-project `key:val` pairs (e.g., `language:php`, `database:sqlite`, `framework:yii2`)
3. **Multiple values per key** - e.g., `database:sqlite`, `database:mariadb` on same project
4. **Full-text Search** - SQLite FTS5 across name, description, path
5. **Category Filtering** - OR within key, AND across keys (e.g., `database:sqlite` AND `language:python`)
6. **Recent Projects** - Track last opened
7. **IDE Integration** - Open in Sublime Text / Sublime Merge / VS Code / Terminal
8. **Keyboard Shortcuts** - ⌘N New, ⌘F Search, ⌘O Open, ⌘P Pin, ⌘Del Archive, etc.

## Development Commands
```bash
# Run app
cd /home/anoop/topkit/apps/prodex
source venv/bin/activate
python main.py

# Run tests (132 tests)
python -m app.tests              # All tests
python -m app.tests.test_database
python -m app.tests.test_color
python -m app.tests.test_theme
python -m app.tests.test_components
python -m app.tests.test_windows
python -m app.tests.test_business_logic

# Or with pytest
python -m pytest app/tests/ -v
```

## Safety Rules
- No sudo, no system package installs
- All temp files in ./tmp/
- No git commits without explicit instruction
- Co-Authored-By trailer on commits
- Always use venv: `source venv/bin/activate`

## Development Guidelines
- To run python CLI use `py` (it is an alias)
- You must always use venv by `source venv/bin/activate`, so you dont break my debian/linux
- Use centralized color utilities (`app.ui.color`) - never inline color math
- All DB ops go through `app.db` functions (SSoT)
- Category keys/values created on-demand, no predefined taxonomies
- Tests must be full-circle: create → update → delete → verify cascade