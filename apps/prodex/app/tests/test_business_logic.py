"""Full-Circle Business Logic Tests for Prodex (Simplified).

Tests cover:
- Idempotency (SSoT)
- Create/Delete/Update consistency
- State transitions
- Relational integrity
- FTS sync
- Category management (key:val)
"""

from __future__ import annotations
import sys
import os
import tempfile
import sqlite3
from pathlib import Path

# Ensure app is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db import (
    get_conn, create_project, update_project, delete_project, get_project,
    update_project_categories, add_category, remove_category,
    record_open, get_recent_projects,
    get_stats, get_all_categories, get_category_keys, get_category_values,
    get_projects
)
import unittest


class TestIdempotency(unittest.TestCase):
    """Test idempotency (SSoT) - operations that can be safely repeated."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_create_project_duplicate_path_raises(self):
        """Creating project with same path should raise IntegrityError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            create_project('Test', tmpdir)
            with self.assertRaises(sqlite3.IntegrityError):
                create_project('Test', tmpdir)

    def test_add_category_duplicate_returns_false(self):
        """Adding same category twice returns False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            result = add_category(p.id, 'language', 'python')
            self.assertFalse(result)

    def test_set_categories_idempotent(self):
        """Setting same categories twice produces same result."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            update_project_categories(p.id, ['language:python', 'framework:django'])
            update_project_categories(p.id, ['language:python', 'framework:django'])
            proj = get_project(p.id)
            self.assertEqual(len(proj.categories), 2)


class TestCrudConsistency(unittest.TestCase):
    """Test Create/Read/Update/Delete consistency."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_project_lifecycle(self):
        """Project: create → update → archive → restore → hard delete."""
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

            # Archive (soft delete)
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

    def test_category_management(self):
        """Category: add → list → remove."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            
            # Add categories
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'framework', 'django')
            add_category(p.id, 'language', 'javascript')
            
            proj = get_project(p.id)
            self.assertEqual(len(proj.categories), 3)
            self.assertIn('language:python', proj.categories)
            self.assertIn('framework:django', proj.categories)
            self.assertIn('language:javascript', proj.categories)
            
            # Remove one
            remove_category(p.id, 'language', 'javascript')
            proj = get_project(p.id)
            self.assertEqual(len(proj.categories), 2)
            
            # Replace all
            update_project_categories(p.id, ['runtime:deno', 'type:api'])
            proj = get_project(p.id)
            self.assertEqual(len(proj.categories), 2)
            self.assertIn('runtime:deno', proj.categories)


class TestStateTransitions(unittest.TestCase):
    """Test state transitions."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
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

    def test_category_transitions(self):
        """Category states: none → add → add another key → replace → clear."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('CatStates', tmpdir)
            
            # A: No categories
            self.assertEqual(len(get_project(p.id).categories), 0)
            
            # B: Add first category
            add_category(p.id, 'language', 'python')
            self.assertEqual(len(get_project(p.id).categories), 1)
            
            # C: Add another key
            add_category(p.id, 'framework', 'django')
            self.assertEqual(len(get_project(p.id).categories), 2)
            
            # D: Replace all
            update_project_categories(p.id, ['runtime:deno', 'type:api'])
            proj = get_project(p.id)
            self.assertEqual(len(proj.categories), 2)
            self.assertIn('runtime:deno', proj.categories)
            
            # E: Clear all
            update_project_categories(p.id, [])
            self.assertEqual(len(get_project(p.id).categories), 0)


class TestRelationalIntegrity(unittest.TestCase):
    """Test relational integrity and cascades."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_delete_project_cascades_categories(self):
        """Deleting project removes its categories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'framework', 'django')
            
            # Verify categories exist
            cats_before = get_conn().execute(
                "SELECT COUNT(*) FROM categories WHERE project_id = ?", (p.id,)
            ).fetchone()[0]
            self.assertEqual(cats_before, 2)
            
            # Delete project
            delete_project(p.id, hard=True)
            
            # Categories should be gone (CASCADE)
            cats_after = get_conn().execute(
                "SELECT COUNT(*) FROM categories WHERE project_id = ?", (p.id,)
            ).fetchone()[0]
            self.assertEqual(cats_after, 0)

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
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_fts_sync_on_create(self):
        """FTS index updated on project creation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Searchable Project', tmpdir, description='Searchable description')
            projects = get_projects(search='Searchable')
            matching = [pr for pr in projects if pr.id == p.id]
            self.assertEqual(len(matching), 1)

    def test_fts_sync_on_update(self):
        """FTS index updated on project update."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Old Name', tmpdir)
            p = update_project(p.id, name='New Name')
            
            projects = get_projects(search='New Name')
            matching = [pr for pr in projects if pr.id == p.id]
            self.assertEqual(len(matching), 1)

    def test_fts_sync_on_delete(self):
        """FTS index cleaned up on project hard delete."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('To Delete', tmpdir)
            delete_project(p.id, hard=True)
            
            projects = get_projects(search='To Delete')
            matching = [pr for pr in projects if pr.id == p.id]
            self.assertEqual(len(matching), 0)


class TestCategoryQueries(unittest.TestCase):
    """Test category query functions."""

    def setUp(self):
        """Clean up before each test."""
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_get_all_categories(self):
        """get_all_categories returns key->values mapping."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = create_project('Proj1', tmpdir + '/1')
            p2 = create_project('Proj2', tmpdir + '/2')
            
            add_category(p1.id, 'language', 'python')
            add_category(p1.id, 'framework', 'django')
            add_category(p2.id, 'language', 'javascript')
            add_category(p2.id, 'runtime', 'deno')
            
            all_cats = get_all_categories()
            self.assertEqual(set(all_cats.keys()), {'language', 'framework', 'runtime'})
            self.assertEqual(set(all_cats['language']), {'python', 'javascript'})
            self.assertEqual(all_cats['framework'], ['django'])
            self.assertEqual(all_cats['runtime'], ['deno'])

    def test_get_category_keys(self):
        """get_category_keys returns unique keys."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'language', 'javascript')
            add_category(p.id, 'framework', 'django')
            
            keys = get_category_keys()
            self.assertEqual(set(keys), {'language', 'framework'})

    def test_get_category_values(self):
        """get_category_values returns values for a key."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'language', 'javascript')
            add_category(p.id, 'framework', 'django')
            
            values = get_category_values('language')
            self.assertEqual(set(values), {'python', 'javascript'})
            
            values = get_category_values('framework')
            self.assertEqual(values, ['django'])

    def test_category_filtering(self):
        """get_projects with category_filter works correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = create_project('Python Django', tmpdir + '/1')
            p2 = create_project('Python Flask', tmpdir + '/2')
            p3 = create_project('JS React', tmpdir + '/3')
            
            add_category(p1.id, 'language', 'python')
            add_category(p1.id, 'framework', 'django')
            add_category(p2.id, 'language', 'python')
            add_category(p2.id, 'framework', 'flask')
            add_category(p3.id, 'language', 'javascript')
            add_category(p3.id, 'framework', 'react')
            
            # Filter by language:python
            projects = get_projects(category_filter={'language': ['python']})
            self.assertEqual(len(projects), 2)
            
            # Filter by language:python AND framework:django
            projects = get_projects(category_filter={
                'language': ['python'],
                'framework': ['django']
            })
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0].name, 'Python Django')
            
            # Filter by multiple values for same key
            projects = get_projects(category_filter={
                'framework': ['django', 'flask']
            })
            self.assertEqual(len(projects), 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)