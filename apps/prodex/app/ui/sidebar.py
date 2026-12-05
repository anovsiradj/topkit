"""Prodex Sidebar - Search + Category badges."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from config import CONFIG
from app.db import (
    get_all_categories, get_category_keys, get_category_values, get_stats
)
from app.i18n import t
from app.ui.theme import get_colors, get_icon, Spacing, Typography
from app.ui.color import category_colors
from app.ui.components import SearchEntry, ToolTip


class Sidebar:
    """Sidebar with search and category filters."""
    
    def __init__(self, parent, on_search_change: Callable[[str], None] = None,
                 on_category_toggle: Callable[[str], None] = None,
                 on_filter_remove: Callable[[str, str], None] = None,
                 on_clear_filters: Callable[[], None] = None):
        self.parent = parent
        self.on_search_change = on_search_change
        self.on_category_toggle = on_category_toggle
        self.on_filter_remove = on_filter_remove
        self.on_clear_filters = on_clear_filters
        
        # Filter state
        self.search_query = ""
        self.category_filter: dict = {}  # key -> list of values
        
        # Colors
        self.colors = get_colors()
        
        # Build UI
        self._build()
    
    def _build(self):
        """Build sidebar UI."""
        # Search box (no header)
        self.search_entry = SearchEntry(
            self.parent,
            placeholder=t("search_placeholder"),
            on_change=self._on_search_changed
        )
        self.search_entry.pack(fill=tk.X, padx=Spacing.md, pady=Spacing.md)
        
        # Active filters section
        self.filters_frame = ttk.Frame(self.parent)
        self.filters_frame.pack(fill=tk.X, padx=Spacing.md)
        
        # Categories section (badges)
        self.categories_frame = ttk.Frame(self.parent)
        self.categories_frame.pack(fill=tk.BOTH, expand=True, padx=Spacing.md, pady=Spacing.sm)
        
        # Stats footer
        ttk.Separator(self.parent).pack(fill=tk.X, padx=Spacing.md, pady=Spacing.sm)
        self.stats_label = ttk.Label(self.parent, text="", style="Caption.TLabel")
        self.stats_label.pack(fill=tk.X, padx=Spacing.md, pady=(0, Spacing.md))
        
        # Initial render
        self.refresh_categories()
        self._update_stats()
    
    def _on_search_changed(self, query: str):
        self.search_query = query
        if self.on_search_change:
            self.on_search_change(query)
    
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
            # Key row
            key_frame = ttk.Frame(self.categories_frame)
            key_frame.pack(fill=tk.X, pady=(Spacing.sm, 0))
            
            # Key label
            ttk.Label(key_frame, text=f"{key}:", style="Subtitle.TLabel").pack(side=tk.LEFT)
            
            # Values badges container
            values_frame = ttk.Frame(key_frame)
            values_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
            
            for value in sorted(all_cats[key]):
                cat = f"{key}:{value}"
                chip = CategoryBadge(values_frame, cat,
                                    on_click=self._on_category_clicked)
                chip.pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)
    
    def _on_category_clicked(self, cat: str):
        if self.on_category_toggle:
            self.on_category_toggle(cat)
        self.refresh_filters()
    
    def refresh_filters(self):
        """Refresh active filters display."""
        for widget in self.filters_frame.winfo_children():
            widget.destroy()
        
        if not self.category_filter:
            return
        
        # Header
        ttk.Label(self.filters_frame, text=t("sidebar_active_filters"),
                style="Subtitle.TLabel").pack(anchor=tk.W, pady=(Spacing.sm, Spacing.xs))
        
        # Filter chips
        chips_frame = ttk.Frame(self.filters_frame)
        chips_frame.pack(fill=tk.X)
        
        for key, values in self.category_filter.items():
            for value in values:
                frame = ttk.Frame(chips_frame)
                frame.pack(side=tk.LEFT, padx=Spacing.xs, pady=Spacing.xs)
                
                fg_color, bg_color = category_colors(key)
                lbl = ttk.Label(frame, text=f"{key}:{value}",
                              foreground=fg_color,
                              background=bg_color,
                              font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
                              padding=(Spacing.sm, Spacing.xs),
                              cursor="hand2")
                lbl.pack(side=tk.LEFT)
                lbl.bind("<Button-1>", lambda e, k=key, v=value: self._on_filter_removed(k, v))
                
                btn = ttk.Button(frame, text=get_icon("close"), style="Ghost.TButton",
                                width=2, command=lambda k=key, v=value: self._on_filter_removed(k, v))
                btn.pack(side=tk.LEFT)
        
        # Clear all
        ttk.Button(self.filters_frame, text=t("sidebar_clear_all"),
                  style="Ghost.TButton",
                  command=self._on_clear_filters_clicked).pack(fill=tk.X, pady=Spacing.sm)
    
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
    
    def __init__(self, parent, cat: str, on_click: Callable[[str], None] = None, **kwargs):
        super().__init__(parent, **kwargs)
        self.cat = cat
        self.on_click = on_click
        
        key = cat.split(':', 1)[0] if ':' in cat else cat
        fg_color, bg_color = category_colors(key)
        
        self.configure(
            text=cat,
            foreground=fg_color,
            background=bg_color,
            font=(Typography.get_font_family(), Typography.get_sizes()["caption"], "bold"),
            padding=(Spacing.sm, Spacing.xs),
            cursor="hand2" if on_click else ""
        )
        
        if on_click:
            self.bind("<Button-1>", lambda e: on_click(cat))
            ToolTip(self, f"Click to filter by {cat}")
    
    def set_active(self, active: bool):
        """Set badge active/inactive state."""
        if active:
            self.configure(relief="solid", borderwidth=1)
        else:
            self.configure(relief="flat", borderwidth=0)