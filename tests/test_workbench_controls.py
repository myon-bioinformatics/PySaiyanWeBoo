"""Shared renderer contracts for the workbench layout, controls, and distributed assets."""
import re
from pathlib import Path

import pysaiyanweboo as ui
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import workbench as wb
from support import blueprobe, pytest
from pswlib import pixel_grid   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py
from pswlib import chat as chatlib   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py


ASSETS = wb.workbench_pages({}, ([], {"grids": {}}))
SCRIPT = (Path(__file__).resolve().parents[1] / "workbench/studio.js").read_text(encoding="utf-8")


def test_studio_stylesheets_match_the_generator():
    assets = ASSETS
    text = (Path(__file__).resolve().parents[1] / 'workbench/style.css').read_text(encoding='utf-8')
    slides_html = assets['index.html'].decode()
    assert set(assets) == {'index.html'}             # 📽️ one page: the tools page beside the editor is retired
    assert '/* css/components.css */' in text and 'body[data-ui-theme="green"]{' in text  # PySaiyanWeBoo's theme
    assert '.ui-elements button,' in text and 'cdn.' not in text
    assert ':where([data-page~="slides"])' in text    # 📽️ the one editor's layout is scoped, with zero added specificity
    assert 'data-page~="tools"' not in text and 'data-page="slides"' in slides_html
    assert sourceslib.css_source('studio-pages.css').strip('\n') in text  # the pages' layout is PySaiyanWeBoo's (first written here)
    assert '#bdf06c' not in text and '#126fef' not in text


def test_studio_pages_opt_into_the_components_and_palette():
    assert not hasattr(ui, 'WORKBENCH_TOOLS_HTML')
    editor = ASSETS['index.html'].decode('utf-8')               # 📽️ the one editor, at the root
    assert '<body class="ui-elements" data-ui-theme="green" data-page="slides"' in editor
    assert 'href="style.css"' in editor and 'slides.css' not in editor and '<title>Ironmate</title>' in editor


def test_the_editor_carries_no_header_and_declares_its_rows():
    """🧰 The portfolio frames the editor under its one header, so it carries no header of its own: it declares its rows for that
    header (studio_rows, written by PySaiyanWeBoo's chrome_rows_script and read back by its chrome_rows_of: 💻 ⇄ 📱), which hides the
    page's own 💻 at the end of its file row. There is no other studio to link to (ONE-EDITOR #301)."""
    html = ASSETS['index.html'].decode('utf-8')
    assert '<header' not in html and 'data-ui-chrome' not in html and html.count('id="ui-chrome-rows"') == 1
    declared = chromelib.chrome_rows_of(html)
    assert {k: v for k, v in declared.items() if v or k == "page_formats"} == wb.workbench_rows() and [r['key'] for r in wb.workbench_rows()['screen']] == ['labels']
    assert all(f'id="{i[1:]}"' in html for i in declared['replaces'].split(','))   # what the host hides is there
    assert html.count('id="labels-switch" data-ui-labels-switch') == 1 and 'PySaiyanWeBoo.bindLabels()' in SCRIPT
    file_row = re.search(r'data-ui-group="file">(.*?)</div>', html, re.S)[1]
    assert 'href=' not in file_row and 'image-studio' not in html and 'slide-studio' not in html
    assert not hasattr(ui, 'STUDIO_HTML') and 'STUDIO_ACTS' not in SCRIPT
    assert 'IronmateStudio' not in SCRIPT and 'shelf' not in html and 'from-image-studio' not in SCRIPT


