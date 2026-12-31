"""App shell showcase: a header, a rail (wide) or bottom bar (narrow), sections that switch with no reload and no script, split out of pysaiyanweboo.py (Phase 4 of #711).

Absorbs flutter_navigation_basic's UI Showcase layout (the HTML comparison experiment) as a theme-aware, data-driven component.
``showcase_validate`` checks a ``pswb-showcase/1`` spec, ``showcase_css`` emits the section-switching rules, ``showcase_html`` draws
the semantic HTML shell, and ``showcase_document`` wraps it in a standalone page. ``pysaiyanweboo`` does not re-export these names:
callers import them from ``pswlib.showcase``. Shared helpers stay in ``pysaiyanweboo``; ``component_parts("showcase")`` and
``guide_site`` import from this module lazily.
"""
from __future__ import annotations

from html import escape
from typing import Any

from pswlib.page import render_document  # 📄 #710: page documents live in pswlib/page.py
from pswlib.forms import stat_tiles  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib.runbook import steps_html, steps_validate  # 🤖 #710: runbooks live in pswlib/runbook.py
from pswlib.parts import notice, page_heading, table_html
from pswlib.theme import CANDIDATE_THEMES, THEMES
from pswlib.sources import EMBEDDED_UI_JS, bundled_css, js_source
from pswlib.shared import _ID_RE, _door_href, _id_field, _text_field, module_script


SHOWCASE_SCHEMA = "pswb-showcase/1"
SHOWCASE_ICONS: dict[str, str] = {
    "star": "m12 3 2.8 6 6.5.8-4.8 4.5 1.3 6.5-5.8-3.3-5.8 3.3 1.3-6.5L2.7 9.8 9.2 9Z",
    "overview": "M3 3h7v9H3ZM14 3h7v5h-7ZM3 16h7v5H3ZM14 12h7v9h-7Z",
    "components": "M3 3h6v6H3ZM3 15h6v6H3ZM15 15h6v6h-6ZM17 2l5 5-5 5-5-5Z",
    "data": "M3 4h18v16H3ZM3 9h18M9 9v11M15 9v11",
    "media": "M3 4h18v16H3Zm2 13 5-6 4 4 2-2 3 4",
    "responsive": "M3 5h18v14H3ZM16 5v14M16 12h5",
    "tune": "M3 6h10m4 0h4M3 12h4m4 0h10M3 18h12m4 0h2M13 3v6M7 9v6M15 15v6",
    "layers": "m12 3 9 7-9 7-9-7Zm-9 12 9 7 9-7",
    "home": "m3 10 9-7 9 7M6 9v11h4v-7h4v7h4V9",
    "info": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 11v6M12 7.5v.5",
}


_SHOWCASE_SECTION_KEYS = frozenset({
    "id", "label", "icon", "heading", "eyebrow", "lead", "links", "stamp",
    "notice", "stats", "tags", "cards", "table", "steps", "controls",
})


