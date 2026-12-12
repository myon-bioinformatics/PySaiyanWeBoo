"""Explicitly compose existing renderers around the host's Markdown implementation.

PSWB provides UI blocks. Other providers are supplied by the caller; this
module never discovers packages, parses Markdown, or implements chart layout.
"""
from __future__ import annotations

import json
from itertools import count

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


def _ascii_record(kind, value, provider):
    """Supply the owner's machine envelope for one explicitly named figure."""
    if type(value) is not dict:
        raise ValueError("named figure requires an object")
    data = dict(value)
    if kind == "axis":
        data.setdefault("schema", provider.AXIS_SCHEMA)
    if kind == "panel" and type(data.get("figures")) is list:
        children = []
        for child in data["figures"]:
            if type(child) is not dict or len(child) != 1:
                raise ValueError("panel child requires one figure name")
            name, fields = next(iter(child.items()))
            # Nested panels are rejected by the existing owner, without
            # recursing through an arbitrarily deep authoring structure.
            if name == "axis" and type(fields) is dict:
                fields = {"schema": provider.AXIS_SCHEMA, **fields}
            children.append({"schema": provider.FIGURE_SCHEMA,
                             "kind": name, "data": fields})
        data["figures"] = children
    return {"schema": provider.FIGURE_SCHEMA, "kind": kind, "data": data}


def fence_renderers(*, markdown=None, ascii_artist=None, dragowing=None, toon=None, figure_renderer=None, blocks=True):
    """Return a fresh map of trusted callbacks for the selected providers.

    Unregistered fences remain the Markdown owner's responsibility. An optional
    trusted figure_renderer(spec, *, div_id) receives the validated figure and
    owns its rendering and module selection; otherwise use the provider's SVG.
    Markdown owns the optional named TOON fence and dispatch. The host supplies
    the explicit codec and selected HTML/value callbacks. blocks=False omits
    page blocks without importing the full PSWB host in lightweight editors.
    """
    if figure_renderer is not None and (dragowing is None or not callable(figure_renderer)):
        raise ValueError("figure_renderer requires a callable and a DRAgoWing provider")
    if toon is not None and not callable(getattr(markdown, "toon_fence_renderer", None)):
        raise TypeError("TOON rendering requires the Markdown toon_fence_renderer provider")

    renderers = {"mathml": mathml_block_html}
    if blocks:
        import pysaiyanweboo as ui
        renderers["pswb-blocks"] = ui.page_fence_html
    if ascii_artist is not None:
        renderers["ascii-figure"] = ascii_artist.figure_fence_html
    if dragowing is not None:
        if figure_renderer is not None:
            sequence = count(1)

            def charts(body):
                return figure_renderer(
                    dragowing.figure_fence_spec(body),
                    div_id=f"market-figure-{next(sequence)}",
                )
        else:
            charts = dragowing.figure_fence_html
        renderers["dragowing-figure"] = charts
    if toon is not None:
        text_renderers = ({"blocks": renderers["pswb-blocks"]} if blocks else {})
        if ascii_artist is not None:
            if text_renderers.keys() & set(ascii_artist.FIGURE_KINDS):
                raise ValueError("selected providers have conflicting TOON figure names")
            def figure(kind):
                def draw(body):
                    record = _ascii_record(kind, json.loads(body), ascii_artist)
                    return ascii_artist.figure_fence_html(json.dumps(
                        record, ensure_ascii=False, allow_nan=False))
                return draw
            text_renderers.update({kind: figure(kind) for kind in ascii_artist.FIGURE_KINDS})
        if dragowing is not None:
            chart_kinds = ("bar", "stacked-bar", "series", "multi-series", "gif-series",
                           "needle", "matrix", "graph", "grid-height")
            if text_renderers.keys() & set(chart_kinds):
                raise ValueError("selected providers have conflicting TOON figure names")
            def chart(kind):
                def draw(body):
                    return charts(json.dumps({"kind": kind, "args": json.loads(body)},
                                             ensure_ascii=False, allow_nan=False))
                return draw
            text_renderers.update({kind: chart(kind) for kind in chart_kinds})
        renderers["toon"] = markdown.toon_fence_renderer(
            toon,
            text_renderers=text_renderers,
            value_renderers={"math": lambda value: mathml_block_html(formula(value))},
        )
    return renderers


def fragment_css(fragment, *, ascii_artist=None, theme="github-like"):
    """Return host styles for rendered rich blocks, without re-rendering them.

    Add external-provider styles only when their generated markup is present.
    DRAgoWing keeps ownership of figure geometry; the host keeps the image at
    native width in a locally scrolling figure instead of shrinking labels.
    """
    import pysaiyanweboo as ui
    css = ui.page_fragment_css(fragment)
    if ascii_artist is not None and 'class="ui-flow' in fragment:
        css += ascii_artist.flow_fragment_css(theme=theme)
    if 'class="dragowing-figure"' in fragment:
        css += (
            "figure.dragowing-figure{box-sizing:border-box;max-width:100%;margin:16px 0;"
            "overflow-x:auto;border:1px solid var(--ui-border);border-radius:8px}"
            "figure.dragowing-figure img{display:block;max-width:none!important}"
        )
    return css


def render_document(source, *, markdown, ascii_artist=None, dragowing=None, toon=None,
                    theme="github-like", figure_renderer=None, title="RenderMarket", cards=()):
    """Delegate Markdown parsing and provider validation; compose the PSWB host.

    Pass canonical provider modules explicitly. Module selection stays with
    the caller's optional figure_renderer. Each invocation has its own IDs.
    Supply toon=toon_format to accept TOON as the rich-block input format.
    Optional cards are up to eight (plain title, Markdown source) pairs.
    Their bodies precede source, in the existing responsive UI grid.
    """
    import pysaiyanweboo as ui
    if not isinstance(cards, (list, tuple)) or len(cards) > 8 or any(
        not isinstance(card, (list, tuple)) or len(card) != 2
        or not isinstance(card[0], str) or not card[0].strip()
        or not isinstance(card[1], str) for card in cards
    ):
        raise ValueError("cards require up to eight (title, Markdown source) pairs")
    renderers = fence_renderers(
        markdown=markdown, ascii_artist=ascii_artist, dragowing=dragowing,
        toon=toon, figure_renderer=figure_renderer,
    )
    def fragment(text):
        return markdown.markdown_to_html(text, fence_renderers=renderers)

    body = ""
    if cards:
        body = tag("div", *(trusted_html(ui.card(title=heading, trusted_html=fragment(text)))
                            for heading, text in cards), attrs={"class": "ui-grid"})
    body += fragment(source)
    css = ui.core_css(theme) + fragment_css(body, ascii_artist=ascii_artist, theme=theme)
    # Native Markdown blocks share the same narrow-page contract as rich
    # figures and MathML. Keep code at its native width, and wrap table
    # cells and long inline names without widening the document.
    css += (
        "main.ui-page{min-width:0;overflow-wrap:anywhere}"
        "main.ui-page pre{max-width:100%;overflow-x:auto}"
        "main.ui-page table{width:100%;max-width:100%;table-layout:fixed}"
    )
    return ui.render_document(
        title=title, theme=theme, css=css,
        trusted_html=tag("main", trusted_html(body), attrs={"class": "ui-page"}),
    )