def test_one_studio_toolbar_table_gives_each_act_one_face_and_one_meaning():
    """🧰 studio_toolbar() is the editor's toolbar from one table: no face stands for two acts, every word is short enough to replace its
    face, and the rows are make / ↩️ / change / order / pages / file / detail, at most 6 a row (a phone's 390 px). It has every layer act
    Image Studio had (ONE-EDITOR, #301)."""
    faces = {}
    groups, _inside, _after = wb.workbench_toolbar()
    assert [g for g, _ in groups] == ['create', 'adjust', 'update', 'order', 'pages', 'file', 'detail']
    assert all(len(row) <= 6 for _g, row in groups), [(g, len(row)) for g, row in groups]
    for _g, row in groups:
        for c in row:
            assert faces.setdefault(c['face'], c['act']) == c['act'], (c['face'], c['act'], faces[c['face']])
            assert 0 < len(c['word']) <= 12 and c['close'] == (c['act'] in ('import', 'export')), c
    acts = {c['act'] for _g, row in groups for c in row}
    assert {'forward', 'backward', 'front', 'back', 'duplicate', 'slide-copy', 'undo-2', 'undo', 'redo', 'redo-2', 'hold', 'restore', 'delete'} <= acts
    assert not hasattr(ui, 'PHONE_TOOLS') and not hasattr(ui, 'phone_toolbar') and not hasattr(ui, 'image_toolbar')
    imports = [k['face'] for _g, row in groups for c in row if c['act'] == 'import' for k in c['candidates']]
    assert imports == ['画像', 'カメラ', 'クリップボード', 'Markdown', 'TOON']


def test_slide_tabs_project_one_deck_and_keep_native_page_controls():
    html = ASSETS["index.html"].decode()
    assert html.index('id="slides-tabs"') < html.index('id="slides-stage"')
    for ident in ("slides-tabs", "slides-tab-add", "slides-tab-list", "slides-pages"):
        assert html.count(f'id="{ident}"') == 1
    assert 'aria-expanded="false" aria-controls="slides-pages"' in html
    assert 'data-ui-pager-wrap' in html
    assert 'data-act="slide-up"' in html and 'data-act="slide-down"' in html
    assert 'D.edit(result.deck, direction, result.active)' in SCRIPT
    assert 'function movePage(from, to)' in SCRIPT and 'function selectPage(index)' in SCRIPT


def test_toolbar_and_side_faces_draw_on_common_fonts():
    """🔣 A face is an emoji (above U+1F000, one with VS16, or one shown as emoji by default) or plain text (ASCII and its space, kana, kanji):
    math and geometric signs (⧉ ⊞ ▭ ◯ △ ↻ ↺ ⏹ ☰ ✕) draw as tofu where no font has them (portfolio #620, #627). A 😊 or (^^)
    candidate is text the act inserts, not a face, so its own characters are not checked."""
    import unicodedata
    as_emoji = set('⌚⌛⏩⏪⏫⏬⏰⏳◽◾☔☕♿⚓⚡⚪⚫⚽⚾⛄⛅⛎⛔⛪⛲⛳⛵⛺⛽✅✊✋✨❌❎❓❔❕❗➕➖➗➰➿⬛⬜⭐⭕')

    def draws(face):
        return face and all(" " <= c < "\x7f" or ord(c) >= 0x1F000 or c in "\ufe0f\u200d" or c in as_emoji or face[i + 1:i + 2] == "\ufe0f"
                            or unicodedata.name(c, "").startswith(("CJK", "HIRAGANA", "KATAKANA")) for i, c in enumerate(face))

    groups, _inside, _after = wb.workbench_toolbar()
    faces = [c['face'] for _g, row in groups for c in row] + [
        k['face'] for _g, row in groups for c in row if c['act'] not in ('emoji', 'kaomoji') for k in c['candidates']]
    assert [face for face in faces if not draws(face)] == []
    spots = re.search(r'data-menu="spots"[^>]*><summary [^>]*>([^<]*)<', chromelib.chrome_html({"id": "faces"}))[1]
    assert spots == "═"
    # 🧰 every face of the shared chrome (its menus, buttons and the chat's 📤), the board on: ☆ ★ ⋯ are JIS symbols Japanese fonts carry
    chrome = chromelib.chrome_html({"id": "faces", "board": {"title": "T", "items": [{"text": "a"}]}}) + chatlib.chat_html()
    chrome_faces = {face.strip() for face in re.findall(r'<(?:summary|button)\b[^>]*>([^<]+)</(?:summary|button)>', chrome)} - {"☆", "★", "⋮", "═"}
    assert sorted(face for face in chrome_faces if not draws(face)) == [], chrome_faces
    assert not set('⧉⊞▭◯△↻↺☰✕') & set(ASSETS['index.html'].decode('utf-8') + SCRIPT)


