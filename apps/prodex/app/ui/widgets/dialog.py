"""BaseDialog - the modal dialog shell every project dialog builds on."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk

from app.ui.theme import Spacing, get_colors


class BaseDialog(tk.Toplevel):
    """Base modal dialog.

    The body is scrollable and the footer (the buttons) is pinned: the
    content can be taller than the screen - a project with many category
    chips grows the dialog - and the buttons have to stay reachable.
    """

    def __init__(self, parent, title: str, width: int = 480, height: int = 360):
        super().__init__(parent)
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        self.geometry(f"+{x}+{y}")

        self.result = None

        # The footer holds the buttons. It is packed before the body, so it
        # stays at the bottom while the body scrolls.
        self.footer = ttk.Frame(self,
                                padding=(Spacing.s5, 0, Spacing.s5, Spacing.s5))
        self.footer.pack(side=tk.BOTTOM, fill=tk.X)

        # The body: the content lives in a scrollable canvas
        self.canvas = tk.Canvas(self, highlightthickness=0,
                                bg=get_colors()["bg_primary"])
        self.scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL,
                                       command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.main = ttk.Frame(self.canvas, padding=Spacing.s5)
        # The height of the window item is NOT pinned on purpose: Tk follows
        # the requested size of the content. A pinned height squeezes the
        # content (the chips would collapse into nothing) and a stale height
        # would cut the content off.
        self._body_item = self.canvas.create_window((0, 0), window=self.main,
                                                    anchor=tk.NW)
        self.canvas.bind("<Configure>", self._on_body_configure)
        self.main.bind("<Configure>", self._on_main_configure)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", self._on_wheel)
        self.canvas.bind("<Button-5>", self._on_wheel)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # The content decides how tall the dialog is: the spacing between the
        # fields belongs to the content, so a fixed height would cut the
        # buttons off. The dialog grows when the content asks for more - but
        # never taller than the screen (the body scrolls then).
        self.after_idle(self._fit_to_content)

        # Bind Escape
        self.bind("<Escape>", lambda e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)

    # ==================== Layout ====================

    def _on_body_configure(self, event):
        """The body follows the canvas width."""
        self.canvas.itemconfigure(self._body_item, width=event.width)

    def _on_main_configure(self, event):
        """The scroll region follows the content."""
        # The canvas resized the window item with the content - the item is
        # the visible part of the content, the scroll region is its size.
        self.canvas.configure(scrollregion=(0, 0, event.width, event.height))
        self._update_scrollbar(event.height, self._viewport())

    def _on_wheel(self, event):
        """Scroll the body with the mouse wheel."""
        if hasattr(event, "delta") and event.delta:
            amount = int(-1 * (event.delta / 120))
        elif getattr(event, "num", None) in (4, 5):
            amount = -1 if event.num == 4 else 1
        else:
            return
        self.canvas.yview_scroll(amount, "units")

    def _viewport(self) -> int:
        """The height of the visible body."""
        return self.canvas.winfo_height()

    def _fit_to_content(self):
        """Fit the dialog to its content - but never taller than the screen."""
        # The idle callback can run before the geometry manager has measured
        # the content, so the layout is flushed first. A full update is
        # needed: the height of the chip rows is only known when their
        # <Configure> event was delivered.
        width = self.winfo_width()
        needed = 0
        # The resize can change the content (the scrollbar takes width from
        # the body, so the chips wrap differently), so the fit is repeated
        # until the size settles.
        for _ in range(3):
            self.update()
            content = self.main.winfo_reqheight()
            # the title bar, the border and the footer (the buttons)
            chrome = 45 + self.footer.winfo_reqheight()
            height = min(content + chrome, self._max_height())
            if height == needed:
                break
            needed = height
            parent = self.master
            x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - needed) // 2
            # the sign is part of the offset ("+10-20"), a negative offset
            # would be a broken geometry string
            self.geometry(f"{width}x{needed}{x:+d}{y:+d}")
        self.update()
        # a content that does not fit scrolls instead of growing the dialog
        self._update_scrollbar(self.main.winfo_reqheight(), self._viewport())

    def _max_height(self) -> int:
        """The dialog never grows taller than the screen."""
        return self.winfo_screenheight() - 60

    def _update_scrollbar(self, content: int, viewport: int):
        """Show the scrollbar only when the content does not fit."""
        if content > viewport:
            self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        else:
            self.scrollbar.pack_forget()

    def ok(self):
        self.grab_release()
        self.destroy()

    def cancel(self):
        self.result = None
        self.grab_release()
        self.destroy()
