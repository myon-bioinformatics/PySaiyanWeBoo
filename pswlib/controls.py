"""Page controls: the dial, rows, stage, artifact tabs, operation bar, status, busy, progress, notice, pager, carousel and compare slider, split out of pysaiyanweboo.py (#710).

``dial_html``, ``rows_html``, ``stage_html``, ``artifact_tabs_html``, ``operation_bar_html``, ``status_html``, ``busy_html``, ``progress_html``, ``waffle_html``,
``notice_html``, ``pager_html``, ``carousel_html`` and ``compare_slider_html`` draw those parts.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.controls``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import re
from html import escape
from typing import Any

from pswlib.shared import entry_binder

_ENTRY_NAMES = (
    "_TOKEN_RE", "_door_href", "_element_id", "_finite_number", "button", "card",
)
_bound = False


# 🧩 #710: the bind-on-first-call boilerplate lives once in pswlib/shared.py (entry_binder);
# this module only declares which names it binds, the entry sentinel and the home-module order.
_bind_entry, _from_entry = entry_binder(globals(), _ENTRY_NAMES, sentinel="main", homes=("forms", "shared", "sources", "parts", "components", "object_part_colors", "site"))


@_from_entry
def dial_html(name: str, *, minimum: float = 0, maximum: float = 100, step: float = 1, value: float = 0, label: str = "", attrs: str = "") -> str:
    """A rotary dial (``bindDial()`` from dial.js turns it) over a range input named ``name``; DIAL_CSS draws it. The input is what forms, keys and screen
    readers see: ``label`` is its aria-label, ``attrs`` any further attributes (already escaped) for it."""
    if not isinstance(name, str) or not _TOKEN_RE.fullmatch(name):
        raise ValueError("a dial's name is a token")
    nums = (minimum, maximum, step, value)
    if any(type(v) not in (int, float) for v in nums) or not minimum < maximum or step <= 0 or not minimum <= value <= maximum:
        raise ValueError("a dial has minimum < maximum, a positive step and a value between them")
    aria = (f' aria-label="{escape(label, quote=True)}"' if label else "") + (f" {attrs}" if attrs else "")
    return (f'<span class="ui-dial" data-ui-dial><input type="range" name="{name}" min="{minimum:g}" max="{maximum:g}" step="{step:g}" value="{value:g}"{aria}></span>')


ROWS_WORDS = {"up": "Move up", "down": "Move down", "delete": "Delete", "moved": "Moved", "deleted": "Deleted"}


_ROW_KEY = re.compile(r"[A-Za-z0-9_-]+")


@_from_entry
def rows_step(order: Any, action: str, index: int) -> list[Any]:
    """The rows' keys after one button, the steps of rows.js's ``rowsStep``: ``action`` "up", "down" or "delete" on the row at ``index``
    (from 0, top to bottom). ⬆️ on the first row and ⬇️ on the last change nothing (rows_html disables them)."""
    if not isinstance(order, (list, tuple)) or type(index) is not int or not 0 <= index < len(order):
        raise ValueError("a row step acts on one of the rows")
    out = list(order)
    if action == "delete":
        del out[index]
    elif action in ("up", "down"):
        to = index + (1 if action == "down" else -1)
        if 0 <= to < len(out):
            out[index], out[to] = out[to], out[index]
    else:
        raise ValueError('a row action is "up", "down" or "delete"')
    return out


@_from_entry
def rows_html(items: Any, *, label: str, delete: bool = True, reorder: bool = True, words: dict[str, str] | None = None,
              id: str | None = None) -> str:
    """🗂️ A list whose rows a person deletes (🗑️, ``delete``) and moves (⬆️ ⬇️, ``reorder``) with buttons: a tap, a click or Tab and
    Enter/Space, never a swipe, a drag or a hover. ``items`` are text (escaped), or ``(key, text)`` with a ``[A-Za-z0-9_-]+`` key
    (default: the row's place from 0) that ``data-ui-row`` keeps when the row moves. ``words`` (up, down, delete, moved, deleted) are what
    the buttons say to screen readers and the tooltips, and what the live line under the list says after a change. rows.js (it binds
    itself) sends a cancelable ``ui-rows`` event (detail: {action, key, from, to, order}) before it changes anything, keeps the focus on
    the row's button (or the next row after a delete) and disables ⬆️ on the first row and ⬇️ on the last."""
    if not isinstance(items, (list, tuple)):
        raise ValueError("rows are a list of text or (key, text)")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a row list needs a label")
    if not (delete or reorder):
        raise ValueError("a row list deletes, reorders or both")
    say = {**ROWS_WORDS, **(words or {})}
    if len(say) != len(ROWS_WORDS) or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a row list's words are up, down, delete, moved and deleted, each some text")
    rows, keys = [], set()
    for place, item in enumerate(items):
        key, text = (str(place), item) if isinstance(item, str) else (item if isinstance(item, (list, tuple)) and len(item) == 2 else (None, None))
        if not isinstance(key, str) or not _ROW_KEY.fullmatch(key) or not isinstance(text, str) or key in keys:
            raise ValueError(f"a row is text or (key, text) with a unique [A-Za-z0-9_-]+ key: {item!r}")
        keys.add(key)
        rows.append((key, text))
    acts = (("up", "⬆️"), ("down", "⬇️")) * bool(reorder) + (("delete", "🗑️"),) * bool(delete)

    def button(act: str, glyph: str, text: str, still: bool) -> str:
        word = escape(say[act], quote=True)
        return (f'<button type="button" class="ui-row-act" data-ui-row-act="{act}" aria-label="{word}: {escape(text, quote=True)}" '
                f'title="{word}"{" disabled" if still else ""}>{glyph}</button>')

    last = len(rows) - 1
    body = "".join(f'<li class="ui-row" data-ui-row="{key}"><span class="ui-row-text">{escape(text)}</span><span class="ui-row-acts">'
                   + "".join(button(act, glyph, text, (act, i) in (("up", 0), ("down", last))) for act, glyph in acts) + "</span></li>"
                   for i, (key, text) in enumerate(rows))
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-rows" data-ui-rows data-moved="{escape(say["moved"], quote=True)}" data-deleted="{escape(say["deleted"], quote=True)}"{identity}>'
            f'<ul class="ui-rows-list" aria-label="{escape(label, quote=True)}" tabindex="-1">{body}</ul>'
            '<p class="ui-rows-news" role="status" aria-live="polite" data-ui-rows-news></p></div>')


