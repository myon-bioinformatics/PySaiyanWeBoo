"""Omakase is presentation for common controls, never a world/door's data identity."""
import re
from html.parser import HTMLParser
from xml.etree import ElementTree
from pswlib import chrome_icons as icons
import pysaiyanweboo as ui
from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib import doors as doorlib   # 🚪 #710: Door-to-Door and the source panel live in pswlib/doors.py
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py


def test_pinned_inline_shapes_are_inert_and_keep_glyph_identity():
    for glyph, name in icons._MARKS.items():
        original = ElementTree.fromstring(icons._SVG[name])
        assert original.attrib["viewBox"] == "0 0 24 24"
        assert original.attrib["width"] == original.attrib["height"] == "24"
        assert original.attrib["aria-hidden"] == "true"
        assert all(n.tag.rsplit("}", 1)[-1] in {"svg", "path", "rect", "circle", "line", "ellipse", "polyline", "polygon", "g"} for n in original.iter())
        assert all(not key.startswith("on") and "href" not in key and "url(" not in val for n in original.iter() for key, val in n.attrib.items())
        rendered = icons.icon_html(glyph)
        assert f'data-ui-chrome-icon="{name}"' in rendered and f'<span hidden aria-hidden="true">{glyph}</span>' in rendered
    assert icons.icon_html("⚙️") == icons.icon_html("⚙").replace(">⚙</span>", ">⚙️</span>")
    assert icons.icon_html("🐉") == "🐉"
    assert icons.icon_html("🎲") == "🎲"
    assert "Copyright (c) 2026 UV Foundry LLC" in icons.license_html()


def test_icon_scope_names_and_original_door_options():
    class Probe(HTMLParser):
        def __init__(self, text):
            super().__init__()
            self.icons = []
            self.feed(text)
        def handle_starttag(self, tag, attrs):
            attr = dict(attrs)
            if tag == "svg" and "data-ui-chrome-icon" in attr:
                self.icons.append(attr["data-ui-chrome-icon"])
    spec = {"home": "/", "tools": {
        "🔗": {"label": "Links", "links": [{"label": "Reference", "href": "https://example.com/"}]},
        "📚": {"label": "Library", "slot": "side", "href": "#library"},
        "🎲": {"label": "Toy", "slot": "side", "href": "#toy"},
    }}
    default = chromelib.chrome_html(spec)
    assert Probe(default).icons == [] and ">🔗</summary>" in default
    assert default == chromelib.chrome_html(spec, svg_icons=False)
    chrome = chromelib.chrome_html(spec, svg_icons=True)
    assert Probe(chrome).icons.count("link") == 1
    assert Probe(chrome).icons.count("home") == 1
    assert Probe(chrome).icons.count("book-open") == 1
    assert 'href="#library" aria-label="Library" title="Library"' in chrome
    assert 'href="#toy" aria-label="Toy" title="Toy">🎲</a>' in chrome
    assert '<span hidden aria-hidden="true">🔗</span>' in chrome
    assert 'Copyright (c) 2026 UV Foundry LLC' in chrome
    door = {"schema": doorlib.DOOR_SCHEMA, "k": 0, "pages": [
        {"emoji": "🏠", "label": "Tools", "href": "/"},
        {"emoji": "🐉", "label": "World", "href": "/#world"},
    ]}
    links = [{"emoji": "🔗", "label": "Link", "href": "https://example.com/"}]
    default_foot = doorlib.door_html(door, foot=True, links=links)
    assert Probe(default_foot).icons == [] and ">🔗</a>" in default_foot
    assert default_foot == doorlib.door_html(door, foot=True, links=links, svg_icons=False)
    foot = doorlib.door_html(door, foot=True, links=links, svg_icons=True)
    assert Probe(foot).icons == ["menu", "link"]
    assert Probe(doorlib.door_html(door)).icons == []
    assert '<option value="/#world">🐉 World</option>' in foot
    assert 'Copyright (c) 2026 UV Foundry LLC' in foot
    assert '<span hidden aria-hidden="true">🔗</span>' in foot


