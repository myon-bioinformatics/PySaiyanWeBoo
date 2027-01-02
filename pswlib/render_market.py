"""Explicitly compose existing renderers around the host's Markdown implementation.

PSWB provides UI blocks. Other providers are supplied by the caller; this
module never discovers packages, parses Markdown, or implements chart layout.
"""
from __future__ import annotations

import functools
import hashlib
import json
import re
from itertools import count

from ironlib.html_structure import tag, trusted_html
from ironlib.mathml import formula, formula_inline, formula_line, mathml_fence_html, mathml_text
from .interactive_preview import preview_css, preview_html, preview_text

def inline_math_text(source):
    """∑ A formula written inside a sentence (``$...$``), as the one line a terminal reads; what Ironmate refuses stays as written."""
    return mathml_text(formula_inline(source))


def prose_options(units=None, *, terminal=False, unit_si=None):
    """🖍️ The one set of options for every run of prose RenderMarket draws (document, cards, page blocks, document blocks, frames):
    ``[text]{red}`` spans, ``==x==`` marks, ruby, ``$...$`` formulas by Ironmate, and the units ``units(text)`` knows.

    The same set goes to ``markdown_to_html`` and, with ``terminal=True``, to ``markdown_to_terminal``; only the formula's
    form differs (inline MathML, or ``inline_math_text``). ``unit_si(unit, number, kind)`` (Aoi's ``unitcalc.si_base``) adds what a
    unit is in SI base units after it; it is passed on only with ``units``, so a Markdown without the option is never asked.
    """
    return {"bracketed_spans": True, "inline_marks": True, "ruby": True, "units": units,
            "inline_math": inline_math_text if terminal else functools.partial(formula_inline, units=units) if units else formula_inline,
            **({"unit_si": unit_si} if units and unit_si else {})}


def _sentences(markdown, name, options):
    """Markdown's one-line renderer for the sentences of page blocks; a Markdown without one leaves them plain text."""
    draw = getattr(markdown, name, None)
    return functools.partial(draw, **options) if callable(draw) else None


def document_block(value):
    """Validate a named prose block; return the source and one appearance set."""
    from .element_appearance import normalize_element

    if not isinstance(value, dict) or value.keys() - {"id", "label", "text", "appearance"}:
        raise ValueError("document-block requires id, text, and optional label or appearance")
    text = value.get("text")
    if not isinstance(text, str) or not text.strip() or re.search(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]", text
    ):
        raise ValueError("document-block requires Markdown text without control characters")
    authored = value.get("appearance", {})
    if not isinstance(authored, dict) or authored.keys() - {"color", "font", "size", "bold", "italic"}:
        raise ValueError("invalid document-block appearance")
    flags = {key: authored[key] for key in ("bold", "italic") if key in authored}
    if any(type(flag) is not bool for flag in flags.values()):
        raise ValueError("document-block bold and italic must be boolean")
    block = normalize_element({**value, "appearance": {k: v for k, v in authored.items() if k not in flags}})
    app = block["appearance"]
    if not re.fullmatch(r"[\w -]{1,64}", app["font"]):
        raise ValueError("invalid document-block font family")
    if not 1 <= app["size"] <= 512:
        raise ValueError("document-block font size must be between 1 and 512 px")
    if "color" not in authored:
        app.pop("color")  # inherit readable text color from the active theme
    return {**block, "text": text, "appearance": {**app, **flags}}


def document_block_html(value, *, markdown, units=None, unit_si=None):
    block = document_block(value)
    app = block["appearance"]
    style = [f"font-family:'{app['font']}',Meiryo,sans-serif", f"font-size:{app['size']:g}px"]
    if "color" in app:
        style.append("color:" + app["color"])
    if "bold" in app:
        style.append("font-weight:" + ("bold" if app["bold"] else "normal"))
    if "italic" in app:
        style.append("font-style:" + ("italic" if app["italic"] else "normal"))
    # Nested fences remain ordinary Markdown rather than recursively dispatching TOON.
    prose = markdown.markdown_to_html(block["text"], raw_html=False, **prose_options(units, unit_si=unit_si))
    return tag("div", trusted_html(prose), attrs={
        "data-document-block": block["id"], "style": ";".join(style),
        "aria-label": block.get("label"),
    })


def document_block_text(value, *, markdown, color=True, width=80, units=None, unit_si=None):
    """Keep prose and inline Markdown semantics in a font-independent terminal."""
    return markdown.markdown_to_terminal(document_block(value)["text"], color=color, width=width, **prose_options(units, terminal=True, unit_si=unit_si))


def _formula_markup(value, units=None):
    """Render a formula tree, or one handwritten formula line."""
    return formula_line(value, units) if type(value) is str else formula(value)


def mathml_block_html(source):
    """Wrap validated native MathML in a focusable, locally scrolling block.

    The block sizes to the formula. The inner block preserves the browser's
    intrinsic math width; neither the font nor the native fraction/matrix
    layout is scaled to the host viewport. A formula wider than the host
    scrolls inside the block. Block padding keeps the formula's vertical
    extent inside that scroll box, so scripts, roots and fraction ink do not
    open a vertical scrollbar. Only fixed host styles are emitted. The raw
    MathML validator remains the sole owner of accepted elements and attributes.
    """
    content = tag("div", trusted_html(mathml_fence_html(source)),
                  attrs={"style": "min-width:max-content"})
    return tag("div", content, attrs={
        "class": "ui-math-scroll", "tabindex": 0, "role": "group",
        "aria-label": "数式",
        "style": "width:max-content;min-width:0;max-width:100%;overflow-x:auto;padding-block:0.5em",
    })



