"""Tests for app.db - Database operations."""

from __future__ import annotations
import sys
import os
import tempfile
import sqlite3
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db import (
    get_conn, create_project, update_project, delete_project, get_project, search_pattern,
    update_project_categories, add_category, remove_category, apply_bulk_categories,
    record_open, get_recent_projects,
    get_stats, get_all_categories, get_category_keys, get_category_values,
    get_projects,
    get_setting, set_setting, get_language_setting, set_language_setting
)


class TestDatabaseConnection(unittest.TestCase):
    """Test database connection."""

    def test_singleton_connection(self):
        conn1 = get_conn()
        conn2 = get_conn()
        self.assertIs(conn1, conn2)

    def test_wal_mode(self):
        conn = get_conn()
        wal = conn.execute("PRAGMA journal_mode").fetchone()
        self.assertEqual(wal[0], "wal")

    def test_foreign_keys(self):
        conn = get_conn()
        fk = conn.execute("PRAGMA foreign_keys").fetchone()
        self.assertEqual(fk[0], 1)


class TestSchema(unittest.TestCase):
    """Test database schema."""

    def test_tables_exist(self):
        conn = get_conn()
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        table_names = {t[0] for t in tables}
        
        expected = {
            'schema_version', 'projects', 'categories',
            'recent_projects'
        }
        self.assertTrue(expected.issubset(table_names))
        self.assertNotIn('projects_fts', table_names,
                         "the unused FTS5 index must be dropped")

    def test_fts_triggers_are_gone(self):
        conn = get_conn()
        triggers = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'")}
        for name in ('projects_ai', 'projects_ad', 'projects_au'):
            self.assertNotIn(name, triggers,
                             f"{name} would break project writes")

    def test_indexes_exist(self):
        conn = get_conn()
        indexes = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        index_names = {i[0] for i in indexes}
        
        expected = {
            'idx_categories_project', 'idx_categories_key', 
            'idx_categories_key_value'
        }
        self.assertTrue(expected.issubset(index_names))

    def test_no_fts_triggers_are_left(self):
        """The FTS sync triggers must be gone - they would raise
        'no such table: projects_fts' on every project write."""
        conn = get_conn()
        triggers = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'"
        ).fetchall()
        trigger_names = {t[0] for t in triggers}
        for name in ('projects_ai', 'projects_ad', 'projects_au'):
            self.assertNotIn(name, trigger_names)

    def test_views_exist(self):
        conn = get_conn()
        views = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='view'"
        ).fetchall()
        view_names = {v[0] for v in views}
        
        self.assertIn('v_projects_detailed', view_names)


