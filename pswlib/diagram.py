"""📈 Diagram page blocks: chart, formula, flow, compare, code, box and dashboard.

The same spec renders as static SVG/HTML (no script) and as terminal text, so a
``pswb-page/1`` fence keeps one source for both targets. This is presentation of
already-computed points, not a plotting engine: callers (Aoi/SSIS/FFS/DRAgoWing)
own the mathematics and hand over series, nodes and cells as data.

Specs (all strings escaped, numbers finite, sizes bounded):
- chart:   {title?, x_label?, y_label?, series: [{label, kind?: line|scatter,
             points: [[x, y], ...]}], cursor_x?, threshold_y?, diagonal?,
             markers?: [{x, y, label}]}
- formula: {title?, expression, symbols?: [[symbol, definition], ...], note?}
- flow:    {title?, nodes: [{id, label, note?, state?: pass|fail|changed}],
             edges: [[from, to] | [from, to, label], ...]}
- compare: {title?, panels?: [{label, state?: normal|mutated|pass|fail, text?,
             items?: [str]}], headers?, rows?: [[cell]]} where a cell is text
             or {text, mark: check|cross|arrow}
- code:    {title?, language?, text} or the ui-mock form {title?, text?, lines, tone?}
- box:     {title?, text?, items: [{label, width, height, note?, tone?}], note?}
- dashboard: {title?, stats: [{label, value, hint?}], note?}
box/dashboard (and code lines/tone) delegate to pswlib.workshop_figures, so the
129-example ui-mock vocabulary (tones, foot, true-size boxes) has one owner.
"""
from __future__ import annotations

import math
from html import escape
from typing import Any

DIAGRAM_CSS = (
    ".ui-chart,.ui-formula,.ui-flow,.ui-compare,.ui-code,.ui-box,.ui-dashboard{margin:1em 0}"
    ".ui-chart svg,.ui-flow svg{max-width:100%;height:auto;background:var(--ui-surface,transparent)}"
    ".ui-chart figcaption,.ui-formula figcaption,.ui-flow figcaption,.ui-code figcaption{font-weight:700;margin-bottom:.25rem}"
    ".ui-chart-legend{display:flex;flex-wrap:wrap;gap:.75rem;list-style:none;padding:0;margin:.25rem 0}"
    ".ui-chart-swatch{display:inline-block;width:.8em;height:.8em;margin-right:.3em;border-radius:.2em}"
    ".ui-formula-expr{font-size:1.25em;text-align:center;padding:.5em;overflow-x:auto}"
    ".ui-compare-panels{display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:var(--ui-space,1rem)}"
    ".ui-compare-panel{border:1px solid var(--ui-border,#888);border-radius:.5rem;padding:.75rem}"
    ".ui-compare-panel[data-ui-state=mutated],.ui-compare-panel[data-ui-state=fail]{border-color:var(--ui-fail,#c00)}"
    ".ui-compare-panel[data-ui-state=normal],.ui-compare-panel[data-ui-state=pass]{border-color:var(--ui-pass,#080)}"
    ".ui-mark-check{color:var(--ui-pass,#080)}.ui-mark-cross{color:var(--ui-fail,#c00)}"
    ".ui-code pre{overflow-x:auto}.ui-compare table{border-collapse:collapse}.ui-compare th,.ui-compare td{padding:.25rem .5rem;text-align:left}"
)

_PALETTE = ("#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#0891b2", "#db2777", "#65a30d")
_MARKS = {"check": "✓", "cross": "✕", "arrow": "→"}


def _text(value: Any, label: str, *, limit: int = 300, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f"{label} is text of at most {limit} characters" + (" and required" if required else ""))
    return value


