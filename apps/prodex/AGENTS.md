# Prodex - Agent Guidelines

## Project Overview
Prodex (Proyek Index) - Desktop application for project management with dynamic key:val categories, substring search, and IDE integration.

## Technology Stack
- **Language**: Python 3.15+
- **GUI Framework**: Tkinter (ttk for themed widgets) + ttkbootstrap (checkbox artwork)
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
- **Spacing**: **Bootstrap 6 spacing utilities** - the scale is the SSoT in
  `app/ui/theme.py` (`Spacing.s0` … `Spacing.s12`) and mirrors Bootstrap's
  `$spacers` map (`$spacer = 1rem = 16px`): `s1`=4, `s2`=6, `s3`=8, `s4`=12,
  `s5`=16, `s6`=20, `s7`=24, `s8`=28, `s9`=32, `s10`=36, `s11`=40, `s12`=48.
  One scale for **padding, margin, gap and space** - `Spacing.s4` is the value
  of `.p-4`, `.m-4`, `.gap-4` and `.space-y-4` alike. Never hardcode a pixel
  value in a layout: take it from `Spacing`.
  See: https://getbootstrap.com/docs/6.0/utilities/space/ · /padding/ ·
  /margin/ · /gap/
  - **Gap / space**: the grid gutters are `.g-4` (12px, half of it on each side
    of a cell, no edge padding), the chips of a `FlowFrame` are `.gap-2` (6px,
    rows included), the card body blocks are `.gap-2` (a subtitle reduces the
    gap above it), the sidebar sections are `.space-y-3` (8px).
  - **Padding**: a button is `.btn` (12px × 6px), a ghost/small button is
    `.btn-sm` (8px × 4px), an entry is `.form-control` (12px × 6px), the
    search entry is `.form-control-lg` (16px × 8px), a chip is 6px × 4px, a
    card body is 16px × 12px, a dialog body is `.p-5` (16px).
- **Typography**: System fonts (San Francisco / Segoe UI), clear hierarchy
- **Color**: Follows **Bootstrap 6 color modes** token structure — `bg-body→1..4`
  elevation ramp, `fg-body→1..4` foreground ramp, semantic primary/success/danger/
  warning/info. Hex values converted from Bootstrap's OKLCH tokens.
  See: https://getbootstrap.com/docs/6.0/customize/color-modes/
