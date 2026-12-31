"""Shared helpers: text, id, link and number checks, script tags and JSON for scripts, the generator meta and the page words, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.shared``.
"""

from __future__ import annotations

import base64
import functools
import hashlib
import importlib
import json
import math
import re
import sys
from html import escape
from typing import Any, Sequence
from urllib.parse import urlsplit

from pswlib.assets import asset_text

# Same stack as the --ui-font token in css/tokens.css and every literal copy in the browser modules (tests/test_pages.py keeps them equal).
UI_FONT = "Meiryo, メイリオ, sans-serif"

def scroll_html(trusted_html: str, *, label: str, kind: str = "row", id: str | None = None) -> str:
    """A scroll region around trusted HTML: ``kind`` "row" (buttons, chips: one line that scrolls sideways) or "table" (a wide table, with a
    second scrollbar on top). scroll.js adds the ‹ › buttons and edge fades when the content is wider than its place; without it the region
    still scrolls. ``label`` names the region for screen readers and the buttons."""
    if kind not in ("row", "table"):
        raise ValueError('a scroll region is a "row" or a "table"')
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a scroll region needs a label")
    identity = f' id="{_element_id(id)}"' if id is not None else ""
    return f'<div class="ui-shell-scroll" data-ui-scroll="{kind}" data-scroll-label="{escape(label, quote=True)}"{identity}>{trusted_html}</div>'

def entry_binder(namespace: dict[str, Any], names: Sequence[str], *, sentinel: str, homes: Sequence[str]):
    """🧩 Build a split-out module's ``(_bind_entry, _from_entry)`` pair (#710).

    The module declares only its ``_ENTRY_NAMES``, the ``pysaiyanweboo`` attribute that proves the entry has
    finished loading (``sentinel``) and the ``pswlib`` home modules to search, in order, before falling back
    to the entry itself. Binding copies each name into ``namespace`` (the caller's ``globals()``) on first
    use and flips its ``_bound`` flag, so the module can be imported while ``pysaiyanweboo`` is still loading.
    A name found in no home and not on the entry raises ``ImportError`` naming every missing helper.
    """
    def _bind_entry() -> None:
        if namespace.get("_bound"):
            return
        entry = sys.modules.get("pysaiyanweboo")
        if entry is None or not hasattr(entry, sentinel):
            import pysaiyanweboo as entry  # noqa: F811
        modules = [importlib.import_module(f"pswlib.{home}") for home in homes]
        sources = {name: next((module for module in modules if hasattr(module, name)), entry) for name in names}
        missing = [name for name, src in sources.items() if not hasattr(src, name)]
        if missing:
            raise ImportError(f"pysaiyanweboo is missing {missing}")
        namespace.update({name: getattr(src, name) for name, src in sources.items()})
        namespace["_bound"] = True

    def _from_entry(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            _bind_entry()
            return fn(*args, **kwargs)
        return wrapper

    return _bind_entry, _from_entry

def text_panel(text: str, *, heading: str = "") -> str:
    """Render user-controlled content as text using the stable v1 classes."""
    title = f'<h1 class="ui-title">{escape(heading)}</h1>' if heading else ""
    return f'<main class="ui-page"><section class="ui-panel">{title}<pre class="ui-output">{escape(text)}</pre></section></main>'

def _require_local_or_https(value: str, *, label: str, allow_query: bool = True) -> None:
    parsed = urlsplit(value)
    if (parsed.scheme and parsed.scheme != "https") or parsed.netloc and not parsed.scheme:
        raise ValueError(f"{label} must use a local path or HTTPS URL")
    if parsed.username or parsed.password:
        raise ValueError(f"{label} must not contain credentials")
    if not allow_query and (parsed.query or parsed.fragment):
        raise ValueError(f"{label} must not contain credentials, query or fragment")

def _require_local_script_path(value: str, *, label: str) -> None:
    # Check before urlsplit, which strips some whitespace/control characters.
    # Browsers also treat backslashes as slashes in HTTP(S) URL references.
    if (not value or any(ord(char) <= 32 or ord(char) == 127 for char in value)
            or "\\" in value or "?" in value or "#" in value):
        raise ValueError(f"{label} must be a local path without whitespace, controls, backslashes, query or fragment")
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or value.startswith("//"):
        raise ValueError(f"{label} must be a local path; remote scripts are not supported")

def home_label(page: str, label: str, *, icon: str | None = None, touch_icon: str | None = None) -> str:
    """📱 Name a page's home-screen shortcut ``label`` (iOS reads apple-mobile-web-app-title, Chrome application-name): a long
    <title> is cut off under the icon. ``icon`` / ``touch_icon`` (hrefs) replace the page's tab icon / home-screen icon.
    Replaces any earlier label, so it is idempotent; the tags go right after </title> (else before </head>)."""
    page = re.sub(r'<meta\b[^>]*\bname=["\'](?:apple-mobile-web-app-title|application-name)["\'][^>]*>', "", page, flags=re.I)
    value = escape(_spec_text(label, "home label", limit=60, required=True), quote=True)
    tags = f'<meta name="apple-mobile-web-app-title" content="{value}"><meta name="application-name" content="{value}">'
    for rel, href in (("icon", icon), ("apple-touch-icon", touch_icon)):
        if href is not None:
            page = re.sub(rf'<link\b[^>]*\brel=["\']{rel}["\'][^>]*>', "", page, flags=re.I)
            kind = ' type="image/png"' if href.lower().endswith(".png") else ""
            tags += f'<link rel="{rel}"{kind} href="{escape(href, quote=True)}">'
    for anchor in ("</title>", "</head>"):
        if anchor in page:
            return page.replace(anchor, anchor + tags if anchor == "</title>" else tags + anchor, 1)
    raise ValueError("page has no </title> or </head>")

def classic_script(source: str, *, nonce: str | None = None) -> str:
    """Emit trusted classic JavaScript without fetching or evaluating it in Python.

    Inline bodies require CSP script-src nonce/hash/unsafe-inline authorization.
    """
    return _inline_script(source, nonce=nonce, module=False)

def _nonce_attribute(nonce: str | None) -> str:
    if nonce is None:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9+/_=-]+", nonce):
        raise ValueError("invalid CSP nonce")
    return f' nonce="{escape(nonce, quote=True)}"'

