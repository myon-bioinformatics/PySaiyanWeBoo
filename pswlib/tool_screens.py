"""Tool screens: kanban, gantt, calendar, inbox and the other tool-screen patterns, split out of pysaiyanweboo.py (#710).

``tool_screen_html`` draws one tool screen from its pattern, and ``tool_screen_patterns`` lists the patterns.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.tool_screens``. Helpers that
still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module can be
imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import functools
import re
import sys
from html import escape
from typing import Any, Sequence

_ENTRY_NAMES = (
    "_element_id", "_facet_key", "_spec_text", "draft_input", "draft_select", "revision_html", "stat_tiles", "table",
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
    from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import parts as partslib  # #710: page parts live in pswlib/parts.py
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (formslib if hasattr(formslib, name) else sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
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


TOOL_SCREEN_PATTERNS = (
    "kanban", "gantt", "calendar", "timeline", "master-detail", "inline-table",
    "inbox", "wizard", "dashboard", "facets", "bulk", "history",
)


_TOOL_SCREEN_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,39}")


_TOOL_SCREEN_STATUS = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")


_GANTT_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


@_from_entry
def tool_screen_patterns() -> tuple[str, ...]:
    """The twelve named internal-tool screen patterns ``tool_screen_html`` builds from existing parts."""
    return TOOL_SCREEN_PATTERNS


@_from_entry
def _tool_id(value: Any, label: str = "id") -> str:
    if not isinstance(value, str) or not _TOOL_SCREEN_ID.fullmatch(value):
        raise ValueError(f"a tool-screen {label} is 1..40 of A-Za-z0-9_- starting with a letter")
    return value


@_from_entry
def _tool_status(value: Any) -> str:
    if not isinstance(value, str) or not _TOOL_SCREEN_STATUS.fullmatch(value):
        raise ValueError("a column or item status is a lowercase token of up to 32 characters")
    return value


@_from_entry
def _tool_text(value: Any, label: str, *, limit: int = 200, required: bool = True) -> str:
    return _spec_text(value, label, limit=limit, required=required)


@_from_entry
def kanban_html(columns: Sequence[Any], *, id: str | None = None, label: str = "カンバン") -> str:
    """🗂 Columns of status cards (pattern 1). Each column is ``{id, title, items:[{id, title, meta?}]}``.
    Layout only: moving a card is the consumer's. Cards are ``data-ui-item`` with ``data-status`` for ``status_filter``."""
    if not isinstance(columns, (list, tuple)) or not 1 <= len(columns) <= 12:
        raise ValueError("kanban has 1..12 columns")
    seen_cols, seen_items, parts = set(), set(), []
    for col in columns:
        if not isinstance(col, dict) or set(col) - {"id", "title", "items"}:
            raise ValueError("a kanban column is {id, title, items}")
        cid = _tool_status(col.get("id"))
        if cid in seen_cols:
            raise ValueError(f"duplicate kanban column {cid!r}")
        seen_cols.add(cid)
        items = col.get("items", [])
        if not isinstance(items, list) or len(items) > 64:
            raise ValueError("a kanban column has up to 64 items")
        cards = []
        for item in items:
            if not isinstance(item, dict) or set(item) - {"id", "title", "meta"}:
                raise ValueError("a kanban item is {id, title, meta?}")
            iid = _tool_id(item.get("id"), "item id")
            if iid in seen_items:
                raise ValueError(f"duplicate kanban item {iid!r}")
            seen_items.add(iid)
            meta = item.get("meta")
            aside = f'<p class="ui-muted">{escape(_tool_text(meta, "kanban meta", limit=120))}</p>' if meta is not None else ""
            cards.append(f'<article class="ui-card ui-kanban-card" data-ui-item data-status="{cid}" data-ui-row="{escape(iid, quote=True)}">'
                         f'<h3>{escape(_tool_text(item.get("title"), "kanban title", limit=120))}</h3>{aside}</article>')
        title = _tool_text(col.get("title"), "column title", limit=80)
        accessible_name = escape(f"{title} ({len(items)})", quote=True)
        parts.append(f'<section class="ui-kanban-col" data-status="{cid}" aria-label="{accessible_name}">'
                     f'<h3>{escape(title)}'
                     f' <span class="ui-muted">({len(items)})</span></h3><div class="ui-kanban-stack">{"".join(cards)}</div></section>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-kanban" data-ui-tool-screen="kanban"{identity} aria-label="{escape(_tool_text(label, "kanban label"), quote=True)}">'
            + "".join(parts) + "</div>")