- **Components**: Cards follow Bootstrap's card component
  (https://getbootstrap.com/docs/6.0/components/card/)
  - **List view** = horizontal **card row** (`.card.card-row`): leading icon, card body
    (title / subtitle / badges), action group on the trailing edge
  - **Grid view** = **grid rows** (`.row.row-cols-N`): N equal-width columns per row.
    Every card sits in a **3:4 cell (height = 3, width = 4)** (`GRID_ASPECT_RATIO`,
    `keep_aspect_ratio()`: the cell height is recomputed from its allocated width,
    `pack_propagate(False)` so the content cannot win, `sticky="new"` so a 1px
    grid-rounding neighbour is not stretched out of ratio). The ratio is the
    **minimum** height, not a hard cap: a cell whose content needs more room
    (a project with many category chips) grows, so nothing is ever clipped.
  - Cards have no fixed width: they fill the parent column (`.card` has no default width)
- **Card text fitting**: `EllipsisLabel` (one line + `...`) for title and path,
  `WrapEllipsisLabel` (wrap, clamp to `DESCRIPTION_MAX_LINES` lines + `...`) for
  the description. Both re-fit on every `<Configure>` (a card's width is unknown
  at build time) and always expose the full text as a tooltip - HTML `title`
  semantics - so hovering a truncated line shows everything.
  **Exceptions: category chips.** Categories are never clamped: every category
  of the project gets a chip (they wrap onto a new row, and the grid cell grows
  for them) - there is no "first 3 + +N" cap and no tooltip substitute. The
  same value in the sidebar badges is grouped per key, so a chip row must not
  hide what the project really has.
- **Category colors**: consistent hashing per category key (MD5 → hue)
- **Ghost buttons**: never set a ttk background to `"transparent"` - it is not a Tk
  color and clam silently collapses the button to a few pixels. Use the background
  color of the surface the button sits on instead (see `theme.py`).
- **Unicode icons**: supplementary-plane characters need 8-digit `\U` escapes
  (`"\u1F4C1"` parses as `U+1F4C` + `"1"` and renders as garbage).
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
│   │   └── __init__.py  # Main DB ops: projects, categories, search, stats
│   ├── ui/              # UI layer
│   │   ├── __init__.py
│   │   ├── color.py     # Color utilities (consistent hashing, lighten/darken)
│   │   ├── theme.py     # Apple HIG + Fluent 2 design system
│   │   ├── widgets/     # Reusable UI widgets - one widget per module
│   │   │   ├── __init__.py
│   │   │   ├── tooltip.py
│   │   │   ├── debounce.py
│   │   │   ├── search.py
│   │   │   ├── labels.py
│   │   │   ├── flow.py
│   │   │   ├── category_input.py
│   │   │   ├── chip.py
│   │   │   ├── empty_state.py
│   │   │   ├── dialog.py
│   │   │   ├── project_dialog.py
│   │   │   ├── category_dialog.py
│   │   │   ├── bulk_category_dialog.py
│   │   │   └── context_menu.py
│   │   ├── sidebar.py   # Search + view toggle + category badges
│   │   ├── mainbar.py   # Project cards (list card-row / grid)
│   │   └── windows.py   # Main ProdexApp window
│   ├── vendors/         # Glue this app adds to a third-party package
│   │   └── ttkbootstrap/
│   │       ├── __init__.py
│   │       ├── style_host.py  # Bridge ttkbootstrap's assets onto our ttk.Style
│   │       └── checkbox.py    # ttkbootstrap checkbox indicator recipe
│   └── tests/           # Test suite (431 tests)
│       ├── __init__.py
│       ├── __main__.py  # Test runner
│       ├── conftest.py  # Pytest fixtures
│       ├── pytest.ini   # Pytest config
│       ├── test_config.py
│       ├── test_color.py
│       ├── test_theme.py
│       ├── test_database.py
│       ├── test_widgets.py
│       ├── test_windows.py
│       ├── test_sidebar.py
│       ├── test_mainbar.py
│       ├── test_view_layout.py
│       ├── test_theme_switching.py
│       ├── test_import_folder.py
│       ├── test_bulk_import.py
│       ├── test_i18n.py
│       ├── test_integration.py
│       └── test_business_logic.py
```

## Layout Rules

- **Sidebar** (`app/ui/sidebar.py`) - view toggle (top, above search) → search box →
  **selected items** → active filters → category badges → stats. No toolbar, no project
  content. Category badges show only the **value** (the key is the group label) and wrap
  onto multiple rows with `FlowFrame` - the sidebar is only 240px wide.
- **Selected items section** - "Selected Items (N) [Clear]" sits between the search box
  and "Active Filters". It is hidden while nothing is checked (same rule as the active
  filters) and its Clear button empties the bulk selection. Both sections are rebuilt
  (not emptied) when their content changes: Tk never shrinks a frame to the size of its
  new content, so an emptied frame would leave a gap.
- **Mainbar** (`app/ui/mainbar.py`) - project cards **only**. No view buttons, no
  content buttons, no heading. The scrollable frame (`Mainbar.canvas` window item) must
  follow the canvas width, otherwise cards collapse to their natural width.
- **The scrollable frame follows its content** - `Mainbar._sync_canvas()` sets the size
  of the canvas window item, the scrollregion and the scroll offset. Tk does **not**
  shrink a canvas window item when its content gets shorter, so a stale size (and a
  stale scroll offset) left the cards outside the viewport: the mainbar looked empty
  after a search. The offset is read in pixels *before* the scrollregion changes and
  is clamped to the new content. The empty state fills the viewport (the window item
  gets the canvas height), because its content is *packed* - a placed child does not
  count for the requested size, so the empty state would collapse to 1x1.
- **Grid gutters** - the cards of a grid row are separated by the Bootstrap `.g-4`
  gutter (12px): half of it on each side of the cell (`Spacing.s2`), so the row has
  no edge padding (Bootstrap 6 rows use a native CSS gap). The list view separates
  its cards with `.mb-4` (12px).
- **Dialogs fit their content** - `BaseDialog._fit_to_content()` grows a dialog
  when its content asks for more than the fixed height (the spacing between the
  fields is part of the content, so a fixed height would cut it off). The
  measurement needs a flushed layout (`update()`), because the idle callback can
  run before the geometry manager has measured the children (the height of the
  chip rows is only known when their `<Configure>` event was delivered).
  The body of a dialog is a **scrollable canvas** and the buttons live in a
  **pinned footer** (`BaseDialog.footer`), so a dialog that is taller than the
  screen (a project with many category chips) still has reachable buttons: the
  dialog stops at the screen height (`_max_height()`) and the body scrolls.
  The height of the canvas window item is **not pinned** - Tk resizes it with
  the content; a pinned height squeezes the content (the chips would collapse
  into nothing). The width *is* pinned (the body follows the canvas width),
  otherwise the badges of the category list get squeezed into a column of
  nothing.
- **Card selection** - every card carries a checkbox in its action group, left of the
  editor button. The checkbox is the *only* bulk-selection control (no Ctrl/Shift+Click):
  `Mainbar.selected_projects` holds the checked project ids, `Mainbar.focused_project`
  is the single card the menu / keyboard shortcuts act on. Clicking the card body only
  focuses it - the editor opens from the explicit open button (the double-click binding
  was removed). A checked card (and the focused card) wears the `CardSelected` look -
  that is the checked indicator on the card itself.
- **Checkbox artwork** - the card checkbox (and the category chip checkboxes of the bulk
  editor) are drawn with **ttkbootstrap**'s indicator, not clam's default. The bridge
  lives in `app/vendors/ttkbootstrap/` (the upstream package stays untouched):
  `StyleHost` gives ttkbootstrap's asset/layout helpers the app's own `ttk.Style`
  (ttkbootstrap's `Style` is a process-wide singleton bound to the default Tk root, so
  it cannot be the app's style engine). The host owns the rendered `PhotoImage`s and
  has to outlive the style object - a collected image leaves the indicator blank.
  ttk has no `element delete`, so every theme gets its own indicator element
  (`<style>.indicator.<theme>`) and the layout is pointed at it.
- **Text inputs are debounced** - every text input reports through `Debouncer`
  (`app/ui/widgets/debounce.py`): the pending callback is cancelled on every
  keystroke and delivered once, `delay_ms` after the last one. The project search
  (250ms) re-queries the database and rebuilds every card; the category key/value
  entries (150ms) rebuild the suggestion popup. Never call a callback straight
  from a `trace` / `<KeyRelease>` handler - it rebuilds the UI per keystroke.
  `SearchEntry` reports every **real** value change - a programmatic
  `set_value()` too, even when the entry does not have the focus (the
  click-outside blur makes the unfocused state the normal one). The placeholder
  is not a query and is never reported (it is set with the suppression flag).
  `ProdexApp._on_search_change` ignores a query that did not change, so a
  report never rebuilds the cards twice.
- **Click outside blurs the search box** - Tk only moves the keyboard focus when
  the clicked widget can take it, so a click on a label, a card or the canvas
  leaves the focus in the search entry. `ProdexApp._on_click_outside` (a
  `bind_all("<Button-1>")` on the root, `add="+"`) moves the focus to the clicked
  widget - web-style. Only the **search entry** is blurred: the dialogs already
  keep their focus, and a global blur would take the focus out of their inputs.
  Native menus and scrollbars are ignored (`CLICK_IGNORE_CLASSES`): clicking them
  is not a "click somewhere else".
- **Bulk category edit** - `BulkCategoryDialog` embeds the same `CategoryInput` as the
  single-project form (so the key/value autocomplete is identical); each chip carries a
  checkbox and only the ticked categories are applied to every selected project.
  The dialog lists **only the categories shared by every selected project** (the
  intersection): the ticked ones are **added** to every project, the ones that are
  unticked are **removed** from every project. The categories a single project has
  on its own are never shown and never overridden - the bulk edit never replaces a
  project's category set wholesale. The write is one transaction
  (`apply_bulk_categories` in `app/db/__init__.py`), so a failure cannot leave a
  half-applied edit.
- **View state** lives in `ProdexApp` (`view_mode`, `grid_columns`) and is persisted in
  the `settings` table, so it survives UI rebuilds (language switch) and restarts.
- Menu radio groups (theme / language / view mode / grid columns) must share a
  `StringVar`; passing only `command` leaves the entry without a selection indicator.
- Category badges (sidebar values and card chips) live in a `FlowFrame` so they wrap
  onto a new row instead of being clipped by a narrow column. A removed child
  closes its gap: the flow binds `<Destroy>` of its children and lays out again
  (a destroyed child leaves a hole otherwise, because the children are *placed*).
- **ttk widgets are not `tk.Frame`/`tk.Widget` subclasses** in this Python: use
  `widget.winfo_class()` (or the ttk class itself) when filtering widgets. An
  `isinstance(w, tk.Frame)` check silently returns False and turns a test into a
  vacuous pass.
- **Tests never touch the user's database**: `app/tests/__init__.py` redirects the
  XDG directories to a throwaway folder *before* `config` is imported (config builds
  the DB path from `XDG_DATA_HOME`). Any test that reads/writes the real DB is a
  regression - see `test_config.py::test_tests_use_an_isolated_database`.
- **Popup menus** (`ContextMenu.show`): `tk_popup` installs a global grab on the menu
  and that grab *is* the dismissal mechanism - Tk's `bind Menu <Button>`/`<ButtonRelease>`
  handlers unpost the menu only because the grab routes every click to it. Never call
  `grab_release()` after `tk_popup`: without the grab, clicks go to the window under
  the pointer and the popup stays on screen (only Escape still closes it).

## Database Schema (Simplified)
- **projects**: id, name, path, description, is_pinned, is_archived, last_opened_at, created_at, updated_at
- **categories**: id, project_id (FK), key, value, created_at (UNIQUE project_id, key, value)
- **recent_projects**: project_id (PK, FK), opened_at
- No `projects_fts`: the FTS5 index + its three sync triggers were dropped
  (`_DROP_FTS_SQL` migrates existing databases) because nothing used them.
- **Views**: v_projects_detailed (projects + concatenated categories)

## Database Rules
- All values go through `?` placeholders; column names are built from whitelists
  only (`update_project`'s `allowed` set).
- **Search uses LIKE, not FTS5 `MATCH`**: `MATCH` only matches whole tokens, so
  typing "a"/"alp" found nothing (the box looked broken), and its argument is an
  FTS5 *expression* where `-`, `:`, `(`, `"`, `+` are syntax. The pattern comes
  from `search_pattern()`: **letters/digits are literal, every other character
  becomes a single `%`** ("i b samba" -> `%i%b%samba%`, "node-js" -> `%node%js%`,
  "c++" -> `%c%`), so a typed `%`/`_` can never be a wildcard and no ESCAPE
  clause is needed. Test: `test_database.TestSearch`.
- Dropping a table **must** drop its triggers in the same script: leaving
  `projects_ai/ad/au` behind made every project write fail with
  "no such table: projects_fts".

## Key Features
1. **Project CRUD** - Add/remove/edit projects with path, description, pin, archive
2. **Dynamic Categories** - Per-project `key:val` pairs (e.g., `language:php`, `database:sqlite`, `framework:yii2`)
3. **Multiple values per key** - e.g., `database:sqlite`, `database:mariadb` on same project
4. **Search** - `LIKE '%term%'` across name, description, path (`get_projects`);
   substring matching, so partial names work while typing. The query is
   **debounced** (`SearchEntry`, 250ms): the app re-queries the database and
   rebuilds every card on each change, so the search must not fire per keystroke.
   The category suggestion popup is debounced the same way (150ms).
5. **Category Filtering** - OR within key, AND across keys (e.g., `database:sqlite` AND `language:python`)
6. **Recent Projects** - Track last opened
7. **IDE Integration** - Open in Sublime Text / Sublime Merge / VS Code / Terminal
8. **List/Grid views** - view toggle in the sidebar; grid columns configurable via
   `View > Grid` (3/4/6/8), persisted in the `settings` table
9. **Bulk Import Folder** - `File > Bulk Import Folder...` picks a root folder and
   imports every immediate child folder containing `.git` (dir *or* file) as a project;
   `scan_git_child_folders()` in `windows.py`, one `create_project()` transaction per
   folder (a duplicate path is skipped, never fatal)
9. **Keyboard Shortcuts** - ⌘N Import, ⌘F Search, ⌘O Open, ⌘P Pin, ⌘Del Archive, etc.
   Every accelerator shown in the menu bar must have a matching key binding
   (`shortcut_mod()` in `windows.py` provides the platform modifier: Cmd on
   macOS, Ctrl elsewhere).

## Development Commands
```bash
# Run app
cd /home/anoop/topkit/apps/prodex
source venv/bin/activate
python main.py

# Run tests (431 tests)
python -m app.tests              # All tests
python -m app.tests.test_database
python -m app.tests.test_color
python -m app.tests.test_theme
python -m app.tests.test_widgets
python -m app.tests.test_windows
python -m app.tests.test_view_layout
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