# 📌 Expected emoji → icon-name pairs, written out here rather than read from icons._MARKS, so a changed mapping fails.
PINNED_MARKS = {
    "🔗": "link", "🏠": "home", "⭐": "star", "🔘": "toggle-left", "⚙": "settings",
    "🗒": "sticky-note", "═": "menu-two", "📂": "folder-open", "💾": "save", "📋": "clipboard", "🚪": "log-out",
    "❓": "help-circle", "💡": "lightbulb", "⋯": "more", "⋮": "more-vertical", "💬": "message", "📚": "book-open",
    "🔔": "bell", "🔊": "volume", "🔍": "search", "📌": "pin", "📷": "camera", "🖼": "image",
    "🎨": "palette", "⬇": "download", "⬆": "upload", "📝": "edit", "🌐": "globe",
    "≡": "menu", "📍": "map-pin", "ℹ": "info-circle",
}
NOTICE = "Copyright (c) 2026 UV Foundry LLC"
LINK = {"emoji": "🔗", "label": "Link", "href": "https://example.com/"}
CARD = {"emoji": "⭐", "label": "About", "text": "Hello", "links": [{"label": "🐙 GitHub", "href": "https://github.com/me"}]}
DOOR = {"schema": doorlib.DOOR_SCHEMA, "k": 0, "pages": [{"emoji": "🏠", "label": "Home", "href": "/"},
                                                    {"emoji": "🐉", "label": "World", "href": "/#world"}]}


def _names(text):
    return re.findall(r'data-ui-chrome-icon="([^"]+)"', text)


def _summary(text, kind):
    """The <summary> opening tag and its content of the chrome menu of ``kind``."""
    start = text.index("<summary", text.index(f'data-menu="{kind}"'))
    return text[start:text.index("</summary>", start)]


def test_emoji_to_icon_names_are_pinned_literals():
    assert dict(icons._MARKS) == PINNED_MARKS
    for glyph, name in PINNED_MARKS.items():
        rendered = icons.icon_html(glyph)
        assert rendered.startswith(f'<svg class="ui-chrome-icon" data-ui-chrome-icon="{name}" ')
        assert rendered.endswith(f'<span hidden aria-hidden="true">{glyph}</span>')
    settings = icons.icon_html("⚙️")
    assert settings.startswith('<svg class="ui-chrome-icon" data-ui-chrome-icon="settings" ')
    assert settings.endswith('<span hidden aria-hidden="true">⚙️</span>')
    for unknown in ("🐉", "🎲", "🐦", "☆", "📦"):
        assert icons.icon_html(unknown) == unknown


def test_chrome_settings_and_every_common_menu_use_pinned_names():
    chrome = chromelib.chrome_html({"home": "/"}, svg_icons=True)
    assert 'data-ui-chrome-icon="settings" ' in _summary(chrome, "settings")
    assert '<span hidden aria-hidden="true">⚙️</span>' in _summary(chrome, "settings")
    for kind, name in (("favorites", "star"), ("switches", "toggle-left"), ("spots", "menu-two"), ("open", "folder-open"),
                       ("save", "save"), ("clip", "clipboard"), ("help", "help-circle"), ("hint", "lightbulb"), ("more", "more-vertical")):
        assert f'data-ui-chrome-icon="{name}" ' in _summary(chrome, kind), kind
    assert _names(chrome).count("home") == 1
    assert 'M11 5' in _summary(chrome, "more") and 'M11 12' in _summary(chrome, "more") and 'M11 19' in _summary(chrome, "more")
    assert 'M3.75 5.75h16.5' in _summary(chrome, "spots") and 'M3.75 18.25h16.5' in _summary(chrome, "spots")
    door = chromelib.chrome_html({"doors": [{"label": "Source", "href": "https://example.com/"}]}, svg_icons=True)
    assert 'data-ui-chrome-icon="log-out" ' in _summary(door, "door")


def test_header_custom_tools_and_chat_menu_get_svg():
    spec = {"home": "/", "tools": {
        "📚": {"label": "Library", "slot": "side", "href": "#library"},
        "🔔": {"label": "Alerts", "body": "none"},
        "💬": {"label": "Chat", "chat": {}},
        "🔍": {"label": "Find", "slot": "side", "links": [{"label": "Search", "href": "#find"}]},
    }}
    plain = chromelib.chrome_html(spec)
    chrome = chromelib.chrome_html(spec, svg_icons=True)
    assert 'href="#library" aria-label="Library" title="Library"><svg class="ui-chrome-icon" data-ui-chrome-icon="book-open" ' in chrome
    assert 'data-ui-chrome-icon="bell" ' in _summary(chrome, "tool") and "Alerts" in _summary(chrome, "tool")
    assert 'data-ui-chrome-icon="message" ' in _summary(chrome, "chat")
    assert '<span hidden aria-hidden="true">💬</span>' in _summary(chrome, "chat")
    assert _names(chrome).count("search") == 1
    assert _names(plain) == [] and ">💬</summary>" in plain and ">🔔</summary>" in plain


