"""HTML Menu Elements部品の契約テスト。"""
import pytest

from pswlib.menu_elements import (fallback_menu_html, menu_bar_html,
                                  menu_elements_css, menu_elements_html,
                                  menu_elements_script, menu_validate,
                                  native_menu_html)

SPEC = {"id": "ops", "label": "⋮", "aria_label": "共通操作", "items": [
    {"type": "item", "key": "save", "label": "保存"},
    {"type": "checkbox", "key": "grid", "label": "格子を表示", "checked": True},
    {"type": "separator"},
    {"type": "radio-group", "key": "zoom", "label": "拡大", "items": [
        {"type": "radio", "key": "zoom-100", "label": "100%", "checked": True},
        {"type": "radio", "key": "zoom-125", "label": "125%"}]},
    {"type": "submenu", "key": "recent", "label": "最近使ったもの", "items": [
        {"type": "item", "key": "recent-a", "label": "a.md"},
        {"type": "item", "key": "clear", "label": "履歴を消す",
         "disabled": True}]},
    {"type": "item", "key": "about", "label": "この工房について",
     "command": "show-modal", "commandfor": "about-dialog"},
]}


def test_native_shape_is_declarative():
    html = native_menu_html(SPEC)
    assert '<button type="button" class="ui-menu-button" ' \
           'command="toggle-popover" commandfor="ops-menulist"' in html
    assert '<menulist id="ops-menulist">' in html
    assert '<menuitem data-menu-key="save">保存</menuitem>' in html
    assert '<menuitemcheckbox data-menu-key="grid" defaultchecked>' in html
    assert "<fieldset><legend>拡大</legend>" in html
    assert '<menuitemradio data-menu-key="zoom-100" defaultchecked>' in html
    assert "<submenu><menuitem>最近使ったもの</menuitem><menulist>" in html
    assert '<menuitem data-menu-key="clear" disabled>' in html
    assert 'command="show-modal" commandfor="about-dialog"' in html
    assert "<hr>" in html


def test_fallback_shape_works_without_js():
    html = fallback_menu_html(SPEC)
    assert '<details class="ui-menu-fallback">' in html
    assert '<summary aria-label="共通操作">⋮</summary>' in html
    assert '<button type="button" data-menu-key="save">保存</button>' in html
    assert '<input type="checkbox" data-menu-key="grid" checked>' in html
    assert '<input type="radio" name="ops-zoom" data-menu-key="zoom-100" checked>' in html
    assert '<details class="ui-menu-submenu"><summary>最近使ったもの</summary>' in html
    assert "menulist" not in html and "menuitem" not in html


def test_both_shapes_fallback_first():
    html = menu_elements_html(SPEC)
    assert 'data-menu-mode="fallback"' in html
    assert "<div data-menu-native hidden>" in html
    assert "<div data-menu-fallback>" in html
    # 同じkeyが両形に現れ、操作の受け口が形によらない
    assert html.count('data-menu-key="save"') == 2


def test_script_detects_and_unifies_events():
    script = menu_elements_script()
    assert "HTMLMenuListElement" in script
    assert "HTMLMenuItemElement" in script
    assert "ui-menu-command" in script
    assert 'box.dataset.menuMode = "native"' in script
    css = menu_elements_css()
    assert "menuitem:open" in css and "::checkmark" in css
    assert "[hidden]{display:none!important}" in css


def test_menu_bar_shape():
    html = menu_bar_html({"id": "bar", "label": "工房メニュー", "menus": [
        {"label": "ファイル", "items": [
            {"type": "item", "key": "new", "label": "新規"}]},
        {"label": "表示", "items": [
            {"type": "checkbox", "key": "ruler", "label": "定規"}]}]})
    assert '<menubar aria-label="工房メニュー">' in html
    assert "<submenu><menuitem>ファイル</menuitem><menulist>" in html
    assert 'class="ui-menu-bar-fallback"' in html


def test_validate_rejects_navigation_and_bad_specs():
    with pytest.raises(ValueError, match="navigation"):
        menu_validate({"id": "x", "label": "☰", "items": [
            {"type": "item", "key": "home", "label": "ホーム",
             "href": "https://example.com/"}]})
    with pytest.raises(ValueError):
        menu_validate({"id": "x", "label": "⋮", "items": [
            {"type": "item", "key": "a", "label": "甲", "onclick": "x"}]})
    with pytest.raises(ValueError, match="duplicate"):
        menu_validate({"id": "x", "label": "⋮", "items": [
            {"type": "item", "key": "a", "label": "甲"},
            {"type": "item", "key": "a", "label": "乙"}]})
    with pytest.raises(ValueError):
        menu_validate({"id": "x", "label": "⋮", "items": [
            {"type": "item", "key": "a", "label": "甲",
             "command": "show-modal"}]})
    with pytest.raises(ValueError):
        menu_validate({"id": "x", "label": "⋮", "items": [
            {"type": "radio-group", "key": "g", "label": "群", "items": [
                {"type": "radio", "key": "a", "label": "甲", "checked": True},
                {"type": "radio", "key": "b", "label": "乙", "checked": True}]}]})
    with pytest.raises(ValueError):
        menu_validate({"id": "x", "label": "⋮", "items": []})


def test_labels_are_escaped():
    html = menu_elements_html({"id": "x", "label": "⋮", "items": [
        {"type": "item", "key": "a", "label": "<b>甲</b>"}]})
    assert "<b>甲</b>" not in html
    assert "&lt;b&gt;甲&lt;/b&gt;" in html
