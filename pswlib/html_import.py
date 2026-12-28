"""HTML import: the browser-only HTML import tool and shared presentation for an audited static export, split out of pysaiyanweboo.py (#710).

``html_import_files`` builds the Japanese HTML import tool (``index.html``, ``extract.mjs`` and, without ``shared_base``, the browser helpers)
as a path-to-bytes mapping. ``adopt_document`` applies the shared presentation to an audited, double-quoted static export.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.html_import``. The shared helpers stay in ``pysaiyanweboo``.
The tool's data, ``_HTML_IMPORT_JS`` (``extract.mjs``), ``_HTML_IMPORT_BODY`` and ``_HTML_IMPORT_CSS``, is package data in ``pswlib/assets/``.
"""
from __future__ import annotations

import json
import re
from html import escape

from pswlib.assets import asset_text

_HTML_IMPORT_JS = asset_text("html-import.mjs")
_HTML_IMPORT_BODY = asset_text("html-import-body.txt")
_HTML_IMPORT_CSS = asset_text("html-import.css")

from pswlib.page import render_document  # 📄 #710: page documents live in pswlib/page.py
from pysaiyanweboo import source_link
from pswlib.theme import _theme_name, core_css
from pswlib.sources import bundled_css, js_source
from pswlib.shared import _require_local_script_path, _spec_href

def html_import_files(*, shared_base: str | None = None, docs_href: str | None = None) -> dict[str, bytes]:
    """Build the Japanese HTML import tool. Write the returned relative paths under one directory.
    With shared_base, reuse an existing PSWB css/ and js/ deployment relative to the tool.
    Without it, include the required browser helpers and inline the core stylesheet.
    """
    files = {}
    base = "." if shared_base is None else shared_base.rstrip("/")
    if shared_base is not None:
        _require_local_script_path(shared_base, label="shared_base")
        if base and not base.startswith(("./", "../", "/")) and base not in (".", ".."):
            base = "./" + base
    stylesheets = ()
    css = _HTML_IMPORT_CSS
    if shared_base is None:
        for name in ("ui.js", "navigation.js"):
            files["js/" + name] = js_source(name).encode()
        css = core_css() + css
    else:
        stylesheets = (f"{base}/css/core.css",)
    link = ""
    if docs_href is not None:
        link = f'<a href="{escape(_spec_href(docs_href), quote=True)}">抽出契約と検証方法</a>'
    document = render_document(title="HTML文書取込", trusted_html=_HTML_IMPORT_BODY.replace(
        "__SOURCE_LINK__", source_link("source-url")).replace("__DOCS_LINK__", link),
        css=css, stylesheets=stylesheets, scripts=("./extract.mjs",))
    csp = (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self'; connect-src 'none'; frame-src 'none'; object-src 'none'; "
        "base-uri 'none'; form-action 'none'"
    )
    document = document.replace("<head>", '<head><meta http-equiv="Content-Security-Policy" content="' + csp + '">', 1)
    files["index.html"] = document.replace('<html lang="en">', '<html lang="ja">', 1).encode()
    module = _HTML_IMPORT_JS.replace("__UI_MODULE__", json.dumps(f"{base}/js/ui.js"))
    files["extract.mjs"] = module.replace("__NAV_MODULE__", json.dumps(f"{base}/js/navigation.js")).encode()
    return files


def adopt_document(page: str, *, class_aliases: dict[str, str] | None = None,
                   remove_stylesheets: tuple[str, ...] = (), theme: str = "modern") -> str:
    """Apply shared presentation to an audited, double-quoted static export.

    Preserve IDs, routes, script bodies and report content. This is not a
    visitor-input sanitizer or a general HTML parser. Consumers keep original
    hashes and label the transformed publication separately. The shared CSS is
    embedded (bundled_css()).
    """
    if not _theme_name(theme):
        raise ValueError("unknown theme")
    aliases = class_aliases or {}
    if any(not re.fullmatch(r"[A-Za-z_][\w-]*", key) or
           any(not re.fullmatch(r"[A-Za-z_][\w-]*", value) for value in values.split())
           for key, values in aliases.items()):
        raise ValueError("class aliases must be CSS class identifiers")
    for name in remove_stylesheets:
        page = re.sub(r'<link\b[^>]*href="' + re.escape(name) + r'(?:\?[^"]*)?"[^>]*>', '', page)
    # Code typography belongs to the chosen shared theme; other Markdown CSS stays.
    def transform(match):
        tag, attrs = match.group(1), match.group(2)
        classes = re.search(r'\s+class="([^"]*)"', attrs)
        names = []
        if classes:
            names = [part for name in classes[1].split() for part in aliases.get(name, name).split()]
            attrs = attrs[:classes.start()] + attrs[classes.end():]
        required = {"button": "ui-button", "input": "ui-input", "textarea": "ui-input",
                    "select": "ui-input", "pre": "ui-output"}.get(tag)
        if required and required not in names:
            names.append(required)
        if tag == "body":
            attrs = re.sub(r'\sdata-ui-theme="[^"]*"', '', attrs) + f' data-ui-theme="{theme}"'
        if names:
            attrs += ' class="' + ' '.join(dict.fromkeys(names)) + '"'
        return '<' + tag + attrs + '>'
    chunks = re.split(r'(<(?:script|style)\b[^>]*>.*?</(?:script|style)\s*>)', page, flags=re.S)
    for index in range(1, len(chunks), 2):
        if chunks[index].startswith('<style'):
            chunks[index] = re.sub(r'(pre, code\s*\{)\s*font-family:[^;]*;\s*(\})', r'\1 font-family: inherit; \2', chunks[index])
    for index in range(0, len(chunks), 2):
        chunks[index] = re.sub(r'<(body|main|header|div|section|span|p|h[1-6]|pre|input|select|textarea|button)\b([^>]*)>',
                               transform, chunks[index])
    page = ''.join(chunks)
    style = '<style data-shared-ui="pysaiyanweboo">' + bundled_css() + '</style>'
    if 'data-shared-ui="pysaiyanweboo"' not in page:
        if '</head>' not in page:
            raise ValueError("shared presentation requires a document head")
        page = page.replace('</head>', style + '</head>', 1)
    return page
