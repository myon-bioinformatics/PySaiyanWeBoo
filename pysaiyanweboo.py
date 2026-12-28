"""Dependency-free static HTML wrapper (Python 3.12+).

Text is escaped by default. HTML and CSS supplied explicitly are trusted source,
not sanitized user input. Rendering never fetches assets. JavaScript is omitted
by default; callers may opt in to local module script links. External library
acquisition and ESM assembly belong to the reviewed MAKIMONO build.
"""
from __future__ import annotations

from collections.abc import Mapping
import argparse, ast, base64, binascii, colorsys, contextvars, hashlib, hmac, http.client, http.server, importlib.util, io, json, math, os, posixpath, random, re, shutil, struct, subprocess, sys, tempfile, time, unicodedata, urllib.error, urllib.request, zlib
from collections import Counter; from datetime import date, datetime, timezone; from decimal import Decimal; from html import escape, unescape; from html.parser import HTMLParser; from pathlib import Path; from typing import Any, Sequence; from urllib.parse import quote, urlencode, urlsplit, urlunsplit
# 📦 #710: -I/-P (Python 3.11+) leaves the script directory off sys.path, so name the directory holding this file and pswlib/
if (_here := str(Path(__file__).resolve().parent)) not in sys.path:
    sys.path.insert(0, _here)
from pswlib.assets import asset_text  # 📦 #710: browser JS/CSS data of features in pswlib lives in pswlib/assets
from pswlib.play import IRONY_CARDS
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
from pswlib import views as viewslib  # 🪟 #710: views live in pswlib/views.py
from pswlib import tool_screens as toolslib  # 🧰 #710: tool screens live in pswlib/tool_screens.py
from pswlib import runbook as runbooklib  # 🤖 #710: runbooks live in pswlib/runbook.py
from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
from pswlib import overlays as overlaylib  # 🪟 #710: overlays live in pswlib/overlays.py
from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py
from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib.shared import _PAGE_WORDS, _PART_HEX6, _SLUG40, _TOKEN_RE, _door_href, _element_id, _finite_number, _require_local_or_https, _require_local_script_path, _shared_module_import, _spec_href, _spec_text, _text_field, classic_script, installed_commit, module_script, script_json
from pswlib.theme import CANDIDATE_THEMES, PARTS_THEMES, REGISTERED_THEMES, THEMES, _WALL_CSS, core_css
_REMOTE_ASSET_MAX_BYTES = 8 * 1024 * 1024


def source_commit() -> str | None:
    """The git commit this module came from: pip's install record when installed from git (the consumers' pinned
    dependency), else the checkout's HEAD when run from the repository, else None. Stdlib only, no subprocess."""
    commit = installed_commit()
    if commit:
        return commit
    git = Path(__file__).resolve().parent / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:]
            if (git / ref).is_file():
                head = (git / ref).read_text(encoding="utf-8").strip()
            else:
                head = next((line.split()[0] for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines()
                             if line.endswith(" " + ref)), "")
        return head if re.fullmatch(r"[0-9a-f]{40}", head) else None
    except OSError:
        return None


BUNDLE_SCHEMA = "pswb-bundle/1"
_BUNDLE_HEADER = re.compile(r"^/\* (pswb-bundle/\d+) commit=([0-9a-f]{40}|unknown) sha256=([0-9a-f]{64}) ([^\n]*)\*/\n")


def bundle_css(*, theme: str | None = "modern", brand: tuple[str, dict[str, str]] | None = None, extra_css: str = "",
               layouts: Any = None) -> str:
    """The stylesheet a consumer ships: ``core_css(theme)``, then the consumer's own palette (``theme_css``), then
    switchable layout presets (``layout_presets_css``; ``EXAMPLES["page-layouts"]`` or the consumer's own), then its
    layout rules. ``brand`` is ``(name, tokens)``; render the pages with ``theme=name`` so the palette applies.
    ``theme=None`` leaves the core out, for a second sheet loaded after the first."""
    body = core_css(theme) if theme is not None else ""
    if brand is not None:
        body += themelib.theme_css(*brand)
    if layouts is not None:
        body += themelib.layout_presets_css(layouts)
    return body + extra_css


