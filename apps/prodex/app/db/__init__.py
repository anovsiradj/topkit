"""Prodex Database - Simplified with dynamic key:val categories."""

from __future__ import annotations
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from config import get_db_config


# ==================== Schema ====================

# Removed: the FTS5 index (projects_fts) and its three sync triggers. The list
# query searches with LIKE now, so the index was unused - and its triggers cost
# a write on every INSERT/UPDATE/DELETE. Dropping the triggers first is required:
# leaving them behind would break every project write ("no such table").
_DROP_FTS_SQL = """
DROP TRIGGER IF EXISTS projects_ai;
DROP TRIGGER IF EXISTS projects_ad;
DROP TRIGGER IF EXISTS projects_au;
DROP TABLE IF EXISTS projects_fts;
"""

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- App settings (key-value store for preferences)
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Projects: Core entity
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    is_pinned BOOLEAN DEFAULT 0,
    is_archived BOOLEAN DEFAULT 0,
    last_opened_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Categories: Dynamic key:val pairs (e.g., "language:php", "framework:yii2")
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, key, value)
);

-- Index for fast category queries
CREATE INDEX IF NOT EXISTS idx_categories_project ON categories(project_id);
CREATE INDEX IF NOT EXISTS idx_categories_key ON categories(key);
CREATE INDEX IF NOT EXISTS idx_categories_key_value ON categories(key, value);