# Static caption composition: one native figure, not a video or text-layout engine.
_CAPTION_CSS = (
    ".ui-caption{position:relative;isolation:isolate;display:grid;"
    "grid-template-columns:minmax(0,1fr);box-sizing:border-box;inline-size:100%;"
    "max-inline-size:42rem;aspect-ratio:16/9;margin:1rem auto;background:#161616;color:#fff}"
    ".ui-caption[data-ratio='9:16']{max-inline-size:20rem;aspect-ratio:9/16}"
    ".ui-caption>img{position:absolute;inset:0;inline-size:100%;block-size:100%;"
    "object-fit:contain;z-index:-1}"
    ".ui-caption>figcaption{box-sizing:border-box;grid-area:1/1;align-self:end;"
    "justify-self:center;text-align:center;min-inline-size:0;max-inline-size:100%;"
    "margin:0;padding:.35em .65em;font-size:clamp(1rem,3vw,1.75rem);font-weight:700;"
    "line-height:1.35;white-space:pre-wrap;overflow-wrap:anywhere;color:#fff}"
    ".ui-caption[data-position=top]>figcaption{align-self:start}"
    ".ui-caption[data-position=center]>figcaption{align-self:center}"
    ".ui-caption[data-align=start]>figcaption{justify-self:start;text-align:start}"
    ".ui-caption[data-align=end]>figcaption{justify-self:end;text-align:end}"
    ".ui-caption[data-surface=white]>figcaption{background:#fff;color:#111}"
    ".ui-caption[data-surface=black]>figcaption,.ui-caption[data-surface=band]>figcaption{background:#000}"
    ".ui-caption[data-surface=band]>figcaption{justify-self:stretch}"
    ".ui-caption[data-surface=translucent]>figcaption{background:rgb(0 0 0/.75)}"
    ".ui-caption[data-surface=outline]>figcaption{border:2px solid #fff}"
    ".ui-caption[data-surface=blue]>figcaption{background:#173c83}"
    ".ui-caption [data-tone=yellow]{color:#ffe66d}"
    ".ui-caption [data-tone=red]{color:#ff8080}"
    ".ui-caption [data-tone=blue]{color:#8ed8ff}"
    ".ui-caption[data-surface=white] [data-tone=yellow]{color:#725000}"
    ".ui-caption[data-surface=white] [data-tone=red]{color:#a40000}"
    ".ui-caption[data-surface=white] [data-tone=blue]{color:#00478b}"
    ".ui-caption [data-size=large]{font-size:1.3em}"
    ".ui-caption[data-outline=thin]>figcaption,.ui-caption[data-outline=thick]>figcaption{"
    "paint-order:stroke fill;-webkit-text-stroke:.075em #000}"
    ".ui-caption[data-outline=thick]>figcaption{-webkit-text-stroke:.14em #000}"
)


def caption_css():
    """Native caption rules; a live editor may preload them before new fences exist."""
    return _CAPTION_CSS


def _caption_choice(record, key, default, allowed):
    result = record.get(key, default)
    if not isinstance(result, str) or result not in allowed:
        raise ValueError(f"invalid caption {key}")
    return result


def _caption_plain(text, limit):
    if (not isinstance(text, str) or not text.strip() or len(text) > limit
            or any((ord(c) < 32 and c not in "\n\t") or 0xD800 <= ord(c) <= 0xDFFF
                   for c in text)):
        raise ValueError("invalid caption text")
    return text


def _caption_png(source):
    """🖼️ An embedded picture of a caption, ``(data URI, alt)`` or None: the image studio's own rule for an image layer
    (``data:image/png;base64,`` + padded Base64, at most 12,000,000 characters) and the PNG signature at its start, alone
    or as ``![alt](data:...)``. Markdown's URL policy refuses every ``data:`` address, so this one form is checked here."""
    found = isinstance(source, str) and len(source) <= 12000000 and re.fullmatch(
        r"(?:!\[([^\]\x00-\x1f]*)\]\()?(data:image/png;base64,iVBORw0KGgo[A-Za-z0-9+/]*={0,2})(?(1)\))", source)
    return (found[2], found[1] or "") if found else None


def caption_html(value, *, markdown=None):
    """Compose one static, accessible caption frame from plain text or styled runs.

    Optional image is the canonical Markdown image syntax (or a path), delegated
    to that provider's image conversion and URL policy, or an embedded PNG
    (``_caption_png``). CSS values are selected
    by fixed enums; input cannot supply styles, HTML, scripts or a timeline.
    The aspect ratio is preferred, not a clipping limit for long text.
    """
    if type(value) is not dict or value.keys() - {
        "text", "runs", "image", "ratio", "position", "align", "surface", "outline",
    } or ("text" in value) == ("runs" in value):
        raise ValueError("caption requires text or runs and optional frame settings")

    surface = _caption_choice(value, "surface", "none",
                              ("none", "white", "black", "band", "translucent", "outline", "blue"))
    outline = _caption_choice(value, "outline", "thin" if surface in ("none", "outline") else "none",
                              ("none", "thin", "thick"))
    attrs = {
        "class": "ui-caption",
        "data-ratio": _caption_choice(value, "ratio", "16:9", ("16:9", "9:16")),
        "data-position": _caption_choice(value, "position", "bottom", ("top", "center", "bottom")),
        "data-align": _caption_choice(value, "align", "center", ("start", "center", "end")),
        "data-surface": surface,
        "data-outline": outline,
    }
    runs = [{"text": value["text"]}] if "text" in value else value["runs"]
    if type(runs) is not list or not 1 <= len(runs) <= 16:
        raise ValueError("caption requires 1..16 runs")
    children = []
    length = 0
    for run in runs:
        if type(run) is not dict or run.keys() - {"text", "tone", "size"} or "text" not in run:
            raise ValueError("caption run requires text and optional tone/size")
        text = _caption_plain(run["text"], 600)
        length += len(text)
        if length > 600:
            raise ValueError("caption text exceeds 600 characters")
        children.append(tag("span", text, attrs={
            "data-tone": _caption_choice(run, "tone", "normal", ("normal", "yellow", "red", "blue")),
            "data-size": _caption_choice(run, "size", "normal", ("normal", "large")),
        }))
    image = ()
    if embedded := _caption_png(value.get("image")):
        image = (tag("img", attrs={"src": embedded[0], "alt": embedded[1]}),)
    elif "image" in value:
        source = _caption_plain(value["image"], 2048)
        converter = getattr(markdown, "markdown_image_to_html", None)
        if not callable(converter):
            raise ValueError("caption image requires the Markdown image provider")
        rendered = converter(source)
        if not isinstance(rendered, str) or not rendered.startswith("<img "):
            raise ValueError("caption image was refused by Markdown")
        image = (trusted_html(rendered),)
    return tag("figure", *image, tag("figcaption", *children), attrs=attrs)


def caption_text(value, *, markdown=None, color=True, width=80):
    """🖥️ The same caption as terminal text: checked by caption_html first.

    Runs keep their order; with color, a tone is an ANSI color and large is
    bold. The frame's alignment places the text within width; an image is
    named by its Markdown source (an embedded PNG by its alt text, or ``PNG``), above the text unless the caption is on top.
    """
    from pswlib.ascii_artist import _cell_width
    caption_html(value, markdown=markdown)
    runs = [{"text": value["text"]}] if "text" in value else value["runs"]
    tones = {"yellow": "38;5;130", "red": "31", "blue": "38;5;63"}   # as Markdown's terminal: each reads on black and on white
    lines, current = [], []
    for run in runs:
        style = ";".join(code for code in (
            "1" if run.get("size") == "large" else "", tones.get(run.get("tone"), "")) if code)
        for index, piece in enumerate(run["text"].split("\n")):
            if index:
                lines.append(current)
                current = []
            if piece:
                current.append((piece, style))
    lines.append(current)

    align = value.get("align", "center")
    out = []
    for parts in lines:
        visible = "".join(text for text, _ in parts)
        gap = max(0, width - _cell_width(visible))
        left = 0 if align == "start" else gap if align == "end" else gap // 2
        shown = "".join(f"\x1b[{style}m{text}\x1b[0m" if color and style else text for text, style in parts)
        out.append((" " * left + shown).rstrip())
    embedded = _caption_png(value.get("image"))   # an embedded PNG is named by its alt text, never printed as Base64
    image = [f"🖼️ {embedded[1] or 'PNG'}" if embedded else f"🖼️ {value['image']}"] if "image" in value else []
    head = [f"🎬 {value.get('ratio', '16:9')}"]
    body = out + image if value.get("position") == "top" else image + out
    return "\n".join(head + body) + "\n"