@_from_entry
def gantt_html(rows: Sequence[Any], *, start: str, end: str, id: str | None = None, label: str = "ガントチャート",
               ticks: Sequence[str] = ()) -> str:
    """📊 Schedule bars across a date range (pattern 2). Each row is ``{id, title, start, end, status?}`` with ISO dates.

    The chart and each bar use **inclusive calendar days** (``start``/``end`` both count): a same-day bar is one day
    wide, and a bar on the chart's last day ends at the final grid line. Native CSS Grid — not a plotting engine
    (DRAgoWing keeps generic bars/axes). Shifting dependents is the consumer's."""
    if not _GANTT_DAY.fullmatch(start if isinstance(start, str) else "") or not _GANTT_DAY.fullmatch(end if isinstance(end, str) else ""):
        raise ValueError("gantt start and end are YYYY-MM-DD")
    import datetime as dt
    origin, finish = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    if finish < origin:
        raise ValueError("gantt end must be on or after start")
    days = (finish - origin).days + 1
    if days > 366:
        raise ValueError("gantt spans 1..366 inclusive days")
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 64:
        raise ValueError("gantt has 1..64 rows")
    if not isinstance(ticks, (list, tuple)) or len(ticks) > 16 or any(not isinstance(t, str) or not t or len(t) > 20 for t in ticks):
        raise ValueError("gantt ticks are up to 16 short labels")
    marks = ticks or [origin.isoformat(), finish.isoformat()]
    head = "".join(f"<span>{escape(t)}</span>" for t in marks)
    seen, body = set(), []
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "title", "start", "end", "status"}:
            raise ValueError("a gantt row is {id, title, start, end, status?}")
        rid = _tool_id(row.get("id"), "row id")
        if rid in seen:
            raise ValueError(f"duplicate gantt row {rid!r}")
        seen.add(rid)
        a, b = row.get("start"), row.get("end")
        if not isinstance(a, str) or not _GANTT_DAY.fullmatch(a) or not isinstance(b, str) or not _GANTT_DAY.fullmatch(b):
            raise ValueError("a gantt row's start and end are YYYY-MM-DD")
        left, right = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
        if right < left or left < origin or right > finish:
            raise ValueError("a gantt bar must lie inside the chart range")
        first_line = (left - origin).days + 1
        last_line = (right - origin).days + 2
        status = row.get("status")
        mark = f' data-status="{_tool_status(status)}"' if status is not None else ""
        body.append(f'<div class="ui-gantt-row" data-ui-row="{escape(rid, quote=True)}"{mark}>'
                    f'<div class="ui-gantt-label">{escape(_tool_text(row.get("title"), "gantt title", limit=120))}</div>'
                    f'<div class="ui-gantt-track" role="img" aria-label="{escape(a)} – {escape(b)}">'
                    f'<span class="ui-gantt-bar" style="grid-column:{first_line}/{last_line}"></span></div></div>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-gantt" data-ui-tool-screen="gantt"{identity} style="--ui-gantt-days:{days}" aria-label="{escape(_tool_text(label, "gantt label"), quote=True)}">'
            f'<div class="ui-gantt-axis" aria-hidden="true"><span class="ui-gantt-label"></span><div class="ui-gantt-ticks">{head}</div></div>'
            + "".join(body) + "</div>")


