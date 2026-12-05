"""Full-Circle Business Logic Tests for Prodex.

Tests cover:
- Idempotency (SSoT)
- Create/Delete/Update consistency
- State transitions (A→B→C→D→E→F)
- Relational integrity
- FTS sync
"""

from __future__ import annotations
import sys
import os
import tempfile
import sqlite3
import unittest
from pathlib import Path

# Ensure app is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db import (
    get_conn, create_project, update_project, delete_project, get_project,
    create_group, update_group, delete_group, get_group,
    create_tag, update_tag, delete_tag, get_tag,
    add_tag, remove_tag, set_tags, get_project_tags,
    record_open, get_recent_projects,
    get_stats, get_groups, get_tags, get_or_create_tag, get_projects
)


class TestIdempotency(unittest.TestCase):
    """Test idempotency (SSoT) - operations that can be safely repeated."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM project_tags')
        conn.execute('DELETE FROM projects')
        conn.execute('DELETE FROM tags WHERE is_system = 0')
        conn.commit()

    def test_create_project_duplicate_path_raises(self):
        """Creating project with same path should raise IntegrityError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            create_project('Test', tmpdir)
            with self.assertRaises(sqlite3.IntegrityError):
                create_project('Test', tmpdir)

    def test_create_tag_duplicate_name_raises(self):
        """Creating tag with same name should raise IntegrityError."""
        create_tag('existing-tag', 'tag', '#FF0000')
        with self.assertRaises(sqlite3.IntegrityError):
            create_tag('existing-tag', 'tag', '#00FF00')

    def test_get_or_create_tag_idempotent(self):
        """get_or_create_tag returns same ID on repeated calls."""
        t1 = get_or_create_tag('existing-tag', 'tag', '#0000FF')
        t2 = get_or_create_tag('existing-tag', 'tag', '#FFFF00')
        self.assertEqual(t1.id, t2.id, "Should return same tag")

    def test_add_tag_duplicate_returns_false(self):
        """Adding same tag twice returns False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            tag = get_or_create_tag('test-tag', 'tag')
            add_tag(p.id, tag.id)
            result = add_tag(p.id, tag.id)
            self.assertFalse(result, "Should return False for duplicate")

    def test_set_tags_twice_same_result(self):
        """Setting same tags twice produces same result."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            tag1 = get_or_create_tag('tag1', 'tag')
            tag2 = get_or_create_tag('tag2', 'tag')
            set_tags(p.id, [tag1.id, tag2.id])
            set_tags(p.id, [tag1.id, tag2.id])
            tags = get_project_tags(p.id)
            self.assertEqual(len(tags), 2)


class TestCrudConsistency(unittest.TestCase):
    """Test Create/Read/Update/Delete consistency."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM project_tags')
        conn.execute('DELETE FROM projects')
        conn.execute('DELETE FROM groups WHERE is_system = 0')
        conn.execute('DELETE FROM tags WHERE is_system = 0')
        conn.commit()

    def test_project_lifecycle(self):
        """Project: create → update → soft delete → restore → hard delete."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create
            p = create_project('Lifecycle', tmpdir, description='Original')
            self.assertEqual(p.name, 'Lifecycle')
            self.assertEqual(p.description, 'Original')

            # Update
            p = update_project(p.id, name='Updated', description='Changed', is_pinned=True)
            self.assertEqual(p.name, 'Updated')
            self.assertEqual(p.description, 'Changed')
            self.assertTrue(p.is_pinned)

            # Soft delete (archive)
            deleted = delete_project(p.id, hard=False)
            self.assertTrue(deleted)
            p = get_project(p.id)
            self.assertTrue(p.is_archived)

            # Restore
            p = update_project(p.id, is_archived=False)
            self.assertFalse(p.is_archived)

            # Hard delete
            deleted = delete_project(p.id, hard=True)
            self.assertTrue(deleted)
            p = get_project(p.id)
            self.assertIsNone(p)

    def test_group_lifecycle(self):
        """Group: create → update → delete with reassign."""
        g = create_group('Group Life', color='#FF00FF')
        g = update_group(g.id, name='Renamed', description='Desc')
        self.assertEqual(g.name, 'Renamed')
        delete_group(g.id, reassign_to=1)

    def test_tag_lifecycle(self):
        """Tag: create → update → delete."""
        t = create_tag('tag-life', 'tag', '#00FFFF')
        t = update_tag(t.id, color='#FF0000')
        self.assertEqual(t.color, '#FF0000')
        delete_tag(t.id)


