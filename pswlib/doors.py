"""Door-to-Door and source panel: emoji doors between pages and a declarative panel that reads JSON, split out of pysaiyanweboo.py (#710).

``door_validate``, ``emoji_path``, ``door_draw``, ``door_options`` and ``door_html`` are the Door-to-Door rules and markup (``door.js`` must agree);
``page_doors`` reads the places a page leads to, and ``stamp_page_size`` writes the page's HTML size into the door's foot.
``source_spec``, ``source_name``, ``source_url``, ``source_extract`` and ``source_panel_html`` are the source panel (``source.js`` binds it).
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.doors``. The shared helpers stay in ``pysaiyanweboo``: ``emoji_key``
and ``_door_href`` (the chrome and other components use them), ``_chrome_icon`` and ``_chrome_icon_notice`` (the chrome draws them, and a lone
``pysaiyanweboo.py`` draws its chrome without ``pswlib``). ``door.css``, ``door.js``, ``source.css`` and ``source.js`` stay in ``pysaiyanweboo``'s
stylesheets and browser modules, so ``component_parts("door")`` and ``component_parts("source")`` still serve them.
"""
from __future__ import annotations

import json
import math
import re
from html import escape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote, urlsplit

from pswlib.chrome import CHROME_LANGS, _chrome_icon, _chrome_icon_notice, _chrome_labels
from pysaiyanweboo import (
    _attr_json,
    _bounded_int,
    _door_href,
    _emoji_field,
    _text_field,
    emoji_key,
    DOOR_SCHEMA,
)

# --- Door-to-Door and emoji transitions: one emoji per page, a go/return notation, a seeded draw, a pull-down ----------------------------
# Absorbs flutter_navigation_basic's page identities (python/generate_page_identities.py, docs/testing/page-identities.md), its "A -> B / A <-> B"
# transition notation, Home discovery (python/home_discovery.py) and the Door-to-Door selector (tool_door_selector.dart, HomeDoorCatalog).
# Python is the reference; the page's ``door.js`` must agree, including the seeded draw.