@_from_entry
def calendar_month_html(year: int, month: int, events: Sequence[Any] = (), *, id: str | None = None,
                        label: str | None = None, weekdays: Sequence[str] = ("月", "火", "水", "木", "金", "土", "日")) -> str:
    """📅 A month grid with day events (pattern 3). Each event is ``{day, title, id?}`` (day 1..31). Adding schedules is the consumer's."""
    import calendar as cal
    if type(year) is not int or not 1970 <= year <= 2100 or type(month) is not int or not 1 <= month <= 12:
        raise ValueError("calendar needs a year 1970..2100 and month 1..12")
    if not isinstance(weekdays, (list, tuple)) or len(weekdays) != 7 or any(not isinstance(w, str) or not w or len(w) > 8 for w in weekdays):
        raise ValueError("weekdays are seven short labels (Monday first)")
    if not isinstance(events, (list, tuple)) or len(events) > 128:
        raise ValueError("a calendar has up to 128 events")
    by_day: dict[int, list[tuple[str, str]]] = {}
    seen = set()
    last = cal.monthrange(year, month)[1]
    for event in events:
        if not isinstance(event, dict) or set(event) - {"day", "title", "id"}:
            raise ValueError("a calendar event is {day, title, id?}")
        day = event.get("day")
        if type(day) is not int or not 1 <= day <= last:
            raise ValueError(f"a calendar day is 1..{last} for that month")
        eid = event.get("id", f"d{day}-{len(by_day.get(day, ()))}")
        eid = _tool_id(eid if isinstance(eid, str) else str(eid), "event id")
        if eid in seen:
            raise ValueError(f"duplicate calendar event {eid!r}")
        seen.add(eid)
        by_day.setdefault(day, []).append((eid, _tool_text(event.get("title"), "event title", limit=80)))
    title = label if label is not None else f"{year}年{month}月"
    head = "".join(f"<th scope=\"col\">{escape(w)}</th>" for w in weekdays)
    weeks = cal.Calendar(firstweekday=0).monthdayscalendar(year, month)
    rows = []
    for week in weeks:
        cells = []
        for day in week:
            if day == 0:
                cells.append('<td class="ui-cal-empty"></td>')
                continue
            pins = "".join(f'<li data-ui-row="{escape(eid, quote=True)}">{escape(text)}</li>' for eid, text in by_day.get(day, ()))
            pins = f'<ul class="ui-cal-events">{pins}</ul>' if pins else ""
            cells.append(f'<td class="ui-cal-day"><time datetime="{year:04d}-{month:02d}-{day:02d}">{day}</time>{pins}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-calendar" data-ui-tool-screen="calendar"{identity}>'
            f'<h3>{escape(_tool_text(title, "calendar label", limit=80))}</h3>'
            f'<table class="ui-table ui-cal-grid"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


@_from_entry
def activity_timeline_html(entries: Sequence[Any], *, id: str | None = None, label: str = "タイムライン") -> str:
    """📜 Newest-first project events (pattern 4). Each entry is ``{id, when, title, detail?}``. Distinct from the zoned ``timeline_document``."""
    if not isinstance(entries, (list, tuple)) or not 1 <= len(entries) <= 128:
        raise ValueError("a timeline has 1..128 entries")
    seen, items = set(), []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"id", "when", "title", "detail"}:
            raise ValueError("a timeline entry is {id, when, title, detail?}")
        eid = _tool_id(entry.get("id"), "entry id")
        if eid in seen:
            raise ValueError(f"duplicate timeline entry {eid!r}")
        seen.add(eid)
        detail = entry.get("detail")
        body = f'<p>{escape(_tool_text(detail, "timeline detail", limit=400))}</p>' if detail is not None else ""
        items.append(f'<li class="ui-activity-item" data-ui-row="{escape(eid, quote=True)}">'
                     f'<time class="ui-muted">{escape(_tool_text(entry.get("when"), "timeline when", limit=40))}</time>'
                     f'<div><b>{escape(_tool_text(entry.get("title"), "timeline title", limit=120))}</b>{body}</div></li>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<div class="ui-activity" data-ui-tool-screen="timeline"{identity}>'
            f'<h3>{escape(_tool_text(label, "timeline label", limit=80))}</h3>'
            f'<ol class="ui-activity-list">{"".join(items)}</ol></div>')


