"""Page parts: highlights, annotations, badges, cards, component states, catalogs, tables, records, notices, facets, routes, scroll and toast, parameter controls, keyboard and trackpad, the toolbar, the seed dial and the curl panel, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.parts``.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import re
import zlib
from html import escape
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import quote, urlsplit

from pswlib.assets import asset_text
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import forms as formslib  # 📝 #710: form controls live in pswlib/forms.py
from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
from pswlib import theme as themelib  # 🎨 #710: themes live in pswlib/theme.py
from pswlib import shared as sharedlib  # 🧩 #710: shared helpers live in pswlib/shared.py
from pswlib.shared import scroll_html  # pure markup also used in lightweight RenderMarket rooms
from pswlib.theme import THEMES, PARTS_THEMES, REGISTERED_THEMES

def highlight_html(text: str, phrases: Sequence[str] = (), *, tone: str = "accent", shape: str = "marker") -> str:
    """🖍️ Text with its key phrases under a marker pen (#269 投稿3-12): each occurrence of each phrase (case as written, the longest
    first, never overlapping) becomes ``<mark class="ui-highlight">``; with no phrases the whole text is marked. The text is escaped.
    highlight.css mixes the theme's accent (``tone="warn"``: ``--ui-danger``) into the background, so the words keep the theme's
    text colour and contrast, a marker broken over two lines is drawn on both, and forced-colors mode uses Mark/MarkText. ``shape="circle"``
    (✍️ an annotation) draws a still oval line around each phrase instead of the marker, in the same colour, on each line it breaks over. No script, no motion."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("highlighted text is a nonempty string")
    if tone not in ("accent", "warn"):
        raise ValueError('a highlight tone is "accent" or "warn"')
    if shape not in ("marker", "circle"):
        raise ValueError('a highlight shape is "marker" or "circle"')
    if not isinstance(phrases, (list, tuple)) or not all(isinstance(p, str) and p for p in phrases):
        raise ValueError("phrases are a list of non-empty strings")
    tag = ('<mark class="ui-highlight"' + ("" if tone == "accent" else ' data-ui-tone="warn"')
           + ("" if shape == "marker" else ' data-ui-shape="circle"') + ">")
    if not phrases:
        return f"{tag}{escape(text)}</mark>"
    pattern = re.compile("(" + "|".join(re.escape(p) for p in sorted(set(phrases), key=len, reverse=True)) + ")")
    return "".join(f"{tag}{escape(part)}</mark>" if i % 2 else escape(part) for i, part in enumerate(pattern.split(text)))

# --- ✍️ Still annotations (#269 注釈): a leader line to a short note, corner brackets around a part, a still arrow; the circle is highlight_html(shape="circle") ---
# All in the flow of the page (nothing laid over other content, so nothing takes a tap meant for it); the drawn parts are aria-hidden and
# pointer-events:none, and the words (the note, an arrow's label) are ordinary text a screen reader reads. No script and no motion.
ANNOTATION_SIDES = ("right", "left", "above", "below")

ARROW_DIRECTIONS = {"right": 0, "down": 90, "left": 180, "up": 270}

def leader_html(trusted_html: str, note: str, *, side: str = "right", id: str | None = None) -> str:
    """✍️ A leader line from a part of the page (``trusted_html``, the caller's markup) to a short ``note`` on ``side`` (right, left, above or
    below): the part, a still line and the note (``role="note"``, escaped text) stand side by side in the flow, so
    the note is read after the part and nothing covers it. On a narrow screen the note wraps in its own width, and when the part leaves no
    room for it the note moves to the next line; it never spills out."""
    if not isinstance(trusted_html, str) or not trusted_html:
        raise ValueError("a leader's part is trusted HTML text")
    if not isinstance(note, str) or not note.strip():
        raise ValueError("a leader's note is some text")
    if side not in ANNOTATION_SIDES:
        raise ValueError(f"a leader's side is one of {', '.join(ANNOTATION_SIDES)}")
    identity = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    return (f'<span class="ui-leader" data-ui-leader-side="{side}"{identity}><span class="ui-leader-part">{trusted_html}</span>'
            f'<span class="ui-leader-line" aria-hidden="true"></span><span class="ui-leader-note" role="note">{escape(note)}</span></span>')

def brackets_html(trusted_html: str, *, label: str | None = None, block: bool = False, id: str | None = None) -> str:
    """✍️ Corner brackets (かぎ括弧) at the four corners of a part (``trusted_html``): drawn as the box's own background, so there is no element
    over the part and every tap reaches it. ``label`` names it as a group for screen readers (else it is a plain span); ``block`` makes it a
    block (``div``) instead of an inline box."""
    if not isinstance(trusted_html, str) or not trusted_html:
        raise ValueError("bracketed content is trusted HTML text")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError("a bracket label is some text or None")
    if type(block) is not bool:
        raise ValueError("block is True or False")
    tag, identity = ("div" if block else "span"), (f' id="{sharedlib._element_id(id)}"' if id is not None else "")
    named = f' role="group" aria-label="{escape(label, quote=True)}"' if label is not None else ""
    return f'<{tag} class="ui-brackets"{named}{identity}>{trusted_html}</{tag}>'

def arrow_html(direction: str = "right", *, label: str | None = None, id: str | None = None) -> str:
    """✍️ A still arrow pointing ``direction`` (right, down, left or up): an aria-hidden SVG in the accent colour, with ``label`` (escaped) as
    visible text beside it, read by a screen reader; with no label the arrow is decoration only (aria-hidden as a whole)."""
    if direction not in ARROW_DIRECTIONS:
        raise ValueError(f"an arrow's direction is one of {', '.join(ARROW_DIRECTIONS)}")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError("an arrow's label is some text or None")
    identity = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    turn = ARROW_DIRECTIONS[direction]
    svg = (f'<svg class="ui-arrow-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><g transform="rotate({turn} 12 12)">'
           '<path d="M3 12H19M13 6L19 12L13 18"/></g></svg>')
    words = "" if label is None else f'<span class="ui-arrow-label">{escape(label)}</span>'
    hidden = ' aria-hidden="true"' if label is None else ""
    return f'<span class="ui-arrow" data-ui-arrow="{direction}"{hidden}{identity}>{svg}{words}</span>'

def badge(text: str, *, status: str | None = None) -> str:
    """Escaped badge/tag using the stable v1 .ui-tag class; ``status`` (``pass``, ``fail`` or ``changed``) adds its ``ui-*`` colour."""
    if status not in (None, "pass", "fail", "changed"):
        raise ValueError("a badge status is pass, fail or changed")
    return f'<span class="ui-tag{" ui-" + status if status else ""}">{escape(text)}</span>'

def count_badge_html(icon: str, count: int, *, label: str, id: str | None = None, name: str = "{label}、{count}件") -> str:
    """🔔 An icon with a count on it (#269 投稿 2-13): the count is written as given (never rounded or capped). The accessible
    name comes from ``name`` (default ``{label}、{count}件``), so a screen reader hears how many; the icon is aria-hidden. CSS only."""
    if type(count) is not int or count < 0:
        raise ValueError("a count is an integer of 0 or more")
    if not all(isinstance(text, str) and text.strip() for text in (icon, label)):
        raise ValueError("a count badge needs an icon and a label")
    if not isinstance(name, str) or "{label}" not in name or "{count}" not in name or not name.strip():
        raise ValueError("a count badge name is a pattern with {label} and {count}")
    identity = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    spoken = escape(name).replace("{count}", str(count)).replace("{label}", escape(label))
    return (f'<span class="ui-count-badge"{identity}>'
            f'<span class="ui-count-badge-icon" aria-hidden="true">{escape(icon)}</span>'
            f'<span class="ui-visually-hidden">{spoken}</span>'
            f'<span class="ui-count-badge-count" aria-hidden="true">{count}</span></span>')

def revision_html(old: str, new: str, *, old_label: str = "旧", new_label: str = "新", id: str | None = None) -> str:
    """✏️ The old value struck through and the new value beside it (#269 投稿 3-17): a ``<del>`` and an ``<ins>``. A visually hidden
    label on each so a screen reader tells them apart (browsers often do not announce del/ins themselves). Text is escaped. CSS only."""
    if not isinstance(old, str) or not isinstance(new, str):
        raise ValueError("a revision's old and new values are text")
    for name, text in (("old_label", old_label), ("new_label", new_label)):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"a revision's {name} is some text")
    identity = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    return (f'<span class="ui-revision"{identity}>'
            f'<del><span class="ui-visually-hidden">{escape(old_label)}: </span>{escape(old)}</del>'
            f' <ins><span class="ui-visually-hidden">{escape(new_label)}: </span>{escape(new)}</ins></span>')

def card(
    text: str = "", *, title: str | None = None, trusted_html: str | None = None, heading_level: int = 2
) -> str:
    """Escaped text or trusted HTML container using the stable v1 .ui-card class.

    ``heading_level`` (1-6) sets the title element so the card fits the page outline.
    Pass either ``text`` or ``trusted_html``, not both.
    """
    if type(heading_level) is not int or not 1 <= heading_level <= 6:
        raise ValueError("heading_level must be an integer from 1 to 6")
    if trusted_html is not None and text:
        raise ValueError("pass either text or trusted_html, not both")
    heading = f"<h{heading_level}>{escape(title)}</h{heading_level}>" if title else ""
    body = escape(text) if trusted_html is None else trusted_html
    return f'<article class="ui-card">{heading}{body}</article>'

