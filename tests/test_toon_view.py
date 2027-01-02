"""📜 カード／TOON表示切替の汎用部品の契約テスト。"""
import pytest

from pswlib.toon_view import toon_text, toon_view_html

DATA = {"updated": "1月2日", "needs_you": 2,
        "items": [{"title": "契約の切替", "status": "あなた待ち", "date": "1月31日"},
                  {"title": "設定の選択", "status": "進行中", "date": "1月3日"}]}


def test_toon_text_round_trips_with_root():
    text = toon_text(DATA, root="dashboard")
    assert text.startswith("dashboard:")
    assert "契約の切替" in text


def test_toon_text_rejects_unrepresentable_data():
    with pytest.raises(ValueError):
        toon_text({"pair": (1, 2)})


def test_toon_view_html_has_toggle_panels_and_copy():
    html = toon_view_html("<p>カード</p>", DATA, root="dashboard")
    assert 'data-toon-view-mode="card"' in html
    assert 'data-toon-view-mode="toon"' in html
    assert 'data-toon-view-panel="card"' in html
    assert 'data-toon-view-panel="toon"' in html
    assert "data-toon-view-copy" in html
    assert "navigator.clipboard" in html
    assert "契約の切替" in html
    # fallback-first: JSなしでも両パネルが読める (hidden属性を焼き込まない)
    assert "hidden" not in html.split("<script")[0]


def test_toon_view_html_escapes_toon_text():
    html = toon_view_html("<p>x</p>", {"note": "<script>alert(1)</script>"})
    assert "<script>alert(1)</script>" not in html.split("data-toon-view-panel=\"toon\"")[1].split("<script")[0]


def test_toon_view_html_validates_arguments():
    with pytest.raises(ValueError):
        toon_view_html("", DATA)
    with pytest.raises(ValueError):
        toon_view_html("<p>x</p>", DATA, initial="both")
    with pytest.raises(ValueError):
        toon_view_html("<p>x</p>", DATA, element_id="1bad")
