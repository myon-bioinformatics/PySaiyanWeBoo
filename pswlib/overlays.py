"""Overlays: the capture overlay, bottom sheet, confirm dialog, coachmarks and tour, split out of pysaiyanweboo.py (#710).

``capture_overlay_html``, ``sheet_html``, ``hint_html``, ``confirm_html``, ``coachmark_html`` and ``tour_html`` draw those parts.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.overlays``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

from html import escape
from typing import Any, Sequence

import re

from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib.shared import entry_binder

_ENTRY_NAMES = (
    "_door_href", "_element_id", "bundled_css", "component_parts", "module_script", "seed_dial_html",
)
_bound = False


# 🧩 #710: the bind-on-first-call boilerplate lives once in pswlib/shared.py (entry_binder);
# this module only declares which names it binds, the entry sentinel and the home-module order.
_bind_entry, _from_entry = entry_binder(globals(), _ENTRY_NAMES, sentinel="main", homes=("shared", "sources", "parts", "components", "object_part_colors", "site"))


CAPTURE_DETECTION = {"waiting": "⏳ 待機中", "found": "🎯 要素を検出", "missing": "⚠️ 未検出"}


_CAPTURE_DATA = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+={0,2}")


@_from_entry
def capture_elapsed(ms: int) -> str:
    """⏱ Elapsed milliseconds as the capture overlay writes them: ``m:ss.t`` (tenths cut, not rounded); capture.js's ``captureElapsed`` agrees."""
    if type(ms) is not int or ms < 0:
        raise ValueError("elapsed time is a non-negative integer of milliseconds")
    return f"{ms // 60000}:{ms // 1000 % 60:02d}.{ms // 100 % 10}"


@_from_entry
def capture_overlay_html(*, id: str = "capture", step: int = 0, steps: int = 1, elapsed_ms: int = 0, detection: str = "waiting",
                         live: bool = True, seed: bool = True, maximum: int = 99, images: Sequence[Sequence[str]] = (),
                         label: str = "Capture") -> str:
    """🎬 The overlay a recorder shows over the page under capture (#269), made of the library's own parts: 🎲 the seed dial
    (``seed_dial_html``, so a state can be shot again from its seed), a 2x2 grid of up to four supplied ``images`` (``(src, caption)``:
    a relative path, an http(s) address or a base64 ``data:image/…`` screenshot — phone vs PC, one theme vs another), a status line
    "step n/m · elapsed" (``capture_elapsed``), a progress bar n/m (``progress_html``) with a ● LIVE badge while ``live``, and the
    detection state (``CAPTURE_DETECTION``: waiting, found, missing). Nothing moves. 🙈 Hide (a tap or a click), Alt+H (on a PC) and page
    code hide it; Alt+H or page code shows it again (Alt+H is the physical H key, whatever the layout says — on Dvorak the key
    labelled D; it does nothing while the focus is in a field or editable text, or while the key is held down). capture.js (``bindCapture()``) answers a ``ui-capture`` event on the overlay:
    ``detail`` is ``{action: "hide" | "show" | "toggle" | "remove"}`` or any of ``{step, steps, elapsed, detection, live, seed}``."""
    key = _element_id(id)
    if type(steps) is not int or steps < 1 or type(step) is not int or not 0 <= step <= steps:
        raise ValueError("a capture step is an integer from 0 to steps (steps >= 1)")
    if detection not in CAPTURE_DETECTION:
        raise ValueError(f"a detection state is one of {', '.join(CAPTURE_DETECTION)}")
    if type(live) is not bool or type(seed) is not bool:
        raise ValueError("live and seed are True or False")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a capture overlay label is nonempty text")
    if not isinstance(images, (list, tuple)) or len(images) > 4:
        raise ValueError("a capture grid holds up to four (src, caption) images")
    cells = []
    for item in images:
        if not isinstance(item, (list, tuple)) or len(item) != 2 or not isinstance(item[1], str) or not item[1].strip():
            raise ValueError("a capture image is (src, caption) with a nonempty caption")
        src = item[0] if isinstance(item[0], str) and _CAPTURE_DATA.fullmatch(item[0]) else _door_href(item[0])
        cells.append(f'<figure class="ui-capture-cell"><img src="{escape(src, quote=True)}" alt="{escape(item[1], quote=True)}">'
                     f'<figcaption>{escape(item[1])}</figcaption></figure>')
    grid = f'<div class="ui-capture-grid">{"".join(cells)}</div>' if cells else ""
    clock = capture_elapsed(elapsed_ms)
    return (f'<aside class="ui-capture" id="{key}" aria-label="{escape(label, quote=True)}" data-ui-capture>'
            f'<div class="ui-capture-bar"><span class="ui-capture-live" data-ui-capture-live{"" if live else " hidden"}>● LIVE</span>'
            f'<span class="ui-capture-status" role="status">Step <b data-ui-capture-step>{step}/{steps}</b> · '
            f'<b data-ui-capture-elapsed>{clock}</b></span>'
            f'<span class="ui-capture-detect" data-ui-capture-detect data-state="{detection}">{CAPTURE_DETECTION[detection]}</span>'
            f'<button type="button" class="ui-button ui-capture-hide" data-ui-capture-hide aria-keyshortcuts="Alt+H">🙈 Hide</button></div>'
            + controlslib.progress_html("Progress", id=f"{key}-progress", value=step, maximum=steps)
            + (seed_dial_html(maximum=maximum) if seed else "") + grid + "</aside>")