def _num(value: Any, label: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{label} is a finite number")
    return float(value)


def _fmt(value: float) -> str:
    return f"{value:.6g}"


def _caption(spec: dict, cls: str) -> str:
    title = _text(spec.get("title"), "title")
    return f"<figcaption>{escape(title)}</figcaption>" if title else ""


# ---------------------------------------------------------------- chart
def _chart_spec(spec: Any) -> dict:
    if not isinstance(spec, dict):
        raise ValueError("chart is an object")
    series = spec.get("series")
    if not isinstance(series, list) or not 1 <= len(series) <= 16:
        raise ValueError("chart series has 1..16 entries")
    checked = []
    for entry in series:
        if not isinstance(entry, dict) or entry.keys() - {"label", "kind", "points"}:
            raise ValueError("a series is {label, kind?, points}")
        kind = entry.get("kind", "line")
        if kind not in ("line", "scatter"):
            raise ValueError("series kind is line or scatter")
        points = entry.get("points")
        if not isinstance(points, list) or not 1 <= len(points) <= 2000:
            raise ValueError("series points has 1..2000 [x, y] pairs")
        pts = []
        for point in points:
            if not isinstance(point, list) or len(point) != 2:
                raise ValueError("a point is [x, y]")
            pts.append((_num(point[0], "point x"), _num(point[1], "point y")))
        checked.append({"label": _text(entry.get("label"), "series label", required=True), "kind": kind, "points": pts})
    markers = spec.get("markers", [])
    if not isinstance(markers, list) or len(markers) > 50:
        raise ValueError("chart markers has at most 50 entries")
    checked_markers = []
    for marker in markers:
        if not isinstance(marker, dict) or marker.keys() - {"x", "y", "label"}:
            raise ValueError("a marker is {x, y, label}")
        checked_markers.append((_num(marker.get("x"), "marker x"), _num(marker.get("y"), "marker y"),
                                _text(marker.get("label"), "marker label", required=True)))
    return {
        "title": _text(spec.get("title"), "chart title"),
        "x_label": _text(spec.get("x_label"), "x_label"), "y_label": _text(spec.get("y_label"), "y_label"),
        "series": checked, "markers": checked_markers,
        "cursor_x": _num(spec["cursor_x"], "cursor_x") if "cursor_x" in spec else None,
        "threshold_y": _num(spec["threshold_y"], "threshold_y") if "threshold_y" in spec else None,
        "diagonal": spec.get("diagonal") is True,
    }


def chart_html(spec: Any) -> str:
    """📈 Multi-series line/scatter chart as static SVG: axes, ticks, legend,
    optional cursor line, threshold line, y=x diagonal and labelled markers.
    A <details> table carries every numeric point for non-visual readers."""
    chart = _chart_spec(spec)
    xs = [x for s in chart["series"] for x, _ in s["points"]] + [m[0] for m in chart["markers"]]
    ys = [y for s in chart["series"] for _, y in s["points"]] + [m[1] for m in chart["markers"]]
    if chart["threshold_y"] is not None:
        ys.append(chart["threshold_y"])
    if chart["cursor_x"] is not None:
        xs.append(chart["cursor_x"])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if chart["diagonal"]:
        lo, hi = min(x0, y0), max(x1, y1)
        x0, y0, x1, y1 = lo, lo, hi, hi
    if x0 == x1:
        x0, x1 = x0 - 1, x1 + 1
    if y0 == y1:
        y0, y1 = y0 - 1, y1 + 1
    left, right, top, bottom, width, height = 64, 624, 16, 312, 640, 360
    px = lambda x: left + (x - x0) / (x1 - x0) * (right - left)
    py = lambda y: bottom - (y - y0) / (y1 - y0) * (bottom - top)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(chart["title"] or "chart", quote=True)}">']
    for i in range(6):
        xv, yv = x0 + (x1 - x0) * i / 5, y0 + (y1 - y0) * i / 5
        parts.append(f'<line x1="{px(xv):.1f}" y1="{top}" x2="{px(xv):.1f}" y2="{bottom}" stroke="currentColor" opacity=".15"/>'
                     f'<text x="{px(xv):.1f}" y="{bottom + 18}" text-anchor="middle" font-size="11">{_fmt(xv)}</text>'
                     f'<line x1="{left}" y1="{py(yv):.1f}" x2="{right}" y2="{py(yv):.1f}" stroke="currentColor" opacity=".15"/>'
                     f'<text x="{left - 6}" y="{py(yv) + 4:.1f}" text-anchor="end" font-size="11">{_fmt(yv)}</text>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="currentColor"/>'
                 f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="currentColor"/>')
    if chart["diagonal"]:
        parts.append(f'<line x1="{px(x0):.1f}" y1="{py(y0):.1f}" x2="{px(x1):.1f}" y2="{py(y1):.1f}" '
                     'stroke="currentColor" stroke-dasharray="2 4" opacity=".6"><title>y = x</title></line>')
    if chart["threshold_y"] is not None:
        y = py(chart["threshold_y"])
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#dc2626" stroke-dasharray="6 4">'
                     f'<title>threshold {_fmt(chart["threshold_y"])}</title></line>')
    if chart["cursor_x"] is not None:
        x = px(chart["cursor_x"])
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="currentColor" stroke-dasharray="4 4">'
                     f'<title>cursor {_fmt(chart["cursor_x"])}</title></line>')
    for index, entry in enumerate(chart["series"]):
        color = _PALETTE[index % len(_PALETTE)]
        if entry["kind"] == "line" and len(entry["points"]) > 1:
            points = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in entry["points"])
            parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2">'
                         f'<title>{escape(entry["label"])}</title></polyline>')
        else:
            parts += [f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="3.5" fill="{color}">'
                      f'<title>{escape(entry["label"])} ({_fmt(x)}, {_fmt(y)})</title></circle>' for x, y in entry["points"]]
    for x, y, label in chart["markers"]:
        parts.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="5" fill="none" stroke="currentColor" stroke-width="2"/>'
                     f'<text x="{px(x) + 8:.1f}" y="{py(y) - 8:.1f}" font-size="12">{escape(label)}</text>')
    if chart["x_label"]:
        parts.append(f'<text x="{(left + right) / 2}" y="{height - 4}" text-anchor="middle" font-size="12">{escape(chart["x_label"])}</text>')
    if chart["y_label"]:
        parts.append(f'<text x="14" y="{(top + bottom) / 2}" text-anchor="middle" font-size="12" '
                     f'transform="rotate(-90 14 {(top + bottom) / 2})">{escape(chart["y_label"])}</text>')
    parts.append("</svg>")
    legend = "".join(f'<li><span class="ui-chart-swatch" style="background:{_PALETTE[i % len(_PALETTE)]}"></span>{escape(s["label"])}</li>'
                     for i, s in enumerate(chart["series"]))
    rows = "".join(f"<tr><td>{escape(s['label'])}</td><td>{_fmt(x)}</td><td>{_fmt(y)}</td></tr>"
                   for s in chart["series"] for x, y in s["points"])
    return (f'<figure class="ui-chart">{_caption(chart, "ui-chart")}{"".join(parts)}'
            f'<ul class="ui-chart-legend">{legend}</ul>'
            f'<details><summary>数値表</summary><table><thead><tr><th>系列</th><th>{escape(chart["x_label"] or "x")}</th>'
            f'<th>{escape(chart["y_label"] or "y")}</th></tr></thead><tbody>{rows}</tbody></table></details></figure>')


