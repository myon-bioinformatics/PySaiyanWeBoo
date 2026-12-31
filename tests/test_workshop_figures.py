"""Workshop figures: TOON-like structured data composed from existing PSWB parts.

The specs below mirror the workshop screenshots (Airy transmittance with a
half-value line, Lennard-Jones + Coulomb, abnormal/normal comparison, BTK flow,
dashboard cards, Pythagorean scatter) at toy size. Chart geometry is a trusted
provider's (DRAgoWing); without one the values must stay readable as a table.
"""

import copy

import pytest

from pswlib.workshop_figures import (
    WORKSHOP_FIGURE_KINDS,
    workshop_figure_html,
    workshop_figure_validate,
    workshop_figures_html,
)

AIRY = {
    "kind": "chart", "title": "Airy透過率", "x_label": "位相 δ", "y_label": "透過率",
    "series": [
        {"label": "R=0.1", "points": [[0, 1.0], [1.57, 0.67], [3.14, 1.0]]},
        {"label": "R=0.9", "points": [[0, 1.0], [1.57, 0.003], [3.14, 1.0]], "note": "鋭いピーク"},
    ],
    "threshold": {"value": 0.5, "label": "半値線"},
    "marks": [{"x": 1.57, "y": 0.5, "label": "半値点"}],
}


def test_kinds_are_the_workshop_seven():
    assert WORKSHOP_FIGURE_KINDS == ("chart", "table", "formula", "flow", "dashboard", "code", "box")


def test_code_lines_reuse_code_block_and_escape():
    html = workshop_figure_html({
        "kind": "code", "title": "判定", "text": "vertical_clipping",
        "lines": ["if height == 0:", "    return '<空>'"], "tone": "warning",
    })
    assert 'data-ui-workshop="code"' in html and 'data-tone="warning"' in html
    assert "vertical_clipping" in html and "if height == 0:" in html
    assert "&lt;空&gt;" in html and "data-ui-copy" in html


def test_box_keeps_true_size_and_empty_scroll_port():
    html = workshop_figure_html({
        "kind": "box", "title": "実寸比",
        "items": [{"label": "通常", "width": 160, "height": 80},
                  {"label": "空スクロールポート", "width": 160, "height": 0,
                   "note": "判定コード参照", "tone": "danger"}],
    })
    assert 'data-ui-workshop="box"' in html
    assert "通常 160×80" in html and "空スクロールポート 160×0" in html
    assert "判定コード参照" in html and "data-empty" in html
    assert "width:100.0%" in html and "height:4.00rem" in html


def test_chart_without_a_drawer_keeps_every_value_readable():
    html = workshop_figure_html(AIRY)
    assert 'data-ui-workshop="chart"' in html
    assert "Airy透過率" in html and "R=0.1" in html and "R=0.9" in html
    assert "半値線: 0.5" in html and "半値点: (1.57, 0.5)" in html
    assert "位相 δ × 透過率" in html
    # The fallback data table carries the points, numbers right-aligned.
    assert 'class="ui-table"' in html and "data-num" in html
    assert ">0.003<" in html and ">0.67<" in html


def test_chart_delegates_drawing_to_the_trusted_provider():
    seen = []

    def drawer(spec):
        seen.append(spec)
        return '<svg data-drawn="1"></svg>'

    html = workshop_figure_html({**AIRY, "look": "scatter", "diagonal": True}, chart_html=drawer)
    assert '<svg data-drawn="1"></svg>' in html
    assert "散布" in html and "対角線あり" in html
    assert seen[0]["look"] == "scatter" and seen[0]["threshold"]["value"] == 0.5
    assert seen[0]["series"][1]["points"][1] == [1.57, 0.003]
    with pytest.raises(ValueError):
        workshop_figure_html(AIRY, chart_html=lambda spec: 42)
    with pytest.raises(ValueError):
        workshop_figure_html(AIRY, chart_html="<svg>")


def test_table_numeric_columns_and_foot_total():
    html = workshop_figure_html({
        "kind": "table", "title": "異常・正常比較", "columns": ["項目", "異常", "正常"],
        "rows": [["合格", 6, 12], ["判定", "6/12", "12/12"]],
        "foot": ["合計", 27, 27], "row_headers": True,
    })
    assert 'class="ui-workshop-foot"' in html
    assert ">27<" in html and "6/12" in html and "異常・正常比較" in html
    plain = workshop_figure_html({"kind": "table", "columns": ["r", "E"],
                                  "rows": [[0.3, 1.0], [0.35, -0.2], [0.4, -0.1], [1.0, 0.0]]})
    assert "ui-workshop-foot" not in plain and ">-0.2<" in plain


