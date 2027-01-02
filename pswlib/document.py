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
_FIELDS = {"title", "subtitle", "date", "author", "version", "lang", "accent", "density", "page", "blocks"}
_ACCENTS = {"none": "currentColor", "blue": "#2563eb", "green": "#15803d", "amber": "#b45309", "rose": "#be123c"}
_DENSITIES = {"normal": "1.75", "compact": "1.5", "roomy": "1.95"}
_PAGE_FIELDS = {"size", "margin_mm", "number_position", "number_format",
                "first_page_number", "running_title"}
# @page余白ボックス16種。対応はChrome/Edge 131以降のみで、
# Firefox/Safariでは余白が空く (番号が必須の文書はChromeでPDF化して配る)。
_MARGIN_BOXES = (
    "top-left-corner", "top-left", "top-center", "top-right",
    "top-right-corner", "right-top", "right-middle", "right-bottom",
    "bottom-right-corner", "bottom-right", "bottom-center", "bottom-left",
    "bottom-left-corner", "left-bottom", "left-middle", "left-top")
_NUMBER_POSITIONS = _MARGIN_BOXES + ("bottom-outer", "top-outer", "none")
_NUMBER_FORMATS = ("fraction", "page", "of")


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
    number_position = page.get("number_position", "bottom-center")
    if number_position not in _NUMBER_POSITIONS:
        raise ValueError("number_position is a margin box, bottom-outer, "
                         "top-outer or none")
    number_format = page.get("number_format", "fraction")
    if number_format not in _NUMBER_FORMATS:
        raise ValueError("number_format is fraction, page or of")
    first_page_number = page.get("first_page_number", True)
    if type(first_page_number) is not bool:
        raise ValueError("first_page_number is a boolean")
    running_title = _text(page.get("running_title"), "running_title",
                          limit=200)
    blocks = spec.get("blocks")
    if not isinstance(blocks, list) or not blocks or len(blocks) > 500:
        raise ValueError("blocks is a list of 1..500 entries")
    for block in blocks:
        if not isinstance(block, dict) or not isinstance(block.get("type"), str):
            raise ValueError("a block is an object with a type")
        if block["type"] == "page-break" and set(block) - {"type"}:
            raise ValueError("a page-break block has only type")
        if block["type"] == "toc" and set(block) - {"type", "title"}:
            raise ValueError("a toc block has only type and title")
        _layout_block(block)
        if block["type"] == "sources":
            _sources(block)  # 検証のみ。描画はdocument_html側
    lang = _text(spec.get("lang", "ja"), "lang", limit=20, required=True)
    accent = spec.get("accent", "none")
    if accent not in _ACCENTS:
        raise ValueError(f"accent is one of {', '.join(_ACCENTS)}")
    density = spec.get("density", "normal")
    if density not in _DENSITIES:
        raise ValueError(f"density is one of {', '.join(_DENSITIES)}")
    return {"title": _text(spec.get("title"), "title", required=True),
            "subtitle": _text(spec.get("subtitle"), "subtitle", limit=1000),
            "date": _text(spec.get("date"), "date", limit=100),
            "author": _text(spec.get("author"), "author", limit=100),
            "version": _text(spec.get("version"), "version", limit=50),
            "accent": accent, "density": density,
            "lang": lang, "page": {"size": size, "margin_mm": margin,
                               "number_position": number_position,
                               "number_format": number_format,
                               "first_page_number": first_page_number,
                               "running_title": running_title},
            "blocks": blocks}


def _nested(block, name):
    inner = block.get("blocks")
    if not isinstance(inner, list) or not 1 <= len(inner) <= 100:
        raise ValueError(f"{name} blocks is a list of 1..100 entries")
    for b in inner:
        if not isinstance(b, dict) or not isinstance(b.get("type"), str):
            raise ValueError("a block is an object with a type")
        _layout_block(b)
    return inner


def _layout_block(block):
    """表現・レイアウト専用ブロックの外枠だけ検証する。本文はpage側が検証する。"""
    kind = block["type"]
    if kind == "quote":
        if set(block) - {"type", "text", "cite"}:
            raise ValueError("a quote block has text and cite")
        _text(block.get("text"), "quote text", limit=2000, required=True)
        _text(block.get("cite"), "quote cite", limit=300)
    elif kind == "figure":
        if set(block) - {"type", "caption", "blocks", "align"}:
            raise ValueError("a figure block has caption, blocks and align")
        _text(block.get("caption"), "figure caption", limit=500)
        if block.get("align", "center") not in ("left", "center", "right"):
            raise ValueError("figure align is left, center or right")
        _nested(block, "figure")
    elif kind == "columns":
        if set(block) - {"type", "blocks", "count"}:
            raise ValueError("a columns block has blocks and count")
        if block.get("count", 2) not in (2, 3):
            raise ValueError("columns count is 2 or 3")
        _nested(block, "columns")
    elif kind == "keep":
        if set(block) - {"type", "blocks"}:
            raise ValueError("a keep block has only blocks")
        _nested(block, "keep")
    elif kind == "notes":
        if set(block) - {"type", "title", "items"}:
            raise ValueError("a notes block has title and items")
        items = block.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 100:
            raise ValueError("notes items is a list of 1..100 entries")
        for item in items:
            _text(item, "note", limit=1000, required=True)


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