def chart_text(spec: Any) -> list[str]:
    chart = _chart_spec(spec)
    lines = [chart["title"] or "chart"]
    if chart["diagonal"]:
        lines.append("対角線 y = x")
    if chart["cursor_x"] is not None:
        lines.append(f"カーソル x = {_fmt(chart['cursor_x'])}")
    if chart["threshold_y"] is not None:
        lines.append(f"閾値 y = {_fmt(chart['threshold_y'])}")
    for entry in chart["series"]:
        pts = ", ".join(f"({_fmt(x)}, {_fmt(y)})" for x, y in entry["points"])
        lines.append(f"{entry['label']} [{entry['kind']}]: {pts}")
    lines += [f"印 {label}: ({_fmt(x)}, {_fmt(y)})" for x, y, label in chart["markers"]]
    return lines


# ---------------------------------------------------------------- formula
def _formula_spec(spec: Any) -> dict:
    if not isinstance(spec, dict):
        raise ValueError("formula is an object")
    symbols = spec.get("symbols", [])
    if not isinstance(symbols, list) or len(symbols) > 100 or any(
            not isinstance(s, list) or len(s) != 2 for s in symbols):
        raise ValueError("formula symbols are [symbol, definition] pairs")
    return {"title": _text(spec.get("title"), "formula title"),
            "expression": _text(spec.get("expression"), "expression", limit=2000, required=True),
            "symbols": [(_text(s, "symbol", limit=100, required=True), _text(d, "definition", limit=1000, required=True))
                        for s, d in symbols],
            "note": _text(spec.get("note"), "formula note", limit=2000)}