@_from_entry
def stage_html(trusted_html: str, *, label: str, ratio: tuple[int, int] = (16, 9), pin: bool = True, id: str | None = None) -> str:
    """🖼️ A fixed display area around trusted HTML (a slide's SVG, a canvas, a photo): it keeps ``ratio`` (width, height), is never taller than
    ``--ui-stage-room`` (64dvh; on a phone on its side, the whole height) and, with ``pin``, stays at the top while what is under it scrolls.
    svg / img / canvas / video children (or ``data-ui-fill``) fill it; other children are overlays the page places. ``css_source("stage.css")`` only: no module.
    16:9 is the stylesheet's own default, so it carries no ``style`` attribute (a page whose CSP forbids inline styles can use it)."""
    w, h = ratio
    if type(w) is not int or type(h) is not int or w <= 0 or h <= 0:
        raise ValueError("a stage's ratio is two positive integers (width, height)")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a stage needs a label")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    shape = "" if (w, h) == (16, 9) else f' style="--ui-stage-w:{w};--ui-stage-h:{h}"'
    return (f'<div class="ui-stage" role="region" aria-label="{escape(label, quote=True)}" data-ui-stage="{"pinned" if pin else "free"}"'
            f'{shape}{identity}>{trusted_html}</div>')


@_from_entry
def artifact_tabs_html(*, label: str, rail_id: str, rail_label: str | None = None, add: tuple[str, str] | None = None,
                       listing: tuple[str, str, str] | None = None, wrap_layout: bool = False) -> str:
    """An empty, named rail for a host's actual output IDs; edit buttons exist only where the host provides them."""
    if not isinstance(label, str) or not label.strip() or (rail_label is not None and (not isinstance(rail_label, str) or not rail_label.strip())):
        raise ValueError("artifact tabs need a label")
    if type(wrap_layout) is not bool:
        raise ValueError("artifact tab wrap_layout must be bool")
    attr = lambda value: escape(value, quote=True)
    def control(spec, kind, glyph):
        expected = 3 if kind == "list" else 2
        if not isinstance(spec, tuple) or len(spec) != expected or not all(isinstance(x, str) and x.strip() for x in spec):
            raise ValueError("artifact tab control needs an ID and label")
        target = f' aria-expanded="false" aria-controls="{_element_id(spec[2])}"' if kind == "list" else ""
        return f'<button type="button" id="{_element_id(spec[0])}" data-ui-artifact-{kind} aria-label="{attr(spec[1])}" title="{attr(spec[1])}"{target}>{glyph}</button>'
    controls = (control(add, "add", "➕") if add is not None else "") + (control(listing, "list", "🗂️") if listing is not None else "")
    wrap = " data-ui-artifact-wrap" if wrap_layout else ""
    return (f'<div class="ui-artifact-tabs" data-ui-artifact-tabs{wrap} role="group" aria-label="{attr(label)}">'
            f'<div class="ui-artifact-rail" data-ui-artifact-rail id="{_element_id(rail_id)}" role="group" aria-label="{attr(rail_label or label)}"></div>'
            + controls + '</div>')


