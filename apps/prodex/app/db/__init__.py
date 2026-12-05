"""Prodex Database - Simplified, tightly-coupled data layer."""

from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from typing import Optional
from dataclasses import dataclass

from config import get_db_config, CONFIG


# ==================== Schema ====================

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    color TEXT DEFAULT '#007AFF',
    icon TEXT DEFAULT 'folder',
    parent_id INTEGER REFERENCES groups(id) ON DELETE SET NULL,
    sort_order INTEGER DEFAULT 0,
    is_system BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, parent_id)
);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT DEFAULT '#8E8E93',
    category TEXT NOT NULL DEFAULT 'tag',
    description TEXT DEFAULT '',
    sort_order INTEGER DEFAULT 0,
    is_system BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    group_id INTEGER REFERENCES groups(id) ON DELETE SET NULL,
    is_pinned BOOLEAN DEFAULT 0,
    is_archived BOOLEAN DEFAULT 0,
    last_opened_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS project_tags (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, tag_id)
);

CREATE TABLE IF NOT EXISTS project_metadata (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    key TEXT NOT NULL,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, key)
);

CREATE TABLE IF NOT EXISTS recent_projects (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE VIRTUAL TABLE IF NOT EXISTS projects_fts USING fts5(
    name, description, path,
    content='projects', content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS projects_ai AFTER INSERT ON projects BEGIN
    INSERT INTO projects_fts(rowid, name, description, path)
    VALUES (new.id, new.name, new.description, new.path);
END;

CREATE TRIGGER IF NOT EXISTS projects_ad AFTER DELETE ON projects BEGIN
    INSERT INTO projects_fts(projects_fts, rowid, name, description, path)
    VALUES ('delete', old.id, old.name, old.description, old.path);
END;

CREATE TRIGGER IF NOT EXISTS projects_au AFTER UPDATE ON projects BEGIN
    INSERT INTO projects_fts(projects_fts, rowid, name, description, path)
    VALUES ('delete', old.id, old.name, old.description, old.path);
    INSERT INTO projects_fts(rowid, name, description, path)
    VALUES (new.id, new.name, new.description, new.path);
END;

CREATE INDEX IF NOT EXISTS idx_projects_group ON projects(group_id);
CREATE INDEX IF NOT EXISTS idx_projects_pinned ON projects(is_pinned) WHERE is_pinned = 1;
CREATE INDEX IF NOT EXISTS idx_projects_archived ON projects(is_archived) WHERE is_archived = 0;
CREATE INDEX IF NOT EXISTS idx_groups_parent ON groups(parent_id);
CREATE INDEX IF NOT EXISTS idx_tags_category ON tags(category);
CREATE INDEX IF NOT EXISTS idx_project_tags_tag ON project_tags(tag_id);
CREATE INDEX IF NOT EXISTS idx_project_metadata_project ON project_metadata(project_id);

-- Views
CREATE VIEW IF NOT EXISTS v_projects_detailed AS
SELECT
    p.id, p.name, p.path, p.description, p.group_id,
    g.name AS group_name, g.color AS group_color, g.icon AS group_icon,
    p.is_pinned, p.is_archived, p.last_opened_at, p.created_at, p.updated_at,
    GROUP_CONCAT(t.name, ',') AS tag_names,
    GROUP_CONCAT(t.color, ',') AS tag_colors,
    GROUP_CONCAT(t.category, ',') AS tag_categories
FROM projects p
LEFT JOIN groups g ON p.group_id = g.id
LEFT JOIN project_tags pt ON p.id = pt.project_id
LEFT JOIN tags t ON pt.tag_id = t.id
WHERE p.is_archived = 0
GROUP BY p.id;

CREATE VIEW IF NOT EXISTS v_groups_with_counts AS
SELECT
    g.*,
    (SELECT COUNT(*) FROM projects p WHERE p.group_id = g.id AND p.is_archived = 0) AS project_count,
    (SELECT COUNT(*) FROM groups cg WHERE cg.parent_id = g.id) AS child_count
FROM groups g;

CREATE VIEW IF NOT EXISTS v_tags_with_counts AS
SELECT
    t.*,
    COUNT(pt.project_id) AS project_count
FROM tags t
LEFT JOIN project_tags pt ON t.id = pt.tag_id
LEFT JOIN projects p ON pt.project_id = p.id AND p.is_archived = 0
GROUP BY t.id;

-- Insert schema version
INSERT OR IGNORE INTO schema_version (version) VALUES (1);
"""

INITIAL_DATA = """
INSERT OR IGNORE INTO groups (id, name, description, color, icon, is_system, sort_order) VALUES
    (1, 'Inbox', 'Default group for new projects', '#007AFF', 'inbox', 1, -100),
    (2, 'Active', 'Currently active projects', '#34C759', 'checkmark.circle', 1, -90),
    (3, 'Archive', 'Archived projects', '#8E8E93', 'archivebox', 1, 1000),
    (4, 'Personal', 'Personal projects', '#AF52DE', 'person', 1, -80),
    (5, 'Work', 'Work projects', '#FF9F0A', 'briefcase', 1, -70);

INSERT OR IGNORE INTO tags (id, name, color, category, is_system, sort_order) VALUES
    (1, 'pinned', '#FF3B30', 'flag', 1, -100),
    (2, 'important', '#FF9F0A', 'flag', 1, -90),
    (3, 'urgent', '#FF3B30', 'flag', 1, -80),
    (4, 'waiting', '#FFCC00', 'flag', 1, -70),
    (5, 'someday', '#8E8E93', 'tag', 1, -60),
    (6, 'reference', '#007AFF', 'tag', 1, -50),
    (7, 'template', '#34C759', 'tag', 1, -40);
"""


# ==================== Data Classes ====================

@dataclass(slots=True)
class Group:
    id: int
    name: str
    description: str = ""
    color: str = "#007AFF"
    icon: str = "folder"
    parent_id: Optional[int] = None
    sort_order: int = 0
    is_system: bool = False
    created_at: str = ""
    updated_at: str = ""
    project_count: int = 0
    children: list = None
    
    def __post_init__(self):
        if self.children is None:
            self.children = []


@dataclass(slots=True)
class Tag:
    id: int
    name: str
    color: str = "#8E8E93"
    category: str = "tag"  # 'tag' or 'flag'
    description: str = ""
    sort_order: int = 0
    is_system: bool = False
    created_at: str = ""
    updated_at: str = ""
    project_count: int = 0
    
    @property
    def is_flag(self) -> bool:
        return self.category == "flag"


@dataclass(slots=True)
class Project:
    id: int
    name: str
    path: str
    description: str = ""
    group_id: Optional[int] = None
    is_pinned: bool = False
    is_archived: bool = False
    last_opened_at: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    group_name: Optional[str] = None
    group_color: Optional[str] = None
    tags: list = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
    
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
    """Initialize schema and seed data."""
    conn = get_conn()
    conn.executescript(SCHEMA_SQL)
    conn.executescript(INITIAL_DATA)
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


# ==================== Groups ====================

def get_groups(parent_id: Optional[int] = None) -> list[Group]:
    """Get groups, optionally filtered by parent."""
    rows = get_conn().execute(
        """SELECT g.*, 
                 (SELECT COUNT(*) FROM projects p WHERE p.group_id = g.id AND p.is_archived = 0) AS project_count
           FROM groups g
           WHERE g.parent_id IS ? OR g.parent_id = ?
           ORDER BY g.sort_order, g.name""",
        (parent_id, parent_id)
    ).fetchall()
    return [Group(**dict(r)) for r in rows]


def get_group_tree() -> list[Group]:
    """Get full group hierarchy as tree."""
    groups = get_groups()
    group_map = {g.id: g for g in groups}
    roots = []
    for g in groups:
        if g.parent_id is None:
            roots.append(g)
        else:
            parent = group_map.get(g.parent_id)
            if parent:
                parent.children.append(g)
    for g in groups:
        g.children.sort(key=lambda x: (x.sort_order, x.name))
    return roots


def create_group(name: str, parent_id: Optional[int] = None, color: str = "#007AFF", icon: str = "folder") -> Group:
    with tx() as conn:
        cur = conn.execute(
            "INSERT INTO groups (name, color, icon, parent_id) VALUES (?, ?, ?, ?)",
            (name, color, icon, parent_id)
        )
        return Group(id=cur.lastrowid, name=name, color=color, icon=icon, parent_id=parent_id)


def update_group(group_id: int, **kwargs) -> Group:
    allowed = {"name", "description", "color", "icon", "parent_id", "sort_order"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if updates:
        updates["updated_at"] = "CURRENT_TIMESTAMP"
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (group_id,)
        with tx() as conn:
            conn.execute(f"UPDATE groups SET {set_clause} WHERE id = ?", params)
    return get_group(group_id)


def get_group(group_id: int) -> Optional[Group]:
    row = get_conn().execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
    return Group(**dict(row)) if row else None


def delete_group(group_id: int, reassign_to: Optional[int] = None) -> bool:
    with tx() as conn:
        if reassign_to is not None:
            conn.execute("UPDATE projects SET group_id = ? WHERE group_id = ?", (reassign_to, group_id))
        cur = conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
        return cur.rowcount > 0


# ==================== Tags ====================

def get_tags(category: Optional[str] = None) -> list[Tag]:
    sql = """SELECT t.*, COUNT(pt.project_id) as project_count
             FROM tags t
             LEFT JOIN project_tags pt ON t.id = pt.tag_id
             LEFT JOIN projects p ON pt.project_id = p.id AND p.is_archived = 0"""
    params = ()
    if category:
        sql += " WHERE t.category = ?"
        params = (category,)
    sql += " GROUP BY t.id ORDER BY t.sort_order, t.name"
    rows = get_conn().execute(sql, params).fetchall()
    return [Tag(**dict(r)) for r in rows]


def get_or_create_tag(name: str, category: str = "tag", color: str = "#8E8E93") -> Tag:
    row = get_conn().execute("SELECT * FROM tags WHERE name = ?", (name,)).fetchone()
    if row:
        return Tag(**dict(row))
    with tx() as conn:
        cur = conn.execute(
            "INSERT INTO tags (name, color, category) VALUES (?, ?, ?)",
            (name, color, category)
        )
        return Tag(id=cur.lastrowid, name=name, color=color, category=category)


def create_tag(name: str, category: str = "tag", color: str = "#8E8E93") -> Tag:
    with tx() as conn:
        cur = conn.execute(
            "INSERT INTO tags (name, color, category) VALUES (?, ?, ?)",
            (name, color, category)
        )
        return Tag(id=cur.lastrowid, name=name, color=color, category=category)


def delete_tag(tag_id: int) -> bool:
    with tx() as conn:
        cur = conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
        return cur.rowcount > 0


def update_tag(tag_id: int, **kwargs) -> Tag:
    allowed = {"name", "color", "category", "description", "sort_order"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if updates:
        updates["updated_at"] = "CURRENT_TIMESTAMP"
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (tag_id,)
        with tx() as conn:
            conn.execute(f"UPDATE tags SET {set_clause} WHERE id = ?", params)
    return get_tag(tag_id)


def get_tag(tag_id: int) -> Optional[Tag]:
    row = get_conn().execute("SELECT * FROM tags WHERE id = ?", (tag_id,)).fetchone()
    return Tag(**dict(row)) if row else None


# ==================== Projects ====================

def get_projects(
    group_id: Optional[int] = None,
    tag_ids: list[int] = None,
    flag_ids: list[int] = None,
    search: str = "",
    include_archived: bool = False,
    pinned_only: bool = False,
    limit: int = 100,
    offset: int = 0,
) -> list[Project]:
    tag_ids = tag_ids or []
    flag_ids = flag_ids or []
    
    where = ["p.is_archived = 0" if not include_archived else "1=1"]
    params = []
    
    if pinned_only:
        where.append("p.is_pinned = 1")
    if group_id is not None:
        where.append("p.group_id = ?")
        params.append(group_id)
    if search:
        where.append("p.id IN (SELECT rowid FROM projects_fts WHERE projects_fts MATCH ?)")
        params.append(search)
    if tag_ids:
        ph = ",".join("?" * len(tag_ids))
        where.append(f"p.id IN (SELECT project_id FROM project_tags WHERE tag_id IN ({ph}))")
        params.extend(tag_ids)
    if flag_ids:
        ph = ",".join("?" * len(flag_ids))
        where.append(f"p.id IN (SELECT project_id FROM project_tags WHERE tag_id IN ({ph}))")
        params.extend(flag_ids)
    
    sql = f"""
        SELECT p.*, g.name as group_name, g.color as group_color,
               GROUP_CONCAT(t.name, ',') as tag_names,
               GROUP_CONCAT(t.color, ',') as tag_colors,
               GROUP_CONCAT(t.category, ',') as tag_categories
        FROM projects p
        LEFT JOIN groups g ON p.group_id = g.id
        LEFT JOIN project_tags pt ON p.id = pt.project_id
        LEFT JOIN tags t ON pt.tag_id = t.id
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
    # Extract and remove tag aggregation fields
    tag_names_raw = d.pop("tag_names", "")
    tag_colors_raw = d.pop("tag_colors", "")
    tag_cats_raw = d.pop("tag_categories", "")
    
    tag_names = tag_names_raw.split(",") if tag_names_raw else []
    tag_colors = tag_colors_raw.split(",") if tag_colors_raw else []
    tag_cats = tag_cats_raw.split(",") if tag_cats_raw else []
    
    tags = [
        Tag(id=0, name=n, color=c, category=cat)
        for n, c, cat in zip(tag_names, tag_colors, tag_cats)
        if n
    ]
    d["tags"] = tags
    d["is_pinned"] = bool(d.get("is_pinned"))
    d["is_archived"] = bool(d.get("is_archived"))
    return Project(**d)


def get_project(project_id: int) -> Optional[Project]:
    row = get_conn().execute(
        """SELECT p.*, g.name as group_name, g.color as group_color,
                  GROUP_CONCAT(t.name, ',') as tag_names,
                  GROUP_CONCAT(t.color, ',') as tag_colors,
                  GROUP_CONCAT(t.category, ',') as tag_categories
           FROM projects p
           LEFT JOIN groups g ON p.group_id = g.id
           LEFT JOIN project_tags pt ON p.id = pt.project_id
           LEFT JOIN tags t ON pt.tag_id = t.id
           WHERE p.id = ?
           GROUP BY p.id""",
        (project_id,)
    ).fetchone()
    return _row_to_project(row) if row else None


def create_project(name: str, path: str, group_id: Optional[int] = None, description: str = "") -> Project:
    from pathlib import Path
    path = str(Path(path).resolve())
    with tx() as conn:
        cur = conn.execute(
            "INSERT INTO projects (name, path, description, group_id) VALUES (?, ?, ?, ?)",
            (name, path, description, group_id)
        )
        return get_project(cur.lastrowid)


def update_project(project_id: int, **kwargs) -> Project:
    allowed = {"name", "path", "description", "group_id", "is_pinned", "is_archived"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if "path" in updates:
        from pathlib import Path
        updates["path"] = str(Path(updates["path"]).resolve())
    if updates:
        updates["updated_at"] = "CURRENT_TIMESTAMP"
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (project_id,)
        with tx() as conn:
            conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", params)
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
        """SELECT p.*, g.name as group_name, g.color as group_color,
                  GROUP_CONCAT(t.name, ',') as tag_names,
                  GROUP_CONCAT(t.color, ',') as tag_colors,
                  GROUP_CONCAT(t.category, ',') as tag_categories
           FROM projects p
           LEFT JOIN groups g ON p.group_id = g.id
           LEFT JOIN project_tags pt ON p.id = pt.project_id
           LEFT JOIN tags t ON pt.tag_id = t.id
           INNER JOIN recent_projects rp ON p.id = rp.project_id
           WHERE p.is_archived = 0
           GROUP BY p.id
           ORDER BY rp.opened_at DESC
           LIMIT ?""",
        (limit,)
    ).fetchall()
    return [_row_to_project(r) for r in rows]


# ==================== Project Tags ====================

def add_tag(project_id: int, tag_id: int) -> bool:
    try:
        with tx() as conn:
            conn.execute("INSERT INTO project_tags (project_id, tag_id) VALUES (?, ?)", (project_id, tag_id))
        return True
    except sqlite3.IntegrityError:
        return False


def remove_tag(project_id: int, tag_id: int) -> bool:
    with tx() as conn:
        cur = conn.execute(
            "DELETE FROM project_tags WHERE project_id = ? AND tag_id = ?",
            (project_id, tag_id)
        )
        return cur.rowcount > 0


def set_tags(project_id: int, tag_ids: list[int]) -> None:
    with tx() as conn:
        conn.execute("DELETE FROM project_tags WHERE project_id = ?", (project_id,))
        if tag_ids:
            conn.executemany(
                "INSERT INTO project_tags (project_id, tag_id) VALUES (?, ?)",
                [(project_id, tid) for tid in tag_ids]
            )


def get_project_tags(project_id: int) -> list[Tag]:
    rows = get_conn().execute(
        """SELECT t.*, COUNT(pt.project_id) as project_count
           FROM tags t
           JOIN project_tags pt ON t.id = pt.tag_id
           WHERE pt.project_id = ?
           GROUP BY t.id
           ORDER BY t.sort_order, t.name""",
        (project_id,)
    ).fetchall()
    return [Tag(**dict(r)) for r in rows]


# ==================== Stats ====================

def get_stats() -> dict:
    conn = get_conn()
    return {
        "total_projects": conn.execute("SELECT COUNT(*) FROM projects WHERE is_archived = 0").fetchone()[0],
        "archived_projects": conn.execute("SELECT COUNT(*) FROM projects WHERE is_archived = 1").fetchone()[0],
        "total_groups": conn.execute("SELECT COUNT(*) FROM groups").fetchone()[0],
        "total_tags": conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0],
        "pinned_projects": conn.execute("SELECT COUNT(*) FROM projects WHERE is_pinned = 1 AND is_archived = 0").fetchone()[0],
    }