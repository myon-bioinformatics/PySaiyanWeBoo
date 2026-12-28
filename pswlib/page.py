"""Page documents: a page spec's blocks and the HTML document around them, split out of pysaiyanweboo.py (#710).

``page_document`` builds a page from its spec, ``_page_block`` draws one block, and ``render_document`` wraps a body
in the document. ``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.page``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import contextvars
import functools
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections.abc import Mapping
from html import escape, unescape
from typing import Any, Sequence
from urllib.parse import urlencode, urlsplit

from pswlib import chrome as chromelib
from pswlib.assets import asset_text

_ENTRY_NAMES = (
    "AUTO_THEME", "CANDIDATE_THEMES", "COMPONENTS", "EMBEDDED_UI_JS", "HOME_MANIFEST", "MODE_PANELS", "THEMES",
    "TOOL_SCREEN_PATTERNS", "_PageStyles", "_REGISTERED_THEME_CSS", "_RUNBOOK_IMPORTS", "_SLUG40", "_component_source",
    "_css_once", "_element_id", "_home_spec", "_js_join", "_media_active", "_native_parameter_fields",
    "_refuse_style_end", "_require_local_or_https", "_require_local_script_path", "_shared_module_import",
    "_spec_href", "_spec_text", "_theme_name", "core_css", "css_source", "details", "file_capacity_html",
    "generator_meta", "js_modules", "js_source", "layout_presets_css", "layout_switch_html", "media_timeline_css",
    "media_timeline_html", "media_timeline_spec", "mode_panels_css", "mode_panels_html", "module_asset",
    "module_csp_hash", "module_script", "notice", "output_palettes", "parameter_controls_html", "progress_html",
    "revision_html", "runbook_html", "scroll_html", "stat_tiles", "study_css", "study_html", "switch_html", "table",
    "text_panel", "tool_screen_html",
)
_bound = False


def _bind_entry() -> None:
    """Copy the helpers that still live in ``pysaiyanweboo`` into this module's globals, once it has finished loading."""
    global _bound
    if _bound:
        return
    entry = sys.modules.get("pysaiyanweboo")
    if entry is None or not hasattr(entry, "table"):
        import pysaiyanweboo as entry  # noqa: F811
    from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
    from pswlib import tool_screens as toolslib  # 🧰 #710: tool screens live in pswlib/tool_screens.py
    from pswlib import runbook as runbooklib  # 🤖 #710: runbooks live in pswlib/runbook.py
    from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
    from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
    from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py
    from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import parts as partslib  # #710: page parts live in pswlib/parts.py
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (guidelib if hasattr(guidelib, name) else toolslib if hasattr(toolslib, name) else runbooklib if hasattr(runbooklib, name) else controlslib if hasattr(controlslib, name) else studylib if hasattr(studylib, name) else themelib if hasattr(themelib, name) else formslib if hasattr(formslib, name) else sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else themelib if hasattr(themelib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
    missing = [name for name, src in sources.items() if not hasattr(src, name)]
    if missing:
        raise ImportError(f"pysaiyanweboo is missing {missing}")
    globals().update({name: getattr(src, name) for name, src in sources.items()})
    _bound = True


def _from_entry(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        _bind_entry()
        return fn(*args, **kwargs)
    return wrapper


@_from_entry
def render_document(
    text: str = "",
    *,
    title: str = "PySaiyanWeBoo",
    theme: str = "modern",
    css: str = "",
    stylesheets: tuple[str, ...] = (),
    scripts: tuple[str, ...] = (),
    embedded_modules: tuple[str, ...] = (),
    module_mode: str = "inline",
    module_nonce: str | None = None,
    trusted_html: str | None = None,
    favicon: str | None = None,
    touch_icon: str | None = None,
    description: str | None = None,
    url: str | None = None,
) -> str:
    """Wrap escaped text or trusted HTML with CSS; scripts are opt-in links only.

    ``favicon`` and ``touch_icon`` are optional PNG links (a local path or an HTTPS URL) for the tab and the home screen.
    🏷 ``description`` (what the page says of itself) is its ``<meta name="description">`` and, with the title, its Open Graph card
    (``og:title``, ``og:description``, ``og:type``); ``url``, the page's own HTTPS address, is its ``<link rel="canonical">`` and ``og:url``.

    CSS is caller-authored. Reject an HTML raw-text terminator rather than allow
    it to escape the style element. Stylesheets allow local or HTTPS paths;
    scripts allow only local paths, without query/fragment. Callers own script contents, imports and serving without remote redirects.
    trusted_html is verbatim and may bypass these link checks (including via a
    base element); it must only contain caller-audited HTML. This is an HTML
    emitter, not a general HTML/CSS/JS sanitizer or provenance verifier.
    """
    if not _theme_name(theme):
        raise ValueError("unknown theme")
    css = _css_once(_refuse_style_end(css))                                    # 🧹 a sheet the caller joined twice (tabs_css() and a fragment's) once (#689)
    links = []
    for href in stylesheets:
        _require_local_or_https(href, label="stylesheet")
        links.append(f'<link rel="stylesheet" href="{escape(href, quote=True)}">')
    for href, tag in ((favicon, '<link rel="icon" type="image/png" href="{}">'), (touch_icon, '<link rel="apple-touch-icon" href="{}">')):
        if href is not None:
            if not isinstance(href, str) or not href:
                raise ValueError("an icon is a path or an HTTPS URL")
            _require_local_or_https(href, label="icon", allow_query=False)
            links.append(tag.format(escape(href, quote=True)))
    if url is not None:
        if not isinstance(url, str) or not url.startswith("https://") or any(c in url for c in "\"<> "):
            raise ValueError("url is the page's own HTTPS address")
        links.append(f'<link rel="canonical" href="{escape(url, quote=True)}"><meta property="og:url" content="{escape(url, quote=True)}">')
    if description is not None:
        if not isinstance(description, str) or not description.strip():
            raise ValueError("description is the page's words about itself")
        said = escape(" ".join(description.split()), quote=True)
        links.insert(0, f'<meta name="description" content="{said}"><meta property="og:type" content="website">'
                        f'<meta property="og:title" content="{escape(title, quote=True)}"><meta property="og:description" content="{said}">')
    style = f"<style>{css}</style>" if css else ""
    body = text_panel(text, heading=title) if trusted_html is None else trusted_html
    script_tags = []
    for src in scripts:
        _require_local_script_path(src, label="script")
        script_tags.append(f'<script type="module" src="{escape(src, quote=True)}"></script>')
    if len(set(embedded_modules)) != len(embedded_modules):
        raise ValueError("duplicate embedded module")
    for name in embedded_modules:
        data, _ = module_asset(name)
        script_tags.append(module_script(data.decode("utf-8"), mode=module_mode, nonce=module_nonce))
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'{generator_meta()}'
        f'<title>{escape(title)}</title>{"".join(links)}{style}</head>'
        f'<body data-ui-theme="{theme}">{body}{"".join(script_tags)}</body></html>\n'
    )


PAGE_SCHEMA = "pswb-page/1"


PAGE_BLOCKS = ("heading", "text", "output", "table", "card", "links", "image", "kv", "badges", "section", "tabs", "runbook", "journal", "stats", "progress", "details", "study", "quiz", "mode-panels", "media-timeline", "revision", "file-capacity", "params", "tool-screen", "notice", "stepper", "list", "face",
               "accordion", "bubbles", "breadcrumb", "checklist", "dialog", "divider", "filter", "gallery", "rating", "screen", "switch",
               "nav", "menu", "pager", "search", "tally")


_STATIC_PAGE_BLOCKS = frozenset({"heading", "text", "output", "table", "card", "links", "image", "kv",
                                 "badges", "section", "tabs", "mode-panels", "stats", "progress", "details", "media-timeline", "revision", "params", "tool-screen", "notice", "stepper", "list", "face",
                                 "accordion", "bubbles", "breadcrumb", "checklist", "dialog", "divider", "filter", "gallery", "rating", "screen", "switch",
                                 "nav", "menu", "pager", "search", "tally"})


# 🗂️ tabs: CSS-only radio tabs (no script), up to this many per block; page_document adds the rules below.
_TABS_MAX = 8


_TABS_CSS = asset_text("tabs-css.css")


@_from_entry
def tabs_css() -> str:
    """🗂️ The rules ``tabs_html`` needs (radio tabs, up to 8 per group): for a page that does not load them with ``page_document``."""
    return _TABS_CSS


@_from_entry
def tabs_html(tabs: Any, *, id: str) -> str:
    """🗂️ Tabs with no script: ``tabs`` lists 2..8 ``(label, trusted_html)``, the first shown; ``id`` (1..40 of a-z, 0-9, -) names the group.
    The labels stay on one row, which scrolls sideways when they are wider than the page; the picked or focused one comes into view.
    Radio inputs and labels, so the keyboard and a page without JavaScript both work; the rules are ``tabs_css()`` (or ``component_parts("tabs", …)``).
    A panel's animations start each time it is shown (``display`` turns it on), so a bar can grow on its own when its tab opens."""
    if not isinstance(tabs, (list, tuple)) or not 2 <= len(tabs) <= _TABS_MAX or any(not isinstance(t, (list, tuple)) or len(t) != 2 for t in tabs):
        raise ValueError(f"tabs lists 2..{_TABS_MAX} (label, html)")
    if not isinstance(id, str) or not _SLUG40.fullmatch(id):
        raise ValueError("tabs id is 1..40 of a-z, 0-9 and -")
    return _tabs_markup(tabs, id=id)


@_from_entry
def _tabs_markup(tabs: Any, *, id: str, container_class: str = "ui-tabs",
                 container_attrs: str = "", panel_attrs: tuple[str, ...] | None = None, select: str = "") -> str:
    """Shared radio-tab markup. Extra attributes are written on the container and each direct panel.
    ``select`` (its accessible name) puts a native pull-down in place of the row of labels."""
    name = f"ui-tabs-{id}"
    extras = panel_attrs if panel_attrs is not None else ("",) * len(tabs)
    if len(extras) != len(tabs):
        raise ValueError("tabs panel attributes match the tab list")
    labels = [escape(_spec_text(label, "tab label", limit=100, required=True)) for label, _ in tabs]
    if select:
        # autocomplete=off: a reload opens the first panel again, as the pull-down says
        heads = (f'<label class="ui-tab-row"><span aria-hidden="true">🗂️</span><select id="{name}" aria-label="{escape(select, quote=True)}" autocomplete="off">'
                 + "".join(f"<option>{label}</option>" for label in labels) + "</select></label>")
        extras = [f'{extra} data-ui-tab="{label}"' for extra, label in zip(extras, labels)]
    else:
        heads = '<div class="ui-tab-row">' + "".join(
            f'<span><input type="radio" class="ui-tab-input" name="{name}" id="{name}-{i}"{" checked" if i == 0 else ""}>'
            f'<label class="ui-tab" for="{name}-{i}">{label}</label></span>' for i, label in enumerate(labels)) + "</div>"
    panels = "".join(f'<div class="ui-tab-panel"{extra}>{body}</div>' for extra, (_, body) in zip(extras, tabs))
    return f'<div class="{container_class}" data-ui-tabs{container_attrs}>{heads}{panels}</div>'


@_from_entry
def _page_stats_block(block: Mapping[str, Any]) -> str:
    items = block.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError("stats has 1..100 items")
    checked = []
    for item in items:
        if not isinstance(item, list) or len(item) not in (2, 3):
            raise ValueError("stat items are [label, value, optional hint]")
        label, value, *hint = item
        if type(value) in (int, float):
            try:
                finite = math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError("stat number must be finite")
            value = str(value)
        value = _spec_text(value, "stat value", limit=1000)
        label = _spec_text(label, "stat label", limit=300, required=True)
        checked.append((label, value, *(_spec_text(h, "stat hint", limit=500) for h in hint)))
    return stat_tiles(tuple(checked))


@_from_entry
def _page_face_block(block: Mapping[str, Any]) -> str:
    wear, colors = block.get("wear", []), block.get("colors", {})
    if not isinstance(wear, list) or not isinstance(colors, dict):
        raise ValueError("face wear is a list and colors a mapping")
    from pswlib.round_face import round_face_html   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py

    return round_face_html(wear=wear, colors=colors, size=block.get("size", 96), label=block.get("label", ""),
                           expression=block.get("expression"), eyes=block.get("eyes"), mouth=block.get("mouth"),
                           cheeks=block.get("cheeks"), emoji=block.get("emoji", ""), style=block.get("style", "flat"),
                           shape=block.get("shape", "round"), badge=block.get("badge", ""))


@_from_entry
def _stepper_steps(steps: Any, *, tall: bool = False) -> list[tuple[str, str, str]]:
    """Each step as (label, note, time): a step is text or ``{label, note?}``. ``tall`` (look: timeline) takes up to 30, and a ``time``."""
    if not isinstance(steps, list) or not 2 <= len(steps) <= (30 if tall else 8):
        raise ValueError("a timeline has 2..30 steps" if tall else "stepper has 2..8 steps")
    out = []
    for step in steps:
        note = time = ""
        if isinstance(step, dict):
            if step.keys() - ({"label", "note", "time"} if tall else {"label", "note"}):
                raise ValueError("a step is text or has label and optional note" + (" and time" if tall else ""))
            note = _spec_text(step["note"], "step note", limit=100) if "note" in step else ""
            time = _spec_text(step["time"], "step time", limit=40) if "time" in step else ""
            step = step.get("label")
        out.append((_spec_text(step, "step", limit=100, required=True), note, time))
    return out


@_from_entry
def _is_timeline(block: Mapping[str, Any]) -> bool:
    if block.get("look", "") not in ("", "timeline"):
        raise ValueError("stepper look is timeline")
    return block.get("look") == "timeline"


def _tally_spec(block: Mapping[str, Any]) -> dict[str, Any]:
    """A tally's fields, checked: ``rows`` of (item, value, most, count or choice number); an item without text is a gap between cells."""
    def whole(row: Mapping[str, Any], key: str, low: int, high: int, default: int) -> int:
        if type(row.get(key, default)) is not int or not low <= row.get(key, default) <= high:
            raise ValueError(f"tally {key} is a whole number in {low}..{high}")
        return row.get(key, default)
    cells, choices, items = "cells" in str(block.get("look", "")).split(), block.get("choices", []), block.get("items")
    if not isinstance(choices, list) or len(choices) > 9 or len(choices) == 1:
        raise ValueError("tally has 2..9 choices")
    for choice in choices:
        if not isinstance(choice, dict) or choice.keys() != {"text", "value"}:
            raise ValueError("a tally choice has text and value")
        _spec_text(choice["text"], "tally choice", limit=100, required=True)
        whole(choice, "value", -1_000_000, 1_000_000, 0)
    if choices and (cells or _row_flag(block, "one")):
        raise ValueError("tally choices go with rows, not with cells or one")
    if not isinstance(items, list) or not 1 <= len(items) <= 120:
        raise ValueError("tally has 1..120 items")
    rows, chosen = [], 0
    for item in items:
        if not isinstance(item, dict) or item.keys() - {"text", "icon", "note", "value", "most", "count", "off"}:
            raise ValueError("a tally item has text and optional icon, note, value, most, count and off")
        row = _filled(item)
        if "text" not in row and cells and not row:
            rows.append(({}, 0, 0, 0))
            continue
        _spec_text(row.get("text"), "tally text", limit=300, required=True)
        most = len(choices) if choices else whole(row, "most", 1, 9, 1)
        if choices and row.keys() & {"most", "value"} or most > 1 and not choices and (cells or _row_flag(block, "one")):
            raise ValueError("tally: most counts a row's own number; choices, cells and one do without it")
        count = whole(row, "count", 0, most, 0)
        if _row_flag(row, "off") and count:
            raise ValueError("a tally item that is off is not chosen")
        chosen += count > 0
        rows.append((row, whole(row, "value", -1_000_000, 1_000_000, 0), most, count))
    if _row_flag(block, "one") and chosen > 1:
        raise ValueError("tally one: true starts with one item chosen at most")
    return {"rows": rows, "choices": choices, "cells": cells, "columns": whole(block, "columns", 1, 12, 6),
            "label": _spec_text(block.get("label", "数える"), "tally label", limit=100, required=True), "unit": _spec_text(block.get("unit", ""), "tally unit", limit=20),
            "sums": bool(choices) or any("value" in row for row, *_ in rows)}


def _page_tally_block(block: Mapping[str, Any]) -> str:
    """🧮 Rows (or ``look: cells``, a seat map) a reader chooses from; CSS counters keep the number chosen and the total. A row is a
    checkbox, a native pull-down of 0..``most`` (≤ 9), or, with ``choices``, one of those shared answers and its points; ``one: true``
    makes radios. A native reset puts the first state back. No script; nothing is stored or sent."""
    spec, look = _tally_spec(block), _block_look(block, "cells")
    label, unit, one = escape(spec["label"], quote=True), escape(spec["unit"]), _row_flag(block, "one")
    kind = f'type="radio" name="ui-tally-{_block_id(block)}"' if one else 'type="checkbox"'
    rows = []
    for row, value, most, count in spec["rows"]:
        if not row:
            rows.append('<li aria-hidden="true"></li>')
            continue
        off = " disabled" if row.get("off") else ""
        words = _row_text(row, "icon", "b", limit=8, attrs=' aria-hidden="true"') + _row_text(row, "text", "span") + _row_text(row, "note", "small", limit=100)
        price = f'<span class="ui-list-value">{value}{" " if unit else ""}{unit}</span>' if "value" in row and not spec["cells"] else ""
        style = f' style="--v:{value}"' if value else ""
        if spec["choices"] or most > 1:
            names = [escape(choice["text"]) for choice in spec["choices"]] or [str(n) for n in range(1, most + 1)]
            options = "".join(f'<option{" selected" if n == count else ""}>{name}</option>' for n, name in enumerate(["—" if spec["choices"] else "0", *names]))
            rows.append(f'<li{style}><label class="ui-list-row">{words}{price}<select autocomplete="off"{off}>{options}</select></label></li>')
        else:
            box = f'<input {kind} autocomplete="off"{" checked" if count else ""}{off}>'
            rows.append(f'<li{style}><label>{box}{words}</label></li>' if spec["cells"] else f'<li{style}><label class="ui-list-row">{box}{words}{price}</label></li>')
    points = "".join(f"--c{n}:{choice['value']};" for n, choice in enumerate(spec["choices"], 1))
    holder = f'<ul class="ui-tally-cells" style="--n:{spec["columns"]}"' if spec["cells"] else '<ul class="ui-list"'
    note = _row_text(_filled(block), "note", "small")
    # method=dialog: Enter in a box sends nothing anywhere
    return (f'<form class="ui-tally" method="dialog" aria-label="{label}"{f" data-ui-answers style={chr(34)}{points}{chr(34)}" if points else ""}{look}>'
            f'<p><b>{escape(spec["label"])}</b></p>{holder}>{"".join(rows)}</ul>'
            '<p class="ui-tally-sum"><button type="reset" class="ui-button" aria-label="最初に戻す">↺</button><span>計 <i></i></span>'
            + (f'<b>合計 <i></i>{" " if unit else ""}{unit}</b>' if spec["sums"] else "") + f"</p>{note}</form>")


def _terminal_tally_block(block: Mapping[str, Any]) -> list[str]:
    from pswlib.ascii_artist import _cell_width
    spec = _tally_spec(block)
    unit, choices, lines, number, total = " " + spec["unit"] if spec["unit"] else "", spec["choices"], ["🧮 " + spec["label"]], 0, 0
    width = max((_cell_width(row.get("text", "")) for row, *_ in spec["rows"]), default=0)
    drawn = []
    for row, value, most, count in spec["rows"]:
        number += bool(count) if choices else count
        total += choices[count - 1]["value"] if choices and count else value * count
        if spec["cells"]:
            before, after = "[]" if count else "× " if row.get("off") else "  "
            drawn.append(before + row.get("text", "") + after + " " * (width - _cell_width(row.get("text", ""))))
            continue
        mark = "×" if row.get("off") else f"[{choices[count - 1]['text'] if count else '—'}]" if choices else f"[{count}]" if most > 1 else "☑" if count else "☐"
        lines.append(f"{mark} " + (row["icon"] + " " if "icon" in row else "") + row["text"] + (f" — {row['note']}" if "note" in row else "")
                     + (f"  {value}{unit}" if "value" in row else ""))
    lines += ["".join(drawn[at:at + spec["columns"]]).rstrip() for at in range(0, len(drawn), spec["columns"])]
    lines.append(f"計 {number}" + (f"  合計 {total}{unit}" if spec["sums"] else ""))
    return lines + (block["note"].split("\n") if block.get("note", "").strip() else [])


def _page_stepper_block(block: Mapping[str, Any]) -> str:
    tall = _is_timeline(block)
    steps, current = _stepper_steps(block.get("steps"), tall=tall), block.get("current", 0 if tall else 1)
    if type(current) is not int or not (0 if tall else 1) <= current <= len(steps) + 1:   # 0: a plan, nothing under way; one past the last step: every step is done
        raise ValueError("stepper current is a step number from 1")
    label = _spec_text(block.get("label", "手順"), "stepper label", limit=100, required=True)
    return (f'<ol class="ui-stepper" aria-label="{escape(label, quote=True)}"{' data-ui-look="timeline"' if tall else ""}>' + "".join(
        "<li" + (' data-state="done"' if n < current else ' aria-current="step"' if n == current else "") + ">"
        + (f"<span>{escape(time)}</span> " if time else "") + escape(step)
        + ('<span class="ui-visually-hidden">（済）</span>' if n < current else "")
        + (f"<small>{escape(note)}</small>" if note else "") + "</li>"
        for n, (step, note, time) in enumerate(steps, 1)) + "</ol>")


@_from_entry
def _list_value(value: Any) -> str:
    """A list row's trailing value: short text, or a finite number shown as written."""
    if type(value) in (int, float):
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError("list value number must be finite")
        value = str(value)
    return _spec_text(value, "list value", limit=40, required=True)


_BLOCK_LOOKS = {"clear", "strong", "shadow"}   # 🪟 a see-through ground, a thick accent edge, a shadow: any box-like block, in any mix


@_from_entry
def _block_look(block: Mapping[str, Any], *own: str) -> str:
    """🎨 ``look`` (words with spaces between) as the attribute parts.css reads; ``own`` are a kind's further words."""
    words = _spec_text(block.get("look", ""), "look", limit=80).split()
    if set(words) - _BLOCK_LOOKS - set(own) or len(set(words)) != len(words):
        raise ValueError(f"{block['type']} look is some of {', '.join(sorted(_BLOCK_LOOKS) + list(own))}, each once")
    return f' data-ui-look="{" ".join(words)}"' if words else ""


@_from_entry
def _filled(row: Mapping[str, Any]) -> dict[str, Any]:
    """The fields that say something: an empty (or blank) cell is a field left out."""
    return {key: value for key, value in row.items() if not isinstance(value, str) or value.strip()}


@_from_entry
def _block_rows(block: Mapping[str, Any], fields: Sequence[str], *, limit: int = 100) -> list[dict[str, Any]]:
    """The ``items`` of a block as mappings: the first field is required, the others optional. An empty cell is a field left
    out, so rows that differ still fit one TOON table (``items[3]{text,icon,href}``)."""
    kind, items = block["type"], block.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= limit:
        raise ValueError(f"{kind} has 1..{limit} items")
    rows = []
    for item in items:
        if not isinstance(item, dict) or item.keys() - set(fields):
            raise ValueError(f"a {kind} item has {fields[0]} and optional {', '.join(fields[1:-1])} and {fields[-1]}")
        row = _filled(item)
        _spec_text(row.get(fields[0]), f"{kind} {fields[0]}", limit=1000, required=True)
        rows.append(row)
    return rows


# 🖍️ How a block's sentences are written: the host's inline Markdown (``page_fence_html(source, inline=…)``), else plain text.
# A sentence is what a reader reads (text, note, a cell, a value); names, labels, icons and attributes stay plain text.
_INLINE: contextvars.ContextVar[Any] = contextvars.ContextVar("pswb_inline", default=None)


_SENTENCES = ("text", "note")


@_from_entry
def _words(text: str, *, links: bool = True) -> str:
    """A block's checked text as HTML. ``links=False``: it stands in a link, a label or a summary, so its own links are only words."""
    inline = _INLINE.get()
    return escape(text) if inline is None else inline(text, links=links)


@_from_entry
def _row_text(row: Mapping[str, Any], key: str, tag: str, *, limit: int = 300, attrs: str = "") -> str:
    if key not in row:
        return ""
    text = _spec_text(row[key], key, limit=limit, required=True)
    return f"<{tag}{attrs}>{_words(text, links=False) if key in _SENTENCES else escape(text)}</{tag}>"


@_from_entry
def _row_flag(row: Mapping[str, Any], key: str) -> bool:
    if type(row.get(key, False)) is not bool:
        raise ValueError(f"{key} is true or false")
    return row.get(key, False)


@_from_entry
def _block_id(block: Mapping[str, Any]) -> str:
    """The ``id`` a block names, else one made from what it holds (the same block, the same id)."""
    try:
        key = block["id"] if "id" in block else hashlib.sha1(json.dumps(block, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]
    except (TypeError, RecursionError):
        raise ValueError(f"{block['type']} holds plain JSON values") from None
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError(f"{block['type']} id is 1..40 of a-z, 0-9 and -")
    return key


@_from_entry
def _list_row(row: Mapping[str, Any], attrs: str = "") -> str:
    inner = (_row_text(row, "icon", "b", limit=8, attrs=' aria-hidden="true"') + _row_text(row, "text", "span")
             + _row_text(row, "note", "small", limit=100)
             + (f'<span class="ui-list-value">{_words(_list_value(row["value"]), links=False)}</span>' if "value" in row else ""))
    return (f'<li{attrs}><a class="ui-list-row" href="{escape(_spec_href(row["href"]), quote=True)}">{inner}</a></li>'
            if "href" in row else f'<li{attrs}><div class="ui-list-row">{inner}</div></li>')


@_from_entry
def _page_list_block(block: Mapping[str, Any]) -> str:
    rows = "".join(map(_list_row, _block_rows(block, ("text", "icon", "note", "value", "href"))))
    return f'<ul class="ui-list"{_block_look(block)}>{rows}</ul>'


@_from_entry
def _filter_rows(block: Mapping[str, Any]) -> tuple[list[str], list[tuple[dict[str, Any], list[str]]]]:
    """(the tags, rows of (row, its own tags)); a row's ``tags`` are words of the block's ``tags`` with ``|`` between."""
    tags = block.get("tags")
    if not isinstance(tags, list) or not 1 <= len(tags) <= _TABS_MAX:
        raise ValueError(f"filter has 1..{_TABS_MAX} tags")
    for tag in tags:
        if "|" in _spec_text(tag, "filter tag", limit=40, required=True):
            raise ValueError("a filter tag is text without |")
    if len(set(tags)) != len(tags):
        raise ValueError("filter names each tag once")
    rows = []
    for row in _block_rows(block, ("text", "icon", "note", "value", "href", "tags")):
        own = [tag.strip() for tag in _spec_text(row.get("tags", ""), "filter item tags", limit=400).split("|")] if "tags" in row else []
        if set(own) - set(tags) or len(set(own)) != len(own):
            raise ValueError("a filter item's tags are some of the filter's tags, each once, with | between")
        rows.append((row, own))
    return tags, rows


@_from_entry
def _page_filter_block(block: Mapping[str, Any]) -> str:
    """🏷️ Chips that narrow the rows below by tag, by CSS alone: nothing chosen shows all, several show any of them, and ``one: true``
    makes them radios after すべて. CSS counts the rows still shown (out of all) and shows 🳈 when the chosen tags have no row; when
    every tag has a row that can't happen, so there is no 🳈 then. For the tags of one short list written in a page or a fence. Rows
    filtered by typed words, by a status, by several keys at once or built by a script are ``data-ui-filter``'s (``facet_filter``, ``tool-screen``)."""
    label = _spec_text(block.get("label", "絞り込み"), "filter label", limit=100, required=True)
    tags, rows = _filter_rows(block)
    one, used = _row_flag(block, "one"), {tag for _, own in rows for tag in own}
    kind = f'type="radio" name="ui-filter-{_block_id(block)}"' if one else 'type="checkbox"'
    chips = "".join(f'<label><input {kind} value="{n}"{" checked" if n == 0 else "" if tag in used else " data-ui-none"}>{escape(tag)}</label>'
                    for n, tag in enumerate(["すべて", *tags] if one else tags, 0 if one else 1))
    items = "".join(_list_row(row, f' data-ui-tags="{" ".join(str(tags.index(tag) + 1) for tag in own)}"') for row, own in rows)
    name = escape(label, quote=True)
    return (f'<div class="ui-filter"><p class="ui-filter-head"><b>{escape(label)}</b></p>'
            f'<div class="ui-filter-chips" role="{"radiogroup" if one else "group"}" aria-label="{name}">{chips}</div>'
            f'<ul class="ui-list" aria-label="{name}"{_block_look(block)}>{items}</ul>'
            + ("" if used.issuperset(tags) else '<p class="ui-filter-none"><span aria-hidden="true">🈳</span> 該当なし</p>')
            + f'<p class="ui-filter-count"> / {len(rows)}</p></div>')


@_from_entry
def _page_checklist_block(block: Mapping[str, Any]) -> str:
    """☑️ Native checkboxes a reader can tick. CSS counts them (``済 1 / 3``); nothing is stored or sent."""
    title = _spec_text(block.get("title", "チェックリスト"), "checklist title", limit=100, required=True)
    rows = "".join(f'<li><label class="ui-list-row"><input type="checkbox"{" checked" if _row_flag(row, "checked") else ""}>'
                   f'{_row_text(row, "text", "span")}{_row_text(row, "note", "small")}</label></li>'
                   for row in _block_rows(block, ("text", "checked", "note")))
    return (f'<div class="ui-checklist"><p class="ui-checklist-head"><b>{escape(title)}</b></p>'
            f'<ul class="ui-list" aria-label="{escape(title, quote=True)}"{_block_look(block)}>{rows}</ul></div>')


@_from_entry
def _page_gallery_block(block: Mapping[str, Any], inside: Any) -> str:
    """🖼 Cards in one row that scrolls sideways (scroll-snap, no script); a card with ``href`` is one link. A card may hold
    ``blocks``, so real parts sit in it: then its ``href`` is on the title alone. ``look: wide`` makes cards for reading, and
    shows a picture at its own aspect."""
    label = _spec_text(block.get("label", "一覧"), "gallery label", limit=100, required=True)
    cards = []
    for row in _block_rows(block, ("title", "note", "art", "src", "href", "blocks")):
        art = _row_text(row, "art", "span", limit=8, attrs=' class="ui-gallery-art" aria-hidden="true"')
        if "src" in row:
            art = f'<img src="{escape(_spec_href(row["src"]), quote=True)}" alt="" loading="lazy" decoding="async">'
        title, note, held = _row_text(row, "title", "b"), _row_text(row, "note", "small"), inside({"blocks": row["blocks"]}) if "blocks" in row else ""
        href = f' href="{escape(_spec_href(row["href"]), quote=True)}"' if "href" in row else ""
        if href and not held:
            cards.append(f'<li><a class="ui-gallery-card"{href}>{art}{title}{note}</a></li>')
            continue
        if href:
            title = title.replace("<b>", f"<b><a{href}>").replace("</b>", "</a></b>")
        cards.append(f'<li><div class="ui-gallery-card">{art}{title}{note}' + (f"<div>{held}</div>" if held else "") + "</div></li>")
    return (f'<section class="ui-gallery" tabindex="0" aria-label="{escape(label, quote=True)}"{_block_look(block, "wide")}>'
            f'<ul>{"".join(cards)}</ul></section>')


@_from_entry
def _page_bubbles_block(block: Mapping[str, Any]) -> str:
    """💬 A conversation in reading order; ``side: right`` is the reader's own side (🙋 when it names no ``who``, so the side is not told by place alone)."""
    rows = []
    for row in _block_rows(block, ("text", "who", "side", "reaction")):
        if row.get("side", "left") not in ("left", "right"):
            raise ValueError("a bubbles side is left or right")
        mine = row.get("side") == "right"
        who = _row_text(row, "who", "small", limit=100) or ('<small role="img" aria-label="自分">🙋</small>' if mine else "")
        rows.append(f'<li{" data-ui-mine" if mine else ""}>{who}'
                    f'{_row_text(row, "text", "p", limit=1000)}{_row_text(row, "reaction", "span", limit=8)}</li>')
    return f'<ol class="ui-bubbles">{"".join(rows)}</ol>'


@_from_entry
def _page_divider_block(block: Mapping[str, Any]) -> str:
    text = _spec_text(block.get("text", ""), "divider text", limit=100)
    return f'<p class="ui-rule"><span>{escape(text)}</span></p>' if text.strip() else '<hr class="ui-rule">'


@_from_entry
def _page_box_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    """🪟 The blocks that hold blocks: ``gallery`` (its cards), ``accordion`` (native ``<details>``; ``one: true`` keeps one open through its
    shared ``name``), ``dialog`` (a button and the ``popover`` it opens: Esc, outside and ✕ close it), ``screen`` (a frame)
    and ``switch`` (``switch_html``: ``blocks`` show while it is on, ``off`` while it is off; both, each under its word, in print and without ``:has()``).
    Two equal ones on a page share the id made from what they hold; an ``id`` of their own keeps them apart."""
    kind = block["type"]

    def inside(holder: Mapping[str, Any]) -> str:
        text = "".join(f"<p>{_words(line)}</p>" for line in _spec_text(holder.get("note", ""), f"{kind} note").split("\n\n") if line.strip())
        return text + "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in (_blocks(holder["blocks"], depth) if "blocks" in holder else ()))
    if kind == "gallery":
        return _page_gallery_block(block, inside)
    if kind == "accordion":
        name = f' name="ui-fold-{_block_id(block)}"' if _row_flag(block, "one") else ""
        return f'<div class="ui-accordion"{_block_look(block)}>' + "".join(
            f'<details{name}{" open" if _row_flag(row, "open") else ""}>{_row_text(row, "text", "summary")}<div>{inside(row)}</div></details>'
            for row in _block_rows(block, ("text", "note", "open", "blocks"))) + "</div>"
    if kind == "switch":
        label, note = _spec_text(block.get("label"), "switch label", limit=300, required=True), _row_text(_filled(block), "note", "small")
        panels = [(word, state, inside({"blocks": block.get(key, [])})) for word, state, key in (("オン", "on", "blocks"), ("オフ", "off", "off"))]
        if not any(html for *_, html in panels):
            raise ValueError("a switch has blocks to show while on, or off to show while off")   # else it would act on nothing
        return (f'<div class="ui-toggle"{_block_look(block)}><div class="ui-toggle-row">'
                f'{switch_html(label, id="ui-switch-" + _block_id(block), checked=_row_flag(block, "on"))}{note}</div>'
                + "".join(f'<div class="ui-toggle-panel" data-ui-state="{state}"><p class="ui-toggle-state"><b>{word}</b></p>{html}</div>'
                          for word, state, html in panels if html) + "</div>")
    title = escape(_spec_text(block.get("title"), f"{kind} title", limit=300, required=True))
    if kind == "dialog":
        key = "ui-dialog-" + _block_id(block)
        # Authored IDs allow hyphens, not colons: keep the label outside the popover ID namespace.
        label_id = f"{key}:title"
        label = escape(_spec_text(block.get("label", block["title"]), "dialog label", limit=100, required=True))
        return (f'<button type="button" class="ui-button" popovertarget="{key}">{label}</button>'
                f'<div class="ui-dialog" id="{key}" popover role="dialog" aria-labelledby="{label_id}"{_block_look(block)}>'
                f'<div class="ui-dialog-head"><b id="{label_id}">{title}</b><button type="button" class="ui-button" autofocus popovertarget="{key}" '
                f'popovertargetaction="hide" aria-label="閉じる">✕</button></div>{inside(block)}</div>')
    chrome = block.get("chrome", "window")
    if chrome not in chromelib.SCREEN_CHROMES:
        raise ValueError(f"screen chrome is one of {', '.join(chromelib.SCREEN_CHROMES)}")
    # ✕ ``close: true``: a real checkbox in the bar; ticking it takes the whole screen off the page (parts.css, no script),
    # so a card can be put away where it stands (in a run of bubbles, say) and nothing has to open over the page.
    # ``close: fold`` keeps the bar as one line and hides the body; the same box (now ↩) brings it back.
    shut = block.get("close", False)
    if shut not in (True, False, "fold") or type(shut) is int:
        raise ValueError("close is true, false or fold")
    close = (f'<label class="ui-screen-close"{" data-ui-close=\"fold\"" if shut == "fold" else ""}><input type="checkbox" autocomplete="off" '
             f'aria-label="{title} を{"しまう" if shut == "fold" else "閉じる"}"><span aria-hidden="true">✕</span>'
             f'{"<span aria-hidden=\"true\">↩</span>" if shut == "fold" else ""}</label>') if shut else ""
    return (f'<section class="ui-screen" data-ui-frame="{chrome}" aria-label="{title}"{_block_look(block)}>'
            f'<p class="ui-screen-bar"><span aria-hidden="true">{"" if chrome == "phone" else "●●●"}</span><b>{title}</b>{close}</p>'
            f'<div class="ui-screen-body">{inside(block)}</div></section>')


@_from_entry
def _breadcrumb_items(items: Any) -> list[tuple[str, str | None]]:
    """Each place as (label, href or None): text, or ``{label, href?}`` with the href checked as a list row's is."""
    if not isinstance(items, list) or not 2 <= len(items) <= 8:
        raise ValueError("breadcrumb has 2..8 items")
    out = []
    for item in items:
        href = None
        if isinstance(item, dict):
            if item.keys() - {"label", "href"}:
                raise ValueError("a breadcrumb item is text or has label and optional href")
            href = _spec_href(item["href"]) if item.get("href", "") != "" else None   # an empty cell: no link
            item = item.get("label")
        out.append((_spec_text(item, "breadcrumb label", limit=100, required=True), href))
    return out


@_from_entry
def _page_nav_block(block: Mapping[str, Any]) -> str:
    """🧭 Links in one row that scrolls sideways; ``here: true`` marks the one you are at (it may have no ``href``)."""
    label, rows = _spec_text(block.get("label", "ナビゲーション"), "nav label", limit=100, required=True), _block_rows(block, ("label", "icon", "href", "here"))
    here = [_row_flag(row, "here") for row in rows]
    if sum(here) > 1 or any("href" not in row and not at for row, at in zip(rows, here)):
        raise ValueError("a nav item has an href, or is the one that is here")
    return (f'<nav class="ui-navbar" aria-label="{escape(label, quote=True)}"{_block_look(block, "sticky")}><ul>' + "".join(
        "<li><a" + (f' href="{escape(_spec_href(row["href"]), quote=True)}"' if "href" in row else "") + (' aria-current="page"' if at else "") + ">"
        + _row_text(row, "icon", "span", limit=8, attrs=' aria-hidden="true"') + _row_text(row, "label", "span", limit=100) + "</a></li>"
        for row, at in zip(rows, here)) + "</ul></nav>")


@_from_entry
def _page_menu_block(block: Mapping[str, Any]) -> str:
    """☰ A button and the list of links it opens beside itself (HTML's ``popover``: Esc, outside or the button closes it)."""
    label, rows = _spec_text(block.get("label", "メニュー"), "menu label", limit=100, required=True), _block_rows(block, ("text", "icon", "note", "href"))
    if any("href" not in row for row in rows):
        raise ValueError("a menu item has an href")
    key = "ui-menu-" + _block_id(block)
    return (f'<button type="button" class="ui-button" popovertarget="{key}">{escape(label)}</button>'
            f'<nav class="ui-menu" id="{key}" popover aria-label="{escape(label, quote=True)}">{_page_list_block({"type": "list", "items": rows})}</nav>')


@_from_entry
def _pager_links(block: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """The links a series pager has, as (prev | next | up, title, href): a title and its href come together."""
    row = _filled(block)
    out = [(way, _spec_text(row.get(way), f"pager {way}", limit=300, required=True), _spec_href(row.get(way + "_href")))
           for way in ("prev", "next", "up") if way in row or way + "_href" in row]
    if not out or out[0][0] == "up":
        raise ValueError("pager has prev or next, each with its href")
    return out


_PAGER_WAYS = {"prev": ("← 前へ", ' rel="prev"'), "next": ("次へ →", ' rel="next"'), "up": ("↑ 上へ", "")}


@_from_entry
def _page_pager_block(block: Mapping[str, Any]) -> str:
    """📖 前へ / 次へ of a series of pages, and the page above them. (``pager_html`` turns the pages of one screen, with a script.)"""
    return '<nav class="ui-series" aria-label="前後のページ">' + "".join(
        f'<a{_PAGER_WAYS[way][1]} href="{escape(href, quote=True)}"><small>{_PAGER_WAYS[way][0]}</small><b>{escape(title)}</b></a>'
        for way, title, href in _pager_links(block)) + "</nav>"


@_from_entry
def _search_form(block: Mapping[str, Any]) -> dict[str, Any]:
    """A search block's fields, checked; ``hidden`` as (name, value) pairs. A GET form drops the action's own query, so one there is refused."""
    row = _filled(block)
    action = _spec_href(row.get("action"))
    if not action.startswith("https://") or "?" in action or "#" in action:
        raise ValueError("search action is an https address with no query (put it in hidden)")
    hidden = [] if row.get("hidden", []) == [] else _block_rows({"type": "search hidden", "items": row["hidden"]}, ("name", "value"), limit=20)
    return {"action": action, "label": _spec_text(row.get("label", "検索"), "search label", limit=100, required=True),
            "name": _spec_text(row.get("name", "q"), "search name", limit=100, required=True), "button": _spec_text(row.get("button", ""), "search button", limit=40),
            **{key: _spec_text(row.get(key, ""), f"search {key}", limit=300) for key in ("placeholder", "value")},
            "hidden": [(pair["name"], _spec_text(pair.get("value", ""), "search hidden value", limit=1000)) for pair in hidden]}


@_from_entry
def _page_search_block(block: Mapping[str, Any]) -> str:
    """🔍 A native GET form to another site's search, in a new tab; it names the site the words go to. No script, nothing kept here."""
    raw = _search_form(block)
    form = {key: escape(value, quote=True) for key, value in raw.items() if key != "hidden"}
    extra = "".join(f' {key}="{form[key]}"' for key in ("value", "placeholder") if form[key])
    return (f'<form class="ui-search" role="search" method="get" action="{form["action"]}" target="_blank" rel="noopener noreferrer">'
            f'<label><span>{form["label"]}</span><input class="ui-input" type="search" name="{form["name"]}"{extra} required></label>'
            f'<small>↗ 入力した言葉を {escape(urlsplit(raw["action"]).netloc)} へ送り、新しいタブで開きます</small>'
            + (f'<button class="ui-button">{form["button"]}</button>' if form["button"] else '<button class="ui-button" aria-label="検索">🔍</button>')
            + "".join(f'<input type="hidden" name="{escape(name, quote=True)}" value="{escape(value, quote=True)}">' for name, value in raw["hidden"]) + "</form>")


@_from_entry
def _page_breadcrumb_block(block: Mapping[str, Any]) -> str:
    items = _breadcrumb_items(block.get("items"))
    label = _spec_text(block.get("label", "パンくずリスト"), "breadcrumb label", limit=100, required=True)
    last = len(items) - 1   # the page itself: marked, never a link (its href is checked and not used)
    return (f'<nav class="ui-breadcrumb" aria-label="{escape(label, quote=True)}"><ol>' + "".join(
        f'<li aria-current="page">{escape(text)}</li>' if n == last
        else f'<li><a href="{escape(href, quote=True)}">{escape(text)}</a></li>' if href else f"<li>{escape(text)}</li>"
        for n, (text, href) in enumerate(items)) + "</ol></nav>")


@_from_entry
def _rating_rows(block: Mapping[str, Any]) -> tuple[int, list[tuple[str, int | float, str]]]:
    """(maximum, rows of (label, value, note)): values are 0..maximum in steps of 0.5, whole ones as int."""
    items, maximum = block.get("items"), block.get("maximum", 5)
    if type(maximum) is not int or not 3 <= maximum <= 10:
        raise ValueError("rating maximum is an integer 3..10")
    if not isinstance(items, list) or not 1 <= len(items) <= 10:
        raise ValueError("rating has 1..10 items")
    rows = []
    for item in items:
        if not isinstance(item, dict) or item.keys() - {"label", "value", "note"}:
            raise ValueError("a rating item has label, value and optional note")
        value = item.get("value")
        if type(value) not in (int, float) or not 0 <= value <= maximum or value * 2 != int(value * 2):   # NaN fails the range
            raise ValueError(f"rating value is 0..{maximum} in steps of 0.5")
        rows.append((_spec_text(item.get("label"), "rating label", limit=100, required=True),
                     int(value) if value == int(value) else value,
                     _spec_text(item["note"], "rating note", limit=100) if "note" in item else ""))
    return maximum, rows


@_from_entry
def _page_rating_block(block: Mapping[str, Any]) -> str:
    maximum, rows = _rating_rows(block)
    return ('<ul class="ui-rating">' + "".join(
        f'<li><label><span>{escape(label)}</span><meter min="0" max="{maximum}" value="{value}">{value} / {maximum}</meter></label>'
        f'<b aria-hidden="true">{"★" * int(value)}{"☆" * (maximum - int(value))}</b>'
        f'<data value="{value}">{value} / {maximum}</data>' + (f"<small>{escape(note)}</small>" if note else "") + "</li>"
        for label, value, note in rows) + "</ul>")


@_from_entry
def _page_tabs_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    """🗂️ 2..8 panels, one shown: a row of labels (``look: segments`` joins them) or, with ``look: select``, a native pull-down."""
    tabs = block.get("tabs")
    if not isinstance(tabs, list) or not 2 <= len(tabs) <= _TABS_MAX:
        raise ValueError(f"tabs has 2..{_TABS_MAX} tabs")
    key = _block_id(block)
    if any(not isinstance(tab, dict) or tab.keys() - {"label", "blocks"} for tab in tabs):
        raise ValueError("a tab has label and blocks")
    look = _block_look(block, "segments", "select")
    return _tabs_markup([(_spec_text(tab.get("label"), "tab label", limit=100, required=True),
                          "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(tab.get("blocks", []), depth))) for tab in tabs],
                        id=key, container_attrs=look, select="表示の切り替え" if "select" in block.get("look", "").split() else "")


@_from_entry
def _page_mode_panels_block(block: Mapping[str, Any], *, depth: int, static_only: bool) -> str:
    panels = block.get("panels")
    if not isinstance(panels, list) or len(panels) != 3:
        raise ValueError("mode-panels has simulation, explanation and quiz")
    key = block.get("id")
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("mode-panels id is 1..40 of a-z, 0-9 and -")
    mapped = {}
    for panel in panels:
        if not isinstance(panel, dict) or panel.keys() - {"mode", "blocks"} or panel.get("mode") not in MODE_PANELS:
            raise ValueError("a mode panel has mode and blocks")
        if panel["mode"] in mapped:
            raise ValueError("mode-panels names each mode once")
        mapped[panel["mode"]] = "".join(_page_block(b, depth=depth + 1, static_only=static_only)
                                        for b in _blocks(panel.get("blocks", []), depth))
    if set(mapped) != set(MODE_PANELS):
        raise ValueError("mode-panels has simulation, explanation and quiz")
    labels = block.get("labels")
    if labels is not None and (not isinstance(labels, dict) or set(labels) - set(MODE_PANELS)):
        raise ValueError("mode panel labels name simulation, explanation or quiz")
    return mode_panels_html(mapped, id=key, labels=labels)


_PAGE_BLOCK_FIELDS: dict[str, frozenset[str]] = {
    kind: frozenset(fields) | {"type"}
    for kind, fields in {
        "heading": {"text", "level"}, "text": {"text", "muted"}, "output": {"text", "theme"}, "table": {"headers", "rows", "caption"},
        "card": {"title", "text", "note", "action", "href", "look", "blocks"}, "links": {"items", "look"}, "image": {"src", "alt", "width", "height"},
        "kv": {"rows"}, "badges": {"items"}, "section": {"title", "look", "blocks", "_feature_source"}, "tabs": {"tabs", "id", "look"},
        "runbook": {"books", "choice", "id", "env", "notice", "layout"},
        "journal": {"id", "title", "fields", "ratios", "pairs", "entries", "file"},
        "stats": {"items"}, "progress": {"id", "label", "value", "maximum", "shape", "indeterminate"},
        "media-timeline": {"tracks", "duration_us", "position_us", "label"},
        "file-capacity": {"id", "label"},
        "notice": {"text", "tone", "title"}, "stepper": {"steps", "current", "label", "look"}, "tally": {"items", "label", "unit", "choices", "one", "columns", "note", "id", "look"}, "list": {"items", "look"},
        "accordion": {"items", "one", "id", "look"}, "bubbles": {"items"}, "checklist": {"items", "title", "look"},
        "dialog": {"title", "label", "note", "id", "look", "blocks"}, "divider": {"text"},
        "filter": {"items", "tags", "label", "one", "id", "look"}, "switch": {"label", "on", "note", "blocks", "off", "id", "look"}, "gallery": {"items", "label", "look"},
        "breadcrumb": {"items", "label"}, "rating": {"items", "maximum"}, "screen": {"title", "chrome", "note", "look", "blocks", "close"},
        "nav": {"items", "label", "look"}, "menu": {"items", "label", "id"}, "pager": {"prev", "prev_href", "next", "next_href", "up", "up_href"},
        "search": {"label", "action", "name", "placeholder", "value", "button", "hidden"},
        "face": {"wear", "colors", "size", "label", "expression", "eyes", "mouth", "cheeks", "emoji", "style", "shape", "badge"},
        "revision": {"old", "new", "old_label", "new_label", "id"},
        "details": {"summary", "open", "look", "blocks"},
        "study": {"id", "title", "questions", "page_size"},
        "quiz": {"id", "title", "questions"},
        "mode-panels": {"id", "panels", "labels"},
        "params": {"controls", "choices", "buttons", "metrics", "fields", "note", "note_id", "title", "id"},
        "tool-screen": {"pattern", "id", "label", "columns", "rows", "start", "end", "ticks", "year", "month",
                        "events", "weekdays", "entries", "items", "selected", "list_label", "empty", "headers",
                        "caption", "approve_label", "reject_label", "steps", "current", "next_label", "stats",
                        "html", "target", "key", "options", "list_html", "action_label", "selected_label"},
    }.items()
}


@_from_entry
def _page_table_block(block: dict[str, Any]) -> str:
    headers, rows = block.get("headers"), block.get("rows")
    if not isinstance(headers, list) or not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError("table has headers and up to 2000 rows")
    headers = [_spec_text(h, "table header", limit=200) for h in headers]
    rows = [[_spec_text("" if c is None else (str(c) if isinstance(c, (int, float)) else c), "table cell", limit=2000) for c in r]
            if isinstance(r, list) else _raise("a table row is a list") for r in rows]
    caption = _spec_text(block["caption"], "caption", limit=300) if "caption" in block else None
    # ↔️ in its own sideways scroll box, as a Markdown table is, so a wide table never widens a phone's page
    shown = table(headers, rows, caption=caption) if _INLINE.get() is None else table(
        [_words(h) for h in headers], [[_words(c) for c in r] for r in rows], caption=caption, trusted_html=True, trusted_headers=True)
    return scroll_html(shown, label=caption or "表", kind="table")


@_from_entry
def _page_links_block(block: dict[str, Any]) -> str:
    items = block.get("items")
    if not isinstance(items, list) or not items or len(items) > 200:
        raise ValueError("links has 1..200 items")
    parts = []
    for item in items:
        if not isinstance(item, dict) or item.keys() - {"label", "href"} or "href" not in item:
            raise ValueError("a link has label and href")
        href = _spec_href(item["href"])
        label = _spec_text(item.get("label", href), "link label", limit=300, required=True)
        parts.append(f'<a href="{escape(href, quote=True)}">{escape(label)}</a>')
    look = _block_look(block, "buttons")
    return f'<p class="ui-links"{look}>{(" " if "buttons" in look else " · ").join(parts)}</p>'


@_from_entry
def _page_image_block(block: dict[str, Any]) -> str:
    src = _spec_href(block.get("src"))
    alt = _spec_text(block.get("alt", ""), "image alt", limit=300)
    size = ""
    for key in ("width", "height"):
        if key in block:
            if type(block[key]) is not int or not 1 <= block[key] <= 8192:
                raise ValueError(f"image {key} is 1..8192 px")
            size += f' {key}="{block[key]}"'
    return f'<img src="{escape(src, quote=True)}" alt="{escape(alt, quote=True)}"{size} loading="lazy" decoding="async">'


@_from_entry
def _page_kv_block(block: dict[str, Any]) -> str:
    rows = block.get("rows")
    if not isinstance(rows, list) or not rows or len(rows) > 500 or any(not isinstance(r, list) or len(r) != 2 for r in rows):
        raise ValueError("kv rows are [key, value] pairs")
    return ('<dl class="ui-kv">' + "".join(f"<dt>{_words(_spec_text(k, 'key', limit=300, required=True))}</dt>"
                                          f"<dd>{_words(_spec_text(str(v) if isinstance(v, (int, float)) else v, 'value', limit=4000))}</dd>"
                                          for k, v in rows) + "</dl>")


@_from_entry
def _page_badges_block(block: dict[str, Any]) -> str:
    items = block.get("items")
    if not isinstance(items, list) or not items or len(items) > 100:
        raise ValueError("badges has 1..100 items")
    parts = []
    for item in items:
        status = ""
        if isinstance(item, dict):
            if item.keys() - {"text", "status"} or item.get("status") not in (None, "pass", "fail"):
                raise ValueError("a badge is text or {text, status: pass|fail}")
            status = f' ui-{item["status"]}' if item.get("status") else ""
            item = item.get("text")
        parts.append(f'<span class="ui-tag{status}">{escape(_spec_text(item, "badge", limit=100, required=True))}</span>')
    return f'<p class="ui-badges">{" ".join(parts)}</p>'


_PART_BLOCKS = {"list": _page_list_block, "checklist": _page_checklist_block, "breadcrumb": _page_breadcrumb_block,
                "bubbles": _page_bubbles_block, "rating": _page_rating_block, "divider": _page_divider_block,
                "filter": _page_filter_block,
                "nav": _page_nav_block, "menu": _page_menu_block, "pager": _page_pager_block, "search": _page_search_block, "tally": _page_tally_block}


@_from_entry
def _page_block(block: Any, *, depth: int, static_only: bool = False) -> str:
    """One block of a ``pswb-page/1`` spec as HTML; every string is escaped, links go through ``_spec_href``."""
    if not isinstance(block, dict) or block.get("type") not in PAGE_BLOCKS:
        raise ValueError(f"a block is an object with type in {', '.join(PAGE_BLOCKS)}")
    kind = block["type"]
    if static_only and kind not in _STATIC_PAGE_BLOCKS:
        raise ValueError(f"{kind} requires a page host; not a static fragment block")
    allowed = _PAGE_BLOCK_FIELDS[kind]
    if block.keys() - allowed:
        raise ValueError(f"{kind}: unknown field {sorted(block.keys() - allowed)}")
    if kind == "heading":
        level = block.get("level", 2)
        if type(level) is not int or not 1 <= level <= 6:
            raise ValueError("heading level is 1..6")
        classes = ' class="ui-title"' if level == 1 else ""
        return f'<h{level}{classes}>{_words(_spec_text(block.get("text"), "heading", limit=300, required=True))}</h{level}>'
    if kind == "text":
        classes = ' class="ui-muted"' if block.get("muted") is True else ""
        return "".join(f"<p{classes}>{_words(line)}</p>" for line in _spec_text(block.get("text"), "text", required=True).split("\n\n"))
    if kind == "output":
        theme = _spec_text(block.get("theme", "auto"), "output theme", limit=16)
        if theme != "auto" and theme not in output_palettes():
            raise ValueError(f"output theme is auto, {', '.join(output_palettes())}")
        ground = "" if theme == "auto" else f' data-ui-ground="{theme}"'   # auto: the page's own tokens, dark or light
        return f'<pre class="ui-output"{ground}>{escape(_spec_text(block.get("text"), "output", limit=64000))}</pre>'
    if kind == "revision":
        return revision_html(_spec_text(block.get("old"), "revision old"),
                             _spec_text(block.get("new"), "revision new"),
                             old_label=_spec_text(block.get("old_label", "旧"), "revision old label", limit=100, required=True),
                             new_label=_spec_text(block.get("new_label", "新"), "revision new label", limit=100, required=True),
                             id=block.get("id"))
    if kind == "tool-screen":
        pattern = block.get("pattern")
        if pattern not in TOOL_SCREEN_PATTERNS:
            raise ValueError(f"tool-screen pattern is one of {', '.join(TOOL_SCREEN_PATTERNS)}")
        return tool_screen_html(pattern, {k: v for k, v in block.items() if k not in ("type", "pattern")})
    if kind == "table":
        return _page_table_block(block)
    if kind == "card":
        inner = "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(block.get("blocks", []), depth))
        body = f"<p>{_words(_spec_text(block['text'], 'card text'))}</p>" if "text" in block else ""
        title = f"<h3>{escape(_spec_text(block['title'], 'card title', limit=300, required=True))}</h3>" if "title" in block else ""
        if ("action" in block) != ("href" in block):
            raise ValueError("a card's action and href go together")
        foot = _row_text(_filled(block), "note", "small", attrs=' class="ui-muted"')
        if "action" in block:
            foot += " " + _page_links_block({"type": "links", "look": "buttons", "items": [{"label": block["action"], "href": block["href"]}]})
        return f'<section class="ui-card"{_block_look(block)}>{title}{body}{inner}{foot}</section>'
    if kind == "links":
        return _page_links_block(block)
    if kind == "image":
        return _page_image_block(block)
    if kind == "kv":
        return _page_kv_block(block)
    if kind == "badges":
        return _page_badges_block(block)
    if kind == "stats":
        return _page_stats_block(block)
    if kind == "progress":
        return progress_html(_spec_text(block.get("label"), "progress label", limit=300, required=True),
                             id=_element_id(block["id"]) if "id" in block else "ui-progress-" + _block_id(block), value=block.get("value"),
                             maximum=block.get("maximum", 1), shape=block.get("shape", "bar"),
                             indeterminate=_spec_text(block.get("indeterminate", "不定"),
                                                      "progress indeterminate", limit=100, required=True))
    if kind == "notice":
        title = _spec_text(block["title"], "notice title", limit=300, required=True) if "title" in block else None
        text = _spec_text(block.get("text"), "notice", required=True)
        return notice(text, tone=block.get("tone", "info"), title=title, trusted_html=None if _INLINE.get() is None else _words(text))
    if kind == "face":
        return _page_face_block(block)
    if kind == "stepper":
        return _page_stepper_block(block)
    if kind in _PART_BLOCKS:
        return _PART_BLOCKS[kind](block)
    if kind in ("accordion", "dialog", "gallery", "screen", "switch"):
        return _page_box_block(block, depth=depth, static_only=static_only)
    if kind == "media-timeline":
        return media_timeline_html(block.get("tracks"), duration_us=block.get("duration_us"),
                                   position_us=block.get("position_us", 0),
                                   label=block.get("label", "タイムライン"))
    if kind == "file-capacity":
        return file_capacity_html(id=block.get("id"), label=block.get("label", "ファイルを選択"))
    if kind == "params":
        return parameter_controls_html(
            block.get("controls", ()),
            choices=block.get("choices", ()),
            buttons=block.get("buttons", ()),
            metrics=block.get("metrics", ()),
            fields=block.get("fields", ()),
            note=block.get("note"),
            note_id=block.get("note_id"),
            title=block.get("title"),
            id=block.get("id"),
        )
    if kind == "details":
        opened = block.get("open", False)
        if type(opened) is not bool:
            raise ValueError("details open must be boolean")
        body = "".join(_page_block(b, depth=depth + 1, static_only=static_only)
                       for b in _blocks(block.get("blocks", []), depth))
        made = details(_spec_text(block.get("summary"), "details summary", limit=300, required=True), open=opened, trusted_html=body)
        return made.replace("<details", "<details" + _block_look(block), 1)
    if kind == "runbook":
        return runbook_html(block)
    if kind == "journal":
        from pswlib.journal import journal_html   # 🧾 #711 Phase 4: the journal lives in pswlib/journal.py

        return journal_html(block)
    if kind == "study":
        return study_html({k: v for k, v in block.items() if k != "type"})
    if kind == "quiz":
        from pswlib.quiz import quiz_html   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

        return quiz_html({k: v for k, v in block.items() if k != "type"})
    if kind == "mode-panels":
        return _page_mode_panels_block(block, depth=depth, static_only=static_only)
    if kind == "tabs":
        return _page_tabs_block(block, depth=depth, static_only=static_only)
    # section
    title = _spec_text(block.get("title"), "section title", limit=300, required=True)
    inner = "".join(_page_block(b, depth=depth + 1, static_only=static_only) for b in _blocks(block.get("blocks", []), depth))
    return f'<section class="ui-panel"{_block_look(block)}><h2>{escape(title)}</h2>{inner}</section>'


@_from_entry
def page_fragment(blocks: list) -> str:
    """Render existing static page blocks as a fragment, not a second page engine.

    Cards, stats, progress, revisions, disclosure and tabs reuse their normal helpers.
    Script-dependent runbooks/journals require page_document instead. The host
    supplies the core theme and page_fragment_css() for the rendered fragment.
    """
    return "".join(_page_block(block, depth=1, static_only=True)
                   for block in _blocks(blocks, 0))


@_from_entry
def _page_fence_blocks(source: str) -> list:
    """Apply the page fence's text budget before Ironmate decodes the JSON or TOON 📜 body."""
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.json_structure import parse_json_or_toon

    if not isinstance(source, str):
        raise ValueError("page fence must be JSON or TOON text")
    try:
        if len(source.encode("utf-8")) > 256 * 1024:
            raise ValueError("page fence exceeds 256 KiB")
    except UnicodeError as exc:
        raise ValueError("page fence must be UTF-8") from exc

    return parse_json_or_toon(source)


@_from_entry
def page_fence_html(source: str, *, inline: Any = None) -> str:
    """Strict JSON or TOON list of existing static page blocks for Markdown delegation.

    ``inline(text, links=True)`` is the host's inline Markdown → HTML (markdown's ``markdown_inline_to_html``): the
    sentences of the blocks (text, notes, cells, values) are then written as the document around them is. Without it
    they are plain text. It returns trusted HTML and escapes what it does not read."""
    token = _INLINE.set(inline)
    try:
        return page_fragment(_page_fence_blocks(source))
    finally:
        _INLINE.reset(token)


@_from_entry
def _terminal_show(value: Any) -> str:
    return "" if value is None else str(value)


@_from_entry
def _terminal_box(title: str, inner: list[str], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_width   # 🏷 terminal cells are ascii_artist's (fixed-SHA vendor), emoji-aware
    top = f"┌─ {title} " if title else "┌"
    lines = [top + "─" * max(1, room - _cell_width(top) - 1) + "┐"]
    lines += [f"│ {line}" for line in inner]
    return lines + ["└" + "─" * (room - 2) + "┘"]


@_from_entry
def _terminal_table_block(block: dict[str, Any]) -> list[str]:
    from pswlib.ascii_artist import render_table   # 🏷 text tables are ascii_artist's (fixed-SHA vendor), emoji-aware cells

    def cells(row):
        return [" ".join(_terminal_show(c).splitlines()) for c in row]   # render_table takes single-line cells
    text = render_table([cells(r) for r in block["rows"]], headers=cells(block["headers"]) or None, style="single")
    return ([block["caption"]] if "caption" in block else []) + (text.split("\n") if text else [])


@_from_entry
def _terminal_face_block(block: dict[str, Any]) -> list[str]:
    from pswlib.round_face import (   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py
        _round_face_look, _round_face_wear_by_id, _round_face_worn, round_face_emoji, round_face_kaomoji)

    worn_by_id = _round_face_wear_by_id()
    named = block.get("badge", "") + (" " + block["label"] if block.get("label") else "")
    if block.get("style") == "kaomoji":           # the same text as the page shows
        drawn = round_face_emoji().get(block.get("emoji"), (block.get("expression"), ()))
        return [round_face_kaomoji(expression=drawn[0], eyes=block.get("eyes"), mouth=block.get("mouth"),
                                   wear=[*drawn[1], *block.get("wear", ())]) + named]
    head = block.get("emoji") or _round_face_look(block.get("expression"), block.get("eyes"), block.get("mouth"))[2]
    return [head + "".join(worn_by_id[item]["label"] for item, _ in _round_face_worn(block.get("wear", ()))) + named]


@_from_entry
def _terminal_media_timeline_block(block: dict[str, Any], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_clusters, _cell_width
    spec = media_timeline_spec(block["tracks"], duration_us=block["duration_us"])
    at = block.get("position_us", 0)
    active = _media_active(spec, at)
    lines = [block.get("label", "タイムライン"), f'{at} / {spec["duration_us"]} µs', '* 現在  [開始,終了)']
    for row in spec["tracks"]:
        lines.append(f'{row["label"]} ({row["id"]})' + ("" if row["clips"] else " —"))
        for clip in row["clips"]:
            start = clip["start_us"]
            mark = "*" if active.get(row["id"]) == clip["id"] else " "
            lines.append(f'{mark} [{start},{start + clip["duration_us"]}) {clip["label"]} ({clip["id"]})')
    # A narrow terminal must still retain both IDs and exact intervals.
    out = []
    for line in lines:
        part, used = "", 0
        line = "".join("\ufffd" if unicodedata.category(c) == "Cc" else c for c in line.replace("\n", " ").replace("\t", " "))
        for char in _cell_clusters(line):   # a glyph (emoji sequence, flag, marked letter) is never split
            size = _cell_width(char)
            if part and used + size > room:
                out.append(part)
                part, used = "", 0
            part += char
            used += size
        out.append(part)
    return out


@_from_entry
def _terminal_row(row: Mapping[str, Any], text: str, lead: str = "") -> str:
    """One item on one line: its text, then — note, its value and <href> when it has them."""
    return lead + row[text] + (f" — {row['note']}" if row.get("note") else "") + (f"  {_list_value(row['value'])}" if "value" in row else "") + (f" <{row['href']}>" if row.get("href") else "")


@_from_entry
def _terminal_bubbles_block(block: dict[str, Any]) -> list[str]:
    return [("        " if row.get("side") == "right" else "") + (row["who"] + "：" if "who" in row else "🙋：" if row.get("side") == "right" else "") + "「" + row["text"] + "」" + row.get("reaction", "")
            for row in block["items"]]


@_from_entry
def _terminal_search_block(block: dict[str, Any]) -> list[str]:
    form = _search_form(block)   # the address the form opens: type the words at its end
    return [f"🔍 {form['label']} <{form['action']}?{urlencode([*form['hidden'], (form['name'], form['value'])])}>"]


# 🖥️ a part's items as lines: an empty cell is a field left out, as on the page
_TERMINAL_PARTS = {
    "list": lambda b: [_terminal_row(r, "text", (r.get("icon") or "•") + " ") for r in b["items"]],
    "checklist": lambda b: [f"{b.get('title', 'チェックリスト')} {sum(r.get('checked') is True for r in b['items'])} / {len(b['items'])}"]
    + [_terminal_row(r, "text", "☑ " if r.get("checked") else "☐ ") for r in b["items"]],
    "filter": lambda b: [f"🏷️ {b.get('label', '絞り込み')}  " + " ".join(f"[{tag}]" for tag in b["tags"])]
    + [_terminal_row(r, "text", (r.get("icon") or "•") + " ") + "".join(f"  [{tag}]" for tag in own) for r, own in _filter_rows(b)[1]],
    "bubbles": _terminal_bubbles_block,
    "nav": lambda b: [b.get("label", "ナビゲーション")] + [_terminal_row(r, "label", ("▶ " if r.get("here") else "  ") + (r["icon"] + " " if "icon" in r else "")) for r in b["items"]],
    "menu": lambda b: ["▾ " + b.get("label", "メニュー")] + [_terminal_row(r, "text", "  " + (r.get("icon") or "•") + " ") for r in b["items"]],
    "pager": lambda b: [f"{_PAGER_WAYS[way][0]} {title} <{href}>" for way, title, href in _pager_links(b)],
    "search": _terminal_search_block,
    "tally": _terminal_tally_block,
    "divider": lambda b: [f"── {b['text']} ──" if b.get("text", "").strip() else "─" * 24],
}


@_from_entry
def _terminal_box_block(block: dict[str, Any], room: int) -> list[str]:
    def inside(holder: Mapping[str, Any]) -> list[str]:
        return (holder["note"].split("\n") if holder.get("note", "").strip() else []) + _terminal_nested(holder.get("blocks") or [], room - 2)
    if block["type"] == "gallery":
        return [block.get("label", "一覧")] + [line for row in map(_filled, block["items"]) for line in [
            *_terminal_row(row, "title", (row.get("art") or "•") + " ").split("\n"), *("  " + inner for inner in _terminal_nested(row.get("blocks") or [], room - 2))]]
    if block["type"] == "accordion":
        return [line for row in map(_filled, block["items"]) for line in [*("▾ " + row["text"]).split("\n"), *("  " + inner for inner in inside(row))]]
    if block["type"] == "switch":   # both states, as tabs are, the one it starts in named after the label
        return [_terminal_row({**_filled(block), "label": block["label"] + ("：オン" if block.get("on") else "：オフ")}, "label", "🔘 ")] + [
            line for word, key in (("オン", "blocks"), ("オフ", "off")) if block.get(key)
            for line in ("▸ " + word, *("  " + inner for inner in _terminal_nested(block[key], room - 2)))]
    return _terminal_box(("🪟 " if block["type"] == "dialog" else "") + " ".join(block["title"].split())
                         + (" ✕" if block["type"] == "screen" and block.get("close") else ""), inside(block), room)


@_from_entry
def _terminal_draw_block(block: dict[str, Any], room: int) -> list[str]:
    from pswlib.ascii_artist import _cell_width, _pad_align
    kind = block["type"]
    if kind == "heading":
        text = block["text"]
        level = block.get("level", 2)
        if level <= 2:
            return [text, ("═" if level == 1 else "─") * min(room, _cell_width(text))]
        return ["▸ " + text]
    if kind == "text":
        return "\n\n".join(block["text"].split("\n\n")).split("\n")
    if kind == "output":
        return ["  " + line for line in block.get("text", "").split("\n")]
    if kind == "table":
        return _terminal_table_block(block)
    if kind in ("card", "section"):
        inner = ([block["text"]] if "text" in block else []) + _terminal_nested(block.get("blocks", []), room - 2)
        inner += (block["note"].split("\n") if block.get("note", "").strip() else []) + ([f"[{block['action']}] <{block['href']}>"] if "action" in block else [])
        return _terminal_box(block.get("title", ""), inner, room)
    if kind == "details":
        return ["▾ " + block["summary"]] + ["  " + line for line in _terminal_nested(block.get("blocks", []), room - 2)]
    if kind == "tabs":
        out = []
        for tab in block["tabs"]:
            out += ["▸ " + tab["label"]] + ["  " + line for line in _terminal_nested(tab.get("blocks", []), room - 2)]
        return out
    if kind == "links":
        return [f"🔗 {item.get('label', item['href'])} <{item['href']}>" for item in block["items"]]
    if kind == "image":
        return [f"🖼️ {block.get('alt') or block['src']} <{block['src']}>"]
    if kind == "kv":
        key_w = max(_cell_width(k) for k, _ in block["rows"])
        return [f"{_pad_align(k, key_w, 'left', _cell_width)}  {_terminal_show(v)}" for k, v in block["rows"]]
    if kind == "badges":
        parts = []
        for item in block["items"]:
            status = item.get("status") if isinstance(item, dict) else None
            text = item["text"] if isinstance(item, dict) else item
            parts.append({"pass": "✅ ", "fail": "❌ "}.get(status, "") + f"[{text}]")
        return [" ".join(parts)]
    if kind == "stats":
        label_w = max(_cell_width(item[0]) for item in block["items"])
        return [f"{_pad_align(item[0], label_w, 'left', _cell_width)}  {_terminal_show(item[1])}" + (f"  ({item[2]})" if len(item) > 2 else "")
                for item in block["items"]]
    if kind == "progress":
        value, maximum = block.get("value"), block.get("maximum", 1)
        if value is None:
            return [f"{block['label']} ▕{'╱' * 10}▏ {block.get('indeterminate', '不定')}"]
        filled = round(value / maximum * 20) if maximum else 0
        return [f"{block['label']} ▕{'█' * filled}{'░' * (20 - filled)}▏ {_terminal_show(value)} / {_terminal_show(maximum)}"]
    if kind == "revision":
        return [f"✏️ {block.get('old_label', '旧')}: {block['old']} → {block.get('new_label', '新')}: {block['new']}"]
    if kind == "tool-screen":
        return [f"🖥 tool-screen:{block.get('pattern', '?')}"]
    if kind == "notice":
        mark = {"warn": "⚠️", "block": "⛔"}.get(block.get("tone"), "ℹ️")
        return [f"{mark} " + (block["title"] + "：" if "title" in block else "") + block["text"]]
    if kind == "face":
        return _terminal_face_block(block)
    if kind == "stepper":
        current = block.get("current", 0 if _is_timeline(block) else 1)
        return [("✓" if n < current else "▶" if n == current else " ") + f" {n} {step}" + (f" — {note}" if note else "")
                for n, (step, note) in enumerate(((f"{time} {step}" if time else step, note)
                                                  for step, note, time in _stepper_steps(block["steps"], tall=_is_timeline(block))), 1)]
    if kind == "breadcrumb":
        items = _breadcrumb_items(block["items"])   # the page itself (last) shows no address, as it is no link on the page
        return [" › ".join(text + (f" <{href}>" if href and n < len(items) - 1 else "") for n, (text, href) in enumerate(items))]
    if kind == "rating":
        maximum, rows = _rating_rows(block)   # ★ per whole point; a half shows in the number only (3.5/5)
        shown = [f"{value}/{maximum}" for _, value, _ in rows]
        return [f"{'★' * int(value)}{'☆' * (maximum - int(value))} {_pad_align(text, max(map(len, shown)), 'left', _cell_width)}  {label}"
                + (f" — {note}" if note else "") for text, (label, value, note) in zip(shown, rows)]
    if kind in _TERMINAL_PARTS:
        items = [_filled(row) if isinstance(row, dict) else row for row in block.get("items", ())]
        return "\n".join(_TERMINAL_PARTS[kind]({**block, "items": items})).split("\n")
    if kind in ("accordion", "dialog", "gallery", "screen", "switch"):
        return _terminal_box_block(block, room)
    if kind == "media-timeline":
        return _terminal_media_timeline_block(block, room)
    # params
    counts = [(name, len(block.get(key) or ())) for name, key in (
        ("スライダー", "controls"), ("選択", "choices"), ("ボタン", "buttons"), ("指標", "metrics"))]
    summary = ", ".join(f"{name} {n}" for name, n in counts if n)
    return ([f"🎛️ {block.get('title') or 'パラメータ'}" + (f": {summary}" if summary else "")]
            + [f"  {label}: {value}" for _, label, value, _ in _native_parameter_fields(block.get("fields", ()))])


@_from_entry
def _terminal_nested(items: list, room: int) -> list[str]:
    out = []
    for index, block in enumerate(items):
        if index:
            out.append("")
        out += _terminal_draw_block(block, room)
    return out


@_from_entry
def _drawn_sentences(value: Any, inline: Any, key: str = "") -> Any:
    """The same blocks with the marks of their sentences read by ``inline``, for the terminal's boxes."""
    if isinstance(value, dict):
        if value.get("type") in ("output", "revision"):
            return value
        return {name: _drawn_sentences(item, inline, name) for name, item in value.items()}
    if isinstance(value, list):
        return [_drawn_sentences(item, inline, key) for item in value]
    return inline(value) if isinstance(value, str) and key in (*_SENTENCES, "rows", "headers", "value") else value


@_from_entry
def page_fence_text(source: str, *, width: int = 80, inline: Any = None) -> str:
    """🖥️ The same ``pswb-blocks`` fence as terminal text (no script; color only what ``inline`` paints).

    Both targets pass the decoded blocks to page_fragment, so the same fields and
    limits are accepted. Headings are underlined, cards and sections are boxes,
    tables are ruled, links show their address, progress is a ▕██░░▏ bar and
    disclosure, tabs and revisions are all shown open. ``inline(text)`` draws the sentences
    page_fence_html(inline=…) draws, in plain words or with ANSI colors. Not a second page engine.
    """
    if type(width) is not int or width < 24:
        raise ValueError("page text width must be an integer >= 24")
    blocks = _page_fence_blocks(source)
    page_fragment(blocks)
    if inline is None:
        return "\n".join(_terminal_nested(blocks, width)) + "\n"
    # 🎨 While the boxes are measured, each color code is one zero-width character: the last variation selectors, which no kanji has.
    codes: dict[str, str] = {}
    def drawn(text: str) -> str:
        return re.sub(r"\x1b\[[\d;]*m", lambda code: codes.setdefault(code[0], chr(0xE01EF - len(codes))), inline(text))
    shown = "\n".join(_terminal_nested(_drawn_sentences(blocks, drawn), width)) + "\n"
    return shown.translate({ord(held): code for code, held in codes.items()})


_PAGE_FRAGMENT_CSS = ".ui-kv{display:grid;grid-template-columns:max-content 1fr;gap:.25rem var(--ui-space)}.ui-kv dt{color:var(--ui-muted)}.ui-kv dd{margin:0}.ui-badges .ui-tag{margin-right:.25rem}"


@_from_entry
def page_fragment_css(fragment: str) -> str:
    """Only the existing styles needed by page blocks in this fragment.

    Append to core_css(theme). No script, imports, storage or theme override.
    """
    css = _PAGE_FRAGMENT_CSS
    if 'class="ui-revision"' in fragment:
        css += css_source("shared.css") + css_source("revision.css")
    if "data-ui-tool-screen" in fragment:
        css += css_source("shared.css") + css_source("records.css") + css_source("tool-screens.css")
        if "ui-revision" in fragment or 'data-ui-tool-screen="history"' in fragment:
            css += css_source("revision.css")
    if "data-ui-media-timeline" in fragment:
        css += media_timeline_css()
    if "data-ui-tabs" in fragment:
        css += tabs_css()
    if "data-ui-mode-panels" in fragment:
        css += mode_panels_css()
    if any(name in fragment for name in ("data-ui-choices", "ui-stats", "ui-callout", "ui-stepper", "ui-list", "ui-breadcrumb", "ui-rating")):
        css += css_source("records.css")
    if any(name in fragment for name in ("ui-accordion", "ui-bubbles", "ui-checklist", "ui-dialog", "ui-gallery", "ui-rule",
                                         "ui-screen", "ui-toggle-row", "ui-filter-chips", "ui-navbar", "ui-menu", "ui-series", "ui-search", "ui-tally", "data-ui-look")):
        css += css_source("parts.css")
    if "data-ui-ground" in fragment:
        css += css_source("output.css")
    if "ui-toggle-row" in fragment:
        css += css_source("switch.css")
    if any(name in fragment for name in ("ui-stepper", "ui-toggle-row", "ui-filter-chips")):
        css += css_source("shared.css")                # .ui-visually-hidden for the words read after a done step; the focus ring
    if "data-ui-progress" in fragment:
        css += css_source("busy.css")
    if "ui-params" in fragment:
        css += css_source("params.css")
    if "data-ui-keyboard" in fragment:
        css += css_source("keyboard.css")
    if "data-ui-trackpad" in fragment:
        css += css_source("trackpad.css")
    return _css_once(css)


@_from_entry
def _raise(message: str) -> Any:
    raise ValueError(message)


@_from_entry
def _blocks(value: Any, depth: int) -> list:
    if depth >= 4:
        raise ValueError("blocks nest at most 4 deep")
    if not isinstance(value, list) or len(value) > 500:
        raise ValueError("blocks is a list of at most 500 entries")
    return value


@_from_entry
def _back_links(back: Any) -> Any:
    """``OWNER/REPO`` as its two links (🏠 the owner's portfolio, 🐙 the repository); a list of links as it is."""
    if isinstance(back, str):
        parts = back.split("/")
        if len(parts) != 2 or not all(p and p not in {".", ".."} and all(c.isalnum() or c in "._-" for c in p) for p in parts):
            raise ValueError("the way back is OWNER/REPO or a list of links")
        back = [{"label": "🏠 ポートフォリオ", "href": f"https://{parts[0].lower()}.github.io/"},
                {"label": "🐙 GitHub リポジトリ", "href": f"https://github.com/{parts[0]}/{parts[1]}"}]
    return back


@_from_entry
def back_nav_html(back: Any, *, test_id: str | None = None) -> str:
    """🏠 The way back, before a page's content: ``OWNER/REPO`` gives 🏠 the owner's portfolio (``https://OWNER.github.io/``)
    · 🐙 the repository on GitHub; or pass a ``links`` block's items (``[{"label", "href"}]``) for another way back. It is
    marked ``data-ui-back``; ``test_id`` adds ``data-testid`` for a consumer's browser tests."""
    back = _back_links(back)
    test = f' data-testid="{escape(_spec_text(test_id, "test id", limit=80, required=True), quote=True)}"' if test_id is not None else ""
    return f'<nav class="ui-back" aria-label="関連リンク" data-ui-back{test}>{_page_block({"type": "links", "items": back}, depth=0)}</nav>'


_PORTFOLIO_HOME_LINKS = (
    ("#tools", "🧰", ("ツール", "Toolbox", "Boîte à outils", "Caja de herramientas", "Caixa de ferramentas", "صندوق الأدوات", "工具箱", "Набор инструментов", "Kotak alat", "Werkzeugkasten", "Sanduku la zana")),
    ("#projects", "🗂️", ("プロジェクト", "Projects", "Projets", "Proyectos", "Projetos", "المشاريع", "项目", "Проекты", "Proyek", "Projekte", "Miradi")),
)


@_from_entry
def add_back_nav(page: str, back: Any, *, test_id: str | None = None, chrome: bool = False, doors: Any = None) -> str:
    """🏠 Put ``back_nav_html(back)`` right after the opening ``<main>`` (else ``<body>``) of a built page (a page that
    already has a way back keeps it). With ``chrome=True``, put the links in the new common header instead of adding a second
    navigation block, and ``doors`` (📜 ``repository_oss``'s rows) after the page's own in the side's 🚪. From the shell:
    ``--page spec.json --repository OWNER/REPO``."""
    if "data-ui-back" in page:
        return page
    if chrome and '<footer class="ui-door-foot">' not in page:
        links = _back_links(back)
        top = links[0]["href"] if links and links[0]["label"] == "🏠 ポートフォリオ" else None   # 🏠 the portfolio's top, then its 🧰 Tools and projects
        site = None
        if top:
            home = [{"label": "🏠 ポートフォリオ", "href": top}]
            for fragment, mark, words in _PORTFOLIO_HOME_LINKS:
                home.append({"label": f"{mark} {words[0]}", "href": top + fragment,
                             "labels": {code: f"{mark} {word}" for (code, _), word in zip(chromelib.CHROME_LANGS[1:], words[1:])}})
            site = {"home": home}
        if doors:
            site = {**(site or {}), "doors": list(doors)}
        return chromelib.add_site_chrome(page, links, site=site, _back_nav=True, _test_id=test_id)
    nav = back_nav_html(back, test_id=test_id)
    for tag in ("<main", "<body"):
        start = page.find(tag)
        end = page.find(">", start) if start >= 0 else -1
        if end >= 0:
            return page[:end + 1] + nav + page[end + 1:]
    raise ValueError("page has no <main> or <body> to put the way back in")


@_from_entry
def page_language(page: str) -> str:
    """``ja`` or ``en``: the language of a built page's own words, by its text outside scripts, styles, code and form fields (a
    page is ``ja`` once its Japanese letters reach half its Latin ones: a Japanese letter says about as much as a few Latin ones)."""
    body = re.search(r"<body[^>]*>(.*)</body>", page, re.S)
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style|pre|code|template|textarea|select)\b.*?</\1>", " ", body[1] if body else page, flags=re.S))
    return "ja" if len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff]", text)) * 2 >= len(re.findall(r"[A-Za-z]", text)) else "en"


@_from_entry
def board_sentences(text: str, limit: int = 3) -> list[dict[str, str]]:
    """📟 A description as a board's lines (``chrome_validate``'s items): a sentence each (after 。！？, or . ! ? and a space), ``limit`` at
    most, 120 characters each (a longer one ends in …). What a page says of itself (its ``<meta name="description">``) reads this way."""
    parts = (p.strip() for p in re.split(r"(?<=[。！？])|(?<=[.!?])\s+", unescape(text)))
    return [{"text": part if len(part) <= 120 else part[:119] + "…"} for part in parts if part][:limit]


@_from_entry
def _unlayer(css: str) -> str:
    """The rules of ``css`` without their ``@layer NAME{…}`` wrappers (a plain sheet: a page's own plain rules no longer outrank them)."""
    out, i = [], 0
    for m in re.finditer(r"@layer\s+[\w.-]+\s*\{", css):
        if m.start() < i:
            continue
        depth, j = 1, m.end()
        while j < len(css) and depth:
            depth += (css[j] == "{") - (css[j] == "}")
            j += 1
        out += [css[i:m.start()], css[m.end():j - 1]]
        i = j
    return "".join(out) + css[i:]


@_from_entry
def _js_once(js: str, page: str) -> str:
    """``js`` without what a module script of ``page`` (outside a ``<template>``) already runs: all of it when it is that script, else
    each browser module (``js_modules()``) such a script carries whole, or carries but for the helpers it already says (``_js_join``: the
    views' module, sheet.js then coachmark.js, says ``once`` once). Of that module stay only the functions the rest of ``js`` calls
    (a helper ``_js_join`` said once, such as ``once``), or all of it when the rest names one of its other top-level names. Parts that each
    bring sheet.js (a manual's ❓ and the header's 💬) then bind the page once; a ``<template>``'s copy is its own (#689)."""
    held = re.findall(r'<script type="module"[^>]*>(.*?)</script>', re.sub(r"<template\b.*?</template>", "", page, flags=re.S), re.S)
    if js.strip() in (h.strip() for h in held):
        return ""
    for text in js_modules().values():
        if text not in js or not any(text in h or (at := h.find(text.partition("\n")[0])) >= 0
                                     and h.startswith(_js_join([h[:at], text])[at:], at) for h in held):   # joined after what it follows
            continue
        rest = js.replace(text, "\0", 1)
        names = re.findall(r"^(?:export )?(?:async )?(?:function\*? ?|class |const |let |var )(\w+)", text, re.M)
        blocks = {m[1]: m[0].removeprefix("export ") for m in re.finditer(r"^(?:export )?(?:async )?function (\w+)\(.*(?:\n[ \t].*)*(?:\n\})?\n", text, re.M)}
        kept, said = [], rest
        while todo := [n for n in names if n not in kept and re.search(rf"\b{n}\b", said)]:
            kept += todo
            said += "".join(blocks.get(n, "") for n in todo)
        if all(n in blocks for n in kept):
            js = rest.replace("\0", "".join(blocks[n] for n in names if n in kept), 1)
    return js if js.strip() else ""


@_from_entry
def add_part(page: str, part: dict[str, str], *, at: str = "bottom", scope: str | None = None) -> str:
    """🧩 A built page with one more component (``component_parts(...)``, or any ``{"html", "css", "js"}``): its HTML right after
    ``<body>`` (``at="top"``) or at the end of ``<body>`` (``at="bottom"``), its CSS in ``<head>``, its module last in ``<body>``.
    A page that already holds the part (its HTML's first tag) keeps it, so running it twice adds the part once.

    🎨 A page that does not carry this module's tokens (no tokens.css, no ``:root{--ui-bg…}``: another repository's own sheet) gets
    them under ``scope`` (the part's root, such as ``.ui-door-foot``), and the part's rules out of ``@layer``, so the page's own
    plain rules neither recolour nor outrank it.
    🧹 Its module goes without what a module script of the page already runs (``_js_once``: sheet.js once on a page). The chrome's
    module on a page whose 🔬 runbook module (``_runbook_module``: a guide's) is not in a ``<template>`` joins it (``_js_join``), last in ``<body>``:
    its copies of ui.js's and records.js's helpers are then said once on the page (#689).
    🔒 A page whose Content-Security-Policy lists its scripts or styles without ``'unsafe-inline'`` gets the hashes of the part's
    module and sheet added to that list, and nothing wider.
    🌐 The chrome's module (``component_parts("chrome")``) keeps, of the words this module writes into a page's body, only those the
    page holds (``_chrome_catalogue(page)``)."""
    if at not in ("top", "bottom"):
        raise ValueError("at is top or bottom")
    html, css, js = part.get("html", ""), part.get("css", ""), part.get("js", "")
    if "CHROME_TEXT=" in js:                                           # 🌐 the chrome's module: only the body's words this page holds
        js = js.replace(chromelib._chrome_catalogue(), chromelib._chrome_catalogue(page), 1)
    opening = re.match(r"<[^>]+>", html)
    if opening and opening[0] in page:                      # the part's first tag: still found after its text changed (📦)
        return page
    body = re.search(r"<body[^>]*>", page)
    if not body or page.count("</head>") != 1 or "</body>" not in page:
        raise ValueError("page has no single <head> and <body> to put the part in")
    head = page[:page.index("</head>")]
    js = _js_once(js, page) if js else js                              # 🧹 a module the page already runs: once (#689)
    if "CHROME_TEXT=" in js:                                           # 🧹 the chrome joins the page's runbook module: its helpers once (#689)
        templates = [m.span() for m in re.finditer(r"<template\b.*?</template>", page, re.S)]
        for held in re.finditer(r'<script type="module">(.*?)</script>', page, re.S):
            if held[1] == _runbook_module() and not any(a <= held.start() < b for a, b in templates):
                js, page = _js_join([held[1], js]), page[:held.start()] + page[held.end():]
                break
    if scope and css and "tokens.css" not in head and not re.search(r":root\s*\{[^}]*--ui-bg\s*:", head):
        # A prior layered sheet cannot replace this foreign host's scoped tokens and plain rules.
        css = _css_once(css)
        tokens = re.search(r":root\s*\{([^}]*)\}", css_source("tokens.css"))[1]
        css = f"{scope}{{{tokens}}}" + _unlayer(css)
    elif css:
        css = _css_once(css, _PageStyles(head).sheets)
    if at == "top":
        page = page[:body.end()] + html + page[body.end():]
    end = page.rindex("</body>")
    page = page[:end] + (html if at == "bottom" else "") + (module_script(js) if js else "") + page[end:]
    if css:
        page = page.replace("</head>", f"<style>{css}</style></head>", 1)
    for directive, block in (("script-src", js), ("style-src", css)):
        listed = re.search(r'Content-Security-Policy"\s+content="[^"]*?\b' + directive + r'([^;"]*)', page.partition("</head>")[0])
        if block and listed and "'unsafe-inline'" not in listed[1]:
            page = page[:listed.end()] + " " + module_csp_hash(block) + page[listed.end():]
    return page


@_from_entry
def _runbook_module() -> str:
    """🔬 A page's embedded runbook as one module: ui.js (with ``bindCopy()``) and records.js, their shared helpers (keeper, once) said
    once (``_js_join``). The chrome joins it on a guide (``add_part``), so a guide runs each helper once (#689)."""
    return _js_join([EMBEDDED_UI_JS + "\nbindCopy();\n", js_source("records.js")])


_RUNBOOK_PAGE_CSS = asset_text("runbook-page-css.css")


@_from_entry
def page_document(spec: Any, *, layouts: Any = None, module_base: str | None = None, url: str | None = None) -> str:
    """Render one page from a ``pswb-page/1`` spec. The consumer supplies the data. Its ``description`` is also the head's
    ``<meta name="description">`` and Open Graph card; ``url`` (the page's own HTTPS address) its canonical link (``render_document``).

    Runbooks embed their scripts by default. With ``module_base`` (relative to the final document or site-root relative),
    the host serves the matching ``js/ui.js`` and ``js/records.js`` and the runbook imports them.

    ``{"schema", "title", "theme"?, "description"?, "icon"?, "favicon"?, "blocks": [...]}``. Blocks are ``heading``,
    ``text`` (paragraphs; ``muted``), ``output`` (preformatted), ``table`` (headers, rows, caption), ``card`` /
    ``section`` (title, text, nested blocks), ``links``, ``image``, ``kv`` (key–value rows), ``badges``
    (``{text, status: pass|fail}``), ``revision`` (old, new, optional old_label, new_label and id),
    ``stats`` (items [label, value, optional hint]), ``notice`` (text, optional title and tone info|warn|block: a callout), ``face`` (the round face: optional wear from
    ``round_face_wear``, colors by part or worn item, an expression from ``round_face_expressions`` or eyes and mouth from
    ``round_face_looks`` (eyes, mouth, and cheeks ``round`` or ``none``), size 32..256 and label; or an emoji, drawn when ``round_face_emoji`` has it and shown as text otherwise),
    ``stepper`` (2..8 steps, each text or ``{label, note?}``, and the current step number from 1; earlier steps show ✓, one past the last
    means all done; ``look: timeline`` stacks up to 30, each with an optional ``time``), ``tally`` (items of text, icon, note, a whole ``value``, ``most``, ``count`` and ``off``
    a reader chooses from, with the number chosen and the total under them; ``choices`` of text and value shared by the rows, ``one``, ``look: cells`` with ``columns``), ``list`` (1..100 rows of text with an optional icon, note, trailing value and href; a row with href is one link),
    ``breadcrumb`` (2..8 items, each text or ``{label, href?}``, and an optional label: a ``nav``; the last item is the page itself),
    ``rating`` (1..10 items ``{label, value, note?}`` and an optional maximum 3..10, default 5; values in steps of 0.5 on a ``<meter>``),
    ``checklist`` (rows of text, checked and note a reader can tick; counted, not stored), ``accordion`` (items of text, note, open and blocks; ``one: true``
    keeps one open), ``dialog`` (a button ``label`` that opens title, note and blocks: HTML's popover), ``gallery`` (cards of title, note, art or src, and href in one row
    that scrolls sideways), ``switch`` (label, on, note; ``blocks`` show while on, ``off`` while off), ``filter`` (chips from ``tags`` that narrow items of a ``list`` row and
    its ``tags`` "a|b"; ``one: true`` picks one), ``bubbles`` (a conversation: text, who, side, reaction), ``divider`` (a rule, with a word), ``nav`` (a row of links with icon, label, href, and here for the one you are at;
    ``look: sticky`` keeps it at the top), ``menu`` (a button that opens a list of links beside it), ``pager`` (prev, next and up of a series, each with its ``_href``), ``search`` (a GET form to an
    https site's search: label, action, name, placeholder, value, button and hidden name–value pairs; it opens in a new tab), ``screen`` (window, phone or browser around a note and blocks). ``look`` (clear, strong, shadow) dresses a box-like block;
    ``tabs`` also take ``segments`` and ``links`` ``buttons``. In ``items``, an empty cell is a field left out,
    ``progress`` (id, label, value, maximum, shape), ``media-timeline`` (relative tracks and clips in microseconds), ``details`` (summary, open, nested blocks), ``tabs`` (2..8 ``{label, blocks}`` switched by radios without a script — e.g.
    🎞 GIF demo / 🧩 features; optional ``id`` when two tabs blocks on a page are identical) and ``runbook`` (🔬 a verification
    guide, see ``runbook_html``), ``journal``, ``study`` (interactive question cards), ``quiz`` (choice or number items with
    immediate grading), ``mode-panels`` (simulation / explanation / quiz in one tabbed region), and ``file-capacity``
    (id, label; selected file metadata and standard padded Base64 length, without reading or uploading the file).
    Text is never HTML; links and images are relative paths or HTTPS. The theme is one
    of ours, ``auto`` or a brand registered with ``theme_css`` (its CSS is appended when registered in this process);
    ``layouts`` adds switchable presets. The same from the shell or Node: ``python -S pysaiyanweboo.py --page spec.json``.
    🏠 ``home`` (written by ``home_screen``) links the square icons and the manifest next to the page, so "Add to Home
    Screen" and shortcuts show the repository's own icon and short name.
    """
    if not isinstance(spec, dict) or spec.get("schema") != PAGE_SCHEMA:
        raise ValueError(f"expected schema {PAGE_SCHEMA}")
    if spec.keys() - {"schema", "title", "theme", "description", "icon", "favicon", "home", "blocks"}:
        raise ValueError("page has schema, title, blocks and optional theme, description, icon, favicon, home")
    home = _home_spec(spec["home"]) if "home" in spec else None
    title = _spec_text(spec.get("title"), "title", limit=200, required=True)
    theme = spec.get("theme", "modern")
    if not _theme_name(theme):
        raise ValueError("unknown theme")
    body = [f'<main class="ui-page">']
    if "icon" in spec:
        body.append(f'<img src="{escape(_spec_href(spec["icon"]), quote=True)}" width="80" height="80" alt="">')
    body.append(f'<h1 class="ui-title">{escape(title)}</h1>')
    if "description" in spec:
        body.append(f'<p class="ui-muted">{escape(_spec_text(spec["description"], "description", limit=2000))}</p>')
    if layouts is not None:
        body.append(layout_switch_html(layouts))
    body += [_page_block(block, depth=1) for block in _blocks(spec.get("blocks"), 0)]
    body.append("</main>")
    body_html = "".join(body)
    css = core_css(theme if theme in THEMES or theme in CANDIDATE_THEMES or theme == AUTO_THEME else "modern")
    css += _REGISTERED_THEME_CSS.get(theme, "") + (layout_presets_css(layouts) if layouts is not None else "")
    css += page_fragment_css(body_html)
    scripts: list[str] = []
    if "data-ui-choices" in body_html:   # 🔬 a runbook: its CSS, the copy buttons and records.js (drafts, states, filters, the pulldown)
        css += _RUNBOOK_PAGE_CSS
        if module_base is None:
            script = module_script(_runbook_module())
        else:
            # A joined view can mount after records.js has already run, or after its first view event.
            imports = "".join(_shared_module_import(module_base, name, bindings)
                              for name, bindings in _RUNBOOK_IMPORTS.items())
            script = module_script(imports + "bindCopy();\nmount();\n")
        scripts.append(script)
    if "data-ui-journal=" in body_html:   # 🧾 a journal: its CSS and journal.js
        css += css_source("journal.css")
        scripts.append(module_script(js_source("journal.js")))
    if "data-ui-study" in body_html:
        css += css_source("pager.css") + study_css()
        scripts.append(module_script(js_source("busy.js") + "\n" + js_source("pager.js") + "\n" + js_source("study.js")))
    if "data-ui-quiz" in body_html:
        from pswlib.quiz import quiz_css   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

        css += quiz_css()
        scripts.append(module_script(js_source("busy.js") + "\n" + js_source("quiz.js")))
    if " data-ui-file-capacity>" in body_html:
        part = COMPONENTS["file-capacity"]
        css += "".join(css_source(name) for name in part["css"])
        scripts.append(module_script(_component_source(part, module_base) + "\n" + part["mount"] + "\n"))
    trusted_html = "".join([*body[:-1], *scripts, body[-1]]) if scripts else body_html
    page = render_document(trusted_html=trusted_html, title=title, theme=theme, css=css,
                           favicon=_spec_href(spec["favicon"]) if "favicon" in spec else None,
                           touch_icon=None if home or "icon" not in spec else _spec_href(spec["icon"]),
                           description=_spec_text(spec["description"], "description", limit=2000) if spec.get("description") else None, url=url)
    if home is None:
        return page
    head = (f'<link rel="apple-touch-icon" sizes="180x180" href="./icon-180.png">'
            f'<link rel="icon" type="image/png" sizes="192x192" href="./icon-192.png">'
            f'<link rel="manifest" href="./{HOME_MANIFEST}">'
            f'<meta name="apple-mobile-web-app-title" content="{escape(home["short_name"], quote=True)}">')
    return page.replace("</head>", head + "</head>", 1)
