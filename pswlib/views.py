"""Views: one page that holds many #views, and the Markdown blocks a view's text is read as, split out of pysaiyanweboo.py (#710).

``views_html`` joins views into one screen, ``view_files`` gives the markup a deferred view leaves out of the page,
and ``markdown_blocks`` splits Markdown into blocks. ``pysaiyanweboo`` does not re-export these names: callers import
them from ``pswlib.views``. Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the
first call, so this module can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import functools
import posixpath
import re
import sys
from collections.abc import Mapping
from html import escape, unescape
from typing import Any, Sequence
from urllib.parse import urlsplit, urlunsplit

from pswlib import page as pagelib

_ENTRY_NAMES = (
    "_attr_json", "_css_once", "_element_id", "bundled_css", "js_source",
)
_bound = False


def _bind_entry() -> None:
    """Copy the helpers that still live in ``pysaiyanweboo`` into this module's globals, once it has finished loading."""
    global _bound
    if _bound:
        return
    entry = sys.modules.get("pysaiyanweboo")
    if entry is None or not hasattr(entry, "main"):
        import pysaiyanweboo as entry  # noqa: F811
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import parts as partslib  # #710: page parts live in pswlib/parts.py
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
    missing = [name for name, src in sources.items() if not hasattr(src, name)]
    if missing:
        raise ImportError(f"pysaiyanweboo is missing {missing}")
    globals().update({name: getattr(src, name) for name, src in sources.items()})
    _bound = True