def formula_html(spec: Any) -> str:
    """🧮 A Unicode formula with its symbol definitions; no TeX engine or CDN."""
    formula = _formula_spec(spec)
    definitions = ""
    if formula["symbols"]:
        definitions = ('<dl class="ui-kv">' + "".join(
            f"<dt>{escape(symbol)}</dt><dd>{escape(definition)}</dd>" for symbol, definition in formula["symbols"]) + "</dl>")
    note = f'<p class="ui-muted">{escape(formula["note"])}</p>' if formula["note"] else ""
    return (f'<figure class="ui-formula">{_caption(formula, "ui-formula")}'
            f'<p class="ui-formula-expr"><math><mtext>{escape(formula["expression"])}</mtext></math></p>'
            f"{definitions}{note}</figure>")


def formula_text(spec: Any) -> list[str]:
    formula = _formula_spec(spec)
    lines = ([formula["title"]] if formula["title"] else []) + [formula["expression"]]
    lines += [f"  {symbol} — {definition}" for symbol, definition in formula["symbols"]]
    if formula["note"]:
        lines.append(formula["note"])
    return lines


# ---------------------------------------------------------------- flow
def _flow_spec(spec: Any) -> dict:
    if not isinstance(spec, dict):
        raise ValueError("flow is an object")
    nodes, edges = spec.get("nodes"), spec.get("edges", [])
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 100:
        raise ValueError("flow nodes has 1..100 entries")
    checked, ids = [], set()
    for node in nodes:
        if not isinstance(node, dict) or node.keys() - {"id", "label", "note", "state"}:
            raise ValueError("a flow node is {id, label, note?, state?}")
        node_id = _text(node.get("id"), "node id", limit=100, required=True)
        if node_id in ids:
            raise ValueError("flow node ids are unique")
        ids.add(node_id)
        state = node.get("state")
        if state not in (None, "pass", "fail", "changed"):
            raise ValueError("node state is pass, fail or changed")
        checked.append({"id": node_id, "label": _text(node.get("label"), "node label", required=True),
                        "note": _text(node.get("note"), "node note", limit=500), "state": state})
    if not isinstance(edges, list) or len(edges) > 500:
        raise ValueError("flow edges has at most 500 entries")
    checked_edges = []
    for edge in edges:
        if isinstance(edge, dict):  # TOON tabular form: edges[N]{from,to,label}
            if edge.keys() - {"from", "to", "label"}:
                raise ValueError("a flow edge is [from, to, label?] or {from, to, label?}")
            edge = [edge.get("from"), edge.get("to")] + ([edge["label"]] if edge.get("label") else [])
        if not isinstance(edge, list) or len(edge) not in (2, 3) or edge[0] not in ids or edge[1] not in ids:
            raise ValueError("a flow edge is [from, to, label?] naming nodes")
        checked_edges.append((edge[0], edge[1], _text(edge[2], "edge label") if len(edge) == 3 else ""))
    return {"title": _text(spec.get("title"), "flow title"), "nodes": checked, "edges": checked_edges}


