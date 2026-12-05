"""Prodex Database Schema - SQLite DDL statements."""

SCHEMA_VERSION = 1

SCHEMA_SQL = """
-- Enable foreign keys and WAL mode
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- Schema version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Groups/Contexts: Hierarchical organization (folders, contexts, areas)
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    color TEXT DEFAULT '#007AFF',  -- Hex color for UI
    icon TEXT DEFAULT 'folder',    -- Icon identifier
    parent_id INTEGER REFERENCES groups(id) ON DELETE SET NULL,
    sort_order INTEGER DEFAULT 0,
    is_system BOOLEAN DEFAULT 0,   -- System groups (Inbox, Archive, etc.)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, parent_id)
);

-- Tags: Flexible labeling system (tags and flags)
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT DEFAULT '#8E8E93',  -- Hex color
    category TEXT NOT NULL DEFAULT 'tag',  -- 'tag' or 'flag'
    description TEXT DEFAULT '',
    sort_order INTEGER DEFAULT 0,
    is_system BOOLEAN DEFAULT 0,   -- System tags (pinned, important, etc.)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Projects: Core entity
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE,     -- Absolute path to project directory
    description TEXT DEFAULT '',
    group_id INTEGER REFERENCES groups(id) ON DELETE SET NULL,
    is_pinned BOOLEAN DEFAULT 0,
    is_archived BOOLEAN DEFAULT 0,
    last_opened_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Many-to-many: Projects <-> Tags
CREATE TABLE IF NOT EXISTS project_tags (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, tag_id)
);

-- Extensible metadata for projects (key-value)
CREATE TABLE IF NOT EXISTS project_metadata (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    key TEXT NOT NULL,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, key)
);

-- Recent projects tracking (for quick access)
CREATE TABLE IF NOT EXISTS recent_projects (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Search index (FTS5 for full-text search)
CREATE VIRTUAL TABLE IF NOT EXISTS projects_fts USING fts5(
    name,
    description,
    path,
    content='projects',
    content_rowid='id',
    tokenize='porter unicode61'
);

-- Triggers to keep FTS in sync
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

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_projects_group ON projects(group_id);
CREATE INDEX IF NOT EXISTS idx_projects_pinned ON projects(is_pinned) WHERE is_pinned = 1;
CREATE INDEX IF NOT EXISTS idx_projects_archived ON projects(is_archived) WHERE is_archived = 0;
CREATE INDEX IF NOT EXISTS idx_projects_last_opened ON projects(last_opened_at DESC);
CREATE INDEX IF NOT EXISTS idx_groups_parent ON groups(parent_id);
CREATE INDEX IF NOT EXISTS idx_tags_category ON tags(category);
CREATE INDEX IF NOT EXISTS idx_project_tags_tag ON project_tags(tag_id);

-- View: Project with group and tag info
CREATE VIEW IF NOT EXISTS v_projects_detailed AS
SELECT
    p.id,
    p.name,
    p.path,
    p.description,
    p.group_id,
    g.name AS group_name,
    g.color AS group_color,
    g.icon AS group_icon,
    p.is_pinned,
    p.is_archived,
    p.last_opened_at,
    p.created_at,
    p.updated_at,
    GROUP_CONCAT(t.name, ',') AS tag_names,
    GROUP_CONCAT(t.color, ',') AS tag_colors,
    GROUP_CONCAT(t.category, ',') AS tag_categories
FROM projects p
LEFT JOIN groups g ON p.group_id = g.id
LEFT JOIN project_tags pt ON p.id = pt.project_id
LEFT JOIN tags t ON pt.tag_id = t.id
WHERE p.is_archived = 0
GROUP BY p.id;

-- View: Group hierarchy with project counts
CREATE VIEW IF NOT EXISTS v_groups_with_counts AS
SELECT
    g.*,
    (SELECT COUNT(*) FROM projects p WHERE p.group_id = g.id AND p.is_archived = 0) AS project_count,
    (SELECT COUNT(*) FROM groups cg WHERE cg.parent_id = g.id) AS child_count
FROM groups g;

-- View: Tag usage statistics
CREATE VIEW IF NOT EXISTS v_tags_with_counts AS
SELECT
    t.*,
    COUNT(pt.project_id) AS project_count
FROM tags t
LEFT JOIN project_tags pt ON t.id = pt.tag_id
LEFT JOIN projects p ON pt.project_id = p.id AND p.is_archived = 0
GROUP BY t.id;
"""

MIGRATIONS = {
    1: SCHEMA_SQL,
}

# Initial data (system groups, tags)
INITIAL_DATA_SQL = """
-- System groups
INSERT OR IGNORE INTO groups (id, name, description, color, icon, is_system, sort_order) VALUES
    (1, 'Inbox', 'Default group for new projects', '#007AFF', 'inbox', 1, -100),
    (2, 'Active', 'Currently active projects', '#34C759', 'checkmark.circle', 1, -90),
    (3, 'Archive', 'Archived projects', '#8E8E93', 'archivebox', 1, 1000),
    (4, 'Personal', 'Personal projects', '#AF52DE', 'person', 1, -80),
    (5, 'Work', 'Work projects', '#FF9F0A', 'briefcase', 1, -70);

-- System tags
INSERT OR IGNORE INTO tags (id, name, color, category, is_system, sort_order) VALUES
    (1, 'pinned', '#FF3B30', 'flag', 1, -100),
    (2, 'important', '#FF9F0A', 'flag', 1, -90),
    (3, 'urgent', '#FF3B30', 'flag', 1, -80),
    (4, 'waiting', '#FFCC00', 'flag', 1, -70),
    (5, 'someday', '#8E8E93', 'tag', 1, -60),
    (6, 'reference', '#007AFF', 'tag', 1, -50),
    (7, 'template', '#34C759', 'tag', 1, -40);
"""