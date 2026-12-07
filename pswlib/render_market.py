"""Explicitly compose existing renderers around the host's Markdown implementation.

PSWB provides UI blocks. Other providers are supplied by the caller; this
module never discovers packages, parses Markdown, or implements chart layout.
"""
from __future__ import annotations

import json
from itertools import count

import pysaiyanweboo as ui
from .html import tag, trusted_html
from .mathml import formula, mathml_fence_html

_MAX_TOON_BYTES = 65536
_MAX_TOON_MEMBERS = 8192
_MAX_TOON_DECODED_BYTES = 256 * 1024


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


def fence_renderers(*, ascii_artist=None, dragowing=None, toon=None, interactive=False):
    """Return a fresh map of trusted callbacks for the selected providers.

    Unregistered fences remain the Markdown owner's responsibility. Plotly
    rendering is opt-in and requires the caller's DRAgoWing provider.
    An explicit TOON provider with loads(text, strict=True, object_hook=...)
    enables the toon fence: exactly renderer and value, using the selected
    data contracts. The hook bounds object/member expansion during decoding.
    """
    if interactive and dragowing is None:
        raise ValueError("interactive rendering requires a DRAgoWing provider")
    if toon is not None and not callable(getattr(toon, "loads", None)):
        raise TypeError("TOON provider requires loads(text, strict=True, object_hook=...)")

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
        # The host selects providers. A document can select only their existing
        # data contracts; it cannot register imports, raw HTML or callbacks.
        selected = {name: callback for name, callback in renderers.items()
                    if name != "mathml"}

        def structured(body):
            if not isinstance(body, str):
                raise ValueError("TOON fence requires text")
            try:
                size = len(body.encode("utf-8"))
            except UnicodeError as exc:
                raise ValueError("invalid UTF-8 TOON") from exc
            if size > _MAX_TOON_BYTES:
                raise ValueError("TOON fence byte limit exceeded")
            remaining = _MAX_TOON_MEMBERS

            def bounded_object(value):
                nonlocal remaining
                # Official TOON invokes this as each object is completed,
                # including repeated nested objects in tabular arrays.
                remaining -= 1 + len(value)
                if remaining < 0:
                    raise ValueError("TOON object/member limit exceeded")
                return value

            document = toon.loads(body, strict=True, object_hook=bounded_object)
            if type(document) is not dict or set(document) != {"renderer", "value"}:
                raise ValueError("TOON fence requires only renderer and value")
            name, value = document["renderer"], document["value"]
            if name == "math":
                return mathml_block_html(formula(value))
            if not isinstance(name, str) or name not in selected:
                raise ValueError("TOON renderer is not selected by the host")
            # Preserve each producer's schema and validator. JSON is an internal
            # transport here; authors and generators supply the same TOON values.
            parts, size = [], 0
            for part in json.JSONEncoder(ensure_ascii=False, allow_nan=False).iterencode(value):
                size += len(part.encode("utf-8"))
                if size > _MAX_TOON_DECODED_BYTES:
                    raise ValueError("TOON decoded byte limit exceeded")
                parts.append(part)
            return selected[name]("".join(parts))

        renderers["toon"] = structured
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
        ascii_artist=ascii_artist, dragowing=dragowing, toon=toon, interactive=interactive,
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