@_from_entry
def master_detail_html(items: Sequence[Any], *, id: str, selected: str | None = None, list_label: str = "一覧",
                       empty: str = "案件を選ぶと詳細がここに出ます") -> str:
    """◫ List left, details right (pattern 5). Each item is ``{id, title, facts: [[label, value], ...]``, summary?}``.
    Native radios + ``:has()`` CSS (no script): picking a row shows its panel. On a narrow screen the panels stack."""
    key = _element_id(id)
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 64:
        raise ValueError("master-detail has 1..64 items")
    seen, radios, panels, rules = set(), [], [], []
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "title", "summary", "facts"}:
            raise ValueError("a master-detail item is {id, title, summary?, facts?}")
        iid = _tool_id(item.get("id"), "item id")
        if iid in seen:
            raise ValueError(f"duplicate master-detail item {iid!r}")
        seen.add(iid)
        title = _tool_text(item.get("title"), "item title", limit=120)
        summary = item.get("summary")
        facts = item.get("facts", [])
        if not isinstance(facts, list) or len(facts) > 32:
            raise ValueError("facts are up to 32 [label, value] pairs")
        pairs = []
        for fact in facts:
            if not isinstance(fact, (list, tuple)) or len(fact) != 2:
                raise ValueError("a fact is [label, value]")
            pairs.append((_tool_text(fact[0], "fact label", limit=80),
                          _tool_text(str(fact[1]) if isinstance(fact[1], (int, float)) else fact[1], "fact value", limit=400)))
        checked = selected == iid if selected is not None else index == 0
        rid = f"{key}-{iid}"
        radios.append(f'<label class="ui-md-row"><input type="radio" class="ui-md-input" name="{key}" id="{rid}" value="{escape(iid, quote=True)}"'
                      f'{" checked" if checked else ""}>'
                      f'<span class="ui-md-pick"><b>{escape(title)}</b>'
                      + (f'<span class="ui-muted">{escape(_tool_text(summary, "summary", limit=120))}</span>' if summary is not None else "")
                      + "</span></label>")
        fact_html = ('<dl class="ui-facts">' + "".join(f"<dt>{escape(a)}</dt><dd>{escape(b)}</dd>" for a, b in pairs) + "</dl>") if pairs else ""
        panels.append(f'<article class="ui-md-panel" data-ui-md-for="{escape(iid, quote=True)}">'
                      f'<h3>{escape(title)}</h3>{fact_html}</article>')
        rules.append(f'#{key}:has(#{rid}:checked) [data-ui-md-for="{escape(iid, quote=True)}"]{{display:block}}'
                     f'#{key}:has(#{rid}:checked) .ui-md-empty{{display:none}}')
    if selected is not None and selected not in seen:
        raise ValueError("selected must name one of the items")
    style = f'<style data-ui-md="{key}">{" ".join(rules)}</style>' if rules else ""
    return (style + f'<div class="ui-master-detail" data-ui-tool-screen="master-detail" id="{key}">'
            f'<div class="ui-md-list" role="listbox" aria-label="{escape(_tool_text(list_label, "list label"), quote=True)}">{"".join(radios)}</div>'
            f'<div class="ui-md-detail"><p class="ui-md-empty ui-muted">{escape(_tool_text(empty, "empty", limit=120))}</p>'
            + "".join(panels) + "</div></div>")