def test_formula_with_symbol_definitions():
    html = workshop_figure_html({
        "kind": "formula", "title": "クーロン+LJ",
        "formula": "E(r) = 4ε[(σ/r)^12 - (σ/r)^6] + q1 q2 / r",
        "items": [{"label": "σ", "value": 0.35}, {"label": "ε", "value": "深さ"}],
        "note": "0.30/0.35/0.40/1.00 で評価",
    })
    assert "クーロン+LJ" in html and "σ" in html and ">0.35<" in html
    assert "0.30/0.35/0.40/1.00" in html
    # MathML from Ironmate, or the escaped line when its parser refuses it.
    assert "<math" in html or "E(r)" in html


def test_flow_boxes_with_marks_and_notes():
    html = workshop_figure_html({
        "kind": "flow", "title": "BTK",
        "steps": [{"label": "宣言経路", "mark": "✓"},
                  {"label": "証拠", "note": "capture lane", "mark": "×"},
                  {"label": "命題"}],
    })
    assert 'class="ui-workshop-flow"' in html
    assert "✓ 宣言経路" in html and "× 証拠" in html and "capture lane" in html
    assert html.count('aria-hidden="true">→</span>') == 2


def test_dashboard_cards_reuse_tool_screens():
    html = workshop_figure_html({
        "kind": "dashboard", "title": "工房",
        "stats": [{"label": "オープンPR", "value": 1, "hint": "ascii_artist #349"},
                  ["純Issue", 9]],
    })
    assert 'data-ui-tool-screen="dashboard"' in html
    assert "オープンPR" in html and "ascii_artist #349" in html and ">9<" in html


def test_figures_compose_in_order_and_escape_spec_text():
    html = workshop_figures_html([
        {"kind": "flow", "steps": [{"label": "<script>alert(1)</script>"}]},
        {"kind": "dashboard", "stats": [["<b>x</b>", "<i>y</i>"]]},
    ])
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert html.index('data-ui-workshop="flow"') < html.index('data-ui-workshop="dashboard"')


def test_validate_copies_and_refuses_bad_specs():
    spec = copy.deepcopy(AIRY)
    checked = workshop_figure_validate(spec)
    checked["series"][0]["points"][0][0] = 99
    assert spec["series"][0]["points"][0][0] == 0
    bad = [
        {"kind": "pie"},
        {"kind": "chart", "series": []},
        {"kind": "chart", "series": [{"label": "a", "points": [[0, float("nan")]]}]},
        {"kind": "chart", "series": [{"label": "a", "points": [[0, 1]]}], "look": "bar"},
        {"kind": "chart", "series": [{"label": "a", "points": [[0, 1]]}], "threshold": {"label": "半値"}},
        {"kind": "table", "columns": ["a"], "rows": [[1]], "foot": [1, 2]},
        {"kind": "formula", "items": []},
        {"kind": "flow", "steps": [{"label": "a", "mark": "?"}]},
        {"kind": "dashboard", "stats": [{"label": "a"}]},
        {"kind": "dashboard", "stats": [["a", True]]},
        {"kind": "flow", "steps": [{"label": "a"}], "extra": 1},
        {"kind": "code", "lines": []},
        {"kind": "code", "lines": ["x" * 73]},
        {"kind": "code", "lines": ["ok"], "tone": "pink"},
        {"kind": "box", "items": [{"label": "a", "width": 0, "height": 0}]},
        {"kind": "box", "items": [{"label": "a", "width": -1, "height": 1}]},
        {"kind": "box", "items": [{"label": "a", "width": 1}]},
    ]
    for spec in bad:
        with pytest.raises(ValueError):
            workshop_figure_validate(spec)


def test_table_foot_uses_canonical_renderer(monkeypatch):
    from pswlib import parts

    monkeypatch.setattr(parts, "TABLE_MAX_ROWS", 2)
    spec = {"columns": ["項目", "数"], "rows": [["<a>", 2], ["欠測", None]],
            "foot": ["合計", 2], "row_headers": True}
    before = copy.deepcopy(spec)
    canonical = parts.table_html(spec, foot_class="ui-workshop-foot")
    assert canonical in workshop_figure_html({"kind": "table", **spec})
    assert canonical.count('data-num') == 2
    assert canonical.count('class="ui-workshop-foot"') == 1
    assert "&lt;a&gt;" in canonical and "data-missing" in canonical
    assert spec == before
    normalized = parts.table_validate(spec)
    normalized["foot"][0] = "別"
    assert spec == before
    for foot in ([1], [True, 2], [1, float("inf")], [1, "x" * 1001], [1, {}]):
        with pytest.raises(ValueError):
            parts.table_validate({**spec, "foot": foot})
        with pytest.raises(ValueError):
            workshop_figure_validate({"kind": "table", **spec, "foot": foot})


