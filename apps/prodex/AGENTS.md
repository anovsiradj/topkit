# Prodex - Agent Guidelines

## Project Overview
Prodex (Proyek Index) - Desktop application for project management with tagging, grouping, search, and IDE integration.

## Technology Stack
- **Language**: Python 3.15+
- **GUI Framework**: Tkinter (ttk for themed widgets)
- **Database**: SQLite (stdlib sqlite3)
- **Design System**: Apple HIG + Microsoft Fluent 2 principles

## Architecture Principles
- **Polymorphic anti-pattern** for everything
- **High coupling with facade pattern** → Hybrid loose coupling
- **Methodology**: Observe → Imitate → Modify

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
- **Color**: Semantic colors, support light/dark mode
- **Elevation**: Layered surfaces, subtle shadows
- **Materials**: Solid base, subtle transparency for overlays
- **Motion**: Reactive, direct, context-appropriate
- **Geometry**: Rounded corners (6-8px), consistent sizing

## Code Style
- Type hints everywhere
- Dataclasses for data models
- Protocol/ABC for interfaces
- Context managers for resources
- No global state (use dependency injection)

## File Structure
```
apps/prodex/
├── AGENTS.md
├── main.py              # Entry point
├── config.py            # Configuration
├── app/
│   ├── __init__.py
│   ├── db/              # Database layer
│   │   ├── __init__.py  # Main DB operations (SSoT)
│   │   ├── models.py    # Data models (dataclasses)
│   │   ├── repository.py # Repository pattern (alternative)
│   │   └── schema.py    # SQL schema reference
│   ├── ui/              # UI layer
│   │   ├── __init__.py
│   │   ├── theme.py     # Apple HIG + Fluent 2 design system
│   │   ├── components.py # Reusable UI components
│   │   └── windows.py   # Main ProdexApp window
│   └── tests/           # Test suite
│       ├── __init__.py
│       ├── conftest.py  # Pytest fixtures
│       ├── pytest.ini   # Pytest config
│       └── test_business_logic.py # Full-circle tests
```

## Database Schema
- **projects**: id, name, path, description, group_id, created_at, updated_at
- **groups**: id, name, color, icon, parent_id, sort_order
- **tags**: id, name, color, category (tag/flag)
- **project_tags**: project_id, tag_id (many-to-many)
- **project_metadata**: project_id, key, value (extensible)

## Key Features
1. **Project CRUD** - Add/remove/edit projects
2. **Tagging/Flagging** - Flexible tag system with categories
3. **Grouping by Context** - Hierarchical groups (contexts)
3. **Search** - Full-text search across projects
4. **Filter** - By group, tag, flag, custom queries
5. **IDE Integration** - Open in Sublime Text / Sublime Merge
6. **Deep Links** - Custom URL scheme for external apps

## Development Commands
```bash
# Run app
python main.py

# Run tests
python -m pytest app/tests/
python -m app.tests.test_business_logic

# Type check
python -m mypy .
```

## Safety Rules
- No sudo, no system package installs
- All temp files in ./tmp/
- No git commits without explicit instruction
- Co-Authored-By trailer on commits

## Development Guidelines
- To run python CLI use `py` (it is an alias)
- You must always use venv by `source venv/bin/activate`, so you dont break my debian/linux