def _number_content(number_format: str) -> str:
    if number_format == "page":
        return "counter(page)"
    if number_format == "of":
        return 'counter(page) " / " counter(pages) "ページ"'
    return 'counter(page) " / " counter(pages)'


def document_css(size: str = "A4", margin_mm: float = 18, *,
                 number_position: str = "bottom-center",
                 number_format: str = "fraction",
                 first_page_number: bool = True,
                 running_title: str = "",
                 accent: str = "none", density: str = "normal") -> str:
    """📄 文書の型のCSS: 画面では用紙らしく、印刷では@pageと改ページ制御が効く。

    ページ番号は@page余白ボックスへ counter(page)/counter(pages) を置く。
    対応はChrome/Edge 131以降のみで、Firefox/Safariでは余白が空く。
    番号が必須の文書はChromeでPDF化して配ること。
    """
    if size not in _SIZES or type(margin_mm) not in (int, float) or not 5 <= margin_mm <= 40 \
            or accent not in _ACCENTS or density not in _DENSITIES:
        raise ValueError("size, margin_mm, accent and density follow document_validate")
    if number_position not in _NUMBER_POSITIONS:
        raise ValueError("number_position follows document_validate")
    if number_format not in _NUMBER_FORMATS:
        raise ValueError("number_format follows document_validate")
    if type(first_page_number) is not bool:
        raise ValueError("first_page_number is a boolean")
    running_title = _text(running_title, "running_title", limit=200)
    content = _number_content(number_format)
    style = "font-size:9pt;color:#666"
    boxes = ""
    if number_position in _MARGIN_BOXES:
        boxes += f"@{number_position}{{content:{content};{style}}}"
    if running_title:
        title_css = running_title.replace("\\", "\\\\").replace('"', '\\"')
        boxes += f'@top-right{{content:"{title_css}";{style}}}'
    page_rule = f"@page{{size:{size};margin:{margin_mm:g}mm;{boxes}}}"
    if number_position in ("bottom-outer", "top-outer"):
        side = number_position.split("-")[0]
        page_rule += (f"@page:left{{@{side}-left{{content:{content};{style}}}}}"
                      f"@page:right{{@{side}-right{{content:{content};{style}}}}}")
    if not first_page_number and number_position != "none":
        if number_position in _MARGIN_BOXES:
            page_rule += f"@page:first{{@{number_position}{{content:none}}}}"
        else:
            side = number_position.split("-")[0]
            page_rule += (f"@page:first{{@{side}-left{{content:none}}"
                          f"@{side}-right{{content:none}}}}")
    return (
        page_rule +
        f".ui-document{{max-width:46rem;margin:auto;padding:2rem 1.25rem;line-height:{_DENSITIES[density]};--ui-document-accent:{_ACCENTS[accent]}}}"
        ".ui-document-head{border-bottom:2px solid var(--ui-document-accent);padding-bottom:.75rem;margin-bottom:1.25rem}"
        ".ui-document-head h1{font-size:1.6rem;line-height:1.35;margin:0 0 .4rem}"
        ".ui-document-subtitle{margin:0;opacity:.8}"
        ".ui-document-date{margin:.4rem 0 0;font-size:.9em;opacity:.7}"
        ".ui-document h2,.ui-document h3{break-after:avoid}"
        ".ui-document thead th{background:var(--ui-panel,#f2f2f2)}"
        ".ui-document tbody tr:nth-child(even){background:color-mix(in srgb,var(--ui-panel,#f2f2f2) 55%,transparent)}"
        "@supports (color:alpha(from red / 50%)){.ui-document tbody tr:nth-child(even){background:alpha(from var(--ui-panel,#f2f2f2) / 55%)}}"
        ".ui-document .ui-checklist,.ui-document table,.ui-document pre{break-inside:avoid}"
        ".ui-document-break{break-after:page;border:0;margin:0}"
        ".ui-document-toc{border:1px solid #999;padding:.75rem 1rem;margin:1rem 0}"
        ".ui-document-toc ol{margin:.4rem 0;padding-left:1.4rem}"
        ".ui-document-meta{margin:.4rem 0 0;font-size:.9em;opacity:.7}"
        ".ui-document-quote{border-left:3px solid var(--ui-document-accent);margin:1rem 0;padding:.25rem 0 .25rem 1rem}"
        ".ui-document-quote cite{display:block;font-size:.9em;opacity:.7;margin-top:.4rem}"
        ".ui-document-figure{margin:1rem 0;break-inside:avoid}"
        ".ui-document-figure figcaption{font-size:.9em;opacity:.75;margin-top:.4rem}"
        ".ui-document-columns{column-gap:2rem}"
        ".ui-document-columns-2{columns:2}.ui-document-columns-3{columns:3}"
        "@media(max-width:40rem){.ui-document-columns{columns:1}}"
        ".ui-document-keep{break-inside:avoid}"
        ".ui-document-notes{font-size:.9em;border-top:1px solid #999;margin-top:1.5rem;padding-top:.5rem}"
        ".ui-document h2,.ui-document h3{scroll-margin-top:1rem}"
        ".ui-document-toc a{color:inherit}"
        ".ui-document-sources{font-size:.9em;border-top:1px solid #999;margin-top:2rem;padding-top:.75rem}"
        ".ui-document-sources ul{padding-left:1.2rem}"
        "@media print{.ui-document{max-width:none;padding:0}}"
    )