# 🗂 A montage: several blocks of the same page side by side, each card with an
# optional corner tag. Layout is the native CSS grid of .ui-card; every block
# is still drawn by its own owner (no chart or figure layout happens here).
_MONTAGE_CSS = (
    ".ui-montage{min-width:0;margin:16px 0}"
    ".ui-montage>figcaption{font-weight:700;margin:0 0 8px}"
    ".ui-montage-grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,"
    "minmax(min(100%,max(240px,calc(100% / var(--ui-montage-cols) - 16px))),1fr))}"
    ".ui-montage-grid>.ui-card{min-width:0;margin:0}"
    ".ui-montage-grid>.ui-card>header{display:flex;justify-content:flex-end;margin:0 0 8px}"
    ".ui-montage figure.dragowing-figure{margin:0;border:0}"
    ".ui-montage figure.dragowing-figure :is(img,svg){max-width:100%!important;height:auto}"
)
_MONTAGE_MARKS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯"


_FRAME_LINES = ("solid", "dashed", "dotted", "double")
_FRAME_SHADOWS = {"none": "", "soft": "0 2px 8px rgba(0,0,0,.16)", "lifted": "0 8px 24px rgba(0,0,0,.24)",
                  "hard": "8px 8px 0 rgba(0,0,0,.32)"}
_FRAME_LOOK = ("border", "line", "color", "radius", "shadow", "background", "padding")


def _faces_by_mood(body, moods):
    """💭 A ``face`` block's ``mood`` (a feeling or scene word) becomes the ``emoji`` the host's ``moods(word)`` answers: the
    vocabulary is its owner's (TaxOntOy ``taxolib.emoji_moods.emoji_for``), the drawing the round face's."""
    document = json.loads(body)

    def walk(value):
        if isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            if value.get("type") == "face" and "mood" in value:
                if "emoji" in value or "expression" in value:
                    raise ValueError("a face takes one of mood, emoji and expression")
                value["emoji"] = moods(value.pop("mood"))
            for item in value.values():
                walk(item)
    walk(document)
    return json.dumps(document, ensure_ascii=False, allow_nan=False)


_FACE_SLOT = re.compile(r'(<g class="aa-mock-face" transform="[^"<>]*"(?: data-wear="([^"<>]*)")?(?: style="([^"<>]*)")?>)'
                        r'<circle[^<>]*/>(?=</g>)')


def _round_faces(fragment):
    """🙂 A head an ascii_artist figure marks (a unit-radius ``aa-mock-face`` group holding a plain circle) gets the round face
    (``round_face_shapes``: one drawing, the header's 🫧 and the sensory face), scaled from its 88-unit head. The group's
    ``data-wear`` names what it wears and its ``--face-<part>`` colors paint it; a name the round face does not have is refused.
    A ``look-<expression>``, ``eyes-<kind>``, ``mouth-<kind>`` or ``cheeks-<kind>`` among the names sets the face's look,
    ``style-solid`` its shading."""
    if 'class="aa-mock-face"' not in fragment:
        return fragment
    from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py

    def face(slot):
        colors = dict(pair.removeprefix("--face-").split(":", 1) for pair in (slot.group(3) or "").split(";") if pair)
        look, wear = {}, []
        for name in (slot.group(2) or "").split():                         # look-happy, eyes-wide and mouth-frown ride with the wear
            part, _, value = name.partition("-")
            if part in ("look", "eyes", "mouth", "cheeks", "style", "shape") and value and part not in look:
                look[part] = value
            else:
                wear.append(name)
        return (f'{slot.group(1)}<g transform="scale({1 / 88:.6f}) translate(-130 -130)" stroke="none">'
                + round_face.round_face_shapes(colors=colors, wear=wear, expression=look.get("look"), eyes=look.get("eyes"),
                                       mouth=look.get("mouth"), cheeks=look.get("cheeks"), style=look.get("style", "flat"),
                                       shape=look.get("shape", "round")) + "</g>")
    return _FACE_SLOT.sub(face, fragment)


def _frame_look(value):
    """The plain decoration a frame may carry without an image, as checked CSS declarations.

    border (0..16 px), line, color, radius (0..64 px), shadow (a named depth), background and padding
    (0..64 px). A colour is hex only (#RGB, #RRGGBB, or #RRGGBBAA for a see-through one), so nothing
    but these declarations reaches the style attribute. Without a colour the border takes the text
    colour, so it follows the page's theme.
    """
    def pixels(name, top):
        size = value.get(name)
        if size is not None and (type(size) is not int or not 0 <= size <= top):
            raise ValueError(f"frame {name} must be 0..{top} px")
        return size

    def colour(name):
        text = value.get(name)
        if text is not None and (not isinstance(text, str) or not re.fullmatch(
                r"#(?:[0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})", text, re.I)):
            raise ValueError(f"frame {name} must be #RGB, #RRGGBB or #RRGGBBAA")
        return text

    border, radius, padding = pixels("border", 16), pixels("radius", 64), pixels("padding", 64)
    ink, paper = colour("color"), colour("background")
    line, shadow = value.get("line", "solid"), value.get("shadow", "none")
    if line not in _FRAME_LINES or not isinstance(shadow, str) or shadow not in _FRAME_SHADOWS:
        raise ValueError("invalid frame line or shadow")
    if ("line" in value or ink) and not border:
        raise ValueError("frame line and color describe a border")
    look = []
    if border:
        look.append(f"border:{border}px {line} {ink or 'currentColor'}")
    if radius:
        look.append(f"border-radius:{radius}px")
    if _FRAME_SHADOWS[shadow]:
        look.append(f"box-shadow:{_FRAME_SHADOWS[shadow]}")
    if paper:
        look.append(f"background:{paper}")
    seen = bool(border or paper or _FRAME_SHADOWS[shadow])
    if padding is not None or seen:
        look.append(f"padding:{16 if padding is None else padding}px")
    return look, seen