def _inline_script(source: str, *, nonce: str | None, module: bool) -> str:
    attribute = _nonce_attribute(nonce)
    if re.search(r"</script(?=[\s/>])", source, re.IGNORECASE):
        kind = "module" if module else "script"
        raise ValueError(f"{kind} contains HTML script end tag")
    script_type = ' type="module"' if module else ""
    return f"<script{script_type}{attribute}>{source}</script>"

def script_json(value: Any, *, ensure_ascii: bool = False, **kwargs: Any) -> str:
    """Serialize JSON safe for embedding inside a ``<script>`` element (escapes ``<``)."""
    return json.dumps(value, ensure_ascii=ensure_ascii, **kwargs).replace("<", "\\u003c")

def _attr_json(value: Any, *, ensure_ascii: bool = False, compact: bool = True) -> str:
    """Serialize JSON escaped for an HTML attribute value."""
    separators = (",", ":") if compact else None
    return escape(json.dumps(value, ensure_ascii=ensure_ascii, separators=separators), quote=True)

def module_script(source: str, *, mode: str = "inline", nonce: str | None = None) -> str:
    """Emit trusted ES module source without fetching or evaluating it in Python.

    Inline mode requires CSP script-src nonce/hash/unsafe-inline authorization.
    Data mode requires script-src data: and does not support relative imports.
    """
    if mode not in ("inline", "data"):
        raise ValueError("unknown module mode")
    if mode == "data":
        if nonce is not None:
            _nonce_attribute(nonce)
            raise ValueError("nonce is only supported for inline mode")
        encoded = base64.b64encode(source.encode("utf-8")).decode("ascii")
        return f'<script type="module" src="data:text/javascript;base64,{encoded}"></script>'
    return _inline_script(source, nonce=nonce, module=True)