def operation_bar_html(trusted_html: str, *, label: str, pin_label: str | None = None) -> str:
    """One inline group of existing controls, optionally with an explicit floating navigation toggle."""
    if not isinstance(trusted_html, str) or not isinstance(label, str) or not label.strip():
        raise ValueError("an operation bar needs trusted HTML and a label")
    if pin_label is not None and (not isinstance(pin_label, str) or not pin_label.strip()):
        raise ValueError("an operation bar pin needs a label")
    pin = "" if pin_label is None else (
        '<button type="button" class="ui-button" data-ui-operation-pin aria-pressed="false" hidden '
        f'aria-label="{escape(pin_label, quote=True)}" title="{escape(pin_label, quote=True)}">📌</button>')
    return f'<div class="ui-operation-bar" data-ui-operation-bar role="group" aria-label="{escape(label, quote=True)}">{trusted_html}{pin}</div>'


@_from_entry
def status_html(text: str = "", *, tone: str = "info", id: str | None = None) -> str:
    """📣 One line that says what the page just did (pinned, copied, saved) or what went wrong: a polite live region
    (``role="status"``), or with ``tone="error"`` an alert (``role="alert"``, the danger colour). The text is data, never
    markup, and the line keeps its height while empty so the page does not jump. A page writes later messages with
    ``textContent`` on ``[data-ui-status-line]`` (ui.js ``setText`` takes a selector). ``css_source("status.css")`` only: no module.
    Pages used to each name their own (``map-status`` and the like); this is that line, generalised."""
    if not isinstance(text, str):
        raise ValueError("a status line's text is a string")
    if tone not in ("info", "error"):
        raise ValueError("a status line's tone is \"info\" or \"error\"")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    if tone == "error":
        return f'<p class="ui-status" role="alert" data-ui-status-line data-ui-tone="error"{identity}>{escape(text)}</p>'
    return f'<p class="ui-status" role="status" aria-live="polite" data-ui-status-line{identity}>{escape(text)}</p>'


@_from_entry
def busy_html(label: str = "読み込み中…", *, trusted_html: str = "", busy: bool = True, done: str = "", id: str | None = None) -> str:
    """⏳ A busy indicator for any part of a page (#269 04), not only the chat: a polite status line (``role="status"``) that says ``label`` while
    the work runs, beside the region it is about (``trusted_html``, optional), which carries ``aria-busy`` so a screen reader waits for it.
    The status line stands outside that region, so its words are still read. Nothing spins: the mark is a still ⏳, so there is no motion
    to reduce. busy.js turns it off and on: ``setBusy(box, on, text?)``, or a ``ui-busy`` event (``detail: {busy, text}``) on the box or inside
    it; off says ``done`` (or nothing). Text is escaped; ``trusted_html`` is the caller's markup."""
    if not all(isinstance(text, str) for text in (label, done, trusted_html)) or not label.strip():
        raise ValueError("a busy indicator needs a label, and its done text and trusted_html are strings")
    if type(busy) is not bool:
        raise ValueError("busy is a boolean")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-busy" data-ui-busy="{"on" if busy else "off"}" data-ui-busy-label="{escape(label, quote=True)}" '
            f'data-ui-busy-done="{escape(done, quote=True)}"{identity}><p class="ui-busy-status" role="status" aria-live="polite">'
            f'<span class="ui-busy-mark" aria-hidden="true"{"" if busy else " hidden"}>⏳</span><span data-ui-busy-text>{escape(label if busy else done)}</span></p>'
            f'<div class="ui-busy-body" aria-busy="{"true" if busy else "false"}" data-ui-busy-body>{trusted_html}</div></div>')