def _frame(value, draw, names, prose, *, terminal=False):
    """Decorate one Markdown fragment or provider block: an image border the browser slices, a plain
    border, a shadow, a background, or several of them. The terminal keeps the block's own text."""
    if type(value) is not dict:
        raise ValueError("frame requires an object")
    look, seen = _frame_look(value)
    image, slices = value.get("image"), ""
    if image is None and "slice" not in value:
        if not seen or "repeat" in value or "fill" in value:
            raise ValueError("frame requires an image, or a border, shadow or background to show")
    else:
        # A CSS url() has a different grammar from an HTML src. Accept only local
        # asset paths and portable raster data, never arbitrary CSS or remote URLs.
        if not isinstance(image, str) or not re.fullmatch(
                r"/?(?:[\w.-]+/)*[\w.-]+\.(?:png|gif|webp|jpe?g|svg)|"
                r"data:image/(?:png|gif|webp|jpeg);base64,[A-Za-z0-9+/]+=*", image, re.ASCII | re.I):
            raise ValueError("invalid frame image")
        if "border" in value or "line" in value or "color" in value:
            raise ValueError("a frame's border is its image or a plain line, not both")
        cuts = value.get("slice")
        if type(cuts) is int:
            cuts = [cuts]
        if type(cuts) is not list or not 1 <= len(cuts) <= 4 or any(
                type(n) is not int or not 1 <= n <= 64 for n in cuts):
            raise ValueError("frame slice requires 1..4 pixel widths in 1..64")
        repeat, fill = value.get("repeat", "round"), value.get("fill", False)
        if repeat not in ("round", "repeat", "stretch", "space") or type(fill) is not bool:
            raise ValueError("invalid frame repeat or fill")
        widths = " ".join(f"{n}px" for n in cuts)
        slices = (f"border:solid transparent;border-width:{widths};"
                  f"border-image:url({image}) {' '.join(map(str, cuts))}{' fill' if fill else ''} {repeat}")
        look = [part for part in look if not part.startswith("padding:") or "padding" in value]
    children = value.keys() - {"image", "slice", "repeat", "fill", *_FRAME_LOOK}
    if len(children) != 1:
        raise ValueError("frame requires one block")
    name = children.pop()
    body = value[name]
    if name == "markdown":
        if not isinstance(body, str) or not body.strip():
            raise ValueError("frame requires Markdown text")
        content = prose(body)
    elif name in names and name not in ("frame", "montage"):
        content = draw(name, body)
    else:
        raise ValueError("invalid frame block")
    if terminal:
        return content
    return tag("div", trusted_html(content), attrs={
        "class": "ui-frame",
        "style": "box-sizing:border-box;max-width:100%;overflow-wrap:anywhere;overflow-x:auto;"
                 + ";".join(filter(None, [slices, *look])),
    })


def _montage_items(value, names):
    """Check a montage: optional title and columns (1..4), then 1..16 items,
    each an optional tag and 1..3 blocks named like the page's own TOON
    names (drawn in the written order). A montage never holds a montage."""
    if type(value) is not dict or value.keys() - {"title", "columns", "items"} or "items" not in value:
        raise ValueError("montage requires items and optional title/columns")

    def label(text, limit):
        if (not isinstance(text, str) or not text.strip() or len(text) > limit
                or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in text)):
            raise ValueError("invalid montage title or tag")
        return text

    columns = value.get("columns", 3)
    if type(columns) is not int or not 1 <= columns <= 4:
        raise ValueError("montage columns must be 1..4")
    items = value["items"]
    if type(items) is not list or not 1 <= len(items) <= len(_MONTAGE_MARKS):
        raise ValueError("montage requires 1..16 items")
    checked = []
    for item in items:
        if type(item) is not dict:
            raise ValueError("montage item requires an object")
        blocks = [(name, block) for name, block in item.items() if name != "tag"]
        if not 1 <= len(blocks) <= 3 or any(name == "montage" or name not in names for name, _ in blocks):
            raise ValueError("montage item requires 1..3 blocks named by this page")
        checked.append((label(item["tag"], 24) if "tag" in item else None, blocks))
    return (label(value["title"], 120) if "title" in value else None), columns, checked


def montage_html(value, draw, names):
    """🗂 One figure whose cards sit on a responsive grid; draw(name, value) is the page's own dispatch."""
    title, columns, items = _montage_items(value, names)
    cards = []
    for corner, blocks in items:
        head = (tag("header", tag("span", corner, attrs={"class": "ui-tag"})),) if corner else ()
        cards.append(tag("article", *head, *(trusted_html(draw(name, block)) for name, block in blocks),
                         attrs={"class": "ui-card"}))
    caption = (tag("figcaption", title),) if title else ()
    return tag("figure", *caption, tag("div", *cards, attrs={"class": "ui-montage-grid"}),
               attrs={"class": "ui-montage", "style": f"--ui-montage-cols:{columns}"})


def montage_text(value, draw, names):
    """🖥️ The same montage as terminal text: numbered cards one after another, tag in brackets.
    A block without a text form keeps its value as JSON."""
    title, _columns, items = _montage_items(value, names)
    out = [f"🗂 {title}"] if title else []
    for mark, (corner, blocks) in zip(_MONTAGE_MARKS, items):
        out.append(f"── {mark}" + (f" [{corner}]" if corner else "") + " ──")
        for name, block in blocks:
            text = draw(name, block)
            out.append(json.dumps({name: block}, ensure_ascii=False) if text is None else text.rstrip("\n"))
    return "\n".join(out) + "\n"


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


def _hypothesis_plain(s, *, empty=False):
    import unicodedata

    if (not isinstance(s, str) or len(s) > 300 or (not empty and not s.strip())
            or any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp")
                   or unicodedata.bidirectional(c) in ("RLO", "LRO", "RLE", "LRE", "PDF") for c in s)):
        raise ValueError("hypothesis needs single-line plain text")
    return s


def _hypothesis_field_table(key, caption, entries, fields):
    import math

    if not isinstance(entries, list) or len(entries) > 200:
        raise ValueError("hypothesis fields must be lists of up to 200 entries")
    rows = []
    for entry in entries:
        allowed = {"id", "label", "unit"}
        if key == "arguments":
            allowed.add("value")
        if not isinstance(entry, dict) or entry.keys() - allowed:
            raise ValueError("invalid hypothesis entry")
        name = _hypothesis_plain(entry.get("id"))
        label = _hypothesis_plain(entry.get("label"))
        unit = _hypothesis_plain(entry.get("unit", ""), empty=True)
        if name in fields:
            raise ValueError("duplicate hypothesis id")
        fields[name] = (key, label, unit)
        row = [name, label, unit or "—"]
        if key == "arguments":
            arg = entry.get("value")
            if arg is None:
                arg = "未設定"
            elif type(arg) in (int, bool) or type(arg) is float and math.isfinite(arg):
                arg = json.dumps(arg)
            row.append(_hypothesis_plain(arg))
        rows.append(row)
    if not rows:
        return None
    headers = ["ID", "ラベル", "単位"] + (["値"] if key == "arguments" else [])
    return {"type": "table", "caption": caption, "headers": headers, "rows": rows}


