"""Prodex Mainbar - Bootstrap 6 project cards.

The mainbar renders project cards only; the view toggle lives in the sidebar.

Bootstrap concepts used here:
- Grid view  -> ``.row.row-cols-N.g-4``: N equal-width columns per row, cards
  fill their column (``.h-100``) so every card in a row has the same height.
- List view  -> ``.card.card-row``: a horizontal card made of a leading element,
  a body (title / subtitle / badges) and an action group.
"""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, Literal

from app.db import Project
from app.i18n import t
from app.ui.theme import get_colors, get_icon, Spacing, Typography
from app.ui.widgets import (CategoryChip, EllipsisLabel, FlowFrame,
                             ToolTip, WrapEllipsisLabel)
from app.ui.widgets import EmptyState as _SharedEmptyState


# ==================== Card Component ====================

# Grid cards keep this height:width ratio (height = 3, width = 4 -> 0.75).
# Unlike CSS, Tk has no aspect ratio box, so the cell height is recomputed
# from its allocated width on every resize.
GRID_ASPECT_RATIO = 3 / 4

# How many lines of description a card shows before '...' (the tooltip has it all)
DESCRIPTION_MAX_LINES = 3


def keep_aspect_ratio(container: tk.Widget, ratio: float):
    """Keep a grid cell at ``width * ratio`` (height = 3, width = 4).

    The ratio is the **minimum** height, not a hard cap: a cell whose content
    needs more room (a project with many category chips) grows, so nothing is
    ever clipped or hidden. Tk has no aspect-ratio box, so the height is
    recomputed from the allocated width (or the content request, whichever is
    larger) on every ``<Configure>``, and ``pack_propagate(False)`` keeps the
    child's request from winning over the height we set.
    """
    container.pack_propagate(False)

    def apply(event=None):
        width = event.width if event else container.winfo_width()
        if width <= 1:
            return
        ideal = int(round(width * ratio))
        needed = max((child.winfo_reqheight()
                      for child in container.winfo_children()), default=0)
        height = max(ideal, needed)
        if container.winfo_height() != height:
            container.configure(height=height)

    container.bind("<Configure>", apply)
    return apply