def parts_document(*, spec: Any = None, layouts: Any = None, themes: Sequence[str] = PARTS_THEMES) -> str:
    """The visual-regression baseline: one page showing every block of a ``pswb-page/1`` spec (default: the ``page``
    example, which uses every block kind) under every theme, each in its own sandboxed ``srcdoc`` frame with the
    layout presets (default: ``page-layouts``) switchable inside. BrowserTestKit screenshots it per commit and a
    consumer compares its own page against the frame that uses its theme. No network, no scripts."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import site as sitelib  # 🏠 #710: EXAMPLES lives in pswlib/site.py
    spec = sitelib.EXAMPLES["page"] if spec is None else spec
    layouts = sitelib.EXAMPLES["page-layouts"] if layouts is None else layouts
    frames = []
    for theme in themes:
        if theme not in PARTS_THEMES and theme not in REGISTERED_THEMES:
            raise ValueError(f"unknown theme: {theme!r}")
        inner = pagelib.page_document({**spec, "theme": theme}, layouts=layouts)
        frames.append(f'<section class="ui-parts-frame" id="theme-{theme}"><h2>{escape(theme)}</h2>'
                      f'<iframe title="{escape(theme, quote=True)}" sandbox="allow-same-origin" loading="lazy" '
                      f'srcdoc="{escape(inner, quote=True)}"></iframe></section>')
    nav = " · ".join(f'<a href="#theme-{escape(theme, quote=True)}">{escape(theme)}</a>' for theme in themes)
    body = ('<main class="ui-page ui-parts"><h1 class="ui-title">Parts × themes × layouts</h1>'
            f'<p class="ui-muted">Every block of <code>pswb-page/1</code> under every theme; the layout radios inside each frame '
            f'switch its presets. Screenshot this page to see a change before it reaches a consumer.</p><p>{nav}</p>'
            + "".join(frames) + "</main>")
    css = (sourceslib.bundled_css() + ".ui-parts{--ui-max:1280px}.ui-parts-frame{margin:var(--ui-space) 0}.ui-parts-frame h2{margin:0 0 .25rem}"
           ".ui-parts-frame iframe{width:100%;height:720px;border:1px solid var(--ui-border);background:#fff}")
    return pagelib.render_document(trusted_html=body, title="PySaiyanWeBoo parts", css=css)

STATE_COMPONENTS = ("card", "field", "list")

STATE_NAMES = ("empty", "error", "long-title", "narrow")

STATE_NARROW_WIDTH = 320

_STATE_LONG_TITLE = ("Quarterly_report_of_the_regional_sequencing_consortium_without_any_break "
                     "とても長い日本語のタイトルでも途中で折り返して最後まで読める見本です")

_STATE_TITLES = {"card": "Inbox", "field": "Display name", "list": "Reading list"}

_STATE_NOTES = {
    "card": {"empty": "Nothing here yet.", "error": "Could not load the inbox: the server did not answer.",
             "long-title": "Three messages are waiting.", "narrow": "Three messages are waiting."},
    "field": {"empty": "Nothing entered yet.", "error": "Enter a name before saving.",
              "long-title": "Shown on your profile.", "narrow": "Shown on your profile."},
    "list": {"empty": "No links saved yet.", "error": "Could not load the links: the server did not answer.",
             "long-title": "", "narrow": ""},
}

_STATE_LIST_LINKS = ("Read later", "Archive")

_STATE_ACTIONS = {"empty": "Add the first item", "error": "Try again"}      # the other states: Save on a field, Open elsewhere

_STATE_SUMMARIES = {
    "empty": "Nothing to show yet: the sample says so and offers the first action.",
    "error": "Something failed: the sample says what and offers a retry.",
    "long-title": "A very long title, Japanese included, wraps instead of overflowing.",
    "narrow": "A 320px frame: nothing is wider than the frame.",
}

def state_samples() -> list[dict[str, Any]]:
    """The component state samples as data: one entry per component and state, in the order they are drawn.

    Each entry names the sample's element (``id`` and the same ``selector``, ``data-ui-component`` and ``data-ui-state``) and
    its ``width`` (``STATE_NARROW_WIDTH`` for the narrow state, else ``None``: the sample takes the width it is given). A
    checker walks this list instead of scraping the page; every sample holds real controls and text (a button, an input, links,
    a heading and a message) that a contrast or tap-target check can measure."""
    return [{"id": f"state-{component}-{state}", "selector": f"#state-{component}-{state}", "component": component,
             "state": state, "width": STATE_NARROW_WIDTH if state == "narrow" else None}
            for component in STATE_COMPONENTS for state in STATE_NAMES]

def state_sample_html(component: str, state: str, *, heading_level: int = 3) -> str:
    """One component in one state: ``component`` is one of ``STATE_COMPONENTS`` (card, field, list) and ``state`` one of
    ``STATE_NAMES`` (empty, error, long-title, narrow). The element is ``id="state-COMPONENT-STATE"`` with
    ``data-ui-component`` and ``data-ui-state`` (and ``data-ui-width="320"`` for narrow, whose frame is 320px wide at most).
    The error message is an alert, the field's input is marked invalid and points at its message, and every control is at
    least 44px high."""
    if component not in STATE_COMPONENTS or state not in STATE_NAMES:
        raise ValueError(f"unknown state sample: {component!r} {state!r}")
    key = f"state-{component}-{state}"
    title = _STATE_LONG_TITLE if state == "long-title" else _STATE_TITLES[component]
    note = _STATE_NOTES[component][state]
    action = formslib.button(_STATE_ACTIONS.get(state, "Save" if component == "field" else "Open"))
    if state == "error":
        shown = "" if component == "field" else controlslib.status_html(note, tone="error")       # a field's message is its input's own
    else:
        shown = f'<p class="ui-muted">{escape(note)}</p>' if state == "empty" else (f"<p>{escape(note)}</p>" if note else "")
    if component == "card":
        body = card(title=title, trusted_html=shown + action, heading_level=heading_level)
    elif component == "field":
        field = formslib.input_field(id=f"{key}-input", label=title, value="" if state in ("empty", "error") else "Mika",
                            error=note if state == "error" else None)
        body = f'<div class="ui-state-field">{field}{shown}{action}</div>'
    else:
        links = ('<ul class="ui-state-list">' + "".join(f'<li><a href="#{key}">{escape(label)}</a></li>' for label in _STATE_LIST_LINKS)
                 + "</ul>") if state in ("long-title", "narrow") else action
        body = f"<h{heading_level}>{escape(title)}</h{heading_level}>{shown}{links}"
    width = f' data-ui-width="{STATE_NARROW_WIDTH}"' if state == "narrow" else ""
    return (f'<div class="ui-state-sample" id="{key}" role="group" aria-label="{component} · {state}" '
            f'data-ui-component="{component}" data-ui-state="{state}"{width}>'
            f'<div class="ui-state-frame{" ui-state-narrow" if state == "narrow" else ""}">'
            f'<p class="ui-state-name ui-muted">{component} · {state}</p>{body}</div></div>')

def state_samples_html(*, heading_level: int = 3) -> str:
    """Every state sample under one heading, with an index of links to them (``data-ui-state-index``; each link names its
    sample in ``data-ui-sample``) and the samples in a grid. Script-free; the sheet is ``css_source("states.css")``."""
    samples = state_samples()
    index = "".join(f'<li><a href="#{sample["id"]}" data-ui-sample="{sample["id"]}">{sample["component"]} · {sample["state"]}</a></li>'
                    for sample in samples)
    return (f'<section class="ui-states" id="states" data-ui-state-samples><h{heading_level}>Component states</h{heading_level}>'
            '<p class="ui-muted">Each component empty, in error, with a very long title (Japanese too) and in a 320px frame. Every sample has a stable '
            'id and data-ui-component / data-ui-state, so a check can find it and measure its text, contrast and tap targets.</p>'
            f'<nav aria-label="Component states"><ul class="ui-state-index" data-ui-state-index>{index}</ul></nav>'
            '<div class="ui-state-grid">'
            + "".join(state_sample_html(sample["component"], sample["state"], heading_level=heading_level + 1) for sample in samples)
            + "</div></section>")

def state_catalog() -> dict[str, Any]:
    """The state samples as a ``pswb-catalog/1`` spec: one item per component and state, naming it (``component``, ``state``),
    for ``catalog_document``."""
    return {"schema": "pswb-catalog/1", "title": "Component states",
            "description": "Each component empty, in error, with a very long title and in a 320px frame.",
            "items": [{"id": sample["id"], "title": f'{sample["component"]} · {sample["state"]}', "category": sample["component"],
                       "summary": _STATE_SUMMARIES[sample["state"]], "component": sample["component"], "state": sample["state"]}
                      for sample in state_samples()]}

def _catalog_mapping(value: Any, required: set[str], optional: set[str], label: str) -> dict:
    if not isinstance(value, dict) or not required <= value.keys() or value.keys() - required - optional:
        raise ValueError(f"invalid {label} fields")
    return value

def _catalog_item_html(item: Any, seen: set[str], samples: list[str]) -> tuple[str, str]:
    _catalog_mapping(item, {"id", "title"}, {"summary", "category", "details", "links", "component", "state"}, "item")
    identity = sharedlib._element_id(sharedlib._spec_text(item["id"], "item id", limit=128, required=True))
    if identity in seen:
        raise ValueError("duplicate item id")
    seen.add(identity)
    heading = sharedlib._spec_text(item["title"], "item title", limit=200, required=True)
    summary = sharedlib._spec_text(item.get("summary", ""), "summary")
    category = sharedlib._spec_text(item.get("category", ""), "category", limit=100)
    extra = sharedlib._spec_text(item.get("details", ""), "details", limit=16000)
    links = item.get("links", [])
    if not isinstance(links, list) or len(links) > 32:
        raise ValueError("links must be a list of at most 32 entries")
    if ("component" in item) != ("state" in item):
        raise ValueError("component and state go together")
    sample = ""
    if "component" in item:
        sample = state_sample_html(item["component"], item["state"])
        if sample in samples:
            raise ValueError("duplicate state sample")
        samples.append(sample)
    rendered_links = []
    for link in links:
        _catalog_mapping(link, {"label", "href"}, set(), "link")
        label = sharedlib._spec_text(link["label"], "link label", limit=200, required=True)
        target = sharedlib._spec_href(link["href"])
        rendered_links.append(f'<li><a href="{escape(target, quote=True)}">{escape(label)}</a></li>')
    content = ((badge(category) if category else "") + f'<p>{escape(summary)}</p>' + sample
               + (formslib.details(heading, extra) if extra else "")
               + ("<ul>" + "".join(rendered_links) + "</ul>" if rendered_links else ""))
    # Prefix consumer IDs so names like 'top' cannot collide with our index.
    article = (f'<section id="catalog-item-{identity}" tabindex="-1">'
               + card(title=heading, trusted_html=content) + '</section>')
    nav_item = f'<li><a href="#catalog-item-{identity}">{escape(heading)}</a></li>'
    return nav_item, article

def catalog_document(spec: Any, *, theme: str = "modern") -> str:
    """Build a self-contained, script-free catalog from consumer-owned data.

    ``pswb-catalog/1`` accepts title, optional description and items. Each
    item has id/title and optional summary/category/details/links. Links have
    label/href. Text is never HTML; links are relative paths or HTTPS URLs.
    An item may instead name a state sample, ``component`` and ``state`` together (``state_catalog()`` lists
    them all): its card then holds that component in that state (``state_sample_html``).
    File writing, data collection and publication remain consumer-owned.
    """
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    _catalog_mapping(spec, {"schema", "title", "items"}, {"description"}, "catalog")
    if spec["schema"] != "pswb-catalog/1":
        raise ValueError("expected pswb-catalog/1")
    title = sharedlib._spec_text(spec["title"], "title", limit=200, required=True)
    description = sharedlib._spec_text(spec.get("description", ""), "description")
    items = spec["items"]
    if not isinstance(items, list) or len(items) > 512:
        raise ValueError("items must be a list of at most 512 entries")
    seen: set[str] = set()
    samples: list[str] = []
    navigation, articles = [], []
    for item in items:
        nav_item, article = _catalog_item_html(item, seen, samples)
        navigation.append(nav_item)
        articles.append(article)
    body = (f'<main class="ui-page ui-catalog"><header><h1>{escape(title)}</h1>'
            f'<p>{escape(description)}</p></header>'
            f'<nav aria-label="{escape(title, quote=True)}"><ul>{"".join(navigation)}</ul></nav>'
            + "".join(articles) + '</main>')
    # Only the three shared core sheets and selected theme, not every feature's
    # CSS or JavaScript. No images, remote fonts, fetches or storage are needed.
    names = (*sourceslib._CSS_CORE, f"themes/{theme}.css") if theme in THEMES else sourceslib._CSS_CORE
    css = "@layer base,components,theme;" + "".join(sourceslib.css_source(name) for name in names)
    css += ".ui-catalog{overflow-wrap:anywhere}.ui-catalog section{scroll-margin-top:1rem}"
    css += sourceslib.css_source("states.css") if samples else ""
    return pagelib.render_document(title=title, theme=theme, css=css, trusted_html=body)

def table(headers: Sequence[str], rows: Sequence[Sequence[Any]], *, caption: str | None = None, id: str | None = None,
          trusted_html: bool = False, row_classes: Sequence[str | None] | None = None, row_headers: bool = False,
          missing: str | None = None, row_statuses: Sequence[str | None] | None = None,
          row_ids: Sequence[str] | None = None, row_facets: Sequence[dict[str, Sequence[str]]] | None = None,
          trusted_headers: bool = False) -> str:
    """A ``.ui-table``: header cells and rows, every cell escaped unless ``trusted_html`` (then cells are HTML the
    caller already built, e.g. an ``<img>``; ``trusted_headers`` says the same of the header cells). ``row_classes`` gives one class (or None) per row, such as ``ui-pass`` /
    ``ui-fail``; the status classes ``ui-changed`` / ``ui-pass`` / ``ui-fail`` are styled by components.css on any element (a cell, a row, a ``.ui-tag`` badge).

    For report pages (a browser matrix, a parity report): ``row_headers`` makes each row's first cell its ``<th scope="row">``; ``missing`` is
    the text of a ``None`` cell (marked ``data-missing``, muted; without it a ``None`` cell stays empty); and a cell may be
    ``{text, href, image: {src, alt, width, height}, status, num}`` (``href`` and ``src`` relative or http(s), ``status`` a token written as
    ``data-status``, ``num`` right-aligns it). ``row_statuses`` gives each row a state token (``data-status`` on its ``<tr>``) for
    ``status_filter()``, ``row_ids`` sets ``data-ui-row`` on each body row so a script can address one record, and ``row_facets`` gives
    each row ``{key: values}`` written as ``data-facet-KEY`` (``facet_value``) for ``facet_filter()`` / ``facet_toggle()``.
    ``table_html(spec)`` is the same table from a JSON spec."""
    if row_classes is not None and len(row_classes) != len(rows):
        raise ValueError("row_classes must have one entry per row")
    if row_ids is not None and len(row_ids) != len(rows):
        raise ValueError("row_ids must have one entry per row")
    if row_facets is not None and len(row_facets) != len(rows):
        raise ValueError("row_facets must have one entry per row")
    marks = [(f' data-ui-row="{escape(row_ids[i], quote=True)}"' if row_ids is not None else "") + mark
             + ("".join(f' data-facet-{_facet_key(k)}="{facet_value(v)}"' for k, v in row_facets[i].items()) if row_facets is not None else "")
             for i, mark in enumerate(_row_statuses(row_statuses, len(rows)))]

    def cell(value: Any, header: bool = False) -> str:
        tag = "th" if header else "td"
        scope = ' scope="row"' if header else ""
        if trusted_html:
            return f"<{tag}{scope}>{value}</{tag}>"
        if value is None and missing is not None and not header:
            return f"<td data-missing>{escape(missing)}</td>"
        if not isinstance(value, dict):
            return f"<{tag}{scope}>{escape('' if value is None else str(value))}</{tag}>"
        part = _table_cell(value)
        attrs = (f' data-status="{part["status"]}"' if "status" in part else "") + (" data-num" if part["num"] else "")
        image = ""
        if "image" in part:
            size = "".join(f' {k}="{part["image"][k]}"' for k in ("width", "height") if k in part["image"])
            image = f'<img src="{escape(part["image"]["src"], quote=True)}" alt="{escape(part["image"]["alt"], quote=True)}"{size} loading="lazy">'
        inner = image + escape(part["text"])
        if "href" in part:
            inner = f'<a href="{escape(part["href"], quote=True)}">{inner}</a>'
        return f"<{tag}{scope}{attrs}>{inner}</{tag}>"

    def row_attributes(index):
        cls = row_classes[index] if row_classes else None
        return marks[index] + (f' class="{escape(cls, quote=True)}"' if cls else "")

    return sharedlib._table_markup(headers, rows, caption=caption, id=id,
                                   header_text=lambda h: h if trusted_headers else escape(str(h)),
                                   cell=cell, row_attributes=row_attributes, row_headers=row_headers)


def _row_statuses(row_statuses: Sequence[str | None] | None, count: int) -> list[str]:
    """`` data-status="token"`` (or "") per row; tokens are lowercase (a-z, 0-9, -), up to 32 characters."""
    if row_statuses is None:
        return [""] * count
    if len(row_statuses) != count:
        raise ValueError("row_statuses must have one entry per row")
    if any(s is not None and (not isinstance(s, str) or not _TABLE_STATUS.fullmatch(s)) for s in row_statuses):
        raise ValueError("a row status is a lowercase token (a-z, 0-9, -) of up to 32 characters")
    return [f' data-status="{s}"' if s else "" for s in row_statuses]

def filter_input(table_id: str, *, id: str = "filter", label: str = sharedlib._PAGE_WORDS["filter-box"][0],
                 count_id: str | None = None, empty: str | None = None, clear: str | None = None) -> str:
    """Search box that records.js binds to ``#table_id``; ``count_id`` names an element that shows the row count.
    ``empty`` is the words shown only when nothing matches; ``clear`` labels a button that empties the filter."""
    target = sharedlib._element_id(table_id)
    identity = sharedlib._element_id(id)
    count = f' data-ui-filter-count="#{sharedlib._element_id(count_id)}"' if count_id else ""
    note = f'<p class="ui-muted" data-ui-filter-empty="#{target}" hidden>{escape(empty)}</p>' if empty else ""
    button = (f' <button class="ui-button" type="button" data-ui-filter-clear="#{target}">{escape(clear)}</button>'
              if clear else "")
    return (f'<label for="{identity}">{escape(label)}</label> '
            f'<input class="ui-input" id="{identity}" name="{identity}" type="search" data-ui-filter="#{target}"{count}>'
            f'{button}{note}')

def _draft_key(key: str) -> str:
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.:/#@-]{1,200}", key):
        raise ValueError("draft key must be a short ASCII identifier")
    return key

def draft_textarea(*, key: str, id: str, label: str, value: str = "", rows: int = 3) -> str:
    """textarea() whose value records.js keeps as a browser-local draft under ``key``."""
    return formslib.textarea(id=id, label=label, value=value, rows=rows).replace(
        "<textarea ", f'<textarea data-ui-draft="{_draft_key(key)}" ', 1)

def draft_select(options: tuple[tuple[str, str], ...], *, key: str, id: str, label: str,
                 selected: str | None = None, status: bool = False) -> str:
    """select() whose choice records.js keeps as a browser-local draft under ``key``; ``status`` makes it the state of its card or table row
    (``data-ui-status``: the item's ``data-status`` follows it, so ``status_filter()`` sees the change)."""
    return formslib.select(options, id=id, label=label, selected=selected).replace(
        "<select ", f'<select{" data-ui-status" if status else ""} data-ui-draft="{_draft_key(key)}" ', 1)

def _load_portable_save(raw: bytes) -> Any:
    def number(token: str, parse: Any) -> int | float:
        value = parse(token)
        if not -(2**53 - 1) <= value <= 2**53 - 1:
            raise ValueError("use text for numbers outside the portable JSON range")
        return value

    return json.loads(raw, parse_int=lambda token: number(token, int),
                      parse_float=lambda token: number(token, float),
                      parse_constant=lambda token: number(token, float))

def save_text(state: Any, kinds: int | str | None = None, *, dictionary: bytes = b"") -> str:
    """📦 Portable JSON as one base64url line to copy or keep in a file: a 16-bit check, then its compact UTF-8 JSON. With ``kinds``
    (10, 64, "kana", 128, 4096 or "decimal-v2") a spell instead (``spell_text``): a format/compression byte and the JSON, deflated when shorter — as all (4096) a
    long JSON is a fraction of the line's characters, to paste into notes or let the browser remember. ``dictionary`` (bytes such saves
    often hold) is deflate's preset dictionary: a short state shrinks to about half, and ``save_state`` needs the same one. ``save_state`` (and records.js's
    ``saveState``) read it back. So a page can go on where it stopped on another device or after its storage is gone. Use strings for
    exact numbers outside JavaScript’s safe range."""
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    _load_portable_save(raw)
    if kinds:
        candidates = [(0, raw), (1, zlib.compress(raw, 9))]
        if dictionary:
            packer = zlib.compressobj(9, zdict=dictionary)
            candidates.append((5, packer.compress(raw) + packer.flush()))
        form, body = min(candidates, key=lambda item: len(item[1]))
        tag = 2 if kinds == "kana" else 0
        return spell_text(bytes((tag + form,)) + body, kinds)
    return base64.urlsafe_b64encode(binascii.crc_hqx(raw, 0xFFFF).to_bytes(2, "big") + raw).decode("ascii").rstrip("=")

def save_state(text: str, kinds: int | str | None = None, *, dictionary: bytes = b"") -> Any:
    """📦 The value ``save_text`` (or records.js's ``saveText``) wrote with the same ``kinds`` and ``dictionary``; ValueError when the
    text was cut or changed. Spaces and line breaks in it are ignored."""
    try:
        if kinds:
            data = spell_bytes(text, kinds)
            form, body = data[0] - (2 if kinds == "kana" else 0), data[1:]
            if form not in (0, 1, 5) or (form == 5 and not dictionary):
                raise ValueError
            if form:
                reader = zlib.decompressobj(zdict=dictionary) if form == 5 else zlib.decompressobj()
                body = reader.decompress(body)
                if not reader.eof or reader.unused_data:
                    raise ValueError
            return _load_portable_save(body.decode("utf-8"))
        line = re.sub(r"[ \t\r\n]", "", text)
        raw = base64.b64decode(line + "=" * (-len(line) % 4), altchars=b"-_", validate=True)
        if len(raw) < 2 or binascii.crc_hqx(raw[2:], 0xFFFF) != int.from_bytes(raw[:2], "big"):
            raise ValueError
        return _load_portable_save(raw[2:].decode("utf-8"))
    except (IndexError, TypeError, ValueError, zlib.error) as exc:
        raise ValueError("the save text is cut or changed") from exc

def _spell_kinds(kinds: int | str) -> int | str:
    """Use the records.js kana alphabets. The 4096 mode adds JIS kanji to the 128 alphabet; 10 (digits) is CaChereCyCle's own."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib.cacherecycle import spell_alphabet

    if kinds == "kana":
        extra = re.search(r'const KANA_ONLY_EXTRA="([^"]{26})"', sourceslib._JS["records.js"])[1]
        return spell_alphabet(128)[:102] + extra
    if kinds in (10, "decimal-v2"):
        return kinds
    if kinds not in (64, 128, 4096):
        raise ValueError("kinds is 10, 64, kana, 128 or 4096, or decimal-v2")
    return spell_alphabet(kinds)

def spell_text(data: bytes, kinds: int | str = 64) -> str:
    """📜 ``data`` as a spell (ふっかつのじゅもん) in lines of 5 7 5. ``kinds`` selects 64 (hiragana, 6 bits),
    "kana" (hiragana and katakana, 7 bits), 128 (kana and A–Z, 7 bits) or 4096 (the 128 alphabet plus JIS kanji, 12 bits).
    12 bytes are 19, 17, 17 or 10 characters. 10 is legacy digits alone (CRC can collide), 7 bytes in 17. "decimal-v2" explicitly wraps those digits with version, exact count and Damm check. A spell of 64 is a 16-bit check and the bytes;
    the other modes use the bytes, the check and a 1 (so their end is known). The check is CRC-16/CCITT-FALSE: in a spell of
    64 or 128, one wrong character or two swapped neighbours never pass; any other change passes once in 65,536. records.js's
    ``spellText`` is the twin; ``spell_bytes`` reads it back and ``bits_pack`` makes the bytes."""
    from pswlib.cacherecycle import spell

    return spell(data, _spell_kinds(kinds))

def spell_bytes(text: str, kinds: int | str = 64) -> bytes:
    """📜 The bytes ``spell_text`` (or records.js's ``spellText``) wrote with the same ``kinds``. Spaces and line breaks are ignored,
    and in a spell of 64 katakana reads as hiragana. Rejected spells raise ValueError("じゅもんが ちがいます").
    Legacy decimal CRC can collide; decimal-v2 checks explicit version, exact digit count and Damm digit without falling back."""
    from pswlib.cacherecycle import unspell

    # records.js accepts only these five spaces. The numeric 64 mode enables katakana folding.
    if not isinstance(text, str) or re.search(r"[^\S \t\r\n\u3000]", text):
        raise ValueError("じゅもんが ちがいます")
    return unspell(text, 64 if kinds == 64 else _spell_kinds(kinds))

def _layout_bits(layout: Sequence[tuple[str, int]]) -> int:
    if any(not isinstance(name, str) or type(width) is not int or not 1 <= width <= 32 for name, width in layout):
        raise ValueError("a layout is (name, width in bits (1 to 32)) pairs")
    if len({name for name, _ in layout}) != len(layout):
        raise ValueError("a layout names each field once")
    return sum(width for _, width in layout)

def bits_pack(layout: Sequence[tuple[str, int]], values: dict[str, int]) -> bytes:
    """🧮 Whole numbers packed by ``layout`` (``[("version", 4), ("level", 7), ("gold", 16)]``: name and width in bits, first field
    first), zero-padded to whole bytes: what a spell carries, because JSON is too long to type. A missing value is 0; a value that does
    not fit its width, or a name the layout lacks, is a ValueError. records.js's ``bitsPack`` is the twin."""
    total = _layout_bits(layout)
    if unknown := sorted(set(values) - {name for name, _ in layout}):
        raise ValueError(f"no field {unknown[0]}")
    bits = ""
    for name, width in layout:
        value = values.get(name, 0)
        if not isinstance(value, int) or not 0 <= value < 1 << width:
            raise ValueError(f"{name} does not fit {width} bits")
        bits += f"{int(value):0{width}b}"
    bits += "0" * (-total % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))

def bits_unpack(layout: Sequence[tuple[str, int]], data: bytes) -> dict[str, int]:
    """🧮 The numbers ``bits_pack`` (or records.js's ``bitsPack``) packed by the same layout; ValueError when the bytes are not that
    layout's (another length, or padding that is not zero)."""
    total, bits = _layout_bits(layout), "".join(f"{byte:08b}" for byte in bytes(data))
    if len(bits) != -(-total // 8) * 8 or "1" in bits[total:]:
        raise ValueError("the bytes are not this layout's")
    out, at = {}, 0
    for name, width in layout:
        out[name], at = int(bits[at:at + width], 2), at + width
    return out

def records_io(*, export_label: str = "↓ JSON", import_label: str = "↑ JSON", filename: str = "records.json") -> str:
    """Export/import controls for the drafts on a records board (records.js); under a chrome they are its 💾 and 📂 rows (``data-chrome-io``)."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.json", filename):
        raise ValueError("filename must be a plain .json name")
    return (f'<span class="ui-records-io"><button class="ui-button" type="button" data-ui-export="{escape(filename, quote=True)}" '
            f'data-chrome-io="{escape(export_label, quote=True)}">{escape(export_label)}</button><label class="ui-button">{escape(import_label)}'
            f'<input type="file" accept="application/json" data-ui-import data-chrome-io="{escape(import_label, quote=True)}" hidden></label></span>')

def records_board(trusted_html: str, *, id: str = "records", source: str | None = None) -> str:
    """Section marked data-ui-records so that loading records.js binds its filters, drafts and JSON controls. ``source`` (a commit or version) goes
    into every exported file; a file from another source is still read, but its states (``select[data-ui-status]``) go back to their first option."""
    tag = ""
    if source is not None:
        if not isinstance(source, str) or not re.fullmatch(r"[A-Za-z0-9_.:/+-]{1,80}", source):
            raise ValueError("source is a commit or version of up to 80 plain characters")
        tag = f' data-ui-records-source="{source}"'
    return f'<section class="ui-records" id="{sharedlib._element_id(id)}" data-ui-records{tag}>{trusted_html}</section>'

NOTICE_TONES = ("info", "warn", "block")

STEP_STATUSES = tuple((token, sharedlib._PAGE_WORDS["state-" + token][0]) for token in ("todo", "doing", "pass", "hold", "block"))   # a step's state; the first is where every step starts

STEP_LABELS = {**{key: row[0] for key, row in sharedlib._PAGE_WORDS.items() if "-" not in key}, "filter": sharedlib._PAGE_WORDS["status"][0]}

def notice(text: str, *, tone: str = "info", title: str | None = None, trusted_html: str | None = None) -> str:
    """A callout (``.ui-callout``; ``.ui-notice`` is notice_html's band): plain text with an optional bold title; ``tone`` is ``info``, ``warn`` or ``block`` (the edge's colour)."""
    if tone not in NOTICE_TONES:
        raise ValueError("tone is info, warn or block")
    head = f"<b>{escape(title)}</b> " if title else ""
    return f'<p class="ui-callout" data-tone="{tone}">{head}{escape(text) if trusted_html is None else trusted_html}</p>'

def page_heading(title: str, *, eyebrow: str | None = None, lead: str | None = None, chips: Sequence[str | tuple[str, str]] = (),
                 stamp: dict[str, str] | None = None, level: int = 1, id: str | None = None) -> str:
    """A page or view heading (``.ui-heading``): an ``eyebrow`` line above the title, a ``lead`` below, ``chips`` (plain labels, or
    ``(label, href)`` links: relative or http(s)) and a ``stamp`` beside it, ``{"label", "value", "note"}`` such as the date the evidence
    was checked (``note`` keeps its line breaks). Everything is escaped. The Observatory and Component Ops headings, without their CSS."""
    if level not in (1, 2, 3):
        raise ValueError("level is 1, 2 or 3")
    ident = f' id="{sharedlib._element_id(id)}"' if id else ""
    parts = [f'<p class="ui-eyebrow">{escape(eyebrow)}</p>' if eyebrow else "", f"<h{level}{ident}>{escape(title)}</h{level}>",
             f'<p class="ui-heading-lead">{escape(lead)}</p>' if lead else ""]
    links = []
    for chip in chips:
        if isinstance(chip, str):
            links.append(f"<span>{escape(chip)}</span>")
        elif isinstance(chip, (tuple, list)) and len(chip) == 2 and all(isinstance(x, str) for x in chip):
            links.append(f'<a href="{escape(sharedlib._door_href(chip[1]), quote=True)}">{escape(chip[0])}</a>')
        else:
            raise ValueError("a chip is a label or a (label, href) pair")
    if links:
        parts.append('<div class="ui-chips">' + "".join(links) + "</div>")
    aside = ""
    if stamp is not None:
        if not isinstance(stamp, dict) or set(stamp) - {"label", "value", "note"} or not isinstance(stamp.get("value"), str) or not stamp["value"] \
                or any(not isinstance(v, str) or len(v) > 200 for v in stamp.values()):
            raise ValueError("a stamp is {label, value, note} of text, with a value")
        aside = ('<aside class="ui-stamp">' + (f'<small>{escape(stamp["label"])}</small>' if stamp.get("label") else "")
                 + f'<b>{escape(stamp["value"])}</b>' + (f'<small>{escape(stamp["note"])}</small>' if stamp.get("note") else "") + "</aside>")
    return '<header class="ui-heading"><div>' + "".join(parts) + "</div>" + aside + "</header>"

def download_json(data: Any, *, id: str, filename: str, label: str = sharedlib._PAGE_WORDS["save-json"][0]) -> str:
    """A button that saves ``data`` (anything ``json.dumps`` takes) as ``filename``: the data travels inside the page as
    ``<script type="application/json">`` (every ``<`` written as ``\\u003c``, so it can neither close the tag nor open a comment)
    and records.js downloads it.
    For data the page was built from (an audit snapshot, the decisions shown); what a reader types is ``records_io()``'s."""
    if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}\.json", filename):
        raise ValueError("filename is a plain name ending in .json")
    text = sharedlib.script_json(data, indent=2)
    source = sharedlib._element_id(id)
    return (f'<script type="application/json" id="{source}">{text}</script>'
            f'<button class="ui-button" type="button" data-ui-download="{filename}" data-ui-download-source="#{source}">{escape(label)}</button>')

def code_block(text: str, *, copy_label: str = STEP_LABELS["copy"], copied_label: str = STEP_LABELS["copied"],
               failed_label: str = STEP_LABELS["copy_failed"]) -> str:
    """A command or code as escaped text in a ``<pre>``, with 📋 (``copy_label`` its name) that ui.js's ``bindCopy`` copies it with; for a
    moment it says ``copied_label`` (or ``failed_label``). Without JS the text stays selectable."""
    said = escape(copy_label, quote=True)
    return (f'<div class="ui-code"><pre class="ui-output">{escape(text)}</pre><button class="ui-button" type="button" data-ui-copy aria-label="{said}" title="{said}" '
            f'data-ui-copied="{escape(copied_label, quote=True)}" data-ui-copy-failed="{escape(failed_label, quote=True)}">📋</button></div>')

def draft_input(*, key: str, id: str, label: str, value: str = "", type: str = "text") -> str:
    """input_field() whose value records.js keeps as a browser-local draft under ``key`` (a date, a version, a short note)."""
    return formslib.input_field(id=id, label=label, value=value, type=type).replace("<input ", f'<input data-ui-draft="{_draft_key(key)}" ', 1)

_FACET_KEY = sharedlib._SLUG40

def _facet_key(key: str) -> str:
    if not isinstance(key, str) or not _FACET_KEY.fullmatch(key):
        raise ValueError("a facet key is 1..40 of a-z, 0-9 and -")
    return key

def facet_value(values: Sequence[str]) -> str:
    """An item's ``data-facet-KEY``: its values with "|" between them (records.js ``filterItems`` matches one of them); a value has no "|"."""
    if any(not isinstance(v, str) or "|" in v for v in values):
        raise ValueError("a facet value is text without |")
    return escape("|".join(values), quote=True)

def facet_filter(target_id: str, key: str, options: Sequence[str | tuple[str, str]], *, id: str, label: str, all_label: str = STEP_LABELS["all"]) -> str:
    """🏷️ A select records.js binds to ``#target_id``: only the items whose ``data-facet-KEY`` (``facet_value``) lists the chosen value stay shown,
    together with the text box, the status and the other facets of the same target. ``options`` are values, or (value, label) pairs."""
    _facet_key(key)
    pairs = [o if isinstance(o, tuple) else (o, o) for o in options]
    return (formslib.select((("", all_label), *pairs), id=id, label=label)
            .replace("<select ", f'<select data-ui-filter-facet="#{sharedlib._element_id(target_id)}" data-ui-facet="{key}" ', 1))

def facet_toggle(target_id: str, key: str, *, id: str, label: str, off: str, on: str = "") -> str:
    """🏷️ A checkbox facet of ``#target_id``: unchecked, only the items whose ``data-facet-KEY`` lists ``off`` stay shown; checked, ``on``
    (empty: no limit). "Show the past too" is ``off="now"``."""
    _facet_key(key)
    return (f'<label class="ui-check"><input type="checkbox" id="{sharedlib._element_id(id)}" data-ui-filter-facet="#{sharedlib._element_id(target_id)}" data-ui-facet="{key}" '
            f'value="{escape(on, quote=True)}" data-ui-facet-off="{escape(off, quote=True)}"> {escape(label)}</label>')

def status_filter(target_id: str, statuses: Sequence[tuple[str, str]] = STEP_STATUSES, *, id: str = "status-filter",
                  label: str = STEP_LABELS["filter"], all_label: str = STEP_LABELS["all"]) -> str:
    """A select records.js binds to ``#target_id``: only the items (rows or ``[data-ui-item]`` cards) whose ``data-status`` is the chosen one stay shown."""
    return formslib.select((("", all_label), *statuses), id=id, label=label).replace("<select ", f'<select data-ui-filter-status="#{sharedlib._element_id(target_id)}" ', 1)

def platform_name() -> str:
    """The system the steps ran on, for ``run_steps``: an os-release ``PRETTY_NAME`` (Linux) or ``sys.platform``."""
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')[:40]
    except OSError:
        pass
    return sys.platform

def section_browser(sections: tuple[tuple[str, str], ...], *, id: str = "sections",
                    label: str = "Heading", full_text: str = "", full_label: str = "(full extract)") -> str:
    """Text-only section dropdown; opt in to controls.js to enable switching.

    Sections are (label, body) pairs, so duplicate titles keep distinct values.
    No Markdown parsing or provider grammar lives in this presentation helper.
    Without JavaScript the full text is still visible and the select is disabled.
    """
    identity = sharedlib._element_id(id)
    items = [{"value": str(index), "label": title, "body": body}
             for index, (title, body) in enumerate(sections)]
    payload = json.dumps({"items": items, "fullText": full_text, "fullLabel": full_label}, ensure_ascii=True)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    control = formslib.select((("", full_label),), id=identity, label=label, disabled=True)
    return (f'<section class="ui-panel" data-ui-section-browser>{control}'
            f'<pre class="ui-output" data-ui-section-output aria-live="polite">{escape(full_text)}</pre>'
            f'<script type="application/json" data-ui-section-data>{payload}</script></section>')

def source_link(input_id: str, *, link_id: str = "source-open", label: str = "取得元サイトを新しいタブで開く ↗") -> str:
    """Link to a visitor-selected HTTP(S) input. No request until clicked.

    Pair with opt-in pinned navigation.js; invalid/empty inputs stay hidden.
    """
    return (f'<a id="{sharedlib._element_id(link_id)}" class="ui-button" '
            f'data-ui-source-for="{sharedlib._element_id(input_id)}" target="_blank" '
            f'rel="noopener noreferrer" referrerpolicy="no-referrer" hidden>'
            f'{escape(label)}</a>')

_ROUTE_PATH = re.compile(r"/[^\s#?\\]*\Z")

def route_table(registry) -> list[dict]:
    """Validate a route table: ``{"/route": key}`` or ``[{"route", "key"|"emoji", "label"?}]``.

    Same rules as ``navigation.js`` ``routeTable`` (and BrowserTestKit
    ``route_trail.py`` registries): routes are absolute app paths, keys are
    nonempty tokens, the identity drops U+FE0F, and a key naming two routes or a
    repeated route is an error. Returns rows with ``route``, ``key``, ``identity``, ``label``.
    """
    rows = registry if isinstance(registry, list) else [{"route": r, "key": k} for r, k in dict(registry).items()]
    seen_routes, seen_keys, out = set(), {}, []
    for row in rows:
        route, key = row.get("route"), row.get("key", row.get("emoji"))
        if not isinstance(route, str) or not _ROUTE_PATH.match(route) or "//" in route:
            raise ValueError(f"route must be an absolute app path such as /map: {route!r}")
        if not isinstance(key, str) or not key.strip() or any(c.isspace() for c in key):
            raise ValueError(f"route key must be a nonempty token: {route}")
        identity = key.replace("\ufe0f", "")
        if route in seen_routes:
            raise ValueError(f"duplicate route: {route}")
        if identity in seen_keys:
            raise ValueError(f"route key names two routes: {key}")
        seen_routes.add(route)
        seen_keys[identity] = route
        label = row.get("label")
        out.append({"route": route, "key": key, "identity": identity, "label": label if isinstance(label, str) else None})
    if not out:
        raise ValueError("route table is empty")
    return out

def route_links(registry, *, routing: str = "hash", label: str = "Pages") -> str:
    """Escaped links for a route table plus the table as inert JSON for ``navigation.js``.

    ``routing="hash"`` (``#/route``) works from ``file://`` and static hosting;
    ``"path"`` needs a server that serves each path. Each link carries
    ``data-ui-go`` with its key, so ``pswbNavigation.bindRouteTable`` (bound
    automatically by ``bindNavigation``) marks the current page and
    ``go("<key>")`` navigates by emoji or name. Without JavaScript the
    ``href`` still navigates.
    """
    if routing not in ("hash", "path"):
        raise ValueError("routing must be hash or path")
    rows = route_table(registry)
    payload = sharedlib.script_json([{k: r[k] for k in ("route", "key", "label") if r[k] is not None} for r in rows])
    links = " ".join(
        f'<a class="ui-button" href="{escape(("#" if routing == "hash" else "") + r["route"])}" '
        f'data-ui-go="{escape(r["key"])}">{escape(r["key"] + (" " + r["label"] if r["label"] else ""))}</a>'
        for r in rows)
    return (f'<nav aria-label="{escape(label)}">{links}</nav>'
            f'<script type="application/json" id="ui-route-table" data-ui-routing="{routing}">{payload}</script>')

TABLE_MAX_COLUMNS, TABLE_MAX_ROWS, TABLE_MAX_TEXT = 64, 10000, 1000

_TABLE_STATUS = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")

def _table_cell(cell: Any) -> Any:
    if cell is None or sharedlib._finite_number(cell):
        return cell
    if isinstance(cell, str):
        if len(cell) > TABLE_MAX_TEXT:
            raise ValueError(f"a cell is text of up to {TABLE_MAX_TEXT} characters")
        return cell
    if not isinstance(cell, dict) or not cell or set(cell) - {"text", "href", "image", "status", "num"}:
        raise ValueError("a cell is text, a finite number, null, or {text, href, image: {src, alt, width, height}, status, num}")
    out: dict[str, Any] = {"text": cell.get("text", "")}
    if not isinstance(out["text"], str) or len(out["text"]) > TABLE_MAX_TEXT:
        raise ValueError(f"a cell's text is up to {TABLE_MAX_TEXT} characters")
    if "href" in cell:
        out["href"] = sharedlib._door_href(cell["href"])
    if "image" in cell:
        image = cell["image"]
        if not isinstance(image, dict) or not {"src", "alt"} <= set(image) <= {"src", "alt", "width", "height"} \
                or not isinstance(image["alt"], str) or len(image["alt"]) > 200 \
                or any(type(image.get(k, 1)) is not int or not 1 <= image.get(k, 1) <= 4096 for k in ("width", "height")):
            raise ValueError("a cell image is {src, alt, width, height}: alt text of up to 200 characters, sizes of 1..4096 px")
        out["image"] = {"src": sharedlib._door_href(image["src"]), "alt": image["alt"], **{k: image[k] for k in ("width", "height") if k in image}}
    if "status" in cell:
        if not isinstance(cell["status"], str) or not _TABLE_STATUS.fullmatch(cell["status"]):
            raise ValueError("a cell status is a lowercase token (a-z, 0-9, -) of up to 32 characters")
        out["status"] = cell["status"]
    if not isinstance(cell.get("num", False), bool):
        raise ValueError("a cell's num is true or false")
    out["num"] = cell.get("num", False)
    return out

def table_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of a table: ``columns`` (header texts), ``rows`` (lists as wide as ``columns``), optional ``caption``, ``row_headers``
    (the first cell of each row is its ``<th scope="row">``) and ``missing`` (the text of a null cell, default "—"). A cell is text, a finite
    number (right-aligned), null (missing) or ``{text, href, image: {src, alt, width, height}, status, num}``; hrefs and image sources are relative paths or
    http(s) addresses, ``status`` a token written as ``data-status`` for the page to color. The showcase's section tables are its 1..6 × 16 text subset."""
    if not isinstance(spec, dict) or set(spec) - {"columns", "rows", "caption", "row_headers", "missing", "foot"}:
        raise ValueError("a table is {columns, rows, caption, row_headers, missing, foot}")
    columns, rows = spec.get("columns"), spec.get("rows")
    if not isinstance(columns, list) or not 1 <= len(columns) <= TABLE_MAX_COLUMNS \
            or any(not isinstance(c, str) or len(c) > TABLE_MAX_TEXT for c in columns):
        raise ValueError(f"columns is a list of 1..{TABLE_MAX_COLUMNS} header texts")
    if not isinstance(rows, list) or len(rows) > TABLE_MAX_ROWS or any(not isinstance(r, list) or len(r) != len(columns) for r in rows):
        raise ValueError(f"rows is a list of up to {TABLE_MAX_ROWS} rows, each as wide as columns")
    caption, missing = spec.get("caption", ""), spec.get("missing", "—")
    if not isinstance(caption, str) or len(caption) > TABLE_MAX_TEXT or not isinstance(missing, str) or len(missing) > 80:
        raise ValueError("caption is text, missing is text of up to 80 characters")
    if not isinstance(spec.get("row_headers", False), bool):
        raise ValueError("row_headers is true or false")
    foot = spec.get("foot")
    if foot is not None and (not isinstance(foot, list) or len(foot) != len(columns) or any(
            not (c is None or sharedlib._finite_number(c)
                 or isinstance(c, str) and len(c) <= TABLE_MAX_TEXT) for c in foot)):
        raise ValueError("a table foot is one text, finite-number or null cell per column")
    result = {"columns": list(columns), "rows": [[_table_cell(c) for c in r] for r in rows], "caption": caption,
              "row_headers": spec.get("row_headers", False), "missing": missing}
    if foot is not None:
        result["foot"] = list(foot)
    return result

def table_html(spec: Any, *, foot_class: str | None = None) -> str:
    """Render a validated table and optional foot row in the shared horizontal scroller.
    Numeric cells are right-aligned and preserve their value; foot_class is an optional caller-owned presentation class."""
    t = table_validate(spec)
    source_rows = t["rows"]
    row_classes = None
    if "foot" in t:
        source_rows = source_rows + [t["foot"]]
        row_classes = [None] * len(t["rows"]) + [foot_class]
    rows = [[{"text": sharedlib._finite_number_text(c), "num": True} if isinstance(c, (int, float)) and not isinstance(c, bool) else c for c in row] for row in source_rows]
    return ('<div class="ui-shell-scroll">' + table(t["columns"], rows, caption=t["caption"] or None, row_headers=t["row_headers"], missing=t["missing"], row_classes=row_classes)
            + "</div>")

def toast_html(*, label: str = "通知", close: str = "閉じる", id: str | None = None) -> str:
    """🍞 The place for transient notices (#269 07): one per page, near the end of ``<body>``. toast.js shows a notice with
    ``showToast(message, {tone, timeout})`` or a ``ui-toast`` event (``detail: {message, tone, timeout}``), and takes it away again.
    A notice is read from a live region that is always there (polite ``role="status"``, or ``role="alert"`` for ``tone: "error"``), and is
    shown in a list with a ✖️ button (``close``: its words, read with the message) that a tap, a click, Enter, Space or Escape takes away;
    nothing needs a hover. Info notices go after a time that grows with their length (6 to 20 s), paused while the pointer or the focus is
    on them or the page is hidden; errors stay until closed. Nothing slides or fades. Text is escaped."""
    if not all(isinstance(text, str) and text.strip() for text in (label, close)):
        raise ValueError("a toast region needs a label and the words of its close button")
    identity = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-toasts" data-ui-toasts aria-label="{escape(label, quote=True)}" data-ui-toast-close="{escape(close, quote=True)}"{identity}>'
            '<p class="ui-visually-hidden" role="status" aria-live="polite" data-ui-toast-polite></p><p class="ui-visually-hidden" role="alert" data-ui-toast-alert></p>'
            '<ol class="ui-toast-list" data-ui-toast-list></ol></section>')