def hypothesis_records(value, *, cases=None, timeline=None):
    """Expand a plan into portable blocks, optionally followed by a provider's observations.

    The caller supplies both the already computed rows and a trusted timeline_views
    provider. The document never selects a solver or calls its arguments.
    """
    required = {"title", "phenomenon", "variables", "axes"}
    optional = {"substance", "arguments", "conditions", "criterion"}
    if not isinstance(value, dict) or not required <= value.keys() <= required | optional:
        raise ValueError("invalid hypothesis fields")
    axes = value["axes"]
    if not isinstance(axes, dict) or set(axes) != {"x", "y"}:
        raise ValueError("hypothesis requires x and y")
    # The title is the plan's first row, not a heading: a fenced block cannot
    # see the outline it sits in, and a fixed <h2> skipped levels (h2 to h4).
    blocks = [{"type": "kv", "rows": [["検証計画", _hypothesis_plain(value["title"])]] + [
        [label, _hypothesis_plain(value[key])] for key, label in (
            ("substance", "仮説物質"), ("phenomenon", "仮説現象"),
            ("conditions", "比較条件"), ("criterion", "検証基準")) if key in value]}]
    fields = {}
    for key, caption in (("variables", "変数"), ("arguments", "引数")):
        table = _hypothesis_field_table(key, caption, value.get(key, []), fields)
        if table is not None:
            blocks.append(table)

    x, y = _hypothesis_plain(axes["x"]), _hypothesis_plain(axes["y"])
    if x == y or any(k not in fields or fields[k][0] != "variables" for k in (x, y)):
        raise ValueError("axes must reference two distinct variables")
    axis_rows = []
    for key, name in (("横軸", x), ("縦軸", y)):
        _, label, unit = fields[name]
        axis_rows.append([key, f"{label} ({unit})" if unit else label])
    blocks.insert(1, {"type": "kv", "rows": axis_rows})
    records = [{"blocks": blocks}]
    if (cases is None) != (timeline is None):
        raise ValueError("supply cases and a timeline provider together")
    if cases is not None:
        views = timeline(cases, x=x, x_label=fields[x][1], x_unit=fields[x][2],
                         y=y, label=fields[y][1], unit=fields[y][2])
        records.append({"multi-series": views["chart"]})
        records.extend({"terminal": screen} for screen in views["terminal"])
    return records


def _validate_fence_options(kinds, toon, markdown):
    kinds = dict(kinds or {})
    if kinds and (toon is None or any(not isinstance(name, str) or not name or not callable(callback)
                                      for name, callback in kinds.items())):
        raise ValueError("kinds require TOON and named callables")
    if toon is not None and not callable(getattr(markdown, "toon_fence_renderer", None)):
        raise TypeError("TOON rendering requires the Markdown toon_fence_renderer provider")
    return kinds


def _toon_fence_renderer(*, markdown, toon, kinds, blocks, blocks_renderer, ascii_artist, ascii_draw,
                         dragowing, chart_draw, math_draw, frame_prose, frame_terminal, caption_draw,
                         doc_block_draw, montage_draw, preview_draw, units):
    text_renderers = {"blocks": blocks_renderer} if blocks else {}
    if ascii_artist is not None:
        if text_renderers.keys() & set(ascii_artist.FIGURE_KINDS):
            raise ValueError("selected providers have conflicting TOON figure names")

        def figure(kind):
            def draw(body):
                return ascii_draw(_ascii_record(kind, json.loads(body), ascii_artist))
            return draw
        text_renderers.update({kind: figure(kind) for kind in ascii_artist.FIGURE_KINDS})
    if dragowing is not None:
        chart_kinds = tuple(dragowing.FIGURE_KINDS)
        if text_renderers.keys() & set(chart_kinds):
            raise ValueError("selected providers have conflicting TOON figure names")

        def source(_):
            return None

        def chart(kind):
            def draw(body):
                return chart_draw(json.dumps({"kind": kind, "args": json.loads(body)},
                                             ensure_ascii=False, allow_nan=False))
            return draw
        text_renderers.update({kind: chart(kind) if chart_draw is not None else source for kind in chart_kinds})
    value_renderers = {
        "math": lambda value: math_draw(_formula_markup(value, units)),
        "frame": lambda value: _frame(value, block, names, frame_prose, terminal=frame_terminal),
        "caption": caption_draw,
        "document-block": doc_block_draw,
        "montage": lambda value: montage_draw(value, block, names),
    }
    if blocks:
        value_renderers["hypothesis"] = lambda value: block("blocks", hypothesis_records(value)[0]["blocks"])
        value_renderers["preview"] = lambda value: preview_draw(value, block, names)
    if (text_renderers.keys() & value_renderers.keys()
            or kinds.keys() & (text_renderers.keys() | value_renderers.keys())):
        raise ValueError("selected providers have conflicting TOON figure names")
    names = text_renderers.keys() | value_renderers.keys() | kinds.keys()

    def block(name, value):
        if name in text_renderers:
            return text_renderers[name](json.dumps(value, ensure_ascii=False, allow_nan=False))
        return (value_renderers | kinds)[name](value)
    return markdown.toon_fence_renderer(
        toon,
        text_renderers=text_renderers,
        value_renderers=value_renderers | kinds,
        plain_renderer=lambda body: math_draw(formula_line(body, units)),
    )


_FIGURE_DRAWING = re.compile(
    r'(<figure class="dragowing-figure"(?: [^<>]*)?>)'
    r'(?=<svg\b|<img\b|<div class="dw-plot"(?: [^<>]*)?>\s*<svg\b|<div class="dw-scrub"(?: [^<>]*)?>)')
_SCRUB_PLOT_SVG = re.compile(r'<div class="dw-plot"(?: [^<>]*)?>\s*<svg\b')
_FIGURE_SIZE_CONTROL = ('<label class="ui-figure-size"><input type="checkbox" autocomplete="off">'
                        ' 原寸 / Full size</label>')


def _fit_figure(markup):
    """Opt one provider figure into fit/native display, without changing its bytes.

    A direct static SVG, a GIF image and an interactive scrub figure (its SVG
    inside ``.dw-plot``, wrapped in ``.dw-scrub`` with the read strip below it)
    all share the same host choice: fit the drawing to the screen by default,
    or check 原寸 / Full size for the native width in the figure's own
    scrollport. Only the opening tag gains the display marker and the control;
    the drawing, its geometry and its interaction markup stay exactly as the
    provider made them. A wrapping label avoids ids across separately rendered
    fragments and a native checkbox works with mouse, touch or the keyboard.
    Markup that is not a provider figure, or already carries the choice, is
    returned unchanged.
    """
    found = _FIGURE_DRAWING.match(markup)
    if not found or 'data-figure-display=' in found[1]:
        return markup
    if markup.startswith('<div class="dw-scrub"', found.end()) and not _SCRUB_PLOT_SVG.search(markup, found.end()):
        return markup
    return (found[1][:-1] + ' data-figure-display="fit">' + _FIGURE_SIZE_CONTROL
            + markup[found.end():])


def _figure_fit_requested(figure_display):
    if figure_display not in ("native", "fit"):
        raise ValueError("figure_display must be native or fit")
    return figure_display == "fit"