def _body_html(blocks: list[dict[str, Any]]) -> tuple[str, str]:
    """本文を描く。page-break/sourcesは文書側、それ以外はpage_fragmentへ委ねる。"""
    from pswlib.page import page_fragment, page_fragment_css

    parts: list[str] = []
    chunk: list[dict[str, Any]] = []
    heading_no = 0

    def flush() -> None:
        if chunk:
            parts.append(page_fragment(chunk))
            chunk.clear()

    for block in blocks:
        if block["type"] == "page-break":
            flush()
            parts.append('<hr class="ui-document-break" aria-hidden="true">')
        elif block["type"] == "toc":
            flush()
            title = _text(block.get("title", "目次"), "toc title", limit=100, required=True)
            heads = [b["text"] for b in blocks if b.get("type") == "heading"
                     and isinstance(b.get("text"), str)]
            rows = "".join(f'<li><a href="#doc-h-{i}">{escape(h)}</a></li>'
                           for i, h in enumerate(heads, 1))
            parts.append(f'<nav class="ui-document-toc"><b>{escape(title)}</b><ol>{rows}</ol></nav>')
        elif block["type"] == "heading":
            flush(); heading_no += 1
            level = block.get("level", 2)
            if type(level) is not int or not 1 <= level <= 6:
                raise ValueError("heading level is 1..6")
            text = _text(block.get("text"), "heading text", limit=500, required=True)
            parts.append(f'<h{level} id="doc-h-{heading_no}">{escape(text)}</h{level}>')
        elif block["type"] == "quote":
            flush()
            cite = _text(block.get("cite"), "quote cite", limit=300)
            parts.append('<blockquote class="ui-document-quote">'
                         + "".join(f"<p>{escape(x)}</p>" for x in
                                   _text(block.get("text"), "quote text", limit=2000, required=True).split("\n\n"))
                         + (f"<cite>{escape(cite)}</cite>" if cite else "") + "</blockquote>")
        elif block["type"] in ("figure", "columns", "keep"):
            flush()
            inner, _css = _body_html(_nested(block, block["type"]))
            if block["type"] == "figure":
                cap = _text(block.get("caption"), "figure caption", limit=500)
                align = block.get("align", "center")
                parts.append(f'<figure class="ui-document-figure" style="text-align:{align}">{inner}'
                             + (f"<figcaption>{escape(cap)}</figcaption>" if cap else "") + "</figure>")
            elif block["type"] == "columns":
                parts.append(f'<div class="ui-document-columns ui-document-columns-{block.get("count", 2)}">{inner}</div>')
            else:
                parts.append(f'<div class="ui-document-keep">{inner}</div>')
        elif block["type"] == "notes":
            flush()
            title = _text(block.get("title", "注"), "notes title", limit=100, required=True)
            rows = "".join(f"<li>{escape(x)}</li>" for x in block["items"])
            parts.append(f'<section class="ui-document-notes"><b>{escape(title)}</b><ol>{rows}</ol></section>')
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
            + (f'<p class="ui-document-meta">{escape(" / ".join(x for x in (doc["author"], doc["version"]) if x))}</p>'
               if doc["author"] or doc["version"] else "")
            + "</header>")
    page = doc["page"]
    css = core_css(theme) + fragment_css + document_css(
        page["size"], page["margin_mm"],
        number_position=page["number_position"],
        number_format=page["number_format"],
        first_page_number=page["first_page_number"],
        running_title=page["running_title"],
        accent=doc["accent"], density=doc["density"])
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