@_from_entry
def _progress_number(value: float | int, what: str) -> str:
    """A progress number as it was given (``str``: never rounded); booleans, NaN and infinities are refused."""
    if not _finite_number(value):
        raise ValueError(f"a progress {what} is a finite number")
    return str(value)


PROGRESS_SHAPES = ("bar", "ring", "ticks", "tank", "waffle")


@_from_entry
def progress_html(label: str, *, id: str, value: float | None = None, maximum: float = 1, shape: str = "bar", indeterminate: str = "不定", color: str | None = None) -> str:
    """📊 A progress display for any part of a page (#269 05, 投稿 2-04): a labelled native ``<progress>`` (``role="progressbar"``, whose
    value, 0 and maximum the browser reports as aria-valuenow / aria-valuemin / aria-valuemax). ``shape`` is ``bar`` (the default, a bar) or
    ``ring`` (a circle), ``ticks`` (a row of tick marks, the first ``value`` lit: 7 of 10), ``tank`` (a still liquid level in an upright tank) or
    ``waffle`` (dots in rows of ten, the first ``value`` filled: waffle_html). ``ticks`` and ``waffle`` count whole steps: the maximum is an
    integer from 1 to 100 and the value an integer; a lit mark is filled and an unlit one only outlined, so the two differ by more than colour.
    ``value=None`` is indeterminate (no value: the work has no known end); otherwise 0 <= value <= maximum, and
    "value / maximum" is written beside it exactly as given (never rounded or turned into a percentage), so the amount is not the bar's
    length or the ring's arc alone. Nothing moves over time (an indeterminate bar is still stripes; an indeterminate ring is a still dashed ring with ``indeterminate`` (default 不定) beside it, not a partial arc).
    busy.js updates it: ``setProgress(box, value, maximum?)``, or a ``ui-progress`` event (``detail: {value, max}``).
    ``color`` (a ``#rgb``/``#rgba``/``#rrggbb``/``#rrggbbaa`` hex colour) rides in ``data-color`` and busy.css reads it, and the
    bar's filled share, with typed ``attr()`` (``attr(data-color type(<color>), ...)``, ``attr(value type(<number>), 0)`` over
    ``attr(max type(<number>), 1)``): the attribute is the value, no inline style and no percentage is written. A browser without
    typed ``attr()`` drops those declarations and keeps the native ``<progress>`` fill in the accent colour, and the
    "value / maximum" text beside it stays either way, so the amount is never the bar alone."""
    identity = _element_id(id)
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a progress bar needs a label")
    if shape not in PROGRESS_SHAPES:
        raise ValueError(f"a progress shape is one of {', '.join(PROGRESS_SHAPES)}")
    if not isinstance(indeterminate, str) or not indeterminate.strip():
        raise ValueError("an indeterminate label is some text")
    if color is not None and not (isinstance(color, str) and re.fullmatch(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", color)):
        raise ValueError("a progress color is a hex colour like #rrggbb")
    tint = f' data-color="{color}"' if color is not None else ""
    top = _progress_number(maximum, "maximum")
    if maximum <= 0:
        raise ValueError("a progress maximum is above 0")
    shown = "" if value is None else _progress_number(value, "value")
    if value is not None and not 0 <= value <= maximum:
        raise ValueError("a progress value is between 0 and the maximum")
    if shape in ("ticks", "waffle") and (type(maximum) is not int or maximum > 100 or value is not None and type(value) is not int):
        raise ValueError("ticks and a waffle count whole steps: an integer maximum from 1 to 100 and an integer value")
    text = f"{shown} / {top}" if shown else ""
    attrs = f' max="{top}"' + (f' value="{shown}"' if shown else "")
    bar = f'<progress class="ui-progress-bar" id="{identity}"{attrs}>{text}</progress>'
    out = f'<output class="ui-progress-text" for="{identity}" aria-hidden="true">{text}</output>'
    if shape == "bar":
        return (f'<div class="ui-progress" data-ui-progress{tint}><label for="{identity}">{escape(label)}</label>{bar}{out}</div>')
    if shape == "ring":
        # pathLength is the maximum as given, so the arc uses the same numbers and is never turned into a percentage.
        length, dash = ("24", "1 1") if value is None else (top, f"{shown} {top}")
        face = (f'<div class="ui-progress-ring-face">{bar}'
                f'<svg class="ui-progress-ring-svg" viewBox="0 0 36 36" aria-hidden="true" focusable="false">'
                f'<circle class="ui-progress-ring-track" cx="18" cy="18" r="14"/>'
                f'<circle class="ui-progress-ring-value" cx="18" cy="18" r="14" pathLength="{length}" '
                f'stroke-dasharray="{dash}" transform="rotate(-90 18 18)"/></svg></div>')
    elif shape == "tank":
        # 🫙 The viewBox is as tall as the maximum and the level as tall as the value, both as given (flipped, so it stands on the floor).
        face = (f'<div class="ui-progress-face">{bar}<svg class="ui-progress-tank" viewBox="0 0 1 {top}" preserveAspectRatio="none" aria-hidden="true" '
                f'focusable="false"><g transform="matrix(1 0 0 -1 0 {top})"><rect class="ui-progress-tank-fill" data-ui-progress-tank x="0" y="0" '
                f'width="1" height="{shown or 0}"/></g></svg></div>')
    else:
        lit = value or 0
        face = (f'<div class="ui-progress-face">{bar}<span class="ui-progress-dots" data-ui-progress-dots aria-hidden="true">'
                + "".join('<i class="ui-progress-dot" data-on></i>' if n < lit else '<i class="ui-progress-dot"></i>' for n in range(maximum))
                + "</span></div>")
    waiting = escape(indeterminate, quote=True)
    face_out = f'<output class="ui-progress-text" for="{identity}" aria-hidden="true">{text if shown else waiting}</output>'
    return (f'<div class="ui-progress" data-ui-progress data-ui-progress-shape="{shape}"{tint} '
            f'data-ui-progress-indeterminate="{escape(indeterminate, quote=True)}">'
            f'<label for="{identity}">{escape(label)}</label>{face}{face_out}</div>')


@_from_entry
def waffle_html(label: str, *, id: str, value: int | None = None, maximum: int = 100, indeterminate: str = "不定", color: str | None = None) -> str:
    """🧇 A waffle: ``value`` of ``maximum`` (default 100, so 10x10) as dots in rows of ten, the first ``value`` filled (72 of 100), with
    "value / maximum" beside it as given. It is progress_html(shape="waffle"): the same labelled native ``<progress>`` for the accessibility tree,
    busy.js's ``setProgress`` and ``ui-progress`` update it. Whole steps only (an integer maximum from 1 to 100). Still: nothing moves."""
    return progress_html(label, id=id, value=value, maximum=maximum, shape="waffle", indeterminate=indeterminate, color=color)


@_from_entry
def notice_html(text: str, *, label: str = "Notice", tone: str = "info", href: str | None = None, link_label: str = "Details",
                pinned: bool = False, id: str | None = None) -> str:
    """📣 A notice band (#269 投稿3-19): a bold ``label``, the ``text`` and, with ``href`` (a relative path or an http(s) address), a link
    ``link_label`` at least 44px tall to tap. It stands still — no marquee, no scrolling text: the text wraps onto more lines on a narrow
    screen. ``tone="warn"`` takes the danger colour instead of the accent; ``pinned`` keeps the band at the bottom of the window while the
    page scrolls. A ``region`` named by the label; everything is escaped. CSS only (notice.css)."""
    if tone not in ("info", "warn"):
        raise ValueError('a notice tone is "info" or "warn"')
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a notice text is nonempty text")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a notice label is nonempty text")
    if href is not None and (not isinstance(link_label, str) or not link_label.strip()):
        raise ValueError("a notice link needs a nonempty link_label")
    if type(pinned) is not bool:
        raise ValueError("pinned is True or False")
    link = "" if href is None else f'<a class="ui-notice-link" href="{escape(_door_href(href), quote=True)}">{escape(link_label)}</a>'
    attrs = ("" if id is None else f' id="{_element_id(id)}"') + (' data-ui-tone="warn"' if tone == "warn" else "") + (" data-ui-pinned" if pinned else "")
    return (f'<section class="ui-notice" role="region" aria-label="{escape(label, quote=True)}"{attrs}>'
            f'<strong class="ui-notice-label">{escape(label)}</strong><span class="ui-notice-text">{escape(text)}</span>{link}</section>')


PAGER_PARTS = (("up", "⬆️", "first", "dpad"), ("first", "⏮️", "first", "ends"), ("prev", "⬅️", "prev", "arrows ends dpad"),
               ("dots", "", "", "dots"), ("slider", "", "", "slider"), ("dial", "", "", "dial"),
               ("page", "", "", "arrows ends dpad dots slider dial"), ("next", "➡️", "next", "arrows ends dpad"),
               ("last", "⏭️", "last", "ends"), ("down", "⬇️", "last", "dpad"))


@_from_entry
def pager_variants() -> tuple[str, ...]:
    """The pager's variants, in the order PAGER_PARTS first names them (for a page that cycles through them, or a test that tries each)."""
    return tuple(dict.fromkeys(v for *_, shows in PAGER_PARTS for v in shows.split()))


@_from_entry
def pager_index(index: int, count: int, action: str | int, *, wrap: bool = False) -> int:
    """The page a pager goes to, the steps of pager.js's ``pagerIndex``: ``action`` is "first", "prev", "next", "last" or a page number from 0,
    kept within the ``count`` pages; with ``wrap``, ⬅️ on the first page goes to the last and ➡️ on the last to the first."""
    last = max(0, count - 1)
    if type(action) is int:
        return min(last, max(0, action))
    if action in ("first", "last"):
        return 0 if action == "first" else last
    if action not in ("prev", "next"):
        raise ValueError(f"unknown pager action: {action}")
    target = index + (1 if action == "next" else -1)
    return target % count if wrap and count > 0 else min(last, max(0, target))


@_from_entry
def pager_html(count: int, *, variant: str = "arrows", index: int = 0, label: str = "Pages", words: dict[str, str] | None = None,
               wrap: bool = False, keys: bool = False, id: str | None = None) -> str:
    """🧭 Page controls over ``count`` pages, showing ``variant`` (one of pager_variants()). The faces are emoji; ``words`` (first, prev, next,
    last, page) are what screen readers and the tooltips say. pager.js keeps n/N, the ends, the dots and the ranges in step and sends ``ui-pager``
    (detail: {index, count}) when the page changes; ``pagerSet(el, index, count)`` follows a change the page made itself (a page added).
    ``keys`` also takes ←/→/Home/End anywhere on the page but in a text field. A tap does not take the focus, so a text field being typed in
    keeps it and the layout does not move under the finger."""
    if type(count) is not int or count < 1 or type(index) is not int or not 0 <= index < count:
        raise ValueError("a pager has at least one page and starts on one of them")
    if variant not in pager_variants():
        raise ValueError(f"a pager variant is one of {', '.join(pager_variants())}")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a pager needs a label")
    say = {"first": "First page", "prev": "Previous page", "next": "Next page", "last": "Last page", "page": "Page", **(words or {})}
    if len(say) != 5 or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a pager's words are first, prev, next, last and page, each some text")
    page, top = escape(say["page"], quote=True), max(2, count)                     # a range needs two ends; one page disables it

    def part(name: str, glyph: str, action: str, shows: str) -> str:
        tag = f'data-ui-pager-part="{name}" data-ui-pager-in="{shows}"'
        if action:
            word, still = escape(say[action], quote=True), pager_index(index, count, action, wrap=wrap) == index
            return f'<button type="button" {tag} data-ui-pager-go="{action}" aria-label="{word}" title="{word}"{" disabled" if still else ""}>{glyph}</button>'
        if name == "page":
            return f'<output {tag} aria-live="polite">{index + 1}/{count}</output>'
        if name == "dots":
            return (f'<span {tag} data-ui-pager-word="{page}">' + "".join(
                f'<button type="button" data-ui-pager-to="{i}" aria-label="{page} {i + 1}" title="{page} {i + 1}"'
                + (' aria-current="page">●' if i == index else ">○") + "</button>" for i in range(count)) + "</span>")
        off = " disabled" if count < 2 else ""
        if name == "slider":
            return f'<input type="range" {tag} min="1" max="{top}" step="1" value="{index + 1}" aria-label="{page}"{off}>'
        return f'<span {tag}>{dial_html("page", minimum=1, maximum=top, value=index + 1, label=say["page"], attrs=off.strip())}</span>'

    flags = (" data-ui-pager-wrap" if wrap else "") + (" data-ui-pager-keys" if keys else "")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-pager" role="group" aria-label="{escape(label, quote=True)}" data-ui-pager="{variant}" data-ui-pager-index="{index}" '
            f'data-ui-pager-count="{count}"{flags}{identity}>' + "".join(part(*row) for row in PAGER_PARTS) + "</div>")