def parameter_controls_css() -> str:
    """CSS for ``parameter_controls_html``."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    return sourceslib.css_source("params.css")

def _native_parameter_fields(fields):
    """Validate and normalize the same field sequence for HTML and terminal."""
    import unicodedata

    if not isinstance(fields, (list, tuple)) or len(fields) > 100:
        raise ValueError("fields must be a sequence of up to 100 native inputs")
    for item in fields:
        if not isinstance(item, dict) or item.keys() - {"id", "label", "value", "type"}:
            raise ValueError("each native field has id, label, value and type")
        label, value, kind = item.get("label"), item.get("value", ""), item.get("type", "text")
        if kind not in ("text", "number"):
            raise ValueError("native parameter fields are text or number")
        if kind == "number" and sharedlib._finite_number(value):
            value = str(value)
        if not isinstance(label, str) or not label.strip() or not isinstance(value, str):
            raise ValueError("native fields need a label and a text or finite numeric value")
        if len(label) > 300 or len(value) > 4000:
            raise ValueError("native parameter field exceeds text limits")
        if kind == "number" and value and (
            not re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value)
            or not math.isfinite(float(value))
        ):
            raise ValueError("number fields need a finite HTML numeric value")
        if any(unicodedata.category(char) in {"Cc", "Cs"} for text in (label, value) for char in text):
            raise ValueError("native parameter fields cannot contain control characters")
        yield item.get("id"), label, value, kind

def _param_item_label(item: Any, kind: str) -> str:
    if not isinstance(item, dict) or not isinstance(item.get("label"), str) or not item["label"].strip():
        raise ValueError(f"each {kind} must have a non-empty label")
    return item["label"]

def _param_range_row_html(ctrl: dict[str, Any], claim_id: Any) -> str:
    label = _param_item_label(ctrl, "control")
    cid = claim_id(ctrl.get("id"))
    vid = claim_id(ctrl.get("value_id", f"{cid}-value"))
    for num_key in ("min", "max", "step", "value"):
        if not sharedlib._finite_number(ctrl.get(num_key)):
            raise ValueError(f"control {cid} {num_key} must be a finite number")
    if ctrl["step"] <= 0 or ctrl["min"] >= ctrl["max"]:
        raise ValueError(f"control {cid} has invalid range or step")
    if not ctrl["min"] <= ctrl["value"] <= ctrl["max"]:
        raise ValueError(f"control {cid} value is outside its range")
    unit = f' {escape(ctrl["unit"])}' if ctrl.get("unit") else ""
    vtext = escape(str(ctrl.get("value_text", ctrl["value"])))
    return (
        f'<div class="ui-params-row">'
        f'<div class="ui-params-head">'
        f'<label class="ui-params-label" for="{cid}">{escape(label)}{unit}</label>'
        f'<output class="ui-params-value" id="{vid}" for="{cid}">{vtext}</output>'
        f'</div>'
        f'<input class="ui-params-range" id="{cid}" type="range" '
        f'min="{ctrl["min"]}" max="{ctrl["max"]}" step="{ctrl["step"]}" value="{ctrl["value"]}">'
        f'</div>'
    )

def parameter_controls_html(
    controls: Any = (),
    *,
    choices: Any = (),
    buttons: Any = (),
    metrics: Any = (),
    fields: Any = (),
    note: str | None = None,
    note_id: str | None = None,
    title: str | None = None,
    id: str | None = None,
) -> str:
    """Interactive parameter sliders, mode choices, action buttons, metric slots, and note."""
    if not isinstance(controls, (list, tuple)) or not isinstance(choices, (list, tuple)) or not isinstance(buttons, (list, tuple)) or not isinstance(metrics, (list, tuple)):
        raise ValueError("controls, choices, buttons, and metrics must be sequences")
    if not isinstance(fields, (list, tuple)) or len(fields) > 100:
        raise ValueError("fields must be a sequence of up to 100 native inputs")
    if not any((controls, choices, buttons, metrics, fields)):
        raise ValueError("parameter_controls_html requires at least one control, choice, button, or metric")
    identity = sharedlib._element_id(id) if id is not None else None
    used_ids = {identity} if identity is not None else set()

    def claim_id(value):
        element = sharedlib._element_id(value)
        if element in used_ids:
            raise ValueError(f"duplicate parameter element id: {element}")
        used_ids.add(element)
        return element

    parts = []
    if title is not None:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must be non-empty text")
        parts.append(f'<h3 class="ui-title">{escape(title)}</h3>')
    if choices:
        c_html = []
        for choice in choices:
            label = _param_item_label(choice, "choice")
            cid_attr = f' id="{claim_id(choice["id"])}"' if choice.get("id") is not None else ""
            val = escape(str(choice.get("value", label)), quote=True)
            pressed = "true" if choice.get("selected") else "false"
            c_html.append(f'<button type="button" class="ui-button"{cid_attr} data-ui-choice="{val}" aria-pressed="{pressed}">{escape(label)}</button>')
        parts.append(f'<div class="ui-params-choices" role="group">{"".join(c_html)}</div>')
    if buttons:
        btn_html = []
        for btn in buttons:
            label = _param_item_label(btn, "button")
            bid = claim_id(btn.get("id"))
            cls = "ui-button ui-button-primary" if btn.get("primary") else "ui-button"
            btn_html.append(f'<button type="button" class="{cls}" id="{bid}">{escape(label)}</button>')
        parts.append(f'<div class="ui-params-actions">{"".join(btn_html)}</div>')
    for ctrl in controls:
        parts.append(_param_range_row_html(ctrl, claim_id))
    for index, (field_id, label, value, kind) in enumerate(_native_parameter_fields(fields)):
        parts.append('<div class="ui-params-row">' + formslib.input_field(
            id=claim_id(field_id), label=label, value=value, type=kind,
            enterkeyhint="next" if index + 1 < len(fields) else "done",
        ) + "</div>")
    if metrics:
        m_html = []
        for metric in metrics:
            label = _param_item_label(metric, "metric")
            mid = claim_id(metric.get("id"))
            mval = escape(str(metric.get("value", "-")))
            m_html.append(f'<div class="ui-params-metric"><dt>{escape(label)}</dt><dd id="{mid}">{mval}</dd></div>')
        parts.append(f'<dl class="ui-params-metrics">{"".join(m_html)}</dl>')
    if note is not None or note_id is not None:
        nid = f' id="{claim_id(note_id)}"' if note_id is not None else ""
        ntext = escape(note) if isinstance(note, str) else ""
        parts.append(f'<p class="ui-params-note"{nid}>{ntext}</p>')
    identity = f' id="{identity}"' if identity is not None else ""
    return f'<section class="ui-params"{identity}>{"".join(parts)}</section>'

DEFAULT_KEYBOARD_ROWS = (
    ("`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace"),
    ("Tab", "q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "[", "]", "\\"),
    ("CapsLock", "a", "s", "d", "f", "g", "h", "j", "k", "l", ";", "'", "Enter"),
    ("Shift", "z", "x", "c", "v", "b", "n", "m", ",", ".", "/", "Shift"),
    ("Lang", "Space"),
)

# Visible label and accessible name per special key; single characters show
# and announce themselves. Lang shows the current mode (EN/あ) once bound.
_KEY_LABELS = {
    "Backspace": ("⌫", "Backspace"),
    "Tab": ("⇥", "Tab"),
    "CapsLock": ("⇪", "Caps Lock"),
    "Enter": ("⏎", "Enter"),
    "Shift": ("⇧", "Shift"),
    "Lang": ("EN", "Japanese / English"),
    "Space": ("␣", "Space"),
}
_WIDE_KEYS = frozenset(_KEY_LABELS)
_TOGGLE_KEYS = frozenset({"Shift", "CapsLock", "Lang"})

def keyboard_css() -> str:
    """CSS for ``keyboard_html``."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    return sourceslib.css_source("keyboard.css")