class TestProjectOperations(unittest.TestCase):
    """Test project CRUD operations."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_create_project(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test Project', tmpdir, description='Test desc')
            self.assertEqual(p.name, 'Test Project')
            self.assertEqual(p.path, str(Path(tmpdir).resolve()))
            self.assertEqual(p.description, 'Test desc')
            self.assertFalse(p.is_pinned)
            self.assertFalse(p.is_archived)

    def test_create_project_duplicate_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            create_project('Test', tmpdir)
            with self.assertRaises(sqlite3.IntegrityError):
                create_project('Test2', tmpdir)

    def test_update_project(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            p = update_project(p.id, name='Updated', is_pinned=True)
            self.assertEqual(p.name, 'Updated')
            self.assertTrue(p.is_pinned)

    def test_update_project_stamps_a_real_timestamp(self):
        """REGRESSION: updated_at was bound as the literal string
        'CURRENT_TIMESTAMP' instead of the SQL keyword."""
        from datetime import datetime
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            p = update_project(p.id, name='Updated')
            self.assertNotEqual(p.updated_at, "CURRENT_TIMESTAMP")
            datetime.strptime(p.updated_at, "%Y-%m-%d %H:%M:%S")

    def test_update_project_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            new_path = str(Path(tmpdir) / 'new_folder')
            Path(new_path).mkdir()
            p = update_project(p.id, path=new_path)
            self.assertEqual(p.path, new_path)

    def test_soft_delete(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            deleted = delete_project(p.id, hard=False)
            self.assertTrue(deleted)
            p = get_project(p.id)
            self.assertTrue(p.is_archived)

    def test_restore_from_archive(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            delete_project(p.id, hard=False)
            p = update_project(p.id, is_archived=False)
            self.assertFalse(p.is_archived)

    def test_hard_delete(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            deleted = delete_project(p.id, hard=True)
            self.assertTrue(deleted)
            p = get_project(p.id)
            self.assertIsNone(p)

    def test_get_project_with_categories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir, categories=['language:python', 'framework:django'])
            proj = get_project(p.id)
            self.assertEqual(set(proj.categories), {'language:python', 'framework:django'})


class TestCategoryOperations(unittest.TestCase):
    """Test category operations."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_add_category(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            result = add_category(p.id, 'language', 'python')
            self.assertTrue(result)
            
            # Duplicate should return False
            result = add_category(p.id, 'language', 'python')
            self.assertFalse(result)

    def test_remove_category(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            result = remove_category(p.id, 'language', 'python')
            self.assertTrue(result)
            
            # Removing non-existent returns False
            result = remove_category(p.id, 'language', 'python')
            self.assertFalse(result)

    def test_update_project_categories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            update_project_categories(p.id, ['language:python', 'framework:django'])
            proj = get_project(p.id)
            self.assertEqual(set(proj.categories), {'language:python', 'framework:django'})
            
            # Replace all
            update_project_categories(p.id, ['runtime:deno'])
            proj = get_project(p.id)
            self.assertEqual(proj.categories, ['runtime:deno'])
            
            # Clear all
            update_project_categories(p.id, [])
            proj = get_project(p.id)
            self.assertEqual(proj.categories, [])

    def test_cascade_delete(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'framework', 'django')

            # Verify categories exist
            count_before = get_conn().execute(
                "SELECT COUNT(*) FROM categories WHERE project_id = ?", (p.id,)
            ).fetchone()[0]
            self.assertEqual(count_before, 2)

            # Delete project
            delete_project(p.id, hard=True)

            # Categories should be gone
            count_after = get_conn().execute(
                "SELECT COUNT(*) FROM categories WHERE project_id = ?", (p.id,)
            ).fetchone()[0]
            self.assertEqual(count_after, 0)


class TestBulkCategories(unittest.TestCase):
    """The bulk category edit: add and remove, never replace."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        self.tmp = tempfile.TemporaryDirectory()
        self.alpha = create_project('alpha', f"{self.tmp.name}/alpha")
        self.beta = create_project('beta', f"{self.tmp.name}/beta")
        add_category(self.alpha.id, 'language', 'python')
        add_category(self.alpha.id, 'framework', 'django')
        add_category(self.beta.id, 'language', 'python')
        add_category(self.beta.id, 'language', 'rust')

    def tearDown(self):
        self.tmp.cleanup()

    def _categories(self, project_id):
        return set(get_project(project_id).categories)

    def test_added_categories_land_on_every_project(self):
        apply_bulk_categories([self.alpha.id, self.beta.id],
                              ['database:sqlite'], [])
        self.assertIn('database:sqlite', self._categories(self.alpha.id))
        self.assertIn('database:sqlite', self._categories(self.beta.id))

    def test_removed_categories_leave_every_project(self):
        apply_bulk_categories([self.alpha.id, self.beta.id],
                              [], ['language:python'])
        self.assertNotIn('language:python', self._categories(self.alpha.id))
        self.assertNotIn('language:python', self._categories(self.beta.id))

    def test_the_own_categories_of_a_project_are_kept(self):
        apply_bulk_categories([self.alpha.id, self.beta.id],
                              ['database:sqlite'], ['language:python'])
        self.assertEqual(self._categories(self.alpha.id),
                         {'framework:django', 'database:sqlite'})
        self.assertEqual(self._categories(self.beta.id),
                         {'language:rust', 'database:sqlite'})

    def test_an_existing_category_is_not_duplicated(self):
        apply_bulk_categories([self.alpha.id, self.beta.id],
                              ['language:python'], [])
        rows = get_conn().execute(
            "SELECT COUNT(*) FROM categories WHERE project_id = ? AND key = ? AND value = ?",
            (self.alpha.id, 'language', 'python')
        ).fetchone()[0]
        self.assertEqual(rows, 1)

    def test_a_malformed_category_is_skipped(self):
        apply_bulk_categories([self.alpha.id], ['no-colon'], ['also-bad'])
        self.assertEqual(self._categories(self.alpha.id),
                         {'language:python', 'framework:django'})

    def test_the_edit_is_one_transaction(self):
        """A failure rolls the whole bulk edit back - no half-applied edit."""
        # the second project does not exist -> the foreign key fails
        with self.assertRaises(sqlite3.IntegrityError):
            apply_bulk_categories([self.alpha.id, 999999],
                                  ['database:sqlite'], [])
        self.assertNotIn('database:sqlite', self._categories(self.alpha.id))
        self.assertNotIn('database:sqlite', self._categories(self.beta.id))


class TestCategoryQueries(unittest.TestCase):
    """Test category query functions."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_get_all_categories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = create_project('P1', tmpdir + '/1')
            p2 = create_project('P2', tmpdir + '/2')
            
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
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Test', tmpdir)
            add_category(p.id, 'language', 'python')
            add_category(p.id, 'language', 'javascript')
            add_category(p.id, 'framework', 'django')
            
            keys = get_category_keys()
            self.assertEqual(set(keys), {'language', 'framework'})

    def test_get_category_values(self):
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
            
            # Filter by single key-value
            projects = get_projects(category_filter={'language': ['python']})
            self.assertEqual(len(projects), 2)
            
            # Filter by multiple values for same key (OR)
            projects = get_projects(category_filter={'framework': ['django', 'flask']})
            self.assertEqual(len(projects), 2)
            
            # Filter by multiple keys (AND)
            projects = get_projects(category_filter={
                'language': ['python'],
                'framework': ['django']
            })
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0].name, 'Python Django')