@_from_entry
def inline_table_html(headers: Sequence[str], rows: Sequence[Sequence[Any]], *, id: str, caption: str | None = None) -> str:
    """🖊 A table whose cells may be draft fields (pattern 6). A cell is text, or ``{draft, label, value?, type?, options?}``
    (``options`` makes a ``draft_select``; otherwise ``draft_input``). Saving remains the consumer's / records.js drafts."""
    if not isinstance(headers, (list, tuple)) or not headers or len(headers) > 16:
        raise ValueError("inline-table has 1..16 headers")
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 64:
        raise ValueError("inline-table has 1..64 rows")
    key = _element_id(id)
    rendered = []
    for r_index, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) != len(headers):
            raise ValueError(f"row {r_index} must have one cell per header")
        cells = []
        for c_index, cell in enumerate(row):
            if isinstance(cell, dict):
                if set(cell) - {"draft", "label", "value", "type", "options"} or "draft" not in cell or "label" not in cell:
                    raise ValueError("an editable cell is {draft, label, value?, type?, options?}")
                draft, label = cell["draft"], cell["label"]
                field_id = f"{key}-r{r_index}c{c_index}"
                if "options" in cell:
                    options = cell["options"]
                    if not isinstance(options, (list, tuple)) or not options:
                        raise ValueError("editable options are a nonempty list of values or (value, label) pairs")
                    pairs = tuple(o if isinstance(o, tuple) else (o, o) for o in options)
                    cells.append(draft_select(pairs, key=str(draft), id=field_id, label=str(label),
                                              selected=None if cell.get("value") is None else str(cell.get("value"))))
                else:
                    cells.append(draft_input(key=str(draft), id=field_id, label=str(label),
                                             value="" if cell.get("value") is None else str(cell.get("value")),
                                             type=str(cell.get("type", "text"))))
            else:
                cells.append("" if cell is None else str(cell))
        rendered.append(cells)
    return (f'<div class="ui-inline-table" data-ui-tool-screen="inline-table">'
            + table(tuple(str(h) for h in headers), rendered, caption=caption, id=key, trusted_html=True) + "</div>")


@_from_entry
def inbox_html(items: Sequence[Any], *, id: str | None = None, label: str = "承認待ち",
               approve_label: str = "承認", reject_label: str = "差戻") -> str:
    """📥 Approval queue with on-the-spot actions (pattern 7). Each item is ``{id, title, meta?, by?}``.
    Buttons carry ``data-ui-inbox-act`` (approve|reject) and ``data-ui-row``; the consumer handles the click."""
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 64:
        raise ValueError("inbox has 1..64 items")
    seen, cards = set(), []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"id", "title", "meta", "by"}:
            raise ValueError("an inbox item is {id, title, meta?, by?}")
        iid = _tool_id(item.get("id"), "item id")
        if iid in seen:
            raise ValueError(f"duplicate inbox item {iid!r}")
        seen.add(iid)
        bits = []
        if item.get("meta") is not None:
            bits.append(escape(_tool_text(item["meta"], "inbox meta", limit=120)))
        if item.get("by") is not None:
            bits.append(escape(_tool_text(item["by"], "inbox by", limit=80)))
        meta = f'<p class="ui-muted">{" · ".join(bits)}</p>' if bits else ""
        cards.append(f'<article class="ui-card ui-inbox-item" data-ui-item data-status="pending" data-ui-row="{escape(iid, quote=True)}">'
                     f'<div class="ui-inbox-body"><h3>{escape(_tool_text(item.get("title"), "inbox title", limit=120))}</h3>{meta}</div>'
                     f'<div class="ui-inbox-acts">'
                     f'<button class="ui-button" type="button" data-ui-inbox-act="approve" data-ui-row="{escape(iid, quote=True)}">'
                     f'{escape(_tool_text(approve_label, "approve label", limit=40))}</button>'
                     f'<button class="ui-button" type="button" data-ui-inbox-act="reject" data-ui-row="{escape(iid, quote=True)}">'
                     f'{escape(_tool_text(reject_label, "reject label", limit=40))}</button></div></article>')
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-inbox" data-ui-tool-screen="inbox"{identity}>'
            f'<h3>{escape(_tool_text(label, "inbox label", limit=80))}</h3>{"".join(cards)}</section>')