def keyboard_html(
    rows: Any = None,
    *,
    target_id: str | None = None,
    label: str = "Keyboard",
    id: str | None = None,
) -> str:
    """⌨️ Virtual PC keyboard: QWERTY rows with Shift/CapsLock/Tab/Enter/
    Backspace/Space and an EN/あ toggle, bound to a target input/textarea.

    ``keyboard.js`` (``bindKeyboard``/``pressKey``) edits the target at its
    caret, keeps Shift one-shot and CapsLock persistent, paints the modifier
    state on the keys, mirrors physical key presses, and dispatches
    ``ui-key`` with ``{key, text, value, shift, caps, lang}``. The Lang key
    only toggles the visible en/ja state in v1; romaji still goes in as
    letters for a host-side conversion. Custom ``rows`` keep the old shape:
    strings, or ``{key, label?, wide?}`` dicts.
    """
    if not isinstance(label, str) or not label.strip():
        raise ValueError("keyboard_html requires a non-empty label")
    layout = DEFAULT_KEYBOARD_ROWS if rows is None else rows
    if not isinstance(layout, (list, tuple)) or not layout:
        raise ValueError("keyboard_html requires a non-empty list of rows")
    row_html = []
    for row in layout:
        if not isinstance(row, (list, tuple)) or not row:
            raise ValueError("each keyboard row must be non-empty")
        keys_html = []
        for item in row:
            if isinstance(item, str):
                key = item
                text, aria = _KEY_LABELS.get(key, (key, None))
                wide = key in _WIDE_KEYS
            elif isinstance(item, dict) and isinstance(item.get("key"), str) and item["key"]:
                key = item["key"]
                text = item.get("label", _KEY_LABELS.get(key, (key, None))[0])
                if not isinstance(text, str) or not text:
                    raise ValueError("keyboard key label must be non-empty text")
                aria = _KEY_LABELS.get(key, (None, None))[1] if text != key else None
                wide = bool(item.get("wide", key in _WIDE_KEYS))
            else:
                raise ValueError("each keyboard key must be a string or {key, label?}")
            if not key:
                raise ValueError("each keyboard key must be a string or {key, label?}")
            w_attr = ' data-ui-wide="true"' if wide else ""
            p_attr = ' aria-pressed="false"' if key in _TOGGLE_KEYS else ""
            a_attr = f' aria-label="{escape(aria, quote=True)}"' if aria else ""
            keys_html.append(
                f'<button type="button" class="ui-keyboard-key" data-ui-key="{escape(key, quote=True)}"'
                f"{w_attr}{p_attr}{a_attr}>{escape(text)}</button>"
            )
        row_html.append(f'<div class="ui-keyboard-row">{"".join(keys_html)}</div>')
    t_attr = f' data-ui-keyboard-target="{sharedlib._element_id(target_id)}"' if target_id is not None else ""
    id_attr = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    return (
        f'<section class="ui-keyboard" role="group" aria-label="{escape(label, quote=True)}"'
        f' data-ui-keyboard data-ui-lang="en"{t_attr}{id_attr}>{"".join(row_html)}</section>'
    )

