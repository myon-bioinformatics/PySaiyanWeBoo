"""Repository diagnostics page and build metadata, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.diagnostics``.
"""

from __future__ import annotations

import os
import re
from html import escape

from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib.shared import _require_local_or_https, _require_local_script_path, classic_script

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
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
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
