"""Pinned assets, bundles and shared script links: source_commit, bundle_css, write_bundle, check_bundle, sri, verify_pinned_asset, fetch_pinned_asset and shared_scripts, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.bundles``.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import hmac
import math
import re
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pswlib import theme as themelib  # 🎨 #710: themes live in pswlib/theme.py
from pswlib.shared import _require_local_script_path, installed_commit
from pswlib.theme import core_css

_REMOTE_ASSET_MAX_BYTES = 8 * 1024 * 1024

def source_commit() -> str | None:
    """The git commit this module came from: pip's install record when installed from git (the consumers' pinned
    dependency), else the checkout's HEAD when run from the repository, else None. Stdlib only, no subprocess."""
    commit = installed_commit()
    if commit:
        return commit
    git = Path(__file__).resolve().parent.parent / ".git"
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
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    _require_local_script_path(asset_base, label="asset_base")
    if not names:
        raise ValueError("names must not be empty")
    unknown = sorted(set(names) - set(sourceslib.SHARED_SCRIPT_NAMES))
    if unknown:
        raise ValueError(f"unknown shared script: {', '.join(unknown)}")
    return tuple(f'{asset_base.rstrip("/")}/js/{name}' for name in names)