def trackpad_css() -> str:
    """CSS for ``trackpad_html``."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    return sourceslib.css_source("trackpad.css")

def trackpad_html(
    *,
    label: str = "Trackpad",
    x: int | float = 50,
    y: int | float = 50,
    id: str | None = None,
) -> str:
    """🖱️ Virtual trackpad / mousepad surface moving a cursor via pointer drag, mouse move, or arrow keys."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("trackpad_html requires a non-empty label")
    if not sharedlib._finite_number(x) or not sharedlib._finite_number(y) or not (0 <= float(x) <= 100 and 0 <= float(y) <= 100):
        raise ValueError("trackpad x and y must be finite numbers in [0, 100]")
    xf, yf = round(float(x), 2), round(float(y), 2)
    id_attr = f' id="{sharedlib._element_id(id)}"' if id is not None else ""
    return (
        f'<section class="ui-trackpad" role="group" aria-label="{escape(label, quote=True)}"'
        f' style="--ui-cursor-x:{xf};--ui-cursor-y:{yf}" data-ui-trackpad{id_attr}>'
        f'<div class="ui-trackpad-surface" tabindex="0" role="application" aria-label="{escape(label, quote=True)}" data-ui-trackpad-surface>'
        f'<span class="ui-trackpad-cursor" data-ui-cursor aria-hidden="true"></span></div>'
        f'<div class="ui-trackpad-bar">'
        f'<span class="ui-trackpad-pos" data-ui-trackpad-pos>x: {xf:.0f}% · y: {yf:.0f}%</span>'
        f'<button type="button" class="ui-button" data-ui-trackpad-click>Click</button>'
        f'</div></section>'
    )

