"""Prodex Sidebar - Search + Category badges."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from app.db import (
    get_all_categories, get_category_keys, get_category_values, get_stats
)
from app.i18n import t
from app.ui.theme import get_colors, get_icon, Spacing, Typography
from app.ui.color import category_colors
from app.ui.widgets import FlowFrame, SearchEntry, ToolTip


class Sidebar:
    """Sidebar with search and category filters."""
    
    def __init__(self, parent, on_search_change: Callable[[str], None] = None,
                 on_category_toggle: Callable[[str], None] = None,
                 on_filter_remove: Callable[[str, str], None] = None,
                 on_clear_filters: Callable[[], None] = None,
                 on_clear_selection: Callable[[], None] = None,
                 on_view_change: Callable[[str], None] = None,
                 view_mode: str = "list"):
        self.parent = parent
        self.on_search_change = on_search_change
        self.on_category_toggle = on_category_toggle
        self.on_filter_remove = on_filter_remove
        self.on_clear_filters = on_clear_filters
        self.on_clear_selection = on_clear_selection
        self.on_view_change = on_view_change
        self.view_mode = view_mode
        
        # Filter state
        self.search_query = ""
        self.category_filter: dict = {}  # key -> list of values
        # Number of checked cards (the bulk selection)
        self.selected_count = 0
        
        # Colors
        self.colors = get_colors()
        
        # Build UI
        self._build()
    
    def _build(self):
        """Build sidebar UI."""
        # View toggle (above the search box)
        self.view_frame = ttk.Frame(self.parent)
        self.view_frame.pack(fill=tk.X, padx=Spacing.s4, pady=(Spacing.s4, 0))
        
        self.view_list_btn = ttk.Button(self.view_frame, text=get_icon("list"),
                                        style="Toggle.TButton", width=4,
                                        command=lambda: self._on_view_clicked("list"))
        self.view_list_btn.pack(side=tk.LEFT, fill=tk.X, expand=True,
                                padx=(0, Spacing.s1))
        ToolTip(self.view_list_btn, t("view_list_view"))
        
        self.view_grid_btn = ttk.Button(self.view_frame, text=get_icon("grid"),
                                        style="Toggle.TButton", width=4,
                                        command=lambda: self._on_view_clicked("grid"))
        self.view_grid_btn.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ToolTip(self.view_grid_btn, t("view_grid_view"))
        
        self._sync_view_buttons()
        
        # Search box (no header)
        self.search_entry = SearchEntry(
            self.parent,
            placeholder=t("search_placeholder"),
            on_change=self._on_search_changed
        )
        self.search_entry.pack(fill=tk.X, padx=Spacing.s4, pady=Spacing.s4)
        
        # Categories section (badges). The two sections below the search box
        # ("Selected Items" and "Active Filters") are packed right before it.
        self.categories_frame = ttk.Frame(self.parent)
        self.categories_frame.pack(fill=tk.BOTH, expand=True, padx=Spacing.s4, pady=Spacing.s3)
        
        # Sections below the search box (rebuilt whenever their content changes)
        self.selection_frame = None
        self.filters_frame = None
        self._rebuild_sections()
        
        # Stats footer
        ttk.Separator(self.parent).pack(fill=tk.X, padx=Spacing.s4, pady=Spacing.s3)
        self.stats_label = ttk.Label(self.parent, text="", style="Caption.TLabel")
        self.stats_label.pack(fill=tk.X, padx=Spacing.s4, pady=(0, Spacing.s4))
        
        # Initial render
        self.refresh_categories()
        self._update_stats()
    
    def _on_search_changed(self, query: str):
        self.search_query = query
        if self.on_search_change:
            self.on_search_change(query)
    
    def _on_view_clicked(self, mode: str):
        """Handle a click on the list/grid toggle."""
        if mode == self.view_mode:
            return
        self.set_view_mode(mode)
        if self.on_view_change:
            self.on_view_change(mode)
    
    def set_view_mode(self, mode: str):
        """Set the active view mode and refresh the toggle buttons."""
        self.view_mode = mode
        self._sync_view_buttons()
    
    def _sync_view_buttons(self):
        """Highlight the button of the active view mode."""
        self.view_list_btn.configure(
            style="Accent.Toggle.TButton" if self.view_mode == "list" else "Toggle.TButton")
        self.view_grid_btn.configure(
            style="Accent.Toggle.TButton" if self.view_mode == "grid" else "Toggle.TButton")
    
    def refresh_categories(self):
        """Refresh category badges."""
        # Clear
        for widget in self.categories_frame.winfo_children():
            widget.destroy()
        
        # Get all unique categories
        all_cats = get_all_categories()
        if not all_cats:
            return
        
        # Render as badges, grouped by key
        for key in sorted(all_cats.keys()):
            # Key label on its own row - the badges below it get the full
            # 240px sidebar width instead of the leftovers next to the label.
            ttk.Label(self.categories_frame, text=f"{key}:",
                      style="Subtitle.TLabel").pack(anchor=tk.W, pady=(Spacing.s4, Spacing.s1))
            
            # Values badges container (wraps onto multiple rows when needed)
            values_frame = FlowFrame(self.categories_frame)
            values_frame.pack(fill=tk.X)
            
            for value in sorted(all_cats[key]):
                cat = f"{key}:{value}"
                # The key is already shown as the group label - the badge only
                # carries the value so it fits the 240px sidebar.
                chip = CategoryBadge(values_frame, cat, label=value,
                                    on_click=self._on_category_clicked)
                values_frame.add(chip)
    
    def _on_category_clicked(self, cat: str):
        if self.on_category_toggle:
            self.on_category_toggle(cat)
        self.refresh_filters()
    
    def refresh_filters(self):
        """Refresh active filters display."""
        self._rebuild_sections()

    def _rebuild_sections(self):
        """Rebuild the two sections below the search box.

        "Selected Items" sits above "Active Filters"; neither of them is shown
        when it has nothing to show (the selection section only when cards
        are checked). The frames are rebuilt instead of emptied: a frame whose
        children were destroyed keeps the height of its last content (Tk never
        shrinks a frame's requested size), which used to leave a gap between
        the search box and the category badges after the filters were cleared.
        """
        if self.selection_frame is not None and self.selection_frame.winfo_manager():
            self.selection_frame.destroy()
        self.selection_frame = None

        if self.filters_frame is not None and self.filters_frame.winfo_manager():
            self.filters_frame.destroy()
        self.filters_frame = None

        # Selected items (the bulk selection) - hidden while nothing is checked
        if self.selected_count:
            self.selection_frame = ttk.Frame(self.parent)
            self.selection_frame.pack(fill=tk.X, padx=Spacing.s4,
                                      before=self.categories_frame)

            header = ttk.Frame(self.selection_frame)
            header.pack(fill=tk.X, pady=(Spacing.s3, Spacing.s1))

            ttk.Label(header, text=t("sidebar_selected_items", count=self.selected_count),
                      style="Subtitle.TLabel").pack(side=tk.LEFT)
            # the sidebar is only 240px wide: the clear button needs a
            # compact padding, otherwise the header pushes it out of the
            # window
            ttk.Button(header, text=t("sidebar_clear_selection"), style="Ghost.TButton",
                       padding=(Spacing.s1, Spacing.s1),
                       command=self._on_clear_selection_clicked).pack(side=tk.RIGHT)

        # Active filters
        self.filters_frame = ttk.Frame(self.parent)
        self.filters_frame.pack(fill=tk.X, padx=Spacing.s4,
                                before=self.categories_frame)

        if not self.category_filter:
            return
        
        # Header
        ttk.Label(self.filters_frame, text=t("sidebar_active_filters"),
                style="Subtitle.TLabel").pack(anchor=tk.W, pady=(Spacing.s3, Spacing.s1))
        
        # Filter chips (wrap onto multiple rows when needed)
        chips_frame = FlowFrame(self.filters_frame)
        chips_frame.pack(fill=tk.X)
        
        for key, values in self.category_filter.items():
            for value in values:
                frame = ttk.Frame(chips_frame)
                
                fg_color, bg_color = category_colors(key)
                lbl = ttk.Label(frame, text=f"{key}:{value}",
                              foreground=fg_color,
                              background=bg_color,
                              font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                              padding=(Spacing.s2, Spacing.s1),
                              cursor="hand2")
                lbl.pack(side=tk.LEFT)
                lbl.bind("<Button-1>", lambda e, k=key, v=value: self._on_filter_removed(k, v))
                
                btn = ttk.Button(frame, text=get_icon("close"), style="Ghost.TButton",
                                width=2, command=lambda k=key, v=value: self._on_filter_removed(k, v))
                btn.pack(side=tk.LEFT)
                chips_frame.add(frame)
        
        # Clear all
        ttk.Button(self.filters_frame, text=t("sidebar_clear_all"),
                  style="Ghost.TButton",
                  command=self._on_clear_filters_clicked).pack(fill=tk.X, pady=Spacing.s3)
    
    def set_selected_count(self, count: int):
        """Show how many cards are checked (the bulk selection)."""
        count = max(0, int(count))
        if count == self.selected_count:
            return
        self.selected_count = count
        self._rebuild_sections()
    
    def _on_clear_selection_clicked(self):
        if self.on_clear_selection:
            self.on_clear_selection()
    
    def _on_filter_removed(self, key: str, value: str):
        if self.on_filter_remove:
            self.on_filter_remove(key, value)
        self.refresh_filters()
    
    def _on_clear_filters_clicked(self):
        if self.on_clear_filters:
            self.on_clear_filters()
    
    def set_filters(self, category_filter: dict):
        """Set filter state and refresh display."""
        self.category_filter = category_filter
        self.refresh_filters()
    
    def clear_search(self):
        """Clear search input."""
        self.search_entry.set_value("")
        self.search_query = ""
    
    def _update_stats(self):
        """Update stats display."""
        stats = get_stats()
        text = t("sidebar_stats",
                 projects=stats['total_projects'],
                 keys=stats['category_keys'],
                 values=stats['total_categories'])
        self.stats_label.configure(text=text)
    
    def focus_search(self):
        """Focus search entry."""
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)


# ==================== Category Badge Component ====================

class CategoryBadge(ttk.Label):
    """Clickable category badge for sidebar."""
    
    def __init__(self, parent, cat: str, on_click: Callable[[str], None] = None,
                 label: Optional[str] = None, **kwargs):
        super().__init__(parent, **kwargs)
        self.cat = cat
        self.on_click = on_click
        
        key = cat.split(':', 1)[0] if ':' in cat else cat
        fg_color, bg_color = category_colors(key)
        
        self.configure(
            text=cat if label is None else label,
            foreground=fg_color,
            background=bg_color,
            font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
            padding=(Spacing.s2, Spacing.s1),
            cursor="hand2" if on_click else ""
        )
        
        if on_click:
            self.bind("<Button-1>", lambda e: on_click(cat))
            ToolTip(self, t("action_filter_by", category=cat))
    
    def set_active(self, active: bool):
        """Set badge active/inactive state."""
        if active:
            self.configure(relief="solid", borderwidth=1)
        else:
            self.configure(relief="flat", borderwidth=0)