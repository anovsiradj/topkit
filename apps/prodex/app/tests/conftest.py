"""Pytest configuration for Prodex tests."""

import sys
import os

# Ensure app is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db import get_conn


def pytest_sessionstart(session):
    """Clean database before test session."""
    conn = get_conn()
    conn.execute('DELETE FROM categories')
    conn.execute('DELETE FROM projects')
    conn.commit()


def pytest_sessionfinish(session, exitstatus):
    """Clean database after test session."""
    conn = get_conn()
    conn.execute('DELETE FROM categories')
    conn.execute('DELETE FROM projects')
    conn.commit()