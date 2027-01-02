"""📚 ファイル変換と入出力の汎用部品（stdlibのみ、新規依存なし）。

記事や文書をEPUB等へ変換し、ファイルとして受け渡す場面（例: EPUBを
Kindle専用メールアドレスへ添付して送る）の共通部分だけを担う。

責務分離:
- 変換の中身: 本部品の ``convert_document`` が、検証済みの文書spec
  （題名・著者・言語・章の平文）からEPUB / HTML / Markdown / 平文の
  バイト列を作る。EPUBは標準ライブラリのzipで組み立てる
  （mimetypeを先頭に無圧縮で置くEPUBの約束を守る）。
- 入力の読み取り: 呼び出し側がファイルや記事本文を読み、章の平文へ
  ほどいてspecに渡す。本部品は外部取得も要約もしない。
- 受け渡し: ダウンロード・共有・添付送信は呼び出し側の責務である。
  本部品は変換結果のバイト列と、ファイル名・MIME型・拡張子の対応表を
  渡すだけであり、メール送信は行わない。
- 操作可否: ``file_convert_state`` が状態（未入力・未対応形式・
  サイズ超過・変換中・変換済み・失敗）から、変換／ダウンロード／
  共有ボタンの非活性と理由文を決める正本である。HTML側は初期状態を
  非活性で出し、スクリプトが同じ規則で切り替える。理由は
  ``aria-describedby`` でボタンへ結び、非活性の理由が見えるようにする。

限界: 実ブラウザでのファイル選択・ダウンロード・共有と、実Kindleへの
送信・表示は未確認である。章本文は平文として扱い、段落は空行で分ける。
"""
from __future__ import annotations

import hashlib
import io
import zipfile
from html import escape
from typing import Any

__all__ = ["FORMATS", "convert_document", "document_validate",
           "file_convert_css", "file_convert_html", "file_convert_script",
           "file_convert_state", "output_filename"]

# 形式の対応表が正本。入力として受け付ける拡張子と、出力のMIME型を持つ。
FORMATS: dict[str, dict[str, Any]] = {
    "epub": {"label": "EPUB", "extension": ".epub",
             "mime": "application/epub+zip", "input": True, "output": True},
    "html": {"label": "HTML", "extension": ".html",
             "mime": "text/html", "input": True, "output": True},
    "markdown": {"label": "Markdown", "extension": ".md",
                 "mime": "text/markdown", "input": True, "output": True},
    "text": {"label": "テキスト", "extension": ".txt",
             "mime": "text/plain", "input": True, "output": True},
    "toon": {"label": "TOON", "extension": ".toon",
             "mime": "text/plain", "input": True, "output": False},
    "pdf": {"label": "PDF", "extension": ".pdf",
            "mime": "application/pdf", "input": True, "output": False},
}
_MAX_CHAPTERS = 200
_MAX_TEXT = 2_000_000
_STATES = ("no-input", "unsupported", "too-large", "ready-input",
           "converting", "converted", "error")


def _text(value: Any, name: str, *, limit: int, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) \
            or len(value) > limit \
            or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise ValueError(f"{name} is text of up to {limit} characters"
                         + (" (required)" if required else ""))
    return value


def document_validate(spec: Any) -> dict[str, Any]:
    """📚 文書specを検証し、正規化した辞書を返す。"""
    if not isinstance(spec, dict) or set(spec) - {"title", "author", "lang",
                                                 "chapters"}:
        raise ValueError("a document has title, author, lang and chapters")
    chapters = spec.get("chapters")
    if not isinstance(chapters, list) or not chapters \
            or len(chapters) > _MAX_CHAPTERS:
        raise ValueError(f"chapters is a list of 1 to {_MAX_CHAPTERS} chapters")
    total = 0
    normalised = []
    for chapter in chapters:
        if not isinstance(chapter, dict) \
                or set(chapter) - {"title", "text"}:
            raise ValueError("a chapter has title and text")
        text = _text(chapter.get("text"), "chapter text",
                     limit=_MAX_TEXT, required=True)
        total += len(text)
        if total > _MAX_TEXT:
            raise ValueError(f"chapter text totals up to {_MAX_TEXT} characters")
        normalised.append({
            "title": _text(chapter.get("title"), "chapter title", limit=300),
            "text": text,
        })
    lang = _text(spec.get("lang") or "ja", "lang", limit=35, required=True)
    return {
        "title": _text(spec.get("title"), "title", limit=300, required=True),
        "author": _text(spec.get("author"), "author", limit=300),
        "lang": lang,
        "chapters": normalised,
    }