class Card(ttk.Frame):
    """Bootstrap-style card component.

    layout="column" (grid view)::

        +---------------------------+
        | Title                     |
        | Path                      |
        | [badge][badge]            |
        |                [open][..] |
        +---------------------------+

    layout="row" (list view, Bootstrap ``.card-row``)::

        +----+---------------------+----------+
        | [] | Title               | [open][..]|
        |    | Path                |          |
        |    | [badge][badge]      |          |
        +----+---------------------+----------+
    """

    def __init__(self, parent, project: Project,
                 layout: Literal["column", "row"] = "column",
                 on_click: Callable[[Project], None] = None,
                 on_context_menu: Callable[[Project, int, int], None] = None,
                 on_open: Callable[[Project], None] = None,
                 on_check: Callable[[Project, bool], None] = None,
                 **kwargs):
        super().__init__(parent, style="Card.TFrame",
                         padding=(Spacing.s5, Spacing.s4), **kwargs)
        self.project = project
        self.layout = layout
        self._selected = False
        self._checked = False
        self._hovered = False
        self._action_buttons: list[ttk.Button] = []
        self.on_click = on_click
        self.on_context_menu = on_context_menu
        self.on_open = on_open
        self.on_check = on_check

        self.configure(cursor="hand2")

        if layout == "row":
            self._build_row()
        else:
            self._build_column()

        self._bind_events()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    # ==================== Layout ====================

    def _build_column(self):
        """Vertical card body (Bootstrap ``.card-body``)."""
        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True)

        self._build_title(body)
        self._build_subtitle(body)
        self._build_description(body)
        self._build_badges(body)

        # Bootstrap card footer: actions on the trailing edge
        actions = ttk.Frame(self)
        actions.pack(fill=tk.X, pady=(Spacing.s3, 0))
        self._build_actions(actions)

    def _build_row(self):
        """Horizontal card (Bootstrap ``.card-row``): lead | body | actions."""
        lead = ttk.Frame(self)
        lead.pack(side=tk.LEFT, fill=tk.Y, padx=(0, Spacing.s4))
        ttk.Label(lead, text=get_icon("folder"),
                  style="CardIcon.TLabel").pack(side=tk.LEFT)

        body = ttk.Frame(self)
        body.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_title(body)
        self._build_subtitle(body)
        self._build_description(body)
        self._build_badges(body)

        actions = ttk.Frame(self)
        actions.pack(side=tk.RIGHT, fill=tk.Y, padx=(Spacing.s4, 0))
        self._build_actions(actions)

    def _build_title(self, parent):
        """Card title (+ pin indicator)."""
        header = ttk.Frame(parent)
        header.pack(fill=tk.X)

        if self.project.is_pinned:
            pin = ttk.Label(header, text=get_icon("pin"),
                            foreground=get_colors()["accent"],
                            font=(Typography.get_font_family(), 12))
            pin.pack(side=tk.LEFT, padx=(0, Spacing.s1))

        self.title_lbl = EllipsisLabel(header, text=self.project.name,
                                       style="CardTitle.TLabel")
        self.title_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

    def _build_subtitle(self, parent):
        """Card subtitle - the project path."""
        self.path_lbl = EllipsisLabel(parent, text=self.project.display_path,
                                      style="CardSubtitle.TLabel")
        # a subtitle reduces the gap above it (Bootstrap .card-subtitle)
        self.path_lbl.pack(fill=tk.X, pady=(Spacing.s1, 0))

    def _build_description(self, parent):
        """Card text - the description. Wrapped, clamped, always readable."""
        text = (self.project.description or "").strip()
        if not text:
            return
        label = WrapEllipsisLabel(parent, text=text, max_lines=DESCRIPTION_MAX_LINES)
        label.pack(fill=tk.X, pady=(Spacing.s2, 0))
        return label

    def _build_badges(self, parent):
        """Category badges (Bootstrap badge row).

        Every category of the project is shown - no cap and no "+N" label:
        they wrap onto a new row whenever they run out of width. In the grid
        the cell grows with them (the 3:4 ratio is the minimum height), so a
        project with many categories is never clipped.
        """
        if not self.project.categories:
            return
        cats_frame = FlowFrame(parent)
        cats_frame.pack(fill=tk.X, pady=(Spacing.s2, 0))

        for cat in self.project.categories:
            cats_frame.add(CategoryChip(cats_frame, cat))

    def _build_actions(self, parent):
        """Card action buttons: [checkbox][open][..].

        The checkbox is the selection control for bulk operations (it sits
        left of the editor button); the card body itself only focuses the
        project.
        """
        self._check_var = tk.BooleanVar(value=False)
        check = ttk.Checkbutton(parent, variable=self._check_var,
                                onvalue=True, offvalue=False,
                                style="Card.TCheckbutton",
                                command=self._on_check_toggled)
        check.pack(side=tk.LEFT, padx=(0, Spacing.s2))
        ToolTip(check, t("action_select_project"))
        self._check_button = check

        open_btn = ttk.Button(parent, text=get_icon("external_link"),
                              style="Card.TGhost.TButton", width=3,
                              command=self._on_open_clicked)
        open_btn.pack(side=tk.LEFT, padx=Spacing.s2)
        ToolTip(open_btn, t("action_open"))
        self._action_buttons.append(open_btn)

        more_btn = ttk.Button(parent, text=get_icon("more"),
                              style="Card.TGhost.TButton", width=3,
                              command=self._on_more_clicked)
        more_btn.pack(side=tk.LEFT, padx=Spacing.s2)
        ToolTip(more_btn, t("action_more"))
        self._action_buttons.append(more_btn)

    # ==================== Callbacks ====================

    def _on_open_clicked(self):
        if self.on_open:
            self.on_open(self.project)

    def _on_check_toggled(self):
        """The checkbox is the selection control for bulk operations."""
        if self.on_check:
            self.on_check(self.project, self._check_var.get())

    def _on_more_clicked(self):
        if self.on_context_menu:
            btn = self._action_buttons[-1]
            self.on_context_menu(self.project, btn.winfo_rootx(),
                                 btn.winfo_rooty() + btn.winfo_height())

    def _bind_events(self):
        """Bind activation on the card body and the context menu."""
        for widget in [self, self.title_lbl, self.path_lbl]:
            if self.on_click:
                widget.bind("<Button-1>", lambda e, p=self.project: self.on_click(p))
            if self.on_context_menu:
                widget.bind("<Button-3>",
                            lambda e, p=self.project: self.on_context_menu(
                                p, e.x_root, e.y_root))

    # ==================== State ====================

    def _on_enter(self, event=None):
        self._hovered = True
        self._apply_state()

    def _on_leave(self, event=None):
        self._hovered = False
        self._apply_state()

    def _apply_state(self):
        """Apply the card state.

        A checked card (bulk selection) and the focused card (the one the
        menu / keyboard act on) share the "selected" look - that is the
        checked indicator on the card itself. Hover only applies to a card
        that is neither checked nor focused.
        """
        if self._selected or self._checked:
            prefix = "CardSelected"
        elif self._hovered:
            prefix = "CardHover"
        else:
            prefix = "Card"

        self.configure(style=f"{prefix}.TFrame")
        for btn in self._action_buttons:
            btn.configure(style=f"{prefix}.TGhost.TButton")
        self._check_button.configure(style=f"{prefix}.TCheckbutton")

    def set_selected(self, selected: bool):
        """Highlight the card (the focused card the menu/keyboard act on)."""
        self._selected = selected
        self._apply_state()

    def set_checked(self, checked: bool):
        """Mirror the bulk-selection checkbox."""
        self._checked = checked
        self._check_var.set(checked)
        self._apply_state()


