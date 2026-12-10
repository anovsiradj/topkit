"""ContextMenu - the right-click popup menu."""

from __future__ import annotations
import tkinter as tk

from app.ui.theme import get_colors


class ContextMenu(tk.Menu):
    """Right-click context menu."""
    def __init__(self, parent, items: list[dict]):
        super().__init__(parent, tearoff=0)
        colors = get_colors()
        self.configure(
            bg=colors["bg_secondary"],
            fg=colors["text_primary"],
            activebackground=colors["bg_hover"],
            activeforeground=colors["text_primary"],
            borderwidth=1,
            relief="solid"
        )

        for item in items:
            if item.get("separator"):
                self.add_separator()
            else:
                self.add_command(
                    label=item["label"],
                    command=item.get("command"),
                    accelerator=item.get("accelerator", "")
                )

    def show(self, x: int, y: int):
        """Post the menu at (x, y).

        ``tk_popup`` installs a **global grab** on the menu, so every click is
        delivered to the menu and Tk's ``bind Menu <Button>`` / ``<ButtonRelease>``
        handlers can unpost it. That grab must be kept: releasing it here (which
        this method used to do) makes the popup undismissable - a click anywhere
        else goes to the window under the pointer, the menu never receives it,
        and the popup stays on screen (only Escape still closes it).
        """
        self.tk_popup(x, y)