class TestStateTransitions(unittest.TestCase):
    """Test state transitions A→B→C→D→E→F."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM project_tags')
        conn.execute('DELETE FROM projects')
        conn.execute('DELETE FROM tags WHERE is_system = 0')
        conn.commit()

    def test_project_state_transitions(self):
        """Project states: new → pinned → archived → unpin while archived → restore → delete."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('State', tmpdir)
            
            # A: New
            self.assertFalse(p.is_pinned)
            self.assertFalse(p.is_archived)
            
            # B: Pin
            p = update_project(p.id, is_pinned=True)
            self.assertTrue(p.is_pinned)
            
            # C: Archive
            p = update_project(p.id, is_archived=True)
            self.assertTrue(p.is_archived)
            
            # D: Unpin while archived
            p = update_project(p.id, is_pinned=False)
            self.assertFalse(p.is_pinned)
            self.assertTrue(p.is_archived)
            
            # E: Restore
            p = update_project(p.id, is_archived=False)
            self.assertFalse(p.is_archived)
            
            # F: Hard delete
            delete_project(p.id, hard=True)
            self.assertIsNone(get_project(p.id))

    def test_tag_flag_transitions(self):
        """Tag/Flag states: none → add tag → add flag → replace → clear."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('TagStates', tmpdir)
            tag = get_or_create_tag('work', 'tag')
            flag = get_or_create_tag('urgent', 'flag')
            
            # A: No tags
            self.assertEqual(len(get_project_tags(p.id)), 0)
            
            # B: Add tag
            add_tag(p.id, tag.id)
            self.assertEqual(len(get_project_tags(p.id)), 1)
            
            # C: Add flag
            add_tag(p.id, flag.id)
            self.assertEqual(len(get_project_tags(p.id)), 2)
            
            # D: Replace with set_tags
            tag2 = get_or_create_tag('personal', 'tag')
            set_tags(p.id, [tag2.id])
            tags = get_project_tags(p.id)
            self.assertEqual(len(tags), 1)
            self.assertEqual(tags[0].name, 'personal')
            
            # E: Clear all
            set_tags(p.id, [])
            self.assertEqual(len(get_project_tags(p.id)), 0)


class TestRelationalIntegrity(unittest.TestCase):
    """Test relational integrity and cascades."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM project_tags')
        conn.execute('DELETE FROM projects')
        conn.execute('DELETE FROM groups WHERE is_system = 0')
        conn.execute('DELETE FROM tags WHERE is_system = 0')
        conn.commit()

    def test_delete_group_reassigns_projects(self):
        """Deleting group with reassign_to moves projects."""
        with tempfile.TemporaryDirectory() as tmpdir:
            g = create_group('Temp Group', color='#00FF00')
            p = create_project('In Group', tmpdir, group_id=g.id)
            self.assertEqual(p.group_id, g.id)
            
            delete_group(g.id, reassign_to=1)
            p = get_project(p.id)
            self.assertEqual(p.group_id, 1)

    def test_delete_tag_cascades(self):
        """Deleting tag removes from project_tags."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Tagged', tmpdir)
            tag = create_tag('to-delete', 'tag')
            add_tag(p.id, tag.id)
            
            self.assertEqual(len(get_project_tags(p.id)), 1)
            delete_tag(tag.id)
            self.assertEqual(len(get_project_tags(p.id)), 0)

    def test_record_open_updates_recent(self):
        """record_open adds to recent_projects and updates last_opened_at."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Recent', tmpdir)
            record_open(p.id)
            recent = get_recent_projects(limit=5)
            self.assertTrue(any(r.id == p.id for r in recent))


class TestFtsSync(unittest.TestCase):
    """Test FTS5 full-text search synchronization."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM project_tags')
        conn.execute('DELETE FROM projects')
        conn.execute('DELETE FROM projects_fts')
        conn.commit()

    def test_fts_sync_on_create(self):
        """FTS index updated on project creation."""
        conn = get_conn()
        conn.execute('DELETE FROM projects WHERE name LIKE "Searchable%"')
        conn.commit()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Searchable Project', tmpdir, description='Searchable description')
            projects = get_projects(search='Searchable')
            matching = [pr for pr in projects if pr.id == p.id]
            self.assertEqual(len(matching), 1)

    def test_fts_sync_on_update(self):
        """FTS index updated on project update."""
        conn = get_conn()
        conn.execute('DELETE FROM projects WHERE name LIKE "Old Name%" OR name LIKE "New Name%"')
        conn.commit()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Old Name', tmpdir)
            new_path = str(Path(tmpdir) / 'new_folder')
            Path(new_path).mkdir()
            p = update_project(p.id, path=new_path, name='New Name')
            
            projects = get_projects(search='New Name')
            matching = [pr for pr in projects if pr.id == p.id]
            self.assertEqual(len(matching), 1)

    def test_fts_sync_on_delete(self):
        """FTS index cleaned up on project hard delete."""
        conn = get_conn()
        conn.execute('DELETE FROM projects WHERE name LIKE "To Delete%"')
        conn.commit()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('To Delete', tmpdir)
            delete_project(p.id, hard=True)
            
            projects = get_projects(search='To Delete')
            matching = [pr for pr in projects if pr.id == p.id]
            self.assertEqual(len(matching), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)