def test_slides_page_is_emoji_only_and_every_control_is_bound():
    """📽️ the one editor (index.html, phone-first): the slide is pinned on top (PySaiyanWeBoo's 🖼️ stage); each control shows only its emoji (the words are
    aria-label/title), PySaiyanWeBoo's 🧭 pager turns pages, and the one browser script handles every data-act."""
    assets = ASSETS
    html = assets['index.html'].decode('utf-8')
    assert 'id="workbench-presets"' in html
    assert 'data-page="slides"' in html and "connect-src 'none'" in html
    assert '"style.css"' in html and '"studio.js"' in html and 'src="/' not in html and 'href="/' not in html
    # 🚪 one entrance: the old addresses (Image Studio, the phone page, the PC studio, the slides/ copy) are gone (ONE-EDITOR P7b)
    assert not {'slides/index.html', 'slides/phone/index.html', 'slides/pc/index.html'} & set(assets)
    assert 'data-act="studio"' not in html and 'data-act="image-studio"' not in html
    assert 'data-mode="slides"' not in SCRIPT and 'studio slides' not in SCRIPT + wb.workbench_slides_html(wb.workbench_parts())   # no PC slide code left

    tree = blueprobe.HtmlTree(html)
    controls = dict.fromkeys(node for name in ('data-act', 'data-ui-pager-go', 'data-ui-pager-to')
                             for node in tree.css(f'[{name}]'))
    items = [{'tag': node.tag, **node.attributes, 'face': node.text().strip()} for node in controls]
    acts = [i['data-act'] for i in items if 'data-act' in i]
    groups, _inside, after = wb.workbench_toolbar()
    assert acts == [c['act'] for _group, row in groups for c in row]
    # 💻 ⇄ 📱 every control has a short word for the words view (PySaiyanWeBoo's bindLabels); rows are CRUD-like groups
    short = {i['data-act']: i.get('data-ui-word') for i in items if 'data-act' in i}
    assert short == {c['act']: c['word'] for _group, row in groups for c in row} and all(short.values()), short
    assert all(len(word) <= 12 for word in short.values()), short                                # short: it replaces a face
    assert re.findall(r'class="ui-toolbar-row" data-ui-group="(\w+)"', html) == ['create', 'adjust', 'update', 'order', 'pages', 'file', 'detail']
    # 🧰 the toolbar is PySaiyanWeBoo's (toolbar_html from studio_toolbar()), and bindToolbar runs it
    parts = wb.workbench_parts()['slides-toolbar']
    assert parts in html and 'id="slides-toolbar"' in parts and 'id="slides-candidates"' in parts and set(after) == {'order', 'pages', 'detail'}
    assert 'PySaiyanWeBoo.bindToolbar($("slides-toolbar"), press)' in SCRIPT and 'function offer(' not in SCRIPT
    assert 'act: (name, value) => press(name, value)' in SCRIPT   # 🧰 the page's hook (a host, Node, 👾's ➕)
    assert html.count('id="labels-switch" data-ui-labels-switch') == 1 and html.index('id="labels-switch"') > html.index('data-ui-group="file"')
    assert "PySaiyanWeBoo.bindLabels();" in SCRIPT
    words = re.compile(r'[\u3040-\u30ff\u4e00-\u9fffA-Za-z0-9]')
    for item in items:
        assert item['face'] and not words.search(item['face']), item  # 🙅 no words on the face
        assert item['aria-label'] and item['title'] == item['aria-label'], item
    assert [(i['data-ui-pager-go'], i['face']) for i in items if 'data-ui-pager-go' in i] == [
        ('first', '⬆️'), ('first', '⏮️'), ('prev', '⬅️'), ('next', '➡️'), ('last', '⏭️'), ('last', '⬇️')]   # every shape is in the markup
    assert wb.workbench_parts()['pager'] in html and 'data-ui-pager="arrows"' in html and 'data-ui-pager-keys' in html   # ⬅️ 1/N ➡️ first, ← → too
    assert wb.workbench_parts()['stage'].split('{slide}')[0] + '<div id="slides-svg" class="slides-svg" data-ui-fill>' in html
    assert ' style="' not in html                                                                 # the CSP allows no inline style
    region = SCRIPT[SCRIPT.index('/* ⬇️ pysaiyanweboo'):SCRIPT.index('/* ⬆️ pysaiyanweboo */')]
    declared = re.findall(r'^(?:async )?function (\w+)\(', region, re.M)
    assert declared and len(declared) == len(set(declared)), sorted(n for n in declared if declared.count(n) > 1)   # each PSWB file once
    assert "globalThis.PySaiyanWeBoo = { pagerSet, pagerIndex, bindLabels, bindToolbar, bindArtifactTabs, bindOperationBar }" in SCRIPT and not re.search(r"^\s*(import|export) ", SCRIPT, re.M)  # a classic script
    script = SCRIPT[SCRIPT.index('/* Slides UI'):]
    opens = set(re.findall(r'data-candidates="[^"]*" data-act="([a-z-]+)"', html))       # bindToolbar opens these itself
    assert opens == {'shape', 'emoji', 'kaomoji', 'look', 'turn', 'import', 'export'}, opens
    for act in acts:
        if act in ('image-studio', 'slide-studio') or act in opens:
            continue  # plain links, and buttons whose candidates the toolbar opens
        assert re.search(rf'(^|[\s{{,])("{re.escape(act)}"|{re.escape(act)})(\(|:)', script, re.M), act  # acts.x / files.x
    assert 1 in wb.WORKBENCH_TEXT['scale'] and wb.WORKBENCH_TEXT['size'] % 8 == 0
    # 🔷 💾: a candidate that is an action names it in the markup, and the script has it; 😊 (^^) candidates are only stamped
    named = dict((act, acts_) for acts_, act in re.findall(r'data-acts="([a-z0-9 -]+)" data-words="[^"]*" data-candidates="[^"]*" data-act="([a-z]+)"', html))
    assert named == {'shape': 'rect ellipse triangle arrow', 'look': 'fill stroke fade bold font', 'turn': 'cw ccw upright',
                     'import': 'image camera clipboard markdown open', 'export': 'pptx toon save-md save-html png svg base64'}, named
    # 📥 どの形式から？ 📤 どの形式に？ the formats are candidates in words, and a pick hides the row (data-close)
    assert [(a, c) for c, a in re.findall(r'data-close data-acts="[^"]*" data-words="[^"]*" data-candidates="([^"]*)" data-act="(\w+)"', html)] == [
        ('import', '画像 カメラ クリップボード Markdown TOON'), ('export', 'PPTX TOON Markdown HTML PNG SVG Base64')]
    assert '<select data-format' not in html
    for act in ' '.join(named.values()).split():
        assert re.search(rf'(^|[\s{{,])("{act}"|{act})(\(|:)', script, re.M), act
    assert not re.search(r'data-act="(pptx|save|open|image|bold|color)"', html)                   # 📥 📤 🎨 then the choice: no button each
    assert re.findall(r'<input type="file" hidden data-ui-file="([a-z]+)"', html) == ['image', 'camera', 'markdown', 'open'] and 'data-file=' not in html   # 📥 the toolbar's choosers
    assert f'data-text-scale="{" ".join(f"{v:g}" for v in wb.WORKBENCH_TEXT["scale"])}"' in html
    # 🎛️ with nothing selected the inspector is the page's: 幅・高さ (every page, 64–4096), 背景・透明 (this page); ONE-EDITOR P3
    assert re.findall(r'data-property="(\w+)" data-kinds="page"', html) == ['width', 'height', 'background', 'transparent']
    assert 'data-property="width" data-kinds="page" min="64" max="4096" step="1"' in html and 'function setPage(' in script
    # 🎛️ Image Studio's detail settings, as fields of the one inspector (ONE-EDITOR P5); a select's first option is the default
    fields = dict(re.findall(r'data-property="(\w+)" data-kinds="([a-z ]*)"', html))
    assert {k: fields[k] for k in ('rotation', 'opacity', 'mono', 'headStyle', 'sampling')} == {
        'rotation': '', 'opacity': '', 'mono': 'text image', 'headStyle': 'arrow', 'sampling': 'image'}
    assert 'data-object-appearance-scope="slides-layer"' in html
    assert 'bindObjectElementAppearance' in SCRIPT
    assert '<select data-property="sampling" data-kinds="image"><option value="pixelated">' in html