def _flow_layers(flow: dict) -> list[list[dict]]:
    depth = {node["id"]: 0 for node in flow["nodes"]}
    for _ in range(len(flow["nodes"])):            # longest-path layers; cycles stop at the bound
        moved = False
        for source, target, _ in flow["edges"]:
            if depth[target] < depth[source] + 1 <= len(flow["nodes"]):
                depth[target], moved = depth[source] + 1, True
        if not moved:
            break
    layers: list[list[dict]] = []
    for node in flow["nodes"]:
        while len(layers) <= depth[node["id"]]:
            layers.append([])
        layers[depth[node["id"]]].append(node)
    return layers


def flow_html(spec: Any) -> str:
    """🔀 A proposition/ancestor graph as static SVG boxes and arrows, layered
    left to right; node state colours regression (fail) and branch (changed).
    The edge list follows as text for non-visual readers."""
    flow = _flow_spec(spec)
    layers = _flow_layers(flow)
    box_w, box_h, gap_x, gap_y = 170, 54, 60, 24
    width = max(1, len(layers)) * (box_w + gap_x)
    height = max(len(layer) for layer in layers) * (box_h + gap_y) + gap_y
    pos = {}
    for column, layer in enumerate(layers):
        for row, node in enumerate(layer):
            pos[node["id"]] = (gap_x / 2 + column * (box_w + gap_x), gap_y + row * (box_h + gap_y))
    stroke = {"pass": "#059669", "fail": "#dc2626", "changed": "#d97706"}
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(flow["title"] or "flow", quote=True)}">'
             '<defs><marker id="ui-flow-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
             'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="currentColor"/></marker></defs>']
    for source, target, label in flow["edges"]:
        x1, y1 = pos[source][0] + box_w, pos[source][1] + box_h / 2
        x2, y2 = pos[target][0], pos[target][1] + box_h / 2
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="currentColor" marker-end="url(#ui-flow-arrow)"/>')
        if label:
            parts.append(f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 - 4}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    for node in flow["nodes"]:
        x, y = pos[node["id"]]
        color = stroke.get(node["state"], "currentColor")
        mark = {"pass": "✓ ", "fail": "✕ ", "changed": "◆ "}.get(node["state"], "")
        parts.append(f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="8" fill="none" stroke="{color}" stroke-width="2"/>'
                     f'<text x="{x + box_w / 2}" y="{y + box_h / 2 + 4}" text-anchor="middle" font-size="13">{escape(mark + node["label"])}</text>')
        if node["note"]:
            parts.append(f'<text x="{x + box_w / 2}" y="{y + box_h + 14}" text-anchor="middle" font-size="11">{escape(node["note"])}</text>')
    parts.append("</svg>")
    labels = {node["id"]: node["label"] for node in flow["nodes"]}
    edge_list = "".join(f"<li>{escape(labels[s])} → {escape(labels[t])}" + (f"（{escape(label)}）" if label else "") + "</li>"
                        for s, t, label in flow["edges"])
    return (f'<figure class="ui-flow">{_caption(flow, "ui-flow")}{"".join(parts)}'
            + (f"<ul>{edge_list}</ul>" if edge_list else "") + "</figure>")


def flow_text(spec: Any) -> list[str]:
    flow = _flow_spec(spec)
    labels = {node["id"]: node["label"] for node in flow["nodes"]}
    lines = [flow["title"] or "flow"]
    lines += [{"pass": "✓ ", "fail": "✕ ", "changed": "◆ "}.get(n["state"], "• ") + n["label"]
              + (f" — {n['note']}" if n["note"] else "") for n in flow["nodes"]]
    lines += [f"  {labels[s]} → {labels[t]}" + (f"（{label}）" if label else "") for s, t, label in flow["edges"]]
    return lines