def door_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of a ``pswb-door/1`` spec: ``pages`` (``emoji``, ``label``, ``href``, ``group`` of ``stable`` or ``discover``, and
    ``labels``: language code → the label in that language, which a chrome's 🌐 shows; ``path``: up to two headings the page stands
    under, outermost first), optional ``current`` href, ``k`` pages drawn from the discoverable ones and the draw ``seed``. Two pages
    may not share an href, nor, without a ``path``, an emoji (variation selectors and spaces do not count): the transition notation
    finds a page by its emoji, the first one that has it."""
    if not isinstance(spec, dict) or spec.get("schema") != DOOR_SCHEMA:
        raise ValueError(f"expected schema {DOOR_SCHEMA}")
    if set(spec) - {"schema", "pages", "current", "k", "seed"}:
        raise ValueError("a door has schema, pages, current, k and seed")
    pages_in = spec.get("pages")
    if not isinstance(pages_in, list) or not 1 <= len(pages_in) <= 512:
        raise ValueError("a door lists 1..512 pages")
    seen_emoji: set[str] = set()
    seen_href: set[str] = set()
    pages = []
    for page in pages_in:
        if not isinstance(page, dict) or set(page) - {"emoji", "label", "href", "group", "labels", "path"}:
            raise ValueError("a page has emoji, label, href, group, labels and path")
        path = page.get("path", [])
        if not isinstance(path, (list, tuple)) or len(path) > 2:
            raise ValueError("path lists up to two headings")
        path = [_text_field(heading, "heading", 60) for heading in path]
        emoji = _emoji_field(page.get("emoji"))
        key = emoji_key(emoji)
        group = page.get("group", "stable")
        if not key or group not in ("stable", "discover"):
            raise ValueError("a page needs an emoji and a group of stable or discover")
        href = _door_href(page.get("href"))
        if (not path and key in seen_emoji) or href in seen_href:
            raise ValueError(f"two pages share {'an href' if href in seen_href else 'an emoji'}: {emoji!r} {href!r}")
        seen_emoji.update([] if path else [key])
        seen_href.add(href)
        pages.append({"emoji": emoji, "label": _text_field(page.get("label"), "label", 40), "href": href, "group": group, **({"path": path} if path else {}),
                      **({"labels": _chrome_labels(page["labels"], "labels", 40, [code for code, _ in CHROME_LANGS][1:])} if page.get("labels") else {})})
    if not any(p["group"] == "stable" for p in pages):
        raise ValueError("a door needs at least one stable page (the first is Home)")
    current = spec.get("current")
    if current is not None and current not in seen_href:
        raise ValueError("current must be the href of one of the pages")
    discoverable = sum(p["group"] == "discover" for p in pages)
    k = _bounded_int(spec.get("k", 3), "k", 0, 8)
    if k > discoverable:
        raise ValueError(f"k is {k} but only {discoverable} pages can be drawn")
    return {"schema": DOOR_SCHEMA, "pages": pages, "current": current, "k": k, "seed": _bounded_int(spec.get("seed", 0), "seed", 0, 2**32 - 1)}


def emoji_path(notation: str, pages: list[dict[str, Any]]) -> list[str]:
    """Hrefs visited by ``A → B`` (go) and ``A ↔ B`` (go and come back), left to right, from the pages' emoji. Spaces and variation selectors are
    ignored; an unknown emoji raises ``ValueError`` and nothing is returned. ``🏠 → 🗺️ → 🌍 ↔ 🕶️`` visits all four pages and returns to 🌍."""
    by_key: dict[str, str] = {}
    for p in pages:
        by_key.setdefault(emoji_key(p["emoji"]), p["href"])              # the first page that has the emoji
    parts = re.split("([→↔])", emoji_key(notation))
    path = [parts[0]]
    for arrow, there in zip(parts[1::2], parts[2::2]):
        path.extend([there] if arrow == "→" else [there, path[-1]])
    try:
        return [by_key[key] for key in path]
    except KeyError as error:
        raise ValueError(f"unknown page emoji: {error.args[0]!r}") from None


def mulberry32(seed: int):
    """The seeded generator both languages share (32-bit integer arithmetic, floats in [0, 1)): a draw is the same in Python and in the page."""
    a, mask = seed & 0xFFFFFFFF, 0xFFFFFFFF
    while True:
        a = (a + 0x6D2B79F5) & mask
        t = ((a ^ (a >> 15)) * (a | 1)) & mask
        t = ((t + (((t ^ (t >> 7)) * (t | 61)) & mask)) & mask) ^ t
        yield ((t ^ (t >> 14)) & mask) / 4294967296


def door_draw(seed: int, count: int, k: int) -> list[int]:
    """``k`` distinct indices out of ``count``, chosen by a partial shuffle driven by ``mulberry32(seed)``; the same seed always gives the same draw."""
    if not 0 <= k <= count:
        raise ValueError("k must be from 0 to count")
    rng, order = mulberry32(seed), list(range(count))
    for i in range(k):
        j = i + math.floor(next(rng) * (count - i))
        order[i], order[j] = order[j], order[i]
    return order[:k]


def door_options(spec: Any, seed: int | None = None) -> list[dict[str, Any]]:
    """The pull-down in order: the first stable page (Home), the drawn discoveries, then the other stable pages, each marked ``current`` or not."""
    door = door_validate(spec)
    stable = [p for p in door["pages"] if p["group"] == "stable"]
    found = [p for p in door["pages"] if p["group"] == "discover"]
    drawn = [found[i] for i in door_draw(door["seed"] if seed is None else seed, len(found), door["k"])]
    return [{**p, "current": p["href"] == door["current"], "drawn": p in drawn} for p in [stable[0], *drawn, *stable[1:]]]


def _is_door_card(item: dict[str, Any]) -> bool:
    return (set(item) == {"emoji", "label", "text", "links"}
            and isinstance(item["links"], (list, tuple)) and 0 < len(item["links"]) <= 8
            and all(isinstance(r, dict) and set(r) == {"label", "href"} for r in item["links"])
            and (isinstance(item["text"], str) or isinstance(item["text"], dict) and item["text"] and all(isinstance(t, str) for t in item["text"].values())))


def _door_validate_links(links: Any) -> None:
    if not isinstance(links, (list, tuple)) or len(links) > 8 or any(not isinstance(l, dict) or set(l) != {"emoji", "label", "href"} and not _is_door_card(l) for l in links):
        raise ValueError("links lists up to 8 {emoji, label, href} or {emoji, label, text, links}")


def _door_foot_html(spec: Any, links: Any, size: bool, lang: str, svg_icons: bool) -> str:
    apart = ' target="_blank" rel="noopener noreferrer"'                     # an address of another site opens apart

    def foot_link(href: str, label: Any, inner: str) -> str:
        return (f'<a href="{escape(_door_href(href), quote=True)}" title="{escape(str(label)[:80], quote=True)}" '
                f'aria-label="{escape(str(label)[:80], quote=True)}"{apart if urlsplit(href).scheme else ""}>{inner}</a>')

    extra, cards = "", ""
    for n, l in enumerate(links):
        name, mark = escape(str(l["label"])[:80], quote=True), escape(str(l["emoji"])[:16])
        if "href" in l:
            extra += foot_link(l["href"], l["label"], _chrome_icon(mark, svg_icons))
            continue
        texts = l["text"] if isinstance(l["text"], dict) else {"": l["text"]}
        said = f' data-texts="{_attr_json(texts)}"' if "" not in texts else ""
        extra += f'<button type="button" class="ui-door-card-open" popovertarget="ui-door-card-{n}" title="{name}" aria-label="{name}">{_chrome_icon(mark, svg_icons)}</button>'
        cards += (f'<div class="ui-door-card" id="ui-door-card-{n}" popover aria-label="{name}"><p dir="auto"{said}>{escape(texts.get(lang) or texts.get("en") or texts.get("ja") or next(iter(texts.values())))}</p>'
                  '<ul>' + "".join(f'<li>{foot_link(r["href"], r["label"], escape(str(r["label"])[:80]))}</li>' for r in l["links"]) + '</ul></div>')
    extra += '<span class="ui-door-size" data-page-size title="HTML" data-t="size">📦</span>' if size else ""
    return ('<footer class="ui-door-foot">' + (
        _chrome_icon_notice(svg_icons) if spec is None and 'data-ui-chrome-icon' in extra else "" if spec is None else door_html(spec, compact=True, svg_icons=svg_icons))
        + (f'<p class="ui-door-extras">{extra}</p>' if extra else "") + cards + '</footer>')


def door_html(spec: Any, *, compact: bool = False, foot: bool = False, links: Any = (), size: bool = False, lang: str = "ja", svg_icons: bool = False) -> str:
    """The Door-to-Door pull-down, a way to try the transition notation, and the data the page script needs (escaped).

    ``compact=True`` is the pull-down alone, as one 56px row (🚪 and the select): for a page's header or footer, where the panel's
    words, the draw button and the notation have no room. The same ``door.js`` binds both; ``k`` pages are still drawn.

    ``foot=True`` is that row as the page's foot (``.ui-door-foot``: it stays at the window's foot), followed by ``links``
    (``[{"emoji", "label", "href"}]``, up to 8: an icon each, ``label`` read and shown on hover; an address of another site opens
    apart) and, with ``size=True``, 📦 this page's HTML size, which ``stamp_page_size`` writes once the page is whole. A link may
    instead be ``{"emoji", "label", "text", "links"}``: its icon is a button that opens a card (HTML's ``popover``, no script) with
    ``text`` (a string, or ``{language: text}`` that follows ⚙️'s language and is first shown in ``lang``, the page's, else English,
    else Japanese) and its own ``links`` (``[{"label", "href"}]``, up to 8),
    say 🐦 who made the site and where else to find them. A foot with ``spec=None`` has no pull-down: a page whose only ways out are
    the header's own (🏠 🐙) needs no 🚪 to repeat them. ``svg_icons=True`` opts into local SVGs for compact controls."""
    if (links or size) and not foot:
        raise ValueError("links and size belong to the door's foot (foot=True)")
    _door_validate_links(links)
    if foot:
        return _door_foot_html(spec, links, size, lang, svg_icons)
    door = door_validate(spec)
    options, heading = "", ""                                               # 🧭 a page under headings: its first is the group, its second leads its name
    for o in door_options(door):
        first, *second = o.get("path", [""])
        if first != heading:
            options += ("</optgroup>" if heading else "") + (f'<optgroup label="{escape(first, quote=True)}">' if first else "")
            heading = first
        options += (f'<option value="{escape(o["href"], quote=True)}"{" selected disabled" if o["current"] else ""}>{escape("".join(h + " › " for h in second))}'
                    f'{escape(o["emoji"])} {escape(o["label"])}{" (current)" if o["current"] else ""}</option>')
    options += "</optgroup>" if heading else ""
    data = _attr_json({"pages": door["pages"], "k": door["k"], "seed": door["seed"], "current": door["current"]})
    if compact:
        return ('<div class="ui-door ui-door-compact" id="door" data-ui-door data-door-draws="0" data-door="' + data + '">'
                f'<label for="door-select" title="Door-to-Door" data-t="door"><span aria-hidden="true">{_chrome_icon("🚪", svg_icons)}</span><span class="ui-visually-hidden">Door-to-Door</span></label>'
                f'{_chrome_icon_notice(svg_icons)}<select class="ui-input" id="door-select" data-door-select>{options}</select></div>')
    return ('<section class="ui-panel ui-door" id="door" data-ui-door data-door-draws="0" data-door="' + data + '"><h2>Door-to-Door</h2>'
            '<p class="ui-muted">Jump to another tool without going Home first. Some entries are drawn at random; the same seed draws the same ones in Python and here.</p>'
            f'<label for="door-select">Door-to-Door tools</label><div class="ui-door-row"><select class="ui-input" id="door-select" data-door-select>{options}</select> '
            '<button class="ui-button" type="button" data-door-draw>Draw again</button></div>'
            '<p class="ui-muted" role="status" aria-live="polite" data-door-status>Pick a destination.</p>'
            '<h3>Transitions by emoji</h3><p class="ui-muted"><code>A → B</code> goes, <code>A ↔ B</code> goes and comes back. Spaces and variation selectors are ignored.</p>'
            '<label for="door-notation">Notation</label><input class="ui-input" id="door-notation" data-door-notation value="🏠 ↔ 🧭" autocomplete="off">'
            '<ol class="ui-door-path" data-door-path></ol><p class="ui-muted" role="status" data-door-note></p></section>')


class _DoorReader(HTMLParser):
    """A page read in document order (a ``<template>``'s content where it stands): each link with the headings above it. A heading
    holds for the element it stands in (a card's ``<h3>`` ends with the card)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.open: list[str] = []                                          # the elements open now
        self.headings: dict[int, list] = {}                                # level → [text, depth of the element it stands in]
        self.found: list[tuple[list, str, str, bool]] = []                 # (headings above, label, href, the heading's own link)
        self.quiet, self.heading, self.link, self.text = 0, 0, None, ""
        self.hidden: list[int] = []                                        # where an aria-hidden element opened: its words are not said

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.quiet += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self.heading, self.text = int(tag[1]), ""
            self.headings = {level: said for level, said in self.headings.items() if level < self.heading}
            self.headings[self.heading] = ["", len(self.open)]
        elif tag == "a" and dict(attrs).get("href"):
            said = dict(attrs)
            self.link, self.text = [said["href"], said.get("aria-label") or said.get("title") or "", self.text], self.text if self.heading else ""
        if tag not in ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"):
            if dict(attrs).get("aria-hidden") == "true":
                self.hidden.append(len(self.open))
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag in self.open:                                               # an element left open (<p>, <li>) ends with the one around it
            del self.open[len(self.open) - 1 - self.open[::-1].index(tag):]
            self.hidden = [depth for depth in self.hidden if depth < len(self.open)]
            self.headings = {level: said for level, said in self.headings.items() if said[1] <= len(self.open) or level == self.heading}
        if tag in ("script", "style"):
            self.quiet -= 1
        elif self.heading and tag == f"h{self.heading}":
            self.headings[self.heading][0] = " ".join(self.text.split())
            self.heading = 0
        elif tag == "a" and self.link:
            href, named, before = self.link
            self.link = None
            label = " ".join(self.text.split()) or " ".join(named.split())
            self.text = self.text if self.heading else before
            self.found.append(([said for level, said in sorted(self.headings.items()) if level > 1], label, href, bool(self.heading)))

    def handle_data(self, data):
        if not self.quiet and not self.hidden:
            self.text += data


def page_doors(page: str) -> list[dict[str, Any]]:
    """🚪 Every place a page leads to in one step, as a door's pages (``door_validate``: ``emoji``, ``label``, ``href`` and ``path``),
    read from the page itself, so a link added to it is a door: in the page's order, each address once (links to the page's own
    ``#parts`` and other schemes left out). A page is named by the headings it stands under, three names at most: ``path`` holds
    the first two (``<h2>`` and below, each for the element it stands in; an ``<h1>`` starts anew) and ``label`` the link's words.
    A link that is its heading's place takes the heading's words, with the headings above as its ``path``: the heading's own link
    (``<h3><a>``), and one that only says to go (``開く →``: words ending in →, no emoji). An address written out loses its
    scheme. Its emoji is its label's, else its nearest heading's, else 🔗. ``<template>`` content is read where it stands."""
    reader = _DoorReader()
    reader.feed(page)
    mark = lambda words: next((token for token in words.split(" ")[:1] if token and not any(c.isascii() or c.isalnum() for c in token) and len(token) <= 16), "")
    pages, seen = [], set()
    for above, label, href, own in reader.found:
        above = [said[0] for said in above if said[0]]
        if above and (own or (label.endswith("→") and not mark(label))):  # the heading's place
            label = above.pop()
        label = re.sub(r"^https?://", "", re.sub(r"\s*[→↗]\s*$", "", label)).strip().rstrip("/")
        try:
            href = _door_href(href)
        except ValueError:
            continue
        if not label or href.startswith("#") or href in seen or len(pages) == 512:
            continue
        seen.add(href)
        emoji = mark(label) or next((mark(heading) for heading in reversed(above) if mark(heading)), "") or "🔗"
        pages.append({"emoji": emoji, "label": (label[len(mark(label)):].strip() or label)[:40], "href": href,
                      **({"path": [heading[:60] for heading in above[:2]]} if above else {})})
    return pages


def stamp_page_size(page: str) -> str:
    """📦 The page with its own HTML size (KB, what the browser downloads first) written into the door's foot
    (``door_html(..., foot=True, size=True)``). Call it once more after a step that changes the page: it rewrites the number."""
    for _ in range(3):   # the number is part of the page: measure again until the page it is written into says the same
        stamped = re.sub(r'(<span class="ui-door-size"[^>]*>)[^<]*(</span>)', lambda m: f'{m[1]}📦 {len(page.encode("utf-8")) / 1024:.0f} KB{m[2]}', page)
        if stamped == page:
            break
        page = stamped
    return page


# --- Source panel: a name (one GET) or pasted JSON, read through a declarative spec into tables -----------------------------------
SOURCE_LIMIT = 2 * 1024 * 1024
_SOURCE_PLACEHOLDER = re.compile(r"\{([a-z0-9_.]+)\}")


def source_spec(spec: Any) -> dict[str, Any]:
    """Check a source-panel spec (a consumer's JSON) and return it. The consumer keeps the protocol: only the shape is checked here.

    ``id`` (panel id), ``label``, ``name`` (regex a trimmed lower-cased name must match), ``url`` (https, one ``{name}``), ``title`` (``{key}`` takes a
    top-level value), ``tables``: each ``{headers, rows: [[cell...]]}`` (one row) or ``{headers, each: path, sort?, cells: [cell...]}`` (one row per
    list item). A cell is ``{key: path}`` (dot path, objects only) plus at most one of ``pick``/``sort``/``sep`` (a list: sort by number, pick a path,
    join with ``sep``, default ``", "``), ``div`` (a number divided; one decimal when whole) or ``yes`` (a boolean shown as this text, else empty)."""
    if not isinstance(spec, dict):
        raise ValueError("a source spec is an object")
    known = {"id", "label", "heading", "note", "placeholder", "name", "url", "title", "tables", "limit", "error", "missing"}
    if set(spec) - known or not {"id", "label", "name", "url", "title", "tables"} <= set(spec):
        raise ValueError("a source spec has id, label, name, url, title and tables (and heading, note, placeholder, limit, error, missing)")
    def text(key: str, size: int) -> bool:
        return isinstance(spec.get(key, ""), str) and len(spec.get(key, "")) <= size
    if not (isinstance(spec["id"], str) and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", spec["id"])):
        raise ValueError("id is a lower-case token")
    if not all(text(k, 400) for k in ("label", "heading", "note", "placeholder", "title", "error", "missing")):
        raise ValueError("source spec texts are at most 400 characters")
    pattern = spec["name"]
    if not (isinstance(pattern, str) and 0 < len(pattern) <= 200 and pattern.isascii() and pattern.isprintable() and "(?" not in pattern):
        raise ValueError("name is a plain ASCII pattern of at most 200 characters, without groups that start with (?")
    try:
        re.compile(pattern, re.ASCII)
    except re.error:
        raise ValueError("name is not a valid pattern") from None
    url = spec["url"]
    if not (isinstance(url, str) and url.startswith("https://") and url.count("{name}") == 1 and not re.search(r"[\s\\]", url)
            and "@" not in url.split("/", 3)[2]):
        raise ValueError("url is an https address with one {name} and no credentials")
    limit = spec.get("limit", SOURCE_LIMIT)
    if type(limit) is not int or not 1 <= limit <= SOURCE_LIMIT:
        raise ValueError("limit is 1 byte to 2 MiB")
    tables = spec["tables"]
    if not (isinstance(tables, list) and 1 <= len(tables) <= 8):
        raise ValueError("tables are one to eight")
    for table in tables:
        if not isinstance(table, dict) or not (isinstance(table.get("headers"), list) and 1 <= len(table["headers"]) <= 12
                                               and all(isinstance(h, str) for h in table["headers"])):
            raise ValueError("a table has one to twelve text headers")
        each = "each" in table
        if each == ("rows" in table) or set(table) - ({"headers", "each", "sort", "cells"} if each else {"headers", "rows"}):
            raise ValueError("a table is {headers, rows} or {headers, each, sort?, cells}")
        if each and not (isinstance(table["each"], str) and table["each"] and isinstance(table["cells"], list)):
            raise ValueError("each is a path and cells a list")
        rows = [table["cells"]] if each else table["rows"]
        if not (isinstance(rows, list) and len(rows) <= 64 and all(isinstance(r, list) and len(r) == len(table["headers"]) for r in rows)):
            raise ValueError("every row has one cell per header")
        for row in rows:
            for cell in row:
                if not (isinstance(cell, dict) and isinstance(cell.get("key"), str) and cell["key"] and set(cell) <= {"key", "pick", "sort", "sep", "div", "yes"}):
                    raise ValueError("a cell is {key, pick?, sort?, sep?, div?, yes?}")
                if "div" in cell and (type(cell["div"]) not in (int, float) or cell["div"] == 0):
                    raise ValueError("div is a nonzero number")
    return spec


def source_name(spec: Any, text: Any) -> str:
    """The name to ask for: ASCII-blank-trimmed, lower-cased, and the whole of it must match ``spec["name"]`` (a pattern both Python and JavaScript read the same); else empty."""
    value = str(text if text is not None else "").strip(" \t\n\r\f\v").lower()  # ASCII blanks only: JavaScript's trim() would differ
    return value if re.fullmatch(source_spec(spec)["name"], value, re.ASCII) else ""


def source_url(spec: Any, name: Any) -> str:
    """The one address a name is read from, the name percent-encoded as encodeURIComponent does (empty for an invalid name)."""
    clean = source_name(spec, name)
    return source_spec(spec)["url"].replace("{name}", quote(clean, safe="!'()*")) if clean else ""  # as encodeURIComponent


def _source_get(data: Any, path: str) -> Any:
    for part in path.split("."):
        if not (isinstance(data, dict) and part in data):
            raise ValueError("missing " + path)
        data = data[part]
    return data


def _source_scalar(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):  # a whole 1.0 reads as the integer 1, as JavaScript reads it
        return str(int(value)) if value.is_integer() else str(value)
    raise ValueError("not a scalar")


def _source_number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("not a number")
    return value


def _source_cell(cell: dict[str, Any], context: Any) -> str:
    value = _source_get(context, cell["key"])
    if isinstance(value, list):
        if "sort" in cell:
            value = sorted(value, key=lambda row: _source_number(_source_get(row, cell["sort"])))
        return cell.get("sep", ", ").join(_source_scalar(_source_get(row, cell["pick"]) if "pick" in cell else row) for row in value)
    if "yes" in cell:
        if not isinstance(value, bool):
            raise ValueError("not a boolean")
        return cell["yes"] if value else ""
    if "div" in cell:
        result = _source_number(value) / cell["div"]
        return f"{result:.1f}" if result == int(result) else str(result)
    return _source_scalar(value)


def source_extract(spec: Any, source: Any) -> dict[str, Any]:
    """``{title, tables: [{headers, rows}]}`` from JSON text (or an object) through ``spec``; ValueError says what was wrong."""
    spec = source_spec(spec)
    data = source
    if isinstance(source, str):
        limit = spec.get("limit", SOURCE_LIMIT)
        if len(source.encode("utf-8")) > limit:
            raise ValueError(f"source exceeds {limit} bytes")
        try:
            data = json.loads(source)
        except (ValueError, RecursionError):  # a pathologically deep document is refused like any non-JSON
            raise ValueError("source is not JSON") from None
    try:
        title = _SOURCE_PLACEHOLDER.sub(lambda m: _source_scalar(_source_get(data, m.group(1))), spec["title"])
        tables = []
        for table in spec["tables"]:
            if "each" in table:
                items = _source_get(data, table["each"])
                if not isinstance(items, list):
                    raise ValueError("not a list")
                if "sort" in table:
                    items = sorted(items, key=lambda row: _source_number(_source_get(row, table["sort"])))
                rows = [[_source_cell(cell, item) for cell in table["cells"]] for item in items]
            else:
                rows = [[_source_cell(cell, data) for cell in row] for row in table["rows"]]
            tables.append({"headers": list(table["headers"]), "rows": rows})
    except (ValueError, TypeError, RecursionError):
        raise ValueError(spec.get("error") or "not the expected response") from None
    return {"title": title, "tables": tables}


def source_panel_html(spec: Any, *, heading_level: int = 2) -> str:
    """The panel ``source.js`` binds: Fetch asks one address once, Open shows it, and pasted JSON is read with no network. The spec rides in an attribute."""
    spec = source_spec(spec)
    level = heading_level if type(heading_level) is int and 1 <= heading_level <= 6 else 2
    pid = spec["id"]
    data = _attr_json(spec)
    return (f'<section class="ui-panel ui-source" id="source-{pid}" data-ui-source data-source-spec="{data}">'
            f'<h{level}>{escape(spec.get("heading") or spec["label"])}</h{level}>'
            + (f'<p class="ui-muted">{escape(spec["note"])}</p>' if spec.get("note") else "")
            + f'<label for="{pid}-name">{escape(spec["label"])}</label><div class="ui-source-row">'
            f'<input class="ui-input" id="{pid}-name" data-source-name placeholder="{escape(spec.get("placeholder", ""), quote=True)}" autocomplete="off"> '
            '<button class="ui-button" type="button" data-source-fetch>Fetch</button> '
            '<button class="ui-button" type="button" data-source-open>Open JSON</button></div>'
            f'<label for="{pid}-text">Pasted JSON</label><textarea class="ui-input" id="{pid}-text" data-source-text rows="8"></textarea>'
            '<button class="ui-button" type="button" data-source-extract>Extract</button>'
            '<p class="ui-muted" role="status" aria-live="polite" data-source-status></p>'
            '<p class="ui-source-error" role="alert" data-source-error hidden></p><pre class="ui-output" data-source-output hidden></pre></section>')