def write_bundle(path: Path | str, *, theme: str | None = "modern", brand: tuple[str, dict[str, str]] | None = None,
                 extra_css: str = "", layouts: Any = None, note: str = "") -> dict[str, str]:
    """Write ``bundle_css(...)`` to ``path`` under a one-line provenance header (schema, this module's commit, the
    sha256 of the body, ``note``). The file is meant to be committed, so stdlib-only consumers can serve it without
    pysaiyanweboo installed; ``check_bundle`` with the same arguments says when it is stale. Returns the header fields."""
    body = bundle_css(theme=theme, brand=brand, extra_css=extra_css, layouts=layouts)
    if "*/" in note or "\n" in note:
        raise ValueError("note must be one line without */")
    fields = {"schema": BUNDLE_SCHEMA, "commit": source_commit() or "unknown",
              "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(), "note": note}
    text = f"/* {fields['schema']} commit={fields['commit']} sha256={fields['sha256']} {note}*/\n" + body
    Path(path).write_text(text, encoding="utf-8")
    return fields


def check_bundle(path: Path | str, *, theme: str | None = "modern", brand: tuple[str, dict[str, str]] | None = None,
                 extra_css: str = "", layouts: Any = None) -> list[str]:
    """Problems with a committed bundle (empty when it is current): missing, no header, body edited by hand
    (sha256), or stale against ``bundle_css(...)`` from this module (including a moved pin)."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: {exc.strerror or exc}"]
    match = _BUNDLE_HEADER.match(text)
    if not match:
        return [f"{path}: no {BUNDLE_SCHEMA} header; run write_bundle"]
    body = text[match.end():]
    problems = []
    if hashlib.sha256(body.encode("utf-8")).hexdigest() != match.group(3):
        problems.append(f"{path}: body does not match its sha256 (edited by hand?)")
    if body != bundle_css(theme=theme, brand=brand, extra_css=extra_css, layouts=layouts):
        problems.append(f"{path}: stale against pysaiyanweboo {(source_commit() or 'unknown')[:8]} (header commit {match.group(2)[:8]}); run write_bundle")
    return problems


_INTEGRITY = re.compile(r"(sha256|sha384|sha512)-([A-Za-z0-9+/]+={0,2})\Z")
_ALGORITHM_NAMES = {"sha256": "SHA-256", "sha384": "SHA-384", "sha512": "SHA-512"}


def sri(raw: bytes, algorithm: str = "sha384") -> str:
    """Subresource Integrity value (``sha384-...``) for exact bytes, for pinning a new asset."""
    if not isinstance(raw, bytes):
        raise TypeError("payload must be bytes")
    if algorithm not in _ALGORITHM_NAMES:
        raise ValueError("algorithm must be sha256, sha384 or sha512")
    return f"{algorithm}-" + base64.b64encode(hashlib.new(algorithm, raw).digest()).decode("ascii")


def _parse_integrity(integrity: str) -> tuple[str, bytes]:
    if isinstance(integrity, str) and re.fullmatch(r"[0-9a-f]{64}", integrity):
        return "sha256", bytes.fromhex(integrity)
    match = _INTEGRITY.match(integrity) if isinstance(integrity, str) else None
    if not match:
        raise ValueError("integrity must be 64 lowercase hex (SHA-256) or sha256-/sha384-/sha512- SRI")
    digest = base64.b64decode(match.group(2), validate=True)
    if len(digest) != hashlib.new(match.group(1)).digest_size:
        raise ValueError("integrity digest has the wrong length")
    return match.group(1), digest


def verify_pinned_asset(raw: bytes, integrity: str, *, max_bytes: int = _REMOTE_ASSET_MAX_BYTES,
                        label: str = "asset") -> bytes:
    """Return ``raw`` only if it matches ``integrity``; fail before any decoding, caching or execution.

    ``integrity`` is a 64-hex SHA-256 or an SRI value (``sha256-``/``sha384-``/``sha512-``),
    so the same pin serves the ``<script integrity>`` attribute and offline embedding.
    """
    algorithm, expected = _parse_integrity(integrity)
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if not isinstance(raw, bytes):
        raise TypeError(f"{label} payload must be bytes")
    if not raw:
        raise RuntimeError(f"{label}: empty body")
    if len(raw) > max_bytes:
        raise RuntimeError(f"{label} exceeds {max_bytes} byte limit")
    actual = hashlib.new(algorithm, raw).digest()
    if not hmac.compare_digest(actual, expected):
        shown = actual.hex() if algorithm == "sha256" else base64.b64encode(actual).decode("ascii")
        raise RuntimeError(f"{label} {_ALGORITHM_NAMES[algorithm]} mismatch: {shown}")
    return raw


def fetch_pinned_asset(url: str, integrity: str, *, max_bytes: int = _REMOTE_ASSET_MAX_BYTES,
                       timeout: float = 60.0, label: str | None = None) -> bytes:
    """Explicitly fetch fixed HTTPS bytes and verify them; never accept alternate or partial bytes.

    Rendering helpers do not call this. Consumers own caching of verified bytes and can
    re-check cached or local copies with verify_pinned_asset().
    """
    label = label or url
    _parse_integrity(integrity)
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if urlsplit(url).scheme != "https":
        raise ValueError("url must be https")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be finite and positive")
    request = urllib.request.Request(url, headers={"User-Agent": "PySaiyanWeBoo/1.0 (verified asset)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status if hasattr(response, "status") else response.getcode()
            if status != 200:
                raise RuntimeError(f"{label} returned HTTP {status} for {url}")
            raw = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{label} request failed: HTTP {exc.code} {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{label} request failed: {exc.reason}") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError(f"{label} request failed: {exc}") from exc
    return verify_pinned_asset(raw, integrity, max_bytes=max_bytes, label=label)


def shared_scripts(asset_base: str, *, names: tuple[str, ...] = ("ui.js",)) -> tuple[str, ...]:
    """Link named local modules; callers own vendoring, exact pins and serving.

    This validates path syntax and known names, not file contents or provenance.
    """
    _require_local_script_path(asset_base, label="asset_base")
    if not names:
        raise ValueError("names must not be empty")
    unknown = sorted(set(names) - set(sourceslib.SHARED_SCRIPT_NAMES))
    if unknown:
        raise ValueError(f"unknown shared script: {', '.join(unknown)}")
    return tuple(f'{asset_base.rstrip("/")}/js/{name}' for name in names)


def gif_recorder_document(*, title: str = "pysaiyanweboo GIF recorder") -> str:
    """A blank page carrying ``gif.js`` (``window.UiGif``) for a browser driver to build animated GIFs in.

    The driver opens it in a context of its own (no routes, no network), creates ``new UiGif.Recorder({width, height,
    caption})``, sends screenshots as base64 PNG with ``add([...])`` — the browser decodes, fits, zooms and captions
    them on a canvas — and reads the GIF back once with ``encodeBase64({colors, maxBytes, comment})``. Screenshots go
    in once each; pixels never come back. BrowserTestKit's ``evidence_gif.py`` is the reference driver."""
    return pagelib.render_document(trusted_html="<main></main>" + classic_script(sourceslib.js_source("gif.js")), title=title, css="")


GIF_ORDERS = {"forward": "▶ 順再生", "reverse": "◀ 逆再生", "pingpong": "🔁 往復"}


def gif_frame_order(n: int, order: str = "forward") -> list[int]:
    """🔁 Frame indices for a playback order (#269 idea B): ``forward`` 0…n−1, ``reverse`` n−1…0, ``pingpong`` 0…n−1 and back n−2…1, so a
    looping GIF never shows an end twice in a row. gif.js's ``frameOrder`` gives the same."""
    if type(n) is not int or n < 0:
        raise ValueError("a frame count is a non-negative integer")
    if order not in GIF_ORDERS:
        raise ValueError(f"a GIF order is one of {', '.join(GIF_ORDERS)}")
    forward = list(range(n))
    return forward[::-1] if order == "reverse" else forward + forward[-2:0:-1] if order == "pingpong" else forward


def gif_maker_html(*, id: str = "gif", sizes: Sequence[str] = ("240x432", "320x240", "480x360", "640x480", "392x704"),
                   size: str = "480x360", delays: Sequence[int] = (200, 400, 600, 1000, 1500), delay: int = 600,
                   filename: str = "gif.gif", order: str = "forward", smear: bool = False, text_labels: bool = False) -> str:
    """🎞 Images → one looping GIF in the page (``text_labels`` adds words to the icon-only controls): 📂 pick images, 📐 a canvas size (``WxH``, the default ones multiples of 8),
    ⏱ a delay in ms, 🏷 the file name as a caption, 💨 a motion-smear transition inside the original delay between different composed frames,
    🔁 the playback ``order`` (▶ forward, ◀ reverse, 🔁 pingpong — #269 idea B),
    👆 a pointer over every frame (none, a finger emoji, an arrow or a callout with its 💬 words — presets of one overlay — or 🖼 the
    visitor's own picture) at X %, Y % of the picture, ▶ make, ⬇ save (``filename``). gif.js's ``UiGif.bindMaker`` binds it (on
    load, when the page carries gif.js — ``gif_maker_document`` does); nothing leaves the browser. Ids are ``{id}-files``,
    ``{id}-size``, ``{id}-delay``, ``{id}-names``, ``{id}-smear``, ``{id}-order``, ``{id}-pointer``, ``{id}-pointer-x``, ``{id}-pointer-y``,
    ``{id}-pointer-label``, ``{id}-pointer-file``, ``{id}-make``, ``{id}-save``, ``{id}-status`` and ``{id}-preview``."""
    key = _element_id(id)
    if type(text_labels) is not bool:
        raise ValueError("text_labels must be a boolean")
    if type(smear) is not bool:
        raise ValueError("smear must be a boolean")
    if order not in GIF_ORDERS:
        raise ValueError(f"a GIF order is one of {', '.join(GIF_ORDERS)}")
    if size not in sizes or delay not in delays or not all(re.fullmatch(r"[1-9]\d{1,3}x[1-9]\d{1,3}", s) for s in sizes):
        raise ValueError("sizes are WxH, delays ms, and the defaults are among them")
    if not all(type(d) is int and 20 <= d <= 60000 for d in delays):
        raise ValueError("a delay is 20..60000 ms")
    option = lambda value, label, chosen: f'<option value="{value}"{" selected" if chosen else ""}>{escape(label)}</option>'
    label = lambda icon, text: f"{icon} {text}" if text_labels else icon
    return (f'<div class="ui-gif-maker" data-ui-gif-maker data-ui-gif-unit="枚" data-ui-gif-empty="📂 画像を選んでください"'
            ' data-ui-gif-pointer-empty="🖼 指し示す画像を選んでください">'
            '<div class="ui-grid" data-ui-gif-workspace><section aria-label="画像と生成条件" data-ui-gif-controls style="min-width:0">'
            f'<div class="ui-studio-row"><label style="min-width:0;max-width:100%">{label("📂", "画像")} <input id="{key}-files" data-ui-gif="files" data-chrome-io="🖼 画像" type="file" accept="image/*" multiple style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div>'
            f'<div class="ui-studio-row"><label>{label("📐", "サイズ")} <select id="{key}-size" data-ui-gif="size">' + "".join(option(s, s.replace("x", "×") + " px", s == size) for s in sizes)
            + f'</select></label> <label>{label("⏱", "間隔")} <select id="{key}-delay" data-ui-gif="delay">' + "".join(option(d, f"{d} ms", d == delay) for d in delays)
            + f'</select></label> <label>🏷 <input id="{key}-names" data-ui-gif="names" type="checkbox"> ファイル名</label>'
            f' <label>💨 <input id="{key}-smear" data-ui-gif="smear" type="checkbox"{" checked" if smear else ""}> スミア</label></div>'
            f'<div class="ui-studio-row"><label>{label("🔁", "再生順")} <select id="{key}-order" data-ui-gif="order">' + "".join(option(o, GIF_ORDERS[o], o == order) for o in GIF_ORDERS)
            + f'</select></label> <label>{label("👆", "ポインタ")} <select id="{key}-pointer" data-ui-gif="pointer">'
            + "".join(option(k, v, k == "none") for k, v in (("none", "なし"), ("finger", "👆 指"), ("arrow", "↖ 矢印"), ("callout", "💬 吹き出し"), ("custom", "🖼 画像")))
            + f'</select></label> <label>{label("X", "横位置")} <input id="{key}-pointer-x" data-ui-gif="pointer-x" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("Y", "縦位置")} <input id="{key}-pointer-y" data-ui-gif="pointer-y" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("💬", "吹き出し")} <input id="{key}-pointer-label" data-ui-gif="pointer-label" type="text" maxlength="40" value="ここ" style="width:8em"></label>'
            f' <label style="min-width:0;max-width:100%">{label("🖼", "ポインタ画像")} <input id="{key}-pointer-file" data-ui-gif="pointer-file" data-chrome-io="👆 ポインタ画像" type="file" accept="image/*" style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div></section>'
            '<section aria-label="生成結果" data-ui-gif-result style="min-width:0">'
            f'<div class="ui-studio-row"><button id="{key}-make" data-ui-gif="make" type="button" class="ui-button">▶ つくる</button> '
            f'<a id="{key}-save" data-ui-gif="save" data-chrome-io="🎞 GIF" class="ui-button" download="{escape(filename, quote=True)}" hidden>⬇ 保存</a> '
            f'<span id="{key}-status" data-ui-gif="status" role="status"></span></div>'
            f'<img id="{key}-preview" data-ui-gif="preview" alt="🎞 できた GIF" hidden style="max-width:100%;height:auto"></section></div></div>')


def gif_maker_document(*, title: str = "🎞 GIF工房", intro: str = "🖼 画像を選ぶ → ▶ つくる → ⬇ 保存。端末の中だけで作り、画像はどこにも送らず、残しもしない。",
                       css: str | None = None, **maker: Any) -> str:
    """🎞 A page of one ``gif_maker_html`` (``maker`` are its options) with gif.js; ``css`` defaults to ``bundled_css()``."""
    body = (f'<main class="ui-page"><h1 class="ui-title">{escape(title)}</h1>'
            + (f'<p class="ui-muted">{escape(intro)}</p>' if intro else "")
            + gif_maker_html(**maker) + "</main>" + classic_script(sourceslib.js_source("gif.js")))
    return pagelib.render_document(trusted_html=body, title=title, css=sourceslib.bundled_css() if css is None else css)


def repository_diagnostics_page(
    repository: str,
    *,
    theme: str = "modern",
    json_name: str = "repository-diagnostics.json",
    jsonl_name: str = "repository-diagnostics.jsonl",
    icon: str | None = "./icon.png",
    favicon: str | None = "./favicon.png",
    description: str = "Canonical metadata plus anonymous public GitHub observations.",
) -> str:
    """The single-file repository-diagnostics page every repository publishes on Pages.

    The page is self-contained: ``bundled_css()`` and ``repository-diagnostics.js`` are embedded, so
    nothing is fetched from a CDN and the page looks the same wherever it is served. In the browser,
    ``RepositoryDiagnostics.mount`` reads ``json_name`` (the ``{"metadata", "resolver"}`` payload the
    repository writes next to the page) and fills ``#metadata``, ``#summary`` and ``#observations``;
    ``jsonl_name`` is linked as the raw metadata record. Consumers produce the JSON with their own
    gh_identity / resolver data and call this for the HTML, so one renderer serves every repository.
    """
    body = ('<main class="ui-page">' + repository_diagnostics_body(repository, json_name=json_name, jsonl_name=jsonl_name, icon=icon, description=description)
            + "</main>" + classic_script(sourceslib.js_source("repository-diagnostics.js")) + classic_script(f'RepositoryDiagnostics.mount(document, "./{json_name}");'))
    return pagelib.render_document(trusted_html=body, title=f"{repository} repository diagnostics", theme=theme, css=sourceslib.bundled_css(),
                           favicon=favicon, touch_icon=icon)


def repository_diagnostics_body(
    repository: str,
    *,
    json_name: str = "repository-diagnostics.json",
    jsonl_name: str = "repository-diagnostics.jsonl",
    icon: str | None = "./icon.png",
    description: str = "Canonical metadata plus anonymous public GitHub observations.",
) -> str:
    """The body of ``repository_diagnostics_page()``: icon, title, ``#metadata``, ``#summary`` and ``#observations`` (filled by
    ``RepositoryDiagnostics.mount(document, "./" + json_name)``) and the JSON / JSONL links. For a page of your own; COMPONENTS calls it too."""
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("repository must be owner/name")
    for name, label in ((json_name, "json_name"), (jsonl_name, "jsonl_name")):
        _require_local_script_path(name, label=label)
    if icon is not None:
        _require_local_or_https(icon, label="icon", allow_query=False)
    title = f"{repository} repository diagnostics"
    picture = f'<img src="{escape(icon, quote=True)}" width="80" height="80" alt="{escape(repository, quote=True)} icon">' if icon else ""
    return (picture + f'<h1 class="ui-title">{escape(title)}</h1><p class="ui-muted">{escape(description)}</p>'
            + '<div id="metadata"></div>'
            + '<section class="ui-panel"><h2>Public URL observations</h2>'
            + '<p id="summary" class="ui-muted">Loading\u2026</p><div id="observations" class="ui-grid"></div></section>'
            + f'<p><a href="./{escape(json_name, quote=True)}">JSON</a> \u00b7 <a href="./{escape(jsonl_name, quote=True)}">JSONL</a></p>')


def build_meta(head, *, status=None, env=None, version=None, ignore=()):
    """🏷️ The flat Pages build metadata assembled from gh_identity observations: ``version``, ``sha``, ``shortSha``,
    ``ref``, ``committedAt``, ``subject``, ``commitUrl`` and ``dirty``.

    ``head`` is ``gh_identity.checkout_head()`` (``None`` when it could not be measured: every identity
    field is null). ``status`` is ``gh_identity.git_status()``; ``None`` or a truncated observation makes
    ``dirty`` null, never falsely clean. Records under an ``ignore`` prefix (repository-relative, e.g. the
    Pages output ``"_site"``) do not count. ``env`` (default ``os.environ``) supplies only
    ``GITHUB_REPOSITORY`` / ``GITHUB_SERVER_URL`` for the commit link: Actions refs and ``GITHUB_SHA`` never
    replace the observed branch or HEAD. ``shortSha`` is the first eight hex digits, for display.
    """
    head = head or {}
    sha = head.get("sha")
    if status is None or status["truncated"]:
        dirty = None
    else:
        prefixes = tuple(prefix.strip("/") for prefix in ignore)
        dirty = any(not (record["path"] and any(record["path"].rstrip("/") == prefix or record["path"].startswith(prefix + "/")
                                                 for prefix in prefixes)) for record in status["records"])
    environ = os.environ if env is None else env
    repository = (environ.get("GITHUB_REPOSITORY") or "").strip()
    server = ((environ.get("GITHUB_SERVER_URL") or "").strip() or "https://github.com").rstrip("/")
    return {"version": None if version is None else str(version), "sha": sha, "shortSha": sha[:8] if sha else None,
            "ref": head.get("branch"), "committedAt": head.get("timestamp"), "subject": head.get("subject"),
            "commitUrl": f"{server}/{repository}/commit/{sha}" if sha and repository else None, "dirty": dirty}


def build_meta_html(meta) -> str:
    """🏷️ ``build_meta()`` as one ``<p id="build-meta" class="ui-muted">`` line: Version · Commit (linked when
    ``commitUrl`` is set, full SHA as its title) · ref · committedAt · subject · ``(dirty)`` / ``(dirty unknown)``."""
    parts = [f"Version {escape(str(meta['version']))}"] if meta.get("version") else []
    title = f' title="{escape(str(meta["sha"]), quote=True)}"' if meta.get("sha") else ""
    label = f"Commit {escape(str(meta.get('shortSha') or 'unknown'))}"
    url = meta.get("commitUrl")
    parts.append(f'<a href="{escape(str(url), quote=True)}"{title}>{label}</a>' if url else f"<span{title}>{label}</span>")
    parts += [escape(str(meta[key])) for key in ("ref", "committedAt", "subject") if meta.get(key)]
    if meta.get("dirty") is True:
        parts.append("(dirty)")
    elif meta.get("dirty") is None:
        parts.append("(dirty unknown)")
    return f'<p id="build-meta" class="ui-muted">{" · ".join(parts)}</p>'


COMPONENTS: dict[str, dict[str, Any]] = {name: {**part, "css": tuple(part["css"]), "js": tuple(part["js"]), **({"imports": {module: tuple(bindings) for module, bindings in part["imports"].items()}} if "imports" in part else {})} for name, part in json.loads(asset_text("components.json")).items()}
def _quiz_css(*_: Any, **__: Any) -> str:
    from pswlib.quiz import quiz_css   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py

    return quiz_css()


def _gaze_avatar_css(*_: Any, **__: Any) -> str:
    from pswlib.round_face import GAZE_AVATAR_CSS   # 🙂 #711 Phase 3: the gaze avatar lives in pswlib/round_face.py

    return GAZE_AVATAR_CSS


def _showcase_css(*a: Any, **__: Any) -> str:
    from pswlib.showcase import showcase_css, showcase_validate   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py

    return showcase_css(showcase_validate(a[0]))


# Stylesheets that are built rather than stored: the spec (the first argument) decides them.
_COMPONENT_CSS = {"showcase_css": _showcase_css,
                  "front_css": lambda *a: front_css(), "gaze_avatar_css": _gaze_avatar_css, "tabs_css": lambda *a, **k: pagelib.tabs_css(),
                  "mode_panels_css": lambda *a, **k: studylib.mode_panels_css(), "study_css": lambda *a, **k: studylib.study_css(),
                  "quiz_css": _quiz_css,
                  "views_css": lambda *a, **k: ".ui-view-index{display:grid;gap:8px;padding:0;list-style:none}"
                                               ".ui-view-frame{display:block;width:100%;height:calc(100dvh - 72px);border:0}"
                                               ".ui-view-tabs{display:flex;gap:8px;align-items:center;overflow-x:auto;max-width:100%;padding:8px}"
                                               ".ui-view-tabs[hidden]{display:none}.ui-view-tabs a{flex:none;white-space:nowrap;min-height:44px}"
                                               ".ui-view-tabs a[aria-current=page]{font-weight:bold;outline:2px solid currentColor;outline-offset:-2px}"
                                               # 🧹 the views' tabs and page blocks: their rules once here, not in each view (_view_once)
                                               + "".join(t for t in (pagelib._TABS_CSS, pagelib._PAGE_FRAGMENT_CSS, *k.get("shared_css", ()))
                                                         if any(t in (v.get("document") or "") for v in (a[0] if a else ())))}


def component_parts(name: str, /, *args: Any, module_base: str | None = None, **kwargs: Any) -> dict[str, str]:
    """``{"html", "css", "js"}`` of one component of COMPONENTS: the HTML its builder makes from ``args``/``kwargs`` (a spec, a dial's numbers),
    every stylesheet it needs (its own sheets too, though bundled_css() holds them: add_part() puts it on a page without the bundle), and the
    module source that binds it (it mounts itself when the page loads). Another repository calls this from Python and places the three where
    its page wants them. With ``module_base`` (relative to the final document or site-root relative), import the component's declared
    dependencies from ``module_base/js/``. The host serves the matching files. Other component source stays inline."""
    return _component_parts(name, args, kwargs, module_base=module_base, bundled=False)


def _js_join(sources: Sequence[str]) -> str:
    """🔗 Modules as one script (a part's modules, joined): a helper a later one carries (``_js_take``'s lines) that an earlier one already
    declares, the same lines, exported or not, is said once, so the module reads (a module running alone still carries its own); so is a
    one-line ``const`` / ``let`` it carries along (records.js's KANA tables in the chrome)."""
    out = ""
    for code in sources:
        for block in re.findall(r"^(?:async )?function \w+\(.*(?:\n[ \t].*)*(?:\n\})?\n|^(?:const|let) \w+=.*;\n", code, re.M):
            if (re.search(rf"^{re.escape(block)}", out, re.M) if block.startswith(("const ", "let "))   # a top-level line, not a body's
                    else block in out or "export " + block in out):
                code = code.replace(block, "", 1)
        out += code
    return out


def _component_source(part: dict[str, Any], module_base: str | None) -> str:
    """Shared component sources for both component_parts() and a declarative page host."""
    imports = part.get("imports", {})
    return _js_join([_shared_module_import(module_base, name, imports[name])
                     if module_base is not None and name in imports else sourceslib.js_source(name)
                     for name in part["js"]])


def _component_parts(name: str, args: tuple[Any, ...], kwargs: dict[str, Any], *, module_base: str | None, bundled: bool) -> dict[str, str]:
    """component_parts(); with ``bundled`` the page already holds bundled_css(), so only the sheets a builder makes are added."""
    try:
        part = COMPONENTS[name]
    except KeyError:
        raise ValueError(f"unknown component: {name}; one of {', '.join(COMPONENTS)}") from None
    if part.get("spec") and args:
        if part["spec"] == "showcase_validate":                              # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
            from pswlib.showcase import showcase_validate

            args = (showcase_validate(args[0]), *args[1:])
        elif part["spec"] == "steps_validate":                              # 🤖 #710: runbooks live in pswlib/runbook.py
            from pswlib.runbook import steps_validate

            args = (steps_validate(args[0]), *args[1:])
        else:
            spec_fn = getattr(partslib, part["spec"]) if hasattr(partslib, part["spec"]) else globals()[part["spec"]]
            args = (spec_fn(args[0]), *args[1:])
    if part["html"] == "imagestudio_html":                                  # 🖌️ #717: the image studio's HTML lives in pswlib/studio.py
        from pswlib.studio import imagestudio_html

        html = imagestudio_html(*args, **kwargs)
    elif part["html"] == "gaze_avatar_html":                                # 🙂 #711 Phase 3: the gaze avatar lives in pswlib/round_face.py
        from pswlib.round_face import gaze_avatar_html

        html = gaze_avatar_html(*args, **kwargs)
    elif part["html"] == "journal_html":                                   # 🧾 #711 Phase 4: the journal lives in pswlib/journal.py
        from pswlib.journal import journal_html

        html = journal_html(*args, **kwargs)
    elif part["html"] == "quiz_html":                                      # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py
        from pswlib.quiz import quiz_html

        html = quiz_html(*args, **kwargs)
    elif part["html"] == "chat_html":                                      # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
        from pswlib.chat import chat_html

        html = chat_html(*args, **kwargs)
    elif part["html"] == "showcase_html":                                  # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
        from pswlib.showcase import showcase_html

        html = showcase_html(*args, **kwargs)
    elif part["html"] == "coordinates_html":                               # 📍 #710: the coordinate tool lives in pswlib/coordinates.py
        from pswlib.coordinates import coordinates_html

        html = coordinates_html(*args, **kwargs)
    elif part["html"] == "door_html":                                      # 🚪 #710: Door-to-Door lives in pswlib/doors.py
        from pswlib.doors import door_html

        html = door_html(*args, **kwargs)
    elif part["html"] == "source_panel_html":                              # 🔎 #710: the source panel lives in pswlib/doors.py
        from pswlib.doors import source_panel_html

        html = source_panel_html(*args, **kwargs)
    elif part["html"] == "pylab_html":                                     # 🐍 #710: the Python lab lives in pswlib/pylab.py
        from pswlib.pylab import pylab_html

        html = pylab_html(*args, **kwargs)
    elif part["html"] == "steps_html":                                    # 🤖 #710: runbooks live in pswlib/runbook.py
        from pswlib.runbook import steps_html

        html = steps_html(*args, **kwargs)
    elif part["html"] == "views_html":                                    # 🪟 #710: views live in pswlib/views.py
        from pswlib.views import views_html

        html = views_html(*args, **kwargs)
    elif part["html"] == "tabs_html":                                     # 📄 #710: page documents live in pswlib/page.py
        from pswlib.page import tabs_html

        html = tabs_html(*args, **kwargs)
    elif part["html"] == "chrome_html":                                   # 🧰 #710: the page chrome lives in pswlib/chrome.py
        from pswlib.chrome import chrome_html

        html = chrome_html(*args, **kwargs)
    elif hasattr(__import__("pswlib.tool_screens", fromlist=["tool_screen_html"]), part["html"]):   # 🧰 #710: tool screens live in pswlib/tool_screens.py
        from pswlib import tool_screens

        html = getattr(tool_screens, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.controls", fromlist=["dial_html"]), part["html"]):   # 🎛️ #710: page controls live in pswlib/controls.py
        from pswlib import controls

        html = getattr(controls, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.study_media", fromlist=["study_html"]), part["html"]):   # 📖 #710: study cards and mode panels live in pswlib/study_media.py
        from pswlib import study_media

        html = getattr(study_media, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.overlays", fromlist=["sheet_html"]), part["html"]):   # 🪟 #710: overlays live in pswlib/overlays.py
        from pswlib import overlays

        html = getattr(overlays, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.theme", fromlist=["theme_switch_html"]), part["html"]):   # 🎨 #710: themes and presets live in pswlib/theme.py
        from pswlib import theme

        html = getattr(theme, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.forms", fromlist=["button"]), part["html"]):   # 📝 #710: form controls and small parts live in pswlib/forms.py
        from pswlib import forms

        html = getattr(forms, part["html"])(*args, **kwargs)
    elif hasattr(__import__("pswlib.parts", fromlist=["table_html"]), part["html"]):   # 🧱 #710: page parts live in pswlib/parts.py
        from pswlib import parts

        html = getattr(parts, part["html"])(*args, **kwargs)
    else:
        html = globals()[part["html"]](*args, **kwargs)
    css = "".join(_COMPONENT_CSS[n](*args, **({"shared_css": kwargs.get("shared_css", ())} if n == "views_css" else {}))
                  if n in _COMPONENT_CSS else "" if bundled else sourceslib.css_source(n) for n in part["css"])
    imports = part.get("imports", {})
    if sourceslib._python_room() is None and ("pythonRoom" in imports.get("async-task.js", ()) or (name == "chrome" and "data-chat-python" in html)):
        raise ValueError(f"{name} needs pythonRoom: pswlib/makimono_pyodide.py (MAKIMONO's Pyodide room) is not beside pysaiyanweboo.py")
    js = _component_source(part, module_base)
    if name == "views":                                               # 🪟 🔦 the joined views' sheets and coachmarks: sheet.js and coachmark.js once for all (_view_once)
        js = _js_join([*(sourceslib.js_source(n) + "\n" for n, mark in (("sheet.js", r"data-ui-sheet>|\bui-menu-"), ("coachmark.js", "data-ui-coach")) if re.search(mark, html)), js])
    if name == "chrome" and "data-ui-chat" in html:                    # 💬 a chat among the header's emoji: the chat's and the sheet's styles and scripts too
        css = css + ("" if bundled else "".join(sourceslib.css_source(n) for n in (*COMPONENTS["chat"]["css"], *COMPONENTS["sheet"]["css"])))
        room = (_shared_module_import(module_base, "async-task.js", COMPONENTS["chat"]["imports"]["async-task.js"]) if module_base is not None
                else sourceslib.js_source("async-task.js") + "\n") if "data-chat-python" in html else ""   # 🐍 only a chat that Python answers needs the room
        js = _js_join([room, sourceslib.js_source("chat.js") + "\n", sourceslib.js_source("sheet.js") + "\n", js])
    return {"html": html, "css": sourceslib._css_once(css), "js": js + ("\n" + part["mount"] + "\n" if part.get("mount") else "")}


def components() -> dict[str, dict[str, Any]]:
    """What each component needs, as plain data (for a listing, or for another language): its builder's name, stylesheets, modules, mount line."""
    return {name: {"html": part["html"], "css": list(part["css"]), "js": list(part["js"]), "mount": part.get("mount", ""), "classic": bool(part.get("classic"))}
            for name, part in COMPONENTS.items()}


SPEC_MAX_INPUT = 2_000_000


def _component_main(args: Any) -> str:
    """The --component CLI: the same component_parts()/component_document() calls, for Node (vendor/py_launch.cjs) and the shell."""
    if args.component == "list":
        return json.dumps(components(), ensure_ascii=False, indent=2) + "\n"
    positional: tuple[Any, ...] = ()
    if args.spec:
        if args.spec == Path("-"):
            raw = sys.stdin.buffer.read(SPEC_MAX_INPUT + 1)
            if len(raw) > SPEC_MAX_INPUT:
                raise ValueError(f"spec is larger than {SPEC_MAX_INPUT} bytes")
            text = raw.decode("utf-8")
        else:
            text = args.spec.read_text(encoding="utf-8")
        if args.spec != Path("-") and args.spec.suffix == ".toon":
            positional = (guidelib._spec_file(args.spec),)
        else:
            try:
                positional = (json.loads(text),)
            except json.JSONDecodeError:
                import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
                from ironlib.json_structure import parse_toon
                positional = (parse_toon(text),)
    kwargs: dict[str, Any] = {}
    for item in args.set:
        key, sep, value = item.partition("=")
        if not sep or not key.isidentifier():
            raise ValueError(f"--set wants KEY=VALUE, got {item!r}")
        try:
            kwargs[key] = json.loads(value)
        except ValueError:
            kwargs[key] = value
    if args.part == "page":
        return component_document(args.component, *positional, theme=args.theme, **kwargs)
    parts = component_parts(args.component, *positional, **kwargs)
    return json.dumps(parts, ensure_ascii=False) + "\n" if args.part == "json" else parts[args.part]


def component_document(name: str, /, *args: Any, document_title: str | None = None, theme: str = "modern", module_base: str | None = None,
                       **kwargs: Any) -> str:
    """📄 The one way to make a page of one component: bundled_css() (plus any sheet its builder makes), its HTML in
    ``<main class="ui-page">``, its module inline by default (``module_base`` as for component_parts(): declared dependencies from local
    assets). ``document_title`` names the page (default: the builder's ``title`` keyword, else the component's ``title``, else its name):
    🏷 the tab's title and the tool's own heading, which is its ``COMPONENTS`` title unless the page is named so (one name, ``name_overlay``).
    ``component_document("shelf")``, ``component_document("door", spec)``, ``component_document("patterns", bridge=…)``."""
    parts = _component_parts(name, args, kwargs, module_base=module_base, bundled=True)
    script = ("<script>" + parts["js"] + "</script>" if COMPONENTS[name].get("classic") else module_script(parts["js"])) if parts["js"] else ""
    own = COMPONENTS[name].get("title")
    html = re.sub(rf"(<h[12][^>]*>){re.escape(escape(own))}(</h[12]>)", lambda m: m[1] + escape(document_title) + m[2], parts["html"], count=1) \
        if document_title and own else parts["html"]
    return pagelib.render_document(trusted_html='<main class="ui-page">' + html + "</main>" + script,
                           title=document_title or kwargs.get("title") or own or name, theme=theme, css=sourceslib.bundled_css() + parts["css"])


# --- Platform adapters: where each page is checked on a real browser (BrowserTestKit's btk-platform-adapter/1) --------------------------------
# BrowserTestKit's platform_probe.py opens a page in an OS x browser x device environment, checks that its key elements fit the screen without overflow, overlap
# or clipping at several widths, and that a real click (a tap on touch profiles) changes one thing the page promises. The adapter says only what is app-owned:
# the selectors and that one postcondition. Written here from Python (nothing is committed as JSON); ``--btk-adapter ID --url URL`` prints one. Pages that only
# link elsewhere (the front page, the examples index) have no state to observe and no adapter.
# A <select> is not listed as an element: WebKit reports its scrollWidth wider than its clientWidth, which the probe reads as clipping (seen on WebKit 27 on Linux),
# so a select is covered through its label.

BTK_ADAPTER_BASE = "http://127.0.0.1:8000/examples/"
BTK_ADAPTERS: dict[str, dict[str, Any]] = json.loads(asset_text("btk-adapters.json"))


def btk_adapter_url(spec: dict[str, Any], base: str = BTK_ADAPTER_BASE) -> str:
    """The page address for an adapter spec: ``base`` + the page, then ``#fragment`` when the spec opens at an anchor (so everything it checks is on the first screen)."""
    return base + spec["page"] + ("#" + spec["fragment"] if spec.get("fragment") else "")


def btk_adapter(adapter_id: str, url: str | None = None) -> dict[str, Any]:
    """The ``btk-platform-adapter/1`` for one of ``BTK_ADAPTERS``; ``url`` replaces the default local address (``BTK_ADAPTER_BASE`` + the page)."""
    try:
        spec = BTK_ADAPTERS[adapter_id]
    except KeyError:
        raise ValueError(f"unknown adapter: {adapter_id!r}; one of {', '.join(sorted(BTK_ADAPTERS))}") from None
    return {"schema": "btk-platform-adapter/1", "id": adapter_id, "url": url or btk_adapter_url(spec), "elements": list(spec["elements"]), "click": dict(spec["click"])}


# --- Counter orb readout (kept for myon-bioinformatics.github.io/scripts/world.py) ------------------
COUNTER_ATTACK_ORBS = ("🔥", "💧", "🌳", "💡", "🔮")
COUNTER_HEAL_ORBS = ("❤️", "💚", "✨")
COUNTER_MAX_ORBS = 6
def _counter_int(value: Any, name: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    return value


def counter_effect(counter: int) -> dict[str, Any]:
    """The Puzzle & Dragons-style readout: positive counts deal damage, negative ones heal by their absolute value; at most six orbs are shown."""
    counter = _counter_int(counter, "counter")
    if counter == 0:
        return {"counter": 0, "amount": 0, "heal": False, "idle": True, "orbs": []}
    heal, amount = counter < 0, abs(counter)
    palette = COUNTER_HEAL_ORBS if heal else COUNTER_ATTACK_ORBS
    return {"counter": counter, "amount": amount, "heal": heal, "idle": False,
            "orbs": [palette[i % len(palette)] for i in range(min(max(amount, 1), COUNTER_MAX_ORBS))]}


def counter_label(counter: int) -> str:
    """The line under the orbs: ``💥 Damage 3``, ``💚 Heal 2`` or ``Orbs ready…`` at zero."""
    effect = counter_effect(counter)
    return "Orbs ready…" if effect["idle"] else (f"💚 Heal {effect['amount']}" if effect["heal"] else f"💥 Damage {effect['amount']}")


# The command line speaks in icons first (like the pages): a glyph leads each option's help and each human line on stderr.
# Machine output (stdout JSON/HTML, the `listening` line) is untouched, and a stream that cannot show a glyph (an old code page) gets the plain words.
CLI_ICONS = json.loads(asset_text("cli-icons.json"))


def _cli_glyph(glyph: str, stream: Any = None) -> str:
    """``glyph`` and a space, or nothing when the stream's encoding cannot write it."""
    encoding = getattr(stream or sys.stderr, "encoding", None)
    try:
        glyph.encode(encoding if isinstance(encoding, str) else "utf-8")
    except (UnicodeError, LookupError):
        return ""
    return glyph + " "


def _say(glyph: str, text: str) -> None:
    """One human line on stderr: ⛔ a refusal, ⚠️ something skipped, ❌ a failed test."""
    print(_cli_glyph(glyph) + text, file=sys.stderr)


class _IconParser(argparse.ArgumentParser):
    def error(self, message: str) -> Any:                                    # argparse's own line, led by ⛔ (callers that look for "error:" still find it)
        self.print_usage(sys.stderr)
        self.exit(2, f"{_cli_glyph('⛔')}{self.prog}: error: {message}\n")






# 📽️ Several scenes of the image studio as one deck (Ironmate's one slide editor, first written there): 1 to 20
# scenes of one size and a title, kept as JSON, pages added, copied, deleted and moved. The refusals are the page's text
# (Japanese), as ``StudioError``. 🏭 This is the ability to build a studio: 🐍 the Office XML is written by Ironmate's
# ``page_ooxml.deck_pptx`` (vendored in pswlib/), into a package shell the consumer supplies; in the page, Ironmate's slide studio writes it.
SLIDE_DECK_SCHEMA = "ironmate-slide-deck/1"
_SLIDE_DECK_LIMIT = 32 * 1024 * 1024


def slide_deck_validate(deck: Any) -> dict[str, Any]:
    """The deck if it is well formed, as a copy: ``{"schema": "ironmate-slide-deck/1", "title", "slides": [scene, ...]}`` with 1 to 20
    scenes (``studio_validate``) of one width and height, at most 32 MiB as JSON, a title of at most 200 characters (``Ironmate``
    when left out). A text box that says nothing about wrapping wraps."""
    from pswlib.studio import _stu_need, js_json, studio_validate   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(isinstance(deck, dict) and deck.get("schema") == SLIDE_DECK_SCHEMA and isinstance(deck.get("slides"), list)
              and 1 <= len(deck["slides"]) <= 20, "スライドは1〜20枚です。")
    size, slides = 0, []
    for scene in deck["slides"]:
        size += len(js_json(scene).encode("utf-8", "surrogatepass"))
        _stu_need(size <= _SLIDE_DECK_LIMIT, "全スライドは32MiB以下にしてください。")
        checked = studio_validate(scene)
        for layer in checked["layers"]:
            if layer["kind"] == "text" and not layer.get("mono") and "wrap" not in layer:
                layer["wrap"] = True
        slides.append(checked)
    _stu_need(all(scene["width"] == slides[0]["width"] and scene["height"] == slides[0]["height"] for scene in slides), "全スライドを同じ幅・高さにしてください。")
    title = deck["title"] if isinstance(deck.get("title"), str) else "Ironmate"
    _stu_need(sourceslib.utf16_length(title) <= 200, "資料名は200文字以下です。")
    return {"schema": SLIDE_DECK_SCHEMA, "title": title, "slides": slides}


def slide_deck_text(deck: Any) -> str:
    """The checked deck as JSON, the file the pages save and open (at most 32 MiB)."""
    from pswlib.studio import _stu_need, js_json   # 🖌️ #717: the studio lives in pswlib/studio.py
    text = js_json(slide_deck_validate(deck))
    _stu_need(len(text.encode("utf-8", "surrogatepass")) <= _SLIDE_DECK_LIMIT, "全スライドは32MiB以下にしてください。")
    return text


def slide_deck_parse(text: Any) -> dict[str, Any]:
    """The deck in a saved file (``slide_deck_text``), checked."""
    from pswlib.studio import _stu_need, studio_parse   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(isinstance(text, str) and len(text.encode("utf-8", "surrogatepass")) <= _SLIDE_DECK_LIMIT, "全スライドJSONは32MiB以下です。")
    return slide_deck_validate(studio_parse(text))


def slide_template(width: Any = 1280, height: Any = 720, title: str = "スライドのタイトル", body: str = "ここに本文を入力します。") -> dict[str, Any]:
    """A scene with a title and a body, two text boxes that wrap: a deck from pages of text is
    ``{"schema": SLIDE_DECK_SCHEMA, "slides": [slide_template(1280, 720, title, body) for title, body in pages]}``."""
    from pswlib.studio import STUDIO_SCHEMA, studio_validate   # 🖌️ #717: the studio lives in pswlib/studio.py
    def text(layer_id: str, value: str, x: Any, y: Any, w: Any, h: Any, size: Any, bold: bool) -> dict[str, Any]:
        return {"id": layer_id, "kind": "text", "name": layer_id, "x": x, "y": y, "w": w, "h": h, "rotation": 0, "opacity": 1, "text": value,
                "fill": "#000000", "fontSize": max(4, size), "font": "sans", "mono": False, "bold": bold, "wrap": True}
    return studio_validate({"schema": STUDIO_SCHEMA, "width": width, "height": height, "background": "#FFFFFF", "layers": [
        text("title", title, width * 0.075, height * 0.08, width * 0.85, height * 0.16, width * 0.045, True),
        text("body", body, width * 0.075, height * 0.3, width * 0.85, height * 0.55, width * 0.027, False)]})


def slide_deck_edit(deck: Any, action: str, active: int = 0) -> tuple[dict[str, Any], int]:
    """One page operation, ``(deck, page to show next)``: ``"add"`` (a blank page of the deck's size after page ``active``),
    ``"duplicate"``, ``"delete"``, ``"up"`` or ``"down"``. The deck comes back checked; a 21st page is refused, the last page is
    never deleted and the ends do not wrap (the deck and the page stay as they are)."""
    from pswlib.studio import STUDIO_SCHEMA, _stu_need, studio_clone   # 🖌️ #717: the studio lives in pswlib/studio.py
    deck = slide_deck_validate(deck)
    slides = deck["slides"]
    _stu_need(type(active) is int and 0 <= active < len(slides), "スライドの位置が不正です。")
    if action in ("add", "duplicate"):
        _stu_need(len(slides) < 20, "スライドは最大20枚です。")
        slides.insert(active + 1, {"schema": STUDIO_SCHEMA, "width": slides[0]["width"], "height": slides[0]["height"], "background": "#FFFFFF", "layers": []}
                      if action == "add" else studio_clone(slides[active]))
        return deck, active + 1
    if action == "delete":
        if len(slides) > 1:
            del slides[active]
        return deck, min(active, len(slides) - 1)
    _stu_need(action in ("up", "down"), "スライドの操作が不正です。")
    index = active + (-1 if action == "up" else 1)
    if not 0 <= index < len(slides):
        return deck, active
    slides[active], slides[index] = slides[index], slides[active]
    return deck, index


def slide_layer_native(layer: dict[str, Any]) -> bool:
    """Whether the layer is a plain shape or text box, which a slide file can keep editable, and not something only a picture can
    carry: rectangles, ellipses, triangles, text that is not a stamp, arrows with a triangular head (Ironmate's ``deck_layer_native``)."""
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib.page_ooxml import deck_layer_native   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    return deck_layer_native(layer)


def zip_stored(files: dict[str, Any]) -> bytes:
    """A ZIP of ``files`` (name to text or bytes) in their order, stored without compression, UTF-8 names, one fixed date
    (2000-01-01), so the same files give the same bytes; at most 32 MiB (Ironmate's ``zip_stored``)."""
    from pswlib.studio import StudioError   # 🖌️ #717: the studio lives in pswlib/studio.py
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib import page_ooxml   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    try:
        return page_ooxml.zip_stored(files)
    except ValueError as error:
        raise StudioError(str(error)) from None


def slide_deck_pptx(deck: Any, shell: dict[str, str], image_for_layer: Any = None) -> dict[str, Any]:
    """The deck as a PPTX: ``{"data": bytes, "native", "images", "slides"}``. ``shell`` is the empty package the slides go into, part
    name to text (content types, presentation, master, layout, theme; Ironmate makes its own with PptxGenJS). The deck is checked
    here and its text laid out by ``studio_text_layout`` (a browser that measures real glyphs may break lines elsewhere); 🐍 Ironmate's
    ``deck_pptx`` writes the Office XML. Text boxes, rectangles, ellipses, triangles and arrows stay editable and are counted in
    ``native``; for any other layer ``image_for_layer(layer, scene)`` gives PNG bytes, and equal pictures are stored once."""
    from pswlib.studio import StudioError, studio_arrow_geometry, studio_clone, studio_text_layout   # 🖌️ #717: the studio lives in pswlib/studio.py
    import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
    from ironlib import page_ooxml   # 🏷 Ironmate's deck writer (fixed-SHA vendor)
    deck = slide_deck_validate(deck)
    picture = (lambda layer, scene: image_for_layer(studio_clone(layer), scene)) if callable(image_for_layer) else None
    try:
        return page_ooxml.deck_pptx(deck, shell, picture, text_lines=studio_text_layout, arrow_points=lambda l: studio_arrow_geometry(
            l["w"], l["h"], l.get("headSize", 28), l.get("headPlacement", "tip"))["points"])
    except ValueError as error:
        if isinstance(error, StudioError):
            raise
        raise StudioError(str(error)) from None




# 🎨 Part colors: an object whose edit data already splits named parts (an SVG's ids, 🫧's CSS properties, a pixel grid's palette
# slots) is recolored part by part on one picker, and put back to its defaults; only what differs from a default is kept. The
# consumers' data and the pixel-grid helpers are pswlib.object_part_colors; the picker is here, so the chrome's ⚙️ (🫧) has it.
_OBJECT_PART_PAINT = frozenset({"fill", "stroke"})
_OBJECT_PART_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")   # a palette slot's id is its number
_OBJECT_TARGET_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,127}$")
_OBJECT_PART_SCOPE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def normalize_object_parts(parts: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    """Validate and normalize part definitions. ``targets`` (element ids) and ``paint`` (``fill`` or ``stroke``) go together; a
    part with neither is painted by the consumer (the binder's ``paint``)."""
    if not parts:
        raise ValueError("parts must be a non-empty sequence")
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for raw in parts:
        if not isinstance(raw, Mapping):
            raise TypeError("each part must be a mapping")
        pid = raw.get("id")
        label = raw.get("label")
        targets = raw.get("targets", raw.get("nodes"))
        default = raw.get("default", raw.get("default_color"))
        paint = raw.get("paint", raw.get("attribute"))
        if not isinstance(pid, str) or not _OBJECT_PART_ID.match(pid) or pid in seen:
            raise ValueError(f"invalid or duplicate part id {pid!r}")
        seen.add(pid)
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"part {pid!r} needs a non-empty label")
        if not targets and paint is None:   # painted by the consumer (binder's paint=): CSS properties, a palette slot
            norm_targets: tuple[str, ...] = ()
        else:
            if not isinstance(targets, (list, tuple)) or not targets:
                raise TypeError(f"part {pid!r} needs a non-empty targets sequence")
            norm_targets = tuple(t for t in targets)
            for t in norm_targets:
                if not isinstance(t, str) or not _OBJECT_TARGET_ID.match(t):
                    raise ValueError(f"invalid target id {t!r} on part {pid!r}")
            if paint not in _OBJECT_PART_PAINT:
                raise ValueError(f"part {pid!r} paint must be fill or stroke, got {paint!r}")
        if not isinstance(default, str) or not _PART_HEX6.match(default):
            raise ValueError(f"part {pid!r} default must be #RRGGBB, got {default!r}")
        out.append({
            "id": pid,
            "label": label.strip(),
            "targets": norm_targets,
            "default": default.lower(),
            "paint": paint,
        })
    return tuple(out)


def _validate_part_scope(scope: str, name: str = "scope") -> str:
    """🪪 The one check for a scope or an element id (a letter, then up to 63 letters, digits, _ or -), shared by the part
    picker, pswlib's element_appearance, object_part_colors, etch_sketch_ui, pyramid_sort_wave and tetris_board (#602)."""
    if not isinstance(scope, str) or not _OBJECT_PART_SCOPE.fullmatch(scope):
        raise ValueError(f"{name} must match {_OBJECT_PART_SCOPE.pattern!r}, got {scope!r}")
    return scope


def object_part_color_controls_html(
    *,
    scope: str,
    parts: Sequence[Mapping[str, Any]],
    object_label: str = "オブジェクト",
    part_select_label: str = "部位",
    reset_part_label: str = "🧽 既定に戻す",
    reset_all_label: str = "🧽 すべて既定に",
    control_class: str = "ctrl-btn",
    initial_color: str | None = None,
    label: str | None = None,
    compact: bool = False,
) -> str:
    """Shared 🎨 picker row (ids ``{scope}-part``, ``-part-color``, ``-reset-part``, ``-reset-parts``): part select, color input,
    put the part back to its default, put every part back. ``bindObjectPartColors`` (``OBJECT_PART_COLORS_JS``) binds it.
    ``label`` names the row (by default "{object_label}の{part_select_label}の色"); a chrome passes a catalogue word, so 🌐 says it.
    ``compact`` shows icons only (🧽 one part, 🧽🧽 every part; the words stay their names and tooltips), for a narrow menu."""
    sc = _validate_part_scope(scope)
    normalized = normalize_object_parts(parts)
    first = initial_color if initial_color is not None else normalized[0]["default"]
    if not isinstance(first, str) or not _PART_HEX6.match(first):
        raise ValueError("initial_color must be #RRGGBB when provided")
    e = lambda text: escape(text, quote=True)
    options = "".join(f'<option value="{e(p["id"])}">{e(p["label"])}</option>' for p in normalized)
    named = label if label is not None else f"{object_label}の{part_select_label}の色"
    def reset(kind, said, icon):
        shown = f'aria-label="{e(said)}" title="{e(said)}">{icon}' if compact else f'>{e(said)}'
        return f'<button type="button" id="{sc}-{kind}" class="{e(control_class)}" {shown}</button>'
    words = "" if compact else e(part_select_label)
    return (f'<div class="object-part-colors" role="group" aria-label="{e(named)}" data-object-part-scope="{sc}">'
            f'<label>{words}<select id="{sc}-part" aria-label="{e(part_select_label)}">{options}</select></label>'
            f'<label>🎨<input type="color" id="{sc}-part-color" value="{first}" aria-label="{e(part_select_label + "の色")}"></label>'
            + reset("reset-part", reset_part_label.removeprefix("🧽 ") if compact else reset_part_label, "🧽")
            + reset("reset-parts", reset_all_label.removeprefix("🧽 ") if compact else reset_all_label, "🧽🧽") + '</div>')


# Browser helper ``bindObjectPartColors(scope, parts, options)``: bind the picker row of ``scope`` to its parts.
#
# ``options`` (all optional): ``root`` (where the row is, default ``document``; a row not yet on the page works too), ``paint``
# (``(part, hex)``, ``hex`` null for the default; by default the part's ``targets`` get its ``paint`` attribute), ``saved``
# (``{id: "#rrggbb"}`` to start from) and ``onChange`` (called with the changed colors, a fresh ``{id: "#rrggbb"}`` holding only
# the parts that differ from their default). Returns ``{sync, changed, set, load}`` (``load(colors)`` starts over from other kept
# colors, as a restored file or spell brings them, without onChange).
OBJECT_PART_COLORS_JS = asset_text("object-part-colors-js.js")


def object_part_colors_parts_json(parts: Sequence[Mapping[str, Any]]) -> str:
    """JSON for embed in module scripts (XSS-safe for <)."""
    normalized = normalize_object_parts(parts)
    payload = [
        {**p, "targets": list(p["targets"])} for p in normalized
    ]
    return script_json(payload, ensure_ascii=True)



def _example_cards(base: str = "./") -> str:
    """The example pages as cards, then the component state samples (empty, error, a very long title, 320px); ``base`` is the way to examples/ (``./examples/`` from the front page)."""
    return ('<section class="ui-grid"><article class="ui-card"><h2>Components</h2><p>Tokens, panels, cards, tags, controls and output surfaces.</p>'
            '<span class="ui-tag">modern</span> <span class="ui-tag">static</span></article>'
            '<article class="ui-card"><h2>🌍 World</h2><p>Built in the portfolio on these parts: <a href="https://myon-bioinformatics.github.io/tools/demos/world.html">'
            '🌍 the world</a>, the school, the parallel cities and the camera (the 🤖🔁 stubs are in its <a href="https://myon-bioinformatics.github.io/#tools">🧰 Tools</a>).</p></article>'
            '<article class="ui-card"><h2>Themes</h2><p><a href=\"' + base + 'github-like.html\">GitHub-like theme</a> · <a href=\"' + base + 'parts.html\">Parts × themes × layouts</a>: every block under every theme, the regression baseline.</p></article>'
            '<article class="ui-card"><h2>App shell</h2><p><a href=\"' + base + 'showcase.html\">Showcase</a>: header, rail or bottom bar, sections.</p></article>'
            '<article class="ui-card"><h2>Door-to-Door</h2><p><a href=\"' + base + 'door.html\">Pull-down and emoji transitions</a>: A → B, A ↔ B.</p></article>'
            '<article class="ui-card"><h2>Current item</h2><p><a href=\"' + base + 'current-item.html\">Highlight the current step in a list</a>.</p></article>'
            '<article class="ui-card"><h2>Play studio</h2><p><a href=\"' + base + 'play-studio.html\">Counter garden and Irony quest</a>.</p></article>'
            '<article class="ui-card"><h2>Timeline</h2><p><a href=\"' + base + 'timeline.html\">Dated events in UTC order</a>.</p></article>'
            '<article class="ui-card"><h2>Coordinates</h2><p><a href=\"' + base + 'coordinates.html\">Check a point, read a Maps URL, frame an area</a>.</p></article>'
            '<article class="ui-card"><h2>Image studio</h2><p><a href=\"' + base + 'image-studio.html\">Layer shapes, text, photos and heatmaps; export SVG, PNG or Base64; keep the history</a>.</p></article></section>' + partslib.state_samples_html())


def current_item_document() -> str:
    """Show the current item in a review workflow and a preview queue."""
    steps = partslib.current_items_html(("Prepare", "Verify", "Publish"), index=0, id="process-steps")
    preview = partslib.current_items_html(("Introduction", "Overview", "Introduction"), label="Preview", id="preview-items")
    body = ('<main class="ui-page ui-elements"><h1>Current item</h1>'
            '<section class="ui-panel"><h2>Review workflow</h2>' + steps
            + '<button id="next-step" type="button">Next step</button> '
            '<button id="clear-step" type="button">Clear current step</button></section>'
            '<section class="ui-panel"><h2>Preview queue</h2>' + preview
            + '<button id="next-preview" type="button">Next preview</button></section></main>')
    script = sourceslib._JS["current-item.js"] + """
for (const [listId, buttonId, initial] of [["process-steps", "next-step", 0], ["preview-items", "next-preview", -1]]) {
  const list = document.getElementById(listId);
  let index = initial;
  document.getElementById(buttonId).onclick = () => {
    index = (index + 1) % list.children.length;
    setCurrentItem(list, index);
  };
  if (listId === "process-steps") document.getElementById("clear-step").onclick = () => {
    index = -1;
    setCurrentItem(list, null);
  };
}
"""
    return pagelib.render_document(trusted_html=body + module_script(script), title="Current item", css=sourceslib.bundled_css())


def example_pages() -> dict[str, str]:
    """The pages that used to be examples/*.html and contract/v1/example.html, plus the front page, built in memory (path -> HTML)."""
    css = sourceslib.bundled_css()
    page = lambda body, title, theme="modern": pagelib.render_document(trusted_html=body, title=title, theme=theme, css=css)
    github_like = (
        '<main class="ui-page"><h1 class="ui-title">PSWB · GitHub-like</h1>'
        '<p class="ui-muted">The same semantic component contract with a different theme.</p><section class="ui-grid">'
        '<article class="ui-card"><h2>Repository card</h2><p>Theme files change presentation without changing semantic classes.</p>'
        '<span class="ui-tag">theme</span> <span class="ui-tag">contract-v1</span></article>'
        '<article class="ui-card"><h2>Controls</h2><label for="example-input">Example input</label>'
        '<input class="ui-input" id="example-input" value="shared semantic HTML"> <button class="ui-button" type="button">Example button</button></article>'
        '</section><section class="ui-panel"><h2>Output</h2><pre class="ui-output">ui-page / ui-panel / ui-card / ui-button / ui-input</pre></section></main>')
    contract = (
        '<main class="ui-page"><h1 class="ui-title">HTML contract v1</h1><p class="ui-muted">Canonical semantic fixture.</p>'
        '<section class="ui-panel"><div class="stub-toolbar"><label for="contract-query">Query</label>'
        '<input class="ui-input" id="contract-query" value="example"> <button class="ui-button" type="button">Run</button></div>'
        '<p class="stub-status ui-muted">Ready.</p><div class="stub-meta"><span class="ui-tag">contract-v1</span></div></section>'
        '<section class="ui-grid"><article class="ui-card"><h2>Card</h2><p>Consumer-owned content.</p></article></section>'
        '<pre class="ui-output">text-safe output</pre></main>')
    from pswlib.showcase import showcase_document   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
    from pswlib.play import play_document, timeline_document   # 🎮 #710: the Play studio and the zoned timeline live in pswlib/play.py
    return {
        "examples/index.html": page('<main class="ui-page"><h1 class="ui-title">PySaiyanWeBoo</h1><p class="ui-muted">Shared static UI contract for '
                                    'myon-bioinformatics projects.</p>' + _example_cards() + "</main>", "PSWB examples"),
        "examples/github-like.html": page(github_like, "PSWB GitHub-like theme", "github-like"),
        "examples/showcase.html": showcase_document(EXAMPLES["showcase"]),
        "examples/coordinates.html": component_document("coordinates"),
        "examples/current-item.html": current_item_document(),
        "examples/play-studio.html": play_document(),
        "examples/timeline.html": timeline_document(),
        "examples/door.html": component_document("door", EXAMPLES["door"]),
        "examples/image-studio.html": component_document("imagestudio"),
        "examples/parts.html": partslib.parts_document(),
        "contract/v1/example.html": page(contract, "PSWB HTML contract v1 fixture"),
        "ui.html": _index_page(),         # 🎛️ the front (Try it, the theme wall, rooms); the usage guide is index.html
    }


# --- Example data as Python (no examples/ files): specs the tools and pages use; `--example NAME` prints one as JSON ----------

from pswlib import parts as partslib  # 🧱 #710: page parts live in pswlib/parts.py

EXAMPLES: dict[str, Any] = json.loads(asset_text("examples.json"))


# Synthetic consumer data, not fetched research results or a second source of
# repository metadata. Consumers adapt their existing source of truth to this.
EXAMPLES.update({
    "catalog-report": {
        "schema": "pswb-catalog/1", "title": "Analysis report",
        "description": "Synthetic example: compare observations and inspect their evidence.",
        "items": [
            {"id": "comparison", "title": "Output comparison", "category": "Verification",
             "summary": "The sample outputs match.", "details": "Fixture only; no performance claim.",
             "links": [{"label": "Comparison data", "href": "./evidence/comparison.json"}]},
            {"id": "timing", "title": "Installation time", "category": "Measurement",
             "summary": "Not measured.", "details": "Do not replace unknown values with zero.",
             "links": [{"label": "Method", "href": "./evidence/method.txt"}]},
        ],
    },
    "catalog-states": partslib.state_catalog(),      # the component state samples, one item per component and state
    "catalog-projects": {
        "schema": "pswb-catalog/1", "title": "Project directory",
        "description": "Synthetic example: repository-owned metadata, shared presentation.",
        "items": [
            {"id": "viewer", "title": "資料ビューア 📚", "category": "Tools",
             "summary": "Browse local documents.", "details": "Python generates the page; no runtime server is required.",
             "links": [{"label": "Documentation", "href": "./guide.html"}]},
            {"id": "reports", "title": "Research reports", "category": "Research",
             "summary": "Inspect results and limitations.",
             "links": [{"label": "Reports", "href": "./reports/index.html"}]},
        ],
    },
    # Named internal-tool screen patterns (社内ツールの画面の型): same project list, twelve layouts.
    "tool-screens": {
        "schema": "pswb-tool-screens/1",
        "patterns": list(toolslib.TOOL_SCREEN_PATTERNS),
        "kanban": {"columns": [
            {"id": "todo", "title": "未着手", "items": [{"id": "p1", "title": "B社動画", "meta": "佐藤"}]},
            {"id": "doing", "title": "進行中", "items": [{"id": "p2", "title": "A社LP", "meta": "田中"}, {"id": "p3", "title": "C社バナー", "meta": "鈴木"}]},
            {"id": "pass", "title": "完了", "items": [{"id": "p4", "title": "D社チラシ", "meta": "高橋"}]},
        ]},
        "gantt": {"start": "2026-12-01", "end": "2026-12-31", "ticks": ["12/1", "12/15", "12/31"], "rows": [
            {"id": "g1", "title": "A社LP", "start": "2026-12-01", "end": "2026-12-12", "status": "doing"},
            {"id": "g2", "title": "B社動画", "start": "2026-12-08", "end": "2026-12-20", "status": "todo"},
            {"id": "g3", "title": "C社バナー", "start": "2026-12-14", "end": "2026-12-24", "status": "doing"},
        ]},
        "calendar": {"year": 2026, "month": 12, "events": [
            {"day": 12, "title": "A社LP", "id": "c1"}, {"day": 16, "title": "C社バナー", "id": "c2"},
            {"day": 20, "title": "B社動画", "id": "c3"},
        ]},
        "timeline": {"entries": [
            {"id": "t1", "when": "12/14", "title": "修正依頼を受けた"},
            {"id": "t2", "when": "12/11", "title": "初稿を提出した"},
            {"id": "t3", "when": "12/09", "title": "要件を確定した"},
        ]},
        "master-detail": {"id": "mdDemo", "items": [
            {"id": "m1", "title": "A社LP", "summary": "進行中", "facts": [["担当", "田中"], ["締切", "12/12"], ["予算", "480,000円"]]},
            {"id": "m2", "title": "C社バナー", "summary": "進行中", "facts": [["担当", "鈴木"], ["締切", "12/16"], ["予算", "300,000円"]]},
            {"id": "m3", "title": "B社動画", "summary": "未着手", "facts": [["担当", "佐藤"], ["締切", "12/20"], ["予算", "750,000円"]]},
        ]},
        "inbox": {"items": [
            {"id": "i1", "title": "外注費 80,000円", "meta": "C社バナー", "by": "鈴木"},
            {"id": "i2", "title": "追加撮影 45,000円", "meta": "B社動画", "by": "佐藤"},
        ]},
        "wizard": {"id": "wizDemo", "steps": [
            {"title": "案件", "html": "<p>案件名と締切を入れます。</p>"},
            {"title": "担当", "html": "<p>担当者と予算を入れます。</p>"},
            {"title": "確認", "html": "<p>内容を確認して登録します。</p>"},
        ]},
        "dashboard": {"stats": [["進行中", 2], ["今月売上", "178万円"], ["締切間近", 1]]},
        "bulk": {"id": "bulkDemo", "headers": ["案件", "担当"], "rows": [
            {"id": "b1", "cells": ["A社LP", "田中"]}, {"id": "b2", "cells": ["B社動画", "佐藤"]},
            {"id": "b3", "cells": ["C社バナー", "鈴木"]},
        ]},
        "history": {"entries": [
            {"id": "h1", "when": "12/14 10:02", "who": "田中", "field": "締切", "old": "12/16", "new": "12/19"},
            {"id": "h2", "when": "12/13 16:40", "who": "鈴木", "field": "担当", "old": "佐藤", "new": "田中"},
        ]},
    },
})


def example_data(name: str) -> Any:
    """A deep copy of a named EXAMPLES spec, including the two consumer catalogs."""
    try:
        return json.loads(json.dumps(EXAMPLES[name]))
    except KeyError:
        raise ValueError(f"unknown example: {name} (one of {', '.join(EXAMPLES)})") from None


# Sweep result for the layout switch on the front page (python -m btklib.layout_presets sweep ... --out candidates.json).
_INDEX_LAYOUT_CANDIDATES = {"schema": "pswb-layout-candidates/1", "presets": {
    name: {"passed": [320, 384, 768, 1280], "failed": []} for name in ("grid8", "compact", "device", "wide")}}


# --- The front page as a generic layout: one main view and rooms behind 🚪 --------------------------------------------------------------------
# GitHub Pages is not hand-built: index.html is front_document() over the library's own builders (see _index_page), kept equal by a test. To add something
# to the page, add a room made from a builder; to improve the page, improve the builder. The main view fills one 48px-barred viewport; a room opens over it
# through :target (no script; :has(:target) so a link to an anchor inside a room opens it too). Pixel values are multiples of 8.
FRONT_RESERVED = "rooms"




_FRONT_CSS = asset_text("front-css.css")


def front_css() -> str:
    """The rules of front_html(): the viewport-high main view, its bar, the rooms, and the seed dial and wall cells that ``bindSeed()`` drives."""
    return _FRONT_CSS


def front_rooms(rooms: Any) -> list[dict[str, str]]:
    """Checked rooms: ``id`` (a lowercase token, not "rooms", unique), ``emoji``, ``title``, ``text``, optional ``link`` and ``html`` (trusted; it must hold the element with that id)."""
    if not isinstance(rooms, (list, tuple)) or not 1 <= len(rooms) <= 24:
        raise ValueError("a front page has 1..24 rooms")
    seen, out = set(), []
    for room in rooms:
        if not isinstance(room, dict) or set(room) - {"id", "emoji", "title", "text", "link", "html"} or not {"id", "emoji", "title", "html"} <= set(room):
            raise ValueError("a room has id, emoji, title, html and optionally text and link")
        rid = room["id"]
        if not isinstance(rid, str) or not _TOKEN_RE.fullmatch(rid) or rid == FRONT_RESERVED or rid in seen:
            raise ValueError("a room id is a unique lowercase token, and not " + FRONT_RESERVED)
        if not isinstance(room["html"], str) or f'id="{rid}"' not in room["html"]:
            raise ValueError("a room's html holds the element whose id is the room's id")
        seen.add(rid)
        out.append({"id": rid, "emoji": _text_field(room["emoji"], "emoji", 16), "title": _text_field(room["title"], "title", 60),
                    "text": _text_field(room.get("text", ""), "text", 200, required=False),
                    "link": _text_field(room.get("link", "Open"), "link", 40), "html": room["html"]})
    return out


def front_html(main: str, rooms: Any, *, title: str, lead: str = "", tags: Any = (), icon: str | None = None, tools: str = "", back: Any = None) -> str:
    """A page that is one view and a door: ``main`` (trusted HTML) fills the viewport under a bar (``icon``, the ``title``, trusted ``tools`` such as seed_roll_html(),
    and 🚪); 🚪 opens the menu of ``rooms`` and each room opens over the view, ✖️ closes it. The menu's cards and the bars are built here from the rooms' data.
    ``back`` (as back_nav_html) puts the way back first in the menu, so the view keeps the whole screen."""
    checked = front_rooms(rooms)
    if not isinstance(main, str) or not isinstance(tools, str):
        raise ValueError("main and tools are HTML strings")
    if not isinstance(tags, (list, tuple)) or len(tags) > 6:
        raise ValueError("tags list at most 6 entries")
    if icon is not None:
        _require_local_or_https(icon, label="icon", allow_query=False)
    name = _text_field(title, "title", 80)
    door = '<a href="#rooms" aria-label="Rooms" title="Rooms">🚪</a>'
    close = '<a href="#" aria-label="Close" title="Close">✖️</a>'
    room = lambda inner, bar, rid="": ('<section class="ui-room"' + (f' id="{rid}"' if rid else "") + f'><nav class="ui-room-bar" aria-label="Rooms">{bar}</nav>'
                                       f'<div class="ui-page">{inner}</div></section>')
    cards = "".join(f'<article class="ui-card"><h2>{escape(r["emoji"])} {escape(r["title"])}</h2><p>{escape(r["text"])}</p><a href="#{r["id"]}">{escape(r["link"])} →</a></article>'
                    for r in checked)
    menu = room((pagelib.back_nav_html(back) if back is not None else "") + f'<header class="stub-header"><div><h2 class="ui-title">🚪 {escape(name)}</h2><p class="ui-muted">{escape(lead)}</p></div>'
                f'<div class="stub-meta">{"".join(partslib.badge(_text_field(t, "tag", 24)) for t in tags)}</div></header><section class="ui-grid">{cards}</section>', close, FRONT_RESERVED)
    picture = f'<img src="{escape(icon, quote=True)}" width="32" height="32" alt="{escape(name, quote=True)} icon">' if icon else ""
    return (f'<main class="ui-front"><header class="ui-front-bar">{picture}<h1 class="ui-front-title">{escape(name)}</h1>{tools}{door}</header>{main}</main>'
            + menu + "".join(room(r["html"], door + close) for r in checked))


def front_document(main: str, rooms: Any, *, title: str, lead: str = "", tags: Any = (), icon: str | None = None, tools: str = "", css: str = "",
                   scripts: str = "", document_title: str | None = None, favicon: str | None = None, theme: str = "modern",
                   gaze_label: str | None = None, back: Any = None) -> str:
    """front_html() as a single-file page: the bundled CSS, front_css(), your ``css`` (trusted), and ``scripts`` (trusted module script tags, e.g. from module_script()).
    Set gaze_label to the blink action name to include the interactive header avatar."""
    if gaze_label is not None:
        avatar = component_parts("gaze-avatar", label=gaze_label)
        tools = avatar["html"] + tools
        css += avatar["css"]
        scripts += module_script(avatar["js"])
    return pagelib.render_document(trusted_html=front_html(main, rooms, title=title, lead=lead, tags=tags, icon=icon, tools=tools, back=back) + scripts,
                           title=document_title or title, theme=theme, css=sourceslib.bundled_css() + front_css() + css, favicon=favicon, touch_icon=icon)


def _index_page() -> str:
    """The front page (index.html): front_document() over the library's own builders; nothing in it is written for the page alone.
    🎛️ The switches and 🎲 the seeded wall are the main view (the web UI and its themes); the parts, the request draft and the way to the
    portfolio's demos are rooms behind 🚪."""
    presets = example_data("layout-presets")
    tiles = "".join(f"<li>tile {i}</li>" for i in range(1, 9))
    main = ('<div class="ui-front-view"><div class="ui-page"><section class="ui-panel" id="try"><h2>🎛️ Try it</h2><p class="ui-muted">The switches act at once: '
            'no reload. The theme and the seed are saved in this browser; the layout is plain CSS. The seed is the same palette Python draws '
            f'(<code>pysaiyanweboo.random_theme</code>).</p>{themelib.theme_switch_html()}{partslib.seed_dial_html()}{themelib.layout_switch_html(presets, _INDEX_LAYOUT_CANDIDATES)}'
            f'<ul class="ui-matrix-tiles">{tiles}</ul></section><section class="ui-panel" id="wall"><h2>🎲 Random themes, side by side</h2>'
            f'<p class="ui-muted">Twelve seeded palettes at once; tap one to wear it. Every text pair meets WCAG AA by construction.</p>{themelib.theme_wall(range(12))}'
            '</section></div></div>')
    demos = "https://myon-bioinformatics.github.io/tools/demos/"
    rooms = [
        {"id": "parts", "emoji": "🧩", "title": "Parts", "text": "Every example page: components, themes, the app shell, studios, patterns and screens.",
         "link": "Open the parts", "html": f'<section class="ui-panel" id="parts"><h2>🧩 Parts</h2>{_example_cards("./examples/")}</section>'},
        {"id": "curl", "emoji": "📋", "title": "Request draft", "text": "Paste a curl command: it is read in the page and never run.",
         "link": "Open the draft", "html": partslib.curl_panel_html()},
        {"id": "demos", "emoji": "🌍", "title": "World", "text": "🌍 The world, 🏫 the school, 🗼 the parallel cities and 🎬 the camera: built on these parts "
         "and themes, in the portfolio.", "link": "Open the world",
         "html": '<section class="ui-panel" id="demos"><h2>🌍 World</h2><p class="ui-muted">Built on these parts and themes, in the portfolio '
                 '(its 🧰 Tools has the 🤖🔁 stubs).</p>'
                 '<p class="ui-links">' + " · ".join(f'<a href="{demos}{href}">{label}</a>' for label, href in (
                     ("🌍 World", "world.html"), ("🏫 School", "world.html#school"), ("🗼 Parallel cities", "world.html#tokyo"), ("🎬 Camera", "world.html#camera"))) + "</p></section>"},
        {"id": "guide", "emoji": "🧩", "title": "機能一覧", "text": "Every CLI option and public name, read from the code.",
         "link": "Open the guide", "html": '<section class="ui-panel" id="guide"><h2>🧩 機能一覧</h2><p class="ui-muted">The usage guide lists '
                                           'every option and every public name of pysaiyanweboo.py, read from the code at build time.</p>'
                                           '<p class="ui-links"><a href="./">🧩 機能一覧</a></p></section>'},
    ]
    css = themelib.layout_presets_css(presets) + _WALL_CSS
    scripts = (module_script(sourceslib.EMBEDDED_UI_JS + "bindTheme();\n") + module_script(sourceslib._JS["theme.js"] + "bindSeed();\n") + module_script(sourceslib._JS["curl.js"]))
    return front_document(main, rooms, title="PySaiyanWeBoo", lead="Shared static-first UI contract for myon-bioinformatics projects.",
                          tags=("v1", "build-free"), icon="./docs/brand/icon.png", tools=themelib.seed_roll_html(), gaze_label="Blink", css=css, scripts=scripts,
                          document_title="PySaiyanWeBoo — static UI contract", favicon="./docs/brand/favicon.png",
                          back="myon-bioinformatics/PySaiyanWeBoo")   # 🏠 first behind the 🚪 door


def write_examples(directory: str | Path) -> list[str]:
    """Write each example spec as ``directory/examples/NAME.json`` (for tools whose CLI takes a file path); returns the paths."""
    written = []
    for name in EXAMPLES:
        target = Path(directory) / "examples" / f"{name}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(EXAMPLES[name], ensure_ascii=False, indent=2) + "\n")
        written.append(f"examples/{name}.json")
    return written


def write_site(directory: str | Path) -> list[str]:
    """Write example_pages() and the browser modules under ``directory`` (CI screenshots, local viewing, Node tests); returns the paths."""
    written = []
    for name, html in example_pages().items():
        target = Path(directory) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(html)
        written.append(name)
    # The generated front page references these local brand images.
    source_root = Path(__file__).resolve().parent
    for name in ("docs/brand/icon.png", "docs/brand/favicon.png"):
        source, target = source_root / name, Path(directory) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
        written.append(name)
    return written + sourceslib.write_js(directory) + write_examples(directory)


def _write_utf8_stdout(text: str) -> None:
    if hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write(text.encode("utf-8"))
    else:
        sys.stdout.write(text)


def _register_brand_theme(path: Path) -> str:
    brand = json.loads(path.read_text(encoding="utf-8"))
    name = str(brand["name"])
    themelib.theme_css(name, dict(brand["tokens"]))
    return name


def _overlay_model_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if not (args.site and args.overlay and args.output_dir):
        parser.error("--overlay-model requires --site, --overlay and --output-dir")
    allowed = {"overlay_model", "site", "guide_dir", "overlay", "overlay_root", "output_dir"}
    conflicts = [action.option_strings[-1] for action in parser._actions if action.option_strings and action.dest not in allowed
                 and getattr(args, action.dest, action.default) != action.default]
    if conflicts:
        parser.error("--overlay-model cannot be combined with " + ", ".join(conflicts))
    if args.command:
        parser.error("unexpected arguments: " + " ".join(args.command))
    if args.guide_dir and (args.guide_dir.startswith("/") or ".." in Path(args.guide_dir).parts):
        parser.error("--guide-dir is a folder inside --site")
    root = args.overlay_root or args.site
    actual = args.site / args.guide_dir / "index.html"
    if args.overlay_model.resolve().is_relative_to(root.resolve()) or args.output_dir.resolve().is_relative_to(root.resolve()):
        parser.error("the saved model and overlay output must be outside the public site")
    if not actual.resolve().is_relative_to(root.resolve()):
        parser.error("--site must be inside --overlay-root")
    try:
        model = args.overlay_model.read_text(encoding="utf-8")
        if not model.strip():
            parser.error("--overlay-model must not be empty")
        if not actual.is_file():
            parser.error("--site must contain the already built index.html")
        found = guidelib.guide_overlay(model, actual, site_root=root, output_dir=args.output_dir)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    for path in [*sorted(args.output_dir.glob("overlay-*.png")), args.output_dir / "overlay.md"]:
        print(path)
    for line in found:
        _say("🧪", line)
    return 1 if found and args.overlay == "strict" else 0


def _page_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.site:                                           # 📘 the whole guide under DIR, as the Pages workflow builds it
        try:
            if args.brand:
                _register_brand_theme(args.brand)
            if args.overlay and not args.output_dir:
                parser.error("--overlay needs --output-dir")
            for path in guidelib.guide_site(args.page, args.site, dir=args.guide_dir, repository=args.repository, features=args.features or None,
                                   features_config=args.features_config, layouts=json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None,
                                   log=sys.stderr, hosted_modules=args.hosted_modules, overlay=args.output_dir if args.overlay else None,
                                   overlay_root=args.overlay_root, model_output=args.model_output):
                print(path)
        except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
            parser.error(str(exc))
        off = [line for line in (args.output_dir / "overlay.md").read_text(encoding="utf-8").splitlines() if line.startswith("- ")] if args.overlay else []
        for line in off:
            _say("🧪", line[2:])
        return 1 if off and args.overlay == "strict" else 0
    try:
        spec = guidelib._spec_file(args.page)
        if args.brand:
            _register_brand_theme(args.brand)
        layouts = json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None
        if args.features_config:
            if args.features:
                parser.error("--features-config cannot be combined with --features")
            config = guidelib._spec_file(args.features_config)
            spec = guidelib._put_features(spec, guidelib._feature_config_sections(config), source_key=args.features_config.name)
        for module in args.features:
            spec = guidelib.add_features(spec, module)
        if args.run_steps:
            spec = runbooklib.run_steps(spec, cwd=Path.cwd(), log=sys.stderr)
        if args.home_screen:
            spec, files = guidelib.home_screen(spec, args.home_screen)
            if args.page.suffix == ".toon":                         # 📜 the spec is written back in the language it was read in
                import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
                from ironlib.json_structure import dump_toon
                written = dump_toon(spec)
            else:
                written = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
            for name, data in {**files, args.page.name: written.encode("utf-8")}.items():
                (args.home_screen / name).write_bytes(data)
        page = pagelib.page_document(spec, layouts=layouts)
        sys.stdout.write(pagelib.add_back_nav(page, args.repository, chrome=True) if args.repository else page)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
        parser.error(str(exc))
    return 0


def _bundle_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    try:
        brand = None
        if args.brand:
            spec = json.loads(args.brand.read_text(encoding="utf-8"))
            brand = (str(spec["name"]), dict(spec["tokens"]))
        extra = args.extra_css.read_text(encoding="utf-8") if args.extra_css else ""
        layouts = json.loads(args.layouts.read_text(encoding="utf-8")) if args.layouts else None
        options = {"theme": args.theme, "brand": brand, "extra_css": extra, "layouts": layouts}
        if args.bundle:
            fields = write_bundle(args.bundle, note=args.note, **options)
            sys.stdout.write(f"{args.bundle} commit={fields['commit'][:8]} sha256={fields['sha256'][:8]}\n")
        problems = check_bundle(args.bundle_check, **options) if args.bundle_check else []
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    for problem in problems:
        sys.stderr.write(problem + "\n")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = _IconParser(description=__doc__)
    parser.add_argument("--title", default="PySaiyanWeBoo", help="page title (default %(default)s)")
    parser.add_argument("--theme", choices=THEMES + CANDIDATE_THEMES, default="modern", help="theme (default %(default)s)")
    parser.add_argument("--css", type=Path, help="trusted CSS file to embed")
    parser.add_argument("--catalog", type=Path, metavar="FILE",
                        help="print a script-free page for a pswb-catalog/1 JSON spec and exit")
    parser.add_argument("--parts", action="store_true", help="print the parts × themes × layouts page (see parts_document; --brand adds a registered theme) and exit")
    parser.add_argument("--page", type=Path, metavar="FILE",
                        help="print a self-contained page for a pswb-page/1 JSON spec, or 📜 TOON when FILE ends in .toon (see page_document; --brand registers its theme, --layouts adds presets) and exit")
    parser.add_argument("--repository", metavar="OWNER/REPO", help="with --page: put the way back first — 🏠 the owner's portfolio · 🐙 the repository (see back_nav_html)")
    parser.add_argument("--home-screen", type=Path, metavar="DIR", help="with --page: 🏠 read the spec's icon under DIR and write icon-180/192/512.png, the manifest and the spec with home (Base64 cache) there (see home_screen)")
    parser.add_argument("--features", type=Path, action="append", default=[], metavar="FILE", help="with --page: 🧩 add every CLI command and public name of this Python file to the 機能一覧 tab (repeatable; see add_features)")
    parser.add_argument("--features-config", type=Path, metavar="FILE",
                        help="with --page: JSON list (📜 TOON for *.toon) of Python sources and required CLI invocations")
    parser.add_argument("--guide-dir", default="", help="guide subdirectory inside --site")
    parser.add_argument("--hosted-modules", action="store_true", help="with --page and --site: publish and import the guide's runbook modules")
    parser.add_argument("--run-steps", action="store_true", help="with --page: 🤖 run the runbook steps marked run: true here first and show what came out (see run_steps)")
    parser.add_argument("--model-output", type=Path, metavar="FILE", help="with --page and --site: save the effective guide model HTML outside the public site without a browser, for --overlay-model after later builds")
    parser.add_argument("--overlay-model", type=Path, metavar="FILE", help="with --site, --overlay and --output-dir: compare the existing index.html to this saved model without regenerating the guide or its assets")
    parser.add_argument("--overlay", choices=("report", "strict"), help="with --page or --overlay-model, --site and --output-dir: 🧪 lay the guide's 型 over the built guide (see guide_model, page_overlay) and write overlay-<width>.png and overlay.md there; strict exits 1 where they do not lie on each other, report only says so")
    parser.add_argument("--overlay-root", type=Path, metavar="DIR", help="with --overlay or --model-output: public root served by BrowserTestKit (default: --site); --site may be a guide subdirectory inside it, while the saved model stays outside")
    parser.add_argument("--component", metavar="NAME", help="print one component of COMPONENTS (a page by default; --part html, css, js or json)."
                        " A spec comes from --spec FILE (- for stdin), keyword arguments from --set KEY=VALUE (JSON values, else text); --component list names them")
    parser.add_argument("--spec", type=Path, metavar="FILE", help="with --component: the spec, the builder's first argument (- reads stdin)")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="with --component: one keyword argument for the builder")
    parser.add_argument("--part", choices=("page", "html", "css", "js", "json"), default="page", help="with --component: what to print (default %(default)s)")
    parser.add_argument("--example", metavar="NAME", help="print one example spec as JSON and exit (including catalog-report, catalog-projects)")
    parser.add_argument("--btk-adapter", metavar="ID", help="print one BrowserTestKit platform adapter (btk-platform-adapter/1) as JSON and exit; `list` names them")
    parser.add_argument("--url", metavar="URL", help="with --btk-adapter: the address of the page to check (default: the local example server)")
    parser.add_argument("--site", type=Path, metavar="DIR",
                        help="write the example pages, the front page (ui.html), js/ and examples/*.json under DIR and exit;"
                             " with --page: 📘 the repository's guide under DIR (index.html, guide.page.json, icons), decided as CI does (see guide_site)")
    parser.add_argument("--theme-wall", type=int, metavar="N",
                        help="print a page showing N seeded random themes side by side and exit")
    parser.add_argument("--css-bundle", action="store_true",
                        help="embed every PSWB stylesheet and theme (see bundled_css) in the page")
    bundle = parser.add_argument_group("📦 consumer stylesheet (see write_bundle, check_bundle)")
    bundle.add_argument("--bundle", type=Path, metavar="FILE", help="write core_css(--theme) + --brand + --extra-css to FILE under a provenance header and exit")
    bundle.add_argument("--bundle-check", type=Path, metavar="FILE", help="exit 1 if FILE is not what --bundle would write now")
    bundle.add_argument("--brand", type=Path, metavar="FILE", help="with --bundle, --bundle-check, --page or --parts: a JSON {\"name\": ..., \"tokens\": {\"--ui-bg\": ...}} palette")
    bundle.add_argument("--extra-css", type=Path, metavar="FILE", help="with --bundle or --bundle-check: the consumer's own rules appended after the theme")
    bundle.add_argument("--layouts", type=Path, metavar="FILE", help="with --bundle, --bundle-check or --page: a pswb-layout-presets/1 JSON (python -S pysaiyanweboo.py --example page-layouts) made switchable")
    bundle.add_argument("--note", default="", help="with --bundle: one line kept in the header (who generated it)")
    bundle.add_argument("--check-theme", type=Path, metavar="FILE", help="exit 1 listing why the --brand-shaped JSON palette in FILE would not read (see check_theme)")
    parser.add_argument("--asset-base", help="with --with-scripts: local directory whose js/ holds the shared modules (HTTPS is rejected)")
    parser.add_argument(
        "--with-scripts",
        nargs="*",
        metavar="NAME",
        help="opt-in shared JS module names under js/ (requires local --asset-base; default ui.js)",
    )
    parser.add_argument("--embed-ui", action="store_true", help="embed the built-in ui.js ES module")
    parser.add_argument("--module-mode", choices=("inline", "data"), default="inline", help="how --embed-ui carries the module (default %(default)s)")
    parser.add_argument("--trusted-html", action="store_true", help="interpret stdin as authored HTML, not user text")
    parser.add_argument("--sri", type=Path, metavar="FILE",
                        help="print the sha384 SRI and SHA-256 hex of FILE (for pinning a new asset) and exit")
    parser.add_argument("--output-dir", type=Path, metavar="DIR", help="with --overlay or --overlay-model: where its pictures and overlay.md go")
    studio = parser.add_argument_group("🖌️ image studio (see studio_render, studio_png_payload)")
    studio.add_argument("--studio-render", type=Path, metavar="FILE", help="check an ironmate-image-studio/1 scene and print it as SVG (or --format json); exit 2 on an invalid scene")
    studio.add_argument("--studio-base64", type=Path, metavar="FILE", help="print a PNG file as Base64 for hand-off (--data-uri for a data URI); a non-PNG is exit 2")
    studio.add_argument("--format", choices=("svg", "json"), default="svg", help="with --studio-render: SVG (default) or the checked scene as JSON")
    studio.add_argument("--scale", type=float, default=1, metavar="N", help="with --studio-render: output scale 0.25 to 8 (default 1)")
    studio.add_argument("--data-uri", action="store_true", help="with --studio-base64: print data:image/png;base64,... instead of the bare Base64")
    studio.add_argument("-o", "--output", type=Path, metavar="FILE", help="with the --studio-* options: write here instead of stdout (refuses to overwrite)")
    studio.add_argument("--force", action="store_true", help="with --output: replace an existing file")
    parser.add_argument("command", nargs="*", help=argparse.SUPPRESS)
    for action in parser._actions:                                           # the icon table above leads each option's help
        glyph = CLI_ICONS.get(action.dest)
        if glyph and action.help and action.help is not argparse.SUPPRESS:
            action.help = _cli_glyph(glyph, sys.stdout) + action.help
    args = parser.parse_args(argv)
    if args.model_output is not None and (not (args.page and args.site) or args.overlay_model is not None):
        parser.error("--model-output requires --page and --site, without --overlay-model")
    if args.overlay_model is not None:
        return _overlay_model_main(parser, args)
    if args.overlay and not (args.page and args.site):
        parser.error("--overlay requires --page and --site, or --overlay-model")
    if args.studio_render or args.studio_base64:
        from pswlib.studio import _studio_main   # 🖌️ #717: the studio lives in pswlib/studio.py

        return _studio_main(parser, args)
    if args.command:
        parser.error("unexpected arguments: " + " ".join(args.command))
    if args.parts:
        try:
            themes = list(PARTS_THEMES)
            if args.brand:
                themes.append(_register_brand_theme(args.brand))
            sys.stdout.write(partslib.parts_document(themes=themes))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        return 0
    if args.hosted_modules and not (args.page and args.site):
        parser.error("--hosted-modules requires --page and --site")
    if args.overlay_root is not None and not (args.page and args.site and (args.overlay or args.model_output)):
        parser.error("--overlay-root requires --page, --site and --overlay or --model-output")
    if args.page:
        return _page_main(parser, args)
    if args.check_theme:
        try:
            spec = json.loads(args.check_theme.read_text(encoding="utf-8"))
            problems = themelib.check_theme(dict(spec["tokens"] if "tokens" in spec else spec))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        for problem in problems:
            sys.stderr.write(problem + "\n")
        return 1 if problems else 0
    if args.bundle or args.bundle_check:
        return _bundle_main(parser, args)
    if args.sri:
        try:
            raw = args.sri.read_bytes()
        except OSError as exc:
            parser.error(str(exc))
        sys.stdout.write(f"{sri(raw)}\nsha256 {hashlib.sha256(raw).hexdigest()}\n")
        return 0
    if args.component:
        try:
            result = _component_main(args)
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
        _write_utf8_stdout(result)
        return 0
    if args.example:
        try:
            result = json.dumps(example_data(args.example), ensure_ascii=False, indent=2) + "\n"
            _write_utf8_stdout(result)
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.btk_adapter:
        try:
            sys.stdout.write("\n".join(sorted(BTK_ADAPTERS)) + "\n" if args.btk_adapter == "list"
                             else json.dumps(btk_adapter(args.btk_adapter, args.url), ensure_ascii=False, indent=2) + "\n")
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if args.site:
        try:
            for name in write_site(args.site):
                print(name)
        except OSError as exc:
            parser.error(str(exc))
        return 0
    if args.catalog:
        try:
            result = partslib.catalog_document(json.loads(args.catalog.read_text(encoding="utf-8")), theme=args.theme)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        _write_utf8_stdout(result)
        return 0
    if args.theme_wall is not None:
        try:
            sys.stdout.write(themelib.theme_wall_document(args.theme_wall))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        return 0
    if args.with_scripts is not None and not args.asset_base:
        parser.error("--with-scripts requires --asset-base")
    try:
        content = sys.stdin.read()
        css = (sourceslib.bundled_css() if args.css_bundle else "") + (args.css.read_text(encoding="utf-8") if args.css else "")
        if args.with_scripts is None:
            scripts: tuple[str, ...] = ()
        else:
            names = tuple(args.with_scripts) if args.with_scripts else ("ui.js",)
            scripts = shared_scripts(args.asset_base, names=names)
        result = pagelib.render_document(
            content,
            title=args.title,
            theme=args.theme,
            css=css,
            scripts=scripts,
            embedded_modules=("ui.js",) if args.embed_ui else (),
            module_mode=args.module_mode,
            trusted_html=content if args.trusted_html else None,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.write(result)
    return 0


from pswlib import sources as sourceslib  # 📦 #710: the browser modules and stylesheets live in pswlib/sources.py

if __name__ == "__main__":
    raise SystemExit(main())