# ==================== Mainbar Class ====================

class Mainbar:
    """Main content area rendering project cards (list / grid view)."""

    def __init__(self, parent,
                 on_project_click: Callable[[Project], None] = None,
                 on_project_context_menu: Callable[[Project, int, int], None] = None,
                 on_project_open: Callable[[Project], None] = None,
                 on_selection_change: Callable[[list[Project]], None] = None,
                 on_view_change: Callable[[str], None] = None,
                 view_mode: Literal["list", "grid"] = "list",
                 grid_columns: int = 3):
        self.parent = parent
        self.on_project_click = on_project_click
        self.on_project_context_menu = on_project_context_menu
        self.on_project_open = on_project_open
        self.on_selection_change = on_selection_change
        self.on_view_change = on_view_change

        self.projects: list[Project] = []
        # Bulk selection: the ids of the cards whose checkbox is ticked.
        self.selected_projects: set[int] = set()
        # The focused card - the one the menu / keyboard shortcuts act on.
        self.focused_project: Optional[Project] = None
        self.view_mode: Literal["list", "grid"] = view_mode
        self.grid_columns: int = grid_columns

        # Build UI
        self._build()

    @property
    def selected_project(self) -> Optional[Project]:
        """The focused project (the card the menu/keyboard act on)."""
        return self.focused_project

    @selected_project.setter
    def selected_project(self, project: Optional[Project]):
        self.focused_project = project
        self._update_highlight()

    def _build(self):
        """Build mainbar UI (cards only - no toolbar)."""
        # Content container (canvas for scrolling)
        self.list_container = ttk.Frame(self.parent)
        self.list_container.pack(fill=tk.BOTH, expand=True,
                                 padx=Spacing.s4, pady=Spacing.s4)

        self.canvas = tk.Canvas(self.list_container, highlightthickness=0,
                                bg=get_colors()["bg_primary"])
        self.scrollbar = ttk.Scrollbar(self.list_container, orient=tk.VERTICAL,
                                       command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)

        self._window_id = self.canvas.create_window((0, 0), window=self.inner,
                                                    anchor=tk.NW)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        # The scrollable frame must follow the canvas width. Without this the
        # inner frame keeps its natural (too narrow) width, so every card
        # collapses to its content width and the grid/list views look alike.
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.inner.bind("<Configure>", self._on_inner_configure)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.canvas.bind("<Destroy>", self._on_canvas_destroy)
        # Wheel scrolling must not depend on <Enter>: the pointer that sits on a
        # card is over a child window of the canvas, so the canvas never sees
        # <Enter> and the wheel stayed dead until the scrollbar was touched.
        # The binding is installed once (the 'all' tag) and _on_scroll() checks
        # where the pointer actually is.
        self.canvas.bind_all("<MouseWheel>", self._on_scroll)
        self.canvas.bind_all("<Button-4>", self._on_scroll)
        self.canvas.bind_all("<Button-5>", self._on_scroll)
        self._wheel_binding = "all"

        # Empty state
        self.empty_state = EmptyState(self.inner)
        self.empty_state.pack(fill=tk.BOTH, expand=True)

    def _on_canvas_configure(self, event):
        """Keep the scrollable frame as wide as the canvas."""
        self.canvas.itemconfigure(self._window_id, width=event.width)
        # the new width changes the row heights (the 3:4 ratio), so the
        # content height changes with it
        self._sync_canvas()

    def _on_inner_configure(self, event):
        """Update the scroll region when the content changes size."""
        self._sync_canvas()

    def _sync_canvas(self):
        """Match the scrollable frame with the content.

        Tk does **not** shrink a canvas window item when its content gets
        shorter, so the old size (and with it the scrollregion) would stay -
        and a stale scroll offset would leave the cards outside the
        viewport: the mainbar looked empty after a search.
        """
        self.inner.update_idletasks()
        height = self.inner.winfo_reqheight()
        # the offset is in pixels - read it before the scrollregion changes
        offset = self.canvas.canvasy(0)
        if self.projects:
            # the height of the window item is automatic again, so Tk
            # follows the content
            self.canvas.itemconfigure(self._window_id, height=0)
        else:
            # the empty state fills the viewport (it is centered in it)
            height = self.canvas.winfo_height()
            self.canvas.itemconfigure(self._window_id, height=height)
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(),
                                            height))
        # the offset has to fit the new content
        offset = min(offset, max(0, height - self.canvas.winfo_height()))
        self.canvas.yview_moveto(offset / height if height else 0.0)

    def _get_colors(self):
        return get_colors()

    # ==================== View state ====================

    def set_view_mode(self, mode: Literal["list", "grid"]):
        """Set view mode and refresh."""
        self.view_mode = mode
        # Notify app so it survives UI rebuilds (e.g. language switch)
        if self.on_view_change:
            self.on_view_change(mode)
        self.refresh()

    def set_grid_columns(self, columns: int):
        """Set the number of grid columns and refresh."""
        self.grid_columns = max(1, int(columns))
        self.refresh()

    # ==================== Rendering ====================

    def refresh(self, projects: list[Project] = None):
        """Refresh project display."""
        if projects is not None:
            self.projects = projects

        # Keep canvas bg in sync with current theme (canvas bg is not a ttk
        # style, so it must be updated manually on theme change)
        self.canvas.configure(bg=get_colors()["bg_primary"])

        # Clear existing (keep empty_state)
        for widget in self.inner.winfo_children():
            if widget is not self.empty_state:
                widget.destroy()

        if not self.projects:
            self.empty_state.pack(fill=tk.BOTH, expand=True)
            self._sync_canvas()
            return

        self.empty_state.pack_forget()

        if self.view_mode == "grid":
            self._render_grid()
        else:
            self._render_list()

        # The cards were rebuilt: the scrollable frame has to follow the new
        # content, otherwise a stale scrollregion (or a stale scroll offset)
        # leaves the cards outside the viewport.
        self._sync_canvas()

        # Cards are recreated on every refresh, so the focus highlight and the
        # checkbox state have to be re-applied or the app keeps a focused
        # project that is not visible (and keyboard shortcuts act on it
        # invisibly).
        self._update_highlight()

    def _render_list(self):
        """Render full-width card rows (Bootstrap ``.card-row``)."""
        for project in self.projects:
            card = Card(self.inner, project, layout="row",
                        on_click=self._on_project_clicked,
                        on_context_menu=self._on_project_context_menu,
                        on_open=self._on_project_opened,
                        on_check=self._on_project_checked)
            card.pack(fill=tk.X, pady=(0, Spacing.s4))

    def _render_grid(self):
        """Render cards in a Bootstrap grid (``.row.row-cols-N``).

        The grid manager is used for the columns so every column is exactly
        the same width, even in a partially filled last row. Cards fill their
        column (Bootstrap ``.h-100``) so a row's cards share one height, and
        each column is kept at the 3:4 (height:width) aspect ratio.
        """
        cols = max(1, self.grid_columns)

        for i in range(0, len(self.projects), cols):
            row = ttk.Frame(self.inner)
            row.pack(fill=tk.X, pady=(0, Spacing.s4))
            row.grid_rowconfigure(0, weight=1)

            for j in range(cols):
                row.grid_columnconfigure(j, weight=1, uniform="gridcol")
                column = ttk.Frame(row)
                # "new": the cell keeps the height the aspect ratio gave
                # it. With "nsew" the row would stretch every cell to the
                # tallest one and the narrower ones would lose the ratio.
                #
                # The gutters are the Bootstrap `.g-4` gap (12px): half of it
                # on every side of the cell, so the space between two cards
                # is exactly one gutter and the row has no edge padding
                # (Bootstrap 6 rows use a native CSS gap).
                column.grid(column=j, row=0, sticky="new",
                            padx=(0 if j == 0 else Spacing.s2,
                                  0 if j == cols - 1 else Spacing.s2))

                idx = i + j
                if idx >= len(self.projects):
                    # an empty cell still reserves its column (grid alignment)
                    keep_aspect_ratio(column, GRID_ASPECT_RATIO)
                    continue

                card = Card(column, self.projects[idx], layout="column",
                            on_click=self._on_project_clicked,
                            on_context_menu=self._on_project_context_menu,
                            on_open=self._on_project_opened,
                            on_check=self._on_project_checked)
                # place (not pack) so the card is exactly as tall as the cell:
                # pack would let the content overflow its fixed height.
                card.place(relx=0, rely=0, relwidth=1, relheight=1)
                apply_ratio = keep_aspect_ratio(column, GRID_ASPECT_RATIO)
                # the card is placed to fill the cell, so the cell has to be
                # re-measured when the card re-wraps its content (a narrower
                # column needs more chip rows) - that is a Configure on the
                # card, not on the cell.
                card.bind("<Configure>", apply_ratio)

    # ==================== Events ====================

    def _on_project_clicked(self, project: Project):
        """Clicking the card body focuses the project.

        It does NOT open the editor: the double-click binding was removed and
        opening stays on the explicit "open in editor" button (or the menu /
        shortcut). The checkbox is the selection control for bulk operations.
        """
        self.focus_project(project)

    def _on_project_checked(self, project: Project, checked: bool):
        """The card checkbox toggles the project in the bulk selection."""
        if checked:
            self.selected_projects.add(project.id)
        else:
            self.selected_projects.discard(project.id)
        self._update_highlight()
        self._notify_selection_changed()

    def _notify_selection_changed(self):
        """Tell the app what is checked now (for menus / status)."""
        if not self.on_selection_change:
            return
        self.on_selection_change(self.get_selected_projects())

    def _on_project_opened(self, project: Project):
        if self.on_project_open:
            self.on_project_open(project)

    def _on_project_context_menu(self, project: Project, x: int, y: int):
        if self.on_project_context_menu:
            self.on_project_context_menu(project, x, y)

    def _on_canvas_destroy(self, event):
        # The canvas is destroyed on every UI rebuild - drop the global wheel
        # binding too, otherwise it keeps a reference to the dead mainbar.
        self._unbind_wheel()

    def _unbind_wheel(self):
        if getattr(self, "_wheel_binding", None):
            # unbind_all() takes no funcid (see Python docs), so the whole
            # 'all' tag binding for this sequence is dropped.
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")
            self._wheel_binding = None

    def _over_mainbar(self, event) -> bool:
        """Is the pointer inside this mainbar's scrolling area?

        A pointer event carries the root coordinates, so the widget under the
        pointer is asked directly. When they are missing (or 0), fall back to
        the current pointer position instead of silently ignoring the wheel.
        """
        x_root = getattr(event, "x_root", None)
        y_root = getattr(event, "y_root", None)
        if not x_root or not y_root:
            x_root, y_root = self.canvas.winfo_pointerxy()
        try:
            node = self.canvas.winfo_containing(x_root, y_root)
        except (KeyError, tk.TclError):
            # The pointer is over a native widget (a menu) that has no Python
            # wrapper, so tkinter cannot resolve its path. It is not the
            # mainbar - the wheel event is simply ignored there.
            return False
        while node is not None:
            if node in (self.canvas, self.scrollbar, self.inner,
                        self.list_container):
                return True
            node = getattr(node, "master", None)
        return False

    def _on_scroll(self, event):
        # global binding: ignore the wheel while the pointer is elsewhere
        # (sidebar, dialog, ...)
        if not self._over_mainbar(event):
            return
        # Handle both MouseWheel (Windows/macOS) and Button-4/5 (Linux)
        if hasattr(event, 'delta') and event.delta:
            # MouseWheel event (Windows/macOS): delta is multiples of 120
            scroll_amount = int(-1 * (event.delta / 120))
        elif hasattr(event, 'num') and event.num in (4, 5):
            # Button-4 (scroll up) / Button-5 (scroll down) on Linux
            scroll_amount = -1 if event.num == 4 else 1
        else:
            return
        self.canvas.yview_scroll(scroll_amount, "units")

    def _update_highlight(self):
        """Update the card visuals: focus highlight + checkbox state."""
        for widget in self._all_cards():
            widget.set_selected(widget.project.id == self.focused_id)
            widget.set_checked(widget.project.id in self.selected_projects)

    @property
    def focused_id(self) -> Optional[int]:
        return self.focused_project.id if self.focused_project else None

    def focus_project(self, project: Optional[Project]):
        """Focus a project (the card the menu / keyboard act on)."""
        self.focused_project = project
        self._update_highlight()
        if self.on_project_click and project:
            self.on_project_click(project)

    def clear_selection(self):
        """Clear the focus and the bulk selection."""
        self.focused_project = None
        self.selected_projects.clear()
        self._update_highlight()
        self._notify_selection_changed()

    def get_selected_projects(self) -> list[Project]:
        """Get list of selected projects."""
        return [p for p in self.projects if p.id in self.selected_projects]

    def get_selected_count(self) -> int:
        """Get number of selected projects."""
        return len(self.selected_projects)

    def _all_cards(self):
        """Iterate all Card widgets in inner (grid cards are nested 2 levels)."""
        for child in self.inner.winfo_children():
            if isinstance(child, Card):
                yield child
            else:
                yield from self._find_cards(child)

    @staticmethod
    def _find_cards(widget):
        """Recursively collect Card widgets below the given widget."""
        for sub in widget.winfo_children():
            if isinstance(sub, Card):
                yield sub
            else:
                yield from Mainbar._find_cards(sub)


# ==================== Empty State ====================

class EmptyState(_SharedEmptyState):
    """The mainbar's empty state - the shared widget with the default
    "no projects" content (kept importable from ``app.ui.mainbar``)."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, icon="folder",
                         title=t("content_no_projects"),
                         message=t("content_no_projects_msg"), **kwargs)