# --- Repository diagnostics: the page ascii_artist, markdown and MAKIMONO each wrote by hand, as one builder ----------------------
# --- Components as a Python wrapper: one name gives the HTML builder, the stylesheet and the module, for pages here and in other repositories ---
def current_items_html(items: list[str] | tuple[str, ...], *, index: int | None = None,
                       label: str = "Steps", id: str | None = None) -> str:
    """Render an ordered list using the caller's contents and current position."""
    identifier = f' id="{escape(id, quote=True)}"' if id else ""
    rows = []
    for i, item in enumerate(items):
        current = ' aria-current="step"' if i == index else ""
        rows.append(f'<li{current}>{escape(item)}</li>')
    return f'<ol class="ui-current-items"{identifier} aria-label="{escape(label, quote=True)}">{"".join(rows)}</ol>'

_TOOL_ACT = re.compile(r"[a-z][a-z0-9-]*")

def toolbar_validate(groups: Any) -> list[tuple[str, list[dict[str, Any]]]]:
    """🧰 The data of a studio toolbar: ``[(group, [control, …]), …]``, the rows in order. A control is a dict:

    ``act`` (``[a-z][a-z0-9-]*``, unique in the toolbar: what ``bindToolbar``'s ``run`` is called with), ``face`` (what the button
    shows, an emoji by default), ``word`` (its short word for 💻 To textual, ``data-ui-word``), ``words`` (title and aria-label),
    and optionally ``href`` (a link instead of a button), ``candidates`` (``[{face, act?, words?, accept?, capture?}]``: one row of
    choices that opens under the button; a candidate with an ``act`` runs it, one without runs the button's act with the candidate's
    face, and one with ``accept`` (file types, as ``<input type="file" accept>``; ``capture``: "user" or "environment", a camera)
    opens a file chooser instead and runs its act with the chosen File) and ``close`` (true: a pick hides the row again, as for
    📥 📤). Returns ``[(group, [control with every key filled])]``; a ``ValueError`` names the first thing wrong."""
    if not isinstance(groups, (list, tuple)) or not groups:
        raise ValueError("a toolbar is a non-empty list of (group, controls)")
    seen, out = set(), []
    for entry in groups:
        if not (isinstance(entry, (list, tuple)) and len(entry) == 2 and isinstance(entry[0], str) and _TOOL_ACT.fullmatch(entry[0])):
            raise ValueError(f"a toolbar row is (group, controls) with a [a-z][a-z0-9-]* group: {entry!r}")
        group, controls = entry
        if not isinstance(controls, (list, tuple)) or not controls:
            raise ValueError(f"row {group!r} has no controls")
        row = []
        for c in controls:
            if not isinstance(c, dict) or set(c) - {"act", "face", "word", "words", "href", "candidates", "close"}:
                raise ValueError(f"a control is a dict of act, face, word, words, href, candidates, close: {c!r}")
            act = c.get("act")
            if not isinstance(act, str) or not _TOOL_ACT.fullmatch(act) or act in seen:
                raise ValueError(f"act must be [a-z][a-z0-9-]* and unique: {act!r}")
            seen.add(act)
            for key in ("face", "word", "words"):
                if not isinstance(c.get(key), str) or not c[key].strip():
                    raise ValueError(f"{act}: {key} must be a non-empty string")
            cands = c.get("candidates") or []                # [] is none (what toolbar_validate itself returns), so a checked toolbar checks again
            if not isinstance(cands, (list, tuple)):
                raise ValueError(f"{act}: candidates is a list")
            norm = []
            for k in cands:
                if not isinstance(k, dict) or set(k) - {"face", "act", "words", "accept", "capture"} or not isinstance(k.get("face"), str) or not k["face"]:
                    raise ValueError(f"{act}: a candidate is {{face, act?, words?, accept?, capture?}}: {k!r}")
                if any(ch.isspace() for ch in k["face"]):
                    raise ValueError(f"{act}: a candidate's face has no spaces: {k['face']!r}")
                if k.get("act") and not (isinstance(k["act"], str) and _TOOL_ACT.fullmatch(k["act"])):   # "" is none, as returned
                    raise ValueError(f"{act}: a candidate's act must be [a-z][a-z0-9-]*: {k.get('act')!r}")
                if "|" in k.get("words", ""):
                    raise ValueError(f"{act}: a candidate's words have no '|'")
                accept, capture = k.get("accept", ""), k.get("capture", "")
                if accept and not (isinstance(accept, str) and k.get("act") and re.fullmatch(r"[\w.+/*-]+(,[\w.+/*-]+)*", accept)):
                    raise ValueError(f"{act}: a file candidate has an act and accept is types joined by ',': {k!r}")
                if capture not in ("", "user", "environment") or (capture and not accept):
                    raise ValueError(f"{act}: capture is user or environment, on a file candidate: {k!r}")
                norm.append({"face": k["face"], "act": k.get("act", ""), "words": k.get("words", ""), "accept": accept, "capture": capture})
            if c.get("close") and not norm:
                raise ValueError(f"{act}: close needs candidates")
            if c.get("href") is not None and (norm or not isinstance(c["href"], str)):
                raise ValueError(f"{act}: a link (href) has no candidates")
            row.append({"act": act, "face": c["face"], "word": c["word"], "words": c["words"], "href": c.get("href"),
                        "candidates": norm, "close": bool(c.get("close"))})
        out.append((group, row))
    return out