def output_filename(title: str, output_format: str) -> str:
    """📚 題名と出力形式から安全なファイル名を作る。"""
    if output_format not in FORMATS or not FORMATS[output_format]["output"]:
        raise ValueError(f"unsupported output format: {output_format}")
    stem = "".join(c if c.isalnum() or c in "-_" else "-"
                   for c in title.strip()).strip("-")[:80] or "document"
    return stem + FORMATS[output_format]["extension"]


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in text.replace("\r\n", "\n").split("\n\n")
            if p.strip()]


def _chapter_xhtml(document: dict[str, Any], chapter: dict[str, Any]) -> str:
    heading = chapter["title"] or document["title"]
    body = "\n".join(f"<p>{escape(p)}</p>" for p in _paragraphs(chapter["text"]))
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" '
            f'xml:lang="{escape(document["lang"], quote=True)}">'
            f"<head><title>{escape(heading)}</title></head>"
            f"<body><h1>{escape(heading)}</h1>\n{body}\n</body></html>\n")


def _epub(document: dict[str, Any]) -> bytes:
    chapters = document["chapters"]
    manifest = "\n".join(
        f'<item id="chap{i}" href="chap{i}.xhtml" '
        'media-type="application/xhtml+xml"/>'
        for i in range(1, len(chapters) + 1))
    spine = "\n".join(f'<itemref idref="chap{i}"/>'
                      for i in range(1, len(chapters) + 1))
    nav_items = "\n".join(
        f'<li><a href="chap{i}.xhtml">'
        f'{escape(c["title"] or document["title"])}</a></li>'
        for i, c in enumerate(chapters, 1))
    creator = (f"<dc:creator>{escape(document['author'])}</dc:creator>\n"
               if document["author"] else "")
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
           'unique-identifier="bookid">'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f"<dc:identifier id=\"bookid\">urn:uuid:pswb-"
           f"{hashlib.sha256((document['title'] + document['author']).encode()).hexdigest()[:32]}</dc:identifier>"
           f"<dc:title>{escape(document['title'])}</dc:title>\n{creator}"
           f"<dc:language>{escape(document['lang'])}</dc:language></metadata>"
           f"<manifest>{manifest}"
           '<item id="nav" href="nav.xhtml" '
           'media-type="application/xhtml+xml" properties="nav"/></manifest>'
           f"<spine>{spine}</spine></package>\n")
    nav = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<html xmlns="http://www.w3.org/1999/xhtml" '
           'xmlns:epub="http://www.idpf.org/2007/ops" '
           f'xml:lang="{escape(document["lang"], quote=True)}">'
           f"<head><title>{escape(document['title'])}</title></head>"
           f'<body><nav epub:type="toc"><ol>{nav_items}</ol></nav>'
           "</body></html>\n")
    container = ('<?xml version="1.0" encoding="utf-8"?>\n'
                 '<container version="1.0" '
                 'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 "<rootfiles><rootfile full-path=\"OEBPS/book.opf\" "
                 'media-type="application/oebps-package+xml"/></rootfiles>'
                 "</container>\n")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        # EPUBの約束: mimetypeは先頭に無圧縮で置く。
        archive.writestr(zipfile.ZipInfo("mimetype"),
                         "application/epub+zip",
                         compress_type=zipfile.ZIP_STORED)
        archive.writestr("META-INF/container.xml", container,
                         compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("OEBPS/book.opf", opf,
                         compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("OEBPS/nav.xhtml", nav,
                         compress_type=zipfile.ZIP_DEFLATED)
        for i, chapter in enumerate(chapters, 1):
            archive.writestr(f"OEBPS/chap{i}.xhtml",
                             _chapter_xhtml(document, chapter),
                             compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def convert_document(spec: Any, output_format: str) -> dict[str, Any]:
    """📚 文書specを指定形式へ変換し、バイト列と受け渡し情報を返す。

    戻り値は ``{format, filename, mime, data}`` であり、ダウンロード・
    共有・添付送信は呼び出し側がこの情報を使って行う。
    """
    if output_format not in FORMATS or not FORMATS[output_format]["output"]:
        raise ValueError(f"unsupported output format: {output_format}")
    document = document_validate(spec)
    if output_format == "epub":
        data = _epub(document)
    elif output_format == "html":
        sections = "\n".join(
            f"<section><h2>{escape(c['title'] or document['title'])}</h2>"
            + "".join(f"<p>{escape(p)}</p>" for p in _paragraphs(c["text"]))
            + "</section>" for c in document["chapters"])
        author = (f'<p class="author">{escape(document["author"])}</p>'
                  if document["author"] else "")
        data = (f'<!DOCTYPE html>\n<html lang="{escape(document["lang"], quote=True)}">'
                f'<head><meta charset="utf-8"><title>'
                f'{escape(document["title"])}</title></head><body>'
                f'<h1>{escape(document["title"])}</h1>{author}{sections}'
                "</body></html>\n").encode()
    elif output_format == "markdown":
        parts = [f"# {document['title']}"]
        if document["author"]:
            parts.append(document["author"])
        for chapter in document["chapters"]:
            if chapter["title"]:
                parts.append(f"## {chapter['title']}")
            parts.append(chapter["text"].strip())
        data = ("\n\n".join(parts) + "\n").encode()
    else:  # text
        parts = [document["title"]]
        if document["author"]:
            parts.append(document["author"])
        for chapter in document["chapters"]:
            if chapter["title"]:
                parts.append(chapter["title"])
            parts.append(chapter["text"].strip())
        data = ("\n\n".join(parts) + "\n").encode()
    return {"format": output_format,
            "filename": output_filename(document["title"], output_format),
            "mime": FORMATS[output_format]["mime"], "data": data}


def file_convert_state(state: str, *, output_format: str = "epub") -> dict[str, Any]:
    """📚 状態から操作可否と非活性の理由を決める正本。

    変換ボタンは入力が揃ったときだけ、ダウンロード／共有ボタンは
    変換済みのときだけ活性になる。非活性の理由は常に見える文で返す。
    """
    if state not in _STATES:
        raise ValueError(f"state is one of {', '.join(_STATES)}")
    if output_format not in FORMATS:
        raise ValueError(f"unsupported output format: {output_format}")
    reasons = {
        "no-input": "入力ファイルを選ぶと変換できます。",
        "unsupported": "この形式は未対応です。対応形式のファイルを選んでください。",
        "too-large": "ファイルが大きすぎます。小さいファイルを選んでください。",
        "ready-input": "変換できます。",
        "converting": "変換中です。終わるまでお待ちください。",
        "converted": "変換が終わりました。ダウンロードや共有ができます。",
        "error": "変換に失敗しました。入力を確かめてもう一度お試しください。",
    }
    output_supported = bool(FORMATS[output_format]["output"])
    can_convert = state in ("ready-input", "error") and output_supported
    reason = reasons[state]
    if not output_supported and state in ("ready-input", "error"):
        reason = f"{FORMATS[output_format]['label']}への変換は未対応です。"
    return {
        "state": state,
        "can_convert": can_convert,
        "can_download": state == "converted",
        "can_share": state == "converted",
        "busy": state == "converting",
        "reason": reason,
    }


def file_convert_css() -> str:
    """📚 ファイル変換部品のCSS。非活性は理由文と対で見せる。"""
    return (
        ".ui-file-convert{display:grid;gap:.6rem}"
        ".ui-file-convert [disabled]{opacity:.55;cursor:not-allowed}"
        ".ui-file-convert__reason{color:var(--ui-muted,#555);margin:0}"
        ".ui-file-convert__actions{display:flex;gap:.5rem;flex-wrap:wrap}"
    )


def file_convert_html(*, key: str = "file-convert",
                      outputs: tuple[str, ...] = ("epub", "html",
                                                  "markdown", "text"),
                      max_bytes: int = 20_000_000) -> str:
    """📚 ファイル選択・出力形式・変換／受け渡しボタンのHTML。

    初期状態は未入力であるため、変換・ダウンロード・共有はすべて
    非活性で出し、理由文を ``aria-describedby`` で結ぶ。スクリプトが
    状態に応じて切り替える。JSが無ければ非活性のまま理由だけが見える。
    """
    if not outputs or any(o not in FORMATS for o in outputs):
        raise ValueError("outputs are known format names")
    if not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError("max_bytes is a positive integer")
    accept = ",".join(sorted({FORMATS[n]["extension"]
                              for n, f in FORMATS.items() if f["input"]}))
    options = "".join(
        f'<option value="{escape(o, quote=True)}"'
        f'{" disabled" if not FORMATS[o]["output"] else ""}>'
        f'{escape(FORMATS[o]["label"])}'
        f'{"（未対応）" if not FORMATS[o]["output"] else ""}</option>'
        for o in outputs)
    initial = file_convert_state("no-input", output_format=outputs[0])
    reason_id = f"{escape(key, quote=True)}-reason"
    return (
        f'<div class="ui-file-convert" data-file-convert="{escape(key, quote=True)}" '
        f'data-state="no-input" data-max-bytes="{max_bytes}">'
        f'<label>入力ファイル <input type="file" accept="{accept}" '
        'data-file-convert-input></label>'
        f'<label>出力形式 <select data-file-convert-output>{options}</select></label>'
        '<div class="ui-file-convert__actions">'
        f'<button type="button" data-file-convert-run disabled '
        f'aria-describedby="{reason_id}">変換する</button>'
        f'<button type="button" data-file-convert-download disabled '
        f'aria-describedby="{reason_id}">ダウンロード</button>'
        f'<button type="button" data-file-convert-share disabled '
        f'aria-describedby="{reason_id}">共有・添付へ渡す</button>'
        "</div>"
        f'<p class="ui-file-convert__reason" id="{reason_id}" '
        f'role="status">{escape(initial["reason"])}</p>'
        "</div>"
    )


def file_convert_script() -> str:
    """📚 状態に応じて非活性と理由を切り替えるスクリプト。

    変換そのものは行わず、``ui-file-convert`` イベントで入力ファイルと
    出力形式を呼び出し側へ渡す。呼び出し側は変換中・変換済み・失敗を
    ``data-state`` へ書くことで、ボタンの非活性を同じ規則で保てる。
    """
    return """\
document.querySelectorAll("[data-file-convert]").forEach((root) => {
  const input = root.querySelector("[data-file-convert-input]");
  const output = root.querySelector("[data-file-convert-output]");
  const run = root.querySelector("[data-file-convert-run]");
  const download = root.querySelector("[data-file-convert-download]");
  const share = root.querySelector("[data-file-convert-share]");
  const reason = root.querySelector(".ui-file-convert__reason");
  const maxBytes = Number(root.dataset.maxBytes || 0);
  const reasons = {
    "no-input": "入力ファイルを選ぶと変換できます。",
    "unsupported": "この形式は未対応です。対応形式のファイルを選んでください。",
    "too-large": "ファイルが大きすぎます。小さいファイルを選んでください。",
    "ready-input": "変換できます。",
    "converting": "変換中です。終わるまでお待ちください。",
    "converted": "変換が終わりました。ダウンロードや共有ができます。",
    "error": "変換に失敗しました。入力を確かめてもう一度お試しください。",
  };
  const apply = () => {
    const state = root.dataset.state || "no-input";
    run.disabled = !(state === "ready-input" || state === "error");
    download.disabled = state !== "converted";
    share.disabled = state !== "converted";
    root.setAttribute("aria-busy", state === "converting" ? "true" : "false");
    if (reason && reasons[state]) reason.textContent = reasons[state];
  };
  const accept = (input.getAttribute("accept") || "").split(",");
  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file) root.dataset.state = "no-input";
    else if (!accept.some((ext) => file.name.toLowerCase().endsWith(ext)))
      root.dataset.state = "unsupported";
    else if (maxBytes && file.size > maxBytes)
      root.dataset.state = "too-large";
    else root.dataset.state = "ready-input";
    apply();
  });
  run.addEventListener("click", () => {
    root.dataset.state = "converting";
    apply();
    root.dispatchEvent(new CustomEvent("ui-file-convert", {
      bubbles: true,
      detail: { file: input.files && input.files[0],
                outputFormat: output.value },
    }));
  });
  new MutationObserver(apply).observe(root,
    { attributes: true, attributeFilter: ["data-state"] });
  apply();
});
"""