-- Recent projects tracking
CREATE TABLE IF NOT EXISTS recent_projects (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Views
CREATE VIEW IF NOT EXISTS v_projects_detailed AS
SELECT
    p.id, p.name, p.path, p.description,
    p.is_pinned, p.is_archived, p.last_opened_at, p.created_at, p.updated_at,
    GROUP_CONCAT(c.key || ':' || c.value, ',') AS categories
FROM projects p
LEFT JOIN categories c ON p.id = c.project_id
WHERE p.is_archived = 0
GROUP BY p.id;

-- Insert schema version
INSERT OR IGNORE INTO schema_version (version) VALUES (1);
"""


# ==================== Data Classes ====================

@dataclass(slots=True)
class Project:
    id: int
    name: str
    path: str
    description: str = ""
    is_pinned: bool = False
    is_archived: bool = False
    last_opened_at: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    categories: list = None
    
    def __post_init__(self):
        if self.categories is None:
            self.categories = []
    
    @property
    def display_path(self) -> str:
        """Shortened path for display."""
        from pathlib import Path
        home = str(Path.home())
        if self.path.startswith(home):
            return "~" + self.path[len(home):]
        return self.path


# ==================== Database Connection ====================

_conn: Optional[sqlite3.Connection] = None


def get_conn() -> sqlite3.Connection:
    """Get singleton database connection."""
    global _conn
    if _conn is None:
        db_config = get_db_config()
        _conn = sqlite3.connect(
            db_config.path,
            timeout=db_config.timeout,
            check_same_thread=db_config.check_same_thread,
            isolation_level=db_config.isolation_level,
        )
        _conn.row_factory = sqlite3.Row
        for pragma, value in db_config.pragmas.items():
            _conn.execute(f"PRAGMA {pragma} = {value}")
        _init_db()
    return _conn


def _init_db() -> None:
    """Initialize schema (and migrate old databases)."""
    conn = get_conn()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.executescript(_DROP_FTS_SQL)
    conn.commit()


@contextmanager
def tx():
    """Transaction context manager."""
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


# ==================== Projects ====================

def search_pattern(term: str) -> str:
    r"""Turn a search term into a LIKE pattern.

    Letters and digits must match literally; **every other character** (spaces,
    `-`, `_`, `%`, `.`, punctuation, any unicode symbol) becomes a single ``%``,
    and runs of them collapse:

        "i b samba"   -> "%i%b%samba%"
        "node-js"     -> "%node%js%"     (also matches "node js", "node.js")
        "c++"         -> "%c%"
        "  a   b  "   -> "%a%b%"

    Because the pattern is built only from alphanumeric runs plus our own ``%``,
    a typed ``%`` or ``_`` can never leak in as a wildcard - no ESCAPE clause
    needed. An all-punctuation term returns "" (no filter, i.e. show all).
    """
    words = re.findall(r"[^\W_]+", term)     # alphanumeric runs (unicode aware)
    if not words:
        return ""
    return "%" + "%".join(words) + "%"


def get_projects(
    category_filter: dict = None,
    search: str = "",
    include_archived: bool = False,
    pinned_only: bool = False,
    limit: int = 500,
    offset: int = 0,
) -> list[Project]:
    """Get projects with filtering."""
    category_filter = category_filter or {}

    where = ["p.is_archived = 0" if not include_archived else "1=1"]
    params = []

    if pinned_only:
        where.append("p.is_pinned = 1")
    if search:
        # Substring search across name/description/path, one LIKE per column.
        # Every word must appear in order, with anything in between, and every
        # non-alphanumeric character is a wildcard - see search_pattern().
        # FTS5 MATCH could not do this (whole tokens only, so the box looked
        # broken while typing) and its argument is an FTS5 *expression* -
        # LIKE is parameterized and never raises.
        pattern = search_pattern(search)
        if pattern:
            where.append("(p.name LIKE ? OR p.description LIKE ? OR p.path LIKE ?)")
            params.extend([pattern] * 3)
    
    # Category filtering: for each key, project must have at least one matching value
    if category_filter:
        for key, values in category_filter.items():
            if values:
                placeholders = ','.join('?' * len(values))
                where.append(f"""
                    p.id IN (
                        SELECT project_id FROM categories 
                        WHERE key = ? AND value IN ({placeholders})
                    )
                """)
                params.append(key)
                params.extend(values)
    
    sql = f"""
        SELECT p.*, 
               GROUP_CONCAT(c.key || ':' || c.value, ',') AS categories
        FROM projects p
        LEFT JOIN categories c ON p.id = c.project_id
        WHERE {" AND ".join(where)}
        GROUP BY p.id
        ORDER BY p.is_pinned DESC, p.last_opened_at DESC NULLS LAST, p.name
        LIMIT ? OFFSET ?
    """
    params.extend([limit, offset])
    
    rows = get_conn().execute(sql, tuple(params)).fetchall()
    return [_row_to_project(r) for r in rows]


def _row_to_project(row: sqlite3.Row) -> Project:
    d = dict(row)
    cats_raw = d.pop("categories", "")
    categories = cats_raw.split(",") if cats_raw else []
    d["categories"] = categories
    d["is_pinned"] = bool(d.get("is_pinned"))
    d["is_archived"] = bool(d.get("is_archived"))
    return Project(**d)


def get_project(project_id: int) -> Optional[Project]:
    row = get_conn().execute(
        """SELECT p.*, GROUP_CONCAT(c.key || ':' || c.value, ',') AS categories
           FROM projects p
           LEFT JOIN categories c ON p.id = c.project_id
           WHERE p.id = ?
           GROUP BY p.id""",
        (project_id,)
    ).fetchone()
    return _row_to_project(row) if row else None


def get_project_by_path(path: str) -> Optional[Project]:
    """Find a project by its (resolved) path."""
    from pathlib import Path
    resolved = str(Path(path).resolve())
    row = get_conn().execute(
        """SELECT p.*, GROUP_CONCAT(c.key || ':' || c.value, ',') AS categories
           FROM projects p
           LEFT JOIN categories c ON c.project_id = p.id
           WHERE p.path = ?
           GROUP BY p.id""",
        (resolved,)
    ).fetchone()
    return _row_to_project(row) if row else None


def create_project(name: str, path: str, description: str = "", categories: list = None) -> Project:
    from pathlib import Path
    path = str(Path(path).resolve())
    categories = categories or []
    
    with tx() as conn:
        cur = conn.execute(
            "INSERT INTO projects (name, path, description) VALUES (?, ?, ?)",
            (name, path, description)
        )
        project_id = cur.lastrowid
        
        # Add categories
        for cat in categories:
            if ':' in cat:
                key, value = cat.split(':', 1)
                conn.execute(
                    "INSERT INTO categories (project_id, key, value) VALUES (?, ?, ?)",
                    (project_id, key, value)
                )
    return get_project(project_id)


def update_project(project_id: int, **kwargs) -> Project:
    allowed = {"name", "path", "description", "is_pinned", "is_archived"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if "path" in updates:
        from pathlib import Path
        updates["path"] = str(Path(updates["path"]).resolve())
    if updates:
        # updated_at is the SQL keyword CURRENT_TIMESTAMP, not a bound value -
        # binding the string would store the literal text 'CURRENT_TIMESTAMP'
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (project_id,)
        with tx() as conn:
            conn.execute(
                f"UPDATE projects SET {set_clause}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                params
            )
    return get_project(project_id)


def update_project_categories(project_id: int, categories: list) -> Project:
    """Replace all categories for a project."""
    with tx() as conn:
        conn.execute("DELETE FROM categories WHERE project_id = ?", (project_id,))
        for cat in categories:
            if ':' in cat:
                key, value = cat.split(':', 1)
                conn.execute(
                    "INSERT INTO categories (project_id, key, value) VALUES (?, ?, ?)",
                    (project_id, key, value)
                )
    return get_project(project_id)


def delete_project(project_id: int, hard: bool = False) -> bool:
    with tx() as conn:
        if hard:
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        else:
            cur = conn.execute(
                "UPDATE projects SET is_archived = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (project_id,)
            )
        return cur.rowcount > 0


def record_open(project_id: int) -> None:
    with tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO recent_projects (project_id, opened_at) VALUES (?, CURRENT_TIMESTAMP)",
            (project_id,)
        )
        conn.execute(
            "UPDATE projects SET last_opened_at = CURRENT_TIMESTAMP WHERE id = ?",
            (project_id,)
        )


def get_recent_projects(limit: int = 10) -> list[Project]:
    rows = get_conn().execute(
        """SELECT p.*, GROUP_CONCAT(c.key || ':' || c.value, ',') AS categories
           FROM projects p
           LEFT JOIN categories c ON p.id = c.project_id
           INNER JOIN recent_projects rp ON p.id = rp.project_id
           WHERE p.is_archived = 0
           GROUP BY p.id
           ORDER BY rp.opened_at DESC
           LIMIT ?""",
        (limit,)
    ).fetchall()
    return [_row_to_project(r) for r in rows]


# ==================== Categories ====================

def get_all_categories() -> dict:
    """Get all unique key->values across all projects."""
    rows = get_conn().execute(
        "SELECT key, value FROM categories GROUP BY key, value ORDER BY key, value"
    ).fetchall()
    result = {}
    for r in rows:
        if r["key"] not in result:
            result[r["key"]] = []
        result[r["key"]].append(r["value"])
    return result


def get_category_keys() -> list:
    """Get all unique category keys."""
    rows = get_conn().execute(
        "SELECT DISTINCT key FROM categories ORDER BY key"
    ).fetchall()
    return [r["key"] for r in rows]


def get_category_values(key: str) -> list:
    """Get all values for a specific key."""
    rows = get_conn().execute(
        "SELECT DISTINCT value FROM categories WHERE key = ? ORDER BY value",
        (key,)
    ).fetchall()
    return [r["value"] for r in rows]


def add_category(project_id: int, key: str, value: str) -> bool:
    """Add a single category to a project."""
    try:
        with tx() as conn:
            conn.execute(
                "INSERT INTO categories (project_id, key, value) VALUES (?, ?, ?)",
                (project_id, key, value)
            )
        return True
    except sqlite3.IntegrityError:
        return False


def remove_category(project_id: int, key: str, value: str) -> bool:
    """Remove a single category from a project."""
    with tx() as conn:
        cur = conn.execute(
            "DELETE FROM categories WHERE project_id = ? AND key = ? AND value = ?",
            (project_id, key, value)
        )
        return cur.rowcount > 0


def apply_bulk_categories(project_ids: list[int], add: list[str],
                          remove: list[str]) -> None:
    """Apply a bulk category edit to several projects in one transaction.

    The categories in *add* are added to every project, the ones in *remove*
    are removed from every project. The other categories of a project are not
    touched - the bulk edit never replaces a project's category set.
    """
    def split(cat: str) -> Optional[tuple[str, str]]:
        if ':' not in cat:
            return None
        key, value = cat.split(':', 1)
        return key, value

    with tx() as conn:
        for project_id in project_ids:
            for cat in remove:
                pair = split(cat)
                if pair:
                    conn.execute(
                        "DELETE FROM categories WHERE project_id = ? AND key = ? AND value = ?",
                        (project_id, pair[0], pair[1])
                    )
            for cat in add:
                pair = split(cat)
                if pair:
                    # IGNORE: the category is already there
                    conn.execute(
                        "INSERT OR IGNORE INTO categories (project_id, key, value) VALUES (?, ?, ?)",
                        (project_id, pair[0], pair[1])
                    )


# ==================== Stats ====================

def get_stats() -> dict:
    conn = get_conn()
    return {
        "total_projects": conn.execute("SELECT COUNT(*) FROM projects WHERE is_archived = 0").fetchone()[0],
        "archived_projects": conn.execute("SELECT COUNT(*) FROM projects WHERE is_archived = 1").fetchone()[0],
        "total_categories": conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0],
        "pinned_projects": conn.execute("SELECT COUNT(*) FROM projects WHERE is_pinned = 1 AND is_archived = 0").fetchone()[0],
        "category_keys": conn.execute("SELECT COUNT(DISTINCT key) FROM categories").fetchone()[0],
    }


# ==================== Settings ====================

def get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    """Get app setting value."""
    row = get_conn().execute(
        "SELECT value FROM settings WHERE key = ?", (key,)
    ).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    """Set app setting value."""
    with tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (key, value)
        )


def get_language_setting() -> str:
    """Get saved language, fallback to detection."""
    from app.i18n import detect_language
    saved = get_setting("language")
    if saved and saved in ("en", "id"):
        return saved
    return detect_language()


def set_language_setting(lang: str) -> None:
    """Save language setting."""
    set_setting("language", lang)


def close() -> None:
    """Close database connection."""
    global _conn
    if _conn:
        _conn.close()
        _conn = None