def test_studio_html_contains_unique_controls_used_by_initialization():
    html = ASSETS["index.html"].decode("utf-8")
    assets = ASSETS
    ids = [node.attributes['id'] for node in blueprobe.HtmlTree(html).css('[id]')]
    editor_ui = SCRIPT[SCRIPT.index('(data-page~="slides")'):]            # the editor's UI block is headed by its page name
    required = set(re.findall(r'(?:\$|byId)\("([a-z][a-z0-9-]*)"\)', editor_ui))
    required.update({"pixel-editor", "pixel-status", "pixels"})          # 👾 the dot-art editor is on the editor (ONE-EDITOR P4)
    assert not {"digest", "message", "images"} & set(ids)          # 🧹 the retired tools page's controls are not here
    assert all(ids.count(name) == 1 for name in required), sorted(n for n in required if ids.count(n) != 1)
    assert 'digest' not in SCRIPT and 'data-page~="tools"' not in SCRIPT
    assert 'data-close data-acts="pptx toon save-md save-html png svg base64"' in assets["index.html"].decode("utf-8")


@pytest.mark.parametrize("corruption", ("missing", "duplicate"))
def test_studio_control_observation_rejects_missing_and_duplicate_ids(monkeypatch, corruption):
    html = ASSETS["index.html"].decode("utf-8")
    assert html.count('id="pixel-editor"') == 1
    if corruption == "missing":
        html = html.replace('id="pixel-editor"', 'id="removed-editor"')
    else:
        html += '<div id="pixel-editor"></div>'
    monkeypatch.setitem(ASSETS, "index.html", html.encode("utf-8"))
    with pytest.raises(AssertionError, match="pixel-editor"):
        test_studio_html_contains_unique_controls_used_by_initialization()