def fence_renderers(*, markdown=None, ascii_artist=None, dragowing=None, toon=None, figure_renderer=None, blocks=True,
                    kinds=None, moods=None, units=None, unit_si=None, figure_spacing="normal", figure_display="native"):
    """Return a fresh map of trusted callbacks for the selected providers.

    Unregistered fences remain the Markdown owner's responsibility. An optional
    trusted figure_renderer(spec, *, div_id) receives the validated figure and
    owns its rendering and module selection; otherwise use the provider's SVG.
    The figure_spacing default is passed to DRAgoWing; its authored spacing
    overrides the host default and it owns all drawing geometry.
    figure_display="fit" opts the host's figures into screen-only full-view
    scaling, with an accessible native-width choice: static SVG, GIF images
    and interactive scrub figures alike, including a custom figure_renderer's
    provider-shaped output. Print is unchanged.
    Markdown owns the optional named TOON fence and dispatch. The host supplies
    the explicit codec and selected HTML/value callbacks. blocks=False omits
    page blocks without importing the full PSWB host in lightweight editors.
    blocks="prose" accepts only text and table in native TOON, with Markdown
    links/images as words in those cells. No page host is imported.
    Optional kinds maps further TOON names to the caller's owners: each
    callback receives the decoded value and returns trusted HTML (for
    example a simulation that its owner computes and DRAgoWing draws). A
    name already taken by a selected provider is refused, not replaced.
    Optional units(text) is the caller's vocabulary of units (Aoi's
    unitcalc.is_unit): formulas and prose then set their units apart.
    Optional unit_si(unit, number, kind) (Aoi's unitcalc.si_base) adds what a
    unit is in SI base units after it, in prose.
    """
    if figure_renderer is not None and (dragowing is None or not callable(figure_renderer)):
        raise ValueError("figure_renderer requires a callable and a DRAgoWing provider")
    fit_figures = _figure_fit_requested(figure_display)
    kinds = _validate_fence_options(kinds, toon, markdown)
    if blocks == "prose":
        if toon is None or "blocks" in kinds:
            raise ValueError("prose blocks require TOON and reserve blocks")
        from .shared import prose_blocks_html
        inline = _sentences(markdown, "markdown_inline_to_html", prose_options(units, unit_si=unit_si))
        if inline is None:
            raise TypeError("prose blocks require the Markdown inline renderer")
        kinds["blocks"] = lambda value: prose_blocks_html(value, words=lambda text: inline(text, links=False))
        blocks = False

    renderers = {"mathml": mathml_block_html}
    if blocks:
        import pysaiyanweboo as ui
        from pswlib import page as pagelib
        inline = _sentences(markdown, "markdown_inline_to_html", prose_options(units, unit_si=unit_si))
        renderers["pswb-blocks"] = pagelib.page_fence_html if moods is None and inline is None else (
            lambda body: pagelib.page_fence_html(body if moods is None else _faces_by_mood(body, moods), inline=inline))
    if ascii_artist is not None:
        renderers["ascii-figure"] = ascii_artist.figure_fence_html
    charts = None
    if dragowing is not None:
        spacing = {} if figure_spacing == "normal" else {"spacing": figure_spacing}
        if figure_renderer is not None:
            sequence = count(1)

            def charts(body):
                markup = figure_renderer(
                    dragowing.figure_fence_spec(body, **spacing),
                    div_id=f"market-figure-{next(sequence)}",
                )
                return _fit_figure(markup) if fit_figures else markup
        else:
            if fit_figures:
                def charts(body):
                    return _fit_figure(dragowing.figure_fence_html(body, **spacing))
            else:
                charts = functools.partial(dragowing.figure_fence_html, **spacing) if spacing else dragowing.figure_fence_html
        renderers["dragowing-figure"] = charts
    if toon is not None:
        previews = count(1)
        renderers["toon"] = _toon_fence_renderer(
            markdown=markdown, toon=toon, kinds=kinds, blocks=blocks,
            blocks_renderer=renderers.get("pswb-blocks"),
            ascii_artist=ascii_artist,
            ascii_draw=(lambda record: _round_faces(ascii_artist.figure_fence_html(
                json.dumps(record, ensure_ascii=False, allow_nan=False)))) if ascii_artist is not None else None,
            dragowing=dragowing, chart_draw=charts,
            math_draw=mathml_block_html,
            # Registering a named fence does not require a Markdown prose
            # renderer until the selected frame actually contains prose.
            frame_prose=lambda text: markdown.markdown_to_html(text, **prose_options(units, unit_si=unit_si)), frame_terminal=False,
            caption_draw=lambda value: caption_html(value, markdown=markdown),
            doc_block_draw=lambda value: document_block_html(value, markdown=markdown, units=units, unit_si=unit_si),
            montage_draw=montage_html,
            preview_draw=lambda value, draw, names: preview_html(value, draw, names, id=f"market-preview-{next(previews)}"),
            units=units,
        )
    return renderers


def terminal_fence_renderers(*, markdown=None, ascii_artist=None, dragowing=None, toon=None, blocks=True,
                             kinds=None, color=True, width=80, moods=None, units=None, unit_si=None):
    """Return the terminal counterparts of fence_renderers for markdown_to_terminal.

    The same document and providers as the HTML page, each drawn by its owner:
    ascii_artist figures as ANSI (or plain text without color) through
    figure_render, DRAgoWing charts through figure_fence_text (with the selected
    ascii_artist for tables and width), page blocks
    through page_fence_text, captions through caption_text and math through
    Ironmate's mathml_text (vendored here). A DRAgoWing without
    figure_fence_text keeps its charts as source (the callback returns None).
    Optional kinds map further TOON names to the caller's owners; each
    callback receives the decoded value and returns text or None.
    """
    kinds = _validate_fence_options(kinds, toon, markdown)
    target = "ansi" if color else "text"
    def painted(markup):   # a unit in a formula takes the color Markdown gives a unit in a sentence
        return mathml_text(markup, lambda unit: markdown.markdown_inline_to_terminal(f"[{unit}]{{unit}}", bracketed_spans=True))
    math = painted if color and units else mathml_text
    renderers = {"mathml": math}
    if blocks:
        import pysaiyanweboo as ui
        from pswlib import page as pagelib
        inline = _sentences(markdown, "markdown_inline_to_terminal", {"color": color, **prose_options(units, terminal=True, unit_si=unit_si)})

        def page(body):
            return pagelib.page_fence_text(body if moods is None else _faces_by_mood(body, moods), width=width, inline=inline)
        renderers["pswb-blocks"] = page
    if ascii_artist is not None:
        renderers["ascii-figure"] = ascii_artist.figure_fence_renderer(target, width=width)
    charts = None
    if dragowing is not None and callable(getattr(dragowing, "figure_fence_text", None)):
        def charts(body):
            return dragowing.figure_fence_text(body, width=width, ascii_artist=ascii_artist)
        renderers["dragowing-figure"] = charts
    if toon is not None:
        renderers["toon"] = _toon_fence_renderer(
            markdown=markdown, toon=toon, kinds=kinds, blocks=blocks,
            blocks_renderer=renderers.get("pswb-blocks"),
            ascii_artist=ascii_artist,
            ascii_draw=(lambda record: ascii_artist.figure_render(record, target, width=width)) if ascii_artist is not None else None,
            dragowing=dragowing, chart_draw=charts,
            math_draw=math,
            frame_prose=lambda text: markdown.markdown_to_terminal(text, color=color, width=width, **prose_options(units, terminal=True, unit_si=unit_si)),
            frame_terminal=True,
            caption_draw=lambda value: caption_text(value, markdown=markdown, color=color, width=width),
            doc_block_draw=lambda value: document_block_text(value, markdown=markdown, color=color, width=width, units=units, unit_si=unit_si),
            montage_draw=montage_text,
            preview_draw=preview_text, units=units,
        )
    return renderers


