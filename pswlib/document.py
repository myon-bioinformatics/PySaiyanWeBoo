"""📄 TOONで速やかに書ける印刷文書の汎用部品（stdlibのみ、新規依存なし）。

責務分離: 本文ブロック（見出し・段落・表・コード・注意書き・チェックリスト等）は
既存のpageブロック（``pswlib.page.page_fragment``）が正本であり、本部品は
再実装しない。本部品が担うのは文書の外枠だけである: 題名・副題・日付の
表紙部、A4等の用紙と余白、改ページ、出典一覧、印刷用CSS（@page・
ページ番号・改ページ制御）。レイアウトは特定文書の完全再現ではなく、
チェックリストや手順書に使い回せる汎用的な型である。

書き方はTOONでも辞書でもよい::

    document:
      title: 導入チェックリスト
      subtitle: 確認しながら進めるための手順
      date: 2027年1月2日
      blocks[3]:
        - type: heading
          text: 1. 準備
        - type: checklist
          title: 最終チェック
          items[1]{text,checked}:
            確認した,false
        - type: sources
          items[1]{label,href}:
            公式ドキュメント,https://example.com/docs

``blocks`` の中身は既存pageブロックに加え、文書専用の2種を受け付ける:
``page-break``（改ページ）と ``sources``（出典一覧、itemsは
{label, href, note}）。それ以外の検証はpageブロック側に委ねる。
"""
from __future__ import annotations

from html import escape
from typing import Any

__all__ = ["document_css", "document_from_toon", "document_html",
           "document_toon", "document_validate"]

_SIZES = ("A4", "A5", "letter")
_FIELDS = {"title", "subtitle", "date", "lang", "page", "blocks"}
_PAGE_FIELDS = {"size", "margin_mm"}


def _text(value: Any, name: str, *, limit: int = 300, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit \
            or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise ValueError(f"{name} is text of up to {limit} characters"
                         + (" (required)" if required else ""))
    return value


def document_validate(spec: Any) -> dict[str, Any]:
    """📄 文書specの外枠を検証し、正規化した辞書を返す。本文はpage側が検証する。"""
    if isinstance(spec, dict) and set(spec) == {"document"}:
        spec = spec["document"]
    if not isinstance(spec, dict) or set(spec) - _FIELDS:
        raise ValueError(f"a document has {', '.join(sorted(_FIELDS))}")
    page = spec.get("page") or {}
    if not isinstance(page, dict) or set(page) - _PAGE_FIELDS:
        raise ValueError("page has size and margin_mm")
    size = page.get("size", "A4")
    if size not in _SIZES:
        raise ValueError(f"page size is one of {', '.join(_SIZES)}")
    margin = page.get("margin_mm", 18)
    if type(margin) not in (int, float) or not 5 <= margin <= 40:
        raise ValueError("margin_mm is a number from 5 to 40")
    blocks = spec.get("blocks")
    if not isinstance(blocks, list) or not blocks or len(blocks) > 500:
        raise ValueError("blocks is a list of 1..500 entries")
    for block in blocks:
        if not isinstance(block, dict) or not isinstance(block.get("type"), str):
            raise ValueError("a block is an object with a type")
        if block["type"] == "page-break" and set(block) - {"type"}:
            raise ValueError("a page-break block has only type")
        if block["type"] == "sources":
            _sources(block)  # 検証のみ。描画はdocument_html側
    lang = _text(spec.get("lang", "ja"), "lang", limit=20, required=True)
    return {"title": _text(spec.get("title"), "title", required=True),
            "subtitle": _text(spec.get("subtitle"), "subtitle", limit=1000),
            "date": _text(spec.get("date"), "date", limit=100),
            "lang": lang, "page": {"size": size, "margin_mm": margin},
            "blocks": blocks}


def _sources(block: dict[str, Any]) -> list[dict[str, str]]:
    if set(block) - {"type", "title", "items"}:
        raise ValueError("a sources block has title and items")
    items = block.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError("sources items is a list of 1..100 entries")
    out = []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"label", "href", "note"}:
            raise ValueError("a source has label, href and note")
        href = _text(item.get("href"), "source href", limit=2048, required=True)
        if not href.startswith("https://") or any(c.isspace() for c in href):
            raise ValueError("a source href is an HTTPS URL without spaces")
        out.append({"label": _text(item.get("label", href), "source label", required=True),
                    "href": href, "note": _text(item.get("note"), "source note", limit=500)})
    return out