@_from_entry
def wizard_html(steps: Sequence[Any], *, id: str, current: int = 0, next_label: str = "次へ") -> str:
    """🧙 Multi-step registration (pattern 8). Each step is ``{title, html}`` (trusted host HTML for the step body).
    Native radios + ``:has()`` show one step; the consumer owns validation and advancing (or a form submit on the last step)."""
    key = _element_id(id)
    if not isinstance(steps, (list, tuple)) or not 2 <= len(steps) <= 8:
        raise ValueError("a wizard has 2..8 steps")
    if type(current) is not int or not 0 <= current < len(steps):
        raise ValueError("current is a step index")
    markers, panels, rules = [], [], []
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) - {"title", "html"} or "html" not in step:
            raise ValueError("a wizard step is {title, html}")
        if not isinstance(step["html"], str):
            raise ValueError("a wizard step's html is trusted host HTML as text")
        title = _tool_text(step.get("title"), "step title", limit=80)
        sid = f"{key}-s{index}"
        markers.append(f'<label class="ui-wizard-mark"><input type="radio" class="ui-wizard-input" name="{key}" id="{sid}" value="{index}"'
                       f'{" checked" if index == current else ""}><span>{index + 1}. {escape(title)}</span></label>')
        foot = "" if index >= len(steps) - 1 else (
            f'<p class="ui-wizard-next"><label class="ui-button" for="{key}-s{index + 1}">{escape(_tool_text(next_label, "next label", limit=40))}</label></p>')
        panels.append(f'<section class="ui-wizard-panel" data-ui-wizard-step="{index}">'
                      f'<h3>{escape(title)}</h3>{step["html"]}{foot}</section>')
        rules.append(f'#{key}:has(#{sid}:checked) [data-ui-wizard-step="{index}"]{{display:block}}')
    style = f'<style data-ui-wizard="{key}">{" ".join(rules)}</style>'
    return (style + f'<div class="ui-wizard" data-ui-tool-screen="wizard" id="{key}">'
            f'<div class="ui-wizard-marks" aria-label="手順">{"".join(markers)}</div>'
            + "".join(panels) + "</div>")


@_from_entry
def dashboard_html(stats: Sequence[Any], *, id: str | None = None, label: str = "ダッシュボード",
                   trusted_html: str = "") -> str:
    """📈 Opening overview (pattern 9): ``stat_tiles`` plus optional trusted host HTML (a table, a figure from DRAgoWing)."""
    if not isinstance(stats, (list, tuple)) or not 1 <= len(stats) <= 12:
        raise ValueError("dashboard has 1..12 stats")
    if not isinstance(trusted_html, str):
        raise ValueError("dashboard trusted_html is host HTML as text")
    tiles = []
    for item in stats:
        if not isinstance(item, (list, tuple)) or len(item) not in (2, 3):
            raise ValueError("a dashboard stat is (label, value) or (label, value, hint)")
        tiles.append(tuple(item))
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-dashboard" data-ui-tool-screen="dashboard"{identity}>'
            f'<h3>{escape(_tool_text(label, "dashboard label", limit=80))}</h3>'
            + stat_tiles(tuple(tiles)) + trusted_html + "</section>")


