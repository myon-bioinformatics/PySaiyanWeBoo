"""Workshop figures from TOON-like structured data, composed from existing PSWB parts.

Responsibility (RFP): a workshop page (Airy transmittance, Lennard-Jones + Coulomb,
abnormal/normal comparison, BTK flow, dashboard, ancestor graph, Pythagorean scatter)
arrives as plain structured data -- the same vocabulary ascii_artist's ui-mock parts
use (``series[{label, points, note}]``, ``threshold``, ``diagonal``, ``marks``,
formula ``items``, flow ``mark``/``note``, table ``foot``, code ``lines``,
box ``items[{label, width, height, note, tone}]``) -- and this module only
assembles it into HTML from parts PSWB already owns: ``pswlib.parts.table_html`` /
``table`` (numeric columns, foot row), ``pswlib.parts.code_block`` (code lines),
``pswlib.tool_screens.dashboard_html``
(dashboard cards), Ironmate's ``formula_line`` (held in vendor/ironlib) and a small
flow-box list. Chart geometry is not drawn here (plotting engines are DRAgoWing's,
see AGENTS.md): pass ``chart_html`` -- a callable taking the validated chart spec
and returning trusted HTML, e.g. an adapter over DRAgoWing -- or the chart falls
back to its legend plus a numeric data table, so no value is ever hidden behind a
drawing. Values are drawn as given; nothing is fitted, judged or recomputed.
"""

from __future__ import annotations

from html import escape
from typing import Any, Callable, Sequence

from pswlib.shared import _element_id, _finite_number, _finite_number_text, _spec_text

__all__ = [
    "WORKSHOP_FIGURE_KINDS",
    "workshop_figure_html",
    "workshop_figure_validate",
    "workshop_figures_html",
]

WORKSHOP_FIGURE_KINDS = ("chart", "table", "formula", "flow", "dashboard", "code", "box")

_CHART_LOOKS = ("line", "scatter")
_FLOW_MARKS = ("✓", "×")
# ascii_artist ui-mock tone vocabulary (its _BOARD_SOLID keys), same colours.
_TONES = {"neutral": "#617083", "accent": "#9165c4", "info": "#318ca8",
          "success": "#27865e", "warning": "#b87c2d", "danger": "#c44747"}

# Scoped to the figure classes below; included once per rendered figure that needs
# it (the wizard in tool_screens does the same), so a fragment works on its own.
_STYLE = (
    "<style data-ui-workshop-figure>"
    ".ui-workshop-flow{display:flex;flex-wrap:wrap;align-items:stretch;gap:.5rem;list-style:none;margin:0;padding:0}"
    ".ui-workshop-flow>li{display:flex;align-items:center;gap:.5rem}"
    ".ui-workshop-box{border:1px solid var(--ui-border,#888);border-radius:.5rem;padding:.5rem .75rem}"
    ".ui-workshop-box small{display:block}"
    ".ui-workshop-foot{font-weight:700}"
    ".ui-workshop-legend{margin:.25rem 0;padding-left:1.25rem}"
    ".ui-workshop-boxes{display:flex;flex-direction:column;gap:.45rem;list-style:none;margin:0;padding:0}"
    ".ui-workshop-boxes i{display:block;min-width:2px;border:2px solid var(--ui-workshop-tone,#617083);"
    "border-radius:.25rem;background:color-mix(in srgb,var(--ui-workshop-tone,#617083) 18%,transparent)}"
    "@supports (color:alpha(from red / 50%)){.ui-workshop-boxes i{background:alpha(from var(--ui-workshop-tone,#617083) / 18%)}}"
    ".ui-workshop-boxes i[data-empty]{border-style:dashed;background:transparent}"
    "</style>"
)


def _tone(spec: dict[str, Any]) -> str:
    tone = spec.get("tone", "neutral")
    if not isinstance(tone, str) or tone not in _TONES:
        raise ValueError(f"a workshop tone is one of {', '.join(_TONES)}")
    return tone


def _fields(spec: Any, allowed: set[str], kind: str) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec) - allowed or spec.get("kind") != kind:
        raise ValueError(f"a workshop {kind} is {{kind: {kind!r}, {', '.join(sorted(allowed - {'kind'}))}}}")
    return spec