_RUNBOOK_IMPORTS = {"ui.js": ("bindCopy",), "records.js": ("mount",)}

def _shared_module_import(base: str, name: str, bindings: Sequence[str]) -> str:
    _require_local_script_path(base, label="module_base")
    target = f"{base.rstrip('/')}/js/{name}"
    if not target.startswith(("./", "../", "/")):
        target = "./" + target
    return f"import {{{', '.join(bindings)}}} from {json.dumps(target)};\n"

def module_csp_hash(source: str) -> str:
    """CSP sha256 source expression for an inline module's exact UTF-8 body."""
    digest = base64.b64encode(hashlib.sha256(source.encode("utf-8")).digest()).decode("ascii")
    return f"'sha256-{digest}'"

def _refuse_style_end(css: str) -> str:
    """🛑 Caller-authored CSS goes into a style element as is, so an HTML raw-text terminator is refused, not escaped (#602: the one
    guard render_document and pswlib's inline widgets share)."""
    if re.search(r"</style(?=[\s/>])", css, re.IGNORECASE):
        raise ValueError("CSS must not contain a style end tag")
    return css

GENERATOR_META = re.compile(r'<meta name="generator" content="pysaiyanweboo ([0-9a-f]{40}|checkout)">')

def generator_meta() -> str:
    """The ``<meta name="generator">`` every rendered page carries: which pysaiyanweboo commit drew it, so a screenshot or
    a GIF receipt (BrowserTestKit's evidence_gif reads it as ``generator``) says what it is evidence of. The commit
    is the installed module's (pip's install record); a checkout says ``checkout``, because a page committed from a
    checkout cannot name the commit that will contain it."""
    return f'<meta name="generator" content="pysaiyanweboo {installed_commit() or "checkout"}">'

def installed_commit() -> str | None:
    """The git commit the installed module came from (pip's install record), or None in a checkout."""
    try:
        import importlib.metadata
        raw = importlib.metadata.distribution("pysaiyanweboo").read_text("direct_url.json")
        commit = (json.loads(raw).get("vcs_info") or {}).get("commit_id") if raw else None
        return commit if isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit) else None
    except Exception:  # not installed, or not from git
        return None

def _finite_number(value: Any) -> bool:
    """Numbers representable as finite floats for native UI rendering."""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False

def _finite_number_text(value: int | float) -> str:
    """Display an already validated finite number without losing integer or float precision."""
    return str(value).removesuffix(".0")

_PART_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")

_SLUG40 = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")

def _element_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", value):
        raise ValueError("element id must be an ASCII identifier")
    return value

def _spec_text(value: Any, label: str, *, limit: int = 4000, required: bool = False) -> str:
    """Plain text from a consumer's spec: bounded, no control characters or lone surrogates; never HTML."""
    if (not isinstance(value, str) or len(value) > limit
            or any(ord(c) < 32 and c not in "\n\t" for c in value)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
            or required and not value.strip()):
        raise ValueError(f"invalid {label}")
    return value