def test_studio_header_formats_are_the_toolbar_actions_not_page_snapshots():
    groups, _, _ = wb.workbench_toolbar()
    controls = {control["act"]: control for _, group in groups for control in group}
    rows = wb.workbench_rows()
    assert rows["page_formats"] == []
    for kind, act in (("open", "import"), ("save", "export")):
        assert [row["key"] for row in rows[kind]] == [candidate["act"] for candidate in controls[act]["candidates"]]
        assert all(row["native"] for row in rows[kind])
    assert 'document.addEventListener("ui-chrome-action"' in SCRIPT


def test_deck_original_is_toon_through_a_host_and_json_without_one():
    # 📜 📤 TOON asks a host over ui-toon (Ironmate's dump_toon runs there); unclaimed, the same deck is kept as JSON. 📥 reads both.
    script = SCRIPT[SCRIPT.index('/* Slides UI'):]
    assert 'await saveOriginal("ironmate-slides", JSON.parse(D.deckText(deck)))' in script   # 👾 the dot art saves and opens the same way
    assert 'await readOriginal(await file.text())' in script and '\\.(?:json|toon)$' in script
    assert 'new CustomEvent("ui-toon", { cancelable: true, detail: { op, input, resolve, reject } })' in SCRIPT
    groups, _, _ = wb.workbench_toolbar()
    opener = next(c for _, g in groups for control in g if control["act"] == "import" for c in control["candidates"] if c.get("act") == "open")
    assert opener["accept"] == ".toon,.json,application/json"
    assert 'グリッドTOONを開く' in wb._WORKBENCH_PIXEL_PANEL_HTML and f'accept="{opener["accept"]}"' in wb._WORKBENCH_PIXEL_PANEL_HTML


