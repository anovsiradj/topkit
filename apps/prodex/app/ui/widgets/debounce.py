"""Debouncer - run a callback once, after the input settles.

Every text input in the app reports its value through a debouncer: the
suggestion popup of the category input and the project search both trigger
work per keystroke (a popup rebuild, a database query + a rebuild of every
card), so only the last value of a burst is delivered.
"""

from __future__ import annotations
import tkinter as tk
from typing import Callable


class Debouncer:
    """Debounce a callback on a widget.

    ``schedule()`` restarts the timer on every call, so the callback runs
    once, ``delay_ms`` after the last call.
    """

    def __init__(self, widget: tk.Misc, callback: Callable, delay_ms: int = 250):
        self.widget = widget
        self.callback = callback
        self.delay_ms = delay_ms
        self._timer = None

    def schedule(self, *args):
        """Deliver the callback once, after the delay."""
        self.cancel()
        self._timer = self.widget.after(self.delay_ms, self._fire, args)

    def _fire(self, args):
        self._timer = None
        self.callback(*args)

    def cancel(self):
        """Drop the pending delivery."""
        if self._timer is not None:
            try:
                self.widget.after_cancel(self._timer)
            except tk.TclError:
                pass
            self._timer = None
