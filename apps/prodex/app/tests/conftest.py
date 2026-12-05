"""Pytest configuration for Prodex tests."""

import sys
import os
import sqlite3

# Ensure app is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db import get_conn


def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line("markers", "slow: marks tests as slow")


def pytest_sessionstart(session):
    """Clean database before test session."""
    conn = get_conn()
    conn.execute('DELETE FROM project_tags')
    conn.execute('DELETE FROM projects')
    conn.execute('DELETE FROM groups WHERE is_system = 0')
    conn.execute('DELETE FROM tags WHERE is_system = 0')
    conn.execute('DELETE FROM projects_fts')
    conn.commit()


def pytest_sessionfinish(session, exitstatus):
    """Clean database after test session."""
    conn = get_conn()
    conn.execute('DELETE FROM project_tags')
    conn.execute('DELETE FROM projects')
    conn.execute('DELETE FROM groups WHERE is_system = 0')
    conn.execute('DELETE FROM tags WHERE is_system = 0')
    conn.execute('DELETE FROM projects_fts')
    conn.commit()