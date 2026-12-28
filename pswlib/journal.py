"""Journal: entries a person records in the page, split out of pysaiyanweboo.py (Phase 4 of #711).

``journal_spec`` checks a ``journal`` block (a pswb-page/1 block), ``journal_entry`` checks one entry the way journal.js ``checkEntry``
does, and ``journal_html`` draws the form, the bar, the pair table and the list. ``pysaiyanweboo`` does not re-export these names: callers
import them from ``pswlib.journal``. The shared helpers stay in pysaiyanweboo; ``journal.css`` and ``journal.js`` stay in pysaiyanweboo's
stylesheets and browser modules, so a page with a journal block still gets them from ``page_document`` and ``component_parts("journal")``.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from html import escape
from typing import Any
from urllib.parse import urlsplit

from pysaiyanweboo import STEP_STATUSES
from pswlib.shared import _SLUG40, _spec_text, script_json

# --- 🧾 Journal: entries a person records in the page — a form of typed fields kept in this browser, beside the page's own entries — with a facet,
# search and order, ratios of two counts, a pair table, ✏️ 🗑️ and ↓↑ JSON. A pswb-page/1 block; journal.js checkEntry agrees with journal_entry.

def _journal_units(text: str) -> int:
    """Length as JavaScript counts it (UTF-16 code units), so both sides stop at the same character."""
    return len(text.encode("utf-16-le")) // 2


def _journal_name(value: Any, what: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", value):
        raise ValueError(f"{what} is 1..40 of A-Z, a-z, 0-9 and _, a letter first")
    return value


def _journal_validate_field(f: Any) -> dict[str, Any]:
    if not isinstance(f, dict) or f.keys() - {"name", "label", "kind", "options", "required", "facet", "wide", "when"}:
        raise ValueError("a journal field has name, label, kind and optional options, required, facet, wide, when")
    kind = f.get("kind")
    if kind not in ("text", "note", "choice", "state", "datetime", "count", "link"):
        raise ValueError("a journal field's kind is text, note, choice, state, datetime, count or link")
    options = f.get("options")
    if kind == "choice":
        if (not isinstance(options, list) or not 1 <= len(options) <= 50 or len(set(map(str, options))) != len(options)
                or any(not isinstance(o, str) for o in options)):
            raise ValueError("a choice lists 1..50 distinct options")
        options = [_spec_text(o, "journal option", limit=100, required=True) for o in options]
    elif options is not None:
        raise ValueError("only a choice has options")
    flags = {k: f.get(k, False) for k in ("required", "facet", "wide")}
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("required, facet and wide are true or false")
    if flags["facet"] and kind not in ("choice", "state"):
        raise ValueError("the facet is a choice or a state")
    return {"name": _journal_name(f.get("name"), "a journal field name"),
            "label": _spec_text(f.get("label"), "journal label", limit=100, required=True),
            "kind": kind, "options": options or [], **flags, "when": f.get("when")}


def _journal_validate_pairs(pairs: Any, names: dict[str, dict[str, Any]], ratios: list[dict[str, Any]]) -> dict[str, Any] | None:
    if pairs is None:
        return None
    if (not isinstance(pairs, dict) or pairs.keys() != {"by", "split", "columns", "ratio"} or not isinstance(pairs["by"], list)
            or not 1 <= len(pairs["by"]) <= 12 or any(b not in names or names[b]["kind"] == "note" for b in pairs["by"])
            or pairs["split"] not in names or names[pairs["split"]]["kind"] != "choice" or pairs["split"] in pairs["by"]
            or not isinstance(pairs["columns"], list) or len(pairs["columns"]) != 2 or len(set(pairs["columns"])) != 2
            or any(c not in names[pairs["split"]]["options"] for c in pairs["columns"]) or pairs["ratio"] not in [r["label"] for r in ratios]):
        raise ValueError("pairs is {by: fields, split: a choice, columns: two of its options, ratio: a ratio's label}")
    return {"by": list(pairs["by"]), "split": pairs["split"], "columns": list(pairs["columns"]), "ratio": pairs["ratio"]}


def journal_spec(block: Any) -> dict[str, Any]:
    """🧾 A ``journal`` block checked and filled in. ``id`` (1..40 of a-z, 0-9, -): the browser keeps the entries under ``ui-journal:ID``.
    ``fields``: 1..40 ``{name, label, kind, options?, required?, facet?, wide?, when?}``; ``kind`` is ``text``, ``note`` (long text),
    ``choice`` (one of ``options``), ``state`` (📍 the five work states), ``datetime`` (YYYY-MM-DDTHH:MM), ``count`` (a whole number ≥ 0)
    or ``link`` (http/https). The first ``datetime`` orders the entries and the first ``text`` titles them; ``facet`` marks the one choice
    (or state) the list filters by; ``when`` ``{field, value}`` allows a value only while that choice has that value.
    ``ratios``: up to 8 ``{label, of, per}`` counts, ``of`` ≤ ``per``, shown as ``of/per (xx.xx%)``. ``pairs`` ``{by, split, columns,
    ratio}``: entries that share every ``by`` value, the latest of each of the two ``columns`` of the ``split`` choice side by side, as that
    ratio. ``entries``: up to 500 of the page's own (📌 read-only), checked like typed ones. ``file``: the ↓ JSON name; ``title``: a heading."""
    if not isinstance(block, dict) or block.keys() - {"type", "id", "title", "fields", "ratios", "pairs", "entries", "file"}:
        raise ValueError("journal has id, fields and optional title, ratios, pairs, entries, file")
    jid = block.get("id")
    if not isinstance(jid, str) or not _SLUG40.fullmatch(jid):
        raise ValueError("journal id is 1..40 of a-z, 0-9 and -")
    raw = block.get("fields")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 40:
        raise ValueError("journal fields lists 1..40 fields")
    fields = [_journal_validate_field(f) for f in raw]
    names = {f["name"]: f for f in fields}
    if len(names) != len(fields) or "id" in names:
        raise ValueError("journal field names are distinct and not id")
    if sum(f["facet"] for f in fields) > 1:
        raise ValueError("a journal has at most one facet")
    date = next((f["name"] for f in fields if f["kind"] == "datetime"), None)
    title = next((f["name"] for f in fields if f["kind"] == "text"), None)
    if not date or not title:
        raise ValueError("a journal needs a datetime field (its order) and a text field (its titles)")
    for f in fields:
        when = f["when"]
        if when is not None:
            if (not isinstance(when, dict) or when.keys() != {"field", "value"} or when["field"] not in names
                    or names[when["field"]]["kind"] != "choice" or when["value"] not in names[when["field"]]["options"]):
                raise ValueError("when is {field, value}: a choice and one of its options")
    counts = {n for n, f in names.items() if f["kind"] == "count"}
    ratios = block.get("ratios", [])
    if not isinstance(ratios, list) or len(ratios) > 8 or any(not isinstance(r, dict) or r.keys() != {"label", "of", "per"}
                                                              or r["of"] not in counts or r["per"] not in counts or r["of"] == r["per"] for r in ratios):
        raise ValueError("ratios lists up to 8 {label, of, per} of two count fields")
    ratios = [{"label": _spec_text(r["label"], "ratio label", limit=100, required=True), "of": r["of"], "per": r["per"]} for r in ratios]
    pairs = _journal_validate_pairs(block.get("pairs"), names, ratios)
    spec = {"id": jid, "title": _spec_text(block["title"], "journal title", limit=200, required=True) if "title" in block else "",
            "fields": fields, "ratios": ratios, "pairs": pairs, "date": date, "titleField": title,
            "file": block.get("file", f"{jid}-journal.json"), "entries": []}
    if not isinstance(spec["file"], str) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.json", spec["file"]):
        raise ValueError("file is a plain .json name")
    entries = block.get("entries", [])
    if not isinstance(entries, list) or len(entries) > 500:
        raise ValueError("entries lists up to 500 of the page's own")
    spec["entries"] = [journal_entry(spec, e) for e in entries]
    if len({e["id"] for e in spec["entries"]}) != len(spec["entries"]):
        raise ValueError("🆔 重複")
    return spec


