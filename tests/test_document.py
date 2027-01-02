"""📄 TOONで書ける印刷文書の汎用部品の契約テスト。"""
import pytest

from pswlib.document import (document_css, document_from_toon, document_html,
                             document_toon, document_validate)

SPEC = {
    "title": "導入チェックリスト",
    "subtitle": "確認しながら進めるための手順",
    "date": "2027年1月2日",
    "blocks": [
        {"type": "heading", "text": "1. 準備"},
        {"type": "text", "text": "置き場を決めてから入れる。"},
        {"type": "table", "headers": ["OS", "置き場"],
         "rows": [["Linux", "~/.cache/app"], ["Windows", "%USERPROFILE%\\app"]]},
        {"type": "notice", "title": "約束", "text": "入れる場所と探す場所をそろえる。",
         "tone": "warn"},
        {"type": "output", "text": "app --version"},
        {"type": "page-break"},
        {"type": "checklist", "title": "最終チェック",
         "items": [{"text": "版を表示した", "checked": False},
                   {"text": "置き場が一致している", "checked": True}]},
        {"type": "sources", "items": [
            {"label": "公式ドキュメント", "href": "https://example.com/docs",
             "note": "2027年1月2日確認"}]},
    ],
}


def test_document_html_has_cover_body_break_and_sources():
    html = document_html(SPEC)
    assert "<title>導入チェックリスト</title>" in html
    assert 'class="ui-document-head"' in html
    assert "確認しながら進めるための手順" in html
    assert "置き場を決めてから入れる。" in html
    assert 'class="ui-document-break"' in html
    assert "https://example.com/docs" in html
    assert "@page{size:A4;margin:18mm" in html
    assert "counter(page)" in html
    # 表はヘッダと交互行に薄く色付けする
    assert ".ui-document thead th{background:" in html
    assert ".ui-document tbody tr:nth-child(even)" in html


def test_document_toon_round_trips_and_renders():
    text = document_toon(SPEC)
    assert text.startswith("document:")
    html = document_from_toon(text)
    assert "導入チェックリスト" in html
    assert "最終チェック" in html


def test_document_validate_defaults_and_rejects():
    doc = document_validate({"title": "題", "blocks": [{"type": "text", "text": "本文"}]})
    assert doc["page"] == {"size": "A4", "margin_mm": 18,
                           "number_position": "bottom-center",
                           "number_format": "fraction",
                           "first_page_number": True, "running_title": ""}
    assert doc["lang"] == "ja"
    for bad in ({"blocks": [{"type": "text", "text": "x"}]},
                {"title": "題", "blocks": []},
                {"title": "題", "page": {"size": "B5"},
                 "blocks": [{"type": "text", "text": "x"}]},
                {"title": "題", "blocks": [{"type": "page-break", "text": "x"}]},
                {"title": "題", "blocks": [{"type": "sources", "items": [
                    {"label": "x", "href": "http://example.com"}]}]},
                {"title": "題", "unknown": 1,
                 "blocks": [{"type": "text", "text": "x"}]}):
        with pytest.raises(ValueError):
            document_validate(bad)


def test_document_css_validates_page():
    assert "size:letter" in document_css("letter", 12)
    with pytest.raises(ValueError):
        document_css("B5")
    with pytest.raises(ValueError):
        document_css("A4", 100)


def test_document_escapes_title_and_sources():
    html = document_html({"title": "<script>alert(1)</script>",
                          "blocks": [{"type": "text", "text": "本文"}]})
    assert "<script>alert(1)</script>" not in html


def test_document_page_number_margin_boxes():
    # 既定は下辺中央に「現在のページ / 総ページ数」
    css = document_css()
    assert '@bottom-center{content:counter(page) " / " counter(pages)' in css
    # 配置と書式を選べる
    css = document_css(number_position="bottom-right", number_format="page")
    assert "@bottom-right{content:counter(page);" in css
    assert "counter(pages)" not in css
    css = document_css(number_format="of")
    assert 'counter(pages) "ページ"' in css
    # 番号なし・表紙抑制・両面外側・見出し
    assert "counter(page)" not in document_css(number_position="none")
    css = document_css(first_page_number=False)
    assert "@page:first{@bottom-center{content:none}}" in css
    css = document_css(number_position="bottom-outer")
    assert "@page:left{@bottom-left{content:" in css
    assert "@page:right{@bottom-right{content:" in css
    css = document_css(running_title='題 "x"')
    assert '@top-right{content:"題 \\"x\\""' in css
    for bad in ({"number_position": "middle"}, {"number_format": "roman"},
                {"first_page_number": "no"}):
        with pytest.raises(ValueError):
            document_css(**bad)
        with pytest.raises(ValueError):
            document_validate({"title": "題", "page": bad,
                               "blocks": [{"type": "text", "text": "x"}]})