def test_speaker_uses_the_existing_icon_mode_and_preserves_native_reading():
    spec = {"home": "/", "tools": {"🔊": {"label": "読み上げ", "label_en": "Read aloud", "read": "./voice.mjs"}}}
    plain = chromelib.chrome_html(spec)
    drawn = chromelib.chrome_html(spec, svg_icons=True)
    for markup in (plain, drawn):
        button = markup[markup.rindex("<button", 0, markup.index("data-ui-read-start")):markup.index("</button>", markup.index("data-ui-read-start"))]
        assert 'data-ui-read-start aria-pressed="false"' in button
        assert 'aria-label="読み上げ"' in button and 'aria-describedby="tools-read-status"' in button
    assert '>🔊</button>' in plain
    assert 'data-ui-chrome-icon="volume"' in drawn and '<span hidden aria-hidden="true">🔊</span>' in drawn
    assert drawn.count('data-ui-read-start') == plain.count('data-ui-read-start') == 1
    assert drawn.count('data-ui-read-voice') == plain.count('data-ui-read-voice')


def test_footer_card_button_and_doorless_footer_notice():
    foot = doorlib.door_html(None, foot=True, links=[CARD, LINK], svg_icons=True)
    button = foot[foot.index('<button type="button" class="ui-door-card-open"'):]
    button = button[:button.index("</button>")]
    assert 'data-ui-chrome-icon="star" ' in button and '<span hidden aria-hidden="true">⭐</span>' in button
    assert _names(foot) == ["star", "link"]
    # 🚪 no pull-down: the notice is emitted by the foot itself, once, only when an SVG was placed
    assert foot.startswith('<footer class="ui-door-foot"><!-- Omakase Icons 1.0.0;') and foot.count(NOTICE) == 1
    unknown = doorlib.door_html(None, foot=True, links=[{"emoji": "🐦", "label": "Bird", "href": "https://x.example/"}], svg_icons=True)
    assert NOTICE not in unknown and _names(unknown) == [] and ">🐦</a>" in unknown
    assert unknown == doorlib.door_html(None, foot=True, links=[{"emoji": "🐦", "label": "Bird", "href": "https://x.example/"}])
    plain = doorlib.door_html(None, foot=True, links=[CARD, LINK])
    assert NOTICE not in plain and ">⭐</button>" in plain
    # with a pull-down the compact door carries the notice, still once
    with_door = doorlib.door_html(DOOR, foot=True, links=[CARD, LINK], svg_icons=True)
    assert with_door.count(NOTICE) == 1 and _names(with_door) == ["menu", "star", "link"]


def test_add_site_chrome_passes_svg_icons_to_chrome_and_door():
    page = pagelib.render_document("<h1>x</h1>", title="t")
    links = [{"label": "🏠 Home", "href": "/"}]
    site = {"door": DOOR["pages"], "foot": [CARD, LINK]}

    def parts(html):
        chrome_at, foot_at = html.index('<div class="ui-chrome'), html.index('<footer class="ui-door-foot"')
        return html[chrome_at:foot_at], html[foot_at:]

    plain = chromelib.add_site_chrome(page, links, site=site)
    assert plain == chromelib.add_site_chrome(page, links, site=site, svg_icons=False)
    assert _names(plain) == []
    chrome, foot = parts(chromelib.add_site_chrome(page, links, site=site, svg_icons=True))
    assert {"settings", "star", "home", "menu-two"} <= set(_names(chrome))
    assert 'data-ui-chrome-icon="settings" ' in _summary(chrome, "settings")
    assert _names(foot) == ["menu", "star", "link"]
    assert foot.count(NOTICE) == 1 and chrome.count(NOTICE) == 1
    # a site without a door: the foot has no pull-down, and still gets its SVG and notice
    chrome, foot = parts(chromelib.add_site_chrome(page, links, site={"foot": [CARD, LINK]}, svg_icons=True))
    assert "settings" in _names(chrome)
    assert _names(foot) == ["star", "link"] and foot.count(NOTICE) == 1