@_from_entry
def capture_overlay_document(page_html: str = "", *, title: str = "Capture", theme: str = "modern", **overlay: Any) -> str:
    """🎬 A single-file page: ``page_html`` (trusted) in ``<main class="ui-page">`` and the capture overlay (``overlay`` are
    ``capture_overlay_html``'s options) over it, with its styles and module inline — a stage for a recorder to drive and shoot."""
    if not isinstance(page_html, str):
        raise ValueError("the page under the overlay is trusted HTML text")
    parts = component_parts("capture-overlay", **overlay)
    return pagelib.render_document(trusted_html='<main class="ui-page">' + page_html + "</main>" + parts["html"] + module_script(parts["js"]),
                           title=title, theme=theme, css=bundled_css() + parts["css"])


@_from_entry
def sheet_html(trusted_html: str, *, id: str, title: str, open_label: str = "Open", close_label: str = "Close",
               chrome_help: bool = False) -> str:
    """🪟 A button and the sheet it opens: a modal ``<dialog>`` held to the bottom edge (full width on a phone, up to 640px in the middle
    on a PC), with ``title`` as its heading and ``trusted_html`` under it. Where the browser knows invoker commands, the button's
    ``commandfor``/``command="show-modal"`` opens it with no script; sheet.js (it binds itself, ``bindSheets()``) is the fallback opener
    (``data-ui-sheet-open`` -> ``showModal()``) and keeps Tab and Shift+Tab inside it; ✖️ (a ``<form method="dialog">``, so it closes
    with no script too), Esc and
    a tap or click on the backdrop close it (``closedby="any"`` where the browser knows it, sheet.js's own backdrop tap where it does
    not), and the focus goes back to the button. Opening clears ``returnValue``, so Esc or the backdrop after an earlier close never
    reports that close's value again. ``close_label`` is what ✖️ says to screen readers.
    ``chrome_help=True`` offers this manual in the current view's chrome ⋯; without chrome it keeps its ordinary opener."""
    if type(chrome_help) is not bool:
        raise ValueError("chrome_help is True or False")
    if not isinstance(trusted_html, str):
        raise ValueError("a sheet's content is trusted HTML text")
    for name, text in (("title", title), ("open_label", open_label), ("close_label", close_label)):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"a sheet's {name} is some text")
    key, close = _element_id(id), escape(close_label, quote=True)
    help_attr = ' data-chrome-help="manual"' if chrome_help else ""
    return (f'<button type="button" class="ui-button ui-sheet-open" data-ui-sheet-open="{key}" commandfor="{key}" command="show-modal" aria-haspopup="dialog" aria-controls="{key}"{help_attr}>'
            f'{escape(open_label)}</button>' + _sheet_dialog(trusted_html, key, escape(title), f'aria-label="{close}" title="{close}"', light_dismiss=True))


@_from_entry
def hint_html(text: str, *, id: str, aria_label: str, label: str = "？", close_label: str = "Close") -> str:
    """💡 A toggletip: a button whose ``interestfor`` opens a ``popover="hint"`` card on hover, focus or long-press
    where the browser knows interest invokers (Chrome/Edge 149+). Click, tap and Enter can also open it via
    ``popovertargetaction="show"`` in browsers with the Popover API. The native Hint state supports Escape and
    light dismiss and leaves other auto popovers alone. Older Popover browsers treat the unknown Hint state as
    Manual: the explicit close button works there too, without a script, though Escape, light dismiss and focus
    restoration are not guaranteed. The interactive card is a named group; its text alone describes the opener.
    All labels and text are escaped; ``close_label`` provides the accessible name of ✖️."""
    for name, value in (("text", text), ("aria_label", aria_label), ("label", label), ("close_label", close_label)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"a hint's {name} is some text")
    key, name, close = _element_id(id), escape(aria_label, quote=True), escape(close_label, quote=True)
    return (f'<button type="button" class="ui-button ui-hint-open" interestfor="{key}" popovertarget="{key}" '
            f'popovertargetaction="show" aria-label="{name}" aria-describedby="{key}-text">{escape(label)}</button>'
            f'<div class="ui-hint" id="{key}" popover="hint" role="group" aria-label="{name}">'
            f'<span id="{key}-text">{escape(text)}</span>'
            f'<button type="button" class="ui-button" popovertarget="{key}" popovertargetaction="hide" '
            f'aria-label="{close}" title="{close}">✖️</button></div>')

