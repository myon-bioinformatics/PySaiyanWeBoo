"""📈 chart / formula / flow / compare / code page blocks (pswlib/diagram.py).

One TOON/JSON spec, two projections: static SVG/HTML for the page and plain
lines for the terminal. Covers the studio screenshots: multi-curve chart with
legend/cursor/threshold, scatter with diagonal, check/cross before→after
table, formula with symbol definitions, proposition/ancestor flow, normal vs
mutated panels, and a labelled code block.
"""
import json
import unittest

from pswlib import diagram
from pswlib import page as pagelib

CHART = {"type": "chart", "title": "Airy", "x_label": "x", "y_label": "y", "cursor_x": 1.5,
         "threshold_y": 0.5, "markers": [{"x": 1, "y": 2, "label": "peak"}],
         "series": [{"label": "Ai", "points": [[0, 1], [1, 2], [2, 0.5]]},
                    {"label": "Bi", "kind": "scatter", "points": [[0, 0], [2, 1]]}]}
SCATTER = {"type": "chart", "title": "residual", "diagonal": True,
           "series": [{"label": "obs", "kind": "scatter", "points": [[1, 1.1], [2, 1.9]]}]}
FORMULA = {"type": "formula", "title": "Coulomb + LJ", "expression": "U(r) = q1q2/(4πεr) + 4ε[(σ/r)^12 − (σ/r)^6]",
           "symbols": [["r", "距離"], ["σ", "零交差距離"]]}
FLOW = {"type": "flow", "title": "命題", "nodes": [{"id": "btk", "label": "BrowserTestKit"},
        {"id": "pyth", "label": "PythDRagoras", "state": "fail"}, {"id": "grid", "label": "grid", "state": "changed"}],
        "edges": [["btk", "pyth"], ["pyth", "grid", "branch X"]]}
COMPARE = {"type": "compare", "title": "異常検知",
           "panels": [{"label": "normal 160x80", "state": "normal", "text": "scrollport あり"},
                      {"label": "mutated 160x0", "state": "mutated", "text": "高さ 0"}],
           "headers": ["項目", "before", "after"],
           "rows": [["検知", {"text": "なし", "mark": "cross"}, {"text": "あり", "mark": "check"}],
                    ["遷移", "旧", {"text": "新", "mark": "arrow"}]]}
CODE = {"type": "code", "language": "js", "title": "empty scrollport", "text": "if (h === 0) return; // <x>"}
CODE_LINES = {"type": "code", "title": "判定", "lines": ["if height == 0:", "    return '<空>'"], "tone": "warning"}
FLOW_TABULAR = {"type": "flow", "title": "手順", "nodes": [{"id": "a", "label": "入力", "state": "pass"},
                {"id": "b", "label": "出力"}], "edges": [{"from": "a", "to": "b", "label": "渡す"}]}
BOX = {"type": "box", "title": "実寸比", "items": [{"label": "通常", "width": 160, "height": 80, "tone": "success"},
       {"label": "空", "width": 160, "height": 0, "note": "高さ0", "tone": "danger"}]}
DASHBOARD = {"type": "dashboard", "title": "件数", "stats": [{"label": "入力", "value": 12, "hint": "件"},
             {"label": "残り", "value": 3, "hint": "件"}]}
BLOCKS = [CHART, SCATTER, FORMULA, FLOW, COMPARE, CODE, CODE_LINES, FLOW_TABULAR, BOX, DASHBOARD]


class DiagramBlockTests(unittest.TestCase):
    def test_blocks_are_static_page_blocks(self):
        for kind in diagram.DIAGRAM_BLOCKS:
            self.assertIn(kind, pagelib.PAGE_BLOCKS)
            self.assertIn(kind, pagelib._STATIC_PAGE_BLOCKS)
            self.assertEqual(pagelib._PAGE_BLOCK_FIELDS[kind], diagram.DIAGRAM_BLOCKS[kind][2] | {"type"})

    def test_html_projection(self):
        html = pagelib.page_fragment(BLOCKS)
        for needle in ('class="ui-chart"', 'role="img"', "ui-chart-legend", "threshold 0.5", "cursor 1.5",
                       "peak", "y = x", "数値表", "U(r)", "<dt>r</dt>", "BrowserTestKit", "branch X",
                       'data-ui-state="mutated"', "ui-mark-check", "ui-mark-cross", "ui-mark-arrow",
                       'class="language-js"', "&lt;x&gt;", 'data-tone="warning"', "入力 → 出力",
                       "通常 160×80", "空 160×0", "data-empty"):
            self.assertIn(needle, html)
        self.assertNotIn("<script", html)
        self.assertIn(".ui-chart", pagelib.page_fragment_css(html))
        self.assertNotIn(".ui-chart", pagelib.page_fragment_css("<p>plain</p>"))

    def test_terminal_projection_same_spec(self):
        text = pagelib.page_fence_text(json.dumps(BLOCKS, ensure_ascii=False))
        for needle in ("Ai [line]: (0, 1), (1, 2), (2, 0.5)", "対角線 y = x", "r — 距離",
                       "BrowserTestKit → PythDRagoras", "✕ なし", "✓ あり", "```js",
                       "入力 → 出力（渡す）", "通常 160×80", "入力: 12（件）"):
            self.assertIn(needle, text)

    def test_refusals(self):
        bad = [
            {"type": "chart", "series": []},
            {"type": "chart", "series": [{"label": "a", "points": [[0, float("inf")]]}]},
            {"type": "chart", "series": [{"label": "a", "kind": "bar", "points": [[0, 1]]}]},
            {"type": "formula", "expression": ""},
            {"type": "flow", "nodes": [{"id": "a", "label": "A"}], "edges": [["a", "b"]]},
            {"type": "compare", "rows": [[{"text": "x", "mark": "star"}]]},
            {"type": "code", "language": "js;evil", "text": "x"},
            {"type": "chart", "series": [{"label": "a", "points": [[0, 1]]}], "bogus": 1},
            {"type": "box", "items": [{"label": "a", "width": 0, "height": 0}]},
            {"type": "box", "items": [{"label": "a", "width": 1, "height": 1, "tone": "pink"}]},
            {"type": "dashboard", "stats": [{"label": "a"}]},
            {"type": "code", "lines": ["x" * 73], "tone": "warning"},
            {"type": "flow", "nodes": [{"id": "a", "label": "A"}], "edges": [{"from": "a", "to": "b"}]},
        ]
        for block in bad:
            with self.subTest(block=block):
                with self.assertRaises(ValueError):
                    pagelib.page_fragment([block])


if __name__ == "__main__":
    unittest.main()