def _text(spec: dict[str, Any], name: str, *, limit: int = 200, required: bool = False) -> str:
    if name not in spec:
        if required:
            raise ValueError(f"a workshop figure needs {name}")
        return ""
    return _spec_text(spec[name], name, limit=limit, required=required)


def _number(value: Any, label: str) -> float:
    if not _finite_number(value):
        raise ValueError(f"{label} is a finite number")
    return value


def _point(value: Any, label: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label} is an [x, y] pair of finite numbers")
    return [_number(value[0], f"{label} x"), _number(value[1], f"{label} y")]


def _validate_chart(spec: Any) -> dict[str, Any]:
    spec = _fields(spec, {"kind", "title", "look", "x_label", "y_label", "series",
                          "threshold", "diagonal", "marks", "note"}, "chart")
    look = spec.get("look", "line")
    if look not in _CHART_LOOKS:
        raise ValueError("a chart look is line or scatter")
    series = spec.get("series")
    if not isinstance(series, list) or not 1 <= len(series) <= 8:
        raise ValueError("a chart has 1..8 series")
    checked = []
    for item in series:
        if not isinstance(item, dict) or set(item) - {"label", "points", "note"}:
            raise ValueError("a chart series is {label, points, note}")
        points = item.get("points")
        if not isinstance(points, list) or not 1 <= len(points) <= 200:
            raise ValueError("a chart series has 1..200 points")
        checked.append({"label": _text(item, "label", limit=80, required=True),
                        "points": [_point(p, "a chart point") for p in points],
                        "note": _text(item, "note")})
    threshold = spec.get("threshold")
    if threshold is not None:
        if not isinstance(threshold, dict) or set(threshold) - {"value", "label"} or "value" not in threshold:
            raise ValueError("a chart threshold is {value, label} (the half-value line)")
        threshold = {"value": _number(threshold["value"], "a chart threshold value"),
                     "label": _text(threshold, "label", limit=80)}
    diagonal = spec.get("diagonal", False)
    if not isinstance(diagonal, bool):
        raise ValueError("a chart diagonal is true or false")
    marks = spec.get("marks", [])
    if not isinstance(marks, list) or len(marks) > 32:
        raise ValueError("a chart has up to 32 marks")
    checked_marks = []
    for mark in marks:
        if not isinstance(mark, dict) or set(mark) - {"x", "y", "label"} or not {"x", "y"} <= set(mark):
            raise ValueError("a chart mark is {x, y, label}")
        checked_marks.append({"x": _number(mark["x"], "a chart mark x"),
                              "y": _number(mark["y"], "a chart mark y"),
                              "label": _text(mark, "label", limit=80)})
    return {"kind": "chart", "title": _text(spec, "title", limit=120), "look": look,
            "x_label": _text(spec, "x_label", limit=80) or "x",
            "y_label": _text(spec, "y_label", limit=80) or "y",
            "series": checked, "threshold": threshold, "diagonal": diagonal,
            "marks": checked_marks, "note": _text(spec, "note")}


def _validate_table(spec: Any) -> dict[str, Any]:
    from pswlib.parts import table_validate

    spec = _fields(spec, {"kind", "title", "columns", "rows", "caption", "foot",
                          "row_headers", "missing", "note"}, "table")
    base = table_validate({k: spec[k] for k in ("columns", "rows", "caption", "row_headers", "missing", "foot")
                           if k in spec})
    return {"kind": "table", "title": _text(spec, "title", limit=120), **base,
            "foot": base.get("foot"), "note": _text(spec, "note")}


def _validate_formula(spec: Any) -> dict[str, Any]:
    spec = _fields(spec, {"kind", "title", "formula", "items", "note"}, "formula")
    items = spec.get("items", [])
    if not isinstance(items, list) or len(items) > 32:
        raise ValueError("a formula has up to 32 symbol definitions")
    checked = []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"label", "value"} or "label" not in item:
            raise ValueError("a formula item is {label, value}")
        value = item.get("value", "")
        if not (_finite_number(value) or isinstance(value, str) and len(value) <= 200):
            raise ValueError("a formula item value is text or a finite number")
        checked.append({"label": _text(item, "label", limit=80, required=True), "value": value})
    return {"kind": "formula", "title": _text(spec, "title", limit=120),
            "formula": _text(spec, "formula", limit=500, required=True),
            "items": checked, "note": _text(spec, "note")}