@_from_entry
def _sheet_dialog(trusted_html: str, key: str, title_html: str, close: str, *, light_dismiss: bool = False) -> str:
    """🪟 The sheet itself, with no button: sheet_html's, and the one a header's 💬 opens (``_chrome_tool``). ``close`` is ✖️'s attributes.
    ``light_dismiss`` adds ``closedby="any"``: only a sheet that is always modal (sheet_html, so confirm_html too) takes it; a coachmark
    card and the 💬 chat stand beside the page with ``show()``, where a tap outside must not shut them."""
    return (f'<dialog class="ui-sheet" id="{key}" aria-labelledby="{key}-title" data-ui-sheet{" closedby=\"any\"" if light_dismiss else ""}>'
            f'<div class="ui-sheet-head"><h2 class="ui-sheet-title" id="{key}-title">{title_html}</h2><form method="dialog">'
            f'<button type="submit" class="ui-sheet-close" value="close" {close}>✖️</button></form></div>'
            f'<div class="ui-sheet-body">{trusted_html}</div></dialog>')


@_from_entry
def confirm_html(*, id: str, title: str, message: str, open_label: str, confirm_label: str = "確定", cancel_label: str = "やめる") -> str:
    """✅ A confirm step (#269 投稿 2-06): a button opens a bottom sheet (``sheet_html``) that asks to confirm. Confirm and cancel are
    buttons in a ``method=dialog`` form (so they close the sheet with no script too); ✖️, Esc and the backdrop cancel. There is no swipe.
    confirm.js (it binds itself, ``bindConfirm()``) sends ``ui-confirm`` with ``detail.confirmed``. Keyboard and a 44px target; no hover-only path."""
    for name, text in (("title", title), ("message", message), ("open_label", open_label),
                       ("confirm_label", confirm_label), ("cancel_label", cancel_label)):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"a confirm's {name} is some text")
    key = _element_id(id)
    body = (f'<p class="ui-confirm-message">{escape(message)}</p>'
            f'<form method="dialog" class="ui-confirm-actions">'
            f'<button type="submit" class="ui-button" value="confirm" data-ui-confirm-act="ok">{escape(confirm_label)}</button>'
            f'<button type="submit" class="ui-button" value="cancel" data-ui-confirm-act="cancel">{escape(cancel_label)}</button>'
            f'</form>')
    return f'<div class="ui-confirm" data-ui-confirm="{key}">{sheet_html(body, id=key, title=title, open_label=open_label, close_label=cancel_label)}</div>'