# ---------------------------------------------------------------- compare / code
def _compare_spec(spec: Any) -> dict:
    if not isinstance(spec, dict):
        raise ValueError("compare is an object")
    panels = spec.get("panels", [])
    if not isinstance(panels, list) or len(panels) > 8:
        raise ValueError("compare panels has at most 8 entries")
    checked_panels = []
    for panel in panels:
        if not isinstance(panel, dict) or panel.keys() - {"label", "state", "text", "items"}:
            raise ValueError("a compare panel is {label, state?, text?, items?}")
        if panel.get("state") not in (None, "normal", "mutated", "pass", "fail"):
            raise ValueError("panel state is normal, mutated, pass or fail")
        items = panel.get("items", [])
        if not isinstance(items, list) or len(items) > 100:
            raise ValueError("panel items has at most 100 entries")
        checked_panels.append({"label": _text(panel.get("label"), "panel label", required=True),
                               "state": panel.get("state"), "text": _text(panel.get("text"), "panel text", limit=4000),
                               "items": [_text(item, "panel item", limit=1000) for item in items]})
    headers, rows = spec.get("headers", []), spec.get("rows", [])
    if not isinstance(headers, list) or len(headers) > 20 or not isinstance(rows, list) or len(rows) > 500:
        raise ValueError("compare table has at most 20 headers and 500 rows")
    checked_rows = []
    for row in rows:
        if not isinstance(row, list) or len(row) > 20:
            raise ValueError("a compare row is a list of cells")
        cells = []
        for cell in row:
            if isinstance(cell, dict):
                if cell.keys() - {"text", "mark"} or cell.get("mark") not in _MARKS:
                    raise ValueError("a marked cell is {text, mark: check|cross|arrow}")
                cells.append((_text(cell.get("text"), "cell", limit=1000), cell["mark"]))
            else:
                cells.append((_text(str(cell) if isinstance(cell, (int, float)) else cell, "cell", limit=1000), None))
        checked_rows.append(cells)
    if not checked_panels and not checked_rows:
        raise ValueError("compare has panels or rows")
    return {"title": _text(spec.get("title"), "compare title"), "panels": checked_panels,
            "headers": [_text(h, "compare header", limit=200) for h in headers], "rows": checked_rows}


def compare_html(spec: Any) -> str:
    """⚖️ Normal-vs-mutated panels and/or a before→after table whose cells can
    carry ✓ / ✕ / → marks (anomaly check/cross, ancestor branch X)."""
    compare = _compare_spec(spec)
    parts = [f'<figure class="ui-compare">{_caption(compare, "ui-compare")}']
    if compare["panels"]:
        parts.append('<div class="ui-compare-panels">')
        for panel in compare["panels"]:
            state = f' data-ui-state="{panel["state"]}"' if panel["state"] else ""
            parts.append(f'<section class="ui-compare-panel"{state}><h3>{escape(panel["label"])}</h3>')
            if panel["text"]:
                parts.append(f"<p>{escape(panel['text'])}</p>")
            if panel["items"]:
                parts.append("<ul>" + "".join(f"<li>{escape(item)}</li>" for item in panel["items"]) + "</ul>")
            parts.append("</section>")
        parts.append("</div>")
    if compare["rows"]:
        head = ("<thead><tr>" + "".join(f"<th>{escape(h)}</th>" for h in compare["headers"]) + "</tr></thead>") if compare["headers"] else ""
        body = ""
        for row in compare["rows"]:
            body += "<tr>" + "".join(
                f'<td>{f"<span class=ui-mark-{mark} aria-label={mark}>{_MARKS[mark]}</span> " if mark else ""}{escape(text)}</td>'
                for text, mark in row) + "</tr>"
        parts.append(f"<table>{head}<tbody>{body}</tbody></table>")
    parts.append("</figure>")
    return "".join(parts)


def compare_text(spec: Any) -> list[str]:
    compare = _compare_spec(spec)
    lines = [compare["title"] or "compare"]
    for panel in compare["panels"]:
        lines.append(f"[{panel['label']}]" + (f" ({panel['state']})" if panel["state"] else ""))
        if panel["text"]:
            lines += panel["text"].split("\n")
        lines += [f"  • {item}" for item in panel["items"]]
    if compare["headers"]:
        lines.append(" | ".join(compare["headers"]))
    lines += [" | ".join((_MARKS[mark] + " " if mark else "") + text for text, mark in row) for row in compare["rows"]]
    return lines