def test_bare_file_without_pswlib_keeps_emoji_when_svg_requested():
    """Single-file mode: pysaiyanweboo.py alone, pswlib.chrome_icons not importable, keeps the original emoji bytes."""
    import sys

    class Missing:
        def find_spec(self, name, path=None, target=None):
            if name == "pswlib.chrome_icons" or name.startswith("pswlib.chrome_icons."):
                raise ModuleNotFoundError(f"No module named {name!r}", name=name)
            return None

    calls = [
        lambda: chromelib.chrome_html({"home": "/", "tools": {"💬": {"label": "Chat", "chat": {}}}}, svg_icons=True),
        lambda: doorlib.door_html(DOOR, foot=True, links=[CARD, LINK], svg_icons=True),
        lambda: doorlib.door_html(None, foot=True, links=[CARD, LINK], svg_icons=True),
        lambda: doorlib.door_html(DOOR, compact=True, svg_icons=True),
    ]
    expected = [call() for call in calls]
    assert all(_names(text) for text in expected)
    saved = sys.modules.pop("pswlib.chrome_icons", None)
    finder = Missing()
    sys.meta_path.insert(0, finder)
    try:
        bare = [call() for call in calls]
        assert "pswlib.chrome_icons" not in sys.modules
    finally:
        sys.meta_path.remove(finder)
        if saved is not None:
            sys.modules["pswlib.chrome_icons"] = saved
    for text, svg in zip(bare, expected):
        assert _names(text) == [] and NOTICE not in text
    assert bare[0] == chromelib.chrome_html({"home": "/", "tools": {"💬": {"label": "Chat", "chat": {}}}})
    assert bare[1] == doorlib.door_html(DOOR, foot=True, links=[CARD, LINK])
    assert bare[2] == doorlib.door_html(None, foot=True, links=[CARD, LINK])
    assert bare[3] == doorlib.door_html(DOOR, compact=True)
    assert "data-ui-chrome-icon" in chromelib.chrome_html({"home": "/"}, svg_icons=True)


def test_single_file_copy_keeps_emoji_when_svg_requested(tmp_path):
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    shutil.copyfile(Path(ui.__file__).resolve(), tmp_path / "pysaiyanweboo.py")
    # 📦 an installed distribution puts pswlib on sys.path even beside a lone pysaiyanweboo.py, so the child hides chrome_icons itself
    code = ("import sys\n"
            "class Missing:\n"
            "    def find_spec(self, name, path=None, target=None):\n"
            "        if name == 'pswlib.chrome_icons':\n"
            "            raise ModuleNotFoundError(name)\n"
            "sys.meta_path.insert(0, Missing())\n"
            "import pysaiyanweboo as ui\n"
            "from pswlib import doors as doorlib\n"
            "from pswlib import chrome as chromelib\n"   # 🚪 #710: the door lives in pswlib/doors.py, which an installed distribution finds
            "assert ui.__file__.startswith(" + repr(str(tmp_path)) + "), ui.__file__\n"
            "links = [{'emoji': '🔗', 'label': 'Link', 'href': 'https://example.com/'}]\n"
            "assert chromelib.chrome_html({'home': '/'}, svg_icons=True) == chromelib.chrome_html({'home': '/'})\n"
            "assert doorlib.door_html(None, foot=True, links=links, svg_icons=True) == doorlib.door_html(None, foot=True, links=links)\n"
            "assert 'data-ui-chrome-icon' not in chromelib.chrome_html({'home': '/'}, svg_icons=True)\n")
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