def _validate_flow(spec: Any) -> dict[str, Any]:
    spec = _fields(spec, {"kind", "title", "steps", "note"}, "flow")
    steps = spec.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 16:
        raise ValueError("a flow has 1..16 steps")
    checked = []
    for step in steps:
        if not isinstance(step, dict) or set(step) - {"label", "note", "mark"}:
            raise ValueError("a flow step is {label, note, mark}")
        mark = step.get("mark")
        if mark is not None and mark not in _FLOW_MARKS:
            raise ValueError("a flow mark is ✓ or ×")
        checked.append({"label": _text(step, "label", limit=120, required=True),
                        "note": _text(step, "note"), "mark": mark})
    return {"kind": "flow", "title": _text(spec, "title", limit=120),
            "steps": checked, "note": _text(spec, "note")}


def _validate_dashboard(spec: Any) -> dict[str, Any]:
    spec = _fields(spec, {"kind", "title", "stats", "note"}, "dashboard")
    stats = spec.get("stats")
    if not isinstance(stats, list) or not 1 <= len(stats) <= 12:
        raise ValueError("a dashboard has 1..12 stats")
    checked = []
    for item in stats:
        if isinstance(item, dict):
            if set(item) - {"label", "value", "hint"} or not {"label", "value"} <= set(item):
                raise ValueError("a dashboard stat is {label, value, hint}")
            label, value, hint = _text(item, "label", limit=80, required=True), item["value"], _text(item, "hint")
        elif isinstance(item, (list, tuple)) and len(item) in (2, 3):
            label = _spec_text(item[0], "a dashboard stat label", limit=80, required=True)
            value, hint = item[1], item[2] if len(item) == 3 else ""
            if not isinstance(hint, str) or len(hint) > 200:
                raise ValueError("a dashboard stat hint is text")
        else:
            raise ValueError("a dashboard stat is {label, value, hint} or [label, value, hint]")
        if not (_finite_number(value) or isinstance(value, str) and len(value) <= 80):
            raise ValueError("a dashboard stat value is text or a finite number")
        checked.append({"label": label, "value": value, "hint": hint})
    return {"kind": "dashboard", "title": _text(spec, "title", limit=120),
            "stats": checked, "note": _text(spec, "note")}


def _validate_code(spec: Any) -> dict[str, Any]:
    # ascii_artist ui-mock code: lines 1..8, each at most 72 characters, text/tone.
    spec = _fields(spec, {"kind", "title", "text", "lines", "tone", "note"}, "code")
    lines = spec.get("lines")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 8 or any(
            not isinstance(line, str) or not line or len(line) > 72 for line in lines):
        raise ValueError("a code figure has 1..8 lines of at most 72 characters")
    return {"kind": "code", "title": _text(spec, "title", limit=120),
            "text": _text(spec, "text", limit=120),
            "lines": [_spec_text(line, "a code line", limit=72, required=True) for line in lines],
            "tone": _tone(spec), "note": _text(spec, "note")}


def _validate_box(spec: Any) -> dict[str, Any]:
    # ascii_artist ui-mock box: items 1..4 of {label, width, height, note, tone};
    # a zero side is the empty scroll port (160x0), both zero is refused.
    spec = _fields(spec, {"kind", "title", "text", "items", "note"}, "box")
    items = spec.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 4:
        raise ValueError("a box figure has 1..4 items")
    checked = []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"label", "width", "height", "note", "tone"} \
                or not {"label", "width", "height"} <= set(item):
            raise ValueError("a box item is {label, width, height, note, tone}")
        width = _number(item["width"], "a box width")
        height = _number(item["height"], "a box height")
        if not 0 <= width <= 1e6 or not 0 <= height <= 1e6 or not width + height:
            raise ValueError("a box width and height are 0..1e6 and not both 0")
        checked.append({"label": _text(item, "label", limit=120, required=True),
                        "width": width, "height": height,
                        "note": _text(item, "note"), "tone": _tone(item)})
    return {"kind": "box", "title": _text(spec, "title", limit=120),
            "text": _text(spec, "text", limit=120), "items": checked,
            "note": _text(spec, "note")}


_VALIDATORS = {"chart": _validate_chart, "table": _validate_table, "formula": _validate_formula,
               "flow": _validate_flow, "dashboard": _validate_dashboard,
               "code": _validate_code, "box": _validate_box}