def render_terminal(source, *, markdown, ascii_artist=None, dragowing=None, toon=None, kinds=None,
                    color=True, width=80, moods=None, units=None, unit_si=None):
    """The terminal counterpart of render_document: the same Markdown source,
    drawn by Markdown's markdown_to_terminal with terminal_fence_renderers."""
    renderers = terminal_fence_renderers(
        markdown=markdown, ascii_artist=ascii_artist, dragowing=dragowing,
        toon=toon, kinds=kinds, color=color, width=width, moods=moods, units=units, unit_si=unit_si,
    )
    return markdown.markdown_to_terminal(source, color=color, width=width, fence_renderers=renderers, **prose_options(units, terminal=True, unit_si=unit_si))


# A native Markdown table (including the optional caption) is the provider's
# bare table, with its generated line breaks. PSWB and figure providers keep
# their own classified tables; a code sample is escaped and is not a table.
_MARKDOWN_TABLE = re.compile(
    r'(?P<literal><!--.*?-->|<(?P<raw>script|style|textarea|pre)\b[^>]*>.*?</(?P=raw)\s*>)|'
    r'(?P<wrapped><div class="ui-shell-scroll" data-ui-scroll="table"[^>]*>\s*)?'
    r'(?P<table><table>\n(?:<caption>.*?</caption>\n)?<thead>\n(?:(?!</table>).)*?</table>)',
    re.S,
)


def scroll_markdown_tables(fragment):
    """Use the existing host scroll region, leaving the table itself unchanged.

    Apply at the screen host boundary, after all fences have rendered. It is
    idempotent for a table already wrapped by parts.scroll_html. The portable
    Markdown and terminal outputs and the provider-owned table remain intact.
    """
    from pswlib.shared import scroll_html
    return _MARKDOWN_TABLE.sub(
        lambda match: match[0] if match["literal"] or match["wrapped"] else scroll_html(match["table"], kind="table", label="表"),
        fragment,
    )


def table_scroll_css():
    """Screen layout of native Markdown tables; also preload for live editing.

    Lay out columns at their intrinsic width inside the existing scroll region,
    not as equal-width columns. Print retains the document's table layout.
    """
    scope = '.ui-shell-scroll[data-ui-scroll="table"]:has(>table:not([class]))'
    table = scope + '>table:not([class])'
    # Only opted-in screen tables receive the common presets. Normal is explicit
    # here because a hosted document may otherwise use the UA's 1px cell pad
    # instead of Markdown's normal padding. Inline cell padding still wins.
    spaced = table + ':not([style],[data-table-spacing])'
    spacing = ''
    for name, gap, pad in (("narrow", "0", ".125em .25em"), ("normal", "1em", ".4em .8em"), ("wide", "1.5em", ".6em 1.2em")):
        root = f':root:is([data-ui-table-spacing={name}],:not([data-ui-table-spacing]):has([data-ui-table-spacing-switch][data-default={name}])) '
        spacing += root + spaced + '{margin-block:' + gap + ';--ui-native-table-cell-padding:' + pad + '}' + root + spaced + ' :is(th,td){padding:var(--ui-native-table-cell-padding)}'
    return (
        '@media screen{' + scope + '{min-width:0;max-width:100%;overflow-x:auto;overscroll-behavior-x:contain}'
        + table + '{width:max-content;min-width:100%;max-width:none;table-layout:auto}'
        + table + ' :is(th,td){white-space:normal;overflow-wrap:normal;word-break:normal}' + spacing + '}'
        '@media print{' + scope + '{overflow:visible}}'
    )


def fragment_css(fragment, *, ascii_artist=None, theme="github-like", figure_display="native"):
    """Return host styles for rendered rich blocks, without re-rendering them.

    Add external-provider styles only when their generated markup is present.
    DRAgoWing keeps ownership of figure geometry; the host keeps the drawing (an inline SVG, a GIF image, or an
    interactive scrub figure) at native width in a locally scrolling figure instead of shrinking labels, unless
    the host opts figures into a screen-only fit view with a native-size control.
    Live hosts can declare figure_display="fit" before their first drawing is
    inserted, even when the initial fragment contains no figures. The same
    provider styles are included once, just as for a pre-rendered fit figure.
    """
    fit_figures = _figure_fit_requested(figure_display) or 'data-figure-display="fit"' in fragment
    import pysaiyanweboo as ui
    from pswlib import page as pagelib
    css = pagelib.page_fragment_css(fragment)
    if 'data-ui-scroll="table"' in fragment and '<table>' in fragment:
        css += table_scroll_css()
    if 'class="ui-caption"' in fragment:
        css += caption_css()
    if ascii_artist is not None and 'class="ui-flow' in fragment:
        css += ascii_artist.flow_fragment_css(theme=theme)
    if 'class="dragowing-figure"' in fragment or fit_figures:
        css += (
            "figure.dragowing-figure{box-sizing:border-box;max-width:100%;margin:16px 0;"
            "overflow-x:auto;border:1px solid var(--ui-border);border-radius:8px}"
            "figure.dragowing-figure[data-figure-spacing=narrow]{margin:4px 0}"
            "figure.dragowing-figure[data-figure-spacing=wide]{margin:24px 0}"
            "figure.dragowing-figure :is(img,svg){display:block;max-width:none!important}"
        )
    if fit_figures:
        css += (
            '@media screen{figure.dragowing-figure[data-figure-display=fit]{min-width:0;overscroll-behavior-x:contain}'
            'figure.dragowing-figure[data-figure-display=fit] .dw-plot{max-width:100%;min-width:0}'
            'figure.dragowing-figure[data-figure-display=fit]>:is(svg,img),'
            'figure.dragowing-figure[data-figure-display=fit] .dw-plot>svg{max-width:100%!important;height:auto}'
            'figure.dragowing-figure[data-figure-display=fit]:has(>.ui-figure-size>input:checked) .dw-plot{max-width:none}'
            'figure.dragowing-figure[data-figure-display=fit]:has(>.ui-figure-size>input:checked)>:is(svg,img),'
            'figure.dragowing-figure[data-figure-display=fit]:has(>.ui-figure-size>input:checked) .dw-plot>svg'
            '{max-width:none!important}'
            '.ui-figure-size{display:flex;align-items:center;gap:8px;position:sticky;left:0;'
            'box-sizing:border-box;min-height:44px;width:max-content;max-width:100%;padding:0 8px;cursor:pointer}'
            '.ui-figure-size>input{flex:none;inline-size:20px;block-size:20px;accent-color:var(--ui-accent)}'
            '.ui-figure-size:focus-within{outline:2px solid var(--ui-accent);outline-offset:-2px}}'
            '@media print{.ui-figure-size{display:none}}'
        )
    if 'class="ui-preview"' in fragment:
        css += preview_css()
    if 'class="ui-montage"' in fragment:
        css += _MONTAGE_CSS
    return css