def _showcase_validate_section(sec: Any, seen: set[str]) -> dict[str, Any]:
    if not isinstance(sec, dict) or set(sec) - _SHOWCASE_SECTION_KEYS:
        raise ValueError("a section has id, label, icon, heading, eyebrow, lead, links, stamp, notice, stats, tags, cards, table, steps and controls")
    icon = sec.get("icon", "info")
    if icon not in SHOWCASE_ICONS:
        raise ValueError(f"unknown icon {icon!r} (one of {', '.join(SHOWCASE_ICONS)})")
    tags = sec.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 8:
        raise ValueError("tags is a list of up to 8 strings")
    cards = sec.get("cards", [])
    if not isinstance(cards, list) or len(cards) > 8:
        raise ValueError("cards is a list of up to 8")
    table = sec.get("table")
    if table is not None:
        if not isinstance(table, dict) or set(table) - {"columns", "rows"} or not isinstance(table.get("columns"), list) \
                or not 1 <= len(table["columns"]) <= 6 or not isinstance(table.get("rows"), list) or len(table["rows"]) > 16 \
                or any(not isinstance(r, list) or len(r) != len(table["columns"]) for r in table["rows"]):
            raise ValueError("a table has 1..6 columns and up to 16 rows of the same width")
        table = {"columns": [_text_field(c, "column", 40) for c in table["columns"]],
                 "rows": [[_text_field(c, "cell", 80, required=False) for c in r] for r in table["rows"]]}
    if not isinstance(sec.get("controls", False), bool):
        raise ValueError("controls is true or false")
    note = sec.get("notice")
    if note is not None:
        if not isinstance(note, dict) or set(note) - {"text", "tone", "title"}:
            raise ValueError("a notice is {text, tone, title}")
        note = {"text": _text_field(note.get("text"), "notice", 400), "tone": note.get("tone", "info"),
                "title": _text_field(note["title"], "notice title", 60) if note.get("title") else None}
        notice(note["text"], tone=note["tone"], title=note["title"])                     # the tone is checked there
    stats = sec.get("stats", [])
    if not isinstance(stats, list) or len(stats) > 8 or any(not isinstance(t, list) or len(t) not in (2, 3) for t in stats):
        raise ValueError("stats is a list of up to 8 [label, value] or [label, value, hint]")
    stats = [[_text_field(t[0], "stat label", 40), _text_field(str(t[1]), "stat value", 24), *([_text_field(t[2], "stat hint", 80)] if len(t) == 3 else [])]
             for t in stats]
    steps = steps_validate(sec["steps"]) if sec.get("steps") is not None else None
    links = sec.get("links", [])
    if not isinstance(links, list) or len(links) > 8 or any(not isinstance(x, list) or len(x) != 2 for x in links):
        raise ValueError("links is a list of up to 8 [label, href]")
    links = [[_text_field(x[0], "link", 40), _door_href(x[1])] for x in links]
    stamp = sec.get("stamp")
    if stamp is not None:
        page_heading("x", stamp=stamp)                                                       # checked there
        stamp = {k: _text_field(v, "stamp", 200, required=k == "value") for k, v in stamp.items()}
    eyebrow = _text_field(sec.get("eyebrow", ""), "eyebrow", 60, required=False)
    out_cards = []
    for card in cards:
        if not isinstance(card, dict) or set(card) - {"icon", "title", "body"} or card.get("icon", "info") not in SHOWCASE_ICONS:
            raise ValueError("a card has an icon name, title and body")
        out_cards.append({"icon": card.get("icon", "info"), "title": _text_field(card.get("title"), "title", 60),
                          "body": _text_field(card.get("body"), "body", 240)})
    return {"id": _id_field(sec.get("id"), "section id", seen), "label": _text_field(sec.get("label"), "label", 24), "icon": icon,
            "heading": _text_field(sec.get("heading"), "heading", 80), "lead": _text_field(sec.get("lead", ""), "lead", 240, required=False),
            "eyebrow": eyebrow, "links": links, "stamp": stamp,
            "notice": note, "stats": stats, "tags": [_text_field(t, "tag", 40) for t in tags], "cards": out_cards, "table": table,
            "steps": steps, "controls": sec.get("controls", False)}


