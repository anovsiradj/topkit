"""Prodex Data Access Layer - Repository pattern for SQLite operations."""

from __future__ import annotations
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional, Iterator, Any
from dataclasses import dataclass

from config import get_db_config
from app.db.schema import SCHEMA_VERSION, MIGRATIONS, INITIAL_DATA_SQL
from app.db.models import (
    Group, Tag, Project, ProjectMetadata, RecentProject,
    TagCategory, ProjectWithDetails, GroupWithCounts, TagWithCounts
)


@dataclass(frozen=True, slots=True)
class FilterOptions:
    """Filter options for project queries."""
    group_id: Optional[int] = None
    tag_ids: list[int] = None
    flag_ids: list[int] = None
    search_query: str = ""
    include_archived: bool = False
    pinned_only: bool = False
    limit: int = 100
    offset: int = 0
    
    def __post_init__(self):
        if self.tag_ids is None:
            self.tag_ids = []
        if self.flag_ids is None:
            self.flag_ids = []


class Database:
    """Database connection manager with connection pooling."""
    
    def __init__(self, db_path: Optional[Path] = None):
        self._config = get_db_config() if db_path is None else DatabaseConfig(path=db_path)
        self._connection: Optional[sqlite3.Connection] = None
    
    @property
    def connection(self) -> sqlite3.Connection:
        """Get or create connection."""
        if self._connection is None:
            self._connection = self._create_connection()
        return self._connection
    
    def _create_connection(self) -> sqlite3.Connection:
        """Create new database connection with pragmas."""
        conn = sqlite3.connect(
            self._config.path,
            timeout=self._config.timeout,
            check_same_thread=self._config.check_same_thread,
            isolation_level=self._config.isolation_level,
        )
        conn.row_factory = sqlite3.Row
        
        # Apply pragmas
        for pragma, value in self._config.pragmas.items():
            conn.execute(f"PRAGMA {pragma} = {value}")
        
        return conn
    
    def close(self) -> None:
        """Close connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
    
    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Transaction context manager."""
        conn = self.connection
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    
    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        """Execute SQL and return cursor."""
        return self.connection.execute(sql, params)
    
    def executemany(self, sql: str, params_list: list[tuple]) -> sqlite3.Cursor:
        """Execute many."""
        return self.connection.executemany(sql, params_list)
    
    def fetchone(self, sql: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        """Fetch single row."""
        return self.connection.execute(sql, params).fetchone()
    
    def fetchall(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        """Fetch all rows."""
        return self.connection.execute(sql, params).fetchall()


class DatabaseConfig:
    """Database configuration."""
    def __init__(self, path: Path):
        self.path = path
        self.timeout = 5.0
        self.check_same_thread = True
        self.isolation_level = "IMMEDIATE"
        self.pragmas = {
            "journal_mode": "WAL",
            "synchronous": "NORMAL",
            "cache_size": "-32768",
            "temp_store": "MEMORY",
            "mmap_size": "268435456",
            "page_size": "4096",
            "foreign_keys": "ON",
            "recursive_triggers": "ON",
        }


class Repository:
    """Main repository for all database operations."""
    
    def __init__(self, db: Optional[Database] = None):
        self._db = db or Database()
        self._init_schema()
    
    def _init_schema(self) -> None:
        """Initialize schema and run migrations."""
        with self._db.transaction() as conn:
            # Check current version
            row = conn.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1").fetchone()
            current_version = row[0] if row else 0
            
            # Run migrations
            for version in range(current_version + 1, SCHEMA_VERSION + 1):
                if version in MIGRATIONS:
                    conn.executescript(MIGRATIONS[version])
                    conn.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))
            
            # Insert initial data
            conn.executescript(INITIAL_DATA_SQL)
    
    # ==================== Groups ====================
    
    def get_groups(self, parent_id: Optional[int] = None) -> list[GroupWithCounts]:
        """Get groups, optionally filtered by parent."""
        sql = """
            SELECT g.*, 
                   (SELECT COUNT(*) FROM projects p WHERE p.group_id = g.id AND p.is_archived = 0) AS project_count,
                   (SELECT COUNT(*) FROM groups cg WHERE cg.parent_id = g.id) AS child_count
            FROM groups g
            WHERE g.parent_id IS ? OR g.parent_id = ?
            ORDER BY g.sort_order, g.name
        """
        rows = self._db.fetchall(sql, (parent_id, parent_id))
        return [self._row_to_group_with_counts(r) for r in rows]
    
    def get_group_tree(self) -> list[GroupWithCounts]:
        """Get full group hierarchy as tree."""
        groups = self.get_groups()
        group_map = {g.id: g for g in groups}
        roots = []
        
        for group in groups:
            if group.parent_id is None:
                roots.append(group)
            else:
                parent = group_map.get(group.parent_id)
                if parent:
                    parent.children.append(group)
        
        # Sort children
        for group in groups:
            group.children.sort(key=lambda g: (g.sort_order, g.name))
        
        return roots
    
    def get_group(self, group_id: int) -> Optional[GroupWithCounts]:
        """Get single group by ID."""
        row = self._db.fetchone(
            "SELECT * FROM v_groups_with_counts WHERE id = ?", (group_id,)
        )
        return self._row_to_group_with_counts(row) if row else None
    
    def create_group(self, name: str, parent_id: Optional[int] = None,
                     color: str = "#007AFF", icon: str = "folder",
                     description: str = "") -> GroupWithCounts:
        """Create new group."""
        with self._db.transaction() as conn:
            cursor = conn.execute(
                """INSERT INTO groups (name, description, color, icon, parent_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (name, description, color, icon, parent_id)
            )
            group_id = cursor.lastrowid
        return self.get_group(group_id)
    
    def update_group(self, group_id: int, **kwargs) -> Optional[GroupWithCounts]:
        """Update group fields."""
        allowed = {"name", "description", "color", "icon", "parent_id", "sort_order"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return self.get_group(group_id)
        
        updates["updated_at"] = "CURRENT_TIMESTAMP"
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (group_id,)
        
        with self._db.transaction() as conn:
            conn.execute(f"UPDATE groups SET {set_clause} WHERE id = ?", params)
        return self.get_group(group_id)
    
    def delete_group(self, group_id: int, reassign_to: Optional[int] = None) -> bool:
        """Delete group, optionally reassigning projects."""
        with self._db.transaction() as conn:
            if reassign_to is not None:
                conn.execute(
                    "UPDATE projects SET group_id = ? WHERE group_id = ?",
                    (reassign_to, group_id)
                )
            cursor = conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
            return cursor.rowcount > 0
    
    # ==================== Tags ====================
    
    def get_tags(self, category: Optional[TagCategory] = None) -> list[TagWithCounts]:
        """Get all tags, optionally filtered by category."""
        sql = "SELECT * FROM v_tags_with_counts"
        params = ()
        if category:
            sql += " WHERE category = ?"
            params = (category.value,)
        sql += " ORDER BY sort_order, name"
        
        rows = self._db.fetchall(sql, params)
        return [self._row_to_tag_with_counts(r) for r in rows]
    
    def get_tag(self, tag_id: int) -> Optional[TagWithCounts]:
        """Get single tag by ID."""
        row = self._db.fetchone(
            "SELECT * FROM v_tags_with_counts WHERE id = ?", (tag_id,)
        )
        return self._row_to_tag_with_counts(row) if row else None
    
    def get_or_create_tag(self, name: str, category: TagCategory = TagCategory.TAG,
                          color: str = "#8E8E93") -> TagWithCounts:
        """Get existing tag or create new one."""
        row = self._db.fetchone("SELECT * FROM tags WHERE name = ?", (name,))
        if row:
            return self._row_to_tag_with_counts(row)
        
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "INSERT INTO tags (name, color, category) VALUES (?, ?, ?)",
                (name, color, category.value)
            )
            tag_id = cursor.lastrowid
        return self.get_tag(tag_id)
    
    def create_tag(self, name: str, category: TagCategory = TagCategory.TAG,
                   color: str = "#8E8E93", description: str = "") -> TagWithCounts:
        """Create new tag."""
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "INSERT INTO tags (name, color, category, description) VALUES (?, ?, ?, ?)",
                (name, color, category.value, description)
            )
            tag_id = cursor.lastrowid
        return self.get_tag(tag_id)
    
    def update_tag(self, tag_id: int, **kwargs) -> Optional[TagWithCounts]:
        """Update tag fields."""
        allowed = {"name", "color", "category", "description", "sort_order"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if "category" in updates and isinstance(updates["category"], TagCategory):
            updates["category"] = updates["category"].value
        if not updates:
            return self.get_tag(tag_id)
        
        updates["updated_at"] = "CURRENT_TIMESTAMP"
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (tag_id,)
        
        with self._db.transaction() as conn:
            conn.execute(f"UPDATE tags SET {set_clause} WHERE id = ?", params)
        return self.get_tag(tag_id)
    
    def delete_tag(self, tag_id: int) -> bool:
        """Delete tag."""
        with self._db.transaction() as conn:
            cursor = conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
            return cursor.rowcount > 0
    
    # ==================== Projects ====================
    
    def get_projects(self, options: FilterOptions) -> list[ProjectWithDetails]:
        """Get projects with filtering."""
        where_clauses = []
        params = []
        
        if not options.include_archived:
            where_clauses.append("p.is_archived = 0")
        
        if options.pinned_only:
            where_clauses.append("p.is_pinned = 1")
        
        if options.group_id is not None:
            where_clauses.append("p.group_id = ?")
            params.append(options.group_id)
        
        if options.search_query:
            words = re.findall(r"[^\W_]+", options.search_query)
            if words:
                pattern = "%" + "%".join(words) + "%"
                where_clauses.append("(p.name LIKE ? OR p.description LIKE ? "
                                     "OR p.path LIKE ?)")
                params.extend([pattern] * 3)
        
        if options.tag_ids:
            placeholders = ",".join("?" * len(options.tag_ids))
            where_clauses.append(f"p.id IN (SELECT project_id FROM project_tags WHERE tag_id IN ({placeholders}))")
            params.extend(options.tag_ids)
        
        if options.flag_ids:
            placeholders = ",".join("?" * len(options.flag_ids))
            where_clauses.append(f"p.id IN (SELECT project_id FROM project_tags WHERE tag_id IN ({placeholders}))")
            params.extend(options.flag_ids)
        
        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
        
        sql = f"""
            SELECT p.*, g.name as group_name, g.color as group_color, g.icon as group_icon,
                   GROUP_CONCAT(t.name, ',') as tag_names,
                   GROUP_CONCAT(t.color, ',') as tag_colors,
                   GROUP_CONCAT(t.category, ',') as tag_categories
            FROM projects p
            LEFT JOIN groups g ON p.group_id = g.id
            LEFT JOIN project_tags pt ON p.id = pt.project_id
            LEFT JOIN tags t ON pt.tag_id = t.id
            WHERE {where_sql}
            GROUP BY p.id
            ORDER BY p.is_pinned DESC, p.last_opened_at DESC NULLS LAST, p.name
            LIMIT ? OFFSET ?
        """
        params.extend([options.limit, options.offset])
        
        rows = self._db.fetchall(sql, tuple(params))
        return [self._row_to_project(r) for r in rows]
    
    def get_project(self, project_id: int) -> Optional[ProjectWithDetails]:
        """Get single project by ID."""
        row = self._db.fetchone("SELECT * FROM v_projects_detailed WHERE id = ?", (project_id,))
        return self._row_to_project(row) if row else None
    
    def get_project_by_path(self, path: str) -> Optional[ProjectWithDetails]:
        """Get project by path."""
        row = self._db.fetchone("SELECT * FROM v_projects_detailed WHERE path = ?", (path,))
        return self._row_to_project(row) if row else None
    
    def create_project(self, name: str, path: str, group_id: Optional[int] = None,
                       description: str = "") -> ProjectWithDetails:
        """Create new project."""
        from pathlib import Path
        path = str(Path(path).resolve())
        
        with self._db.transaction() as conn:
            cursor = conn.execute(
                """INSERT INTO projects (name, path, description, group_id)
                   VALUES (?, ?, ?, ?)""",
                (name, path, description, group_id)
            )
            project_id = cursor.lastrowid
        return self.get_project(project_id)
    
    def update_project(self, project_id: int, **kwargs) -> Optional[ProjectWithDetails]:
        """Update project fields."""
        allowed = {"name", "path", "description", "group_id", "is_pinned", "is_archived"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if "path" in updates:
            from pathlib import Path
            updates["path"] = str(Path(updates["path"]).resolve())
        if not updates:
            return self.get_project(project_id)
        
        updates["updated_at"] = "CURRENT_TIMESTAMP"
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = tuple(updates.values()) + (project_id,)
        
        with self._db.transaction() as conn:
            conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", params)
        return self.get_project(project_id)
    
    def delete_project(self, project_id: int, hard: bool = False) -> bool:
        """Delete project (soft delete by default)."""
        with self._db.transaction() as conn:
            if hard:
                cursor = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            else:
                cursor = conn.execute(
                    "UPDATE projects SET is_archived = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (project_id,)
                )
            return cursor.rowcount > 0
    
    def record_open(self, project_id: int) -> None:
        """Record project open for recent tracking."""
        with self._db.transaction() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO recent_projects (project_id, opened_at)
                   VALUES (?, CURRENT_TIMESTAMP)""",
                (project_id,)
            )
            conn.execute(
                "UPDATE projects SET last_opened_at = CURRENT_TIMESTAMP WHERE id = ?",
                (project_id,)
            )
    
    def get_recent_projects(self, limit: int = 10) -> list[ProjectWithDetails]:
        """Get recently opened projects."""
        sql = """
            SELECT p.*, g.name as group_name, g.color as group_color, g.icon as group_icon,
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
            LIMIT ?
        """
        rows = self._db.fetchall(sql, (limit,))
        return [self._row_to_project(r) for r in rows]
    
    # ==================== Project Tags ====================
    
    def add_tag_to_project(self, project_id: int, tag_id: int) -> bool:
        """Add tag to project."""
        with self._db.transaction() as conn:
            try:
                conn.execute(
                    "INSERT INTO project_tags (project_id, tag_id) VALUES (?, ?)",
                    (project_id, tag_id)
                )
                return True
            except sqlite3.IntegrityError:
                return False
    
    def remove_tag_from_project(self, project_id: int, tag_id: int) -> bool:
        """Remove tag from project."""
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "DELETE FROM project_tags WHERE project_id = ? AND tag_id = ?",
                (project_id, tag_id)
            )
            return cursor.rowcount > 0
    
    def set_project_tags(self, project_id: int, tag_ids: list[int]) -> None:
        """Replace all tags for a project."""
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM project_tags WHERE project_id = ?", (project_id,))
            if tag_ids:
                conn.executemany(
                    "INSERT INTO project_tags (project_id, tag_id) VALUES (?, ?)",
                    [(project_id, tid) for tid in tag_ids]
                )
    
    def get_project_tags(self, project_id: int) -> list[TagWithCounts]:
        """Get all tags for a project."""
        rows = self._db.fetchall(
            """SELECT t.*, COUNT(pt.project_id) as project_count
               FROM tags t
               JOIN project_tags pt ON t.id = pt.tag_id
               WHERE pt.project_id = ?
               ORDER BY t.sort_order, t.name""",
            (project_id,)
        )
        return [self._row_to_tag_with_counts(r) for r in rows]
    
    # ==================== Metadata ====================
    
    def set_metadata(self, project_id: int, key: str, value: Optional[str]) -> None:
        """Set project metadata."""
        with self._db.transaction() as conn:
            if value is None:
                conn.execute(
                    "DELETE FROM project_metadata WHERE project_id = ? AND key = ?",
                    (project_id, key)
                )
            else:
                conn.execute(
                    """INSERT OR REPLACE INTO project_metadata (project_id, key, value, updated_at)
                       VALUES (?, ?, ?, CURRENT_TIMESTAMP)""",
                    (project_id, key, value)
                )
    
    def get_metadata(self, project_id: int, key: str) -> Optional[str]:
        """Get project metadata."""
        row = self._db.fetchone(
            "SELECT value FROM project_metadata WHERE project_id = ? AND key = ?",
            (project_id, key)
        )
        return row["value"] if row else None
    
    def get_all_metadata(self, project_id: int) -> dict[str, str]:
        """Get all metadata for a project."""
        rows = self._db.fetchall(
            "SELECT key, value FROM project_metadata WHERE project_id = ?",
            (project_id,)
        )
        return {r["key"]: r["value"] for r in rows}
    
    # ==================== Stats ====================
    
    def get_stats(self) -> dict[str, int]:
        """Get database statistics."""
        stats = {}
        stats["total_projects"] = self._db.fetchone(
            "SELECT COUNT(*) FROM projects WHERE is_archived = 0"
        )[0]
        stats["archived_projects"] = self._db.fetchone(
            "SELECT COUNT(*) FROM projects WHERE is_archived = 1"
        )[0]
        stats["total_groups"] = self._db.fetchone("SELECT COUNT(*) FROM groups")[0]
        stats["total_tags"] = self._db.fetchone("SELECT COUNT(*) FROM tags")[0]
        stats["pinned_projects"] = self._db.fetchone(
            "SELECT COUNT(*) FROM projects WHERE is_pinned = 1 AND is_archived = 0"
        )[0]
        return stats
    
    # ==================== Helpers ====================
    
    def _row_to_group(self, row: sqlite3.Row) -> Group:
        return Group(
            id=row["id"],
            name=row["name"],
            description=row["description"] or "",
            color=row["color"],
            icon=row["icon"],
            parent_id=row["parent_id"],
            sort_order=row["sort_order"],
            is_system=bool(row["is_system"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
    
    def _row_to_group_with_counts(self, row: sqlite3.Row) -> GroupWithCounts:
        group = self._row_to_group(row)
        return GroupWithCounts(
            id=group.id,
            name=group.name,
            description=group.description,
            color=group.color,
            icon=group.icon,
            parent_id=group.parent_id,
            sort_order=group.sort_order,
            is_system=group.is_system,
            created_at=group.created_at,
            updated_at=group.updated_at,
            project_count=row["project_count"] or 0,
            child_count=row["child_count"] or 0,
        )
    
    def _row_to_tag(self, row: sqlite3.Row) -> Tag:
        return Tag(
            id=row["id"],
            name=row["name"],
            color=row["color"],
            category=TagCategory(row["category"]),
            description=row["description"] or "",
            sort_order=row["sort_order"],
            is_system=bool(row["is_system"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
    
    def _row_to_tag_with_counts(self, row: sqlite3.Row) -> TagWithCounts:
        tag = self._row_to_tag(row)
        return TagWithCounts(
            id=tag.id,
            name=tag.name,
            color=tag.color,
            category=tag.category,
            description=tag.description,
            sort_order=tag.sort_order,
            is_system=tag.is_system,
            created_at=tag.created_at,
            updated_at=tag.updated_at,
            project_count=row["project_count"] or 0,
        )
    
    def _row_to_project(self, row: sqlite3.Row) -> ProjectWithDetails:
        tag_names = (row["tag_names"] or "").split(",") if row["tag_names"] else []
        tag_colors = (row["tag_colors"] or "").split(",") if row["tag_colors"] else []
        tag_categories = (row["tag_categories"] or "").split(",") if row["tag_categories"] else []
        
        return Project(
            id=row["id"],
            name=row["name"],
            path=row["path"],
            description=row["description"] or "",
            group_id=row["group_id"],
            is_pinned=bool(row["is_pinned"]),
            is_archived=bool(row["is_archived"]),
            last_opened_at=row["last_opened_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            group_name=row["group_name"],
            group_color=row["group_color"],
            group_icon=row["group_icon"],
            tag_names=tag_names,
            tag_colors=tag_colors,
            tag_categories=[TagCategory(c) for c in tag_categories if c],
        )
    
    def close(self) -> None:
        """Close database connection."""
        self._db.close()


# Global repository instance
_repository: Optional[Repository] = None


def get_repository() -> Repository:
    """Get global repository instance (singleton)."""
    global _repository
    if _repository is None:
        _repository = Repository()
    return _repository