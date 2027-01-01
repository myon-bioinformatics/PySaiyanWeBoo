"""Example data, example pages, the front page and site writing, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.site``.
"""

from __future__ import annotations

import json
import shutil
from html import escape
from pathlib import Path
from typing import Any

from pswlib.assets import asset_text
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import parts as partslib  # 🧱 #710: page parts live in pswlib/parts.py
from pswlib import tool_screens as toolslib  # 🧰 #710: tool screens live in pswlib/tool_screens.py
from pswlib import theme as themelib  # 🎨 #710: themes live in pswlib/theme.py
from pswlib.theme import _WALL_CSS
from pswlib.shared import _TOKEN_RE, _require_local_or_https, _text_field, module_script

def _example_cards(base: str = "./", *, stagger: bool = False) -> str:
    """The example pages as cards, then the component state samples (empty, error, a very long title, 320px); ``base`` is the way to examples/ (``./examples/`` from the front page)."""
    cards = ('<section class="ui-grid' + (' ui-stagger' if stagger else '') + '"><article class="ui-card"><h2>Components</h2><p>Tokens, panels, cards, tags, controls and output surfaces.</p>'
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
            '<article class="ui-card"><h2>Image studio</h2><p><a href=\"' + base + 'image-studio.html\">Layer shapes, text, photos and heatmaps; export SVG, PNG or Base64; keep the history</a>.</p></article></section>')
    if stagger:  # .ui-stagger opt-in (#920): stamp the fallback index; sibling-index() overrides it where supported
        cards = "".join(part if i == 0 else f'<article class="ui-card" style="--ui-stagger-i:{i - 1}">' + part
                        for i, part in enumerate(cards.split('<article class="ui-card">')))
    return cards + partslib.state_samples_html()

def current_item_document() -> str:
    """Show the current item in a review workflow and a preview queue."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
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
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib.components import component_document  # 🧩 #710: components live in pswlib/components.py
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
                                    'myon-bioinformatics projects.</p>' + _example_cards(stagger=True) + "</main>", "PSWB examples"),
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
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib.components import component_parts  # 🧩 #710: components live in pswlib/components.py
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
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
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
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    written = []
    for name, html in example_pages().items():
        target = Path(directory) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(html)
        written.append(name)
    # The generated front page references these local brand images.
    source_root = Path(__file__).resolve().parent.parent
    for name in ("docs/brand/icon.png", "docs/brand/favicon.png"):
        source, target = source_root / name, Path(directory) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
        written.append(name)
    return written + sourceslib.write_js(directory) + write_examples(directory)