def _table_markup(headers, rows, *, header_text, cell, caption=None, id=None,
                  row_attributes=None, row_headers=False):
    """Common table assembly for authored prose and the full table provider."""
    head = "".join(f'<th scope="col">{header_text(h)}</th>' for h in headers)
    body = []
    for index, row in enumerate(rows):
        if len(row) != len(headers):
            raise ValueError(f"row {index} has {len(row)} cells, expected {len(headers)}")
        attrs = row_attributes(index) if row_attributes else ""
        body.append(f"<tr{attrs}>" + "".join(cell(v, row_headers and i == 0)
                                             for i, v in enumerate(row)) + "</tr>")
    attrs = f' id="{_element_id(id)}"' if id else ""
    return (f'<table class="ui-table"{attrs}>' + (f"<caption>{escape(caption)}</caption>" if caption else "")
            + f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>")


PROSE_BLOCK_FIELDS = {"text": frozenset({"type", "text", "muted"}),
                      "table": frozenset({"type", "headers", "rows", "caption"})}


def _blocks(value, depth):
    if depth >= 4:
        raise ValueError("blocks nest at most 4 deep")
    if not isinstance(value, list) or len(value) > 500:
        raise ValueError("blocks is a list of at most 500 entries")
    return value


def prose_block_html(block, *, words=escape):
    """Only authored text and tables, sharing one validation and HTML path.

    words is a caller's trusted inline Markdown renderer, or the text escape
    function; it never receives arbitrary HTML fields, attributes or programs.
    """
    kind = block.get("type") if isinstance(block, dict) else None
    if not isinstance(kind, str) or kind not in PROSE_BLOCK_FIELDS:
        raise ValueError("live prose blocks allow only text and table")
    if block.keys() - PROSE_BLOCK_FIELDS[kind]:
        raise ValueError(f"{kind}: unknown field {sorted(block.keys() - PROSE_BLOCK_FIELDS[kind])}")
    if kind == "text":
        classes = ' class="ui-muted"' if block.get("muted") is True else ""
        return "".join(f"<p{classes}>{words(line)}</p>"
                       for line in _spec_text(block.get("text"), "text", required=True).split("\n\n"))
    headers, rows = block.get("headers"), block.get("rows")
    if not isinstance(headers, list) or not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError("table has headers and up to 2000 rows")
    headers = [_spec_text(h, "table header", limit=200) for h in headers]
    if any(not isinstance(row, list) for row in rows):
        raise ValueError("a table row is a list")
    rows = [[_spec_text("" if c is None else (str(c) if isinstance(c, (int, float)) else c),
                        "table cell", limit=2000) for c in row] for row in rows]
    caption = _spec_text(block["caption"], "caption", limit=300) if "caption" in block else None
    shown = _table_markup(headers, rows, header_text=words, cell=lambda value, _: f"<td>{words(value)}</td>",
                          caption=caption)
    return scroll_html(shown, label=caption or "表", kind="table")


def prose_blocks_html(blocks, *, words=escape):
    """A bounded list of static document text/table blocks, no page host."""
    return "".join(prose_block_html(block, words=words) for block in _blocks(blocks, 0))


def _spec_href(value: Any) -> str:
    """A link from a consumer's spec: a path relative to the generated page, or HTTPS without credentials."""
    value = _spec_text(value, "link href", limit=2048, required=True)
    # Do not let browser URL preprocessing turn whitespace/backslashes into
    # an executable scheme or a protocol-relative external destination.
    if any(c.isspace() for c in value) or "\\" in value:
        raise ValueError("link href must not contain whitespace or backslashes")
    parsed = urlsplit(value)
    if parsed.scheme:
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError("external links must be HTTPS without credentials")
        try:
            parsed.port
        except ValueError:
            raise ValueError("invalid HTTPS port") from None
    elif parsed.netloc or value.startswith("/") or ":" in parsed.path.split("/", 1)[0]:
        raise ValueError("local links must be relative to the generated page")
    return value

# 🌐 The words this module writes into a page's own body (a runbook's labels and states, the 🧩 full list's titles and headers, the
# tabs and headings every guide shares), in the chrome's eleven languages (ja en fr es pt ar zh ru id de sw). The chrome's 🌐 finds them
# in the page by their words (a {0} {1} format by its shape) and writes them in the visitor's language; the page's own words stay.
_PAGE_WORDS = {key: tuple(words) for key, words in json.loads(asset_text("page-words.json")).items()}   # 📦 #710: pswlib/assets/page-words.json

# --- Shared field checks (ids, tokens, text, emoji, bounded ints), WCAG contrast, the rotary dial and the theme wall --------------------
# (the world that first used them now lives in the portfolio's scripts/world.py)
_ID_RE = re.compile(r"[a-z][a-z0-9-]{0,31}")  # the world itself: it prefixes element ids, so it starts with a letter

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")  # floors, shots, spots, categories (1f is fine)

def _luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio of two #rrggbb colors."""
    light, dark = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)

