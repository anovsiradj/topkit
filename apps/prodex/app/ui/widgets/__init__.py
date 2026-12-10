"""Prodex UI widgets - reusable, single-purpose components.

Every widget lives in its own module so it can be imported (and reused)
without pulling in the rest of the UI. ``app.ui.widgets`` re-exports the
public API for convenience; import from the concrete module when you only
need one widget.
"""

from app.ui.widgets.tooltip import ToolTip
from app.ui.widgets.debounce import Debouncer
from app.ui.widgets.search import SearchEntry
from app.ui.widgets.labels import EllipsisLabel, WrapEllipsisLabel
from app.ui.widgets.flow import FlowFrame
from app.ui.widgets.category_input import CategoryInput
from app.ui.widgets.chip import CategoryChip
from app.ui.widgets.empty_state import EmptyState
from app.ui.widgets.dialog import BaseDialog
from app.ui.widgets.project_dialog import ProjectDialog
from app.ui.widgets.category_dialog import CategoryDialog
from app.ui.widgets.bulk_category_dialog import BulkCategoryDialog
from app.ui.widgets.context_menu import ContextMenu

__all__ = [
    "ToolTip",
    "Debouncer",
    "SearchEntry",
    "EllipsisLabel",
    "WrapEllipsisLabel",
    "FlowFrame",
    "CategoryInput",
    "CategoryChip",
    "EmptyState",
    "BaseDialog",
    "ProjectDialog",
    "CategoryDialog",
    "BulkCategoryDialog",
    "ContextMenu",
]