def _journal_validate_entry_value(field: dict[str, Any], value: str, states: Sequence[str]) -> str:
    kind = field["kind"]
    if kind in ("text", "note") and _journal_units(value) > (1000 if kind == "text" else 8000):
        return "長すぎる"
    if kind == "choice" and value not in field["options"]:
        return "選択肢にない"
    if kind == "state" and value not in states:
        return "状態が不正"
    if kind == "datetime":
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", value)
        try:
            ok = bool(m) and 1900 <= int(m[1]) and datetime(*map(int, m.groups())) is not None
        except ValueError:
            ok = False
        return "" if ok else "日時は YYYY-MM-DDTHH:MM"
    if kind == "count" and not (re.fullmatch(r"[0-9]+", value) and int(value) <= 2 ** 53 - 1):
        return "0以上の整数"
    if kind == "link":
        try:
            host = urlsplit(value).hostname
        except ValueError:
            host = None
        if not re.match(r"https?://", value, re.IGNORECASE) or re.search(r"\s", value) or _journal_units(value) > 2000 or not host:
            return "http(s) の URL"
    return ""


def journal_entry(spec: dict[str, Any], entry: Any) -> dict[str, str]:
    """🧾 One entry as the journal keeps it (``id`` first, every field a string; an empty state is ``todo``), or ValueError with the
    message the page shows. ``spec`` is ``journal_spec``'s; journal.js ``checkEntry`` gives the same result for the same entry."""
    if not isinstance(entry, dict):
        raise ValueError("🧾 記録はオブジェクト")
    eid = entry.get("id")
    if not isinstance(eid, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", eid):
        raise ValueError("🆔 記録IDが不正")
    out = {"id": eid}
    states = [token for token, _ in STEP_STATUSES]
    for f in spec["fields"]:
        value = entry.get(f["name"])
        value = "" if value is None else str(value) if type(value) is int else value
        if not isinstance(value, str):
            raise ValueError(f"{f['label']}：文字で指定")
        if f["kind"] == "state" and value == "":
            value = "todo"
        if f["required"] and not value.strip():
            raise ValueError(f"{f['label']}：必須")
        if value:
            bad = _journal_validate_entry_value(f, value, states)
            if bad:
                raise ValueError(f"{f['label']}：{bad}")
        out[f["name"]] = value
    labels = {f["name"]: f["label"] for f in spec["fields"]}
    for f in spec["fields"]:
        when = f["when"]
        if when and out[f["name"]] and out[when["field"]] != when["value"]:
            raise ValueError(f"{f['label']}：{labels[when['field']]}が「{when['value']}」のときだけ")
    for r in spec["ratios"]:
        a, b = out[r["of"]], out[r["per"]]
        if a and (not b or int(a) > int(b)):
            raise ValueError(f"{r['label']}：{labels[r['of']]} ≤ {labels[r['per']]}")
    return out


def journal_html(block: Any) -> str:
    """🧾 A journal (``journal_spec``): the form of its fields, the 🏷️ 🔎 ↕️ bar with ↓↑ JSON, the pair table and the list journal.js fills from the
    page's own entries and the ones kept in this browser. Everything is escaped; without JS it is the form and the page's data."""
    spec = journal_spec(block)
    words = dict(STEP_STATUSES)
    inputs = []
    for f in spec["fields"]:
        name, kind, req = escape(f["name"], quote=True), f["kind"], " required" if f["required"] else ""
        if kind in ("choice", "state"):
            options = f["options"] if kind == "choice" else [token for token, _ in STEP_STATUSES]
            blank = "" if f["required"] or kind == "state" else '<option value=""></option>'
            control = (f'<select class="ui-input" name="{name}"{req}>{blank}'
                       + "".join(f'<option value="{escape(o, quote=True)}">{escape(words.get(o, o) if kind == "state" else o)}</option>' for o in options) + "</select>")
        elif kind == "note":
            control = f'<textarea class="ui-input" name="{name}" maxlength="8000"{req}></textarea>'
        else:
            kind_attrs = {"datetime": 'type="datetime-local"', "count": 'type="number" min="0" step="1" inputmode="numeric"',
                          "link": 'type="url" placeholder="https://"', "text": 'type="text" maxlength="1000"'}[kind]
            control = f'<input class="ui-input" name="{name}" {kind_attrs}{req}>'
        wide = ' class="ui-journal-wide"' if f["wide"] or kind == "note" else ""
        inputs.append(f'<label{wide}><span>{escape(f["label"])}</span>{control}</label>')
    facet = next((f for f in spec["fields"] if f["facet"]), None)
    bar = ""
    if facet:
        options = facet["options"] if facet["kind"] == "choice" else [token for token, _ in STEP_STATUSES]
        bar += (f'<label>{escape(facet["label"])} <select class="ui-input" data-ui-journal-facet><option value="">すべて</option>'
                + "".join(f'<option value="{escape(o, quote=True)}">{escape(words.get(o, o) if facet["kind"] == "state" else o)}</option>' for o in options) + "</select></label>")
    bar += ('<input class="ui-input" type="search" data-ui-journal-search placeholder="🔎" aria-label="🔎">'
            '<select class="ui-input" data-ui-journal-order aria-label="↕️"><option value="desc">⬇️ 新しい順</option><option value="asc">⬆️ 古い順</option></select>'
            '<button class="ui-button" type="button" data-ui-journal-export>↓ JSON</button>'
            '<label class="ui-button">↑ JSON<input type="file" accept="application/json,.json" data-ui-journal-import hidden></label>'
            '<output data-ui-journal-count></output>')
    data = script_json(spec)
    return (f'<section class="ui-journal" data-ui-journal="{spec["id"]}">' + (f'<h2>{escape(spec["title"])}</h2>' if spec["title"] else "")
            + f'<script type="application/json" data-ui-journal-data>{data}</script>'
            + '<form class="ui-journal-form" data-ui-journal-form>' + "".join(inputs)
            + '<div class="ui-journal-wide ui-shell-controls"><button class="ui-button" type="submit" data-ui-journal-save>➕ 記録</button>'
              '<button class="ui-button" type="button" data-ui-journal-cancel hidden>↩️ やめる</button></div></form>'
            + f'<div class="ui-shell-controls">{bar}</div><p class="ui-muted" role="status" data-ui-journal-status></p>'
            + ('<div data-ui-journal-pairs></div>' if spec["pairs"] else "") + '<ol class="ui-journal-list" data-ui-journal-list></ol></section>')