def _text_field(value: Any, label: str, limit: int, *, required: bool = True) -> str:
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise ValueError(f"{label} must be {1 if required else 0}..{limit} characters")
    return value

def _id_field(value: Any, label: str, seen: set[str]) -> str:
    if not isinstance(value, str) or not _TOKEN_RE.fullmatch(value) or value in seen:
        raise ValueError(f"{label} must be a unique lowercase token: {value!r}")
    seen.add(value)
    return value

def _emoji_field(value: Any) -> str:
    """An emoji (or any short non-ASCII symbol string); plain ASCII is refused so text cannot pose as a character."""
    if not isinstance(value, str) or not 1 <= len(value) <= 16 or any(c.isascii() for c in value):
        raise ValueError("emoji must be 1..16 non-ASCII characters")
    return value

def _bounded_int(value: Any, label: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer from {low} to {high}")
    return value

def _math_round(value: float) -> int:
    """JavaScript's Math.round: halves go up (also for negatives); shared by image and slide rendering."""
    floor = math.floor(value)
    return floor + 1 if value - floor >= 0.5 else floor

DOOR_SCHEMA = "pswb-door/1"

_DOOR_DROP = "︎️ \t\n\v\f\r\x1c\x1d\x1e\x1f\x85\xa0                　"

_DOOR_DROP_RE = re.compile("[" + _DOOR_DROP + "]")

def emoji_key(emoji: str) -> str:
    """An emoji as the notation compares it: spaces and variation selectors (text or emoji presentation) removed, so ``🗺️`` and ``🗺`` are one page."""
    return _DOOR_DROP_RE.sub("", emoji)

def _door_href(value: Any) -> str:
    """A target the Door may open: a relative path or an http(s) address; never ``//host``, ``javascript:`` and the like."""
    if not isinstance(value, str) or not value or len(value) > 512 or any(ord(c) <= 32 or ord(c) == 127 or c == "\\" for c in value):
        raise ValueError("href must be a path or an http(s) address without spaces or controls")
    parts = urlsplit(value)
    if parts.scheme not in ("", "http", "https") or (not parts.scheme and (parts.netloc or value.startswith("//"))) or (parts.scheme and not parts.netloc):
        raise ValueError(f"href must be a relative path or an http(s) address: {value!r}")
    return value

def board_clock(now: float, offset_minutes: int) -> dict[str, Any]:
    """Project observed Unix seconds and UTC-offset minutes as a digital clock.

    The source (e.g. yourself.clock_facts) owns time acquisition. Preserve
    fractional minutes for the existing board's countdowns and gauges.
    """
    if type(now) not in (int, float) or not 0 <= now <= 253402214400:
        raise ValueError("now (Unix seconds) must be finite and from 0 to 253402214400")
    offset_minutes = _bounded_int(offset_minutes, "offset_minutes", -840, 840)
    seconds = (float(now) + offset_minutes * 60) % 86400
    whole = math.floor(seconds)
    return {"clock": f"{whole // 3600:02d}:{whole // 60 % 60:02d}:{whole % 60:02d}", "minutes": seconds / 60}

def _json_nonfinite(name: str) -> Any:
    """``parse_constant`` of the studio parser: NaN and Infinity are refused with their name."""
    raise ValueError(f"non-finite JSON constant: {name}")

def _json_finite_float(raw: str) -> float:
    """``parse_float`` (and the base of ``parse_int``) of the studio parser: a number beyond the double range is refused."""
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("JSON number out of range")
    return value

# --- Kept helpers: whitespace strip (coordinates), UTF-16 length (imagestudio), session_clip_save (chrome) ------------------------
def _shelf_strip(text: str) -> str:
    """Strip one leading BOM, then Unicode whitespace (what ``str.strip`` and JavaScript's ``trim`` share, plus U+0085 and the file separators)."""
    return (text[1:] if text.startswith("\ufeff") else text).strip(" \t\n\r\f\v\x1c\x1d\x1e\x1f\x85\xa0        "
                                                                  "        　")
