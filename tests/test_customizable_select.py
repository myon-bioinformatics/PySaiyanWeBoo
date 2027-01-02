"""🎛️ 本物の<select>をCSSだけで装飾する部品の契約テスト。"""
import re

import pytest

from pswlib.customizable_select import (customizable_select_css,
                                        customizable_select_html,
                                        customizable_select_validate)

SPEC = {
    "id": "fruit", "label": "果物", "selected": "mikan", "columns": 2,
    "options": [
        {"value": "ringo", "label": "りんご", "icon": "🍎", "note": "青森"},
        {"value": "mikan", "label": "みかん", "icon": "🍊"},
        {"value": "nashi", "label": "なし", "disabled": True},
    ],
}


def test_html_is_a_real_select_with_fallback_first():
    html = customizable_select_html(SPEC)
    assert '<label for="fruit">果物</label>' in html
    assert '<select class="ui-custom-select" id="fruit" name="fruit" ' \
           'data-columns="2">' in html
    # 閉じた表示はbutton+selectedcontentが担い、未対応では無視される
    assert "<button type=\"button\"><selectedcontent></selectedcontent>" \
           "</button>" in html
    # valueは常に明示し、補足文が値へ混ざらない
    assert '<option value="ringo">' in html
    assert '<option value="mikan" selected>' in html
    assert '<option value="nashi" disabled>' in html
    assert 'aria-hidden="true">🍎</span>' in html
    assert '<span class="ui-custom-select-note">青森</span>' in html
    assert "<script" not in html


def test_css_decoration_is_inside_supports_and_grid_is_open_only():
    css = customizable_select_css()
    assert "@supports (appearance:base-select){" in css
    assert ".ui-custom-select,.ui-custom-select::picker(select)" \
           "{appearance:base-select}" in css
    # グリッド指定は:open側へだけ置き、閉じた状態で一覧を描かない
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if "grid" in body:
            assert ":open" in selector, selector
    assert ".ui-custom-select:open::picker(select){display:grid;" in css
    assert '[data-columns="2"]:open::picker(select)' \
           "{grid-template-columns:repeat(2,minmax(0,1fr))}" in css
    # 閉じたボタン側では補足文を隠す
    assert "selectedcontent .ui-custom-select-note{display:none}" in css


def test_validate_normalizes_and_rejects_bad_specs():
    entry = customizable_select_validate(
        {"id": "a", "label": "A",
         "options": [{"value": "x", "label": "X"}]})
    assert entry["columns"] == 1 and entry["selected"] is None
    assert entry["options"][0]["icon"] == ""
    for bad in (
            {"id": "a", "label": "A", "options": []},
            {"id": "a", "label": "A", "selected": "y",
             "options": [{"value": "x", "label": "X"}]},
            {"id": "a", "label": "A",
             "options": [{"value": "x", "label": "X"},
                         {"value": "x", "label": "Y"}]},
            {"id": "a", "label": "A", "columns": 5,
             "options": [{"value": "x", "label": "X"}]},
            {"id": "a", "label": "A", "unknown": 1,
             "options": [{"value": "x", "label": "X"}]},
            {"id": "a b", "label": "A",
             "options": [{"value": "x", "label": "X"}]},
    ):
        with pytest.raises(ValueError):
            customizable_select_validate(bad)


def test_html_escapes_text_and_values():
    html = customizable_select_html(
        {"id": "a", "label": "<b>", "options": [
            {"value": 'x"', "label": "<i>", "note": "<u>"}]})
    assert "<b>" not in html and "<i>" not in html and "<u>" not in html
    assert 'value="x&quot;"' in html
