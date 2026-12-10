"""Labels that fit their text: one-line ellipsis and wrapped/clamped ellipsis."""

from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont

from app.ui.widgets.tooltip import ToolTip


class EllipsisLabel(ttk.Label):
    """One-line label: '...' when the text does not fit its width.

    A card does not know its final width when it is built (a full-width list
    card vs. a narrow grid column), so the text is re-fitted on every
    ``<Configure>``. The full text is always exposed as a tooltip - HTML
    ``title`` semantics - so hovering a truncated line shows everything.
    """

    ELLIPSIS = "..."

    def __init__(self, parent, text: str = "", **kwargs):
        self.full_text = text
        super().__init__(parent, text=text, **kwargs)
        self._font = tkfont.Font(self, font=self.cget("font") or "TkDefaultFont")
        self.bind("<Configure>", self._on_configure)
        self.tip = ToolTip(self, text)

    def _fit_one_line(self, text: str, width: int) -> str:
        if self._font.measure(text) <= width:
            return text
        room = width - self._font.measure(self.ELLIPSIS)
        cut = len(text)
        while cut > 0 and self._font.measure(text[:cut]) > room:
            cut -= 1
        return text[:cut].rstrip() + self.ELLIPSIS

    def _on_configure(self, event):
        if event.width <= 1:
            return
        fitted = self._fit_one_line(self.full_text, event.width)
        if self.cget("text") != fitted:
            self.configure(text=fitted)


class WrapEllipsisLabel(ttk.Label):
    """Multi-line label: wraps, then clamps to ``max_lines`` with '...'.

    Same hover-``title`` behaviour as :class:`EllipsisLabel`.
    """

    ELLIPSIS = "..."

    def __init__(self, parent, text: str = "", max_lines: int = 3, **kwargs):
        self.full_text = text
        self.max_lines = max(1, max_lines)
        kwargs.setdefault("justify", tk.LEFT)
        super().__init__(parent, text=text, **kwargs)
        self._font = tkfont.Font(self, font=self.cget("font") or "TkDefaultFont")
        self.bind("<Configure>", self._on_configure)
        self.tip = ToolTip(self, text)

    def _wrap(self, text: str, width: int) -> list[str]:
        """Split text into lines that fit `width`, breaking long words."""
        lines: list[str] = []
        for paragraph in text.split("\n"):
            current = ""
            for word in paragraph.split(" "):
                while len(word) > 1 and self._font.measure(word) > width:
                    take = len(word)
                    while take > 1 and self._font.measure(word[:take]) > width:
                        take -= 1
                    if current:
                        lines.append(current)
                        current = ""
                    lines.append(word[:take])
                    word = word[take:]
                candidate = f"{current} {word}" if current else word
                if current and self._font.measure(candidate) > width:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            lines.append(current)
        return lines or [""]

    def _clamp_last_line(self, line: str, width: int) -> str:
        room = width - self._font.measure(self.ELLIPSIS)
        trimmed = line
        while trimmed and self._font.measure(trimmed) > room:
            trimmed = trimmed[:-1]
        return trimmed.rstrip() + self.ELLIPSIS

    def _on_configure(self, event):
        if event.width <= 1:
            return
        lines = self._wrap(self.full_text, event.width)
        if len(lines) > self.max_lines:
            kept = lines[:self.max_lines]
            kept[-1] = self._clamp_last_line(kept[-1], event.width)
            lines = kept
        fitted = "\n".join(lines)
        if self.cget("text") != fitted:
            self.configure(text=fitted)
