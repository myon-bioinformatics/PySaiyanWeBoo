"""Page chrome: the header and side of a page that is not a world, split out of pysaiyanweboo.py (#710).

``chrome_html`` draws the header, ``chrome_validate`` checks its spec, ``add_site_chrome`` puts it on a page, and
``shell_js`` is the script the chrome shares with a world's shell. ``pysaiyanweboo`` does not re-export these names:
callers import them from ``pswlib.chrome``. Helpers that still live in ``pysaiyanweboo`` are bound into this module's
globals on the first call, so this module can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import json
import re
from html import escape, unescape
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlsplit

from pswlib.assets import asset_text, asset_words
from pswlib.shared import entry_binder

_ENTRY_NAMES = (
    "CANDIDATE_THEMES", "DOOR_SCHEMA", "THEMES", "_CSS", "_PAGE_WORDS", "_attr_json", "_element_id",
    "_js_take", "_luminance", "_sheet_dialog", "_spec_text", "_token_theme_css", "_unlayer", "add_part",
    "board_sentences", "component_parts", "emoji_key", "object_part_color_controls_html",
    "object_part_colors_parts_json", "page_language", "script_json", "theme_palettes",
)
_bound = False


# 🧩 #710: the bind-on-first-call boilerplate lives once in pswlib/shared.py (entry_binder);
# this module only declares which names it binds, the entry sentinel and the home-module order.
_bind_entry, _from_entry = entry_binder(globals(), _ENTRY_NAMES, sentinel="object_part_colors_parts_json", homes=("page", "overlays", "theme", "shared", "sources", "parts", "components", "object_part_colors", "site"))


SCREEN_CHROMES = ("window", "phone", "browser")


@_from_entry
def _site_chrome_doors(site: dict[str, Any], page: str, home: Any, places: list[tuple[str, str, str]]) -> list[dict[str, Any]]:
    from pswlib.doors import page_doors   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
    tops = [home] if isinstance(home, str) else [r["href"] for r in home] if isinstance(home, list) else []
    own = {urlsplit(h).netloc for h in tops if h.startswith(("http://", "https://"))}
    known = {*tops, *(href for _, _, href in places)}
    declared = {}
    for d in site.get("doors", []):                                        # 📜 reserve room for the site's OSS rows
        if isinstance(d, dict) and d.get("href") not in known:
            declared.setdefault(d.get("href"), d)
            if len(declared) == 32:
                break
    cited = [{"label": f'{d["emoji"]} {d["label"]}'[:40], "href": d["href"]} for d in page_doors(page)
             if d["href"].startswith(("http://", "https://")) and d["href"] not in known
             and urlsplit(d["href"]).netloc not in own]
    other = [d["href"] for d in cited if d["href"] not in declared]
    included = set(other[:32 - len(declared)]) | declared.keys()
    doors = [d for d in cited if d["href"] in included]
    cited_hrefs = {d["href"] for d in doors}
    doors.extend(d for href, d in declared.items() if href not in cited_hrefs)
    return doors


# The common header waits for its own real binding, not the page's paint. No preference is read here.
# A browser with no script still sees the authored header; deferred module failure is released at DOMContentLoaded.
CHROME_STARTUP_JS = r"""(()=>{
 const doc=document,d=doc.documentElement,selector='[data-ui-chrome][data-ui-chrome-startup]';
 if(doc.readyState!=='loading')return;
 d.dataset.uiChromeStartup='';
 const prepare=root=>{if(root.hasAttribute('data-ui-chrome-startup-ready'))return;
  const pending=root.querySelector('[data-ui-chrome-placeholder] a:not([href])');
  const home=root.querySelector('a.ui-world-home,[data-menu="home"] a[data-home-top]');
  if(pending&&home?.hasAttribute('href'))pending.setAttribute('href',home.getAttribute('href'))};
 const observer=new MutationObserver(()=>{for(const root of doc.querySelectorAll(selector))prepare(root)});
 observer.observe(d,{childList:true,subtree:true});
 const reveal=root=>{if(!root?.matches(selector)||root.hasAttribute('data-ui-chrome-startup-ready'))return;
  const keep=root.contains(doc.activeElement)&&doc.activeElement?.matches('[data-ui-chrome-placeholder] a');
  root.dataset.uiChromeRevealing='';root.dataset.uiChromeStartupReady='';
  root.querySelector('[data-ui-chrome-placeholder] a')?.removeAttribute('href');
  requestAnimationFrame(()=>{if(keep&&(doc.activeElement===doc.body||doc.activeElement?.matches('[data-ui-chrome-placeholder] a')))
   root.querySelector('.ui-world-home,[data-menu="home"]>summary')?.focus({preventScroll:true});
   delete root.dataset.uiChromeRevealing})};
 const ready=event=>reveal(doc.getElementById(event.detail?.id||''));
 doc.addEventListener('ui-chrome-ready',ready);
 doc.addEventListener('DOMContentLoaded',()=>{for(const root of doc.querySelectorAll(selector))reveal(root);
  observer.disconnect();delete d.dataset.uiChromeStartup;doc.removeEventListener('ui-chrome-ready',ready)},{once:true});
})();"""


@_from_entry
def add_site_chrome(page: str, links: Any, *, title: str = "GUIDE", site: Any = None, views: dict[str, str] | None = None,
                    svg_icons: bool = False, _back_nav: bool = False, _test_id: str | None = None) -> str:
    """🧰 The header, side and foot every page of a site carries, on a built page (one that has them keeps them). ``links`` are the
    places it leads to (``[{"label": "🏠 ポートフォリオ", "href": …}, …]``, 1 to 8, each label an emoji and words): the first is 🏠.

    Header: the chrome (``chrome_html``) — 📟 a board named ``title`` that says what the page is (its ``<meta name="description">``,
    else the muted line under its heading, else a line any page can carry: its title and where 🚪 🏠 lead) and where the links lead,
    🫧 the round face that follows the pointer, 🏠, the other links by their emoji, ⭐ ⚙️. Side: 🗒️ the page's own sections, ⋯.
    Foot: the door (``door_html(foot=True)``) — 🚪 the links and 📌 this page as a pull-down, ``site['foot']``'s icons (a link, or 🐦 a card
    that opens over the page), 📦 the page's size. ⭐ and 🌐 are kept
    under the chrome's default id, so every page of one origin shares them, as 🎨 (⚙️'s colors, bindTheme's choice) is. Set ``svg_icons=True`` to render local SVGs on the common chrome and the footer only. A page whose
    CSP lists its scripts or styles gets the parts' hashes listed (``add_part``).

    🌐 Every word these parts put on the page follows ⚙️'s language: the chrome's own, 🫧's, the foot's, a link named by a catalogue
    word (the way back's ポートフォリオ and GitHub リポジトリ, found by its words) and the stand-in line of a page that says nothing of
    itself; the page's own words stay as they are. The page's ``<html lang>`` says the language of its own words (``page_language``),
    and the chrome starts in it. A neutral, nonblocking header placeholder lasts until the common settings and header bind; a
    failure or scriptless page falls back to the authored header. Colors a page does not carry yet (the token-only themes, github-like) come with the chrome.

    What the page declares for the header (``chrome_rows_script``) is placed (``chrome_hosting``), and ``views``, a screen's panels
    (name → document), bring theirs while they show. ``site`` is what a site of its own says instead (all optional, data only):
    ``home`` (🏠's href, or false: none; default the first link), ``favicon`` (optional local image path for the home control), ``tools`` (the header's emoji, ``_chrome_tools``), ``items`` (the
    board's lines after the page's own; default the links), ``words`` (its names in 🌐's languages), ``door`` (🚪's pages, each
    ``{emoji, label, href}``; without it the foot has no 🚪, since the links are already the header's), ``here`` (with ``door``: the href, among them, of the page itself,
    which 🚪 then shows as the current one — a site of several pages says it on each) and ``foot`` (links after the pull-down, as
    ``door_html``'s), ``doors`` (more rows for the side's 🚪 after the page's own outside links, each ``{label, href}``: 📜 the OSS
    its modules are built from, as MAKIMONO's ``oss()`` lists them), ``spell`` (the site’s explicit recovery scope and storage keys, see ``chrome_validate``) and ``settings`` (⚙️ rows every page of
    the site has, before the page's own; a row with ``on`` is listed under 🔘: a switch such as ``{"label": "🧭 SI base units", "key": "si", "on": True}``)."""
    from pswlib.doors import stamp_page_size   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
    if '<footer class="ui-door-foot">' in page:
        return page
    site = {} if site is None else site
    if not isinstance(site, dict) or set(site) - {"home", "favicon", "face_preference", "table_spacing", "tools", "items", "words", "door", "doors", "here", "foot", "spell", "settings", "page_formats", "artifact_spell"} or ("here" in site and "door" not in site):
        raise ValueError("site has home, favicon, face_preference, table_spacing, tools, items, words, door (and here, one of its hrefs), doors, foot, spell, page_formats and artifact_spell")
    least = 0 if "door" in site else 1
    if not isinstance(links, list) or not least <= len(links) <= 8 or any(not isinstance(l, dict) or set(l) != {"label", "href"} for l in links):
        raise ValueError(f"links lists {least} to 8 {{label, href}}")
    places = [(mark, words or mark, link["href"]) for link in links for mark, _, words in [str(link["label"]).strip().partition(" ")]]
    heading = re.search(r"<title>(.*?)</title>", page, re.S)
    name = unescape(heading[1]).strip() if heading else ""
    said = re.search(r'<meta name="description" content="([^"]*)"', page) or re.search(r'<h1 class="ui-title">[^<]*</h1><p class="ui-muted">([^<]*)</p>', page)
    lines = board_sentences(said[1] if said else "")                       # 📟 what the page says of itself
    if not lines:                                                          # the stand-in: this module's words, in every language
        lines = [{"text": row[0].format((name or title)[:60]), "labels": dict(zip(codes[1:], (w.format((name or title)[:60]) for w in row[1:])))}
                 for codes in [[code for code, _ in CHROME_LANGS]] for row in (_CHROME_WORDS["about"], _CHROME_WORDS["about2"])]
    lang = page_language(f"<body>{escape(name)} {said[1]}</body>" if said else page)   # 🌐 what the page says of itself, not its tables
    home = site.get("home", places[0][2] if places else None)
    items = site.get("items", [{"text": f"{mark} {words}"[:120]} for mark, words, _ in places])
    # 🚪 the side's doors: where the page itself points outside the site (the papers and OSS it cites), so a link added is a door
    doors = _site_chrome_doors(site, page, home, places)
    spec = {"lang": lang, **({"home": home} if home else {}), **({"doors": doors} if doors else {}),
            "tools": {**{mark: {"label": words, "href": href} for mark, words, href in places[1:]}, **site.get("tools", {})},
            "words": site.get("words", {}), "spell": site.get("spell"), **{k: site[k] for k in ("settings", "page_formats", "artifact_spell", "favicon", "face_preference", "table_spacing") if k in site}, "board": {"title": title, "items": (lines + list(items))[:12]}}
    head = component_parts("chrome", chrome_hosting(spec, page, views), svg_icons=svg_icons, startup=True)
    head["head_js"] = CHROME_STARTUP_JS
    # A scoped round-face editor owns the home identity; it needs no second blinking face or independent controls.
    face = None if spec.get("face_preference") else component_parts("gaze-avatar", label=_CHROME_WORDS["blink"][0])
    if face:
        face["html"] = face["html"].replace(' aria-label="', ' data-t="blink" aria-label="', 1)
    tools_nav = '<nav class="ui-world-tools">'
    guide_nav = tools_nav
    if _back_nav:
        test = f' data-testid="{escape(_spec_text(_test_id, "test id", limit=80, required=True), quote=True)}"' if _test_id is not None else ""
        guide_nav = f'<nav class="ui-world-tools" aria-label="{_CHROME_WORDS["links"][0]}" data-t="links" data-ui-back{test}>'
    head["html"] = head["html"].replace(tools_nav, (face["html"] if face else "") + guide_nav, 1)                   # 🫧 after the board
    linked = re.search(r'<link rel="stylesheet" href="[^"]*bundle\.css"', page)   # 🎨 a page on PySaiyanWeBoo's bundle (write_bundle_css) has them
    themes = "" if linked else ("" if 'body[data-ui-theme="green"]' in page else _token_theme_css()) + ("" if 'body[data-ui-theme="github-like"]' in page else
              _unlayer(_CSS["themes/github-like.css"]))
    page = add_part(page, {"css": (face["css"] + ".ui-world-head .ui-gaze{flex:none;margin:0 4px}" if face else "") + themes,
                           "js": face["js"] if face else ""})
    page = add_part(page, head, at="top")
    if lang == "ja":                                                       # render_document says en; a page in Japanese says so
        page = re.sub(r'<html lang="en"', '<html lang="ja"', page, count=1)
    # 🚪 only for a site that names its pages: by default it would list the header's own 🏠 🐙 again, so the foot keeps 📦 alone
    door = component_parts("door", {"schema": DOOR_SCHEMA, "k": 0, "pages": site["door"], **({"current": site["here"]} if "here" in site else {})}
                           if site.get("door") else None, foot=True, size=True, lang=lang, svg_icons=svg_icons, **({"links": site["foot"]} if site.get("foot") else {}))
    if not site.get("door"):
        door["js"] = ""                                                    # no pull-down: door.js has nothing to bind
    return stamp_page_size(add_part(page, door))


@_from_entry
def _chrome_icon(glyph: str, svg_icons: bool = False) -> str:
    """Presentation of an already escaped common-control glyph; bare-file consumers keep the emoji."""
    if not svg_icons:
        return glyph
    try:
        from pswlib.chrome_icons import icon_html
    except ModuleNotFoundError:
        return glyph
    return icon_html(glyph)


@_from_entry
def _chrome_icon_notice(svg_icons: bool = False) -> str:
    """The same provider notice accompanies each independently emitted chrome or door."""
    if not svg_icons:
        return ""
    try:
        from pswlib.chrome_icons import license_html
    except ModuleNotFoundError:
        return ""
    return license_html()


# ── 🧰 The chrome: the header and side of a page that is not a world ───────────────────────────────────────────────────────────────
# 📟 a board (a title, a scrolling line, the clock HH:MM:SS, "in N min"), 🏠 back, ⭐ starred places of every page that shares the
# chrome's id, ⚙️ (⏯️ stop the board, 🌐 every word it brings in eleven languages, 🎨 the colors), 🗒️ this page (itself, its sections, the rows it gives),
# ⋯ this screen (🔝 🔚 ↔️) and the emoji a page adds, key → feature. The classes are those of the portfolio world's shell
# (ui-world-*), so a world and a tool page look alike. Nothing is sent; ⭐ and 🌐 are kept in this browser, under the chrome's id.
CHROME_LANGS = (('ja', '日本語'), ('en', 'English'), ('fr', 'Français'), ('es', 'Español'), ('pt', 'Português'), ('ar', 'العربية'), ('zh', '中文'), ('ru', 'Русский'), ('id', 'Bahasa Indonesia'), ('de', 'Deutsch'), ('sw', 'Kiswahili'))


_CHROME_WORDS = asset_words("chrome")


@_from_entry
def chrome_word(key: str, lang: str = "ja", *args: Any) -> str:
    """🌐 One catalogue word in a language, its {0} {1} filled in (a word missing there is the English one): Python's chromeWord, for
    markup built with the catalogue's words (a world's header says ⭐ and ⚙️ in them, so 🌐 finds them)."""
    row = {**_CHROME_WORDS, **_PAGE_WORDS}[key]
    codes = [code for code, _ in CHROME_LANGS]
    return (row[codes.index(lang)] if lang in codes else row[1]).format(*args)


@_from_entry
def _chrome_labels(value: Any, label: str, limit: int, codes: Sequence[str]) -> dict[str, str]:
    """A ``labels`` block: language code → words, for the codes allowed (the others come from ``label``/``text``)."""
    if not isinstance(value, dict) or set(value) - set(codes):
        raise ValueError(f"{label} maps language codes ({', '.join(codes)}) to words")
    return {code: _chrome_text(text, label, limit) for code, text in value.items()}


# 🧰 The emoji the chrome or a world uses itself; a tool of your own takes another. Public and canonical: a site's own
# icon registry (the portfolio's docs/icons.md) reads this instead of copying the reserved list, and keeps only its
# concept assignments (id, scope, label, hidden_when) on its side.
CHROME_TAKEN = ('🏠', '⭐', '🎒', '⚙', '🌐', '═', '❓', '💡', '⋮', '≡', '🚪', '🖼', '📷', '🧹')


_CHROME_TOKEN = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")


@_from_entry
def _chrome_text(value: Any, label: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{label} must be 1..{limit} characters")
    return value


@_from_entry
def _chrome_href(value: Any) -> str:
    """Where a tool or a row leads: a path of this site (``./``, ``../``, ``/``; never ``//host``), a fragment or an ``https://`` address."""
    if not isinstance(value, str) or not 1 <= len(value) <= 200 or not re.fullmatch(r"(?:https://|\.{1,2}/|/(?!/)|#)[^\s\"'<>\\]*", value):
        raise ValueError("href is a ./ ../ / path, a # fragment or an https:// address, up to 200 characters")
    return value


@_from_entry
def _chrome_texts(key: str, lang: str) -> str:
    """``data-texts`` of one catalogue word and the word itself, in the chrome's own language (🌐 swaps it later)."""
    codes = [code for code, _ in CHROME_LANGS]
    texts = dict(zip(codes, _CHROME_WORDS[key]))
    return f' data-texts="{_attr_json(texts)}">{escape(chrome_word(key, lang))}'


@_from_entry
def _chrome_said(key: str, labels: dict[str, str] | None = None, *, target: str = "") -> str:
    """aria-label and title of one word (ja, the page's own); ``data-t`` names the word 🌐 swaps in, or ``labels`` carries a tool's own
    words. A tool's label with no words of other languages is just said: 🌐 finds it by its words when it is a catalogue word."""
    ja = labels["ja"] if labels else _CHROME_WORDS[key][0]
    suffix = f' data-label-target="{escape(target, quote=True)}"' if target else ""
    name = f"{ja}：{target}" if target else ja
    said = f'aria-label="{escape(name, quote=True)}" title="{escape(name, quote=True)}"'
    if labels and set(labels.values()) == {ja} and not target:
        return said
    return said + (f' data-labels="{_attr_json(labels)}"' if labels else f' data-t="{key}"') + suffix


@_from_entry
def _chrome_favicon(path: str, face_preference: str | None = None) -> str:
    mark = f'<img class="ui-world-favicon" src="{escape(path, quote=True)}" width="24" height="24" alt="">'
    if face_preference:
        from pswlib.round_face import round_face_editor_tables
        mark += ('<svg class="ui-world-favicon" data-header-face hidden aria-hidden="true" focusable="false"'
                 f' viewBox="0 0 260 260" data-face-tables="{_attr_json(round_face_editor_tables())}" width="24" height="24"></svg>'
                 '<span data-header-glyph class="ui-world-favicon ui-world-home-glyph" hidden aria-hidden="true"></span>')
    return mark


@_from_entry
def _chrome_menu(chrome_id: str, kind: str, glyph: str, attrs: str, panel: str, hidden: bool = False, *, svg_icons: bool = False, favicon: str | None = None, face_preference: str | None = None) -> str:
    mark = _chrome_favicon(favicon, face_preference) if favicon else _chrome_icon(glyph, svg_icons)
    floating = kind == "more"
    panel_attrs = 'class="ui-world-panel ui-operation-bar" data-ui-operation-bar data-chrome-operation-panel' if floating else 'class="ui-world-panel"'
    if floating:
        panel += ('<button type="button" class="ui-button" data-ui-operation-pin aria-pressed="false" hidden '
                  + _chrome_said("float-controls") + '>' + _chrome_icon("📌", svg_icons) + '</button>')
    return (f'<details class="ui-world-menu" name="{chrome_id}-chrome-menus" data-menu="{kind}"{" hidden" if hidden else ""}><summary {attrs}>{mark}</summary>'
            f'<div {panel_attrs}>{panel}</div></details>')


@_from_entry
def _chrome_rows(rows: Any, name: str, limit: int = 16, least: int = 1) -> list[dict[str, Any]]:
    """The rows of a panel, each ``{label, href}`` (a link), ``{label, key}`` (an action: pressing it sends ``ui-chrome-action`` with
    ``detail.key`` from the chrome, and the page does the rest: save as this format, open that panel; ``{label, key, disabled}``
    is that action shown as-is but not pressable now, and the page keeps it live with ``ui-chrome-row-state`` on
    ``document``, ``detail`` ``{key, disabled}``: a studio's own items, history included, appear in ⋮ with their
    current disabled state) or ``{label, key, options}`` (a
    choice, as 🌐 and 🎨 are: a pull-down of 2..24 ``{label, value}``; picking one sends ``detail.key`` and ``detail.value``, and the
    page shows what is in effect by setting the pull-down's value: ``[data-chrome-choice=key]``) or ``{label, key, on}`` (🔘 a switch,
    listed under the header's own 🔘 button beside ⭐ and ⚙️, which shows while there is one:
    ``on`` is ``True`` or ``False``, where it starts. The header keeps what the visitor set, with 🌐 and ⭐, says it on ``<html>`` as
    ``data-ui-off`` / ``data-ui-on`` (the keys, space-separated, so CSS alone can follow: ``:root[data-ui-off~="si"] .note{display:none}``)
    and sends ``detail.key`` with ``detail.value`` ``"on"`` or ``"off"``. A page whose switch is more than the press (a consent, a load
    that must finish) says what is in effect with ``ui-chrome-switch`` on ``document``, the same ``detail``: it is kept and shown, not
    sent back. What is only on or off belongs here, not in a pull-down. A switch may carry ``icon``: a drawn SVG, 24 px square,
    of ``<path>`` and ``<rect>`` only (what DRAgoWing's ``icon_svg`` writes), put before its track instead of its emoji, for a sign
    whose emoji another meaning keeps. Drawing is DRAgoWing's; here it is only placed)."""
    fields = ({"label", "href"}, {"label", "key"}, {"label", "key", "disabled"}, {"label", "key", "options"}, {"label", "key", "native"}, {"label", "key", "on"}, {"label", "key", "on", "icon"})
    if name == "home":
        fields += ({"label", "href", "labels"},)
    if (not isinstance(rows, list) or not least <= len(rows) <= limit
            or any(not isinstance(r, dict) or set(r) not in fields for r in rows)):
        raise ValueError(f"{name} lists {least}..{limit} {{label, href}}, {{label, key}}, {{label, key, options}} or {{label, key, on}}")
    built = []
    for r in rows:
        if "key" in r and (not isinstance(r["key"], str) or not _CHROME_TOKEN.fullmatch(r["key"])):
            raise ValueError(f"{name}: a key is a short lowercase token")
        if "disabled" in r and type(r["disabled"]) is not bool:
            raise ValueError(f"{name}: a row's disabled is true or false")
        if "native" in r and r["native"] is not True:
            raise ValueError(f"{name}: native must be true for an artifact action")
        if "on" in r and type(r["on"]) is not bool:
            raise ValueError(f"{name}: a switch's on is true or false")
        if "icon" in r and (not isinstance(r["icon"], str) or len(r["icon"]) > 32768 or not _CHROME_ICON.fullmatch(r["icon"])):
            raise ValueError(f"{name}: a switch's icon is a drawn SVG, 24 px square, of path and rect")
        options = r.get("options")
        if options is not None and (not isinstance(options, list) or not 2 <= len(options) <= 24 or any(
                not isinstance(o, dict) or set(o) != {"label", "value"} or not isinstance(o["value"], str) or not _CHROME_TOKEN.fullmatch(o["value"]) for o in options)
                or len({o["value"] for o in options}) != len(options)):
            raise ValueError(f"{name}: options are 2..24 {{label, value}}, each value a different short lowercase token")
        built.append({"label": _chrome_text(r["label"], "label", 40), **({"href": _chrome_href(r["href"])} if "href" in r else {"key": r["key"]}),
                      **({"options": [{"label": _chrome_text(o["label"], "label", 40), "value": o["value"]} for o in options]} if options else {}),
                      **({"disabled": True} if r.get("disabled") else {}), **({"native": True} if r.get("native") else {}), **({"on": r["on"]} if "on" in r else {}), **({"icon": r["icon"]} if "icon" in r else {}),
                      **({"labels": _chrome_labels(r["labels"], "home labels", 40, [c for c, _ in CHROME_LANGS[1:]])}
                         if "labels" in r else {})})
    return built


@_from_entry
def _chrome_choice_html(r: dict[str, Any]) -> str:
    """A choice row as 🌐 and 🎨 are drawn: its emoji, then the pull-down, which says the words (``"🧾 Notation"``: 🧾, aria-label Notation)."""
    mark, _, words = r["label"].partition(" ")
    if not words or any(c.isalnum() for c in mark):
        mark, words = "", r["label"]
    said = escape(words, quote=True)
    return (f'<label class="ui-world-lang">{escape(mark)} <select data-chrome-choice="{r["key"]}" aria-label="{said}" title="{said}">'
            + "".join(f'<option value="{o["value"]}">{escape(o["label"])}</option>' for o in r["options"]) + '</select></label>')


@_from_entry
def _chrome_switch_html(r: dict[str, Any]) -> str:
    """🔘 A switch of the header's 🔘 panel: its emoji (its words when it has none), then a native checkbox with ``role="switch"``
    (chrome.css draws the track, as switch.css does), which says the words. ``data-default`` is where it starts; chrome.js sets
    what the visitor kept."""
    mark, _, words = r["label"].partition(" ")
    if not words or any(c.isalnum() for c in mark):
        mark, words = r["label"], r["label"]
    said, face = escape(words, quote=True), escape(mark)
    if "icon" in r:                                   # 🖼️ its own picture, 24px, in place of an emoji another meaning keeps
        face = r["icon"].replace("<svg ", '<svg class="ui-world-switch-icon" aria-hidden="true" ', 1)
    return (f'<label class="ui-world-lang ui-world-switch">{face} <input type="checkbox" role="switch" data-chrome-switch="{r["key"]}" '
            f'data-default="{"on" if r["on"] else "off"}"{" checked" if r["on"] else ""} aria-label="{said}" title="{said}"></label>')


@_from_entry
def _chrome_switches_html(rows: list[dict[str, Any]]) -> str:
    """🔘 The switches among ⚙️'s rows (those with ``on``), as the 🔘 panel lists them."""
    return "".join(_chrome_switch_html(r) for r in rows if "on" in r)


@_from_entry
def _chrome_switches_slot(rows: list[dict[str, Any]]) -> str:
    """A view's switches, as its template brings them to 🔘 while it shows: nothing when it has none."""
    drawn = _chrome_switches_html(rows)
    return f'<div data-chrome-slot="switches">{drawn}</div>' if drawn else ""


@_from_entry
def _chrome_rows_html(rows: list[dict[str, Any]]) -> str:
    choices = "".join(_chrome_choice_html(r) for r in rows if "options" in r)         # with 🌐 and 🎨, before the rows
    rows = [r for r in rows if "options" not in r and "on" not in r]                  # a switch is 🔘's (_chrome_switches_html)
    return choices + (('<ul class="ui-world-rows">' + "".join(
        f'<li><a href="{escape(r["href"], quote=True)}">{escape(r["label"])}</a></li>' if "href" in r
        else f'<li><button type="button" data-chrome-action="{r["key"]}"{(" data-chrome-native" if r.get("native") else "")}{" disabled" if r.get("disabled") else ""}>{escape(r["label"])}</button></li>' for r in rows) + '</ul>') if rows else "")


@_from_entry
def _chrome_tools(tools_in: Any) -> dict[str, dict[str, Any]]:
    """Up to 8 emoji of a page's own, key → one feature: ``href`` (the button is a link), ``links`` (a panel of up to 16 rows,
    ``_chrome_rows``: links, or actions the page answers, such as the formats a 💾 saves), ``body`` (a panel of words) or ``chat``
    (💬 a conversation in the shared sheet, ``sheet_html``'s dialog: ``chat_html``'s ``placeholder``, ``chips``, ``status``, ``ready``, ``python``, ``keep`` and optional ``chat_id``;
    one per chrome. A modal sheet on a phone; from 960px it stays open beside the page while you work there. The page answers:
    ``pswbChat.bindChat(document, {respond})``, and its address is its box's id, ``#<chrome id>-chat`` by default: a link to it opens it); ``label``,
    ``label_en``, ``labels`` (other languages) and ``slot`` (head | side). ``read`` (🔊 the page read aloud, ``READ_ALOUD_JS``; one
    per chrome) is the address of a voice: an ES module whose ``speak(paragraphs, {skip})`` gives ``{wav, skipped}`` or ``{refused}``
    (MAKIMONO's ``voice_module``), fetched when the button is first pressed. Optional read_cache points to the same-site native opaque waveform module for a bounded generated-audio session cache. What works it stays at the foot of the screen while it reads."""
    if not isinstance(tools_in, dict) or len(tools_in) > 8:
        raise ValueError("tools maps up to 8 emoji to a feature")
    tools: dict[str, dict[str, Any]] = {}
    plain = {emoji_key(t) for t in CHROME_TAKEN}
    for emoji, tool in tools_in.items():
        if not isinstance(emoji, str) or not 1 <= len(emoji) <= 16 or any(c.isascii() for c in emoji):
            raise ValueError("emoji must be 1..16 non-ASCII characters")
        identity = emoji_key(emoji)
        if not identity:
            raise ValueError("emoji identity is empty")
        if identity in plain:
            raise ValueError(f"{emoji} is already used by the page itself; tools take other emoji")
        plain.add(identity)
        kinds = ("href", "links", "body", "chat", "read")
        if not isinstance(tool, dict) or set(tool) - {"label", "label_en", "labels", "slot", "read_cache", *kinds} or sum(k in tool for k in kinds) != 1:
            raise ValueError("a tool has label, label_en, labels, slot and exactly one of href, links, body, chat, read")
        if "read_cache" in tool and "read" not in tool:
            raise ValueError("read_cache requires read")
        slot = tool.get("slot", "head")
        if slot not in ("head", "side"):
            raise ValueError("slot is head or side")
        label = _chrome_text(tool.get("label", emoji), "label", 24)
        built = {"label": label, "label_en": _chrome_text(tool.get("label_en", label), "label_en", 24), "slot": slot}
        more = _chrome_labels(tool.get("labels", {}), "labels", 24, [code for code, _ in CHROME_LANGS][2:])   # ja and en: label, label_en
        if more:
            built["labels"] = more
        if "href" in tool:
            built["href"] = _chrome_href(tool["href"])
        elif "links" in tool:
            built["links"] = _chrome_rows(tool["links"], "tool links")
        elif "read" in tool:
            if any("read" in other for other in tools.values()):
                raise ValueError("a chrome has one read")
            built["read"] = _chrome_href(tool["read"])
            if "read_cache" in tool:
                cache = _chrome_href(tool["read_cache"])
                if not cache.startswith(("./", "../", "/")):
                    raise ValueError("read_cache is a same-site module path")
                built["read_cache"] = cache
        elif "chat" in tool:
            from pswlib.chat import _chat_python, chat_html   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py

            chat = tool["chat"]
            if not isinstance(chat, dict) or set(chat) - {"placeholder", "chips", "status", "ready", "python", "keep", "chat_id"} or any("chat" in other for other in tools.values()):
                raise ValueError("a chrome has one chat, with placeholder, chips, status, ready, python, keep and chat_id")
            chips = chat.get("chips", [])
            if not isinstance(chips, list) or len(chips) > 8 or not isinstance(chat.get("ready", True), bool):
                raise ValueError("a chat has up to 8 chips, and ready is true or false")
            if type(chat.get("keep", False)) is not bool:
                raise ValueError("a chat's keep is true or false")
            built["chat"] = {"placeholder": _chrome_text(chat.get("placeholder", emoji), "placeholder", 80), "ready": chat.get("ready", True),
                             "chips": [chip if isinstance(chip, str) else tuple(chip) for chip in chips],
                             **({"status": _chrome_text(chat["status"], "status", 120)} if chat.get("status") else {}),
                             **({"python": _chat_python(chat["python"])} if chat.get("python") is not None else {}),
                             **({"keep": True} if chat.get("keep") else {}),
                             **({"chat_id": _element_id(chat["chat_id"])} if "chat_id" in chat else {})}
            chat_html(**built["chat"])                                 # 💬 a chip's own checks
        else:
            built["body"] = _chrome_text(tool["body"], "body", 400)
        tools[emoji] = built
    return tools


@_from_entry
def _chrome_tool(emoji: str, tool: dict[str, Any], chrome_id: str = "tools", *, svg_icons: bool = False) -> str:
    attrs = _chrome_said("", {"ja": tool["label"], "en": tool["label_en"], **tool.get("labels", {})})
    if "chat" in tool:                                                 # 💬 in the shared sheet (sheet_html's): bindChrome opens it as one, or beside the page
        from pswlib.chat import chat_html   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py

        words = {"ja": tool["label"], "en": tool["label_en"], **tool.get("labels", {})}
        name = escape(tool["label"]) if set(words.values()) == {tool["label"]} else (
            f'<span data-texts="{_attr_json(words)}">{escape(tool["label"])}</span>')
        chat = {"chat_id": f"{chrome_id}-chat", **tool["chat"]}
        return _chrome_menu(chrome_id, "chat", escape(emoji), attrs, _sheet_dialog(chat_html(**chat), f'{chat["chat_id"]}-sheet',
                                                                        f"{escape(emoji)} {name}", f'data-chat-shut {_chrome_said("close")}'), svg_icons=svg_icons)
    if "href" in tool:
        return f'<a class="ui-world-tool" href="{escape(tool["href"], quote=True)}" {attrs}>{_chrome_icon(escape(emoji), svg_icons)}</a>'
    if "read" in tool:                                                 # 🔊 the emoji starts and stops; what works it stays on the screen (a popover) while the page moves
        cache_attr = f' data-ui-read-cache="{escape(tool["read_cache"], quote=True)}"' if "read_cache" in tool else ""
        acts = (("here", "📍"), ("back", "⏮"), ("play", "▶️"), ("next", "⏭"), ("stop", "⏹"))
        return (f'<button type="button" class="ui-world-tool" data-ui-read-start aria-pressed="false" aria-describedby="{chrome_id}-read-status" {attrs}>{_chrome_icon(escape(emoji), svg_icons)}</button>'
                f'<div class="ui-read ui-operation-bar" popover="manual" data-ui-operation-bar role="group" {attrs} data-ui-read="{escape(tool["read"], quote=True)}"{cache_attr}>' + "".join(
                    f'<button type="button" class="ui-button" data-read="{act}" {_chrome_said(f"read-{act}")}>{glyph}</button>' for act, glyph in acts)
                + f'<span data-read-at></span><output id="{chrome_id}-read-status" data-read-said></output></div>')
    if "links" in tool:
        panel = _chrome_rows_html(tool["links"])
    else:
        panel = f'<p>{escape(tool["body"])}</p>'
    return _chrome_menu(chrome_id, "tool", escape(emoji), attrs, panel, svg_icons=svg_icons)


# 🔊 The page read aloud. One press on the emoji reads from the first text on the screen: each box of text the page shows, as it is written, its
# <ruby> with the reading (so what the eye sees and what the voice says is one text). Japanese is the voice's (``speak``, fetched on that press);
# an explicitly chosen compatible device voice can replace it; other languages use a local speechSynthesis voice only.
READ_MARK_RULES = """[data-ui-reading]{outline:2px solid var(--ui-accent);outline-offset:4px}@media screen{::highlight(pswb-read-sentence){background-color:color-mix(in srgb,var(--ui-accent) 22%,transparent);text-decoration:underline;text-decoration-color:var(--ui-accent)}}@supports(color:alpha(from red / 50%)){@media screen{::highlight(pswb-read-sentence){background-color:alpha(from var(--ui-accent) / 22%)}}}@media screen and (forced-colors:active){::highlight(pswb-read-sentence){background-color:Highlight;color:HighlightText;text-decoration:underline}}"""
READ_MARK_CSS = "@layer components{" + READ_MARK_RULES + "}"
READ_ALOUD_CSS = """@layer components{.ui-read .ui-button{padding:0}.ui-read output:empty{display:none}""" + READ_MARK_RULES + """[data-ui-read-start][aria-pressed=true],[data-ui-read-start][data-read-error]{outline:2px solid var(--ui-accent);outline-offset:-2px}.ui-read-voice{display:grid;gap:4px;min-width:0}.ui-read-voice select{min-width:0;max-width:100%;width:100%}.ui-read-voice small{overflow-wrap:anywhere}}"""
READ_ALOUD_JS = r"""
/** What the eye reads under root, in order: [{el, runs: [[words, reading or null], …], text, lang, spans}], one for each sentence of each box that holds text
 *  (a sentence is quick to make, so the first word comes soon and the page is not held while the next is made). */
const readPrivate='[data-chrome-private],[contenteditable]:not([contenteditable="false"]),[data-ui-chat],[data-chat-log]';
function readableFrame(frame){
 try{return !!frame?.isConnected&&frame.matches('iframe.ui-view-frame[srcdoc][data-ready]')&&!frame.closest('[hidden],[inert],[aria-hidden=true]')&&frame.checkVisibility({visibilityProperty:true})&&frame.getClientRects().length>0&&frame.contentDocument?.URL==='about:srcdoc'&&frame.contentDocument.defaultView?.frameElement===frame}catch{return false}
}
function frameReadSources(root){
 if(!root.matches?.('[data-ui-view]:not([hidden])')||root.closest('[inert],[aria-hidden=true]'))return[];
 return [...root.querySelectorAll(':scope>iframe.ui-view-frame[srcdoc][data-ready]')].filter(readableFrame).flatMap(frame=>{
  const sources=[...frame.contentDocument.querySelectorAll('[data-ui-read-source]')];
  return sources.filter(el=>!el.closest(readPrivate+', [hidden],[inert],[aria-hidden=true]')&&!el.parentElement?.closest('[data-ui-read-source]')&&el.checkVisibility({visibilityProperty:true}))
 })
}
export function readAloudBlocks(root,sourceOnly=false){
 const found=new Map(),skip='script,style,template,pre,svg,canvas,button,select,textarea,input,small,nav,[aria-hidden=true]'+(sourceOnly?','+readPrivate+', [hidden],[inert]':''),
  add=(box,raw,reading=null,node=null)=>{if(!found.has(box))found.set(box,[]);found.get(box).push({words:raw.replace(/\s+/g,' '),reading,node,raw})},
  walk=(node,box)=>{for(const n of node.childNodes){
   if(n.nodeType===3){add(box,n.data,null,n);continue}
   if(n.nodeType!==1||n.matches(skip))continue;
   const shown=(sourceOnly?n.ownerDocument.defaultView.getComputedStyle(n):getComputedStyle(n)).display,own=/^(?:inline|ruby|contents|math)/.test(shown)?box:n;
   if(shown!=='contents'&&!n.checkVisibility({visibilityProperty:true}))continue;
   if(n.localName==='br')add(box,'\u3001');
   else if(n.localName==='math')add(own,'\u6570\u5f0f',null,n);
   else if(n.localName==='ruby'){const words=n.cloneNode(true),rt=[...words.querySelectorAll('rt')].map(r=>r.textContent).join('');
    words.querySelectorAll('rt,rp').forEach(r=>r.remove());add(box,words.textContent,rt.trim()||null,n)}
   else walk(n,own)}};
 walk(root,root);
 const sentences=runs=>{const all=[{runs:[],spans:[]}];for(const{words,reading,node,raw}of runs){
   let start=0;for(const part of reading?[words]:words.split(/(?<=[\u3002\uff01\uff1f]|[.!?]\s)/)){
    const sentence=all.at(-1),end=start+part.length;
    sentence.runs.push([part,reading]);if(node&&part.length)sentence.spans.push({node,raw,reading,start,end});start=end;
    if(!reading&&/(?:[\u3002\uff01\uff1f]|[.!?]\s)$/.test(part))all.push({runs:[],spans:[]})}}return all};
 const rows=[...found].flatMap(([el,box])=>sentences(box).map(({runs,spans})=>({el,runs,spans,text:runs.map(run=>run[0]).join('').trim(),lang:(el.closest('[lang]')?.lang||'ja').toLowerCase()})))
  .filter(b=>/[\p{L}\p{N}]/u.test(b.text));
 return rows.length||sourceOnly?rows:frameReadSources(root).flatMap(source=>readAloudBlocks(source,true))}
// CSS Custom Highlight is a paint-only range; keep the existing box outline as
// the fallback when a browser cannot paint ranges. Do not wrap or select text.
const readHighlightName='pswb-read-sentence';
function readAloudRanges(spans){
 const ranges=[],rawOffset=(raw,offset)=>{let delta=0;for(const match of raw.matchAll(/\s+/g)){
   if(offset<=match.index-delta)break;delta+=match[0].length-1}return offset+delta},
  textRange=(node,a,b)=>{if(a>=b)return;const range=node.ownerDocument.createRange();range.setStart(node,a);range.setEnd(node,b);ranges.push(range)};
 for(const{node,raw,reading,start,end}of spans){
  if(!node.isConnected)continue;
  if(node.nodeType===3){if(node.data===raw)textRange(node,rawOffset(raw,start),rawOffset(raw,end));continue}
  if(node.localName==='ruby'){
   const walker=node.ownerDocument.createTreeWalker(node,NodeFilter.SHOW_TEXT),pieces=[];let n;
   while(n=walker.nextNode())if(!n.parentElement.closest('rt,rp'))pieces.push(n);
   if(pieces.map(p=>p.data).join('')!==raw)continue;
   if(!reading){ // an unannotated ruby may contain two sentences
    const a=rawOffset(raw,start),b=rawOffset(raw,end);let pos=0;
    for(const piece of pieces){textRange(piece,Math.max(0,a-pos),Math.min(piece.length,b-pos));pos+=piece.length}continue}
   if([...node.querySelectorAll('rt')].map(r=>r.textContent).join('').trim()!==reading)continue
  }
  const range=node.ownerDocument.createRange();range.selectNodeContents(node);ranges.push(range)
 }
 return ranges
}
// One preference beside the existing reader, never a second speech engine.
// The voice list comes from the device, may arrive late, and may change at any time.
function readVoiceChoice(chrome,synth){
 const select=chrome?.querySelector('[data-ui-read-voice]'),status=chrome?.querySelector('[data-ui-read-voice-status]'),
  word=key=>chromeWord(chrome?.lang||'ja',key),key='pswb-read-voice',[saved,keep]=keeper(key),watchers=new Set(),
  language=value=>String(value||'').toLowerCase().split(/[-_]/)[0];
 let wanted=saved()||'',signature='';
 const voices=()=>{try{const found=new Map();for(const v of (synth?.getVoices()||[]))
   if(typeof globalThis.SpeechSynthesisUtterance==='function'&&v.localService===true&&typeof v.voiceURI==='string'&&v.voiceURI&&language(v.lang)&&!found.has(v.voiceURI))found.set(v.voiceURI,v);
   return[...found.values()]}catch{return[]}},
  matching=(lang,allowAutomatic)=>{const list=voices().filter(v=>language(v.lang)===language(lang));
   return list.find(v=>v.voiceURI===wanted)||(allowAutomatic?list[0]:null)},
  refresh=()=>{const list=voices(),found=list.some(v=>v.voiceURI===wanted),stamp=JSON.stringify([wanted,...list.map(v=>[v.voiceURI,v.lang,v.name])]);
   if(select){const options=[new Option(word('read-voice-auto'),'')];for(const v of list)options.push(new Option((v.name||v.voiceURI)+' ('+v.lang+')',v.voiceURI));
    select.replaceChildren(...options);select.value=found?wanted:'';status.textContent=wanted&&!found?word('read-voice-missing'):!list.length?word('read-voice-none'):word('read-voice-note')}
   if(signature&&signature!==stamp)for(const listener of watchers)listener();signature=stamp},
  wait=()=>new Promise(resolve=>{if(!synth?.addEventListener||voices().length)return resolve();
   let timer;const end=()=>{clearTimeout(timer);synth.removeEventListener('voiceschanged',ready);resolve()},ready=()=>{if(voices().length)end()};
   synth.addEventListener('voiceschanged',ready);timer=setTimeout(end,1000);ready()});
 select?.addEventListener('change',()=>{wanted=voices().some(v=>v.voiceURI===select.value)?select.value:'';keep(wanted||null);refresh()});
 synth?.addEventListener?.('voiceschanged',refresh);
 document.addEventListener('ui-lang',refresh);
 addEventListener('storage',event=>{if(event.key===null||event.key===key){wanted=saved()||'';refresh()}});
 refresh();
 return {watch:fn=>watchers.add(fn),matching,voice:async(lang,allowAutomatic)=>{
  if(!allowAutomatic&&!wanted)return null;if(!voices().length)await wait();return matching(lang,allowAutomatic)},
  available:utter=>voices().find(v=>v.voiceURI===utter.voice?.voiceURI&&language(v.lang)===language(utter.lang))};
}
/** Bind the 🔊 panels: the emoji starts and stops, 📍 reads on from the first text on the screen, ⏮ ⏭ move by one sentence, ▶️ pauses and goes on, ⏹ stops. A voice that does not load says so, and ▶️ tries again. */
export function bindReadAloud(root=document){return[...root.querySelectorAll('[data-ui-read]')].map(el=>{if(el.hasAttribute('data-js'))return el;el.dataset.js='';
 const chrome=el.closest('[data-ui-chrome]'),button=el.previousElementSibling,act=name=>el.querySelector('[data-read='+name+']'),where=el.querySelector('[data-read-at]'),said=el.querySelector('[data-read-said]'),
  word=key=>chromeWord(chrome?.lang||'ja',key),audio=new Audio(),synth=globalThis.speechSynthesis,choice=readVoiceChoice(chrome,synth),floatControls=bindOperationBar(el,{hiddenWhenIdle:true});
 let list=[],at=0,turn=0,on=false,held=false,failed=false,lost=0,heard=0,ahead=null,now=null,voice=null,tries=0,marked=null,readingPage=null,cached=new Map(),codec=null,highlight=null,highlightRegistry=null,frameDoc=null,frameHost=null;
 const show=(glyph='')=>{button.setAttribute('aria-pressed',on);button.toggleAttribute('data-read-error',!!said.textContent);act('play').textContent=on&&!held&&!failed?'\u23f8\ufe0f':'\u25b6\ufe0f';
   for(const name of['back','next'])act(name).disabled=!on;
   where.textContent=on?glyph+' '+(at+1)+'/'+list.length+(lost?' \ud83d\ude4a '+lost:''):'';el.dataset.state=!on?'off':failed?'failed':held?'held':glyph==='\ud83d\udd04'?'loading':'reading'},
  clearHighlight=()=>{try{if(highlight&&highlightRegistry?.get(readHighlightName)===highlight)highlightRegistry.delete(readHighlightName)}catch{}highlight=highlightRegistry=null},
  visibleSentence=box=>{try{const view=box.ownerDocument.defaultView;return !!view&&box.isConnected&&(box.ownerDocument===document||readableFrame(view.frameElement))&&(view.getComputedStyle(box).display==='contents'||box.checkVisibility({visibilityProperty:true}))}catch{return false}},
  markSentence=sentence=>{try{const view=sentence.el.ownerDocument.defaultView,registry=view?.CSS?.highlights;if(typeof view?.Highlight!=='function'||!registry||!visibleSentence(sentence.el))return;
   const ranges=readAloudRanges(sentence.spans);if(ranges.length){highlight=new view.Highlight(...ranges);highlightRegistry=registry;registry.set(readHighlightName,highlight)}}catch{clearHighlight()}},
  quiet=()=>{turn++;audio.onended=audio.onerror=audio.onplaying=null;audio.pause();synth?.cancel();if(synth?.paused)synth.resume();marked?.removeAttribute('data-ui-reading');clearHighlight()},
  drop=part=>{if(part?.url)URL.revokeObjectURL(part.url)},
  // Only measured beneficial, exact encoded generated phrases live in this session.
  // The opaque codec has no Python room or second audio clock.
  cacheCodec=()=>{if(!el.dataset.uiReadCache)return Promise.resolve(null);
   const url=new URL(el.dataset.uiReadCache,document.baseURI);if(url.origin!==location.origin)return Promise.resolve(null);
   return codec??=import(url).then(m=>m.nativeOpaqueWaveformCodec()).catch(()=>null)},
  retain=(cache,key,packed,skipped)=>{if(cache!==cached||packed.storedBytes>=packed.sourceBytes||packed.storedBytes>1048576||!packed.sourceSha256Verified)return null;
   const entry={storage:packed.storage,bytes:packed.storedBytes,size:packed.sourceBytes,sha:packed.sourceSha256,skipped};
   cache.delete(key);cache.set(key,entry);
   let total=[...cache.values()].reduce((sum,v)=>sum+v.bytes,0);
   while(cache.size>16||total>4194304){const oldest=cache.keys().next().value;total-=cache.get(oldest).bytes;cache.delete(oldest)}
   return entry},
  rawPart=(wav,skipped)=>({url:URL.createObjectURL(new Blob([wav],{type:'audio/wav'})),skipped}),
  releaseCurrent=()=>{if(now?.url){audio.removeAttribute?.('src');audio.load?.();drop(now)}now=null},
  clearAhead=()=>{ahead?.part.then(drop,()=>{});ahead=null},
  stop=(why='')=>{quiet();frameDoc?.removeEventListener('toggle',readToggle,true);frameDoc?.defaultView?.removeEventListener('pagehide',stopFrame);frameHost?.removeEventListener('load',stopFrame);frameDoc=frameHost=null;releaseCurrent();clearAhead();cached.clear();cached=new Map();audio.removeAttribute?.('src');audio.load?.();marked=readingPage=null;list=[];on=held=failed=false;said.textContent=why;show();floatControls(!!why,true)},
  fail=why=>{console.warn('read aloud:',why);quiet();releaseCurrent();failed=true;clearAhead();said.textContent='\u26a0\ufe0f '+word('read-fail');show('\u26a0\ufe0f')},
  // One text as sound: {url} from the existing local voice, {utter} from a device voice, {} for one neither can read.
  japanese=({lang,text})=>lang.startsWith('ja')||/[\u3040-\u30ff]/.test(text),
  make=async({runs,text,lang})=>{
   const session=cached,ja=japanese({lang,text}),own=await choice.voice(ja?'ja':lang,!ja);
   if(session!==cached)return{};
   if(own){const spoken=ja?runs.map(([words,reading])=>reading&&/^[\u3040-\u30ff]+$/.test(reading)?reading:words).join('').trim():text;
    const utter=new SpeechSynthesisUtterance(spoken);utter.voice=own;utter.lang=own.lang;return{utter}}
   if(!ja)return{};
   const url=new URL(el.dataset.uiRead,document.baseURI).href,options={skip:true},key=JSON.stringify([url,options,runs]),found=session.get(key);
   if(found){session.delete(key);session.set(key,found);return{asset:found,key}}
   voice??=import(url+(tries?'?again='+tries:'')).catch(error=>{voice=null;tries++;throw error});
   const engine=await voice;if(session!==cached)return{};
   const spoken=await engine.speak([runs],options);
   if(spoken.refused||session!==cached)return{};
   if(spoken.wav instanceof Uint8Array&&spoken.wav.byteLength<=1048576&&spoken.wav.byteLength){
    try{const adapter=await cacheCodec();if(adapter&&session===cached){
     const packed=await adapter.pack(spoken.wav),asset=retain(session,key,packed,spoken.skipped);
     if(asset)return{asset,key}}}catch{}
   }
   return session===cached?rawPart(spoken.wav,spoken.skipped):{}},
  read=async(i,asked=false)=>{quiet();failed=false;said.textContent='';releaseCurrent();
   if(!list[i]?.el.isConnected||list[i].el.ownerDocument!==document&&!readableFrame(list[i].el.ownerDocument.defaultView?.frameElement))return stop(heard?'':'\ud83d\ude4a '+word('read-none'));
   const mine=turn,{el:box}=list[at=i],shown=(node,rim)=>{const{top,bottom}=node.getBoundingClientRect(),height=node.ownerDocument.defaultView.innerHeight;return rim?top>=rim&&bottom<=height-rim:bottom>0&&top<height};
   if(visibleSentence(box)){box.setAttribute('data-ui-reading','');markSentence(list[i])}   // the page follows the voice, unless the reader has moved elsewhere
   if(box!==marked&&(asked||!marked||shown(marked))&&!shown(box,144))box.scrollIntoView({block:box.offsetHeight>box.ownerDocument.defaultView.innerHeight-288?'start':'center'});marked=box;
   show('\ud83d\udd04');
   let part;const ready=ahead?.i===i?ahead.part:(clearAhead(),make(list[i]));ahead=null;
   try{
    part=await ready;
    // A prefetched device voice may have disappeared before this sentence.
    if(mine===turn&&part.utter&&!choice.available(part.utter))part=await make(list[i]);
    if(mine===turn&&part.asset){const asset=part.asset,adapter=await cacheCodec();
     try{const restored=await adapter.restore(asset.storage,{expected_source_sha256:asset.sha});
      if(!restored.source_sha256_verified||!restored.encoded_sha256_verified||restored.source_sha256!==asset.sha||restored.raw.byteLength!==asset.size)throw Error('read cache source mismatch');
      if(mine===turn)part=rawPart(restored.raw,asset.skipped)
     }catch(error){if(cached.get(part.key)===asset)cached.delete(part.key);throw error}}
   }catch(error){if(mine===turn)fail(error);return}
   if(mine!==turn)return drop(part);
   if(part.utter){const own=choice.available(part.utter);if(!own)part={};else part.utter.voice=own}
   now=part;lost+=part.url||part.utter?part.skipped||0:1;
   if(!part.url&&!part.utter)return read(i+1);
   heard++;
   const next=()=>{if(mine===turn)read(i+1)},then=()=>{if(mine===turn&&!ahead&&list[i+1]){ahead={i:i+1,part:make(list[i+1])};ahead.part.catch(()=>{})}};
   show('\ud83d\udd0a');
   if(part.utter){part.utter.onend=next;part.utter.onerror=e=>{if(mine===turn)fail(e.error)};part.utter.onstart=then;synth.speak(part.utter);if(held)synth.pause();return}
   audio.onended=next;audio.onerror=()=>{if(mine===turn)fail(audio.error?.message||audio.error?.code)};audio.onplaying=()=>setTimeout(then,100);audio.src=part.url;
   if(!held)audio.play().catch(error=>{if(mine===turn&&error.name!=='AbortError'){held=true;show('\ud83d\udd0a')}})},
  first=()=>Math.max(0,list.findIndex(b=>b.el.getBoundingClientRect().bottom>64)),
  start=()=>{// A phone lets a page sound only from a press: this empty sound is that press's, and the texts after it play on the same <audio>.
   audio.src='data:audio/wav;base64,UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQIAAAAAAA==';audio.play().catch(()=>{});
   readingPage=document.querySelector('[data-ui-view]:not([hidden])')||document.querySelector('main')||document.body;
   list=readAloudBlocks(readingPage);lost=heard=0;
   const frame=list[0]?.el.ownerDocument;if(frame&&frame!==document){frameDoc=frame;frameHost=frame.defaultView?.frameElement;frameDoc.addEventListener('toggle',readToggle,true);frameDoc.defaultView?.addEventListener('pagehide',stopFrame);frameHost?.addEventListener('load',stopFrame);}
   const own=list.map(b=>choice.matching(japanese(b)?'ja':b.lang,!japanese(b))).find(Boolean);
   if(own){const empty=new SpeechSynthesisUtterance('');empty.voice=own;empty.lang=own.lang;try{synth.speak(empty)}catch{}}
   on=true;held=false;floatControls(true);read(first())};
 choice.watch(clearAhead);   // only the next sentence changes; the current audio/utterance continues
 button.addEventListener('click',()=>{if(typeof el.showPopover==='function'&&!el.matches(':popover-open')&&(on||said.textContent))floatControls(true);else if(on||said.textContent)stop();else start()});
 act('here').addEventListener('click',()=>{if(!on)return start();held=false;read(first())});
 act('play').addEventListener('click',()=>{if(!on)return start();if(failed)return read(at);held=!held;
  if(now?.utter)held?synth.pause():synth.resume();else if(now)held?audio.pause():audio.play();show(now?'\ud83d\udd0a':'\ud83d\udd04')});
 act('back').addEventListener('click',()=>read(Math.max(0,at-1),true));act('next').addEventListener('click',()=>read(at+1,true));act('stop').addEventListener('click',()=>stop());
 // A closed disclosure paints nothing. Release its old range immediately;
 // if it opens again while this same sentence is active, restore only that mark.
 const stopFrame=()=>{if(frameDoc)stop()};
 const readToggle=event=>{if(!on||failed||!marked||event.target.localName!=='details'||!event.target.contains(marked))return;
  clearHighlight();marked.removeAttribute('data-ui-reading');
  if(visibleSentence(marked)&&list[at]?.el===marked){marked.setAttribute('data-ui-reading','');markSentence(list[at])}};
 document.addEventListener('toggle',readToggle,true);
 document.addEventListener('ui-view-loading',()=>{if(on||said.textContent)stop()});
 document.addEventListener('ui-chrome-view',event=>{if((on||said.textContent)&&event.detail?.root!==readingPage)stop()});
 addEventListener('pagehide',()=>{if(on||said.textContent)stop()});
 show();return el})}
"""


_PAGE_FORMATS = ("markdown", "html", "json")


@_from_entry
def _chrome_page_formats(value: Any) -> list[str]:
    """Explicit page snapshots, separate from the artifact's native formats."""
    if (not isinstance(value, list) or any(not isinstance(key, str) or key not in _PAGE_FORMATS for key in value)
            or len(set(value)) != len(value)):
        raise ValueError("page_formats lists distinct markdown, html, json formats")
    return list(value)


@_from_entry
def _chrome_spell_groups(spell: dict[str, Any]) -> dict[str, Sequence[str]]:
    """Label → storage keys. A plain list of keys is one group with no label."""
    return spell["keys"] if isinstance(spell["keys"], dict) else {"": spell["keys"]}


@_from_entry
def _chrome_spell_spec(spell: Any) -> dict[str, Any] | None:
    """``{"scope", "keys"}`` and, for a site, ``private`` and ``without`` (labels) and ``module`` (an address)."""
    if spell is None:
        return None
    if (not isinstance(spell, dict) or not {"scope", "keys"} <= set(spell) <= {"scope", "keys", "private", "without", "module"}
            or not isinstance(spell["scope"], str) or not _CHROME_TOKEN.fullmatch(spell["scope"])):
        raise ValueError("spell requires a scope token and 1..256 distinct storage keys")
    groups = _chrome_spell_groups(spell)
    if any(not isinstance(part, (list, tuple)) for part in groups.values()):
        raise ValueError("spell requires a scope token and 1..256 distinct storage keys")
    keys = [key for part in groups.values() for key in part]
    if (not 1 <= len(keys) <= 256 or not all(groups.values())
            or any(not isinstance(key, str) or not key.rstrip("*") or "*" in key[:-1] or len(key) > 256 for key in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("spell requires a scope token and 1..256 distinct storage keys")
    if isinstance(spell["keys"], dict):
        for label in groups:
            _chrome_text(label, "spell group", 40)
    private, without = spell.get("private", ()), spell.get("without", ())
    if (not isinstance(private, (list, tuple)) or not isinstance(without, (list, tuple)) or not set(private) <= set(groups) - {""}
            or any(not isinstance(label, str) or not label or len(label) > 40 for label in without)):
        raise ValueError("spell private names some of its groups, without lists labels")
    return {**spell, "module": _chrome_href(spell["module"])} if "module" in spell else spell


@_from_entry
def _chrome_spell_scopes(site: Any, artifacts: Sequence[Any]) -> None:
    """A scope denotes one state owner. Repeating the exact artifact contract is deliberate sharing."""
    owners: dict[str, set[str]] = {}
    claimed: dict[str, str] = {}
    if site:
        site_keys = {key for part in _chrome_spell_groups(site).values() for key in part}
        owners[site["scope"]] = site_keys
        claimed.update((key, site["scope"]) for key in site_keys)
    for artifact in artifacts:
        if artifact is None:
            continue
        scope, keys = artifact["scope"], set(artifact["keys"])
        if (site and scope == site["scope"]) or (scope in owners and owners[scope] != keys):
            raise ValueError("spell scope must have exactly one state owner and key set")
        if any(key in claimed and claimed[key] != scope for key in keys):
            raise ValueError("spell storage keys overlap across scopes")
        owners[scope] = keys
        claimed.update((key, scope) for key in keys)


# 🖼️ A switch's icon as DRAgoWing's icon_svg writes it: numbers, colours and path letters only, so it is placed as it is.
_CHROME_ICON = re.compile(
    r'<svg xmlns="http://www\.w3\.org/2000/svg" width="24" height="24" viewBox="0 0 \d{1,3} \d{1,3}"(?: shape-rendering="crispEdges")?>'
    r'(?:<path d="[MmLlHhVvCcSsQqTtAaZz][0-9MmLlHhVvCcSsQqTtAaZz .,\-]*" fill="#[0-9a-fA-F]{6}"/>'
    r'|<rect x="\d{1,3}" y="\d{1,3}" width="1" height="1" fill="#[0-9a-fA-F]{6}" fill-opacity="[0-9.e\-]{1,24}"/>)+</svg>')


_CHROME_SPEC_KEYS = frozenset({
    "id", "lang", "words", "board", "home", "favicon", "face_preference", "table_spacing", "doors", "places", "tools", "settings",
    "screen", "open", "save", "page_formats", "replaces", "views", "spell", "artifact_spell",
})


@_from_entry
def _chrome_validate_board(board: Any, codes: list[str]) -> dict[str, Any] | None:
    if board is None:
        return None
    if not isinstance(board, dict) or set(board) - {"title", "items"} or not isinstance(board.get("items"), list) or not 1 <= len(board["items"]) <= 12:
        raise ValueError("a chrome's board has a title and 1..12 items")
    items = []
    for item in board["items"]:
        if not isinstance(item, dict) or set(item) - {"text", "at", "labels"} or (item.get("at") is not None and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(item["at"]))):
            raise ValueError("a board item has text, an optional at (HH:MM) and labels")
        items.append({"text": _chrome_text(item.get("text"), "text", 120), "at": item.get("at"),
                      **({"labels": _chrome_labels(item["labels"], "labels", 120, codes[1:])} if item.get("labels") else {})})
    return {"title": _chrome_text(board.get("title", "INFO"), "title", 24), "items": items}


@_from_entry
def chrome_validate(spec: Any = None) -> dict[str, Any]:
    """``{"id", "lang", "words", "board", "home", "places", "tools", "settings", "screen", "spell"}``, all optional.

    ``id``      names the chrome; ⭐ and 🌐 are kept under it in this browser, so pages sharing an id share them (default ``tools``)
    ``lang``    the language the chrome starts in, one of CHROME_LANGS (default ``ja``; a visitor's 🌐 choice wins)
    ``words``   the site's own names 🌐 also switches, ``{"GIF工房": ["GIF studio", …]}``: a Japanese word, then the ten other languages
                in CHROME_LANGS order (up to 64). Wherever the page shows one (the board, 🗒️, 🚪, a card), alone or with an emoji or an
                arrow around it, it reads in the visitor's language
    ``board``   ``{"title", "items": [{"text", "at"?, "labels"?}]}``: a title (up to 24), 1..12 items (up to 120; ``at`` HH:MM gives
                "in N min"; ``labels``, language code → the item in that language, follows 🌐)
    ``home``    where 🏠 leads (left out: no 🏠): an address, or 1..8 ``{label, href, labels?}`` (the first is the top), which 🏠 then offers
                as a menu of its own: the top, then the other useful places (the portfolio's 🧰 tools, its projects)
    ``favicon`` a same-site ./ ../ or / image path for the home control only; the default remains its emoji or SVG.
    ``face_preference`` opts that home control into the local appearance shared by a round-face editor of the same scope. It replaces the separate blinking face and its gear settings.
    ``table_spacing`` opts the site into shared native table spacing, with a declared narrow | normal | wide default.
    ``doors``   🚪 in the side: up to 32 ``{label, href}``, where the page points outside itself (the papers and OSS it cites);
                ``add_site_chrome`` reads them from the page (``page_doors``), so a link added to the page is a door
    ``places``  rows this page adds to its 🗒️, each ``{"label", "href"}`` with a ☆ (up to 32); the script lists the page itself (📍)
                and its sections ahead of them — on a screen of views, the view that shows (``ui-chrome-view``) and its own sections,
                with the headings (that have an id) of a frame it shows and may read, such as a preview; 🗒️ reads them again as it opens.
                🗒️ is this page's own: moving between pages is the door's (``door_html``)
    ``tools``   emoji of the page's own (``_chrome_tools``)
    ``settings`` rows the page adds to ⚙️ (up to 8, ``_chrome_rows``): another layout of the same page, a mode
    ``screen``  rows the page adds to ⋯ (up to 8): what belongs to this screen but not to its main buttons, such as a temporary shelf
    ``save``    rows the page adds to 💾 (up to 16): formats of its own (``{"label": "🎼 MIDI", "key": "midi"}``), after the chrome's
                📝 Markdown, 🌐 HTML and 🧾 JSON. A key named ``markdown``, ``html`` or ``json`` stands in for the chrome's row.
                Such a row hears what is shown with its key: ``detail.title``, ``detail.markdown`` and ``detail.blocks``
                (``markdown_blocks``), so the page or its host only has to write its format.
                A 💾 among ``tools`` that lists ``links`` is the same thing, said the older way: its rows join here
    A page's own way in and out moves here without a row being declared: a file input it marks ``data-chrome-io="🖼 画像"`` is listed
    in 📂 and any other control so marked (a save link, a download button) in 💾, while that page or view shows, and the page's own
    control is put out of sight. The row works the page's control (the chosen files are given to its input; the save control is
    pressed), so the page's script does not change, and without a header the page keeps its controls
    ``open``    native input actions, such as a camera or clipboard; file inputs can still declare data-chrome-io.
    ``page_formats`` selects generic page snapshots (markdown, html, json); [] means only declared artifact formats.
                A view may override this list. The site's settings spell is independent; page-derived rows in artifact mode
                do not include it. A ``{label, key, native: True}`` row dispatches directly with title/saved, no DOM serialization.
    ``spell``   opt-in recovery of what the site keeps in this browser, in ⚙️; only its registered keys are read or restored.
                ``{"scope", "keys"}``: keys is a list, or groups of them (``{"🎨 設定": [...], "📋 コピー履歴": [...]}``: a ☑️ each); a key
                ending in ``*`` is every key that starts so. ``private`` lists the groups that start unticked, ``without`` names what never
                travels (too large: said, greyed out). ``module`` is the address of a module the site joins (``drawQR``: MAKIMONO's
                ``qrMatrix`` drawn by DRAgoWing's ``QR_SVG_JS``; ``readQR``, ``zlibSync``, ``unzlibSync``): with it 🔳 shows the
                spell as one QR code, 📷 reads one with the camera, 🖼️ from a photo, and 💾 keeps the groups as a file. It loads at the
                first press. When it also exports ``dictionary`` (a string of what such saves often hold), spells are deflated with it as
                the preset dictionary, about half the length; never change that string, or the spells written with it are lost
    ``artifact_spell``   the same {scope, keys} contract, offered in 💾 and 📂 of this page or view, never mixed into other formats.
                Different scopes must have disjoint keys; the same artifact scope and key set may be shared intentionally.
    ``replaces`` ``"#id,#id"``: the page's own controls these rows stand in for, hidden once the script runs (without it they stay)
    ``views``   ``{name: {"settings", "screen", "replaces", "words"}}`` (up to 32): the rows of each view of a screen (a panel, a framed
                app), in ⚙️ and ⋯ while that view shows; the screen tells the chrome which (``ui-chrome-view``), and a view's keys go
                to it. ``chrome_rows_of(page)`` reads what a page declares; ``chrome_hosting`` joins it in
    """
    spec = {} if spec is None else spec
    if not isinstance(spec, dict) or set(spec) - _CHROME_SPEC_KEYS:
        raise ValueError("a chrome has id, lang, words, board, home, favicon, face_preference, table_spacing, doors, places, tools, settings, screen, open, save, page_formats, replaces, views, spell and artifact_spell")
    codes = [code for code, _ in CHROME_LANGS]
    if spec.get("lang", "ja") not in codes:
        raise ValueError(f"lang is one of {', '.join(codes)}")
    words = _chrome_words(spec.get("words", {}))
    views = spec.get("views", {})
    if not isinstance(views, dict) or len(views) > 32 or any(not isinstance(name, str) or not _CHROME_TOKEN.fullmatch(name) for name in views):
        raise ValueError("views maps up to 32 lowercase names to their rows")
    views = {name: _chrome_view(rows, f"view {name}", tools=False) for name, rows in views.items()}
    board = _chrome_validate_board(spec.get("board"), codes)
    places = spec.get("places", [])
    if not isinstance(places, list) or len(places) > 32 or any(not isinstance(p, dict) or set(p) != {"label", "href"} for p in places):
        raise ValueError("places lists up to 32 {label, href}")
    chrome_id = spec.get("id", "tools")
    if not isinstance(chrome_id, str) or not _CHROME_TOKEN.fullmatch(chrome_id):
        raise ValueError(f"chrome id must be a lowercase token: {chrome_id!r}")
    spell = _chrome_spell_spec(spec.get("spell"))
    artifact_spell = _chrome_spell_spec(spec.get("artifact_spell"))
    _chrome_spell_scopes(spell, [artifact_spell, *(v.get("artifact_spell") for v in views.values())])
    tools = _chrome_tools(spec.get("tools", {}))
    if any(tool.get("chat", {}).get("chat_id") == f"{chrome_id}-chrome" for tool in tools.values()):
        raise ValueError("chat_id duplicates the chrome element id")
    home = spec.get("home")
    home = _chrome_rows(home, "home", 8) if isinstance(home, list) else None if home is None else _chrome_href(home)
    favicon = spec.get("favicon")
    if "favicon" in spec:
        if (not isinstance(favicon, str) or not re.fullmatch(r"(?:\.{1,2}/|/(?!/))[^\s\"'<>\\?#]+", favicon)
                or len(favicon) > 200):
            raise ValueError("favicon is a same-site ./ ../ or / image path, up to 200 characters")
    table_spacing = spec.get("table_spacing")
    if "table_spacing" in spec and table_spacing not in ("narrow", "normal", "wide"):
        raise ValueError("table_spacing is narrow, normal or wide")
    face_preference = spec.get("face_preference")
    if "face_preference" in spec:
        from pswlib.round_face import face_preference_scope
        face_preference_scope(face_preference)
        if not favicon:
            raise ValueError("face_preference needs a default favicon")
    doors = _chrome_rows(spec.get("doors", []), "doors", 32, 0)
    if any("href" not in r for r in [*(home if isinstance(home, list) else []), *doors]):
        raise ValueError("home and doors are places: {label, href}")
    return {"id": chrome_id, "spell": spell, "lang": spec.get("lang", "ja"), "words": words, "board": board, "home": home, "doors": doors, **({"favicon": favicon} if favicon else {}),
            **({"face_preference": face_preference} if face_preference else {}),
            **({"table_spacing": table_spacing} if table_spacing else {}),
            "places": [{"label": _chrome_text(p["label"], "label", 40), "href": _chrome_href(p["href"])} for p in places],
            "tools": tools,
            "settings": _chrome_rows(spec.get("settings", []), "settings", 8, 0), "screen": _chrome_rows(spec.get("screen", []), "screen", 8, 0),
            "open": _chrome_rows(spec.get("open", []), "open", 16, 0),
            "save": _chrome_rows(spec.get("save", []), "save", 16, 0),
            "page_formats": _chrome_page_formats(spec.get("page_formats", list(_PAGE_FORMATS))),
            "artifact_spell": artifact_spell,
            "replaces": _chrome_replaces(spec.get("replaces", "")), "views": views}


@_from_entry
def _chrome_words(words: Any) -> dict[str, list[str]]:
    codes = [code for code, _ in CHROME_LANGS]
    if (not isinstance(words, dict) or len(words) > 64
            or any(not isinstance(ja, str) or not isinstance(row, list) or len(row) != len(codes) - 1 for ja, row in words.items())):
        raise ValueError(f"words maps up to 64 Japanese words to their {len(codes) - 1} other languages, in CHROME_LANGS order")
    return {_chrome_text(ja, "a word", 120): [_chrome_text(w, "a word", 120) for w in row] for ja, row in words.items()}


@_from_entry
def _chrome_replaces(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(#[A-Za-z][\w-]*(,#[A-Za-z][\w-]*)*)?", value):
        raise ValueError("replaces lists ids: #a,#b")
    return value


@_from_entry
def _chrome_view(rows: Any, name: str, tools: bool = True) -> dict[str, Any]:
    """What a page asks a host's header to show for it: ``tools`` (a page's own; a view has none), ``settings`` and ``screen`` rows,
    ``save`` rows (formats of its own in 💾), ``replaces`` and ``words``."""
    keys = {"settings", "screen", "open", "save", "page_formats", "artifact_spell", "replaces", "words", *(("tools",) if tools else ())}
    if not isinstance(rows, dict) or set(rows) - keys:
        raise ValueError(f"{name} has {', '.join(sorted(keys))}")
    return {**({"tools": _chrome_tools(rows.get("tools", {}))} if tools else {}),
            "settings": _chrome_rows(rows.get("settings", []), "settings", 8, 0), "screen": _chrome_rows(rows.get("screen", []), "screen", 8, 0),
            "open": _chrome_rows(rows.get("open", []), "open", 16, 0),
            "save": _chrome_rows(rows.get("save", []), "save", 16, 0),
            **({"page_formats": _chrome_page_formats(rows["page_formats"])} if "page_formats" in rows else {}),
            **({"artifact_spell": _chrome_spell_spec(rows["artifact_spell"])} if "artifact_spell" in rows else {}),
            "replaces": _chrome_replaces(rows.get("replaces", "")), "words": _chrome_words(rows.get("words", {}))}


_CHROME_ROWS = re.compile(r'<script type="application/json" id="ui-chrome-rows">(.*?)</script>', re.S)


@_from_entry
def chrome_rows_of(page: str) -> dict[str, Any]:
    """🧰 What a page declares for a host's header: its ``<script type="application/json" id="ui-chrome-rows">`` (``chrome_rows_script``),
    ``{tools, settings, screen, save, replaces, words}`` checked (``{}`` when it declares none). A page that has its own way in (Ironmate's
    studios: 📋 the shelf, 💻 ⇄ 📱) says so once, and every host that shows it, a page's chrome or a screen's panel, places the rows.
    A block inside a ``<template>`` (a screen's inert panel) is that panel's, not the page's."""
    block = _CHROME_ROWS.search(re.sub(r"<template\b.*?</template>", "", page, flags=re.S))
    return _chrome_view(json.loads(block[1]), "ui-chrome-rows") if block else {}


@_from_entry
def chrome_rows_script(rows: dict[str, Any]) -> str:
    """🧰 A page's declaration for a host's header (``chrome_rows_of`` reads it): the rows as a JSON data block."""
    _chrome_view(rows, "ui-chrome-rows")
    return '<script type="application/json" id="ui-chrome-rows">' + script_json(rows, separators=(",", ":")) + "</script>"


@_from_entry
def _chrome_save_links(tools: dict[str, Any]) -> list[dict[str, Any]]:
    """The rows of a page's own 💾 (a tool that lists ``links``): they belong to the chrome's 💾."""
    return list(tools.get("💾", {}).get("links", []))


@_from_entry
def _chrome_save_html(rows: list[dict[str, Any]], spell: Any, available: set[str]) -> str:
    """💾 This page as a file, on every page: 📝 Markdown (what is shown), 🌐 HTML (the page itself) and 🧾 JSON (what is shown and
    what the page keeps in this browser, the registered keys of ``spell``), then the page's own formats. A site with a ``spell``
    also gets the spell written into the Markdown and JSON (📂 takes that JSON back: ``_chrome_open_html``). Nothing is sent anywhere.
    📜 TOON bridge: the chrome (and the slide workbench's 📤 TOON / 📥) dispatch a cancelable ``ui-toon`` event on their document, detail
    ``{op: "dump" | "parse" | "probe", input, resolve, reject}``. A host holding Ironmate's TOON reader/writer (``ironlib.json_structure``
    ``dump_toon`` / ``parse_toon``) claims it with ``preventDefault()`` and answers; then 🧾 JSON reads 📜 TOON and saves a ``.toon``
    original. Unclaimed, the page keeps JSON: PySaiyanWeBoo itself carries no TOON grammar. The slide workbench's 📤 PPTX asks the
    same bridge with op ``"pptx"`` (input: Ironmate's ``pptxRequest``; the host answers ``ironlib.page_ooxml.deck_file``)."""
    own = {row.get("key") for row in rows}
    formats = "".join(f'<li><button type="button" data-save="{key}">{label}</button></li>'
                      for key, label in (("markdown", "📝 Markdown"), ("html", "🌐 HTML"), ("json", "🧾 JSON")) if key in available and key not in own)
    return (f'<ul class="ui-world-rows" data-save-rows>{formats}</ul>{_chrome_rows_html(rows)}'
            '<output data-save-said aria-live="polite"></output>')


@_from_entry
def _chrome_open_html(spell: Any, own_json: bool, rows: list[dict[str, Any]]) -> str:
    """📂 What this page takes in, the other way from 💾: a saved 🧾 JSON back (a site with a ``spell``, unless the page saves a
    ``json`` of its own), then the page's own file inputs, which the script lists here (``data-chrome-io``). The menu shows only
    while it has a row."""
    load = (f'<ul class="ui-world-rows"><li><label class="ui-chrome-load">🧾 JSON<input type="file" accept=".json,.toon,application/json" data-save-load '
            f'{_chrome_said("save-load")}></label></li></ul>') if spell and not own_json else ""
    return f'{load}{_chrome_rows_html(rows)}<output data-open-said aria-live="polite"></output>'


@_from_entry
def _chrome_clip_html() -> str:
    """📋 The side's clipboard, on every page: the page's own copies move here, the way 📂 💾 take its files. A ``<textarea>`` or
    ``<pre>`` marked ``data-chrome-copy="label"`` gives a row that copies its text (the field stays where it is; one also marked ``data-chrome-share`` is listed in
    ⋯ instead, above the page's quote, as a map's point and its addresses are); a link so marked gives
    🔗 (open it, as the page did) with 📋 (copy its address) and leaves the page; a button so marked (the page copies something it
    works out, as a map's point link) leaves the page and its row presses it. ``data-chrome-twin`` puts out of sight a page control that
    a row here already does (a "copy the address" button beside its link). A button with data-chrome-share="label" delegates its own native share action to ⋯. Below the rows, 🕘 every text this page copied (ui.js's
    ``copyText`` says ``pswb-copied``) and every text typed into its fields (a ``change`` of a textarea or a text, search, URL or
    number input; never a password, a one-time code or a card, as any of its ``autocomplete`` tokens says, nor ``data-chrome-private``;
    ``autocomplete="off"`` alone only turns the browser's suggestions off, so such a field is kept),
    newest first, under ``session_clip_save``'s rules: press one to copy it again, 🧹 forgets them.
    Kept in this browser (keeper): a reload or another page of the site keeps it, 🧹 lets it go; nothing is sent."""
    return ('<ol class="ui-world-rows" data-clip-held></ol>'
            f'<button type="button" data-clip-clear hidden {_chrome_said("clip-clear")}>🧹</button><output data-clip-said aria-live="polite"></output>')


@_from_entry
def chrome_hosting(spec: Any, page: str = "", views: dict[str, str] | None = None) -> dict[str, Any]:
    """🧰 A chrome spec with what its page declares joined in (``chrome_rows_of(page)``: the page's emoji, ⚙️ and ⋯ rows, its words,
    what they replace) and the ``views`` of a screen, name → the document of that view (each one's declaration, when it has one).
    So a host writes no rows of its own: a page that declares them is placed, here or as a panel."""
    spec = dict(spec or {})
    own = chrome_rows_of(page)
    for key in ("settings", "screen", "open", "save"):
        spec[key] = [*spec.get(key, []), *own.get(key, [])]
    for key in ("page_formats", "artifact_spell"):
        if key in own:
            spec[key] = own[key]
    spec["tools"] = {**spec.get("tools", {}), **own.get("tools", {})}
    spec["words"] = {**spec.get("words", {}), **own.get("words", {})}
    if own.get("replaces"):
        spec["replaces"] = ",".join(filter(None, (spec.get("replaces", ""), own["replaces"])))
    found = {name: rows for name, rows in ((name, chrome_rows_of(document)) for name, document in (views or {}).items()) if rows}
    if found:
        # a view has no emoji of its own, but the formats of its 💾 are rows of the host's 💾 while it shows
        spec["views"] = {**spec.get("views", {}), **{name: {**{k: v for k, v in rows.items() if k != "tools"},
                                                        "save": [*rows.get("save", []), *_chrome_save_links(rows.get("tools", {}))]}
                                                 for name, rows in found.items()}}
    return {k: v for k, v in spec.items() if k == "page_formats" or v not in ({}, [], "")}


@_from_entry
def _chrome_spell_html(spell: dict[str, Any], mode: str = "both", *, root: bool = False) -> str:
    """📜 One recovery UI: settings have both actions; an artifact has write in 💾, cast in 📂."""
    kinds = "".join(f'<option value="{n}">{_CHROME_WORDS[key][0]}</option>' for n, key in ((64, "spell-hiragana"), ("kana", "spell-kana"), (128, "spell-latin"), (4096, "spell-all"), ("decimal-v2", "spell-decimal-v2")))
    config = _attr_json(spell, ensure_ascii=True)
    attrs = (' data-artifact-spell' if mode != "both" else "") + (' data-artifact-spell-root' if root else "")
    write = (f'<select data-spell-kinds {_chrome_said("spell-kinds")}>{kinds}</select>'
             f'<button type="button" data-spell="write" {_chrome_said("spell-write")}>📜</button>') if mode != "cast" else ""
    cast = f'<button type="button" data-spell="cast" {_chrome_said("spell-cast")}>🔮</button>' if mode != "write" else ""
    rows = ""
    if isinstance(spell["keys"], dict):
        rows = '<div class="ui-chrome-spell-groups">' + "".join(
            f'<label><input type="checkbox" data-spell-group value="{escape(label, quote=True)}"{"" if label in spell.get("private", ()) else " checked"}>{escape(label)}</label>'
            for label in spell["keys"]) + "".join(
            f'<label {_chrome_said("spell-without")}><input type="checkbox" disabled>{escape(label)}</label>' for label in spell.get("without", ())) + "</div>"
    codes = dialog = ""
    if "module" in spell:
        codes = (f'<p><button type="button" data-spell="qr" {_chrome_said("spell-qr")}>🔳</button>'
                 f'<button type="button" data-spell="camera" {_chrome_said("spell-camera")}>📷</button>'
                 f'<label class="ui-chrome-load ui-chrome-spell-file" {_chrome_said("spell-file")}>🖼️<input type="file" accept="image/*,.json,application/json" data-spell-file {_chrome_said("spell-file")}></label>'
                 f'<button type="button" data-spell="file" {_chrome_said("spell-keep")}>💾</button></p>')
        dialog = (f'<dialog class="ui-chrome-spell-dialog" data-spell-dialog {_chrome_said("spell")}><div data-spell-view></div><p data-spell-note aria-live="polite"></p>'
                  f'<form method="dialog"><button {_chrome_said("close")}>✖️</button></form></dialog>')
    return (f'<details class="ui-chrome-spell" data-spell-config="{config}"{attrs}><summary>📜 {_CHROME_WORDS["spell"][0]}</summary>{rows}{codes}'
            f'<textarea class="ui-input" rows="4" data-spell-text spellcheck="false" autocomplete="off" data-chrome-private {_chrome_said("spell")}></textarea>'
            f'<p>{write}{cast}</p><output data-spell-said aria-live="polite"></output>{dialog}</details>')


@_from_entry
def _chrome_artifact_spell(spec: dict[str, Any], mode: str, *, root: bool = False) -> str:
    spell = spec.get("artifact_spell")
    return _chrome_spell_html(spell, mode, root=root) if spell else ""


@_from_entry
def _chrome_face_parts() -> tuple[dict[str, Any], ...]:
    """🎨 The parts of the round face, each with its default color: 頭, 頬, 目 and 口. 🫧 reads them as ``--ui-gaze-<id>`` (⚙️'s 🫧 row
    paints those, for every 🫧 of the page); a face drawn with ``ids=True`` is painted on the ``targets`` (as the sensory face is).
    ``pswlib.round_face.round_face_parts`` returns these same parts. They stay here so ⚙️ of a lone ``pysaiyanweboo.py`` copy
    (without ``pswlib``) still draws its 🫧 row."""
    return ({"id": "head", "label": _CHROME_WORDS["head"][0], "targets": ("face-head",), "paint": "fill", "default": "#fde68a"},
            {"id": "cheeks", "label": _CHROME_WORDS["cheeks"][0], "targets": ("cheek-left", "cheek-right"), "paint": "fill", "default": "#f87171"},
            {"id": "eyes", "label": _CHROME_WORDS["eyes"][0], "targets": ("eye-left", "eye-right"), "paint": "fill", "default": "#ffffff"},
            {"id": "mouth", "label": _CHROME_WORDS["mouth"][0], "targets": ("face-mouth",), "paint": "stroke", "default": "#1f2937"})


@_from_entry
def _chrome_face_parts_html(chrome_id: str, lang: str) -> str:
    """⚙️'s 🫧 row: the round face's parts (``round_face_parts``) on the shared 🎨 picker; ``bindChrome`` paints and keeps them."""
    parts = _chrome_face_parts()   # 🙂 #711 Phase 3: the same parts as pswlib.round_face.round_face_parts, kept here so ⚙️ needs no pswlib
    return (f'<div class="ui-world-lang" data-chrome-face data-parts="{escape(object_part_colors_parts_json(parts), quote=True)}">'
            '<label>🫧 <span' + _chrome_texts("face-style", lang) + '</span> <select data-chrome-face-style ' + _chrome_said("face-style") +
            '>' + "".join(f'<option value="{style}"{_chrome_texts("face-style-" + style, lang)}</option>'
                          for style in ("flat", "solid")) + '</select></label>' +
            object_part_color_controls_html(scope=f"{chrome_id}-face", parts=parts, object_label="🫧", label=_CHROME_WORDS["face"][0], compact=True,
                                            part_select_label=_CHROME_WORDS["part"][0],
                                            reset_part_label="🧽 " + _CHROME_WORDS["part-reset"][0],
                                            reset_all_label="🧽 " + _CHROME_WORDS["parts-reset"][0]) +   # the picker's own defaults, as 🌐 knows them
            '</div>')


@_from_entry
def _chrome_replaces_attr(selectors: str) -> str:
    return f' data-replaces="{selectors}"' if selectors else ""


@_from_entry
def _chrome_home_html(chrome: dict[str, Any], *, svg_icons: bool = False) -> str:
    homes = chrome["home"] if isinstance(chrome["home"], list) else [{"label": "🏠", "href": chrome["home"]}] if chrome["home"] else []
    favicon = chrome.get("favicon")
    if len(homes) > 1:
        home_rows = []
        for index, row in enumerate(homes):
            attrs = " data-home-top" if index == 0 else ""
            if row.get("labels"):
                attrs += f' data-texts="{_attr_json({"ja": row["label"], **row["labels"]})}"'
            home_rows.append(f'<li><a href="{escape(row["href"], quote=True)}"{attrs}>{escape(row["label"])}</a></li>')
        return _chrome_menu(chrome["id"], "home", "🏠", _chrome_said("home"), '<ul class="ui-world-rows">' + "".join(home_rows) + '</ul>', svg_icons=svg_icons, favicon=favicon, face_preference=chrome.get("face_preference"))
    if homes:
        mark = _chrome_favicon(favicon, chrome.get("face_preference")) if favicon else _chrome_icon("🏠", svg_icons)
        return f'<a class="ui-world-home" href="{escape(homes[0]["href"], quote=True)}" {_chrome_said("home")}>{mark}</a>'
    return ""


@_from_entry
def _chrome_startup_html(chrome: dict[str, Any], *, svg_icons: bool = False) -> str:
    """One neutral progress surface, no translated words or second preference store."""
    homes = chrome["home"] if isinstance(chrome["home"], list) else [{"href": chrome["home"]}] if chrome["home"] else []
    home = (f'<a aria-label="🏠">{_chrome_icon("🏠", svg_icons)}</a>' if homes else "")
    return f'<div data-ui-chrome-placeholder translate="no">{home}<progress aria-label="⏳"></progress></div>'


@_from_entry
def _chrome_board_html(board: dict[str, Any] | None) -> str:
    if not board:
        return ""

    def item(e: dict[str, Any], hidden: bool) -> str:           # the line twice, the second copy hidden: the loop has no seam
        mark = ' aria-hidden="true"' if hidden else ""
        minutes = f' <span class="ui-board-min" data-at="{e["at"]}"></span>' if e["at"] else ""
        text = escape(e["text"])                                    # a catalogue word in it ("🏠 ポートフォリオ"): 🌐 finds it
        if e.get("labels"):
            text = f'<span data-texts="{_attr_json({"ja": e["text"], **e["labels"]})}">{text}</span>'
        return f'<span class="ui-board-item"{mark}>{text}{minutes}</span>'
    run = "".join(item(e, hidden) for hidden in (False, True) for e in board["items"])
    chars = sum(len(e["text"]) + (10 if e["at"] else 0) for e in board["items"])
    return (f'<div class="ui-board" aria-live="off" data-offset="" data-chars="{chars}"><strong>{escape(board["title"])}</strong>'
            f'<span class="ui-board-clock" data-clock>--:--:--</span><div class="ui-board-track"><div class="ui-board-run">{run}</div></div></div>')


@_from_entry
def chrome_html(spec: Any = None, *, svg_icons: bool = False, startup: bool = False) -> str:
    """🧰 The chrome as one ``<div>`` (the page's own ``<header>`` stays the page's): the board, then 🔗 (where the site leads: a link
    emoji of the page, such as 🐙, is a row of it), the page's other header emoji, ⭐, ⚙️ and 🏠 (a menu when ``home`` lists more than
    the top); the side holds 🗒️ (the places, then the view's contents: its h2 to h4), the page's side emoji, 📂, 💾, 📋, 🚪 (``doors``:
    the papers and OSS the page cites), ❓, 💡 and ⋯. 💾 is the page's files; 📋 its copies and 🕘 what was copied or typed; ⋯ what this
    screen does on every page: 🔝 🔚 ↔️, 📌 pin it (⭐), 🖨️ print, 🖥️ full screen, 📲 the device's own share, then its address, a quote to
    copy and a post on X, then the page's own rows. Every page built with the chrome gets the side as this
    module writes it, so a site that rebuilds with PySaiyanWeBoo main follows it. Menus share a native ``<details name>`` group for this chrome ID.
    ``component_parts("chrome", spec)`` gives it with chrome.css and
    chrome.js (``bindChrome()``); ``add_part(page, parts, at="top", scope=".ui-chrome")`` puts it on a built page.

    ``svg_icons=True`` opts into the bundled Omakase System Icons for common controls; the default is the original emoji HTML.
    ``startup=True`` is used by add_site_chrome together with its early nonblocking script on full documents.

    Without JavaScript the board scrolls (one lap in 24 s; the script sets the lap by its length), 🔗 🏠 and 🚪 lead, and a 🗒️
    that has rows of its own opens (a ``<details>``); ⭐ ⚙️ ⋯, the ☆ and the listed sections wait for the script."""
    chrome = chrome_validate(spec)

    def menu(*args, **kwargs):
        return _chrome_menu(*args, **kwargs, svg_icons=svg_icons)

    board, tools = chrome["board"], chrome["tools"]
    rows = "".join(f'<li><a href="{escape(p["href"], quote=True)}"><span class="ui-world-arrow" aria-hidden="true"></span>{escape(p["label"])}</a>'
                   f'<button type="button" class="ui-world-star" aria-pressed="false" {_chrome_said("star", target=p["label"])}>☆</button></li>' for p in chrome["places"])
    move = "".join(f'<button type="button" data-scroll="{to}" {_chrome_said(word)}>{glyph}</button>' for to, word, glyph in (("top", "up", "🔝"), ("bottom", "down", "🔚")))
    move += f'<button type="button" data-scroll-region hidden {_chrome_said("scroll-region")}>↔️</button>'
    move += (f'<button type="button" data-pin-page aria-pressed="false" {_chrome_said("pin")}>📌</button>'
             f'<button type="button" data-print {_chrome_said("print")}>🖨️</button>'
             f'<button type="button" data-fullscreen hidden {_chrome_said("fullscreen")}>🖥️</button>'
             f'<button type="button" data-share-native hidden {_chrome_said("share-native")}>📲</button>')
    marks = {"modern": "⬛", "github-like": "⬜", **{name: "⬛" if _luminance(tokens["--ui-bg"]) < 0.18 else "⬜" for name, tokens in theme_palettes().items()}, "terminal": "🌗"}
    settings = ((f'<button type="button" class="ui-world-pause" aria-pressed="false" data-pause="⏯️" data-resume="▶️" {_chrome_said("pause")}>⏯️</button>' if board else "") +
                f'<label class="ui-world-lang">🌐 <select data-lang {_chrome_said("language")}>' +
                "".join(f'<option value="{code}" lang="{code}"{" selected" if code == chrome["lang"] else ""}>{name}</option>' for code, name in CHROME_LANGS) +
                f'</select></label><label class="ui-world-lang">🎨 <select data-ui-theme-switch {_chrome_said("theme")}>'
                f'<option value="">{_CHROME_WORDS["own"][0]}</option>' +
                "".join(f'<option value="{name}">{marks.get(name, "🎨")} {_CHROME_WORDS["theme-" + name][0]}</option>' for name in (*THEMES, *CANDIDATE_THEMES)) +
                '</select></label><label class="ui-world-lang"><span' + _chrome_texts("font-ui", chrome["lang"]) +
                '</span> <select data-ui-font-switch ' + _chrome_said("font-ui") + '>' +
                "".join(f'<option value="{value}"{_chrome_texts(key, chrome["lang"])}</option>'
                        for value, key in (("", "font-default"), ("gothic", "font-gothic"), ("mincho", "font-mincho"))) +
                '</select> <span class="ui-font-sample" data-ui-font-sample lang="ja" aria-hidden="true">あいう ABC 123</span></label>' +
                (('<label class="ui-world-lang"><span' + _chrome_texts("table-spacing", chrome["lang"]) +
                  '</span> <select data-ui-table-spacing-switch data-default="' + chrome["table_spacing"] + '" ' + _chrome_said("table-spacing") + '>' +
                  "".join(f'<option value="{value}"{" selected" if value == chrome["table_spacing"] else ""}{_chrome_texts("table-spacing-" + value, chrome["lang"])}</option>'
                          for value in ("narrow", "normal", "wide")) + '</select></label>') if chrome.get("table_spacing") else "") +
                ((f'<label class="ui-world-lang ui-read-voice"><span' + _chrome_texts("read-voice", chrome["lang"]) +
                  '</span><select data-ui-read-voice ' + _chrome_said("read-voice") + '>' +
                  f'<option value=""{_chrome_texts("read-voice-auto", chrome["lang"])}</option></select>' +
                  '<small data-ui-read-voice-status aria-live="polite"></small></label>') if any("read" in tool for tool in tools.values()) else "") +
                (_chrome_face_parts_html(chrome["id"], chrome["lang"]) if not chrome.get("face_preference") else "") +
                _chrome_rows_html(chrome["settings"]) + (_chrome_spell_html(chrome["spell"]) if chrome["spell"] else ""))
    saves = [*chrome["save"], *_chrome_save_links(tools)]                 # 💾 what goes out; 📂 beside it is what comes in
    available = set(chrome["page_formats"]).union(*(view.get("page_formats", []) for view in chrome["views"].values()))

    def format_attr(formats):
        return f' data-page-formats="{",".join(formats)}"'
    share_panel = ('<ul class="ui-world-rows" data-share-rows>'
                   f'<li><button type="button" data-share-link data-t="share-link">{_CHROME_WORDS["share-link"][0]}</button></li>'
                   f'<li><button type="button" data-share-quote data-t="share-quote">{_CHROME_WORDS["share-quote"][0]}</button></li>'
                   f'<li><a href="https://x.com/intent/tweet" target="_blank" rel="noopener noreferrer" data-share-x data-t="share-x">{_CHROME_WORDS["share-x"][0]}</a></li>'
                   '</ul><p class="ui-world-empty" data-share-said aria-live="polite"></p>')
    # 🔗 ⭐ ⚙️ 🏠 on every page: 🔗 holds where the site leads (🐙 its repository, a 🔗 tool's rows), 🏠 the top and what else is useful
    own = {e: t for e, t in tools.items() if t["slot"] == "head" and not (e == "💾" and "links" in t)}
    linked = own.pop("🔗") if "links" in own.get("🔗", {}) else None
    leads = [*(linked["links"] if linked else []), *({"label": f"{e} {own.pop(e)['label']}", "href": t["href"]} for e, t in list(own.items()) if "href" in t)]
    links_said = _chrome_said("", {"ja": linked["label"], "en": linked["label_en"], **linked.get("labels", {})}) if linked else _chrome_said("links")
    home = _chrome_home_html(chrome, svg_icons=svg_icons)
    # One scoped identity at the old left face position, not a duplicated right-hand home action.
    scoped_home = home if chrome.get("face_preference") else ""
    head = ((menu(chrome["id"], "links", "🔗", links_said, _chrome_rows_html(leads)) if leads else "") +
            "".join(_chrome_tool(e, t, chrome["id"], svg_icons=svg_icons) for e, t in own.items()) +
            menu(chrome["id"], "favorites", "⭐", _chrome_said("favorites"), '<p class="ui-world-empty" data-fav-empty><span aria-hidden="true">☆</span> <span' + _chrome_texts("fav-empty", chrome["lang"]) + '</span></p><ul class="ui-world-rows ui-world-favs"></ul>', hidden=True) +
            menu(chrome["id"], "switches", "🔘", _chrome_said("switches"), _chrome_switches_html(chrome["settings"]), hidden=True) +   # what is only on or off; it shows while it has a switch
            menu(chrome["id"], "settings", "⚙️", _chrome_said("settings"), settings, hidden=True) + ("" if scoped_home else home))
    history_rows = ('<ul class="ui-world-rows" data-chrome-history-controls>' +
                    "".join(f'<li><button type="button" data-chrome-history-act="{act}" disabled '
                            f'{_chrome_said("history-" + act)}><span{_chrome_texts("history-" + act, chrome["lang"])}</span></button></li>'
                            for act in ("undo", "undo-2", "redo", "redo-2", "hold", "restore")) + '</ul>'
                    '<p class="ui-world-empty" data-chrome-history-note><span' + _chrome_texts("history-unsupported", chrome["lang"]) + '</span></p>')
    side = (menu(chrome["id"], "spots", "═", _chrome_said("places"), f'<ul class="ui-world-rows ui-world-spots">{rows}</ul>', hidden=not rows) +
            "".join(_chrome_tool(e, t, chrome["id"], svg_icons=svg_icons) for e, t in tools.items() if t["slot"] == "side" and not (e == "💾" and "links" in t)) +
            menu(chrome["id"], "open", "📂", _chrome_said("open"), _chrome_open_html(chrome["spell"] if "json" in available else None, any(r.get("key") == "json" for r in saves), chrome["open"]) + _chrome_artifact_spell(chrome, "cast", root=True), hidden=True) +
            menu(chrome["id"], "save", "💾", _chrome_said("save"), _chrome_save_html(saves, chrome["spell"], available) + _chrome_artifact_spell(chrome, "write", root=True), hidden=True) +
            menu(chrome["id"], "clip", "📋", _chrome_said("clip"), _chrome_clip_html(), hidden=True) +
            (menu(chrome["id"], "door", "🚪", _chrome_said("doors"), _chrome_rows_html(chrome["doors"])) if chrome["doors"] else "") +
            menu(chrome["id"], "help", "❓", _chrome_said("help"), "", hidden=True) +
            menu(chrome["id"], "hint", "💡", _chrome_said("hint"), "", hidden=True) +
            menu(chrome["id"], "more", "⋮", _chrome_said("screen"), history_rows + move + share_panel + _chrome_rows_html(chrome["screen"]), hidden=True))
    shown = _chrome_board_html(board) + scoped_home
    every = {**chrome["words"], **{ja: row for view in chrome["views"].values() for ja, row in view["words"].items()}}
    words = f' data-words="{_attr_json(every)}"' if every else ""
    face_preference = f' data-face-preference="{chrome["face_preference"]}"' if chrome.get("face_preference") else ""
    # 🔤 wherever a view holds PySaiyanWeBoo's 💻 ⇄ 📱 switch (labels_switch_html) or a screen design's labels (design_label_attrs),
    # 🔘 has the switch (on: words everywhere; off: icons, or what the screen design says): the view need not declare it
    auto = (f'<template data-chrome-auto="[data-ui-labels-switch],[data-ui-design-iconic]"><div data-chrome-slot="switches">'
            f'<label class="ui-world-lang ui-world-switch">🔤 <input type="checkbox" role="switch" data-chrome-switch="labels" data-default="off" {_chrome_said("text_like")}></label></div></template>')
    views = "".join(f'<template data-chrome-view="{name}"{_chrome_replaces_attr(view["replaces"])}{format_attr(view["page_formats"]) if "page_formats" in view else ""}><div data-chrome-slot="settings">{_chrome_rows_html(view["settings"])}</div>{_chrome_switches_slot(view["settings"])}'
                    f'<div data-chrome-slot="more">{_chrome_rows_html(view["screen"])}</div>'
                    f'<div data-chrome-slot="save">{_chrome_rows_html(view["save"])}{_chrome_artifact_spell(view, "write")}</div>'
                    f'<div data-chrome-slot="open">{_chrome_rows_html(view["open"])}{_chrome_artifact_spell(view, "cast")}</div></template>' for name, view in chrome["views"].items())
    pending_attr = ' data-ui-chrome-startup' if startup else ""
    pending = _chrome_startup_html(chrome, svg_icons=svg_icons) if startup else ""
    return (f'<div class="ui-chrome ui-world-head" id="{chrome["id"]}-chrome"{pending_attr} data-ui-chrome lang="{chrome["lang"]}"{words}{face_preference}{_chrome_replaces_attr(chrome["replaces"])}{format_attr(chrome["page_formats"]) if "page_formats" in (spec or {}) else ""}>{shown}'
            f'<nav class="ui-world-tools">{head}</nav><div class="ui-world-side">{side}</div>{views}{auto}{_chrome_icon_notice(svg_icons)}{pending}</div>')


@_from_entry
def _chrome_catalogue(page: str | None = None) -> str:
    """🌐 chrome.js's CHROME_TEXT: the chrome's words (the stand-in line is built in Python) and the words this module writes into a page's
    body (``_PAGE_WORDS``); given a ``page``, only the body's words it holds (a format by its shape), so a page carries what it says."""
    def held(word: str) -> bool:
        if "{0}" not in word:
            return word in page or escape(word, quote=False) in page
        return re.search(re.sub(r"\\\{\d\\\}", ".+?", re.escape(word)), page) is not None
    words = {**{k: v for k, v in _CHROME_WORDS.items() if k not in ("about", "about2")},
             **{k: v for k, v in _PAGE_WORDS.items() if page is None or held(v[0])}}
    return json.dumps({k: list(v) for k, v in words.items()}, ensure_ascii=False, separators=(",", ":"))


@_from_entry
def shell_js(words: dict[str, Sequence[str]] | None = None, page: str | None = None) -> str:
    """🧰🌍 The script a world's shell and the chrome of a tool page share: the catalogue (``CHROME_LANGS``, ``CHROME_TEXT``: the
    chrome's words, the words this module writes into a body — given a ``page``, only those it holds — and ``words``, a world's own,
    ``{key: eleven words}``), ``chromeWord``, 🌐 (``addWords``, ``sayIn``, ``sayAround``), the board (``bindBoard`` and its clocks),
    the menus (``bindMenus``) and the one cache a shell keeps (``stored``). ``chrome.js`` is this, ⚙️'s 🎨 and ``bindChrome``; a
    world's script starts with it, so 🌐 reads the same everywhere and a word is written once."""
    for key, row in (words or {}).items():
        if not isinstance(key, str) or len(row) != len(CHROME_LANGS) or not all(isinstance(w, str) and w.strip() for w in row):
            raise ValueError(f"words maps a key to its {len(CHROME_LANGS)} words, in CHROME_LANGS order")
    catalogue = _chrome_catalogue(page)
    if words:
        catalogue = json.dumps({**json.loads(catalogue), **{k: list(v) for k, v in words.items()}}, ensure_ascii=False, separators=(",", ":"))
    return ("const CHROME_LANGS=" + json.dumps([code for code, _ in CHROME_LANGS], separators=(",", ":")) + ",CHROME_TEXT=" + catalogue + ";\n" + r"""// 🌐 One catalogue word in a language ({0} filled in; a word missing there is the English one).
export const chromeWord=(lang,key,...a)=>{const row=CHROME_TEXT[key];return(row[CHROME_LANGS.indexOf(lang)]??row[1]).replace(/\{(\d)\}/g,(_,i)=>a[i])};
// ── The shell: what a world's header and side share with 🧰 the chrome of a tool page (chrome_html) ──
export function minutesUntil(now,at){return Math.ceil(((at-now)%1440+1440)%1440)}
export function boardClock(now,offset){const seconds=((now+offset*60)%86400+86400)%86400,whole=Math.floor(seconds);return{clock:[Math.floor(whole/3600),Math.floor(whole/60)%60,whole%60].map(v=>String(v).padStart(2,"0")).join(":"),minutes:seconds/60}}
export function boardSeconds(chars,cps=8){return Math.max(8,Math.round(chars/cps*10)/10)}
export function gaugeState(now,start,end,cells){const m=n=>((n%1440)+1440)%1440,span=m(end-start)||1440,el=m(now-start);if(el<span)return[Math.floor(el*cells/span),Math.floor(el*100/span),"active"];return m(start-now)<=m(now-end)?[0,0,"before"]:[cells,100,"after"]}
export function gaugeCells(filled,cells,done,todo){return done.repeat(filled)+todo.repeat(cells-filled)}
export function clockLabel(minutes){const h=Math.floor(minutes/60)%24,m=minutes%60;return String(h).padStart(2,"0")+":"+String(m).padStart(2,"0")}
export function zoneOffset(rows,t){let lo=0,hi=rows.length/2-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(rows[2*mid]<=t)lo=mid;else hi=mid-1}return rows[2*lo+1]}
export function utcOffsetLabel(offset){if(offset===0)return"UTC";const a=Math.abs(offset),h=Math.floor(a/60),m=a%60;return"UTC"+(offset>0?"+":"-")+h+(m?":"+String(m).padStart(2,"0"):"")}
// Browser's standard clock adapter follows the same observation fields as yourself.clock_facts.
// The device is the time source on a static website, not the build or server host.
export function clockObservation(date=new Date(),fixedOffset=null){
  const ms=date.getTime();
  if(!Number.isFinite(ms))throw new RangeError("invalid clock instant");
  const offset_minutes=fixedOffset===null?(-Math.round(date.getTimezoneOffset())||0):fixedOffset;
  if(!Number.isInteger(offset_minutes)||Math.abs(offset_minutes)>840)throw new RangeError("invalid clock offset");
  const sign=offset_minutes<0?"-":"+",a=Math.abs(offset_minutes),p=n=>String(n).padStart(2,"0");
  const timezone=fixedOffset===null?(Intl.DateTimeFormat().resolvedOptions().timeZone||null):null;
  return {unix_seconds:ms/1000,observed_at_utc:date.toISOString(),
    local_time:new Date(ms+offset_minutes*60000).toISOString().slice(0,-1)+sign+p(Math.floor(a/60))+":"+p(a%60),
    timezone,offset_minutes};
}
// The info board: its clock (HH:MM:SS, once a second), "in N min", gauges and zone clocks (HH:MM). Returns {tick, clockNow}.
export function bindBoard(board){const hm=t=>{const[h,m]=t.split(":").map(Number);return h*60+m},clockNow=()=>{const sample=clockObservation(new Date(),board.dataset.offset===""?null:Number(board.dataset.offset));return{...sample,...boardClock(sample.unix_seconds,sample.offset_minutes)}},chips=[...board.querySelectorAll("[data-zone-id]")].map(z=>({id:z.dataset.zoneId,rows:JSON.parse(z.dataset.rows),out:z.querySelector("[data-zone-clock]")})),tick=()=>{const clock=clockNow(),t=clock.unix_seconds,zones=new Map(chips.map(z=>{const c=boardClock(t,zoneOffset(z.rows,t));z.out.textContent=c.clock.slice(0,5);return[z.id,c]})),at=m=>(m.dataset.zone?zones.get(m.dataset.zone):clock).minutes,c=board.querySelector("[data-clock]");c.textContent=clock.clock+(board.dataset.offsetLabel!==undefined?" "+utcOffsetLabel(clock.offset_minutes):"");for(const m of board.querySelectorAll("[data-at]")){const left=minutesUntil(at(m),hm(m.dataset.at));const lang=board.closest('[lang]')?.lang;m.textContent=left===0?chromeWord(lang,"now"):chromeWord(lang,"in",left)}for(const g of board.querySelectorAll(".ui-board-gauge")){const cells=Number(g.dataset.cells),[filled,pct]=gaugeState(Math.floor(at(g)),hm(g.dataset.from),hm(g.dataset.to),cells);g.querySelector(".ui-board-cells").textContent=gaugeCells(filled,cells,g.dataset.done,g.dataset.todo);g.querySelector(".ui-board-pct").textContent=pct+"%"}};
const run=board.querySelector(".ui-board-run");if(run)run.style.animationDuration=boardSeconds(Number(board.dataset.chars))+"s";   // also where a strict CSP drops the style attribute
// 📟 a line put in its place (a view says what it is): its pace from its own length, and it starts again at its first word (#627)
if(run&&typeof MutationObserver!=="undefined")new MutationObserver(()=>{const chars=[...run.children].filter(n=>!n.hasAttribute("aria-hidden")).reduce((n,item)=>n+item.textContent.length,0);
 board.dataset.chars=String(chars);run.style.animationDuration=boardSeconds(chars)+"s";for(const a of run.getAnimations?.()??[])a.currentTime=0}).observe(run,{childList:true});
tick();const timer=setInterval(()=>{if(board.isConnected)tick();else clearInterval(timer)},1000);return{tick,clockNow}}
// 🗒️ ⋯ ⭐ ⚙️ and the emoji of your own: shared <details name> groups provide exclusive opening; show ready menus and keep explicit dismissal.
function bindMenus(el){const menus=[...el.querySelectorAll('.ui-world-menu')];for(const m of menus)m.hidden=false;return keep=>{for(const m of menus)if(m!==keep)m.open=false}}
// A small cache in this browser, one key per world or chrome: [load, save(part)], kept by ui.js's keeper (its lines). Nothing else is written.
""" + _js_take("ui.js", "keeper") + r"""const stored=slot=>{const[read,write]=keeper(slot),load=()=>{try{const v=JSON.parse(read());return v&&typeof v==='object'?v:{}}catch{return{}}};return[load,part=>write(JSON.stringify({...load(),...part}))]};
// 🌐 The words in one of eleven languages: aria-labels and tooltips (data-t names a catalogue word, data-labels carries a part's own
// words) and a text in its own languages (data-texts; dir=auto, so Arabic reads right to left in its place). ``mine`` keeps a node of
// another chrome or a world out. Then every other text and label (over several lines too) that is a catalogue word in any language,
// alone or with an emoji or an arrow around it ("🏠 ポートフォリオ", "地図へ →"), or a format by its shape (its {0} {1} kept),
// turns into this language: the words this module wrote into the page's body (a runbook, 🧩 the full list, the
// tabs every guide shares), whenever they were written. Code, a form's typing and translate=no stay as they are.
const WORD=new Map(),FORMS=[],SAID=['aria-label','title','placeholder','alt','data-ui-copied','data-ui-copy-failed','data-ui-msg-loaded','data-ui-msg-stale','data-ui-msg-bad'];
// More words join the catalogue: {key: [eleven words]}, or a site's names {ja: [the ten others]} (the chrome's data-words) under site:.
export function addWords(rows,site=false){for(const[k,r]of Object.entries(rows||{})){const key=site?'site:'+k:k,row=site?[k,...r]:r;CHROME_TEXT[key]=row;
 for(const w of row){const at=[...w.matchAll(/\{(\d)\}/g)].map(m=>+m[1]);if(at.length)FORMS.push([key,at,new RegExp('^'+w.replace(/[.*+?^$()|[\]\\]/g,'\\$&').replace(/\{\d\}/g,'(.+?)')+'$')]);else if(!WORD.has(w))WORD.set(w,key)}}}
addWords({...CHROME_TEXT});
const sayWord=(lang,text)=>{const t=text.trim();if(!t)return null;if(WORD.has(t))return text.replace(t,()=>chromeWord(lang,WORD.get(t)));
 const[,lead,core,trail]=t.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/su);if(core!==t&&WORD.has(core))return text.replace(t,()=>lead+chromeWord(lang,WORD.get(core))+trail);   // "🎞 GIF工房", "地図へ →"
 for(const[key,at,re]of FORMS){const m=t.match(re);if(m){const a=[];at.forEach((n,i)=>{a[n]=m[i+1]});return text.replace(t,()=>chromeWord(lang,key,...a))}}
 if(t.includes(' › ')){const names=t.split(' › '),said=names.map(n=>sayWord(lang,n));if(said.some(w=>w!==null))return text.replace(t,()=>said.map((w,i)=>w??names[i]).join(' › '))}   // "🌍 村 › 🌲 森": a path of names, name by name
 return null};
export const sayIn=(root,lang,mine=()=>true)=>{const pick=m=>m[lang]||m.en||m.ja;for(const n of root.querySelectorAll('[data-t],[data-labels],[data-texts]')){if(!mine(n))continue;
 if(n.dataset.t||n.dataset.labels){let w=n.dataset.labels?pick(JSON.parse(n.dataset.labels)):chromeWord(lang,n.dataset.t);if(n.dataset.labelTarget)w+=(lang==='ja'?'：':': ')+(sayWord(lang,n.dataset.labelTarget)??n.dataset.labelTarget);n.setAttribute('aria-label',w);if(n.hasAttribute('title')||n.matches('button'))n.setAttribute('title',w)}
 if(n.dataset.texts){n.textContent=pick(JSON.parse(n.dataset.texts));n.dir='auto'}}
 const keep=n=>!mine(n)||n.closest('script,style,pre,code,textarea,[contenteditable],[translate=no],[data-texts]');
 if(root.createTreeWalker||root.ownerDocument?.createTreeWalker){const doc=root.createTreeWalker?root:root.ownerDocument,walk=doc.createTreeWalker(root.body??root,4);
  for(let t;(t=walk.nextNode());){const p=t.parentElement;if(!p||keep(p))continue;const w=sayWord(lang,t.nodeValue);if(w!==null&&w!==t.nodeValue)t.nodeValue=w}}
 for(const n of root.querySelectorAll(SAID.map(a=>'['+a+']').join(','))){if(keep(n)||n.dataset.t||n.dataset.labels)continue;for(const a of SAID){const v=n.getAttribute(a);if(v===null)continue;const w=sayWord(lang,v);if(w!==null&&w!==v)n.setAttribute(a,w)}}};
// 🌐 The site's parts around a chrome or a world follow a language: the door's foot says it, a door relabels its pull-down (its
// catalogue words and "(current)" in the language), and a page of its own hears ``ui-lang`` on document ({lang, word(key, …)}).
export function sayAround(lang,mine=()=>true){for(const f of document.querySelectorAll('.ui-door-foot'))if(mine(f))f.lang=lang;
 const words=JSON.stringify(Object.fromEntries(Object.entries(CHROME_TEXT).map(([k,row])=>[row[0],chromeWord(lang,k)])));
 for(const d of document.querySelectorAll('[data-ui-door]'))if(mine(d)){d.dataset.lang=lang;d.dataset.here=chromeWord(lang,'current');d.dataset.words=words;d.dispatchEvent(new CustomEvent('ui-lang'))}
 document.dispatchEvent(new CustomEvent('ui-lang',{detail:{lang,word:(key,...a)=>chromeWord(lang,key,...a)}}))}
""")