def _from_entry(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        _bind_entry()
        return fn(*args, **kwargs)
    return wrapper


@_from_entry
def view_tabs(views: tuple[tuple[str, str], ...], *, grouped: bool = False) -> str:
    """🗂️ Escaped tabs for views.js: pair with ``<section id="name" data-ui-view>`` panels (the first, or ``#home``, shows by default);
    the open view's tab is marked ``aria-current``."""
    names = [_element_id(name) for name, _ in views]
    if not names or len(set(names)) != len(names):
        raise ValueError("views require unique names")
    attrs = f' class="ui-view-tabs" data-ui-view-group="{escape(names[0], quote=True)}" hidden' if grouped else ""
    return f'<nav aria-label="Views"{attrs}>' + ' '.join(
        f'<a class="ui-button" href="#{escape(name)}" data-ui-nav="{escape(name)}">{escape(label)}</a>'
        for name, label in views) + '</nav>'


@_from_entry
def markdown_blocks(text: str) -> list[dict[str, Any]]:
    """🧱 The Markdown 💾 writes (``pageMarkdown``), read back into blocks of plain words, for a format that is not Markdown:
    ``heading`` (``level``), ``text``, ``quote``, ``item`` (``depth``, ``mark``: ``•`` or ``1.``), ``table`` (``rows`` of cells),
    ``code`` (``lang``, its lines as written) and ``rule``. A link reads ``words (address)``, a picture its words, and the marks of
    bold, emphasis, code and escaping are taken off. It reads what that writer makes, not all of Markdown: anything else is a
    paragraph. A 💾 row hears these blocks (``ui-chrome-action``'s ``detail.blocks``); what file they become is its owner's to say
    (a Word, an Excel or a PowerPoint file is Ironmate's: ``ironlib.page_ooxml``). 🧭 #690: this is the spec of the chrome's
    ``markdownBlocks`` (same blocks in the browser), so it stays here; all of Markdown, with ``runs``, is markdown's ``markdown_to_blocks``."""
    if not isinstance(text, str):
        raise ValueError("markdown is text")

    def words(line: str) -> str:
        line = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r"\1 (\2)", line)
        line = re.sub(r"`([^`]*)`", r"\1", line)
        return re.sub(r"\\([\\`*_\[\]|])", r"\1", re.sub(r"(?<!\\)\*\*?", "", line))
    lines, blocks, i = text.replace("\r\n", "\n").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        fence = re.fullmatch(r"(`{3,})([\w+-]*)", line)
        if fence:
            end = next((j for j in range(i + 1, len(lines)) if lines[j] == fence[1]), len(lines))
            blocks.append({"kind": "code", "lang": fence[2], "text": "\n".join(lines[i + 1:end])})
            i = end + 1
            continue
        heading, item = re.fullmatch(r"(#{1,6}) (.*)", line), re.fullmatch(r"( *)(- |\d+\. )(.*)", line)
        if not line.strip():
            i += 1
        elif heading:
            blocks.append({"kind": "heading", "level": len(heading[1]), "text": words(heading[2])})
            i += 1
        elif line == "---":
            blocks.append({"kind": "rule"})
            i += 1
        elif item:
            blocks.append({"kind": "item", "depth": min(len(item[1]) // 2, 8), "mark": "•" if item[2] == "- " else item[2].strip()[:8], "text": words(item[3])})
            i += 1
        elif line.startswith("| ") and line.endswith(" |"):
            rows = []
            while i < len(lines) and lines[i].startswith("| ") and lines[i].endswith(" |"):
                rows.append([words(cell.strip()) for cell in re.split(r"(?<!\\)\|", lines[i][2:-2])])
                i += 1
            blocks.append({"kind": "table", "rows": [row for n, row in enumerate(rows) if n != 1 or any(cell != "---" for cell in row)]})
        else:
            quote, said = line.startswith(">"), []
            while (i < len(lines) and lines[i].strip() and lines[i].startswith(">") == quote
                   and not (said and re.fullmatch(r"(?:`{3,}[\w+-]*|#{1,6} .*|---| *(?:- |\d+\. ).*|\| .* \|)", lines[i]))):
                said.append(re.sub(r"^> ?", "", lines[i]) if quote else lines[i])
                i += 1
            blocks.append({"kind": "quote" if quote else "text", "text": "\n".join(words(re.sub(r"  $", "", part)) for part in said)})
    return blocks


# ── 🧰 views: one page, many #views (a site's tools as panels of one screen) ──────────────────────────────────────────────────────
_VIEW_LINK = re.compile(r'(?P<attr>\b(?:href|src)=)(?P<quote>["\'])(?P<url>[^"\']*)(?P=quote)')


_VIEW_SCRIPT = re.compile(r"<script\b[^>]*>.*?</script>", re.S)


@_from_entry
def view_name(source: str, at: str = "tools/index.html") -> str:
    """🧰 The #name a document has as a view of the screen ``at``: one built for the screen's own folder names itself (``tools/#gif``),
    another is its path under that folder (``tools/heatmap/index.html`` → ``heatmap``, ``tools/a/b/index.html`` → ``a-b``)."""
    folder = posixpath.dirname(at)
    return source.partition("#")[2] or re.sub(r"(?:/index)?\.html$", "", source.removeprefix(folder + "/" if folder else "")).replace("/", "-")


@_from_entry
def _view_rebase(markup: str, source: str, name: str, at: str, root: bool = False) -> str:
    """Every relative ``href`` / ``src`` of ``markup`` (written for ``source``) as seen from the screen ``at`` (``root``: from the site's
    root, ``/tools/…``); a link to the document itself becomes ``#name``. Script bodies stay as they are (a ``<script src>`` moves)."""
    def move(match):
        parts = urlsplit(match["url"])
        if not parts.path or parts.scheme or parts.netloc or parts.path.startswith("/"):
            return match[0]
        where = posixpath.normpath(posixpath.join(posixpath.dirname(source), parts.path))
        if where in (posixpath.dirname(source), source) and not root and not parts.query:
            url = "#" + (parts.fragment or name)                                      # the document itself: its view (or its #section)
        else:
            rel = posixpath.relpath(where, posixpath.dirname(at) or ".")
            path = "/" + where if root else "./" if rel == "." else "./" + rel + ("/" if parts.path.endswith("/") else "")
            url = urlunsplit(("", "", path + ("/" if root and parts.path.endswith("/") else ""), parts.query, parts.fragment))
        return match["attr"] + match["quote"] + url + match["quote"]
    pieces = re.split(r"(<script\b[^>]*>.*?</script>)", markup, flags=re.S)
    return "".join(_VIEW_LINK.sub(move, piece) if i % 2 == 0 else re.sub(r"<script\b[^>]*>", lambda tag: _VIEW_LINK.sub(move, tag[0]), piece, count=1)
                   for i, piece in enumerate(pieces))


@_from_entry
def _view_title(page: str, name: str) -> str:
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    return unescape(title[1]).strip() if title else name


@_from_entry
def _view_join(page: str, source: str, name: str, at: str, shared_css: Sequence[str] = ()) -> tuple[str, str, str]:
    """(title, markup, body class) of a document as a joined view: its <head>'s own styles and scripts (the shared sheet, the name, the
    icons and the viewport are the screen's), then its <body>, links rebased (``_view_rebase``)."""
    title = _view_title(page, name)
    page = re.sub(r"^\s*<!doctype html>\s*|<html\b[^>]*>|</html>\s*$", "", page, flags=re.I)   # a page may leave <head> / <body> implied
    head = re.search(r"<head>(.*?)</head>", page, re.S)
    body = re.search(r"<body\b([^>]*)>(.*)</body>", page, re.S)
    classes = re.search(r'\bclass="([^"]*)"', body[1]) if body else None
    head, body = (head[1] if head else ""), (body[2] if body else page[head.end():] if head else page)
    # Strip document metadata, never literal markup inside a script (e.g. a nested frame's CSP).
    metadata = re.compile("(" + _VIEW_SCRIPT.pattern + r')|<meta\b[^>]*>|<title>.*?</title>|<link rel="(?:icon|apple-touch-icon|manifest)"[^>]*>', re.S)
    head, body = (metadata.sub(lambda match: match[1] or "", part) for part in (head, body))
    # 🆔 a block without an id is named after what it holds (_block_id), so the same tabs or dialog in two views take their view's name
    markup = re.sub(r"\bui-(?:tabs|dialog|progress|fold|filter|switch|menu)-[0-9a-f]{8}\b", rf"\g<0>-{name}", _view_once(head + body, shared_css))
    return title, _view_rebase(markup, source, name, at), classes[1] if classes else ""


@_from_entry
def _view_once(markup: str, shared_css: Sequence[str] = ()) -> str:
    """🧹 A joined view without what the screen already holds (#689): of its styles, the shared sheet's sources (the
    screen links the shared sheet once; ``tabs_css()`` and page_fragment_css's own rules go to the views' own sheet, ``views_css``) and a
    style said twice; of its module scripts, sheet.js (the views' module carries it once, and it binds a sheet when the sheet first opens),
    coachmark.js (the views' module carries it once, and it binds a view's coachmarks when the view shows: ui-chrome-view), its ``ui-chrome-rows`` declaration (read at build time, so nine views do not repeat one id) and a module said twice (``effect_html``'s cards share one). A view keeps every other style and script it needs when it opens, and a
    ``<template>`` inside it stays as it is."""
    # 🧺 shared_css: stylesheets the host says several views repeat (a figure's, a manuscript's): the views' own sheet carries each once
    shared, seen, carried = (bundled_css(), pagelib._TABS_CSS, pagelib._PAGE_FRAGMENT_CSS), set(), (js_source("sheet.js"), js_source("coachmark.js"))
    def once(match):
        if match[0].startswith("<template"):
            return match[0]
        if match[1]:                                                  # a script: only an inline module (any nonce) goes
            if match[1] == '<script type="application/json" id="ui-chrome-rows">':
                return ""                                             # 🆔 the view's declaration: the screen's header already read it (chrome_hosting), and one id stays one
            if not re.fullmatch(r'<script type="module"(?: nonce="[^"]*")?>', match[1]):
                return match[0]
            said, inner = match[2] in seen, match[2]
        else:
            own = match[3]
            for sheet in shared_css:                                  # 🧺 said once in the views' own sheet (views_css)
                own = own.replace(sheet, "")
            inner = re.sub(r"/\* css/[\w./-]+ \*/|@layer base,components,theme;", "", _css_once(own, shared)).strip()
            said, match = not inner or inner in seen, (f"<style>{inner}</style>",)
        seen.add(inner)
        return "" if said or inner in carried else match[0]
    return re.sub(r"<template\b.*?</template>|(<script\b[^>]*>)(.*?)</script>|<style>(.*?)</style>", once, markup, flags=re.S)


@_from_entry
def _view_to_top(page: str, source: str, targets: dict[str, tuple[str, set[str] | None]], at: str, site: str) -> str:
    """Every ``<a href>`` of a framed document that leaves it opens in the screen (``target="_top"``): one to a view becomes
    ``/<folder>/#name`` or the #section it holds (``targets``: source → (name, a framed view's routes, or None: a joined one holds any))."""
    folder, pages = "/" + posixpath.dirname(at), {}
    for path in targets:
        pages.update({"/" + path: path, **({posixpath.dirname("/" + path) + "/": path} if path.endswith("/index.html") else {})})
    site = site.rstrip("/")
    def move(tag):
        href = re.search(r'\bhref=(["\'])([^"\']*)\1', tag[0])
        if not href or re.search(r"\b(?:target|download)\b", tag[0]) or href[2].startswith(("#", "javascript:", "blob:", "data:")):
            return tag[0]
        parts = urlsplit(href[2])
        if parts.scheme or parts.netloc:
            if not site or not href[2].startswith(site + "/"):
                return tag[0].replace("<a", '<a target="_top"', 1)                        # 🌐 another site
            path = parts.path
        else:
            path = posixpath.normpath(posixpath.join("/" + posixpath.dirname(source), parts.path)) + ("/" if parts.path.endswith("/") else "")
        if path in (folder.rstrip("/") + "/", "/" + at) and parts.fragment:              # 🧰 the screen itself, at a #view
            url = f"{folder.rstrip('/')}/#{parts.fragment}"
        elif path in pages:
            name, own = targets[pages[path]]
            url = f"{folder.rstrip('/')}/#" + (parts.fragment if parts.fragment and (own is None or parts.fragment in own) else name)
        else:
            return tag[0].replace("<a", '<a target="_top"', 1)                            # 🏠 the site's other pages and files
        return tag[0].replace(href[0], f"href={href[1]}{url}{href[1]}", 1).replace("<a", '<a target="_top"', 1)
    pieces = re.split(r"(<script\b[^>]*>.*?</script>)", page, flags=re.S)
    return "".join(re.sub(r"<a\b[^>]*>", move, piece) if i % 2 == 0 else piece for i, piece in enumerate(pieces))


@_from_entry
def _view_paused(view: dict, why: str) -> str:
    """⏸ What stands in for another repository's tool the screen cannot show (``why``): the tool's one name (its ``title``, else the
    repository's), with the way to its repository."""
    repository = view["repository"]
    return pagelib.page_document({"schema": "pswb-page/1", "title": f"⏸ {view['title'] or repository.rpartition('/')[2]}", "blocks": [
        {"type": "text", "text": f"⏸ この道具は{why}"}, {"type": "links", "items": [{"label": f"🐙 {repository}", "href": f"https://github.com/{repository}"}]}]})


_OWN_CSP = re.compile(r'<meta\s[^>]*http-equiv=["\']?Content-Security-Policy', re.IGNORECASE)   # 🔒 an app that owns its document


@_from_entry
def _view_routes(page: str) -> set[str]:
    """The #sections a document links itself to (an ``href="#x"`` with an ``id="x"``): where the screen can open a framed view."""
    page = _VIEW_SCRIPT.sub("", page)
    return set(re.findall(r'href="#([^"]+)"', page)) & set(re.findall(r'\bid="([^"]+)"', page))


@_from_entry
def _view_frame(page: str, source: str, name: str, targets: dict[str, tuple[str, set[str] | None]], at: str, site: str,
                label: str = "") -> tuple[str, str]:
    """(title, markup) of an app that owns its document as a framed view: the page whole in an ``<iframe srcdoc>``, so its ids, styles,
    scripts and CSP stay its own. Its links leave for the screen (``_view_to_top``); its files load from the site's root (a srcdoc
    frame's preload ignores ``<base>``); a ``<base>`` of its folder serves what its scripts resolve themselves, and its #links stay in
    it. Both come first in ``<head>``, before any CSP of its own (which governs what follows it). ``label`` names the frame."""
    title = label or _view_title(page, name)
    page = _view_rebase(_view_to_top(page, source, targets, at, site), source, name, at, root=True)
    keep = ("addEventListener('click',e=>{const a=e.target.closest?.('a[href^=\"#\"]');if(!a||e.defaultPrevented||a.target)return;"
            "e.preventDefault();location.hash=a.getAttribute('href')})")             # 🖼️ a #link stays in its document
    rel = posixpath.relpath(posixpath.dirname(source) or ".", posixpath.dirname(at) or ".")
    first = f'<base href="./{"" if rel == "." else rel + "/"}"><script>{keep}</script>'
    page = (re.sub(r"<head\b[^>]*>", lambda head: head[0] + first, page, count=1) if re.search(r"<head\b", page)
            else re.sub(r"(<html\b[^>]*>|^)", lambda tag: tag[0] + first, page, count=1))
    return title, f'<iframe class="ui-view-frame" title="{escape(title)}" srcdoc="{escape(page)}"></iframe>'


@_from_entry
def _view_about(text: Any) -> list[str]:
    """📟 What a view is, as the board's items: a sentence each, three at most, 120 characters each (a list is taken as it is)."""
    parts = text if isinstance(text, list) else re.split(r"(?<=[。！？])|(?<=[.!?])\s+", unescape(str(text or "")))
    return [part if len(part) <= 120 else part[:119] + "…" for part in (str(p).strip() for p in parts) if part][:3]


@_from_entry
def views_html(views: Sequence[dict[str, Any]], *, at: str = "tools/index.html", site: str = "", home: dict[str, Any] | None = None,
               reserved: Sequence[str] = (), groups: Sequence[Sequence[str]] = (), deferred: Mapping[str, str] | None = None,
               shared_css: Sequence[str] = ()) -> str:
    """🧰 One page of many views: 🏠 ``#home`` lists them, ``#name`` shows one. ``component_parts("views", views, …)`` gives it with its
    styles and views.js (it binds the page when it loads); the page around it (a chrome, a door) is the host's.

    ``views``, in the order 🏠 lists them: each ``{"source", "document", "name", "title", "about", "framed", "repository"}``. ``source``
    is the path the document was written for, under the site's root (``tools/heatmap/index.html``; one written for the screen's own
    folder is ``tools/#gif``), and names the view (``view_name``) unless ``name`` does; ``title`` names it in 🏠 and the tab (else the
    document's ``<title>``); ``about`` says what it is (📟 the board shows it while it is open). A view stays an inert ``<template>``
    until it is first opened: its styles and scripts load then, its scripts in the page's order. 💤 A view not shown is hidden and inert
    (its styles off, dialogs and popovers closed, audio and video paused); a framed one unloads its frame until it shows again; ♻️ a joined
    one leaves the document once its scripts have run and comes back as it was left, its scripts not run again (switching adds no
    ``<style>``, ``<script>``, canvas, image, id or listener; one holding a nested frame stays, hidden). ``framed`` runs an app that owns its
    document (its CSP, its ids) in an ``<iframe srcdoc>``; else its ``<head>``'s own parts and its ``<body>`` join the page. Without
    ``framed``, a document that carries its own Content-Security-Policy is such an app (a joined one would lose it). Links are
    rebased from ``source`` to ``at`` (the screen's path); a framed app's links to the screen, its views (``site``: this site's
    address, for absolute ones) and their #sections open them on the screen. ``#section`` opens the view that holds it.

    ``groups`` is a sequence of disjoint groups of two or more existing view names. The first name is the group's Home and Door
    destination; only the active group's view_tabs appear above the work area. ``home["entry_titles"]`` optionally names Home
    entries (including group parents) without renaming the individual views or their controls. The same hashes, lazy views and
    ui-chrome-view events switch content and I/O; no extra route, state or HTML page is created.

    🆔 One owner per id (``reserved``: the host's own, ``home`` and the names), the site's own views first: a joined view that shares
    one stops the build, unless it names its ``repository``: that one shows ⏸ in its place (another repository's tool must not break
    the screen). ⏸ also stands for another repository's view with no ``document`` (a build that did not make it).

    🧺 ``shared_css``: stylesheets several views repeat word for word (a provider's figure sheet, a manuscript's). A view's
    ``<style>`` that holds one loses it, and the views' own sheet (``component_parts("views", …, shared_css=…)["css"]``) carries each
    once, so ten views do not ship the same 12 KB ten times. Give only class-scoped sheets: they then apply to every view.

    🪶 ``deferred`` maps a view's name to the address (as the page links it) of a file the host publishes with that view's
    markup (``view_files`` gives those files): the page then carries an empty ``<template data-src>`` for it and views.js fetches
    it when the view is first opened, so a heavy view costs the page nothing until it is asked for. Its ids are listed in
    ``data-routes`` so a link to a ``#section`` inside it still opens it."""
    return _views(views, at, site, home, reserved, groups, deferred or {}, tuple(shared_css))[0]


@_from_entry
def view_files(views: Sequence[dict[str, Any]], *, at: str = "tools/index.html", site: str = "", home: dict[str, Any] | None = None,
               reserved: Sequence[str] = (), groups: Sequence[Sequence[str]] = (), deferred: Mapping[str, str] | None = None, shared_css: Sequence[str] = ()) -> dict[str, str]:
    """🪶 The files ``views_html`` (same arguments) leaves out of the page: each ``deferred`` address → that view's markup, to publish
    there as it is."""
    return _views(views, at, site, home, reserved, groups, deferred or {}, tuple(shared_css))[1]


@_from_entry
def _validate_views_config(views, groups, deferred, home) -> tuple[list[str], set[str], dict[str, str]]:
    names = [view["name"] for view in views]
    if len(set(names)) != len(names) or "home" in names or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) for name in names):
        raise ValueError(f"views need distinct lowercase names other than home: {names}")
    if (not isinstance(groups, (list, tuple)) or any(
            not isinstance(group, (list, tuple)) or len(group) < 2
            or any(not isinstance(name, str) or name not in names for name in group)
            for group in groups)):
        raise ValueError("groups must contain at least two existing view names each")
    members = [name for group in groups for name in group]
    if len(set(members)) != len(members):
        raise ValueError("view groups must be disjoint")
    if (not isinstance(deferred, Mapping) or set(deferred) - set(names) or len(set(deferred.values())) != len(deferred)
            or any(not isinstance(address, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", address) or ".." in address
                   for address in deferred.values())):
        raise ValueError("deferred maps existing view names to distinct relative addresses")
    children = {name for group in groups for name in group[1:]}
    entry_titles = home.get("entry_titles", {})
    if not isinstance(entry_titles, dict) or any(name not in names or name in children or not isinstance(title, str) or not title.strip()
                                                for name, title in entry_titles.items()):
        raise ValueError("home entry_titles must name top-level view entries with non-empty titles")
    return names, children, entry_titles


@_from_entry
def _views(views, at, site, home, reserved, groups, deferred, shared_css=()) -> tuple[str, dict[str, str]]:
    home = {"title": "🧰", "heading": "", "about": "", **(home or {})}
    views = [{"name": view_name(view["source"], at), "title": "", "about": "", "repository": None, **view} for view in views]
    names, children, entry_titles = _validate_views_config(views, groups, deferred, home)
    for view in views:
        if not view.get("document"):                                      # ⏸ another repository's tool this build did not make
            if not view["repository"]:
                raise ValueError(f"the {view['name']} view has no document")
            view["document"], view["framed"] = _view_paused(view, "、このビルドでは作っていない。"), False
        if view.get("framed") is None:                                    # 🔒 an app that owns its document runs framed
            # A script may describe a nested document's policy without owning the host document.
            view["framed"] = bool(_OWN_CSP.search(_VIEW_SCRIPT.sub("", view["document"].partition("</head>")[0])))
    owners = {name: name for name in ("home", *names, *reserved)}
    routes = {view["name"]: _view_routes(view["document"]) - set(owners) for view in views if view["framed"]}
    targets = {view["source"]: (view["name"], routes.get(view["name"])) for view in views}
    made = {}
    for view in sorted(views, key=lambda view: (view["framed"], bool(view["repository"]))):   # 🧩 the joined, the site's own first: they own their ids
        name = view["name"]
        if view["framed"]:
            title, markup = _view_frame(view["document"], view["source"], name, targets, at, site, view["title"])
            made[name] = title, markup, "", routes[name]
            continue
        title, markup, classes = _view_join(view["document"], view["source"], name, at, shared_css)
        ids = set(re.findall(r'\bid="([^"]+)"', _VIEW_SCRIPT.sub("", markup)))
        clash = sorted(i for i in ids if owners.get(i, name) != name)
        if clash and not view["repository"]:
            raise ValueError(f"🆔 the {name} view shares ids with another part of the page: {clash}")
        if clash:                                                                     # ⏸ rather than a broken screen
            title, markup, classes = _view_join(_view_paused(view, f" id がほかとぶつかるので、ここでは開かない（{', '.join(clash)}）。"),
                                                view["source"], name, at, shared_css)
            ids = set()
        owners.update(dict.fromkeys(ids, name))
        made[name] = title, markup, classes, {i for i in ids if re.fullmatch(r"[^\s\"]+", i)} - {name} if name in deferred else set()
    index, sections, titles, files = [], [], {}, {}
    for view in views:
        name, (title, markup, classes, own) = view["name"], made[view["name"]]
        title, about = view["title"] or title, _view_about(view["about"])
        titles[name] = title
        if name not in children:
            index.append(f'<li><a href="#{name}">{escape(entry_titles.get(name, title), quote=False)}</a></li>')
        sections.append(f'<section id="{name}"' + (f' class="{escape(classes)}"' if classes else "") + f' data-ui-view data-title="{escape(title)}"'
                        + (f' data-about="{_attr_json(about, compact=False)}"' if about else "")
                        + (f' data-routes="{escape(" ".join(sorted(own)))}"' if own else "")
                        + (f' hidden><template data-src="{escape(deferred[name])}"></template></section>' if name in deferred
                           else f" hidden><template>{markup}</template></section>"))
        if name in deferred:
            files[deferred[name]] = markup
    heading = f"<h1>{escape(home['heading'], quote=False)}</h1>" if home["heading"] else ""
    tabs = "".join(view_tabs(tuple((name, titles[name]) for name in group), grouped=True) for group in groups)
    return (tabs + f'<section id="home" data-ui-view data-title="{escape(home["title"])}" data-about="{_attr_json(_view_about(home["about"]), compact=False)}">'
            f'<main class="ui-page">{heading}<ul class="ui-view-index">{"".join(index)}</ul></main></section>' + "".join(sections)), files