def document_css(size: str = "A4", margin_mm: float = 18) -> str:
    """📄 文書の型のCSS: 画面では用紙らしく、印刷では@pageと改ページ制御が効く。"""
    if size not in _SIZES or type(margin_mm) not in (int, float) or not 5 <= margin_mm <= 40:
        raise ValueError("size and margin_mm follow document_validate")
    return (
        f"@page{{size:{size};margin:{margin_mm:g}mm;"
        "@bottom-center{content:counter(page) \" / \" counter(pages);font-size:9pt;color:#666}}"
        ".ui-document{max-width:46rem;margin:auto;padding:2rem 1.25rem;line-height:1.75}"
        ".ui-document-head{border-bottom:2px solid currentColor;padding-bottom:.75rem;margin-bottom:1.25rem}"
        ".ui-document-head h1{font-size:1.6rem;line-height:1.35;margin:0 0 .4rem}"
        ".ui-document-subtitle{margin:0;opacity:.8}"
        ".ui-document-date{margin:.4rem 0 0;font-size:.9em;opacity:.7}"
        ".ui-document h2,.ui-document h3{break-after:avoid}"
        ".ui-document thead th{background:var(--ui-panel,#f2f2f2)}"
        ".ui-document tbody tr:nth-child(even){background:color-mix(in srgb,var(--ui-panel,#f2f2f2) 55%,transparent)}"
        "@supports (color:alpha(from red / 50%)){.ui-document tbody tr:nth-child(even){background:alpha(from var(--ui-panel,#f2f2f2) / 55%)}}"
        ".ui-document .ui-checklist,.ui-document table,.ui-document pre{break-inside:avoid}"
        ".ui-document-break{break-after:page;border:0;margin:0}"
        ".ui-document-sources{font-size:.9em;border-top:1px solid #999;margin-top:2rem;padding-top:.75rem}"
        ".ui-document-sources ul{padding-left:1.2rem}"
        "@media print{.ui-document{max-width:none;padding:0}}"
    )


def _body_html(blocks: list[dict[str, Any]]) -> tuple[str, str]:
    """本文を描く。page-break/sourcesは文書側、それ以外はpage_fragmentへ委ねる。"""
    from pswlib.page import page_fragment, page_fragment_css

    parts: list[str] = []
    chunk: list[dict[str, Any]] = []

    def flush() -> None:
        if chunk:
            parts.append(page_fragment(chunk))
            chunk.clear()

    for block in blocks:
        if block["type"] == "page-break":
            flush()
            parts.append('<hr class="ui-document-break" aria-hidden="true">')
        elif block["type"] == "sources":
            flush()
            title = _text(block.get("title", "出典"), "sources title", limit=100, required=True)
            rows = "".join(
                f'<li>{escape(s["label"])} <a href="{escape(s["href"], quote=True)}">'
                f'{escape(s["href"])}</a>'
                + (f'（{escape(s["note"])}）' if s["note"] else "") + "</li>"
                for s in _sources(block))
            parts.append(f'<footer class="ui-document-sources"><h2>{escape(title)}</h2>'
                         f"<ul>{rows}</ul></footer>")
        else:
            chunk.append(block)
    flush()
    body = "".join(parts)
    return body, page_fragment_css(body)


def document_html(spec: Any, *, theme: str = "modern") -> str:
    """📄 文書specから、印刷できる完結したHTML文書を返す。"""
    doc = document_validate(spec)
    from pswlib.theme import core_css

    body, fragment_css = _body_html(doc["blocks"])
    head = (f'<header class="ui-document-head"><h1>{escape(doc["title"])}</h1>'
            + (f'<p class="ui-document-subtitle">{escape(doc["subtitle"])}</p>'
               if doc["subtitle"] else "")
            + (f'<p class="ui-document-date">{escape(doc["date"])}</p>' if doc["date"] else "")
            + "</header>")
    css = core_css(theme) + fragment_css + document_css(doc["page"]["size"],
                                                        doc["page"]["margin_mm"])
    return ("<!doctype html>\n"
            f'<html lang="{escape(doc["lang"], quote=True)}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(doc['title'])}</title><style>{css}</style></head>"
            f'<body data-ui-theme="{escape(theme, quote=True)}">'
            f'<main class="ui-document">{head}{body}</main></body></html>\n')


def document_from_toon(text: str, *, theme: str = "modern") -> str:
    """📄 TOONテキストの文書specからHTML文書を返す。読み取りは既存コーデックへ委ねる。"""
    if not isinstance(text, str) or len(text.encode("utf-8")) > 256 * 1024:
        raise ValueError("document TOON is text of up to 256 KiB")
    import pswlib  # 🏷 a source checkout finds the held ironlib through pswlib
    from ironlib.json_structure import parse_json_or_toon

    return document_html(parse_json_or_toon(text), theme=theme)


def document_toon(spec: Any) -> str:
    """📄 文書specをTOONテキストへ生成する。読み戻し一致はtoon_viewが検証する。"""
    from pswlib.toon_view import toon_text

    return toon_text(document_validate(spec), root="document")