@_from_entry
def facet_checks(target_id: str, key: str, options: Sequence[Any], *, id: str, label: str) -> str:
    """🏷️ Checkbox facets with counts (pattern 10 companion). Each option is ``value``, ``(value, label)`` or
    ``(value, label, count)``. Same ``key`` ORs together in records.js; unchecked means no limit on that option."""
    _facet_key(key)
    if not isinstance(options, (list, tuple)) or not 1 <= len(options) <= 32:
        raise ValueError("facet checks have 1..32 options")
    boxes, seen = [], set()
    base = _element_id(id)
    for index, option in enumerate(options):
        count = None
        if isinstance(option, tuple) and len(option) == 3:
            value, text, count = option
            if type(count) is not int or count < 0:
                raise ValueError("a facet count is an integer of 0 or more")
        elif isinstance(option, tuple) and len(option) == 2:
            value, text = option
        elif isinstance(option, str):
            value = text = option
        else:
            raise ValueError("a facet option is value, (value, label) or (value, label, count)")
        if not isinstance(value, str) or not value or "|" in value or value in seen:
            raise ValueError("facet values are unique nonempty text without |")
        seen.add(value)
        oid = f"{base}-{index}"
        said = escape(str(text)) + (f' <span class="ui-muted">({count})</span>' if count is not None else "")
        boxes.append(f'<label class="ui-check"><input type="checkbox" id="{oid}" data-ui-filter-facet="#{_element_id(target_id)}" '
                     f'data-ui-facet="{key}" value="{escape(value, quote=True)}" data-ui-facet-off=""> {said}</label>')
    return (f'<fieldset class="ui-facet-checks" data-ui-tool-screen="facets"><legend>{escape(_tool_text(label, "facet label", limit=80))}</legend>'
            + "".join(boxes) + "</fieldset>")


@_from_entry
def bulk_html(headers: Sequence[str], rows: Sequence[Any], *, id: str, action_label: str = "担当を変更",
              selected_label: str = "件選択", caption: str | None = None) -> str:
    """☑️ Multi-select rows with a bulk action bar (pattern 11). Each row is ``{id, cells: [...]}``.
    The bar appears via CSS ``:has(:checked)`` when any row is checked; the consumer owns the action."""
    if not isinstance(headers, (list, tuple)) or not headers or len(headers) > 16:
        raise ValueError("bulk has 1..16 headers")
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 64:
        raise ValueError("bulk has 1..64 rows")
    key = _element_id(id)
    body, order, seen = [], [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "cells"} or "cells" not in row:
            raise ValueError("a bulk row is {id, cells}")
        rid = _tool_id(row.get("id"), "row id")
        if rid in seen:
            raise ValueError(f"duplicate bulk row {rid!r}")
        seen.add(rid)
        order.append(rid)
        cells = row["cells"]
        if not isinstance(cells, (list, tuple)) or len(cells) != len(headers):
            raise ValueError("each bulk row needs one cell per header")
        check = (f'<input class="ui-bulk-check" type="checkbox" id="{key}-{rid}" name="{key}" value="{escape(rid, quote=True)}" '
                 f'data-ui-row="{escape(rid, quote=True)}" aria-label="選択">')
        body.append([check, *[escape("" if c is None else str(c)) for c in cells]])
    table_html_body = table(("選択", *[str(h) for h in headers]), body, caption=caption, id=f"{key}-table",
                            trusted_html=True, row_ids=tuple(order))
    return (f'<div class="ui-bulk" data-ui-tool-screen="bulk" id="{key}">{table_html_body}'
            f'<div class="ui-bulk-bar" role="status">'
            f'<span class="ui-bulk-count"><span class="ui-bulk-n" aria-hidden="true"></span>'
            f'{escape(_tool_text(selected_label, "selected label", limit=40))}</span>'
            f'<button class="ui-button" type="button" data-ui-bulk-act="{escape(_tool_text(action_label, "action label", limit=40), quote=True)}">'
            f'{escape(_tool_text(action_label, "action label", limit=40))}</button></div></div>')


@_from_entry
def history_html(entries: Sequence[Any], *, id: str | None = None, label: str = "変更履歴") -> str:
    """🕑 Who changed what, with before → after (pattern 12). Each entry is
    ``{id, when, who, field, old, new}`` and reuses ``revision_html`` for the values."""
    if not isinstance(entries, (list, tuple)) or not 1 <= len(entries) <= 128:
        raise ValueError("history has 1..128 entries")
    seen, items = set(), []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - {"id", "when", "who", "field", "old", "new"}:
            raise ValueError("a history entry is {id, when, who, field, old, new}")
        eid = _tool_id(entry.get("id"), "entry id")
        if eid in seen:
            raise ValueError(f"duplicate history entry {eid!r}")
        seen.add(eid)
        items.append(f'<li class="ui-history-item" data-ui-row="{escape(eid, quote=True)}">'
                     f'<header><time class="ui-muted">{escape(_tool_text(entry.get("when"), "when", limit=40))}</time>'
                     f' <span>{escape(_tool_text(entry.get("who"), "who", limit=80))}</span></header>'
                     f'<p><b>{escape(_tool_text(entry.get("field"), "field", limit=80))}</b> '
                     + revision_html(str(entry.get("old", "")), str(entry.get("new", ""))) + "</p></li>")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return (f'<section class="ui-history" data-ui-tool-screen="history"{identity}>'
            f'<h3>{escape(_tool_text(label, "history label", limit=80))}</h3>'
            f'<ol class="ui-history-list">{"".join(items)}</ol></section>')