class TestRecentProjects(unittest.TestCase):
    """Test recent projects tracking."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM recent_projects')
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_record_open(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('Recent', tmpdir)
            record_open(p.id)
            recent = get_recent_projects(limit=5)
            self.assertTrue(any(r.id == p.id for r in recent))

    def test_multiple_opens(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = create_project('P1', tmpdir + '/1')
            p2 = create_project('P2', tmpdir + '/2')
            
            record_open(p1.id)
            record_open(p2.id)
            record_open(p1.id)  # p1 opened again
            
            recent = get_recent_projects(limit=5)
            self.assertEqual(recent[0].id, p1.id)  # Most recent first


class TestStats(unittest.TestCase):
    """Test statistics."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_get_stats(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = create_project('P1', tmpdir + '/1')
            p2 = create_project('P2', tmpdir + '/2')
            p3 = create_project('P3', tmpdir + '/3')
            
            update_project(p1.id, is_pinned=True)
            delete_project(p3.id, hard=False)  # archive
            
            add_category(p1.id, 'language', 'python')
            add_category(p2.id, 'framework', 'django')
            
            stats = get_stats()
            self.assertEqual(stats['total_projects'], 2)
            self.assertEqual(stats['archived_projects'], 1)
            self.assertEqual(stats['pinned_projects'], 1)
            self.assertEqual(stats['total_categories'], 2)
            self.assertEqual(stats['category_keys'], 2)


