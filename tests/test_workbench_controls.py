"""Shared renderer contracts for the workbench layout, controls, and distributed assets."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pysaiyanweboo as ui


ASSETS = ui.workbench_pages({}, ([], {"grids": {}}))
SCRIPT = (Path(__file__).resolve().parents[1] / "workbench/studio.js").read_text(encoding="utf-8")


def test_studio_stylesheets_match_the_generator():
    assets = ASSETS
    text = (Path(__file__).resolve().parents[1] / 'workbench/style.css').read_text(encoding='utf-8')
    slides_html = assets['index.html'].decode()
    tools_html = assets['tools/index.html'].decode()
    assert '/* css/components.css */' in text and 'body[data-ui-theme="green"]{' in text  # PySaiyanWeBoo's theme
    assert '.ui-elements button,' in text and 'cdn.' not in text
    for page in ('tools', 'slides'):                   # 📽️ 'slides' is the one editor (phone-first, the same page on a PC)
        assert f':where([data-page~="{page}"])' in text, page  # page layout is scoped, with zero added specificity
    for page, html in (('slides', slides_html), ('tools', tools_html)):
        assert f'data-page="{page}"' in html, page
    assert ui.css_source('studio-pages.css').strip('\n') in text  # the pages' layout is PySaiyanWeBoo's (first written here)
    assert '#bdf06c' not in text and '#126fef' not in text


def test_studio_pages_opt_into_the_components_and_palette():
    TOOLS_HTML = ui.WORKBENCH_TOOLS_HTML
    assert '<body class="ui-elements" data-ui-theme="green" data-page="tools">' in TOOLS_HTML and 'href="../style.css"' in TOOLS_HTML
    editor = ASSETS['index.html'].decode('utf-8')               # 📽️ the one editor, at the root
    assert '<body class="ui-elements" data-ui-theme="green" data-page="slides"' in editor
    assert 'href="style.css"' in editor and 'slides.css' not in editor and '<title>Ironmate</title>' in editor


def test_the_editor_carries_no_header_and_declares_its_rows():
    """🧰 The portfolio frames the editor under its one header, so it carries no header of its own: it declares its rows for that
    header (studio_rows, written by PySaiyanWeBoo's chrome_rows_script and read back by its chrome_rows_of: 💻 ⇄ 📱), which hides the
    page's own 💻 at the end of its file row. There is no other studio to link to (ONE-EDITOR #301)."""
    html = ASSETS['index.html'].decode('utf-8')
    assert '<header' not in html and 'data-ui-chrome' not in html and html.count('id="ui-chrome-rows"') == 1
    declared = ui.chrome_rows_of(html)
    assert {k: v for k, v in declared.items() if v} == ui.workbench_rows() and [r['key'] for r in ui.workbench_rows()['screen']] == ['labels']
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
    groups, _inside, _after = ui.workbench_toolbar()
    assert [g for g, _ in groups] == ['create', 'adjust', 'update', 'order', 'pages', 'file', 'detail']
    assert all(len(row) <= 6 for _g, row in groups), [(g, len(row)) for g, row in groups]
    for _g, row in groups:
        for c in row:
            assert faces.setdefault(c['face'], c['act']) == c['act'], (c['face'], c['act'], faces[c['face']])
            assert 0 < len(c['word']) <= 12 and c['close'] == (c['act'] in ('import', 'export')), c
    acts = {c['act'] for _g, row in groups for c in row}
    assert {'forward', 'backward', 'front', 'back', 'duplicate', 'slide-copy', 'undo-2', 'undo', 'redo', 'redo-2', 'delete'} <= acts
    assert not hasattr(ui, 'PHONE_TOOLS') and not hasattr(ui, 'phone_toolbar') and not hasattr(ui, 'image_toolbar')
    imports = [k['face'] for _g, row in groups for c in row if c['act'] == 'import' for k in c['candidates']]
    assert imports == ['画像', 'カメラ', 'クリップボード', 'Markdown', 'JSON']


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
    assert '../slides/' not in ui.WORKBENCH_TOOLS_HTML and ui.WORKBENCH_TOOLS_HTML.count('href="../"') == 1   # 🏠 only the logo leads back to the editor
    assert 'data-act="studio"' not in html and 'data-act="image-studio"' not in html
    assert 'data-mode="slides"' not in SCRIPT and 'studio slides' not in SCRIPT + ui.workbench_slides_html(ui.workbench_parts())   # no PC slide code left

    class Controls(HTMLParser):
        def __init__(self):
            super().__init__(); self.items, self.open = [], None
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if {'data-act', 'data-ui-pager-go', 'data-ui-pager-to'} & set(a):
                self.open = {'tag': tag, **a, 'face': ''}; self.items.append(self.open)
        def handle_endtag(self, tag):
            if self.open and tag == self.open['tag']:
                self.open = None
        def handle_data(self, data):
            if self.open:
                self.open['face'] += data.strip()
    parser = Controls(); parser.feed(html)
    acts = [i['data-act'] for i in parser.items if 'data-act' in i]
    groups, _inside, after = ui.workbench_toolbar()
    assert acts == [c['act'] for _group, row in groups for c in row]
    # 💻 ⇄ 📱 every control has a short word for the words view (PySaiyanWeBoo's bindLabels); rows are CRUD-like groups
    short = {i['data-act']: i.get('data-ui-word') for i in parser.items if 'data-act' in i}
    assert short == {c['act']: c['word'] for _group, row in groups for c in row} and all(short.values()), short
    assert all(len(word) <= 12 for word in short.values()), short                                # short: it replaces a face
    assert re.findall(r'class="ui-toolbar-row" data-ui-group="(\w+)"', html) == ['create', 'adjust', 'update', 'order', 'pages', 'file', 'detail']
    # 🧰 the toolbar is PySaiyanWeBoo's (toolbar_html from studio_toolbar()), and bindToolbar runs it
    parts = ui.workbench_parts()['slides-toolbar']
    assert parts in html and 'id="slides-toolbar"' in parts and 'id="slides-candidates"' in parts and set(after) == {'order', 'pages', 'detail'}
    assert 'PySaiyanWeBoo.bindToolbar($("slides-toolbar"), press)' in SCRIPT and 'function offer(' not in SCRIPT
    assert 'act: (name, value) => press(name, value)' in SCRIPT   # 🧰 the page's hook (a host, Node, ▦'s ➕)
    assert html.count('id="labels-switch" data-ui-labels-switch') == 1 and html.index('id="labels-switch"') > html.index('data-ui-group="file"')
    assert "PySaiyanWeBoo.bindLabels();" in SCRIPT
    words = re.compile(r'[\u3040-\u30ff\u4e00-\u9fffA-Za-z0-9]')
    for item in parser.items:
        assert item['face'] and not words.search(item['face']), item  # 🙅 no words on the face
        assert item['aria-label'] and item['title'] == item['aria-label'], item
    assert [(i['data-ui-pager-go'], i['face']) for i in parser.items if 'data-ui-pager-go' in i] == [
        ('first', '⬆️'), ('first', '⏮️'), ('prev', '⬅️'), ('next', '➡️'), ('last', '⏭️'), ('last', '⬇️')]   # every shape is in the markup
    assert ui.workbench_parts()['pager'] in html and 'data-ui-pager="arrows"' in html and 'data-ui-pager-keys' in html   # ⬅️ 1/N ➡️ first, ← → too
    assert ui.workbench_parts()['stage'].split('{slide}')[0] + '<div id="slides-svg" class="slides-svg" data-ui-fill>' in html
    assert ' style="' not in html                                                                 # the CSP allows no inline style
    region = SCRIPT[SCRIPT.index('/* ⬇️ pysaiyanweboo'):SCRIPT.index('/* ⬆️ pysaiyanweboo */')]
    declared = re.findall(r'^(?:async )?function (\w+)\(', region, re.M)
    assert declared and len(declared) == len(set(declared)), sorted(n for n in declared if declared.count(n) > 1)   # each PSWB file once
    assert "globalThis.PySaiyanWeBoo = { pagerSet, pagerIndex, bindLabels, bindToolbar }" in SCRIPT and not re.search(r"^\s*(import|export) ", SCRIPT, re.M)  # a classic script
    script = SCRIPT[SCRIPT.index('/* Slides UI'):]
    opens = set(re.findall(r'data-candidates="[^"]*" data-act="([a-z-]+)"', html))       # bindToolbar opens these itself
    assert opens == {'shape', 'emoji', 'kaomoji', 'look', 'turn', 'import', 'export'}, opens
    for act in acts:
        if act in ('image-studio', 'slide-studio') or act in opens:
            continue  # plain links, and buttons whose candidates the toolbar opens
        assert re.search(rf'(^|[\s{{,])("{re.escape(act)}"|{re.escape(act)})(\(|:)', script, re.M), act  # acts.x / files.x
    assert 1 in ui.WORKBENCH_TEXT['scale'] and ui.WORKBENCH_TEXT['size'] % 8 == 0
    # 🔷 💾: a candidate that is an action names it in the markup, and the script has it; 😊 (^^) candidates are only stamped
    named = dict((act, acts_) for acts_, act in re.findall(r'data-acts="([a-z0-9 -]+)" data-words="[^"]*" data-candidates="[^"]*" data-act="([a-z]+)"', html))
    assert named == {'shape': 'rect ellipse triangle arrow', 'look': 'fill stroke fade bold font', 'turn': 'cw ccw upright',
                     'import': 'image camera clipboard markdown open', 'export': 'pptx json save-md save-html png svg base64'}, named
    # 📥 どの形式から？ 📤 どの形式に？ the formats are candidates in words, and a pick hides the row (data-close)
    assert [(a, c) for c, a in re.findall(r'data-close data-acts="[^"]*" data-words="[^"]*" data-candidates="([^"]*)" data-act="(\w+)"', html)] == [
        ('import', '画像 カメラ クリップボード Markdown JSON'), ('export', 'PPTX JSON Markdown HTML PNG SVG Base64')]
    assert '<select data-format' not in html
    for act in ' '.join(named.values()).split():
        assert re.search(rf'(^|[\s{{,])("{act}"|{act})(\(|:)', script, re.M), act
    assert not re.search(r'data-act="(pptx|save|open|image|bold|color)"', html)                   # 📥 📤 🎨 then the choice: no button each
    assert re.findall(r'<input type="file" hidden data-ui-file="([a-z]+)"', html) == ['image', 'camera', 'markdown', 'open'] and 'data-file=' not in html   # 📥 the toolbar's choosers
    assert f'data-text-scale="{" ".join(f"{v:g}" for v in ui.WORKBENCH_TEXT["scale"])}"' in html
    # 🎛️ with nothing selected the inspector is the page's: 幅・高さ (every page, 64–4096), 背景・透明 (this page); ONE-EDITOR P3
    assert re.findall(r'data-property="(\w+)" data-kinds="page"', html) == ['width', 'height', 'background', 'transparent']
    assert 'data-property="width" data-kinds="page" min="64" max="4096" step="1"' in html and 'function setPage(' in script
    # 🎛️ Image Studio's detail settings, as fields of the one inspector (ONE-EDITOR P5); a select's first option is the default
    fields = dict(re.findall(r'data-property="(\w+)" data-kinds="([a-z ]*)"', html))
    assert {k: fields[k] for k in ('rotation', 'opacity', 'fontSize', 'mono', 'headStyle', 'sampling')} == {
        'rotation': '', 'opacity': '', 'fontSize': 'text', 'mono': 'text image', 'headStyle': 'arrow', 'sampling': 'image'}
    assert '<select data-property="sampling" data-kinds="image"><option value="pixelated">' in html


class _Controls(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.setdefault(attrs["id"], []).append(tag)


def _page_ui(page):
    """The part of STUDIO_JS that runs on one page (each UI block is headed ``/* ... (data-page~="page")``)."""
    script = SCRIPT
    start = script.index(f'(data-page~="{page}")')
    following = [i for p in ("tools", "slides") if (i := script.find(f'(data-page~="{p}")')) > start]
    return script[start:min(following, default=len(script))]


def test_studio_html_contains_unique_controls_used_by_initialization():
    TOOLS_HTML = ui.WORKBENCH_TOOLS_HTML
    assets = ASSETS
    for page, html in (("tools", TOOLS_HTML), ("slides", assets["index.html"].decode("utf-8"))):
        pages = _Controls()
        pages.feed(html)
        required = set(re.findall(r'(?:\$|byId)\("([a-z][a-z0-9-]*)"\)', _page_ui(page)))  # tools/slides use $(...)
        pixel_controls = {"pixel-editor", "pixel-status", "pixels"}
        if page == "slides":                    # ▦ the dot-art editor is on the editor (ONE-EDITOR P4)
            required.update(pixel_controls)
        else:
            # Tools shares the script with the editor but only exposes the digest and message fallback.
            assert pixel_controls.isdisjoint(pages.ids)
            required.difference_update(pixel_controls)
            required.update({"digest", "message"})
        assert required, page
        assert all(len(pages.ids.get(name, [])) == 1 for name in required), (page, sorted(n for n in required if len(pages.ids.get(n, [])) != 1))
    assert 'data-close data-acts="pptx json save-md save-html png svg base64"' in assets["index.html"].decode("utf-8")