@pytest.mark.parametrize("value", [[], {}, ["chart"], {"tone": "neutral"}, None, True, 1, "unknown"])
def test_workshop_discriminators_reject_malformed_types(value):
    # Both the validation and rendering entry points must reject malformed
    # JSON-like values as contract errors, not leak unhashable-key TypeError.
    specs = [
        {"kind": value},
        {"kind": "code", "lines": ["ok"], "tone": value},
        {"kind": "box", "items": [{"label": "a", "width": 1, "height": 1, "tone": value}]},
    ]
    before = copy.deepcopy(specs)
    for spec in specs:
        for entry in (workshop_figure_validate, workshop_figure_html):
            with pytest.raises(ValueError):
                entry(spec)
    assert specs == before


@pytest.mark.parametrize("value", [10**400, -(10**400)])
def test_workshop_numeric_overflow_is_a_contract_error(value):
    from pswlib.parts import table_html, table_validate
    from pswlib.shared import _finite_number

    assert _finite_number(value) is False
    specs = [
        {"kind": "chart", "series": [{"label": "a", "points": [[value, 0]]}]},
        {"kind": "chart", "series": [{"label": "a", "points": [[0, value]]}]},
        {**AIRY, "threshold": {"value": value}},
        {**AIRY, "marks": [{"x": 0, "y": value}]},
        {"kind": "formula", "formula": "x", "items": [{"label": "x", "value": value}]},
        {"kind": "dashboard", "stats": [["x", value]]},
        {"kind": "box", "items": [{"label": "x", "width": value, "height": 1}]},
        {"kind": "table", "columns": ["x"], "rows": [[value]]},
        {"kind": "table", "columns": ["x"], "rows": [[0]], "foot": [value]},
    ]
    before = copy.deepcopy(specs)
    for spec in specs:
        for entry in (workshop_figure_validate, workshop_figure_html):
            with pytest.raises(ValueError):
                entry(spec)
        if spec["kind"] == "table":
            table_spec = {k: v for k, v in spec.items() if k != "kind"}
            for entry in (table_validate, table_html):
                with pytest.raises(ValueError):
                    entry(table_spec)
    assert specs == before


def test_workshop_finite_numeric_boundary_keeps_values():
    import sys

    from pswlib.shared import _finite_number

    values = (0, -1, 0.5, sys.float_info.max, int(sys.float_info.max))
    for value in values:
        assert _finite_number(value) is True
        spec = {"kind": "chart", "series": [{"label": "a", "points": [[0, value]]}]}
        assert workshop_figure_validate(spec)["series"][0]["points"][0][1] == value
        expected = str(value).removesuffix(".0")
        assert f">{expected}<" in workshop_figure_html(spec)
    for value in (True, None, [], {}, "1", float("nan"), float("inf"), -float("inf")):
        assert _finite_number(value) is False


def test_numeric_table_and_workshop_annotations_keep_distinct_values():
    from pswlib.parts import table_html

    # The previous six-significant-digit format made each of these pairs
    # indistinguishable, including values that cannot round-trip via float.
    values = [1.0000001, 1.0000002, 1234567890123456789, 1234567890123456790,
              5e-324, -0.0]
    expected = ["1.0000001", "1.0000002", "1234567890123456789",
                "1234567890123456790", "5e-324", "-0"]
    rows = [[value] for value in values]
    spec = {"columns": ["値"], "rows": rows, "foot": [values[3]]}
    original = copy.deepcopy(spec)
    rendered = table_html(spec)
    for label in expected:
        assert f'<td data-num>{label}</td>' in rendered
    assert rendered.count('<td data-num>1234567890123456790</td>') == 2
    assert spec == original

    chart = {"kind": "chart", "series": [{"label": "a", "points": [[0, value] for value in values]}],
             "threshold": {"value": values[0], "label": "境界"},
             "marks": [{"x": values[2], "y": values[1], "label": "点"}]}
    original_chart = copy.deepcopy(chart)
    html = workshop_figure_html(chart)
    for label in expected:
        assert f'<td data-num>{label}</td>' in html
    assert "境界: 1.0000001" in html
    assert "点: (1234567890123456789, 1.0000002)" in html
    assert chart == original_chart
    assert "境界: 1.0000001" in workshop_figure_html(chart, chart_html=lambda _: "<svg></svg>")

    box = {"kind": "box", "items": [{"label": "幅", "width": values[0], "height": values[1]}]}
    assert "幅 1.0000001×1.0000002" in workshop_figure_html(box)