def test_favorite_labels_keep_the_place_name_when_language_changes(tmp_path):
    """The same compact ☆ has a target, including quotes and copied labels."""
    import json
    import shutil
    import subprocess
    from pswlib import sources

    labels = ["青空の広場", '図 & "計算"']
    markup = chromelib.chrome_html({"home": "/", "places": [
        {"label": label, "href": "#" + str(i)} for i, label in enumerate(labels)]})
    class Probe(HTMLParser):
        def __init__(self):
            super().__init__()
            self.attrs = []
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "button" and a.get("class") == "ui-world-star":
                self.attrs.append(a)
    probe = Probe()
    probe.feed(markup)
    assert [a["aria-label"] for a in probe.attrs] == ["お気に入り：" + label for label in labels]
    assert [a["data-label-target"] for a in probe.attrs] == labels
    assert all(a["aria-pressed"] == "false" and a["data-t"] == "star" for a in probe.attrs)
    module = sources.js_source("chrome.js")
    assert module.startswith(chromelib.shell_js()) and module.count("export const sayIn=") == 1

    # The shared locale renderer receives the same target on every language change.
    if shutil.which("node") is None:
        return
    (tmp_path / "chrome.mjs").write_text(module, encoding="utf-8")
    script = """
import assert from 'node:assert/strict';
import {sayIn, chromeWord} from './chrome.mjs';
const forms=['feat-public','feat-options','feat-all'];
const labels = [...LABELS, ...forms.map(k=>chromeWord('ja',k,'tiny',2))];
const nodes=labels.map(label=>({dataset:{t:'star',labelTarget:label}, attrs:{'aria-pressed':'false'}, setAttribute(k,v){this.attrs[k]=v},hasAttribute(k){return k in this.attrs},matches(s){return s==='button'}}));
const root={querySelectorAll:s=>s==='[data-t],[data-labels],[data-texts]'?nodes:[]};
for(const lang of ['ja','en','fr','es','pt','ar','zh','ru','id','de','sw','ja']){
 sayIn(root,lang);
 for(let n=0;n<nodes.length;n++){
  const target=n>=2?chromeWord(lang,forms[n-2],'tiny',2):labels[n];
  const expected=chromeWord(lang,'star')+(lang==='ja'?'：':': ')+target;
  assert.equal(nodes[n].attrs['aria-label'],expected);
  assert.equal(nodes[n].attrs.title,expected);
  assert.equal(nodes[n].attrs['aria-pressed'],'false');
 }
 assert.notEqual(nodes[0].attrs['aria-label'],nodes[1].attrs['aria-label']);
}
"""
    (tmp_path / "test.mjs").write_text(script.replace("LABELS", json.dumps(labels, ensure_ascii=False)), encoding="utf-8")
    subprocess.run(["node", "test.mjs"], cwd=tmp_path, check=True)


def test_site_favicon_replaces_only_the_home_mark():
    home = [{"label": "Home", "href": "/"}, {"label": "Tools", "href": "/tools/"}]
    for svg in (False, True):
        for destination in ("/", home):
            spec = {"home": destination, "tools": {"🔗": {"label": "Link", "href": "#link"}}}
            original = chromelib.chrome_html(spec, svg_icons=svg)
            for favicon in ("./favicon.png", "../assets/favicon.png", "/favicon.svg"):
                image = f'<img class="ui-world-favicon" src="{favicon}" width="24" height="24" alt="">'
                new = chromelib.chrome_html({**spec, "favicon": favicon}, svg_icons=svg)
                old_mark = icons.icon_html("🏠") if svg else "🏠"
                assert new.count(image) == 1
                assert new.replace(image, old_mark, 1) == original
                assert 'aria-label="' in new[:new.index(image)]
            assert "ui-world-favicon" not in chromelib.chrome_html({"favicon": "./favicon.png"})

    page = pagelib.render_document("<h1>x</h1>", title="t")
    links = [{"label": "🏠 Home", "href": "/"}]
    site = chromelib.add_site_chrome(page, links, site={"favicon": "../favicon.png"})
    assert 'src="../favicon.png" width="24" height="24" alt=""' in site


def test_site_favicon_rejects_external_and_unsafe_paths():
    for value in ("https://example.com/favicon.ico", "//example.com/favicon.ico",
                  "data:image/png;base64,xxx", "javascript:alert(1)", "/\\example.com/x",
                  "./", "../", "/", "#fragment", "./icon.png?remote=1", "./icon.png#x",
                  "./x y.png", './x" onerror="x', None, 7, "/"+("x"*200)):
        try:
            chromelib.chrome_html({"home": "/", "favicon": value})
        except ValueError as exc:
            assert "favicon" in str(exc)
        else:
            raise AssertionError(value)


