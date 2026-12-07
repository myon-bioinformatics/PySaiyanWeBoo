"""Explicitly compose existing renderers around the host's Markdown implementation.

PSWB provides UI blocks. Other providers are supplied by the caller; this
module never discovers packages, parses Markdown, or implements chart layout.
"""
from __future__ import annotations

from itertools import count

import pysaiyanweboo as ui
from .html import tag, trusted_html
from .mathml import formula, mathml_fence_html

def mathml_block_html(source):
    """Wrap validated native MathML in a focusable, locally scrolling block.

    The inner block preserves the browser's intrinsic math width; neither the
    font nor the native fraction/matrix layout is scaled to the host viewport.
    Only fixed host styles are emitted. The raw MathML validator remains the
    sole owner of accepted elements and attributes.
    """
    content = tag("div", trusted_html(mathml_fence_html(source)),
                  attrs={"style": "min-width:max-content"})
    return tag("div", content, attrs={
        "class": "ui-math-scroll", "tabindex": 0, "role": "group",
        "aria-label": "数式", "style": "min-width:0;max-width:100%;overflow-x:auto",
    })


def fence_renderers(*, markdown=None, ascii_artist=None, dragowing=None, toon=None, interactive=False):
    """Return a fresh map of trusted callbacks for the selected providers.

    Unregistered fences remain the Markdown owner's responsibility. Plotly
    rendering is opt-in and requires the caller's DRAgoWing provider.
    Markdown owns the optional TOON fence envelope and dispatch. The host
    supplies the explicit codec and selected HTML/value callbacks.
    """
    if interactive and dragowing is None:
        raise ValueError("interactive rendering requires a DRAgoWing provider")
    if toon is not None and not callable(getattr(markdown, "toon_fence_renderer", None)):
        raise TypeError("TOON rendering requires the Markdown toon_fence_renderer provider")

    renderers = {"pswb-blocks": ui.page_fence_html, "mathml": mathml_block_html}
    if ascii_artist is not None:
        renderers["ascii-figure"] = ascii_artist.figure_fence_html
    if dragowing is not None:
        if interactive:
            sequence = count(1)

            def charts(body):
                return ui.plotly_figure(
                    dragowing.figure_fence_spec(body),
                    div_id=f"market-figure-{next(sequence)}", height=360,
                )
        else:
            charts = dragowing.figure_fence_html
        renderers["dragowing-figure"] = charts
    if toon is not None:
        renderers["toon"] = markdown.toon_fence_renderer(
            toon,
            text_renderers={name: callback for name, callback in renderers.items()
                            if name != "mathml"},
            value_renderers={"math": lambda value: mathml_block_html(formula(value))},
        )
    return renderers


def render_document(source, *, markdown, ascii_artist=None, dragowing=None, toon=None,
                    theme="github-like", interactive=False, title="RenderMarket", cards=()):
    """Delegate Markdown parsing and provider validation; compose the PSWB host.

    Pass canonical provider modules explicitly. Static rendering never enables
    the remote Plotly script. Each invocation has its own renderer state.
    Supply toon=toon_format to accept TOON as the rich-block input format.
    Optional cards are up to eight (plain title, Markdown source) pairs.
    Their bodies precede source, in the existing responsive UI grid.
    """
    if not isinstance(cards, (list, tuple)) or len(cards) > 8 or any(
        not isinstance(card, (list, tuple)) or len(card) != 2
        or not isinstance(card[0], str) or not card[0].strip()
        or not isinstance(card[1], str) for card in cards
    ):
        raise ValueError("cards require up to eight (title, Markdown source) pairs")
    renderers = fence_renderers(
        markdown=markdown, ascii_artist=ascii_artist, dragowing=dragowing,
        toon=toon, interactive=interactive,
    )
    def fragment(text):
        return markdown.markdown_to_html(text, fence_renderers=renderers)

    body = ""
    if cards:
        body = tag("div", *(trusted_html(ui.card(title=heading, trusted_html=fragment(text)))
                            for heading, text in cards), attrs={"class": "ui-grid"})
    body += fragment(source)
    css = ui.core_css(theme) + ui.page_fragment_css(body)
    if ascii_artist is not None:
        css += ascii_artist.flow_fragment_css(theme=theme)
    return ui.render_document(
        title=title, theme=theme, css=css,
        trusted_html=tag("main", trusted_html(body), attrs={"class": "ui-page"}),
        remote_scripts=ui.remote_scripts("plotly.js") if interactive else (),
    )
