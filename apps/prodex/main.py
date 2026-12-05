#!/usr/bin/env python3
"""Prodex - Proyek Index
Desktop application for project management with tagging, grouping, search, and IDE integration.
"""

from __future__ import annotations
import sys
import os

# Ensure we can import from the package
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.ui.windows import main


if __name__ == "__main__":
    main()