def test_chrome_taken_is_the_public_reserved_emoji_list():
    """🧰 CHROME_TAKEN is canonical for consumers: every reserved emoji is refused as a page tool, others pass."""
    assert chromelib.CHROME_TAKEN == ('🏠', '⭐', '🎒', '⚙', '🌐', '═', '❓', '💡', '⋮', '≡', '🚪', '🖼', '📷', '🧹')
    assert not hasattr(chromelib, "_CHROME_TAKEN")
    for emoji in chromelib.CHROME_TAKEN:
        try:
            chromelib.chrome_validate({"tools": {emoji: {"body": "x"}}})
        except ValueError as error:
            assert "already used by the page itself" in str(error)
        else:
            raise AssertionError(f"{emoji} must stay reserved")
    assert chromelib.chrome_validate({"tools": {"🍎": {"body": "x"}}})["tools"]["🍎"]["body"] == "x"


def test_declared_rows_carry_disabled_into_the_more_menu_and_sync_live():
    """⋮ A studio's own items appear as-is: a declared row may start disabled, and the page keeps that state
    live with ``ui-chrome-row-state``; the history rows say why they cannot run (unsupported, or no history)."""
    from pswlib.sources import js_source
    rows = {"screen": [{"label": "↩ 1つ戻す", "key": "undo-1"},
                       {"label": "↪ 1つ進む", "key": "redo-1", "disabled": True}]}
    declared = chromelib.chrome_rows_of(chromelib.chrome_rows_script(rows))
    assert declared["screen"][1]["disabled"] is True and "disabled" not in declared["screen"][0]
    html = chromelib.chrome_html(rows)
    assert 'data-menu="more"' in html
    assert '<button type="button" data-chrome-action="redo-1" disabled>' in html
    assert '<button type="button" data-chrome-action="undo-1">' in html
    assert 'data-chrome-history-note' in html and "この工房では履歴操作を使えません" in html
    js = js_source("chrome.js")
    assert "ui-chrome-row-state" in js and "history-unsupported" in js and "history-empty" in js
    for bad in ({"screen": [{"label": "x", "key": "undo-1", "disabled": 1}]},
                {"screen": [{"label": "x", "href": "/", "disabled": True}]}):
        try:
            chromelib.chrome_validate(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)

def test_view_status_words_share_one_canonical_shell():
    from pswlib.assets import asset_text, asset_words
    from pswlib.sources import js_source
    raw = asset_text("chrome.js")
    js = js_source("chrome.js")
    assert raw.startswith("/* __PSWB_ROUND_FACE_MODEL__ */")
    assert "const CHROME_LANGS=" not in raw
    assert js.startswith(chromelib.shell_js()) and js.count("const CHROME_LANGS=") == 1
    words = asset_words("chrome")
    for key, french in (("view-loading", "Chargement"), ("view-not-found", "La vue demandée est introuvable."),
                        ("view-list", "Liste des vues"), ("view-first", "Première vue")):
        assert len(words[key]) == len(chromelib.CHROME_LANGS) == 11 and words[key][2] == french

def test_site_chrome_startup_is_once_scoped_and_csp_safe():
    from pswlib.shared import classic_script, module_csp_hash
    page = pagelib.render_document(title="Guide", trusted_html='<main><h1>Guide</h1></main>')
    page = page.replace("</head>", '<meta http-equiv="Content-Security-Policy" content="script-src \'self\'; style-src \'self\'"></head>', 1)
    links = [{"label": "🏠 Home", "href": "/index.html"}]
    built = chromelib.add_site_chrome(page, links, site={"face_preference": "startup-test", "favicon": "./favicon.svg"}, svg_icons=True)
    tag = classic_script(chromelib.CHROME_STARTUP_JS)
    assert built.count(tag) == 1 and built.index(tag) < built.index("</head>") < built.index("<body")
    assert module_csp_hash(chromelib.CHROME_STARTUP_JS) in built.partition("</head>")[0]
    assert 'data-ui-chrome-startup' in built and '<div data-ui-chrome-placeholder translate="no"><a aria-label="🏠">' in built
    assert '<progress aria-label="⏳"></progress>' in built
    assert "localStorage" not in chromelib.CHROME_STARTUP_JS and "sessionStorage" not in chromelib.CHROME_STARTUP_JS
    assert built.count('href="/index.html"') == 1
    assert chromelib.add_site_chrome(built, links, site={"face_preference": "startup-test", "favicon": "./favicon.svg"}, svg_icons=True) == built
    assert 'data-ui-chrome-placeholder' not in chromelib.chrome_html({"home": "/index.html"})
    assert '<div data-ui-chrome-placeholder translate="no"><progress' in chromelib.chrome_html(startup=True)