def _code_spec(spec: Any) -> dict:
    if not isinstance(spec, dict):
        raise ValueError("code is an object")
    language = _text(spec.get("language"), "code language", limit=40)
    if language and not all(c.isalnum() or c in "+#.-" for c in language):
        raise ValueError("code language is a plain name")
    lines = spec.get("lines")
    if lines is not None:  # ui-mock form: validated by workshop_figures (tones included)
        from pswlib.workshop_figures import workshop_figure_validate

        delegated = {"kind": "code", "lines": lines, "tone": spec.get("tone", "neutral")}
        delegated.update({key: spec[key] for key in ("title", "text", "note") if spec.get(key) is not None})
        checked = workshop_figure_validate(delegated)
        return {"title": checked["title"], "language": language,
                "text": "\n".join(checked["lines"]), "tone": checked["tone"]}
    return {"title": _text(spec.get("title"), "code title"), "language": language,
            "text": _text(spec.get("text"), "code text", limit=64000), "tone": None}


def code_html(spec: Any) -> str:
    """💻 A labelled code block (the empty-scrollport JS snippet); escaped, no script."""
    code = _code_spec(spec)
    label = code["title"] or code["language"]
    caption = f"<figcaption>{escape(label)}</figcaption>" if label else ""
    lang = f' class="language-{escape(code["language"], quote=True)}"' if code["language"] else ""
    tone = f' data-tone="{code["tone"]}"' if code["tone"] else ""
    return f'<figure class="ui-code"{tone}>{caption}<pre class="ui-output"><code{lang}>{escape(code["text"])}</code></pre></figure>'


def code_text(spec: Any) -> list[str]:
    code = _code_spec(spec)
    head = [f"```{code['language']}"] if code["language"] or code["title"] else []
    return head + ["  " + line for line in code["text"].split("\n")] + (["```"] if head else [])


def _workshop_html(kind: str, spec: Any) -> str:
    from pswlib.workshop_figures import workshop_figure_html

    if not isinstance(spec, dict):
        raise ValueError(f"{kind} is an object")
    return workshop_figure_html({"kind": kind, **spec})


def box_html(spec: Any) -> str:
    """📦 True-size-ratio boxes (a zero side is the empty scroll port), via workshop_figures."""
    return _workshop_html("box", spec)


def box_text(spec: Any) -> list[str]:
    from pswlib.workshop_figures import workshop_figure_validate

    checked = workshop_figure_validate({"kind": "box", **spec})
    lines = [checked["title"] or "box"]
    lines += [f"  {item['label']} {item['width']:g}×{item['height']:g}"
              + (f"（{item['note']}）" if item["note"] else "") for item in checked["items"]]
    return lines


def dashboard_html(spec: Any) -> str:
    """📊 Dashboard stat cards via workshop_figures / tool_screens.dashboard_html."""
    return _workshop_html("dashboard", spec)


def dashboard_text(spec: Any) -> list[str]:
    from pswlib.workshop_figures import workshop_figure_validate

    checked = workshop_figure_validate({"kind": "dashboard", **spec})
    lines = [checked["title"] or "dashboard"]
    lines += [f"  {stat['label']}: {stat['value']}"
              + (f"（{stat['hint']}）" if stat["hint"] else "") for stat in checked["stats"]]
    return lines


DIAGRAM_BLOCKS = {
    "chart": (chart_html, chart_text, {"title", "x_label", "y_label", "series", "cursor_x", "threshold_y", "diagonal", "markers"}),
    "formula": (formula_html, formula_text, {"title", "expression", "symbols", "note"}),
    "flow": (flow_html, flow_text, {"title", "nodes", "edges"}),
    "compare": (compare_html, compare_text, {"title", "panels", "headers", "rows"}),
    "code": (code_html, code_text, {"title", "language", "text", "lines", "tone", "note"}),
    "box": (box_html, box_text, {"title", "text", "items", "note"}),
    "dashboard": (dashboard_html, dashboard_text, {"title", "stats", "note"}),
}