class TestSearch(unittest.TestCase):
    """Test the project list search (substring, search-as-you-type)."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()
        # fixed paths: the search also looks at `path`, and a random temp dir
        # could accidentally match a pattern (e.g. "%a%b%")
        self.projects_db = [
            create_project('alpha', '/tmp/test-search/alpha',
                           description='a python tool'),
            create_project('beta', '/tmp/test-search/beta', description=''),
            create_project('my-django-site', '/tmp/test-search/my-django-site'),
            create_project('node-js', '/tmp/test-search/node-js'),
        ]

    def _names(self, term):
        return sorted(p.name for p in get_projects(search=term))

    def test_exact_name(self):
        self.assertEqual(self._names('alpha'), ['alpha'])

    def test_partial_name_matches_while_typing(self):
        """REGRESSION: FTS5 MATCH only matches whole tokens, so typing "a" or
        "alp" returned nothing and the search box looked broken."""
        self.assertEqual(self._names('alp'), ['alpha'])
        self.assertEqual(self._names('django'), ['my-django-site'])

    def test_substring_anywhere_in_the_name(self):
        self.assertEqual(self._names('jango'), ['my-django-site'])
        self.assertEqual(self._names('-js'), ['node-js'])

    def test_hyphenated_names(self):
        self.assertEqual(self._names('node-js'), ['node-js'])

    def test_description_is_searched(self):
        self.assertEqual(self._names('python tool'), ['alpha'])

    def test_path_is_searched(self):
        self.assertEqual(self._names('beta'), ['beta'])

    def test_case_insensitive(self):
        self.assertEqual(self._names('ALPHA'), ['alpha'])

    def test_no_match_returns_nothing(self):
        self.assertEqual(self._names('zzzz'), [])

    def test_clearing_returns_everything(self):
        self.assertEqual(self._names(''),
                         sorted(p.name for p in self.projects_db))

    def test_words_must_appear_in_order(self):
        """'i b samba' -> '%i%b%samba%': every word, in order, anything between."""
        create_project('proyek i b samba nanti', '/tmp/p/ibs')
        create_project('samba b i', '/tmp/p/sbi')          # wrong order
        universe = {p.name for p in self.projects_db}
        self.assertEqual(set(self._names('i b samba')) - universe,
                         {'proyek i b samba nanti'})

    def test_multiple_spaces_collapse_into_one_wildcard(self):
        create_project('proyek i b samba', '/tmp/p/ibs')
        for term in ('i b samba', 'i   b  samba', '  i b   samba  '):
            self.assertEqual(search_pattern(term), '%i%b%samba%', term)
            universe = {p.name for p in self.projects_db}
            self.assertEqual(set(self._names(term)) - universe,
                             {'proyek i b samba'}, term)

    def test_every_non_alphanumeric_is_a_wildcard(self):
        # setUp already seeds a 'node-js' project
        create_project('node js', '/tmp/p/n2')
        create_project('node.js', '/tmp/p/n3')
        create_project('nodejs', '/tmp/p/n4')
        self.assertEqual(search_pattern('node-js'), '%node%js%')
        universe = {p.name for p in self.projects_db}
        matched = set(self._names('node-js'))
        self.assertEqual(matched - universe, {'node js', 'node.js', 'nodejs'})
        self.assertIn('node-js', matched)
        # the separator is a wildcard, so all four spellings match

    def test_typed_percent_is_not_a_wildcard(self):
        """A typed '%' must not swallow the rest of the pattern."""
        create_project('cpu 100 percent', '/tmp/p/cpu')
        create_project('100%', '/tmp/p/hundred')
        self.assertEqual(search_pattern('100%'), '%100%')
        universe = {p.name for p in self.projects_db}
        self.assertEqual(set(self._names('100%')) - universe,
                         {'100%', 'cpu 100 percent'})

    def test_underscore_is_a_separator(self):
        create_project('a_b', '/tmp/p/ab')
        create_project('axb', '/tmp/p/axb')
        self.assertEqual(search_pattern('a_b'), '%a%b%')
        # 'a' then 'b' in order. Only assert about the rows this test created -
        # a seeded row's *path* can legitimately match too ('/tmp/.../beta').
        universe = {p.name for p in self.projects_db}
        matched = set(self._names('a_b'))
        self.assertEqual(matched - universe, {'a_b', 'axb'})

    def test_punctuation_only_search_shows_everything(self):
        for term in ('%', '_', '{}', '   ', '', '+++'):
            self.assertEqual(search_pattern(term), '', repr(term))
            self.assertEqual(len(self._names(term)), 4, term)

    def test_unicode_letters_are_literal(self):
        create_project('wéb ünïcode', '/tmp/p/uni')
        self.assertEqual(self._names('wéb'), ['wéb ünïcode'])

    def test_odd_terms_never_crash(self):
        """Terms that used to be FTS5 syntax errors."""
        for term in ('c++', '"unclosed', 'col:x', '(alpha', 'a - b', '-alpha',
                     '{}', '%', '_', 'AND', '*'):
            self.assertIsInstance(self._names(term), list, f"term {term!r}")


class TestSearchLegacyTerms(unittest.TestCase):
    """Search terms that used to be FTS5 syntax errors (the index is gone)."""

    def setUp(self):
        conn = get_conn()
        conn.execute('DELETE FROM categories')
        conn.execute('DELETE FROM projects')
        conn.commit()

    def test_search_with_fts_operators_does_not_crash(self):
        """REGRESSION: the search string went straight into FTS5 MATCH, where
        '-', ':', '(', '"', '+' are operators. Typing "node-js" in the search
        box raised OperationalError and blanked the window."""
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('node-js', tmpdir, description='c++ build')
            for term in ('node-js', 'c++', '"unclosed', 'col:x', '(alpha',
                         'alpha)', 'a - b', '-alpha', '{}', '%', '^node'):
                try:
                    projects = get_projects(search=term)
                except sqlite3.OperationalError as exc:
                    self.fail(f"search {term!r} crashed: {exc}")
                self.assertIsInstance(projects, list, f"search {term!r}")

    def test_search_with_fts_operators_still_matches(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = create_project('node-js', tmpdir)
            get_projects(search='node-js')
            matching = [pr for pr in get_projects(search='node-js') if pr.id == p.id]
            self.assertEqual(len(matching), 1)


class TestSettings(unittest.TestCase):
    """Test settings table operations."""

    def setUp(self):
        conn = get_conn()
        conn.execute("DELETE FROM settings")
        conn.commit()

    def test_get_setting_default(self):
        val = get_setting("nonexistent_key", "default_val")
        self.assertEqual(val, "default_val")

    def test_set_and_get_setting(self):
        set_setting("test_key", "test_value")
        val = get_setting("test_key")
        self.assertEqual(val, "test_value")

    def test_update_setting(self):
        set_setting("key", "value1")
        set_setting("key", "value2")
        val = get_setting("key")
        self.assertEqual(val, "value2")

    def test_get_language_setting(self):
        # Default to detected language
        set_language_setting("id")
        val = get_language_setting()
        self.assertEqual(val, "id")
        
        set_language_setting("en")
        val = get_language_setting()
        self.assertEqual(val, "en")


if __name__ == '__main__':
    unittest.main(verbosity=2)