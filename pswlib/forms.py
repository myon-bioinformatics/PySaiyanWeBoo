"""Form controls and small parts: buttons, selects, inputs, switches, details and stat tiles, split out of pysaiyanweboo.py (#710).

``button``, ``select``, ``input_field``, ``textarea``, ``checkbox``, ``switch_html``, ``details``, ``stat_tiles``,
``bubble_html``, ``conclusion_html``, ``skeleton_html`` and ``file_capacity_html`` draw those parts.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.forms``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

from html import escape
from typing import Any

from pswlib.shared import entry_binder

_ENTRY_NAMES = (
    "_element_id", "_spec_text",
)
_bound = False


# 🧩 #710: the bind-on-first-call boilerplate lives once in pswlib/shared.py (entry_binder);
# this module only declares which names it binds, the entry sentinel and the home-module order.
_bind_entry, _from_entry = entry_binder(globals(), _ENTRY_NAMES, sentinel="main", homes=("shared", "sources", "parts", "components", "object_part_colors", "site"))


@_from_entry
def button(label: str, *, id: str | None = None, type: str = "button", disabled: bool = False) -> str:
    """An escaped native button; custom actions remain consumer-owned."""
    if type not in ("button", "submit", "reset"):
        raise ValueError("unknown button type")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return f'<button class="ui-button" type="{type}"{identity}{" disabled" if disabled else ""}>{escape(label)}</button>'


@_from_entry
def select(options: tuple[tuple[str, str], ...], *, id: str, label: str,
           selected: str | None = None, disabled: bool = False) -> str:
    """Labeled native dropdown. Values must be unique; labels stay plain text."""
    identity = _element_id(id)
    values = [value for value, _ in options]
    if len(set(values)) != len(values) or (selected is not None and selected not in values):
        raise ValueError("options require unique values and an existing selection")
    items = ''.join(f'<option value="{escape(value, quote=True)}"{" selected" if value == selected else ""}>{escape(text)}</option>'
                    for value, text in options)
    return (f'<label for="{identity}">{escape(label)}</label> '
            f'<select class="ui-input" id="{identity}" name="{identity}"{" disabled" if disabled else ""}>{items}</select>')


@_from_entry
def file_capacity_html(*, id: str, label: str = "ファイルを選択") -> str:
    """Select one local file and display its name, byte size and Base64 lengths.

    Only File.name and File.size are used; no file read, upload or encoding occurs.
    The PNG data URI estimate explicitly includes the existing 22-character prefix.
    Use component_parts("file-capacity", ...) or the file-capacity page block to bind it.
    """
    key = _element_id(id)
    text = escape(_spec_text(label, "file label", limit=200, required=True))
    return (f'<div class="ui-file-capacity" id="{key}" data-ui-file-capacity>'
            f'<label for="{key}-file">{text}</label>'
            f'<input class="ui-input" type="file" id="{key}-file" aria-describedby="{key}-result">'
            f'<output class="ui-output" id="{key}-result" for="{key}-file" '
            'data-ui-file-capacity-output aria-live="polite">ファイル未選択</output></div>')


@_from_entry
def input_enterkeyhint(hint: str | None = None) -> str:
    """Native soft-keyboard hint; does not change focus or intercept keyboard events."""
    if hint is None:
        return ""
    if hint not in ("next", "done"):
        raise ValueError("input keyboard hint must be next or done")
    return f' enterkeyhint="{hint}"'


@_from_entry
def input_field(*, id: str, label: str, value: str = "", type: str = "text",
                required: bool = False, error: str | None = None,
                enterkeyhint: str | None = None) -> str:
    """Labeled native text/search/email/URL/number/date/password input.

    ``error`` (optional) is the message shown next to the field (#269 投稿 2-12): the input gets ``aria-invalid="true"`` and
    ``aria-describedby`` pointing at that message. There is no shake. input.js ``setInputError(input, message)`` (or a
    ``ui-input-error`` event, ``detail: {message}``) sets or clears it on a live page.
    """
    if type not in ("text", "search", "email", "url", "number", "date", "password"):
        raise ValueError("unknown input type")
    if error is not None and (not isinstance(error, str) or not error.strip()):
        raise ValueError("an input error is some text")
    identity = _element_id(id)
    field = (f'<label for="{identity}">{escape(label)}</label> '
             f'<input class="ui-input" id="{identity}" name="{identity}" type="{type}" '
             f'value="{escape(value, quote=True)}"{" required" if required else ""}{input_enterkeyhint(enterkeyhint)}')
    if error is None:
        return field + ">"
    key = f"{identity}-error"
    return (f'<div class="ui-field">{field} aria-invalid="true" aria-describedby="{key}">'
            f'<p class="ui-field-error" id="{key}">{escape(error)}</p></div>')


@_from_entry
def textarea(*, id: str, label: str, value: str = "", rows: int = 8) -> str:
    """Labeled, escaped multiline input."""
    if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
        raise ValueError("rows must be a positive integer")
    identity = _element_id(id)
    return (f'<label for="{identity}">{escape(label)}</label> '
            f'<textarea class="ui-input" id="{identity}" name="{identity}" rows="{rows}">{escape(value)}</textarea>')


@_from_entry
def bubble_html(text: str = "", *, trusted_html: str | None = None, speaker: str | None = None, side: str = "end",
                id: str | None = None) -> str:
    """💬 A speech bubble that stands beside the body text (#269 投稿3-15). It is a frame with one slot (``data-ui-slot``): escaped
    ``text``, or any ``trusted_html`` — a card, an image, a text frame, a list — and ``speaker`` names who says it (escaped). On a PC
    (wider than 600px) bubble.css floats it to the ``side`` of the text that follows ("end" or "start" of the line, so right and left in a
    left-to-right page and the other way round in a right-to-left one; about 40% wide) with its tail toward
    the text; on a phone it takes the full width between paragraphs with its tail up toward the text above. Wide content (images, tables)
    is scaled or wrapped inside the slot. No script and no motion; anything focusable in the slot stays in the Tab order. Other code
    (for example a face that speaks) writes into ``[data-ui-slot]`` of the bubble by ``id`` without knowing it is a bubble."""
    if trusted_html is not None and text:
        raise ValueError("pass either text or trusted_html, not both")
    if side not in ("end", "start"):
        raise ValueError('a bubble side is "end" or "start"')
    if speaker is not None and (not isinstance(speaker, str) or not speaker.strip()):
        raise ValueError("a bubble speaker is nonempty text (or None)")
    who = "" if speaker is None else f'<p class="ui-bubble-who">{escape(speaker)}</p>'
    body = escape(text) if trusted_html is None else trusted_html
    ident = "" if id is None else f' id="{_element_id(id)}"'
    label = "" if speaker is None else f' aria-label="{escape(speaker, quote=True)}"'
    return f'<div class="ui-bubble" role="note" data-ui-side="{side}"{ident}{label}>{who}<div class="ui-bubble-slot" data-ui-slot>{body}</div></div>'


@_from_entry
def checkbox(label: str, *, id: str, checked: bool = False) -> str:
    """Native checkbox with an associated text label."""
    identity = _element_id(id)
    return (f'<label for="{identity}"><input type="checkbox" id="{identity}" name="{identity}"'
            f'{" checked" if checked else ""}> {escape(label)}</label>')


@_from_entry
def switch_html(label: str, *, id: str, checked: bool = False, disabled: bool = False, on: str = "オン", off: str = "オフ") -> str:
    """🔘 An on/off switch (#269 02): a native checkbox with ``role="switch"``, so a click, a tap and Space toggle it and a form sends it
    with no script, and the browser reports its state as ``aria-checked`` (ARIA in HTML leaves that to the checkbox: no attribute is written).
    The whole label is the touch target; ``on`` / ``off`` are the words shown beside the track, so the state is not colour alone.
    switch.js (it binds itself) adds Enter, which a checkbox ignores; switch.css draws the track. Text is escaped."""
    identity = _element_id(id)
    if not all(isinstance(text, str) and text.strip() for text in (label, on, off)):
        raise ValueError("a switch needs a label and on/off words")
    if type(checked) is not bool or type(disabled) is not bool:
        raise ValueError("a switch's checked and disabled are booleans")
    return (f'<label class="ui-switch" for="{identity}"><input class="ui-switch-input" type="checkbox" role="switch" id="{identity}" name="{identity}"'
            f'{" checked" if checked else ""}{" disabled" if disabled else ""}><span>{escape(label)}</span>'
            f'<span class="ui-switch-state" aria-hidden="true" data-on="{escape(on, quote=True)}" data-off="{escape(off, quote=True)}"></span></label>')


@_from_entry
def conclusion_html(text: str = "", *, trusted_html: str | None = None, title: str = "Conclusion", tone: str = "accent") -> str:
    """📌 A conclusion box that closes a post (#269 投稿3-16): a bold ``title`` line and the body — escaped ``text`` or ``trusted_html``
    (a list, a card, a link). conclusion.css draws a thick bar on the starting edge and a light wash of the theme's accent (``tone="warn"``:
    ``--ui-danger``) behind readable text in every theme; it takes the full width on a phone and a PC. ``role="note"`` named by the title.
    CSS only, nothing moves."""
    if trusted_html is not None and text:
        raise ValueError("pass either text or trusted_html, not both")
    if not text and not trusted_html:
        raise ValueError("a conclusion needs text or trusted_html")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("a conclusion title is nonempty text")
    if tone not in ("accent", "warn"):
        raise ValueError('a conclusion tone is "accent" or "warn"')
    body = f"<p>{escape(text)}</p>" if trusted_html is None else trusted_html
    warn = ' data-ui-tone="warn"' if tone == "warn" else ""
    return (f'<div class="ui-conclusion" role="note" aria-label="{escape(title, quote=True)}"{warn}>'
            f'<p class="ui-conclusion-title"><strong>{escape(title)}</strong></p>{body}</div>')


@_from_entry
def details(summary: str, text: str = "", *, open: bool = False, trusted_html: str | None = None) -> str:
    """Native disclosure, without JS. Pass renderer output via trusted_html explicitly."""
    body = f'<pre class="ui-output">{escape(text)}</pre>' if trusted_html is None else trusted_html
    return f'<details class="ui-panel"{" open" if open else ""}><summary>{escape(summary)}</summary>{body}</details>'


@_from_entry
def stat_tiles(items: tuple[tuple[str, object], ...] | tuple[tuple[str, object, str], ...]) -> str:
    """Escaped grid of (label, value[, hint]) tiles using .ui-card; values are shown as text."""
    tiles = []
    for item in items:
        if len(item) not in (2, 3):
            raise ValueError("a stat tile is (label, value) or (label, value, hint)")
        label, value, *rest = item
        hint = f'<span class="ui-stat-hint">{escape(rest[0])}</span>' if rest else ""
        tiles.append(f'<article class="ui-card ui-stat"><b class="ui-stat-value">{escape(str(value))}</b>'
                     f'<span class="ui-stat-label">{escape(label)}</span>{hint}</article>')
    return f'<div class="ui-grid ui-stats">{"".join(tiles)}</div>'


@_from_entry
def skeleton_html(*, lines: int = 3, media: bool = False, label: str = "読み込み中…", id: str | None = None) -> str:
    """🦴 A loading placeholder that keeps the outline of what is coming (#269 06): ``lines`` bars of text height (the last one shorter) and,
    with ``media``, a 16:9 block above them, so the page does not jump when the content lands. The box is ``aria-busy`` and says ``label``
    (visually hidden) to a screen reader; the bars are ``aria-hidden``. Nothing shimmers, so there is no motion to reduce. The page replaces
    the box with its content (or empties it and drops ``aria-busy``). CSS only (skeleton.css): no module."""
    if type(lines) is not int or not 1 <= lines <= 20:
        raise ValueError("a skeleton has 1 to 20 lines")
    if type(media) is not bool:
        raise ValueError("a skeleton's media is a boolean")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a skeleton needs a label")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    block = '<span class="ui-skeleton-media" aria-hidden="true"></span>' if media else ""
    return (f'<div class="ui-skeleton" aria-busy="true"{identity}><span class="ui-visually-hidden">{escape(label)}</span>{block}'
            + '<span class="ui-skeleton-line" aria-hidden="true"></span>' * lines + '</div>')

def handwriting_panel_html(*, mode: str = "text") -> str:
    """One provider-neutral ink/candidate panel; owner supplies recognition and selection identity.

    Number mode retains the existing calculator markup; text mode is one
    character at a time and may be opened/closed by the consumer. Neither
    mode fetches a model or commits a selected object by itself.
    """
    if mode not in ("number", "text"):
        raise ValueError("handwriting mode must be number or text")
    number = mode == "number"
    kind = "数字" if number else "文字"
    panel = 'data-unit-handwriting' if number else 'data-handwriting-panel'
    target_id = ' id="unit-hand-target"' if number else ''
    instruction = ('置き換える文字を選んでから数字を書く。候補は確定するまで式に入りません。' if number else
                   '置き換える文字を選んでから1文字を書く。候補は確定するまで入力欄に入りません。')
    select_all = '式全体を選択' if number else '入力全体を選択'
    inputmode = 'decimal' if number else 'text'
    example = '例: 12.5' if number else '例: あ'
    close = '' if number else '<button type="button" class="ui-button" data-hand-close>閉じる</button>'
    return (f'<section {panel} aria-label="手書き{kind}入力"><h2>✍️ 手書き{kind}を認識</h2>'
            f'<p>{instruction}</p>'
            f'<div{target_id} data-hand-target></div><button type="button" class="ui-button" data-hand-all>{select_all}</button>'
            '<p data-hand-selection role="status"></p>'
            f'<canvas width="320" height="128" data-hand-pad aria-label="手書き{kind}"></canvas>'
            '<div class="ui-studio-row"><button type="button" class="ui-button" data-hand-clear>書き直す</button>'
            '<button type="button" class="ui-button" data-hand-read>認識</button>'
            f'<label>認識した文字 <input type="text" class="ui-input" data-hand-draft inputmode="{inputmode}" autocomplete="off" placeholder="{example}"></label>'
            '<button type="button" class="ui-button" data-hand-confirm disabled>確定</button>'
            f'{close}</div><p data-hand-status role="status"></p></section>')
