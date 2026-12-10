"""Bridge ttkbootstrap's style toolkit onto the app's own ``ttk.Style``.

ttkbootstrap ships its own ``Style`` class, but that class is a process-wide
singleton bound to the *default* Tk root. Prodex creates a new root for every
window (and the test suite one per test), so the upstream class cannot be used
as the app's style engine.

What the app needs from ttkbootstrap is the checkbox artwork plus the layout
around it. ttkbootstrap's asset and layout helpers only ask their style
object for three things:

* a root-bound scaling service (``Scaling.for_widget``)
* an image cache (``_get_or_create_image``)
* the plain ttk style API (``element_create`` / ``layout`` / ``map``)

``StyleHost`` provides exactly that on top of a normal ``ttk.Style``, and
keeps the rendered images alive for as long as the host lives.
"""

from __future__ import annotations
import tkinter
from contextlib import contextmanager
from tkinter import ttk

from ttkbootstrap.style.assets import Assets
from ttkbootstrap.style.scaling import Scaling


@contextmanager
def default_root(root):
    """Render Tk images against *root*.

    ``ImageTk.PhotoImage`` (what ttkbootstrap's renderer builds its assets
    with) creates the Tk image through tkinter's *default root* - there is no
    master parameter to hand it. Prodex creates a new root per window, so the
    default root has to point at the root that owns the style while an image
    is rendered.
    """
    previous = tkinter._default_root
    tkinter._default_root = root
    try:
        yield
    finally:
        tkinter._default_root = previous


class StyleHost:
    """Adapter that lets ttkbootstrap's helpers build styles on our ttk.Style."""

    def __init__(self, style: ttk.Style):
        self.style = style
        self.scaling = Scaling.for_widget(style.master)
        self._images: dict = {}

    # ==================== ttkbootstrap asset API ====================

    def assets(self) -> Assets:
        """The ttkbootstrap asset factory bound to this host."""
        return Assets(self)

    def _get_or_create_image(self, key, factory):
        if key not in self._images:
            with default_root(self.style.master):
                self._images[key] = factory()
        return self._images[key]

    def _register_ttkstyle(self, name):
        """No-op - style registration is a ttkbootstrap-engine concept."""

    # ==================== plain ttk API (delegated) ====================

    def element_create(self, *args, **kwargs):
        return self.style.element_create(*args, **kwargs)

    def element_names(self):
        return self.style.element_names()

    def layout(self, *args, **kwargs):
        return self.style.layout(*args, **kwargs)

    def map(self, *args, **kwargs):
        return self.style.map(*args, **kwargs)

    def configure(self, *args, **kwargs):
        return self.style.configure(*args, **kwargs)