def test_deck_pptx_is_written_by_ironmate_through_the_host():
    # 📽 📤 PPTX: the page measures (D.pptxRequest) and asks the same bridge, op "pptx"; Ironmate's deck_file writes it there.
    script = SCRIPT[SCRIPT.index('/* Slides UI'):]
    assert 'await D.pptxRequest(deck,' in script and 'await toonViaHost("pptx", ask)' in script
    assert 'save("ironmate-slides.pptx", Uint8Array.fromBase64(made.base64), made.type)' in script
    assert "D.exportPptx" not in SCRIPT


def test_pixel_generator_says_when_a_shape_is_too_small_for_the_size():
    # 📐 A catalog built over PIXEL_GRID_SIZES leaves out what PIXEL_GRID_MASK_BOUNDS forbids (a cloud at 8): the page says so
    script = wb.workbench_static_assets()["studio.js"].decode()
    assert "if (!rows) return status(" in script
    assert pixel_grid.PIXEL_GRID_MASK_BOUNDS["cloud"][0] > min(pixel_grid.PIXEL_GRID_SIZES)


@pytest.mark.parametrize("source", (
    'import { pagerSet } from "./pager.js";\nexport function bind() {}\n',
    'export function bind() {}\nexport { bind };\n',
    'export default function bind() {}\n',
))
def test_workbench_classic_rejects_modules_that_still_need_module_loading(monkeypatch, source):
    # 🧩 A leading "export function"/"export const" is dropped for the classic script; any import or export left after that needs module loading.
    monkeypatch.setattr(wb, "js_source", lambda name: source)
    with pytest.raises(ValueError, match="dial.js requires module loading"):
        wb._workbench_classic("dial.js")


def test_workbench_classic_drops_only_the_leading_export_of_declarations(monkeypatch):
    monkeypatch.setattr(wb, "js_source", lambda name: "export async function load() {}\nexport const SIZE = 1;\n")
    assert wb._workbench_classic("dial.js") == "async function load() {}\nconst SIZE = 1;\n"


def test_artifact_tabs_named_readonly_and_optional_actions():
    from pswlib.controls import artifact_tabs_html
    html = artifact_tabs_html(label='Pages & output', rail_id='result-pages', wrap_layout=True)
    assert 'data-ui-artifact-wrap' in html and 'aria-label="Pages &amp; output"' in html
    assert 'id="result-pages"' in html and 'data-ui-artifact-rail' in html
    assert '<button' not in html
    editable = artifact_tabs_html(label='Slides', rail_id='slides-list', add=('add-page', 'Add'),
                                  listing=('list-pages', 'List', 'all-pages'))
    assert 'data-ui-artifact-wrap' not in editable
    assert 'id="add-page" data-ui-artifact-add' in editable
    assert 'aria-controls="all-pages"' in editable
    for kwargs in ({'label': ''}, {'rail_id': 'bad id'}, {'add': ()}, {'listing': []},
                   {'rail_label': ' '}, {'wrap_layout': 1}):
        options = {'label': 'Pages', 'rail_id': 'safe-id', **kwargs}
        with pytest.raises(ValueError):
            artifact_tabs_html(**options)
