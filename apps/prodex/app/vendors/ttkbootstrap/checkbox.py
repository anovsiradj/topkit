"""Checkbox styles drawn with ttkbootstrap's checkbox artwork.

The card selection checkbox uses ttkbootstrap's checkbox indicator - a filled
accent box with a check mark - instead of clam's default, which is what made
the card selection look unfinished. The colours come from the app's own
palette, so the indicator matches the card surface it sits on.
"""

from __future__ import annotations

from ttkbootstrap.style.layout import El, image_element, layout

from app.vendors.ttkbootstrap.style_host import StyleHost


def build_checkbutton_style(host: StyleHost, name: str, *, tag: str, surface: str,
                            accent: str, border: str, on_accent: str,
                            font_family: str, font_size: int) -> None:
    """Create a checkbutton style named *name* on the host's ttk.Style.

    *tag* identifies the theme the colours belong to - ttk refuses to create
    the same element twice, so every theme gets its own element and the
    layout is pointed at it.

    *surface* is the colour of the surface the checkbox sits on (the card
    background), *accent* fills the box when it is checked, *border* draws the
    box outline and *on_accent* is the colour of the check mark.
    """
    assets = host.assets()

    checked = assets.recolor("checkbox_checked", white=on_accent, black=accent)
    unchecked = assets.recolor("checkbox_unchecked", white=surface, black=border)

    element = f"{name}.indicator.{tag}"
    if element not in host.element_names():
        image_element(
            host,
            element,
            default=unchecked.image,
            states={"selected": checked.image, "!selected": unchecked.image},
            border=unchecked.meta.border,
            padding=unchecked.meta.padding,
            sticky="w",
        )

    # The checkbox carries no text, so the layout ends at the indicator (the
    # focus element keeps the keyboard focus ring).
    layout(
        host,
        name,
        El("Checkbutton.padding", sticky="nsew", children=[
            El(element, side="left", sticky=""),
            El("Checkbutton.focus", side="left", sticky=""),
        ]),
    )

    host.configure(
        name,
        background=surface,
        foreground=accent,
        focuscolor=accent,
        font=(font_family, font_size),
        borderwidth=0,
        padding=0,
    )
