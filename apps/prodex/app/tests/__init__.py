"""Prodex Test Suite.

The test suite must never touch the user's real database. ``config`` resolves
the database path from ``XDG_DATA_HOME``, so the XDG base directories are
redirected to a throwaway folder *before* ``config`` / ``app.db`` are imported
(by any ``app.tests.*`` module).
"""
import atexit
import functools
import os
import shutil
import tempfile
import tkinter as tk
import unittest

_TEST_HOME = tempfile.mkdtemp(prefix="prodex-tests-")
os.environ["XDG_DATA_HOME"] = _TEST_HOME
os.environ["XDG_CONFIG_HOME"] = _TEST_HOME
os.environ["XDG_CACHE_HOME"] = _TEST_HOME

atexit.register(shutil.rmtree, _TEST_HOME, ignore_errors=True)


def tolerant_grab(func):
    """Skip a dialog test when the X server refuses a modal grab.

    ``BaseDialog.__init__`` calls ``grab_set()``, which fails intermittently on
    a busy display ("grab failed: another application has grab"). Reporting
    that as an error made the whole suite flaky, so it is a skip now.
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except tk.TclError as exc:
            if "grab" in str(exc):
                raise unittest.SkipTest(f"transient Tk grab failure: {exc}")
            raise
    return wrapper