def showcase_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of a ``pswb-showcase/1`` spec: ``title``, optional ``emoji``, ``favorite`` and ``themes`` flags, and 2..6 sections, each with
    ``id``, ``label``, ``icon`` (a ``SHOWCASE_ICONS`` name), ``heading`` and any of ``eyebrow``, ``lead``, ``links`` (``[label, href]`` chips),
    ``stamp`` (``{label, value, note}``, see ``page_heading``), ``notice`` (``{text, tone, title}``), ``stats``
    (up to 8 ``[label, value]`` or ``[label, value, hint]``), ``tags``, ``cards``, ``table``, ``steps`` (a ``steps_validate`` runbook) and ``controls``.
    With sections as views, a whole operations page (a runbook per method, a guide per tab) is one showcase."""
    if not isinstance(spec, dict) or spec.get("schema") != SHOWCASE_SCHEMA:
        raise ValueError(f"expected schema {SHOWCASE_SCHEMA}")
    if set(spec) - {"schema", "id", "title", "emoji", "favorite", "themes", "sections"}:
        raise ValueError("a showcase has schema, id, title, emoji, favorite, themes and sections")
    sid = spec.get("id", "showcase")
    if not isinstance(sid, str) or not _ID_RE.fullmatch(sid):
        raise ValueError("id must be a lowercase token")
    flags = {key: spec.get(key, False) for key in ("favorite", "themes")}
    if any(not isinstance(v, bool) for v in flags.values()):
        raise ValueError("favorite and themes are true or false")
    sections_in = spec.get("sections")
    if not isinstance(sections_in, list) or not 2 <= len(sections_in) <= 6:
        raise ValueError("a showcase has 2..6 sections")
    seen: set[str] = set()
    sections = [_showcase_validate_section(sec, seen) for sec in sections_in]
    keys = [s["steps"]["key"] for s in sections if s["steps"]]
    if len(set(keys)) != len(keys):
        raise ValueError("each section's steps need their own key")
    return {"schema": SHOWCASE_SCHEMA, "id": sid, "title": _text_field(spec.get("title", "Showcase"), "title", 60),
            "emoji": _text_field(spec.get("emoji", ""), "emoji", 16, required=False), **flags, "sections": sections}


def showcase_css(spec: Any) -> str:
    """The rules that depend on the sections: which one shows, which control looks selected or focused. Plain CSS, no script."""
    show = showcase_validate(spec)
    sid, rules = show["id"], []
    for sec in show["sections"]:
        radio, label = f"#{sid}-sec-{sec['id']}", f"label[for=\"{sid}-sec-{sec['id']}\"]"
        rules.append(f'#{sid}:has({radio}:checked) .ui-shell-section:not([data-section="{sec["id"]}"]){{display:none}}')
        rules.append(f'#{sid}:has({radio}:checked) {label}{{background:var(--ui-accent);color:var(--ui-bg)}}')
        rules.append(f'@supports(color:contrast-color(red)){{#{sid}:has({radio}:checked) {label}{{color:contrast-color(var(--ui-accent))}}}}')
        rules.append(f'#{sid}:has({radio}:focus-visible) {label}{{outline:2px solid var(--ui-fg);outline-offset:2px}}')
    return "@layer components{" + "".join(rules) + "}"


def showcase_html(spec: Any) -> str:
    """The shell as semantic HTML. Sections switch through radio buttons (rail and bottom bar share them), so there is no reload and no script;
    only the favorite button and the theme list use ``bindToggles`` / ``bindTheme`` from ui.js. Everything is escaped."""
    show = showcase_validate(spec)
    sid, sections = show["id"], show["sections"]
    used = sorted({s["icon"] for s in sections} | {c["icon"] for s in sections for c in s["cards"]} | ({"star"} if show["favorite"] else set()))
    sprite = "".join(f'<symbol id="{sid}-icon-{name}" viewBox="0 0 24 24"><path d="{SHOWCASE_ICONS[name]}"/></symbol>' for name in used)
    icon = lambda name: f'<svg aria-hidden="true"><use href="#{sid}-icon-{name}"/></svg>'
    radios = "".join(f'<input class="ui-visually-hidden" type="radio" name="{sid}-section" id="{sid}-sec-{s["id"]}" value="{s["id"]}"{" checked" if i == 0 else ""}>'
                     for i, s in enumerate(sections))
    nav = lambda css, label_css: "".join(f'<label class="{css}" for="{sid}-sec-{s["id"]}">{icon(s["icon"])}<span class="{label_css}">{escape(s["label"])}</span></label>'
                                         for s in sections)
    favorite = ('<button class="ui-button ui-icon-button" type="button" data-ui-toggle aria-pressed="false" aria-label="Favorite this page" '
                f'title="Favorite this page" data-label-off="Favorite this page" data-label-on="Remove from favorites">{icon("star")}</button>' if show["favorite"] else "")
    themes = ('<select class="ui-input" data-ui-theme-switch aria-label="Theme">' + "".join(f'<option value="{t}">{t}</option>' for t in (*THEMES, *CANDIDATE_THEMES))
              + "</select>" if show["themes"] else "")

    def body(s: dict[str, Any]) -> str:
        if s["eyebrow"] or s["links"] or s["stamp"]:
            out = [page_heading(s["heading"], eyebrow=s["eyebrow"] or None, lead=s["lead"] or None, chips=[tuple(x) for x in s["links"]],
                                stamp=s["stamp"], level=2, id=f'{sid}-h-{s["id"]}')]
        else:
            out = [f'<h2 id="{sid}-h-{s["id"]}">{escape(s["heading"])}</h2>']
            if s["lead"]:
                out.append(f'<p class="ui-muted">{escape(s["lead"])}</p>')
        if s["notice"]:
            out.append(notice(s["notice"]["text"], tone=s["notice"]["tone"], title=s["notice"]["title"]))
        if s["stats"]:
            out.append(stat_tiles(tuple(tuple(t) for t in s["stats"])))
        if s["tags"]:
            out.append('<div class="ui-shell-tags">' + "".join(f'<span class="ui-tag">{escape(t)}</span>' for t in s["tags"]) + "</div>")
        if s["cards"]:
            out.append('<div class="ui-shell-cards">' + "".join(
                f'<article class="ui-card ui-shell-card">{icon(c["icon"])}<div><h3>{escape(c["title"])}</h3><p>{escape(c["body"])}</p></div></article>'
                for c in s["cards"]) + "</div>")
        if s["table"]:
            out.append(table_html(s["table"]))
        if s["steps"]:
            out.append(steps_html(s["steps"]))
        if s["controls"]:
            out.append(f'<div class="ui-shell-controls"><label for="{sid}-demo-input">Input</label><input class="ui-input" id="{sid}-demo-input" value="shared semantic HTML"> '
                       '<button class="ui-button" type="button">Button</button><span class="ui-tag">tag</span></div>'
                       '<article class="ui-panel"><h3>Panel</h3><p class="ui-muted">Muted text on a panel, using the current theme.</p></article>')
        return "".join(out)

    main = "".join(f'<section class="ui-shell-section" data-section="{s["id"]}" aria-labelledby="{sid}-h-{s["id"]}">{body(s)}</section>' for s in sections)
    title = f'{escape(show["emoji"])} {escape(show["title"])}'.strip()
    return (f'<div class="ui-shell" id="{sid}"><svg class="ui-shell-icons" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">{sprite}</svg>{radios}'
            f'<header class="ui-shell-header"><h1 class="ui-shell-title">{title}</h1><div class="ui-shell-actions">{themes}{favorite}</div></header>'
            f'<div class="ui-shell-body"><nav class="ui-rail" aria-label="Sections">{nav("ui-rail-item", "ui-rail-label")}</nav>'
            f'<main class="ui-shell-main" tabindex="0" aria-label="Content, scrollable">{main}</main></div>'
            f'<nav class="ui-bottom-nav" aria-label="Sections (compact)">{nav("ui-bottom-item", "ui-bottom-label")}</nav></div>')


def showcase_document(spec: Any, *, theme: str = "modern") -> str:
    """A single-file page for a showcase: bundled CSS, its section rules, its HTML and the ui.js helpers it uses (with records.js and the copy
    buttons when a section holds steps)."""
    show = showcase_validate(spec)
    steps = any(s["steps"] for s in show["sections"])
    script = module_script(EMBEDDED_UI_JS + "\nbindTheme();bindToggles();" + ("bindCopy();" if steps else "") + "\n")
    return render_document(trusted_html=showcase_html(show) + script + (module_script(js_source("records.js")) if steps else ""),
                           title=show["title"], theme=theme, css=bundled_css() + showcase_css(show))