_TOOL_SCREEN_BUILDERS = {
    "kanban": lambda spec: kanban_html(spec["columns"], id=spec.get("id"), label=spec.get("label", "カンバン")),
    "gantt": lambda spec: gantt_html(spec["rows"], start=spec["start"], end=spec["end"], id=spec.get("id"),
                                     label=spec.get("label", "ガントチャート"), ticks=spec.get("ticks", ())),
    "calendar": lambda spec: calendar_month_html(spec["year"], spec["month"], spec.get("events", ()), id=spec.get("id"),
                                                 label=spec.get("label"), weekdays=spec.get("weekdays", ("月", "火", "水", "木", "金", "土", "日"))),
    "timeline": lambda spec: activity_timeline_html(spec["entries"], id=spec.get("id"), label=spec.get("label", "タイムライン")),
    "master-detail": lambda spec: master_detail_html(spec["items"], id=spec["id"], selected=spec.get("selected"),
                                                     list_label=spec.get("list_label", "一覧"), empty=spec.get("empty", "案件を選ぶと詳細がここに出ます")),
    "inline-table": lambda spec: inline_table_html(spec["headers"], spec["rows"], id=spec["id"], caption=spec.get("caption")),
    "inbox": lambda spec: inbox_html(spec["items"], id=spec.get("id"), label=spec.get("label", "承認待ち"),
                                     approve_label=spec.get("approve_label", "承認"), reject_label=spec.get("reject_label", "差戻")),
    "wizard": lambda spec: wizard_html(spec["steps"], id=spec["id"], current=spec.get("current", 0),
                                       next_label=spec.get("next_label", "次へ")),
    "dashboard": lambda spec: dashboard_html(spec["stats"], id=spec.get("id"), label=spec.get("label", "ダッシュボード"),
                                             trusted_html=spec.get("html", "")),
    "facets": lambda spec: (facet_checks(spec["target"], spec["key"], spec["options"], id=spec["id"], label=spec["label"])
                            + (spec["list_html"] if isinstance(spec.get("list_html"), str) else "")),
    "bulk": lambda spec: bulk_html(spec["headers"], spec["rows"], id=spec["id"], action_label=spec.get("action_label", "担当を変更"),
                                   selected_label=spec.get("selected_label", "件選択"), caption=spec.get("caption")),
    "history": lambda spec: history_html(spec["entries"], id=spec.get("id"), label=spec.get("label", "変更履歴")),
}


@_from_entry
def tool_screen_html(pattern: str, spec: Any = None, **fields: Any) -> str:
    """Build one of ``TOOL_SCREEN_PATTERNS`` from a dict (or keyword fields). Prefer the named helpers when the
    pattern is known at call time; this entry is for page blocks and ``--example tool-screens``."""
    if pattern not in TOOL_SCREEN_PATTERNS:
        raise ValueError(f"unknown tool-screen pattern {pattern!r}; one of {', '.join(TOOL_SCREEN_PATTERNS)}")
    data = {} if spec is None else dict(spec)
    if fields:
        data.update(fields)
    if not isinstance(data, dict):
        raise ValueError("a tool-screen spec is an object")
    return _TOOL_SCREEN_BUILDERS[pattern](data)