def toolbar_html(groups: Any, *, label: str = "道具", id: str | None = None, candidates_id: str | None = None,
                 inside: dict[str, str] | None = None, after: dict[str, str] | None = None, row_class: str = "") -> str:
    """🧰 A studio toolbar: one row per group (``data-ui-group``, a light line between groups), emoji faces with their short words
    (💻 To textual ↔️ 📱 To iconic, ``bindLabels``), and one hidden candidate row (``candidates_id``) that ``bindToolbar(root, run)``
    opens under the row of the pressed button. A candidate with ``accept`` gets a hidden ``<input type="file" data-ui-file="act">``
    at the end (📥: the page writes no chooser of its own). ``inside`` adds markup at the end of a group's row (a switch), ``after``
    right after it (a list of the page's items). ``groups`` is checked by ``toolbar_validate``."""
    rows_in = toolbar_validate(groups)
    inside, after = inside or {}, after or {}
    unknown = (set(inside) | set(after)) - {g for g, _ in rows_in}
    if unknown:
        raise ValueError(f"inside / after name no group: {sorted(unknown)}")

    def control(c: dict[str, Any]) -> str:
        attrs = (f'data-act="{c["act"]}" data-ui-word="{escape(c["word"], quote=True)}" '
                 f'aria-label="{escape(c["words"], quote=True)}" title="{escape(c["words"], quote=True)}"')
        if c["href"] is not None:
            return f'<a class="ui-button" href="{escape(c["href"], quote=True)}" {attrs}>{escape(c["face"])}</a>'
        if c["candidates"]:
            faces = " ".join(k["face"] for k in c["candidates"])
            attrs = f'data-candidates="{escape(faces, quote=True)}" ' + attrs
            if any(k["act"] for k in c["candidates"]):
                acts = " ".join(k["act"] for k in c["candidates"])
                words = "|".join(k["words"] for k in c["candidates"])
                attrs = f'data-acts="{acts}" data-words="{escape(words, quote=True)}" ' + attrs
            if c["close"]:
                attrs = "data-close " + attrs
        if id is not None:
            attrs += f' id="{escape(id, quote=True)}-{c["act"]}"'
        return f'<button type="button" {attrs}>{escape(c["face"])}</button>'

    klass = "ui-toolbar-row" + (f" {row_class}" if row_class else "")
    cid = f' id="{escape(candidates_id, quote=True)}"' if candidates_id else ""
    parts = []
    for i, (group, row) in enumerate(rows_in):
        parts.append(f'<div class="{klass}" data-ui-group="{group}">' + "".join(map(control, row)) + inside.get(group, "") + "</div>")
        if i == 0:
            parts.append(f'<div class="ui-toolbar-row" data-ui-candidates{cid} role="group" aria-label="候補" hidden></div>')
        parts.append(after.get(group, ""))
    choosers = {k["act"]: k for _g, row in rows_in for c in row for k in c["candidates"] if k["accept"]}   # 📥 one per act
    parts += [f'<input type="file" hidden data-ui-file="{a}" accept="{escape(k["accept"], quote=True)}"'
              + (f' capture="{k["capture"]}"' if k["capture"] else "") + f' aria-label="{escape(k["words"] or k["face"], quote=True)}" />'
              for a, k in choosers.items()]
    ident = f' id="{escape(id, quote=True)}"' if id else ""
    return f'<div class="ui-toolbar"{ident} role="toolbar" aria-label="{escape(label, quote=True)}">' + "".join(parts) + "</div>"

