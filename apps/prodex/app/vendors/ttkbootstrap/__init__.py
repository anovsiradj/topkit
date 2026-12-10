"""Vendored ttkbootstrap integration.

ttkbootstrap is a third-party package; everything this app *adds* to it - the
bridge onto the app's own ttk.Style and the checkbox style recipe - lives
here so the upstream package stays untouched.
"""

from app.vendors.ttkbootstrap.checkbox import build_checkbutton_style
from app.vendors.ttkbootstrap.style_host import StyleHost

__all__ = ["StyleHost", "build_checkbutton_style"]