def workshop_figure_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of one workshop figure: ``kind`` is chart, table, formula, flow,
    dashboard, code or box, with the fields each kind documents in ``workshop_figure_html``.
    Unknown fields, non-finite numbers and oversized lists are refused; the input
    is not mutated."""
    if not isinstance(spec, dict) or not isinstance(spec.get("kind"), str) or spec["kind"] not in _VALIDATORS:
        raise ValueError(f"a workshop figure kind is one of {', '.join(WORKSHOP_FIGURE_KINDS)}")
    return _VALIDATORS[spec["kind"]](spec)


def _chart_html(spec: dict[str, Any], chart_html: Callable[[dict[str, Any]], str] | None) -> str:
    from pswlib.parts import table_html

    legend = "".join(
        f"<li>{escape(s['label'])}（{len(s['points'])}点）"
        + (f" — {escape(s['note'])}" if s["note"] else "") + "</li>"
        for s in spec["series"])
    facts = [f"{spec['x_label']} × {spec['y_label']}、{'散布' if spec['look'] == 'scatter' else '折れ線'}"]
    if spec["threshold"] is not None:
        label = spec["threshold"]["label"] or "しきい値"
        facts.append(f"{label}: {_finite_number_text(spec['threshold']['value'])}")
    if spec["diagonal"]:
        facts.append("対角線あり")
    facts += [f"{m['label'] or '印'}: ({_finite_number_text(m['x'])}, {_finite_number_text(m['y'])})"
              for m in spec["marks"]]
    head = f'<ul class="ui-workshop-legend">{legend}</ul><p>{escape("；".join(facts))}</p>'
    if chart_html is not None:
        drawn = chart_html(spec)
        if not isinstance(drawn, str):
            raise ValueError("chart_html returns trusted HTML as text")
        return head + drawn
    rows = [[s["label"], x, y] for s in spec["series"] for x, y in s["points"]]
    return head + table_html({"columns": ["系列", spec["x_label"], spec["y_label"]],
                              "rows": rows, "caption": spec["title"]})


def _table_html(spec: dict[str, Any]) -> str:
    from pswlib.parts import table_html

    return table_html({k: spec[k] for k in ("columns", "rows", "caption", "row_headers", "missing", "foot")},
                      foot_class="ui-workshop-foot")


def _formula_html(spec: dict[str, Any]) -> str:
    from pswlib.parts import table_html

    try:
        from ironlib.mathml import formula_line

        drawn = formula_line(spec["formula"])
    except Exception:  # Ironmate held copy absent, or a line its parser refuses: keep the words.
        drawn = f"<p><code>{escape(spec['formula'])}</code></p>"
    if not spec["items"]:
        return drawn
    rows = [[item["label"], item["value"]] for item in spec["items"]]
    return drawn + table_html({"columns": ["記号", "値・意味"], "rows": rows, "row_headers": True})


def _flow_html(spec: dict[str, Any]) -> str:
    boxes = []
    for index, step in enumerate(spec["steps"]):
        arrow = '<span aria-hidden="true">→</span>' if index else ""
        mark = f"{step['mark']} " if step["mark"] else ""
        note = f"<small>{escape(step['note'])}</small>" if step["note"] else ""
        boxes.append(f'<li>{arrow}<span class="ui-workshop-box">{escape(mark + step["label"])}{note}</span></li>')
    label = spec["title"] or "流れ"
    return f'<ol class="ui-workshop-flow" aria-label="{escape(label, quote=True)}">{"".join(boxes)}</ol>'


def _dashboard_html(spec: dict[str, Any]) -> str:
    from pswlib.tool_screens import dashboard_html

    stats = [tuple([s["label"], s["value"]] + ([s["hint"]] if s["hint"] else []))
             for s in spec["stats"]]
    return dashboard_html(stats, label=spec["title"] or "ダッシュボード")


def _code_html(spec: dict[str, Any]) -> str:
    from pswlib.parts import code_block

    head = f"<p><b>{escape(spec['text'])}</b></p>" if spec["text"] else ""
    return (f'<div data-tone="{spec["tone"]}">{head}'
            + code_block("\n".join(spec["lines"])) + "</div>")


def _box_html(spec: dict[str, Any]) -> str:
    # Same projection as ascii_artist ui-mock box: width as a share of the widest,
    # height capped at 4rem for the tallest; the label keeps the true W×H readable.
    widest = max(item["width"] for item in spec["items"]) or 1
    tallest = max(item["height"] for item in spec["items"]) or 1
    rows = []
    for item in spec["items"]:
        empty = ' data-empty=""' if not item["width"] or not item["height"] else ""
        note = f"（{escape(item['note'])}）" if item["note"] else ""
        rows.append(
            f"<li>{escape(item['label'])} {_finite_number_text(item['width'])}×{_finite_number_text(item['height'])}{note}"
            f'<i aria-hidden="true"{empty} style="--ui-workshop-tone:{_TONES[item["tone"]]};'
            f'width:{max(item["width"] / widest * 100, 1):.1f}%;'
            f'height:{max(item["height"] / tallest * 4, .08):.2f}rem"></i></li>')
    head = f"<p><b>{escape(spec['text'])}</b></p>" if spec["text"] else ""
    return head + f'<ul class="ui-workshop-boxes">{"".join(rows)}</ul>'


def workshop_figure_html(spec: Any, *, chart_html: Callable[[dict[str, Any]], str] | None = None,
                         id: str | None = None) -> str:
    """One workshop figure as an HTML ``<figure>`` from TOON-like structured data.

    - chart: ``{kind, title?, look: line|scatter, x_label, y_label,
      series: [{label, points: [[x, y], ...], note?}], threshold?: {value, label?}
      (the half-value line), diagonal?, marks?: [{x, y, label?}], note?}``. With
      ``chart_html`` the validated spec goes to that trusted drawer (DRAgoWing's
      geometry); without it the legend, axis/threshold/mark facts and a numeric
      data table stand in, so the values stay readable.
    - table: ``{kind, title?, columns, rows, caption?, foot?, row_headers?,
      missing?, note?}`` -- ``pswlib.parts.table_html`` plus an optional bold
      ``foot`` (total) row; numbers are right-aligned.
    - formula: ``{kind, title?, formula, items?: [{label, value}], note?}`` --
      Ironmate's MathML when it parses, the escaped line otherwise, then the
      symbol definitions as a table.
    - flow: ``{kind, title?, steps: [{label, note?, mark?: ✓|×}], note?}`` --
      arrow-joined boxes (declaration → evidence → proposition, BTK stages).
    - dashboard: ``{kind, title?, stats: [{label, value, hint?}], note?}`` --
      ``pswlib.tool_screens.dashboard_html`` cards.
    - code: ``{kind, title?, text?, lines: [str, ...] (1..8, each <=72 chars),
      tone?, note?}`` -- ``pswlib.parts.code_block`` (copy button, selectable
      without JS), the ascii_artist ui-mock code vocabulary.
    - box: ``{kind, title?, text?, items: [{label, width, height, note?,
      tone?}] (1..4), note?}`` -- true-size-ratio boxes (a zero side is the
      empty scroll port), label keeps the exact ``width×height``.

    Everything from the spec is escaped; only ``chart_html``'s return is trusted.
    """
    if chart_html is not None and not callable(chart_html):
        raise ValueError("chart_html is a callable taking the validated chart spec")
    checked = workshop_figure_validate(spec)
    kind = checked["kind"]
    body = {"chart": lambda: _chart_html(checked, chart_html),
            "table": lambda: _table_html(checked),
            "formula": lambda: _formula_html(checked),
            "flow": lambda: _flow_html(checked),
            "dashboard": lambda: _dashboard_html(checked),
            "code": lambda: _code_html(checked),
            "box": lambda: _box_html(checked)}[kind]()
    style = _STYLE if kind in ("chart", "flow", "box") or checked.get("foot") is not None else ""
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    caption = ""
    if checked["title"] and kind != "dashboard":
        caption = f"<figcaption>{escape(checked['title'])}</figcaption>"
    note = f"<p>{escape(checked['note'])}</p>" if checked["note"] else ""
    return (f'<figure class="ui-workshop-figure" data-ui-workshop="{kind}"{identity}>'
            f"{style}{caption}{body}{note}</figure>")


def workshop_figures_html(specs: Sequence[Any], *,
                          chart_html: Callable[[dict[str, Any]], str] | None = None) -> str:
    """Several workshop figures in order (a dashboard page's chart, table and flow),
    each through ``workshop_figure_html``."""
    if not isinstance(specs, (list, tuple)) or not 1 <= len(specs) <= 32:
        raise ValueError("workshop figures are a list of 1..32 specs")
    return "".join(workshop_figure_html(spec, chart_html=chart_html) for spec in specs)