_NAV_SECTIONS = re.compile(r'<nav class="ui-navbar"[^>]* data-ui-look="[^"]*\bsections\b[^"]*"[^>]*>.*?</nav>', re.S)
_NESTS = re.compile(r"<(/?)(?:article|aside|blockquote|details|div|figure|form|label|li|nav|ol|section|table|ul)\b")


def nav_sections(fragment):
    """🧭 A rendered document whose first ``nav`` has ``look: sections`` shows one section at a time: from each heading the nav's
    links name to the next one named (or the next ``h1``), each a native ``<details>`` of one ``name``, so the browser closes the
    last as a link, a #address or its own search opens another, and no script runs. 📖 全部開く shows them all, and so does paper.
    What stands before the first named heading always shows, and a heading inside another box starts no section. Any other
    document comes back as it is. A host that scrolls to a heading itself opens the ``details`` around it first."""
    nav = _NAV_SECTIONS.search(fragment)
    if not nav:
        return fragment
    rest = fragment[nav.end():]
    last = re.search(r"<h1\b[^>]* id=", rest)
    body, after = (rest[:last.start()], rest[last.start():]) if last else (rest, "")
    named = {}
    for at, row in enumerate(re.findall(r"<li>(.*?)</li>", nav[0], re.S), 1):
        link = re.match(r'<a href="#([^"]+)"', row)
        if link:
            named.setdefault(link[1], (at, re.sub(r"<[^>]+>", "", row)))
    nests, depth, cuts = _NESTS.finditer(body), 0, []
    nest = next(nests, None)
    for heading in re.finditer(r'<h[2-6]\b[^>]* id="([^"]+)"', body):
        while nest and nest.start() < heading.start():
            depth += -1 if nest[1] else 1
            nest = next(nests, None)
        if not depth and heading[1] in named:
            cuts.append((heading.start(), *named.pop(heading[1])))
    if len(cuts) < 2:
        return fragment
    name = "ui-nav-" + hashlib.sha256(nav[0].encode("utf-8")).hexdigest()[:8]
    ends = [cut[0] for cut in cuts[1:]] + [len(body)]
    return (fragment[:nav.start()] + '<div class="ui-nav-sections">' + nav[0]
            + f'<input type="checkbox" class="ui-nav-every" id="{name}-all"><label class="ui-nav-all" for="{name}-all">📖 全部開く</label>' + body[:cuts[0][0]]
            + "".join(f'<details class="ui-nav-section" name="{name}" data-ui-nav-at="{at}"{"" if number else " open"}><summary>{label}</summary>'
                      f"{body[start:end]}</details>" for number, ((start, at, label), end) in enumerate(zip(cuts, ends)))
            + "</div>" + after)


def render_document(source, *, markdown, ascii_artist=None, dragowing=None, toon=None,
                    theme="github-like", figure_renderer=None, title="RenderMarket", cards=(), kinds=None, moods=None, units=None, unit_si=None,
                    figure_spacing="normal", figure_display="native"):
    """Delegate Markdown parsing and provider validation; compose the PSWB host.

    Pass canonical provider modules explicitly. Module selection stays with
    the caller's optional figure_renderer. Each invocation has its own IDs.
    Supply toon=toon_format to accept TOON as the rich-block input format.
    Optional cards are up to eight (plain title, Markdown source) pairs.
    Their bodies precede source, in the existing responsive UI grid.
    Optional kinds are the caller's further TOON names (see fence_renderers).
    Optional moods(word) answers the emoji of a face block's mood word.
    Optional units(text) says whether a text is a unit (see fence_renderers).
    Optional figure_spacing is the host default for drawings, not an authored override.
    Optional figure_display="fit" enables the figure screen-size choice.
    """
    from pswlib import parts as partslib  # 🧱 #710: page parts live in pswlib/parts.py
    import pysaiyanweboo as ui
    from pswlib import page as pagelib
    if not isinstance(cards, (list, tuple)) or len(cards) > 8 or any(
        not isinstance(card, (list, tuple)) or len(card) != 2
        or not isinstance(card[0], str) or not card[0].strip()
        or not isinstance(card[1], str) for card in cards
    ):
        raise ValueError("cards require up to eight (title, Markdown source) pairs")
    renderers = fence_renderers(
        markdown=markdown, ascii_artist=ascii_artist, dragowing=dragowing,
        toon=toon, figure_renderer=figure_renderer, kinds=kinds, moods=moods, units=units, unit_si=unit_si,
        figure_spacing=figure_spacing, figure_display=figure_display,
    )
    def fragment(text):
        return markdown.markdown_to_html(text, fence_renderers=renderers, **prose_options(units, unit_si=unit_si))

    body = ""
    if cards:
        body = tag("div", *(trusted_html(partslib.card(title=heading, trusted_html=fragment(text)))
                            for heading, text in cards), attrs={"class": "ui-grid"})
    body += fragment(source)
    body = scroll_markdown_tables(body)
    # Each figure carries its own <style>; keep every shared block once per
    # page through its owner (a provider without figure_css_once is left as is).
    for provider in (ascii_artist, dragowing):
        once = getattr(provider, "figure_css_once", None)
        if callable(once):
            body = once(body)
    from pswlib import theme as themelib  # 🎨 #710: themes live in pswlib/theme.py
    css = themelib.core_css(theme) + fragment_css(body, ascii_artist=ascii_artist, theme=theme)
    if ' class="md-' in body or "<mark>" in body:   # 🖍️ Markdown owns span, unit and semantic mark colors
        css += markdown.span_stylesheet()
    # Native Markdown blocks share the same narrow-page contract as rich
    # figures and MathML. Code and native Markdown tables scroll in place;
    # the fallback/print table layout and long prose stay within the page.
    css += (
        "main.ui-page{min-width:0;overflow-wrap:anywhere}"
        "main.ui-page pre{max-width:100%;overflow-x:auto}"
        "main.ui-page table{width:100%;max-width:100%;table-layout:fixed}"
    )
    return pagelib.render_document(
        title=title, theme=theme, css=css,
        trusted_html=tag("main", trusted_html(body), attrs={"class": "ui-page"}),
    )