def seed_dial_html(*, maximum: int = 99) -> str:
    """The controls ``bindSeed()`` from theme.js binds: a dial (range), the number it shows, 🎲 for a random seed and ✖️ for the named theme again."""
    if type(maximum) is not int or not 1 <= maximum <= 2**31 - 1:
        raise ValueError("the dial's maximum is an integer from 1 to 2147483647")
    return ('<fieldset class="ui-layout-switch ui-seed"><legend>🎲 seed</legend>'
            f'<input class="ui-seed-dial" type="range" min="0" max="{maximum}" step="1" value="0" data-ui-seed aria-label="seed">'
            '<output class="ui-seed-out" data-ui-seed-out aria-live="polite">–</output>'
            + themelib.seed_roll_html("ui-button") +
            '<button class="ui-button" type="button" data-ui-seed-off aria-label="Back to the named theme" title="Back to the named theme">✖️</button></fieldset>')

CURL_SAMPLE = ('curl -X POST https://api.example.com/items -H "Authorization: Bearer abc" -H "Content-Type: application/json" '
               '-d \'{"name":"demo"}\'')

def curl_panel_html(sample: str = CURL_SAMPLE, *, heading_level: int = 2) -> str:
    """The request-draft panel ``curl.js`` binds: a curl command is read in the page (never run or sent) and shown as JSON, credentials as ``***``."""
    from pswlib import components as componentslib  # 🧩 #710: COMPONENTS lives in pswlib/components.py
    if not isinstance(sample, str) or len(sample) > 2000:
        raise ValueError("the sample is a curl command of at most 2000 characters")
    level = heading_level if type(heading_level) is int and 1 <= heading_level <= 6 else 2
    return (f'<section class="ui-panel" id="curl" data-ui-curl><h{level}>{escape(componentslib.COMPONENTS["curl"]["title"])}</h{level}><p class="ui-muted">Paste a curl command: it is read in this '
            'page and never run or sent. Credentials show as <code>***</code>; the body is shown as written, so do not paste real secrets. '
            'Python reads it the same way (MAKIMONO <code>makimono.parse_curl</code>).</p>'
            f'<textarea class="ui-input" data-curl-input rows="4" aria-label="curl command">{escape(sample)}</textarea> '
            '<button class="ui-button" type="button" data-curl-run>Parse</button><pre class="ui-output" data-curl-output aria-live="polite"></pre></section>')