CAROUSEL_WORDS = {"prev": "Previous slide", "next": "Next slide", "slide": "Slide", "slides": "Slides"}


@_from_entry
def carousel_html(slides: Any, *, label: str, index: int = 0, wrap: bool = False, words: dict[str, str] | None = None,
                  id: str | None = None, shelf: bool = False) -> str:
    """🎠 An image slider: one slide shown at a time, ⬅️ ➡️ and a dot per slide (●, the current one with ``aria-current``) under it,
    and ``n/N``. ``slides`` are ``{"src", "alt", "caption"?}`` (``src`` a relative path or an http(s) address); ``index`` is the first
    one shown and ``wrap`` lets ⬅️ on the first go to the last. carousel.js (it binds itself) also takes a horizontal swipe of 48px on the
    slide (a finger or a pen; the page still scrolls up and down) and ←/→/Home/End while the focus is in the slider, and sends
    ``ui-carousel`` (detail: {index, count}). The steps are pager_index's. ``words`` (prev, next, slide, slides) are what screen
    readers and the tooltips say. No motion: a slide replaces the last one.

    🎮 ``shelf=True`` is the other kind: every slide shown side by side as a handheld game console (✚ a pad, its screen, ●● keys,
    its name and a line under it) in one row the page swipes and scrolls sideways, each console a link to its own page. Its slides
    are ``{"title", "href", "text"?, "emoji"?, "src"?}`` (the screen shows ``src``, an image, else ``emoji``, else 🎮); only
    ``label`` and ``id`` apply. Plain HTML and CSS (scroll-snap), no script: a list of links any page reads as one, each said as its
    emoji and name (✚ and ●● are hidden from screen readers and 🚪 ``page_doors``), with ``text`` under the console, outside it."""
    if not isinstance(slides, (list, tuple)) or not slides:
        raise ValueError("a carousel has at least one slide")
    if shelf:
        return _console_shelf(slides, label=label, id=id)
    if type(index) is not int or not 0 <= index < len(slides):
        raise ValueError("a carousel starts on one of its slides")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a carousel needs a label")
    say = {**CAROUSEL_WORDS, **(words or {})}
    if len(say) != len(CAROUSEL_WORDS) or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a carousel's words are prev, next, slide and slides, each some text")
    count, figures = len(slides), []
    for i, slide in enumerate(slides):
        if not isinstance(slide, dict) or set(slide) - {"src", "alt", "caption"} or not isinstance(slide.get("alt"), str) \
                or not isinstance(slide.get("caption", ""), str):
            raise ValueError(f"a slide is {{src, alt, caption?}} with text alt and caption: {slide!r}")
        caption = f'<figcaption>{escape(slide["caption"])}</figcaption>' if slide.get("caption") else ""
        figures.append(f'<figure class="ui-carousel-slide" role="group" aria-roledescription="slide" aria-label="{i + 1} / {count}" data-ui-slide'
                       f'{"" if i == index else " hidden"}><img src="{escape(_door_href(slide.get("src")), quote=True)}" alt="{escape(slide["alt"], quote=True)}">'
                       f"{caption}</figure>")
    slide_word = escape(say["slide"], quote=True)

    def go(action: str, glyph: str) -> str:
        word, still = escape(say[action], quote=True), pager_index(index, count, action, wrap=wrap) == index
        return (f'<button type="button" class="ui-carousel-go" data-ui-carousel-go="{action}" aria-label="{word}" title="{word}"'
                f'{" disabled" if still else ""}>{glyph}</button>')

    dots = "".join(f'<button type="button" class="ui-carousel-dot" data-ui-carousel-to="{i}" aria-label="{slide_word} {i + 1}" title="{slide_word} {i + 1}"'
                   + (' aria-current="true">●' if i == index else ">○") + "</button>" for i in range(count))
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-carousel" aria-roledescription="carousel" aria-label="{escape(label, quote=True)}" tabindex="0" data-ui-carousel'
            f'{" data-ui-carousel-wrap" if wrap else ""}{identity}><div class="ui-carousel-slides">{"".join(figures)}</div>'
            f'<div class="ui-carousel-bar">{go("prev", "⬅️")}<span class="ui-carousel-dots" role="group" aria-label="{escape(say["slides"], quote=True)}">{dots}</span>'
            f'{go("next", "➡️")}<output class="ui-carousel-at" aria-live="polite">{index + 1}/{count}</output></div></section>')