@_from_entry
def coachmark_html(target: str, text: str, *, id: str, title: str, step: int = 1, steps: int = 1, dim: bool = True, open: bool | None = None,
                   ok_label: str = "OK", next_label: str = "次へ", skip_label: str | None = None, close_label: str = "閉じる") -> str:
    """🔦 A coachmark: ``target`` (a CSS selector) is ringed and everything else is dimmed while a card (``_sheet_dialog``, the bottom
    sheet's markup, shown beside the page with ``show()``, so the page is never made inert) says ``title`` and ``text``. The ring and the dim are one
    fixed box with ``pointer-events:none``, so the target (and the rest of the page) still takes a tap or a click; the card stands on the
    side of the screen the target leaves free (the foot, or the top when the target is in the lower half). With ``steps`` above 1 the card
    shows ``n/m`` and a dot per step (pager_html's dots); the primary button is ``next_label`` (value ``next``) before the last step and
    ``ok_label`` (``ok``) on it; ``skip_label`` adds a skip button before the last step. ✖️, Esc, OK, 次へ and skip close it, and
    coachmark.js sends ``ui-coachmark`` (``detail: {action, step, steps}``; ``to`` with a dot's ``goto``). ``dim=False`` is the hotspot: a
    static 44px 💡 beside the target (outside it: right, left, above or below) that opens the card (ringed, not dimmed) only when pressed. ``open`` (default: ``dim``) opens it when the
    page loads. A target the page lacks, one with no box (``display:none``, zero size) or a selector the browser refuses is no target: the card
    stands alone at the foot with no ring and no dim (and no 💡), and the other coachmarks on the page still work. No transition, no animation and no hover-only control; text is escaped."""
    for name, value in (("target", target), ("text", text), ("title", title), ("ok_label", ok_label), ("next_label", next_label),
                        ("close_label", close_label)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"a coachmark's {name} is some text")
    if skip_label is not None and (not isinstance(skip_label, str) or not skip_label.strip()):
        raise ValueError("a coachmark's skip_label is some text or None")
    if type(steps) is not int or type(step) is not int or not 1 <= step <= steps:
        raise ValueError("a coachmark's step is an integer from 1 to steps")
    if type(dim) is not bool or open not in (None, True, False):
        raise ValueError("a coachmark's dim and open are True or False")
    if open is None:
        open = dim
    if open and not dim:
        raise ValueError("a hotspot (dim=False) waits to be pressed: it does not open on load")
    key, last = _element_id(id), step == steps
    go = (("ok", ok_label) if last else ("next", next_label))
    actions = ("" if last or skip_label is None else f'<button type="submit" class="ui-button" value="skip">{escape(skip_label)}</button>')
    actions += f'<button type="submit" class="ui-button ui-coach-go" value="{go[0]}" autofocus>{escape(go[1])}</button>'
    where = ("" if steps == 1 else controlslib.pager_html(steps, variant="dots", index=step - 1, label=title, id=f"{key}-steps",
                                                 words={"first": "最初", "prev": "前へ", "next": next_label, "last": "最後", "page": "ステップ"}))
    body = f'<p class="ui-coach-text">{escape(text)}</p>{where}<form method="dialog" class="ui-coach-actions">{actions}</form>'
    close = escape(close_label, quote=True)
    spot = ("" if dim else f'<button type="button" class="ui-coach-spot" data-ui-coach-spot aria-haspopup="dialog" aria-controls="{key}" '
                           f'aria-label="{escape(title, quote=True)}" title="{escape(title, quote=True)}" hidden>💡</button>')
    return (f'<div class="ui-coach" data-ui-coach data-ui-coach-target="{escape(target, quote=True)}" data-ui-coach-step="{step}" '
            f'data-ui-coach-steps="{steps}" data-ui-coach-dim="{"on" if dim else "off"}"{" data-ui-coach-open" if open else ""}>'
            f'{spot}<div class="ui-coach-ring" data-ui-coach-ring hidden></div>'
            + _sheet_dialog(body, key, escape(title), f'aria-label="{close}" title="{close}"') + "</div>")


@_from_entry
def tour_html(steps: Sequence[dict[str, str]], *, id: str, open: bool = True, ok_label: str = "OK", next_label: str = "次へ",
              skip_label: str | None = "スキップ", close_label: str = "閉じる",
              open_label: str | None = None, chrome_help: bool = False) -> str:
    """🔦 A tour: ``steps`` (``{"target", "title", "text"}`` each) as coachmarks shown one at a time in order (``n/m``, 次へ, OK on the
    last, skip). 次へ opens the next, a dot opens its step, and OK, skip, ✖️ and Esc end it: coachmark.js sends ``ui-tour``
    (``detail: {action, step, steps}``, action ``done`` for OK, else ``skip``, ``close``, ``escape`` or ``replaced``). ``open`` starts it when the
    page loads; ``startTour(element, step)`` starts it again. ``open_label`` creates a reusable opener; ``chrome_help=True`` with
    ``open=False`` places the opener in the current view's ⋯ menu, or leaves it inline when there is no chrome."""
    if type(chrome_help) is not bool or (chrome_help and open):
        raise ValueError("chrome_help requires a boolean and open=False")
    if chrome_help and open_label is None:
        open_label = "💡 ヒント"
    if open_label is not None and (not isinstance(open_label, str) or not open_label.strip()):
        raise ValueError("open_label is nonempty text or None")
    if not isinstance(steps, (list, tuple)) or not steps:
        raise ValueError("a tour is a list of one or more steps")
    if type(open) is not bool:
        raise ValueError("a tour's open is True or False")
    key, count = _element_id(id), len(steps)
    marks = []
    for n, row in enumerate(steps, 1):
        if not isinstance(row, dict) or set(row) != {"target", "title", "text"}:
            raise ValueError("a tour step is {target, title, text}")
        marks.append(coachmark_html(row["target"], row["text"], id=f"{key}-{n}", title=row["title"], step=n, steps=count, open=False,
                                    ok_label=ok_label, next_label=next_label, skip_label=skip_label, close_label=close_label))
    help_attr = ' data-chrome-help="hint"' if chrome_help else ""
    opener = (f'<button type="button" class="ui-button" data-ui-tour-start="{key}" aria-haspopup="dialog" aria-controls="{key}"{help_attr}>{escape(open_label)}</button>'
              if open_label is not None else "")
    return opener + f'<div class="ui-tour" id="{key}" data-ui-tour{" data-ui-tour-open" if open else ""}>' + "".join(marks) + "</div>"
