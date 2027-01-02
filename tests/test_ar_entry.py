"""AR入口部品（USDZリンク／WebXR分岐）の契約テスト。"""
import pytest

from pswlib.ar_entry import (ar_entry_css, ar_entry_html, ar_entry_route,
                             ar_entry_script, ar_entry_validate)

SPEC = {"id": "room-ar", "label": "実空間に置く", "items": [
    {"key": "workspace", "label": "作業空間",
     "usdz": "models/workspace.usdz", "note": "机の上に置く大きさ"},
    {"key": "chair", "label": "椅子",
     "usdz": "https://example.com/models/chair.usdz",
     "image": "models/chair.png"},
    {"key": "live", "label": "その場で開く"},
]}


def test_usdz_links_are_listed_fallback_first():
    html = ar_entry_html(SPEC)
    assert 'data-ar-mode="fallback"' in html
    # iPhone・iPad Safari向け: rel=arリンクが並び、中に<img>がある
    assert '<a class="ui-ar-usdz" rel="ar" data-ar-key="workspace" ' \
           'href="models/workspace.usdz"><img ' in html
    assert 'href="https://example.com/models/chair.usdz"' in html
    assert 'src="models/chair.png"' in html
    # WebXRボタンは判定前は隠れている（JS無しではUSDZリンクだけが働く）
    assert html.count('class="ui-ar-webxr"') == 3
    assert html.count("hidden>") == 3
    assert "机の上に置く大きさ" in html


def test_route_order_is_quick_look_first():
    assert ar_entry_route(True, True) == "quick-look"
    assert ar_entry_route(True, False) == "quick-look"
    assert ar_entry_route(False, True) == "webxr"
    assert ar_entry_route(False, False) == "download"
    with pytest.raises(ValueError):
        ar_entry_route("yes", False)


def test_script_detects_and_unifies_events():
    script = ar_entry_script()
    assert 'relList?.supports?.("ar")' in script
    assert 'isSessionSupported?.("immersive-ar")' in script
    assert '"ui-ar-enter"' in script
    assert 'apply(box, "quick-look")' in script
    assert 'apply(box, "webxr")' in script
    # セッションは開かない（呼び出し側の責務）
    assert "requestSession" not in script
    css = ar_entry_css()
    assert "[hidden]{display:none!important}" in css
    assert "data-ar-mode=webxr" in css


def test_validate_rejects_bad_specs():
    with pytest.raises(ValueError, match="duplicate"):
        ar_entry_validate({"id": "x", "items": [
            {"key": "a", "label": "甲", "usdz": "a.usdz"},
            {"key": "a", "label": "乙", "usdz": "b.usdz"}]})
    with pytest.raises(ValueError, match=r"\.usdz"):
        ar_entry_validate({"id": "x", "items": [
            {"key": "a", "label": "甲", "usdz": "a.glb"}]})
    with pytest.raises(ValueError):
        ar_entry_validate({"id": "x", "items": [
            {"key": "a", "label": "甲",
             "usdz": "javascript:alert(1).usdz"}]})
    with pytest.raises(ValueError):
        ar_entry_validate({"id": "x", "items": [
            {"key": "a", "label": "甲", "usdz": "http://example.com/a.usdz"}]})
    with pytest.raises(ValueError, match="image"):
        ar_entry_validate({"id": "x", "items": [
            {"key": "a", "label": "甲", "image": "a.png"}]})
    with pytest.raises(ValueError):
        ar_entry_validate({"id": "x", "items": []})


def test_labels_are_escaped():
    html = ar_entry_html({"id": "x", "items": [
        {"key": "a", "label": "<b>甲</b>", "usdz": "a.usdz"}]})
    assert "<b>甲</b>" not in html
    assert "&lt;b&gt;甲&lt;/b&gt;" in html