@_from_entry
def _console_shelf(cards: Any, *, label: str, id: str | None) -> str:
    """🎮 carousel_html(shelf=True): one ``<li>`` per console in a ``<ul>`` the page scrolls sideways."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a carousel needs a label")
    rows = []
    for card in cards:
        if not isinstance(card, dict) or set(card) - {"title", "href", "text", "emoji", "src"} \
                or not all(isinstance(card.get(k, ""), str) for k in ("title", "href", "text", "emoji", "src")) \
                or not card.get("title", "").strip() or not card.get("href", "").strip():
            raise ValueError(f"a console is {{title, href, text?, emoji?, src?}}, each some text: {card!r}")
        screen = (f'<img src="{escape(_door_href(card["src"]), quote=True)}" alt="" width="144" height="96" loading="lazy" decoding="async">'
                  if card.get("src") else escape(card.get("emoji") or "🎮"))   # 📐 an image sized as the screen's inner box: no shift as it loads
        text = f'<small class="ui-console-text">{escape(card["text"])}</small>' if card.get("text") else ""
        rows.append(f'<li><a class="ui-console" href="{escape(_door_href(card["href"]), quote=True)}">'
                    f'<span class="ui-console-pad" aria-hidden="true">✚</span><span class="ui-console-screen">{screen}</span> '
                    f'<span class="ui-console-keys" aria-hidden="true">●●</span><strong class="ui-console-name">{escape(card["title"])}</strong></a>{text}</li>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-carousel ui-shelf" aria-label="{escape(label, quote=True)}"{identity}>'
            f'<ul class="ui-shelf-row">{"".join(rows)}</ul></section>')


COMPARE_WORDS = {"before": "Before", "after": "After"}


@_from_entry
def compare_slider_html(before: Any, after: Any, *, label: str, value: int = 50, words: dict[str, str] | None = None, id: str | None = None) -> str:
    """🔀 Compare two images: ``after`` sets the frame (its own size, made smaller to fit the width and 70dvh but never enlarged, so the frame
    has no letterbox and a portrait or square photo is as wide as it is drawn) and ``before`` lies over it, cut off at ``value`` percent of
    the photo's width from its left edge (a still line marks the cut). Under them a native ``<input type="range">`` (0 to 100, step 1, ``label`` as its accessible name and the group's)
    moves the cut: a drag or a tap on its track, or ←/→/Home/End/PageUp/PageDown, so a touch screen and a keyboard reach it and nothing needs a
    hover. ``before`` and ``after`` are ``{"src", "alt"}`` (``src`` a relative path or an http(s) address, as carousel_html takes); the alt texts
    are both read. ``words`` (before, after) are the tags on the frame and the slider's value text ("Before 30% · After 70%"). compare.js
    (it binds itself) follows the slider (``setCompare(box, value?)``) and sends ``ui-compare`` (``detail: {value}``). The two images are
    best of one aspect ratio. Nothing transitions or animates; with no script the cut stays at ``value``."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a compare slider needs a label")
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError("a compare slider's value is an integer from 0 to 100")
    say = {**COMPARE_WORDS, **(words or {})}
    if len(say) != len(COMPARE_WORDS) or not all(isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("a compare slider's words are before and after, each some text")
    images = []
    for side, image in (("after", after), ("before", before)):
        if not isinstance(image, dict) or set(image) != {"src", "alt"} or not isinstance(image["alt"], str):
            raise ValueError(f"a compare slider's {side} image is {{src, alt}} with a text alt: {image!r}")
        images.append(f'<img class="ui-compare-{side}" src="{escape(_door_href(image["src"]), quote=True)}" alt="{escape(image["alt"], quote=True)}">')
    b, a = escape(say["before"], quote=True), escape(say["after"], quote=True)
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    split = "" if value == 50 else f' style="--ui-compare:{value}"'              # 50 is the stylesheet's own (a strict CSP page can use it)
    return (f'<figure class="ui-compare" role="group" aria-label="{escape(label, quote=True)}" data-ui-compare{split}{identity}>'
            f'<div class="ui-compare-frame">{"".join(images)}<span class="ui-compare-line" aria-hidden="true"></span>'
            f'<span class="ui-compare-tag" data-ui-compare-side="before" aria-hidden="true">{b}</span>'
            f'<span class="ui-compare-tag" data-ui-compare-side="after" aria-hidden="true">{a}</span></div>'
            f'<input class="ui-compare-range" type="range" min="0" max="100" step="1" value="{value}" aria-label="{escape(label, quote=True)}" '
            f'aria-valuetext="{b} {value}% · {a} {100 - value}%" data-ui-compare-range data-ui-compare-before="{b}" data-ui-compare-after="{a}"></figure>')
