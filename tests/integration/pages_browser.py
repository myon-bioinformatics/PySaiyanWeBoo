"""📄 Pages in Chromium (required contract): python tests/integration/pages_browser.py -v

Controls, layout presets, the route table, the source panel and MAKIMONO's Plotly ES module (the unit side: tests/test_pages.py, tests/test_media.py)."""

import atexit
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
from pswlib import overlays as overlaylib  # 🪟 #710: overlays live in pswlib/overlays.py
from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py
from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
from pswlib import views as viewslib  # 🪟 #710: views live in pswlib/views.py
from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py
import base64
import contextlib
import hashlib
import io
import json
import os
import random
import re
import shutil
import socket
import sys
import tempfile
import unittest
from functools import cache
from pathlib import Path
from unittest import mock

import playwright.sync_api as _sync_api
from playwright.sync_api import expect
from btklib import gif_recorder
from pswlib import studio   # 🖌️ #717: the studio lives in pswlib/studio.py

_start_playwright = _sync_api.sync_playwright


class sync_playwright:
    """⚡ One Playwright driver for the whole run: starting it is 0.4 s and ~170 tests opened their own. Browsers are still launched and closed per test.
    ``with sync_playwright() as p``, ``sync_playwright().start()`` and btklib.layout_presets (which imports it at call time) all get the same driver."""
    driver = None

    def start(self):
        if sync_playwright.driver is None:
            sync_playwright.driver = _start_playwright().start()
            atexit.register(sync_playwright.driver.stop)
        return sync_playwright.driver

    __enter__ = start

    def __exit__(self, *exc):
        return False


_sync_api.sync_playwright = sync_playwright

ROOT = Path(__file__).resolve().parents[2]
# Reads any CSS colour back as #rrggbb through a 1×1 canvas (shared by the colour-contrast browser tests).
RGB = ("c => { const g = Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d'); g.fillStyle = c; g.fillRect(0, 0, 1, 1);"
       " return '#' + [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)].map(v => v.toString(16).padStart(2, '0')).join('') }")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

import pysaiyanweboo
from pswlib import btk_adapters as btkadapterlib  # #710: split out of pysaiyanweboo.py
from pswlib import site as sitelib  # #710: split out of pysaiyanweboo.py
from pswlib import components as componentslib  # #710: split out of pysaiyanweboo.py
from pswlib import bundles as bundleslib  # #710: split out of pysaiyanweboo.py
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
import pysaiyanweboo as ui
from pswlib import html_import   # 📄 #710: the HTML import tool lives in pswlib/html_import.py
from pswlib import doors as doorlib   # 🚪 #710: Door-to-Door and the source panel live in pswlib/doors.py
from pswlib import workbench as wb
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib.json_structure import parse_toon
from pswlib.bundles import shared_scripts
from pswlib.parts import route_links, section_browser
from pswlib.sources import bundled_css, write_js
from pswlib.shared import contrast_ratio
from btk import serve_static
from btklib import layout_presets
from support import PYLAB_LAB, PYLAB_RENDERER, PYLAB_RENDERER_OPTIONS, PYLAB_RUNTIME, studio_canon
from pswlib import pixel_grid   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py
from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py
from pswlib import coordinates as coordlib   # 📍 #710: the coordinate tool lives in pswlib/coordinates.py
from pswlib.showcase import SHOWCASE_SCHEMA, showcase_document   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
from pswlib import chat as chatlib   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py


# ═══ 🎛️ controls ═════════════════════════════════════════════════════════════════════════════════════════
#
# Invoked explicitly by the browser CI job; missing Playwright/browser is an error.
# The ordinary dependency-light unit suite does not discover this module.

def browser_engine(playwright):
    """The browser the page tests run in: ``PSWB_BROWSER`` = chromium (default), firefox or webkit. CI runs each engine; a laptop usually has only Chromium.
    ⚡ ``.launch()`` keeps one browser per engine for the run (Firefox and WebKit take seconds to start; ~130 tests started their own). Each test still gets new contexts,
    and its ``close()`` closes only those."""
    return _KeptEngine(getattr(playwright, os.environ.get('PSWB_BROWSER', 'chromium')))


class _KeptEngine:
    browsers = {}

    def __init__(self, engine):
        self.engine = engine

    def launch(self, **options):
        key = (self.engine.name, repr(sorted(options.items())))
        browser = _KeptEngine.browsers.get(key)
        if browser is None or not browser.is_connected():  # a crashed browser is started again
            browser = _KeptEngine.browsers[key] = self.engine.launch(**options)
        return _KeptBrowser(browser)

    def __getattr__(self, name):
        return getattr(self.engine, name)


class _KeptBrowser:
    def __init__(self, browser):
        self._browser, self._contexts = browser, []

    def new_context(self, **options):
        context = self._browser.new_context(**options)
        self._contexts.append(context)
        return context

    def new_page(self, **options):
        page = self._browser.new_page(**options)
        self._contexts.append(page.context)
        return page

    def close(self):
        for context in self._contexts:
            context.close()

    def __getattr__(self, name):
        return getattr(self._browser, name)


def answer_sheets(page, accept=True):
    """✅ askConfirm's sheet (confirm.js) answered as soon as it opens, as a person would: its confirm, or its cancel. What
    ``page.on('dialog')`` did for the browser's confirm(), which no part uses any more."""
    act = 'ok' if accept else 'cancel'
    page.add_init_script("new MutationObserver(()=>document.querySelector('dialog.ui-sheet[open] [data-ui-confirm-act=%s]')?.click())"
                         ".observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['open']})" % act)


class PageCase(unittest.TestCase):
    """A browser test whose ``setUp`` leaves ``self.browser``, ``self.playwright_manager``, ``self.origin``, ``self.errors`` (page errors) and ``self.external`` (requests
    beyond the page's own origin) behind; the tearDown that closes them in that order and requires both lists to be empty is shared."""

    JS_TRY = "const tryit = fn => { try { return {ok: fn()} } catch (e) { return {error: e.message} } };"

    @staticmethod
    def attempt(fn, *args, **kwargs):
        """The Python side of ``tryit``: ``{ok: value}``, or ``{error: message}`` for a ValueError."""
        try:
            return {'ok': fn(*args, **kwargs)}
        except ValueError as error:
            return {'error': str(error)}

    def watch(self, page):
        """Collect the page's errors and its requests beyond ``self.origin`` into the two lists the tearDown requires to be empty."""
        page.on('pageerror', lambda error: self.errors.append(str(error)))
        page.on('request', lambda request: self.external.append(request.url) if request.url.startswith('http') and not request.url.startswith(self.origin + '/') else None)
        return page

    def tearDown(self):
        self.browser.close()
        self.playwright_manager.__exit__(None, None, None)
        self.assertEqual(self.errors, [])
        self.assertEqual(self.external, [])


class ControlsBrowserTests(unittest.TestCase):
    def test_rotary_dial_pointer_travel_wrap_cancel_and_text(self):
        """The actual shared part commits every digit, never on partial or cancelled motion."""
        import math
        from pswlib.rotary_dial import rotary_dial_html, rotary_travel

        with sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 390, 1280):
                    for theme in ("terminal", "github-like"):
                        with self.subTest(width=width, theme=theme):
                            page = browser.new_page(viewport={"width": width, "height": 800},
                                                    reduced_motion="reduce",
                                                    color_scheme="dark" if theme == "terminal" else "light")
                            errors = []
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.set_content(pagelib.render_document(
                                css=sourceslib.bundled_css(), theme=theme, trusted_html=rotary_dial_html()))
                            plate = page.locator(".ui-rotary-dial-plate")
                            field = page.locator("[data-rotary-value]")
                            expect(plate).to_be_visible()
                            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                            plate.evaluate('e => e.addEventListener("pointerdown", ev => e.dataset.testPointer = ev.pointerId)')

                            def turn(symbol, travel, *, cancel=None):
                                hole = page.locator(f'[data-rotary-hole="{symbol}"]')
                                b, r = hole.bounding_box(), plate.bounding_box()
                                cx, cy = r["x"] + r["width"]/2, r["y"] + r["height"]/2
                                x, y = b["x"] + b["width"]/2, b["y"] + b["height"]/2
                                start, radius = math.atan2(x-cx, cy-y), math.hypot(x-cx, cy-y)
                                page.mouse.move(x, y)
                                page.mouse.down()
                                for i in range(1, 9):
                                    a = start + math.radians(travel * i / 8)
                                    page.mouse.move(cx + radius * math.sin(a), cy - radius * math.cos(a))
                                if travel >= rotary_travel(symbol) - 6:
                                    expect(plate).to_have_attribute("data-rotary-ready", "")
                                else:
                                    self.assertIsNone(plate.get_attribute("data-rotary-ready"))
                                pointer = int(plate.get_attribute("data-test-pointer"))
                                if cancel == "pointercancel":
                                    hole.dispatch_event(cancel, {"pointerId": pointer})
                                elif cancel == "lostpointercapture":
                                    hole.evaluate("(e, id) => e.releasePointerCapture(id)", pointer)
                                    page.mouse.move(cx, cy)
                                page.mouse.up()

                            turn("1", rotary_travel("1")/2)
                            self.assertEqual(field.input_value(), "")
                            turn("2", rotary_travel("2"), cancel="pointercancel")
                            self.assertEqual(field.input_value(), "")
                            turn("0", rotary_travel("0"), cancel="lostpointercapture")
                            self.assertEqual(field.input_value(), "")
                            for symbol in "099":
                                turn(symbol, rotary_travel(symbol)-4)
                            self.assertEqual(field.input_value(), "099")
                            if width == 390 and theme == "github-like":
                                for symbol in "1234567890":
                                    turn(symbol, rotary_travel(symbol)-4)
                                self.assertEqual(field.input_value(), "0991234567890")
                            page.locator("[data-rotary-backspace]").click()
                            self.assertEqual(field.input_value()[-1], "9")
                            page.locator("[data-rotary-clear]").click()
                            self.assertEqual(field.input_value(), "")
                            field.fill("12a3")
                            self.assertEqual(field.input_value(), "123")
                            page.locator('[data-rotary-hole="4"]').focus()
                            page.keyboard.press("Space")
                            self.assertEqual(field.input_value(), "1234")
                            # A touch release may be followed by a synthesized click or none.
                            # Either path must delete only once; a later native click still works.
                            button = page.locator("[data-rotary-backspace]")
                            b = button.bounding_box()
                            location = {"pointerId": 17, "pointerType": "touch", "isPrimary": True,
                                        "button": 0, "clientX": b["x"] + b["width"]/2,
                                        "clientY": b["y"] + b["height"]/2}
                            button.dispatch_event("pointerdown", location)
                            button.dispatch_event("pointerup", location)
                            self.assertEqual(field.input_value(), "123")
                            button.dispatch_event("click", {"detail": 1})
                            self.assertEqual(field.input_value(), "123")
                            button.click()
                            self.assertEqual(field.input_value(), "12")
                            self.assertEqual(errors, [])
                            page.close()
            finally:
                browser.close()

    def test_workbench_native_file_from_another_realm_is_not_a_stamp(self):
        from test_workbench_distribution import WORKBENCH_CHOOSER_PNG, workbench_file_dispatch_source

        png = base64.b64decode(WORKBENCH_CHOOSER_PNG)
        self.assertEqual(len(png), 81)
        with sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                page = browser.new_page()
                page.set_content('<iframe srcdoc="<input type=file>"></iframe>')
                page.frame_locator("iframe").locator("input[type=file]").set_input_files({
                    "name": "fixture.png", "mimeType": "image/png", "buffer": png,
                })
                observed = page.evaluate(r'''async ([source, png]) => {
                    const frame = document.querySelector("iframe").contentWindow;
                    const native = frame.document.querySelector("input").files[0];
                    const foreign = new frame.File([Uint8Array.from(atob(png), c=>c.charCodeAt(0))],
                                                   "fixture.png", {type:"image/png"});
                    const calls=[], errors=[];
                    const image = async file => {
                        const url = URL.createObjectURL(file);
                        try {
                            const bitmap = new Image(); bitmap.src = url; await bitmap.decode();
                            calls.push([file.name,file.size,bitmap.naturalWidth,bitmap.naturalHeight]);
                        } finally { URL.revokeObjectURL(url); }
                    };
                    const run = async fn => { try {await fn();return true;} catch(e){errors.push(e.message);return false;} };
                    const press = new Function("finishEdit","files","acts","run","record","stamp",
                        source + "\nreturn press;")(() => {}, {image}, {}, run, () => {},
                        text=>{calls.push(["stamp",[...text].join("")]);});
                    const results=[await press("image",native),await press("camera",foreign),
                                   await press("stamp","文字"),await press("image",{size:81,[Symbol.toStringTag]:"File"})];
                    return {foreignInstance:foreign instanceof Blob,calls,errors,results};
                }''', [workbench_file_dispatch_source(), WORKBENCH_CHOOSER_PNG])
                self.assertFalse(observed["foreignInstance"])
                self.assertEqual(observed["results"], [True, True, True, False])
                self.assertEqual(observed["calls"], [
                    ["fixture.png", 81, 19, 13], ["fixture.png", 81, 19, 13], ["stamp", "文字"],
                ])
                self.assertEqual(observed["errors"], ["ファイルまたは文字列が必要です。"])
            finally:
                browser.close()

    def test_workbench_card_rail_keeps_native_regions_and_controls_at_two_widths_and_themes(self):
        from test_workbench_distribution import workbench_card_design_spec

        spec = workbench_card_design_spec()
        generated = wb.workbench_pages({}, ([], {"grids": {}}), design_presets=spec)["index.html"].decode()
        assets = wb.workbench_static_assets(design_presets=spec)
        # Provider layout fixture: use the generated real workbench HTML/CSS and
        # exact emitted binding call with its canonical records module. The
        # Ironmate model is a separate consumer-owned dependency, not mocked.
        # Native File dispatch has its own real browser regression just above.
        boot = next(line.split("; //")[0] + ";" for line in assets["studio.js"].decode().splitlines()
                    if line.startswith("PySaiyanWeBoo.bindDesignPresets(document.body"))
        generated = generated.replace('<script defer src="model.js"></script>', '')
        generated = generated.replace('<script defer src="studio.js"></script>', '<script type="module" src="design-check.js"></script>')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text(generated, encoding="utf-8")
            (root / "style.css").write_bytes(assets["style.css"])
            (root / "design-check.js").write_text(
                'import {bindDesignPresets} from "./js/records.js";const PySaiyanWeBoo={bindDesignPresets};\n' + boot,
                encoding="utf-8")
            sourceslib.write_js(root)
            with serve_static(directory) as origin, sync_playwright() as playwright:
                browser = browser_engine(playwright).launch()
                try:
                    for width in (320, 1280):
                        for theme, scheme in (("github-like", "light"), ("modern", "dark")):
                            with self.subTest(width=width, theme=theme):
                                context = browser.new_context(viewport={"width":width, "height":800}, color_scheme=scheme)
                                try:
                                    page = context.new_page()
                                    errors = []
                                    page.on("pageerror", lambda error: errors.append(str(error)))
                                    page.goto(origin + "/index.html")
                                    page.evaluate("theme=>document.body.dataset.uiTheme=theme", theme)
                                    body, chooser = page.locator("body"), page.locator("#workbench-design")
                                    expect(body).to_have_attribute("data-ui-design", "standard")
                                    expect(chooser).to_be_visible()
                                    palette = themelib.auto_theme_tokens()["light" if scheme == "light" else "dark"]
                                    # The body attribute alone is not evidence of the theme. Compare
                                    # actual computed foreground/background to its canonical palette.
                                    rgb = lambda color: "rgb(" + ", ".join(str(int(color[i:i+2], 16)) for i in (1, 3, 5)) + ")"
                                    for current, colors in (("green", themelib.theme_palettes()["green"]), (theme, palette)):
                                        page.evaluate("name=>document.body.dataset.uiTheme=name", current)
                                        expect(body).to_have_css("background-color", rgb(colors["--ui-bg"]))
                                        expect(body).to_have_css("color", rgb(colors["--ui-fg"]))
                                        expect(page.locator("#slides-stage")).to_have_css("background-color", "rgb(255, 255, 255)")

                                    page.evaluate("""() => {
                                      const ids=['slides-stage','slides-grid','slides-svg','slides-pick','slides-edit',
                                        'slides-pager','slides-toolbar','grid','pixel-editor'];
                                      window.workbenchBefore=ids.map(id=>document.getElementById(id));
                                      window.workbenchActions=[...document.querySelectorAll('[data-act],[data-ui-file]')];
                                      window.workbenchLabels=window.workbenchActions.map(n=>n.getAttribute('aria-label'));
                                    }""")
                                    for preset, words in (("compact","words"),("cards","words"),("standard","emoji"),("cards","words")):
                                        chooser.select_option(preset)
                                        expect(body).to_have_attribute("data-ui-design", preset)
                                        expect(body).to_have_attribute("data-ui-labels", words)
                                        self.assertTrue(page.evaluate("""() => {
                                          const before=window.workbenchBefore, actions=window.workbenchActions;
                                          return before.every(n=>n===document.getElementById(n.id)) &&
                                            [...document.querySelectorAll('[data-act],[data-ui-file]')].every((n,i)=>
                                              n===actions[i] && n.getAttribute('aria-label')===window.workbenchLabels[i])
                                            && document.querySelectorAll('[data-act],[data-ui-file]').length===actions.length;
                                        }"""))
                                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
                                        if preset == "cards":
                                            deck = page.locator(".slides-deck")
                                            stage = page.locator("#slides-stage")
                                            self.assertTrue(page.evaluate("""() => {
                                              const groups=[...document.querySelectorAll('#slides-toolbar [data-ui-group]')];
                                              return groups.length===7 && groups.every(row=>getComputedStyle(row).borderTopStyle==='solid'
                                                && row.scrollWidth<=row.clientWidth+1);
                                            }"""))
                                            db, sb = deck.bounding_box(), stage.bounding_box()
                                            if width == 1280:
                                                self.assertAlmostEqual(db["width"], 400, delta=1)
                                                self.assertGreaterEqual(db["x"], sb["x"] + sb["width"] - 1)
                                            else:
                                                self.assertGreaterEqual(db["y"], sb["y"] + sb["height"] - 1)
                                                self.assertLessEqual(db["width"], width + 1)
                                            # The last real action remains reachable in the scrollable deck.
                                            last = page.locator("#slides-toolbar [data-ui-group] [data-act]:visible").last
                                            last.scroll_into_view_if_needed()
                                            expect(last).to_be_in_viewport()
                                    editor = page.locator("#slides-edit")
                                    editor.evaluate("el=>{el.hidden=false;el.value='編集中';el.focus();el.setSelectionRange(1,3)}")
                                    page.evaluate("""() => document.dispatchEvent(new CustomEvent('ui-chrome-action',
                                        {detail:{key:'workbench-design',value:'standard'}}))""")
                                    expect(body).to_have_attribute("data-ui-design", "standard")
                                    self.assertEqual(editor.evaluate("el=>[el.value,el.selectionStart,el.selectionEnd,document.activeElement===el]"),
                                                     ["編集中",1,3,True])
                                    chooser.select_option("cards")
                                    page.reload()
                                    expect(body).to_have_attribute("data-ui-design", "cards")
                                    expect(chooser).to_have_value("cards")
                                    chooser.select_option("standard")
                                    self.assertEqual(errors, [])
                                finally:
                                    context.close()
                finally:
                    browser.close()

    def test_generated_page_mount_and_binding_lifecycle(self):
        hostile = '</script><script>globalThis.pwned=true</script><img src="https://example.invalid/pixel">'
        sections = (('同名', 'first section'), ('同名', hostile))
        full = 'Full extract: ' + hostile
        automatic = section_browser(sections, id='automatic', full_text=full)
        manual = section_browser(sections, id='manual', full_text=full).replace(' data-ui-section-browser', '')
        document = pagelib.render_document(trusted_html=automatic + manual,
                                   scripts=shared_scripts('.', names=('controls.js',)))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'index.html').write_text(document, encoding='utf-8')
            write_js(root)
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = _KeptEngine(playwright.chromium).launch()
                    try:
                        page = browser.new_page()
                        external, errors = [], []
                        page.on('request', lambda request: external.append(request.url)
                                if not request.url.startswith(origin + '/') else None)
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.goto(origin + '/index.html')
                        select = page.locator('#automatic')
                        output = select.locator('..').locator('[data-ui-section-output]')
                        expect(select).to_be_enabled()
                        expect(output).to_have_text(full)
                        expect(select.locator('option')).to_have_count(3)
                        self.assertEqual(select.locator('option').all_text_contents(), ['(full extract)', '同名', '同名'])
                        select.select_option('0')
                        expect(output).to_have_text('first section')
                        select.select_option('1')
                        expect(output).to_have_text(hostile)
                        expect(output.locator('script, img')).to_have_count(0)
                        self.assertIsNone(page.evaluate('globalThis.pwned'))
                        select.select_option('')
                        expect(output).to_have_text(full)
                        page.evaluate('pswbControls.mount(document)')
                        expect(select.locator('option')).to_have_count(3)
                        # A separate generated panel tests the public controller
                        # without leaving an auto-mounted listener behind.
                        page.evaluate('''() => {
                            const select = document.querySelector('#manual');
                            const panel = select.closest('section');
                            const data = JSON.parse(panel.querySelector('[data-ui-section-data]').textContent);
                            globalThis.binding = pswbControls.bindSelect(select, panel.querySelector('[data-ui-section-output]'));
                            globalThis.testData = data;
                            binding.update(data.items, data.fullText, data.fullLabel);
                        }''')
                        manual_select = page.locator('#manual')
                        manual_output = manual_select.locator('..').locator('[data-ui-section-output]')
                        manual_select.select_option('1')
                        expect(manual_output).to_have_text(hostile)
                        page.evaluate('binding.clear()')
                        expect(manual_select).to_be_disabled()
                        expect(manual_select.locator('option')).to_have_count(1)
                        expect(manual_output).to_have_text('')
                        page.evaluate('binding.update(testData.items, testData.fullText); binding.destroy()')
                        manual_select.select_option('0')
                        expect(manual_output).to_have_text(full)
                        self.assertEqual(manual_select.input_value(), '0')
                        self.assertEqual(errors, [])
                        self.assertEqual(external, [])
                        # Progressive enhancement: no JS still exposes full text.
                        no_js = browser.new_context(java_script_enabled=False)
                        try:
                            fallback = no_js.new_page()
                            fallback.goto(origin + '/index.html')
                            expect(fallback.locator('#automatic')).to_be_disabled()
                            expect(fallback.locator('#automatic').locator('..').locator('[data-ui-section-output]')).to_have_text(full)
                        finally:
                            no_js.close()
                    finally:
                        browser.close()


class UiHelpersBrowserTests(unittest.TestCase):
    """js/ui.js helpers in real Chromium: theme switch, lit state, lightbox and the copy fallback."""

    PAGE = (
        '<select data-ui-theme-switch id="pick"><option>modern</option><option>github-like</option>'
        '<option>green</option></select>'
        '<ul data-ui-lightbox><li><a href="a.png"><img src="a.png" alt="Alpha" width="64"></a></li>'
        '<li><a href="b.png"><img src="b.png" alt="Beta" width="64"></a></li></ul>'
        '<div class="ui-card" id="far" style="margin-top:3000px">far</div>'
        '<script type="module">import{bindTheme,observeLit,bindLightbox,copyText}from"./js/ui.js";'
        'globalThis.ui={bindTheme,observeLit,bindLightbox,copyText};bindTheme();bindLightbox();observeLit(".ui-card")'
        '</script>'
    )

    def test_handwriting_candidate_replaces_only_confirmed_range(self):
        """The UI is provider-neutral; a controlled recognizer isolates editing behavior."""
        with sync_playwright() as playwright, gif_recorder.launch_chromium(
                playwright, extra=("--disable-gpu", "--disable-dev-shm-usage")) as browser:
            for width in (320, 1280):
                page = browser.new_page(viewport={"width": width, "height": 700})
                page.set_content(
                    '<input id="source" value="12.5 J"><section id="hand">'
                    '<div data-hand-target></div><span data-hand-selection></span>'
                    '<canvas data-hand-pad width="240" height="128" style="touch-action:none"></canvas>'
                    '<button data-hand-all>all</button><button data-hand-clear>clear</button>'
                    '<button data-hand-read>read</button><input data-hand-draft>'
                    '<button data-hand-confirm disabled>confirm</button><p data-hand-status></p></section>')
                page.add_script_tag(type="module", content=sourceslib.js_source("handwriting.js") + r"""
bindHandwriting(document.querySelector('#hand'),document.querySelector('#source'),
    async ({ink}) => ({text: ink.some(Boolean) ? '9' : ''}), {validate:s=>/^\d+$/.test(s)});
window.handReady=true;
""")
                page.wait_for_function("window.handReady")
                field = page.locator("#source")
                target = page.locator('[data-hand-target] button[data-start="1"]')
                target.click()
                pad = page.locator("[data-hand-pad]")
                box = pad.bounding_box()
                page.mouse.move(box["x"] + 20, box["y"] + 15)
                page.mouse.down()
                page.mouse.move(box["x"] + 40, box["y"] + 65, steps=10)
                page.mouse.up()
                page.locator("[data-hand-read]").click()
                draft, confirm = page.locator("[data-hand-draft]"), page.locator("[data-hand-confirm]")
                expect(draft).to_have_value("9")
                expect(field).to_have_value("12.5 J")
                draft.fill("9,2")
                confirm.click()
                expect(field).to_have_value("12.5 J")
                draft.fill("9")
                confirm.click()
                expect(field).to_have_value("19.5 J")
                target.click()
                page.mouse.move(box["x"] + 20, box["y"] + 15)
                page.mouse.down()
                page.mouse.move(box["x"] + 40, box["y"] + 65, steps=10)
                page.mouse.up()
                page.locator("[data-hand-read]").click()
                expect(draft).to_have_value("9")
                field.fill("20 J")
                expect(confirm).to_be_disabled()
                expect(field).to_have_value("20 J")
                page.close()

    def test_media_position_selects_every_lane_and_clears_without_a_clock(self):
        tracks = [studylib.media_frame_track([200, 300, 500]),
                  studylib.media_audio_track([{"note": "C4", "start_us": 200000, "duration_us": 300000}]),
                  {"id": "lf", "label": "左前", "clips": [
                      {"id": "on", "label": "接地", "start_us": 0, "duration_us": 350000}]}]
        times = [0, 199999, 200000, 349999, 350000, 500000, 999999, 1000000, 1000001, None, 0, 200000]
        with sync_playwright() as playwright, gif_recorder.launch_chromium(playwright) as browser:
            page = browser.new_page()
            page.set_content('<div id="host"></div>')
            page.add_script_tag(type="module", content=sourceslib.js_source("media-timeline.js")
                                + '\nwindow.timeline = createMediaTimeline(document.querySelector("#host"));')
            page.wait_for_function("() => !!window.timeline")
            page.evaluate("tracks => timeline.render(tracks, 1000000)", tracks)
            for at in times:
                with self.subTest(at=at):
                    expected = {} if at is None else studylib.media_timeline_at(
                        tracks, duration_us=1000000, position_us=min(at, 1000000))
                    self.assertEqual(page.evaluate("t => timeline.position(t)", at), expected)
                    self.assertEqual(page.locator('[aria-current=time]').count(), len(expected))
                    current = page.locator('[aria-current=time]').evaluate_all(
                        "els => Object.fromEntries(els.map(e => [e.closest('[data-track]').dataset.track, e.dataset.clip]))")
                    self.assertEqual(current, expected)
            page.evaluate("tracks => timeline.render(tracks, 1000000)", tracks[:1])
            self.assertEqual(page.evaluate("timeline.position(200000)"), {"video": "frame-1"})
            page.evaluate("timeline.clear()")
            self.assertEqual(page.evaluate("timeline.position(0)"), {})
            self.assertEqual(page.locator("[data-ui-media-timeline]").count(), 0)

    def test_page_option_follows_the_pages_own_theme_until_a_palette_is_chosen(self):
        """theme_switch_html(control="select", page_option=...): the palettes recolour only when picked; pageTheme() reports the page's own look."""
        from pswlib.theme import theme_switch_html
        html = (themelib.theme_switch_html(control='select', page_option='Mode')
                + '<script type="module">import{bindTheme,pageTheme}from"./js/ui.js";globalThis.ui={pageTheme};bindTheme()</script>')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'index.html').write_text(pagelib.render_document(trusted_html=html, css=bundled_css()), encoding='utf-8')
            write_js(root)
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = _KeptEngine(playwright.chromium).launch()
                    try:
                        page = browser.new_page(viewport={'width': 800, 'height': 600})
                        errors = []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.goto(f'{origin}/index.html')
                        body, pick = page.locator('body'), '[data-ui-theme-switch]'
                        expect(body).to_have_attribute('data-ui-theme', 'modern')          # the page's own theme, nothing chosen
                        self.assertEqual(page.input_value(pick), '')
                        self.assertIsNone(body.get_attribute('data-ui-theme-chosen'))
                        page.evaluate('ui.pageTheme("github-like")')                          # the page changed its own look
                        expect(body).to_have_attribute('data-ui-theme', 'github-like')
                        page.select_option(pick, 'purple')                                    # a visitor's palette wins over it
                        expect(body).to_have_attribute('data-ui-theme', 'purple')
                        expect(body).to_have_attribute('data-ui-theme-chosen', 'purple')
                        page.evaluate('ui.pageTheme("modern")')
                        expect(body).to_have_attribute('data-ui-theme', 'purple')
                        page.reload()                                                         # and is remembered
                        expect(body).to_have_attribute('data-ui-theme', 'purple')
                        self.assertEqual(page.input_value(pick), 'purple')
                        page.select_option(pick, '')                                          # back to the page's own theme, choice forgotten
                        expect(body).to_have_attribute('data-ui-theme', 'modern')
                        self.assertIsNone(body.get_attribute('data-ui-theme-chosen'))
                        self.assertIsNone(page.evaluate('localStorage.getItem("pswb-theme")'))
                        self.assertEqual(errors, [])
                    finally:
                        browser.close()

    def test_theme_lit_lightbox_and_copy_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'index.html').write_text(pagelib.render_document(trusted_html=self.PAGE, css=bundled_css()), encoding='utf-8')
            write_js(root)
            shutil.copyfile(ROOT / 'docs/brand/icon.png', root / 'a.png')
            shutil.copyfile(ROOT / 'docs/brand/favicon.png', root / 'b.png')
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = _KeptEngine(playwright.chromium).launch()
                    try:
                        page = browser.new_page(viewport={'width': 800, 'height': 600})
                        errors, external = [], []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('request', lambda r: external.append(r.url) if not r.url.startswith(origin + '/') else None)
                        page.goto(origin + '/index.html')
                        body = page.locator('body')
                        background = lambda: page.evaluate('getComputedStyle(document.body).backgroundColor')
                        # Theme: one stylesheet holds every theme, so the switch needs no reload; the choice is remembered.
                        expect(body).to_have_attribute('data-ui-theme', 'modern')
                        self.assertEqual(background(), 'rgb(13, 17, 23)')
                        page.select_option('#pick', 'green')
                        expect(body).to_have_attribute('data-ui-theme', 'green')
                        self.assertEqual(background(), 'rgb(237, 240, 236)')
                        page.reload()
                        expect(body).to_have_attribute('data-ui-theme', 'green')
                        self.assertEqual(page.input_value('#pick'), 'green')
                        # Lit: only what is on screen is marked, and the mark follows scrolling.
                        far = page.locator('#far')
                        expect(far).not_to_have_attribute('data-lit', '')
                        far.scroll_into_view_if_needed()
                        expect(far).to_have_attribute('data-lit', '')
                        page.evaluate('window.scrollTo(0, 0)')
                        expect(far).not_to_have_attribute('data-lit', '')
                        # Lightbox: opens, steps by key and by swipe, shuts on Escape, and locks page scroll while open.
                        dialog = page.locator('dialog.ui-lightbox')
                        expect(dialog).to_have_attribute('closedby', 'any')
                        expect(dialog).to_be_hidden()
                        page.click('[data-ui-lightbox] a >> nth=0')
                        expect(dialog).to_be_visible()
                        shown = lambda: page.evaluate('document.querySelector("dialog.ui-lightbox img").src.split("/").pop()')
                        self.assertEqual(shown(), 'a.png')
                        self.assertEqual(page.evaluate('getComputedStyle(document.body).overflow'), 'hidden')
                        page.keyboard.press('ArrowRight')
                        self.assertEqual(shown(), 'b.png')
                        box = dialog.bounding_box()
                        y = box['y'] + box['height'] / 2
                        page.mouse.move(box['x'] + 200, y)
                        page.mouse.down()
                        page.mouse.move(box['x'] + 100, y)
                        page.mouse.up()
                        self.assertEqual(shown(), 'a.png')
                        page.keyboard.press('Escape')
                        expect(dialog).to_be_hidden()
                        # Copy: without the async clipboard the hidden-textarea path runs and cleans up.
                        copied = page.evaluate('''async () => {
                            Object.defineProperty(navigator, "clipboard", {value: undefined});
                            document.execCommand = () => { globalThis.sent = document.activeElement.value; return true };
                            await ui.copyText("x<y&z");
                            return [globalThis.sent, document.querySelectorAll("textarea").length];
                        }''')
                        failures = page.evaluate("""async () => {
                            const results = [];
                            for (const exec of [undefined, () => false, () => {throw Error('disabled')}]) {
                                document.execCommand = exec;
                                let rejected = false;
                                try { await ui.copyText('failure') } catch { rejected = true }
                                results.push([rejected, document.querySelectorAll('textarea').length]);
                            }
                            return results;
                        }""")
                        self.assertEqual(failures, [[True, 0]] * 3)
                        self.assertEqual(copied, ['x<y&z', 0])
                        self.assertEqual(errors, [])
                        self.assertEqual(external, [])
                    finally:
                        browser.close()


@contextlib.contextmanager
def serve_pages(pages):
    """Write fixture pages and serve them through BrowserTestKit until the caller exits."""
    with tempfile.TemporaryDirectory() as directory:
        for name, html in pages.items():
            (Path(directory) / name).parent.mkdir(parents=True, exist_ok=True)
            (Path(directory) / name).write_text(html, encoding='utf-8')
        with serve_static(directory) as origin:
            yield origin


class ThemeWallBrowserTests(unittest.TestCase):
    """🎲 The random theme wall in Chromium: every cell reads and nothing overflows."""

    def test_random_theme_wall_reads_in_every_cell_without_overflow(self):
        with serve_pages({'wall.html': themelib.theme_wall_document(24)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 390, 'height': 844})
                    page.goto(origin + '/wall.html')
                    rows = page.evaluate('''() => [...document.querySelectorAll(".ui-wall-cell")].map(cell => {
                        const css = getComputedStyle(cell), muted = getComputedStyle(cell.querySelector(".ui-muted"));
                        const hex = c => "#" + c.match(/\\d+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, "0")).join("");
                        return {bg: hex(css.backgroundColor), fg: hex(css.color), muted: hex(muted.color), seed: cell.dataset.seed};
                    })''')
                    self.assertEqual(len(rows), 24)
                    for row in rows:
                        self.assertGreaterEqual(contrast_ratio(row['fg'], row['bg']), 7, row)
                        self.assertGreaterEqual(contrast_ratio(row['muted'], row['bg']), 4.5, row)
                    self.assertEqual(len({row['bg'] for row in rows}) > 18, True)
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 390)
                finally:
                    browser.close()


class DangerTokenBrowserTests(unittest.TestCase):
    """modern's --ui-danger is text (error messages, count badges), so it reads at 4.5:1 on the page and panel in every theme."""

    def test_danger_reads_on_the_page_and_the_panel_in_every_theme(self):
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        body = '<main class="ui-page"><div class="ui-panel" id="panel">panel</div></main>'
        with serve_pages({'danger.html': pagelib.render_document(trusted_html=body, title='Danger token', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 800, 'height': 600})
                    page.goto(origin + '/danger.html')
                    def colours():
                        return page.evaluate(
                            f"() => {{ const rgb = {RGB}, s = getComputedStyle(document.body);"
                            " return [rgb(s.getPropertyValue('--ui-danger')), rgb(s.backgroundColor),"
                            " rgb(getComputedStyle(document.getElementById('panel')).backgroundColor)] }")
                    for theme in (*THEMES, *CANDIDATE_THEMES):
                        page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                        danger, bg, panel = colours()
                        self.assertGreaterEqual(contrast_ratio(danger, bg), 4.5, (theme, 'bg', danger, bg))
                        self.assertGreaterEqual(contrast_ratio(danger, panel), 4.5, (theme, 'panel', danger, panel))
                    for scheme in ("dark", "light"):
                        page.emulate_media(color_scheme=scheme)
                        page.evaluate('t => document.body.dataset.uiTheme = t', "auto")
                        danger, bg, panel = colours()
                        self.assertGreaterEqual(contrast_ratio(danger, bg), 4.5, ("auto", scheme, "bg", danger, bg))
                        self.assertGreaterEqual(contrast_ratio(danger, panel), 4.5, ("auto", scheme, "panel", danger, panel))
                finally:
                    browser.close()


class ComponentStateBrowserTests(unittest.TestCase):
    """🧩 The component state samples (empty, error, very long title, 320px) on the front page and in a catalog: found by their ids, they read at 4.5:1,
    every control is 40px or more, and nothing is wider than the page or the sample's frame, at 320px and wider and in every theme."""
    CONTROL_SELECTOR = 'a, button, input, select, textarea, summary'
    LAYOUT = r"""({box, selector}) => {
        const root = document.querySelector(box), samples = [...root.querySelectorAll('[data-ui-component]')];
        // Product-specific direct size rule: labels and inline exceptions cannot stand in for a sample control.
        const direct = el => {
            const controls = [...el.querySelectorAll(selector)];
            return {count: controls.length, fits: controls.every(c => {
                const r = c.getBoundingClientRect(); return r.width >= 40 && r.height >= 40;
            })};
        };
        return {width: document.documentElement.scrollWidth, nav: direct(root.querySelector('nav')),
                samples: samples.map(el => { const frame = el.querySelector('.ui-state-frame'), r = frame.getBoundingClientRect();
                    return {id: el.id, component: el.dataset.uiComponent, state: el.dataset.uiState, uiWidth: el.dataset.uiWidth || null,
                            frame: r.width, overflow: frame.scrollWidth - frame.clientWidth, direct: direct(el)}; })};
    }"""

    def assert_quality(self, page, scope, identity, direct, *, text=False):
        from btklib.ui_contracts import check, validate

        self.assertGreaterEqual(direct['count'], 1, identity)
        self.assertTrue(direct['fits'], identity)
        tap = check(page, {'contract': 'tap_target', 'scope': 'css:' + scope, 'name': identity,
                           'selector': self.CONTROL_SELECTOR, 'min': 40}, touch=False)
        self.assertEqual(validate(tap), 'pass', tap)
        self.assertFalse(tap.get('not_checked'), tap)
        self.assertEqual(tap['counts'], {'total': direct['count'], 'observed': direct['count'],
                                         'skipped': 0, 'unchecked': 0}, tap)
        if text:
            contrast = check(page, {'contract': 'contrast', 'scope': 'css:' + scope, 'name': identity,
                                    'normal': 4.5, 'large': 4.5}, touch=False)
            self.assertEqual(validate(contrast), 'pass', contrast)
            self.assertFalse(contrast.get('not_checked'), contrast)
            self.assertGreaterEqual(contrast['counts']['observed'], 3, contrast)
            self.assertEqual(contrast['counts']['skipped'], 0, contrast)

    def assert_quality_faults(self, page):
        from btklib.ui_contracts import check, validate

        scope = 'css:#state-card-empty'
        button = page.locator('#state-card-empty button')
        style = button.get_attribute('style')
        for contract, props, expected in (
            ('contrast', {'color': 'transparent', '-webkit-text-fill-color': 'transparent'}, 'contrast_normal'),
            ('tap_target', {'width': '10px', 'height': '10px', 'min-width': '0', 'min-height': '0',
                            'padding': '0', 'border': '0', 'box-sizing': 'border-box'}, 'tap_target_size'),
        ):
            entry = {'contract': contract, 'scope': scope, 'name': 'intentional-' + contract}
            if contract == 'contrast':
                entry.update(normal=4.5, large=4.5)
            else:
                entry.update(selector=self.CONTROL_SELECTOR, min=40)
            try:
                button.evaluate('(e, props) => Object.entries(props).forEach(([k,v]) => e.style.setProperty(k,v,"important"))', props)
                result = check(page, entry, touch=False)
                self.assertEqual(validate(result), 'fail', result)
                self.assertIn(expected, [c['name'] for c in result['checks'] if not c['ok']], result)
            finally:
                button.evaluate('(e, s) => s === null ? e.removeAttribute("style") : e.setAttribute("style", s)', style)
            restored = check(page, entry, touch=False)
            self.assertEqual(validate(restored), 'pass', restored)

    def pages(self):
        return {'ui.html': (ROOT / 'ui.html').read_text(encoding='utf-8'),
                'states.html': partslib.catalog_document(sitelib.example_data('catalog-states'))}

    def test_parameter_choices_keep_their_selected_colors_in_light_and_dark_themes(self):
        from btklib.ui_contracts import check, validate

        fragment = partslib.parameter_controls_html(choices=[
            {'id': 'fluidized', 'label': '流動性ろ材 (エア循環)', 'value': 'fluidized', 'selected': True},
            {'id': 'roll', 'label': 'ロールろ材 (固定式)', 'value': 'roll'},
        ], title='ろ材の条件', id='parameters')
        body = '<main class="ui-page">' + fragment + '<button class="ui-button" id="ordinary">通常の操作</button></main>'
        pages = {f'{mode}-{theme}.html': pagelib.render_document(
            trusted_html=body, title='Parameter choice colors', theme=theme,
            css=bundled_css() if mode == 'bundle' else themelib.core_css(theme) + partslib.parameter_controls_css(),
        ) for mode in ('fragment', 'bundle') for theme in ('github-like', 'terminal')}
        colors = (f"e => {{ const rgb = {RGB}, s = getComputedStyle(e);"
                  "return {fg: rgb(s.color), bg: rgb(s.backgroundColor),"
                  "accent: rgb(s.getPropertyValue('--ui-accent')), base: rgb(s.getPropertyValue('--ui-bg'))}; }")
        with serve_pages(pages) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name in pages:
                        for width in (320, 1280):
                            with self.subTest(page=name, width=width):
                                page = browser.new_page(viewport={'width': width, 'height': 800})
                                try:
                                    self.assertTrue(page.goto(f'{origin}/{name}').ok)
                                    ordinary = page.locator('#ordinary').evaluate(colors)
                                    for selected in ('fluidized', 'roll'):
                                        # The caller owns the state; the static component owns how it reads.
                                        page.locator('#parameters button').evaluate_all(
                                            '(buttons, id) => buttons.forEach(b => b.setAttribute("aria-pressed", String(b.id === id)))', selected)
                                        for identity in ('fluidized', 'roll'):
                                            button = page.locator('#' + identity)
                                            expect(button).to_be_visible()
                                            observed = button.evaluate(colors)
                                            expected = (observed['base'], observed['accent']) if identity == selected else (ordinary['fg'], ordinary['bg'])
                                            self.assertEqual((observed['fg'], observed['bg']), expected, (name, width, identity, observed))
                                        report = check(page, {'contract': 'contrast', 'scope': 'css:#parameters .ui-params-choices',
                                                              'name': 'parameter-choices', 'normal': 4.5, 'large': 4.5}, touch=False)
                                        self.assertEqual(validate(report), 'pass', report)
                                        self.assertFalse(report.get('not_checked'), report)
                                        self.assertEqual(report['counts'], {'total': 2, 'observed': 2, 'skipped': 0, 'unchecked': 0}, report)
                                        self.assertEqual(page.locator('#ordinary').evaluate(colors), ordinary)
                                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                                finally:
                                    page.close()
                finally:
                    browser.close()

    def test_every_sample_reads_is_tappable_and_fits_at_320px_in_every_theme(self):
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        wanted = [(e['id'], e['component'], e['state'], None if e['width'] is None else str(e['width'])) for e in partslib.state_samples()]
        with serve_pages(self.pages()) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, anchor, box in (('ui.html', '#parts', '#states'), ('states.html', '', '.ui-catalog')):
                        for width in (320, 390, 1280):
                            page = browser.new_page(viewport={'width': width, 'height': 800})
                            try:
                                page.goto(f'{origin}/{name}{anchor}')
                                for theme in (*THEMES, *CANDIDATE_THEMES):
                                    with self.subTest(page=name, width=width, theme=theme):
                                        page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                        found = page.evaluate(self.LAYOUT, {'box': box, 'selector': self.CONTROL_SELECTOR})
                                        self.assertEqual([(s['id'], s['component'], s['state'], s['uiWidth']) for s in found['samples']], wanted)
                                        self.assertLessEqual(found['width'], width)
                                        self.assert_quality(page, box + ' nav', f'{name}/{theme}/nav', found['nav'])
                                        for sample in found['samples']:
                                            self.assertEqual(sample['overflow'], 0, sample['id'])
                                            self.assertLessEqual(sample['frame'], 320 if sample['uiWidth'] else width, sample['id'])
                                            self.assert_quality(page, '#' + sample['id'], f'{name}/{theme}/{sample["id"]}', sample['direct'], text=True)
                                        if name == 'ui.html' and width == 320 and theme == THEMES[0]:
                                            self.assert_quality_faults(page)
                            finally:
                                page.close()
                finally:
                    browser.close()

    def test_the_narrow_sample_is_exactly_320px_wide_where_there_is_room(self):
        with serve_pages(self.pages()) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, anchor in (('ui.html', '#parts'), ('states.html', '')):
                        page = browser.new_page(viewport={'width': 1280, 'height': 800})
                        try:
                            page.goto(f'{origin}/{name}{anchor}')
                            widths = page.evaluate('''() => [...document.querySelectorAll('[data-ui-state=narrow] .ui-state-frame')].map(f => Math.round(f.getBoundingClientRect().width))''')
                            self.assertEqual(widths, [320, 320, 320], name)
                        finally:
                            page.close()
                finally:
                    browser.close()


class CurlBrowserTests(unittest.TestCase):
    """📋 The request draft on the front page reads curl exactly like Python and never sends it."""

    def test_curl_in_the_page_reads_exactly_like_python_and_masks_credentials(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_pages import CURL_CASES, curl_fuzz_inputs
        from support import makimono_curl          # 📋 MAKIMONO's parser, vendored: the reference curl.js must equal
        mask_curl, parse_curl = makimono_curl.mask_curl, makimono_curl.parse_curl
        with serve_pages({'ui.html': (ROOT / 'ui.html').read_text(encoding='utf-8')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 800, 'height': 900})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    requests = []
                    page.goto(origin + '/ui.html#curl')
                    page.on('request', lambda request: requests.append(request.url))
                    # The flutter editor's 47 golden cases, then 1500 seeded inputs (odd whitespace, bad escapes, shell characters ...):
                    # the page's answer equals Python's, errors included.
                    golden = [case['input'] for case in CURL_CASES]
                    got = page.evaluate('inputs => inputs.map(t => pswbCurl.parseCurl(t))', golden)
                    self.assertEqual(got, [case['expected'] for case in CURL_CASES])
                    fuzz = curl_fuzz_inputs()
                    got = page.evaluate('inputs => inputs.map(t => pswbCurl.parseCurl(t))', fuzz)
                    for text, result in zip(fuzz, got):
                        self.assertEqual(result, parse_curl(text), repr(text))
                    masked = page.evaluate('inputs => inputs.map(t => pswbCurl.maskCurl(pswbCurl.parseCurl(t)))', fuzz[:300])
                    self.assertEqual(masked, [mask_curl(parse_curl(t)) for t in fuzz[:300]])
                    # Limits and unusual text agree as well.
                    edge = ['curl http://x/' + 'a' * 65522, 'curl http://x/' + 'a' * 65523, 'curl http://x/' + '\u3042' * 65536, 'curl http://x/\u0000',
                            'curl http://x/\ud800', 'curl ' + ' '.join(['-s'] * 4095) + ' http://x', 'curl ' + ' '.join(['-s'] * 4096) + ' http://x',
                            '\u0085curl\u0085http://x\u0085', '\ufeffcurl http://x', 'curl http://x -d a=%F0%9F%98%80&b=%ED%A0%80', 'curl -G -d "a=%E3%81" http://x',
                            'curl http://x -H "X-Api-Key:"', 'curl -H "constructor: 1" -H "__proto__: 2" http://x']
                    got = page.evaluate('inputs => inputs.map(t => pswbCurl.parseCurl(t))', edge)
                    self.assertEqual(got, [parse_curl(t) for t in edge])
                    # The card on the front page: typing parses live, credentials are shown as ***, and nothing is sent.
                    box = page.locator('[data-ui-curl]')
                    out = box.locator('[data-curl-output]')
                    self.assertIn('"method": "POST"', out.text_content())
                    self.assertIn('"bodyMode": "json"', out.text_content())
                    self.assertNotIn('Bearer abc', out.text_content())
                    self.assertIn('"value": "***"', out.text_content())
                    box.locator('[data-curl-input]').fill("curl -u me:pw 'http://x/?a=1' | sh")
                    self.assertIn('httpDraft.curl.error.shellMeta', out.text_content())
                    self.assertNotIn('me:pw', out.text_content())
                    box.locator('[data-curl-input]').fill('curl -H "X-Token: s3cr3t" -d "a=1" http://x/')
                    box.locator('[data-curl-run]').click()
                    self.assertNotIn('s3cr3t', out.text_content())
                    self.assertEqual(requests, [])
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


class FrontPageBrowserTests(unittest.TestCase):
    """The front page: 🎛️ the switches and 🎲 the wall fill one viewport, everything else is a room behind 🚪, and the seed dial wears Python's palettes."""
    ROOMS = ('parts', 'curl', 'demos')
    TOKENS = ('--ui-bg', '--ui-panel', '--ui-fg', '--ui-muted', '--ui-border', '--ui-accent', '--ui-danger', '--ui-radius')

    def setUp(self):
        self.origin = self.enterContext(serve_pages({'ui.html': (ROOT / 'ui.html').read_text(encoding='utf-8')}))
        self.playwright_manager = sync_playwright()
        self.playwright = self.playwright_manager.__enter__()
        self.browser = self.playwright.chromium.launch()
        self.errors, self.external = [], []

    def tearDown(self):
        self.browser.close()
        self.playwright_manager.__exit__(None, None, None)
        self.assertEqual(self.errors, [])
        self.assertEqual(self.external, [])

    def open(self, viewport=None, hash='', **options):
        page = self.browser.new_page(viewport=viewport or {'width': 390, 'height': 844}, **options)
        page.on('pageerror', lambda error: self.errors.append(str(error)))
        page.on('request', lambda r: self.external.append(r.url) if not r.url.startswith(self.origin + '/') else None)
        page.goto(f'{self.origin}/ui.html{hash}')
        return page

    def tokens(self, page):
        return page.evaluate('names => Object.fromEntries(names.map(n => [n, document.body.style.getPropertyValue(n)]))', list(self.TOKENS))

    def test_header_avatar_tracks_mouse_and_touch_then_returns_to_idle(self):
        page = self.open(has_touch=True)
        face = page.get_by_role('button', name='Blink', exact=True)
        eyes = face.locator('.ui-face-eyes')
        box = face.bounding_box()
        self.assertAlmostEqual(box['x'] + box['width'] / 2, page.viewport_size['width'] / 2, delta=1)
        page.mouse.move(12, 24)
        page.wait_for_function("parseFloat(document.querySelector('.ui-gaze').style.getPropertyValue('--gaze-x')) < 0")
        page.touchscreen.tap(370, 24)
        page.wait_for_function("parseFloat(document.querySelector('.ui-gaze').style.getPropertyValue('--gaze-x')) > 0")
        expect(face).not_to_have_attribute('data-looking', '')
        expect(face.locator('.ui-face-pupils')).to_have_css('animation-name', 'ui-gaze-wander')
        face.press('Enter')
        self.assertTrue(eyes.evaluate("el => el.getAnimations().some(a => !(a instanceof CSSAnimation))"))
        page.emulate_media(reduced_motion='reduce')
        page.mouse.move(100, 24)
        expect(face.locator('.ui-face-pupils')).to_have_css('transform', 'none')
        expect(eyes).to_have_css('animation-name', 'none')
        page.close()

    def test_header_avatar_keeps_short_touch_until_idle(self):
        page = self.open(has_touch=True)
        face = page.get_by_role('button', name='Blink', exact=True)
        # 🖱 Playwright's mouse starts at (0, 0) and Chromium may replay it as a pointermove after load, between the
        # touch and its frame (gaze −4.96 = looking at the corner). Park it where the touch lands, then rest (blur).
        page.mouse.move(page.viewport_size['width'] - 20, 24)
        face.evaluate("() => window.dispatchEvent(new Event('blur'))")
        expect(face).not_to_have_attribute('data-looking', '')
        # Deliver the whole non-hover touch sequence before requestAnimationFrame.
        face.evaluate("""face => {
          const root = document.documentElement;
          const touch = {pointerType: 'touch', isPrimary: true, clientX: innerWidth - 20, clientY: 24};
          face.dispatchEvent(new PointerEvent('pointerdown', {...touch, bubbles: true}));
          face.dispatchEvent(new PointerEvent('pointerup', {...touch, bubbles: true}));
          root.dispatchEvent(new PointerEvent('pointerleave', touch));
        }""")
        expect(face).to_have_attribute('data-looking', '')
        self.assertGreater(face.evaluate("face => parseFloat(face.style.getPropertyValue('--gaze-x'))"), 0)
        expect(face).not_to_have_attribute('data-looking', '')

        page.mouse.move(12, 24)
        expect(face).to_have_attribute('data-looking', '')
        page.evaluate("""() => document.documentElement.dispatchEvent(
            new PointerEvent('pointerleave', {pointerType: 'mouse', isPrimary: true})
        )""")
        self.assertIsNone(face.get_attribute('data-looking'))
        page.close()

    def test_the_switches_fill_the_viewport_and_the_rooms_wait_behind_the_door(self):
        for viewport in ({'width': 390, 'height': 844}, {'width': 1280, 'height': 800}):
            page = self.open(viewport)
            self.assertLessEqual(page.evaluate('document.documentElement.scrollHeight'), viewport['height'], viewport)   # one screen; the view scrolls inside
            view = page.locator('.ui-front-view')
            expect(view.locator('#try')).to_be_visible()
            expect(view.locator('#wall')).to_be_attached()
            box = view.bounding_box()
            self.assertGreaterEqual(box['height'], viewport['height'] - 48, viewport)                                      # all but the 48px bar
            self.assertGreaterEqual(box['width'], viewport['width'], viewport)
            for room in self.ROOMS:
                expect(page.locator(f'#{room}')).to_be_hidden()
            page.click('.ui-front-bar a[href="#rooms"]')                                                                    # 🚪
            expect(page.locator('#rooms')).to_be_visible()
            for room in self.ROOMS:
                page.goto(f'{self.origin}/ui.html#rooms')
                page.click(f'#rooms a[href="#{room}"]')
                expect(page.locator(f'#{room}')).to_be_visible()
                expect(page.locator('#rooms')).to_be_hidden()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollHeight'), viewport['height'])
                page.click(f'.ui-room:has(#{room}) .ui-room-bar a[href="#"]')                                               # ✖️ back to the switches
                expect(page.locator(f'#{room}')).to_be_hidden()
                self.assertEqual(page.evaluate('location.hash'), '')
            page.close()

    def test_every_room_opens_from_its_link_alone_and_without_script(self):
        page = self.open(hash='#demos', java_script_enabled=False)
        for room in self.ROOMS:
            page.goto(f'{self.origin}/ui.html#{room}')
            expect(page.locator(f'#{room}')).to_be_visible()
        page.goto(f'{self.origin}/ui.html')
        expect(page.locator('#try')).to_be_visible()
        expect(page.locator('#demos')).to_be_hidden()
        page.close()

    def test_the_seed_dial_wears_the_palette_python_draws_for_that_seed(self):
        import pysaiyanweboo
        page = self.open(hash='#try')
        expect(page.locator('[data-ui-seed-out]')).to_have_text('–')
        self.assertEqual(self.tokens(page), {name: '' for name in self.TOKENS})                                          # no seed: the named theme rules
        for seed in (7, 0, 99, 3):
            page.locator('[data-ui-seed]').fill(str(seed))
            self.assertEqual(self.tokens(page), themelib.random_theme(seed), seed)
            expect(page.locator('[data-ui-seed-out]')).to_have_text(str(seed))
            expect(page.locator('body')).to_have_attribute('data-ui-seeded', str(seed))
            bg = themelib.random_theme(seed)['--ui-bg']
            self.assertEqual(page.evaluate('getComputedStyle(document.body).backgroundColor'),
                             'rgb(%d, %d, %d)' % tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)))                       # the page really repaints
        page.reload()                                                                                                       # remembered in this browser
        self.assertEqual(self.tokens(page), themelib.random_theme(3))
        expect(page.locator('[data-ui-seed]')).to_have_value('3')
        page.check('input[name="ui-theme"][value="green"]')                                                                 # a named theme takes over
        self.assertEqual(self.tokens(page), {name: '' for name in self.TOKENS})
        expect(page.locator('[data-ui-seed-out]')).to_have_text('–')
        self.assertIsNone(page.evaluate('localStorage.getItem("pswb-seed")'))
        expect(page.locator('body')).not_to_have_attribute('data-ui-seeded', re.compile('.'))
        page.locator('[data-ui-seed]').fill('12')
        page.click('[data-ui-seed-off]')                                                                                    # ✖️
        self.assertEqual(self.tokens(page), {name: '' for name in self.TOKENS})
        page.close()

    def test_the_bar_dice_rolls_a_seed_and_a_wall_cell_is_picked_by_a_tap(self):
        import pysaiyanweboo
        page = self.open()
        page.evaluate('Math.random = () => 0.5')
        page.click('.ui-front-bar [data-ui-seed-roll]')                                                                     # 🎲 on the main page: floor(0.5 * 100)
        self.assertEqual(self.tokens(page), themelib.random_theme(50))
        bg = themelib.random_theme(50)['--ui-bg']
        self.assertEqual(page.evaluate('getComputedStyle(document.querySelector(".ui-front")).backgroundColor'),
                         'rgb(%d, %d, %d)' % tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)))
        page.goto(f'{self.origin}/ui.html#wall')
        page.click('.ui-wall-cell[data-seed="5"] h3')
        self.assertEqual(self.tokens(page), themelib.random_theme(5))
        expect(page.locator('.ui-wall-cell[data-picked]')).to_have_count(1)
        expect(page.locator('.ui-wall-cell[data-seed="5"]')).to_have_attribute('data-picked', '')
        page.click('.ui-wall-cell[data-seed="11"] h3')
        expect(page.locator('.ui-wall-cell[data-seed="11"]')).to_have_attribute('data-picked', '')
        expect(page.locator('.ui-wall-cell[data-picked]')).to_have_count(1)
        page.close()


class GeneratedSiteBrowserTests(unittest.TestCase):
    def test_generated_front_page_works_offline_without_external_modules(self):
        from pswlib.site import write_site
        with tempfile.TemporaryDirectory() as directory:
            write_site(directory)
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto((Path(directory) / 'ui.html').as_uri() + '#try')
                    page.check('input[name="ui-theme"][value="green"]')
                    expect(page.locator('body')).to_have_attribute('data-ui-theme', 'green')
                    page.goto((Path(directory) / 'ui.html').as_uri() + '#curl')
                    page.locator('[data-curl-input]').fill('curl http://local/offline')
                    expect(page.locator('[data-curl-output]')).to_contain_text('local/offline')
                    self.assertTrue(page.locator('img').first.evaluate('e => e.complete && e.naturalWidth > 0'))
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


class CatalogBrowserTests(unittest.TestCase):
    """The same data adapter works at project subpaths and with JavaScript off."""

    def test_catalog_native_navigation_and_disclosure(self):
        from pswlib.site import example_data
        from pswlib.parts import catalog_document
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('catalog-report', 'catalog-projects'):
                output = root / 'project' / name
                output.mkdir(parents=True)
                spec = example_data(name)
                spec['items'][0]['links'] = [{'label': 'Local evidence', 'href': './evidence.txt'}]
                (output / 'index.html').write_text(catalog_document(spec), encoding='utf-8')
                (output / 'evidence.txt').write_text('fixture evidence', encoding='utf-8')
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        for name in ('catalog-report', 'catalog-projects'):
                            for width in (390, 1440):
                                for transport in ('file', 'http'):
                                    with self.subTest(name=name, width=width, transport=transport):
                                        context = browser.new_context(java_script_enabled=False,
                                                                      viewport={'width': width, 'height': 844})
                                        try:
                                            page = context.new_page()
                                            errors, external = [], []
                                            page.on('pageerror', lambda error: errors.append(str(error)))
                                            page.on('request', lambda request: external.append(request.url)
                                                    if not request.url.startswith((origin + '/', 'file://')) else None)
                                            path = f'/project/{name}/index.html'
                                            url = (root / path.lstrip('/')).as_uri() if transport == 'file' else origin + path
                                            page.goto(url)
                                            expect(page.locator('article')).to_have_count(2)
                                            expect(page.locator('script')).to_have_count(0)
                                            nav = page.locator('nav a')
                                            nav.nth(0).click()
                                            first = page.url
                                            nav.nth(1).click()
                                            second = page.url
                                            self.assertNotEqual(first, second)
                                            page.go_back()
                                            self.assertEqual(page.url, first)
                                            page.go_forward()
                                            self.assertEqual(page.url, second)
                                            nav.nth(0).click()
                                            summary = page.locator('summary').first
                                            disclosure = page.locator('details').first
                                            summary.focus()
                                            page.keyboard.press('Enter')
                                            expect(disclosure).to_have_attribute('open', '')
                                            page.keyboard.press('Enter')
                                            expect(disclosure).not_to_have_attribute('open', '')
                                            summary.click()
                                            expect(disclosure).to_have_attribute('open', '')
                                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                                            evidence = Path('build/gradio-dom')
                                            evidence.mkdir(parents=True, exist_ok=True)
                                            if transport == 'http':
                                                page.screenshot(path=str(evidence / f'{name}-{width}.png'), full_page=True)
                                            page.get_by_role('link', name='Local evidence', exact=True).click()
                                            self.assertTrue(page.url.endswith('/project/' + name + '/evidence.txt'))
                                            self.assertIn('fixture evidence', page.locator('body').inner_text())
                                            self.assertEqual(errors, [])
                                            self.assertEqual(external, [])
                                        finally:
                                            context.close()
                    finally:
                        browser.close()


class RepositoryDiagnosticsBrowserTests(unittest.TestCase):
    """repository_diagnostics_page(): the page every repository publishes (markdown already calls it). One GET of the JSON beside it
    fills the metadata card, the resolver summary and one card per observation; a javascript: URL stays text; a missing JSON says so."""

    def test_the_page_reads_its_json_once_and_fills_three_slots(self):
        import json
        from pswlib.diagnostics import repository_diagnostics_page
        record = json.loads((ROOT / 'tests' / 'fixtures' / 'repository_metadata_v1.json').read_text(encoding='utf-8'))
        payload = {'metadata': record, 'resolver': {'auth': 'anonymous', 'status': 'ok', 'observations': [
            {'kind': 'repository', 'status': 'public', 'http_status': 200, 'url': 'https://github.com/myon-bioinformatics/Ironmate'},
            {'kind': 'pages', 'status': 'missing', 'http_status': None, 'url': 'javascript:alert(1)'}]}}
        page = repository_diagnostics_page('myon-bioinformatics/Ironmate', icon=None, favicon=None)
        with serve_pages({'repository-diagnostics.html': page, 'repository-diagnostics.json': json.dumps(payload),
                                                  'broken.html': page.replace('mount(document, "./repository-diagnostics.json")', 'mount(document, "./missing.json")', 1)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 390, 'height': 844})
                    errors, gets = [], []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('request', lambda request: request.url.endswith('.json') and gets.append(request.url.rsplit('/', 1)[1]))
                    page.goto(origin + '/repository-diagnostics.html')
                    expect(page.locator('#summary')).to_have_text('Auth: anonymous · Status: ok')
                    expect(page.locator('.repo-diagnostics__repository')).to_have_text('myon-bioinformatics/Ironmate')
                    expect(page.locator('#observations .ui-card')).to_have_count(2)
                    self.assertEqual(page.locator('#observations a').get_attribute('href'), 'https://github.com/myon-bioinformatics/Ironmate')
                    expect(page.locator('#observations span')).to_have_text('javascript:alert(1)')
                    self.assertEqual(gets, ['repository-diagnostics.json'])
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    page.goto(origin + '/broken.html')
                    expect(page.locator('#summary')).to_have_text('Diagnostics could not be loaded.')
                    expect(page.locator('#observations .ui-card')).to_have_count(0)
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


def runbook_showcase():
    """olnm's guide as PSWB data: one section per way to run it, a runbook in each (the shape Component Ops' steps take too)."""
    fetch = {'id': 'file', 'title': 'olnm.py を用意する', 'command': 'mkdir -p "$HOME/.local/share/olnm"\ncurl -fL https://example.invalid/olnm.py -o "$HOME/.local/share/olnm/olnm.py"',
             'expect': 'ダウンロードが成功する。', 'needs': 'Python 3.12 以降、curl。', 'trouble': {'seen': 'curl: command not found', 'fix': 'curl を入れて再実行。'}}
    run = {'id': 'run', 'title': 'uv で実行する', 'command': 'uv run --no-project "$OLNM_PY" calc 6 mul 7', 'expect': '42（終了コード 0）'}
    call = {'id': 'call', 'title': 'Python から関数を呼ぶ', 'command': "python3 -c 'import olnm, sys; sys.exit(olnm.calculate(\"6\", \"mul\", \"7\"))'", 'expect': '42'}
    return {'schema': SHOWCASE_SCHEMA, 'id': 'guide', 'title': '利用・検証ガイド', 'themes': True, 'sections': [
        {'id': 'uvfile', 'label': 'uv run', 'icon': 'info', 'heading': 'uv でファイル実行', 'lead': 'ツール登録せず、保存したファイルを実行します。',
         'notice': {'text': '記録はこのブラウザ内に保存されます。JSON で控えを保存できます。', 'tone': 'warn', 'title': '記録'},
         'stats': [['手順', 2], ['方法', 2]], 'steps': {'key': 'guide/uvfile', 'source': 'abc1234', 'steps': [fetch, run]}},
        {'id': 'python', 'label': 'Python', 'icon': 'info', 'heading': 'Python ワンライナー', 'steps': {'key': 'guide/python', 'source': 'abc1234', 'steps': [call]}}]}


class RunbookBrowserTests(unittest.TestCase):
    """steps_html() in a showcase: sections switch without a reload, 📋 copies a command, a step's state is kept in this browser, shown on
    its card and filterable, and a JSON from another version comes back with its states reset. ``PSWB_GIFS`` keeps component-steps.gif."""

    def test_copy_record_filter_and_reload_on_a_phone(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import json
        with serve_pages({'guide.html': showcase_document(runbook_showcase())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    context = browser.new_context(viewport={'width': 392, 'height': 760}, accept_downloads=True)
                    context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=origin)
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/guide.html')
                    cam = gif_recorder.GifCamera(page)
                    cards = page.locator('#steps-guide-uvfile-list .ui-step')
                    expect(cards).to_have_count(2)
                    expect(page.locator('.ui-callout[data-tone="warn"]')).to_contain_text('記録')
                    cam.hold(500)
                    # 📋 copy: the command lands on the clipboard and the button says so
                    first = cards.nth(0)
                    first.locator('[data-ui-copy]').click()
                    expect(first.locator('[data-ui-copy]')).to_have_text('コピー済み')
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), 'mkdir -p "$HOME/.local/share/olnm"\ncurl -fL https://example.invalid/olnm.py -o "$HOME/.local/share/olnm/olnm.py"')
                    cam.hold(400)
                    # a record: the state moves to the card's tag and to data-status, the note is kept
                    first.locator('select[data-ui-status]').select_option('doing')
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('着手中')
                    expect(first).to_have_attribute('data-status', 'doing')
                    first.locator('select[data-ui-status]').select_option('pass')
                    first.locator('textarea').first.fill('42')
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('完了')
                    self.assertEqual(first.get_attribute('data-status'), 'pass')
                    cam.hold(500)
                    # the state filter and the search
                    page.locator('#steps-guide-uvfile-state').select_option('pass')
                    expect(page.locator('#steps-guide-uvfile-list .ui-step:visible')).to_have_count(1)
                    cam.hold(400)
                    page.locator('#steps-guide-uvfile-state').select_option('')
                    page.locator('#steps-guide-uvfile-search').fill('uv run')
                    expect(page.locator('#steps-guide-uvfile-list .ui-step:visible')).to_have_count(1)
                    page.locator('#steps-guide-uvfile-search').fill('')
                    cam.hold(300)
                    # no horizontal scroll on a phone, also with the long command
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    # another section without a reload, then a reload keeps the record
                    page.locator('.ui-bottom-nav label', has_text='Python').click()
                    expect(page.locator('#steps-guide-python-list .ui-step')).to_be_visible()
                    expect(page.locator('#steps-guide-uvfile-list')).to_be_hidden()
                    cam.hold(500)
                    page.reload()
                    first = page.locator('#steps-guide-uvfile-list .ui-step').nth(0)
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('完了')
                    expect(first.locator('textarea').first).to_have_value('42')
                    # JSON out (with the source) and a file from another version back in: states reset, notes kept, the message says so
                    with page.expect_download() as info:
                        page.locator('#steps-guide-uvfile [data-ui-export]').click()
                    saved = json.loads(Path(info.value.path()).read_text(encoding='utf-8'))
                    self.assertEqual((saved['schema'], saved['source'], saved['drafts']['guide/uvfile:file:status']), ('pswb-drafts/1', 'abc1234', 'pass'))
                    other = Path(tempfile.mkdtemp()) / 'other.json'
                    other.write_text(json.dumps({**saved, 'source': 'fff0000'}), encoding='utf-8')
                    page.locator('#steps-guide-uvfile input[type=file][data-ui-import]').set_input_files(str(other))
                    expect(page.locator('#steps-guide-uvfile [data-ui-records-message]')).to_have_text('別の版の記録を読み込み、状態を戻しました。')
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('調査中')
                    expect(first.locator('textarea').first).to_have_value('42')
                    cam.hold(800)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-steps'])['component-steps'].write_bytes(gif)
                finally:
                    browser.close()


    def test_a_guide_tab_pulldown_and_steps_that_really_ran(self):
        """🔬 The runbook page block in a 🔬 検証結果 tab: the pulldown shows one way to run at a time and is kept over a reload, and the
        steps run_steps executed show their real output (✅ and ❌). ``PSWB_GIFS`` keeps page-verify-guide.gif."""
        from pswlib.runbook import run_steps
        from pswlib.page import PAGE_SCHEMA, page_document
        step = lambda i, t, c, **k: {'id': i, 'title': t, 'command': c, **k}
        spec = {'schema': pagelib.PAGE_SCHEMA, 'title': '🔬 検証結果', 'blocks': [{'type': 'tabs', 'tabs': [
            {'label': '🎞 GIF', 'blocks': [{'type': 'text', 'text': 'demo'}]},
            {'label': '🔬 検証結果', 'blocks': [{'type': 'runbook', 'id': 'demo', 'layout': 'side', 'notice': 'ブラウザからは実行しません。',
             'env': {'options': [{'label': '🐧 Linux（bash）', 'note': 'bash のターミナルで実行します。'}, {'label': '🪟 Windows', 'note': 'WSL の bash で実行します。'}]},
             'books': [
                {'label': '🐍 python', 'intro': 'python で直接', 'runbook': {'key': 'demo/python', 'steps': [
                    step('ver', '版を見る', 'python3 -c "import sys; print(sys.version_info[0])"', expect='3', expect_stdout_contains='3', run=True),
                    step('bad', '失敗を見る', 'echo nope >&2; exit 2', run=True),
                    step('net', 'ネットが要る', 'curl -fsS https://example.invalid')]}},
                {'label': '⚡ uv', 'runbook': {'key': 'demo/uv', 'steps': [
                    step('env', '出力を確認', 'printf ready', run=True),
                    step('uv', 'uv で動かす', 'uv run x.py', needs='uv')]}}]}]}]}]}
        # A guide may also give the full commit outside the runbook, as in olnm's evidence note.
        spec['blocks'][0]['tabs'][1]['blocks'].append(
            {'type': 'section', 'title': '根拠', 'blocks': [{'type': 'text', 'muted': True, 'text': 'a' * 40}]})
        with serve_pages({'guide.html': pagelib.page_document(run_steps(spec, cwd=ROOT))}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/guide.html')
                    cam = gif_recorder.GifCamera(page)
                    page.get_by_text('🔬 検証結果', exact=True).last.click()
                    python, uv = (page.locator(f'section[data-ui-choice-panel="runbook-demo"][data-ui-choice-value="{i}"]') for i in (0, 1))
                    results = page.locator('.ui-results')
                    expect(results.locator('.ui-output')).to_have_text(['3', 'nope', 'ready'])
                    expect(results.locator('[data-ran="fail"] summary')).to_contain_text('❌ exit 2')
                    expect(results.locator('.ui-output').last).to_be_visible()
                    expect(page.locator('.ui-runbook input[type=search], .ui-runbook [data-ui-filter-status]')).to_have_count(0)
                    expect(python).to_be_hidden()
                    expect(uv).to_be_hidden()
                    cam.hold(1600)
                    page.set_viewport_size({'width': 320, 'height': 760})
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    reopen = page.locator('.ui-reproduce > summary')
                    reopen.click()
                    expect(python).to_be_visible()
                    expect(uv).to_be_hidden()
                    expect(page.locator('.ui-runbook .ui-ran')).to_have_count(0)
                    expect(python.locator('#steps-demo-python-net')).to_be_visible()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    page.set_viewport_size({'width': 392, 'height': 760})
                    record = python.locator('#steps-demo-python-ver-status')
                    expect(record).to_be_hidden()
                    python.locator('#steps-demo-python-ver details > summary').click()
                    record.select_option('block')
                    expect(results.locator('[data-ran="pass"] .ui-output').first).to_have_text('3')
                    python.locator('#steps-demo-python-ver details > summary').click()
                    reopen.evaluate("e => e.scrollIntoView()")
                    cam.hold(1200)
                    page.locator('#runbook-demo-choice').select_option('1')
                    expect(uv).to_be_visible()
                    expect(python).to_be_hidden()
                    expect(results.locator('[data-ran="fail"] .ui-output')).to_be_visible()
                    cam.hold(1000)
                    page.reload()
                    page.get_by_text('🔬 検証結果', exact=True).last.click()
                    expect(results.locator('.ui-output')).to_have_text(['3', 'nope', 'ready'])
                    reopen.click()
                    expect(page.locator('#runbook-demo-choice')).to_have_value('1')
                    expect(uv).to_be_visible()
                    expect(python).to_be_hidden()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    page.locator('#runbook-demo-choice').select_option('0')
                    expect(python).to_be_visible()
                    expect(record).to_have_value('block')
                    # 🧭 環境: its note follows the pulldown and is kept over a reload
                    note = page.locator('[data-ui-choice-panel="runbook-demo-env"]')
                    expect(note.nth(0)).to_be_visible()
                    expect(note.nth(1)).to_be_hidden()
                    page.locator('#runbook-demo-env').select_option('1')
                    expect(note.nth(1)).to_have_text('WSL の bash で実行します。')
                    expect(note.nth(0)).to_be_hidden()
                    cam.hold(500)
                    # a phone: one column, the pulldowns above the steps; a wide screen: a sticky column beside them
                    side, main = page.locator('.ui-runbook-side'), page.locator('.ui-runbook-main')
                    self.assertLess(side.bounding_box()['y'] + side.bounding_box()['height'], main.bounding_box()['y'] + 1)
                    page.set_viewport_size({'width': 1024, 'height': 760})
                    self.assertLess(side.bounding_box()['x'] + side.bounding_box()['width'], main.bounding_box()['x'])
                    self.assertEqual(side.evaluate('e => getComputedStyle(e).position'), 'sticky')
                    page.mouse.wheel(0, 600)
                    page.wait_for_timeout(200)
                    self.assertGreaterEqual(side.bounding_box()['y'], 0)                          # still on screen after scrolling
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    page.set_viewport_size({'width': 392, 'height': 760})                         # the GIF keeps the phone's frame
                    page.evaluate('scrollTo(0, 0)')
                    cam.hold(800)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['page-verify-guide'])['page-verify-guide'].write_bytes(gif)
                finally:
                    browser.close()


    def test_overlay_loads_published_assets_and_reports_broken_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            guide = root / "日本語 guide"
            guide.mkdir()
            assets = root / "assets"
            assets.mkdir()
            css = "main { margin-left: 72px }"
            (assets / "guide.css").write_text(css, encoding="utf-8")
            (assets / "entry.mjs").write_text(
                'import {title} from "./title.mjs"; document.querySelector("h1").textContent = title;', encoding="utf-8")
            (assets / "title.mjs").write_text('export const title = "Ready";', encoding="utf-8")
            (assets / "icon.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24"/>', encoding="utf-8")
            body = '<main><h1>Ready</h1><img src="../assets/icon.svg"></main>'
            model = f'<title>Ready</title><style>{css}</style>{body}'
            actual = ('<title>Ready</title><link rel="stylesheet" href="../assets/guide.css">'
                      '<script type="module" src="../assets/entry.mjs"></script>' + body.replace(">Ready<", ">Loading<"))
            page = guide / "index.html"
            page.write_text(actual, encoding="utf-8")
            from btk import serve_static
            with mock.patch('btk.serve_static', wraps=serve_static) as fixture_server:
                self.assertEqual(guidelib.page_overlay(model, page, site_root=root, widths=(360,)), [])
                fixture_server.assert_called_once_with(root)
            (assets / "icon.svg").unlink()  # same missing image on both sides
            (assets / "guide.css").unlink()
            (assets / "title.mjs").unlink()  # transitive module request
            (assets / "broken.png").write_bytes(b"invalid PNG with HTTP 200")
            (assets / "bad.txt").write_text("export default 1;", encoding="utf-8")
            page.write_text(actual + '<img src="../assets/broken.png"><script type="module" src="../assets/bad.txt"></script>'
                            '<script>throw new Error("guide startup failed")</script>', encoding="utf-8")
            findings = "\n".join(guidelib.page_overlay(model, page, site_root=root, widths=(360,)))
            for expected in ("型 ⚠️ 資産 HTTP 404 /assets/icon.svg", "実物 ⚠️ 資産 HTTP 404 /assets/icon.svg",
                             "実物 ⚠️ 資産 HTTP 404 /assets/guide.css", "実物 ⚠️ 資産 HTTP 404 /assets/title.mjs",
                             "実物 ⚠️ 資産 画像を読み込めない /assets/broken.png", "実物 ⚠️ 資産 resource load /assets/bad.txt"):
                self.assertIn(expected, findings)
            self.assertRegex(findings, r"360px 実物 ⚠️ JavaScript [^\n]*guide startup failed")

    def test_the_guide_lies_on_its_model_and_a_moved_part_does_not(self):
        """🧪 guide_site's overlay at 360 and 1280 px: a guide whose 機能全一覧 is a long table of English docstrings still speaks its
        own Japanese and opens its 🧩 with 📥 取得 · ▶️ 実行 (written the other way round: guide_site places them), so its 型 (guide_model)
        lies on it — ✅ 重なる, with a picture each. The same page with its badges moved below the tabs, its language said to be English
        and ▶️ under another name does not: 🌐 🧱 🏷 📐, and the picture carries red boxes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'widget.py').write_text('\n'.join(f'def thing_{i}():\n    """Return the thing with a rather long English explanation."""\n'
                                                      for i in range(40)), encoding='utf-8')
            spec = {'schema': pagelib.PAGE_SCHEMA, 'title': 'Widget 利用ガイド', 'description': '小さな道具の使い方と確かめ方。', 'blocks': [
                {'type': 'badges', 'items': ['🐍 Python 3.12+', '📦 uv']},
                {'type': 'tabs', 'id': 'guide', 'tabs': [{'label': '🎞 GIF デモ', 'blocks': [{'type': 'text', 'text': 'まだありません。'}]},
                                                         {'label': '🧩 機能一覧', 'blocks': [  # ▶️ before 📥: guide_site places them
                    {'type': 'section', 'title': '▶️ 実行', 'blocks': [{'type': 'text', 'text': 'uv run widget.py'}]},
                    {'type': 'section', 'title': '📥 取得', 'blocks': [{'type': 'text', 'text': 'git clone https://example.com/widget'}]}]}]},
                {'type': 'section', 'title': '🔗 リンク', 'blocks': [{'type': 'links', 'items': [{'label': '📖 README', 'href': 'https://example.com/'}]}]}]}
            (root / 'guide.page.json').write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            written = guidelib.guide_site(root / 'guide.page.json', root / 'site', repository='example/widget', root=root,
                                    features=[root / 'widget.py'], overlay=root / 'overlay')
            self.assertIn(root / 'overlay' / 'overlay.md', written)
            self.assertEqual((root / 'overlay' / 'overlay.md').read_text(encoding='utf-8'), '## 🧪 型 × 実物: Widget 利用ガイド\n\n✅ 重なる\n')
            for width in (360, 1280):
                self.assertTrue((root / 'overlay' / f'overlay-{width}.png').read_bytes().startswith(b'\x89PNG'))
            built = (root / 'site' / 'index.html').read_text(encoding='utf-8')
            self.assertIn('<html lang="ja"', built)
            badges = re.search(r'<p class="ui-badges">.*?</p>', built)[0]
            moved = built.replace(badges, '', 1).replace('<section class="ui-panel">', badges + '<section class="ui-panel">', 1)
            moved = moved.replace('<html lang="ja"', '<html lang="en"', 1).replace('data-ui-chrome lang="ja"', 'data-ui-chrome lang="en"', 1)
            moved = moved.replace('<h2>▶️ 実行</h2>', '<h2>▶️ よく使うコマンド</h2>', 1)
            found = guidelib.page_overlay(guidelib.guide_model(spec, 'example/widget'), moved, widths=(360,), pictures=root / 'moved')
            said = ' | '.join(found)
            self.assertLess(built.index('<h2>📥 取得</h2>'), built.index('<h2>▶️ 実行</h2>'))
            for mark in ('360px 🌐 言語 型 ja · 実物 en', '360px 🧱 並び', '🏷 tab 型「🧩 機能一覧」· 実物「🧩 Features」', '📐 tab',
                         '🏷 section 型「▶️ 実行」· 実物「▶️ よく使うコマンド」'):
                self.assertIn(mark, said)
            width, height, rgba = studio.studio_png_decode((root / 'moved' / 'overlay-360.png').read_bytes())
            red = sum(1 for i in range(0, len(rgba), 4) if rgba[i] > 200 and rgba[i + 1] < 80 and rgba[i + 2] < 80)
            self.assertGreater(red, 200)


    def test_guide_overlay_keeps_optional_runbook_actions_out_of_shared_navigation(self):
        # The model keeps the verification tab but omits its interactive records.
        spec = {"schema": pagelib.PAGE_SCHEMA, "title": "Widget", "blocks": [
            {"type": "tabs", "id": "guide", "tabs": [
                {"label": "🧩 機能一覧", "blocks": [
                    {"type": "section", "title": "📥 取得", "blocks": [{"type": "text", "text": "Get"}]},
                    {"type": "section", "title": "▶️ 実行", "blocks": [{"type": "text", "text": "Run"}]}]},
                {"label": "🔬 検証ガイド", "blocks": [
                    {"type": "runbook", "id": "check", "books": [
                        {"label": "Check", "runbook": {"key": "guide/check", "steps": [
                            {"id": "check", "title": "Check", "command": "python --version"}]}}]}]}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "page.json"
            source.write_text(json.dumps(spec), encoding="utf-8")
            guidelib.guide_site(source, root / "site", repository="example/widget", features=["-"])
            actual = root / "site" / "index.html"
            effective = json.loads(actual.with_name("guide.page.json").read_text(encoding="utf-8"))
            model = guidelib.guide_model(effective, "example/widget")
            self.assertIn('data-chrome-io', actual.read_text(encoding="utf-8"))
            self.assertEqual(guidelib.page_overlay(model, actual, widths=(320, 360, 1280)), [])

    def test_the_overlay_loads_the_published_assets_at_the_same_document_url(self):
        """Both pages load real relative CSS, images and module imports over HTTP, including an authored base href.
        The model gets the actual page's URL without writing into the published tree; browser storage stays isolated."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'public root'
            guide = root / '手引き #?'
            assets, shared = guide / 'assets', root / 'shared'
            assets.mkdir(parents=True)
            shared.mkdir()
            png = studio.studio_png_encode(16, 8, bytes([32, 128, 64, 255]) * 128)
            (assets / 'local.png').write_bytes(png)
            (shared / 'root.png').write_bytes(png)
            (shared / 'color.css').write_text('main { padding-left: 16px; color: rgb(12, 34, 56); }', encoding='utf-8')
            (shared / 'label.js').write_text('export const label = "assets loaded";', encoding='utf-8')
            (assets / 'panel.css').write_text('@import "../../shared/color.css"; #asset-image { width: 32px; height: 16px; }', encoding='utf-8')
            (assets / 'main.js').write_text('''import {label} from "../../shared/label.js";
                document.querySelector("#status").textContent = label;
                globalThis.overlayPrevious = localStorage.getItem("overlay-fixture");
                localStorage.setItem("overlay-fixture", "visited");''', encoding='utf-8')
            entry = guide / 'index.html'
            read = guidelib.overlay_frame

            for base in (False, True):
                with self.subTest(base=base):
                    prefix, parent = ('', '../../') if base else ('./assets/', '../')
                    html = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Asset guide</title>'
                            + ('<base href="./assets/">' if base else '')
                            + f'<link rel="stylesheet" href="{prefix}panel.css"><script type="module" src="{prefix}main.js"></script>'
                            + f'</head><body><main><h1>Asset guide</h1><img id="asset-image" src="{prefix}local.png">'
                            + f'<img id="parent-image" src="{parent}shared/root.png"><img id="root-image" src="/shared/root.png">'
                            + '<p id="status">not loaded</p></main></body></html>')
                    entry.write_text(html, encoding='utf-8')
                    before = {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}
                    seen = []

                    def inspect(page):
                        seen.append(page.evaluate('''() => ({
                            url: location.href, path: decodeURIComponent(location.pathname),
                            base: decodeURIComponent(new URL(document.baseURI).pathname),
                            color: getComputedStyle(document.querySelector("main")).color,
                            inset: getComputedStyle(document.querySelector("main")).paddingLeft,
                            image: [document.querySelector("#asset-image").width, document.querySelector("#asset-image").height],
                            natural: [...document.images].map(e => [e.naturalWidth, e.naturalHeight]),
                            text: document.querySelector("#status").textContent, previous: globalThis.overlayPrevious
                        })'''))
                        return read(page)

                    widths = (360,) if base else (360, 1280)
                    pictures = Path(tmp) / ('base-overlay' if base else 'overlay')
                    with mock.patch.object(guidelib, 'overlay_frame', side_effect=inspect):
                        self.assertEqual(guidelib.page_overlay(html, entry, site_root=root, widths=widths, pictures=pictures), [])
                    self.assertEqual(len(seen), 2 * len(widths))
                    self.assertEqual({row['url'] for row in seen}, {seen[0]['url']})
                    self.assertTrue(seen[0]['url'].startswith('http://127.0.0.1:'))
                    for row in seen:
                        self.assertEqual(row['path'], '/手引き #?/index.html')
                        self.assertEqual(row['base'], '/手引き #?/assets/' if base else '/手引き #?/index.html')
                        self.assertEqual((row['color'], row['inset']), ('rgb(12, 34, 56)', '16px'))
                        self.assertEqual(row['image'], [32, 16])
                        self.assertEqual(row['natural'], [[16, 8]] * 3)
                        self.assertEqual(row['text'], 'assets loaded')
                        self.assertIsNone(row['previous'])
                    self.assertEqual(before, {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()})
                    for width in widths:
                        w, h, _ = studio.studio_png_decode((pictures / f'overlay-{width}.png').read_bytes())
                        self.assertEqual((w, h), (width, 800))
                        self.assertEqual((w % 8, h % 8), (0, 0))


    def test_the_overlay_keeps_the_model_after_reload_but_fetches_the_actual_document(self):
        """Reloading the model must keep its HTML; fetching that same URL must still read the real published file."""
        script = '''<script type="module">
            const html = await (await fetch(location.href)).text();
            document.querySelector("#fetched").textContent = new DOMParser().parseFromString(html, "text/html").title;
            globalThis.overlayReloaded = sessionStorage.getItem("overlay-reloaded") === "1";
            if (!globalThis.overlayReloaded) {
                sessionStorage.setItem("overlay-reloaded", "1");
                setTimeout(() => location.reload(), 100);
            }
            </script>'''
        document = lambda title: ('<!doctype html><html lang="en"><head><title>' + title + '</title></head><body><main><h1>'
                                  + title + '</h1><p id="fetched">loading</p></main>' + script + '</body></html>')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / 'index.html'
            entry.write_text(document('Actual wrong'), encoding='utf-8')
            read, seen = guidelib.overlay_frame, []

            def inspect(page):
                seen.append(page.evaluate('''() => ({heading: document.querySelector("h1").textContent,
                    fetched: document.querySelector("#fetched").textContent, reloaded: globalThis.overlayReloaded})'''))
                return read(page)

            with mock.patch.object(guidelib, 'overlay_frame', side_effect=inspect):
                found = guidelib.page_overlay(document('Expected model'), entry, site_root=root, widths=(360,))
            self.assertEqual(seen, [
                {'heading': 'Expected model', 'fetched': 'Actual wrong', 'reloaded': True},
                {'heading': 'Actual wrong', 'fetched': 'Actual wrong', 'reloaded': True}])
            self.assertIn('360px 🏷 heading 型「Expected model」· 実物「Actual wrong」', found)
            self.assertFalse(any('⚠️' in line for line in found), found)


    def test_the_overlay_draws_red_boxes_for_collisions_from_published_css(self):
        """Identical pages can still collide: real CSS overlaps two siblings and the PNG must mark their boxes in red."""
        from btklib.element_overlay import overlay_collisions

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'site'
            root.mkdir()
            (root / 'overlap.css').write_text('main { margin: 16px; width: 160px; }'
                                             'section { height: 64px; margin: 0; background: #eee; color: #000; }'
                                             '#second { margin-top: -16px; }', encoding='utf-8')
            html = ('<!doctype html><html lang="en"><head><title>Overlapping assets</title>'
                    '<link rel="stylesheet" href="./overlap.css"></head><body><main><h1>Overlapping assets</h1>'
                    '<section id="first">First</section><section id="second">Second</section></main></body></html>')
            entry, pictures = root / 'index.html', Path(tmp) / 'evidence'
            entry.write_text(html, encoding='utf-8')
            with mock.patch('btklib.element_overlay.overlay_collisions', wraps=overlay_collisions) as collisions:
                found = guidelib.page_overlay(html, entry, site_root=root, widths=(360,), pictures=pictures)
                collisions.assert_called_once()
            self.assertEqual(len(found), 1, found)
            self.assertIn('360px 💥 ぶつかる', found[0])
            self.assertIn('section#first', found[0])
            self.assertIn('section#second', found[0])
            width, height, rgba = studio.studio_png_decode((pictures / 'overlay-360.png').read_bytes())
            self.assertEqual((width, height), (360, 800))
            red = sum(1 for i in range(0, len(rgba), 4) if rgba[i] > 200 and rgba[i + 1] < 80 and rgba[i + 2] < 80)
            self.assertGreater(red, 400)


    def test_the_overlay_reports_asset_failures_even_when_both_pages_match(self):
        """Matching broken pages must fail: HTTP errors, refused requests, invalid image bytes and a script exception name both sides."""
        with tempfile.TemporaryDirectory() as tmp, socket.socket() as unavailable:
            root = Path(tmp)
            unavailable.bind(('127.0.0.1', 0))  # hold an unused port without listening: a deterministic local request failure
            port = unavailable.getsockname()[1]
            html = ('<!doctype html><html lang="en"><head><title>Asset failures</title>'
                    '<link rel="stylesheet" href="missing.css"><script type="module" src="missing.js"></script>'
                    f'<script src="http://127.0.0.1:{port}/network.js"></script>'
                    '</head><body><main><h1>Asset failures</h1><img src="missing.png" width="16" height="8">'
                    '<img src="broken.png" width="16" height="8"></main>'
                    '<script>throw new Error("overlay fixture exploded")</script></body></html>')
            entry = root / 'index.html'
            entry.write_text(html, encoding='utf-8')
            (root / 'broken.png').write_bytes(b'not an image')
            found = guidelib.page_overlay(html, entry, site_root=root, widths=(360,))
            for side in ('型', '実物'):
                lines = '\n'.join(line for line in found if line.startswith(f'360px {side} '))
                for name in ('missing.css', 'missing.js', 'missing.png', 'broken.png', 'network.js', 'overlay fixture exploded'):
                    self.assertIn(name, lines, (side, found))
                self.assertIn('HTTP 404', lines)
                self.assertIn('requestfailed', lines)
                self.assertIn('JavaScript', lines)
            self.assertFalse(any(mark in '\n'.join(found) for mark in ('🌐', '🧱', '🏷', '📐', '💥')), found)


    def test_saved_guide_model_checks_assets_changed_by_a_later_build_without_regeneration(self):
        """The guide is built once, then final relative image bytes are checked once; neither mode repairs the publication."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public, site = root / 'public root', root / 'public root/nested guide'
            image = public / 'shared/logo.png'
            image.parent.mkdir(parents=True)
            image.write_bytes(studio.studio_png_encode(16, 8, bytes([32, 128, 64, 255]) * 128))
            source, model = root / 'source.page.json', root / 'reference/model.html'
            source.write_text(json.dumps({'schema': pagelib.PAGE_SCHEMA, 'title': 'Final artifact guide', 'blocks': [
                {'type': 'image', 'src': '../shared/logo.png', 'alt': 'Published logo'}]}), encoding='utf-8')
            with mock.patch.object(guidelib, 'page_overlay', side_effect=AssertionError('no browser during generation')), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ui.main(['--page', str(source), '--site', str(site), '--features', '-',
                                          '--overlay-root', str(public), '--model-output', str(model)]), 0)
            saved = model.read_bytes()
            for changed, mode, code in ((False, 'strict', 0), (True, 'strict', 1), (True, 'report', 0)):
                with self.subTest(changed=changed, mode=mode):
                    if changed:
                        # A later builder leaves an HTTP 200 response with invalid image bytes, on both sides of the overlay.
                        image.write_bytes(b'corrupted by the additional build')
                    before = {p.relative_to(public): p.read_bytes() for p in public.rglob('*') if p.is_file()}
                    evidence = root / f'evidence-{changed}-{mode}'
                    with mock.patch.object(guidelib, 'guide_site', side_effect=AssertionError('must not regenerate')), \
                            mock.patch.object(guidelib, 'page_overlay', wraps=guidelib.page_overlay) as overlay, \
                            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(ui.main(['--overlay-model', str(model), '--site', str(site), '--overlay-root', str(public),
                                                  '--overlay', mode, '--output-dir', str(evidence)]), code)
                    self.assertEqual(overlay.call_count, 1)
                    self.assertEqual(model.read_bytes(), saved)
                    self.assertEqual(before, {p.relative_to(public): p.read_bytes() for p in public.rglob('*') if p.is_file()})
                    report = (evidence / 'overlay.md').read_text(encoding='utf-8')
                    if changed:
                        for side in ('型', '実物'):
                            self.assertIn(f'{side} ⚠️ 資産 画像を読み込めない /shared/logo.png', report)
                        self.assertNotIn('✅ 重なる', report)
                    else:
                        self.assertIn('✅ 重なる', report)
                    for width in (360, 1280):
                        w, h, _ = studio.studio_png_decode((evidence / f'overlay-{width}.png').read_bytes())
                        self.assertEqual((w, h), (width, 800))
                        self.assertEqual((w % 8, h % 8), (0, 0))
                    self.assertFalse(list(public.rglob('overlay*')))


    def test_the_lab_draws_one_display_per_tank_and_one_knob_per_pipe_on_one_grid(self):
        """🐍 pylab without Pyodide (a stand-in Worker answers the module's JSON): 📊 one per item that says what it holds and 🎛 one per
        knob, both on one grid of equal cells. A case with 8 tanks and 13 pipes adds cells on the same columns, and at 360 and 1280 px
        nothing lies on anything (overlay_frame → BTK overlay_collisions)."""
        from btklib.element_overlay import overlay_collisions

        def answer(tanks, pipes):
            return json.dumps({"figures": [], "status": f"{tanks} 槽 · {pipes} 管", "details": "", "focus": "t0", "text": "",
                               "items": [[f"t{i}", f"槽{i}", f"{i * 1.5:g} L"] for i in range(tanks)],
                               "knobs": [{"index": i, "label": f"管{i}→{i + 1} rate" + (" と長い名前の管" * (i % 3)), "value": i + 1} for i in range(pipes)]}, ensure_ascii=False)
        cases = {"small": answer(3, 2), "large": answer(8, 13)}
        stand_in = ("const cases = " + json.dumps(cases, ensure_ascii=False) + """; let last = null;
            globalThis.Worker = class { constructor() { this.l = {}; } addEventListener(t, f) { (this.l[t] ??= []).push(f); }
              removeEventListener() {} terminate() {}
              postMessage([n, name, args]) { const reply = name === "boot" ? "ok" : name === "load" ? (last = cases[args[0]]) : last;
                setTimeout(() => (this.l.message || []).forEach(f => f({data: [n, null, reply]})), 0); } };""")
        page_html = componentslib.component_document("pylab", sources="python.json", module="lab", pyodide="https://cdn.jsdelivr.net/pyodide/",
                                          renderer="./renderer.mjs",
                                          presets=[{"label": "🧪 small", "text": "small"}, {"label": "🧪 large", "text": "large"}])
        read = """() => Object.fromEntries(["gauges", "knobs"].map(k => [k, [...document.querySelectorAll(`[data-pylab-${k}] > *`)]
            .map(e => { const r = e.getBoundingClientRect(); return [r.left, r.width, e.innerText.replace(/\\s+/g, " "), r.top,
              e.lastElementChild.getBoundingClientRect().top]; })]))"""
        with serve_pages({'lab.html': page_html, 'renderer.mjs': 'export function renderFigure() {}'}) as origin:
            with sync_playwright() as playwright:
                browser = gif_recorder.launch_chromium(playwright)
                try:
                    for width in (360, 1280):
                        context = browser.new_context(viewport={"width": width, "height": 800})
                        context.add_init_script(stand_in)
                        page = context.new_page()
                        errors = []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.goto(origin + '/lab.html')
                        page.wait_for_selector('[data-ui-pylab][data-pylab-ready]', state='attached')
                        small = page.evaluate(read)
                        self.assertEqual([t for _, _, t, *_ in small["gauges"]], ["📊 槽0 0 L", "📊 槽1 1.5 L", "📊 槽2 3 L"])
                        self.assertEqual(len(small["knobs"]), 2)
                        page.select_option('[data-pylab-preset]', label='🧪 large')
                        page.wait_for_function("document.querySelectorAll('[data-pylab-knobs] > *').length === 13")
                        large = page.evaluate(read)
                        self.assertEqual((len(large["gauges"]), len(large["knobs"])), (8, 13))
                        cell = small["gauges"][0][1]
                        columns = {round(left) for left, *_ in large["gauges"] + large["knobs"]}
                        for left, w, *_ in small["gauges"] + small["knobs"] + large["gauges"] + large["knobs"]:
                            self.assertLess(abs(w - cell), 1, width)                                     # 📐 equal cells
                            self.assertIn(round(left), columns)                                          # 📐 on the same columns
                        for row in (large["gauges"], large["knobs"]):                                    # 📐 one row's fields at one height
                            for top in {round(t) for *_, t, _ in row}:
                                self.assertEqual(len({round(f) for *_, t, f in row if round(t) == top}), 1, (width, top))
                        self.assertGreaterEqual(len(columns), 2)                                       # 📱 two columns even at 360 px
                        self.assertEqual(overlay_collisions(guidelib.overlay_frame(page)["groups"]), ([], []), width)   # 💥 nothing lies on anything
                        self.assertEqual(errors, [])
                        context.close()
                finally:
                    browser.close()

class PylabRecoveryBrowserTests(unittest.TestCase):
    """Public pylab and a real module Worker, Pyodide and Plotly: failed startup stays stopped until 「適用」.

    CHAT_MIRROR supplies Portfolio's existing Pyodide mirror. The existing workflow builds MAKIMONO's pinned renderer
    once into build/browser-modules; every test serves those exact bytes. No Worker, Python function or renderer is simulated.
    """

    @classmethod
    def setUpClass(cls):
        cls.browser = gif_recorder.launch_chromium(sync_playwright().start())

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()

    def lab_page(self, fault, *, lab_source=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        definition = 'invalid' if fault == 'load' else 'valid'
        document = componentslib.component_document('pylab', sources='python.json', module='lab', pyodide=PYLAB_RUNTIME,
                                         renderer='./plotly.js', renderer_options=PYLAB_RENDERER_OPTIONS,
                                         presets=[{'label': 'Recovery', 'text': definition}])
        shutil.copyfile(PYLAB_RENDERER, root / 'plotly.js')
        (root / 'lab.html').write_text(document, encoding='utf-8')
        (root / 'python.json').write_text(json.dumps({'lab.py': PYLAB_LAB if lab_source is None else lab_source}), encoding='utf-8')
        origin = self.enterContext(serve_static(root))
        context = self.browser.new_context(viewport={'width': 640, 'height': 960})
        self.addCleanup(context.close)
        mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
        requests = {'renderer': 0, 'pyodide': 0}
        types = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}

        def asset(route):
            url = route.request.url
            if url.split('?')[0] == origin + '/plotly.js':
                requests['renderer'] += 1
                if fault == 'renderer' and requests['renderer'] == 1:
                    return route.abort('failed')
                return route.continue_()
            elif url.startswith(PYLAB_RUNTIME):
                name = url.removeprefix(PYLAB_RUNTIME).split('?')[0]
                if name == 'pyodide.mjs':
                    requests['pyodide'] += 1
                    if fault == 'boot' and requests['pyodide'] == 1:
                        return route.abort('failed')
                relative = Path('pyodide') / name
            elif url.startswith(origin + '/'):
                return route.continue_()
            else:
                return route.abort('blockedbyclient')
            if mirror:
                return route.fulfill(path=str(mirror / relative), content_type=types.get(relative.suffix, 'application/octet-stream'),
                                     headers={'Access-Control-Allow-Origin': '*'})
            return route.continue_()

        context.route('**/*', asset)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        page.goto(origin + '/lab.html')
        expect(page.locator('[data-ui-pylab]')).to_have_attribute('aria-busy', 'false', timeout=60_000)
        expect(page.locator('[data-ui-pylab][data-pylab-ready]')).to_have_count(0)
        expect(page.locator('[data-pylab-step]')).to_be_disabled()
        expect(page.locator('[data-pylab-run]')).to_be_disabled()
        page.locator('details').filter(has=page.locator('[data-pylab-load]')).locator('summary').click()
        return page, requests

    def apply_and_tick(self, page):
        expect(page.locator('[data-pylab-load]')).to_be_enabled()
        page.locator('[data-pylab-load]').click()
        page.wait_for_selector('[data-ui-pylab][data-pylab-ready]', state='attached', timeout=60_000)
        expect(page.locator('[data-pylab-status]')).to_have_text('tick 0: valid')
        expect(page.locator('[data-pylab-figures] .point')).to_have_count(1)
        self.assertEqual(page.evaluate('typeof globalThis.Plotly'), 'undefined')
        page.locator('[data-pylab-step]').click()
        expect(page.locator('[data-pylab-status]')).to_have_text('tick 1: valid')
        self.assertEqual(page.locator('[data-pylab-figures] > div').evaluate('el => el.data[0].y'), [1])
        expect(page.locator('[data-ui-pylab]')).to_have_attribute('aria-busy', 'false')

    def test_renderer_initial_request_failure_retries_on_explicit_apply(self):
        page, requests = self.lab_page('renderer')
        expect(page.locator('[data-pylab-status]')).to_contain_text('「適用」')
        self.assertEqual(page.evaluate('typeof Plotly'), 'undefined')
        self.apply_and_tick(page)
        self.assertEqual(requests, {'renderer': 2, 'pyodide': 1})
        # Reuse this already initialized real renderer/Worker. Grid tracks must
        # shrink even when the previous SVG has a larger intrinsic width.
        from btklib.platform_adapter import layout_checkpoint

        figure = page.locator('[data-pylab-figures] > div').first
        selector = '[data-pylab-figures] > div:first-child'
        file_selector = '[data-pylab-file]'
        expect(page.locator(file_selector)).to_be_visible()

        def wait_for_plot_width():
            page.wait_for_function("""selector => {
                const el = document.querySelector(selector);
                const svgs = el?.querySelectorAll('svg.main-svg');
                return svgs?.length > 0 && [...svgs].every(svg =>
                    Math.abs(svg.getBoundingClientRect().width -
                             el.getBoundingClientRect().width) <= 2);
            }""", arg=selector, timeout=10_000)

        for theme in ('modern', 'github-like'):
            page.locator('body').evaluate('(el, theme) => el.dataset.uiTheme = theme', theme)
            self.assertEqual(page.locator('body').evaluate("el => getComputedStyle(el).getPropertyValue('--ui-bg').trim()"),
                             '#0d1117' if theme == 'modern' else '#ffffff')
            for width in (1280, 320):
                with self.subTest(theme=theme, width=width):
                    page.set_viewport_size({'width': width, 'height': 960})
                    figure.scroll_into_view_if_needed()
                    wait_for_plot_width()
                    receipt = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
                    self.assertTrue(receipt['ok'], receipt)
                    self.assertEqual(figure.evaluate('el => el.data[0].y'), [1])
                    # The native file control can be below the fold. Observe it
                    # separately after scrolling instead of requiring both boxes
                    # to fit simultaneously into a 960px-high viewport.
                    page.locator(file_selector).scroll_into_view_if_needed()
                    file_receipt = layout_checkpoint(page, [file_selector], targets=[], duration_ms=100)
                    self.assertTrue(file_receipt['ok'], file_receipt)
        figure.scroll_into_view_if_needed()
        # Plotly's responsive configuration listens to window resize, not
        # arbitrary changes of an element's inline CSS. Exercise that contract
        # explicitly for both the injected width and its restoration; a stale
        # SVG from a pending resize must not be mistaken for a CSS failure.
        original_style = figure.get_attribute('style')
        figure.evaluate('el => { el.style.minWidth = "200vw"; window.dispatchEvent(new Event("resize")); }')
        try:
            wait_for_plot_width()
            broken = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
            self.assertTrue(broken['complete'], broken)
            self.assertIn('horizontal_overflow', broken['failed'], broken)
            self.assertFalse(broken['ok'], broken)
        finally:
            figure.evaluate("""(el, style) => {
                if (style === null) el.removeAttribute('style');
                else el.setAttribute('style', style);
                window.dispatchEvent(new Event('resize'));
            }""", original_style)
        wait_for_plot_width()
        figure.scroll_into_view_if_needed()
        recovered = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
        self.assertTrue(recovered['ok'], recovered)
        self.assertEqual(figure.get_attribute('style'), original_style)
        self.assertEqual(figure.evaluate('el => el.data[0].y'), [1])
        self.assertEqual(requests, {'renderer': 2, 'pyodide': 1})

    def test_python_boot_failure_retries_on_explicit_apply(self):
        page, requests = self.lab_page('boot')
        expect(page.locator('[data-pylab-status]')).to_contain_text('「適用」')
        self.apply_and_tick(page)
        self.assertEqual(requests, {'renderer': 1, 'pyodide': 2})

    def test_python_load_failure_requires_a_valid_definition_and_explicit_apply(self):
        page, requests = self.lab_page('load')
        expect(page.locator('[data-pylab-status]')).to_contain_text('initial definition rejected')
        page.locator('[data-pylab-text]').fill('valid')
        self.apply_and_tick(page)
        self.assertEqual(requests, {'renderer': 1, 'pyodide': 2})


    def test_range_knob_commits_and_rejects_via_real_worker(self):
        # A generic numeric fixture, not a duplicate scientific wave engine.
        source = PYLAB_LAB + '''
held = 0.5
def view(*args):
    return json.dumps({"figures": [{"data": [{"type": "scatter", "x": [0], "y": [held], "mode": "markers"}],
                                   "layout": {"title": {"text": "Range test"}}}],
                       "status": f"value {held}", "details": "", "items": [], "focus": "",
                       "knobs": [{"index": 0, "label": "Value", "control": "range", "min": 0,
                                  "max": 1, "step": 0.25, "value": held, "unit": "Hz"}],
                       "text": definition})
def retune(index, value):
    global held
    if index != 0 or value == 0.75:
        raise ValueError("rejected range value")
    held = value
    return view()
'''
        page, requests = self.lab_page('load', lab_source=source)
        expect(page.locator('[data-pylab-status]')).to_contain_text('initial definition rejected')
        page.locator('[data-pylab-text]').fill('valid')
        page.locator('[data-pylab-load]').click()
        page.wait_for_selector('[data-ui-pylab][data-pylab-ready]', state='attached', timeout=60_000)
        recovered_requests = requests.copy()
        self.assertEqual(recovered_requests, {'renderer': 1, 'pyodide': 2})
        slider = page.locator('[data-pylab-knobs] input[type=range]')
        readout = page.locator('[data-pylab-range-value]')
        expect(slider).to_have_value('0.5')
        expect(readout).to_have_text('0.5 Hz')
        slider.evaluate("(el) => {el.value='0.25';el.dispatchEvent(new Event('input',{bubbles:true}));}")
        expect(readout).to_have_text('0.25 Hz')
        expect(page.locator('[data-pylab-status]')).to_have_text('value 0.5')
        slider.dispatch_event('change')
        expect(page.locator('[data-pylab-status]')).to_have_text('value 0.25')
        self.assertEqual(page.locator('[data-pylab-figures] > div').evaluate('el => el.data[0].y'), [0.25])
        slider.evaluate("(el) => {el.value='0.75';el.dispatchEvent(new Event('input',{bubbles:true}));}")
        slider.dispatch_event('change')
        expect(page.locator('[data-pylab-status]')).to_contain_text('rejected range value')
        expect(slider).to_have_value('0.25')
        expect(readout).to_have_text('0.25 Hz')
        self.assertEqual(page.locator('[data-pylab-figures] > div').evaluate('el => el.data[0].y'), [0.25])
        self.assertEqual(requests, recovered_requests)
        expect(page.locator('[data-ui-pylab]')).to_have_attribute('aria-busy', 'false')
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 640)

    def test_invalid_range_definition_is_not_silently_clamped(self):
        source = PYLAB_LAB + '''
def view(*args):
    return json.dumps({"figures": [], "status": "invalid", "items": [], "focus": "",
                       "knobs": [{"index": 0, "label": "Value", "control": "range",
                                  "min": 0, "max": 1, "step": 0.25, "value": 0.3}]})
'''
        # Isolate the off-step response from the independent Python load-error
        # scenario: start with a valid definition and observe the rejected knob.
        page, requests = self.lab_page('range', lab_source=source)
        expect(page.locator('[data-pylab-status]')).to_contain_text('Invalid pylab range knob', timeout=60_000)
        self.assertEqual(requests['pyodide'], 1)
        expect(page.locator('[data-pylab-knobs] input')).to_have_count(0)
        expect(page.locator('[data-ui-pylab][data-pylab-ready]')).to_have_count(0)


AUDIT_ROWS = [('Aoi', '失敗', 'pins'), ('Ironmate', '成功', '—'), ('markdown', '実行中', 'pages'), ('olnm', '成功', 'guide'), ('xprobe', '失敗', 'lock')]
AUDIT_STATES = (('fail', '失敗'), ('pass', '成功'), ('running', '実行中'))


def operations_page():
    """The Observatory's audit view as PSWB parts: heading with a stamp, a notice, a table whose rows carry a state, a state filter and
    the page's data as a JSON download. No script of its own: records.js binds the filter and the download."""
    from pswlib.parts import download_json, filter_input, notice, page_heading, records_board, status_filter, table
    from pswlib.sources import bundled_css, js_source
    from pswlib.shared import module_script
    from pswlib.page import render_document
    state = {label: token for token, label in AUDIT_STATES}
    data = {'schema': 'audit-demo/1', 'rows': [dict(zip(('repo', 'ci', 'issue'), r)) for r in AUDIT_ROWS]}
    body = ('<main class="ui-page">'
            + page_heading('親子リポジトリ監査', eyebrow='ENGINEERING HEALTH', lead='気づく。揃える。次の週へつなぐ。',
                           chips=[('利用導線・責務移管 ↗', './component-ops/'), '自動更新なし'],
                           stamp={'label': '観測日 / JST', 'value': '2026.11.12', 'note': 'gh_identity の匿名観測\nGitHub への書込みなし'})
            + notice('失敗が 2 件あります。固定 SHA の更新を先に。', tone='block', title='優先')
            + records_board('<div class="ui-records-bar">' + filter_input('audit', id='audit-search', label='検索')
                            + status_filter('audit', AUDIT_STATES, id='audit-ci', label='CI', all_label='すべての CI')
                            + download_json(data, id='audit-data', filename='audit-2026-11-12.json', label='↓ 監査データ') + '</div>'
                            + table(('リポジトリ', 'CI', '課題'), AUDIT_ROWS, id='audit', row_statuses=[state[r[1]] for r in AUDIT_ROWS]), id='audit-board')
            + '</main>' + module_script(js_source('records.js')))
    return pagelib.render_document(trusted_html=body, title='監査', css=bundled_css()), data


class OperationsPageBrowserTests(unittest.TestCase):
    """page_heading() + notice() + a table with row states + status_filter() + download_json(), switched to the purple theme without a
    reload: the parts the Observatory and Component Ops drew by hand. ``PSWB_GIFS`` keeps component-operations.gif."""

    def test_filter_rows_by_state_download_the_data_and_switch_to_purple(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import json
        html, data = operations_page()
        with serve_pages({'audit.html': html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_context(viewport={'width': 392, 'height': 760}, accept_downloads=True).new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/audit.html')
                    cam = gif_recorder.GifCamera(page)
                    expect(page.locator('.ui-stamp b')).to_have_text('2026.11.12')
                    expect(page.locator('.ui-eyebrow')).to_have_text('ENGINEERING HEALTH')
                    rows = page.locator('#audit tbody tr')
                    expect(rows).to_have_count(5)
                    cam.hold(500)
                    page.locator('#audit-ci').select_option('fail')
                    expect(page.locator('#audit tbody tr:visible')).to_have_count(2)
                    self.assertEqual(page.locator('#audit tbody tr:visible td:first-child').all_inner_texts(), ['Aoi', 'xprobe'])
                    cam.hold(500)
                    page.locator('#audit-search').fill('xprobe')
                    expect(page.locator('#audit tbody tr:visible')).to_have_count(1)
                    cam.hold(400)
                    page.locator('#audit-search').fill('')
                    page.locator('#audit-ci').select_option('')
                    expect(page.locator('#audit tbody tr:visible')).to_have_count(5)
                    with page.expect_download() as info:
                        page.locator('[data-ui-download]').click()
                    self.assertEqual(info.value.suggested_filename, 'audit-2026-11-12.json')
                    self.assertEqual(json.loads(Path(info.value.path()).read_text(encoding='utf-8')), data)
                    accent = lambda: page.evaluate("getComputedStyle(document.body).getPropertyValue('--ui-accent').trim()")
                    before = accent()
                    for theme in ('green', 'purple'):
                        page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                        cam.hold(600)
                    self.assertEqual((before != accent(), accent()), (True, '#6750a4'))      # flutter's Material 3 primary, no reload
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-operations'])['component-operations'].write_bytes(gif)
                finally:
                    browser.close()


def table_spec():
    """A browser-matrix shaped table, the kind Ironmate, markdown and BrowserTestKit write by hand: wider than a phone on purpose."""
    envs = ['chromium', 'firefox', 'webkit', 'Pixel 7', 'iPhone 13']
    rows = [[page] + [{'text': 'pass', 'status': 'pass', 'image': {'src': 'tile.svg', 'alt': f'{page} on {env}', 'width': 64, 'height': 40}} if env != 'webkit' or page != 'about' else None
                      for env in envs] + [1234 * (i + 1), 0.987654 - i / 10] for i, page in enumerate(['index', 'about', 'log'])]
    rows[2][1] = {'text': 'log <b>', 'href': './log.txt'}
    return {'columns': ['', *envs, 'bytes', 'score'], 'rows': rows, 'row_headers': True, 'caption': 'Screenshots per browser', 'missing': 'not run'}


class StagePagerBrowserTests(unittest.TestCase):
    """🖼️ stage_html + 🧭 pager_html on a phone: the slide keeps 16:9 and stays at the top while the page scrolls, every pager variant is one
    data-ui-pager word away (no reload) and fits without overflow or overlap, each moves the page its own way, a tap keeps a text field's focus,
    and on its side the stage takes the whole height. ``PSWB_GIFS`` keeps component-stage-pager.gif (btklib.gif_recorder.gif_targets_from naming)."""

    def test_the_stage_stays_put_and_every_pager_variant_moves_the_page(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        from pswlib.controls import PAGER_PARTS, pager_variants  # 🎛️ #710: page controls live in pswlib/controls.py
        from pswlib.components import component_parts
        from pswlib.sources import bundled_css
        from pswlib.shared import module_script
        from pswlib.page import render_document
        faces = ['1️⃣', '2️⃣', '3️⃣', '4️⃣', '5️⃣', '6️⃣']
        svg = ('<svg viewBox="0 0 160 90" xmlns="http://www.w3.org/2000/svg"><rect width="160" height="90" fill="#fff"/>'
               '<text id="face" x="80" y="58" text-anchor="middle" font-size="40">1️⃣</text></svg>')
        stage, pager = component_parts('stage', svg, label='Slide'), component_parts('pager', 5, keys=True, label='Slides', id='pager')
        glue = (f'const faces={json.dumps(faces)};window.seen=[];window.pagerSet=pagerSet;'
                'document.addEventListener("ui-pager",e=>{seen.push(e.detail.index);document.getElementById("face").textContent=faces[e.detail.index]});')
        filler = ''.join(f'<p>{i}</p>' for i in range(40))
        html = pagelib.render_document(trusted_html='<main class="ui-page">' + stage['html'] + '<p>' + pager['html'] + '</p><textarea id="note" rows="2"></textarea>'
                               + filler + '</main>' + module_script(pager['js'] + glue), title='Stage and pager', css=bundled_css())
        with serve_pages({'stage.html': html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 600}, has_touch=True)
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/stage.html')
                    nav, cam = page.locator('#pager'), gif_recorder.GifCamera(page)
                    at = lambda: page.locator('#pager output').text_content()
                    box = lambda: page.locator('.ui-stage').bounding_box()
                    b = box()
                    self.assertAlmostEqual(b['width'] / b['height'], 16 / 9, delta=0.02)          # the ratio, whatever the width
                    self.assertLessEqual(b['height'], 600 * 0.64 + 1)                            # and never past its room
                    self.assertEqual((at(), page.locator('[data-ui-pager-part=prev]').is_disabled()), ('1/5', True))
                    cam.hold(400)
                    for _ in range(2):
                        page.locator('[data-ui-pager-part=next]').tap()
                        cam.hold(240)
                    self.assertEqual((at(), page.evaluate('seen'), page.locator('#face').text_content()), ('3/5', [1, 2], '3️⃣'))
                    page.mouse.wheel(0, 900)
                    page.wait_for_function('scrollY > 400')
                    cam.hold(400)
                    self.assertEqual(round(box()['y']), 0)                                       # pinned: the slide stays at the top
                    page.evaluate('scrollTo(0, 0)')
                    shown = lambda: nav.evaluate('e => [...e.children].filter(c => c.checkVisibility()).map(c => c.dataset.uiPagerPart)')
                    rects = lambda: nav.evaluate('e => [...e.children].filter(c => c.checkVisibility()).map(c => { const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom] })')
                    moves = {'dpad': [('down', '5/5'), ('up', '1/5')], 'ends': [('last', '5/5'), ('first', '1/5')], 'arrows': [('next', '2/5')]}
                    for variant in controlslib.pager_variants():
                        nav.evaluate('(e, v) => e.dataset.uiPager = v', variant)                  # no reload: one attribute
                        self.assertEqual(shown(), [p for p, _, _, shows in controlslib.PAGER_PARTS if variant in shows.split()], variant)
                        boxes = rects()
                        self.assertTrue(all(0 <= l and r <= 392 for l, _, r, _ in boxes), (variant, boxes))
                        self.assertFalse([(i, j) for i in range(len(boxes)) for j in range(i) if boxes[i][0] < boxes[j][2] and boxes[j][0] < boxes[i][2]
                                          and boxes[i][1] < boxes[j][3] and boxes[j][1] < boxes[i][3]], (variant, boxes))   # nothing overlaps
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0, variant)
                        cam.hold(320)
                        for part, want in moves.get(variant, []):
                            page.locator(f'[data-ui-pager-part={part}]').tap()
                            self.assertEqual(at(), want, (variant, part))
                            cam.hold(240)
                        if variant == 'dots':
                            page.locator('[data-ui-pager-to="3"]').tap()
                            self.assertEqual((at(), page.locator('[aria-current=page]').get_attribute('data-ui-pager-to')), ('4/5', '3'))
                        elif variant == 'slider':
                            page.locator('input[data-ui-pager-part=slider]').fill('2')
                            self.assertEqual((at(), page.locator('.ui-dial input').input_value()), ('2/5', '2'))   # the dial follows the slider
                        elif variant == 'dial':
                            page.locator('.ui-dial input').focus()
                            page.keyboard.press('ArrowRight')
                            self.assertEqual((at(), page.locator('input[data-ui-pager-part=slider]').input_value()), ('3/5', '3'))
                        cam.hold(240)
                    page.evaluate('document.activeElement.blur()')
                    page.keyboard.press('End')
                    self.assertEqual(at(), '5/5')                                                  # keys: ←/→/Home/End off a text field
                    page.locator('#note').focus()
                    page.keyboard.press('Home')
                    self.assertEqual(at(), '5/5')                                                  # ...and not while typing
                    nav.evaluate("e => e.dataset.uiPager = 'arrows'")
                    page.locator('[data-ui-pager-part=prev]').tap()
                    self.assertEqual((at(), page.evaluate('document.activeElement.id')), ('4/5', 'note'))   # a tap keeps the text field's focus
                    sent = len(page.evaluate('seen'))
                    nav.evaluate("e => { e.dataset.uiPager = 'dots'; pagerSet(e, 5, 6) }")       # the page added a slide and went to it itself:
                    self.assertEqual((at(), page.locator('[data-ui-pager-to]').count(), len(page.evaluate('seen'))), ('6/6', 6, sent))   # no ui-pager back
                    cam.hold(400)
                    page.set_viewport_size({'width': 848, 'height': 392})
                    page.wait_for_function('innerHeight === 392')
                    self.assertAlmostEqual(box()['height'], 392, delta=1)                         # on its side: the whole height
                    cam.hold(600)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-stage-pager'])['component-stage-pager'].write_bytes(gif)
                finally:
                    browser.close()



class FileCapacityBrowserTests(unittest.TestCase):
    def test_metadata_capacity_fits_and_runs_from_inline_and_hosted_guides(self):
        """The actual guide output on 320/1280 px and two themes; contents are never read."""
        from btklib.platform_adapter import layout_checkpoint

        blocks = [{"type": "file-capacity", "id": key, "label": label} for key, label in (
            ("capacity", "任意のファイルを選ぶ_LongLabel" * 4), ("second", "比較するファイル"))]
        selectors = [selector for key in ("capacity", "second")
                     for selector in (f"#{key} > label", f"#{key}-file", f"#{key}-result")]
        filename = '<img src=x onerror=alert(1)>日本語と英数字_very_long_filename' * 2 + ".bin"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for theme in ("modern", "github-like"):
                spec = {"schema": pagelib.PAGE_SCHEMA, "title": "ファイルの容量", "theme": theme,
                        "blocks": [{"type": "section", "title": "Base64の長さ", "blocks": blocks}]}
                source = root / "guide.json"
                source.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
                for hosted in (False, True):
                    guidelib.guide_site(source, root / f"{theme}-{int(hosted)}", root=root,
                                  features=["-"], hosted_modules=hosted)
            with serve_static(root) as origin:
                with sync_playwright() as playwright:
                    browser = browser_engine(playwright).launch()
                    try:
                        for theme in ("modern", "github-like"):
                            for width in (320, 1280):
                                for hosted in (False, True):
                                    with self.subTest(theme=theme, width=width, hosted=hosted):
                                        page = browser.new_page(viewport={"width": width, "height": 1200})
                                        errors, external = [], []
                                        page.on("pageerror", lambda error: errors.append(str(error)))
                                        page.on("request", lambda request: external.append(request.url)
                                                if request.url.startswith("http") and not request.url.startswith(origin + "/") else None)
                                        page.add_init_script("""for (const name of ["text","arrayBuffer","stream"])
                                            Blob.prototype[name]=()=>{throw Error("file contents must not be read")};
                                            globalThis.FileReader=class{constructor(){throw Error("FileReader forbidden")}};""")
                                        try:
                                            page.goto(f"{origin}/{theme}-{int(hosted)}/")
                                            first, second = page.locator("#capacity-file"), page.locator("#second-file")
                                            output = page.locator("#capacity-result")
                                            expect(output).to_have_text("ファイル未選択")
                                            first.set_input_files({"name": filename, "mimeType": "application/octet-stream", "buffer": b"1234"})
                                            expected = (filename + "\n元データ: 4 bytes\nBase64: 8 文字\nPNG data URIなら: 30 文字")
                                            self.assertEqual(output.text_content(), expected)
                                            expect(page.locator("#second-result")).to_have_text("ファイル未選択")
                                            expect(output.locator("img,script")).to_have_count(0)
                                            second.set_input_files({"name": "empty.bin", "mimeType": "application/octet-stream", "buffer": b""})
                                            expect(page.locator("#second-result")).to_have_text(
                                                "empty.bin\n元データ: 0 bytes\nBase64: 0 文字\nPNG data URIなら: 22 文字")
                                            first.focus()
                                            self.assertEqual(page.evaluate("document.activeElement.id"), "capacity-file")
                                            observed = layout_checkpoint(page, selectors,
                                                targets=["#capacity-file", "#second-file"], duration_ms=64)
                                            self.assertTrue(observed["ok"], observed)
                                            self.assertGreaterEqual(output.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)"), 12)
                                            colors = output.evaluate("""e=>{
                                                const s=getComputedStyle(e);
                                                const hex=c=>"#"+c.match(/[0-9]+/g).slice(0,3).map(v=>(+v).toString(16).padStart(2,"0")).join("");
                                                return [hex(s.color),hex(s.backgroundColor)];}""")
                                            self.assertGreaterEqual(sharedlib.contrast_ratio(*colors), 4.5)
                                            first.set_input_files([])
                                            expect(output).to_have_text("ファイル未選択")
                                            first.set_input_files({"name": filename, "mimeType": "application/octet-stream", "buffer": b"1234"})
                                            self.assertEqual(output.text_content(), expected)
                                            # A bad consumer width must be detected, then restore the actual guide.
                                            output.evaluate('e=>e.style.width="200vw"')
                                            broken = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                                            self.assertFalse(broken["ok"], broken)
                                            self.assertIn("outside:#capacity-result", broken["failed"])
                                            output.evaluate('e=>e.style.removeProperty("width")')
                                            self.assertTrue(layout_checkpoint(page, selectors, targets=[], duration_ms=64)["ok"])
                                            self.assertEqual(errors, [])
                                            self.assertEqual(external, [])
                                        finally:
                                            page.close()
                    finally:
                        browser.close()


class InputErrorBrowserTests(unittest.TestCase):
    """⚠️ input_field(..., error=) (#269 投稿 2-12) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the field is
    invalid, the message sits next to it and is the describedby, the keyboard can reach the field and hear the message, setInputError
    and the ui-input-error event set or clear it, and nothing shakes."""

    def test_the_error_is_on_the_field_on_both_sizes(self):
        parts = componentslib.component_parts('input', id='mail', label='メール', value='ng', type='email', error='形式が違います')
        clear = formslib.input_field(id='name', label='名前', value='a')
        body = ('<main class="ui-page">' + parts['html'] + clear + '</main>'
                + sharedlib.module_script(parts['js'] + 'window.setInputError=setInputError;'))
        with serve_pages({'input.html': pagelib.render_document(trusted_html=body, title='Input error', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/input.html')
                            field, message = page.locator('#mail'), page.locator('#mail-error')
                            expect(field).to_have_attribute('aria-invalid', 'true')
                            expect(field).to_have_attribute('aria-describedby', 'mail-error')
                            expect(message).to_have_text('形式が違います')
                            self.assertTrue(message.is_visible())
                            mail_box, msg_box = field.bounding_box(), message.bounding_box()
                            self.assertLess(abs(msg_box['x'] - mail_box['x']), 24)
                            self.assertGreater(msg_box['y'], mail_box['y'] - 1)
                            field.focus()
                            self.assertEqual(page.evaluate('document.activeElement.id'), 'mail')
                            page.keyboard.press('Tab')
                            self.assertEqual(page.evaluate('document.activeElement.id'), 'name')
                            self.assertEqual(page.evaluate('getComputedStyle(document.querySelector("#mail-error")).animationName'), 'none')
                            self.assertEqual(page.evaluate('getComputedStyle(document.querySelector("#mail")).animationName'), 'none')
                            page.evaluate('setInputError(document.querySelector("#name"), "短すぎます")')
                            expect(page.locator('#name')).to_have_attribute('aria-invalid', 'true')
                            expect(page.locator('#name')).to_have_attribute('aria-describedby', 'name-error')
                            expect(page.locator('#name-error')).to_have_text('短すぎます')
                            page.evaluate('setInputError(document.querySelector("#mail"), "もう一度")')
                            expect(page.locator('#mail-error')).to_have_text('もう一度')
                            page.evaluate('setInputError(document.querySelector("#mail"), "<b>x</b>")')
                            expect(page.locator('#mail-error')).to_have_text('<b>x</b>')
                            self.assertEqual(page.locator('#mail-error').evaluate('e => e.childElementCount'), 0)
                            page.evaluate('setInputError(document.querySelector("#mail"), "")')
                            expect(page.locator('#mail')).not_to_have_attribute('aria-invalid', 'true')
                            expect(page.locator('#mail-error')).to_have_count(0)
                            page.locator('#name').evaluate('(e) => e.dispatchEvent(new CustomEvent("ui-input-error", {bubbles: true, detail: {message: null}}))')
                            expect(page.locator('#name-error')).to_have_count(0)
                            self.assertEqual(page.evaluate("() => { const out = []; try { setInputError(document.querySelector('#name'), 1) } catch (e) { out.push(e.name) }"
                                                           " try { setInputError(document.body, 'x') } catch (e) { out.push(e.name) } return out }"),
                                             ['TypeError', 'TypeError'])
                            page.evaluate('setInputError(document.querySelector("#mail"), "形式が違います")')
                            from pswlib.theme import CANDIDATE_THEMES, THEMES
                            def error_colours():
                                return page.evaluate(
                                    """() => { const rgb = RGB_FN;
                                    const msg = document.querySelector('#mail-error');
                                    const color = getComputedStyle(msg).color;
                                    let e = msg, fill = 'transparent';
                                    while (e) { const b = getComputedStyle(e).backgroundColor;
                                    if (b && b !== 'transparent' && !b.endsWith(', 0)')) { fill = b; break } e = e.parentElement }
                                    return [rgb(color), rgb(fill)] }""".replace("RGB_FN", RGB))
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                fg, bg = error_colours()
                                self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, (theme, fg, bg))
                            for scheme in ("dark", "light"):
                                page.emulate_media(color_scheme=scheme)
                                page.evaluate('t => document.body.dataset.uiTheme = t', "auto")
                                fg, bg = error_colours()
                                self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, ("auto", scheme, fg, bg))
                            page.emulate_media(color_scheme="no-preference")
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

class AskConfirmBrowserTests(unittest.TestCase):
    """✅ askConfirm (confirm.js, carried by the image studio) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the shared
    sheet asks, its confirm says yes, cancel, ✖️, Esc and the backdrop say no, and each answer takes the sheet away. ``PSWB_GIFS`` keeps ask-confirm.gif."""

    def test_the_shared_sheet_asks_and_every_way_out_answers(self):
        body = ('<main class="ui-page"><button id="go" class="ui-button" type="button">go</button><output id="said"></output></main>'
                + sharedlib.module_script('import{askConfirm}from"./js/confirm.js";const said=document.getElementById("said");'
                                   'document.getElementById("go").onclick=async()=>{said.textContent="…";'
                                   'said.textContent=String(await askConfirm("置き換えますか？",{confirmLabel:"置き換える"}))};'))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'index.html').write_text(pagelib.render_document(trusted_html=body, title='Ask', css=bundled_css()), encoding='utf-8')
            write_js(root)
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        for name, viewport, touch in (('mobile-390x844', {'width': 390, 'height': 844}, True), ('desktop-1440x900', {'width': 1440, 'height': 900}, False)):
                            with self.subTest(name):
                                context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                                page = context.new_page()
                                errors = []
                                page.on('pageerror', lambda error: errors.append(str(error)))
                                page.goto(origin + '/index.html')
                                cam = gif_recorder.GifCamera(page)
                                press = (lambda target: target.tap()) if touch else (lambda target: target.click())
                                sheet = page.locator('dialog.ui-sheet[open]')
                                for way, answer in (('[data-ui-confirm-act=ok]', 'true'), ('[data-ui-confirm-act=cancel]', 'false'), ('.ui-sheet-close', 'false'),
                                                    ('Escape', 'false'), ('backdrop', 'false')):
                                    press(page.locator('#go'))
                                    expect(sheet).to_have_count(1)
                                    self.assertEqual(sheet.get_attribute('aria-label'), '置き換えますか？')
                                    self.assertEqual(sheet.locator('.ui-confirm-message').text_content(), '置き換えますか？')
                                    self.assertEqual(sheet.locator('button').all_text_contents(), ['✖️', '置き換える', 'やめる'])
                                    cam.hold(400)
                                    if way == 'Escape':
                                        page.keyboard.press('Escape')
                                    elif way == 'backdrop':
                                        box = sheet.bounding_box()
                                        page.mouse.click(box['x'] + box['width'] / 2, max(2, box['y'] / 2))   # above the sheet
                                    else:
                                        press(sheet.locator(way))
                                    expect(page.locator('#said')).to_have_text(answer)
                                    expect(page.locator('dialog.ui-sheet')).to_have_count(0)             # each answer takes it away
                                press(page.locator('#go'))
                                width = sheet.evaluate('d => Math.round(d.getBoundingClientRect().width)')
                                self.assertEqual(width, 390 if touch else 640)                        # the sheet's own widths
                                sheet.locator('[data-ui-confirm-act=ok]').focus()
                                page.keyboard.press('Enter')                                          # the keyboard answers too
                                expect(page.locator('#said')).to_have_text('true')
                                cam.hold(400)
                                self.assertEqual(errors, [])
                                gif = gif_recorder.encode_gif(cam.shots)
                                self.assertTrue(gif.startswith(b'GIF89a'))
                                if os.environ.get('PSWB_GIFS'):
                                    gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], [f'ask-confirm-{name}'])[f'ask-confirm-{name}'].write_bytes(gif)
                                context.close()
                    finally:
                        browser.close()


class SwitchBrowserTests(unittest.TestCase):
    """🔘 switch_html (#269 02) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): a tap or a click on the track or the words,
    Space and Enter toggle it, the role is switch and the state its aria-checked, a disabled one stays put, and without scripts it is still a checkbox."""

    def test_the_switch_toggles_by_touch_click_and_keys_on_both_sizes(self):
        parts = componentslib.component_parts('switch', '通知', id='notify')
        locked = formslib.switch_html('機内モード', id='locked', checked=True, disabled=True, on='ON', off='OFF')
        body = ('<main class="ui-page"><form id="form">' + parts['html'] + '<br>' + locked + '</form></main>'
                + sharedlib.module_script(parts['js'] + 'window.changes=0;document.getElementById("notify").addEventListener("change",()=>changes++);'))
        with serve_pages({'switch.html': pagelib.render_document(trusted_html=body, title='Switch', css=bundled_css()),
                                      'plain.html': pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>', title='Switch', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, viewport, touch in (('mobile-390x844', {'width': 390, 'height': 844}, True), ('desktop-1440x900', {'width': 1440, 'height': 900}, False)):
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/switch.html')
                            switch = page.get_by_role('switch', name='通知')
                            word = lambda: page.locator('#notify ~ .ui-switch-state').evaluate('e => getComputedStyle(e, "::before").content')
                            press = (lambda target: target.tap()) if touch else (lambda target: target.click())
                            expect(switch).not_to_be_checked()
                            self.assertEqual(word(), '"オフ"')                                   # the state in words, not colour alone
                            press(switch)
                            expect(switch).to_be_checked()
                            self.assertEqual(word(), '"オン"')
                            press(page.locator('label[for=notify] > span').first)                 # the label is the target too
                            expect(switch).not_to_be_checked()
                            switch.focus()
                            page.keyboard.press('Space')
                            expect(switch).to_be_checked()
                            page.keyboard.press('Enter')                                          # switch.js: Enter as well
                            expect(switch).not_to_be_checked()
                            page.keyboard.press('Control+Enter')                                  # a shortcut is left to the page
                            expect(switch).not_to_be_checked()
                            page.keyboard.down('Enter')
                            page.keyboard.down('Enter')                                           # held: one toggle, not a flicker
                            page.keyboard.up('Enter')
                            expect(switch).to_be_checked()
                            self.assertEqual(page.evaluate('changes'), 5)
                            self.assertEqual(page.locator('#form').evaluate('f => [...new FormData(f).keys()]'), ['notify'])   # a form sends it
                            frozen = page.get_by_role('switch', name='機内モード')
                            expect(frozen).to_be_checked()
                            expect(frozen).to_be_disabled()
                            frozen.focus()
                            page.keyboard.press('Enter')
                            expect(frozen).to_be_checked()
                            row = page.locator('label[for=notify]').bounding_box()
                            self.assertGreaterEqual(row['height'], 44)                            # a finger's target
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                    context = browser.new_context(java_script_enabled=False, viewport={'width': 390, 'height': 844})
                    page = context.new_page()
                    page.goto(origin + '/plain.html')
                    switch = page.get_by_role('switch', name='通知')
                    switch.click()
                    expect(switch).to_be_checked()                                                # no script: still a checkbox
                    switch.focus()
                    page.keyboard.press('Space')
                    expect(switch).not_to_be_checked()
                    context.close()
                finally:
                    browser.close()


class FacetFilterBrowserTests(unittest.TestCase):
    """records.js: a select facet and a checkbox facet filter the same rows as the text box and the status, all at once."""

    def test_facets_text_and_status_narrow_one_table_together(self):
        rows = [("Ironmate", "CI失敗|競合", "now", "todo", "alpha"), ("Ironmate", "", "past", "todo", "beta"), ("PySaiyanWeBoo", "競合", "now", "block", "gamma")]
        body = "".join(f'<tr data-status="{st}" data-facet-repo="{r}" data-facet-risk="{risk}" data-facet-now="{now}"><td>{name}</td></tr>' for r, risk, now, st, name in rows)
        page = pagelib.render_document(trusted_html=partslib.records_board(
            partslib.filter_input("rows", id="q", count_id="n") + partslib.status_filter("rows", id="st") + partslib.facet_filter("rows", "repo", ["Ironmate", "PySaiyanWeBoo"], id="repo", label="📦")
            + partslib.facet_filter("rows", "risk", ["CI失敗", "競合"], id="risk", label="⚠️") + partslib.facet_toggle("rows", "now", id="past", label="🕰️", off="now")
            + f'<output id="n"></output><table id="rows"><tbody>{body}</tbody></table>') + sharedlib.module_script(sourceslib.js_source("records.js")), title="facets")
        with serve_pages({"f.html": page}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    p = browser.new_page()
                    p.goto(origin + "/f.html")
                    shown = lambda: [t for t in p.locator("#rows tr:not([hidden]) td").all_text_contents()]
                    expect(p.locator("#n")).to_have_text("2")                      # unchecked: the past row is out
                    self.assertEqual(shown(), ["alpha", "gamma"])
                    p.check("#past")
                    self.assertEqual(shown(), ["alpha", "beta", "gamma"])
                    p.select_option("#risk", "競合")
                    self.assertEqual(shown(), ["alpha", "gamma"])
                    p.select_option("#repo", "Ironmate")
                    self.assertEqual(shown(), ["alpha"])
                    p.select_option("#repo", "")
                    p.select_option("#st", "block")
                    self.assertEqual(shown(), ["gamma"])
                    p.fill("#q", "zzz")
                    expect(p.locator("#n")).to_have_text("0")
                finally:
                    browser.close()


class RecordsInViewsBrowserTests(unittest.TestCase):
    """records.js mounts a board when its view first opens (ui-chrome-view), binds each element once, and a state select sets its row's status."""

    def test_a_board_in_a_view_filters_and_its_row_states_follow_the_select(self):
        rows = [("a", "todo", "Ironmate"), ("b", "block", "Aoi")]
        cells = [(name, partslib.draft_select(partslib.STEP_STATUSES, key=f"v:{name}", id=f"s-{name}", label="📍", selected=st, status=True))
                 for name, st, _ in rows]
        board = partslib.records_board(partslib.facet_filter("t", "repo", ["Ironmate", "Aoi"], id="repo", label="📦") + partslib.status_filter("t", id="st")
                                 + partslib.records_io(filename="v.json") + partslib.table(("name", "state"), cells, id="t", trusted_html=True,
                                 row_statuses=[st for _, st, _ in rows], row_facets=[{"repo": [r]} for *_, r in rows]), id="b")
        view = pagelib.render_document(trusted_html=board, title="📋 board")
        parts = componentslib.component_parts("views", [{"source": "index.html#board", "document": view}], at="index.html")
        page = pagelib.render_document(trusted_html=parts["html"] + '<script type="module" src="r.js"></script>' + sharedlib.module_script(parts["js"]) +
                               sharedlib.module_script('import {mount} from "./r.js";mount(document);mount(document);'), title="views", css=sourceslib.bundled_css() + parts["css"])
        with serve_pages({"index.html": page, "r.js": sourceslib.js_source("records.js")}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    p = browser.new_page(viewport={"width": 392, "height": 800}, accept_downloads=True)
                    errors = []
                    p.on("pageerror", lambda error: errors.append(str(error)))
                    p.goto(origin + "/index.html")
                    cam = gif_recorder.GifCamera(p)
                    cam.hold(400)
                    p.goto(origin + "/index.html#board")
                    expect(p.locator("#t")).to_be_visible()
                    cam.hold(400)
                    p.select_option("#st", "block")
                    expect(p.locator("#t tbody tr:not([hidden])")).to_have_count(1)
                    p.select_option("#s-b", "pass")                                   # the row's state moves: it leaves the block filter
                    expect(p.locator("#t tbody tr:not([hidden])")).to_have_count(0)
                    p.select_option("#st", "")
                    p.select_option("#repo", "Aoi")
                    expect(p.locator('#t tbody tr[data-status="pass"]:not([hidden])')).to_have_count(1)
                    cam.hold(400)
                    downloads = []
                    p.on("download", lambda d: downloads.append(d))
                    with p.expect_download() as first:
                        p.click("[data-ui-export]")
                    self.assertEqual(json.loads(Path(first.value.path()).read_text(encoding="utf-8"))["drafts"]["v:b"], "pass")
                    p.wait_for_timeout(500)
                    self.assertEqual(len(downloads), 1)                               # 🔁 mounted three times, bound once
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b"GIF89a"))
                    if os.environ.get("PSWB_GIFS"):
                        gif_recorder.gif_targets_from(os.environ["PSWB_GIFS"], ["component-records-views"])["component-records-views"].write_bytes(gif)
                finally:
                    browser.close()


class JournalBrowserTests(unittest.TestCase):
    """🧾 journal (a pswb-page/1 block) on a phone: record, filter, edit, delete with two taps, keep over a reload, ↓↑ JSON, the 🆚 pair table."""

    def test_record_filter_edit_delete_reload_and_round_trip(self):
        block = {"type": "journal", "id": "lab", "title": "🧾 記録", "fields": [
            {"name": "date", "label": "📅", "kind": "datetime", "required": True},
            {"name": "type", "label": "🏷️", "kind": "choice", "options": ["測定", "回帰"], "required": True, "facet": True},
            {"name": "exec", "label": "▶️", "kind": "choice", "options": ["未実行", "完了"]}, {"name": "title", "label": "📝", "kind": "text", "required": True, "wide": True},
            {"name": "model", "label": "🤖", "kind": "text"}, {"name": "mode", "label": "🔀", "kind": "choice", "options": ["無効", "有効"]},
            {"name": "correct", "label": "✅", "kind": "count", "when": {"field": "exec", "value": "完了"}}, {"name": "judged", "label": "⚖️", "kind": "count"}],
            "ratios": [{"label": "🎯", "of": "correct", "per": "judged"}], "pairs": {"by": ["model"], "split": "mode", "columns": ["無効", "有効"], "ratio": "🎯"},
            "entries": [{"id": "s1", "date": "2026-11-14T10:28", "type": "測定", "title": "📌 seed", "exec": "完了", "model": "m", "mode": "有効", "correct": 3, "judged": 4}]}
        page = pagelib.page_document({"schema": "pswb-page/1", "title": "🧾 journal", "theme": "green", "blocks": [block]})
        with serve_pages({"j.html": page}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    p = browser.new_page(viewport={"width": 392, "height": 800}, accept_downloads=True)
                    errors = []
                    p.on("pageerror", lambda error: errors.append(str(error)))
                    p.goto(origin + "/j.html")
                    cam = gif_recorder.GifCamera(p)
                    entries = p.locator("[data-ui-journal-list] > li")
                    expect(entries).to_have_count(1)
                    expect(p.locator("[data-ui-journal-pairs] td").nth(2)).to_have_text("3/4 (75.00%)")
                    cam.hold(400)
                    form = p.locator("[data-ui-journal-form]")
                    form.locator("[name=type]").select_option("回帰")
                    form.locator("[name=title]").fill("off run")
                    form.locator("[name=model]").fill("m")
                    form.locator("[name=mode]").select_option("無効")
                    form.locator("[name=correct]").fill("2")
                    form.locator("[name=judged]").fill("4")
                    p.click("[data-ui-journal-save]")
                    expect(p.locator("[data-ui-journal-status]")).to_have_text("⚠️ ✅：▶️が「完了」のときだけ")   # the check the Python side shares
                    form.locator("[name=exec]").select_option("完了")
                    p.click("[data-ui-journal-save]")
                    expect(p.locator("[data-ui-journal-status]")).to_have_text("✅ 記録")
                    expect(entries).to_have_count(2)
                    expect(p.locator("[data-ui-journal-pairs] td").nth(1)).to_have_text("2/4 (50.00%)")
                    cam.hold(400)
                    p.select_option("[data-ui-journal-facet]", "回帰")
                    expect(entries).to_have_count(1)
                    p.click("[data-ui-journal-edit]")
                    form.locator("[name=title]").fill("off run ✏️")
                    p.click("[data-ui-journal-save]")
                    expect(entries.first.locator("h3")).to_have_text("off run ✏️")
                    cam.hold(400)
                    p.reload()
                    expect(entries).to_have_count(2)                                    # kept in this browser
                    with p.expect_download() as saved:
                        p.click("[data-ui-journal-export]")
                    exported = Path(saved.value.path()).read_bytes()
                    self.assertEqual([e["title"] for e in json.loads(exported)["entries"]], ["off run ✏️"])
                    p.click("[data-ui-journal-delete]")
                    expect(entries).to_have_count(2)                                    # the first tap only arms it
                    p.click("[data-ui-journal-delete]")
                    expect(entries).to_have_count(1)
                    cam.hold(400)
                    p.set_input_files("[data-ui-journal-import]", files=[{"name": "lab-journal.json", "mimeType": "application/json", "buffer": exported}])
                    expect(p.locator("[data-ui-journal-status]")).to_have_text("↑ 1")
                    expect(entries).to_have_count(2)
                    self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), 392)
                    cam.hold(400)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b"GIF89a"))
                    if os.environ.get("PSWB_GIFS"):
                        gif_recorder.gif_targets_from(os.environ["PSWB_GIFS"], ["component-journal"])["component-journal"].write_bytes(gif)
                finally:
                    browser.close()


class RowsBrowserTests(unittest.TestCase):
    """component_document("rows", items, label=...) (#269 09, 20): on a phone (390x844, taps) and a PC (1440x900, clicks and keys) the same
    buttons delete and move rows; the focus stays on the row's button, the ends turn off, the live line says what changed and the page
    can refuse a change through the cancelable ``ui-rows`` event."""

    def order(self, page):
        return page.eval_on_selector_all('[data-ui-row]', 'rows => rows.map(r => r.dataset.uiRow)')

    def test_rows_delete_and_move_by_tap_click_and_keys_at_both_sizes(self):
        from pswlib.components import component_document
        html = component_document('rows', ['Alpha', 'Beta <b>', 'Gamma', 'Delta' + 'wide' * 40], label='Layers', document_title='Rows')
        parts = componentslib.component_parts('rows', ['One', 'Two'], label='Linked')
        linked = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main><script type="module">import {bindRows, refreshRows} from "./rows.js";'
                                    'window.rowsApi = {bindRows, refreshRows};</script>', title='Rows', css=sourceslib.bundled_css() + parts['css'])
        with serve_pages({'rows.html': html, 'linked.html': linked, 'rows.js': parts['js']}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors, seen = [], []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/rows.html')
                            page.evaluate("document.addEventListener('ui-rows', e => window.seen = [...(window.seen || []), e.detail])")
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            sizes = page.eval_on_selector_all('.ui-row-act', 'bs => bs.map(b => { const r = b.getBoundingClientRect(); return [r.width, r.height] })')
                            self.assertEqual(len(sizes), 12)
                            self.assertTrue(all(w >= 44 and h >= 44 for w, h in sizes), sizes)
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            row = lambda key: page.locator(f'[data-ui-row="{key}"]')
                            expect(row('0').locator('[data-ui-row-act="up"]')).to_be_disabled()
                            expect(row('3').locator('[data-ui-row-act="down"]')).to_be_disabled()
                            press(row('0').locator('[data-ui-row-act="down"]'))                         # ⬇️ Alpha: one place down
                            self.assertEqual(self.order(page), ['1', '0', '2', '3'])
                            expect(row('0').locator('[data-ui-row-act="down"]')).to_be_focused()
                            expect(row('0').locator('[data-ui-row-act="up"]')).to_be_enabled()
                            expect(row('1').locator('[data-ui-row-act="up"]')).to_be_disabled()
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Moved: Alpha (2/4)')
                            page.keyboard.press('Shift+Tab')                                            # keys: back to ⬆️ Alpha, Enter, then Space
                            expect(row('0').locator('[data-ui-row-act="up"]')).to_be_focused()
                            page.keyboard.press('Enter')
                            self.assertEqual(self.order(page), ['0', '1', '2', '3'])
                            expect(row('0').locator('[data-ui-row-act="down"]')).to_be_focused()           # ⬆️ is off at the top: the focus goes to ⬇️
                            page.keyboard.press('Space')
                            self.assertEqual(self.order(page), ['1', '0', '2', '3'])
                            press(row('2').locator('[data-ui-row-act="down"]'))
                            self.assertEqual(self.order(page), ['1', '0', '3', '2'])
                            expect(row('2').locator('[data-ui-row-act="up"]')).to_be_focused()           # ⬇️ is off at the bottom: the focus goes to ⬆️
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Moved: Gamma (4/4)')
                            page.evaluate("document.addEventListener('ui-rows', e => { if (e.detail.key === '3') e.preventDefault() }, {once: true})")
                            press(row('3').locator('[data-ui-row-act="delete"]'))                       # the page says no: nothing changes
                            self.assertEqual(self.order(page), ['1', '0', '3', '2'])
                            press(row('0').locator('[data-ui-row-act="delete"]'))                       # 🗑️ Alpha: the next row's 🗑️ takes the focus
                            self.assertEqual(self.order(page), ['1', '3', '2'])
                            expect(row('3').locator('[data-ui-row-act="delete"]')).to_be_focused()
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Deleted: Alpha')
                            page.keyboard.press('Enter')                                                # 🗑️ by key
                            press(row('2').locator('[data-ui-row-act="delete"]'))                       # the last row: the row above takes the focus
                            self.assertEqual(self.order(page), ['1'])
                            expect(row('1').locator('[data-ui-row-act="delete"]')).to_be_focused()
                            expect(row('1').locator('[data-ui-row-act="up"]')).to_be_disabled()
                            expect(row('1').locator('[data-ui-row-act="down"]')).to_be_disabled()
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Deleted: Gamma')
                            press(row('1').locator('[data-ui-row-act="delete"]'))                       # none left: the list keeps the focus
                            self.assertEqual(self.order(page), [])
                            expect(page.locator('.ui-rows-list')).to_be_focused()
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Deleted: Beta <b>')
                            seen = page.evaluate('window.seen')
                            self.assertEqual([(d['action'], d['key'], d['from'], d['to']) for d in seen],
                                             [('down', '0', 0, 1), ('up', '0', 1, 0), ('down', '0', 0, 1), ('down', '2', 2, 3), ('delete', '3', 2, -1),
                                              ('delete', '0', 1, -1), ('delete', '3', 1, -1), ('delete', '2', 1, -1), ('delete', '1', 0, -1)])
                            self.assertEqual(seen[0]['order'], ['1', '0', '2', '3'])
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})          # a page that links rows.js and adds a row itself
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/linked.html')
                    page.wait_for_function('window.rowsApi')
                    page.evaluate("""() => { const list = document.querySelector('.ui-rows-list'), row = list.lastElementChild.cloneNode(true);
                                             row.dataset.uiRow = 'new'; row.querySelector('.ui-row-text').textContent = 'Three'; list.append(row);
                                             rowsApi.refreshRows(document.querySelector('[data-ui-rows]')); rowsApi.bindRows(); rowsApi.bindRows(document); }""")
                    expect(page.locator('[data-ui-row="1"] [data-ui-row-act="down"]')).to_be_enabled()
                    expect(page.locator('[data-ui-row="new"] [data-ui-row-act="down"]')).to_be_disabled()
                    page.locator('[data-ui-row="0"] [data-ui-row-act="down"]').click()               # bound once: one click is one place
                    self.assertEqual(self.order(page), ['1', '0', 'new'])
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


class StudyBrowserTests(unittest.TestCase):
    """Real browser: pagination, touch-size choices, grading, and static fallback."""

    def test_study_sessions_on_phone_and_desktop(self):
        questions = [
            {"question": "Q" + str(i+1), "choices": ["違う", "正解 " + "長い選択肢" * 25],
             "answer": 1, "explain": "解説 < 2", "formula": "Var(Y)=a²Var(X)"}
            for i in range(3)
        ]
        spec = {"schema": pagelib.PAGE_SCHEMA, "title": "演習", "blocks": [
            {"type": "study", "id": "first", "page_size": 2, "questions": questions},
            {"type": "study", "id": "second", "questions": questions[:1]},
        ]}
        with serve_pages({"study.html": pagelib.page_document(spec)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (390, 1440):
                        with self.subTest(width=width):
                            context = browser.new_context(viewport={"width": width, "height": 844})
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.goto(origin + "/study.html")
                            root = page.locator("#ui-study-first")
                            cards = root.locator(".ui-study-card")
                            expect(root.locator("[data-study-controls]")).to_be_visible()
                            expect(cards.nth(2)).to_be_hidden()
                            expect(root.locator(".ui-progress-text")).to_have_text("0 / 3")
                            cards.nth(0).locator("input").nth(1).check()
                            cards.nth(1).locator("input").nth(0).check()
                            expect(root.locator(".ui-progress-text")).to_have_text("2 / 3")
                            root.locator('input[data-ui-pager-part="slider"]').fill("2")
                            expect(root.locator('[data-ui-pager-part="page"]')).to_have_text("2/2")
                            expect(cards.nth(0)).to_be_hidden()
                            expect(cards.nth(2)).to_be_visible()
                            page.evaluate("document.addEventListener('ui-study-graded', e => window.studyResult=e.detail)")
                            root.locator("[data-study-grade]").click()
                            expect(root.locator("[data-study-score]")).to_have_text("1 / 3 正解・誤答 1・未回答 1")
                            result = page.evaluate("window.studyResult")
                            self.assertEqual(result["answers"], [
                                {"index": 0, "choice": 1, "state": "correct"},
                                {"index": 1, "choice": 0, "state": "wrong"},
                                {"index": 2, "choice": None, "state": "unanswered"},
                            ])
                            single = page.locator("#ui-study-second")
                            expect(single.locator(".ui-progress-text")).to_have_text("0 / 1")
                            expect(single.locator("[data-study-nav], [data-ui-pager]")).to_have_count(0)
                            single.locator("input[type=radio]").nth(1).check()
                            single.locator("[data-study-grade]").click()
                            self.assertEqual(page.evaluate("window.studyResult.id"), "second")
                            self.assertEqual(page.evaluate("window.studyResult.correct"), 1)
                            root.locator("[data-study-wrong]").check()
                            expect(root.locator("[data-study-nav]")).to_be_hidden()
                            expect(cards.nth(0)).to_be_hidden()
                            expect(cards.nth(1)).to_be_visible()
                            expect(cards.nth(2)).to_be_hidden()
                            self.assertGreaterEqual(cards.nth(1).locator(".ui-study-choice").first.bounding_box()["height"], 44)
                            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
                            cards.nth(1).locator("input").nth(1).check()
                            expect(root.locator("[data-study-wrong]")).to_be_disabled()
                            expect(root.locator("[data-study-score]")).to_have_text("")
                            self.assertEqual(errors, [])
                            context.close()
                    context = browser.new_context(java_script_enabled=False)
                    page = context.new_page()
                    page.goto(origin + "/study.html")
                    root = page.locator("#ui-study-first")
                    expect(root.locator(".ui-study-card").nth(2)).to_be_visible()
                    expect(root.locator("[data-study-controls]")).to_be_hidden()
                    solution = root.locator("[data-study-solution]").first
                    solution.locator("summary").click()
                    self.assertIn("解説 < 2", solution.inner_text())
                    context.close()
                finally:
                    browser.close()


class QuizBrowserTests(unittest.TestCase):
    """Real browser: mode tabs, immediate quiz grading, hints, score and retry."""

    def test_quiz_and_mode_panels_on_phone_and_desktop(self):
        spec = {"schema": pagelib.PAGE_SCHEMA, "title": "工房", "blocks": [{
            "type": "mode-panels", "id": "lab", "panels": [
                {"mode": "simulation", "blocks": [
                    {"type": "text", "text": "条件と観測"},
                    {"type": "tabs", "id": "nested", "tabs": [
                        {"label": "A", "blocks": [{"type": "text", "text": "inner A"}]},
                        {"label": "B", "blocks": [{"type": "text", "text": "inner B"}]},
                    ]},
                ]},
                {"mode": "explanation", "blocks": [{"type": "text", "text": "解説ノート"}]},
                {"mode": "quiz", "blocks": [{"type": "quiz", "id": "affine", "title": "計算クイズ", "questions": [
                    {"question": "Var(Y) は？", "choices": ["5", "20", "107"], "answer": 1,
                     "hints": ["定数の加算に注目", "分散は a² 倍"], "explain": "2² × 5 = 20"},
                    {"kind": "number", "question": "g は？", "answer": 9.8, "tolerance": 0.05,
                     "unit": "m/s²", "hint": "地球表面", "explain": "およそ 9.8 m/s²"},
                    {"kind": "multi", "question": "偶数？", "choices": ["2", "3", "4"],
                     "answer": [2, 0], "explain": "2 と 4"},
                    {"kind": "text", "question": "記号？", "answer": ["A&B", "AとB"],
                     "explain": "文字列一致"},
                ]}]},
            ]}]}
        with serve_pages({"quiz.html": pagelib.page_document(spec)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (390, 1440):
                        with self.subTest(width=width):
                            context = browser.new_context(viewport={"width": width, "height": 844})
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.goto(origin + "/quiz.html")
                            expect(page.locator('[data-ui-mode="simulation"]')).to_be_visible()
                            page.locator('label[for="ui-tabs-nested-1"]').click()
                            expect(page.get_by_text("inner B")).to_be_visible()
                            self.assertEqual(page.locator("[data-ui-mode-panels] > [data-ui-mode]").count(), 3)
                            self.assertEqual(page.locator("[data-ui-tabs]:not([data-ui-mode-panels]) .ui-tab-panel[data-ui-mode]").count(), 0)
                            page.locator('label[for="ui-tabs-lab-2"]').click()
                            root = page.locator("#ui-quiz-affine")
                            card = root.locator(".ui-quiz-card").nth(0)
                            expect(root.locator("[data-quiz-controls]")).to_be_visible()
                            expect(root.locator(".ui-quiz-card").nth(1)).to_be_hidden()
                            card.locator("[data-quiz-hint]").click()
                            expect(card.locator('[data-quiz-hint-text="1"]')).to_be_visible()
                            card.locator("[data-quiz-hint]").click()
                            expect(card.locator('[data-quiz-hint-text="2"]')).to_be_visible()
                            card.locator("input[type=radio]").nth(1).check()
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("正解")
                            expect(card.locator("[data-quiz-explain]")).to_be_visible()
                            card.locator("[data-quiz-submit]").click()
                            card = root.locator(".ui-quiz-card").nth(1)
                            card.locator("[data-quiz-number]").fill("9.8")
                            page.evaluate("document.addEventListener('ui-quiz-complete', e => window.quizResult=e.detail)")
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("正解")
                            card.locator("[data-quiz-submit]").click()
                            card = root.locator(".ui-quiz-card").nth(2)
                            # A host may render interactive explanation content; it is not an answer.
                            slot = card.locator("[data-quiz-explain-slot]")
                            slot.evaluate("""node => {
                                const check = document.createElement("input");
                                check.type = "checkbox"; check.value = "1"; check.checked = true;
                                const number = document.createElement("input");
                                number.type = "number"; number.value = "42";
                                node.append(check, number);
                            }""")
                            host_check = slot.locator("input[type=checkbox]")
                            host_number = slot.locator("input[type=number]")
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_be_hidden()
                            card.locator("fieldset input[type=checkbox]").nth(2).check()
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("不正解。正解: A. 2 / C. 4")
                            expect(host_check).to_be_checked()
                            expect(host_check).to_be_enabled()
                            expect(host_number).to_have_value("42")
                            expect(host_number).to_be_enabled()
                            card.locator("[data-quiz-submit]").click()
                            card = root.locator(".ui-quiz-card").nth(3)
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_be_hidden()
                            card.locator("[data-quiz-text]").fill("a&b")
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("不正解。正解: A&B / AとB")
                            card.locator("[data-quiz-submit]").click()
                            expect(root.locator("[data-quiz-score]")).to_have_text("2 / 4 正解")
                            self.assertEqual(page.evaluate("window.quizResult.correct"), 2)
                            root.locator("[data-quiz-retry-wrong]").click()
                            multi = root.locator(".ui-quiz-card").nth(2)
                            expect(multi).to_be_visible()
                            self.assertEqual(multi.locator("fieldset input:checked").count(), 0)
                            expect(host_check).to_be_checked()
                            expect(host_number).to_have_value("42")
                            multi.locator("fieldset input[type=checkbox]").nth(2).check()
                            multi.locator("fieldset input[type=checkbox]").nth(0).check()
                            multi.locator("[data-quiz-submit]").click()
                            expect(multi.locator("[data-quiz-feedback]")).to_have_text("正解")
                            multi.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-text]")).to_have_value("")
                            card.locator("[data-quiz-text]").fill("AとB")
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("正解")
                            card.locator("[data-quiz-submit]").click()
                            expect(root.locator("[data-quiz-score]")).to_have_text("2 / 2 正解")
                            root.locator("[data-quiz-retry]").click()
                            expect(root.locator(".ui-quiz-card").nth(0)).to_be_visible()
                            self.assertEqual(root.locator(".ui-quiz-card > fieldset input[type=checkbox]:checked").count(), 0)
                            expect(host_check).to_be_checked()
                            expect(host_number).to_have_value("42")
                            self.assertEqual(root.locator(".ui-quiz-card > fieldset input[type=checkbox]").evaluate_all(
                                "items => items.map(input => input.value)"), ["0", "1", "2"])
                            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
                            self.assertEqual(errors, [])
                            context.close()
                    context = browser.new_context(java_script_enabled=False)
                    page = context.new_page()
                    page.goto(origin + "/quiz.html")
                    page.locator('label[for="ui-tabs-lab-2"]').click()
                    root = page.locator("#ui-quiz-affine")
                    expect(root.locator(".ui-quiz-card").nth(1)).to_be_visible()
                    expect(root.locator("[data-quiz-controls]")).to_be_hidden()
                    root.locator("[data-quiz-static]").first.locator("summary").click()
                    self.assertIn("2² × 5 = 20", root.locator("[data-quiz-static]").first.inner_text())
                    context.close()
                finally:
                    browser.close()


class BusyProgressBrowserTests(unittest.TestCase):
    """⏳ busy_html (#269 04) and 📊 progress_html (#269 05) outside the chat, on a phone (mobile-390x844) and a PC (desktop-1440x900): the status line
    is read while the region is aria-busy and says the done text after, the bar is a progressbar whose value, 0 and maximum reach the accessibility
    tree, value / maximum is written beside it as given, and indeterminate drops the value. Pages without an import use the ui-busy / ui-progress events."""

    def test_busy_and_progress_on_both_sizes(self):
        busy = componentslib.component_parts('busy', '写真を読み込み中…', trusted_html='<ul id="photos"><li>1</li></ul>', done='読み込みました', id='photos-busy')
        progress = componentslib.component_parts('progress', '書き出し', id='export', value=0, maximum=8)
        body = ('<main class="ui-page">' + busy['html'] + progress['html'] + '</main>'
                + sharedlib.module_script(busy['js'] + 'window.setProgress=setProgress;'))
        with serve_pages({'busy.html': pagelib.render_document(trusted_html=body, title='Busy and progress', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, viewport, touch in (('mobile-390x844', {'width': 390, 'height': 844}, True), ('desktop-1440x900', {'width': 1440, 'height': 900}, False)):
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/busy.html')
                            cdp = context.new_cdp_session(page)
                            def ax(role):
                                nodes = [n for n in cdp.send('Accessibility.getFullAXTree')['nodes'] if n.get('role', {}).get('value') == role and not n.get('ignored')]
                                return [{'name': n.get('name', {}).get('value'), 'value': n.get('value', {}).get('value'),
                                         **{p['name']: p['value'].get('value') for p in n.get('properties', []) if p['name'] in ('valuemin', 'valuemax', 'busy')}} for n in nodes]
                            fire = lambda selector, kind, detail: page.locator(selector).evaluate(
                                '(e, [kind, detail]) => e.dispatchEvent(new CustomEvent(kind, {bubbles: true, detail}))', [kind, detail])
                            status = page.get_by_role('status')
                            expect(status).to_match_aria_snapshot('- status: 写真を読み込み中…')            # the mark is aria-hidden
                            expect(page.locator('#photos-busy [data-ui-busy-body]')).to_have_attribute('aria-busy', 'true')
                            self.assertTrue(page.locator('.ui-busy-mark').is_visible())
                            fire('#photos', 'ui-busy', {'busy': False})   # an event from inside the region
                            expect(status).to_match_aria_snapshot('- status: 読み込みました')
                            expect(page.locator('#photos-busy [data-ui-busy-body]')).to_have_attribute('aria-busy', 'false')
                            self.assertFalse(page.locator('.ui-busy-mark').is_visible())
                            fire('#photos-busy', 'ui-busy', {'busy': True, 'text': 'もう一度…'})
                            expect(status).to_match_aria_snapshot('- status: もう一度…')
                            bar = page.get_by_role('progressbar', name='書き出し')
                            expect(bar).to_have_count(1)
                            text = page.locator('.ui-progress-text')
                            expect(text).to_have_text('0 / 8')
                            self.assertEqual(ax('progressbar'), [{'name': '書き出し', 'value': 0, 'valuemin': 0, 'valuemax': 8}])
                            fire('#export', 'ui-progress', {'value': 3})
                            expect(text).to_have_text('3 / 8')
                            self.assertEqual(ax('progressbar')[0]['value'], 3)
                            page.evaluate('setProgress(document.querySelector("[data-ui-progress]"), 0.1 + 0.2, 1)')
                            expect(text).to_have_text('0.30000000000000004 / 1')                     # as given, never rounded
                            fire('#export', 'ui-progress', {'value': None})
                            expect(text).to_have_text('')
                            self.assertTrue(page.locator('#export').evaluate('e => e.matches(":indeterminate") && !e.hasAttribute("value")'))
                            self.assertIsNone(ax('progressbar')[0]['value'])                        # indeterminate: no aria-valuenow
                            self.assertEqual(page.evaluate("() => { const box = document.querySelector('[data-ui-progress]'), out = []; "
                                "for (const args of [[2, 0], [Number.NaN], [-1], [9]]) { try { setProgress(box, ...args) } catch (e) { out.push(e.name) } } return out }"), ['RangeError'] * 4)
                            self.assertEqual(page.evaluate('getComputedStyle(document.querySelector("#export")).animationName'), 'none')
                            width = page.locator('#export').bounding_box()['width']
                            self.assertGreater(width, viewport['width'] / 2 if touch else 400)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()



class ProgressRingBrowserTests(unittest.TestCase):
    """⭕ progress_html(..., shape="ring") (#269 投稿 2-04) on a phone (mobile-390x844) and a PC (desktop-1440x900): the circle is a
    progressbar whose value, 0 and maximum reach the accessibility tree, value / maximum is written as given, the arc uses those same
    numbers (never rounded), and indeterminate drops the value. Pages without an import use the ui-progress event. Nothing moves."""

    def test_the_ring_reports_the_same_numbers_on_both_sizes(self):
        progress = componentslib.component_parts('progress', '書き出し', id='export', value=0, maximum=8, shape='ring')
        waiting = controlslib.progress_html('Export', id='exp', shape='ring', indeterminate='Waiting')
        body = ('<main class="ui-page">' + progress['html'] + waiting + '</main>'
                + sharedlib.module_script(progress['js'] + 'window.setProgress=setProgress;'))
        with serve_pages({'ring.html': pagelib.render_document(trusted_html=body, title='Progress ring', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/ring.html')
                            cdp = context.new_cdp_session(page)
                            def ax():
                                nodes = [n for n in cdp.send('Accessibility.getFullAXTree')['nodes']
                                         if n.get('role', {}).get('value') == 'progressbar' and not n.get('ignored')]
                                return [{'name': n.get('name', {}).get('value'), 'value': n.get('value', {}).get('value'),
                                         **{p['name']: p['value'].get('value') for p in n.get('properties', [])
                                            if p['name'] in ('valuemin', 'valuemax')}} for n in nodes]
                            fire = lambda detail: page.locator('#export').evaluate(
                                '(e, detail) => e.dispatchEvent(new CustomEvent("ui-progress", {bubbles: true, detail}))', detail)
                            expect(page.get_by_role('progressbar', name='書き出し')).to_have_count(1)
                            expect(page.get_by_role('progressbar', name='Export')).to_have_count(1)
                            box = page.locator('[data-ui-progress]').filter(has=page.locator('#export'))
                            face = box.locator('.ui-progress-ring-face')
                            arc = box.locator('.ui-progress-ring-value')
                            text = box.locator('.ui-progress-text')
                            export_ax = lambda: next(row for row in ax() if row['name'] == '書き出し')
                            expect(text).to_have_text('0 / 8')
                            self.assertEqual(export_ax(), {'name': '書き出し', 'value': 0, 'valuemin': 0, 'valuemax': 8})
                            self.assertEqual(arc.get_attribute('pathLength'), '8')
                            self.assertEqual(arc.get_attribute('stroke-dasharray'), '0 8')
                            self.assertTrue(face.is_visible())
                            self.assertGreaterEqual(face.bounding_box()['width'], 48)
                            hidden = page.locator('#export').evaluate(
                                "e => { const s = getComputedStyle(e); return [s.width, s.height, s.clipPath, s.position] }")
                            self.assertEqual(hidden[0], '1px')
                            self.assertEqual(hidden[1], '1px')
                            self.assertIn('inset(50%)', hidden[2])
                            self.assertEqual(hidden[3], 'absolute')
                            fire({'value': 3})
                            expect(text).to_have_text('3 / 8')
                            self.assertEqual(export_ax()['value'], 3)
                            self.assertEqual(arc.get_attribute('stroke-dasharray'), '3 8')
                            page.evaluate('setProgress(document.querySelector("[data-ui-progress]"), 0.1 + 0.2, 1)')
                            expect(text).to_have_text('0.30000000000000004 / 1')
                            self.assertEqual(arc.get_attribute('pathLength'), '1')
                            self.assertEqual(arc.get_attribute('stroke-dasharray'), '0.30000000000000004 1')
                            fire({'value': None})
                            expect(text).to_have_text('不定')
                            wait_box = page.locator('[data-ui-progress-indeterminate="Waiting"]')
                            wait_text = wait_box.locator('.ui-progress-text')
                            expect(wait_text).to_have_text('Waiting')
                            wait_box.evaluate('e => setProgress(e, 1, 4)')
                            expect(wait_text).to_have_text('1 / 4')
                            wait_box.evaluate('e => setProgress(e, null)')
                            expect(wait_text).to_have_text('Waiting')
                            self.assertTrue(page.locator('#export').evaluate('e => e.matches(":indeterminate") && !e.hasAttribute("value")'))
                            self.assertIsNone(export_ax()['value'])
                            self.assertEqual(arc.get_attribute('pathLength'), '24')
                            self.assertEqual(arc.get_attribute('stroke-dasharray'), '1 1')
                            # A 25% solid arc would be pathLength 4 / dash 1 3; the dashed ring must not match that.
                            self.assertNotEqual((arc.get_attribute('pathLength'), arc.get_attribute('stroke-dasharray')), ('4', '1 3'))
                            page.emulate_media(forced_colors='active')
                            strokes = box.evaluate("""e => {
                                const stroke = sel => getComputedStyle(e.querySelector(sel)).stroke;
                                return [stroke('.ui-progress-ring-track'), stroke('.ui-progress-ring-value')];
                            }""")
                            self.assertTrue(strokes[0] and strokes[1], strokes)
                            self.assertNotEqual(strokes[0], strokes[1], strokes)
                            page.emulate_media(forced_colors='none')
                            self.assertEqual(page.evaluate(
                                "() => { const box = document.querySelector('[data-ui-progress]'), out = []; "
                                "for (const args of [[2, 0], [Number.NaN], [-1], [9]]) { try { setProgress(box, ...args) } catch (e) { out.push(e.name) } } return out }"),
                                ['RangeError'] * 4)
                            self.assertEqual(page.evaluate('getComputedStyle(document.querySelector(".ui-progress-ring-value")).animationName'), 'none')
                            self.assertEqual(page.evaluate('getComputedStyle(document.querySelector(".ui-progress-ring-svg")).transitionDuration'), '0s')
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

class ProgressShapesBrowserTests(unittest.TestCase):
    """📏 progress_html(shape="ticks"), 🫙 shape="tank" and 🧇 waffle_html on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): each is a
    progressbar with its value and maximum in the accessibility tree, "value / maximum" as given, the first value marks lit (filled, the rest
    outlined) or the tank's level at value of maximum; setProgress and the ui-progress event redraw them (marks made and dropped with the maximum);
    ticks and a waffle refuse a part step; nothing transitions or animates and nothing overflows."""

    def test_ticks_tank_and_waffle_show_the_same_numbers_on_both_sizes(self):
        ticks = componentslib.component_parts('progress', '手順', id='ticks', value=7, maximum=10, shape='ticks')
        body = ('<main class="ui-page">' + ticks['html'] + controlslib.progress_html('水位', id='tank', value=3, maximum=8, shape='tank')
                + controlslib.waffle_html('達成', id='waffle', value=72) + controlslib.progress_html('待ち', id='wait', maximum=4, shape='ticks')
                + controlslib.progress_html('棒', id='plain', value=1, maximum=2) + '</main>'
                + sharedlib.module_script(ticks['js'] + 'window.setProgress=setProgress;'))
        with serve_pages({'shapes.html': pagelib.render_document(trusted_html=body, title='Progress shapes', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/shapes.html')
                            page.wait_for_function('typeof window.setProgress === "function"')
                            box = lambda key: page.locator('[data-ui-progress]').filter(has=page.locator(f'#{key}'))
                            text = lambda key: box(key).locator('.ui-progress-text')
                            native = lambda key: page.locator(f'#{key}').evaluate('e => [e.hasAttribute("value") ? e.value : null, e.max]')
                            set_ = lambda key, *args: page.locator(f'#{key}').evaluate('(e, a) => setProgress(e.closest("[data-ui-progress]"), ...a)', list(args))
                            fire = lambda key, detail: page.locator(f'#{key}').evaluate(
                                '(e, detail) => e.dispatchEvent(new CustomEvent("ui-progress", {bubbles: true, detail}))', detail)

                            def marks(key):
                                return box(key).locator('.ui-progress-dot').evaluate_all('ds => [ds.length, ds.filter(d => d.hasAttribute("data-on")).length]')

                            for key, label in (('ticks', '手順'), ('tank', '水位'), ('waffle', '達成'), ('wait', '待ち')):
                                expect(page.get_by_role('progressbar', name=label)).to_have_count(1)
                            # 📏 7 of 10 ticks lit: filled, the rest outlined, all on the screen
                            expect(text('ticks')).to_have_text('7 / 10')
                            self.assertEqual(native('ticks'), [7, 10])
                            self.assertEqual(marks('ticks'), [10, 7])
                            lit, off = box('ticks').locator('.ui-progress-dot').evaluate_all(
                                'ds => [ds[0], ds[9]].map(d => getComputedStyle(d).backgroundColor)')
                            self.assertNotEqual(lit, off)
                            self.assertEqual(off, 'rgba(0, 0, 0, 0)')
                            for dot in box('ticks').locator('.ui-progress-dot').all():
                                b = dot.bounding_box()
                                self.assertTrue(b['width'] >= 8 and b['height'] >= 20 and 0 <= b['x'] and b['x'] + b['width'] <= viewport['width'], b)
                            # 🧇 72 of 100 as 10 rows of 10
                            expect(text('waffle')).to_have_text('72 / 100')
                            self.assertEqual(native('waffle'), [72, 100])
                            self.assertEqual(marks('waffle'), [100, 72])
                            spots = box('waffle').locator('.ui-progress-dot').evaluate_all(
                                'ds => ds.map(d => { const r = d.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)] })')
                            self.assertEqual((len({x for x, _ in spots}), len({y for _, y in spots})), (10, 10))
                            self.assertEqual(spots[10][1] > spots[9][1], True)                     # the 11th dot starts the second row
                            # 🫙 3 of 8: the level is 3/8 of the inside and stands on the floor
                            expect(text('tank')).to_have_text('3 / 8')
                            level = box('tank').locator('[data-ui-progress-tank]')
                            self.assertEqual((level.get_attribute('height'), box('tank').locator('svg').get_attribute('viewBox')), ('3', '0 0 1 8'))
                            inside = box('tank').locator('svg').evaluate('s => { const r = s.getBoundingClientRect(), b = parseFloat(getComputedStyle(s).borderTopWidth); return [r.top + b, r.bottom - b] }')
                            fill = level.bounding_box()
                            self.assertAlmostEqual(fill['height'], (inside[1] - inside[0]) * 3 / 8, delta=0.6)
                            self.assertAlmostEqual(fill['y'] + fill['height'], inside[1], delta=0.6)
                            # indeterminate ticks: none lit, and 不定 beside them
                            expect(text('wait')).to_have_text('不定')
                            self.assertEqual(marks('wait'), [4, 0])
                            # setProgress and ui-progress redraw them, as given
                            set_('ticks', 3, 5)
                            expect(text('ticks')).to_have_text('3 / 5')
                            self.assertEqual(marks('ticks'), [5, 3])
                            set_('ticks', 12, 12)
                            self.assertEqual(marks('ticks'), [12, 12])
                            set_('ticks', None)
                            expect(text('ticks')).to_have_text('不定')
                            self.assertEqual(marks('ticks'), [12, 0])
                            self.assertEqual(native('ticks'), [None, 12])
                            fire('waffle', {'value': 100})
                            expect(text('waffle')).to_have_text('100 / 100')
                            self.assertEqual(marks('waffle'), [100, 100])
                            page.evaluate('setProgress(document.getElementById("tank").closest("[data-ui-progress]"), 0.1 + 0.2, 1)')
                            expect(text('tank')).to_have_text('0.30000000000000004 / 1')
                            self.assertEqual((level.get_attribute('height'), box('tank').locator('svg').get_attribute('viewBox'),
                                              box('tank').locator('g').get_attribute('transform')), ('0.30000000000000004', '0 0 1 1', 'matrix(1 0 0 -1 0 1)'))
                            fire('tank', {'value': None})
                            expect(text('tank')).to_have_text('不定')
                            self.assertEqual(level.get_attribute('height'), '0')
                            fire('plain', {'value': 2})
                            expect(text('plain')).to_have_text('2 / 2')
                            fire('plain', {'value': None})
                            expect(text('plain')).to_have_text('')                              # a bar says nothing while indeterminate
                            # a part step is refused by ticks and a waffle (the tank takes any number)
                            self.assertEqual(page.evaluate(
                                "() => { const box = document.getElementById('waffle').closest('[data-ui-progress]'), out = []; "
                                "for (const args of [[1.5], [1, 101], [1, 2.5], [0, 0], [101]]) { try { setProgress(box, ...args) } catch (e) { out.push(e.name) } } return out }"),
                                ['RangeError'] * 5)
                            set_('tank', 2.5, 7.5)
                            expect(text('tank')).to_have_text('2.5 / 7.5')
                            page.emulate_media(forced_colors='active')
                            lit, off = box('waffle').locator('.ui-progress-dot').evaluate_all(
                                'ds => { setProgress(ds[0].closest("[data-ui-progress]"), 1); return [ds[0], ds[1]].map(d => getComputedStyle(d).backgroundColor) }')
                            self.assertNotEqual(lit, off)
                            page.emulate_media(forced_colors='none')
                            self.assertTrue(page.evaluate("() => [...document.querySelectorAll('.ui-progress-dot, .ui-progress-tank, .ui-progress-tank-fill')].every(e => {"
                                                          " const s = getComputedStyle(e); return s.animationName === 'none' && parseFloat(s.transitionDuration) === 0 })"))
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

class TableBrowserTests(unittest.TestCase):
    """component_document("table", spec): an escaped table in its own scroller, styled by shell.css under every theme, no script.
    The GIF walks the themes and scrolls the table sideways on a phone; ``PSWB_GIFS="DIR [--prefix P] [--suffix S] [--timestamp] [--git-commit] [--force]"``
    keeps it as DIR/<P>component-table<S>[-<run detail>...].gif through btklib.gif_recorder.gif_targets_from (the recorders' shared naming rules)."""

    def test_the_table_scrolls_inside_its_box_on_a_phone_and_follows_every_theme(self):
        table_tile = '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="40"><rect width="64" height="40" fill="#3fb950"/></svg>'
        sys.path.insert(0, str(ROOT / 'tools'))
        from PIL import Image
        from pswlib.components import component_document
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        with serve_pages({'table.html': component_document('table', table_spec(), document_title='Table'), 'tile.svg': table_tile}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 560})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/table.html')
                    page.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth > 0)")
                    expect(page.locator('th[scope="row"]')).to_have_count(3)
                    expect(page.locator('td[data-missing]')).to_have_text('not run')
                    expect(page.locator('td a[href="./log.txt"]')).to_have_text('log <b>')
                    self.assertEqual(page.locator('td[data-num]').first.evaluate('e => getComputedStyle(e).textAlign'), 'right')
                    self.assertEqual(set(page.evaluate("[...document.images].map(i => i.getBoundingClientRect().width)")), {64})   # no shrinking in narrow columns
                    box = page.locator('.ui-shell-scroll')
                    self.assertGreater(box.evaluate('e => e.scrollWidth - e.clientWidth'), 0)        # the table scrolls in its box...
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)   # ...not the page
                    cam, borders = gif_recorder.GifCamera(page, crop='.ui-shell-scroll'), set()
                    for theme in (*THEMES, *CANDIDATE_THEMES):
                        page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                        borders.add(page.locator('td').first.evaluate('e => getComputedStyle(e).borderBottomColor'))
                        cam.hold(400)
                    page.evaluate("document.body.dataset.uiTheme = 'modern'")
                    for step in range(1, 9):
                        box.evaluate('(e, f) => e.scrollLeft = (e.scrollWidth - e.clientWidth) * f', step / 8)
                        cam.hold(120)
                    cam.hold(600)
                    self.assertGreater(len(borders), 1)                                  # the border follows the theme tokens
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    frames = Image.open(__import__('io').BytesIO(gif))
                    self.assertTrue(gif.startswith(b'GIF89a') and getattr(frames, 'n_frames', 1) > 1)
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-table'])['component-table'].write_bytes(gif)
                finally:
                    browser.close()


class CarouselBrowserTests(unittest.TestCase):
    """component_document("carousel", slides, label=...) (#269 12): on a phone (390x844) a tap on ⬅️ ➡️ or a dot and a real touch swipe on the
    slide change it; on a PC (1440x900) clicks and ←/→/Home/End do. One slide shows at a time, the dots and n/N follow, ⬅️ ➡️ turn off at the
    ends (unless wrap) without losing the keys, and nothing spills out of the window."""

    SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"><rect width="320" height="180" fill="{}"/></svg>'

    def shown(self, page):
        return page.evaluate("""() => { const root = document.querySelector('[data-ui-carousel]'), slides = [...root.querySelectorAll('[data-ui-slide]')];
            return [slides.filter(s => !s.hidden).map(s => slides.indexOf(s)), [...root.querySelectorAll('[aria-current]')].map(d => +d.dataset.uiCarouselTo),
                    root.querySelector('.ui-carousel-at').textContent + ' ' + [...root.querySelectorAll('[data-ui-carousel-to]')].map(d => d.textContent).join('')] }""")

    def swipe(self, session, x0, x1, y0, y1=None):
        y1 = y0 if y1 is None else y1
        session.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x0, 'y': y0}]})
        for f in (0.25, 0.5, 0.75, 1):
            session.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x0 + (x1 - x0) * f, 'y': y0 + (y1 - y0) * f}]})
        session.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    def test_the_console_shelf_swipes_sideways_and_each_console_opens_its_page(self):
        """🎮 carousel_html(shelf=True): on a phone the row of consoles scrolls sideways (the page itself never gets wider),
        each console snaps to the start, ✚ screen ●● sit in one line with the name under them, and a tap opens the console's own page.
        ``PSWB_GIFS`` keeps component-console-shelf.gif."""
        from pswlib.components import component_document
        cards = [{'title': name, 'href': f'{name.lower()}.html', 'text': text, 'emoji': emoji} for name, text, emoji in
                 (('SSIS', '科学計算', '🧪'), ('DRAgoWing', '描画', '🐉'), ('PSWB', '共通UI', '🧩'), ('MAKIMONO', '巻物', '📜'))]
        pages = {f'{c["title"].lower()}.html': pagelib.render_document(trusted_html=f'<main class="ui-page"><h1>{c["title"]}</h1></main>', title=c['title'])
                 for c in cards}
        with serve_pages({'shelf.html': component_document('carousel', cards, label='Repos', shelf=True, document_title='Shelf'), **pages}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    context = browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/shelf.html')
                    cam = gif_recorder.GifCamera(page)
                    row = page.locator('.ui-shelf-row')
                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), 390)
                    self.assertGreater(row.evaluate('r => r.scrollWidth - r.clientWidth'), 0)
                    first = page.locator('.ui-console').first
                    boxes = {part: first.locator(f'.ui-console-{part}').bounding_box() for part in ('pad', 'screen', 'keys', 'name')}
                    self.assertTrue(boxes['pad']['x'] < boxes['screen']['x'] < boxes['keys']['x'], boxes)
                    self.assertGreaterEqual(boxes['name']['y'], boxes['screen']['y'] + boxes['screen']['height'], boxes)
                    self.assertEqual(first.locator('.ui-console-screen').evaluate('s => [s.clientWidth, s.clientHeight]'), [144, 96])   # 📐 an <img>'s width and height
                    cam.hold(500)
                    page.mouse.move(300, boxes['screen']['y'] + boxes['screen']['height'] / 2)   # 🖱️ a sideways wheel over the row
                    for _ in range(2):
                        page.mouse.wheel(240, 0)
                        page.wait_for_timeout(400)
                        cam.hold(400)
                    page.wait_for_function('r => r.scrollLeft > 200', arg=row.element_handle())
                    page.wait_for_timeout(300)                                                       # 🧲 the snap settles
                    left = row.evaluate('r => r.scrollLeft')
                    starts = row.evaluate('r => [...r.children].map(li => li.offsetLeft - r.offsetLeft)')
                    self.assertTrue(any(abs(left - x) <= 16 for x in starts), (left, starts))                    # snapped to a console's start
                    self.assertEqual(page.evaluate('scrollX'), 0)
                    page.locator('.ui-console', has_text='MAKIMONO').tap()
                    expect(page.locator('h1')).to_have_text('MAKIMONO')
                    cam.hold(500)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-console-shelf'])['component-console-shelf'].write_bytes(gif)
                finally:
                    browser.close()

    def test_the_carousel_moves_by_tap_swipe_click_and_keys_at_both_sizes(self):
        from pswlib.components import component_document
        slides = [{'src': 'red.svg', 'alt': 'Red', 'caption': 'A red card ' + 'wide' * 30}, {'src': 'green.svg', 'alt': 'Green'}, {'src': 'blue.svg', 'alt': 'Blue'}]
        files = {f'{c}.svg': self.SVG.format(c) for c in ('red', 'green', 'blue')}
        parts = componentslib.component_parts('carousel', slides, label='Linked', wrap=True)
        linked = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main><script type="module">import {bindCarousel, showSlide} from "./carousel.js";'
                                    'window.carouselApi = {bindCarousel, showSlide};</script>', title='Carousel', css=sourceslib.bundled_css() + parts['css'])
        with serve_pages({'carousel.html': component_document('carousel', slides, label='Cards', document_title='Carousel'),
                                      'linked.html': linked, 'carousel.js': parts['js'], **files,
                                      'many.html': component_document('carousel', slides * 3, label='Many', document_title='Carousel')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/carousel.html')
                            page.wait_for_function("[...document.images].filter(i => i.offsetParent).every(i => i.complete && i.naturalWidth > 0)")
                            page.evaluate("window.seen = []; document.addEventListener('ui-carousel', e => seen.push(e.detail))")
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            sizes = page.eval_on_selector_all('.ui-carousel-go, .ui-carousel-dot', 'bs => bs.map(b => { const r = b.getBoundingClientRect(); return [r.width, r.height, r.right] })')
                            self.assertTrue(all(w >= 44 and h >= 44 and right <= viewport['width'] for w, h, right in sizes), sizes)
                            self.assertEqual(self.shown(page), [[0], [0], '1/3 ●○○'])
                            prev, nxt = page.locator('[data-ui-carousel-go="prev"]'), page.locator('[data-ui-carousel-go="next"]')
                            expect(prev).to_be_disabled()
                            image = page.locator('[data-ui-slide]:not([hidden]) img')
                            if touch:
                                session = context.new_cdp_session(page)
                                nxt.tap()
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                                box = page.locator('[data-ui-slide]:not([hidden]) img').bounding_box()
                                y = box['y'] + box['height'] / 2
                                self.swipe(session, 300, 100, y)                                        # ⬅ a finger to the left: the next slide
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ○○●'])
                                expect(nxt).to_be_disabled()
                                self.swipe(session, 300, 100, y)                                        # the last slide: no further
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ○○●'])
                                self.swipe(session, 100, 300, y)                                        # ➡ back
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                                self.swipe(session, 200, 230, y)                                        # too short
                                self.swipe(session, 200, 260, y, y - 120)                               # mostly up and down: the page's own
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                                page.locator('[data-ui-carousel-to="0"]').tap()
                                self.assertEqual(self.shown(page), [[0], [0], '1/3 ●○○'])
                                self.assertEqual(page.evaluate('seen'), [{'index': i, 'count': 3} for i in (1, 2, 1, 0)])
                            else:
                                image.click()                                                           # a mouse press or drag on the slide is not a swipe
                                box = image.bounding_box()
                                page.mouse.move(box['x'] + 250, box['y'] + 60)
                                page.mouse.down()
                                page.mouse.move(box['x'] + 50, box['y'] + 60, steps=4)
                                page.mouse.up()
                                self.assertEqual(self.shown(page), [[0], [0], '1/3 ●○○'])
                                session = context.new_cdp_session(page)
                                pen = lambda kind, x, y: session.send('Input.dispatchMouseEvent', {'type': kind, 'x': box['x'] + x, 'y': box['y'] + y, 'button': 'left',
                                                                                                   'buttons': 0 if kind == 'mouseReleased' else 1, 'clickCount': 1, 'pointerType': 'pen'})
                                for x0, y0, x1, y1 in ((250, 20, 190, 140), (250, 60, 50, 60)):                 # a pen: mostly down is not a swipe; to the left is
                                    pen('mousePressed', x0, y0)
                                    pen('mouseMoved', x1, y1)
                                    pen('mouseReleased', x1, y1)
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                                prev.click()
                                nxt.click()
                                nxt.click()
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ○○●'])
                                expect(nxt).to_be_disabled()
                                expect(page.locator('[data-ui-carousel]')).to_be_focused()            # ➡️ went off under the focus: the slider keeps it
                                page.keyboard.press('ArrowLeft')
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                                page.keyboard.press('Home')
                                self.assertEqual(self.shown(page), [[0], [0], '1/3 ●○○'])
                                page.keyboard.press('End')
                                page.keyboard.press('ArrowRight')
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ○○●'])
                                page.keyboard.press('Control+Home')                                     # a shortcut with a modifier is the browser's
                                page.keyboard.press('a')
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ○○●'])
                                page.locator('[data-ui-carousel-to="1"]').focus()
                                page.keyboard.press('Enter')
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                                page.keyboard.press('Enter')                                           # the current dot again: nothing new to say
                                self.assertEqual(page.evaluate('seen'), [{'index': i, 'count': 3} for i in (1, 0, 1, 2, 1, 0, 2, 1)])
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # nine dots wrap onto a second line on a phone
                    page.goto(origin + '/many.html')
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 390)
                    self.assertTrue(all(r <= 390 for r in page.eval_on_selector_all('.ui-carousel-bar button', 'bs => bs.map(b => b.getBoundingClientRect().right)')))
                    page.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # wrap, a text field in a slide, and binding twice
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/linked.html')
                    page.wait_for_function('window.carouselApi')
                    page.evaluate("carouselApi.bindCarousel(); carouselApi.bindCarousel(document)")
                    expect(page.locator('[data-ui-carousel-go="prev"]')).to_be_enabled()
                    page.locator('[data-ui-carousel-go="prev"]').click()                       # bound once: one click is one step, round to the last
                    self.assertEqual(self.shown(page), [[2], [2], '3/3 ○○●'])
                    page.locator('[data-ui-carousel-go="next"]').click()
                    self.assertEqual(self.shown(page), [[0], [0], '1/3 ●○○'])
                    page.evaluate("document.querySelector('[data-ui-slide]:not([hidden]) figcaption').append(Object.assign(document.createElement('input'), {value: 'abc'}))")
                    page.locator('[data-ui-carousel] input').focus()
                    page.keyboard.press('ArrowLeft')                                            # the text field keeps its arrows
                    self.assertEqual(self.shown(page), [[0], [0], '1/3 ●○○'])
                    self.assertEqual(page.evaluate("carouselApi.showSlide(document.querySelector('[data-ui-carousel]'), 1)"), 1)
                    self.assertEqual(self.shown(page), [[1], [1], '2/3 ○●○'])
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


class CompareSliderBrowserTests(unittest.TestCase):
    """🔀 compare_slider_html on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the native range moves the cut of the before image
    (hit testing follows the clip, so what is under a point is what shows there), a tap or a click on its track and ←/→/Home/End move it,
    aria-valuetext says both shares, ui-compare reports each move, setCompare takes whole numbers 0 to 100; nothing overflows, transitions or
    animates, and with no script the cut stays where the page put it."""

    SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"><rect width="320" height="180" fill="{}"/></svg>'

    def test_the_range_moves_the_cut_on_both_sizes(self):
        before, after = {"src": "before.svg", "alt": "加工前の写真"}, {"src": "after.svg", "alt": "加工後の写真"}
        parts = componentslib.component_parts('compare-slider', before, after, label='加工前と加工後', value=30, words={"before": "前", "after": "後"})
        page_html = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>'
                                    + sharedlib.module_script(parts['js'] + 'window.cmp={setCompare,bindCompare};window.moves=[];'
                                                       "document.addEventListener('ui-compare',e=>moves.push(e.detail.value));"),
                                    title='Compare', css=bundled_css() + parts['css'])
        bare = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + controlslib.compare_slider_html(before, after, label='既定', id='plain') + '</main>',
                               title='Compare', css=bundled_css() + parts['css'])
        # what is under a point x (a share of the frame's width) halfway down the frame, and where the line stands as a share of the width
        under = ("(box, x) => { const f = box.querySelector('.ui-compare-frame').getBoundingClientRect();"
                 " return document.elementFromPoint(f.left + f.width * x, f.top + f.height / 2).className }")
        line = ("box => { const f = box.querySelector('.ui-compare-frame').getBoundingClientRect(), l = box.querySelector('.ui-compare-line').getBoundingClientRect();"
                " return (l.left + l.width / 2 - f.left) / f.width }")
        with serve_pages({'compare.html': page_html, 'bare.html': bare, 'before.svg': self.SVG.format('#c00'), 'after.svg': self.SVG.format('#06c')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/compare.html')
                            page.wait_for_function('window.cmp')
                            box, rng = page.locator('[data-ui-compare]'), page.locator('[data-ui-compare-range]')
                            expect(page.get_by_role('slider', name='加工前と加工後')).to_have_count(1)
                            expect(page.get_by_role('group', name='加工前と加工後')).to_have_count(1)
                            page.wait_for_function("() => [...document.images].every(i => i.complete && i.naturalWidth)")

                            def cut(value):
                                """the slider, the value text, the line and what shows on either side of the cut agree on value"""
                                self.assertEqual(rng.input_value(), str(value))
                                self.assertEqual(rng.get_attribute('aria-valuetext'), f'前 {value}% · 後 {100 - value}%')
                                self.assertAlmostEqual(box.evaluate(line), value / 100, delta=0.01)
                                if value >= 5:
                                    self.assertEqual(box.evaluate(under, (value - 4) / 100), 'ui-compare-before')
                                if value <= 95:
                                    self.assertEqual(box.evaluate(under, (value + 4) / 100), 'ui-compare-after')

                            cut(30)
                            frame, slider = page.locator('.ui-compare-frame').bounding_box(), rng.bounding_box()
                            self.assertTrue(frame['width'] <= viewport['width'] and frame['height'] > 0)
                            self.assertGreaterEqual(slider['height'], 44)
                            self.assertAlmostEqual(slider['width'], frame['width'], delta=1)
                            for tag in page.locator('.ui-compare-tag').all():
                                expect(tag).to_be_visible()
                            # a tap (phone) or a click (PC) on the track moves the thumb there
                            spot = {'x': slider['width'] * 0.8, 'y': slider['height'] / 2}
                            rng.tap(position=spot) if touch else rng.click(position=spot)
                            moved = int(rng.input_value())
                            self.assertTrue(74 <= moved <= 86, moved)
                            cut(moved)
                            page.wait_for_function('moves.length >= 1')
                            self.assertEqual(page.evaluate('moves.at(-1)'), moved)
                            # the keys: ← → Home End
                            rng.focus()
                            page.keyboard.press('Home')
                            cut(0)
                            for _ in range(5):
                                page.keyboard.press('ArrowRight')
                            cut(5)
                            page.keyboard.press('End')
                            cut(100)
                            page.keyboard.press('ArrowLeft')
                            cut(99)
                            self.assertEqual(page.evaluate('moves.slice(-3)'), [5, 100, 99])
                            # a script sets it with whole numbers only
                            self.assertEqual(box.evaluate('b => cmp.setCompare(b, 64)'), 64)
                            cut(64)
                            self.assertEqual(box.evaluate("b => { const out = []; for (const v of [1.5, -1, 101, Number.NaN, '50']) { try { cmp.setCompare(b, v) } catch (e) { out.push(e.name) } } return out }"),
                                             ['RangeError'] * 5)
                            cut(64)
                            page.evaluate('cmp.bindCompare(); cmp.bindCompare(document)')               # bound once: one event per move
                            count = page.evaluate('moves.length')
                            page.keyboard.press('ArrowLeft')
                            self.assertEqual(page.evaluate('moves.length'), count + 1)
                            self.assertTrue(page.evaluate("() => [...document.querySelectorAll('.ui-compare, .ui-compare-frame, .ui-compare-frame img, .ui-compare-line, .ui-compare-range')].every(e => {"
                                                          " const s = getComputedStyle(e); return s.animationName === 'none' && parseFloat(s.transitionDuration) === 0 })"))
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # no script: the cut stays at 30, and 50 by default
                    page.goto(origin + '/bare.html')
                    page.wait_for_function("() => [...document.images].every(i => i.complete && i.naturalWidth)")
                    boxes = page.locator('[data-ui-compare]')
                    self.assertAlmostEqual(boxes.nth(0).evaluate(line), 0.3, delta=0.01)
                    self.assertAlmostEqual(boxes.nth(1).evaluate(line), 0.5, delta=0.01)
                    self.assertEqual(boxes.nth(1).evaluate(under, 0.4), 'ui-compare-before')
                    self.assertEqual(boxes.nth(1).evaluate(under, 0.6), 'ui-compare-after')
                    page.close()
                finally:
                    browser.close()

    # portrait, square, a wide one, and one smaller than the page: (natural width, natural height)
    SHAPES = {'portrait': (900, 1600), 'square': (1200, 1200), 'wide': (3200, 1800), 'small': (320, 180)}

    def test_the_cut_is_a_share_of_the_photo_not_of_a_letterbox(self):
        """#358 review: when 70dvh caps the height (a portrait or square photo on a PC, a wide one on a full-width page) the frame is the photo
        as drawn, with no side margins, so the cut, the line and the hit test stand at value percent of the photo; the range is as wide."""
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{1}"><rect width="{0}" height="{1}" fill="{2}"/></svg>'
        files, body = {}, ''
        for key, (w, h) in self.SHAPES.items():
            files.update({f'{key}-before.svg': svg.format(w, h, '#c00'), f'{key}-after.svg': svg.format(w, h, '#06c')})
            body += controlslib.compare_slider_html({"src": f"{key}-before.svg", "alt": "前"}, {"src": f"{key}-after.svg", "alt": "後"}, label=key, value=30, id=key)
        script = sharedlib.module_script(sourceslib.js_source('compare.js') + 'window.cmp={setCompare};')
        css = bundled_css() + sourceslib.css_source('compare.css')
        for name, style in (('page', ''), ('full', ' style="--ui-max:100%"')):
            files[f'{name}.html'] = pagelib.render_document(trusted_html=f'<main class="ui-page"{style}>{body}</main>{script}', title='Compare', css=css)
        measure = ("box => { const r = s => { const q = box.querySelector(s).getBoundingClientRect(); return [q.left, q.top, q.width, q.height] };"
                   " const a = r('.ui-compare-after'), l = r('.ui-compare-line');"
                   " return {frame: r('.ui-compare-frame'), after: a, before: r('.ui-compare-before'), range: r('.ui-compare-range'),"
                   " line: (l[0] + l[2] / 2 - a[0]) / a[2]} }")
        under = ("(box, x) => { const a = box.querySelector('.ui-compare-after').getBoundingClientRect();"
                 " return document.elementFromPoint(a.left + a.width * x, a.top + a.height / 2).className }")
        with serve_pages(files) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    capped = set()
                    for name, viewport, touch in sizes:
                        for html in ('page', 'full'):
                            with self.subTest(name, page=html):
                                context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                                page = context.new_page()
                                errors = []
                                page.on('pageerror', lambda error: errors.append(str(error)))
                                page.goto(origin + f'/{html}.html')
                                page.wait_for_function("() => window.cmp && [...document.images].every(i => i.complete && i.naturalWidth)")
                                cap = page.evaluate('innerHeight * 0.7')
                                for key, (w, h) in self.SHAPES.items():
                                    box = page.locator('#' + key)
                                    box.scroll_into_view_if_needed()
                                    for value in (30, 70):
                                        if value == 70:
                                            box.evaluate('(b, v) => cmp.setCompare(b, v)', value)
                                        got = box.evaluate(measure)
                                        for part in ('frame', 'before'):
                                            for i in range(4):
                                                self.assertAlmostEqual(got[part][i], got['after'][i], delta=0.5, msg=(key, part))   # no letterbox
                                        self.assertAlmostEqual(got['range'][2], got['after'][2], delta=0.5)        # the range is the photo's width
                                        self.assertAlmostEqual(got['after'][2] / got['after'][3], w / h, delta=0.01)   # drawn in its own shape
                                        self.assertLessEqual(got['after'][2], w + 0.5)                             # never enlarged
                                        self.assertLessEqual(got['after'][3], cap + 0.5)
                                        self.assertAlmostEqual(got['line'], value / 100, delta=0.005, msg=key)
                                        self.assertEqual(box.evaluate(under, value / 100 - 0.04), 'ui-compare-before')
                                        self.assertEqual(box.evaluate(under, value / 100 + 0.04), 'ui-compare-after')
                                    if abs(got['after'][3] - cap) <= 0.5:
                                        capped.add((name, html, key))
                                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                                self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                                self.assertEqual(errors, [])
                                context.close()
                    # the cases of the review are among those measured: the height was capped at 70vh
                    self.assertLessEqual({('desktop-1440x900', 'page', 'portrait'), ('desktop-1440x900', 'page', 'square'),
                                          ('desktop-1440x900', 'full', 'wide'), ('mobile-390x844', 'page', 'portrait')}, capped)
                finally:
                    browser.close()

class ShowcaseBrowserTests(unittest.TestCase):
    """The app shell in Chromium: sections switch with no reload, the rail gives way to the bottom bar, nothing overflows, every theme reads."""

    def pages(self):
        from pswlib.site import example_data
        return serve_pages({'showcase.html': showcase_document(example_data('showcase'))})

    def test_sections_switch_by_rail_bottom_bar_and_keyboard_without_a_reload(self):
        with self.pages() as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 1280, 'height': 800})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/showcase.html')
                    page.evaluate('window.stay = 1')                                       # survives only if the page is never reloaded
                    visible = lambda: [s.get_attribute('data-section') for s in page.locator('.ui-shell-section').all() if s.is_visible()]
                    self.assertEqual(visible(), ['overview'])
                    expect(page.locator('.ui-rail')).to_be_visible()
                    expect(page.locator('.ui-bottom-nav')).to_be_hidden()
                    self.assertEqual(page.locator('.ui-rail').bounding_box()['width'], 256)    # wide: the full rail, labels shown
                    page.locator('.ui-rail label', has_text='Data').click()
                    self.assertEqual(visible(), ['data'])
                    expect(page.locator('.ui-shell-section .ui-table')).to_be_visible()
                    # Keyboard: the radios are one group, so the arrow keys move between sections.
                    page.locator('#showcase-sec-data').focus()
                    page.keyboard.press('ArrowRight')
                    self.assertEqual(visible(), ['media'])
                    page.keyboard.press('ArrowLeft'); page.keyboard.press('ArrowLeft')
                    self.assertEqual(visible(), ['components'])
                    # The selected control is drawn selected (and only that one), in the rail and in the bottom bar.
                    selected = page.evaluate("""() => [...document.querySelectorAll('.ui-rail label')].map(l => getComputedStyle(l).backgroundColor !== 'rgba(0, 0, 0, 0)')""")
                    self.assertEqual(selected, [False, True, False, False])
                    # 80 px rail between 900 and 1199: labels stay for screen readers but are not drawn.
                    page.set_viewport_size({'width': 1000, 'height': 800})
                    self.assertEqual(page.locator('.ui-rail').bounding_box()['width'], 80)
                    label = page.locator('.ui-rail .ui-rail-label').first
                    self.assertLessEqual(label.bounding_box()['width'], 1)
                    self.assertEqual(label.text_content(), 'Overview')
                    # Narrow: the bottom bar replaces the rail and chooses the same sections.
                    page.set_viewport_size({'width': 390, 'height': 800})
                    expect(page.locator('.ui-rail')).to_be_hidden()
                    expect(page.locator('.ui-bottom-nav')).to_be_visible()
                    page.locator('.ui-bottom-nav label', has_text='Media').click()
                    self.assertEqual(visible(), ['media'])
                    page.locator('.ui-bottom-nav label', has_text='Overview').click()
                    self.assertEqual(visible(), ['overview'])
                    self.assertEqual(page.evaluate('window.stay'), 1)
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_favorite_is_memory_only_and_the_theme_list_works(self):
        with self.pages() as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 1280, 'height': 800})
                    page.goto(origin + '/showcase.html')
                    star = page.locator('[data-ui-toggle]')
                    self.assertEqual((star.get_attribute('aria-pressed'), star.get_attribute('aria-label')), ('false', 'Favorite this page'))
                    star.click()
                    self.assertEqual((star.get_attribute('aria-pressed'), star.get_attribute('aria-label'), star.get_attribute('title')),
                                     ('true', 'Remove from favorites', 'Remove from favorites'))
                    star.focus(); page.keyboard.press('Space')
                    self.assertEqual(star.get_attribute('aria-pressed'), 'false')
                    star.click()
                    self.assertEqual(page.evaluate('localStorage.length'), 0)              # nothing is saved for the favorite
                    page.reload()
                    self.assertEqual(page.locator('[data-ui-toggle]').get_attribute('aria-pressed'), 'false')
                    page.locator('[data-ui-theme-switch]').select_option('green')
                    self.assertEqual(page.evaluate('document.body.dataset.uiTheme'), 'green')
                finally:
                    browser.close()

    def test_no_overflow_at_any_width_or_height_and_the_selection_reads_in_every_theme(self):
        with self.pages() as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    page.goto(origin + '/showcase.html')
                    for width in (320, 384, 768, 899, 900, 1199, 1200, 1440):
                        for height in (900, 432):
                            for section in ('overview', 'components', 'data', 'media'):
                                with self.subTest(width=width, height=height, section=section):
                                    page.set_viewport_size({'width': width, 'height': height})
                                    page.locator(f'label[for="showcase-sec-{section}"]:visible').first.click()
                                    metrics = page.evaluate("""() => {
                                        const box = s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; };
                                        const nav = [...document.querySelectorAll('.ui-rail, .ui-bottom-nav')].find(n => getComputedStyle(n).display !== 'none');
                                        return {docW: document.documentElement.scrollWidth, innerW: innerWidth, header: box('.ui-shell-header'),
                                                main: box('.ui-shell-main'), nav: nav.getBoundingClientRect().toJSON(), headerH: document.querySelector('.ui-shell-header').offsetHeight};
                                    }""")
                                    self.assertLessEqual(metrics['docW'], metrics['innerW'])           # no sideways scrolling
                                    self.assertGreaterEqual(metrics['header'][0], 0); self.assertLessEqual(metrics['header'][1], width)
                                    self.assertGreaterEqual(metrics['main'][0], 0); self.assertLessEqual(metrics['main'][1], width)
                                    self.assertGreaterEqual(metrics['nav']['left'], 0); self.assertLessEqual(metrics['nav']['right'], width)
                                    self.assertEqual(metrics['headerH'] % 8, 0)                       # the header is on the 8 px grid
                    # The selected rail/bottom-bar item reads in every theme (accent on the page color, both ways round).
                    page.set_viewport_size({'width': 1280, 'height': 800})
                    page.locator('.ui-rail label', has_text='Overview').click()
                    for theme in ('modern', 'github-like', 'green', 'red', 'blue'):
                        with self.subTest(theme=theme):
                            page.evaluate('theme => { document.body.dataset.uiTheme = theme }', theme)
                            colors = page.evaluate("""() => {
                                const l = document.querySelector('.ui-rail label[for="showcase-sec-overview"]'), s = getComputedStyle(l);
                                const hex = c => '#' + c.match(/\\d+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, '0')).join('');
                                return {bg: hex(s.backgroundColor), fg: hex(s.color)};
                            }""")
                            self.assertGreaterEqual(contrast_ratio(colors['fg'], colors['bg']), 4.5, colors)
                finally:
                    browser.close()





class CountBadgeBrowserTests(unittest.TestCase):
    """🔔 count_badge_html (#269 投稿 2-13) on a phone (mobile-390x844) and a PC (desktop-1440x900): the accessible name includes
    the count, the number is visible on the icon, and a keyboard user can reach a control that holds it."""

    def test_the_count_is_read_on_both_sizes(self):
        badge = componentslib.component_parts('count-badge', '🔔', 3, label='通知', id='news')
        empty = partslib.count_badge_html('📬', 0, label='メール')
        huge = partslib.count_badge_html('✉️', 1000, label='未読')
        english = partslib.count_badge_html('📌', 3, label='Alerts', id='alerts', name='{label}, {count}')
        body = ('<main class="ui-page"><button type="button" class="ui-button" aria-labelledby="news">' + badge['html']
                + '</button><button type="button" class="ui-button" aria-labelledby="alerts">' + english
                + '</button>' + empty + huge + '</main>')
        with serve_pages({'badge.html': pagelib.render_document(trusted_html=body, title='Count badge', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/badge.html')
                            button = page.get_by_role('button', name='通知、3件')
                            expect(button).to_have_count(1)
                            expect(page.locator('#news .ui-count-badge-count')).to_have_text('3')
                            self.assertTrue(page.locator('#news .ui-count-badge-count').is_visible())
                            name_style = page.locator('#news .ui-visually-hidden').evaluate(
                                "e => { const s = getComputedStyle(e); return [s.width, s.height, s.clipPath] }")
                            self.assertEqual(name_style[0], '1px')
                            self.assertEqual(name_style[1], '1px')
                            self.assertIn('inset(50%)', name_style[2])
                            names = page.evaluate("() => [...document.querySelectorAll('.ui-count-badge .ui-visually-hidden')].map(el => el.textContent)")
                            self.assertEqual(names, ['通知、3件', 'Alerts, 3', 'メール、0件', '未読、1000件'])
                            expect(page.get_by_role('button', name='Alerts, 3')).to_have_count(1)
                            expect(page.locator('.ui-count-badge-count').nth(3)).to_have_text('1000')
                            from pswlib.theme import CANDIDATE_THEMES, THEMES
                            def count_colours():
                                return page.evaluate(
                                    """() => { const rgb = RGB_FN;
                                    const n = document.querySelector('#news .ui-count-badge-count');
                                    const s = getComputedStyle(n);
                                    return [rgb(s.color), rgb(s.backgroundColor)] }""".replace("RGB_FN", RGB))
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                fg, bg = count_colours()
                                self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, (theme, fg, bg))
                            for scheme in ("dark", "light"):
                                page.emulate_media(color_scheme=scheme)
                                page.evaluate('t => document.body.dataset.uiTheme = t', "auto")
                                fg, bg = count_colours()
                                self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, ("auto", scheme, fg, bg))
                            page.emulate_media(color_scheme="no-preference")
                            box = page.locator('#news').bounding_box()
                            self.assertGreaterEqual(box['width'], 44)
                            self.assertGreaterEqual(box['height'], 44)
                            button.focus()
                            self.assertTrue(page.evaluate("document.activeElement === document.querySelector('button')"))
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

class DialogBrowserTests(unittest.TestCase):
    """Page blocks that act on HTML and CSS alone: popovers target their own dialog, even with overlapping authored names; switch and filter."""

    def test_distinct_dialog_ids_open_and_name_the_correct_popover(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for theme in ("github-like", "modern"):
                    for width in (320, 1280):
                        page = browser.new_page(viewport={"width": width, "height": 800})
                        try:
                            for ids in (("a", "b"), ("a", "a-title"), ("a-title", "a")):
                                with self.subTest(theme=theme, width=width, ids=ids):
                                    blocks = [{"type": "dialog", "id": key, "title": f"説明 {n}",
                                               "label": f"開く {n}"} for n, key in enumerate(ids)]
                                    fragment = pagelib.page_fragment(blocks)
                                    page.set_content(pagelib.render_document(
                                        trusted_html='<main class="ui-page">' + fragment + '</main>',
                                        title="Dialog blocks", theme=theme,
                                        css=themelib.core_css(theme) + pagelib.page_fragment_css(fragment)))
                                    for n in range(2):
                                        page.get_by_role("button", name=f"開く {n}", exact=True).click()
                                        dialog = page.get_by_role("dialog", name=f"説明 {n}", exact=True)
                                        expect(dialog).to_be_visible()
                                        expect(page.locator("[popover]:popover-open")).to_have_count(1)
                                        dialog.get_by_role("button", name="閉じる").click()
                                        expect(page.locator("[popover]:popover-open")).to_have_count(0)
                        finally:
                            page.close()
            finally:
                browser.close()

    def test_switch_and_filter_blocks_act_with_no_script(self):
        """🔘🏷️ By tap and keys, with scripts off and a CSP that lists only the sheet's own hash."""
        rows = [{"text": text, "tags": tags} for text, tags in (("紙", "作る"), ("分子", "調べる|科学"), ("計算", "科学"), ("曲", "作る"), ("他", ""))]
        said = lambda text: [{"type": "text", "text": text}]
        fragment = pagelib.page_fence_html(json.dumps([
            {"type": "switch", "label": "詳しく", "on": True, "blocks": [*said("くわしい"), {"type": "switch", "label": "中", "blocks": said("中オン"), "off": said("中オフ")}], "off": said("みじかい")},
            {"type": "filter", "label": "工房", "tags": ["作る", "調べる", "科学", "未公開", "とても長い名前の札その一", "とても長い名前の札その二"], "items": rows},
            {"type": "filter", "label": "ひとつ", "one": True, "tags": ["作る", "調べる", "科学"], "items": rows}], ensure_ascii=False))
        css = themelib.core_css("auto") + pagelib.page_fragment_css(fragment)
        digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
        document = ('<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                    f'style-src \'sha256-{digest}\'"><meta name="viewport" content="width=device-width,initial-scale=1"><title>t</title><style>{css}</style></head>'
                    f'<body data-ui-theme="auto"><main class="ui-page">{fragment}</main></body></html>')
        with serve_pages({"parts.html": document}) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 390, 1280):
                    for scheme in ("light", "dark"):
                        with self.subTest(width=width, scheme=scheme):
                            page = browser.new_page(viewport={"width": width, "height": 844}, color_scheme=scheme, java_script_enabled=False)
                            page.goto(origin + "/parts.html")
                            fits = lambda: self.assertEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                            seen = lambda box: [row.inner_text() for row in box.locator("li").all() if row.is_visible()]
                            outer, inner = page.get_by_role("switch", name="詳しく"), page.get_by_role("switch", name="中")
                            for on, gone in ((True, "みじかい"), (False, "くわしい")):
                                expect(outer).to_be_checked(checked=on)
                                expect(page.get_by_text(gone, exact=True)).to_be_hidden()
                                expect(page.get_by_text("くわしい" if on else "みじかい", exact=True)).to_be_visible()
                                expect(page.locator(".ui-toggle-state >> visible=true")).to_have_count(0)
                                fits()
                                outer.focus()
                                page.keyboard.press("Space")
                            expect(page.get_by_text("中オフ", exact=True)).to_be_visible()                 # the inner one follows its own state
                            page.locator(".ui-toggle .ui-toggle .ui-switch").click()
                            expect(inner).to_be_checked()
                            expect(page.get_by_text("中オン", exact=True)).to_be_visible()
                            expect(page.get_by_text("中オフ", exact=True)).to_be_hidden()
                            page.emulate_media(media="print")                                             # paper: both, each under its word
                            for text in ("くわしい", "みじかい", "中オン", "中オフ"):
                                expect(page.get_by_text(text, exact=True)).to_be_visible()
                            expect(page.locator(".ui-toggle-state >> visible=true")).to_have_count(4)
                            page.emulate_media(media="screen")

                            many, one = page.locator(".ui-filter").first, page.locator(".ui-filter").last
                            chip = lambda name: many.get_by_role("checkbox", name=name)
                            none = many.locator(".ui-filter-none")
                            self.assertEqual(seen(many), ["紙", "分子", "計算", "曲", "他"])
                            chip("作る").focus()
                            page.keyboard.press("Space")
                            self.assertEqual(seen(many), ["紙", "曲"])
                            page.keyboard.press("Tab")
                            page.keyboard.press("Space")
                            self.assertEqual(seen(many), ["紙", "分子", "曲"])                              # any of the chosen ones
                            chip("作る").click()
                            chip("調べる").click()
                            many.locator("label", has_text="未公開").click()
                            self.assertEqual(seen(many), [])
                            expect(none).to_be_visible()
                            fits()
                            chip("科学").click()
                            self.assertEqual(seen(many), ["分子", "計算"])
                            expect(none).to_be_hidden()
                            one.get_by_role("radio", name="すべて").focus()
                            page.keyboard.press("ArrowRight")
                            self.assertEqual(seen(one), ["紙", "曲"])
                            self.assertEqual(seen(many), ["分子", "計算"])                                  # each filter its own rows
                            page.keyboard.press("ArrowLeft")
                            self.assertEqual(len(seen(one)), 5)
                            for target in page.locator(".ui-switch, .ui-filter-chips > label").all():
                                if target.is_visible():
                                    self.assertGreaterEqual(target.bounding_box()["height"], 48)
                            chips = many.locator(".ui-filter-chips")
                            self.assertEqual(len({label.bounding_box()["y"] for label in chips.locator("label").all()}), 1)   # one row, scrolled sideways
                            fits()
                            page.close()
            finally:
                browser.close()


# 🔳 Stands in for a site's code module (drawQR, readQR; the real ones are tested at their owners' and on the portfolio): the text as a
# framed grid of black and white cells, so that a picture of it, at any size, is what the page must read back. Its 1,150 bytes are "one code".
SPELL_CODE_JS = r"""
const N=96;
export function drawQR(parts){const bytes=new TextEncoder().encode(parts.map(([text])=>text).join(''));if(bytes.length>1150)return null;
 const all=[bytes.length>>8,bytes.length&255,...bytes];let d='';
 for(let i=0;i<all.length*8;i++)if(all[i>>3]>>(7-i%8)&1)d+=`M${i%N+5} ${(i/N|0)+5}h1v1h-1z`;
 return`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 106 106" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h106v106H0z"/><path fill="#000" fill-rule="evenodd" d="M4 4h98v98H4zM5 5v96h96V5z"/><path fill="#000" d="${d}"/></svg>`}
export function readQR({data,width,height}){const dark=(x,y)=>data[(y*width+x)*4]<128;let x0=width,y0=height,x1=-1,y1=-1;
 for(let y=0;y<height;y++)for(let x=0;x<width;x++)if(dark(x,y)){x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y)}
 const cell=(x1-x0+1)/98;if(cell<1.5||Math.abs((y1-y0+1)-(x1-x0+1))>cell)return null;
 // This synthetic code has a solid square frame; a photographed UI label is not its bit grid.
 const at=(x,y)=>dark(Math.floor(x0+(x+.5)*cell),Math.floor(y0+(y+.5)*cell));
 for(let i=0;i<98;i++)if(!at(0,i)||!at(97,i)||!at(i,0)||!at(i,97))return null;
 const bit=i=>at(i%N+1,(i/N|0)+1)?1:0,byte=n=>[...Array(8)].reduce((v,_,i)=>v*2+bit(n*8+i),0);
 const len=byte(0)*256+byte(1);if(len<1||len>1150)return null;
 return new TextDecoder().decode(Uint8Array.from({length:len},(_,i)=>byte(i+2)))}
"""


class PartsBrowserTests(unittest.TestCase):
    """🧱 The page parts that run on HTML and CSS alone, all on one page and worked by hand in this engine (PSWB_BROWSER): taps on a phone, then clicks and
    keys on a PC. In WebKit the phone is Playwright's iPhone 13 profile (Firefox has no mobile emulation, so there it is a touch screen of that width).
    What differs by engine is printed, never skipped: which key reached a control, and what closed a popover. ``swipe`` is not portable in Playwright,
    so the phone reaches the last card by focusing it and the PC by the arrow keys."""

    def test_a_finger_and_a_mouse_take_what_is_under_them_and_leave_the_rest(self):
        """✋ hand.js on a surface that has its own mouse and touch listeners (as a 3D view does): what is under the finger is taken and the surface
        hears nothing of it; beside it the surface hears all; a throw has its speed, two fingers spread and turn, the wheel nudges, no scroll."""
        body = '<main class="ui-page"><div id="desk" style="height:300px;touch-action:none;background:#8884"></div>' + '<p>.</p>' * 60 + '</main>'
        glue = """const desk=document.getElementById("desk");window.said=[];window.own=[];
          for(const kind of ["mousedown","mousemove","touchstart","touchmove","wheel"])desk.addEventListener(kind,()=>own.push(kind));
          const inside=p=>p.x<120&&p.y<120;
          bindHand(desk,{grab:(p,{turning})=>{const got=inside(p);said.push([got?"grab":"leave",turning]);return got},move:p=>said.push(["move",Math.round(p.x)]),
            spread:s=>said.push(["spread",+s.scale.toFixed(2),Math.round(s.turn)]),drop:d=>said.push(["drop",d.vx>500,d.tap]),cancel:()=>said.push(["cancel"]),
            over:inside,nudge:n=>said.push(["nudge",n.scale>1,n.turn])});window.ready=1;"""
        html = pagelib.render_document(trusted_html=body + sharedlib.module_script(sourceslib.js_source('hand.js') + glue), title='Hand', css=sourceslib.bundled_css())
        with serve_pages({'hand.html': html}) as origin:
            with sync_playwright() as playwright:
                browser = browser_engine(playwright).launch()
                chromium = browser.browser_type.name == 'chromium'                              # the fingers are DevTools touches: Chromium's
                try:
                    for width, touch in ((390, chromium), (1280, False)):
                        with self.subTest(width=width):
                            context = browser.new_context(viewport={'width': width, 'height': 700}, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/hand.html')
                            page.wait_for_function('window.ready')
                            box = page.locator('#desk').bounding_box()
                            heard = lambda: page.evaluate('[said.splice(0), [...new Set(own.splice(0))]]')
                            if touch:
                                wire = context.new_cdp_session(page)
                                fingers = lambda kind, *points: wire.send('Input.dispatchTouchEvent', {
                                    'type': kind, 'touchPoints': [{'x': box['x'] + x, 'y': box['y'] + y, 'id': n} for n, (x, y) in enumerate(points)]})
                                fingers('touchStart', (60, 60))
                                for x in (90, 160, 260):
                                    fingers('touchMove', (x, 60))
                                fingers('touchEnd')
                                said, own = heard()
                                self.assertEqual((said[0], said[-1][0], said[-1][2], own), (['grab', False], 'drop', False, []))
                                self.assertEqual([row[1] for row in said if row[0] == 'move'][-1], 260)
                                fingers('touchStart', (60, 60))
                                fingers('touchStart', (60, 60), (100, 60))
                                fingers('touchMove', (60, 60), (60, 140))
                                fingers('touchEnd')
                                said, own = heard()
                                self.assertIn(['spread', 2, 90], said)
                                self.assertEqual(own, [])
                                fingers('touchStart', (300, 200))
                                fingers('touchMove', (250, 180))
                                fingers('touchEnd')
                                self.assertEqual(heard(), [[['leave', False]], ['touchstart', 'touchmove']])
                                self.assertEqual(page.evaluate('scrollY'), 0)
                            else:
                                mouse = lambda x, y, **more: page.mouse.move(box['x'] + x, box['y'] + y, **more)
                                mouse(60, 60)
                                heard()
                                page.mouse.down()
                                mouse(300, 60, steps=4)
                                page.mouse.up()
                                said, own = heard()
                                self.assertEqual((said[0], said[-1][0], said[-1][2], own), (['grab', False], 'drop', False, []))
                                mouse(60, 60)
                                heard()
                                page.mouse.down(button='right')
                                mouse(120, 60)
                                page.mouse.up(button='right')
                                self.assertEqual(heard()[0][:2], [['grab', True], ['spread', 1, 30]])
                                mouse(60, 60)
                                heard()
                                page.mouse.wheel(0, -100)
                                page.wait_for_function('said.length')
                                self.assertEqual(heard(), [[['nudge', True, 0]], []])
                                mouse(300, 200)
                                page.mouse.down()
                                mouse(320, 220)
                                page.mouse.up()
                                said, own = heard()
                                self.assertEqual((said, 'mousedown' in own and 'mousemove' in own), ([['leave', False]], True))
                                self.assertEqual(page.evaluate('scrollY'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

    PAGE = """schema: pswb-page/1
title: 部品
theme: github-like
blocks[23]:
  - type: nav
    look: sticky
    items[9]{label,href,here}:
      今,"",true
      甲,#nav-a,""
      乙,#nav-b,""
      長い名前の行き先その一,#nav-1,""
      長い名前の行き先その二,#nav-2,""
      長い名前の行き先その三,#nav-3,""
      長い名前の行き先その四,#nav-4,""
      長い名前の行き先その五,#nav-5,""
      長い名前の行き先その六,#nav-6,""
  - type: breadcrumb
    items[3]{label,href}:
      表紙,#top
      部品,#parts
      見本,""
  - type: tabs
    id: rooms
    tabs[3]:
      - label: 一 とても長い名前の部屋
        blocks[1]{type,text}:
          text,一の中身
      - label: 二 とても長い名前の部屋
        blocks[1]{type,text}:
          text,二の中身
      - label: 三 とても長い名前の部屋
        blocks[1]{type,text}:
          text,三の中身
  - type: tabs
    id: picks
    look: select
    tabs[3]:
      - label: 春
        blocks[1]{type,text}:
          text,桜
      - label: 夏
        blocks[1]{type,text}:
          text,海
      - label: 秋
        blocks[1]{type,text}:
          text,月
  - type: accordion
    one: true
    look: strong
    items[3]{text,note,open}:
      あ,あの中身,true
      い,いの中身,""
      う,うの中身,""
  - type: checklist
    title: 確認
    items[3]{text,checked}:
      幅,true
      リンク,""
      端末,""
  - type: switch
    label: 灯り
    blocks[1]{type,text}:
      text,明るい部屋
    off[1]{type,text}:
      text,暗い部屋
  - type: filter
    label: 果物
    tags[3]: 赤,黄,青
    items[4]{text,tags}:
      りんご,赤
      バナナ,黄
      桃,赤|黄
      梨,""
  - type: filter
    label: 一つだけ
    one: true
    tags[2]: 甘い,辛い
    items[2]{text,tags}:
      飴,甘い
      唐辛子,辛い
  - type: tally
    label: 注文
    unit: 円
    items[4]{text,value,most,count,off}:
      弁当,680,3,1,
      茶,120,,,
      割引,-50,,,
      売り切れ,900,,,true
  - type: tally
    label: 席
    look: cells
    columns: 4
    one: true
    items[4]{text,value}:
      A1,1900
      "",""
      A2,1700
      A3,1500
  - type: tally
    label: 答え
    choices[2]{text,value}:
      はい,2
      少し,1
    items[2]{text}:
      一問目
      二問目
  - type: stepper
    look: timeline
    current: 2
    steps[3]{time,label,note}:
      "9:10",受付,窓口
      "12:40",配達中,""
      "14:00",到着,""
  - type: gallery
    label: 広い札
    look: wide
    items[3]:
      - title: 札の中
        blocks[1]:
          - type: checklist
            title: 札の確認
            items[2]{text}:
              押せる
              数える
      - title: 二枚目の札
      - title: 三枚目の札
  - type: gallery
    label: 見本
    look: shadow
    items[8]{art,title}:
      🍎,一枚目
      🍊,二枚目
      🍋,三枚目
      🍉,四枚目
      🍇,五枚目
      🍓,六枚目
      🍒,七枚目
      🥝,八枚目
  - type: dialog
    id: howto
    label: 📜 開く
    title: 書き方
    note: 窓の中身
  - type: menu
    label: 献立
    items[2]{icon,text,href}:
      🍚,ごはん,#rice
      🍜,めん,#noodle
  - type: pager
    prev: 前の章
    prev_href: "#before"
    next: 次の章
    next_href: "#after"
    up: 目次
    up_href: "#index"
  - type: search
    label: さがす
    action: "https://search.invalid/find"
    name: term
    placeholder: 言葉
    hidden[1]{name,value}:
      lang,ja
  - type: rating
    items[1]{label,value}:
      軽さ,4.5
  - type: bubbles
    items[2]{text,who,side}:
      どう,相手,""
      よい,"",right
  - type: divider
    text: ここから枠
  - type: screen
    chrome: phone
    title: 画面
    note: 枠の中身
    look: clear shadow
"""

    def reach(self, page, target):
        """Tab or Shift+Tab until ``target`` has the focus, as a hand on a keyboard does (never over the page's end, into the browser's own buttons).
        Safari's default leaves links to Option+Tab, so WebKit may use that too."""
        keys = ('Tab', 'Alt+Tab') if self.engine == 'webkit' else ('Tab',)
        observed = []
        for key in keys:
            for step in range(64):
                way = target.evaluate("""e => { const at = document.activeElement;
                    return at === e ? 'here' : at === document.body || at.compareDocumentPosition(e) & 4 ? '' : 'Shift+' }""")
                if way == 'here' and step:
                    if key != 'Tab':
                        print(f'⌨️ {self.engine}: {key} → {target}')
                    return
                page.keyboard.press(('Shift+' if way == 'here' else way) + key)
                observed.append((key, page.evaluate("document.activeElement?.outerHTML.slice(0, 240) ?? ''")))
        # Hash navigation or a browser-specific starting focus can make DOM
        # order disagree with actual tab order. Try fixed directions too:
        # success still needs a real keyboard move to the target, never focus().
        if self.engine == 'webkit':
            for key in ('Tab', 'Alt+Tab', 'Shift+Tab', 'Shift+Alt+Tab'):
                for _ in range(64):
                    page.keyboard.press(key)
                    if target.evaluate('e => document.activeElement === e'):
                        print(f'⌨️ {self.engine}: {key} → {target}')
                        return
                    observed.append((key, page.evaluate("document.activeElement?.outerHTML.slice(0, 240) ?? ''")))
        self.fail(f'no key reaches {target}; focus sequence: {observed[-80:]}')

    def assert_count(self, page, box, number, rule=".ui-checklist::after{{content:'☑ ' '{0}' ' / ' '3'!important}}"):
        """The number CSS counted, read from the pixels (no API tells a counter's value): drawn as the same words written out, and not as another number."""
        def written(count):
            style = page.add_style_tag(content=rule.format(count))
            try:
                return box.screenshot(animations='disabled')
            finally:
                style.evaluate('e => e.remove()')
        for _ in range(20):   # a tapped row may still be fading
            shown = box.screenshot(animations='disabled')
            if shown == written(number):
                break
        else:
            self.fail(f'the page does not count {number}')
        self.assertNotEqual(shown, written(number + 1))

    READ_VOICE = """// 🔊 a stand-in voice: it notes what it is given, refuses Cyrillic and gives 1.6 s of a tone
globalThis.given = globalThis.given || [];
export async function speak([runs], {skip}) {
 given.push(runs.filter(run => run[0].trim()));
 const text = runs.map(run => run[0]).join('');
 if (!skip || /[\u0400-\u04ff]/.test(text)) return {refused: 'not Japanese'};
 const n = 38400, wav = new DataView(new ArrayBuffer(44 + 2 * n)), put = (at, word) => [...word].forEach((c, i) => wav.setUint8(at + i, c.charCodeAt(0)));
 put(0, 'RIFF'); wav.setUint32(4, 36 + 2 * n, true); put(8, 'WAVEfmt '); wav.setUint32(16, 16, true); wav.setUint16(20, 1, true); wav.setUint16(22, 1, true);
 wav.setUint32(24, 24000, true); wav.setUint32(28, 48000, true); wav.setUint16(32, 2, true); wav.setUint16(34, 16, true); put(36, 'data'); wav.setUint32(40, 2 * n, true);
 for (let i = 0; i < n; i++) wav.setInt16(44 + 2 * i, 3000 * Math.sin(i / 20), true);
 return {wav: new Uint8Array(wav.buffer), skipped: text.includes('一部') ? 1 : 0};
}"""

    def test_the_page_is_read_aloud_from_one_press_and_fetches_no_voice_before_it(self):
        """🔊 #chrome read: nothing is asked for before the press; what is read is what is shown, a <ruby> with its reading; ⏸ ⏭ ⏮ ⏹ work, a text the
        voice refuses is passed over and counted, and a voice that does not load says so and is tried again."""
        def built(voice):
            head = componentslib.component_parts('chrome', {'tools': {'🔊': {'label': '読み上げ', 'label_en': 'Read aloud', 'read': voice}}})
            body = ('<main class="ui-page"><h1>見出し</h1><p>とても<ruby>辛<rt>から</rt></ruby>い<b>カレー</b>と<ruby>Python<rt>/ˈpaɪθən/</rt></ruby>。<small>（脇の注）</small></p>'
                    '<pre>code()</pre><p hidden>隠れた文</p><details><summary>開く前</summary><p>閉じた中身</p></details><p>Привет</p>'
                    '<ul><li>外側<ul><li>内側</li></ul></li></ul><p>式は<math><mi>x</mi></math>で、一部だけ読めます。</p><p aria-hidden="true">飾り</p><button type="button">押す</button>'
                    '<div style="height:1600px"></div><p id="last">最後の文。その次。</p></main>')
            page = pagelib.render_document(trusted_html=body, title='Read', css=sourceslib.bundled_css())
            return pagelib.add_part(page.replace('<html lang="en"', '<html lang="ja"', 1), head, at='top')
        with serve_pages({'read.html': built('./voice.mjs'), 'gone.html': built('./gone.mjs'), 'voice.mjs': self.READ_VOICE}) as origin, sync_playwright() as playwright:
            engine, phone = os.environ.get('PSWB_BROWSER', 'chromium'), {'viewport': {'width': 390, 'height': 844}, 'has_touch': True}
            if engine == 'webkit':
                phone = {k: v for k, v in playwright.devices['iPhone 13'].items() if k != 'default_browser_type'}
            browser = browser_engine(playwright).launch()
            try:
                for size, options in (('phone', phone), ('pc', {'viewport': {'width': 1280, 'height': 800}})):
                    with self.subTest(engine=engine, size=size):
                        context = browser.new_context(**options)
                        page = context.new_page()
                        page.set_default_timeout(15000)
                        errors, asked = [], []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('request', lambda request: asked.append(request.url.removeprefix(origin)))
                        page.on('console', lambda message: print('\n🔊', engine, size, message.text) if 'read aloud' in message.text else None)
                        press = (lambda target: target.tap()) if size == 'phone' else (lambda target: target.click())
                        if engine == 'firefox':                                                       # CI has no sound output and Firefox then refuses to play: a clock stands in
                            page.add_init_script('''let clock; HTMLMediaElement.prototype.play = function () { clearTimeout(clock);
                                clock = setTimeout(() => this.onended?.(), 1600); this.onplaying?.(); return Promise.resolve() };
                                HTMLMediaElement.prototype.pause = () => clearTimeout(clock)''')
                        page.goto(origin + '/read.html')
                        panel, button = page.locator('[data-ui-read]'), page.locator('[data-ui-read-start]')
                        state = lambda name: expect(panel).to_have_attribute('data-state', name, timeout=15000)
                        reading = page.locator('[data-ui-reading]')
                        state('off')
                        expect(panel).to_be_hidden()
                        self.assertNotIn('/voice.mjs', asked)
                        press(button)
                        state('reading')
                        self.assertIn('/voice.mjs', asked)
                        expect(reading).to_have_text(re.compile('^とても'))                           # it goes on by itself, one text at a time
                        press(panel.locator('[data-read=play]'))
                        state('held')
                        page.wait_for_timeout(2400)
                        expect(reading).to_have_text(re.compile('^とても'))
                        for text in ('開く前', '外側', '内側'):                                       # ⏭ moves while it waits; Привет is passed over
                            press(panel.locator('[data-read=next]'))
                            expect(reading).to_have_text(re.compile('^' + text))
                        state('held')
                        expect(panel.locator('[data-read-at]')).to_contain_text('🙊 1')
                        press(panel.locator('[data-read=back]'))
                        expect(reading).to_have_text(re.compile('^外側'))
                        press(panel.locator('[data-read=play]'))
                        state('reading')
                        expect(page.locator('#last')).to_have_attribute('data-ui-reading', '', timeout=20000)
                        expect(page.locator('#last')).to_be_in_viewport()
                        state('off')                                                                  # the end of the page
                        expect(reading).to_have_count(0)
                        given = page.evaluate('given')
                        for text in ([['見出し', None]], [['とても', None], ['辛', 'から'], ['い', None], ['カレー', None], ['と', None], ['Python', '/ˈpaɪθən/'], ['。', None]],
                                     [['開く前', None]], [['外側', None]], [['内側', None]], [['式は', None], ['数式', None], ['で、一部だけ読めます。', None]], [['最後の文。', None]], [['その次。', None]]):
                            self.assertIn(text, given)
                        self.assertFalse(re.search('脇の注|code|隠れた|閉じた|飾り|押す', json.dumps(given, ensure_ascii=False)))
                        expect(panel).to_be_hidden()
                        page.evaluate('scrollTo(0, 0)')
                        press(button)
                        state('reading')
                        press(panel.locator('[data-read=play]'))
                        page.evaluate('scrollTo(0, document.body.scrollHeight)')                      # 📍 from what is on the screen now; the bar came along
                        expect(panel).to_be_in_viewport(ratio=1)
                        press(panel.locator('[data-read=here]'))
                        expect(page.locator('#last')).to_have_attribute('data-ui-reading', '')
                        press(panel.locator('[data-read=stop]'))
                        state('off')
                        expect(panel).to_be_hidden()
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                        self.assertEqual(errors, [])
                        page.goto(origin + '/gone.html')
                        press(button)
                        state('failed')
                        expect(panel.locator('[data-read-said]')).to_have_text('⚠️ 声を出せませんでした')
                        page.route('**/gone.mjs*', lambda route: route.fulfill(body=self.READ_VOICE, content_type='text/javascript'))
                        press(panel.locator('[data-read=play]'))
                        state('reading')
                        expect(panel.locator('[data-read-said]')).to_have_text('')
                        press(panel.locator('[data-read=stop]'))
                        page.evaluate("document.querySelector('main').innerHTML = '<p>Привет</p>'")
                        press(button)
                        expect(panel.locator('[data-read-said]')).to_have_text('🙊 読める文がありません')
                        state('off')
                        context.close()
            finally:
                browser.close()

    def test_every_part_works_by_tap_click_and_keys_on_one_page(self):
        html = pagelib.page_document(parse_toon(self.PAGE))
        self.assertNotIn('<script', html)
        with serve_pages({'parts.html': html}) as origin, sync_playwright() as playwright:
            self.engine = os.environ.get('PSWB_BROWSER', 'chromium')
            phone = {'viewport': {'width': 390, 'height': 844}, 'has_touch': True}
            if self.engine == 'webkit':
                phone = {k: v for k, v in playwright.devices['iPhone 13'].items() if k != 'default_browser_type'}
            browser = browser_engine(playwright).launch()
            try:
                for name, options in (('phone', phone), ('pc', {'viewport': {'width': 1280, 'height': 800}})):
                    with self.subTest(engine=self.engine, size=name):
                        context = browser.new_context(**options)
                        page = context.new_page()
                        page.set_default_timeout(8000)
                        errors, outside = [], []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('request', lambda request: outside.append(request.url) if re.match('(?!' + re.escape(origin) + '/)http', request.url) else None)
                        page.goto(origin + '/parts.html')
                        self.work(page, touch=name == 'phone')
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                        self.assertEqual((errors, outside), ([], []))
                        context.close()
            finally:
                browser.close()

    def work(self, page, *, touch):
        """Every part in page order (the keys only move forward), so one pass of Tab meets them all."""
        press = (lambda target: target.tap()) if touch else (lambda target: target.click())
        keys = page.keyboard

        # 🧭 one row, wider than a phone; it stays at the top and marks where you are
        nav = page.locator('.ui-navbar')
        expect(nav.locator('[aria-current=page]')).to_have_text('今')
        self.assertEqual(len({round(box['y']) for box in (item.bounding_box() for item in nav.locator('li').all())}), 1)
        self.assertGreater(nav.evaluate('e => e.scrollWidth - e.clientWidth'), 0)
        press(nav.get_by_role('link', name='甲'))
        page.wait_for_url('**/parts.html#nav-a')
        if touch:
            nav.get_by_role('link').last.scroll_into_view_if_needed()
            expect(nav.get_by_role('link').last).to_be_in_viewport(ratio=.9)
        else:
            self.reach(page, nav.get_by_role('link', name='乙'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#nav-b')
            self.reach(page, nav.get_by_role('link').last)
            expect(nav.get_by_role('link').last).to_be_in_viewport()   # the focus brings it in; WebKit is content with a part of it
        self.assertEqual(page.evaluate('scrollX'), 0)

        # 🧭 the way down: two links, the page itself is none
        crumbs = page.locator('.ui-breadcrumb')
        expect(crumbs.get_by_role('link')).to_have_text(['表紙', '部品'])
        expect(crumbs.locator('[aria-current=page]')).to_have_text('見本')
        if not touch:
            self.reach(page, crumbs.get_by_role('link', name='部品'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#parts')

        # 🗂️ one panel at a time; the heads are one row that scrolls sideways when it must (the keys stop at the last one in WebKit, elsewhere they go round)
        rooms, picks = page.locator('.ui-tabs').first, page.locator('.ui-tabs').last
        heads, panels = rooms.locator('.ui-tab'), rooms.locator('.ui-tab-panel')
        self.assertEqual(len({round(head.bounding_box()['y']) for head in heads.all()}), 1)
        self.assertEqual(rooms.locator('.ui-tab-row').evaluate('e => e.scrollWidth > e.clientWidth'), touch)
        for n, label in reversed(list(enumerate('一二三'))):
            press(heads.filter(has_text=label))
            expect(panels.filter(visible=True)).to_have_text([label + 'の中身'])
        if not touch:
            self.reach(page, page.get_by_role('radio', name='一'))
            for key, label in (('ArrowRight', '二'), ('ArrowRight', '三'), ('ArrowLeft', '二')):
                keys.press(key)
                expect(panels.filter(visible=True)).to_have_text([label + 'の中身'])

        pull, shown = picks.get_by_role('combobox'), picks.locator('.ui-tab-panel').filter(visible=True)
        expect(shown).to_have_text(['桜'])
        for season, word in (('秋', '月'), ('夏', '海')):
            pull.select_option(season)
            expect(shown).to_have_text([word])
        if not touch:
            self.reach(page, pull)
            keys.press('ArrowDown')
            expect(shown).to_have_text(['月'])

        # 🪗 one: true keeps one open, and a second press closes it
        fold = page.locator('.ui-accordion')
        for label in 'いうあ':
            press(fold.locator('summary', has_text=label))
            expect(fold.locator('details[open] > summary')).to_have_text([label])
            expect(fold.get_by_text(label + 'の中身')).to_be_visible()
        if not touch:
            for label, key in (('い', 'Enter'), ('う', 'Space')):
                self.reach(page, fold.locator('summary', has_text=label))
                keys.press(key)
                expect(fold.locator('details[open] > summary')).to_have_text([label])
            keys.press('Enter')
            expect(fold.locator('details[open]')).to_have_count(0)

        # ☑️ the row is the target, and CSS counts
        checks = page.locator('.ui-page > .ui-checklist')
        boxes = checks.get_by_role('checkbox')
        self.assert_count(page, checks, 1)
        press(checks.locator('label', has_text='リンク'))
        expect(boxes.nth(1)).to_be_checked()
        self.assert_count(page, checks, 2)
        press(checks.locator('label', has_text='幅'))
        expect(boxes.nth(0)).not_to_be_checked()
        self.assert_count(page, checks, 1)
        if not touch:
            self.reach(page, boxes.nth(2))
            keys.press('Space')
            expect(boxes.nth(2)).to_be_checked()
            self.assert_count(page, checks, 2)

        # 🔘 the switch shows its own side
        lamp, lit, dark = page.get_by_role('switch', name='灯り'), page.get_by_text('明るい部屋'), page.get_by_text('暗い部屋')

        def lamp_is(on):
            expect(lamp).to_be_checked(checked=on)
            expect(lit).to_be_visible(visible=on)
            expect(dark).to_be_visible(visible=not on)
        lamp_is(False)
        press(page.locator('.ui-switch', has_text='灯り'))
        lamp_is(True)
        press(page.locator('.ui-switch', has_text='灯り'))
        lamp_is(False)
        if not touch:
            self.reach(page, lamp)
            keys.press('Space')
            lamp_is(True)

        # 🏷️ chips: any of them, none is all, a tag of no row says 🳈; the count is of what shows
        fruit, single = (page.locator('.ui-filter', has_text=text) for text in ('果物', '一つだけ'))
        rows = fruit.locator('.ui-list > li').filter(visible=True)
        chip = lambda box, text: box.locator('.ui-filter-chips label', has_text=text)  # noqa: E731
        counted = ".ui-filter-count::before{{content:'{0}'!important}}"
        for text, left in (('', ['りんご', 'バナナ', '桃', '梨']), ('赤', ['りんご', '桃']), ('黄', ['りんご', 'バナナ', '桃']), ('赤', ['バナナ', '桃']),
                           ('黄', ['りんご', 'バナナ', '桃', '梨']), ('青', [])):
            if text:
                press(chip(fruit, text))
            expect(rows).to_have_text(left)
            expect(fruit.locator('.ui-filter-none')).to_be_visible(visible=not left)
            self.assert_count(page, fruit.locator('.ui-filter-count'), len(left), counted)
        if not touch:
            self.reach(page, fruit.get_by_role('checkbox', name='青'))
            keys.press('Space')
            expect(rows).to_have_count(4)
        for text, left in (('辛い', ['唐辛子']), ('甘い', ['飴']), ('すべて', ['飴', '唐辛子'])):
            press(chip(single, text))
            expect(single.locator('.ui-list > li').filter(visible=True)).to_have_text(left)
        if not touch:
            self.reach(page, single.get_by_role('radio', name='すべて'))
            keys.press('ArrowRight')
            expect(single.locator('.ui-list > li').filter(visible=True)).to_have_text(['飴'])

        # 🧮 what is chosen adds up: a number of one row, a tick, a discount; one seat of several; points of shared answers
        order, seats, answers = (page.get_by_role('form', name=name, exact=True) for name in ('注文', '席', '答え'))
        summed = ".ui-tally-sum>b>i::before{{content:'{0}'!important}}"

        def adds_up(form, total):
            self.assert_count(page, form.locator('.ui-tally-sum > b'), total, summed)
        adds_up(order, 680)
        order.get_by_role('combobox').select_option('3')
        press(order.locator('label', has_text='茶'))
        press(order.locator('label', has_text='割引'))
        expect(order.get_by_role('checkbox', name='売り切れ')).to_be_disabled()
        adds_up(order, 2110)
        self.assert_count(page, order.locator('.ui-tally-sum > span'), 5, ".ui-tally-sum>span>i::before{{content:'{0}'!important}}")
        if not touch:
            self.reach(page, order.get_by_role('checkbox', name='茶'))
            keys.press('Enter')   # sends nothing, goes nowhere
            keys.press('Space')
            adds_up(order, 1990)
        press(order.get_by_role('button', name='最初に戻す'))
        adds_up(order, 680)
        for seat, price in (('A1', 1900), ('A3', 1500)):
            press(seats.locator('label', has_text=seat))
            adds_up(seats, price)
        adds_up(answers, 0)
        for question, answer in (('一問目', 'はい'), ('二問目', '少し')):
            answers.get_by_role('combobox', name=question).select_option(answer)
        adds_up(answers, 3)
        for target in page.locator('.ui-tally label').all():
            self.assertGreaterEqual(target.bounding_box()['height'], 48)

        # 🕘 the steps from top to bottom, each beside its mark
        steps = page.locator('.ui-stepper[data-ui-look=timeline] > li')
        self.assertEqual(sorted({round(step.bounding_box()['x']) for step in steps.all()}), [round(steps.first.bounding_box()['x'])])
        expect(steps.nth(1)).to_have_attribute('aria-current', 'step')

        # 🧩 a real part inside a wide card
        wide = page.get_by_role('region', name='広い札')
        inner = wide.locator('.ui-checklist')
        press(inner.locator('label', has_text='押せる'))
        expect(inner.get_by_role('checkbox').first).to_be_checked()
        self.assertAlmostEqual(wide.locator('li').first.bounding_box()['width'], min(480, wide.locator('> ul').evaluate(
            "e => e.clientWidth - parseFloat(getComputedStyle(e).paddingLeft) * 2") * .88), delta=1)
        if not touch:
            self.reach(page, inner.get_by_role('checkbox').last)
            keys.press('Space')
            expect(inner.get_by_role('checkbox').last).to_be_checked()

        # 🖼 the row moves sideways, the page does not
        row = page.get_by_role('region', name='見本')
        last = row.locator('li').last
        expect(last).not_to_be_in_viewport()
        if touch:
            last.scroll_into_view_if_needed()
        else:
            self.reach(page, row)
            for _ in range(40):
                keys.press('ArrowRight')
                if last.evaluate("e => e.getBoundingClientRect().right <= e.closest('section').getBoundingClientRect().right + 1"):
                    break
                page.wait_for_timeout(64)   # a scroll in flight swallows the next key
        expect(last).to_be_in_viewport(ratio=.9)
        self.assertGreater(row.evaluate('e => e.scrollLeft'), 0)
        self.assertEqual(page.evaluate('scrollX'), 0)

        # 🪟 opened by its button; closed by ✕, by a press outside and by Esc, and the focus goes back
        opener, window = page.get_by_role('button', name='📜 開く'), page.locator('.ui-dialog')
        shut = window.get_by_role('button', name='閉じる')

        def beside(box, button):
            spot = page.viewport_size['width'] - 4, 4
            page.touchscreen.tap(*spot) if touch else page.mouse.click(*spot)
            if touch and self.engine == 'webkit' and box.is_visible():   # older iPhones do not close a popover this way (WebKit bug 267688); its button does
                print(f'👆 webkit: a tap beside leaves {box} open')
                press(button)
        for close in (lambda: press(shut), lambda: beside(window, shut)):
            expect(window).to_be_hidden()
            press(opener)
            expect(window).to_be_visible()
            expect(window).to_contain_text('窓の中身')
            close()
            expect(window).to_be_hidden()
        if not touch:
            for key in ('Enter', 'Space'):
                self.reach(page, opener)
                keys.press(key)
                expect(window).to_be_visible()
                expect(shut).to_be_focused()
                keys.press('Escape')
                expect(window).to_be_hidden()
                expect(opener).to_be_focused()

        # ☰ the menu opens beside its button, inside the screen, and its links go
        opener, menu = page.get_by_role('button', name='献立'), page.locator('.ui-menu')
        for close in (lambda: press(opener), lambda: beside(menu, opener)):
            press(opener)
            expect(menu).to_be_visible()
            box = menu.bounding_box()
            self.assertGreaterEqual(box['x'], 0)
            self.assertLessEqual(box['x'] + box['width'], page.viewport_size['width'])
            close()
            expect(menu).to_be_hidden()
        press(opener)
        press(menu.get_by_role('link', name='ごはん'))
        page.wait_for_url('**/parts.html#rice')
        if menu.is_visible():   # a link to the same page leaves the popover open
            beside(menu, opener)
        if not touch:
            self.reach(page, opener)
            keys.press('Enter')
            self.reach(page, menu.get_by_role('link', name='めん'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#noodle')
            keys.press('Escape')
            expect(menu).to_be_hidden()

        # 📖 before, after and up
        series = page.locator('.ui-series')
        for text, place in (('前の章', 'before'), ('次の章', 'after'), ('目次', 'index')):
            press(series.get_by_role('link', name=text))
            page.wait_for_url('**/parts.html#' + place)
        if not touch:
            self.reach(page, series.get_by_role('link', name='次の章'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#after')

        # 🔍 only what the form would send: nothing leaves this test
        form = page.get_by_role('search')
        self.assertFalse(form.evaluate('e => e.checkValidity()'))
        form.get_by_role('searchbox', name='さがす').fill('桃 と 梨')
        self.assertEqual(form.evaluate("e => [e.checkValidity(), e.method, e.action, e.target, e.rel, String(new URLSearchParams(new FormData(e)))]"),
                         [True, 'get', 'https://search.invalid/find', '_blank', 'noopener noreferrer', 'term=%E6%A1%83+%E3%81%A8+%E6%A2%A8&lang=ja'])

        # 👀 what only shows
        for part, words in (('.ui-rating', '4.5 / 5'), ('.ui-bubbles', 'よい'), ('p.ui-rule', 'ここから枠'), ('.ui-screen', '枠の中身')):
            expect(page.locator(part)).to_be_visible()
            expect(page.locator(part)).to_contain_text(words)
        expect(page.get_by_role('meter', name='軽さ')).to_be_visible()
        look = lambda part, name: page.locator(part).last.evaluate('(e, name) => getComputedStyle(e)[name]', name)  # noqa: E731
        self.assertEqual(look('.ui-accordion', 'borderTopWidth'), '4px')
        self.assertNotEqual(look('.ui-gallery-card', 'boxShadow'), 'none')
        self.assertEqual(look('.ui-gallery', 'position'), 'relative')   # 📏 hidden text inside a card scrolls with the row, never widening the page
        self.assertNotEqual(look('.ui-screen', 'boxShadow'), 'none')
        self.assertEqual(look('.ui-screen', 'backgroundColor'), 'rgba(0, 0, 0, 0)')


class RevisionBrowserTests(unittest.TestCase):
    """✏️ revision_html (#269 投稿 3-17) on a phone (mobile-390x844) and a PC (desktop-1440x900): the old value is struck through,
    the new value stands beside it, and the accessible name tells old from new."""

    def test_static_revision_fences_fit_and_detect_bad_layout(self):
        """The existing page-block path supplies its own minimal CSS, including long escaped text."""
        from btklib.platform_adapter import layout_checkpoint

        revisions = [
            {'type': 'revision', 'id': 'path-revision',
             'old': 'scripts/移設前の長い日本語処理名_入力検証<&>_bracket_chunk.py',
             'new': 'talklib/移設後の長い日本語処理名_入力検証<&>_bracket_chunk.py',
             'old_label': '削除前', 'new_label': '追加後'},
            {'type': 'revision', 'id': 'entry-revision',
             'old': 'generate_light("旧互換処理") & <script>window.bad=1</script>',
             'new': '汎用 callable から ASCII 描画・出力整形へ渡す',
             'old_label': '従来', 'new_label': '統合後'},
        ]
        blocks = [{'type': 'card', 'title': title, 'blocks': [revision]}
                  for title, revision in zip(('ファイルの移設 <&>', '入口の統合'), revisions)]
        fragment = pagelib.page_fence_html(json.dumps(blocks, ensure_ascii=False))
        selectors = [f'main > .ui-card:nth-child({i})' for i in (1, 2)]

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for theme in ('github-like', 'modern'):
                    for width in (320, 1280):
                        with self.subTest(theme=theme, width=width):
                            page = browser.new_page(viewport={'width': width, 'height': 1000})
                            try:
                                page.set_content(pagelib.render_document(
                                    trusted_html='<main class="ui-page">' + fragment + '</main>',
                                    title='Revision blocks', theme=theme,
                                    css=themelib.core_css(theme) + pagelib.page_fragment_css(fragment)))
                                expect(page.locator('main script')).to_have_count(0)
                                expect(page.locator('.ui-revision')).to_have_count(2)
                                for revision in revisions:
                                    wrapper = page.locator('#' + revision['id'])
                                    for tag, key in (('del', 'old'), ('ins', 'new')):
                                        node = wrapper.locator(tag)
                                        self.assertEqual(node.text_content(),
                                                         revision[key + '_label'] + ': ' + revision[key])
                                        decoration = node.evaluate('e => getComputedStyle(e).textDecorationLine')
                                        self.assertEqual('line-through' in decoration, tag == 'del')
                                        label = node.locator('.ui-visually-hidden')
                                        hidden = label.evaluate(
                                            'e => { const s=getComputedStyle(e); return [s.width,s.height,s.clipPath]; }')
                                        self.assertEqual(hidden, ['1px', '1px', 'inset(50%)'])

                                # Inline del/ins may span several lines, so their bounding rectangles
                                # can intersect despite separate glyphs. Compare the sibling cards in
                                # BTK; constrain each actual inline line to its own card below.
                                result = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                                self.assertTrue(result['ok'], result)
                                outside = page.locator('main > .ui-card').evaluate_all("""cards => cards.flatMap((card, i) => {
                                    const c = card.getBoundingClientRect();
                                    return [...card.querySelectorAll('del,ins')].flatMap(e =>
                                        [...e.getClientRects()].filter(r => r.left < c.left-.5 || r.right > c.right+.5 ||
                                            r.top < c.top-.5 || r.bottom > c.bottom+.5).map(() => [i, e.localName]));
                                })""")
                                self.assertEqual(outside, [])

                                # Prove the shared detector rejects intentional collisions and overflow.
                                page.locator(selectors[1]).evaluate("""e => {
                                    const first = e.previousElementSibling.getBoundingClientRect();
                                    e.style.transform = `translateY(${first.top-e.getBoundingClientRect().top+4}px)`;
                                }""")
                                overlap = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                                self.assertFalse(overlap['ok'])
                                self.assertIn('overlap:' + ':'.join(selectors), overlap['failed'])
                                page.locator(selectors[1]).evaluate(
                                    'e => e.style.transform = `translateX(${innerWidth}px)`')
                                overflow = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                                self.assertFalse(overflow['ok'])
                                self.assertIn('outside:' + selectors[1], overflow['failed'])
                                page.locator(selectors[1]).evaluate('e => e.style.removeProperty("transform")')
                                restored = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                                self.assertTrue(restored['ok'], restored)
                            finally:
                                page.close()
            finally:
                browser.close()

    def test_old_and_new_are_distinct_on_both_sizes(self):
        part = componentslib.component_parts('revision', '100', '120', id='price')
        body = '<main class="ui-page"><p>価格は ' + part['html'] + ' です。</p></main>'
        with serve_pages({'revision.html': pagelib.render_document(trusted_html=body, title='Revision', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/revision.html')
                            deleted, inserted = page.locator('#price del'), page.locator('#price ins')
                            expect(deleted).to_contain_text('100')
                            expect(inserted).to_contain_text('120')
                            self.assertTrue(deleted.is_visible() and inserted.is_visible())
                            self.assertEqual(deleted.evaluate('e => getComputedStyle(e).textDecorationLine'), 'line-through')
                            self.assertNotEqual(inserted.evaluate('e => getComputedStyle(e).textDecorationLine'), 'line-through')
                            label_style = page.locator('#price .ui-visually-hidden').first.evaluate(
                                "e => { const s = getComputedStyle(e); return [s.width, s.height, s.clipPath] }")
                            self.assertEqual(label_style[0], '1px')
                            self.assertEqual(label_style[1], '1px')
                            self.assertIn('inset(50%)', label_style[2])
                            spoken = page.evaluate("() => document.querySelector('#price').textContent")
                            self.assertEqual(spoken, '旧: 100 新: 120')
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

class SkeletonBrowserTests(unittest.TestCase):
    """🦴 skeleton_html (#269 06) on a phone (mobile-390x844) and a PC (desktop-1440x900): the box is busy and says only its label, the bars keep
    text lines' pitch and stay inside the box, the media block keeps 16:9, the last bar is shorter, nothing moves, and the content takes its place."""

    def test_the_placeholder_keeps_its_outline_on_both_sizes(self):
        parts = componentslib.component_parts('skeleton', lines=3, media=True, label='記事を読み込み中…', id='post')
        self.assertEqual(parts['js'], '')
        body = '<main class="ui-page"><article class="ui-card" id="card">' + parts['html'] + '</article><p id="after">後ろの段落</p></main>'
        with serve_pages({'skeleton.html': pagelib.render_document(trusted_html=body, title='Skeleton', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, viewport in (('mobile-390x844', {'width': 390, 'height': 844}), ('desktop-1440x900', {'width': 1440, 'height': 900})):
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=viewport['width'] < 400)
                            page = context.new_page()
                            page.goto(origin + '/skeleton.html')
                            box = page.locator('#post')
                            expect(box).to_have_attribute('aria-busy', 'true')
                            expect(page.locator('#card')).to_match_aria_snapshot('- article: 記事を読み込み中…')   # the bars are hidden from AT
                            outer = box.bounding_box()
                            media = page.locator('.ui-skeleton-media').bounding_box()
                            self.assertAlmostEqual(media['width'] / media['height'], 16 / 9, delta=0.02)
                            bars = [b.bounding_box() for b in page.locator('.ui-skeleton-line').all()]
                            size = page.evaluate('parseFloat(getComputedStyle(document.querySelector(".ui-skeleton-line")).height)')
                            self.assertEqual([round(b['height'], 1) for b in bars], [round(size, 1)] * 3)
                            pitch = [bars[i + 1]['y'] - bars[i]['y'] for i in range(2)]
                            self.assertAlmostEqual(pitch[0], size * 1.6, delta=1)                 # one text line of base.css's 1.6
                            self.assertAlmostEqual(pitch[1], pitch[0], delta=0.5)
                            self.assertTrue(all(outer['x'] <= b['x'] and b['x'] + b['width'] <= outer['x'] + outer['width'] + 0.5 for b in bars + [media]))
                            self.assertAlmostEqual(bars[2]['width'], bars[0]['width'] * 0.6, delta=1)
                            self.assertEqual(page.evaluate('[...document.querySelectorAll(".ui-skeleton *")].map(e => getComputedStyle(e).animationName)'), ['none'] * 5)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            before = page.locator('#after').bounding_box()['y']
                            page.locator('#card').evaluate('e => e.innerHTML = `<p>${"本文".repeat(2)}</p>`')   # the content lands in its place
                            expect(page.locator('#post')).to_have_count(0)
                            self.assertLess(page.locator('#after').bounding_box()['y'], before)
                            context.close()
                finally:
                    browser.close()


class SheetBrowserTests(unittest.TestCase):
    """component_document("sheet", html, id=, title=) (#269 15): on a phone (390x844, taps) and a PC (1440x900, clicks and keys) the button opens
    a modal sheet held to the bottom edge; Tab and Shift+Tab stay inside it; ✖️, Esc and the backdrop close it and the focus goes back to the
    button. ✖️ also closes it with no script (a method=dialog form)."""

    BODY = ('<p class="plain">Pick where to send it. ' + 'long' * 40 + '</p><a href="#mail">✉️ Mail</a> <input aria-label="Note"> <button type="button" id="act">Do</button> '
            '<button type="button" disabled>Off</button><p>Last line</p><div style="height:1600px"></div><span hidden><button type="button">Hidden</button></span>')

    def test_the_sheet_opens_from_the_bottom_and_closes_by_tap_click_and_keys_at_both_sizes(self):
        from pswlib.components import component_document
        page_html = component_document('sheet', self.BODY, id='share', title='Share ' + 'far' * 40, open_label='📤 Share', document_title='Sheet')
        page_html = page_html.replace('<main class="ui-page">', '<main class="ui-page"><button type="button" id="behind">Behind</button>', 1)
        parts = componentslib.component_parts('sheet', '<p>Linked</p>', id='linked', title='Linked')
        linked = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main><script type="module">import {bindSheets, openSheet} from "./sheet.js";'
                                    'window.sheetApi = {bindSheets, openSheet};</script>', title='Sheet', css=sourceslib.bundled_css() + parts['css'])
        bare = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>', title='Sheet', css=sourceslib.bundled_css() + parts['css'])
        with serve_pages({'sheet.html': page_html, 'linked.html': linked, 'bare.html': bare, 'sheet.js': parts['js']}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/sheet.html')
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            at = (lambda x, y: page.touchscreen.tap(x, y)) if touch else (lambda x, y: page.mouse.click(x, y))
                            trigger, sheet = page.locator('[data-ui-sheet-open="share"]'), page.locator('#share')
                            focused = lambda: page.evaluate("document.activeElement.getAttribute('aria-label') || document.activeElement.textContent")
                            expect(sheet).not_to_be_visible()
                            self.assertGreaterEqual(trigger.bounding_box()['height'], 44)
                            press(trigger)
                            expect(sheet).to_be_visible()
                            self.assertTrue(page.evaluate("document.querySelector('#share').matches(':modal')"))
                            box = sheet.bounding_box()
                            self.assertAlmostEqual(box['y'] + box['height'], viewport['height'], delta=1)       # held to the bottom edge
                            width = min(viewport['width'], 640)
                            self.assertAlmostEqual(box['width'], width, delta=1)
                            self.assertAlmostEqual(box['x'], (viewport['width'] - width) / 2, delta=1)
                            self.assertLessEqual(box['height'], viewport['height'] * 0.85 + 1)
                            self.assertEqual(page.evaluate("getComputedStyle(document.body).overflow"), 'hidden')
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertLessEqual(sheet.evaluate('d => d.scrollWidth - d.clientWidth'), 0)             # a long title wraps inside
                            close = page.locator('.ui-sheet-close')
                            self.assertTrue(all(v >= 44 for v in (close.bounding_box()['width'], close.bounding_box()['height'])))
                            self.assertEqual(focused(), 'Close')                                    # the dialog starts on ✖️
                            page.keyboard.press('Tab'); self.assertEqual(focused(), '✉️ Mail')
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Note')
                            page.keyboard.type('hi')                                                # other keys are the field's own
                            self.assertEqual(page.locator('#share input').input_value(), 'hi')
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Do')
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Close')       # past the last (the disabled one is skipped): round to ✖️
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), 'Do')    # and back
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), 'Note')
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), '✉️ Mail')
                            page.locator('#share p.plain').click()                                 # focus on plain text: Tab to the first, Shift+Tab to the last
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Close')
                            page.locator('#share p.plain').click()
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), 'Do')
                            for _ in range(5):
                                page.keyboard.press('Tab')
                                self.assertTrue(page.evaluate("document.querySelector('#share').contains(document.activeElement)"))
                            page.evaluate("window.done = 0; document.querySelector('#act').addEventListener('click', () => done++)")
                            page.locator('#act').focus()                                            # Enter and Space on a button inside: its click runs, the sheet stays
                            page.keyboard.press('Enter')
                            expect(sheet).to_be_visible()
                            page.keyboard.press('Space')
                            expect(sheet).to_be_visible()
                            self.assertEqual(page.evaluate('done'), 2)
                            page.locator('#share a[href="#mail"]').focus()                         # Enter on a link inside: it is followed, the sheet stays
                            page.keyboard.press('Enter')
                            expect(sheet).to_be_visible()
                            self.assertEqual(page.evaluate('location.hash'), '#mail')
                            page.keyboard.press('Space')
                            expect(sheet).to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#share').returnValue"), '')
                            at(box['x'] + 4, box['y'] + box['height'] - 20)                        # the sheet's own padding: still open
                            expect(sheet).to_be_visible()
                            page.keyboard.press('Escape')
                            expect(sheet).not_to_be_visible()
                            expect(trigger).to_be_focused()                                         # back to the button
                            press(trigger)
                            press(close)                                                            # ✖️
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#share').returnValue"), 'close')
                            expect(trigger).to_be_focused()
                            press(trigger)
                            at(viewport['width'] / 2, 20)                                           # the backdrop above the sheet
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#share').returnValue"), 'backdrop')
                            expect(trigger).to_be_focused()
                            press(trigger)                                                          # reopened, then Esc: no stale "backdrop" (opening clears returnValue)
                            expect(sheet).to_be_visible()
                            page.keyboard.press('Escape')
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#share').returnValue"), '')
                            self.assertEqual(page.evaluate("getComputedStyle(document.body).overflow"), 'visible')
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # no script: ✖️ still closes it
                    page.goto(origin + '/bare.html')
                    page.evaluate("document.querySelector('#linked').showModal()")
                    page.locator('.ui-sheet-close').click()
                    expect(page.locator('#linked')).not_to_be_visible()
                    page.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # binding twice, and opening an open sheet
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/linked.html')
                    page.wait_for_function('window.sheetApi')
                    page.evaluate("""() => { sheetApi.bindSheets(); sheetApi.bindSheets(document); window.calls = [];
                        for (const name of ['showModal', 'close']) { const own = HTMLDialogElement.prototype[name];
                            HTMLDialogElement.prototype[name] = function (...a) { calls.push(name); return own.apply(this, a) } } }""")
                    self.assertGreaterEqual(page.locator('[data-ui-sheet-open="linked"]').bounding_box()['height'], 44)
                    page.locator('[data-ui-sheet-open="linked"]').click()
                    expect(page.locator('#linked')).to_be_visible()
                    self.assertAlmostEqual(page.locator('#linked').bounding_box()['width'], 390, delta=1)      # full width with short content too
                    self.assertEqual(page.evaluate('calls'), ['showModal'])                     # bound once
                    page.evaluate("document.dispatchEvent(new MouseEvent('click', {bubbles: true}))")   # a click on the document itself: no opener
                    page.keyboard.press('Tab')                                                  # one control: Tab stays on it
                    self.assertEqual(page.evaluate("document.activeElement.className"), 'ui-sheet-close')
                    page.mouse.click(195, 20)
                    expect(page.locator('#linked')).not_to_be_visible()
                    self.assertEqual(page.evaluate('calls'), ['showModal', 'close'])
                    page.evaluate("const d = document.querySelector('#linked'); d.show(); sheetApi.openSheet(d)")   # already open (not modal): left as it is
                    self.assertFalse(page.evaluate("document.querySelector('#linked').matches(':modal')"))
                    self.assertEqual(errors, [])
                finally:
                    browser.close()



class ConfirmBrowserTests(unittest.TestCase):
    """✅ confirm_html (#269 投稿 2-06) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): a button opens the bottom
    sheet; confirm and cancel, ✖️, Escape and the backdrop close it; only confirm sends confirmed:true; Tab stays inside; targets are
    44px; no swipe or hover-only path. Confirm and cancel still close it with no script (method=dialog)."""

    def test_confirm_and_cancel_on_both_sizes(self):
        page_html = componentslib.component_document('confirm', id='wipe', title='削除しますか', message='この操作は元に戻せません。',
                                          open_label='削除', confirm_label='削除する', cancel_label='やめる', document_title='Confirm')
        page_html = page_html.replace('<main class="ui-page">', '<main class="ui-page"><button type="button" id="behind">Behind</button>', 1)
        parts = componentslib.component_parts('confirm', id='wipe', title='削除しますか', message='この操作は元に戻せません。',
                                   open_label='削除', confirm_label='削除する', cancel_label='やめる')
        bare = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>', title='Confirm', css=bundled_css() + parts['css'])
        linked = pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>'
                                    + sharedlib.module_script(parts['js'] + 'window.confirmApi={bindConfirm};'),
                                    title='Confirm', css=bundled_css() + parts['css'])
        with serve_pages({'confirm.html': page_html, 'bare.html': bare, 'linked.html': linked}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/confirm.html')
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            at = (lambda x, y: page.touchscreen.tap(x, y)) if touch else (lambda x, y: page.mouse.click(x, y))
                            trigger, sheet = page.locator('[data-ui-sheet-open="wipe"]'), page.locator('#wipe')
                            ok = page.locator('[data-ui-confirm-act="ok"]')
                            cancel = page.locator('[data-ui-confirm-act="cancel"]')
                            close = page.locator('.ui-sheet-close')
                            expect(sheet).not_to_be_visible()
                            box = trigger.bounding_box()
                            self.assertGreaterEqual(box['height'], 44)
                            self.assertGreaterEqual(box['width'], 44)
                            page.evaluate("""() => { window.confirmEvents = [];
                                document.querySelector('[data-ui-confirm]').addEventListener('ui-confirm', e => confirmEvents.push(e.detail.confirmed)); }""")
                            press(trigger)
                            expect(sheet).to_be_visible()
                            self.assertTrue(page.evaluate("document.querySelector('#wipe').matches(':modal')"))
                            box = sheet.bounding_box()
                            self.assertAlmostEqual(box['y'] + box['height'], viewport['height'], delta=1)
                            for loc in (ok, cancel, close):
                                b = loc.bounding_box()
                                self.assertTrue(b['width'] >= 44 and b['height'] >= 44)
                            expect(page.locator('.ui-confirm-message')).to_have_text('この操作は元に戻せません。')
                            page.keyboard.press('Escape')
                            expect(sheet).not_to_be_visible()
                            expect(trigger).to_be_focused()
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 1')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False])
                            press(trigger)
                            press(cancel)
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#wipe').returnValue"), 'cancel')
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 2')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False, False])
                            press(trigger)
                            press(close)
                            expect(sheet).not_to_be_visible()
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 3')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False, False, False])
                            press(trigger)
                            at(viewport['width'] / 2, 20)
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#wipe').returnValue"), 'backdrop')
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 4')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False, False, False, False])
                            press(trigger)
                            ok.focus()
                            page.keyboard.press('Enter')
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#wipe').returnValue"), 'confirm')
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 5')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False, False, False, False, True])
                            expect(trigger).to_be_focused()
                            press(trigger)
                            press(ok)
                            expect(sheet).not_to_be_visible()
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 6')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False, False, False, False, True, True])
                            press(trigger)                                                          # reopened after "confirm", then Esc: dismissed, not confirmed again
                            expect(sheet).to_be_visible()
                            page.keyboard.press('Escape')
                            expect(sheet).not_to_be_visible()
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 7')
                            self.assertEqual(page.evaluate('window.confirmEvents'), [False, False, False, False, True, True, False])
                            self.assertEqual(page.evaluate("document.querySelector('#wipe').returnValue"), '')
                            press(trigger)                                                          # and the backdrop after "confirm" cancels too
                            at(viewport['width'] / 2, 20)
                            expect(sheet).not_to_be_visible()
                            page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 8')
                            self.assertEqual(page.evaluate('window.confirmEvents')[-1], False)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})
                    page.goto(origin + '/bare.html')
                    page.evaluate("document.querySelector('#wipe').showModal()")
                    page.locator('[data-ui-confirm-act="ok"]').click()
                    expect(page.locator('#wipe')).not_to_be_visible()
                    self.assertEqual(page.evaluate("document.querySelector('#wipe').returnValue"), 'confirm')
                    page.close()
                    page = browser.new_page(viewport={'width': 1440, 'height': 900})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/linked.html')
                    page.wait_for_function('window.confirmApi')
                    page.evaluate("confirmApi.bindConfirm(); confirmApi.bindConfirm(document); window.confirmEvents = [];"
                                  "document.querySelector('[data-ui-confirm]').addEventListener('ui-confirm', e => confirmEvents.push(e.detail.confirmed));")
                    page.locator('[data-ui-sheet-open="wipe"]').click()
                    page.locator('[data-ui-confirm-act="ok"]').click()
                    page.wait_for_function('window.confirmEvents && window.confirmEvents.length === 1')
                    self.assertEqual(page.evaluate('window.confirmEvents'), [True])
                    self.assertEqual(errors, [])
                    page.close()
                finally:
                    browser.close()

class CoachmarkBrowserTests(unittest.TestCase):
    """🔦 coachmark_html and tour_html (はじめての案内) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): one target ringed at a
    time with the rest dimmed by a box that takes no pointer, so the target itself still takes a tap or a click; the card (the bottom sheet's
    markup, not modal) stands on the free side; n/m, 次へ, OK, skip, a dot, ✖️ and Esc; a static 💡 hotspot opens a ringed, undimmed card only
    when pressed; nothing transitions or animates; the focus goes back."""

    STEPS = [{"target": "#save", "title": "保存", "text": "ここで保存します。"},
             {"target": "#share", "title": "共有", "text": "できたら共有します。"},
             {"target": "#nowhere", "title": "ヘルプ", "text": "困ったらいつでも ? を押してください。"}]

    @staticmethod
    def single_html():
        """one coachmark by itself (open on load: the default with the dim)"""
        main = '<main class="ui-page"><p>本文</p><button type="button" id="save" class="ui-button">保存</button></main>'
        return pagelib.render_document(trusted_html=main + overlaylib.coachmark_html("#save", "ここで保存します。", id="hello", title="ようこそ")
                                  + sharedlib.module_script(sourceslib.js_source("coachmark.js")), title="Coachmark", css=bundled_css() + sourceslib.css_source("coachmark.css"))

    @staticmethod
    def page_html(script=True):
        main = ('<main class="ui-page"><button type="button" id="save" class="ui-button">保存</button>'
                '<button type="button" id="replay" class="ui-button">案内を見る</button>'
                '<p style="height:700px">本文</p><button type="button" id="later" class="ui-button">あとで読む</button>'
                '<p style="height:700px">本文</p><button type="button" id="share" class="ui-button">共有</button></main>')
        marks = (overlaylib.tour_html(CoachmarkBrowserTests.STEPS, id="tour")
                 + overlaylib.coachmark_html("#later", "あとで読む記事はここに集まります。", id="spot", title="あとで読む", dim=False)
                 + overlaylib.coachmark_html("#ghost", "見えない対象", id="ghostmark", title="見えない", dim=False))
        js = (sharedlib.module_script(sourceslib.js_source("coachmark.js") + "window.coach={openCoachmark,startTour,bindCoachmarks,bindTours};"
                               "document.getElementById('replay').addEventListener('click',()=>startTour(document.getElementById('tour')));"
                               "window.taps=0;document.getElementById('save').addEventListener('click',()=>taps++);"
                               "document.getElementById('share').addEventListener('click',()=>taps++);"
                               "window.coachEvents=[];window.tourEvents=[];"
                               "document.addEventListener('ui-coachmark',e=>coachEvents.push(e.detail));"
                               "document.addEventListener('ui-tour',e=>tourEvents.push(e.detail));")
              if script else "")
        return pagelib.render_document(trusted_html=main + marks + js, title="Coachmark", css=bundled_css() + sourceslib.css_source("coachmark.css"))

    @staticmethod
    def edges_html():
        """targets at the edges for 💡, a selector the browser refuses (first, so it is bound before the rest), and targets with no box"""
        fixed = 'position:fixed;margin:0;height:44px;'
        main = ('<main class="ui-page">'
                f'<button type="button" id="top" class="ui-button" style="{fixed}top:0;left:0;width:100%">上端</button>'
                f'<button type="button" id="small" class="ui-button" style="{fixed}top:150px;left:0;width:44px;min-width:0;padding:0">s</button>'
                f'<button type="button" id="edge" class="ui-button" style="{fixed}top:150px;right:0;width:44px;min-width:0;padding:0">e</button>'
                f'<button type="button" id="wide" class="ui-button" style="{fixed}top:300px;left:0;width:100%">広い</button>'
                '<button type="button" id="gone" style="display:none">隠れた</button><span id="flat" style="display:inline-block;width:40px;height:0"></span></main>')
        spots = "".join(overlaylib.coachmark_html(f"#{t}", "ここです。", id=f"{t}mark", title=t, dim=False) for t in ("top", "small", "edge", "wide"))
        marks = (overlaylib.coachmark_html("#a[", "壊れたセレクタ", id="badmark", title="壊れた", dim=False) + spots
                 + overlaylib.coachmark_html("#gone", "隠れた対象", id="gonemark", title="隠れた", open=False)
                 + overlaylib.coachmark_html("#flat", "高さ 0 の対象", id="flatmark", title="高さ 0", open=False)
                 + overlaylib.tour_html([{"target": "#a[", "title": "壊れた", "text": "壊れたセレクタの手順"},
                                 {"target": "#small", "title": "小さい", "text": "小さいボタン"}], id="edgetour"))
        js = sharedlib.module_script(sourceslib.js_source("coachmark.js") + "window.coach={openCoachmark};")
        return pagelib.render_document(trusted_html=main + marks + js, title="Coachmark edges", css=bundled_css() + sourceslib.css_source("coachmark.css"))

    def test_bad_targets_stay_alone_and_hotspots_stand_beside_their_targets(self):
        shown = "() => [...document.querySelectorAll('[data-ui-coach]>dialog[open]')].map(d => d.id)"
        ring_shown = "k => getComputedStyle(document.getElementById(k).parentElement.querySelector('.ui-coach-ring')).display !== 'none'"
        with serve_pages({"edges.html": self.edges_html()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/edges.html')
                            page.wait_for_function('window.coach')
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            opened = lambda keys: page.wait_for_function(f'k => JSON.stringify(({shown})()) === k', arg=json.dumps(keys, separators=(',', ':')))
                            spot = lambda key: page.locator(f'#{key}').locator('xpath=..').locator('.ui-coach-spot')
                            # the refused selector came first, yet the tour after it still opened: its step 1 is the card alone at the foot
                            opened(['edgetour-1'])
                            self.assertFalse(page.evaluate(ring_shown, 'edgetour-1'))
                            self.assertEqual(page.get_attribute('#edgetour-1', 'data-ui-coach-side'), 'bottom')
                            expect(spot('badmark')).to_be_hidden()
                            press(page.locator('#edgetour-1 .ui-coach-go'))
                            opened(['edgetour-2'])
                            self.assertTrue(page.evaluate(ring_shown, 'edgetour-2'))
                            page.keyboard.press('Escape')
                            opened([])
                            # 💡 outside its target: right of a small one, left of one at the right edge, above a full-width one, below one at the top
                            for key, target, side in (('smallmark', '#small', 'right'), ('edgemark', '#edge', 'left'),
                                                      ('widemark', '#wide', 'above'), ('topmark', '#top', 'below')):
                                expect(spot(key)).to_be_visible()
                                s, t = spot(key).bounding_box(), page.locator(target).bounding_box()
                                self.assertEqual((s['width'], s['height']), (44, 44), key)
                                self.assertTrue(0 <= s['x'] and s['x'] + 44 <= viewport['width'] and 0 <= s['y'] and s['y'] + 44 <= viewport['height'], (key, s))
                                overlap = (max(0, min(s['x'] + 44, t['x'] + t['width']) - max(s['x'], t['x']))
                                           * max(0, min(s['y'] + 44, t['y'] + t['height']) - max(s['y'], t['y'])))
                                self.assertEqual(overlap, 0, (key, s, t))
                                self.assertTrue({'right': s['x'] >= t['x'] + t['width'], 'left': s['x'] + 44 <= t['x'],
                                                 'above': s['y'] + 44 <= t['y'], 'below': s['y'] >= t['y'] + t['height']}[side], (key, side, s, t))
                            press(spot('smallmark'))
                            opened(['smallmark'])
                            self.assertTrue(page.evaluate(ring_shown, 'smallmark'))
                            page.keyboard.press('Escape')
                            opened([])
                            # no box (display:none, zero height) and a refused selector: the card alone, with no ring and so no dim over the page
                            for key in ('gonemark', 'flatmark', 'badmark'):
                                page.evaluate("k => coach.openCoachmark(document.getElementById(k).parentElement)", key)
                                opened([key])
                                self.assertFalse(page.evaluate(ring_shown, key), key)
                                self.assertEqual(page.get_attribute(f'#{key}', 'data-ui-coach-side'), 'bottom')
                                self.assertEqual(page.evaluate("() => document.elementFromPoint(innerWidth / 2, 322).id"), "wide")   # nothing laid over the page
                                page.keyboard.press('Escape')
                                opened([])
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

    def test_one_target_at_a_time_on_both_sizes(self):
        rect = "s => { const r = document.querySelector(s).getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height}; }"
        hit = "s => { const r = document.querySelector(s).getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!e && document.querySelector(s).contains(e); }"
        shown = "() => [...document.querySelectorAll('[data-ui-coach]>dialog[open]')].map(d => d.id)"
        still = ("() => [...document.querySelectorAll('.ui-coach-ring, .ui-coach>dialog, .ui-coach-spot')].every(e => {"
                 " const s = getComputedStyle(e); return s.transitionDuration.split(',').every(t => parseFloat(t) === 0) && s.animationName === 'none'; })")
        with serve_pages({"coach.html": self.page_html(), "bare.html": self.page_html(script=False), "single.html": self.single_html()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/coach.html')
                            page.wait_for_function('window.coach')
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            ring = lambda key: page.locator(f'#{key}').locator('xpath=..').locator('.ui-coach-ring')
                            go = lambda key: page.locator(f'#{key} .ui-coach-go')
                            opened = lambda keys: page.wait_for_function(f'k => JSON.stringify(({shown})()) === k', arg=json.dumps(keys, separators=(',', ':')))
                            said = lambda expr, value: page.wait_for_function(f'v => JSON.stringify({expr}) === v', arg=json.dumps(value, separators=(',', ':'), ensure_ascii=False))

                            def lit(key, target):
                                """the ring is around the target, the card does not cover it, and the target takes a real tap or click"""
                                opened([key])
                                expect(ring(key)).to_be_visible()
                                r, t, c = page.evaluate(rect, f'#{key}'), page.evaluate(rect, target), None
                                b = ring(key).bounding_box()
                                self.assertAlmostEqual(b['x'], t['x'] - 4, delta=1)
                                self.assertAlmostEqual(b['y'], t['y'] - 4, delta=1)
                                self.assertAlmostEqual(b['width'], t['w'] + 8, delta=1)
                                self.assertTrue(r['y'] >= t['y'] + t['h'] or r['y'] + r['h'] <= t['y'], (key, r, t))
                                self.assertTrue(0 <= t['y'] and t['y'] + t['h'] <= viewport['height'], (key, t))
                                self.assertTrue(page.evaluate(hit, target), key)
                                before = page.evaluate('taps')
                                press(page.locator(target))
                                self.assertEqual(page.evaluate('taps'), before + 1)
                                opened([key])                     # a tap on the target leaves the card up
                                for loc in page.locator(f'#{key} .ui-coach-actions button, #{key} .ui-sheet-close').all():
                                    box = loc.bounding_box()
                                    self.assertTrue(box['width'] >= 44 and box['height'] >= 44, key)
                                self.assertTrue(page.evaluate(still))

                            # 1/3 opens on load: #save at the top, the card at the foot, the rest dimmed
                            lit('tour-1', '#save')
                            self.assertNotEqual(page.evaluate("getComputedStyle(document.querySelector('#tour-1').parentElement.querySelector('.ui-coach-ring')).boxShadow"), 'none')
                            self.assertEqual(page.get_attribute('#tour-1', 'data-ui-coach-side'), 'bottom')
                            expect(page.locator('#tour-1 [data-ui-pager-part="page"]')).to_have_text('1/3')
                            expect(go('tour-1')).to_have_text('次へ')
                            expect(page.locator('#tour-1 button[value="skip"]')).to_have_text('スキップ')
                            expect(page.locator('#spot').locator('xpath=..').locator('.ui-coach-spot')).to_be_visible()
                            expect(page.locator('#ghostmark').locator('xpath=..').locator('.ui-coach-spot')).to_be_hidden()
                            page.keyboard.press('Shift')                                          # a key that is not Esc closes nothing
                            opened(['tour-1'])
                            # 次へ: 2/3, #share at the very end of the page, so the card goes to the top
                            press(go('tour-1'))
                            lit('tour-2', '#share')
                            self.assertEqual(page.get_attribute('#tour-2', 'data-ui-coach-side'), 'top')
                            expect(page.locator('#tour-2 [data-ui-pager-part="page"]')).to_have_text('2/3')
                            # a dot asks for its step; the pager itself never moves
                            press(page.locator('#tour-2 [data-ui-pager-to="0"]'))
                            lit('tour-1', '#save')
                            expect(page.locator('#tour-2 [data-ui-pager-part="page"]')).to_have_text('2/3')
                            said('coachEvents.slice(-2)', [{'action': 'next', 'step': 1, 'steps': 3},
                                                                                       {'action': 'goto', 'step': 2, 'steps': 3, 'to': 1}])
                            press(go('tour-1'))
                            press(go('tour-2'))
                            # 3/3: the target is missing, so the card stands alone at the foot with no ring; OK and no skip
                            opened(['tour-3'])
                            expect(ring('tour-3')).to_be_hidden()
                            self.assertEqual(page.get_attribute('#tour-3', 'data-ui-coach-side'), 'bottom')
                            expect(go('tour-3')).to_have_text('OK')
                            expect(page.locator('#tour-3 button[value="skip"]')).to_have_count(0)
                            press(go('tour-3'))
                            opened([])
                            said('tourEvents', [{'action': 'done', 'step': 3, 'steps': 3}])
                            # 案内を見る starts it again; Esc, skip and ✖️ end it, and the focus goes back to the button
                            page.evaluate('scrollTo(0, 0)')
                            for end, how in (('escape', lambda: page.keyboard.press('Escape')),
                                             ('skip', lambda: press(page.locator('#tour-1 button[value="skip"]'))),
                                             ('close', lambda: press(page.locator('#tour-1 .ui-sheet-close')))):
                                page.evaluate('scrollTo(0, 0)')
                                page.locator('#replay').focus()
                                press(page.locator('#replay'))
                                opened(['tour-1'])
                                how()
                                opened([])
                                said('tourEvents.at(-1)', {'action': end, 'step': 1, 'steps': 3})
                                expect(page.locator('#replay')).to_be_focused()
                            # the hotspot: nothing blocks the page until 💡 is pressed; then a ringed card with no dim, and the tour it replaces ends
                            page.evaluate('scrollTo(0, 0)')
                            press(page.locator('#replay'))
                            spot = page.locator('#spot').locator('xpath=..').locator('.ui-coach-spot')
                            box = spot.bounding_box()
                            self.assertTrue(box['width'] >= 44 and box['height'] >= 44)
                            page.evaluate("scrollTo(0, document.getElementById('later').getBoundingClientRect().top + scrollY - 120)")   # 💡 near the top, clear of the card
                            press(spot)
                            said('tourEvents.at(-1)', {'action': 'replaced', 'step': 1, 'steps': 3})
                            self.assertEqual(page.evaluate("document.getElementById('spot').parentElement.dataset.uiCoachDim"), 'off')
                            self.assertEqual(page.evaluate("getComputedStyle(document.querySelector('#spot').parentElement.querySelector('.ui-coach-ring')).boxShadow"), 'none')
                            opened(['spot'])
                            self.assertTrue(page.evaluate(hit, '#later'))
                            expect(go('spot')).to_have_text('OK')
                            expect(page.locator('#spot .ui-pager')).to_have_count(0)               # one step: no n/m
                            page.evaluate("coach.openCoachmark(document.getElementById('spot').parentElement)")   # already open: still one
                            opened(['spot'])
                            # the ring follows a scroll and a resize at once
                            page.evaluate('scrollBy(0, 40)')
                            page.wait_for_function("() => Math.abs(document.querySelector('#spot').parentElement.querySelector('.ui-coach-ring').getBoundingClientRect().top + 4 - document.getElementById('later').getBoundingClientRect().top) < 1")
                            page.set_viewport_size({'width': viewport['width'] - 20, 'height': viewport['height']})
                            page.wait_for_function("() => Math.abs(document.querySelector('#spot').parentElement.querySelector('.ui-coach-ring').getBoundingClientRect().width - 8 - document.getElementById('later').getBoundingClientRect().width) < 1")
                            page.keyboard.press('Escape')
                            opened([])
                            expect(spot).to_be_focused()
                            said('coachEvents.at(-1)', {'action': 'escape', 'step': 1, 'steps': 1})
                            page.evaluate('coach.bindCoachmarks(); coach.bindTours(document)')    # bound once
                            opened([])
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # no script: nothing opens and no 💡 shows
                    page.goto(origin + '/bare.html')
                    self.assertEqual(page.evaluate(shown), [])
                    expect(page.locator('.ui-coach-spot').first).to_be_hidden()
                    expect(page.locator('.ui-coach-ring').first).to_be_hidden()
                    page.close()
                    context = browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
                    page = context.new_page()
                    page.goto(origin + '/single.html')
                    expect(page.locator('#hello')).to_be_visible()
                    expect(page.locator('#hello').locator('xpath=..').locator('.ui-coach-ring')).to_be_visible()
                    expect(page.locator('#hello .ui-coach-go')).to_have_text('OK')
                    expect(page.locator('#hello .ui-coach-go')).to_be_focused()
                    page.locator('#save').tap()                                                  # the target still takes a tap
                    page.locator('#hello .ui-coach-go').tap()
                    expect(page.locator('#hello')).to_be_hidden()
                    context.close()
                finally:
                    browser.close()


class CaptureOverlayBrowserTests(unittest.TestCase):
    """🎬 capture_overlay_document (#269) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): a sheet at the bottom on the phone and
    a box at the top right on the PC, ● LIVE in white on red, "Step n/m · m:ss.t", the detection state readable in every theme, a 2x2 grid of
    the supplied images, 🙈 Hide (a tap or a click, 44px), Alt+H and the ui-capture event (hide, show, toggle, remove, set); nothing moves."""

    PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 9"><rect width="16" height="9" fill="#246"/></svg>'

    FIELDS = ('<input id="f-input" aria-label="Input"><textarea id="f-area" aria-label="Area"></textarea><select id="f-select" aria-label="Pick">'
              '<option>a</option></select><div id="f-edit" contenteditable="true"><p><b id="f-edit-b" tabindex="-1">Edit</b></p></div>'
              '<div id="f-island" contenteditable="true"><span id="f-fixed" contenteditable="false" tabindex="-1">Fixed</span></div>'
              '<button type="button" id="f-button">Button</button><div id="f-host"></div>')

    def state(self, page):
        return page.evaluate("""() => { const box = document.querySelector('[data-ui-capture]'), q = s => box.querySelector(s);
            return {hidden: box.hidden, step: q('[data-ui-capture-step]').textContent, elapsed: q('[data-ui-capture-elapsed]').textContent,
                    detect: [q('[data-ui-capture-detect]').dataset.state, q('[data-ui-capture-detect]').textContent], live: q('[data-ui-capture-live]').hidden,
                    bar: [q('.ui-progress-bar').value, q('.ui-progress-bar').max, q('.ui-progress-bar').textContent, q('.ui-progress-text').textContent],
                    seed: q('[data-ui-seed]') && [q('[data-ui-seed]').value, q('[data-ui-seed-out]').textContent]} }""")

    def test_the_overlay_on_both_sizes(self):
        from pswlib.theme import CANDIDATE_THEMES
        images = [(self.PNG, "Phone"), ("shot.svg", "PC"), (self.PNG, "Theme A"), (self.PNG, "Theme B")]
        page_html = overlaylib.capture_overlay_document('<h1 id="under">Page under capture</h1>' + self.FIELDS + '<p>' + "Body text. " * 80 + "</p>", title="Capture",
                                                step=1, steps=4, elapsed_ms=1234, images=images)
        with serve_pages({"capture.html": page_html, "shot.svg": self.SVG}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, viewport, touch in (("mobile-390x844", {"width": 390, "height": 844}, True),
                                                  ("desktop-1440x900", {"width": 1440, "height": 900}, False)):
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.goto(origin + "/capture.html")
                            box, hide = page.locator("[data-ui-capture]"), page.locator("[data-ui-capture-hide]")
                            page.wait_for_function("document.querySelector('[data-ui-capture]').hasAttribute('data-ui-capture-bound')")
                            expect(box).to_be_visible()
                            self.assertEqual(self.state(page), {"hidden": False, "step": "1/4", "elapsed": "0:01.2", "detect": ["waiting", "⏳ 待機中"],
                                                                "live": False, "bar": [1, 4, "1 / 4", "1 / 4"], "seed": ["0", "–"]})
                            expect(page.locator(".ui-capture-status")).to_have_text("Step 1/4 · 0:01.2")
                            b = box.bounding_box()
                            if touch:                                                   # a sheet along the bottom, at most 60% of the screen
                                self.assertAlmostEqual(b["y"] + b["height"], viewport["height"], delta=1)
                                self.assertEqual((b["x"], b["width"]), (0, viewport["width"]))
                                self.assertLessEqual(b["height"], viewport["height"] * 0.6 + 1)
                            else:                                                       # a box at the top right
                                self.assertEqual((b["y"], b["x"] + b["width"], b["width"]), (12, viewport["width"] - 12, 380))
                            h = hide.bounding_box()
                            self.assertTrue(h["width"] >= 44 and h["height"] >= 44 and h["x"] + h["width"] <= b["x"] + b["width"] + 1)
                            cells = page.evaluate("""() => [...document.querySelectorAll('.ui-capture-cell')].map(f => { const r = f.getBoundingClientRect(),
                                img = f.querySelector('img'); return [Math.round(r.x), Math.round(r.y), r.width, img.complete && img.naturalWidth > 0,
                                f.querySelector('figcaption').textContent] })""")
                            self.assertEqual([c[4] for c in cells], ["Phone", "PC", "Theme A", "Theme B"])
                            self.assertTrue(all(c[3] for c in cells), cells)                                       # every image loaded
                            self.assertTrue(cells[0][1] == cells[1][1] < cells[2][1] == cells[3][1], cells)         # two rows
                            self.assertTrue(cells[0][0] == cells[2][0] < cells[1][0] == cells[3][0], cells)         # of two columns
                            self.assertTrue(all(b["x"] <= c[0] and c[0] + c[2] <= b["x"] + b["width"] + 1 for c in cells), cells)
                            colours = page.evaluate(f"""() => {{ const rgb = {RGB}, s = e => getComputedStyle(document.querySelector(e));
                                return {{live: [rgb(s('[data-ui-capture-live]').color), rgb(s('[data-ui-capture-live]').backgroundColor)],
                                        motion: [...document.querySelectorAll('[data-ui-capture] *, [data-ui-capture]')].filter(e => {{ const c = getComputedStyle(e);
                                          return c.animationName !== 'none' || c.transitionDuration.split(',').some(d => parseFloat(d) > 0) }}).length,
                                        animations: document.getAnimations().length}} }}""")
                            self.assertEqual(colours["live"], ["#ffffff", "#b71c1c"])
                            self.assertGreaterEqual(contrast_ratio(*colours["live"]), 4.5)
                            self.assertEqual((colours["motion"], colours["animations"]), (0, 0))                   # nothing moves
                            marks = {}
                            for theme in ("", *CANDIDATE_THEMES):
                                for state in ("waiting", "found", "missing"):
                                    pair = page.evaluate(f"""([theme, state]) => {{ const rgb = {RGB}; theme ? document.body.dataset.uiTheme = theme : delete document.body.dataset.uiTheme;
                                        const d = document.querySelector('[data-ui-capture-detect]'); d.dataset.state = state;
                                        return [rgb(getComputedStyle(d).color), rgb(getComputedStyle(document.querySelector('[data-ui-capture]')).backgroundColor),
                                                rgb(getComputedStyle(d).borderInlineStartColor), getComputedStyle(d).borderInlineStartWidth] }}""", [theme, state])
                                    self.assertGreaterEqual(contrast_ratio(*pair[:2]), 4.5, (theme, state, pair))
                                    marks[state] = pair[2:]
                                self.assertEqual(len({tuple(m) for m in marks.values()}), 3, (theme, marks))      # each state has its own mark
                                self.assertTrue(all(m[1] == "4px" for m in marks.values()), marks)
                            page.evaluate("delete document.body.dataset.uiTheme; document.querySelector('[data-ui-capture-detect]').dataset.state = 'waiting'")
                            page.evaluate("addEventListener('keydown', e => { if (e.code === 'KeyH') (window.prevented ||= []).push(e.defaultPrevented) })")
                            (hide.tap if touch else hide.click)()
                            expect(box).to_be_hidden()
                            page.keyboard.press("Alt+KeyH")
                            expect(box).to_be_visible()
                            page.keyboard.press("Alt+KeyH")
                            expect(box).to_be_hidden()
                            for keys in ("KeyH", "Control+Alt+KeyH", "Meta+Alt+KeyH", "Alt+KeyJ"):                  # only Alt+H (no Ctrl, no ⌘)
                                page.keyboard.press(keys)
                                expect(box).to_be_hidden()
                            page.keyboard.press("Alt+KeyH")
                            expect(box).to_be_visible()
                            self.assertEqual(page.evaluate("window.prevented"), [True, True, False, False, False, True])
                            # 🔤 Never while typing: Option+H types ˙ on a Mac, so in a field (an open shadow root too) Alt+H passes through untouched.
                            page.evaluate("""() => { const root = document.querySelector('#f-host').attachShadow({mode: 'open'});
                                root.innerHTML = '<input id="f-shadow" aria-label="Shadow">'; window.typed = [];
                                addEventListener('keydown', e => { if (e.code === 'KeyH') typed.push([e.defaultPrevented, e.repeat]) }) }""")
                            fields = ("#f-input", "#f-area", "#f-select", "#f-edit", "#f-edit-b", "#f-island")
                            for field in fields:
                                page.locator(field).focus()
                                page.keyboard.press("Alt+KeyH")
                                self.assertFalse(self.state(page)["hidden"], field)
                            page.locator("#f-host").evaluate("host => host.shadowRoot.querySelector('input').focus()")
                            page.keyboard.press("Alt+KeyH")
                            self.assertFalse(self.state(page)["hidden"], "shadow input")
                            for field, hidden in (("#f-fixed", True), ("#f-button", False)):      # not editable: Alt+H works there
                                page.locator(field).focus()
                                page.keyboard.press("Alt+KeyH")
                                self.assertEqual(self.state(page)["hidden"], hidden, field)
                            self.assertEqual(page.evaluate("window.typed"), [[False, False]] * 7 + [[True, False]] * 2)
                            page.evaluate("document.activeElement.blur(); window.typed = []")
                            page.keyboard.down("Alt")                                                  # held down: one toggle, the repeats ignored
                            for _ in range(4):
                                page.keyboard.down("KeyH")
                            page.keyboard.up("KeyH")
                            page.keyboard.up("Alt")
                            self.assertTrue(self.state(page)["hidden"])
                            self.assertEqual(page.evaluate("window.typed"), [[True, False]] + [[False, True]] * 3)
                            page.keyboard.press("Alt+KeyH")
                            self.assertFalse(self.state(page)["hidden"])
                            send = lambda detail: page.evaluate("d => document.querySelector('[data-ui-capture]').dispatchEvent(new CustomEvent('ui-capture', {detail: d}))", detail)
                            for action, hidden in (("hide", True), ("hide", True), ("show", False), ("show", False), ("toggle", True), ("toggle", False)):
                                send({"action": action})
                                self.assertEqual(self.state(page)["hidden"], hidden, action)
                            send({"step": 3, "elapsed": 65432, "detection": "found", "live": False, "seed": 5})
                            self.assertEqual(self.state(page), {"hidden": False, "step": "3/4", "elapsed": "1:05.4", "detect": ["found", "🎯 要素を検出"],
                                                                "live": True, "bar": [3, 4, "3 / 4", "3 / 4"], "seed": ["5", "5"]})
                            expect(page.locator("[data-ui-capture-live]")).to_be_hidden()
                            send({"steps": 10, "live": True, "detection": "missing"})
                            self.assertEqual(self.state(page), {"hidden": False, "step": "3/10", "elapsed": "1:05.4", "detect": ["missing", "⚠️ 未検出"],
                                                                "live": False, "bar": [3, 10, "3 / 10", "3 / 10"], "seed": ["5", "5"]})
                            expect(page.locator(".ui-capture-status")).to_have_text("Step 3/10 · 1:05.4")
                            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                            self.assertEqual(errors, [])
                            send({"action": "set"})
                            send({"step": 11})
                            page.wait_for_function("1", timeout=1000)
                            self.assertEqual(len(errors), 2, errors)
                            self.assertIn("unknown capture action: set", errors[0])
                            self.assertIn("a capture step is an integer", errors[1])
                            self.assertEqual(self.state(page)["step"], "3/10")
                            send({"action": "remove"})
                            self.assertEqual(page.locator("[data-ui-capture]").count(), 0)
                            page.keyboard.press("Alt+KeyH")
                            self.assertEqual(len(errors), 2, errors)
                            context.close()
                finally:
                    browser.close()

    def test_the_live_badge_has_no_tag_glyph_in_any_theme_and_tags_keep_theirs(self):
        """● LIVE is not a .ui-tag: no theme puts "#" (modern) or "[ ]" (terminal) around it, and it stays white on red; a .ui-tag on the same
        page keeps its glyphs exactly as before. On a phone (390x844) and a PC (1440x900)."""
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        page_html = overlaylib.capture_overlay_document('<p><span class="ui-tag" id="plain">tag</span> <span class="ui-tag ui-pass" id="pass">ok</span></p>')
        glyphs = f"""theme => {{ document.body.dataset.uiTheme = theme; const rgb = {RGB}, look = (e, p) => getComputedStyle(document.querySelector(e), p);
            return {{live: [look('[data-ui-capture-live]', '::before').content, look('[data-ui-capture-live]', '::after').content,
                           rgb(look('[data-ui-capture-live]').color), rgb(look('[data-ui-capture-live]').backgroundColor),
                           document.querySelector('[data-ui-capture-live]').textContent, look('[data-ui-capture-live]').display,
                           look('[data-ui-capture-live]').paddingLeft !== '0px', look('[data-ui-capture-live]').borderTopWidth,
                           rgb(look('[data-ui-capture-live]').borderTopColor)],
                     plain: [look('#plain', '::before').content, look('#plain', '::after').content],
                     pass: [look('#pass', '::before').content, look('#pass', '::after').content]}} }}"""
        want = {"modern": ['"#"', "none"], "terminal": ['"["', '"]"']}
        with serve_pages({"live.html": page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, viewport, touch in (("mobile-390x844", {"width": 390, "height": 844}, True),
                                                  ("desktop-1440x900", {"width": 1440, "height": 900}, False)):
                        with self.subTest(name):
                            page = browser.new_page(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page.goto(origin + "/live.html")
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                got = page.evaluate(glyphs, theme)
                                self.assertEqual(got["live"], ["none", "none", "#ffffff", "#b71c1c", "● LIVE", "block", True, "1px", "#b71c1c"], theme)
                                self.assertEqual(got["plain"], want.get(theme, ["none", "none"]), theme)   # a tag's glyphs as before
                                self.assertEqual(got["pass"], ["none", "none"], theme)                      # status tags never had them
                            box = page.locator("[data-ui-capture-live]").bounding_box()
                            self.assertGreater(box["width"], 0)
                            self.assertGreater(box["height"], 0)
                            page.close()
                finally:
                    browser.close()

    def test_bind_capture_gives_controls_that_check_before_they_write(self):
        overlay = overlaylib.capture_overlay_html(id="cap", step=1, steps=4, maximum=9)
        bare = overlaylib.capture_overlay_html(id="bare", seed=False)
        js = sourceslib.js_source("theme.js") + sourceslib.js_source("capture.js") + "window.captureApi = {bindCapture, bindSeed};"
        page_html = pagelib.render_document(trusted_html='<main class="ui-page"></main>' + overlay + bare + sharedlib.module_script(js), title="Capture",
                                       css=bundled_css() + sourceslib.css_source("busy.css") + sourceslib.css_source("capture.css"))
        with serve_pages({"api.html": page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={"width": 1440, "height": 900})
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(origin + "/api.html")
                    page.wait_for_function("window.captureApi")
                    got = page.evaluate("""() => { captureApi.bindSeed(); const [c, b] = captureApi.bindCapture(), again = captureApi.bindCapture(document);
                        const box = document.querySelector('#cap'), snap = () => [box.querySelector('[data-ui-capture-step]').textContent,
                          box.querySelector('[data-ui-capture-elapsed]').textContent, box.querySelector('[data-ui-capture-detect]').dataset.state,
                          box.querySelector('.ui-progress-bar').max, box.querySelector('[data-ui-seed]').value];
                        const refused = [{step: 5}, {steps: 0}, {step: 1.5}, {steps: 2, step: 3}, {step: 0, steps: 0}, {step: -1}, {steps: 4.5}, {detection: 'seen'}, {seed: 10}, {seed: -1}, {seed: 1.5},
                                         {elapsed: -1}, {elapsed: 2.5}, {step: 2, elapsed: -1}, {step: 2, seed: 99}, {step: 2, detection: 'x'}].map(s => {
                          try { c.set(s); return 'written' } catch (e) { return e.message } });
                        const before = snap(); let bareSeed; try { b.set({seed: 1}); bareSeed = 'written' } catch (e) { bareSeed = e.message }
                        c.set({step: 4}); const four = snap(); c.set({step: 0, elapsed: 0}); const zero = snap(); c.set({seed: 9}); const nine = snap();
                        c.hide(); const hidden = box.hidden; c.toggle(); const shown = !box.hidden; c.toggle(); c.show();
                        c.remove(); document.body.append(box); document.dispatchEvent(new KeyboardEvent('keydown', {code: 'KeyH', altKey: true}));
                        const bareHidden = document.querySelector('#bare').hidden;
                        return {count: [again.length], refused, before, bareSeed, four, zero, nine, flags: [hidden, shown, box.hidden, bareHidden]} }""")
                    step, seed = "a capture step is an integer from 0 to steps (steps >= 1)", "a seed is an integer on this overlay's dial"
                    clock = "elapsed time is a non-negative integer of milliseconds"
                    self.assertEqual(got, {"count": [0], "refused": [step, step, step, step, step, step, step, "unknown detection state: seen", seed, seed, seed, clock, clock,
                                                                     clock, seed, "unknown detection state: x"],
                                           "before": ["1/4", "0:00.0", "waiting", 4, "0"], "bareSeed": seed, "four": ["4/4", "0:00.0", "waiting", 4, "0"],
                                           "zero": ["0/4", "0:00.0", "waiting", 4, "0"], "nine": ["0/4", "0:00.0", "waiting", 4, "9"],
                                           "flags": [True, True, False, True]})
                    self.assertEqual(errors, [])
                    page.close()
                finally:
                    browser.close()


class ToastBrowserTests(unittest.TestCase):
    """🍞 toast_html (#269 07) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900), on Playwright's clock: a notice is read from the live
    line and shown with a ✖️ that a tap or a click, Enter and Escape take away; info stays its whole time (paused under the pointer, with the focus,
    on a hidden page), an error stays until closed, the ui-toast event shows one too, and the region never takes the page's clicks."""

    def test_notices_show_wait_and_close_without_hover_on_both_sizes(self):
        parts = componentslib.component_parts('toast')
        body = ('<main class="ui-page"><button class="ui-button" type="button" id="save">保存</button></main>' + parts['html']
                + sharedlib.module_script(parts['js'] + 'window.showToast=showToast;window.toastTimeout=toastTimeout;window.gone=[];'
                                   'document.addEventListener("ui-toast-close",e=>gone.push(e.detail.message));'
                                   'document.getElementById("save").addEventListener("click",()=>showToast("保存しました"));'))
        with serve_pages({'toast.html': pagelib.render_document(trusted_html=body, title='Toast', css=bundled_css())}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for name, viewport, touch in (('mobile-390x844', {'width': 390, 'height': 844}, True), ('desktop-1440x900', {'width': 1440, 'height': 900}, False)):
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.clock.install()
                            page.goto(origin + '/toast.html')
                            press = (lambda target: target.tap()) if touch else (lambda target: target.click())
                            toasts = page.locator('.ui-toast')
                            self.assertEqual(page.evaluate('[toastTimeout("保存しました"), toastTimeout("あ".repeat(100)), toastTimeout("あ".repeat(400)), toastTimeout("x", "error")]'),
                                             [6000, 8000, 20000, 0])                               # longer words, longer time; errors stay
                            press(page.locator('#save'))
                            expect(page.locator('.ui-toast-text')).to_have_text(['保存しました'])
                            expect(page.get_by_role('status')).to_have_text('保存しました')       # read from the live line
                            close = page.get_by_role('button', name='閉じる: 保存しました')
                            b, v = close.bounding_box(), toasts.first.bounding_box()
                            self.assertGreaterEqual(min(b['width'], b['height']), 44)              # a finger's target
                            self.assertTrue(8 <= v['x'] and v['x'] + v['width'] <= viewport['width'] - 8 and v['y'] + v['height'] <= viewport['height'])
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            if not touch:
                                page.mouse.move(5, 5)
                            page.clock.run_for(5900)
                            expect(toasts).to_have_count(1)                                        # not gone before its time
                            page.clock.run_for(200)
                            expect(toasts).to_have_count(0)
                            press(page.locator('#save'))
                            press(page.locator('#save'))
                            expect(toasts).to_have_count(2)
                            self.assertEqual(page.locator('[data-ui-toast-polite]').evaluate('e => e.children.length'), 1)   # a new node: read again
                            press(close.first)                                                     # no hover needed: a tap or a click
                            expect(toasts).to_have_count(1)
                            expect(close).to_be_focused() if not touch else None                   # the focus goes to the next notice
                            close.focus()
                            page.clock.run_for(30000)
                            expect(toasts).to_have_count(1)                                        # paused while it has the focus
                            page.keyboard.press('Enter')
                            expect(toasts).to_have_count(0)
                            page.evaluate('showToast("Esc で閉じる")')
                            page.get_by_role('button', name='閉じる: Esc で閉じる').focus()
                            page.keyboard.press('Escape')
                            expect(toasts).to_have_count(0)
                            if not touch:
                                page.evaluate('showToast("上に乗せる")')
                                toasts.first.hover()
                                page.clock.run_for(30000)
                                expect(toasts).to_have_count(1)                                    # paused under the pointer
                                page.mouse.move(5, 5)
                                page.clock.run_for(6100)
                                expect(toasts).to_have_count(0)
                            page.evaluate('showToast("隠れている間")')
                            page.clock.run_for(3000)
                            page.evaluate('''Object.defineProperty(document, "visibilityState", {value: "hidden", configurable: true});
                                             document.dispatchEvent(new Event("visibilitychange"))''')
                            page.clock.run_for(60000)
                            expect(toasts).to_have_count(1)                                        # the page was hidden: still there
                            page.evaluate('''Object.defineProperty(document, "visibilityState", {value: "visible", configurable: true});
                                             document.dispatchEvent(new Event("visibilitychange"))''')
                            page.clock.run_for(2900)
                            expect(toasts).to_have_count(1)                                        # the rest of its time, not a new start
                            page.clock.run_for(200)
                            expect(toasts).to_have_count(0)
                            page.evaluate('document.dispatchEvent(new CustomEvent("ui-toast", {detail: {message: "保存できません", tone: "error"}}))')
                            expect(page.get_by_role('alert')).to_have_text('保存できません')
                            expect(page.locator('.ui-toast-text')).to_have_text(['保存できません'])
                            self.assertEqual(toasts.first.locator('.ui-toast-text').evaluate('e => getComputedStyle(e, "::before").content'), '"⛔ "')
                            page.clock.run_for(120000)
                            expect(toasts).to_have_count(1)                                        # an error stays until closed
                            press(page.get_by_role('button', name='閉じる: 保存できません'))
                            expect(toasts).to_have_count(0)
                            page.evaluate('showToast("<b>x</b>", {timeout: 0})')
                            expect(toasts.locator('b')).to_have_count(0)                           # text, never markup
                            page.clock.run_for(120000)
                            expect(toasts).to_have_count(1)
                            page.get_by_role('button', name='閉じる: <b>x</b>').focus()
                            page.keyboard.press('Space')
                            expect(toasts).to_have_count(0)
                            self.assertEqual(page.evaluate('gone'), ['保存しました', '保存しました', '保存しました', 'Esc で閉じる', *([] if touch else ['上に乗せる']),
                                                                       '隠れている間', '保存できません', '<b>x</b>'])
                            self.assertEqual(page.evaluate('''() => { const out = [];
                                for (const options of [{tone: "warn"}, {timeout: -1}, {timeout: "5"}, {timeout: Infinity}]) { try { showToast("x", options) } catch (e) { out.push(e.name) } }
                                return out }'''), ['RangeError'] * 4)
                            page.evaluate('showToast("x", {timeout: 0})')
                            self.assertEqual(page.locator('[data-ui-toasts]').evaluate('e => getComputedStyle(e).pointerEvents'), 'none')
                            press(page.locator('#save'))                                           # the page's own button still takes a click
                            expect(toasts).to_have_count(2)
                            page.evaluate('document.querySelector("[data-ui-toasts]").remove()')
                            self.assertEqual(page.evaluate('() => { try { showToast("x") } catch (e) { return e.message } }'), 'the page has no toast_html region')
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()


class HighlightBrowserTests(unittest.TestCase):
    """highlight_html (#269 投稿3-12) in Chromium on a phone (390x844) and a PC (1440x900): the marker follows every theme with readable text
    (WCAG 4.5:1 against the marker), a phrase broken over two lines is marked on both, nothing moves and nothing spills out of the window."""

    def test_the_marker_is_readable_in_every_theme_and_wraps_at_both_sizes(self):
        from pswlib.components import component_document
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        text = 'Plain words, then a key phrase that is long enough to break over two lines on a narrow phone screen, and a deadline at the end.'
        page_html = component_document('highlight', text, ['a key phrase that is long enough to break over two lines on a narrow phone screen', 'words'],
                                       document_title='Highlight')
        warn = partslib.highlight_html('deadline', tone='warn')
        page_html = page_html.replace('</main>', f'<p>{warn}</p></main>', 1)
        with serve_pages({'highlight.html': page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport in ({'width': 390, 'height': 844}, {'width': 1440, 'height': 900}):
                        with self.subTest(viewport=viewport):
                            page = browser.new_page(viewport=viewport)
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/highlight.html')
                            marks = page.locator('mark.ui-highlight')
                            expect(marks).to_have_count(3)
                            self.assertEqual(page.evaluate("[...document.querySelectorAll('mark')].map(m => m.textContent)"),
                                             ['words', 'a key phrase that is long enough to break over two lines on a narrow phone screen', 'deadline'])
                            lines = marks.nth(1).evaluate('m => m.getClientRects().length')
                            if viewport['width'] == 390:
                                self.assertGreater(lines, 1)                                       # broken over lines on a phone ...
                                self.assertEqual(marks.nth(1).evaluate("m => getComputedStyle(m).boxDecorationBreak"), 'clone')   # ... and drawn on each
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            seen = set()
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                for i in (0, 2):
                                    fg, bg = marks.nth(i).evaluate(f"m => {{ const rgb = {RGB}, s = getComputedStyle(m); return [rgb(s.color), rgb(s.backgroundColor)] }}")
                                    page_bg = page.evaluate(f"(rgb => rgb(getComputedStyle(document.body).backgroundColor))({RGB})")
                                    self.assertNotEqual(bg, page_bg, (theme, i))                  # the marker shows ...
                                    self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, (theme, i, fg, bg))   # ... and the words stay readable
                                    seen.add((i, bg))
                            self.assertGreater(len({bg for i, bg in seen if i == 0}), 1)          # it follows the theme
                            self.assertNotEqual({bg for i, bg in seen if i == 0}, {bg for i, bg in seen if i == 2})   # warn is its own colour
                            self.assertEqual(errors, [])
                            page.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844}, forced_colors='active')
                    page.goto(origin + '/highlight.html')
                    self.assertEqual(page.locator('mark').first.evaluate(f"m => ({RGB})(getComputedStyle(m).backgroundColor)"),
                                     page.evaluate(f"({RGB})('Mark')"))
                finally:
                    browser.close()


class AnnotationBrowserTests(unittest.TestCase):
    """✍️ still annotations (#269 注釈) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the leader's line sits between the part
    and its note on each of the four sides, the circle rings the phrase on every line it breaks over, the brackets frame the four corners
    around their content, the arrow points its way; the strokes are aria-hidden and take no pointer, the button under each one still takes
    the tap or the click, the words stay readable in every theme, nothing moves and nothing spills out of the window."""

    STROKES = '.ui-leader-line, .ui-arrow-svg'

    @staticmethod
    def page_html():
        tap = lambda key, word: f'<button type="button" id="{key}" class="ui-button">{word}</button>'
        main = ('<main class="ui-page">'
                '<p id="para">' + partslib.highlight_html('ふつうの文のあとで、この大事な一言はスマートフォンの幅では二行に折れて続きます。そのあとも文。',
                                                    ['この大事な一言はスマートフォンの幅では二行に折れて続きます'], shape='circle') + '</p>'
                + ''.join(f'<p>{partslib.leader_html(tap(side, side), "ここで" + side, side=side, id="lead-" + side)}</p>' for side in partslib.ANNOTATION_SIDES)
                + '<p>' + partslib.leader_html(tap('wide', '少し長めのボタンの名前です'),
                                         'メモは次の行に回り、はみ出しません。', id='lead-wide') + '</p>'
                + partslib.brackets_html(tap('framed', '囲まれたボタン'), label='大事なところ', block=True, id='frame')
                + '<p>' + partslib.brackets_html('<b>かぎ</b>', id='inline-frame') + '</p>'
                + ''.join(f'<p>{partslib.arrow_html(d, label="ここを押す " + d, id="arrow-" + d)}{tap("by-" + d, d)}</p>' for d in partslib.ARROW_DIRECTIONS)
                + '<p>' + partslib.arrow_html(id='plain-arrow') + '</p></main>')
        js = sharedlib.module_script('window.taps=[];document.addEventListener("click",e=>{if(e.target.closest("button"))taps.push(e.target.closest("button").id)});')
        return pagelib.render_document(trusted_html=main + js, title='Annotations', css=bundled_css() + sourceslib.css_source('highlight.css') + sourceslib.css_source('annotate.css'))

    def test_the_strokes_stand_where_they_point_take_no_tap_and_never_move(self):
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        box = 'e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom] }'
        boxes = f"id => ['.ui-leader-part', '.ui-leader-line', '.ui-leader-note'].map(s => ({box})(document.getElementById(id).querySelector(s)))"
        with serve_pages({'notes.html': self.page_html()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/notes.html')
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            width = page.evaluate('document.documentElement.clientWidth')
                            # nothing spills out, nothing moves, nothing is laid over the page
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            self.assertEqual(page.evaluate("[...document.querySelectorAll('.ui-leader, .ui-leader *, .ui-brackets, .ui-arrow, .ui-arrow *, mark')]"
                                                           ".flatMap(e => { const s = getComputedStyle(e); return [s.transitionDuration, s.animationName, s.position] })"
                                                           ".filter(v => !['0s', 'none', 'static'].includes(v))"), [])
                            # the leader: part → line → note on each side, the line touching both, its stroke 2px
                            (part, line, note) = page.evaluate(boxes, 'lead-right')
                            self.assertAlmostEqual(line[0], part[2], delta=0.5)
                            self.assertAlmostEqual(note[0], line[2], delta=0.5)
                            self.assertEqual((round(line[2] - line[0], 3), round(line[3] - line[1], 3)), (24, 2))
                            self.assertAlmostEqual((line[1] + line[3]) / 2, (part[1] + part[3]) / 2, delta=1)
                            (part, line, note) = page.evaluate(boxes, 'lead-left')
                            self.assertAlmostEqual(line[2], part[0], delta=0.5)
                            self.assertAlmostEqual(note[2], line[0], delta=0.5)
                            self.assertGreaterEqual(note[0], 0)
                            (part, line, note) = page.evaluate(boxes, 'lead-below')
                            self.assertAlmostEqual(line[1], part[3], delta=0.5)
                            self.assertAlmostEqual(note[1], line[3], delta=0.5)
                            self.assertEqual((round(line[2] - line[0], 3), round(line[3] - line[1], 3)), (2, 16))
                            (part, line, note) = page.evaluate(boxes, 'lead-above')
                            self.assertAlmostEqual(line[3], part[1], delta=0.5)
                            self.assertAlmostEqual(note[3], line[1], delta=0.5)
                            (part, line, note) = page.evaluate(boxes, 'lead-wide')
                            self.assertLessEqual(max(part[2], line[2], note[2]), width)
                            if touch:
                                self.assertGreaterEqual(note[1], part[3] - 0.5)                    # no room beside: the note took the next line
                            else:
                                self.assertAlmostEqual(note[0], line[2], delta=0.5)                 # room beside: on the same line
                            # the circle: a 2px oval line on every line the phrase breaks over, no fill
                            circle = page.locator('mark[data-ui-shape=circle]')
                            self.assertEqual(circle.evaluate("m => { const s = getComputedStyle(m); return [s.borderTopWidth, s.borderTopStyle, s.borderTopLeftRadius,"
                                                             " s.backgroundColor, s.boxDecorationBreak] }"), ['2px', 'solid', '50%', 'rgba(0, 0, 0, 0)', 'clone'])
                            lines = circle.evaluate('m => m.getClientRects().length')
                            self.assertGreater(lines, 1) if touch else self.assertEqual(lines, 1)
                            # the brackets: eight strokes at the corners, the content inside the padding
                            frame = page.evaluate(f"(b => [b(document.getElementById('frame')), b(document.getElementById('framed')),"
                                                  f" getComputedStyle(document.getElementById('frame')).backgroundImage.split('linear-gradient').length - 1,"
                                                  f" getComputedStyle(document.getElementById('frame')).backgroundPosition])({box})")
                            (outer, inner, strokes, where) = frame
                            self.assertEqual(strokes, 8)
                            self.assertEqual(where, ', '.join(['0% 0%'] * 2 + ['100% 0%'] * 2 + ['0% 100%'] * 2 + ['100% 100%'] * 2))
                            self.assertEqual([round(inner[0] - outer[0], 3), round(inner[1] - outer[1], 3), round(outer[2] - inner[2], 3) >= 10,
                                              round(outer[3] - inner[3], 3)], [10, 6, True, 6])
                            self.assertEqual(page.evaluate("document.getElementById('inline-frame').getBoundingClientRect().width <"
                                                           " document.getElementById('frame').getBoundingClientRect().width"), True)
                            # the arrows: each way turned, 1.5em square, its label beside it
                            turns = page.evaluate("[...document.querySelectorAll('.ui-arrow')].map(a => [a.dataset.uiArrow,"
                                                  " a.querySelector('g').getAttribute('transform'), a.querySelector('svg').getBoundingClientRect().width,"
                                                  " parseFloat(getComputedStyle(a).fontSize) * 1.5])")
                            self.assertEqual([t[:2] for t in turns], [['right', 'rotate(0 12 12)'], ['down', 'rotate(90 12 12)'], ['left', 'rotate(180 12 12)'],
                                                                      ['up', 'rotate(270 12 12)'], ['right', 'rotate(0 12 12)']])
                            self.assertEqual([t[2] for t in turns], [t[3] for t in turns])
                            # the strokes take no pointer: a point on one finds the box it is drawn in, and every button under a part takes the press
                            self.assertEqual(page.evaluate(f"[...document.querySelectorAll('{self.STROKES}')].map(s => {{ const r = s.getBoundingClientRect();"
                                                           " s.scrollIntoView({block: 'center'}); const q = s.getBoundingClientRect();"
                                                           " const hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);"
                                                           " return hit === s || s.contains(hit) }).filter(Boolean).length"), 0)
                            keys = [*partslib.ANNOTATION_SIDES, 'wide', 'framed', *('by-' + d for d in partslib.ARROW_DIRECTIONS)]
                            for key in keys:
                                press(page.locator('#' + key))
                            self.assertEqual(page.evaluate('taps'), keys)
                            # the words are read, the strokes are not
                            self.assertEqual(page.evaluate("[...document.querySelectorAll('[aria-hidden=true]')].map(e => e.getAttribute('class'))"),
                                             ['ui-leader-line'] * 5 + ['ui-arrow-svg'] * 4 + ['ui-arrow', 'ui-arrow-svg'])
                            self.assertEqual(page.get_by_role('note').all_inner_texts(), [f'ここで{side}' for side in partslib.ANNOTATION_SIDES]
                                             + ['メモは次の行に回り、はみ出しません。'])
                            expect(page.get_by_role('group', name='大事なところ')).to_have_count(1)
                            self.assertEqual(page.evaluate("[...document.querySelectorAll('.ui-arrow-label, .ui-leader-note')].filter(e => e.closest('[aria-hidden]')).length"), 0)
                            # every theme: the note is readable on its panel, the strokes are the theme's accent
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                fg, bg, stroke, accent = page.evaluate(
                                    f"(rgb => {{ const n = getComputedStyle(document.querySelector('.ui-leader-note')), b = getComputedStyle(document.body);"
                                    " return [rgb(n.color), rgb(n.backgroundColor), rgb(getComputedStyle(document.querySelector('.ui-leader-line')).borderTopColor),"
                                    f" rgb(b.getPropertyValue('--ui-accent'))] }})({RGB})")
                                self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, (theme, fg, bg))
                                self.assertEqual(stroke, accent, theme)
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844}, forced_colors='active')
                    page.goto(origin + '/notes.html')
                    forced = page.evaluate(f"(rgb => [rgb(getComputedStyle(document.querySelector('.ui-leader-line')).borderTopColor),"
                                           " getComputedStyle(document.getElementById('frame')).forcedColorAdjust,"
                                           " getComputedStyle(document.getElementById('frame')).backgroundImage.split('linear-gradient').length - 1,"
                                           f" rgb('CanvasText')])({RGB})")
                    self.assertEqual(forced, [forced[3], 'none', 8, forced[3]])                   # the strokes keep showing, in the system's text colour
                finally:
                    browser.close()


@cache
def _browser_propositions():
    """Share the two verified modules between browser contracts, never the observed facts."""
    from scripts import ci_checks
    from scripts.pswb_support import cli_args

    identity = cli_args.load_vendored("pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
    wanted = {("PythDRagoras", "pythlib/conditions.py"), ("OnTautoLogy", "ontautology.py")}
    pins = tuple(row for row in ci_checks.RENDER_MARKET_FIXTURE_PINS if (row[0], row[2]) in wanted)
    if len(pins) != len(wanted) or {(row[0], row[2]) for row in pins} != wanted:
        raise ValueError("expected one pinned source per proposition provider")
    with tempfile.TemporaryDirectory(prefix="pswb-browser-conditions-") as directory:
        sources = Path(directory)
        ci_checks.stage_render_sources(sources, identity, pins=pins)
        conditions = cli_args.load_vendored("pswb_browser_conditions", sources / "PythDRagoras/pythlib/conditions.py")
        logic = cli_args.load_vendored("pswb_browser_logic", sources / "OnTautoLogy/ontautology.py")
    return conditions, logic


class ChatBrowserTests(unittest.TestCase):
    """💬 chat_html() + chat.js in Chromium on a phone: Enter sends (Shift+Enter and an IME's Enter do not), chips send, the page's responder
    answers (streamed, then HTML; an error becomes ⚠️), and 😀＋ reactions toggle like Python's chat_react with a ui-chat-react event for each
    change. ``PSWB_GIFS`` keeps component-chat.gif."""

    def test_send_conditions_match_shared_propositions(self):
        """PythDRagoras names the observations; OnTautoLogy judges the rule; the browser sends or preserves the draft."""
        from itertools import product

        conditions, logic = _browser_propositions()
        declared = {
            "nonempty": {"col": "trimmed_length", "op": ">", "value": 0},
            "enabled": {"col": "disabled", "op": "==", "value": False},
            "idle": {"col": "busy", "op": "==", "value": False},
        }
        judge = logic.prepare_fact_evaluator(["AND", "nonempty", "enabled", "idle"])
        for busy in ({}, {"busy": None}):
            facts = conditions.compare_conditions({"trimmed_length": 1, "disabled": False, **busy}, declared)
            self.assertIsNone(facts["idle"])
            self.assertEqual(judge(facts), {"verdict": "unknown", "missing": ["idle"]})
            self.assertFalse(judge(facts)["verdict"] == "holds")

        pages = {f"{theme}.html": componentslib.component_document("chat", theme=theme) for theme in ("modern", "github-like")}
        with serve_pages(pages) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width, theme in product((320, 1280), ("modern", "github-like")):
                        page = browser.new_page(viewport={"width": width, "height": 800})
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto(origin + f"/{theme}.html")
                        page.evaluate("""() => {
                          window.calls = []; window.accepted = [];
                          window.chat = pswbChat.bindChat(document, {respond: text => { calls.push(text); return 'answered'; }})[0];
                          document.addEventListener('ui-chat-say', event => accepted.push(event.detail.text));
                        }""")
                        box, send = page.locator('[data-chat-input]'), page.locator('[data-chat-send]')
                        for text, disabled, busy, mode in product((" \n", "hello"), (False, True), (False, True), ("click", "enter", "say")):
                            with self.subTest(width=width, theme=theme, text=text, disabled=disabled, busy=busy, mode=mode):
                                facts = page.evaluate("""({text, disabled, busy}) => {
                                  document.querySelector('[data-chat-log]').replaceChildren(); calls.length = accepted.length = 0;
                                  const input = document.querySelector('[data-chat-input]'), send = document.querySelector('[data-chat-send]');
                                  input.value = text; send.disabled = disabled; chat.busy = busy;
                                  return {trimmed_length: input.value.trim().length, disabled: send.disabled, busy: chat.busy};
                                }""", {"text": text, "disabled": disabled, "busy": busy})
                                verdict = judge(conditions.compare_conditions(facts, declared))
                                self.assertNotEqual(verdict["verdict"], "unknown")
                                allowed = verdict["verdict"] == "holds"
                                if mode == "click":
                                    send.scroll_into_view_if_needed()
                                    rect = send.bounding_box()
                                    page.mouse.click(rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2)
                                elif mode == "enter":
                                    box.press("Enter")
                                else:
                                    page.evaluate("text => chat.say(text)", text)
                                if allowed:
                                    expect(page.locator('.ui-chat-bot .ui-chat-body')).to_have_text('answered')
                                self.assertEqual(page.evaluate('calls'), [text] if allowed else [])
                                self.assertEqual(page.evaluate('accepted'), [text] if allowed else [])
                                expect(page.locator('.ui-chat-you')).to_have_count(int(allowed))
                                expect(box).to_have_value("" if allowed and mode != "say" else text)
                        self.assertEqual(errors, [])
                        page.close()
                finally:
                    browser.close()

    def test_send_answer_stream_and_react_on_a_phone(self):
        from pswlib.components import component_document
        from pswlib.chat import chat_react   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
        page_html = component_document('chat', chips=('/help', ('🎨 ascii', '/ascii HI')), placeholder='💬 /help', ready=False,
                                       status='⏳ bot', document_title='💬 chat')
        with serve_pages({'chat.html': page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/chat.html')
                    cam = gif_recorder.GifCamera(page)
                    send, box = page.locator('[data-chat-send]'), page.locator('[data-chat-input]')
                    expect(send).to_be_disabled()
                    expect(send).to_have_text('⏳')
                    cam.hold(400)
                    # the page connects its bot: echo as HTML, /stream writes through reply first, /boom throws
                    page.evaluate("""() => {
                      window.reacted = [];
                      document.addEventListener('ui-chat-react', e => window.reacted.push([e.detail.id, e.detail.emoji, e.detail.who, e.detail.on]));
                      const [chat] = pswbChat.bindChat(document, {respond: async (text, reply) => {
                        if (text === '/boom') throw new Error('boom');
                        if (text === '/hold') { reply.text('…'); await new Promise(r => { window.release = r; }); return '<b>released</b>'; }
                        if (text === '/stream') { reply.text('…1'); await new Promise(r => setTimeout(r, 50)); reply.text('…12'); return '<b>done</b>'; }
                        return '<b>' + text.replace(/[<&]/g, '') + '</b>';
                      }});
                      chat.status('✅ bot'); chat.ready();
                    }""")
                    self.assertEqual(page.evaluate('pswbChat.bindChat(document).length'), 1)    # bound once, the same controller back
                    expect(send).to_have_text('📤')
                    self.assertEqual(send.get_attribute('aria-label'), 'send')
                    send_box, input_box = send.bounding_box(), box.bounding_box()
                    self.assertLess(send_box['height'], input_box['height'])
                    self.assertAlmostEqual(send_box['y'] + send_box['height'], input_box['y'] + input_box['height'], delta=1)
                    box.fill('hello')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-you .ui-chat-body')).to_have_text(['hello'])
                    expect(page.locator('.ui-chat-bot .ui-chat-body b')).to_have_text(['hello'])
                    expect(send).to_be_enabled()
                    cam.hold(400)
                    box.fill('one')
                    box.press('Shift+Enter')
                    box.press_sequentially('two')
                    expect(box).to_have_value('one\ntwo')
                    page.evaluate("""() => { const b = document.querySelector('[data-chat-input]');
                      b.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', isComposing: true, bubbles: true, cancelable: true})); }""")
                    expect(page.locator('.ui-chat-you')).to_have_count(1)                     # composing: not sent
                    box.press('Enter')
                    expect(page.locator('.ui-chat-you .ui-chat-body').last).to_have_text('one\ntwo')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last.locator('b')).to_have_text('one\ntwo')
                    expect(send).to_be_enabled()
                    page.locator('[data-chat-say="/ascii HI"]').click()
                    expect(page.locator('.ui-chat-you .ui-chat-body').last).to_have_text('/ascii HI')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last.locator('b')).to_have_text('/ascii HI')
                    expect(send).to_be_enabled()                  # one answer at a time: a message sent while busy stays in the box
                    box.fill('/stream')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last.locator('b')).to_have_text('done')
                    expect(send).to_be_enabled()
                    box.fill('/boom')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last).to_have_text('⚠️ boom')
                    # while an answer is still coming, Enter keeps the next message in the box; it goes once the answer is in
                    expect(send).to_be_enabled()
                    box.fill('/hold')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last).to_have_text('…')
                    sent = page.locator('.ui-chat-you').count()
                    box.fill('queued')
                    box.press('Enter')
                    expect(box).to_have_value('queued')
                    expect(send).to_be_disabled()
                    self.assertEqual(page.locator('.ui-chat-you').count(), sent)
                    page.evaluate('window.release()')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last.locator('b')).to_have_text('released')
                    expect(send).to_be_enabled()
                    box.press('Enter')
                    expect(page.locator('.ui-chat-you .ui-chat-body').last).to_have_text('queued')
                    expect(page.locator('.ui-chat-bot .ui-chat-body').last.locator('b')).to_have_text('queued')
                    cam.hold(400)
                    # 😀＋ on the first answer: 👍 then 🎉, 👍 again takes it back; a relay's 👍 from someone else counts too
                    first = page.locator('.ui-chat-bot').first
                    first.locator('[data-chat-react]').click()
                    expect(first.locator('[data-chat-pick]')).to_have_text(['👍', '❤️', '😂', '🎉', '🤔', '👀'])
                    # the picker is a native popover: Esc closes it with no script of ours, and 😀＋ opens it again
                    page.keyboard.press('Escape')
                    expect(first.locator('[data-chat-picker]')).to_be_hidden()
                    first.locator('[data-chat-react]').click()
                    expect(first.locator('[data-chat-picker]')).to_be_visible()
                    cam.hold(300)
                    first.locator('[data-chat-pick="👍"]').click()
                    expect(first.locator('[data-chat-picker]')).to_be_hidden()
                    first.locator('[data-chat-react]').click()
                    first.locator('[data-chat-pick="🎉"]').click()
                    expect(first.locator('[data-chat-reaction]')).to_have_text(['👍 1', '🎉 1'])
                    expect(first.locator('[data-chat-reaction="👍"]')).to_have_attribute('aria-pressed', 'true')
                    cam.hold(400)
                    page.evaluate("() => { const node = document.querySelector('.ui-chat-bot'); document.querySelector('[data-ui-chat]').pswbChat.react(node, '👍', 'alice'); }")
                    expect(first.locator('[data-chat-reaction="👍"]')).to_have_text('👍 2')
                    first.locator('[data-chat-reaction="👍"]').click()
                    expect(first.locator('[data-chat-reaction]')).to_have_text(['👍 1', '🎉 1'])
                    expect(first.locator('[data-chat-reaction="👍"]')).to_have_attribute('aria-pressed', 'false')
                    cam.hold(500)
                    bot_id = first.get_attribute('data-chat-id')
                    self.assertEqual(page.evaluate('window.reacted'), [[bot_id, '👍', 'me', True], [bot_id, '🎉', 'me', True],
                                                                      [bot_id, '👍', 'alice', True], [bot_id, '👍', 'me', False]])
                    state = chat_react(chat_react(chat_react(chat_react({}, '👍'), '🎉'), '👍', 'alice'), '👍')
                    self.assertEqual(page.evaluate("document.querySelector('.ui-chat-bot').chatReactions"), state)
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chat'])['component-chat'].write_bytes(gif)
                finally:
                    browser.close()


    def test_a_chat_that_python_answers_boots_its_room_when_a_hand_comes_near(self):
        """🐍 chat_html(python=...) in Chromium: nothing starts until a hand comes near (warm "hover"); then the shared room (a module
        worker) loads ``pyodide.mjs`` from the runtime, writes the sources, imports the module and runs setup (a {"url"} arrives
        absolute); ⏳ 🐍 with a gauge, then ✅ 🐍 with what setup said. Each message goes to ``reply`` with chat.context() as keyword
        arguments; chat.python calls any function. A worker that dies says ⚠️ 🐍, and the next ➤ starts a new one. A stand-in Pyodide
        (the same loadPyodide, FS, runPython, pyimport and callKwargs) answers here: the real one is the portfolio's test. ``PSWB_GIFS``
        keeps component-chat-python.gif."""
        from pswlib.components import component_document
        pyodide = r"""export async function loadPyodide({indexURL}) {
  const files = {};
  const bot = {configure: (url, n) => `${n} 🔎 ${url.split("/").pop()}`,
    reply: (text) => `<p>🐍 ${text.replace(/[<&]/g, "")}</p>`, files: () => JSON.stringify(Object.keys(files).sort()),
    die: () => { setTimeout(() => { throw new Error("💥 gone"); }); return new Promise(() => {}); }};   // an uncaught error: the worker is lost
  bot.reply.callKwargs = (text, kwargs) => `<p>🐍 ${text.replace(/[<&]/g, "")} @ ${kwargs.place}</p>`;
  return {FS: {mkdirTree() {}, writeFile(path, text) { files[path] = text; }},
          runPython: (code) => code.includes("sys.version") ? "3.fake" : undefined,
          pyimport: (name) => { if (name !== "bot" || !("/py/bot.py" in files) || !("/py/pkg/data.py" in files)) throw new Error("ModuleNotFoundError: " + name); return bot; }};
}
"""
        room = {'runtime': './pyodide/', 'sources': 'bot.json', 'module': 'bot', 'setup': ['configure', {'url': 'data/index.json'}, 2]}
        page_html = component_document('chat', chips=('/help',), placeholder='💬', status='💤 🐍', python=room, document_title='🐍 chat')
        header = componentslib.component_parts('chrome', {'tools': {'💬': {'label': 'チャット', 'label_en': 'Chat', 'slot': 'side',
                                                         'chat': {'status': '💤 🐍', 'python': {**room, 'warm': 'open'}}}}})
        header_html = pagelib.render_document(trusted_html=header['html'] + '<main class="ui-page"><h1>🐍</h1></main>', title='🐍 header',
                                         css=sourceslib.bundled_css() + header['css'])
        header_html = header_html.replace('</body>', f'<script type="module">{header["js"]}</script></body>')
        with serve_pages({'chat.html': page_html, 'header.html': header_html, 'pyodide/pyodide.mjs': pyodide,
                                      'bot.json': json.dumps({'bot.py': 'def reply(text): ...', 'pkg/data.py': ''})}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors, asked = [], []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('request', lambda request: asked.append(request.url.removeprefix(origin)))
                    page.goto(origin + '/chat.html')
                    cam = gif_recorder.GifCamera(page)
                    send, box, line = page.locator('[data-chat-send]'), page.locator('[data-chat-input]'), page.locator('[data-chat-status]')
                    expect(send).to_have_text('⏳')
                    page.wait_for_timeout(300)
                    self.assertNotIn('/pyodide/pyodide.mjs', asked)                              # 💤 no hand yet: nothing loads
                    expect(line).to_have_text('💤 🐍')
                    cam.hold(400)
                    page.locator('[data-chat-chips]').hover()                                   # ✋ near: the room starts
                    expect(line).to_have_text('✅ 🐍 3.fake · 2 🔎 index.json')
                    expect(send).to_have_text('📤')
                    self.assertTrue({'/pyodide/pyodide.mjs', '/bot.json'} <= set(asked))
                    self.assertEqual(json.loads(page.evaluate("pswbChat.bindChat(document)[0].python('files')")), ['/py/bot.py', '/py/pkg/data.py'])
                    cam.hold(400)
                    box.fill('hello')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body p')).to_have_text(['🐍 hello'])
                    page.evaluate("pswbChat.bindChat(document)[0].context = () => ({place: 'home'})")
                    box.fill('again')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body p').last).to_have_text('🐍 again @ home')   # chat.context(): keyword arguments
                    cam.hold(500)
                    page.evaluate("pswbChat.bindChat(document)[0].python('die').catch(() => {})")   # 💥 the worker goes
                    expect(line).to_contain_text('⚠️ 🐍')
                    expect(send).to_have_text('📤')                                              # ➤ starts it again
                    cam.hold(500)
                    box.fill('back')
                    box.press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body p').last).to_have_text('🐍 back @ home')
                    expect(line).to_have_text('✅ 🐍 3.fake · 2 🔎 index.json')
                    self.assertEqual(asked.count('/pyodide/pyodide.mjs'), 2)
                    cam.hold(600)
                    # 💬 the header's chat with warm "open": a hand near 💬 starts nothing; opening it does
                    page.goto(origin + '/header.html')
                    asked.clear()
                    page.locator('.ui-chrome [data-menu=chat] > summary').hover()
                    page.wait_for_timeout(300)
                    self.assertNotIn('/pyodide/pyodide.mjs', asked)
                    page.locator('.ui-chrome [data-menu=chat] > summary').click()
                    expect(page.locator('.ui-chrome [data-chat-status]')).to_have_text('✅ 🐍 3.fake · 2 🔎 index.json')
                    page.locator('.ui-chrome [data-chat-input]').fill('hi')
                    page.locator('.ui-chrome [data-chat-input]').press('Enter')
                    expect(page.locator('.ui-chrome .ui-chat-bot .ui-chat-body p')).to_have_text(['🐍 hi'])
                    expect(page.locator('.ui-chrome [data-menu=chat] > summary')).to_have_attribute('data-mark', '✅')
                    cam.hold(600)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chat-python'])['component-chat-python'].write_bytes(gif)
                finally:
                    browser.close()


class ChatKeepBrowserTests(unittest.TestCase):
    """💾 chat_html(keep=True) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): each message is kept under ui-chat:ID as
    {who, text, at} ({version: 1, messages}, as the journal keeps its entries) and comes back on a reload; ↓ JSON and ↓ Markdown download
    exactly what is kept (the Markdown is Python's chat_markdown); 🗑️ twice forgets it; a stored value that cannot be read, storage that
    refuses to write and storage that is not there at all are each said and never break the chat; a chat without keep stores nothing;
    nothing moves and nothing spills out of the window."""

    ISO = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z')

    @staticmethod
    def page_html():
        parts = componentslib.component_parts('chat', chat_id='talk', keep=True)
        answer = ("pswbChat.bindChat(document,{respond:(text,reply)=>text==='/html'?'<p><b>太字</b> の答え</p>':text==='/slow'?new Promise(done=>setTimeout(()=>done('<p>slow answer</p>'),900)):reply.text('echo '+text)});"
                  "window.saved=()=>localStorage.getItem('ui-chat:talk');")
        return pagelib.render_document(trusted_html='<main class="ui-page">' + parts['html'] + chatlib.chat_html(chat_id='plain') + '</main>'
                                  + sharedlib.module_script(parts['js'] + answer), title='Chat', css=bundled_css() + parts['css'])

    def open_chat(self, browser, origin, viewport, touch):
        context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch, accept_downloads=True)
        page = context.new_page()
        self.errors = []
        page.on('pageerror', lambda error: self.errors.append(str(error)))
        page.goto(origin + '/chat.html')
        page.wait_for_function("() => document.querySelector('#talk').dataset.chatBound !== undefined && window.saved")
        return context, page

    def test_a_forgotten_conversation_stays_forgotten_when_a_pending_answer_arrives(self):
        """🗑️ twice while an answer is still on its way: the answer is dropped, nothing is kept, a reload shows nothing, and the next message is the first"""
        with serve_pages({'chat.html': self.page_html()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context, page = self.open_chat(browser, origin, viewport, touch)
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            talk = page.locator('#talk')
                            bodies, send, forget = talk.locator('.ui-chat-body'), talk.locator('[data-chat-send]'), talk.locator('[data-chat-forget]')
                            talk.locator('[data-chat-input]').fill('最初')
                            press(send)
                            expect(bodies).to_have_text(['最初', 'echo 最初'])
                            talk.locator('[data-chat-input]').fill('/slow')
                            press(send)
                            expect(bodies).to_have_text(['最初', 'echo 最初', '/slow', '⏳'])
                            press(forget)
                            press(forget)
                            self.assertEqual((bodies.count(), page.evaluate('saved()')), (0, None))
                            expect(send).to_be_enabled()                                   # the slow answer has come, 0.9 s later
                            self.assertEqual((bodies.count(), page.evaluate('saved()'), talk.locator('[data-chat-status]').text_content()), (0, None, '🗑️ 削除'))
                            page.reload()
                            page.wait_for_function("() => document.querySelector('#talk').dataset.chatBound !== undefined")
                            self.assertEqual((bodies.count(), page.evaluate('saved()')), (0, None))
                            talk.locator('[data-chat-input]').fill('あと')
                            press(send)
                            expect(bodies).to_have_text(['あと', 'echo あと'])
                            self.assertEqual([m['text'] for m in json.loads(page.evaluate('saved()'))['messages']], ['あと', 'echo あと'])
                            self.assertEqual(self.errors, [])
                            context.close()
                finally:
                    browser.close()

    def test_a_message_cannot_become_markdown_structure(self):
        """↓ Markdown: an unclosed fence and a heading-like line in a message stay inside that message's fence; the file is chat_markdown's"""
        sent = ['```\n# 開いたまま', '### you · 2026-01-01T00:00:00.000Z\nにせの発言']
        with serve_pages({'chat.html': self.page_html()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context, page = self.open_chat(browser, origin, viewport, touch)
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            talk = page.locator('#talk')
                            for text in sent:
                                talk.locator('[data-chat-input]').fill(text)
                                press(talk.locator('[data-chat-send]'))
                                expect(talk.locator('.ui-chat-bot .ui-chat-body').last).to_have_text('echo ' + text)
                            messages = json.loads(page.evaluate('saved()'))['messages']
                            with page.expect_download() as caught:
                                press(talk.locator('[data-chat-export=md]'))
                            md = Path(caught.value.path()).read_text(encoding='utf-8')
                            self.assertEqual(md, chatlib.chat_markdown(messages, title='talk'))
                            headings, fence = [], 0                                        # what a Markdown reader sees outside the code fences
                            for line in md.split('\n'):
                                run = len(line) - len(line.lstrip('`'))
                                if fence:
                                    fence = 0 if run >= fence and not line.strip('`') else fence
                                elif run >= 3 and '`' not in line[run:]:
                                    fence = run
                                elif line.startswith('#'):
                                    headings.append(line)
                            self.assertEqual((headings, fence), (['# 💬 talk'] + [f"### {m['who']} · {m['at']}" for m in messages], 0))
                            self.assertEqual(len(headings), 5)
                            self.assertEqual(self.errors, [])
                            context.close()
                finally:
                    browser.close()

    def test_the_conversation_comes_back_downloads_and_survives_bad_storage(self):
        refuse = "Storage.prototype.setItem = function () { throw new DOMException('full', 'QuotaExceededError') };"
        absent = "Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('denied', 'SecurityError') }});"
        unread = "Storage.prototype.getItem = function () { throw new DOMException('denied', 'SecurityError') };" + refuse
        missing = "Object.defineProperty(window, 'localStorage', {get() { return null }});"
        with serve_pages({'chat.html': self.page_html()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch, accept_downloads=True)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            talk, plain = page.locator('#talk'), page.locator('#plain')
                            status, bodies = talk.locator('[data-chat-status]'), talk.locator('.ui-chat-body')

                            def open_page():
                                page.goto(origin + '/chat.html')
                                page.wait_for_function("() => document.querySelector('#talk').dataset.chatBound !== undefined && window.saved")

                            def say(text, box=None):
                                box = box or talk                               # the chat of the page open now
                                box.locator('[data-chat-input]').fill(text)
                                press(box.locator('[data-chat-send]'))

                            def kept():
                                return json.loads(page.evaluate('saved()'))

                            # nothing kept yet: an empty log, the downloads shown, no word on the status line
                            open_page()
                            expect(talk.locator('[data-chat-io]')).to_be_visible()
                            expect(plain.locator('[data-chat-io]')).to_have_count(0)
                            self.assertEqual((bodies.count(), status.text_content(), page.evaluate('saved()')), (0, '', None))
                            start = page.evaluate('Date.now()')
                            say('こんにちは')
                            expect(bodies).to_have_text(['こんにちは', 'echo こんにちは'])
                            say('/html')
                            expect(talk.locator('.ui-chat-bot .ui-chat-body b')).to_have_text('太字')
                            end = page.evaluate('Date.now()')
                            store = kept()
                            self.assertEqual(sorted(store), ['messages', 'version'])
                            self.assertEqual(store['version'], 1)
                            self.assertEqual([(m['who'], m['text']) for m in store['messages']],
                                             [('you', 'こんにちは'), ('bot', 'echo こんにちは'), ('you', '/html'), ('bot', '太字 の答え')])
                            ats = [m['at'] for m in store['messages']]
                            self.assertTrue(all(self.ISO.fullmatch(at) for at in ats), ats)
                            times = page.evaluate('ats => ats.map(a => Date.parse(a))', ats)
                            self.assertEqual(times, sorted(times))
                            self.assertTrue(start <= times[0] and times[-1] <= end, (start, times, end))
                            self.assertEqual(talk.locator('.ui-chat-msg').evaluate_all('ns => ns.map(n => n.dataset.chatAt)'), ats)
                            # a chat without keep keeps nothing
                            say('ひとりごと', plain)
                            expect(plain.locator('.ui-chat-body')).to_have_text(['ひとりごと', 'echo ひとりごと'])
                            self.assertEqual(page.evaluate('Object.keys(localStorage)'), ['ui-chat:talk'])
                            # a reload brings the conversation back as it was said (the answers as text), with its times
                            open_page()
                            expect(bodies).to_have_text(['こんにちは', 'echo こんにちは', '/html', '太字 の答え'])
                            self.assertEqual(talk.locator('.ui-chat-msg').evaluate_all('ns => ns.map(n => [n.dataset.chatWho, n.dataset.chatAt])'),
                                             [[m['who'], m['at']] for m in store['messages']])
                            self.assertEqual(talk.locator('.ui-chat-bot .ui-chat-body b').count(), 0)
                            self.assertEqual(plain.locator('.ui-chat-msg').count(), 0)
                            self.assertEqual(status.text_content(), '')
                            say('つづき')
                            expect(bodies.last).to_have_text('echo つづき')
                            store = kept()
                            self.assertEqual([m['text'] for m in store['messages']][-2:], ['つづき', 'echo つづき'])
                            # ↓ JSON and ↓ Markdown: what is kept, to the millisecond
                            with page.expect_download() as caught:
                                press(talk.locator('[data-chat-export=json]'))
                            got = caught.value
                            self.assertEqual(got.suggested_filename, 'talk.json')
                            data = json.loads(Path(got.path()).read_text(encoding='utf-8'))
                            self.assertEqual({k: data[k] for k in ('kind', 'id', 'version', 'messages')},
                                             {'kind': 'ui-chat', 'id': 'talk', 'version': 1, 'messages': store['messages']})
                            self.assertTrue(self.ISO.fullmatch(data['exported_at']))
                            self.assertEqual(status.text_content(), '↓ 6')
                            with page.expect_download() as caught:
                                press(talk.locator('[data-chat-export=md]'))
                            got = caught.value
                            self.assertEqual(got.suggested_filename, 'talk.md')
                            self.assertEqual(Path(got.path()).read_text(encoding='utf-8'), chatlib.chat_markdown(store['messages'], title='talk'))
                            page.wait_for_timeout(1100)                                         # downloadText lets the file's link go after 1 s
                            # 🗑️ asks once, then forgets: the log, the store and, after a reload, still nothing
                            forget = talk.locator('[data-chat-forget]')
                            press(forget)
                            expect(forget).to_have_text('🗑️?')
                            self.assertEqual(len(kept()['messages']), 6)
                            press(forget)
                            expect(forget).to_have_text('🗑️')
                            self.assertEqual((bodies.count(), page.evaluate('saved()'), status.text_content()), (0, None, '🗑️ 削除'))
                            open_page()
                            self.assertEqual((bodies.count(), status.text_content()), (0, ''))
                            # a stored value that cannot be read is said, shows nothing, and the next message writes over it
                            for bad in ('{bad', 'null', '[]', '{"version":2,"messages":[]}', '{"version":1,"messages":{}}', '{"version":1,"messages":[null]}',
                                        '{"version":1,"messages":[{"who":"you","text":1,"at":"2026-12-10T00:15:00.123Z"}]}',
                                        '{"version":1,"messages":[{"who":"x","text":"a","at":"2026-12-10T00:15:00.123Z"}]}',
                                        '{"version":1,"messages":[{"who":"you","text":"a","at":"2026-12-10 00:15"}]}'):
                                page.evaluate('v => localStorage.setItem("ui-chat:talk", v)', bad)
                                open_page()
                                self.assertEqual((bodies.count(), status.text_content()), (0, '⚠️ 保存した会話を読めない（次に話すと上書き）'), bad)
                                self.assertEqual(page.evaluate('saved()'), bad)
                            say('やり直し')
                            expect(bodies).to_have_text(['やり直し', 'echo やり直し'])
                            self.assertEqual([m['text'] for m in kept()['messages']], ['やり直し', 'echo やり直し'])
                            # no motion, no overflow, the row reachable
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            self.assertEqual(page.evaluate("[...document.querySelectorAll('[data-chat-io], [data-chat-io] button')]"
                                                           ".flatMap(e => { const s = getComputedStyle(e); return [s.transitionDuration, s.animationName] })"
                                                           ".filter(v => !['0s', 'none'].includes(v))"), [])
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(errors, [])
                            context.close()
                            # storage that refuses to write, and storage that is not there at all: said, and the chat goes on
                            for script, label in ((refuse, 'full'), (absent, 'absent'), (unread, 'unreadable'), (missing, 'missing')):
                                context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch, accept_downloads=True)
                                context.add_init_script(script)
                                page = context.new_page()
                                errors = []
                                page.on('pageerror', lambda error: errors.append(str(error)))
                                talk = page.locator('#talk')
                                status, bodies = talk.locator('[data-chat-status]'), talk.locator('.ui-chat-body')
                                page.goto(origin + '/chat.html')
                                page.wait_for_function("() => document.querySelector('#talk').dataset.chatBound !== undefined")
                                self.assertEqual(status.text_content(), '', label)
                                say('保存できる？')
                                expect(bodies).to_have_text(['保存できる？', 'echo 保存できる？'])
                                expect(status).to_have_text('⚠️ ブラウザに保存できない（↓ JSON で残す）')
                                with page.expect_download() as caught:
                                    press(talk.locator('[data-chat-export=json]'))
                                messages = json.loads(Path(caught.value.path()).read_text(encoding='utf-8'))['messages']
                                self.assertEqual([m['text'] for m in messages], ['保存できる？', 'echo 保存できる？'], label)
                                self.assertEqual(errors, [], label)
                                context.close()
                finally:
                    browser.close()



class ChromeChatKeepBrowserTests(unittest.TestCase):
    """💾 A chat among the header's emoji (a tool of kind ``chat``) with ``keep``: in the shared sheet (modal at the foot on a phone,
    a column beside the side bar from 960px), on a phone (mobile-390x844, touch) and a PC (desktop-1440x900). The conversation is kept
    under ui-chat:<chrome id>-chat and comes back on a reload, while the status line still says 💤 and ➤ is still off; ↓ JSON and
    ↓ Markdown download what is kept; 🗑️ twice forgets it; two pages with one chrome id and different chat ids keep their own conversations; nothing
    moves and nothing spills out of the window."""

    ISO = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z')

    @staticmethod
    def page_html(key='tools', chat_id=None):
        """one page with a chrome of that id; the chats' status starts 💤 🐍 and ➤ off (ready False), as where Python answers in the page"""
        answer = ("for (const box of document.querySelectorAll('[data-ui-chat]')) pswbChat.bindChat(document, {respond: (text, reply) =>"
                  " text === '/html' ? '<p><b>太字</b> の答え</p>' : reply.text('echo ' + text)});")
        built = pagelib.render_document(trusted_html='<main class="ui-page"><h1>🎞</h1></main>', title='💬', css=sourceslib.bundled_css())
        for key in (key,):
            chrome = {'id': key, 'tools': {'💬': {'label': 'チャット', 'label_en': 'Chat', 'slot': 'side', 'chat': {
                'ready': False, 'status': '💤 🐍 開くと Python（Pyodide）を読み込む', 'keep': True,
                **({'chat_id': chat_id} if chat_id is not None else {})}}}}
            built = pagelib.add_part(built, componentslib.component_parts('chrome', chrome), at='top', scope='.ui-chrome')
        return built.replace('</body>', sharedlib.module_script(answer) + '</body>', 1)    # after the chrome's modules

    def test_the_header_chat_keeps_its_conversation_downloads_and_forgets_it(self):
        chat_of = lambda key: '.ui-chrome[id="tools-chrome"] [data-menu=chat] .ui-chat[id="' + key + '-chat"]'
        is_open = lambda key: f"document.querySelector('{chat_of(key)}').closest('[data-menu=chat]').open"
        with serve_pages({'page.html': self.page_html(), 'other.html': self.page_html(chat_id='site-chat')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    sizes = (('mobile-390x844', {'width': 390, 'height': 844}, True),
                             ('desktop-1440x900', {'width': 1440, 'height': 900}, False))
                    for name, viewport, touch in sizes:
                        with self.subTest(name):
                            context = browser.new_context(viewport=viewport, has_touch=touch, is_mobile=touch, accept_downloads=True)
                            page = context.new_page()
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            press = (lambda locator: locator.tap()) if touch else (lambda locator: locator.click())
                            chat = page.locator(chat_of('tools'))
                            bodies, status, send = chat.locator('.ui-chat-body'), chat.locator('[data-chat-status]'), chat.locator('[data-chat-send]')

                            def open_page(name='page'):
                                page.goto(origin + f'/{name}.html')
                                page.wait_for_function("() => [...document.querySelectorAll('.ui-chat')].every(c => c.dataset.chatBound !== undefined)")

                            def open_chat(key='tools'):
                                if not page.evaluate(is_open(key)):
                                    press(page.locator('.ui-chrome[id="tools-chrome"] [data-menu=chat] > summary'))
                                page.wait_for_function(is_open(key))

                            def say(text):
                                chat.locator('[data-chat-input]').fill(text)
                                press(send)

                            stored = "Object.fromEntries(Object.entries(localStorage).filter(([k]) => k.startsWith('ui-chat:')))"
                            not_ready = lambda: (status.text_content(), send.is_disabled(), send.text_content())

                            # the key is ui-chat:<chrome id>-chat; 💤 and ➤ off before the page starts its answerer
                            open_page()
                            self.assertEqual(page.locator('.ui-chat').evaluate_all('ns => ns.map(n => n.id)'), ['tools-chat'])
                            open_chat()
                            self.assertEqual((bodies.count(), not_ready()), (0, ('💤 🐍 開くと Python（Pyodide）を読み込む', True, '⏳')))
                            page.evaluate("document.querySelector('#tools-chat [data-chat-send]').disabled = false")    # the page's answerer is in: ➤ on
                            say('こんにちは')
                            expect(bodies).to_have_text(['こんにちは', 'echo こんにちは'])
                            say('/html')
                            expect(chat.locator('.ui-chat-bot .ui-chat-body b')).to_have_text('太字')
                            saved = json.loads(page.evaluate(stored)['ui-chat:tools-chat'])
                            self.assertEqual(page.evaluate(f'Object.keys({stored})'), ['ui-chat:tools-chat'])
                            self.assertEqual([(m['who'], m['text']) for m in saved['messages']],
                                             [('you', 'こんにちは'), ('bot', 'echo こんにちは'), ('you', '/html'), ('bot', '太字 の答え')])
                            self.assertTrue(all(self.ISO.fullmatch(m['at']) for m in saved['messages']))
                            # a reload: the conversation is back before the answerer is (💤, ➤ off), in the sheet once it opens
                            open_page()
                            self.assertEqual(not_ready(), ('💤 🐍 開くと Python（Pyodide）を読み込む', True, '⏳'))
                            expect(bodies).to_have_text(['こんにちは', 'echo こんにちは', '/html', '太字 の答え'])
                            open_chat()
                            self.assertEqual(not_ready(), ('💤 🐍 開くと Python（Pyodide）を読み込む', True, '⏳'))
                            expect(bodies).to_have_text(['こんにちは', 'echo こんにちは', '/html', '太字 の答え'])
                            io = chat.locator('[data-chat-io]')
                            expect(io).to_be_visible()
                            with page.expect_download() as caught:
                                press(chat.locator('[data-chat-export=json]'))
                            got = caught.value
                            self.assertEqual(got.suggested_filename, 'tools-chat.json')
                            data = json.loads(Path(got.path()).read_text(encoding='utf-8'))
                            self.assertEqual({k: data[k] for k in ('kind', 'id', 'version', 'messages')},
                                             {'kind': 'ui-chat', 'id': 'tools-chat', 'version': 1, 'messages': saved['messages']})
                            with page.expect_download() as caught:
                                press(chat.locator('[data-chat-export=md]'))
                            got = caught.value
                            self.assertEqual(got.suggested_filename, 'tools-chat.md')
                            self.assertEqual(Path(got.path()).read_text(encoding='utf-8'), chatlib.chat_markdown(saved['messages'], title='tools-chat'))
                            # Same chrome, different chat id: the site preferences remain shared, not the conversation.
                            page.evaluate("localStorage.setItem('ui-chrome:tools-chrome', JSON.stringify({lang:'en',fav:[{href:'/saved/',label:'Saved'}]}))")
                            open_page('other')
                            expect(page.locator('[data-ui-chrome]')).to_have_attribute('id', 'tools-chrome')
                            expect(page.locator('[data-ui-chrome]')).to_have_attribute('lang', 'en')
                            expect(page.locator('#site-chat .ui-chat-body')).to_have_count(0)
                            open_chat('site')
                            other = page.locator(chat_of('site'))
                            page.evaluate("document.querySelector('#site-chat [data-chat-send]').disabled = false")
                            other.locator('[data-chat-input]').fill('べつのページ')
                            press(other.locator('[data-chat-send]'))
                            expect(other.locator('.ui-chat-body')).to_have_text(['べつのページ', 'echo べつのページ'])
                            self.assertEqual(sorted(page.evaluate(f'Object.keys({stored})')), ['ui-chat:site-chat', 'ui-chat:tools-chat'])
                            # 🗑️ twice forgets this page's conversation only
                            open_page()
                            open_chat()
                            forget = chat.locator('[data-chat-forget]')
                            press(forget)
                            expect(forget).to_have_text('🗑️?')
                            press(forget)
                            self.assertEqual(bodies.count(), 0)
                            self.assertEqual(sorted(page.evaluate(f'Object.keys({stored})')), ['ui-chat:site-chat'])
                            self.assertEqual(page.evaluate("JSON.parse(localStorage.getItem('ui-chrome:tools-chrome'))"),
                                             {'lang': 'en', 'fav': [{'href': '/saved/', 'label': 'Saved'}]})
                            open_page()
                            self.assertEqual(bodies.count(), 0)
                            open_page('other')
                            expect(page.locator(chat_of('site')).locator('.ui-chat-body')).to_have_text(['べつのページ', 'echo べつのページ'])
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()


class SiteChromeBrowserTests(unittest.TestCase):

    def test_screen_font_is_one_shared_choice_and_does_not_change_code_or_print(self):
        pages = {}
        body = '<main class="ui-page"><h1>表示の書体</h1><p id="sample">日本語 ABC</p><code id="fixed">abc</code></main>'
        for theme in ('terminal', 'github-like'):
            pages[f'{theme}-frame.html'] = pagelib.render_document(title='Frame', theme=theme, css=themelib.core_css(theme), trusted_html=body)
            hosted = ('<button id="show-frame">Frame</button><iframe title="Frame" id="font-frame" hidden src="./' + theme + '-frame.html"></iframe>'
                      '<script>document.querySelector("#show-frame").addEventListener("click",()=>{const f=document.querySelector("#font-frame");f.hidden=false;'
                      'document.dispatchEvent(new CustomEvent("ui-chrome-view",{detail:{name:"frame",root:f.contentDocument}}))})</script>')
            for name in ('one', 'two'):
                pages[f'{theme}-{name}.html'] = chromelib.add_site_chrome(
                    pagelib.render_document(title='Font', theme=theme, css=themelib.core_css(theme), trusted_html=body + hosted),
                    [{'label': 'Home', 'href': '/'}], site={'home': '/'}, svg_icons=True)
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    for theme in ('terminal', 'github-like'):
                        with self.subTest(width=width, theme=theme):
                            page = browser.new_page(viewport={'width':width,'height':900})
                            page.goto(f'{origin}/{theme}-one.html')
                            sample = page.locator('#sample')
                            fixed = page.locator('#fixed')
                            family = lambda node: node.evaluate('e=>getComputedStyle(e).fontFamily')
                            original, mono = family(sample), family(fixed)
                            self.assertIn('Meiryo', original)
                            menu = page.locator('[data-menu=settings]')
                            menu.locator('summary').first.click()
                            chooser = menu.locator('[data-ui-font-switch]')
                            expect(chooser).to_be_visible()
                            expect(chooser).to_have_value('')
                            preview = menu.locator('[data-ui-font-sample]')
                            expect(preview).to_be_visible()
                            expect(preview).to_have_text('あいう ABC 123')
                            expect(preview).to_have_attribute('lang', 'ja')
                            chooser.select_option('gothic')
                            self.assertIn('Noto Sans', family(sample))
                            self.assertEqual(family(fixed), mono)
                            chooser.select_option('mincho')
                            self.assertIn('Noto Serif', family(sample))
                            self.assertEqual(family(fixed), mono)
                            self.assertIn('Noto Serif', family(preview))
                            self.assertEqual(page.evaluate("localStorage.getItem('pswb-ui-font')"), 'mincho')
                            menu.locator('summary').first.click()
                            page.click('#show-frame')
                            frame = page.frame_locator('#font-frame')
                            expect(frame.locator('html')).to_have_attribute('data-ui-font', 'mincho')
                            self.assertIn('Noto Serif', family(frame.locator('#sample')))
                            menu.locator('summary').first.click()
                            chooser.select_option('gothic')
                            expect(frame.locator('html')).to_have_attribute('data-ui-font', 'gothic')
                            self.assertIn('Noto Sans', family(frame.locator('#sample')))
                            chooser.select_option('mincho')
                            page.evaluate("dispatchEvent(new Event('beforeprint'))")
                            self.assertEqual(family(sample), original)
                            page.evaluate("dispatchEvent(new Event('afterprint'))")
                            self.assertIn('Noto Serif', family(sample))
                            page.emulate_media(media='print')
                            expect(sample).to_have_css('font-family', original)
                            page.emulate_media(media='screen')
                            page.goto(f'{origin}/{theme}-two.html')
                            self.assertIn('Noto Serif', family(sample))
                            menu.locator('summary').first.click()
                            expect(chooser).to_have_value('mincho')
                            chooser.select_option('')
                            self.assertEqual(family(sample), original)
                            self.assertIsNone(page.evaluate("localStorage.getItem('pswb-ui-font')"))
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                            page.evaluate("localStorage.setItem('pswb-ui-font', 'url(https://invalid.test/font)')")
                            page.reload()
                            self.assertEqual(family(sample), original)
                            menu.locator('summary').first.click()
                            expect(chooser).to_have_value('')
                            page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('blocked','SecurityError')}})")
                            page.reload()
                            menu.locator('summary').first.click()
                            chooser.select_option('mincho')
                            self.assertIn('Noto Serif', family(sample)) # current screen still works despite storage refusal
                            page.reload()
                            self.assertEqual(family(sample), original)
                            page.close()
            finally:
                browser.close()

    def test_native_table_spacing_uses_shared_default_and_keeps_artifact_and_print(self):
        from scripts.pswb_support import cli_args
        from pswlib import render_market as market
        # CI stages the immutable Markdown source through the existing provider gate.
        # Do not accidentally test an ambient PyPI module or a sibling checkout.
        markdown = cli_args.load_vendored(
            "site_chrome_table_markdown",
            Path(os.environ["RENDER_MARKET_SOURCE_ROOT"]) / "markdown/markdown.py",
        )
        table = '<table>\n<thead>\n<tr>' + '<th>圧力</th>'*16 + '</tr>\n</thead>\n<tbody>\n<tr>' + '<td><span style="white-space:nowrap">101325 Pa</span></td>'*16 + '</tr>\n</tbody>\n</table>'
        native = market.scroll_markdown_tables(table)
        explicit = '<div id="fixed">' + market.scroll_markdown_tables(table).replace('<table>', '<table style="margin:3px 0" data-table-spacing="explicit">', 1) + '</div>'
        pages={}
        for theme in ('terminal','github-like'):
            css = themelib.core_css(theme)+markdown.default_stylesheet()+market.table_scroll_css()
            pages[f'{theme}-table-frame.html'] = pagelib.render_document(title='Frame',theme=theme,css=css,trusted_html=native)
            hosted = ('<button id="show-table-frame">Frame</button><iframe title="Table frame" id="table-frame" hidden src="./'+theme+'-table-frame.html"></iframe>'
                      '<script>document.querySelector("#show-table-frame").addEventListener("click",()=>{const f=document.querySelector("#table-frame");f.hidden=false;'
                      'document.dispatchEvent(new CustomEvent("ui-chrome-view",{detail:{name:"table-frame",root:f.contentDocument}}))})</script>')
            for name in ('one','two'):
                body = '<main class="ui-page"><div id="native">' + native + '</div>' + explicit + '</main>'+hosted
                pages[f'{theme}-{name}.html'] = chromelib.add_site_chrome(
                    pagelib.render_document(title='Table', theme=theme, css=css, trusted_html=body),
                    [{'label':'Home','href':'/'}],site={'home':'/','table_spacing':'narrow'},svg_icons=True)
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser=browser_engine(playwright).launch()
            try:
                for width in (320,1280):
                    for theme in ('terminal','github-like'):
                        with self.subTest(width=width,theme=theme):
                            page=browser.new_page(viewport={'width':width,'height':900})
                            page.goto(f'{origin}/{theme}-one.html')
                            table=page.locator('#native table')
                            cell=table.locator('td').first
                            fixed=page.locator('#fixed table')
                            margin=lambda e:float(e.evaluate('e=>parseFloat(getComputedStyle(e).marginBlockStart)'))
                            pad=lambda e:float(e.evaluate('e=>parseFloat(getComputedStyle(e).paddingInlineStart)'))
                            narrow=(margin(table),pad(cell)); fixed_margin=margin(fixed)
                            menu=page.locator('[data-menu=settings]')
                            menu.locator('summary').first.click()
                            control=menu.locator('[data-ui-table-spacing-switch]')
                            expect(control).to_have_value('narrow')
                            control.select_option('normal'); normal=(margin(table),pad(cell))
                            control.select_option('wide'); wide=(margin(table),pad(cell))
                            self.assertTrue(all(a<b<c for a,b,c in zip(narrow,normal,wide)),(narrow,normal,wide))
                            self.assertEqual(margin(fixed),fixed_margin)
                            self.assertEqual(table.locator('td').count(),16)
                            self.assertEqual(cell.inner_text(),'101325 Pa')
                            self.assertEqual(cell.locator('span').evaluate('e=>getComputedStyle(e).whiteSpace'),'nowrap')
                            region=page.locator('#native [data-ui-scroll=table]')
                            self.assertGreater(region.evaluate('e=>e.scrollWidth'), region.evaluate('e=>e.clientWidth'))
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width)
                            menu.locator('summary').first.click()
                            page.click('#show-table-frame')
                            frame=page.frame_locator('#table-frame')
                            expect(frame.locator('html')).to_have_attribute('data-ui-table-spacing','wide')
                            self.assertEqual((margin(frame.locator('table')),pad(frame.locator('td').first)),wide)
                            menu.locator('summary').first.click()
                            control.select_option('normal')
                            self.assertEqual((margin(frame.locator('table')),pad(frame.locator('td').first)),normal)
                            control.select_option('wide')
                            page.emulate_media(media='print'); self.assertEqual((margin(table),pad(cell)),normal)
                            page.emulate_media(media='screen')
                            page.goto(f'{origin}/{theme}-two.html')
                            self.assertEqual((margin(table),pad(cell)),wide)
                            page.evaluate("localStorage.setItem('pswb-table-spacing','invalid')")
                            page.reload();self.assertEqual((margin(table),pad(cell)),narrow)
                            page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('blocked','SecurityError')}})")
                            page.reload()
                            menu.locator('summary').first.click()
                            control.select_option('wide')
                            self.assertEqual((margin(table),pad(cell)),wide)
                            page.reload();self.assertEqual((margin(table),pad(cell)),narrow)
                            page.close()
                            static=browser.new_page(viewport={'width':width,'height':900},java_script_enabled=False)
                            static.goto(f'{origin}/{theme}-one.html')
                            self.assertEqual((margin(static.locator('#native table')),pad(static.locator('#native td').first)),narrow)
                            static.close()
            finally:
                browser.close()

    def test_site_favicon_keeps_home_navigation_at_two_widths_and_themes(self):
        pages = {'favicon.svg': '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" fill="#246"/></svg>'}
        for theme in ('modern', 'github-like'):
            for case, home, favicon in (
                ('link', '/', './favicon.svg'),
                ('menu', [{'label': 'Home', 'href': '/'}, {'label': 'Tools', 'href': '/tools/'}], './favicon.svg'),
                ('missing', '/', './missing.svg')):
                site = {'home': home, 'favicon': favicon}
                pages[f'{theme}-{case}.html'] = chromelib.add_site_chrome(
                    pagelib.render_document(title='Favicon', theme=theme, trusted_html='<h1>Favicon</h1>'),
                    [{'label': '🏠 Home', 'href': '/'}], site=site, svg_icons=True)
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    for theme in ('modern', 'github-like'):
                        for case in ('link', 'menu', 'missing'):
                            with self.subTest(width=width, theme=theme, case=case):
                                page = browser.new_page(viewport={'width': width, 'height': 900},
                                                        color_scheme='dark' if theme == 'modern' else 'light')
                                page.goto(f'{origin}/{theme}-{case}.html')
                                control = page.locator('[data-menu="home"]>summary' if case == 'menu' else 'a.ui-world-home')
                                expect(control).to_be_visible()
                                self.assertTrue(control.get_attribute('aria-label'))
                                icon = control.locator('img.ui-world-favicon')
                                if case == 'missing':
                                    expect(icon).to_have_count(0)
                                    expect(control).to_have_text('🏠')
                                else:
                                    expect(icon).to_be_visible()
                                    expect(icon).to_have_attribute('alt', '')
                                    self.assertEqual(icon.evaluate('e=>[e.naturalWidth,e.width,e.height]'), [32,24,24])
                                if case == 'menu':
                                    control.focus()
                                    control.press('Enter')
                                    expect(control.locator('..')).to_have_attribute('open', '')
                                else:
                                    expect(control).to_have_attribute('href', '/')
                                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                                page.close()
            finally:
                browser.close()

    def test_common_chrome_uses_local_svg_without_replacing_world_or_toy_glyphs(self):
        """Common navigation keeps its semantics; the supplied MIT pictures need no fetch or policy expansion."""
        main = '<main class="ui-page"><h1>Icon scope</h1><button id="world">🐉 World</button><button id="toy">🎲 Toy</button><div id="library">Library</div></main>'
        site = {'home': '/', 'tools': {
            '🔗': {'label': 'Links', 'links': [{'label': 'Original', 'href': '#library'}]},
            '📚': {'slot': 'side', 'label': 'Library', 'href': '#library'},
            '🎲': {'slot': 'side', 'label': 'Toy', 'href': '#toy'},
        }, 'door': [{'emoji': '🏠', 'label': 'Tools', 'href': '/'}, {'emoji': '🐉', 'label': 'World', 'href': '#world'}],
            'foot': [{'emoji': '🔗', 'label': 'Link', 'href': '#library'}]}
        pages = {theme + '.html': chromelib.add_site_chrome(pagelib.render_document(title='Icons', theme=theme, trusted_html=main),
                                                    [{'label': '🏠 Home', 'href': '/'}], site=site, svg_icons=True)
                 for theme in ('modern', 'github-like')}
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    for theme in ('modern', 'github-like'):
                        with self.subTest(width=width, theme=theme):
                            page = browser.new_page(viewport={'width': width, 'height': 900},
                                                    color_scheme='dark' if theme == 'modern' else 'light')
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/' + theme + '.html')
                            expect(page.locator('.ui-chrome[data-js]')).to_be_visible()
                            links = page.locator('[data-menu="links"]>summary')
                            expect(links).to_have_text('🔗')
                            expect(links).to_have_attribute('aria-label', 'Links')
                            links.focus()
                            links.press('Enter')
                            expect(links.locator('..')).to_have_attribute('open', '')
                            links.press('Enter')
                            expect(links.locator('..')).not_to_have_attribute('open', '')
                            expect(page.locator('.ui-world-side a[href="#library"]')).to_have_attribute('aria-label', 'Library')
                            expect(page.locator('#world')).to_have_text('🐉 World')
                            expect(page.locator('#toy')).to_have_text('🎲 Toy')
                            self.assertEqual(page.locator('#world svg,#toy svg').count(), 0)
                            expect(page.locator('.ui-door-foot select option').last).to_have_text('🐉 World')
                            self.assertEqual(page.locator('.ui-chrome [data-ui-chrome-icon="link"],.ui-door-foot [data-ui-chrome-icon="link"]').count(), 2)
                            shapes = page.evaluate("""() => [...document.querySelectorAll('[data-ui-chrome-icon]')]
                                .filter(e=>e.getBoundingClientRect().width>0).map(e=>{
                                    const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect(),s=getComputedStyle(e);
                                    return [r.width,r.height,s.stroke===s.color,r.x>=p.x-.5&&r.right<=p.right+.5&&r.y>=p.y-.5&&r.bottom<=p.bottom+.5];
                                })""")
                            self.assertGreaterEqual(len(shapes), 10)
                            self.assertTrue(all(row == [24, 24, True, True] for row in shapes), shapes)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                            self.assertEqual(errors, [])
                            page.close()
            finally:
                browser.close()

    """🧰 add_back_nav(chrome=True) on a guide page (what --page --repository writes): the board runs its clock, 🫧 follows the pointer,
    🔗 ⭐ ⚙️ 🏠 lead (🐙 in 🔗, 🏠 offers the top and what helps), 🗒️ lists the page's own sections, the foot keeps 📦 alone (🏠 🐙 are the header's), and nothing scrolls sideways on a phone. ``PSWB_GIFS`` keeps site-chrome.gif."""

    def test_ticker_leaves_clear_clock_boundary_in_both_themes_and_widths(self):
        """The moving ink must not approach the clock's border: preserve the fade and a 16px clear strip."""
        from PIL import Image
        import math
        words = ["テキスト・HTML・画像・PDFを端末で読み、行ごとに判定する。", "内容は判定サーバへ送らない。",
                 "Document tools", "📄 PDF studio", "📽 Image & slide studio"]
        pages = {theme + ".html": pagelib.add_part(
            pagelib.render_document(title="Fixture", theme=theme, trusted_html="<main><h1>Fixture</h1></main>", css=sourceslib.bundled_css()),
            componentslib.component_parts("chrome", {"board": {"title": "TOOLS", "items": [{"text": word} for word in words]}}),
            at="top", scope=".ui-chrome") for theme in ("terminal", "github-like")}
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 1280):
                    for theme in ("terminal", "github-like"):
                        with self.subTest(width=width, theme=theme):
                            page = browser.new_page(viewport={"width": width, "height": 800}, device_scale_factor=1)
                            page.goto(f"{origin}/{theme}.html")
                            board = page.locator(".ui-board")
                            expect(board.locator("[data-clock]")).to_have_text(re.compile(r"^\d\d:\d\d:\d\d$"))
                            expect(board.locator(".ui-board-item:not([aria-hidden])")).to_have_text(words)
                            expect(board.locator(".ui-board-item[aria-hidden]")).to_have_text(words)
                            track = board.locator(".ui-board-track")
                            self.assertIn("linear-gradient", track.evaluate("t=>getComputedStyle(t).maskImage"))
                            self.assertEqual(track.evaluate("t=>getComputedStyle(t).overflowX"), "hidden")
                            visible_ink = 0
                            for phase in (0, 2000, 4000, 8000, 14000, 20000):
                                # Measure real composited pixels while stepping the existing animation (no new player/clock).
                                page.evaluate("""phase=>{const animation=document.querySelector('.ui-board-run').getAnimations()[0];
                                    animation.pause();animation.currentTime=phase}""", phase)
                                clock, ticker, outer = [page.locator(selector).bounding_box() for selector in
                                                        (".ui-board-clock", ".ui-board-track", ".ui-board")]
                                self.assertGreaterEqual(ticker["x"] - clock["x"] - clock["width"], 16 - 0.01)
                                self.assertGreater(ticker["width"], 64)
                                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                                shot = Image.open(io.BytesIO(board.screenshot())).convert("RGB")
                                row = int(clock["y"] - outer["y"] + clock["height"] / 2)
                                left = math.ceil(clock["x"] + clock["width"] - outer["x"]) + 1
                                right = math.floor(ticker["x"] - outer["x"]) - 1
                                gap = shot.crop((left, row - 3, right, row + 4))
                                self.assertGreaterEqual(gap.width, 12)
                                self.assertEqual(len(gap.getcolors()), 1)  # no composited glyph in the strip
                                ink = shot.crop((right + 17, row - 5, math.floor(ticker["x"] + ticker["width"] - outer["x"]) - 16, row + 6))
                                visible_ink += int(ink.getcolors() is None or len(ink.getcolors()) > 1)
                            self.assertGreater(visible_ink, 0)  # the gap did not hide the ticker itself
                            page.emulate_media(reduced_motion="reduce")
                            self.assertEqual(track.evaluate("t=>getComputedStyle(t).overflowX"), "auto")
                            self.assertGreater(track.evaluate("t=>t.scrollWidth-t.clientWidth"), 0)
                            page.close()
            finally:
                browser.close()

    def test_a_guide_page_carries_the_header_side_and_foot(self):
        from pswlib.page import add_back_nav, page_document
        spec = {"schema": "pswb-page/1", "title": "xprobe ガイド", "description": "単一ファイルのテスト支援。まずは 1 行で。",
                "blocks": [{"type": "heading", "text": "はじめに"}, {"type": "text", "text": "pip も設定もいりません。"},
                           {"type": "heading", "text": "使い方"}, {"type": "output", "text": "python xprobe.py --help"}]}
        with serve_pages({'index.html': pagelib.add_back_nav(pagelib.page_document(spec), "myon-bioinformatics/xprobe", chrome=True)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('console', lambda message: errors.append(message.text) if message.type == 'error' else None)
                    page.goto(origin + '/index.html')
                    cam = gif_recorder.GifCamera(page)
                    board = page.locator('.ui-chrome .ui-board')
                    expect(board.locator('strong')).to_have_text('GUIDE')
                    expect(board.locator('[data-clock]')).to_have_text(re.compile(r'^\d\d:\d\d:\d\d$'))
                    expect(board.locator('.ui-board-item:not([aria-hidden])')).to_have_text(['単一ファイルのテスト支援。', 'まずは 1 行で。', '🏠 ポートフォリオ', '🐙 GitHub リポジトリ'])
                    track = board.locator('.ui-board-track')                                    # 🌫 its ends fade, never a hard cut mid-word (#627)
                    self.assertIn('linear-gradient', track.evaluate('t => getComputedStyle(t).maskImage'))
                    self.assertEqual(track.evaluate('t => getComputedStyle(t).overflowX'), 'hidden')
                    clock, ticker = board.locator('[data-clock]').bounding_box(), track.bounding_box()   # 🕰 the ticker never runs over the clock (#761)
                    self.assertTrue(ticker['x'] >= clock['x'] + clock['width'] or ticker['y'] >= clock['y'] + clock['height'], (clock, ticker))
                    self.assertEqual(track.evaluate('t => getComputedStyle(t).contain'), 'paint')
                    self.assertTrue(board.evaluate("b => { const r = b.querySelector('[data-clock]').getBoundingClientRect();"
                                                   " return !!document.elementFromPoint(r.left + 2, r.top + r.height / 2)?.closest('[data-clock]') }"))
                    page.emulate_media(reduced_motion='reduce')                                  # ⏸️ standing still, it scrolls sideways: every word is reachable
                    self.assertEqual(track.evaluate('t => getComputedStyle(t).overflowX'), 'auto')
                    self.assertGreater(track.evaluate('t => t.scrollWidth - t.clientWidth'), 0)
                    page.emulate_media(reduced_motion='no-preference')
                    face = page.locator('.ui-chrome .ui-gaze')
                    expect(face).to_be_visible()
                    page.mouse.move(40, 600)
                    cam.hold(300)
                    left = face.evaluate("e => e.style.getPropertyValue('--gaze-x')")
                    page.mouse.move(380, 20)
                    cam.hold(300)
                    self.assertNotEqual(face.evaluate("e => e.style.getPropertyValue('--gaze-x')"), left)      # 🫧 it looks where the pointer went
                    expect(page.locator('.ui-world-tools .ui-world-menu > summary')).to_have_text(['🔗', '⭐', '🔘', '⚙️', '🏠'])   # 🔘 is there hidden until a switch lands; 🔗 ⭐ ⚙️ 🏠 on every guide
                    page.locator('.ui-chrome [data-menu="links"] > summary').click()
                    expect(page.locator('.ui-chrome [data-menu="links"] a')).to_have_attribute('href', 'https://github.com/myon-bioinformatics/xprobe')   # 🐙 in 🔗
                    page.locator('.ui-chrome [data-menu="home"] > summary').click()
                    expect(page.locator('.ui-chrome [data-menu="home"] a')).to_have_text(['🏠 ポートフォリオ', '🧰 ツール', '🗂️ プロジェクト'])   # 🏠 the top, then what helps
                    expect(page.locator('.ui-chrome [data-menu="home"] a[data-home-top]')).to_have_attribute('href', 'https://myon-bioinformatics.github.io/')
                    page.keyboard.press('Escape')
                    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
                    page.locator('.ui-chrome [data-lang]').select_option('en')
                    page.locator('.ui-chrome [data-menu="home"] > summary').click()
                    expect(page.locator('.ui-chrome [data-menu="home"] a')).to_have_text(['🏠 Portfolio', '🧰 Toolbox', '🗂️ Projects'])
                    page.keyboard.press('Escape')
                    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
                    page.locator('.ui-chrome [data-lang]').select_option('ja')
                    page.keyboard.press('Escape')
                    page.locator('.ui-world-side [data-menu="spots"] > summary, .ui-world-side [data-menu="spots"] > button').first.click()
                    expect(page.locator('.ui-world-spots a').filter(has_text='使い方')).to_be_visible()             # 🗒️ the page's own sections
                    cam.hold(500)
                    page.keyboard.press('Escape')
                    expect(page.locator('.ui-door-foot select')).to_have_count(0)                         # 🏠 🐙 are the header's: no 🚪 repeats them
                    expect(page.locator('.ui-door-foot .ui-door-size')).to_have_text(re.compile(r'^📦 \d+ KB$'))
                    page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                    cam.hold(500)
                    self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'))    # nothing sideways on a phone
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['site-chrome'])['site-chrome'].write_bytes(gif)
                finally:
                    browser.close()


    def test_common_share_uses_current_public_view_without_map_state(self):
        spec = {"schema": "pswb-page/1", "title": "Start", "blocks": [{"type": "heading", "text": "Map"}]}
        built = pagelib.add_back_nav(pagelib.page_document(spec), "myon-bioinformatics/xprobe", chrome=True)
        built = built.replace("</body>", '<span id="map"></span></body>', 1)
        with serve_pages({'index.html': built}) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 1280):
                    with self.subTest(width=width):
                        page = browser.new_page(viewport={'width': width, 'height': 760}, locale='en-US')
                        try:
                            page.set_default_timeout(4000)
                            page.route('https://x.com/**', lambda route: route.abort())
                            page.add_init_script("""(() => {
                                window.copies = []; window.intents = [];
                                Object.defineProperty(navigator, 'clipboard', {value: {
                                    writeText: async text => window.copies.push(text)
                                }});
                                document.addEventListener('click', event => {
                                    const link = event.target.closest('[data-share-x]');
                                    if (link) { event.preventDefault(); window.intents.push(link.href); }
                                });
                            })();""")
                            address = origin + '/index.html'
                            page.goto(address)
                            menu = page.locator('.ui-chrome [data-menu="more"]')                # 📤 inside ⋯
                            menu.locator('summary').click()
                            quote = menu.get_by_role('button', name='Copy quote')
                            quote.press('Space')
                            expect(menu.locator('[data-share-said]')).to_have_text('📤 ✅')
                            page.evaluate("""() => {
                                history.pushState(null, '', '?lat=35.1&lon=139.2#map');
                                document.title = 'Map view';
                            }""")
                            expect(menu).to_have_attribute('open', '')
                            quote.press('Enter')
                            expect(menu.locator('[data-share-said]')).to_have_text('📤 ✅')
                            self.assertEqual(page.evaluate('window.copies'), ['Start\n' + address, 'Map view\n' + address + '#map'])
                            page.evaluate("""() => {
                                history.replaceState(null, '', '?lat=35.1&lon=139.2#lat=35.1&lon=139.2');
                                document.title = 'Map page';
                            }""")
                            menu.get_by_role('link', name='Share on X').press('Enter')
                            expected = ['https://x.com/intent/tweet', 'Map page', address]
                            self.assertEqual(page.evaluate("""() => window.intents.map(href => {
                                const url = new URL(href);
                                return [url.origin+url.pathname,url.searchParams.get('text'),url.searchParams.get('url')];
                            })"""), [expected])
                            self.assertEqual(len(page.context.pages), 1)
                            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'))
                        finally:
                            page.context.close()
            finally:
                browser.close()


    # 🌐 What the test reads: every word the chrome brought (the chrome, 🫧, the door's foot), shown or said (text, option, aria-label,
    # title, placeholder), menus closed or open. A copy hidden from readers (the board's second lap) is the first one again.
    ADDRESS_TITLE = "(el, attr) => attr === 'title' && el.matches('a[href]') && [el.href, el.getAttribute('href')].includes(el.title)"
    WORDS = """() => [...document.querySelectorAll('.ui-chrome, .ui-door-foot')].flatMap(root => {
        const out = [], walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), addressTitle = (""" + ADDRESS_TITLE + """);
        for (let t; (t = walk.nextNode());) { const p = t.parentElement, s = t.textContent.trim();
            if (s && !p.closest('script,style,[aria-hidden=true]')) out.push({where: p.closest('option') ? 'option' : 'text', s,
                skip: !!p.closest('[data-clock], [data-lang], [data-ui-theme-switch] option[value]:not([value=""])')}) }
        for (const n of [root, ...root.querySelectorAll('*')]) for (const a of ['aria-label', 'title', 'placeholder'])
            if (n.getAttribute(a)?.trim()) out.push({where: a, s: n.getAttribute(a).trim(), skip: addressTitle(n, a), target: n.dataset.labelTarget || ''});
        return out })"""

    def test_every_word_the_chrome_brings_follows_every_language(self):
        """🌐 ⚙️'s language, all eleven, on a guide page: each word the chrome, 🫧 and the foot put there changes and no kana is left
        (the page's own words stay as they are; endonyms and theme names are names). The door relabels its pull-down, the board says
        "in N min" in the language, and the page says ja in <html lang> while the chrome and the foot say the visitor's.
        ``PSWB_GIFS`` keeps site-chrome-languages.gif (⚙️ open, language by language)."""
        from pswlib.chrome import CHROME_LANGS, chrome_word
        from pswlib.components import component_parts
        from pswlib.page import add_back_nav, add_part, page_document
        spec = {"schema": "pswb-page/1", "title": "xprobe ガイド", "description": "単一ファイルのテスト支援。まずは 1 行で。",
                "blocks": [{"type": "heading", "text": "使い方"}, {"type": "text", "text": "pip も設定もいりません。"}]}
        own = {"xprobe ガイド", "単一ファイルのテスト支援。", "まずは 1 行で。", "GUIDE", "📌 xprobe ガイド", "使い方"}   # the page's own words (🗒️ lists its headings)
        timed = pagelib.add_part(pagelib.render_document(trusted_html='<main><h1>t</h1></main>', title='t', css=bundled_css()),
                         component_parts('chrome', {'id': 'timed', 'board': {'title': 'T', 'items': [{'text': '🚌', 'at': '23:59'}]}}), at='top', scope='.ui-chrome')
        kana = re.compile(r'[぀-ヿ]')
        letters = lambda s: re.sub(r'\b(?:KB|HTML|GitHub|Markdown|JSON)\b|[\W\d_]', '', s)   # what is left to translate once units and names (💾's formats too) are out
        with serve_pages({'index.html': pagelib.add_back_nav(pagelib.page_document(spec), "myon-bioinformatics/xprobe", chrome=True), 'timed.html': timed}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/index.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    cam = gif_recorder.GifCamera(page, frame_ms=160)                                       # the whole screen: ⚙️'s panel hangs below the chrome
                    self.assertEqual(page.evaluate('document.documentElement.lang'), 'ja')            # the page's own words are Japanese
                    first = page.evaluate(self.WORDS)
                    self.assertTrue(any(w['s'] == '🏠 ポートフォリオ' for w in first) and any(w['s'] == 'まばたき' for w in first), first)
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    left = {}
                    for code, _ in CHROME_LANGS[1:]:
                        page.select_option('.ui-chrome [data-lang]', code)
                        cam.hold(240)
                        now = page.evaluate(self.WORDS)
                        self.assertEqual(len(now), len(first), code)
                        # A star speaks the localized action plus the page's own named place.
                        # Verify that full name exactly; own content is not a catalogue word.
                        for a, b in zip(first, now):
                            if a.get('target') in own:
                                target = chrome_word('help', code) if a['target'] == '使い方' else a['target']
                                self.assertEqual(b['s'], chrome_word('star', code) + ': ' + target, code)
                                self.assertEqual(b['target'], a['target'])
                        same = [b['s'] for a, b in zip(first, now) if not a['skip'] and a['s'] not in own and a.get('target') not in own and letters(a['s']) and (a['s'] == b['s'] or kana.search(b['s']))]
                        if same:
                            left[code] = same
                        self.assertEqual(page.evaluate("[document.querySelector('.ui-chrome').lang, document.querySelector('.ui-door-foot').lang, document.documentElement.lang]"), [code, code, 'ja'])
                        self.assertFalse(kana.search(page.locator('.ui-door-foot [data-page-size]').get_attribute('aria-label') or ''), code)   # 📦, the foot's one word
                    self.assertEqual(left, {})                                                      # nothing the chrome brought stayed behind
                    page.select_option('.ui-chrome [data-lang]', 'ja')
                    unclocked = lambda words: [w for w in words if not re.fullmatch(r'\d\d:\d\d:\d\d', w['s'])]
                    self.assertEqual(unclocked(page.evaluate(self.WORDS)), unclocked(first))            # and back again, word for word
                    page.goto(origin + '/timed.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    minutes = page.locator('.ui-chrome .ui-board-min').first
                    for code, pattern in (('ja', r'^(?:いま|あと\d+分)$'), ('en', r'^(?:now|in \d+ min)$'), ('ar', r'^(?:الآن|بعد \d+ د)$'), ('zh', r'^(?:现在|\d+ 分钟后)$')):
                        page.evaluate("c => { const s = document.querySelector('.ui-chrome [data-lang]'); s.value = c; s.dispatchEvent(new Event('change')) }", code)
                        page.wait_for_timeout(1100)                                                   # the board writes it once a second
                        self.assertRegex(minutes.text_content(), pattern)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['site-chrome-languages'])['site-chrome-languages'].write_bytes(gif)
                finally:
                    browser.close()

    def test_every_word_this_module_writes_into_a_guide_follows_every_language(self):
        """🌐 The body too: a guide with the tabs every guide shares, a runbook (labels, states, 🤖, copy) and 🧩 the full list
        (titles, headers, 🗒️'s copies of them) reads in each of the eleven languages, and no Japanese is left but the page's own words,
        the module's (docstrings, help), the code and the language names. Copying says so in the language."""
        from pswlib.chrome import CHROME_LANGS
        from pswlib.guide import add_features
        from pswlib.page import add_back_nav, page_document
        tmp = Path(tempfile.mkdtemp())
        module = tmp / 'tiny.py'
        module.write_text('"""小さな道具。"""\nimport argparse\n\n\ndef greet(name):\n    """あいさつする。"""\n    return name\n\n\n'
                          'if __name__ == "__main__":\n    p = argparse.ArgumentParser(description="あいさつ")\n    p.add_argument("--name", help="名前")\n    p.parse_args()\n', encoding='utf-8')
        step = {"id": "help", "title": "❓ ヘルプ", "command": "python tiny.py --help", "expect": "usage: が出る", "needs": "🐍 Python",
                "trouble": {"seen": "見つからない", "check": "場所", "fix": "置き直す"}, "run": True,
                "ran": {"exit": 0, "stdout_matches": True, "output": "usage: tiny.py"}}
        spec = {"schema": "pswb-page/1", "title": "tiny ガイド", "description": "小さな道具の使い方。",
                "blocks": [{"type": "tabs", "id": "guide", "tabs": [
                    {"label": "🧩 機能一覧", "blocks": [{"type": "section", "title": "▶️ 実行", "blocks": [{"type": "output", "text": "python tiny.py"}]}]},
                    {"label": "🔬 検証結果", "blocks": [{"type": "runbook", "id": "verify", "books": [{"label": "🐍 python", "runbook": {"key": "tiny/python", "steps": [step]}}]}]},
                    {"label": "🎞 GIF デモ", "blocks": [{"type": "text", "text": "まだありません。\n次の行も。"}]}]},   # a text over two lines
                    {"type": "section", "title": "🔗 リンク", "blocks": [{"type": "text", "text": "リポジトリへ。"}]}]}
        page = pagelib.add_back_nav(pagelib.page_document(guidelib.add_features(spec, module)), "myon-bioinformatics/tiny", chrome=True)
        jp = re.compile(r'[぀-ヿ㐀-鿿]+')
        own = set(jp.findall(json.dumps(spec, ensure_ascii=False) + module.read_text(encoding='utf-8')))
        ends = {name for _, name in CHROME_LANGS}                                                    # 日本語 and 中文 are names
        SAID = """() => { const out = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), addressTitle = (""" + self.ADDRESS_TITLE + """);
            for (let t; (t = walk.nextNode());) { const p = t.parentElement; if (!p.closest('script,style,pre,[aria-hidden=true]')) out.push(t.nodeValue) }
            for (const n of document.querySelectorAll('*')) for (const a of ['aria-label','title','placeholder','alt','data-ui-copied','data-ui-copy-failed','data-ui-msg-loaded','data-ui-msg-stale','data-ui-msg-bad'])
                if (n.hasAttribute(a) && !addressTitle(n, a)) out.push(n.getAttribute(a));
            return out }"""
        origin = self.enterContext(serve_pages({'index.html': page}))
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page_ = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors = []
                    page_.on('pageerror', lambda error: errors.append(str(error)))
                    page_.goto(origin + '/index.html')
                    page_.wait_for_selector('.ui-chrome[data-js]')
                    before = page_.evaluate(SAID)
                    self.assertIn('再現記録', ' '.join(before))                                       # the runbook is there, in Japanese
                    left = {}
                    for code, _ in CHROME_LANGS[1:]:
                        page_.evaluate("c => { const s = document.querySelector('.ui-chrome [data-lang]'); s.value = c; s.dispatchEvent(new Event('change')) }", code)
                        words = page_.evaluate(SAID)
                        stray = sorted({w for s_ in words if s_.strip() not in ends for w in jp.findall(s_) if w not in own and not (code == 'zh' and not re.search(r'[぀-ヿ]', w))})
                        if stray:
                            left[code] = stray
                    self.assertEqual(left, {})                                                        # nothing this module wrote stayed in Japanese
                    page_.evaluate("() => { const s = document.querySelector('.ui-chrome [data-lang]'); s.value = 'en'; s.dispatchEvent(new Event('change')) }")
                    tab = page_.locator('label.ui-tab', has_text='Verification results')
                    expect(tab).to_have_count(1)
                    tab.click()
                    expect(page_.locator('.ui-results')).to_contain_text('Expected text found in stdout')
                    page_.get_by_text('Reproduce locally', exact=True).click()
                    copy = page_.locator('.ui-step [data-ui-copy]').first
                    expect(copy).to_have_text('📋')                                                   # 📋 itself, its name in the language
                    expect(copy).to_have_attribute('aria-label', 'Copy')
                    expect(copy).to_have_attribute('title', 'Copy')
                    copy.click()
                    expect(copy).to_have_text(re.compile(r'^(Copied|Could not copy)$'))              # the message it shows is the language's
                    expect(page_.locator('.ui-step [data-ui-status-tag]')).to_have_count(0)
                    expect(page_.locator('.ui-step [data-ui-status] option').first).to_have_text('Investigating')
                    page_.evaluate("() => { const s = document.querySelector('.ui-chrome [data-lang]'); s.value = 'ja'; s.dispatchEvent(new Event('change')) }")
                    expect(page_.locator('label.ui-tab', has_text='🔬 検証結果')).to_have_count(1)   # and back
                    self.assertEqual(errors, [])
                finally:
                    browser.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_sites_own_names_follow_the_language(self):
        """🌐 ``words``: the site's own names (a tool's) switch wherever they show — on the board with an emoji, on a card with an
        arrow, in 🚪's pull-down, in a path of names (``🧰 道具箱 › 🎞 GIF工房``: name by name, one it has no words for stays) — and
        come back in Japanese."""
        from pswlib.components import component_parts
        from pswlib.page import add_part
        gif = ['GIF studio', 'Atelier GIF', 'Taller GIF', 'Oficina GIF', 'استوديو GIF', 'GIF 工坊', 'Студия GIF', 'Studio GIF', 'GIF-Werkstatt', 'Studio ya GIF']
        door = {'schema': doorlib.DOOR_SCHEMA, 'k': 0, 'pages': [{'emoji': '🏠', 'label': 'Tools', 'href': './'}, {'emoji': '🎞', 'label': 'GIF工房', 'href': './gif.html'}], 'current': './'}
        built = pagelib.render_document(trusted_html='<main><h1>t</h1><p><a href="./gif.html">GIF工房 →</a></p>'
                                '<select id="lift"><option>🧰 道具箱 › 🎞 GIF工房</option><option>知らない › 名前</option></select></main>', title='t', css=bundled_css())
        built = pagelib.add_part(built, component_parts('chrome', {'words': {'GIF工房': gif}, 'board': {'title': 'T', 'items': [{'text': '🎞 GIF工房'}]}}), at='top', scope='.ui-chrome')
        built = pagelib.add_part(built, component_parts('door', door, foot=True))
        self.assertNotIn('"state-todo"', built)                                                   # no runbook here: none of its words
        said = "() => [document.querySelector('.ui-board-item').textContent, document.querySelector('main a').textContent, [...document.querySelectorAll('.ui-door-foot option')].map(o => o.textContent)[1]]"
        path = "[...document.querySelectorAll('#lift option')].map(o => o.textContent)"
        with serve_pages({'index.html': built}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    page.goto(origin + '/index.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual(page.evaluate(said), ['🎞 GIF工房', 'GIF工房 →', '🎞 GIF工房'])
                    for code, word in (('en', gif[0]), ('ar', gif[4]), ('sw', gif[9])):
                        page.evaluate("c => { const s = document.querySelector('.ui-chrome [data-lang]'); s.value = c; s.dispatchEvent(new Event('change')) }", code)
                        self.assertEqual(page.evaluate(said), ['🎞 ' + word, word + ' →', '🎞 ' + word], code)
                        self.assertEqual(page.evaluate(path), ['🧰 道具箱 › 🎞 ' + word, '知らない › 名前'], code)
                    page.evaluate("() => { const s = document.querySelector('.ui-chrome [data-lang]'); s.value = 'ja'; s.dispatchEvent(new Event('change')) }")
                    self.assertEqual(page.evaluate(said), ['🎞 GIF工房', 'GIF工房 →', '🎞 GIF工房'])
                    self.assertEqual(page.evaluate(path), ['🧰 道具箱 › 🎞 GIF工房', '知らない › 名前'])
                finally:
                    browser.close()

    def test_settings_colors_follow_from_page_to_page(self):
        """🎨 ⚙️'s colors: a theme recolours the page (its tokens on <body>), the next page of the origin opens in it, and "this page's
        own" gives the page back its theme (a guide's is auto). 🫧 ⚙️'s round-face parts: 🎨 recolours 目 (only that part is kept),
        the next page's 🫧 opens so, 🧽 puts it back and nothing is kept. ``PSWB_GIFS`` keeps component-face-parts.gif."""
        import pysaiyanweboo as ui
        from pswlib.theme import theme_palettes
        from pswlib.page import add_back_nav, page_document
        spec = lambda title: {"schema": "pswb-page/1", "title": title, "theme": "auto", "description": "色の見本。", "blocks": [{"type": "heading", "text": "見出し"}]}
        bg = "getComputedStyle(document.body).getPropertyValue('--ui-bg').trim()"
        with serve_pages({'index.html': pagelib.add_back_nav(pagelib.page_document(spec("一")), "myon-bioinformatics/xprobe", chrome=True),
                                      'two.html': pagelib.add_back_nav(pagelib.page_document(spec("二")), "myon-bioinformatics/xprobe", chrome=True)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    page.goto(origin + '/index.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual(page.evaluate('document.body.dataset.uiTheme'), 'auto')
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    page.select_option('.ui-chrome [data-ui-theme-switch]', 'green')
                    self.assertEqual(page.evaluate(bg), themelib.theme_palettes()['green']['--ui-bg'])
                    page.goto(origin + '/two.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual((page.evaluate('document.body.dataset.uiTheme'), page.evaluate(bg)), ('green', themelib.theme_palettes()['green']['--ui-bg']))
                    self.assertEqual(page.locator('.ui-chrome [data-ui-theme-switch]').input_value(), 'green')
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    page.select_option('.ui-chrome [data-ui-theme-switch]', 'github-like')
                    self.assertEqual(page.evaluate('document.body.dataset.uiTheme'), 'github-like')
                    self.assertNotEqual(page.evaluate(bg), themelib.theme_palettes()['green']['--ui-bg'])
                    page.select_option('.ui-chrome [data-ui-theme-switch]', '')
                    self.assertEqual(page.evaluate('[document.body.dataset.uiTheme, localStorage.getItem("pswb-theme")]'), ['auto', None])
                    # 🫧 the round face's parts: 目 to red on this page, kept for the next, then back to the default
                    eyes = "getComputedStyle(document.querySelector('.ui-chrome .ui-gaze .ui-face-eye')).fill"
                    head = "getComputedStyle(document.querySelector('.ui-chrome .ui-gaze .ui-face-head')).fill"
                    drawn = (page.evaluate(eyes), page.evaluate(head))
                    self.assertEqual(drawn, ('rgb(255, 255, 255)', 'rgb(253, 230, 138)'))           # the sensory face's #ffffff and #fde68a, as drawn
                    face_row = page.locator('.ui-chrome [data-chrome-face]')
                    solid = page.locator('.ui-chrome .ui-gaze-solid')
                    expect(solid).to_be_hidden()
                    face_row.locator('[data-chrome-face-style]').select_option('solid')
                    expect(solid).to_be_visible()
                    self.assertEqual(page.evaluate('localStorage.getItem("pswb-face-style")'), 'solid')
                    self.assertEqual(page.locator('.ui-chrome .ui-gaze .ui-face-eyes').count(), 1)
                    face_row.get_by_label('部位', exact=True).select_option('head')
                    face_row.get_by_label('部位の色').fill('#ffa500')
                    self.assertEqual(solid.locator('.ui-face-light > :first-child').evaluate('e => getComputedStyle(e).fill'), 'rgb(255, 165, 0)')
                    page.goto(origin + '/index.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    expect(solid).to_be_visible()
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    self.assertEqual(solid.locator('.ui-face-light > :first-child').evaluate('e => getComputedStyle(e).fill'), 'rgb(255, 165, 0)')
                    face_row.locator('[data-chrome-face-style]').select_option('flat')
                    expect(solid).to_be_hidden()
                    self.assertEqual(page.evaluate(head), 'rgb(255, 165, 0)')
                    face_row.get_by_role('button', name='すべて既定に').click()
                    self.assertEqual(page.evaluate(head), drawn[1])
                    self.assertIsNone(page.evaluate('localStorage.getItem("pswb-face-style")'))
                    cam = gif_recorder.GifCamera(page)
                    cam.hold(400)
                    face_row.get_by_label('部位', exact=True).select_option('eyes')
                    face_row.get_by_label('部位の色').fill('#ff0000')
                    cam.hold(500)
                    self.assertEqual(page.evaluate(eyes), 'rgb(255, 0, 0)')
                    self.assertEqual(page.evaluate(head), drawn[1])                                     # 頭 untouched
                    self.assertEqual(json.loads(page.evaluate('localStorage.getItem("pswb-face")')), {'eyes': '#ff0000'})
                    face_row.get_by_label('部位', exact=True).select_option('head')
                    face_row.get_by_label('部位の色').fill('#ffa500')
                    cam.hold(500)
                    self.assertNotEqual(page.evaluate(head), drawn[1])
                    page.goto(origin + '/index.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual(page.evaluate(eyes), 'rgb(255, 0, 0)')
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    face_row = page.locator('.ui-chrome [data-chrome-face]')
                    expect(face_row.get_by_label('部位の色')).to_have_value('#ffa500')                # 頭, the first part, as kept
                    face_row.get_by_role('button', name='既定に戻す').click()                       # 頭 back
                    self.assertEqual(page.evaluate(head), drawn[1])
                    self.assertEqual(json.loads(page.evaluate('localStorage.getItem("pswb-face")')), {'eyes': '#ff0000'})
                    cam.hold(400)
                    face_row.get_by_role('button', name='すべて既定に').click()
                    self.assertEqual((page.evaluate(eyes), page.evaluate(head)), drawn)
                    self.assertIsNone(page.evaluate('localStorage.getItem("pswb-face")'))
                    cam.hold(600)
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-face-parts'])['component-face-parts'].write_bytes(gif)
                finally:
                    browser.close()


class ChatShareBrowserTests(unittest.TestCase):
    """🔗 chat_html(share=True): a page opened with #message sends it once the bot is in (not before), and 🔗 on your bubble copies
    the link (clipboard and address bar) with a ui-chat-link event. ``PSWB_GIFS`` keeps component-chat-share.gif."""

    def test_open_with_a_link_and_copy_one(self):
        from pswlib.components import component_document
        from pswlib.chat import chat_link   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
        with serve_pages({'chat.html': component_document('chat', share=True, ready=False, document_title='🔗 chat')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    context = browser.new_context(viewport={'width': 392, 'height': 760})
                    context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=origin)
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(chat_link(origin + '/chat.html', '/onto ギター'))
                    cam = gif_recorder.GifCamera(page)
                    expect(page.locator('[data-chat-send]')).to_be_disabled()
                    page.evaluate("() => pswbChat.bindChat(document, {respond: t => '<b>' + t.replace(/[<&]/g, '') + '</b>'})")
                    expect(page.locator('.ui-chat-you')).to_have_count(0)            # not before the bot is in
                    cam.hold(300)
                    page.evaluate("() => { window.links = []; document.addEventListener('ui-chat-link', e => window.links.push(e.detail.url));"
                                  " document.querySelector('[data-ui-chat]').pswbChat.ready(); }")
                    expect(page.locator('.ui-chat-you .ui-chat-body')).to_have_text(['/onto ギター'])
                    expect(page.locator('.ui-chat-bot .ui-chat-body b')).to_have_text(['/onto ギター'])
                    page.evaluate("() => document.querySelector('[data-ui-chat]').pswbChat.ready()")   # once, not again
                    expect(page.locator('.ui-chat-you')).to_have_count(1)
                    expect(page.locator('.ui-chat-bot [data-chat-link]')).to_have_count(0)           # 🔗 only on yours
                    cam.hold(300)
                    page.locator('[data-chat-input]').fill('/guess')
                    page.locator('[data-chat-input]').press('Enter')
                    expect(page.locator('.ui-chat-bot .ui-chat-body b').last).to_have_text('/guess')
                    page.locator('.ui-chat-you').last.locator('[data-chat-link]').click()
                    expect(page.locator('.ui-chat-you').last.locator('[data-chat-link]')).to_have_text('✅')
                    cam.hold(400)
                    url = chat_link(origin + '/chat.html', '/guess')
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), url)
                    self.assertEqual(page.evaluate('location.href'), url)
                    self.assertEqual(page.evaluate('window.links'), [url])
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chat-share'])['component-chat-share'].write_bytes(gif)
                finally:
                    browser.close()


class GazeSpeaksBrowserTests(unittest.TestCase):
    """gaze_avatar_html(speaks=, lines=) (#269 idea A) in Chromium on a phone (390x844, taps) and a PC (1440x900, clicks, Enter and Space):
    the face talks through any element by id — a hidden frame with a generic [data-ui-slot] appears and takes the lines in turn, a card
    without a slot takes them itself, page code can make it say a DOM node, a missing target is harmless; the words appear without motion."""

    def test_the_face_speaks_through_a_slot_a_card_or_page_code_by_tap_click_and_keys(self):
        from pswlib.components import component_document
        page_html = component_document('gaze-avatar', label='Ren', speaks='say', lines=['First line', 'Second line'], document_title='Speaks')
        extra = (round_face.gaze_avatar_html(label='Card face', speaks='card', lines=['Card line'])
                 + round_face.gaze_avatar_html(label='Lost face', speaks='nobody', lines=['Nobody hears'])
                 + round_face.gaze_avatar_html(label='Quiet face', speaks='quiet') + round_face.gaze_avatar_html(label='Plain face')
                 + '<p id="quiet">Quiet</p><p id="undefined">Untouched</p>'
                 + '<div id="say" class="frame" hidden><p>Ren</p><div data-ui-slot></div></div>'
                 + '<article id="card" class="ui-card" aria-live="assertive">Waiting</article>')
        page_html = page_html.replace('</main>', extra + '</main>', 1)
        with serve_pages({'speaks.html': page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            page = browser.new_page(viewport=viewport, has_touch=touch, is_mobile=touch)
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/speaks.html')
                            face = page.get_by_role('button', name='Ren', exact=True)
                            frame, slot, card = page.locator('#say'), page.locator('#say [data-ui-slot]'), page.locator('#card')
                            expect(face).to_have_attribute('data-gaze-bound', '')
                            expect(face).to_have_attribute('aria-controls', 'say')
                            expect(frame).to_be_hidden()
                            expect(slot).to_have_attribute('aria-live', 'polite')                   # the slot announces what is said ...
                            expect(card).to_have_attribute('aria-live', 'assertive')                # ... unless the page chose otherwise
                            self.assertIsNone(face.get_attribute('data-speaking'))
                            page.add_script_tag(content=sourceslib.js_source('gaze-avatar.js'), type='module')   # loaded twice: still one voice
                            press = (lambda target: target.tap()) if touch else (lambda target: target.click())
                            press(face)
                            expect(frame).to_be_visible()
                            expect(slot).to_have_text('First line')
                            expect(frame.locator('p')).to_have_text('Ren')                           # only the slot is replaced
                            expect(face).to_have_attribute('data-speaking', '')
                            if touch:
                                press(face)
                                expect(slot).to_have_text('Second line')
                                press(face)
                            else:
                                face.focus()
                                page.keyboard.press('Enter')
                                expect(slot).to_have_text('Second line')
                                page.keyboard.press('Space')
                            expect(slot).to_have_text('First line')                                  # the lines go round
                            press(page.get_by_role('button', name='Card face'))
                            expect(card).to_have_text('Card line')                                   # no slot: the element itself
                            page.get_by_role('button', name='Card face').evaluate("""face => {
                                const img = Object.assign(document.createElement('img'), {alt: 'a picture', width: 40, height: 40});
                                face.dispatchEvent(new CustomEvent('ui-gaze-say', {detail: img})) }""")
                            expect(card.get_by_role('img', name='a picture')).to_have_count(1)        # page code can say a node ...
                            face.evaluate("face => face.dispatchEvent(new CustomEvent('ui-gaze-say', {detail: '<b>text</b>'}))")
                            expect(slot).to_have_text('<b>text</b>')                                  # ... or text, never parsed as HTML
                            press(page.get_by_role('button', name='Lost face'))                     # a missing target is harmless
                            press(page.get_by_role('button', name='Quiet face'))                    # no lines: a press says nothing
                            press(page.get_by_role('button', name='Plain face'))                    # no speaks: it talks to no one
                            expect(page.locator('#quiet')).to_have_text('Quiet')
                            expect(page.locator('#undefined')).to_have_text('Untouched')
                            self.assertIsNone(page.locator('#undefined').get_attribute('aria-live'))
                            self.assertEqual(page.evaluate("document.querySelector('#say').getAnimations({subtree: true}).length"
                                                           " + document.querySelector('#card').getAnimations({subtree: true}).length"), 0)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(errors, [])
                            page.close()
                finally:
                    browser.close()


class ChromeBrowserTests(unittest.TestCase):
    """🧰 The chrome and 🚪 the door's foot on two pages of one site, as add_part puts them: the clock counts seconds, 🗒️ is this page
    (itself, its sections), ⭐ and 🌐 follow through the door to the next page, ⋯ ⬇️ goes to the end, and a phone or a desktop keeps
    the page's width. ``PSWB_GIFS`` keeps component-chrome.gif (btklib.gif_recorder.gif_targets_from)."""

    def test_native_menu_groups_keep_shells_independent_with_and_without_scripts(self):
        """Generated details names provide exclusive opening, including before JS; explicit Escape/link dismissal stays in the shell."""
        shells = [componentslib.component_parts('chrome', {'id': key, 'tools': {
            '🧪': {'label': key + ' first', 'body': 'First panel'},
            '🔬': {'label': key + ' second', 'links': [{'label': 'Continue', 'href': '#after'}]},
        }}) for key in ('first', 'second')]
        body = ''.join(part['html'] for part in shells) + '<main><h1>Native menus</h1><p id="after">After</p></main>'
        body += sharedlib.module_script(shells[0]['js'])
        pages = {theme + '.html': pagelib.render_document(trusted_html=body, theme=theme,
                    css=sourceslib.bundled_css() + shells[0]['css'] + '.ui-chrome{margin-bottom:160px}')
                 for theme in ('modern', 'github-like')}
        with serve_pages(pages) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for theme in ('modern', 'github-like'):
                        for width in (320, 1280):
                            for scripted in (False, True):
                                with self.subTest(theme=theme, width=width, scripted=scripted):
                                    context = browser.new_context(viewport={'width': width, 'height': 900}, java_script_enabled=scripted)
                                    page = context.new_page()
                                    errors = []
                                    page.on('pageerror', lambda error: errors.append(str(error)))
                                    page.goto(origin + '/' + theme + '.html')
                                    if scripted:
                                        expect(page.locator('[data-ui-chrome][data-js]')).to_have_count(2)
                                    first = page.locator('#first-chrome [data-menu="tool"]')
                                    second = page.locator('#second-chrome [data-menu="tool"]')
                                    for menus, group in ((first, 'first-chrome-menus'), (second, 'second-chrome-menus')):
                                        for i in range(2):
                                            expect(menus.nth(i)).to_have_attribute('name', group)
                                    first.nth(0).locator('summary').click()
                                    expect(first.nth(0)).to_have_attribute('open', '')
                                    first.nth(1).locator('summary').press('Enter')
                                    expect(first.nth(0)).not_to_have_attribute('open', '')
                                    expect(first.nth(1)).to_have_attribute('open', '')
                                    second.nth(0).locator('summary').press('Space')
                                    expect(first.nth(1)).to_have_attribute('open', '')
                                    expect(second.nth(0)).to_have_attribute('open', '')
                                    second.nth(1).locator('summary').press('Enter')
                                    expect(second.nth(0)).not_to_have_attribute('open', '')
                                    expect(second.nth(1)).to_have_attribute('open', '')
                                    expect(first.nth(1)).to_have_attribute('open', '')
                                    if scripted:
                                        second.nth(1).locator('summary').press('Escape')
                                        expect(second.nth(1)).not_to_have_attribute('open', '')
                                        expect(first.nth(1)).to_have_attribute('open', '')
                                        first.nth(1).get_by_role('link', name='Continue').click()
                                        expect(first.nth(1)).not_to_have_attribute('open', '')
                                        self.assertTrue(page.url.endswith('#after'))
                                    self.assertEqual(errors, [])
                                    context.close()
                finally:
                    browser.close()

    @staticmethod
    def pages():
        def page(name, title, parts):
            door = {'schema': 'pswb-door/1', 'current': f'./{name}', 'k': 0, 'pages': [
                {'emoji': '🎞', 'label': 'GIF', 'href': './gif.html'}, {'emoji': '🌊', 'label': 'Flow', 'href': './flow.html'}]}
            body = f'<main class="ui-page"><h1>{title}</h1>' + ''.join(f'<h2>{p}</h2><p style="min-height:480px">{p}…</p>' for p in parts) + '</main>'
            built = pagelib.render_document(trusted_html=body, title=title, css=sourceslib.bundled_css())
            chrome = {'board': {'title': 'TOOLS', 'items': [{'text': '🎞 GIF'}, {'text': '🌊 Flow'}]}, 'home': './gif.html',
                      'tools': {'🗼': {'label': 'パラレル都市', 'label_en': 'Parallel cities', 'links': [{'label': '🗼 Tokyo', 'href': './gif.html'}]}}}
            built = pagelib.add_part(built, componentslib.component_parts('chrome', chrome), at='top', scope='.ui-chrome')
            foot = componentslib.component_parts('door', door, foot=True, links=[{'emoji': '🐦', 'label': 'X', 'href': 'https://example.test/x'}], size=True)
            return doorlib.stamp_page_size(pagelib.add_part(built, foot, scope='.ui-door-foot'))
        return {'gif.html': page('gif.html', '🎞 GIF', ['えらぶ', 'ならべる', 'つくる']), 'flow.html': page('flow.html', '🌊 Flow', [])}

    @staticmethod
    def screen(title="🧰 Tools"):
        """One page of views (``views``): 🏠 a short one, 🎞 one of sections, 🖼 a framed app. A world is on the page too: its sheet (in
        a layer, as the portfolio's) hides its own ``.ui-world-spots``. 地点 is a heading in the tool's own words (translate=no, as
        the coordinate tool's) that happens to be a catalogue word (places, in Chinese): its row reads as the heading does. A closed
        dialog holds a heading nobody sees."""
        gif = ('<!doctype html><html><head><title>🎞 GIF</title></head><body><main><h1>🎞 GIF</h1><h2>えらぶ</h2><p style="min-height:640px">えらぶ…</p>'
               '<h2 id="make" translate="no">地点</h2><p style="min-height:640px">地点…</p><dialog><h2>とじた見出し</h2></dialog></main></body></html>')
        studio = '<!doctype html><html><head><title>Studio</title></head><body><main><h2>Inside</h2></main></body></html>'
        views = [{'source': 'gif.html', 'document': gif}, {'source': 'studio/index.html', 'document': studio, 'framed': True, 'title': '🖼 Studio'}]
        door = {'schema': 'pswb-door/1', 'current': './screen.html', 'k': 0, 'pages': [
            {'emoji': '🧰', 'label': 'Tools', 'href': './screen.html'}, {'emoji': '🎞', 'label': 'GIF', 'href': './screen.html#gif'}]}
        built = pagelib.render_document(trusted_html='', title=title, css=sourceslib.bundled_css() + '@layer components{.ui-world-spots{display:none}}')
        # the views first, as the portfolio puts them: their module runs (and shows the first view) before the chrome's binds
        built = pagelib.add_part(built, componentslib.component_parts('views', views, at='screen.html', home={'title': title, 'heading': title, 'about': 'short'}))
        built = pagelib.add_part(built, componentslib.component_parts('chrome', {'board': {'title': 'TOOLS', 'items': [{'text': '🎞 GIF'}]}}), at='top', scope='.ui-chrome')
        return pagelib.add_part(built, componentslib.component_parts('door', door, foot=True, size=True), scope='.ui-door-foot')

    def test_the_door_of_a_page_of_views_keeps_its_own_page_when_a_view_has_no_row(self):
        """🚪 On a page of views that is one page of a larger site (the door lists the site's pages, not the views): whichever view shows,
        the door stays on the page it marks as this one — not on its first row, which is another page."""
        view = lambda name: {'source': f'{name}.html', 'document': f'<!doctype html><html><head><title>{name}</title></head><body><main><h1>{name}</h1></main></body></html>'}
        door = {'schema': 'pswb-door/1', 'current': './screen.html', 'k': 0, 'pages': [
            {'emoji': '🏠', 'label': 'Home', 'href': './other.html'}, {'emoji': '🛰️', 'label': 'Screen', 'href': './screen.html'}]}
        built = pagelib.render_document(trusted_html='', title='🛰️ Screen', css=sourceslib.bundled_css())
        built = pagelib.add_part(built, componentslib.component_parts('views', [view('alpha'), view('beta')], at='screen.html', home={'title': '🛰️ Screen', 'about': 'short'}))
        built = pagelib.add_part(built, componentslib.component_parts('door', door, foot=True, size=True), scope='.ui-door-foot')
        chosen = "(s => [s.value, s.options[s.selectedIndex].textContent])(document.querySelector('.ui-door-foot select'))"
        with serve_pages({'screen.html': built}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 560, 'height': 480})
                    for address in ('/screen.html', '/screen.html#beta', '/screen.html#alpha'):
                        page.goto(origin + address)
                        page.wait_for_function("globalThis.uiViews && uiViews.current")
                        page.wait_for_timeout(100)
                        self.assertEqual(page.evaluate(chosen)[0], './screen.html', address)
                        self.assertTrue(page.evaluate(chosen)[1].startswith('🛰️ Screen'), address)
                finally:
                    browser.close()

    def test_a_foot_card_opens_over_the_page(self):
        """🐦 A foot link that is a card (``door_html(links=[{emoji, label, text, links}])``): its button opens the card over the page
        (popover, no script of its own), the message carries its languages for ⚙️, its links are links, and Esc closes it.
        ``PSWB_GIFS`` keeps component-door-card.gif."""
        me = {'emoji': '🐦', 'label': 'About', 'text': {'ja': 'はじめまして。道具を作っています。', 'en': 'Hello. I build tools.'},
              'links': [{'label': '🐙 GitHub', 'href': 'https://example.test/gh'}, {'label': '🌳 Linktree', 'href': 'https://example.test/lt'}]}
        built = pagelib.render_document(trusted_html='<main class="ui-page"><h1>Card</h1></main>', title='Card', css=sourceslib.bundled_css())
        built = pagelib.add_part(built, componentslib.component_parts('chrome', {'board': {'title': 'TOOLS', 'items': [{'text': 'Card'}]}}), at='top', scope='.ui-chrome')
        built = doorlib.stamp_page_size(pagelib.add_part(built, componentslib.component_parts('door', None, foot=True, links=[me], size=True), scope='.ui-door-foot'))
        with serve_pages({'card.html': built}) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page(viewport={'width': 560, 'height': 480}, locale='ja-JP')
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(origin + '/card.html')
                page.wait_for_selector('.ui-chrome[data-js]')
                cam = gif_recorder.GifCamera(page)
                card = page.locator('#ui-door-card-0')
                expect(card).to_be_hidden()
                cam.hold(400)
                page.get_by_role('button', name='About').click()
                expect(card).to_be_visible()
                expect(card.locator('p')).to_have_text('はじめまして。道具を作っています。')
                self.assertEqual([a.get_attribute('href') for a in card.locator('a').all()], ['https://example.test/gh', 'https://example.test/lt'])
                self.assertEqual(card.locator('a').first.get_attribute('target'), '_blank')
                cam.hold(800)
                page.keyboard.press('Escape')
                expect(card).to_be_hidden()
                self.assertEqual(json.loads(card.locator('p').get_attribute('data-texts'))['en'], 'Hello. I build tools.')   # 🌐 ⚙️ picks its language
                page.get_by_role('button', name='About').click()                       # and it opens again
                expect(card).to_be_visible()
                cam.hold(600)
                self.assertEqual(errors, [])
                gif = gif_recorder.encode_gif(cam.shots)
                self.assertTrue(gif.startswith(b'GIF89a'))
                if os.environ.get('PSWB_GIFS'):
                    gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-door-card'])['component-door-card'].write_bytes(gif)
            finally:
                browser.close()

    def test_view_names_do_not_use_the_home_menu_translations(self):
        pages = {f"{index}.html": self.screen(name) for index, name in enumerate(("🗂️ Projects", "🧰 Toolbox"))}
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page(locale="ja-JP")
                for index, name in enumerate(("🗂️ Projects", "🧰 Toolbox")):
                    with self.subTest(name=name):
                        page.goto(f"{origin}/{index}.html")
                        expect(page.locator(".ui-chrome .ui-world-spots a").first).to_have_text(f"📍{name}")
            finally:
                browser.close()

    def test_the_menu_is_the_view_that_shows_and_the_foot_stays_at_the_windows_foot(self):
        """🗒️ on a screen of views: the open view under its own name and its sections (a framed view: itself alone), ☆ keeps a
        section's address and ⭐ opens its view from anywhere; the rows stay shown beside a world's sheet; and on a short view the
        foot is at the window's foot, off the chrome's 🗒️. ``PSWB_GIFS`` keeps component-chrome-views.gif."""
        rows = "() => [...document.querySelectorAll('.ui-chrome .ui-world-spots a')].map(a => [a.textContent, a.getAttribute('href')])"
        hit = ("s => { const n = document.querySelector(s), r = n.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);"
               " return n === t || n.contains(t) }")
        with serve_pages({'screen.html': self.screen()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 560, 'height': 480})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/screen.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    cam = gif_recorder.GifCamera(page)
                    self.assertEqual(page.evaluate(rows), [['📍🧰 Tools', '#home']])                 # 🏠 the view that shows, by its #name
                    cam.hold(600)
                    page.goto(origin + '/screen.html#gif')
                    page.wait_for_function("document.title === '🎞 GIF'")
                    self.assertEqual(page.evaluate(rows), [['📍🎞 GIF', '#gif'], ['えらぶ', '#gif-part-1'], ['地点', '#make']])   # its own sections: those it shows, as they read
                    page.click('.ui-chrome [data-menu="spots"] > summary')
                    row = page.locator('.ui-chrome .ui-world-spots li', has_text='えらぶ')
                    self.assertGreater(row.bounding_box()['height'], 0)                             # shown, beside the world's sheet
                    self.assertEqual(row.locator('.ui-world-star').get_attribute('aria-label'), 'お気に入り：えらぶ')
                    names = page.locator('.ui-chrome .ui-world-spots .ui-world-star').evaluate_all("ns => ns.map(n => n.getAttribute('aria-label'))")
                    self.assertEqual(len(names), len(set(names)))
                    cam.hold(800)
                    row.locator('.ui-world-star').click()                                           # ☆ the section, under its view's name
                    self.assertEqual(page.evaluate('JSON.parse(localStorage.getItem("ui-chrome:tools-chrome")).fav'),
                                     [{'href': '/screen.html#gif-part-1', 'label': '🎞 GIF › えらぶ'}])
                    cam.hold(600)
                    self.assertEqual(page.evaluate(rows)[2], ['地点', '#make'])                      # ☆ redrew the rows: still the heading's own word
                    page.locator('.ui-chrome .ui-world-spots a', has_text='地点').click()            # a row leads to its section and closes 🗒️
                    page.wait_for_url('**/screen.html#make')
                    self.assertLess(page.evaluate("document.getElementById('make').getBoundingClientRect().top"), 240)
                    self.assertFalse(page.evaluate("document.querySelector('.ui-chrome [data-menu=\"spots\"]').open"))
                    cam.hold(700)
                    page.goto(origin + '/screen.html#studio')                                      # 🖼 a framed view keeps its sections to itself
                    page.wait_for_function("document.title === '🖼 Studio'")
                    self.assertEqual(page.evaluate(rows), [['📍🖼 Studio', '#studio']])
                    page.click('.ui-chrome [data-menu="favorites"] > summary')                      # ⭐ from another view: the view opens, then the section
                    cam.hold(700)
                    self.assertEqual(page.locator('.ui-chrome .ui-world-favs .ui-world-star').get_attribute('aria-label'), 'お気に入り：🎞 GIF › えらぶ')
                    page.locator('.ui-chrome .ui-world-favs a', has_text='えらぶ').click()
                    page.wait_for_function("location.hash === '#gif-part-1' && document.title === '🎞 GIF'")
                    self.assertLess(page.evaluate("document.getElementById('gif-part-1').getBoundingClientRect().top"), 240)
                    self.assertEqual(page.evaluate(rows)[0], ['📍🎞 GIF', '#gif'])
                    cam.hold(800)
                    page.goto('about:blank')                                                        # 🔖 the same address in a new tab
                    page.goto(origin + '/screen.html#gif-part-1')
                    page.wait_for_function("location.hash === '#gif-part-1' && document.title === '🎞 GIF'")
                    page.wait_for_function("document.getElementById('gif-part-1').getBoundingClientRect().top < 240")
                    page.goto('about:blank')                                                        # a view opened by its own address: the same rows
                    page.goto(origin + '/screen.html#gif')
                    page.wait_for_function("document.querySelectorAll('.ui-chrome .ui-world-spots a').length === 3")
                    self.assertEqual(page.evaluate(rows), [['📍🎞 GIF', '#gif'], ['えらぶ', '#gif-part-1'], ['地点', '#make']])
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chrome-views'])['component-chrome-views'].write_bytes(gif)
                    for width, height in ((320, 568), (390, 844), (1280, 800), (1280, 320)):       # a short view: the foot at the window's foot
                        page.set_viewport_size({'width': width, 'height': height})
                        page.goto('about:blank')
                        page.goto(origin + '/screen.html')
                        page.wait_for_selector('.ui-chrome[data-js]')
                        foot = page.locator('.ui-door-foot').bounding_box()
                        self.assertEqual((foot['x'], round(foot['width']), round(foot['y'] + foot['height'])), (0, width, height), (width, height))
                        self.assertEqual(page.evaluate('document.documentElement.scrollHeight - document.documentElement.clientHeight'), 0, (width, height))
                        if height > 400:                                                            # 🗒️ ⋯ are not under it
                            self.assertTrue(page.evaluate(hit, '.ui-chrome [data-menu="spots"] > summary'), (width, height))
                            self.assertTrue(page.evaluate(hit, '.ui-chrome [data-menu="more"] > summary'), (width, height))
                        page.goto(origin + '/screen.html#gif')                                      # a long one: there too, from top to end
                        page.wait_for_function("document.title === '🎞 GIF'")
                        for top in (0, 99999):
                            page.evaluate('y => scrollTo(0, y)', top)
                            foot = page.locator('.ui-door-foot').bounding_box()
                            self.assertEqual(round(foot['y'] + foot['height']), height, (width, height, top))
                finally:
                    browser.close()

    @staticmethod
    def talk():
        """A page whose header holds 💬: the page answers, and starts its answerer the first time the chat opens (💤, then ⏳ at
        work, ⏳ half way with a gauge, ✅)."""
        answer = ("<script>document.addEventListener('ui-chrome-chat',e=>{(window.said??=[]).push(e.detail.open);if(!e.detail.open||window.bot)return;window.bot=1;"
                  "const[chat]=pswbChat.bindChat(document,{respond:text=>'🗣 '+text.length+' 文字'});chat.status('⏳ 🗣',{});"
                  "setTimeout(()=>chat.status('⏳ 🗣 50%',{value:1,max:2}),400);setTimeout(()=>{chat.status('✅ 🗣');chat.ready()},800)})</script>")
        body = '<main class="ui-page"><h1>🎞 GIF</h1><p><a id="ask" href="#tools-chat">💬 やり方を聞く</a></p>' + ''.join(f'<h2>{p}</h2><p style="min-height:480px">{p}…</p>' for p in ('えらぶ', 'つくる')) + '</main>'
        built = pagelib.render_document(trusted_html=body + answer, title='🎞 GIF', css=sourceslib.bundled_css())
        chrome = {'board': {'title': 'TOOLS', 'items': [{'text': '🎞 GIF'}]}, 'tools': {'💬': {'label': 'チャット', 'label_en': 'Chat', 'slot': 'side', 'chat': {
            'placeholder': 'やり方を聞く', 'chips': [('❓ 使い方', 'このページの使い方は？')], 'ready': False, 'status': '💤 🗣'}}}}
        built = pagelib.add_part(built, componentslib.component_parts('chrome', chrome), at='top', scope='.ui-chrome')
        door = {'schema': 'pswb-door/1', 'current': './gif.html', 'k': 0, 'pages': [{'emoji': '🎞', 'label': 'GIF', 'href': './gif.html'}]}
        return pagelib.add_part(built, componentslib.component_parts('door', door, foot=True, size=True), scope='.ui-door-foot')

    def test_a_chat_among_the_emoji_stays_open_beside_the_page(self):
        """💬 in the header (a tool of kind ``chat``): it opens a conversation the page answers and says so once (ui-chrome-chat — the page
        starts its answerer then). It sits in the shared bottom sheet (sheet_html's dialog). On a phone that is a modal sheet at the
        window's foot: Tab stays in it, the page behind does not scroll, and ✖️, Escape or a tap beside it shuts it. From 960px it is a
        column beside the side bar that follows the scroll and stays open while you work beside it: a click on the page does not shut
        it; ✖️, Escape, its own emoji or another menu does. The conversation is still there when it opens again, and a window that
        grows or shrinks across 960px keeps it open, the other way. Its address is its box's id: a link to ``#tools-chat`` opens it
        where you are, and a page opened at it starts with it open. ⏳ Its emoji wears the first sign of the status line
        (💤 → ⏳ → ✅), shut or open, and ``status(text, part)`` shows a gauge under the line: at work ({}), how far ({value, max}),
        none when done. ``PSWB_GIFS`` keeps component-chrome-chat.gif."""
        is_open = "document.querySelector('.ui-chrome [data-menu=chat]').open"
        modal = "(d => d.open && d.matches(':modal'))(document.querySelector('.ui-chrome [data-menu=chat] dialog'))"
        beside = "(d => d.open && !d.matches(':modal'))(document.querySelector('.ui-chrome [data-menu=chat] dialog'))"
        locked = "getComputedStyle(document.body).overflow === 'hidden'"
        held = "document.activeElement.closest('.ui-chrome [data-menu=chat] dialog') !== null"
        bubbles = "[...document.querySelectorAll('.ui-chrome .ui-chat-msg')].map(n => n.querySelector('.ui-chat-body').textContent)"
        hit = ("s => { const n = document.querySelector(s), r = n.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);"
               " return n === t || n.contains(t) }")
        with serve_pages({'gif.html': self.talk()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 560, 'height': 640})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/gif.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    cam = gif_recorder.GifCamera(page)
                    self.assertFalse(page.evaluate(is_open))
                    self.assertIsNone(page.evaluate('window.bot ?? null'))                          # nothing starts before it is opened
                    mark = "getComputedStyle(document.querySelector('.ui-chrome [data-menu=chat] > summary'), '::after').content"
                    gauge = "(b => b && !b.hidden ? [b.hasAttribute('value'), b.value, b.max] : null)(document.querySelector('.ui-chrome [data-chat-progress]'))"
                    self.assertEqual(page.evaluate(mark), '"💤"')                                   # 💤 its emoji says so while it is shut
                    self.assertIsNone(page.evaluate(gauge))
                    cam.hold(500)
                    page.click('.ui-chrome [data-menu=chat] > summary')                             # 💬 opens: the page hears it, and starts
                    page.wait_for_function(f"{mark} === '\"⏳\"'")                                  # ⏳ at work: a gauge with no number yet
                    self.assertEqual(page.evaluate(gauge), [False, 0, 1])
                    cam.hold(200)
                    page.wait_for_function("document.querySelector('.ui-chrome [data-chat-status]').textContent === '⏳ 🗣 50%'")
                    self.assertEqual(page.evaluate(gauge), [True, 1, 2])                            # … then how far
                    cam.hold(200)
                    page.wait_for_function("document.querySelector('.ui-chrome [data-chat-status]').textContent === '✅ 🗣'")
                    self.assertEqual([page.evaluate(mark), page.evaluate(gauge)], ['"✅"', None])    # ✅ done: the sign changes, the gauge goes
                    self.assertEqual(page.evaluate('window.said'), [True])
                    self.assertEqual(page.evaluate('document.activeElement.id'), 'tools-chat-input')
                    cam.hold(600)
                    page.keyboard.type('こんにちは')
                    page.keyboard.press('Enter')
                    page.wait_for_function(f"{bubbles}.includes('🗣 5 文字')")
                    cam.hold(600)
                    page.click('.ui-chrome [data-chat-say]')                                        # a chip sends its text
                    page.wait_for_function(f"{bubbles}.includes('🗣 11 文字')")
                    self.assertEqual(page.evaluate(bubbles), ['こんにちは', '🗣 5 文字', 'このページの使い方は？', '🗣 11 文字'])
                    cam.hold(700)
                    self.assertEqual([page.evaluate(modal), page.evaluate(locked)], [True, True])    # 📱 a modal sheet: the page waits behind it
                    self.assertEqual(page.evaluate("document.querySelector('.ui-chrome .ui-sheet-title').textContent"), '💬 チャット')
                    for _ in range(12):                                                             # Tab goes round inside it
                        page.keyboard.press('Tab')
                        self.assertTrue(page.evaluate(held))
                    page.mouse.click(280, 24)                                                       # a tap beside it (the backdrop) shuts it
                    page.wait_for_function('!' + is_open)
                    self.assertEqual([page.evaluate(mark), page.evaluate(locked)], ['"✅"', False])   # shut, its emoji still says it is ready
                    cam.hold(500)
                    page.click('.ui-chrome [data-menu=chat] > summary')                             # … and the conversation is still there
                    page.wait_for_function(modal)
                    self.assertEqual(len(page.evaluate(bubbles)), 4)
                    page.click('.ui-chrome [data-chat-shut]')                                       # ✖️
                    self.assertFalse(page.evaluate(is_open))
                    page.click('.ui-chrome [data-menu=chat] > summary')
                    page.wait_for_function("document.activeElement.id === 'tools-chat-input'")
                    page.keyboard.press('Escape')                                                   # Escape, from its box
                    self.assertFalse(page.evaluate(is_open))
                    page.wait_for_function('window.said.length === 6')
                    self.assertEqual(page.evaluate('window.said'), [True, False, True, False, True, False])
                    cam.hold(500)
                    page.click('#ask')                                                              # 🔗 a link to its address opens it, here
                    page.wait_for_function(is_open)
                    self.assertEqual(page.evaluate('location.hash'), '')
                    cam.hold(600)
                    page.click('.ui-chrome [data-chat-shut]')
                    page.click('#ask')                                                              # … every time
                    page.wait_for_function(is_open)
                    page.click('.ui-chrome [data-chat-shut]')
                    arrived = browser.new_page(viewport={'width': 560, 'height': 640})              # … and a page opened at it starts with it open
                    arrived.goto(origin + '/gif.html#tools-chat')
                    arrived.wait_for_function("document.querySelector('.ui-chrome [data-chat-status]').textContent === '✅ 🗣'")
                    self.assertTrue(arrived.evaluate(is_open))
                    arrived.close()
                    for width, height in ((320, 568), (390, 844), (1280, 800)):
                        page.set_viewport_size({'width': width, 'height': height})
                        page.evaluate('scrollTo(0, 0)')
                        page.click('.ui-chrome [data-menu=chat] > summary')
                        page.wait_for_function(modal if width < 960 else beside)
                        page.evaluate(f'{width} < 960 || scrollTo(0, 400)')                         # from 960px it follows the scroll
                        box = page.locator('.ui-chrome [data-menu=chat] ' + ('.ui-sheet' if width < 960 else '.ui-world-panel')).bounding_box()
                        self.assertTrue(box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= width and box['y'] + box['height'] <= height, (width, height, box))
                        self.assertGreaterEqual(box['height'], 320, (width, height))
                        for part in ('[data-chat-input]', '[data-chat-send]', '[data-chat-shut]'):   # its box, ➤ and ✖️ can be reached
                            self.assertTrue(page.evaluate(hit, '.ui-chrome ' + part), (width, height, part))
                        log = page.locator('.ui-chrome .ui-chat-log').bounding_box()                # the log takes the room that is left
                        self.assertGreaterEqual(log['height'], 96, (width, height))
                        if width < 960:                                                             # 📱 the shared sheet, at the window's foot
                            self.assertEqual([box['x'], box['width'], round(box['y'] + box['height'])], [0, width, height], (width, height))
                            self.assertTrue(page.evaluate(locked), (width, height))
                            cam.hold(900)
                        else:                                                                       # a column beside the side bar
                            side = page.locator('.ui-chrome .ui-world-side').bounding_box()
                            self.assertLessEqual(box['x'] + box['width'], side['x'], (width, height))
                            self.assertEqual([page.evaluate(locked), page.evaluate('scrollY')], [False, 400])
                            page.click('main h2')                                                   # work beside it: it stays
                            self.assertTrue(page.evaluate(is_open))
                            page.focus('.ui-chrome [data-chat-send]')                               # … and Tab leaves it for the page
                            for _ in range(4):
                                page.keyboard.press('Tab')
                            self.assertFalse(page.evaluate(held))
                            cam.hold(900)
                            page.click('.ui-chrome [data-menu=more] > summary')                     # another menu: one open at a time
                            page.wait_for_function(f'!{is_open} && !{beside}')
                            page.click('.ui-chrome [data-menu=chat] > summary')
                            page.wait_for_function(beside)
                            page.set_viewport_size({'width': 390, 'height': 844})                   # the window shrinks: still open, a sheet now
                            page.wait_for_function(modal)
                            self.assertEqual(len(page.evaluate(bubbles)), 4)
                            page.set_viewport_size({'width': width, 'height': height})              # … and grows: beside the page again
                            page.wait_for_function(beside)
                            self.assertTrue(page.evaluate(is_open))
                        page.click('.ui-chrome [data-chat-shut]')
                        page.wait_for_function(f'!{is_open}')
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chrome-chat'])['component-chrome-chat'].write_bytes(gif)
                finally:
                    browser.close()

    def test_a_chats_warm_asks_once_when_it_opens_and_runs_only_on_a_yes(self):
        """🔥 ``chat.warm({ask, run})``: nothing is asked or run while the chat is shut; the first time 💬 opens, a bot bubble asks ``ask``
        with 🔥 温める and あとで, and the box takes text meanwhile. あとで: the bubble goes, nothing runs, and the chat opens again without
        asking (for this page). On a new visit 🔥 温める runs it, once, and the bubble keeps what was chosen. ``PSWB_GIFS`` keeps
        component-chat-warm.gif."""
        bubbles = "[...document.querySelectorAll('.ui-chrome .ui-chat-msg')].map(n => n.querySelector('.ui-chat-body').textContent)"
        offer = ("(() => { const [chat] = pswbChat.bindChat(document); window.ran = 0;"
                 " chat.warm({ask: '🤖 先に読む？ 📦 約 560 MB · 📶 Wi-Fi 推奨', run: async () => { window.ran++ }}) })()")
        summary, ask = '.ui-chrome [data-menu=chat] > summary', '🤖 先に読む？ 📦 約 560 MB · 📶 Wi-Fi 推奨'
        same_row = ("(() => { const msg = document.querySelector('.ui-chrome .ui-chat-msg'), top = e => Math.round(e.getBoundingClientRect().top);"
                    " return new Set([...msg.querySelectorAll('[data-chat-warm] button, [data-chat-react]')].map(top)).size - 1 })()")
        with serve_pages({'gif.html': self.talk()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 1280, 'height': 800})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    cam = gif_recorder.GifCamera(page)
                    for label, kept, ran in (('あとで', [], 0), ('🔥 温める', [ask + ' → 🔥 温める'], 1)):
                        page.goto(origin + '/gif.html')
                        page.wait_for_selector('.ui-chrome[data-js]')
                        page.evaluate(offer)
                        self.assertEqual([page.evaluate(bubbles), page.evaluate('window.ran')], [[], 0])   # shut: nothing asked, nothing run
                        page.click(summary)                                                             # 💬 opens: a bubble asks
                        page.wait_for_function(f'{bubbles}.length === 1')
                        self.assertEqual(page.evaluate(bubbles), [ask])
                        self.assertEqual(page.evaluate(same_row), 0)                                     # 🔥 あとで 😀＋ on one row (#761)
                        page.fill('.ui-chrome [data-chat-input]', 'まだ打てる')                          # … and the box still takes text
                        cam.hold(700)
                        page.click(f'.ui-chrome [data-chat-warm] button:text-is("{label}")')
                        page.wait_for_function(f'window.ran === {ran} && !document.querySelector(".ui-chrome [data-chat-warm]")')
                        self.assertEqual(page.evaluate(bubbles), kept)
                        cam.hold(400)
                        page.click('.ui-chrome [data-chat-shut]')                                       # shut and open again: asked once only
                        page.click(summary)
                        page.wait_for_timeout(300)
                        self.assertEqual([page.evaluate(bubbles), page.evaluate('window.ran')], [kept, ran])
                    # 🌐 the offer speaks the chrome's language ({ja, en}), its own buttons too, and follows 🌐 when it changes (#761)
                    page.goto(origin + '/gif.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
                    page.locator('.ui-chrome [data-lang]').select_option('en')
                    page.keyboard.press('Escape')
                    page.evaluate(offer.replace("ask: '" + ask + "'", "ask: {ja: '" + ask + "', en: '🤖 Read it first? 📦 about 560 MB · 📶 Wi-Fi'}"))
                    page.click(summary)
                    page.wait_for_function(f'{bubbles}.length === 1')
                    self.assertEqual(page.evaluate(bubbles), ['🤖 Read it first? 📦 about 560 MB · 📶 Wi-Fi'])
                    expect(page.locator('.ui-chrome [data-chat-warm] button')).to_have_text(['🔥 Warm up', 'Later'])
                    self.assertEqual(page.evaluate(same_row), 0)
                    page.click('.ui-chrome [data-chat-shut]')
                    page.locator('.ui-chrome [data-menu="settings"] > summary').click()
                    page.locator('.ui-chrome [data-lang]').select_option('ja')
                    page.keyboard.press('Escape')
                    page.click(summary)
                    self.assertEqual(page.evaluate(bubbles), [ask])
                    expect(page.locator('.ui-chrome [data-chat-warm] button')).to_have_text(['🔥 温める', 'あとで'])
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chat-warm'])['component-chat-warm'].write_bytes(gif)
                finally:
                    browser.close()

    def test_a_table_in_a_chat_bubble_wraps_instead_of_scrolling_sideways(self):
        """📐 A bot's table (a /help of commands and what each does) fits a phone's bubble: its cells wrap, long code too, and
        nothing in the log scrolls sideways (#761)."""
        rows = ''.join(f'<tr><td>{icon}</td><td><code>{cmd}</code></td><td>{does}</td></tr>' for icon, cmd, does in (
            ('🔌', '/mcp [言葉 | TOOL 値 | TOOL {JSON} | log]', 'ページの中の MCP サーバーと話す（tools/list・tools/call。Wikipedia・PokéAPI・oEmbed・Wikidata・UniProt・GitHub）' * 2),
            ('🧷', '/olnm [ls | grep | like | show | calc | sections | net] …', '端末のワンライナー集 OLNM を動かす（探す・読む・もしかして・電卓）')))
        table = f'<table><thead><tr><th></th><th>コマンド</th><th>すること</th></tr></thead><tbody>{rows}</tbody></table>'
        with serve_pages({'gif.html': self.talk()}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    page.goto(origin + '/gif.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    page.click('.ui-chrome [data-menu=chat] > summary')
                    page.wait_for_function("document.querySelector('.ui-chrome [data-chat-send]').textContent === '📤'")
                    page.evaluate('table => pswbChat.bindChat(document, {respond: () => table})', table)
                    page.fill('.ui-chrome [data-chat-input]', '/help')
                    page.press('.ui-chrome [data-chat-input]', 'Enter')
                    page.wait_for_selector('.ui-chrome .ui-chat-bot table')
                    wide = page.evaluate("""() => [...document.querySelectorAll('.ui-chrome .ui-chat-log, .ui-chrome .ui-chat-msg, .ui-chrome .ui-chat-msg table')]
                        .filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.className || e.tagName)""")
                    self.assertEqual(wide, [])
                finally:
                    browser.close()

    def test_more_menu_links_to_an_overflowing_scroll_region_only(self):
        wide = '<span style="display:inline-block;width:2000px;height:48px">Wide content</span>'
        part = componentslib.component_parts('scroll', wide, label='Wide row', id='wide')
        body = ('<main class="ui-page"><div hidden>' + partslib.scroll_html(wide, label='Hidden row', id='hidden-row') + '</div>'
                + partslib.scroll_html('<span>Fits</span>', label='Short row', id='short-row')
                + '<p style="min-height:900px">Spacer</p><div id="wide-host">' + part['html'] + '</div></main>')
        built = pagelib.render_document(trusted_html=body + sharedlib.module_script(part['js']), title='Scroll shortcut', css=sourceslib.bundled_css())
        built = pagelib.add_part(built, componentslib.component_parts('chrome'), at='top', scope='.ui-chrome')
        with serve_pages({'scroll.html': built}) as origin:
            with sync_playwright() as playwright:
                engine = playwright.chromium.launch()
                try:
                    for width in (320, 1280):
                        for theme in ('modern', 'github-like'):
                            with self.subTest(width=width, theme=theme):
                                page = engine.new_page(viewport={'width': width, 'height': 800})
                                try:
                                    page.goto(origin + '/scroll.html')
                                    page.wait_for_selector('.ui-chrome[data-js]')
                                    page.evaluate("t => document.body.dataset.uiTheme = t", theme)
                                    page.wait_for_function("document.querySelector('#wide').closest('.ui-scroll-over') !== null")
                                    menu = page.locator('.ui-chrome [data-menu="more"]')
                                    jump = menu.locator('[data-scroll-region]')
                                    page.evaluate("document.querySelector('#wide-host').hidden = true")
                                    menu.locator('summary').click()
                                    expect(jump).to_be_hidden()
                                    menu.locator('summary').click()
                                    page.evaluate("document.querySelector('#wide-host').hidden = false")
                                    menu.locator('summary').click()
                                    expect(menu.locator('[data-scroll="top"]')).to_have_text('🔝')
                                    expect(menu.locator('[data-scroll="bottom"]')).to_have_text('🔚')
                                    expect(jump).to_be_visible()
                                    jump.click()
                                    region = page.locator('#wide')
                                    expect(region).to_be_focused()
                                    expect(menu).not_to_have_attribute('open', '')
                                    region.press('End')
                                    self.assertGreater(region.evaluate('e => e.scrollLeft'), 0)
                                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth'), 0)
                                    region.press('Home')
                                    self.assertEqual(region.evaluate('e => e.scrollLeft'), 0)
                                finally:
                                    page.close()
                finally:
                    engine.close()

    def test_the_chrome_and_the_doors_foot_follow_from_page_to_page(self):
        with serve_pages(self.pages()) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 560, 'height': 480})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/gif.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    cam = gif_recorder.GifCamera(page)
                    clock = page.locator('.ui-chrome [data-clock]')
                    first = clock.inner_text()
                    self.assertRegex(first, r'^\d\d:\d\d:\d\d$')
                    page.wait_for_function("t => document.querySelector('.ui-chrome [data-clock]').textContent !== t", arg=first, timeout=3000)
                    self.assertEqual(page.evaluate('Object.keys(localStorage)'), [])
                    cam.hold(600)
                    page.click('.ui-chrome [data-menu="spots"] > summary')                     # 🗒️ this page, then its sections
                    rows = page.locator('.ui-chrome .ui-world-spots')
                    self.assertEqual([t.replace('\n', '') for t in rows.locator('a').all_inner_texts()], ['📍🎞 GIF', 'えらぶ', 'ならべる', 'つくる'])
                    rows.locator('li', has_text='つくる').locator('.ui-world-star').click()
                    page.evaluate("for (const on of [true, false, true]) document.dispatchEvent(new CustomEvent('ui-chrome-fav', "
                                  "{detail: {href: '#gif-spot-demo', label: '🎞 GIF › 見本', on}}))")   # ⭐ a place the page stars itself
                    self.assertEqual(page.locator('.ui-chrome .ui-world-favs a').all_text_contents(), ['🎞 GIF › つくる', '🎞 GIF › 見本'])
                    page.evaluate("document.dispatchEvent(new CustomEvent('ui-chrome-fav', {detail: {href: '#gif-spot-demo', label: '', on: false}}))")
                    cam.hold(700)
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    page.select_option('.ui-chrome [data-lang]', 'en')
                    self.assertEqual(page.get_attribute('.ui-chrome .ui-world-home', 'aria-label'), 'Home')
                    self.assertEqual(page.get_attribute('.ui-chrome [data-menu="tool"] > summary', 'title'), 'Parallel cities')
                    cam.hold(700)
                    self.assertRegex(page.locator('.ui-door-size').inner_text(), r'^📦 \d+ KB$')
                    page.locator('.ui-door-foot [data-door-select]').select_option(label='🌊 Flow')   # 🚪 to the next page
                    page.wait_for_url('**/flow.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    cam.hold(600)
                    self.assertEqual(page.get_attribute('.ui-chrome .ui-world-home', 'aria-label'), 'Home')   # 🌐 followed
                    page.click('.ui-chrome [data-menu="favorites"] > summary')
                    self.assertEqual(page.locator('.ui-chrome .ui-world-favs a').all_inner_texts(), ['🎞 GIF › つくる'])   # ⭐ followed
                    self.assertEqual(page.locator('.ui-chrome .ui-world-favs .ui-world-star').get_attribute('aria-label'), 'Favorite: 🎞 GIF › つくる')
                    kept = page.evaluate('JSON.parse(localStorage.getItem("ui-chrome:tools-chrome"))')
                    self.assertEqual(kept, {'fav': [{'href': '/gif.html#tools-chrome-part-3', 'label': '🎞 GIF › つくる'}], 'lang': 'en'})
                    cam.hold(800)
                    page.locator('.ui-chrome .ui-world-favs a').click()                            # ⭐ leads to the section
                    page.wait_for_url('**/gif.html#tools-chrome-part-3')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertLess(page.evaluate("document.querySelector('#tools-chrome-part-3').getBoundingClientRect().top"), 240)
                    page.goto(origin + '/gif.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    page.click('.ui-chrome [data-menu="more"] > summary')
                    page.click('.ui-chrome [data-scroll="bottom"]')                               # ⋯ ⬇️
                    page.wait_for_function('() => scrollY + innerHeight >= document.documentElement.scrollHeight - 1')
                    cam.hold(700)
                    page.evaluate("""() => new Promise(done => { const f = document.createElement('iframe');   // 🖼️ a preview the page shows
                        f.setAttribute('sandbox', 'allow-same-origin'); f.style.cssText = 'display:block;width:100%;height:1600px;border:0';
                        f.srcdoc = '<h2 id="frame-one">枠の一</h2><p style="height:1200px"></p><h3 id="frame-two">枠の二</h3><h4>名なし</h4>';
                        f.onload = done; document.querySelector('main').append(f); scrollTo(0, 0) })""")
                    page.click('.ui-chrome [data-menu="spots"] > summary')                     # 🗒️ reads again as it opens
                    expect(rows.locator('a').last).to_have_text('枠の二')
                    texts = [t.replace('\n', '') for t in rows.locator('a').all_inner_texts()]
                    self.assertEqual(texts[-2:], ['枠の一', '枠の二'])                             # its headings with an id, after the page's own
                    self.assertLess(texts.index('つくる'), texts.index('枠の一'))
                    self.assertEqual(rows.locator('li', has_text='枠の二').locator('.ui-world-star').count(), 0)   # no ☆: a preview comes and goes
                    rows.locator('a', has_text='枠の二').click()
                    self.assertFalse(page.evaluate("document.querySelector('.ui-chrome [data-menu=spots]').open"))
                    page.wait_for_function("""() => { const f = document.querySelector('main iframe'), h = f.contentDocument.getElementById('frame-two');
                        const top = f.getBoundingClientRect().top + h.getBoundingClientRect().top; return top >= -1 && top < innerHeight }""")
                    self.assertTrue(page.evaluate("location.hash !== '#frame-two'"))                # the page's own address stays
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-chrome'])['component-chrome'].write_bytes(gif)
                    for width, height in ((320, 568), (390, 844), (968, 800), (1000, 800), (1104, 800), (1280, 800)):   # the page keeps its width, the foot its row
                        page.set_viewport_size({'width': width, 'height': height})
                        page.goto(origin + '/gif.html')
                        page.wait_for_selector('.ui-chrome[data-js]')
                        self.assertEqual(page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth'), 0, width)
                        self.assertEqual(page.evaluate("getComputedStyle(document.querySelector('.ui-chrome .ui-world-side')).position"),
                                         'fixed' if width >= 960 else 'static')
                        foot = page.locator('.ui-door-foot').bounding_box()
                        self.assertEqual((foot['x'], round(foot['width']), round(foot['y'] + foot['height'])), (0, width, height))
                        column, side = page.locator('.ui-page').first.bounding_box(), page.locator('.ui-chrome .ui-world-side').bounding_box()
                        if width >= 960:                                                            # its column ends before the side bar, and is centred where that leaves room
                            self.assertLessEqual(column['x'] + column['width'], side['x'], (width, column, side))
                            self.assertAlmostEqual(column['x'], max(0, min((width - 960) / 2, width - 72 - 960)), delta=1, msg=(width, column))
                        else:
                            self.assertEqual((column['x'], column['width']), (0, width))
                        page.click('.ui-chrome [data-menu="spots"] > summary')
                        box = page.locator('.ui-chrome [data-menu="spots"] .ui-world-panel').bounding_box()
                        self.assertTrue(box['x'] >= 0 and box['x'] + box['width'] <= width and box['y'] + box['height'] <= height, (width, box))
                        if width >= 960:                                                            # ⚙️ in the header opens beside the side bar,
                            page.click('.ui-chrome .ui-world-tools [data-menu="settings"] > summary')   # … so 🗒️ under it can still be pressed
                            panel = page.locator('.ui-chrome .ui-world-tools [data-menu="settings"] .ui-world-panel').bounding_box()
                            side = page.locator('.ui-chrome .ui-world-side').bounding_box()
                            self.assertLessEqual(panel['x'] + panel['width'], side['x'], (width, panel, side))
                            page.click('.ui-chrome [data-menu="spots"] > summary')
                            self.assertTrue(page.evaluate("document.querySelector('.ui-chrome [data-menu=spots]').open"))
                finally:
                    browser.close()


    def test_a_choice_in_settings_reaches_the_page_and_the_colors_follow_to_the_next(self):
        """🧾 a choice row of ⚙️ (a page's notation) tells the page the value; 🎨 picked on one page is the colors of the next one, and
        "this page's own" there is its own look again (pageTheme's contract: data-ui-theme-page)."""
        notation = {'label': '🧾 Notation', 'key': 'mode', 'options': [{'label': 'Modern', 'value': 'modern'}, {'label': 'JSON', 'value': 'json'}]}
        listen = ("<script>document.addEventListener('ui-chrome-action',e=>{document.body.dataset.heard=e.detail.key+'='+e.detail.value;"
                  "document.body.dataset.uiThemePage=e.detail.value==='json'?'github-like':'modern';"
                  "if(document.body.dataset.uiThemeChosen===undefined)document.body.dataset.uiTheme=document.body.dataset.uiThemePage})</script>")
        def page(spec, script=''):
            built = pagelib.render_document(trusted_html='<main class="ui-page"><h1>P</h1></main>' + script, title='P', css=sourceslib.bundled_css())
            return pagelib.add_part(built, componentslib.component_parts('chrome', spec), at='top', scope='.ui-chrome')
        with serve_pages({'top.html': page({'settings': [notation]}, listen), 'tool.html': page({})}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page_ = browser.new_page()
                    errors = []
                    page_.on('pageerror', lambda error: errors.append(str(error)))
                    page_.goto(origin + '/top.html')
                    page_.wait_for_selector('.ui-chrome[data-js]')
                    page_.click('.ui-chrome [data-menu="settings"] > summary')
                    page_.select_option('.ui-chrome [data-chrome-choice="mode"]', 'json')
                    self.assertEqual(page_.evaluate('[document.body.dataset.heard, document.body.dataset.uiTheme]'), ['mode=json', 'github-like'])
                    page_.select_option('.ui-chrome [data-ui-theme-switch]', 'green')                  # 🎨 the visitor's colors win
                    page_.select_option('.ui-chrome [data-chrome-choice="mode"]', 'modern')
                    self.assertEqual(page_.evaluate('document.body.dataset.uiTheme'), 'green')
                    page_.goto(origin + '/tool.html')                                                   # the next page of the site
                    page_.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual(page_.evaluate('document.body.dataset.uiTheme'), 'green')
                    page_.click('.ui-chrome [data-menu="settings"] > summary')
                    self.assertEqual(page_.input_value('.ui-chrome [data-ui-theme-switch]'), 'green')
                    page_.select_option('.ui-chrome [data-ui-theme-switch]', '')                       # 🎨 its own again, there and back
                    page_.goto(origin + '/top.html')
                    page_.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual(page_.evaluate('document.body.dataset.uiTheme'), 'modern')
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


    def test_the_header_saves_this_page_as_markdown_html_and_json_and_takes_the_json_back(self):
        """💾 on any page: what is shown as Markdown, the page as HTML, both and the registered state as JSON; 📂 takes that JSON
        back and no other; a page's own format is its own to answer, and its row hears what is shown (title, Markdown, blocks).
        Files are made in the page; nothing is requested. ``PSWB_GIFS`` keeps header-save.gif."""
        body = ('<main class="ui-page"><h1>巻物 &amp; <em>Scroll</em></h1><p>A <strong>bold</strong> word, <code>a`b</code> and '
                '<a href="docs/x.html">a link</a>.<br>Next line *kept*.</p><p hidden>secret</p>'
                '<ul><li>one<ul><li>inner</li></ul></li><li><input type="checkbox" checked> done</li></ul><ol><li>first</li><li>second</li></ol>'
                '<table><thead><tr><th>名前</th><th>値</th></tr></thead><tbody><tr><td>a|b</td><td>1</td></tr><tr><td>c</td></tr></tbody></table>'
                '<pre><code class="language-python">def f():\n    return "```"</code></pre><blockquote><p>quoted</p></blockquote>'
                '<math><mfrac><mi>a</mi><mi>b</mi></mfrac></math><p><img src="pic.png" alt="絵"> <canvas aria-label="図"></canvas></p>'
                '<details open><summary>More</summary><p>inside</p></details><textarea>typed &lt;here&gt;</textarea>'
                '<p id="io"><label id="wrap">JUnit <input id="junit" type="file" accept=".xml,text/xml" multiple data-chrome-io="🧾 JUnit"></label>'
                '<label id="for" for="one">One</label><input id="one" type="file" accept=".txt" data-chrome-io="📃 TXT">'
                '<button id="csv" type="button" disabled data-chrome-io="🧮 CSV">CSV</button></p>'
                '<script>document.addEventListener("ui-chrome-action",e=>{document.body.dataset.asked=e.detail.key;document.body.dataset.heard=JSON.stringify(e.detail)});'
                'document.getElementById("junit").addEventListener("change",async e=>{document.body.dataset.files=JSON.stringify(await Promise.all([...e.target.files].map(async f=>[f.name,await f.text()])));'
                'document.getElementById("csv").disabled=false});document.getElementById("csv").addEventListener("click",()=>{document.body.dataset.pressed="csv"})</script></main>')
        built = pagelib.render_document(trusted_html=body, title='P / "save"?', css=sourceslib.bundled_css())
        keys, scope, foreign = ['pswb-theme', 'ui-world:village'], 'save-test', 'other-project:draft'
        spec = {'spell': {'scope': scope, 'keys': keys}, 'save': [{'label': '🎼 MIDI', 'key': 'midi'}]}
        menu = '.ui-chrome [data-menu="save"] > summary'
        stored = "() => Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))"
        with serve_pages({'top.html': pagelib.add_part(built, componentslib.component_parts('chrome', spec), at='top', scope='.ui-chrome')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors, asked = [], []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('request', lambda request: asked.append(request.url))
                    page.goto(origin + '/top.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    page.wait_for_load_state('networkidle')
                    asked.clear()                                                                        # from here on: only what 💾 itself asks for
                    page.evaluate("localStorage.setItem('pswb-theme','green');localStorage.setItem('ui-world:village', JSON.stringify({gold: 65}))")
                    page.evaluate("key => localStorage.setItem(key,'foreign draft')", foreign)
                    kept = {'pswb-theme': 'green', 'ui-world:village': '{"gold":65}'}
                    self.assertEqual(page.locator('.ui-chrome [data-menu="save"] [data-save]').evaluate_all("rows => rows.map(a => a.dataset.save)"), ['markdown', 'html', 'json'])

                    def save(kind):
                        page.click(menu)
                        with page.expect_download() as download:
                            page.click(f'.ui-chrome [data-save="{kind}"]')
                        return download.value.suggested_filename, Path(download.value.path()).read_text(encoding='utf-8')

                    name, markdown = save('markdown')
                    self.assertEqual(name, 'P save.md')                                                  # a file name any system takes
                    head, shown = re.fullmatch(r'# P / "save"\?\n\n> (\S+) · \S+\n\n(.*)\n', markdown, re.S).groups()
                    self.assertEqual(head, origin + '/top.html')
                    self.assertEqual(shown, '\n\n'.join((
                        '# 巻物 & *Scroll*',
                        'A **bold** word, `aˋb` and [a link](' + origin + '/docs/x.html).  \nNext line \\*kept\\*.',
                        '- one\n  - inner\n- [x] done',
                        '1. first\n2. second',
                        '| 名前 | 値 |\n| --- | --- |\n| a\\|b | 1 |\n| c |   |',
                        '````python\ndef f():\n    return "```"\n````',
                        '> quoted',
                        '`ab`',
                        '![絵](' + origin + '/pic.png) [図]',
                        '**More**',
                        'inside',
                        'typed <here>')))
                    self.assertNotIn('secret', markdown)
                    self.assertNotIn('📜', markdown)                                                    # what the page shows, not what the browser keeps
                    name, text = save('json')
                    saved = json.loads(text)
                    self.assertEqual((name, saved['schema'], saved['title'], saved['url'], saved['markdown']), ('P save.json', 'pswb-page-save/1', 'P / "save"?', origin + '/top.html', shown))
                    self.assertEqual((saved['state'], 'spell' in saved), ({'scope': scope, '📜': kept}, False))
                    name, html = save('html')
                    self.assertTrue(name == 'P save.html' and html.startswith('<!doctype html>\n<html') and f'<head><base href="{origin}/top.html">' in html)
                    self.assertTrue('<h1>巻物 &amp; <em>Scroll</em></h1>' in html and 'data-menu="save" open' not in html)
                    cam = gif_recorder.GifCamera(page)
                    page.click(menu)
                    cam.hold(400)
                    page.click('.ui-chrome [data-menu="save"] [data-chrome-action="midi"]')             # the page's own format: the page answers
                    page.wait_for_function("document.body.dataset.asked === 'midi'")
                    cam.hold(400)
                    heard = json.loads(page.evaluate("document.body.dataset.heard"))                     # 🧱 and it hears what is shown
                    self.assertEqual(sorted(heard), ['blocks', 'key', 'markdown', 'saved', 'title'])
                    told = markdown[len('# P / "save"?\n\n'):-1].replace(re.search(r' · (\S+)', markdown)[1], heard['saved'], 1)
                    self.assertEqual((heard['title'], heard['markdown']), ('P / "save"?', told))         # the Markdown file, without its title line
                    self.assertEqual(heard['blocks'], viewslib.markdown_blocks(told))                          # read as Python reads it
                    self.assertEqual([b['kind'] for b in heard['blocks']][:4], ['quote', 'heading', 'text', 'item'])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b'GIF89a'))
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['header-save'])['header-save'].write_bytes(gif)
                    self.assertEqual([url for url in asked if not url.startswith('blob:')], [])       # files made in the page: nothing asked of the network

                    # 📂 💾 the page's own way in and out moved into the header: its controls are out of sight, and the rows work them
                    self.assertEqual(page.evaluate("[...document.querySelectorAll('.ui-chrome [data-menu=open] input[type=file]')].map(i => [i.closest('label').textContent, i.accept, i.multiple])"),
                                     [['🧾 JSON', '.json,.toon,application/json', False], ['🧾 JUnit', '.xml,text/xml', True], ['📃 TXT', '.txt', False]])
                    self.assertFalse(page.evaluate("document.querySelector('.ui-chrome [data-menu=open]').hidden"))
                    self.assertEqual(page.evaluate("['wrap', 'for', 'one', 'csv'].map(id => getComputedStyle(document.getElementById(id)).display)"), ['none'] * 4)
                    self.assertEqual(page.evaluate("document.querySelectorAll('.ui-chrome [data-menu=save] input[type=file]').length"), 0)
                    rows = "[...document.querySelectorAll('.ui-chrome [data-menu=save] [data-chrome-io-row] button')].map(a => a.textContent)"
                    page.click(menu)
                    page.wait_for_function("document.querySelector('.ui-chrome [data-menu=save]').open")
                    self.assertEqual(page.evaluate(rows), [])                                           # 🧮 not ready: no row yet
                    page.click('.ui-chrome [data-menu="open"] > summary')
                    with page.expect_file_chooser() as chooser:
                        page.click('.ui-chrome [data-menu="open"] label:has-text("🧾 JUnit")')
                    self.assertTrue(chooser.value.is_multiple())
                    chooser.value.set_files([{'name': 'a.xml', 'mimeType': 'text/xml', 'buffer': b'<testsuite name="a"/>'}, {'name': 'b.xml', 'mimeType': 'text/xml', 'buffer': '<testsuite name="巻物"/>'.encode()}])
                    page.wait_for_function("document.body.dataset.files")                              # the page's own input heard its change
                    self.assertEqual(json.loads(page.evaluate("document.body.dataset.files")), [['a.xml', '<testsuite name="a"/>'], ['b.xml', '<testsuite name="巻物"/>']])
                    self.assertFalse(page.evaluate("document.querySelector('.ui-chrome [data-menu=open]').open"))
                    page.click(menu)                                                                     # 💾 as the page is now: its save became possible
                    page.wait_for_function(rows + ".length === 1")                                       # (the menu looks again when it opens)
                    self.assertEqual(page.evaluate(rows), ['🧮 CSV'])
                    page.click('.ui-chrome [data-menu="save"] [data-chrome-io-row] button')
                    self.assertEqual(page.evaluate("[document.body.dataset.pressed, document.querySelector('.ui-chrome [data-menu=save]').open]"), ['csv', False])
                    # 📋 Copies go to 💾 too, below the files: a declared text source needs no button or listener in the consumer (it copies the
                    # current value, not the initial DOM text, and stays in place); a link leaves for 🔗 + 📋 (its address); a button leaves and
                    # its row presses it; a twin leaves. 🕘 keeps what was copied (pswb-copied), newest first, through a reload; 🧹 forgets it.
                    page.context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=origin)
                    page.evaluate("""() => { document.querySelector('main').insertAdjacentHTML('beforeend',
                        '<textarea id="copy-source" data-chrome-copy="Markdown">initial</textarea>'
                        + '<pre data-chrome-copy="JSON">{&quot;a&quot;:1}</pre>'
                        + '<textarea hidden data-chrome-copy="Hidden">secret</textarea>'
                        + '<textarea disabled data-chrome-copy="Disabled">disabled</textarea>'
                        + '<input type="password" data-chrome-copy="Password" value="secret">'
                        + '<a id="copy-link" href="https://example.com/a?b=1" data-chrome-copy="Example">Open example</a>'
                        + '<button id="copy-button" type="button" data-chrome-copy="Point">Copy the point</button>'
                        + '<button id="twin" type="button" data-chrome-twin>Copy the example address</button>'
                        + '<a id="share-link" href="https://example.com/?lat=1" data-chrome-copy="Map point" data-chrome-share>Open the map point</a>');
                      document.getElementById('copy-button').addEventListener('click', async () => { await navigator.clipboard.writeText('point-link');
                        document.dispatchEvent(new CustomEvent('pswb-copied', {detail: {text: 'point-link'}})) }); }""")
                    share_menu = '.ui-chrome [data-menu="more"]'                                       # ⋯ a copy marked data-chrome-share is listed there, above the address and the quote
                    page.click(share_menu + ' > summary')
                    page.wait_for_function("document.querySelector('.ui-chrome [data-menu=more]').open")
                    expect(page.locator(share_menu + ' [data-chrome-io-row] > li > button:not([class])')).to_have_text(['🔗 Map point'])
                    self.assertEqual(page.locator(share_menu + ' .ui-world-rows').first.locator('button').first.inner_text(), '🔗 Map point')
                    self.assertEqual(page.evaluate("getComputedStyle(document.getElementById('share-link')).display"), 'none')
                    clip_menu = '.ui-chrome [data-menu="clip"]'
                    copies = clip_menu + ' [data-chrome-io-row]:has([data-chrome-copy-row]) > li > button:not([class])'
                    page.click(clip_menu + ' > summary')                                                 # 📋 beside 💾; opening it reads the page as it is now
                    page.wait_for_function("document.querySelector('.ui-chrome [data-menu=clip]').open")
                    expect(page.locator(copies)).to_have_text(['📋 Markdown', '📋 JSON', '🔗 Example', '📋 Point'])
                    self.assertEqual(page.locator(clip_menu + ' [data-share-quote]').count(), 0)          # 📤 is inside ⋯
                    self.assertTrue(page.locator('#copy-source').is_visible())
                    self.assertEqual(page.evaluate("['copy-link', 'copy-button', 'twin'].map(id => getComputedStyle(document.getElementById(id)).display)"), ['none'] * 3)
                    said = "document.querySelector('.ui-chrome [data-clip-said]').textContent"
                    held = f"[...document.querySelectorAll('{clip_menu} [data-clip-held] button')].map(a => a.title)"
                    text = "巻物 <raw>\n  **edited**"
                    page.evaluate("(text) => { document.getElementById('copy-source').value = text }", text)
                    copy_rows = page.locator(copies)
                    copy_rows.nth(0).click()
                    page.wait_for_function(said + " === '📋 ✅'")
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), text)
                    copy_rows.nth(1).click()
                    page.wait_for_function(held + ".length === 2")
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), '{"a":1}')
                    page.click(clip_menu + ' [data-chrome-io-row] button.ui-chrome-clip-copy')            # 📋 beside 🔗: the link's address
                    page.wait_for_function(held + ".length === 3")
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), 'https://example.com/a?b=1')
                    copy_rows.nth(3).click()                                                             # the page's own button copies
                    page.wait_for_function(held + ".length === 4")
                    self.assertEqual(page.evaluate(held), ['point-link', 'https://example.com/a?b=1', '{"a":1}', text])
                    page.locator(clip_menu + ' [data-clip-held] button').nth(3).click()                       # 🕘 copied again: back on top, not twice
                    page.wait_for_function(held + "[0] === " + json.dumps(text))
                    self.assertEqual(page.evaluate(held), [text, 'point-link', 'https://example.com/a?b=1', '{"a":1}'])
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), text)
                    self.assertEqual(page.evaluate("location.pathname"), '/top.html')                    # nothing opened or left
                    kept_now = [text, 'point-link', 'https://example.com/a?b=1', '{"a":1}']
                    self.assertEqual(json.loads(page.evaluate("localStorage.getItem('pswb-clip')")), kept_now)     # 🕘 kept in this browser
                    with page.context.expect_page() as opened:                                           # another load of the page (the same browser)
                        page.evaluate("window.open(location.href)")
                    again = opened.value
                    again.wait_for_function(held + ".length === 4")
                    self.assertEqual(again.evaluate(held), kept_now)                                     # what was copied is there after a load
                    again.close()
                    page.click(clip_menu + ' [data-clip-clear]')
                    self.assertEqual(page.evaluate(held), [])
                    self.assertIsNone(page.evaluate("localStorage.getItem('pswb-clip')"))                # 🧹 lets it go
                    self.assertTrue(page.evaluate(f"document.querySelector('{clip_menu} [data-clip-clear]').hidden"))
                    page.evaluate("""() => { Object.defineProperty(navigator, 'clipboard', {configurable: true,
                        value: {writeText: async () => { throw Error('denied') }}}); document.execCommand = () => false; }""")
                    copy_rows.nth(0).click()
                    page.wait_for_function(said + " === '📋 ⚠️'")
                    self.assertEqual(page.input_value('#copy-source'), text)
                    self.assertEqual(page.evaluate(held), [])                                            # refused: nothing kept
                    # ✏️ 🕘 what is typed into the page's fields, once it changes: a bare autocomplete="off" (a search box) is kept;
                    # a one-time code, a card, a new password (any token, any case) and a data-chrome-private field are not
                    page.evaluate("""() => { document.querySelector('main').insertAdjacentHTML('beforeend',
                        '<input id="typed-off" type="search" autocomplete="off"><input id="typed-plain">'
                        + '<input id="typed-otp" autocomplete="one-time-code"><input id="typed-card" autocomplete="section-pay cc-number">'
                        + '<input id="typed-new" type="text" autocomplete="NEW-PASSWORD"><div data-chrome-private><input id="typed-private" autocomplete="off"></div>') }""")
                    for field, value in (('typed-otp', '123456'), ('typed-card', '4242'), ('typed-new', 'pw'), ('typed-private', 'mine'), ('typed-plain', 'plain'), ('typed-off', '検索語')):
                        page.fill('#' + field, value)
                        page.dispatch_event('#' + field, 'change')
                    page.wait_for_function(held + ".length === 2")
                    self.assertEqual(page.evaluate(held), ['検索語', 'plain'])
                    page.evaluate(f"document.querySelector('{clip_menu} [data-clip-clear]').click()")
                    self.assertEqual(page.evaluate(held), [])
                    self.assertEqual([url for url in asked if not url.startswith('blob:')], [])
                    page.click(menu)
                    take = lambda data: page.set_input_files('.ui-chrome [data-save-load]', {'name': 'save.json', 'mimeType': 'application/json', 'buffer': json.dumps(data).encode()})
                    page.evaluate("keys => keys.forEach(key => localStorage.removeItem(key))", keys)
                    for wrong in ({**saved, 'schema': 'other/1'}, {**saved, 'state': {'scope': 'elsewhere', '📜': kept}},
                                  {**saved, 'state': {'scope': scope, '📜': {**kept, foreign: 'x'}}}, {**saved, 'state': {'scope': scope, '📜': {'pswb-theme': 1}}}, 'text'):
                        take(wrong)
                        page.wait_for_function("document.querySelector('.ui-chrome [data-open-said]').textContent.startsWith('📂 ⚠️')")
                        self.assertEqual(page.evaluate(stored), {foreign: 'foreign draft'})             # refused whole: nothing written
                        page.evaluate("document.querySelector('.ui-chrome [data-open-said]').textContent = ''")
                    with page.expect_navigation():
                        take(saved)                                                                      # 📂 its own save: back, then the page starts again
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertEqual(page.evaluate(stored), {**kept, foreign: 'foreign draft'})
                    self.assertEqual(page.evaluate("document.body.dataset.uiTheme"), 'green')
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_artifact_formats_switch_without_site_snapshot_or_spell_payload(self):
        views = {
            "image": '<main>Image</main>' + chromelib.chrome_rows_script({"page_formats": [],
                "open": [{"label": "Clipboard", "key": "clipboard", "native": True}],
                "save": [{"label": "Base64", "key": "base64", "native": True}, {"label": "Deck JSON", "key": "json", "native": True}]}),
            "document": '<main>Document</main>' + chromelib.chrome_rows_script({"page_formats": ["markdown"],
                "save": [{"label": "Word", "key": "docx"}]}),
            "file": '<main><label>TXT<input id="artifact-file" type="file" data-chrome-io="TXT" accept=".txt"></label></main>',
            "empty": '<main><input type="file" data-chrome-io="Disabled" disabled></main>',
        }
        body = "".join(f'<section id="{name}" hidden>{page}</section>' for name, page in views.items())
        body += """<script>
function show(name){for(const section of document.querySelectorAll('section'))section.hidden=section.id!==name;
 document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name,root:document.getElementById(name)}}))}
document.addEventListener('ui-chrome-action',e=>{window.heard=e.detail});
</script>"""
        built = pagelib.render_document(trusted_html=body, title="Artifacts", css=sourceslib.bundled_css())
        spec = chromelib.chrome_hosting({"page_formats": [], "spell": {"scope": "test", "keys": ["secret-settings"]}}, views=views)
        built = pagelib.add_part(built, componentslib.component_parts("chrome", spec), at="top", scope=".ui-chrome")
        with serve_pages({"screen.html": built}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (320, 1280):
                        page = browser.new_page(viewport={"width": width, "height": 848})
                        page.goto(origin + "/screen.html")
                        page.wait_for_selector(".ui-chrome[data-js]")
                        page.evaluate("localStorage.setItem('secret-settings','must not export');show('image')")
                        page.click('.ui-chrome [data-menu="open"] > summary')
                        page.click('.ui-chrome [data-chrome-action="clipboard"]')
                        self.assertEqual(page.evaluate("heard.key"), "clipboard")
                        page.click('.ui-chrome [data-menu="save"] > summary')
                        self.assertEqual(page.locator('.ui-chrome [data-save]:visible').count(), 0)
                        page.click('.ui-chrome [data-chrome-action="base64"]')
                        self.assertEqual(sorted(page.evaluate("Object.keys(heard)")), ["key", "saved", "title"])
                        page.evaluate("show('document')")
                        self.assertFalse(page.locator('.ui-chrome [data-menu="open"]').is_visible())
                        page.click('.ui-chrome [data-menu="save"] > summary')
                        self.assertEqual(page.locator('.ui-chrome [data-save]:visible').evaluate_all("rows=>rows.map(a=>a.dataset.save)"), ["markdown"])
                        self.assertEqual(page.locator('.ui-chrome [data-chrome-action="base64"]').count(), 0)
                        page.click('.ui-chrome [data-chrome-action="docx"]')
                        page.wait_for_function("heard.key === 'docx'")
                        self.assertNotIn("must not export", page.evaluate("JSON.stringify(heard)"))
                        self.assertNotIn("secret-settings", page.evaluate("JSON.stringify(heard)"))
                        page.evaluate("show('file')")
                        opening = page.locator('.ui-chrome [data-menu="open"]')
                        self.assertTrue(opening.is_visible())
                        self.assertFalse(page.locator('.ui-chrome [data-menu="save"]').is_visible())
                        opening.locator(':scope > summary').click()
                        self.assertTrue(opening.locator('label.ui-chrome-load').is_visible())
                        self.assertFalse(opening.locator('input[type=file]').is_visible())
                        with page.expect_file_chooser() as chooser:
                            opening.locator('label.ui-chrome-load').click()
                        chooser.value.set_files([{"name": "probe.txt", "mimeType": "text/plain", "buffer": b"declared artifact"}])
                        self.assertEqual(page.locator('#artifact-file').evaluate("async e => await e.files[0].text()"), "declared artifact")
                        page.evaluate("show('empty')")
                        self.assertFalse(opening.is_visible())
                        self.assertFalse(page.locator('.ui-chrome [data-menu="save"]').is_visible())
                        self.assertEqual(page.locator('[data-spell-config]').count(), 1)
                        page.close()
                finally:
                    browser.close()


    def test_artifact_spell_menus_follow_the_view_and_restore_only_its_owner(self):
        import pysaiyanweboo as ui

        world = {"scope": "adventure", "keys": ["hero", "world"]}
        song = {"scope": "song", "keys": ["song-draft"]}
        settings = {"scope": "settings", "keys": ["theme-test"]}
        views = {
            "world": "<main>World</main>" + chromelib.chrome_rows_script({"page_formats": [], "artifact_spell": world}),
            "song": "<main>Song</main>" + chromelib.chrome_rows_script({"page_formats": [], "artifact_spell": song}),
            "empty": "<main>Empty</main>",
        }
        body = "".join(f'<section id="{name}" hidden>{markup}</section>' for name, markup in views.items())
        body += """<script>
function show(name){for(const section of document.querySelectorAll('section'))section.hidden=section.id!==name;
 document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name,root:document.getElementById(name)}}))}
</script>"""
        built = pagelib.render_document(trusted_html=body, title="Artifacts", css=sourceslib.bundled_css())
        spec = chromelib.chrome_hosting({"page_formats": [], "spell": settings}, views=views)
        built = pagelib.add_part(built, componentslib.component_parts("chrome", spec), at="top", scope=".ui-chrome")
        with serve_pages({"screen.html": built}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (320, 1280):
                        for theme in ("light", "dark"):
                            with self.subTest(width=width, theme=theme):
                                page = browser.new_page(viewport={"width": width, "height": 848}, color_scheme=theme)
                                page.goto(origin + "/screen.html")
                                page.wait_for_selector(".ui-chrome[data-js]")
                                page.evaluate("""() => {for(const [key,value] of Object.entries({
                                  hero:'hero-original',world:'world-original','song-draft':'song-original','theme-test':'theme-original'}))
                                  localStorage.setItem(key,value);show('world')}""")
                                save = page.locator('.ui-chrome [data-menu="save"]')
                                opening = page.locator('.ui-chrome [data-menu="open"]')
                                save.locator(':scope > summary').click()
                                panel = save.locator('[data-artifact-spell]')
                                panel.locator('summary').click()
                                expect(panel.locator('[data-spell-kinds]')).to_have_value("64")
                                panel.locator('[data-spell-kinds]').select_option("kana")
                                panel.locator('[data-spell="write"]').click()
                                expect(panel.locator('[data-spell-said]')).to_have_text('📜 2')
                                spell = panel.locator('[data-spell-text]').input_value()
                                self.assertEqual(partslib.save_state(spell, "kana"), {
                                    "scope": "adventure", "📜": {"hero": "hero-original", "world": "world-original"}})
                                page.evaluate("show('song')")
                                self.assertEqual(save.locator('[data-artifact-spell]').count(), 1)
                                if not opening.evaluate("el => el.open"):
                                    opening.locator(':scope > summary').click()
                                panel = opening.locator('[data-artifact-spell]')
                                panel.locator('summary').click()
                                panel.locator('[data-spell-text]').fill(spell)
                                panel.locator('[data-spell="cast"]').click()
                                expect(panel.locator('[data-spell-said]')).to_contain_text('⚠️')
                                self.assertEqual(page.evaluate("localStorage.getItem('song-draft')"), "song-original")
                                page.evaluate("show('empty')")
                                self.assertFalse(save.is_visible())
                                self.assertFalse(opening.is_visible())
                                self.assertEqual(page.locator('[data-artifact-spell]').count(), 0)
                                self.assertEqual(page.locator('[data-menu="settings"] [data-spell-config]').count(), 1)
                                page.evaluate("show('world');localStorage.setItem('hero','hero-changed')")
                                opening.locator(':scope > summary').click()
                                panel = opening.locator('[data-artifact-spell]')
                                panel.locator('summary').click()
                                forged = partslib.save_text({"scope": "adventure", "📜": {"hero": "bad", "song-draft": "bad"}}, 64)
                                panel.locator('[data-spell-text]').fill(forged)
                                panel.locator('[data-spell="cast"]').click()
                                expect(panel.locator('[data-spell-said]')).to_contain_text('⚠️')
                                self.assertEqual(page.evaluate("localStorage.getItem('hero')"), "hero-changed")
                                # Switch during decompression, before the restore can commit. This
                                # exercises the real async boundary without a timed sleep.
                                delayed = partslib.save_text({"scope": "adventure", "📜": {"hero": "stale" * 256}}, 64)
                                self.assertEqual(partslib.spell_bytes(delayed, 64)[0], 1)
                                panel.locator('[data-spell-text]').fill(delayed)
                                page.evaluate("""() => {
                                  const original = Response.prototype.arrayBuffer;
                                  Response.prototype.arrayBuffer = async function() {
                                    const bytes = await original.call(this);
                                    Response.prototype.arrayBuffer = original;
                                    show('song');
                                    setTimeout(() => { document.body.dataset.spellRaceSettled = 'yes' }, 0);
                                    return bytes;
                                  };
                                }""")
                                panel.locator('[data-spell="cast"]').click()
                                page.wait_for_function("document.body.dataset.spellRaceSettled === 'yes'")
                                self.assertEqual(page.evaluate("""() => Object.fromEntries(
                                  ['hero','world','song-draft','theme-test'].map(k=>[k,localStorage.getItem(k)]))"""),
                                    {"hero": "hero-changed", "world": "world-original",
                                     "song-draft": "song-original", "theme-test": "theme-original"})
                                page.evaluate("show('world')")
                                if not opening.evaluate("el => el.open"):
                                    opening.locator(':scope > summary').click()
                                panel = opening.locator('[data-artifact-spell]')
                                panel.locator('summary').click()
                                panel.locator('[data-spell-text]').fill(spell)
                                with page.expect_navigation():
                                    panel.locator('[data-spell="cast"]').click()
                                self.assertEqual(page.evaluate("""() => Object.fromEntries(
                                  ['hero','world','song-draft','theme-test'].map(k=>[k,localStorage.getItem(k)]))"""),
                                    {"hero": "hero-original", "world": "world-original",
                                     "song-draft": "song-original", "theme-test": "theme-original"})
                                page.close()
                finally:
                    browser.close()

    def test_restore_spell_only_transfers_registered_keys_and_refuses_every_other_spell(self):
        """An opted-in site restores its settings and World saves, but never another project's data; a spell that is not the site's is
        refused, and nothing passes it on to the page (a page that still listens for it hears nothing)."""
        listen = ("<script>document.addEventListener('ui-spell',e=>{document.body.dataset.took=e.detail.text})</script>")
        built = pagelib.render_document(trusted_html='<main class="ui-page"><h1>P</h1></main>' + listen, title='P', css=sourceslib.bundled_css())
        keys = ['pswb-theme', 'ui-chrome:tools-chrome', 'ui-world:village', 'ui-world:school']
        scope = 'spell-test'
        spec = {'spell': {'scope': scope, 'keys': keys}}
        foreign = 'other-project:draft'
        settings, spell = '.ui-chrome [data-menu="settings"] > summary', '.ui-chrome .ui-chrome-spell'
        stored = "() => Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))"
        with serve_pages({'top.html': pagelib.add_part(built, componentslib.component_parts('chrome', spec), at='top', scope='.ui-chrome')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/top.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    page.click(settings)
                    page.select_option('.ui-chrome [data-ui-theme-switch]', 'green')                    # 🎨 and 🌐: the chrome's own keys
                    page.click(spell + ' > summary')
                    kinds_select = page.locator('.ui-chrome [data-spell-kinds]')
                    page.select_option('.ui-chrome [data-lang]', 'ja')
                    kinds_select.select_option('kana')
                    expect(kinds_select.locator('option')).to_have_text([
                        'ひらがな', 'ひらがな＋カタカナ', 'ひらがな＋カタカナ＋英字', 'all（＋漢字）'])
                    page.select_option('.ui-chrome [data-lang]', 'en')
                    expect(kinds_select.locator('option')).to_have_text([
                        'Hiragana', 'Hiragana + Katakana', 'Hiragana + Katakana + Latin letters', 'All (+ Kanji)'])
                    expect(kinds_select).to_have_value('kana')
                    expect(kinds_select.locator('option')).to_have_count(4)
                    self.assertEqual(kinds_select.locator('option').evaluate_all('(nodes) => nodes.map(n => n.value)'), ['64', 'kana', '128', '4096'])
                    page.select_option('.ui-chrome [data-lang]', 'ja')
                    expect(kinds_select.locator('option')).to_have_text([
                        'ひらがな', 'ひらがな＋カタカナ', 'ひらがな＋カタカナ＋英字', 'all（＋漢字）'])
                    kinds_select.select_option('64')
                    page.select_option('.ui-chrome [data-lang]', 'fr')
                    page.evaluate("localStorage.setItem('ui-world:village', JSON.stringify({gold: 65, bag: ['やくそう']}))")   # a page's own
                    page.evaluate("key => localStorage.setItem(key,'foreign draft')", foreign)
                    kept = {k: v for k, v in page.evaluate(stored).items() if k in keys}
                    self.assertEqual(set(kept) >= {'pswb-theme', 'ui-world:village'}, True)
                    texts = {}
                    for kinds, mark in ((64, 'あ'), (4096, '漢')):
                        page.select_option('.ui-chrome [data-spell-kinds]', str(kinds))
                        page.click('.ui-chrome [data-spell="write"]')
                        page.wait_for_function("document.querySelector('.ui-chrome [data-spell-text]').value !== ''")
                        texts[kinds] = page.input_value('.ui-chrome [data-spell-text]')
                        self.assertEqual(partslib.save_state(texts[kinds], kinds), {'📜': kept, 'scope': scope})        # Python reads the browser's spell
                        self.assertEqual(page.text_content('.ui-chrome [data-spell-said]'), f'📜 {len(kept)}')
                        page.fill('.ui-chrome [data-spell-text]', '')
                    self.assertTrue(set(texts[64]) <= set('あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわがぎぐげござじずぜぞだぢづでどばびぶべぼ \n'))
                    self.assertLess(len(texts[4096]), len(texts[64]))                                   # 漢: the shortest, to paste
                    for kinds in (64, 4096):                                                             # 🔮 on an emptied browser
                        page.evaluate("keys => keys.forEach(key => localStorage.removeItem(key))", keys)
                        page.reload()
                        page.wait_for_selector('.ui-chrome[data-js]')
                        self.assertEqual(page.evaluate(stored), {foreign: 'foreign draft'})
                        page.click(settings)
                        page.click(spell + ' > summary')
                        page.fill('.ui-chrome [data-spell-text]', texts[kinds])
                        with page.expect_navigation():
                            page.click('.ui-chrome [data-spell="cast"]')
                        page.wait_for_selector('.ui-chrome[data-js]')
                        self.assertEqual(page.evaluate(stored), {**kept, foreign: 'foreign draft'})
                        self.assertEqual(page.evaluate('[document.body.dataset.uiTheme, document.querySelector(".ui-chrome").lang]'), ['green', 'fr'])
                    page.click(settings)
                    page.click(spell + ' > summary')
                    box = '.ui-chrome [data-spell-text]'
                    cast = '.ui-chrome [data-spell="cast"]'
                    status = page.locator('.ui-chrome [data-spell-said]')
                    for wrong_scope, values in (
                        ('another-site', {'pswb-theme': 'modern'}),
                        (scope, {'pswb-theme': 'modern', foreign: 'not mine'}),
                        (scope, {'pswb-theme': 'modern', 'ui-world:village': []}),
                    ):
                        page.fill(box, partslib.save_text({'📜': values, 'scope': wrong_scope}, 4096))
                        page.click(cast)
                        expect(status).to_have_text("⚠️ Cette formule n'est pas la bonne")
                        self.assertEqual(page.evaluate(stored), {**kept, foreign: 'foreign draft'})
                    page.evaluate("""() => {
                        const set = Storage.prototype.setItem;
                        Storage.prototype.setItem = function(key, value) {
                            if (key === 'ui-world:school' && value === 'too large')
                                throw new DOMException('test quota', 'QuotaExceededError');
                            return set.call(this, key, value);
                        };
                    }""")
                    # An overwritten key and a newly created key are both rolled back.
                    page.evaluate("localStorage.removeItem('ui-world:village')")
                    before_failure = page.evaluate(stored)
                    page.fill(box, partslib.save_text({'scope': scope, '📜': {
                        'pswb-theme': 'modern', 'ui-world:village': 'new', 'ui-world:school': 'too large',
                    }}, 4096))
                    page.click(cast)
                    expect(status).to_have_text("🔮 ⚠️ Restauration impossible. Les données d’origine sont conservées")
                    self.assertEqual(page.evaluate(stored), before_failure)
                    page.evaluate("value => localStorage.setItem('ui-world:village', value)", kept['ui-world:village'])
                    page.fill('.ui-chrome [data-spell-text]', 'ふっかつ')                               # no one's: it says so, in French
                    page.click('.ui-chrome [data-spell="cast"]')
                    page.wait_for_function("document.querySelector('.ui-chrome [data-spell-said]').textContent.startsWith('⚠️')")
                    self.assertEqual(page.text_content('.ui-chrome [data-spell-said]'), "⚠️ Cette formule n'est pas la bonne")
                    page.fill('.ui-chrome [data-spell-text]', '')
                    page.fill('.ui-chrome [data-spell-text]', 'ぼうけんの しるし')                       # the page's own: refused all the same
                    page.evaluate("document.querySelector('.ui-chrome [data-spell-said]').textContent = ''")
                    page.click('.ui-chrome [data-spell="cast"]')
                    page.wait_for_function("document.querySelector('.ui-chrome [data-spell-said]').textContent.startsWith('⚠️')")
                    self.assertIsNone(page.evaluate('document.body.dataset.took ?? null'))
                    self.assertEqual(page.evaluate(stored), {**kept, foreign: 'foreign draft'})                                        # nothing else was touched
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_a_site_spell_travels_as_one_code_by_photo_camera_and_address(self):
        """🔳 The code of one browser, read as a picture in an empty one: 🖼️ a photo, 📷 the camera (stopped once read) and the address a
        camera app opens. Reading changes nothing before 🔮; a damaged code, another site's and a picture with none are refused; what one
        code cannot hold is named, and 💾's file takes it. ``PSWB_GIFS`` keeps header-spell-code.gif."""
        rng = random.Random()
        built = pagelib.render_document(trusted_html='<main class="ui-page"><h1>P</h1></main>', title='P', css=sourceslib.bundled_css())
        spell = {'scope': 'code-test', 'module': './code.js', 'private': ['📋 コピー履歴'], 'without': ['🎙️ 録音'],
                 'keys': {'🎨 設定': ['pswb-theme'], '📝 下書き': ['draft:*'], '🎞️ スライド': ['deck'], '📋 コピー履歴': ['clip']}}
        def host(spec):
            return pagelib.add_part(built, componentslib.component_parts('chrome', {'spell': spec}), at='top', scope='.ui-chrome')
        draft = ''.join(rng.choice('あいうえおABC0123 "') for _ in range(rng.randint(8, 64))) * 16  # guaranteed compressed, so its real decoder can be held asynchronously
        kept = {'pswb-theme': 'green', 'draft:one': draft, 'draft:two': '{"a":[1,2]}'}
        files = {'top.html': host(spell), 'other.html': host({**spell, 'scope': 'another-site'}),
                 'code.js': SPELL_CODE_JS}
        stored = "() => Object.fromEntries(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))"
        root = '.ui-chrome [data-menu="settings"] '
        with serve_pages(files) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    def visit(path='/top.html', state=None, **options):
                        context = browser.new_context(viewport={'width': 390, 'height': 844}, **options)
                        page = context.new_page()
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.goto(origin + '/top.html')
                        page.evaluate("state => {for (const [key, value] of Object.entries(state)) localStorage.setItem(key, value)}", state or {})
                        page.goto('about:blank')
                        page.goto(origin + path)
                        page.wait_for_selector('.ui-chrome[data-js]')
                        return page

                    def unfold(page):
                        page.click(root + '> summary')
                        page.click(root + '.ui-chrome-spell > summary')

                    errors = []
                    source = visit(state={**kept, 'clip': '["secret"]', 'foreign': 'other project'})
                    unfold(source)
                    cam = gif_recorder.GifCamera(source)
                    cam.hold(400)
                    said, dialog = source.locator(root + '[data-spell-said]'), source.locator(root + '[data-spell-dialog]')
                    source.click(root + '[data-spell="qr"]')
                    expect(dialog).to_be_visible()
                    expect(dialog.locator('[data-spell-note]')).to_have_text('🎨 設定 · 📝 下書き\n⚠️ 保存した中身が入っています')
                    box = dialog.bounding_box()
                    self.assertTrue(box['x'] >= 0 and box['x'] + box['width'] <= 390 and box['y'] >= 0 and box['y'] + box['height'] <= 844, box)
                    cam.hold(800)
                    code = dialog.locator('svg').screenshot()
                    source.keyboard.press('Escape')
                    expect(dialog).to_be_hidden()
                    expect(source.locator(root + '[data-spell="qr"]')).to_be_visible()                      # ⚙️ stays open behind it

                    target = visit(state={'pswb-theme': 'red', 'mine': 'stays'})
                    before = target.evaluate(stored)
                    unfold(target)
                    said, box = target.locator(root + '[data-spell-said]'), target.locator(root + '[data-spell-text]')
                    def photo(data, name='code.png', kind='image/png'):
                        target.locator(root + '[data-spell-file]').set_input_files({'name': name, 'mimeType': kind, 'buffer': data})
                    blank = target.locator(root + '.ui-chrome-spell > summary').screenshot()
                    photo(blank)                                                                          # a picture with no code
                    expect(said).to_have_text('🖼️ ⚠️ QRコードが見つかりません')
                    photo(b'not a picture')
                    expect(said).to_contain_text('⚠️')
                    photo(code)
                    expect(said).to_have_text('🔎 🎨 設定 · 📝 下書き · 3 → 🔮 押すと今の内容と入れ替わります')
                    self.assertEqual(target.evaluate(stored), before)                                    # read, not restored
                    digits = box.input_value()
                    self.assertRegex(digits, r'^[0-9]+$')
                    self.assertEqual(partslib.save_state(digits, 10), {'📜': kept, 'scope': 'code-test'})  # no 📋: it was not ticked
                    with target.expect_navigation():
                        target.click(root + '[data-spell="cast"]')
                    self.assertEqual(target.evaluate(stored), {**kept, 'mine': 'stays'})

                    at = rng.randrange(len(digits))
                    broken = digits[:at] + str((int(digits[at]) + rng.randint(1, 9)) % 10) + digits[at + 1:]
                    foreign = partslib.save_text({'📜': kept, 'scope': 'another-site'}, 10)
                    for line in (broken, digits[:-3], foreign, 'https://example.com/'):                  # 🔳 of damaged, cut, other sites' codes
                        page = visit('/top.html#spell=' + line, {'pswb-theme': 'red'})
                        expect(page.locator(root + '[data-spell-said]')).to_have_text('⚠️ じゅもんが ちがいます')
                        self.assertEqual((page.evaluate(stored), page.url), ({'pswb-theme': 'red'}, origin + '/top.html'))
                        page.context.close()

                    landed = visit('/top.html#spell=' + digits)                                          # 📱 what a camera app opens
                    expect(landed.locator(root + '[data-spell-said]')).to_contain_text('🔎 🎨 設定 · 📝 下書き · 3')
                    self.assertEqual((landed.url, landed.evaluate(stored)), (origin + '/top.html', {}))
                    with landed.expect_navigation():
                        landed.click(root + '[data-spell="cast"]')
                    self.assertEqual(landed.evaluate(stored), kept)

                    # 📷 a camera that sees the code; its track ends as soon as the code is read, and when ✖️ shuts it.
                    lens = """picture => {const canvas = document.createElement('canvas'), image = new Image();canvas.width = canvas.height = 720;
                      const ctx = canvas.getContext('2d');image.onload = () => {window.lens = setInterval(() => {ctx.fillStyle = '#ccc';ctx.fillRect(0, 0, 720, 720);
                        if (window.show !== false) ctx.drawImage(image, 24, 24, 672, 672)}, 50)};image.src = 'data:image/png;base64,' + picture;
                      Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: {getUserMedia: async asked => {window.asked = asked;return window.stream = canvas.captureStream(20)}}})}"""
                    seer = visit()
                    seer.evaluate(lens, base64.b64encode(code).decode())
                    unfold(seer)
                    self.assertIsNone(seer.evaluate('window.asked ?? null'))                              # only a press starts it
                    before_camera=seer.evaluate(stored)
                    seer.click(root + '[data-spell="camera"]')
                    expect(seer.locator(root + '[data-spell-said]')).to_contain_text('🔎 🎨 設定 · 📝 下書き · 3', timeout=15000)
                    self.assertEqual(seer.evaluate(stored),before_camera)
                    expect(seer.locator(root + '[data-spell-dialog] video')).to_have_count(0)
                    expect(seer.locator(root + '[data-spell-dialog]')).to_be_hidden()
                    self.assertEqual(seer.evaluate("[asked.video.facingMode.ideal, asked.audio, ...stream.getTracks().map(t => t.readyState)]"), ['environment', False, 'ended'])
                    # A locally decoded frame is not authority to write after that camera session ends.
                    # Hold the real native deflate decoder while the dialog stays open; ending the track
                    # must retire the candidate, including when a subsequent photo arrives first.
                    camera_box = seer.locator(root + '[data-spell-text]')
                    camera_said = seer.locator(root + '[data-spell-said]')
                    camera_dialog = seer.locator(root + '[data-spell-dialog]')
                    camera_box.fill('manual text')
                    seer.evaluate("""() => {
                      const Native = DecompressionStream;
                      window.holdDecode = true;window.decoderReady = 0;window.decoderDone = 0;
                      window.DecompressionStream = class {
                        constructor(format) {
                          const native = new Native(format);
                          this.writable = native.writable;
                          if (!holdDecode) {this.readable = native.readable;return;}
                          const gate = new Promise(resolve => {window.releaseDecode = resolve});
                          this.readable = native.readable.pipeThrough(new TransformStream({
                            async transform(chunk, control) {decoderReady++;await gate;control.enqueue(chunk);},
                            flush() {decoderDone++;}
                          }));
                        }
                      };
                    }""")
                    seer.click(root + '[data-spell="camera"]')
                    seer.wait_for_function("decoderReady > 0")
                    expect(camera_dialog).to_be_visible()
                    seer.evaluate("""() => {const track=stream.getVideoTracks()[0];track.stop();track.dispatchEvent(new Event('ended'));}""")
                    seer.evaluate("holdDecode=false;releaseDecode()")
                    expect(camera_dialog).to_be_hidden()
                    expect(camera_box).to_have_value('manual text')
                    expect(camera_said).to_have_text('')
                    self.assertEqual(seer.evaluate(stored),before_camera)

                    # A second stopped decode must release the camera's busy state even before
                    # its promise resolves; the old frame cannot overwrite a newer photo.
                    seer.evaluate("holdDecode=true;decoderReady=0;decoderDone=0")
                    seer.click(root + '[data-spell="camera"]')
                    seer.wait_for_function("decoderReady > 0")
                    seer.evaluate("""() => {const track=stream.getVideoTracks()[0];track.stop();track.dispatchEvent(new Event('ended'));}""")
                    expect(camera_dialog).to_be_hidden()
                    seer.evaluate("holdDecode=false")
                    seer.locator(root + '[data-spell-file]').set_input_files({'name':'code.png','mimeType':'image/png','buffer':code})
                    expect(camera_said).to_contain_text('🔎 🎨 設定 · 📝 下書き · 3')
                    expect(camera_box).to_have_value(digits)
                    # Retiring the old decode cannot close a later dialog or change the new candidate.
                    camera_box.fill('newer input')
                    seer.evaluate("releaseDecode()")
                    seer.wait_for_function("decoderDone > 0")
                    # The real decode completion continues through Response/JSON and the offer.
                    seer.evaluate("new Promise(resolve=>setTimeout(resolve,0))")
                    expect(camera_box).to_have_value('newer input')
                    expect(camera_said).to_contain_text('🔎 🎨 設定 · 📝 下書き · 3')
                    seer.click(root + '[data-spell="camera"]')
                    expect(camera_said).to_contain_text('🔎 🎨 設定 · 📝 下書き · 3')
                    expect(camera_dialog).to_be_hidden()
                    expect(camera_box).to_have_value(digits)
                    self.assertEqual(seer.evaluate(stored),before_camera)

                    seer.evaluate("window.show = false")
                    seer.click(root + '[data-spell="camera"]')
                    expect(seer.locator(root + '[data-spell-dialog]')).to_be_visible()
                    expect(seer.locator(root + '[data-spell-dialog] video')).to_have_count(0)
                    expect(seer.locator(root + '[data-spell-dialog] canvas')).to_have_count(0)
                    expect(seer.locator(root + '[data-spell-view] [role=status]')).to_be_visible()
                    seer.click(root + '[data-spell-dialog] button')
                    seer.wait_for_function("stream.getTracks().every(t => t.readyState === 'ended')")
                    seer.evaluate("Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: {getUserMedia: async () => {throw new DOMException('no', 'NotAllowedError')}}})")
                    seer.click(root + '[data-spell="camera"]')
                    expect(seer.locator(root + '[data-spell-said]')).to_have_text('📷 ⚠️ カメラを使えません。🖼️ で写真から読めます')

                    # 🚫 more than one code holds: the rest is named, and 💾 → 🖼️ carries all of it
                    deck = ''.join(chr(rng.randrange(0x4e00, 0x9fff)) for _ in range(rng.randint(900, 1400)))
                    source.evaluate("deck => localStorage.setItem('deck', deck)", deck)
                    source.click(root + '[data-spell="qr"]')
                    expect(source.locator(root + '[data-spell-note]')).to_contain_text('🚫 1枚に入りません 🎞️ スライド → 💾')
                    cam.hold(800)
                    source.keyboard.press('Escape')
                    with source.expect_download() as download:
                        source.click(root + '[data-spell="file"]')
                    whole = Path(download.value.path()).read_bytes()
                    self.assertEqual(json.loads(whole)['state'], {'📜': {**kept, 'deck': deck}, 'scope': 'code-test'})
                    source.locator(root + '[data-spell-group]').evaluate_all("boxes => boxes.forEach(b => {b.checked = b.value.includes('スライド')})")
                    source.click(root + '[data-spell="qr"]')
                    expect(source.locator(root + '[data-spell-said]')).to_have_text('🚫 1枚に入りません 🎞️ スライド → 💾')
                    expect(source.locator(root + '[data-spell-dialog]')).to_be_hidden()                   # none of it fits: no empty code
                    unfold(target)
                    photo(whole, 'code-test.json', 'application/json')
                    expect(said).to_contain_text('🎞️ スライド')
                    with target.expect_navigation():
                        target.click(root + '[data-spell="cast"]')
                    self.assertEqual(target.evaluate(stored), {**kept, 'deck': deck, 'mine': 'stays'})
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['header-spell-code'])['header-spell-code'].write_bytes(gif_recorder.encode_gif(cam.shots))
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_one_page_of_views_routes_loads_lazily_frames_apps_and_tells_the_chrome(self):
        """🧰 views: #name shows a view (its template mounts, its scripts run in the page's order), #section opens the view that holds
        it, the tab and 📟 the board follow, 🚪 points at it, the chrome hears it; a framed app keeps its #links inside its frame and
        tells the host when it loads; uiViews.show moves from the host."""
        import html as html_
        directory = tempfile.mkdtemp()
        (Path(directory) / 'app').mkdir()
        (Path(directory) / 'a.js').write_text("document.body.dataset.order=(document.body.dataset.order||'')+'src;'", encoding='utf-8')
        joined = ('<!doctype html><html><head><title>🅰️ A</title><style>body{outline:3px solid rgb(1, 2, 3)}</style></head><body><main><p id="a-text">a</p><section id="deep">deep</section>'
                  '<label for="test-notes">Notes</label><textarea id="test-notes"></textarea>'
                  '<input id="example" placeholder="e.g. C D E" value="F"><input id="upload" type="file">'
                  '<a id="credit" title="Recording: CC BY 3.0" href="./credits">©</a><audio id="a-audio"></audio></main>'
                  '<script src="./a.js"></script><script type="module">document.body.dataset.order+="module;"</script></body></html>')
        app = ('<!doctype html><html><head><title>App</title></head><body><a id="go" href="#part">part</a><section id="part" style="margin-top:2000px">p</section>'
               '<a id="out" href="../index.html#a">a</a><input id="test-title" aria-label="Title"></body></html>')
        views = [{'source': 'a.html', 'document': joined, 'about': 'A を見る。二つ目。'}, {'source': 'app/index.html', 'document': app, 'framed': True, 'title': '🖼️ App'}]
        door = ('<select data-door-select><option value="#">🏠</option><option value="./index.html#a">A</option><option value="./index.html#app">App</option>'
                '<optgroup label="A"><option value="./index.html#deep">A › deep</option></optgroup></select>'
                "<script>document.addEventListener('ui-view-frame',e=>{document.body.dataset.frame=e.detail.name});document.addEventListener('ui-chrome-view',e=>{document.body.dataset.chrome=e.detail.name})</script>")
        page = pagelib.render_document(title='🧰', trusted_html=door, css=sourceslib.bundled_css())
        page = pagelib.add_part(page, componentslib.component_parts('chrome', {'board': {'title': 'T', 'items': [{'text': f'card {n}'} for n in range(1, 13)]}}), at='top', scope='.ui-chrome')
        page = pagelib.add_part(page, componentslib.component_parts('views', views, at='index.html', home={'title': '🧰 Home', 'heading': 'Home', 'about': 'ここは家。'}))
        (Path(directory) / 'index.html').write_text(page, encoding='utf-8')
        with serve_static(directory) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/index.html')
                    page.wait_for_function("() => document.title === '🧰 Home'")
                    board = "() => [...document.querySelectorAll('.ui-board-run > .ui-board-item:not([aria-hidden])')].map(n => n.textContent)"
                    self.assertTrue(page.is_visible('#home .ui-view-index a[href="#app"]'))
                    self.assertEqual(page.locator('#a-text').count(), 0)                             # 💤 a view mounts when first opened
                    page.evaluate("document.querySelector('.ui-board-run').getAnimations().forEach(a => { a.currentTime = 6000 })")
                    page.evaluate("location.hash = 'a'")
                    page.wait_for_function("() => document.body.dataset.order === 'src;module;'")    # ▶️ its scripts, in the page's order
                    self.assertEqual((page.title(), page.input_value('[data-door-select]'), page.evaluate(board)[0]), ('🅰️ A', './index.html#a', 'A を見る。'))
                    said = page.evaluate(board)                                                      # 📟 12 lines at most, from the first word again (#627)
                    self.assertEqual((len(said), said[:3], said[-1]), (12, ['A を見る。', '二つ目。', 'card 2'], 'card 11'))
                    self.assertEqual(page.evaluate("() => { const run = document.querySelector('.ui-board-run'); return [Number(run.closest('.ui-board').dataset.chars),"
                                                   " run.getAnimations().every(a => a.currentTime < 6000)] }"), [sum(map(len, said)), True])
                    self.assertEqual(page.get_attribute('body', 'data-chrome'), 'a')
                    expect(page.locator('#test-notes')).to_have_attribute('placeholder', 'Notes')
                    self.assertEqual(page.locator('#test-notes').input_value(), '')
                    self.assertEqual(page.locator('#upload').get_attribute('placeholder'), None)
                    self.assertEqual(page.locator('#example').get_attribute('placeholder'), 'e.g. C D E')
                    self.assertEqual(page.locator('#example').input_value(), 'F')
                    self.assertEqual(page.locator('#credit').get_attribute('title'), 'Recording: CC BY 3.0')
                    page.evaluate("document.getElementById('a-text').append(Object.assign(document.createElement('a'), {id:'added-link', href:'/source', textContent:'Reference'}))")
                    self.assertEqual(page.locator('#added-link').get_attribute('title'), None)   # 🧹 no mechanical href copy into title (#687)
                    page.evaluate("document.getElementById('added-link').href = '/updated'")
                    self.assertEqual(page.locator('#added-link').get_attribute('title'), None)
                    page.evaluate("location.hash = 'home'")
                    page.evaluate("location.hash = 'deep'")                                        # a #section opens the view that holds it
                    page.wait_for_function("() => !document.getElementById('a').hidden")
                    self.assertEqual(page.input_value('[data-door-select]'), './index.html#deep')    # 🚪 the place inside the view has a row: that one
                    page.evaluate("document.getElementById('a-audio').pause = () => { document.body.dataset.paused = 'a' }")
                    page.evaluate("uiViews.show(document.getElementById('app'))")
                    page.wait_for_function("() => document.body.dataset.frame === 'app'")
                    self.assertEqual(page.get_attribute('body', 'data-paused'), 'a')                # 🔇 its audio and video pause as it leaves
                    self.assertEqual((page.title(), page.get_attribute('body', 'data-chrome')), ('🖼️ App', 'app'))
                    for width in (390, 968, 1000, 1280):                                             # 📏 a view as wide as the window ends before the side bar, which stands on it from 961px
                        page.set_viewport_size({'width': width, 'height': 720})
                        self.assertEqual(page.evaluate("() => { const box = document.querySelector('#app iframe').getBoundingClientRect(); return [box.left, document.body.clientWidth - box.right] }"),
                                         [0, 72 if width > 960 else 0], width)
                    frame, before = page.frame_locator('#app iframe'), page.evaluate('location.hash')
                    frame.locator('#go').click()
                    self.assertEqual(page.evaluate('location.hash'), before)                        # 🖼️ its #link stayed in its frame
                    self.assertEqual(page.frame_locator('#app iframe').locator('body').evaluate('() => location.hash'), '#part')
                    self.assertEqual(frame.locator('#out').get_attribute('target'), '_top')
                    self.assertEqual(frame.locator('#out').get_attribute('href'), '/#a')
                    self.assertEqual(frame.locator('#out').get_attribute('title'), None)
                    expect(frame.locator('#test-title')).to_have_attribute('placeholder', 'Title')
                    # 💤 a view not shown does nothing: hidden and inert, its styles and nodes out of the document (♻️ #689), its frame unloaded until it shows again
                    self.assertEqual(page.evaluate("() => { const a = document.getElementById('a'); return [a.hidden, a.inert, a.querySelector('style'), document.getElementById('a-text'), getComputedStyle(document.body).outlineColor === 'rgb(1, 2, 3)'] }"),
                                     [True, True, None, None, False])
                    page.evaluate("location.hash = 'a'")
                    page.wait_for_function("() => !document.getElementById('a').hidden")
                    self.assertEqual(page.evaluate("() => [document.getElementById('a').inert, getComputedStyle(document.body).outlineColor, document.querySelectorAll('#app iframe').length, document.getElementById('app').inert, document.body.dataset.order, !!document.getElementById('added-link')]"),
                                     [False, 'rgb(1, 2, 3)', 0, True, 'src;module;', True])   # ♻️ back as it was left: its scripts did not run again
                    page.evaluate("uiViews.show(document.getElementById('app'))")
                    expect(page.frame_locator('#app iframe').locator('#go')).to_be_visible()    # 🖼 shown again: its frame loads again
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_deferred_hash_route_shows_pending_target_and_keeps_latest_fragment(self):
        """A slow deferred navigation must never leave the previous tool interactive under the new URL."""
        doc = lambda title, body: f'<html><head><title>{title}</title></head><body>{body}</body></html>'
        views = [
            {'source': 'index.html#search', 'document': doc('Search', '<main><input id="draft" aria-label="Draft">'
              '<input type="file" data-chrome-io="Search file"><dialog id="old-dialog">Old</dialog></main>')},
            {'source': 'index.html#document', 'document': doc('Document', '<main><p>Document</p><h2 id="doc-deep" style="margin-top:1800px">Deep</h2></main>')},
            {'source': 'index.html#other', 'document': doc('Other', '<main><p id="other-content">Other</p></main>')},
            {'source': 'index.html#missing', 'document': doc('Missing', '<main><p>Not fetched</p></main>')},
        ]
        deferred = {name: f'views/{name}.html' for name in ('document', 'other', 'missing')}
        door = '<select data-door-select>' + ''.join(f'<option value="#{name}">{name}</option>' for name in ('home','search','document','doc-deep','other','missing')) + '</select>'
        page_html = pagelib.add_part(pagelib.render_document(title='Host', trusted_html=door, css=sourceslib.bundled_css()),
                                componentslib.component_parts('chrome', {}), at='top', scope='.ui-chrome')
        page_html = pagelib.add_part(page_html, componentslib.component_parts('views', views, at='index.html', deferred=deferred))
        files = viewslib.view_files(views, at='index.html', deferred=deferred)
        with serve_pages({'index.html': page_html, **files}) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for width in (320, 1280):
                    for theme in ('terminal', 'github-like'):
                        page = browser.new_page(viewport={'width': width, 'height': 800})
                        errors, pending = [], {}
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.route('**/views/*.html', lambda route: pending.setdefault(route.request.url.rsplit('/', 1)[-1], route))
                        base = origin + '/index.html'
                        page.goto(base + '#molecule-viewer')
                        page.wait_for_function("globalThis.uiViews?.current === 'home'")
                        notice = page.locator('[data-ui-view-not-found]')
                        expect(notice).to_be_visible()
                        expect(notice).to_contain_text('not found')
                        expect(notice.get_by_role('link', name='View list')).to_have_attribute('href', '#home')
                        notice.get_by_role('link').click()
                        expect(notice).to_have_count(0)
                        page.goto(base + '#search')
                        page.wait_for_function("globalThis.uiViews?.current === 'search'")
                        expect(notice).to_have_count(0)
                        settings = page.locator('.ui-chrome [data-menu="settings"]')
                        settings.locator('> summary').click()
                        settings.locator('[data-ui-theme-switch]').select_option(theme)
                        settings.locator('> summary').click()
                        page.fill('#draft', 'unsaved')
                        page.evaluate("document.getElementById('old-dialog').show()")
                        page.locator('.ui-chrome [data-menu="open"] > summary').click()
                        page.goto(base + '#document?edit=search')
                        page.wait_for_function("document.documentElement.dataset.uiViewLoading === 'document'")
                        expect(page.locator('#document [role=status]')).to_be_visible()
                        self.assertEqual(page.evaluate("""() => [document.querySelector('[data-ui-view]:not([hidden])').id,
                          document.getElementById('search').inert, uiViews.current, document.title]"""), ['document', True, 'search', 'Document'])
                        self.assertEqual(page.input_value('[data-door-select]'), '#document')
                        self.assertFalse(page.locator('.ui-chrome [data-menu="open"]').evaluate('el=>el.open'))
                        expect(page.locator('.ui-chrome [data-menu="open"]')).to_be_hidden()
                        page.goto(base + '#doc-deep')  # same deferred view, but the newest request includes a fragment
                        page.wait_for_function("document.querySelector('[data-door-select]').value === '#doc-deep'")
                        self.assertEqual(page.locator('[data-ui-view-wait]').count(), 1)
                        pending.pop('document.html').fulfill(status=200, content_type='text/html', body=files['views/document.html'])
                        page.wait_for_function("uiViews.current === 'document' && !document.documentElement.dataset.uiViewLoading && scrollY>500")
                        expect(page.locator('#doc-deep')).to_be_visible()
                        self.assertEqual(page.locator('[data-ui-view-wait]').count(), 0)
                        self.assertIsNone(page.locator('#document').get_attribute('aria-busy'))
                        # A stale completion cannot steal active view, its DOM or its unsent draft.
                        page.goto(base + '#other')
                        page.wait_for_function("document.documentElement.dataset.uiViewLoading === 'other'")
                        page.goto(base + '#search')
                        page.wait_for_function("uiViews.current === 'search'")
                        pending.pop('other.html').fulfill(status=200, content_type='text/html', body=files['views/other.html'])
                        page.wait_for_function("!document.querySelector('#other template').hasAttribute('data-src')")
                        self.assertEqual(page.input_value('#draft'), 'unsaved')
                        page.evaluate("document.documentElement.lang = 'ja'; location.hash = '%invalid'")
                        expect(notice).to_be_visible()
                        expect(notice).to_contain_text('見つかりません')
                        expect(notice.get_by_role('link', name='一覧へ')).to_be_visible()
                        self.assertEqual(page.evaluate('uiViews.current'), 'search')
                        self.assertEqual(page.input_value('#draft'), 'unsaved')
                        page.evaluate("location.hash = 'search'")
                        expect(notice).to_have_count(0)
                        page.evaluate("new Promise(done => { document.querySelector('[data-door-select]').id = 'host-anchor'; addEventListener('hashchange', () => done(), {once:true}); location.hash = 'host-anchor' })")
                        expect(notice).to_have_count(0)
                        page.evaluate("location.hash = 'search'")
                        self.assertFalse(page.locator('#old-dialog').evaluate('el=>el.open'))
                        self.assertEqual(page.input_value('[data-door-select]'), '#search')
                        self.assertEqual(page.locator('[data-ui-view-wait]').count(), 0)
                        page.goto(base + '#missing')
                        page.wait_for_function("document.documentElement.dataset.uiViewLoading === 'missing'")
                        pending.pop('missing.html').fulfill(status=404, content_type='text/plain', body='not found')
                        page.wait_for_function("uiViews.current === 'missing' && !document.documentElement.dataset.uiViewLoading")
                        expect(page.locator('#missing p')).to_have_text('⏸')
                        self.assertEqual(page.locator('[data-ui-view-wait]').count(), 0)
                        self.assertEqual(errors, [])
                        page.close()
            finally:
                browser.close()

    def test_switching_views_back_and_forth_adds_no_style_script_canvas_image_id_or_listener(self):
        """♻️ #689: a joined view leaves the document when another shows (its <style>, <script>, canvas, image and ids with it) and comes
        back as it was left, its scripts not run again: three rounds over the views leave 🏠 as it started, the second and third rounds
        count the same (live listeners too, after GC), a #section of a view that is out of the document still opens it; 🏠 leaves too, so
        one <main> is on the page, and a view whose scripts ran says so (data-ui-view-ran, #743)."""
        def doc(name):
            img = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/%3E"
            return (f'<!doctype html><html><head><title>{name.upper()}</title><style>#{name}-box{{outline:3px solid rgb(1, 2, 3)}}</style></head><body><main>'
                    f'<p id="{name}-box">{name}</p><canvas id="{name}-canvas" width="8" height="8"></canvas><img id="{name}-img" alt="{name}" src="{img}">'
                    f'<input id="{name}-field" aria-label="{name}"></main><script>addEventListener("resize",()=>{{}});document.addEventListener("keydown",()=>{{}});'
                    f'(globalThis.runs??={{}}).{name}=(runs.{name}||0)+1;document.getElementById("{name}-canvas").getContext("2d").fillRect(0,0,8,8)</script>'
                    f'<script type="module">document.body.dataset.ran=(document.body.dataset.ran||"")+"{name};"</script></body></html>')
        names = ('a', 'b', 'c')
        page = pagelib.render_document(title='🧰', trusted_html='', css=sourceslib.bundled_css())
        page = pagelib.add_part(page, componentslib.component_parts('chrome', {}), at='top', scope='.ui-chrome')
        page = pagelib.add_part(page, componentslib.component_parts('views', [{'source': f'{n}.html', 'document': doc(n)} for n in names], at='index.html'))
        census = """() => { const ids = [...document.querySelectorAll('[id]')].map(n => n.id);
            return [document.scripts.length, document.querySelectorAll('style,link[rel~=stylesheet]').length, document.querySelectorAll('canvas').length,
                    document.images.length, ids.length - new Set(ids).size, document.querySelectorAll('main').length] }"""
        settled = """name => uiViews.current === name && (name === 'home' || (document.body.dataset.ran || '').includes(name + ';'))
            && [...document.querySelectorAll('[data-ui-view][hidden]')].every(v => !v.querySelector('canvas'))"""
        directory = tempfile.mkdtemp()
        (Path(directory) / 'index.html').write_text(page, encoding='utf-8')
        with serve_static(directory) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    cdp = page.context.new_cdp_session(page)
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))

                    def visit(name):
                        page.evaluate('name => { location.hash = name }', name)
                        page.wait_for_function(f'({settled})({json.dumps(name)})')
                        cdp.send('HeapProfiler.collectGarbage')
                        page.wait_for_timeout(50)
                        cdp.send('HeapProfiler.collectGarbage')
                        return page.evaluate(census), cdp.send('Memory.getDOMCounters')['jsEventListeners']

                    page.goto(origin + '/index.html')
                    page.wait_for_function('() => globalThis.uiViews && uiViews.current === "home"')
                    start = page.evaluate(census)
                    rounds = []
                    for turn in range(3):
                        rounds.append({name: visit(name) for name in (*names, 'home')})
                        if turn == 0:
                            page.evaluate("location.hash = 'a'")
                            page.wait_for_function(f'({settled})("a")')
                            page.fill('#a-field', 'kept')
                            page.evaluate("location.hash = 'b'")
                            page.wait_for_function(f'({settled})("b")')
                            self.assertEqual(page.evaluate("() => [document.getElementById('a-canvas'), document.getElementById('a-img'), document.getElementById('a-field')]"),
                                             [None, None, None])                               # 🧹 the view that left took its canvas, image and fields along
                            page.evaluate("location.hash = 'a-box'")                           # a #section of a view out of the document opens it
                            page.wait_for_function(f'({settled})("a")')
                    for turn in rounds:
                        self.assertEqual(turn['home'][0], start)                               # 🏠 as it started: nothing a view brought stays
                        for name in names:
                            self.assertEqual(turn[name][0][4], 0, name)                        # 🆔 no id twice
                            self.assertEqual(turn[name][0][5], 1, name)                        # 🏠 out too: one <main> (#743)
                            self.assertTrue(page.evaluate('name => document.getElementById(name).hasAttribute("data-ui-view-ran")', name), name)
                    self.assertEqual({n: c for n, (c, _) in rounds[0].items()}, {n: c for n, (c, _) in rounds[1].items()})   # no <style>/<script> piles up, from the first round
                    self.assertEqual(rounds[1], rounds[2])                                     # 🔁 the same counts again, live listeners included
                    page.evaluate("location.hash = 'a'")
                    page.wait_for_function(f'({settled})("a")')
                    self.assertEqual(page.evaluate("() => [runs, document.body.dataset.ran, document.getElementById('a-field').value, document.getElementById('a-canvas').getContext('2d').getImageData(4, 4, 1, 1).data[3], getComputedStyle(document.getElementById('a-box')).outlineColor]"),
                                     [{'a': 1, 'b': 1, 'c': 1}, 'a;b;c;', 'kept', 255, 'rgb(1, 2, 3)'])   # ♻️ reused: scripts ran once, its field, drawing and style kept
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_joined_view_preserves_nested_frame_csp(self):
        """A real nested document enforces its policy after the view is mounted."""
        remote = "https://example.invalid/pswb-csp-probe.svg"
        policy = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:">'
        image = f'<img id="probe" src="{remote}" alt="probe">'
        # Trusted consumer source. The joined-view builder must not strip the
        # literal meta in the inline module that constructs the preview.
        source = ('<!doctype html><html><head><title>Nested preview</title></head><body>'
                  '<iframe id="preview" sandbox="allow-same-origin"></iframe>'
                  '<iframe id="control" sandbox="allow-same-origin"></iframe>'
                  '<script type="module">const preview = document.getElementById("preview");'
                  'preview.srcdoc = ' + "\x60" + '<!doctype html>' + policy + image + "\x60" + ';'
                  'document.getElementById("control").srcdoc = ' + "\x60" + '<!doctype html>' + image + "\x60" +
                  ';</script></body></html>')
        page_html = pagelib.add_part(pagelib.render_document(title="Host", trusted_html=""),
                                componentslib.component_parts("views", [{"source": "nested.html", "document": source}], at="index.html"))
        with serve_pages({"index.html": page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    asked = []
                    def respond(route):
                        asked.append(route.request.url)
                        route.fulfill(status=200, content_type="image/svg+xml",
                                      body='<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>')
                    page.route(remote, respond)
                    page.goto(origin + "/index.html#nested")
                    preview = page.frame_locator("#preview")
                    control = page.frame_locator("#control")
                    expect(control.locator("#probe")).to_have_js_property("naturalWidth", 1)
                    self.assertIn("default-src 'none'", preview.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content"))
                    expect(preview.locator("#probe")).to_have_js_property("complete", True)
                    self.assertEqual(preview.locator("#probe").evaluate("image => image.naturalWidth"), 0)
                    self.assertEqual(asked, [remote])
                finally:
                    browser.close()

    def test_a_view_whose_nested_frame_reloads_leaves_the_document(self):
        """♻️ #763: a joined view holding a nested frame stays in the document (the frame would reload), unless the frame says
        data-ui-reloads: then the view leaves when another shows (its ids with it) and its frame loads again when it comes back."""
        def doc(name, reloads):
            mark = " data-ui-reloads" if reloads else ""
            return (f'<!doctype html><html><head><title>{name}</title></head><body><main><p id="{name}-box">{name}</p>'
                    f'<iframe id="{name}-frame"{mark} sandbox="allow-same-origin" srcdoc="&lt;p&gt;{name}"></iframe></main></body></html>')
        page_html = pagelib.add_part(pagelib.render_document(title="🧰", trusted_html="", css=sourceslib.bundled_css()),
                                componentslib.component_parts("views", [{"source": "live.html", "document": doc("live", True)},
                                                             {"source": "kept.html", "document": doc("kept", False)}], at="index.html"))
        loaded = """name => { const f = document.getElementById(name + '-frame'); return uiViews.current === name
            && f?.contentDocument?.readyState === 'complete' && f.contentDocument.body?.textContent === name }"""
        with serve_pages({"index.html": page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(origin + "/index.html#live")
                    page.wait_for_function(f"({loaded})('live')")
                    page.evaluate("document.getElementById('live-frame').contentWindow.seen = 1")   # 🏷 gone once the frame loads again
                    for name in ("kept", "home"):
                        page.evaluate("name => { location.hash = name }", name)
                        page.wait_for_function("name => uiViews.current === name && !document.getElementById(name).hidden", arg=name)
                    page.wait_for_function("() => !document.getElementById('live').childNodes.length")   # 🧹 left, its frame with it
                    self.assertEqual(page.evaluate("() => [document.getElementById('live-box'), document.getElementById('live-frame')]"), [None, None])
                    self.assertTrue(page.evaluate("() => !!document.getElementById('kept-frame')"))     # 🖼 a frame that would only reload: stays
                    page.evaluate("location.hash = 'live'")
                    page.wait_for_function(f"({loaded})('live') && !document.getElementById('live-frame').contentWindow.seen")   # ↩️ back, loaded again
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_plain_sections_switch_with_views_js_and_their_tabs_follow(self):
        """🗂️ One way to switch views: view_tabs + <section id data-ui-view> + views.js (no navigation.js). The first section shows,
        a tab opens its view and is marked aria-current, a #section inside a view opens it, an unknown hash keeps the open view (a page
        opened at one shows the first), data-title
        names the page only where a section has one. mobile-392x800 and desktop-1440x904; PSWB_GIFS keeps component-view-tabs.gif (the phone)."""
        directory = tempfile.mkdtemp()
        (Path(directory) / 'js').mkdir()
        (Path(directory) / 'js' / 'views.js').write_text(sourceslib.js_source('views.js'), encoding='utf-8')
        body = (viewslib.view_tabs((('queue', '📥 Queue'), ('done', '✅ Done'), ('rules', '📏 Rules')))
                + '<section id="queue" data-ui-view><h2>📥</h2><p id="queue-text">open items</p></section>'
                + '<section id="done" data-ui-view hidden><h2>✅</h2><p id="deep">finished</p></section>'
                + '<section id="rules" data-ui-view data-title="📏 Rules" hidden><h2>📏</h2></section>')
        page_html = pagelib.render_document(title='📋 Board', trusted_html=body, css=sourceslib.bundled_css(), scripts=bundleslib.shared_scripts('.', names=('views.js',)))
        self.assertNotIn('navigation.js', page_html)
        (Path(directory) / 'index.html').write_text(page_html, encoding='utf-8')
        shown = "() => [...document.querySelectorAll('[data-ui-view]')].filter(v => !v.hidden).map(v => v.id)"
        current = "() => [...document.querySelectorAll('[aria-current=page]')].map(n => n.dataset.uiNav)"
        frames = []
        with serve_static(directory) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for label, size in (('mobile-392x800', {'width': 392, 'height': 800}), ('desktop-1440x904', {'width': 1440, 'height': 904})):
                        page = browser.new_page(viewport=size)
                        errors = []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.goto(origin + '/index.html')
                        page.wait_for_function("() => globalThis.uiViews")
                        cam = gif_recorder.GifCamera(page)
                        self.assertEqual((page.evaluate(shown), page.evaluate(current), page.title()), (['queue'], ['queue'], '📋 Board'), label)
                        cam.hold(240)
                        page.get_by_role('link', name='✅ Done').click()
                        page.wait_for_function("() => !document.getElementById('done').hidden")
                        self.assertEqual((page.evaluate(shown), page.evaluate(current), page.title()), (['done'], ['done'], '📋 Board'), label)
                        cam.hold(240)
                        page.get_by_role('link', name='📏 Rules').click()
                        page.wait_for_function("() => document.title === '📏 Rules'")      # 🏷️ data-title names the page
                        self.assertEqual(page.evaluate(current), ['rules'], label)
                        cam.hold(240)
                        page.evaluate("location.hash = 'deep'")                           # a #section opens the view that holds it
                        page.wait_for_function("() => !document.getElementById('done').hidden")
                        self.assertEqual(page.evaluate(current), ['done'], label)
                        page.evaluate("location.hash = 'nowhere'")                        # an unknown hash keeps the open view
                        self.assertEqual(page.evaluate(shown), ['done'], label)
                        page.goto('about:blank')
                        page.goto(origin + '/index.html#nowhere')                          # ↩️ opened at an unknown hash: the first section
                        page.wait_for_function("() => globalThis.uiViews")
                        self.assertEqual(page.evaluate(shown), ['queue'], label)
                        cam.hold(240)
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), size['width'], label)
                        self.assertEqual(errors, [], label)
                        frames = frames or cam.shots                                       # 🎞️ the phone's run
                        page.close()
                finally:
                    browser.close()
        gif = gif_recorder.encode_gif(frames)
        self.assertTrue(gif.startswith(b'GIF89a'))
        if os.environ.get('PSWB_GIFS'):
            gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-view-tabs'])['component-view-tabs'].write_bytes(gif)

    def test_grouped_tabs_switch_the_entire_view_and_its_header_under_one_door_destination(self):
        source = {
            "document": "<main><textarea id='draft'>原稿</textarea></main>" + chromelib.chrome_rows_script(
                {"page_formats": [], "save": [{"label": "Word", "key": "docx", "native": True}]}),
            "convert": "<main><p id='converted'>HTML変換</p></main>" + chromelib.chrome_rows_script(
                {"page_formats": [], "save": [{"label": "HTML", "key": "html", "native": True}]}),
            "image": "<main><p id='canvas'>画像</p></main>" + chromelib.chrome_rows_script(
                {"page_formats": [], "save": [{"label": "PNG", "key": "png", "native": True}]}),
            "gif": "<main><p id='animation'>GIF</p></main>" + chromelib.chrome_rows_script(
                {"page_formats": [], "save": [{"label": "GIF", "key": "gif", "native": True}]}),
            "map": "<main><p id='map-content'>地図</p></main>",
        }
        views = [{"source": f"#{name}", "name": name, "document": html, "title": name, "framed": name == "gif"}
                 for name, html in source.items()]
        door = {"schema": doorlib.DOOR_SCHEMA, "k": 0, "pages": [
            {"emoji": "🏠", "label": "Home", "href": "./index.html#home"},
            {"emoji": "📝", "label": "Document", "href": "./index.html#document"},
            {"emoji": "🖼️", "label": "Image", "href": "./index.html#image"},
            {"emoji": "📍", "label": "Map", "href": "./index.html#map"}]}
        built = pagelib.render_document(title="Grouped workshops", trusted_html="", css=sourceslib.bundled_css())
        built = pagelib.add_part(built, componentslib.component_parts("door", door, foot=True), scope=".ui-door-foot")
        built = pagelib.add_part(built, componentslib.component_parts("chrome", chromelib.chrome_hosting({"page_formats": []}, views=source)), at="top")
        built = pagelib.add_part(built, componentslib.component_parts("views", views, at="index.html",
                            groups=[("document", "convert"), ("image", "gif")],
                            home={"entry_titles": {"document": "Document workshop", "image": "Image workshop"}}))
        with serve_pages({"index.html": built}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (320, 1280):
                        page = browser.new_page(viewport={"width": width, "height": 848})
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto(origin + "/index.html#home")
                        page.wait_for_selector("#door[data-door_ready]")
                        home = page.locator("#home .ui-view-index a")
                        self.assertEqual(home.evaluate_all("rows => rows.map(a=>[a.getAttribute('href'),a.textContent])"),
                                         [["#document", "Document workshop"], ["#image", "Image workshop"], ["#map", "map"]])
                        home.first.click()
                        page.wait_for_function("globalThis.uiViews?.current === 'document'")
                        tabs = page.locator('[data-ui-view-group]:visible')
                        save = page.locator('.ui-chrome [data-menu="save"] [data-chrome-action]')
                        self.assertEqual(tabs.get_attribute("data-ui-view-group"), "document")
                        self.assertEqual(save.evaluate_all("rows => rows.map(a=>a.dataset.chromeAction)"), ["docx"])
                        page.locator("#draft").fill("変更中")
                        # 🧭 #808: 💾 left open, its words and a popover outside the views do not outlive a route change
                        menu = page.locator('.ui-chrome [data-menu="save"]')
                        menu.locator("> summary").click()
                        page.evaluate("""() => {document.querySelector('.ui-chrome [data-save-said]').textContent = '⏳ 🐍';
                            const card = Object.assign(document.createElement('div'), {id: 'stray', popover: 'manual', textContent: '🃏'});
                            document.body.append(card); card.showPopover()}""")
                        self.assertTrue(menu.evaluate("d => d.open") and page.evaluate("document.getElementById('stray').matches(':popover-open')"))
                        page.locator('[data-ui-nav="convert"]').click()
                        page.wait_for_function("uiViews.current === 'convert'")
                        self.assertEqual(page.evaluate("""[document.querySelector('.ui-chrome [data-menu=save]').open,
                            document.querySelector('.ui-chrome [data-save-said]').textContent, document.getElementById('stray').matches(':popover-open')]"""), [False, "", False])
                        self.assertTrue(page.locator("#converted").is_visible())
                        self.assertFalse(page.locator("#draft").is_visible())
                        self.assertEqual(save.evaluate_all("rows => rows.map(a=>a.dataset.chromeAction)"), ["html"])
                        self.assertEqual(page.input_value("#door-select"), "./index.html#document")
                        self.assertEqual(page.locator('[data-ui-nav="convert"]').get_attribute("aria-current"), "page")
                        page.locator('[data-ui-nav="document"]').click()
                        self.assertEqual(page.locator("#draft").input_value(), "変更中")
                        page.select_option("#door-select", "./index.html#image")
                        page.wait_for_function("uiViews.current === 'image'")
                        self.assertEqual(tabs.get_attribute("data-ui-view-group"), "image")
                        self.assertEqual(save.evaluate_all("rows => rows.map(a=>a.dataset.chromeAction)"), ["png"])
                        menu.locator("> summary").click()                                  # 💾 open on #image, then the framed #gif
                        page.locator('[data-ui-nav="gif"]').click()
                        page.wait_for_function("uiViews.current === 'gif'")
                        self.assertFalse(menu.evaluate("d => d.open"))
                        self.assertNotIn("png", save.evaluate_all("rows => rows.map(a=>a.dataset.chromeAction)"))   # while its frame loads too
                        page.wait_for_function("uiViews.current === 'gif' && document.querySelector('.ui-chrome [data-chrome-action=gif]')")
                        self.assertEqual(save.evaluate_all("rows => rows.map(a=>a.dataset.chromeAction)"), ["gif"])   # its own entries only
                        self.assertTrue(page.frame_locator("#gif iframe").locator("#animation").is_visible())
                        self.assertEqual(page.input_value("#door-select"), "./index.html#image")
                        page.select_option("#door-select", "./index.html#map")
                        page.wait_for_function("uiViews.current === 'map'")
                        self.assertEqual(tabs.count(), 0)
                        self.assertEqual(save.count(), 0)
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                        self.assertEqual(errors, [])
                        page.close()
                finally:
                    browser.close()

    def test_shared_history_only_acts_on_current_studio(self):
        """Real DOM, same-origin framed native controls, route changes, touch and keys."""
        from html import escape
        studio = ('<!doctype html><button type="button" data-chrome-history="undo">undo</button>'
                  '<button type="button" data-chrome-history="undo-2" disabled>undo 2</button>'
                  '<button type="button" data-chrome-history="hold">hold</button>'
                  '<button type="button" data-chrome-history="restore" disabled>restore</button>'
                  '<script>document.body.dataset.count=0;for(const b of document.querySelectorAll("button"))b.onclick=()=>{'
                  'document.body.dataset.count=+document.body.dataset.count+1;'
                  'if(b.dataset.chromeHistory==="hold")document.querySelector("[data-chrome-history=restore]").disabled=false;'
                  'if(b.dataset.chromeHistory==="undo")document.querySelector("[data-chrome-history=undo-2]").disabled=false;}</script>')
        body = ('<main class="ui-page"><h1>History</h1><section id="studio" hidden><iframe srcdoc="' + escape(studio) +
                '"></iframe></section><section id="notes"><h2>Notes</h2></section></main>'
                '<script>const show=n=>{for(const s of document.querySelectorAll("main>section"))s.hidden=s.id!==n;'
                'const p=document.getElementById(n),f=p.querySelector("iframe");'
                'document.dispatchEvent(new CustomEvent("ui-chrome-view",{detail:{name:n,root:f?f.contentDocument:p}}));}</script>')
        built = pagelib.render_document(trusted_html=body, title='History', css=sourceslib.bundled_css())
        with serve_pages({'history.html': pagelib.add_part(built, componentslib.component_parts('chrome', {}), at='top', scope='.ui-chrome')}) as origin:
            with sync_playwright() as playwright:
                browser = browser_engine(playwright).launch()
                try:
                    for width in (320, 1280):
                        for scheme in ('light', 'dark'):
                            with self.subTest(width=width, scheme=scheme):
                                page = browser.new_page(viewport={'width':width,'height':800}, color_scheme=scheme, has_touch=width==320)
                                errors = []
                                page.on('pageerror', lambda error: errors.append(str(error)))
                                page.goto(origin + '/history.html')
                                page.wait_for_selector('.ui-chrome[data-js]')
                                frame = page.frame_locator('#studio iframe')
                                page.evaluate("show('studio')")
                                menu = page.locator('[data-menu=more]')
                                choice = lambda key: menu.locator('[data-chrome-history-act="'+key+'"]')
                                expect(frame.locator('[data-chrome-history="undo"]')).to_be_hidden()
                                menu.locator('summary').press('Enter')
                                expect(choice('undo')).to_be_enabled()
                                expect(choice('undo-2')).to_be_disabled()
                                expect(choice('restore')).to_be_disabled()
                                history = menu.locator('[data-chrome-history-controls]')
                                panel = menu.locator('.ui-world-panel')
                                self.assertLessEqual(abs(history.bounding_box()['width'] - panel.evaluate('n => n.clientWidth - parseFloat(getComputedStyle(n).paddingLeft) - parseFloat(getComputedStyle(n).paddingRight)')), 2)
                                self.assertLessEqual(menu.locator('[data-scroll="top"]').bounding_box()['height'], 56)
                                self.assertEqual(choice('undo').evaluate('n=>getComputedStyle(n).opacity'), '1')
                                self.assertEqual(choice('undo-2').evaluate('n=>getComputedStyle(n).opacity'), '0.45')
                                self.assertEqual(choice('undo-2').evaluate('n=>getComputedStyle(n).cursor'), 'not-allowed')
                                if width == 320:
                                    choice('undo').tap()
                                else:
                                    choice('undo').press('Enter')
                                expect(frame.locator('body')).to_have_attribute('data-count','1')
                                expect(choice('undo-2')).to_be_enabled()
                                choice('hold').click()
                                expect(choice('restore')).to_be_enabled()
                                choice('restore').click()
                                expect(frame.locator('body')).to_have_attribute('data-count','3')
                                page.evaluate("show('notes')")
                                if menu.get_attribute('open') is None:
                                    menu.locator('summary').click()
                                for k in ('undo','undo-2','redo','redo-2','hold','restore'):
                                    expect(choice(k)).to_be_disabled()
                                page.evaluate("show('studio')")
                                expect(choice('undo')).to_be_enabled()
                                expect(frame.locator('body')).to_have_attribute('data-count','3')
                                assert not errors, errors
                                page.close()
                finally:
                    browser.close()

    def test_each_view_of_a_screen_brings_its_rows_and_its_keys_go_to_it(self):
        """🧰 A screen of two views: a panel of its own and a framed app. Each declares its rows (chrome_rows_script); the chrome places
        the shown one's in ⚙️ and ⋯ (chrome_hosting), sends its keys to that view (the frame's document for the app), and hides what
        they stand in for there; the page's own declaration holds throughout."""
        studio = ("<!doctype html><html><head><meta http-equiv='Content-Security-Policy' content=\"style-src 'self'\"></head><body>"   # 🛡️ a studio's CSP: no inline style
                  "<header id='studio-head'>🏭 own bar</header><main>studio <button id='own-labels' data-ui-labels-switch>💻</button></main>"
                  + chromelib.chrome_rows_script({'screen': [{'label': '📋 シェルフ', 'key': 'shelf'}], 'replaces': '#studio-head'})
                  + "<script>document.body.dataset.uiTheme='green';document.addEventListener('ui-chrome-action',e=>{document.body.dataset.heard=e.detail.key})</script></body></html>")
        notes = ('<button id="own-layout">🔀</button><button data-ui-labels-switch>💻</button>'                # its own 💻 row, declared: one row, not two
                 + chromelib.chrome_rows_script({'settings': [{'label': '🔀 Layout', 'key': 'layout', 'options': [{'label': 'Grid', 'value': 'grid'}, {'label': 'List', 'value': 'list'}]}],
                                          'screen': [{'label': '💻 ⇄ 📱 notes', 'key': 'labels'}], 'replaces': '#own-layout'}))
        screen = ("<script>const show=n=>{for(const s of document.querySelectorAll('main > section'))s.hidden=s.id!==n;const p=document.getElementById(n),t=p.querySelector(':scope>template');"
                  "if(t)p.replaceChildren(t.content.cloneNode(true));const f=p.querySelector('iframe'),"
                  "tell=()=>document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:n,root:f?f.contentDocument:p}}));if(f&&!f.dataset.ready)f.addEventListener('load',()=>{f.dataset.ready=1;tell()},{once:true});else tell()};"
                  "document.getElementById('notes').addEventListener('ui-chrome-action',e=>{document.body.dataset.heard=e.detail.key+'='+e.detail.value})</script>")
        body = ('<main class="ui-page"><h1>Screen</h1><nav id="own-menu">old ⚙</nav><section id="studio" hidden><template><iframe srcdoc="' + __import__('html').escape(studio) + '"></iframe></template></section>'
                + '<section id="notes" hidden><template>' + notes + '</template></section></main>' + screen + chromelib.chrome_rows_script({'replaces': '#own-menu'}))
        built = pagelib.render_document(trusted_html=body, title='Screen', css=sourceslib.bundled_css())
        spec = chromelib.chrome_hosting({}, built, {'studio': studio, 'notes': notes})
        with serve_pages({'screen.html': pagelib.add_part(built, componentslib.component_parts('chrome', spec), at='top', scope='.ui-chrome')}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/screen.html')
                    page.wait_for_selector('.ui-chrome[data-js]')
                    self.assertFalse(page.is_visible('#own-menu'))                                    # the page's own declaration
                    page.evaluate("show('studio')")
                    frame = page.frame_locator('#studio iframe')
                    page.wait_for_selector('.ui-chrome [data-menu="more"] [data-chrome-action="shelf"]', state='attached')
                    self.assertEqual(frame.locator('#studio-head').evaluate("n => getComputedStyle(n).display"), 'none')
                    page.click('.ui-chrome [data-menu="more"] > summary')
                    page.click('.ui-chrome [data-chrome-action="shelf"]')
                    self.assertEqual(frame.locator('body').get_attribute('data-heard'), 'shelf')       # the key went into the frame
                    self.assertIsNone(page.get_attribute('body', 'data-heard'))
                    page.click('.ui-chrome [data-menu="more"] > summary')
                    self.assertEqual(page.locator('.ui-chrome [data-chrome-action="labels"]').count(), 1)
                    page.click('.ui-chrome [data-chrome-action="labels"]')                              # 💻 ⇄ 📱: no declaration, the switch is there
                    self.assertEqual(frame.locator('body').get_attribute('data-heard'), 'labels')
                    self.assertTrue(frame.locator('#own-labels').is_visible())                         # ⋯ says it too; the studio keeps its own
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    page.select_option('.ui-chrome [data-ui-theme-switch]', 'red')                    # 🎨 reaches the frame
                    self.assertEqual(frame.locator('body').get_attribute('data-ui-theme'), 'red')
                    page.select_option('.ui-chrome [data-ui-theme-switch]', '')                       # and "its own" is the studio's again
                    self.assertEqual(frame.locator('body').get_attribute('data-ui-theme'), 'green')
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    page.evaluate("show('notes')")
                    self.assertEqual(page.locator('.ui-chrome [data-chrome-action="shelf"]').count(), 0)  # the studio's rows left with it
                    self.assertEqual(page.locator('.ui-chrome [data-chrome-action="labels"]').all_text_contents(), ['💻 ⇄ 📱 notes'])
                    self.assertFalse(page.is_visible('#own-layout'))
                    page.click('.ui-chrome [data-menu="settings"] > summary')
                    page.select_option('.ui-chrome [data-chrome-choice="layout"]', 'list')
                    self.assertEqual(page.get_attribute('body', 'data-heard'), 'layout=list')
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


class ChromeHelpBrowserTests(unittest.TestCase):
    def test_help_and_manual_follow_the_view_and_reuse_the_existing_dialogs(self):
        """Existing BTK server and Chromium; 320/1280 × light/dark. No chat or worker."""
        def view(key, label):
            steps = [{"target": f"#{key}-target", "title": label + " ヒント", "text": "操作対象"},
                     {"target": f"#{key}-target", "title": label + " 次の手順", "text": "確認"}]
            guide = overlaylib.tour_html(steps, id=key + "-hint", open=False, chrome_help=True)
            # A tiny image fixture tests the sheet's display boundary, not BTK recording.
            image = ('<img width="960" height="480" alt="操作手順" src="data:image/gif;base64,'
                     'R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7">')
            manual = overlaylib.sheet_html(image, id=key + "-manual", title=label + " マニュアル",
                                   open_label="📖 マニュアル", chrome_help=True)
            return f'<button id="{key}-target">操作</button>' + guide + manual

        body = ('<main class="ui-page"><section id="first">' + view("a", "A") + '</section>'
                '<section id="second" hidden>' + view("b", "B") + '</section></main>'
                + sharedlib.module_script(sourceslib.js_source("sheet.js"))
                + sharedlib.module_script(sourceslib.js_source("coachmark.js")))
        def page_html(theme, chrome=True):
            page = pagelib.render_document(trusted_html=body, title="Help", theme=theme, css=bundled_css())
            return pagelib.add_part(page, componentslib.component_parts("chrome", {}), at="top", scope=".ui-chrome") if chrome else page

        pages = {theme + ".html": page_html(theme) for theme in ("github-like", "terminal")}
        pages["standalone.html"] = page_html("github-like", chrome=False)
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for theme in ("github-like", "terminal"):
                    for width in (320, 1280):
                        with browser.new_context(viewport={"width": width, "height": 900}) as context:
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.goto(origin + "/" + theme + ".html")
                            ask = page.locator('[data-ui-chrome] [data-menu="help"] > summary')    # ❓ the view's manual
                            tip = page.locator('[data-ui-chrome] [data-menu="hint"] > summary')    # 💡 its hints
                            hint = page.locator('[data-menu="hint"] [data-chrome-help-row="hint"] button')
                            manual = page.locator('[data-menu="help"] [data-chrome-help-row="manual"] button')
                            expect(hint).to_have_count(1)
                            expect(manual).to_have_count(1)
                            expect(page.locator('[data-menu="more"] [data-chrome-help-row]')).to_have_count(0)
                            expect(ask).to_be_visible()
                            expect(tip).to_be_visible()
                            expect(page.locator('#first [data-chrome-help]').first).to_be_hidden()
                            expect(page.locator("dialog[open]")).to_have_count(0)
                            ask.click()                                                             # one manual: ❓ opens it at once
                            expect(page.locator("#a-manual")).to_be_visible()
                            expect(page.locator("#a-manual img")).to_be_visible()
                            assert page.locator("#a-manual img").evaluate("n => n.complete && n.naturalWidth > 0")
                            assert page.locator("#a-manual").evaluate("n => n.scrollWidth <= n.clientWidth + 1")
                            page.keyboard.press("Escape")
                            expect(page.locator("#a-manual")).not_to_be_visible()
                            tip.click()
                            expect(page.locator("#a-hint-1")).to_be_visible()
                            expect(page.locator("#a-hint [data-ui-coach-ring]").first).to_be_visible()
                            page.locator('#a-hint-1 [value="next"]').click()
                            expect(page.locator("#a-hint-2")).to_be_visible()
                            page.evaluate("""() => {
                                document.getElementById('first').hidden = true;
                                const root = document.getElementById('second');
                                root.hidden = false;
                                document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:'second',root}}));
                            }""")
                            expect(page.locator("dialog[open]")).to_have_count(0)
                            expect(hint).to_have_count(1)
                            expect(manual).to_have_count(1)
                            tip.click()
                            expect(page.locator("#b-hint-1")).to_be_visible()
                            page.keyboard.press("Escape")
                            ask.click()
                            expect(page.locator("#b-manual")).to_be_visible()
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                            assert not errors, errors
                with browser.new_context(viewport={"width": 320, "height": 900}) as context:
                    page = context.new_page()
                    page.goto(origin + "/standalone.html")
                    page.locator('#first [data-chrome-help="hint"]').click()
                    expect(page.locator("#a-hint-1")).to_be_visible()
                    page.keyboard.press("Escape")
                    page.locator('#first [data-chrome-help="manual"]').click()
                    expect(page.locator("#a-manual")).to_be_visible()
            finally:
                browser.close()


class BubbleBrowserTests(unittest.TestCase):
    """bubble_html (#269 投稿3-15) in Chromium on a phone (390x844) and a PC (1440x900): beside the body text on a PC (either side, tail
    toward the text), full width between paragraphs on a phone; the slot holds a card, an image and a link without spilling; readable in
    every theme; Tab reaches the link inside; nothing moves."""

    BESIDE = ("(b, p) => { const r = document.createRange(); r.selectNodeContents(p); const box = b.getBoundingClientRect();"
              " const lines = [...r.getClientRects()].filter(l => l.bottom > box.top && l.top < box.bottom);"
              " return [lines.length, lines.every(l => l.right <= box.left - 20 || l.left >= box.right + 20)] }")

    def test_the_bubble_stands_beside_the_text_on_a_pc_and_between_paragraphs_on_a_phone(self):
        from pswlib.components import component_document
        from pswlib.parts import card
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        words = ' '.join(['The body text goes on and on so that it wraps around the bubble for a few lines on a wide screen.'] * 4)
        image = ('<img alt="wide" width="1200" height="300" src="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22'
                 ' width=%221200%22 height=%22300%22%3E%3Crect width=%221200%22 height=%22300%22 fill=%22teal%22/%3E%3C/svg%3E">')
        second = formslib.bubble_html(trusted_html=card('In a card', title='Card') + image + '<table><tr>' + '<td>cell_without_breaks_' * 30 + '</tr></table><p><a id="inside" href="#inside">a link</a></p>',
                                speaker='Ren', side='start', id='b2')
        page_html = component_document('bubble', 'A short remark beside the text.', speaker='Myon', id='b1', document_title='Bubble')
        page_html = page_html.replace('</main>', f'<p id="p1">{words}</p>{second}<p id="p2">{words}</p></main>', 1)
        with serve_pages({'bubble.html': page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            page = browser.new_page(viewport=viewport, has_touch=touch, is_mobile=touch)
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/bubble.html')
                            b1, b2, p1, p2 = (page.locator(s) for s in ('#b1', '#b2', '#p1', '#p2'))
                            self.assertEqual(b1.get_attribute('role'), 'note')
                            self.assertEqual(b1.get_attribute('aria-label'), 'Myon')
                            box1, box2, main = b1.bounding_box(), b2.bounding_box(), page.locator('main').bounding_box()
                            tail = b1.evaluate("b => { const s = getComputedStyle(b, '::before'); return [s.content, s.left, s.top] }")
                            if touch:
                                for box in (box1, box2):                                          # full width between paragraphs
                                    self.assertGreater(box['width'], main['width'] - 60)
                                self.assertGreaterEqual(p1.bounding_box()['y'], box1['y'] + box1['height'])
                                self.assertGreaterEqual(p2.bounding_box()['y'], box2['y'] + box2['height'])
                                self.assertEqual(tail, ['""', '24px', '-8px'])                   # tail up toward the text above
                            else:
                                for bubble, para, at_end in ((b1, p1, True), (b2, p2, False)):
                                    box = bubble.bounding_box()
                                    self.assertLess(box['width'], main['width'] * 0.45)
                                    self.assertGreater(box['width'], main['width'] * 0.3)
                                    lines, clear = bubble.evaluate(self.BESIDE, para.element_handle())
                                    self.assertGreater(lines, 1)                                  # the text runs beside it ...
                                    self.assertTrue(clear)                                        # ... without touching it
                                    if at_end:
                                        self.assertGreater(box['x'], main['x'] + main['width'] / 2)
                                    else:
                                        self.assertLess(box['x'] + box['width'], main['x'] + main['width'] / 2)
                                self.assertEqual(tail, ['""', '-8px', '16px'])                   # tail toward the text on its left
                                left, right = b2.evaluate("b => { const s = getComputedStyle(b, '::before'); return [s.left, s.right] }")
                                self.assertEqual(right, '-8px')                                  # the start bubble's tail points right
                                self.assertGreater(float(left[:-2]), box2['width'] / 2)
                            slot = b2.locator('[data-ui-slot]').bounding_box()
                            who = b2.locator('.ui-bubble-who').bounding_box()
                            self.assertLess(b2.locator('.ui-card').bounding_box()['y'] - who['y'] - who['height'], 5)   # no stray margin at the top ...
                            last, box2 = b2.locator('[data-ui-slot] > p').bounding_box(), b2.bounding_box()
                            self.assertLess(box2['y'] + box2['height'] - last['y'] - last['height'], 14)              # ... or the bottom of the slot
                            if touch:
                                p1box = p1.bounding_box()
                                self.assertGreaterEqual(box2['y'] - p1box['y'] - p1box['height'], 19)       # room for the tail
                            for inner in ('.ui-card', 'img', 'table'):
                                ibox = b2.locator(inner).bounding_box()
                                self.assertGreaterEqual(ibox['x'], slot['x'] - 0.5)
                                self.assertLessEqual(ibox['x'] + ibox['width'], slot['x'] + slot['width'] + 0.5)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            for _ in range(12):                                                   # keyboard: Tab reaches the link inside
                                page.keyboard.press('Tab')
                                if page.evaluate('document.activeElement.id') == 'inside':
                                    break
                            self.assertEqual(page.evaluate('document.activeElement.id'), 'inside')
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                fg, who, bg = b1.evaluate(f"b => {{ const rgb = {RGB}; return [rgb(getComputedStyle(b).color),"
                                                          f" rgb(getComputedStyle(b.querySelector('.ui-bubble-who')).color), rgb(getComputedStyle(b).backgroundColor)] }}")
                                self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, (theme, fg, bg))
                                self.assertGreaterEqual(contrast_ratio(who, bg), 4.5, (theme, who, bg))
                            self.assertEqual(errors, [])
                            page.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844}, forced_colors='active')
                    page.goto(origin + '/bubble.html')
                    tail = page.locator('#b1').evaluate("b => { const s = getComputedStyle(b, '::before'); return [s.borderTopColor, s.borderRightColor] }")
                    self.assertEqual(tail[0], page.evaluate("c => { const e = document.body.appendChild(document.createElement('i')); e.style.color = c;"
                                                            " return getComputedStyle(e).color }", 'CanvasText'))   # the tail keeps its outline ...
                    self.assertEqual(tail[1], 'rgba(0, 0, 0, 0)')                                  # ... and stays a corner, not a diamond
                finally:
                    browser.close()

    EDGES = ("b => { const s = getComputedStyle(b, '::before'), t = new DOMMatrix(s.transform), on = c => c !== 'rgba(0, 0, 0, 0)';"
             " return [[on(s.borderTopColor), on(s.borderRightColor), on(s.borderBottomColor), on(s.borderLeftColor)],"
             " Math.round(Math.atan2(t.b, t.a) * 180 / Math.PI), s.left, s.right] }")

    def test_the_bubble_follows_the_writing_direction_and_keeps_its_corner_in_forced_colors(self):
        """side= is logical: in a right-to-left page "end" is on the left and "start" on the right, and every tail still points at the
        text (the square turns the other way and the coloured edges are logical), also when forced colours paint them CanvasText."""
        from pswlib.components import component_document
        words = ' '.join(['The body text goes on and on so that it wraps around the bubble for a few lines on a wide screen.'] * 4)
        page_html = component_document('bubble', 'A remark.', speaker='Myon', id='b1', document_title='Bubble')
        page_html = page_html.replace('</main>', f'<p id="p1">{words}</p>{formslib.bubble_html("Another.", side="start", id="b2")}<p id="p2">{words}</p></main>', 1)
        rtl = re.sub(r'<html\b', '<html dir="rtl"', page_html, count=1)
        T, R, B, L = range(4)
        corner = lambda *sides: [i in sides for i in range(4)]  # noqa: E731
        # (page, width) -> (b1 edges, b1 turn, b2 edges, b2 turn): the coloured edges meet at the corner that points at the text
        expected = {('ltr', 390): (corner(T, L), 45, corner(T, L), 45), ('rtl', 390): (corner(T, R), -45, corner(T, R), -45),
                    ('ltr', 1440): (corner(L, B), 45, corner(T, R), 45), ('rtl', 1440): (corner(R, B), -45, corner(T, L), -45)}
        with serve_pages({'ltr.html': page_html, 'rtl.html': rtl}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for (name, width), (edges1, turn1, edges2, turn2) in expected.items():
                        for forced in ('none', 'active'):
                            with self.subTest(page=name, width=width, forced=forced):
                                page = browser.new_page(viewport={'width': width, 'height': 900}, forced_colors=forced)
                                page.goto(f'{origin}/{name}.html')
                                b1, b2, main = page.locator('#b1'), page.locator('#b2'), page.locator('main').bounding_box()
                                got1, got2 = b1.evaluate(self.EDGES), b2.evaluate(self.EDGES)
                                self.assertEqual(got1[:2], [edges1, turn1])
                                self.assertEqual(got2[:2], [edges2, turn2])
                                if forced == 'active':
                                    colour = b1.evaluate("b => getComputedStyle(b, '::before').borderTopColor" if edges1[T] else
                                                         "b => getComputedStyle(b, '::before').borderBottomColor")
                                    self.assertEqual(colour, page.evaluate("c => { const e = document.body.appendChild(document.createElement('i'));"
                                                                           " e.style.color = c; return getComputedStyle(e).color }", 'CanvasText'))
                                if width == 1440:
                                    box1, box2 = b1.bounding_box(), b2.bounding_box()
                                    middle = main['x'] + main['width'] / 2
                                    end_left = name == 'rtl'
                                    self.assertEqual(box1['x'] + box1['width'] < middle, end_left)       # "end" follows the direction
                                    self.assertEqual(box2['x'] + box2['width'] < middle, not end_left)
                                    for bubble, para in ((b1, '#p1'), (b2, '#p2')):
                                        lines, clear = bubble.evaluate(self.BESIDE, page.locator(para).element_handle())
                                        self.assertGreater(lines, 1)
                                        self.assertTrue(clear)
                                    self.assertEqual(got1[3 if end_left else 2], '-8px')                  # the tail sticks out toward the text
                                    self.assertEqual(got2[2 if end_left else 3], '-8px')
                                else:
                                    self.assertEqual(got1[3 if name == 'rtl' else 2], '24px')
                                page.close()
                finally:
                    browser.close()


class DoorBrowserTests(unittest.TestCase):
    """Door-to-Door in Chromium: the page's seeded draw, notation and pull-down equal Python's, and the pull-down really goes there."""

    def test_the_seeded_draw_the_options_and_the_notation_equal_pythons(self):
        import random
        import pysaiyanweboo
        from pswlib.site import example_data
        from pswlib.components import component_document
        from pswlib.doors import door_draw, door_options, door_validate, emoji_path, mulberry32   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
        door = door_validate(example_data('door'))
        with serve_pages({'door.html': component_document("door", door)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/door.html')
                    seeds = [0, 1, 2, 7, 2 ** 31, 2 ** 32 - 1, 20261103, 4294967295 - 12345] + [random.Random(11).randrange(2 ** 32) for _ in range(200)]
                    got = page.evaluate('seeds => seeds.map(s => { const g = pswbDoor.mulberry32(s); return Array.from({length: 12}, () => g()) })', seeds)
                    for seed, row in zip(seeds, got):
                        gen = mulberry32(seed)
                        self.assertEqual(row, [next(gen) for _ in range(12)], seed)                    # the same floats, bit for bit
                    shapes = [(1, 1), (5, 0), (5, 5), (6, 3), (14, 3), (64, 8), (193, 3)]
                    cases = [[seed, count, k] for seed in seeds for count, k in shapes]
                    got = page.evaluate('cases => cases.map(c => pswbDoor.doorDraw(...c))', cases)
                    self.assertEqual(got, [door_draw(*c) for c in cases])
                    got = page.evaluate('([door, seeds]) => seeds.map(s => pswbDoor.doorOptions(door, s).map(o => [o.href, o.current, o.drawn]))', [door, seeds[:60]])
                    self.assertEqual(got, [[[o['href'], o['current'], o['drawn']] for o in door_options(door, s)] for s in seeds[:60]])
                    # Notation: random mixes of known and unknown emoji, arrows, spaces and variation selectors.
                    rng = random.Random(5)
                    known = [p['emoji'] for p in door['pages']] + ['🗺', '🏠\ufe0e', '🕸', '🎛']
                    bits = known + ['🦄', '→', '↔', '→', '↔', ' ', '\u3000', '\n', '\ufe0f', '', '-', 'a']
                    notations = [''.join(rng.choice(bits) + rng.choice(['', ' ']) for _ in range(rng.randint(0, 7))) for _ in range(600)]
                    notations += ['🏠 ↔︎ 🧭', '🏠 → 🧭 → 🎨 ↔ 📋', '→', '🏠 →', '🌐 ↔ 🌐']
                    got = page.evaluate("""([notes, pages]) => notes.map(n => { try { return {ok: pswbDoor.emojiPath(n, pages)} } catch (e) { return {error: true} } })""", [notations, door['pages']])
                    for note, result in zip(notations, got):
                        try:
                            expected = {'ok': emoji_path(note, door['pages'])}
                        except ValueError:
                            expected = {'error': True}
                        self.assertEqual(result, expected, repr(note))
                    self.assertGreater(sum('ok' in r for r in got), 50)
                    self.assertGreater(sum('error' in r for r in got), 50)
                    self.assertEqual(page.evaluate('pswbDoor.emojiKey("🗺\ufe0f\u3000 \ufe0e")'), sharedlib.emoji_key('🗺\ufe0f\u3000 \ufe0e'))
                    # The page's first render equals the Python-rendered options.
                    html = component_document("door", door)
                    import re
                    server_side = re.findall(r'<option value="([^"]*)"', html)
                    page_side = page.evaluate("[...document.querySelectorAll('[data-door-select] option')].map(o => o.getAttribute('value'))")
                    self.assertEqual([v.replace('&amp;', '&') for v in server_side], page_side)
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_the_door_draws_the_headings_python_wrote_and_says_them_in_the_language(self):
        """🚪 A door whose pages stand under headings (path): door.js draws the groups and names door_html wrote, and 🌐's words reach
        the group, the second heading and the name. 📱 On a narrow window a heading that leads a name is its emoji, the row it showed
        stays, and as the page's foot the pull-down takes 📦's room."""
        import pysaiyanweboo
        spec = {'schema': 'pswb-door/1', 'current': './a.html', 'k': 0, 'pages': [
            {'emoji': '🏠', 'label': 'Home', 'href': './home.html'}, {'emoji': '🅰️', 'label': 'A', 'href': './a.html', 'path': ['🧰 道具']},
            {'emoji': '🅱️', 'label': '地図', 'href': './b.html', 'path': ['🧰 道具', '🪐 エリア']}, {'emoji': '🅱️', 'label': 'C', 'href': './c.html', 'path': ['🚀 Projects']}]}
        row = doorlib.door_html(spec, compact=True)
        doc = pagelib.render_document(trusted_html='<main class="ui-page"><h1>A</h1></main>' + row
                                            + sharedlib.module_script(sourceslib.js_source('door.js')), title='A', css=sourceslib.bundled_css())
        foot = doorlib.stamp_page_size(pagelib.render_document(      # the same door as the page's foot, with a link and 📦
            trusted_html='<main class="ui-page"><h1>A</h1></main>'
            + doorlib.door_html(spec, foot=True, links=[{'emoji': '🐦', 'label': 'X', 'href': 'https://example.com/'}], size=True)
            + sharedlib.module_script(sourceslib.js_source('door.js')), title='A', css=sourceslib.bundled_css()))
        with serve_pages({'a.html': doc, 'foot.html': foot}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 768, 'height': 640})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/a.html')
                    page.wait_for_selector('#door[data-door_ready]')
                    drawn = page.evaluate("document.querySelector('[data-door-select]').innerHTML")
                    self.assertEqual(drawn.replace(' selected=""', '').replace(' disabled=""', ''), re.search(r'data-door-select>(.*)</select>', row)[1].replace(' selected disabled', ''))
                    self.assertEqual(page.evaluate("document.querySelector('[data-door-select]').selectedOptions[0].textContent"), '🅰️ A (current)')
                    page.evaluate("""() => { const box = document.querySelector('#door'); box.dataset.lang = 'en';
                        box.dataset.words = JSON.stringify({'道具': 'Tools', 'エリア': 'Areas', '地図': 'Map'}); box.dispatchEvent(new Event('ui-lang')) }""")
                    said = page.evaluate("[...document.querySelectorAll('[data-door-select] optgroup')].map(g => [g.label, [...g.children].map(o => o.textContent)])")
                    self.assertEqual(said, [['🧰 Tools', ['🅰️ A (current)', '🪐 Areas › 🅱️ Map']], ['🚀 Projects', ['🅱️ C']]])
                    rows = "[...document.querySelectorAll('[data-door-select] option')].map(o => [o.textContent, o.getAttribute('aria-label')])"
                    page.evaluate("document.querySelector('[data-door-select]').value = './b.html'")            # a place a page set (a view's)
                    page.set_viewport_size({'width': 392, 'height': 640})                                        # 📱 narrow: the heading is its emoji,
                    page.wait_for_function("document.querySelector('[data-door-select]').selectedOptions[0].textContent === '🪐 › 🅱️ Map'")   # and the row stays
                    self.assertEqual(page.evaluate(rows), [['🏠 Home', None], ['🅰️ A (current)', None], ['🪐 › 🅱️ Map', '🪐 Areas › 🅱️ Map'], ['🅱️ C', None]])
                    page.set_viewport_size({'width': 768, 'height': 640})
                    page.wait_for_function("document.querySelector('[data-door-select]').selectedOptions[0].textContent === '🪐 Areas › 🅱️ Map'")
                    self.assertEqual(page.evaluate(rows)[2], ['🪐 Areas › 🅱️ Map', None])
                    fits = """() => { const foot = document.querySelector('.ui-door-foot'), select = foot.querySelector('select');
                        return [getComputedStyle(foot.querySelector('.ui-door-size')).display, Math.round(select.getBoundingClientRect().width), foot.getBoundingClientRect().height,
                                getComputedStyle(select).textOverflow, document.documentElement.scrollWidth <= innerWidth] }"""
                    page.goto(origin + '/foot.html')
                    page.wait_for_selector('#door[data-door_ready]')
                    shown, wide, tall, cut, inside = page.evaluate(fits)
                    self.assertEqual((shown, cut, inside), ('block', 'ellipsis', True))
                    page.set_viewport_size({'width': 392, 'height': 640})
                    shown, narrow, height, cut, inside = page.evaluate(fits)
                    self.assertEqual((shown, height, cut, inside), ('block', tall, 'ellipsis', True))
                    self.assertTrue(0 < narrow < wide)
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_the_compact_pulldown_goes_there_and_the_same_door_opens_after_the_way_back(self):
        """🚪 door_html(compact=True) on two pages: only 🚪 and the pull-down are drawn (one 56px row), a choice goes there, the browser's
        own way back shows the current page again, the same door opens a second time, and a guard can still stop a trip."""
        import pysaiyanweboo
        from pswlib.doors import door_html   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
        pages_of = lambda current: {'schema': 'pswb-door/1', 'current': current, 'k': 0, 'pages': [
            {'emoji': '🏠', 'label': 'Home', 'href': './home.html'}, {'emoji': '🅰️', 'label': 'A', 'href': './a.html'},
            {'emoji': '🅱️', 'label': 'B', 'href': './b.html'}]}
        doc = lambda current, words: pagelib.render_document(
            trusted_html=f'<main class="ui-page"><h1 id="here">{words}</h1></main>' + door_html(pages_of(current), compact=True)
            + sharedlib.module_script(sourceslib.js_source('door.js')), title=words, css=sourceslib.bundled_css())
        shown = "() => document.querySelector('[data-door-select]').selectedOptions[0].textContent"
        with serve_pages({'a.html': doc('./a.html', 'A'), 'b.html': doc('./b.html', 'B'), 'home.html': '<p id=here>HOME</p>'}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (320, 1280):
                        with self.subTest(width=width):
                            page = browser.new_page(viewport={'width': width, 'height': 640})
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/a.html')
                            page.wait_for_selector('#door[data-door_ready]')
                            self.assertEqual(page.evaluate(shown), '🅰️ A (current)')
                            drawn = page.evaluate("[...document.querySelectorAll('#door *')].filter(e => e.offsetParent && e.tagName !== 'OPTION' && e.getBoundingClientRect().width > 1).map(e => e.tagName)")
                            self.assertEqual(drawn, ['LABEL', 'SPAN', 'SELECT'])                    # 🚪 and the pull-down: no heading, button or notation
                            box, select = page.locator('#door').bounding_box(), page.locator('[data-door-select]').bounding_box()
                            self.assertAlmostEqual(box['height'], 56, delta=1)       # one row
                            self.assertGreaterEqual(select['height'], 40)
                            self.assertLessEqual(select['x'] + select['width'], width)
                            self.assertEqual(page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth'), 0)
                            self.assertEqual(page.locator('[data-door-select]').evaluate('e => e.labels[0].textContent'), '🚪Door-to-Door')   # its name is read
                            page.locator('[data-door-select]').select_option(label='🅱️ B')
                            page.wait_for_url('**/b.html')
                            page.wait_for_selector('#door[data-door_ready]')
                            self.assertEqual(page.evaluate(shown), '🅱️ B (current)')
                            page.go_back()                                                         # the browser's own way back
                            page.wait_for_url('**/a.html')
                            page.wait_for_function(shown + " === '🅰️ A (current)'")
                            page.locator('[data-door-select]').select_option(label='🅱️ B')          # the same door, a second time
                            page.wait_for_url('**/b.html')
                            page.wait_for_selector('#door[data-door_ready]')
                            page.evaluate("document.querySelector('[data-ui-door]').addEventListener('ui-door-leave', e => e.preventDefault(), {once: true})")
                            page.locator('[data-door-select]').select_option(label='🏠 Home')        # a guard stops the trip; no status line is needed
                            self.assertEqual(page.url, origin + '/b.html')
                            self.assertEqual(page.evaluate(shown), '🅱️ B (current)')
                            page.locator('[data-door-select]').select_option(label='🏠 Home')
                            page.wait_for_url('**/home.html')
                            self.assertEqual(page.locator('#here').text_content(), 'HOME')
                            self.assertEqual(errors, [])
                            page.close()
                finally:
                    browser.close()

    def test_the_pulldown_goes_there_can_be_stopped_and_draws_again(self):
        import json
        from pswlib.components import component_document
        from pswlib.doors import door_options, door_validate   # 🚪 #710: Door-to-Door lives in pswlib/doors.py
        spec = {'schema': 'pswb-door/1', 'current': './door.html', 'k': 2, 'seed': 3, 'pages': [
            {'emoji': '🏠', 'label': 'Home', 'href': './home.html'}, {'emoji': '🚪', 'label': 'Door', 'href': './door.html'},
            {'emoji': '🅰️', 'label': 'A', 'href': './a.html', 'group': 'discover'}, {'emoji': '🅱️', 'label': 'B', 'href': './b.html', 'group': 'discover'},
            {'emoji': '🆎', 'label': 'C', 'href': './c.html', 'group': 'discover'}, {'emoji': '🆑', 'label': 'D', 'href': './d.html#frag', 'group': 'discover'}]}
        door = door_validate(spec)
        pages = {'door.html': component_document("door", spec), 'home.html': '<title>home</title><p id=here>HOME</p>', 'a.html': '<p id=here>A</p>',
                 'b.html': '<p id=here>B</p>', 'c.html': '<p id=here>C</p>', 'd.html': '<p id=here>D</p>'}
        with serve_pages(pages) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    page.add_init_script('window.__rnd = [0.25, 0.5]; Math.random = () => window.__rnd.shift() ?? 0.75')
                    page.goto(origin + '/door.html')
                    select = page.locator('[data-door-select]')
                    labels = lambda: [o.text_content() for o in page.locator('[data-door-select] option').all()]
                    self.assertEqual(labels()[0], '🏠 Home')
                    self.assertIn('🚪 Door (current)', labels())
                    self.assertTrue(page.locator('[data-door-select] option:disabled').text_content().endswith('(current)'))
                    # Draw again: the page picks a seed with Math.random and shows exactly what Python draws for that seed.
                    page.locator('[data-door-draw]').click()
                    seed = int(0.25 * 4294967296)
                    expected = [f"{o['emoji']} {o['label']}" + (' (current)' if o['current'] else '') for o in door_options(door, seed)]
                    self.assertEqual(labels(), expected)
                    self.assertIn(f'seed {seed}', page.locator('[data-door-status]').text_content())
                    # A guard can stop the trip: nothing opens and the pull-down goes back.
                    page.evaluate("document.querySelector('[data-ui-door]').addEventListener('ui-door-leave', e => e.preventDefault(), {once: true})")
                    select.select_option(label='🏠 Home')
                    self.assertEqual(page.url, origin + '/door.html')
                    self.assertIn('Staying here', page.locator('[data-door-status]').text_content())
                    # Otherwise it goes there, a fragment included.
                    select.select_option(label='🏠 Home')
                    page.wait_for_url('**/home.html')
                    self.assertEqual(page.locator('#here').text_content(), 'HOME')
                    page.goto(origin + '/door.html')
                    target = next(o for o in door_options(door) if o['drawn'])
                    select.select_option(index=[i for i, o in enumerate(door_options(door)) if o['href'] == target['href']][0])
                    page.wait_for_url('**' + target['href'].lstrip('.'))
                    # The notation panel shows the pages in order, with the way back; an unknown emoji shows the problem and no list.
                    page.goto(origin + '/door.html')
                    page.locator('[data-door-notation]').fill('🏠 ↔ 🅰️')
                    self.assertEqual(page.locator('[data-door-path] a').all_text_contents(), ['./home.html', './a.html', './home.html'])
                    self.assertEqual(page.locator('[data-door-path] a').first.get_attribute('href'), './home.html')
                    page.locator('[data-door-notation]').fill('🏠 → 🦄')
                    self.assertEqual(page.locator('[data-door-path] li').count(), 0)
                    self.assertIn('unknown page emoji', page.locator('[data-door-note]').text_content())
                finally:
                    browser.close()


class ConclusionBrowserTests(unittest.TestCase):
    """conclusion_html (#269 投稿3-16) in Chromium on a phone (390x844) and a PC (1440x900): a full-width box with a thick starting bar in
    the theme's colour, a bold title, readable text and title in every theme (warn in its own colour), no overflow, nothing moves."""

    def test_the_box_is_full_width_and_readable_in_every_theme(self):
        from pswlib.components import component_document
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        page_html = component_document('conclusion', 'A_conclusion_with_a_long_unbroken_word_' * 4, document_title='Conclusion')
        warn = formslib.conclusion_html(trusted_html='<ul><li>Check the deadline.</li></ul>', title='Caution', tone='warn')
        page_html = page_html.replace('</main>', f'<p id="before">Body text.</p>{warn}</main>', 1)
        with serve_pages({'conclusion.html': page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            page = browser.new_page(viewport=viewport, has_touch=touch, is_mobile=touch)
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/conclusion.html')
                            boxes = page.locator('.ui-conclusion')
                            expect(boxes).to_have_count(2)
                            expect(page.get_by_role('note', name='Caution')).to_have_count(1)
                            main = page.locator('#before').bounding_box()
                            for i in (0, 1):
                                box = boxes.nth(i).bounding_box()
                                self.assertAlmostEqual(box['width'], main['width'], delta=1)              # full width of the text column
                            gap = boxes.nth(1).bounding_box()['y'] - main['y'] - main['height']
                            self.assertGreaterEqual(gap, 23)                                              # set apart from the body text
                            style = boxes.nth(0).evaluate("b => { const s = getComputedStyle(b); return [s.borderLeftWidth, s.borderTopWidth,"
                                                          " getComputedStyle(b.querySelector('strong')).fontWeight,"
                                                          " b.lastElementChild.getBoundingClientRect().bottom - b.getBoundingClientRect().bottom,"
                                                          " b.firstElementChild.getBoundingClientRect().top - b.getBoundingClientRect().top,"
                                                          " parseFloat(getComputedStyle(b.firstElementChild).fontSize) / parseFloat(getComputedStyle(b.lastElementChild).fontSize)] }")
                            self.assertEqual(style[:2], ['6px', '1px'])
                            page.evaluate("document.documentElement.dir = 'rtl'")                      # the bar is on the starting edge
                            self.assertEqual(boxes.nth(0).evaluate("b => [getComputedStyle(b).borderRightWidth, getComputedStyle(b).borderLeftWidth]"), ['6px', '1px'])
                            page.evaluate("document.documentElement.dir = 'ltr'")
                            self.assertGreaterEqual(int(style[2]), 700)
                            self.assertLess(abs(style[3] + 1 + 12), 1)                                    # no stray margin under the body ...
                            self.assertLess(abs(style[4] - 1 - 12), 1)                                    # ... or over the title
                            self.assertAlmostEqual(style[5], 1.05, places=2)                              # the title a little larger
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                seen = []
                                for i in (0, 1):
                                    fg, title, bg, bar, accent, page_bg = boxes.nth(i).evaluate(
                                        f"b => {{ const rgb = {RGB}, s = getComputedStyle(b), d = getComputedStyle(document.body);"
                                        " return [rgb(s.color), rgb(getComputedStyle(b.querySelector('strong')).color), rgb(s.backgroundColor),"
                                        " rgb(s.borderLeftColor), rgb(d.getPropertyValue(b.dataset.uiTone ? '--ui-danger' : '--ui-accent')),"
                                        " rgb(d.backgroundColor)] }")
                                    self.assertGreaterEqual(contrast_ratio(fg, bg), 4.5, (theme, i, fg, bg))
                                    self.assertGreaterEqual(contrast_ratio(title, bg), 4.5, (theme, i, title, bg))
                                    self.assertEqual(bar, accent, (theme, i))                             # the bar is the theme's colour
                                    self.assertNotEqual(bg, page_bg, (theme, i))                         # with a wash behind the text
                                    seen.append(bar)
                                self.assertNotEqual(seen[0], seen[1], theme)                              # warn has its own colour
                            self.assertEqual(errors, [])
                            page.close()
                finally:
                    browser.close()


class NoticeBrowserTests(unittest.TestCase):
    """notice_html (#269 投稿3-19) in Chromium on a phone (390x844, touch) and a PC (1440x900, mouse and keys): the band stands still and
    wraps, its link is at least 44px and is reached by a tap, a click or Tab and Enter, it is readable in every theme, and a pinned band
    stays at the bottom of the window while the page scrolls."""

    def test_the_band_stands_still_wraps_and_its_link_works_by_tap_click_and_keys(self):
        from pswlib.components import component_document
        from pswlib.theme import CANDIDATE_THEMES, THEMES
        text = 'Scheduled maintenance tonight from 22:00 to 23:00; saving may fail during that hour, so please save your work first.'
        page_html = component_document('notice', text, href='#news', link_label='Read more', id='n1', document_title='Notice')
        pinned = controlslib.notice_html('Pinned_band_with_an_unbroken_word_' * 3, label='Warning', tone='warn', pinned=True, id='n2', href='#end', link_label='›')
        filler = '<p>Filler.</p>' * 80
        page_html = page_html.replace('</main>', f'{filler}<h2 id="news">News</h2>{filler}{pinned}<p id="end">End.</p></main>', 1)
        with serve_pages({'notice.html': page_html}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                        with self.subTest(viewport=viewport):
                            page = browser.new_page(viewport=viewport, has_touch=touch, is_mobile=touch)
                            errors = []
                            page.on('pageerror', lambda error: errors.append(str(error)))
                            page.goto(origin + '/notice.html')
                            band = page.get_by_role('region', name='Notice')
                            link = band.get_by_role('link', name='Read more')
                            text_box = band.locator('.ui-notice-text').bounding_box()
                            line = band.locator('.ui-notice-text').evaluate('t => parseFloat(getComputedStyle(t).lineHeight)')
                            if touch:
                                self.assertGreater(text_box['height'], line * 1.5)                      # it wraps instead of scrolling
                            else:
                                self.assertLess(text_box['height'], line * 2.5)                         # at most two lines on a PC
                                label, lbox = band.locator('.ui-notice-label').bounding_box(), link.bounding_box()
                                self.assertLess(abs(label['y'] + label['height'] / 2 - lbox['y'] - lbox['height'] / 2), 2)   # label, text, link in a row
                            geometry = band.evaluate("""b => { const r = e => e.getBoundingClientRect(), a = b.querySelector('a'), t = document.createRange();
                                t.selectNodeContents(a); const word = t.getBoundingClientRect();
                                return {band: r(b), label: r(b.firstElementChild), text: r(b.children[1]), link: r(a), word} }""")
                            g = geometry
                            self.assertGreaterEqual(g['label']['left'] - g['band']['left'], 16)       # padding inside the band
                            self.assertLess(g['label']['height'], 30)                                   # the label is not stretched
                            self.assertLess(abs(g['word']['left'] - g['link']['left'] - 8), 1)          # the link has room around its word ...
                            self.assertLess(abs((g['word']['top'] + g['word']['bottom']) / 2 - (g['link']['top'] + g['link']['bottom']) / 2), 1)   # ... centred
                            if touch:
                                self.assertGreaterEqual(g['link']['top'], g['text']['bottom'] - 1)     # the link wraps onto its own line
                            else:
                                self.assertGreaterEqual(g['text']['left'] - g['label']['right'], 12)   # a gap between label and text
                            for target in (link, page.get_by_role('link', name='›')):
                                box = target.bounding_box()
                                self.assertGreaterEqual(box['height'], 44)
                                self.assertGreaterEqual(box['width'], 44)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), viewport['width'])
                            still = page.evaluate("[...document.querySelectorAll('.ui-notice, .ui-notice *')].map(e => { const s = getComputedStyle(e);"
                                                  " return [s.animationName, s.transform, s.whiteSpace, s.overflowX] })")
                            self.assertEqual({tuple(s) for s in still}, {('none', 'none', 'normal', 'visible')})   # nothing moves or scrolls
                            self.assertEqual(page.evaluate('document.getAnimations().length'), 0)
                            for theme in (*THEMES, *CANDIDATE_THEMES):
                                page.evaluate('t => document.body.dataset.uiTheme = t', theme)
                                bars = []
                                for name in ('Notice', 'Warning'):
                                    fg, label, linkc, bg, bar, page_bg = page.get_by_role('region', name=name).evaluate(
                                        f"b => {{ const rgb = {RGB}, s = getComputedStyle(b), a = b.querySelector('a') || b;"
                                        " return [rgb(s.color), rgb(getComputedStyle(b.firstElementChild).color), rgb(getComputedStyle(a).color),"
                                        " rgb(s.backgroundColor), rgb(s.borderTopColor), rgb(getComputedStyle(document.body).backgroundColor)] }")
                                    for colour in (fg, label, linkc):
                                        self.assertGreaterEqual(contrast_ratio(colour, bg), 4.5, (theme, name, colour, bg))
                                    self.assertNotEqual(bg, page_bg, (theme, name))
                                    bars.append(bar)
                                self.assertNotEqual(bars[0], bars[1], theme)                             # warn has its own colour
                            pin = page.get_by_role('region', name='Warning')
                            page.evaluate('window.scrollTo(0, 0)')
                            pbox = pin.bounding_box()
                            self.assertLess(abs(pbox['y'] + pbox['height'] - viewport['height']), 1)   # pinned to the bottom at the top ...
                            page.evaluate('window.scrollTo(0, document.body.scrollHeight / 3)')
                            pbox = pin.bounding_box()
                            self.assertLess(abs(pbox['y'] + pbox['height'] - viewport['height']), 1)   # ... and while scrolling
                            first = band.bounding_box()
                            page.evaluate('window.scrollTo(0, 0)')
                            self.assertGreater(band.bounding_box()['y'], first['y'])                   # the plain band scrolls away with the page
                            if touch:
                                link.tap()
                            else:
                                link.click()
                            page.wait_for_function("location.hash === '#news'")
                            page.goto(origin + '/notice.html')
                            if not touch:
                                for _ in range(10):                                                     # keyboard: Tab to the link, Enter
                                    page.keyboard.press('Tab')
                                    if page.evaluate("document.activeElement.classList.contains('ui-notice-link')"):
                                        break
                                outline = page.evaluate("[getComputedStyle(document.activeElement).outlineStyle, getComputedStyle(document.activeElement).outlineWidth]")
                                self.assertEqual(outline, ['solid', '3px'])
                                page.keyboard.press('Enter')
                                page.wait_for_function("location.hash === '#news'")
                            self.assertEqual(errors, [])
                            page.close()
                finally:
                    browser.close()


class CoordinatesBrowserTests(unittest.TestCase):
    """The coordinate tool in Chromium: every rule equals Python's (and so the Dart tests'), and the page works."""

    def serve_page(self):
        from pswlib.components import component_document
        return serve_pages({'coord.html': component_document("coordinates")})

    def test_straight_reference_with_optional_landmarks_without_location(self):
        places = [{"id": "a", "label": "Start A", "lat": 0, "lon": 0},
                  {"id": "b", "label": "Destination B", "lat": 0, "lon": 1},
                  {"id": "c", "label": "Public station C", "lat": .001, "lon": .5},
                  {"id": "d", "label": "Outside D", "lat": .02, "lon": .5}]
        spec = {"id": "route", "point": {"lat":0,"lon":0,"label":"Start A"}, "end":{"lat":0,"lon":1,"label":"Destination B"},
                "radius":350, "places":places,"landmarks":["c", "d"]}
        def document(data):
            return pagelib.render_document(trusted_html=coordlib.coordinate_route_html(data),
                                      scripts=("./js/coordinate-route.js",),
                                      css=sourceslib.bundled_css()+coordlib.coordinate_route_css())
        modules = {f"js/{name}": sourceslib.js_source(name) for name in ("coordinates.js", "coordinate-route.js")}
        with serve_pages({"route.html": document(spec), "empty.html": document({**spec, "landmarks":[]}), **modules}) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width, theme in ((320, "modern"), (1280, "github-like")):
                    with self.subTest(width=width, theme=theme):
                        page = browser.new_page(viewport={"width":width,"height":800})
                        errors, outside = [], []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.on("request", lambda request: outside.append(request.url) if not request.url.startswith(origin) else None)
                        page.add_init_script("""window.locationCalls=0;for(const name of ["getCurrentPosition","watchPosition"])
                           navigator.geolocation[name]=()=>{window.locationCalls++;throw Error("location requested")};""")
                        page.goto(origin+"/route.html")
                        page.evaluate("theme=>document.body.dataset.uiTheme=theme",theme)
                        result=page.locator("[data-route-result]")
                        expect(result).to_be_visible()
                        expect(page.locator("[data-route-summary]")).to_contain_text("111.20 km / E 90.0°")
                        expect(page.locator("[data-route-summary]")).to_contain_text("W 270.0°")
                        expect(page.locator("[data-route-landmarks] li")).to_have_count(1)
                        expect(page.locator("[data-route-landmarks] li")).to_contain_text("Public station C")
                        expect(page.locator("[data-route-marker]")).to_have_count(3)
                        page.locator("[data-route-pick]").select_option("c")
                        expect(page.locator("[data-route-observation]")).to_contain_text("111.2 m / Left")
                        expect(page.locator("[data-observation-line]")).to_have_count(1)
                        expect(page.locator("[data-route-marker]")).to_have_count(3)  # selected landmark not a duplicate circle
                        page.locator("[data-route-swap]").click()
                        expect(page.locator("[data-route-summary]")).to_contain_text("111.20 km / W 270.0°")
                        page.locator("[data-route-pick]").select_option("c")
                        expect(page.locator("[data-route-observation]")).to_contain_text("111.2 m / Right")
                        page.locator("[data-route-start]").fill("91,139")
                        page.locator("[data-route-show]").click()
                        expect(result).to_be_hidden()
                        expect(page.locator("[data-route-marker]")).to_have_count(0)
                        page.locator("[data-route-start]").fill("0,179")
                        page.locator("[data-route-end]").fill("0,-179")
                        page.locator("[data-route-show]").click()
                        expect(page.locator("[data-route-summary]")).to_contain_text("222.39 km / E 90.0°")
                        expect(page.locator("[data-route-landmark-status]")).to_contain_text("No catalogue landmarks")
                        expect(page.locator("[data-route-marker]")).to_have_count(2)
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                        self.assertEqual(page.evaluate("window.locationCalls"),0)
                        self.assertEqual(outside,[])
                        self.assertEqual(errors,[])
                        page.goto(origin+"/empty.html")
                        expect(page.locator("[data-route-landmark-status]")).to_contain_text("No landmark catalogue supplied")
                        expect(page.locator("[data-route-marker]")).to_have_count(2)
                        page.close()
            finally:
                browser.close()

    def test_reference_dense_labels_keep_exact_marker_positions(self):
        places = [{"id": key, "label": key, "lat": lat, "lon": lon}
                  for key, lat, lon in (("a", 0, 0), ("b", 0, 1), ("x", .0001, .5),
                                        ("y", .0002, .5001), ("z", .0003, .5002))]
        spec = {"id": "route", "point": {"lat": 0, "lon": 0, "label": "a"},
                "end": {"lat": 0, "lon": 1, "label": "b"}, "radius": 350,
                "places": places, "landmarks": ["x", "y", "z"]}
        doc = pagelib.render_document(trusted_html=coordlib.coordinate_route_html(spec),
                                      scripts=("./js/coordinate-route.js",),
                                      css=sourceslib.bundled_css()+coordlib.coordinate_route_css())
        modules = {f"js/{name}": sourceslib.js_source(name) for name in ("coordinates.js", "coordinate-route.js")}
        with serve_pages({"route.html": doc, **modules}) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    for theme in ("modern", "github-like"):
                        page = browser.new_page(viewport={"width":width,"height":800})
                        page.goto(origin+"/route.html")
                        page.evaluate("theme=>document.body.dataset.uiTheme=theme",theme)
                        expect(page.locator("[data-route-label]")).to_have_count(5)
                        before = page.locator("[data-route-marker]").evaluate_all("""es=>es.map(e=>[e.dataset.routeMarker,Number(e.getAttribute("cx")),Number(e.getAttribute("cy"))])""")
                        self.assertEqual([row[0] for row in before], ["A", "B", "1", "2", "3"])
                        self.assertAlmostEqual(before[0][1],40)
                        self.assertAlmostEqual(before[1][1],320)
                        self.assertTrue(all(179 < row[1] < 181 for row in before[2:]))
                        expect(page.locator("[data-route-label-guide]").first).to_be_visible()
                        self.assertTrue(page.locator("[data-route-label]").evaluate_all("""es=>{
                         const boxes=es.map(e=>e.getBBox()),overlap=(a,b)=>a.x<b.x+b.width&&a.x+a.width>b.x&&a.y<b.y+b.height&&a.y+a.height>b.y;
                         return es.every(e=>getComputedStyle(e).visibility!=="hidden")&&boxes.every((b,i)=>b.x>=0&&b.y>=0&&b.x+b.width<=360&&b.y+b.height<=280&&boxes.slice(i+1).every(c=>!overlap(b,c))) }"""))
                        page.locator("[data-route-pick]").select_option("y")
                        after = page.locator("[data-route-marker]").evaluate_all("""es=>es.map(e=>[Number(e.getAttribute("cx")),Number(e.getAttribute("cy"))])""")
                        self.assertEqual(after, [row[1:] for row in before])
                        expect(page.locator('[data-route-label="2/C"]')).to_have_text("2/C")
                        page.locator("[data-route-observer]").locator("xpath=ancestor::details").evaluate("e=>e.open=true")
                        page.locator("[data-route-observer]").fill("b")
                        page.locator("[data-route-observe]").click()
                        expect(page.locator('[data-route-label="B/C"]')).to_be_visible()
                        self.assertTrue(page.locator('[data-route-label="B/C"]').evaluate("e=>{const b=e.getBBox();return b.x>=0&&b.x+b.width<=360}"))
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                        page.close()
            finally:
                browser.close()

    def test_initial_place_matches_before_and_after_binding(self):
        def place(id, lat, lon):
            return {"id": id, "label": id + " <&>", "lat": lat, "lon": lon}

        cases = [
            ("matched", 35.6813401, 139.7665001,
             [place("first", 35.68134, 139.7665), place("duplicate", 35.6813402, 139.7665002),
              place("other", 35.7, 139.7)], "first"),
            ("unmatched", 35.681341, 139.7665, [place("other", 35.68134, 139.7665)], ""),
            ("zero", -0.0000001, 0, [place("tiny", -0.0000001, 0), place("zero", 0, 0)], "zero"),
            ("empty", 0, 0, [], None),
        ]
        pages = {}
        for theme in ("modern", "github-like"):
            for lang in ("ja", "en"):
                words = {"place": "地点", "free": "自由入力"} if lang == "ja" else {"place": "Place", "free": "Free input"}
                parts = componentslib.component_parts("coordinates")
                body = "".join(coordlib.coordinates_html({"id": id, "words": words, "point": {"lat": lat, "lon": lon},
                                                    "places": places}) for id, lat, lon, places, _ in cases)
                pages[f"{theme}-{lang}.html"] = pagelib.render_document(theme=theme, css=sourceslib.bundled_css() + parts["css"],
                    trusted_html='<main class="ui-page">' + body + '</main>' + sharedlib.module_script(parts["js"]))
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    for name in pages:
                        with self.subTest(width=width, page=name):
                            for enabled in (False, True):
                                page = browser.new_page(viewport={"width": width, "height": 800}, java_script_enabled=enabled,
                                                        locale="ja-JP" if name.endswith("-ja.html") else "en-US")
                                errors = []
                                page.on("pageerror", lambda error: errors.append(str(error)))
                                page.goto(origin + "/" + name)
                                if enabled:
                                    expect(page.locator("[data-ui-coord][data-js]")).to_have_count(len(cases))
                                for id, _, _, _, expected in cases:
                                    select = page.locator(f"#{id} [data-place]")
                                    if expected is None:
                                        expect(select).to_have_count(0)
                                    else:
                                        expect(select).to_have_value(expected)
                                if enabled:
                                    box = page.locator("#matched")
                                    box.locator("[data-place]").select_option("other")
                                    expect(box.locator("[data-lat]")).to_have_value("35.700000")
                                    box.locator("[data-place]").select_option("first")
                                    expect(box.locator("[data-place]")).to_have_value("first")
                                    expect(box.locator("[data-lat]")).to_have_value("35.681340")
                                    self.assertEqual(errors, [])
                                page.close()
            finally:
                browser.close()

    def test_places_pins_and_share_from_a_spec_in_another_language(self):
        """📍 coordinates_html(spec): a place picked from the list fills the point, 📌 pins stay in this browser (and come back after a reload),
        the link to a point opens it with its name and radius, the places inside the radius are listed, and the words are the spec's own.
        ``PSWB_GIFS`` keeps component-coordinates.gif (btklib.gif_recorder.gif_targets_from)."""
        spec = {'id': 'map', 'point': {'lat': 35.68134, 'lon': 139.7665, 'label': '東京駅'}, 'pins': 'pswb-test-pins/1', 'share': True,
                'places': [{'id': 'tokyo-station', 'label': '東京駅', 'lat': 35.68134, 'lon': 139.7665, 'href': '#cities-spot-station'},
                           {'id': 'tokyo-tower', 'label': '東京タワー', 'lat': 35.658581, 'lon': 139.745433}],
                'words': {'title': '📍 地図URL・座標ピン留め', 'lead': '緯度・経度から Apple Maps と Google Maps の URL を作成。', 'place': '地点をえらぶ', 'free': '自由入力',
                          'name': '地点名（任意）', 'pin': '📌 ピン留め', 'repin': '📌 ピンを更新', 'unpin': '解除', 'pinned': 'ピン留めしました。', 'no_pins': 'ピンはまだありません。',
                          'saved': 'このブラウザに保存しました。', 'r0': '地点のみ', 'point_only': '地点のみ', 'radius': '半径: {n} m', 'within': '{n}件（中心からの直線距離）',
                          'copied': 'コピーしました。', 'valid': '有効です。', 'bad_point': '緯度は−90〜90、経度は−180〜180の数値を入力してください。', 'link': '地点リンク',
                          'bad_radius': '半径は0より大きい数です。', 'bad_zoom': 'ズームは0〜22です。'}}
        with serve_pages({'map.html': componentslib.component_document("coordinates", spec)}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    context = browser.new_context(viewport={'width': 560, 'height': 480}, permissions=['clipboard-read', 'clipboard-write'])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/map.html')
                    box = page.locator('#map[data-ui-coord][data-js]')
                    self.assertEqual(page.evaluate('pswbCoordinates.bindCoordinates().length'), 0)              # bound once: a second call finds nothing new
                    cam = gif_recorder.GifCamera(page)
                    self.assertEqual(box.locator('h2').inner_text(), '📍 地図URL・座標ピン留め')
                    self.assertEqual(box.locator('[data-status]').inner_text(), '有効です。')
                    self.assertIn('東京駅', box.locator('[data-point-preview]').inner_text())
                    self.assertIn('35.681340', box.locator('[data-point-preview]').inner_text())
                    self.assertEqual(box.locator('[data-place]').input_value(), 'tokyo-station')                 # the starting point is a place of the list
                    self.assertIn('35.681340', box.locator('[data-open="google"]').get_attribute('href'))
                    link = origin + '/map.html?lat=35.681340&lon=139.766500&name=%E6%9D%B1%E4%BA%AC%E9%A7%85&radius_m=100'
                    self.assertEqual(box.locator('[data-open="place"]').get_attribute('href'), link + '#cities-spot-station')   # a place of this page keeps the point
                    self.assertIsNone(box.locator('[data-open="place"]').get_attribute('target'))                # … and opens here, not in a new tab
                    self.assertEqual(box.locator('[data-open="google"]').get_attribute('target'), '_blank')
                    self.assertEqual(box.locator('[data-nearby-count]').inner_text(), '1件（中心からの直線距離）')
                    self.assertIn('地点リンク: ' + link, box.locator('[data-share-text]').input_value())
                    self.assertEqual(box.locator('[data-pins-list] li').all_inner_texts(), ['ピンはまだありません。'])
                    cam.hold(900)
                    box.locator('[data-pin]').click()                                                            # 📌 kept, with its name and radius
                    self.assertEqual(box.locator('[data-note]').inner_text(), 'ピン留めしました。')
                    self.assertEqual(box.locator('[data-pin]').inner_text(), '📌 ピンを更新')
                    self.assertEqual(box.locator('[data-pin-storage]').inner_text(), 'このブラウザに保存しました。')
                    box.locator('[data-pins-list]').scroll_into_view_if_needed()
                    cam.hold(900)
                    box.locator('[data-place]').select_option('tokyo-tower')                                     # another place: the fields follow
                    self.assertEqual([box.locator(f'[data-{k}]').input_value() for k in ('lat', 'lon', 'name')], ['35.658581', '139.745433', '東京タワー'])
                    self.assertTrue(box.locator('[data-open="place"]').is_hidden())                              # this one has no page of its own
                    box.locator('input[type="radio"][value="0"]').check()                                        # the point only: no area, no list
                    self.assertTrue(box.locator('[data-nearby]').is_hidden())
                    self.assertNotIn('半径', box.locator('[data-share-text]').input_value())
                    box.locator('[data-pin]').click()
                    self.assertEqual([text.split('\n')[0] for text in box.locator('[data-pins-list] li').all_inner_texts()], ['東京駅', '東京タワー'])
                    self.assertEqual(box.locator('[data-pins-list] li span').all_inner_texts(), ['半径: 100 m', '地点のみ'])
                    box.locator('input[type="radio"][value="custom"]').check()
                    box.locator('[data-radius]').fill('3500')                                                    # both places are inside 3.5 km of the tower
                    box.locator('[data-zoom]').fill('23')                                                        # what a field refuses is said in the spec's words
                    self.assertIn('ズームは0〜22です。', box.locator('[data-out]').text_content())
                    box.locator('[data-radius]').fill('0')
                    self.assertIn('半径は0より大きい数です。', box.locator('[data-out]').text_content())
                    box.locator('[data-zoom]').fill('16')
                    box.locator('[data-radius]').fill('3500')
                    self.assertEqual(box.locator('[data-nearby-count]').inner_text(), '2件（中心からの直線距離）')
                    near = box.locator('[data-nearby-list] li')
                    self.assertEqual(near.nth(0).inner_text(), '東京タワー (0 m)')
                    self.assertRegex(near.nth(1).inner_text(), r'^東京駅 \(3[01]\d\d m\)$')
                    self.assertEqual(near.nth(1).locator('a').count(), 1)
                    self.assertEqual(near.nth(0).locator('a').count(), 0)
                    box.locator('[data-copy="link"]').click()
                    box.locator('[data-note]', has_text='コピーしました。').wait_for()                            # the clipboard answers a moment later
                    copied = page.evaluate('navigator.clipboard.readText()')
                    self.assertEqual(copied, origin + '/map.html?lat=35.658581&lon=139.745433&name=%E6%9D%B1%E4%BA%AC%E3%82%BF%E3%83%AF%E3%83%BC&radius_m=3500')
                    page.evaluate("""() => { Object.defineProperty(navigator, 'clipboard', {value: {writeText: async () => { throw Error('denied'); }}});
                        document.execCommand = command => { window.oldWay = document.activeElement.value; return command === 'copy'; }; }""")
                    box.locator('[data-copy="apple"]').click()                                                   # no clipboard: the old way, a selected field
                    box.locator('[data-note]', has_text='コピーしました。').wait_for()
                    self.assertEqual(page.evaluate('window.oldWay'), box.locator('[data-open="apple"]').get_attribute('href'))
                    page.evaluate("() => { document.execCommand = () => false; }")
                    box.locator('[data-copy="google"]').click()                                                  # neither: the text is left selected
                    box.locator('[data-note]', has_text='Could not copy').wait_for()
                    self.assertEqual(box.locator('[data-share-text]').input_value(), box.locator('[data-open="google"]').get_attribute('href'))
                    self.assertTrue(box.locator('[data-share-text]').evaluate('field => document.activeElement === field && field.selectionEnd - field.selectionStart === field.value.length'))
                    page.reload()                                                                                # the pins are this browser's
                    self.assertEqual(box.locator('[data-pins-list] li').count(), 2)
                    box.locator('[data-pins-list] li button').nth(2).click()                                     # open the tower's pin: point only
                    self.assertEqual(box.locator('[data-lat]').input_value(), '35.658581')
                    self.assertTrue(box.locator('input[type="radio"][value="0"]').is_checked())
                    box.locator('[data-pins-list] li').nth(1).get_by_role('button', name='解除: 東京タワー').click()
                    self.assertEqual(box.locator('[data-pins-list] li').count(), 1)
                    self.assertEqual(len(page.evaluate("JSON.parse(localStorage.getItem('pswb-test-pins/1'))")), 1)
                    box.locator('[data-pins-list]').scroll_into_view_if_needed()
                    cam.hold(900)
                    page.goto(copied)                                                                            # the copied link opens the same point
                    self.assertEqual([box.locator(f'[data-{k}]').input_value() for k in ('lat', 'lon', 'name', 'radius')], ['35.658581', '139.745433', '東京タワー', '3500'])
                    self.assertTrue(box.locator('input[type="radio"][value="custom"]').is_checked())
                    cam.hold(900)
                    box.locator('[data-lat]').fill('91')
                    self.assertEqual(box.locator('[data-status]').inner_text(), '緯度は−90〜90、経度は−180〜180の数値を入力してください。')
                    for name in ('pin', 'share'):
                        self.assertTrue(box.locator(f'[data-{name}]').is_disabled())
                    page.evaluate("localStorage.setItem('pswb-test-pins/1', '{not json')")
                    page.goto(origin + '/map.html')
                    self.assertEqual(box.locator('[data-pin-storage]').inner_text(), 'The saved pins could not be read.')   # a word the spec did not give: English
                    for width in (320, 390, 1280):
                        page.set_viewport_size({'width': width, 'height': 640})
                        fields = box.locator('.ui-coord-fields').nth(1)
                        self.assertEqual(fields.locator('[data-lat]').bounding_box()['y'], fields.locator('[data-lon]').bounding_box()['y'])
                        result = box.locator('.ui-coord-result').bounding_box()
                        inputs = box.locator('.ui-coord-workspace > div').first.bounding_box()
                        if width == 1280:
                            self.assertGreaterEqual(result['x'], inputs['x'] + inputs['width'])
                        else:
                            self.assertGreaterEqual(result['y'], inputs['y'] + inputs['height'])
                        self.assertEqual(page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth'), 0, width)
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertEqual(gif[:6], b'GIF89a')
                    if os.environ.get('PSWB_GIFS'):
                        gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['component-coordinates'])['component-coordinates'].write_bytes(gif)
                finally:
                    browser.close()

    def test_every_rule_in_the_page_equals_pythons(self):
        import random
        import pysaiyanweboo as w
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_pages import AREA_CASES, coordinate_fuzz_urls
        with self.serve_page() as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/coord.html')
                    def agree(name, py, calls, close=False):
                        got = page.evaluate(f"""calls => calls.map(a => {{ try {{ return {{ok: pswbCoordinates.{name}(...a)}} }} catch (e) {{ return {{error: true}} }} }})""", calls)
                        for call, result in zip(calls, got):
                            try:
                                expected = {'ok': py(*call)}
                            except ValueError:
                                expected = {'error': True}
                            if isinstance(expected.get('ok'), tuple):
                                expected = {'ok': list(expected['ok'])}
                            if isinstance(expected.get('ok'), dict) and close:                                  # floats: the same up to the last digit or two
                                self.assertEqual(result.keys(), expected.keys())
                                for key, value in expected['ok'].items():
                                    other = result['ok'][key]
                                    if isinstance(value, float):
                                        self.assertAlmostEqual(other, value, delta=1e-9 * max(1, abs(value)), msg=(name, call, key))
                                    else:
                                        self.assertEqual(other, value, (name, call, key))
                            else:
                                self.assertEqual(result, expected, (name, call))
                        return got
                    rng = random.Random(9)
                    numbers = ['35.681236', '-0', '0', '90', '-90', '90.0000001', '180', '-180.5', '.5', '5.', '+1e1', '1e999', '-1e-5', '٣', '0x10', '1_0', ' 12 ', '３５．５', '－１３９', 'NaN', 'Infinity', '-Infinity',
                               '', 'north', '1e', 'e1', '--1', '1.2.3', '12\u00a0', '\ufeff7', '1,5']
                    agree('parseCoordinate', coordlib.parse_coordinate, [[a, b] for a in numbers for b in numbers])
                    texts = coordinate_fuzz_urls() + ['https://www.google.com/maps/place/Tokyo+Station/@35.680000,139.760000,17z/data=!3d35.681236!4d139.767125', 'https://x/?q=91,0&ll=1,2', '', '  ',
                                                      'https://maps.apple.com/?q=Tokyo', 'https://x/?ll=1,2%', 'https://x/?ll=%25252C1', 'https://x/?q=1%2C2%2C3', '@1,2', '@1,2z', '@1,2\n']
                    agree('tryParseMapsUrl', coordlib.try_parse_maps_url, [[t] for t in texts])
                    values = [0, -0.0, 1e-12, 0.5, 35.681236, -33.8688, 89.99999999, 90, -90, 179.999999999996, -179.5, 180, 59.99999, 0.99999999, 12.345678] + [rng.uniform(-180, 180) for _ in range(400)]
                    agree('toDms', lambda v, lat: coordlib.to_dms(v, is_latitude=lat), [[v, lat] for v in values for lat in (True, False)])
                    seconds_edge = [d + m / 60 + sec / 3600 for d in (0, 35, 179) for m in (0, 59) for sec in (0, 59.99, 59.994999, 59.995, 59.9951, 59.999999)]
                    agree('toDms', lambda v, lat: coordlib.to_dms(v, is_latitude=lat), [[v, True] for v in seconds_edge])
                    agree('fixed', coordlib.fixed, [[v, n] for v in [0.0078125, 2.5, 0.125, -0.125, 1.005, -1e-9, 0.5, 35.681236] + [rng.uniform(-200, 200) for _ in range(200)] + [k / 128 for k in range(-40, 40)] for n in (0, 2, 6)])
                    points = [(rng.uniform(-90, 90), rng.uniform(-180, 180), rng.choice([1, 25, 100, 350, 1000, 3000, 12.5, 100000, 5e6, rng.uniform(1, 2e6)])) for _ in range(500)]
                    points += [(la, lo, r) for la in (0, 89.9999, -89.9999, 90, -90, 80, 85, 35.681236) for lo in (0, 179.999, -179.999, 180, -180, 20) for r in (1, 100, 1000, 1e6)]
                    points += [(case['latitude'], case['longitude'], case['radius_m']) for case in AREA_CASES]
                    agree('toleranceArea', coordlib.tolerance_area, [list(p) for p in points], close=True)
                    texts_got = page.evaluate('points => points.map(p => pswbCoordinates.areaTexts(pswbCoordinates.toleranceArea(...p)))', [list(p) for p in points])
                    for point, got in zip(points, texts_got):
                        self.assertEqual(got, coordlib.area_texts(coordlib.tolerance_area(*point)), point)                 # every copyable text, byte for byte
                    zooms = [(r, lat) for r in (1, 3, 10, 25, 100, 350, 1000, 3000, 1e5, 1e7, 0, -5, float('nan')) for lat in (0, 35.681236, 60, 80, 85, 89.9999, 90, -45)] + [(rng.uniform(1, 3e5), rng.uniform(-90, 90)) for _ in range(500)]
                    agree('zoomForRadius', coordlib.zoom_for_radius, [list(z) for z in zooms])
                    steps = [(40075016.686 / (4 * 2 ** k), 0) for k in range(0, 22)]                          # radii at exact powers of two
                    agree('zoomForRadius', coordlib.zoom_for_radius, [list(z) for z in steps])
                    tiles = [(rng.uniform(-90, 90), rng.uniform(-180, 180), rng.randint(0, 22)) for _ in range(800)] + [(la, lo, z) for la in (-90, -85.05112878, 0, 85.06, 90) for lo in (-180, 0, 180) for z in (0, 1, 22, 23, -1)]
                    agree('xyzTile', coordlib.xyz_tile, [list(t) for t in tiles])
                    agree('mapsUrls', coordlib.maps_urls, [[la, lo] for la, lo in [(p[0], p[1]) for p in points[:200]]])
                    self.assertEqual(errors, [])
                finally:
                    browser.close()

    def test_the_page_checks_formats_and_reads_urls(self):
        import pysaiyanweboo as w
        with self.serve_page() as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 800, 'height': 1200})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/coord.html')
                    out = lambda: {dt.text_content(): dd.text_content() for dt, dd in zip(page.locator('[data-out] dt').all(), page.locator('[data-out] dd').all())}
                    self.assertEqual(page.locator('[data-status]').text_content(), 'Valid.')
                    first = out()
                    self.assertEqual(first['Decimal degrees'], '35.681236, 139.767125')
                    self.assertEqual(first['Degrees, minutes, seconds'], '35° 40′ 52.45″ N, 139° 46′ 01.65″ E')
                    self.assertEqual(first['XYZ tile'], '16/58211/25806')
                    self.assertEqual(first['Google Maps area link'], 'https://www.google.com/maps/@35.681236,139.767125,16z')
                    self.assertEqual(first['Tolerance: JSON'], coordlib.area_texts(coordlib.tolerance_area(*coordlib.parse_coordinate('35.681236', '139.767125'), 100))['json'])
                    # A bad value says so and shows no results; fixing it brings them back.
                    page.locator('[data-lat]').fill('95')
                    self.assertEqual(page.locator('[data-status]').text_content(), 'Latitude must be between -90 and 90.')
                    self.assertEqual(out(), {})
                    page.locator('[data-lat]').fill('３５．５')                                                  # full-width digits are read
                    page.locator('[data-lon]').fill('170')
                    self.assertEqual(page.locator('[data-status]').text_content(), 'Valid.')
                    # Presets and a custom radius change the area; a date-line box says so and offers no Apple span.
                    page.locator('input[name="coord-preset"][value="1000"]').check()
                    self.assertIn('radius_m: 1000', out()['Tolerance: centre and radius'])
                    self.assertIn('wraps_antimeridian: false', out()['Tolerance: bounds'])
                    page.locator('[data-lat]').fill('0')
                    page.locator('[data-lon]').fill('179.999')
                    self.assertIn('wraps_antimeridian: true', out()['Tolerance: bounds'])
                    self.assertNotIn('spn=', out()['Apple Maps area link'])
                    page.locator('input[name="coord-preset"][value="custom"]').check()
                    page.locator('[data-radius]').fill('12.5')
                    self.assertIn('radius_m: 12.50', out()['Tolerance: centre and radius'])
                    page.locator('[data-radius]').fill('0')
                    self.assertEqual(out()['Tolerance'], 'Tolerance radius must be greater than zero.')
                    page.locator('[data-zoom]').fill('23')
                    self.assertEqual(out()['XYZ tile'], 'XYZ tile zoom must be between 0 and 22.')
                    # Reading a Maps URL fills both fields and refreshes every result.
                    page.locator('[data-url]').fill('https://www.google.com/maps/place/Tokyo+Station/@35.680000,139.760000,17z/data=!3d35.681236!4d139.767125')
                    page.locator('[data-use-url]').click()
                    self.assertEqual((page.locator('[data-lat]').input_value(), page.locator('[data-lon]').input_value()), ('35.681236', '139.767125'))
                    page.locator('[data-url]').fill('https://maps.apple.com/?q=Tokyo')
                    page.locator('[data-use-url]').click()
                    self.assertEqual(page.locator('[data-status]').text_content(), 'Could not find latitude/longitude in that Maps URL.')
                    self.assertEqual((page.evaluate('localStorage.length + sessionStorage.length'), errors), (0, []))
                finally:
                    browser.close()


class BtkAdapterBrowserTests(unittest.TestCase):
    """Each adapter against its page, with BrowserTestKit's own checks: one element per selector, all visible inside the screen without clipping or overlap, and the click
    changes exactly what the adapter says. (The probe itself runs in the platform-matrix workflow, on every engine and profile.)"""

    def test_frame_relative_asset_survives_page_relocation(self):
        """A visible formula is not evidence that its CSS image loaded."""
        from types import SimpleNamespace
        from pswlib import render_market as market

        markdown = SimpleNamespace(
            toon_fence_renderer=lambda codec, **kw: kw["value_renderers"]["frame"],
            markdown_to_html=mock.Mock(),
        )
        render = market.fence_renderers(markdown=markdown, toon=object(), blocks=False)["toon"]
        fragment = render({"image": "assets/trim.svg", "slice": 8, "math": {"frac": ["x", 2]}})
        document = '<!doctype html><meta charset="utf-8">' + fragment
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><rect width="24" height="24" fill="navy"/></svg>'
        pages = {"index.html": document, "assets/trim.svg": svg,
                 "moved/index.html": document, "moved/assets/trim.svg": svg,
                 "missing/index.html": document}
        with serve_pages(pages) as origin, sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for prefix, status in (("", 200), ("moved/", 200), ("missing/", 404)):
                    with self.subTest(prefix=prefix, status=status):
                        page = browser.new_page(viewport={"width": 320, "height": 640})
                        try:
                            expected = origin + "/" + prefix + "assets/trim.svg"
                            with page.expect_response(lambda response: response.url == expected, timeout=10000) as asset:
                                self.assertTrue(page.goto(origin + "/" + prefix + "index.html").ok)
                            response = asset.value
                            self.assertEqual(response.status, status)
                            if status == 200:
                                self.assertEqual(response.body(), svg.encode("utf-8"))
                            frame = page.locator(".ui-frame")
                            expect(frame.locator("mfrac")).to_have_count(1)
                            self.assertIn(expected, frame.evaluate("(e) => getComputedStyle(e).borderImageSource"))
                        finally:
                            page.close()
            finally:
                browser.close()
        markdown.markdown_to_html.assert_not_called()

    def test_current_step_feedback_in_btk_gif(self):
        """Record actual input and highlight the resulting current step separately."""
        from btklib import evidence_gif, input_hud

        conditions, logic = _browser_propositions()
        record = self.enterContext(mock.patch.object(evidence_gif, 'record', wraps=evidence_gif.record))
        mounts = self.enterContext(mock.patch.object(input_hud, 'mount_observed_hud', wraps=input_hud.mount_observed_hud))
        sha = os.environ.get('PSWB_CHECKOUT_SHA')
        if sha is not None:
            self.assertRegex(sha, r'^[0-9a-f]{40}\Z')

        spec = btkadapterlib.BTK_ADAPTERS['pswb-current-item']
        click = spec['click']
        current = f'[{click["attribute"]}="{click["after"]}"]'
        mark = {'pad': 1, 'width': 2, 'color': '#28a745'}
        # Leave room below both lists for the HUD at the original phone widths.
        plan = [{'label': 'Next step', 'url': '/' + spec['page'], 'viewport': viewport,
                 'steps': [
                     {'frame': {**mark, 'selector': '#process-steps > li:first-child' + current}},
                     {'pointer': {'selector': click['target'], 'action': action}},
                     {'frame': {**mark, 'selector': click['observe'] + current}},
                 ]} for viewport, action in [('480x864', 'click'), ('320x864', 'tap')]]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / spec['page']).write_text(sitelib.current_item_document(), encoding='utf-8')
            receipt = record(ROOT / 'build/gradio-dom/current-step.gif', evidence_gif.check_plan(plan), plan=plan, sha=sha,
                             serve_dir=root, width=480, height=864, executable='bundled', show_input_hud=True)
            # The input HUD describes the key. The focused button and current item
            # independently establish that the browser acted on it.
            keyboard = [{**plan[0], 'viewport': '864x992', 'steps': [
                plan[0]['steps'][0], {'press': 'Tab'},
                {'frame': {**mark, 'selector': click['target'] + ':focus'}},
                {'press': 'Enter'}, plan[0]['steps'][-1],
            ]}]
            keys = record(ROOT / 'build/gradio-dom/current-step-keys.gif', evidence_gif.check_plan(keyboard), plan=keyboard, sha=sha,
                          serve_dir=root, width=864, height=992, executable='bundled', show_input_hud=True)
        self.assertEqual((receipt['commit'], keys['commit']), (sha, sha))
        self.assertEqual(keys['summary'], {'pass': 1, 'fail': 0}, keys['shots'])
        self.assertEqual(keys['frames'], 6)
        self.assertGreater(keys['bytes'], 0)
        self.assertEqual(receipt['summary'], {'pass': 2, 'fail': 0}, receipt['shots'])
        self.assertGreater(receipt['bytes'], 0)
        self.assertEqual(receipt['frames'], 8)
        # Only the two actual pointer actions may show a hit, never the annotations or keys.
        states = [call.args[1] for call in mounts.call_args_list]
        hits = [s for s in states if s['hit_test']['status'] == 'hit']
        for shot, hud, action, device in zip(receipt['shots'], hits, ('click', 'tap'), ('mouse', 'touch'), strict=True):
            self.assertEqual(hud['step']['action'], 'pointer')
            self.assertEqual(hud['touch']['active'], device == 'touch')
            self.assertEqual((hud['hit_test']['target'], hud['hit_test']['actual']), (click['target'], 'button'))
            pointer, = shot['pointer_actions']
            events = pointer['events']
            # A tap ends on touch release. Its subsequent compatibility click can report a mouse.
            order = ['pointerdown', 'pointerup', 'click'] if action == 'tap' else ['pointerdown', 'click']
            contact = events[1]
            self.assertEqual(contact['input'], device)
            if action == 'tap':
                self.assertIs(contact['same_target'], True)
                self.assertIs(type(contact['pointer_id']), int)
                self.assertEqual(contact['pointer_id'], events[0]['pointer_id'])
                point, = hud['touch']['points']
                self.assertEqual(point['id'], contact['pointer_id'])
            self.assertEqual({k: pointer['marker'][k] for k in ('x', 'y')}, contact['position'])
            facts = {'action': pointer['action'], 'status': pointer['status'], 'shot': shot['status'],
                     'events': [e['event'] for e in events], 'input': events[0].get('input'),
                     'cursor': contact.get('cursor'), 'marker': pointer['marker']['preset']}
            declared = {
                'action': {'col': 'action', 'op': '==', 'value': action},
                'status': {'col': 'status', 'op': '==', 'value': 'observed'},
                'shot': {'col': 'shot', 'op': '==', 'value': 'pass'},
                'events': {'col': 'events', 'op': 'sequence_equals', 'value': order},
                'input': {'col': 'input', 'op': '==', 'value': device},
                'cursor': {'col': 'cursor', 'op': '==', 'value': 'pointer'},
                'marker': {'col': 'marker', 'op': '==', 'value': 'finger'},
            }
            judge = logic.prepare_fact_evaluator(['AND', *declared])
            observed = conditions.compare_conditions(facts, declared)
            self.assertEqual(judge(observed)['verdict'], 'holds', observed)
            # Change one recorded fact at a time. A valid marker cannot establish
            # contact, a successful transition, or a missing CSS observation.
            for key, value in (('action', 'hover'), ('status', 'not_observed'), ('shot', 'fail'),
                               ('events', []), ('events', order[::-1]), ('events', order[:1] + order[2:]),
                               ('input', 'pen'), ('cursor', None), ('marker', 'arrow')):
                with self.subTest(action=action, key=key, value=value):
                    changed = conditions.compare_conditions({**facts, key: value}, declared)
                    self.assertEqual(changed, {**observed, key: None if value is None else False})
                    self.assertEqual(judge(changed)['verdict'], 'unknown' if value is None else 'violated')
        self.assertEqual(record.call_count, 2)  # one pointer plan and one keyboard plan

    def test_btk_loads_the_exported_adapter_set_and_rejects_broken_clicks_and_urls(self):
        from btklib.platform_adapter import load_adapter, load_adapters
        from scripts.ci_checks import platform_adapter_document

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "adapters.json"
            document = platform_adapter_document()
            target.write_text(json.dumps(document), encoding="utf-8")
            self.assertEqual(load_adapters(target), document["adapters"])
            door = document["adapters"]["pswb-door"]
            click = door["click"]
            for change in ({"url": "file:///x.html"}, {"click": {**click, "after": click["before"]}}):
                with self.subTest(change=change):
                    target.write_text(json.dumps({**door, **change}), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        load_adapter(target)

    def test_every_adapter_fits_its_page_and_its_click_does_what_it_says(self):
        import pysaiyanweboo
        from btklib.interaction import press, press_point
        from btklib.platform_adapter import click_check, layout
        pages = sitelib.example_pages()
        with serve_pages({btkadapterlib.BTK_ADAPTERS[i]['page']: pages['examples/' + btkadapterlib.BTK_ADAPTERS[i]['page']] for i in btkadapterlib.BTK_ADAPTERS}) as origin:
            with sync_playwright() as playwright:
                browser = browser_engine(playwright).launch()
                try:
                    for adapter_id in sorted(btkadapterlib.BTK_ADAPTERS):
                        for width, height in ((1280, 800), (412, 839), (390, 664), (320, 664)):
                            with self.subTest(adapter=adapter_id, viewport=(width, height)):
                                config = btkadapterlib.btk_adapter(adapter_id, btkadapterlib.btk_adapter_url(btkadapterlib.BTK_ADAPTERS[adapter_id], origin + '/'))
                                page = browser.new_page(viewport={'width': width, 'height': height})
                                errors = []
                                page.on('pageerror', lambda error: errors.append(str(error)))
                                try:
                                    page.goto(config['url'])
                                    page.wait_for_timeout(100)
                                    receipt = layout(page, config)
                                    self.assertTrue(receipt['ok'], receipt)
                                    self.assertEqual(receipt['failed'], [])
                                    self.assertEqual([box['selector'] for box in receipt['boxes']], config['elements'])
                                    click = config['click']
                                    if adapter_id == 'pswb-showcase' and width in (320, 1280):
                                        # Move a copy of the measured box, not the page or its state.
                                        # A permissive visibility ratio cannot authorize an off-screen centre.
                                        box = next(box for box in receipt['boxes'] if box['selector'] == click['target'])
                                        altered = {**box, 'x': width - box['width'] / 4}
                                        with self.assertRaisesRegex(ValueError, 'centre .* outside the viewport'):
                                            press_point(altered, page.viewport_size, ratio=0.2)
                                    read = lambda: page.locator(click['observe']).inner_text() if click['attribute'] == 'textContent' else page.locator(click['observe']).get_attribute(click['attribute'])
                                    self.assertEqual(read(), click['before'])
                                    if adapter_id == 'pswb-showcase' and width in (320, 1280):
                                        # Exercise the actual adapter, not only a copied rectangle.
                                        target = page.locator(click['target'])
                                        previous = target.evaluate("(e, dx) => { const old = e.getAttribute('style'); e.style.setProperty('transform', 'translateX(' + dx + 'px)', 'important'); return old; }",
                                                                   -(box['x'] + box['width'] / 2 + 0.25))
                                        try:
                                            moved = target.bounding_box()
                                            self.assertIsNotNone(moved)
                                            centre = moved['x'] + moved['width'] / 2
                                            self.assertTrue(-1 < centre < 0, moved)
                                            rejected = click_check(page, config, False)
                                            self.assertFalse(rejected['ok'], rejected)
                                            self.assertEqual((rejected['point'], rejected['count']), ([], 0))
                                            self.assertEqual(read(), click['before'])
                                        finally:
                                            target.evaluate("(e, old) => old === null ? e.removeAttribute('style') : e.setAttribute('style', old)", previous)
                                        self.assertTrue(layout(page, config)['ok'])
                                    if adapter_id == 'pswb-current-item' and width == 320:
                                        # Consume just one trusted click without advancing the list.
                                        target = page.locator(click['target'])
                                        target.evaluate("""el => el.addEventListener('click', event => {
                                            event.stopImmediatePropagation();
                                            el.dataset.blocked = String(event.isTrusted);
                                        }, {capture: true, once: true})""")
                                        self.assertTrue(press(page, target, touch=False)['hit']['self'])
                                        self.assertEqual(target.get_attribute('data-blocked'), 'true')
                                        self.assertEqual(read(), click['before'])
                                        self.assertEqual(page.locator('#process-steps > li:first-child').get_attribute('aria-current'), 'step')
                                    pointer = press(page, page.locator(click['target']), touch=False)
                                    self.assertTrue(pointer['hit']['self'], pointer)
                                    observed = page.locator(click['observe'])
                                    if click['attribute'] == 'textContent':
                                        expect(observed).to_have_text(click['after'], use_inner_text=True)
                                    else:
                                        expect(observed).to_have_attribute(click['attribute'], click['after'])
                                    self.assertEqual(read(), click['after'])
                                    self.assertEqual(errors, [])
                                finally:
                                    page.close()
                finally:
                    browser.close()


STUDIO_TEXTS = ['hello world', "Hello, world! can't stop", 'a very long line of ordinary words that should wrap into several lines', 'supercalifragilisticexpialidocious_is_a_word', 'café naïve résumé',
                '3.14 e.g. a.b example.com', '<tag> & "quote" \'single\'', '한국어 텍스트 입니다', 'x\ny\n\nz', 'tab\there', '🌱 emoji 👍🏽 flag 🇯🇵', 'line one\r\nline two', '']


def studio_random_scene(r, wrap=True):
    import pysaiyanweboo as w
    scene = studio.studio_blank()
    scene.update(width=r.randint(64, 900), height=r.randint(64, 700), background=r.choice(['none', '#FFFFFF', '#18A7A1', '#f8f7f2']))
    number = lambda low, high: r.choice([r.randint(low, high), round(r.uniform(low, high), r.choice([1, 2, 3]))])
    for i in range(r.randint(0, 7)):
        kind = r.choice(['rect', 'ellipse', 'triangle', 'arrow', 'clock', 'text', 'text', 'heatmap', 'image'])
        lid = f'L{i}' + r.choice(['', 'é', '😀'])
        if kind == 'heatmap':
            cols = r.randint(1, 4)
            layer = studio.studio_matrix_layer({'z': [[None if r.random() < 0.15 else r.choice([r.randint(-5, 9), round(r.uniform(-5, 9), 3)]) for _ in range(cols)] for _ in range(r.randint(1, 4))]}, lid)
            layer['levels'] = r.choice([0, 0, 2, 5, 256])
            layer['labels'] = r.choice([True, False])
        elif kind == 'image':
            layer = studio.studio_image_layer('data:image/png;base64,' + base64.b64encode(studio.studio_png_encode(2, 2, bytes(r.randrange(256) for _ in range(16)))).decode('ascii'), 2, 2, lid, scene['width'])
            layer.update(cell=r.choice([1, 2, 8]), levels=r.choice([256, 4]), sampling=r.choice(['pixelated', 'smooth']), mono=r.choice([True, False]), fill=r.choice(['#18a7a1', '#FFFFFF']))
        elif kind == 'text':
            layer = studio.studio_place('text', lid, 0, 0, fill=r.choice(['#18a7a1', '#FFFFFF', 'none']), text=r.choice(STUDIO_TEXTS), font=r.choice(['sans', 'mono']), mono=r.choice([True, False]), wrap=wrap and r.choice([True, False]))
            layer.update(fontSize=number(6, 96), w=r.choice([40, 120, 300, 700]))
            if r.random() < 0.3:
                layer['bold'] = r.choice([True, False])
        else:
            layer = studio.studio_place(kind, lid, 0, 0, outline=r.random() < 0.3, arrow_style=r.choice(['beginner', 'triangle']), arrow_placement=r.choice(['tip', 'middle']),
                                   clock_time=f'{r.randint(0, 23)}:{r.randint(0, 59):02d}', fill=r.choice(['#18a7a1', '#FFFFFF', 'none']))
            layer.update(strokeWidth=r.choice([0, 1, 3, 6, 64]))
            if kind == 'arrow':
                layer['headSize'] = r.choice([1, 28, 40, 512, 7.5])
        layer.update(x=number(-300, 1400), y=number(-300, 800), rotation=r.choice([0, 0, 15, -90, 33.5, 360, -360]), opacity=r.choice([1, 1, 0.5, 0.25, 0]))
        if kind != 'heatmap' and kind != 'image' and kind != 'text' or kind == 'text':
            layer.update(w=layer['w'] if kind == 'text' else number(8, 900), h=number(8, 600))
        else:
            layer.update(w=number(8, 900), h=number(8, 600))
        scene['layers'].append(layer)
    return scene


def studio_damage(r, scene):
    import pysaiyanweboo as w
    scene = studio.studio_clone(scene)
    bad = [None, 0, -1, 9999, 'x', True, [], {}, 1.5, '#12345g', '', 2 ** 40, 0.5, 100000, 'none', '#FFFFFF']
    layers = scene['layers']
    if not layers or r.random() < 0.3:
        scene[r.choice(['width', 'height', 'background', 'schema', 'layers'])] = r.choice(bad)
    elif r.random() < 0.9:
        layer = r.choice(layers)
        key = r.choice(list(layer))
        layer[key] = r.choice(bad)
        if r.random() < 0.3:
            del layer[key]
    else:
        layers.append(layers[0])
    return scene


class ImageStudioBrowserTests(PageCase):
    """The image studio page in a real browser: its twin gives Python's answer (the recorded core.js outputs, and seeded random scenes, layers, histories and refusals with their text), and the
    editor places, moves, edits, imports, exports and restores layers."""

    def setUp(self):
        from pswlib.components import component_document
        self.origin = self.enterContext(serve_pages({'image-studio.html': component_document("imagestudio")}))
        self.playwright_manager = sync_playwright()
        self.playwright = self.playwright_manager.__enter__()
        self.browser = browser_engine(self.playwright).launch()
        self.context = self.browser.new_context(viewport={'width': 900, 'height': 1400}, accept_downloads=True)
        self.errors, self.external = [], []

    def page(self, size=None, accept=True):
        page = self.context.new_page()
        if size:
            page.set_viewport_size(size)
        self.watch(page)
        page.on('dialog', lambda dialog: self.errors.append('a browser dialog: ' + dialog.message))   # it asks with the shared sheet
        answer_sheets(page, accept)
        page.goto(self.origin + '/image-studio.html')
        page.wait_for_selector('[data-ui-imagestudio][data-ready]')
        return page

    def test_board_fits_its_svg_at_fractional_heights(self):
        from btklib.platform_adapter import layout_checkpoint

        page = self.page()
        selector = '#imagestudio [data-is="board"]'
        board = page.locator(selector)
        expect(board.locator(':scope > svg')).to_be_visible()
        for width in (320, 384, 1280):
            with self.subTest(width=width):
                page.set_viewport_size({'width': width, 'height': 800})
                receipt = layout_checkpoint(page, [selector], targets=[], duration_ms=64)
                self.assertTrue(receipt['ok'], receipt)
                self.assertEqual(board.evaluate("e => getComputedStyle(e).overflowY"), 'hidden')

    # --- helpers ------------------------------------------------------------------------------------------------------------------------------
    def upload(self, page, selector, name, data):
        """⚡ The file goes as a path on disk: Playwright hands a local browser the path instead of sending the bytes as base64 (~200 MB for the size limits)."""
        folder = Path(tempfile.mkdtemp())  # one folder per file: the page may still hold the previous File of the same name
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / name).write_bytes(data)
        page.set_input_files(selector, files=[str(folder / name)])

    def scene(self, page):
        return page.evaluate('() => pswbImageStudio.app.scene')

    def data(self, page, name):
        return page.get_attribute('#imagestudio', 'data-' + name)

    def status(self, page):
        return page.inner_text('[data-is="status"]')

    def painted(self, page):
        return int(self.data(page, 'painted'))

    def paint(self, page, action):
        """Run an action and wait until the board has been drawn again."""
        before = self.painted(page)
        action()
        page.wait_for_function('b => +document.querySelector("[data-ui-imagestudio]").dataset.painted > b', arg=before)

    def at(self, page, x, y):
        box = page.evaluate('() => { const r = document.querySelector("[data-is=board] svg").getBoundingClientRect(); return [r.x, r.y, r.width, r.height] }')
        scene = self.scene(page)
        return box[0] + x * box[2] / scene['width'], box[1] + y * box[3] / scene['height']

    def press(self, page, x, y):
        sx, sy = self.at(page, x, y)
        self.paint(page, lambda: page.mouse.click(sx, sy))

    def tool(self, page, name):
        page.check(f'input[name="is-tool"][value="{name}"]')

    def drag_handle(self, page, start, end):
        """Press the resize handle at ``start`` and release at ``end`` (scene coordinates) with events sent to the handle itself, so the engine's hit testing of a rotated corner is not part of the check."""
        (sx, sy), (ex, ey) = self.at(page, *start), self.at(page, *end)
        page.evaluate("""([sx, sy, ex, ey]) => { const board = document.querySelector('[data-is=board]'), handle = board.querySelector('[data-handle]');
            const make = (type, x, y) => new PointerEvent(type, {clientX: x, clientY: y, button: 0, bubbles: true, cancelable: true, pointerId: 1, pointerType: 'mouse', isPrimary: true});
            handle.dispatchEvent(make('pointerdown', sx, sy)); board.dispatchEvent(make('pointermove', (sx + ex) / 2, (sy + ey) / 2)); board.dispatchEvent(make('pointermove', ex, ey)); board.dispatchEvent(make('pointerup', ex, ey)) }""", [sx, sy, ex, ey])

    def blank(self, page):
        self.paint(page, lambda: page.click('[data-is="blank"]'))
        self.assertEqual(self.data(page, 'layers'), '0')

    def call(self, page, jobs):
        studio_call = """jobs => { const S = pswbImageStudio; S.useCanvasMetrics(false); const expand = v => Array.isArray(v) ? v.map(expand) : v && typeof v === 'object' ? ('__repeat' in v ? v.__repeat[0] + v.__repeat[1].repeat(v.__repeat[2]) : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, expand(x)]))) : v;\n  return jobs.map(([fn, arg0]) => { const arg = expand(arg0); try { return {ok: (() => { switch (fn) {
  case 'jsnum': return String(arg); case 'jsjson': return JSON.stringify(arg); case 'heatColor': return S.heatColor(...arg); case 'matrix': return S.matrix(arg); case 'validate': return S.validate(arg);
  case 'mosaic': return [...S.mosaicRGBA(arg[0], ...arg.slice(1))]; case 'arrow': return S.arrowGeometry(...arg); case 'outputSize': return S.outputSize(...arg); case 'pngPayload': return S.pngPayload(arg);
  case 'textLayout': return S.textLayout(arg); case 'layerSVG': return S.layerSVG(arg); case 'svg': return S.svg(arg[0], undefined, arg[1]); case 'words': return S.words(arg); case 'graphemes': return S.graphemes(arg);
  case 'history': { let h; const states = []; for (const [op, scene] of arg) { if (op === 'new') h = new S.History(scene); else if (op === 'commit') h.commit(scene); else if (op === 'undo') h.undo(); else h.redo();
    states.push([h.index, h.items.length]) } return {states, items: h.items, workspace: S.workspaceText(h)} }
  case 'place': return S.place(arg[0], arg[1], arg[2], arg[3], arg[4]); case 'textLayer': return S.textLayer(...arg); case 'matrixLayer': return S.matrixLayer(...arg); case 'imageLayer': return S.imageLayer(...arg);
  case 'demo': return S.demoScene(); case 'stampDemo': return S.stampDemoScene(); case 'blank': return S.blank();
  case 'sincos': return [S.sin(arg), S.cos(arg)];
  case 'textLayoutM': return S.textLayout(arg[0], t => Array.from(t).length * arg[1]);
  case 'historyRun': { const h = new S.History(arg[0]), seen = []; for (const [op, scene] of arg.slice(1)) { if (op === 'commit') h.commit(scene); else if (op === 'undo') h.undo(); else if (op === 'redo') h.redo(); else if (op === 'trim') { h.items = h.items.slice(-1); h.index = 0 } seen.push([h.index, h.items.length, JSON.stringify(h.current)]) } return seen }
  case 'workspace': { const h = new S.History(arg[0]); for (const s of arg.slice(1)) h.commit(s); return S.workspaceText(h) }
  default: throw new Error('unknown ' + fn) } })() } } catch (e) { return {error: e.message} } }) }"""
        return page.evaluate(studio_call, jobs)

    def same(self, got, expect):
        return got == expect

    def pixels(self, data):
        import io
        from PIL import Image
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            return image.convert('RGBA')

    def download(self, page, selector):
        with page.expect_download() as download:
            page.click(selector)
        return download.value, open(download.value.path(), 'rb').read()

    # --- the twin gives Python's answer ----------------------------------------------------------------------------------------------------------
    def test_every_recorded_core_js_output_is_reproduced_in_the_page(self):
        studio_golden = json.loads((Path(__file__).resolve().parents[1] / 'fixtures' / 'studio_golden.json').read_text(encoding='utf-8'))
        page = self.page()
        cases = studio_golden['cases']
        outcomes = self.call(page, [[c['fn'], c['arg']] for c in cases])
        bad = []
        for case, got in zip(cases, outcomes):
            if case['fn'] in ('demo', 'stampDemo') and 'ok' in got:
                for i, layer in enumerate(got['ok']['layers']):
                    layer['id'] = f'L{i}'
            if 'error' in case:
                ok = got.get('error') == case['error']
            else:
                ok = 'ok' in got and (got['ok'] == case['ok'] if isinstance(case['ok'], str) else studio_canon(got['ok']) == studio_canon(case['ok']))
            if not ok:
                bad.append((case['fn'], json.dumps(case['arg'], ensure_ascii=False)[:120], str(got)[:120]))
        self.assertEqual(bad[:5], [])
        self.assertGreaterEqual(len(cases), 500)

    def test_random_scenes_draw_the_same_svg_in_python_and_the_page(self):
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-svg')
        jobs, expect = [], []
        for _ in range(250):
            scene = studio_random_scene(r)
            scale = r.choice([1, 1, 2, 0.5, 4, 0.25])
            jobs.append(['svg', [scene, scale]])
            try:
                expect.append({'ok': studio.studio_svg(scene, None, scale)})
            except studio.StudioError as error:
                expect.append({'error': str(error)})
        for want, got, job in zip(expect, self.call(page, jobs), jobs):
            if 'error' in want:
                self.assertEqual(got.get('error'), want['error'])
            else:
                self.assertTrue('ok' in got and self.same(got['ok'], want['ok']), (job[1][0], got))
        self.assertGreater(sum('ok' in e for e in expect), 200, 'most random scenes are valid')

    def test_damaged_scenes_are_refused_with_the_same_text(self):
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-validate')
        jobs, expect = [], []
        for _ in range(400):
            scene = studio_damage(r, studio_random_scene(r))
            jobs.append(['validate', scene])
            try:
                expect.append({'ok': studio.studio_validate(scene)})
            except studio.StudioError as error:
                expect.append({'error': str(error)})
        for want, got, job in zip(expect, self.call(page, jobs), jobs):
            if 'error' in want:
                self.assertEqual(got.get('error'), want['error'], job[1])
            else:
                self.assertEqual(studio_canon(got.get('ok')), studio_canon(want['ok']), job[1])
        refused = sum('error' in e for e in expect)
        self.assertTrue(100 < refused < 390, refused)

    def test_wrapped_text_breaks_the_same_in_python_and_the_page_for_latin_and_hangul(self):
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-wrap')
        jobs, expect = [], []
        for _ in range(300):
            layer = studio.studio_text_layer(r.choice(STUDIO_TEXTS), 't', 0, 0, wrap=True)
            layer.update(w=r.choice([40, 80, 120, 300, 700]), fontSize=r.choice([8, 16, 24, 48]), font=r.choice(['sans', 'mono']))
            jobs.append(['textLayout', layer])
            expect.append(studio.studio_text_layout(layer))
        alphabet = list('abcAB 019.,;:\'_-\t"') + ['é', 'ñ', '́', '한', '국', '어', '😀', '👍', '‍', '️', '🇯', '🇵', '!', '(', '　', 'あ', 'ア', '漢']
        for _ in range(300):
            text = ''.join(r.choice(alphabet) for _ in range(r.randint(0, 14)))
            jobs.append(['words', text])
            expect.append(studio.studio_words(text))
            jobs.append(['graphemes', text])
            expect.append(studio.studio_graphemes(text))
        for _ in range(300):
            layer = studio.studio_text_layer(r.choice(STUDIO_TEXTS + ['abcd efgh ij', 'abcdefghij', 'ab cd ef gh']), 't', 0, 0, wrap=True)
            per = r.choice([1, 5, 10])
            layer.update(w=per * r.choice([1, 2, 3, 4, 5, 8, 9, 10, 11, 12, 20, 40]) + r.choice([0, 0, -1, 1]))
            jobs.append(['textLayoutM', [layer, per]])
            expect.append(studio.studio_text_layout(layer, lambda text, per=per: len(text) * per))
        got = self.call(page, jobs)
        for job, want, out in zip(jobs, expect, got):
            self.assertEqual(out.get('ok'), want, job)

    def test_layers_demos_history_and_workspace_text_are_the_same(self):
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-factories')
        jobs, expect = [], []
        for _ in range(120):
            opts = dict(fill=r.choice(['#18a7a1', '#FFFFFF', 'none']), stroke=r.choice(['#183c42', '#000000']), outline=r.random() < 0.4, text=r.choice(STUDIO_TEXTS[:7] + ['🌱🌱🌱🌱🌱🌱🌱🌱', '']), font=r.choice(['sans', 'mono']),
                        arrow_style=r.choice(['beginner', 'triangle']), arrow_placement=r.choice(['tip', 'middle']), clock_time=f'{r.randint(0, 23)}:{r.randint(0, 59):02d}', mono=r.random() < 0.5, wrap=r.random() < 0.5)
            tool = r.choice(['rect', 'ellipse', 'triangle', 'text', 'stamp', 'arrow', 'clock'])
            x, y = r.choice([r.randint(-50, 900), round(r.uniform(-50, 900), 3)]), r.randint(0, 600)
            camel = {'arrowStyle': opts['arrow_style'], 'arrowPlacement': opts['arrow_placement'], 'clockTime': opts['clock_time'], **{k: v for k, v in opts.items() if k not in ('arrow_style', 'arrow_placement', 'clock_time')}}
            jobs.append(['place', [tool, f'id{_}', x, y, camel]])
            expect.append(studio.studio_place(tool, f'id{_}', x, y, **opts))
        for tool in ('rect', 'ellipse', 'triangle', 'text', 'stamp', 'arrow', 'clock'):
            jobs.append(['place', [tool, 'd', 3, 4, {}]])
            expect.append(studio.studio_place(tool, 'd', 3, 4))
            jobs.append(['place', [tool, 'p', 3, 4, {'fill': '#112233', 'text': 'x', 'outline': True}]])
            expect.append(studio.studio_place(tool, 'p', 3, 4, fill='#112233', text='x', outline=True))
        jobs.append(['place', ['star', 'x', 0, 0, {}]])
        jobs += [['demo', None], ['stampDemo', None], ['blank', None], ['matrixLayer', [[[1, 2], [3, 4]], 'm', 640, 480]], ['matrixLayer', [{'data': [{'type': 'heatmap', 'z': [[0, 1]]}]}, 'm']],
                 ['imageLayer', ['data:image/png;base64,AAAA', 40, 30, 'i', 640]], ['imageLayer', ['data:image/png;base64,AAAA', 1, 3, 'i']], ['textLayer', ['hi\nthere', 't', 5, 6]]]
        expect += [None, studio.studio_demo_scene(), studio.studio_stamp_demo_scene(), studio.studio_blank(), studio.studio_matrix_layer([[1, 2], [3, 4]], 'm', 640, 480),
                   studio.studio_matrix_layer({'data': [{'type': 'heatmap', 'z': [[0, 1]]}]}, 'm'), studio.studio_image_layer('data:image/png;base64,AAAA', 40, 30, 'i', 640), studio.studio_image_layer('data:image/png;base64,AAAA', 1, 3, 'i'),
                   studio.studio_text_layer('hi\nthere', 't', 5, 6)]
        for job, want, out in zip(jobs, expect, self.call(page, jobs)):
            if want is None:
                self.assertEqual(out, {'error': '道具が不正です'})
            else:
                self.assertEqual(out['ok'] if 'ok' in out else out, json.loads(studio.js_json(want)), job[0])
                self.assertEqual(json.dumps(out['ok'], separators=(',', ':'), ensure_ascii=False), studio.js_json(want), 'the key order is the same too')
        # histories and workspace files: the same text from the same edits
        h_jobs, h_expect = [], []
        for _ in range(40):
            base = studio_random_scene(r, wrap=False)
            steps = [studio_random_scene(r, wrap=False) for _ in range(r.randint(0, 4))]
            h_jobs.append(['workspace', [base, *steps]])
            history = studio.StudioHistory(base)
            for step in steps:
                history.commit(step)
            h_expect.append(studio.studio_workspace_text(history))
        for job, want, out in zip(h_jobs, h_expect, self.call(page, h_jobs)):
            self.assertTrue('ok' in out and self.same(out['ok'], want), out)

    def test_sin_and_cos_are_the_same_ports_in_python_and_the_page(self):
        import math
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-sincos')
        xs = [r.uniform(-8, 8) for _ in range(4000)] + [r.uniform(0, 0.8) for _ in range(300)] + [i * math.pi / 6 for i in range(-12, 13)] + [0, 1e-9, math.pi / 2, -math.pi / 2, math.pi, 2 * math.pi, 8, -8, 2.5, -2.5]
        got = page.evaluate('xs => xs.map(x => [pswbImageStudio.sin(x), pswbImageStudio.cos(x)])', xs)
        self.assertEqual([[studio.studio_sin(x), studio.studio_cos(x)] for x in xs], got)
        for x in (8.5, -9, 100, 1e6):
            self.assertEqual(page.evaluate('x => { try { pswbImageStudio.sin(x) } catch (e) { return e.message } }', x), '角度が大きすぎます')
            self.assertEqual(page.evaluate('x => { try { pswbImageStudio.cos(x) } catch (e) { return e.message } }', x), '角度が大きすぎます')
            with self.assertRaises(studio.StudioError):
                studio.studio_sin(x)

    def test_every_limit_is_exact_and_the_same_in_the_page(self):
        import pysaiyanweboo as w
        page = self.page()
        blank = lambda **patch: {'schema': studio.STUDIO_SCHEMA, 'width': 64, 'height': 64, 'background': 'none', 'layers': [], **patch}
        layer = lambda i=0, **patch: {**studio.studio_base_layer('rect', f'r{i}'), 'fill': 'none', 'stroke': 'none', 'strokeWidth': 0, **patch}
        text = studio.studio_text_layer('a', 't', 0, 0)
        image = lambda n, i=0, **patch: {**studio.studio_image_layer('data:image/png;base64,' + 'A' * (n - 22), 1, 1, f'i{i}'), 'w': 1, 'h': 1, **patch}
        jobs = []
        for width, height in ((64, 64), (63, 64), (64, 63), (4096, 1024), (4096, 1025), (4097, 64), (2048, 2048), (2049, 2048), (64.5, 64), (64, '64')):
            jobs.append(['validate', blank(width=width, height=height)])
        for count in (0, 1, 99, 100, 101):
            jobs.append(['validate', blank(layers=[layer(i) for i in range(count)])])
        for size in (99, 100, 101):
            jobs.append(['validate', blank(layers=[layer(0, id='x' * size)])])
        for size in (49, 50, 51):
            jobs.append(['validate', blank(layers=[layer(0, id='😀' * size)])])
        for field, low, high in (('x', -8192, 8192), ('y', -8192, 8192), ('w', 1, 8192), ('h', 1, 8192), ('rotation', -360, 360), ('opacity', 0, 1), ('strokeWidth', 0, 64)):
            for value in (low, high, low - 1, high + 1, low - 0.001, high + 0.001):
                jobs.append(['validate', blank(layers=[layer(0, **{field: value})])])
        for size in (1999, 2000, 2001):
            jobs.append(['validate', blank(layers=[{**text, 'text': 'a' * size}])])
        for size in (999, 1000, 1001):
            jobs.append(['validate', blank(layers=[{**text, 'text': '😀' * size}])])
        for size in (4, 512, 3.9, 512.1, 3, 513):
            jobs.append(['validate', blank(layers=[{**text, 'fontSize': size}])])
        for patch in ({'mono': 1}, {'mono': 'x'}, {'wrap': 1}, {'bold': None}, {'font': 'serif'}, {'font': 'mono'}, {'mono': True, 'fill': 'red'}):
            jobs.append(['validate', blank(layers=[{**text, **patch}])])
        for n in (12000000, 12000001):
            jobs.append(['validate', blank(layers=[image(n)])])
        for a, b in ((10000000, 10000000), (10000000, 10000001), (100, 100), (12000000, 8000000), (12000000, 8000001)):
            jobs.append(['validate', blank(layers=[image(a, 0), image(b, 1)])])
        for field, low, high in (('cell', 1, 512), ('levels', 2, 256)):
            for value in (low, high, low - 1, high + 1, low + 0.5, '3', None):
                jobs.append(['validate', blank(layers=[image(100, 0, **{field: value})])])
        for sampling in ('pixelated', 'smooth', 'none', 5):
            jobs.append(['validate', blank(layers=[image(100, 0, sampling=sampling)])])
        for value in (2 ** 53 - 1, -(2 ** 53 - 1), 2 ** 53, 2.0 ** 60, 2 ** 54, 1e300):
            jobs.append(['matrix', [[value]]])
        jobs += [['matrix', {'z': [[1]], 'zmin': 2 ** 53}], ['matrix', {'z': [[1]], 'zmax': 2 ** 53 - 1}], ['matrix', [[None, None]]], ['matrix', [[1, 2], [3]]], ['matrix', {'z': [[1, 2]], 'x': ['a']}], ['matrix', {'z': [[1, 2]], 'y': ['a', 'b']}]]
        for args in (([0] * 4, 1, 1, 0), ([0] * 4, 1, 1, 513), ([0] * 4, 1, 1, 1, 1), ([0] * 4, 1, 1, 1, 257), ([0] * 4, 0, 1, 1), ([0] * 4, 1, 0, 1), ([0] * 3, 1, 1, 1), ([0] * 4, 1.5, 1, 1), ([0] * 4, 1, 1, 512, 2), ([0] * 4, 1, 1, 1, 256)):
            jobs.append(['mosaic', list(args)])
        for a in ((1, 1, 28, 'tip'), (0, 1, 28, 'tip'), (8192, 1, 28, 'middle'), (8193, 1, 28, 'tip'), (10, 10, 0, 'tip'), (10, 10, 512, 'tip'), (10, 10, 513, 'tip'), (10, 10, 28, 'end'), (3, 4, 28, 'middle')):
            jobs.append(['arrow', list(a)])
        for scale in (0.25, 8, 0.24, 8.1, 1, 0, -1):
            jobs.append(['outputSize', [blank(width=640, height=480), scale]])
        for width, height, scale in ((1000, 1000, 8), (1024, 1024, 8), (1025, 1025, 8), (4096, 4096, 2), (4096, 2048, 2), (2048, 2048, 4), (2049, 2048, 4)):
            jobs.append(['outputSize', [{'width': width, 'height': height}, scale]])
        expect = []
        for kind, arg in jobs:
            try:
                expect.append({'ok': {'validate': studio.studio_validate, 'matrix': studio.studio_matrix, 'mosaic': lambda a: list(studio.studio_mosaic_rgba(bytes(a[0]), *a[1:])), 'arrow': lambda a: studio.studio_arrow_geometry(*a),
                                      'outputSize': lambda a: studio.studio_output_size(*a)}[kind](arg)})
            except studio.StudioError as error:
                expect.append({'error': str(error)})
        def wire(value):
            if isinstance(value, str) and value.startswith('data:image/png;base64,A') and len(value) > 10000:
                return {'__repeat': ['data:image/png;base64,', 'A', len(value) - 22]}
            if isinstance(value, list):
                return [wire(v) for v in value]
            if isinstance(value, dict):
                return {k: wire(v) for k, v in value.items()}
            return value
        got = self.call(page, [wire(job) for job in jobs])
        for job, want, out in zip(jobs, expect, got):
            self.assertEqual('error' in want, 'error' in out, (job[0], str(job[1])[:200], want if 'error' in want else '', out))
            if 'error' in want:
                self.assertEqual(out['error'], want['error'], (job[0], str(job[1])[:200]))
            else:
                self.assertEqual(studio_canon(out['ok']), studio_canon(want['ok']), (job[0], str(job[1])[:200]))
        self.assertGreater(sum('error' in e for e in expect), 40)
        self.assertGreater(sum('ok' in e for e in expect), 40)
        # the sizes of the hand-off, the history and the workspace file, built in the page
        heavy = page.evaluate("""() => { const S = pswbImageStudio, limit = 32 * 1024 * 1024, out = {}, sig = [137, 80, 78, 71, 13, 10, 26, 10], tried = f => { try { return {ok: f()} } catch (e) { return {error: e.message} } };
            const png = n => { const a = new Uint8Array(n); a.set(sig); return a };
            out.payload = [limit, limit + 1, 8, 7].map(n => { const r = tried(() => S.pngPayload(n === 7 ? png(8).subarray(0, 7) : png(n))); return r.ok ? r.ok.bytes : r.error });
            const blank = {schema: S.SCHEMA, width: 64, height: 64, background: 'none', layers: []};
            const history = n => { const h = new S.History(blank); h.items = Array(n).fill(blank); return h };
            out.states = [1, 40, 41].map(n => { const r = tried(() => S.workspaceText(history(n))); return r.ok ? JSON.parse(r.ok).items.length : r.error });
            const record = n => JSON.stringify({schema: S.WORKSPACE_SCHEMA, items: Array(n).fill(blank), index: 0});
            out.read = [0, 1, 40, 41].map(n => { const r = tried(() => S.workspaceHistory(record(n))); return r.ok ? r.ok.items.length : r.error });
            const base = S.workspaceText(history(1)), pad = n => base + ' '.repeat(n - new TextEncoder().encode(base).length);
            out.bytes = [limit, limit + 1].map(n => { const r = tried(() => S.workspaceHistory(pad(n))); return r.ok ? 'ok' : r.error });
            const big = JSON.parse(base); big.items[0].source = '🌱'.repeat(8388608); const multibyte = JSON.stringify(big);
            out.utf8 = [multibyte.length < limit, new TextEncoder().encode(multibyte).length > limit, tried(() => S.workspaceHistory(multibyte)).error];
            const scene = {...blank, layers: [S.imageLayer('data:image/png;base64,' + 'A'.repeat(8000000 - 22), 1, 1, 'img', 64)]}; scene.layers[0].w = 1; scene.layers[0].h = 1;
            const h5 = new S.History(scene); h5.items = Array(5).fill(scene); h5.index = 2;
            out.repeated = [tried(() => S.workspaceText(h5)).error, h5.items.length, tried(() => S.workspaceText(new S.History(h5.current))).ok !== undefined];
            out.metrics = [S.useCanvasMetrics(true), S.useCanvasMetrics(false)];
            const emptyLength = new TextEncoder().encode(S.workspaceText(new S.History({...blank, source: ''}))).length;
            out.writer = [limit - emptyLength, limit - emptyLength + 1].map(n => { const r = tried(() => S.workspaceText(new S.History({...blank, source: 'x'.repeat(n)}))); return r.ok ? new TextEncoder().encode(r.ok).length : r.error });
            return out }""")
        self.assertEqual(heavy['states'], [1, 40, '作業履歴の形式が不正です'])
        self.assertEqual(heavy['read'], ['作業履歴の形式が不正です', 1, 40, '作業履歴の形式が不正です'])
        self.assertEqual(heavy['bytes'], ['ok', '作業履歴は32MiB以下にしてください。履歴を整理して再保存できます'])
        self.assertEqual(heavy['utf8'], [True, True, '作業履歴は32MiB以下にしてください。履歴を整理して再保存できます'])
        self.assertEqual(heavy['repeated'], ['作業履歴は32MiB以下にしてください。履歴を整理して再保存できます', 5, True])
        self.assertEqual(heavy['metrics'], [True, False])
        self.assertEqual(heavy['writer'], [32 * 1024 * 1024, '作業履歴は32MiB以下にしてください。履歴を整理して再保存できます'])
        self.assertEqual(heavy['payload'], [32 * 1024 * 1024, '32MiB以下のPNGが必要です', 8, '32MiB以下のPNGが必要です'])

    def test_random_histories_step_the_same_in_python_and_the_page(self):
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-history')
        jobs, expect = [], []
        for _ in range(120):
            scenes = [studio_random_scene(r, wrap=False) for _ in range(4)]
            ops = [['commit', r.choice(scenes)] if r.random() < 0.45 else [r.choice(['undo', 'redo', 'undo', 'redo', 'commit']), None] for _ in range(r.randint(1, 60))]
            ops = [[op, scene if op == 'commit' and scene is not None else r.choice(scenes)] if op == 'commit' else [op, None] for op, scene in ops]
            jobs.append(['historyRun', [scenes[0], *ops]])
            history, seen = studio.StudioHistory(scenes[0]), []
            for op, scene in ops:
                if op == 'commit':
                    history.commit(scene)
                elif op == 'undo':
                    history.undo()
                else:
                    history.redo()
                seen.append([history.index, len(history.items), studio.js_json(history.current)])
            expect.append(seen)
        # past the forty-state limit
        scenes = [dict(studio.studio_blank(), width=64 + i) for i in range(70)]
        jobs.append(['historyRun', [scenes[0], *[['commit', s] for s in scenes[1:]], ['undo', None], ['commit', scenes[5]], ['redo', None]]])
        history, seen = studio.StudioHistory(scenes[0]), []
        for op, scene in [*[('commit', s) for s in scenes[1:]], ('undo', None), ('commit', scenes[5]), ('redo', None)]:
            history.commit(scene) if op == 'commit' else history.undo() if op == 'undo' else history.redo()
            seen.append([history.index, len(history.items), studio.js_json(history.current)])
        expect.append(seen)
        for job, want, out in zip(jobs, expect, self.call(page, jobs)):
            self.assertEqual(out.get('ok'), want)
        self.assertEqual([entry[:2] for entry in expect[-1][-4:]], [[39, 40], [38, 40], [39, 40], [39, 40]])

    def test_mosaic_and_png_payload_agree_on_random_input(self):
        import pysaiyanweboo as w
        page = self.page()
        r = random.Random('studio-mosaic')
        jobs, expect = [], []
        for _ in range(150):
            width, height = r.randint(1, 12), r.randint(1, 12)
            data = [r.randrange(256) if r.random() < 0.7 else r.choice([0, 255]) for _ in range(width * height * 4)]
            for k in range(3, len(data), 4):
                if r.random() < 0.4:
                    data[k] = r.choice([0, 255, 128])
            cell, levels = r.choice([1, 2, 3, 4, 7, 512]), r.choice([256, 2, 3, 16, 255])
            jobs.append(['mosaic', [data, width, height, cell, levels]])
            expect.append(list(studio.studio_mosaic_rgba(bytes(data), width, height, cell, levels)))
        for _ in range(20):
            payload = bytes([137, 80, 78, 71, 13, 10, 26, 10]) + bytes(r.randrange(256) for _ in range(r.choice([0, 1, 50, 20000])))
            jobs.append(['pngPayload', list(payload)])
            expect.append(studio.studio_png_payload(payload))
        for job, want, out in zip(jobs, expect, self.call(page, jobs)):
            self.assertEqual(out.get('ok'), want, job[0])
        self.assertEqual(self.call(page, [['pngPayload', [1, 2, 3]]])[0], {'error': '32MiB以下のPNGが必要です'})

    # --- the editor ----------------------------------------------------------------------------------------------------------------------------
    def test_the_page_starts_with_the_example_and_exports_the_python_svg(self):
        import pysaiyanweboo as w
        page = self.page()
        self.assertEqual((self.data(page, 'layers'), self.data(page, 'tool'), self.data(page, 'metrics'), self.status(page)), ('8', 'select', 'canvas', 'Ready.'))
        self.assertEqual((page.input_value('[data-is="cell"]'), page.inner_text('[data-is="cellout"]'), page.input_value('[data-is="levels"]'), page.inner_text('[data-is="levelsout"]')), ('1', '1 px', '256', '256'), 'with nothing selected the sliders rest at their defaults')
        self.assertEqual(self.scene(page), json.loads(studio.js_json(studio.studio_demo_scene())))
        self.assertEqual(page.inner_text('[data-is="size"]'), '1280 × 720 px')
        for scale in (1, 2, 4):
            page.select_option('[data-is="scale"]', str(scale))
            download, data = self.download(page, '[data-is="svg"]')
            self.assertEqual(download.suggested_filename, 'ironmate-image.svg')
            self.assertEqual(data.decode('utf-8'), studio.studio_svg(studio.studio_demo_scene(), None, scale))
        self.assertEqual(self.status(page), 'Saved the SVG')
        page.select_option('[data-is="scale"]', '8')
        page.click('[data-is="svg"]')
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "出力は各辺8192px・合計16MP以下にしてください"')
        self.assertEqual(self.data(page, 'error'), '1', '1280 x 8 is wider than 8192 pixels')

    def test_each_tool_places_its_layer_where_the_canvas_was_pressed(self):
        import pysaiyanweboo as w
        page = self.page()
        self.blank(page)
        page.fill('[data-is="fill"]', '#112233')
        page.fill('[data-is="stroke"]', '#445566')
        page.fill('[data-is="text"]', 'Hi there')
        page.fill('[data-is="clock"]', '03:45')
        cases = [('rect', 100, 80), ('ellipse', 300, 80), ('triangle', 500, 80), ('text', 100, 300), ('arrow', 400, 300), ('clock', 800, 300)]
        for tool, x, y in cases:
            self.tool(page, tool)
            self.press(page, x, y)
        scene = self.scene(page)
        self.assertEqual([l['kind'] for l in scene['layers']], ['rect', 'ellipse', 'triangle', 'text', 'arrow', 'clock'])
        for layer, (tool, x, y) in zip(scene['layers'], cases):
            self.assertAlmostEqual(layer['x'], x, delta=1.5)
            self.assertAlmostEqual(layer['y'], y, delta=1.5)
            expect = studio.studio_place(tool, layer['id'], layer['x'], layer['y'], fill='#112233', stroke='#445566', text='Hi there', clock_time='03:45')
            self.assertEqual(layer, json.loads(studio.js_json(expect)), tool)
        self.assertEqual(self.data(page, 'layers'), '6')
        self.assertEqual(self.data(page, 'selected'), scene['layers'][-1]['id'])
        self.assertEqual((scene['layers'][-1]['hour'], scene['layers'][-1]['minute']), (3, 45))
        self.tool(page, 'rect')
        page.check('[data-is="outline"]')
        self.press(page, 600, 500)
        self.assertEqual(self.scene(page)['layers'][-1]['fill'], 'none')

    def test_a_stamp_is_pressed_again_and_again_and_a_layer_can_become_the_stamp(self):
        page = self.page()
        self.blank(page)
        page.click('[data-stamp="🌱"]')
        self.assertEqual(self.data(page, 'tool'), 'stamp')
        self.assertIn('🌱', page.inner_text('[data-is="stampnote"]'))
        self.press(page, 200, 200)
        self.press(page, 400, 200)
        scene = self.scene(page)
        self.assertEqual([l['text'] for l in scene['layers']], ['🌱', '🌱'])
        self.assertTrue(all(l['mono'] for l in scene['layers']))
        page.click('[data-stamp="🔰"]')
        self.assertEqual(page.input_value('[data-is="fill"]'), '#000000', 'the learner mark is black')
        self.tool(page, 'rect')
        self.press(page, 600, 400)
        rect = self.scene(page)['layers'][-1]
        page.click('[data-is="custom"]')
        self.assertEqual(self.data(page, 'tool'), 'stamp')
        self.press(page, 900, 500)
        copy = self.scene(page)['layers'][-1]
        self.assertEqual((copy['kind'], copy['w'], copy['h'], copy['name']), ('rect', rect['w'], rect['h'], rect['name']))
        self.assertNotEqual(copy['id'], rect['id'])
        self.assertAlmostEqual(copy['x'] + copy['w'] / 2, 900, delta=1.5)

    def test_select_move_resize_and_undo(self):
        page = self.page()
        self.blank(page)
        self.tool(page, 'rect')
        self.press(page, 200, 200)
        rect = self.scene(page)['layers'][0]
        self.tool(page, 'select')
        self.paint(page, lambda: page.mouse.click(*self.at(page, 300, 260)))
        self.assertEqual(self.data(page, 'selected'), rect['id'])
        sx, sy = self.at(page, 300, 260)
        ex, ey = self.at(page, 420, 340)
        page.mouse.move(sx, sy)
        page.mouse.down()
        page.mouse.move((sx + ex) / 2, (sy + ey) / 2)
        page.mouse.move(ex, ey)
        page.mouse.up()
        page.wait_for_function('() => pswbImageStudio.app.history.index === 3')
        moved = self.scene(page)['layers'][0]
        self.assertAlmostEqual(moved['x'] - rect['x'], 120, delta=2)
        self.assertAlmostEqual(moved['y'] - rect['y'], 80, delta=2)
        self.assertEqual((moved['w'], moved['h']), (rect['w'], rect['h']))
        # the blue corner at the bottom right resizes
        hx, hy = self.at(page, moved['x'] + moved['w'], moved['y'] + moved['h'])
        page.mouse.move(hx, hy)
        page.mouse.down()
        page.mouse.move(hx + 40, hy + 24)
        page.mouse.move(hx + 80, hy + 48)
        page.mouse.up()
        page.wait_for_function('() => pswbImageStudio.app.history.index === 4')
        bigger = self.scene(page)['layers'][0]
        scale = self.at(page, 1, 0)[0] - self.at(page, 0, 0)[0]
        self.assertAlmostEqual(bigger['w'] - moved['w'], 80 / scale, delta=2)
        self.assertAlmostEqual(bigger['h'] - moved['h'], 48 / scale, delta=2)
        self.assertEqual((bigger['x'], bigger['y']), (moved['x'], moved['y']), 'an unrotated layer grows from its top left corner')
        self.paint(page, lambda: page.click('[data-is="undo"]'))
        self.assertEqual(self.scene(page)['layers'][0]['w'], moved['w'])
        self.paint(page, lambda: page.click('[data-is="redo"]'))
        self.assertEqual(self.scene(page)['layers'][0]['w'], bigger['w'])
        # pressing empty canvas deselects
        self.paint(page, lambda: page.mouse.click(*self.at(page, 1200, 40)))
        self.assertEqual(self.data(page, 'selected'), '')

    def test_resizing_a_rotated_layer_keeps_its_top_left_corner_and_a_text_layer_scales_its_font(self):
        import math
        page = self.page()
        self.blank(page)
        self.tool(page, 'rect')
        self.press(page, 300, 200)
        self.tool(page, 'select')
        for angle in (45, 90, -30):
            self.paint(page, lambda: page.fill('[data-is="rotation"]', str(angle)) or page.dispatch_event('[data-is="rotation"]', 'change'))
            layer = self.scene(page)['layers'][0]
            corner = lambda l: (l['x'] + l['w'] / 2 + math.cos(math.radians(l['rotation'])) * (-l['w'] / 2) - math.sin(math.radians(l['rotation'])) * (-l['h'] / 2),
                                l['y'] + l['h'] / 2 + math.sin(math.radians(l['rotation'])) * (-l['w'] / 2) + math.cos(math.radians(l['rotation'])) * (-l['h'] / 2))
            handle = (layer['w'], layer['h'])
            hx = layer['x'] + layer['w'] / 2 + math.cos(math.radians(angle)) * (handle[0] / 2) - math.sin(math.radians(angle)) * (handle[1] / 2)
            hy = layer['y'] + layer['h'] / 2 + math.sin(math.radians(angle)) * (handle[0] / 2) + math.cos(math.radians(angle)) * (handle[1] / 2)
            self.drag_handle(page, (hx, hy), (hx + 60, hy + 36))
            page.wait_for_function('l => pswbImageStudio.app.scene.layers[0].w !== l', arg=layer['w'])
            after = self.scene(page)['layers'][0]
            self.assertNotEqual((after['w'], after['h']), (layer['w'], layer['h']), angle)
            before_corner, after_corner = corner(layer), corner(after)
            self.assertAlmostEqual(before_corner[0], after_corner[0], delta=0.5, msg=angle)
            self.assertAlmostEqual(before_corner[1], after_corner[1], delta=0.5, msg=angle)
        self.blank(page)
        self.tool(page, 'text')
        page.fill('[data-is="text"]', 'Resize me')
        self.press(page, 200, 200)
        self.tool(page, 'select')
        text = self.scene(page)['layers'][0]
        self.drag_handle(page, (text['x'] + text['w'], text['y'] + text['h']), (text['x'] + text['w'] - 120, text['y'] + text['h'] - 60))
        page.wait_for_function('s => pswbImageStudio.app.scene.layers[0].fontSize !== s', arg=text['fontSize'])
        grown = self.scene(page)['layers'][0]
        ratio = min(grown['w'] / text['w'], grown['h'] / text['h'])
        self.assertAlmostEqual(grown['fontSize'], max(4, min(512, text['fontSize'] * ratio)), places=6)
        self.assertLess(grown['fontSize'], text['fontSize'])
        self.assertGreaterEqual(grown['fontSize'], 4)

    def test_a_cancelled_drag_puts_the_layer_back_and_the_list_shows_a_text_layer_in_the_box(self):
        page = self.page()
        self.blank(page)
        self.tool(page, 'rect')
        self.press(page, 200, 200)
        self.tool(page, 'select')
        start = self.scene(page)['layers'][0]
        before = page.evaluate('() => pswbImageStudio.app.history.items.length')
        sx, sy = self.at(page, 260, 250)
        page.mouse.move(sx, sy)
        page.mouse.down()
        page.mouse.move(sx + 40, sy + 30)
        page.mouse.move(sx + 80, sy + 60)
        page.wait_for_function('x => pswbImageStudio.app.scene.layers[0].x !== x', arg=start['x'])
        page.evaluate('() => document.querySelector("[data-is=board]").dispatchEvent(new PointerEvent("pointercancel", {bubbles: true}))')
        page.wait_for_function('x => pswbImageStudio.app.scene.layers[0].x === x', arg=start['x'])
        page.mouse.up()
        self.assertEqual((self.scene(page)['layers'][0]['x'], self.scene(page)['layers'][0]['y']), (start['x'], start['y']))
        self.assertEqual(page.evaluate('() => pswbImageStudio.app.history.items.length'), before, 'nothing was recorded')
        self.tool(page, 'text')
        page.fill('[data-is="text"]', 'First words')
        self.press(page, 500, 400)
        page.fill('[data-is="text"]', 'something else')
        ids = [l['id'] for l in self.scene(page)['layers']]
        self.paint(page, lambda: page.click(f'[data-is="layers"] button[data-layer-id="{ids[0]}"]'))
        self.assertEqual(page.input_value('[data-is="text"]'), 'something else', 'a layer without text leaves the box alone')
        self.paint(page, lambda: page.click(f'[data-is="layers"] button[data-layer-id="{ids[1]}"]'))
        self.assertEqual(page.input_value('[data-is="text"]'), 'First words', 'a text layer puts its text in the box')

    def test_keyboard_nudges_deletes_and_undoes(self):
        page = self.page()
        self.blank(page)
        self.tool(page, 'ellipse')
        self.press(page, 300, 300)
        start = self.scene(page)['layers'][0]
        page.focus('[data-is="board"]')
        self.tool(page, 'select')
        page.focus('[data-is="board"]')
        self.paint(page, lambda: page.keyboard.press('ArrowRight'))
        self.paint(page, lambda: page.keyboard.press('Shift+ArrowDown'))
        moved = self.scene(page)['layers'][0]
        self.assertEqual((moved['x'] - start['x'], moved['y'] - start['y']), (8, 1))
        self.paint(page, lambda: page.keyboard.press('Control+z'))
        self.assertEqual(self.scene(page)['layers'][0]['y'], start['y'])
        self.paint(page, lambda: page.keyboard.press('Control+Shift+z'))
        self.assertEqual(self.scene(page)['layers'][0]['y'], start['y'] + 1)
        self.assertEqual(self.data(page, 'selected'), '', 'undo and redo leave nothing selected')
        self.paint(page, lambda: page.click('[data-is="layers"] button'))
        page.focus('[data-is="board"]')
        self.paint(page, lambda: page.keyboard.press('Delete'))
        self.assertEqual(self.data(page, 'layers'), '0')
        self.paint(page, lambda: page.click('[data-is="undo"]'))
        self.assertEqual(self.data(page, 'layers'), '1')

    def test_layer_list_order_duplicate_delete_and_the_hundred_layer_limit(self):
        page = self.page()
        self.blank(page)
        for i, tool in enumerate(['rect', 'ellipse', 'triangle']):
            self.tool(page, tool)
            self.press(page, 100 + 100 * i, 100)
        names = lambda: [b.get_attribute('data-layer-id') for b in page.query_selector_all('[data-is="layers"] button')]
        ids = [l['id'] for l in self.scene(page)['layers']]
        self.assertEqual(names(), ids[::-1], 'the top layer is listed first')
        self.paint(page, lambda: page.click(f'[data-is="layers"] button[data-layer-id="{ids[0]}"]'))
        self.assertEqual(self.data(page, 'selected'), ids[0])
        self.assertEqual([b.get_attribute('aria-pressed') for b in page.query_selector_all('[data-is="layers"] button')], ['false', 'false', 'true'], 'the selected layer is the pressed button')
        self.paint(page, lambda: page.click('[data-is="front"]'))
        self.assertEqual([l['id'] for l in self.scene(page)['layers']], [ids[1], ids[0], ids[2]])
        self.paint(page, lambda: page.click('[data-is="back"]'))
        self.paint(page, lambda: page.click('[data-is="back"]'))
        self.assertEqual([l['id'] for l in self.scene(page)['layers']], [ids[0], ids[1], ids[2]])
        self.paint(page, lambda: page.click('[data-is="duplicate"]'))
        scene = self.scene(page)
        copy, original = scene['layers'][-1], scene['layers'][0]
        self.assertEqual((copy['x'] - original['x'], copy['y'] - original['y'], copy['kind']), (24, 24, original['kind']))
        self.assertEqual(len({l['id'] for l in scene['layers']}), 4)
        self.paint(page, lambda: page.click('[data-is="delete"]'))
        self.assertEqual(self.data(page, 'layers'), '3')
        page.evaluate('''async () => { const s = pswbImageStudio.blank(); for (let i = 0; i < 100; i++) s.layers.push(pswbImageStudio.place('rect', 'r' + i, i, i)); await pswbImageStudio.app.replaceScene(s) }''')
        self.assertEqual(self.data(page, 'layers'), '100')
        self.tool(page, 'rect')
        sx, sy = self.at(page, 10, 10)
        page.mouse.click(sx, sy)
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "レイヤーは100件までです"')
        self.assertEqual((self.data(page, 'layers'), self.data(page, 'error')), ('100', '1'))

    def test_the_inspector_edits_the_selected_layer_and_refuses_what_the_scene_refuses(self):
        page = self.page()
        self.blank(page)
        self.assertTrue(page.is_disabled('[data-is="x"]'))
        self.tool(page, 'text')
        page.fill('[data-is="text"]', 'Edit me')
        self.press(page, 100, 100)
        self.assertFalse(page.is_disabled('[data-is="x"]'))
        self.assertFalse(page.is_disabled('[data-is="fontsize"]'))
        for field, value in (('x', '120'), ('y', '-30'), ('rotation', '45'), ('opacity', '0.5'), ('fontsize', '24')):
            self.paint(page, lambda: page.fill(f'[data-is="{field}"]', value) or page.dispatch_event(f'[data-is="{field}"]', 'change'))
        layer = self.scene(page)['layers'][0]
        self.assertEqual((layer['x'], layer['y'], layer['rotation'], layer['opacity'], layer['fontSize']), (120, -30, 45, 0.5, 24))
        self.paint(page, lambda: page.select_option('[data-is="fontfamily"]', 'mono'))
        self.paint(page, lambda: page.uncheck('[data-is="mono"]'))
        self.assertEqual((self.scene(page)['layers'][0]['font'], self.scene(page)['layers'][0]['mono']), ('mono', False))
        page.fill('[data-is="text"]', 'Changed')
        page.fill('[data-is="fill"]', '#ff0000')
        self.paint(page, lambda: page.click('[data-is="apply"]'))
        self.assertEqual((self.scene(page)['layers'][0]['text'], self.scene(page)['layers'][0]['fill']), ('Changed', '#ff0000'))
        before = self.scene(page)
        page.fill('[data-is="w"]', '0')
        page.dispatch_event('[data-is="w"]', 'change')
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "サイズが不正です"')
        self.assertEqual((self.scene(page), self.data(page, 'error')), (before, '1'))
        page.fill('[data-is="rotation"]', '999')
        page.dispatch_event('[data-is="rotation"]', 'change')
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "角度または不透明度が不正です"')
        self.assertEqual(self.scene(page), before)

    def test_arrow_clock_and_heatmap_settings(self):
        page = self.page()
        self.blank(page)
        self.tool(page, 'arrow')
        self.press(page, 100, 100)
        self.assertEqual(page.input_value('[data-is="arrowstyle"]'), 'beginner')
        self.paint(page, lambda: page.select_option('[data-is="arrowstyle"]', 'triangle'))
        self.paint(page, lambda: page.select_option('[data-is="arrowplacement"]', 'middle'))
        arrow = self.scene(page)['layers'][0]
        self.assertEqual((arrow['headStyle'], arrow['headPlacement']), ('triangle', 'middle'))
        self.tool(page, 'clock')
        self.press(page, 500, 100)
        self.paint(page, lambda: page.fill('[data-is="clock"]', '07:20') or page.dispatch_event('[data-is="clock"]', 'change'))
        clock = self.scene(page)['layers'][-1]
        self.assertEqual((clock['hour'], clock['minute'], clock['kind']), (7, 20, 'clock'))
        self.paint(page, lambda: page.click('[data-is="heatmap"]'))
        heat = self.scene(page)['layers'][-1]
        self.assertEqual((heat['kind'], heat['z'], heat['levels'], heat['labels']), ('heatmap', [[0, 1, 2, 3], [3, 2, 1, 0], [1, None, 2, 3]], 0, True))
        self.assertEqual(page.inner_text('[data-is="levelsout"]'), 'continuous')
        self.assertEqual(page.input_value('[data-is="levels"]'), '256', 'a continuous heatmap shows the slider at its far end')
        page.evaluate('() => { const l = document.querySelector("[data-is=levels]"); l.value = 4; l.dispatchEvent(new Event("change")) }')
        page.wait_for_function('() => pswbImageStudio.app.scene.layers.at(-1).levels === 4')
        self.paint(page, lambda: page.uncheck('[data-is="labels"]'))
        self.assertFalse(self.scene(page)['layers'][-1]['labels'])
        self.paint(page, lambda: page.click('[data-is="continuous"]'))
        self.assertEqual(self.scene(page)['layers'][-1]['levels'], 0)
        for text, message in (('[[1,2],[3]]', '1〜4096セルの長方形の数値行列が必要です'), ('{"data": []}', 'heatmapトレースは1つにしてください')):
            page.fill('[data-is="matrix"]', text)
            page.click('[data-is="heatmap"]')
            page.wait_for_function('m => document.querySelector("[data-is=status]").textContent === m', arg=message)
        page.fill('[data-is="matrix"]', '{nope')
        page.click('[data-is="heatmap"]')
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1" && document.querySelector("[data-is=status]").textContent.includes("JSON")')

    def test_canvas_size_background_and_the_undo_history(self):
        page = self.page()
        self.paint(page, lambda: (page.fill('[data-is="width"]', '640'), page.fill('[data-is="height"]', '480'), page.click('[data-is="resize"]')))
        scene = self.scene(page)
        self.assertEqual((scene['width'], scene['height']), (640, 480))
        self.assertEqual(page.inner_text('[data-is="size"]'), '640 × 480 px')
        self.paint(page, lambda: page.check('[data-is="transparent"]'))
        self.assertEqual(self.scene(page)['background'], 'none')
        self.paint(page, lambda: page.uncheck('[data-is="transparent"]'))
        self.assertEqual(self.scene(page)['background'], '#f8f7f2')
        page.fill('[data-is="width"]', '10')
        page.click('[data-is="resize"]')
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
        self.assertEqual(self.scene(page)['width'], 640)
        page.click('details:has([data-is="history"]) > summary')
        items = page.query_selector_all('[data-is="history"] li button')
        self.assertEqual(len(items), 4)
        self.assertTrue(items[-1].inner_text().startswith('● State 4'))
        self.paint(page, lambda: items[0].click())
        self.assertEqual(self.scene(page)['width'], 1280)
        self.assertEqual(page.get_attribute('[data-is="history"] li button', 'aria-current'), 'step')
        self.assertTrue(page.is_disabled('[data-is="undo"]'))
        self.assertFalse(page.is_disabled('[data-is="redo"]'))

    def test_a_photo_is_added_kept_exactly_and_mosaicked_from_the_original(self):
        import pysaiyanweboo as w
        page = self.page()
        self.blank(page)
        rng = random.Random(5)
        rgba = bytes(v for _ in range(16 * 12) for v in (rng.randrange(256), rng.randrange(256), rng.randrange(256), 255))
        png = studio.studio_png_encode(16, 12, rgba)
        self.paint(page, lambda: page.set_input_files('[data-is="file"]', files=[{'name': 'photo.png', 'mimeType': 'image/png', 'buffer': png}]))
        layer = self.scene(page)['layers'][0]
        self.assertEqual((layer['kind'], layer['cell'], layer['levels'], layer['sampling'], layer['mono'], layer['name']), ('image', 1, 256, 'pixelated', False, 'photo.png'))
        self.assertAlmostEqual(layer['w'] / layer['h'], 16 / 12, places=5)
        self.assertEqual(layer['w'], 1280 * 0.65 if 1280 * 0.65 < 700 else 700)
        decoded = self.pixels(base64.b64decode(layer['src'].split(',', 1)[1]))
        self.assertEqual(decoded.tobytes(), rgba, 'the page keeps every pixel')
        for cell, levels in ((4, 256), (3, 4), (128, 2)):
            page.evaluate('([cell, levels]) => { for (const [name, v] of [["cell", cell], ["levels", levels]]) { const e = document.querySelector(`[data-is=${name}]`); e.value = v; e.dispatchEvent(new Event("change")) } }', [cell, levels])
            page.wait_for_function('([cell, levels]) => { const l = pswbImageStudio.app.scene.layers[0]; return l.cell === cell && l.levels === levels }', arg=[cell, levels])
            source = page.evaluate('async () => { const s = pswbImageStudio.app.scene; return (await pswbImageStudio.app.imageSource(s))(s.layers[0]) }')
            got = self.pixels(base64.b64decode(source.split(',', 1)[1])).tobytes()
            self.assertEqual(got, bytes(studio.studio_mosaic_rgba(rgba, 16, 12, cell, levels)), (cell, levels))
            self.assertEqual(studio.studio_png_decode(base64.b64decode(source.split(',', 1)[1]))[2], got, 'the Python decoder reads what the browser wrote')
        self.assertEqual(self.scene(page)['layers'][0]['src'], layer['src'], 'the original is never rewritten')
        plain = page.evaluate('async src => { const s = pswbImageStudio.app.scene; s.layers[0].cell = 1; s.layers[0].levels = 256; return (await pswbImageStudio.app.imageSource(s))(s.layers[0]) }', layer['src'])
        self.assertEqual(plain, layer['src'], 'a layer that keeps every pixel passes its own image through')
        self.paint(page, lambda: page.select_option('[data-is="sampling"]', 'smooth'))
        self.assertEqual(self.scene(page)['layers'][0]['sampling'], 'smooth')
        page.set_input_files('[data-is="file"]', files=[{'name': 'x.png', 'mimeType': 'image/png', 'buffer': b'not an image at all'}])
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
        self.assertEqual(self.status(page), '画像形式またはMIME宣言が実データと一致しません')
        page.set_input_files('[data-is="file"]', files=[{'name': 'y.png', 'mimeType': 'image/jpeg', 'buffer': png}])
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "画像形式またはMIME宣言が実データと一致しません"')
        self.assertEqual(self.data(page, 'layers'), '1')

    def test_base64_text_is_added_as_an_image_and_a_bad_one_is_refused(self):
        import pysaiyanweboo as w
        page = self.page()
        self.blank(page)
        png = studio.studio_png_encode(4, 4, bytes([200, 30, 60, 255]) * 16)
        text = base64.b64encode(png).decode('ascii')
        for value in ('data:image/png;base64,' + text, text, ' \n'.join([text[:20], text[20:]])):
            self.paint(page, lambda: (page.fill('[data-is="b64in"]', value), page.click('[data-is="b64import"]')))
        layers = self.scene(page)['layers']
        self.assertEqual([l['name'] for l in layers], ['Base64画像'] * 3)
        for bad in ('', 'hello', 'data:image/gif;base64,' + text, 'data:image/png;base64,' + base64.b64encode(b'GIF89a....').decode(), text[:-2]):
            page.fill('[data-is="b64in"]', bad)
            page.click('[data-is="b64import"]')
            page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
            self.assertTrue(self.status(page).startswith('Not a PNG, JPEG or WebP image in Base64 ('), bad[:20])
            page.fill('[data-is="b64in"]', text)
            self.paint(page, lambda: page.click('[data-is="b64import"]'))
            self.assertEqual(self.data(page, 'error'), '')
            self.paint(page, lambda: page.click('[data-is="undo"]'))
        self.assertEqual(self.data(page, 'layers'), '3')

    def test_pasting_an_image_from_the_clipboard(self):
        import pysaiyanweboo as w
        page = self.page()
        self.blank(page)
        png = studio.studio_png_encode(2, 2, bytes([1, 2, 3, 255]) * 4)
        page.evaluate('''text => { Object.defineProperty(navigator, "clipboard", {configurable: true, value: {readText: async () => text}}) }''', 'data:image/png;base64,' + base64.b64encode(png).decode())
        self.paint(page, lambda: page.click('[data-is="paste"]'))
        self.assertEqual(self.scene(page)['layers'][0]['name'], 'クリップボード画像')
        page.evaluate('''() => { Object.defineProperty(navigator, "clipboard", {configurable: true, value: {readText: async () => "just words"}}) }''')
        page.click('[data-is="paste"]')
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
        self.assertEqual(self.status(page), 'The clipboard has no PNG, JPEG or WebP image, or image text.')
        self.assertEqual(self.data(page, 'layers'), '1')

    def test_png_and_base64_exports_hold_what_the_board_shows(self):
        import pysaiyanweboo as w
        page = self.page()
        scene = studio.studio_blank()
        scene.update(width=128, height=96, background='#FFFFFF')
        scene['layers'] = [{**studio.studio_base_layer('rect', 'red', 0, 0, 64, 48), 'fill': '#FF0000', 'stroke': 'none', 'strokeWidth': 0}, {**studio.studio_base_layer('rect', 'blue', 64, 48, 64, 48), 'fill': '#0000FF', 'stroke': 'none', 'strokeWidth': 0}]
        page.evaluate('async s => { await pswbImageStudio.app.replaceScene(s) }', scene)
        near = lambda a, b: all(abs(x - y) <= 2 for x, y in zip(a, b))
        for scale in (1, 2, 4):
            page.select_option('[data-is="scale"]', str(scale))
            download, data = self.download(page, '[data-is="png"]')
            self.assertEqual(download.suggested_filename, 'ironmate-image.png')
            image = self.pixels(data)
            self.assertEqual(image.size, (128 * scale, 96 * scale))
            self.assertTrue(near(image.getpixel((16 * scale, 12 * scale)), (255, 0, 0, 255)))
            self.assertTrue(near(image.getpixel((100 * scale, 80 * scale)), (0, 0, 255, 255)))
            self.assertTrue(near(image.getpixel((100 * scale, 10 * scale)), (255, 255, 255, 255)))
        page.select_option('[data-is="scale"]', '2')
        scene['background'] = 'none'
        page.evaluate('async s => { await pswbImageStudio.app.replaceScene(s) }', scene)
        scene['background'] = '#FFFFFF'
        page.evaluate('async s => { await pswbImageStudio.app.replaceScene(s) }', scene)
        edge = self.pixels(self.download(page, '[data-is="png"]')[1])
        for point, colour in (((0, 0), (255, 0, 0, 255)), ((127, 95), (255, 0, 0, 255)), ((128, 95), (255, 255, 255, 255)), ((127, 96), (255, 255, 255, 255)), ((128, 96), (0, 0, 255, 255)),
                              ((255, 191), (0, 0, 255, 255)), ((254, 190), (0, 0, 255, 255)), ((255, 0), (255, 255, 255, 255)), ((0, 191), (255, 255, 255, 255))):
            self.assertTrue(near(edge.getpixel(point), colour), (point, edge.getpixel(point), colour))
        scene['background'] = 'none'
        page.evaluate('async s => { await pswbImageStudio.app.replaceScene(s) }', scene)
        self.assertEqual(self.pixels(self.download(page, '[data-is="png"]')[1]).getpixel((200, 20)), (0, 0, 0, 0), 'a transparent background stays transparent')
        page.click('[data-is="base64"]')
        page.wait_for_function('() => document.querySelector("[data-is=b64panel]").open')
        text = page.input_value('[data-is="b64text"]')
        self.assertTrue(text.startswith('data:image/png;base64,'))
        png = base64.b64decode(text.split(',', 1)[1])
        self.assertEqual(self.pixels(png).size, (256, 192))
        self.assertEqual(studio.studio_png_payload(png)['dataUri'], text)
        self.assertIn(f'{len(png):,}', page.inner_text('[data-is="b64status"]'))
        page.select_option('[data-is="b64mode"]', 'base64')
        self.assertEqual(page.input_value('[data-is="b64text"]'), text.split(',', 1)[1])
        _, saved = self.download(page, '[data-is="b64save"]')
        self.assertEqual(saved.decode(), text.split(',', 1)[1])

    def test_json_and_workspace_files_round_trip_and_bad_files_change_nothing(self):
        import pysaiyanweboo as w
        page = self.page()
        self.blank(page)
        for tool, x in (('rect', 100), ('ellipse', 300), ('text', 500)):
            self.tool(page, tool)
            self.press(page, x, 100)
        scene = self.scene(page)
        download, data = self.download(page, '[data-is="jsonsave"]')
        self.assertEqual(download.suggested_filename, 'ironmate-scene.json')
        self.assertEqual(data.decode('utf-8'), studio.js_json(studio.studio_validate(scene), 2), 'the same text as the command line')
        self.assertEqual(page.evaluate('() => pswbImageStudio.app.dirty'), False)
        _, workspace = self.download(page, '[data-is="wssave"]')
        restored = studio.studio_workspace_history(workspace.decode('utf-8'))
        self.assertEqual((restored.index, len(restored.items), restored.current), (4, 5, scene))
        self.assertEqual(workspace.decode('utf-8'), studio.studio_workspace_text(restored))
        # open a different scene, then bring the saved history back
        other = studio.studio_demo_scene()
        self.paint(page, lambda: page.set_input_files('[data-is="jsonopen"]', files=[{'name': 's.json', 'mimeType': 'application/json', 'buffer': studio.js_json(other).encode()}]))
        self.assertEqual(self.data(page, 'layers'), '8')
        self.paint(page, lambda: page.click('[data-is="undo"]'))
        self.assertEqual(self.scene(page), scene, 'opening a file is an edit that can be undone')
        self.paint(page, lambda: page.click('[data-is="redo"]'))
        history = studio.StudioHistory(other)
        history.commit(scene)
        self.paint(page, lambda: page.set_input_files('[data-is="wsopen"]', files=[{'name': 'w.json', 'mimeType': 'application/json', 'buffer': studio.studio_workspace_text(history).encode()}]))
        self.assertEqual((self.scene(page), page.evaluate('() => [pswbImageStudio.app.history.index, pswbImageStudio.app.history.items.length]')), (scene, [1, 2]))
        before = self.scene(page)
        for field, content, message in (('jsonopen', b'{"schema": "x"}', 'シーンの形式・サイズが不正です（最大100レイヤー、4MP）'), ('jsonopen', b'{nope', None), ('wsopen', b'{"schema": "ironmate-studio-workspace/1", "items": [], "index": 0}', '作業履歴の形式が不正です'),
                                        ('wsopen', b'not json', None)):
            page.evaluate('() => { document.querySelector("#imagestudio").dataset.error = "" }')
            page.set_input_files(f'[data-is="{field}"]', files=[{'name': 'bad.json', 'mimeType': 'application/json', 'buffer': content}])
            page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
            if message:
                self.assertEqual(self.status(page), message)
            self.assertEqual(self.scene(page), before)
        page.evaluate('() => { document.querySelector("#imagestudio").dataset.error = "" }')
        page.click('details:has([data-is="history"]) > summary')
        self.paint(page, lambda: page.click('[data-is="trim"]'))
        self.assertEqual(page.evaluate('() => pswbImageStudio.app.history.items.length'), 1)
        self.assertTrue(page.evaluate('() => pswbImageStudio.app.dirty'), 'trimming is an edit of the history')
        self.assertEqual(self.scene(page), before)

    def test_unsaved_work_is_flagged_for_leaving_the_page(self):
        page = self.page()
        self.assertFalse(page.evaluate('() => pswbImageStudio.app.dirty'))
        flagged = page.evaluate('() => { const e = new Event("beforeunload", {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented }')
        self.assertFalse(flagged)
        self.paint(page, lambda: page.click('[data-is="blank"]'))
        self.assertTrue(page.evaluate('() => pswbImageStudio.app.dirty'))
        flagged = page.evaluate('() => { const e = new Event("beforeunload", {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented }')
        self.assertTrue(flagged)

    def test_every_edit_marks_the_work_unsaved_and_saving_clears_it(self):
        page = self.page()
        dirty = lambda: page.evaluate('() => pswbImageStudio.app.dirty')
        self.assertFalse(dirty())
        self.blank(page)
        self.tool(page, 'rect')
        self.press(page, 200, 200)
        self.assertTrue(dirty())
        for action in ('undo', 'redo'):
            page.click('[data-is="jsonsave"]')
            self.assertFalse(dirty())
            self.paint(page, lambda: page.click(f'[data-is="{action}"]'))
            self.assertTrue(dirty(), action)
        page.click('[data-is="jsonsave"]')
        self.tool(page, 'select')
        self.paint(page, lambda: page.mouse.click(*self.at(page, 300, 260)))
        sx, sy = self.at(page, 300, 260)
        page.mouse.move(sx, sy)
        page.mouse.down()
        page.mouse.move(sx + 30, sy + 20)
        page.mouse.up()
        page.wait_for_function('() => pswbImageStudio.app.dirty')
        page.click('[data-is="jsonsave"]')
        self.assertFalse(dirty())
        page.click('details:has([data-is="history"]) > summary')
        self.paint(page, lambda: page.click('[data-is="history"] li button'))
        self.assertTrue(dirty(), 'going to an older state is an edit too')
        page.click('[data-is="jsonsave"]')
        page.evaluate('async s => { await pswbImageStudio.app.replaceScene(s) }', self.scene(page))
        self.assertTrue(dirty())

    def test_a_layer_moves_one_place_backward_and_forward(self):
        page = self.page()
        self.blank(page)
        for i, tool in enumerate(['rect', 'ellipse', 'triangle']):
            self.tool(page, tool)
            self.press(page, 100 + 100 * i, 100)
        ids = [l['id'] for l in self.scene(page)['layers']]
        order = lambda: [l['id'] for l in self.scene(page)['layers']]
        self.paint(page, lambda: page.click('[data-is="back"]'))
        self.assertEqual(order(), [ids[0], ids[2], ids[1]])
        self.paint(page, lambda: page.click('[data-is="back"]'))
        self.assertEqual(order(), [ids[2], ids[0], ids[1]])
        self.paint(page, lambda: page.click('[data-is="back"]'))
        self.assertEqual(order(), [ids[2], ids[0], ids[1]], 'the bottom layer stays at the bottom')
        self.paint(page, lambda: page.click('[data-is="front"]'))
        self.assertEqual(order(), [ids[0], ids[2], ids[1]])
        self.paint(page, lambda: page.click('[data-is="front"]'))
        self.paint(page, lambda: page.click('[data-is="front"]'))
        self.assertEqual(order(), [ids[0], ids[1], ids[2]], 'the top layer stays at the top')

    def test_an_image_that_is_too_large_to_draw_is_reported_in_the_status_line(self):
        import pysaiyanweboo as w
        page = self.page()
        self.blank(page)
        def attempt(png, cell):
            src = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
            scene = studio.studio_blank()
            scene['layers'] = [studio.studio_image_layer(src, 1, 1, 'img', 1280)]
            page.evaluate('async s => { await pswbImageStudio.app.replaceScene(s) }', scene)
            self.paint(page, lambda: page.mouse.click(*self.at(page, 100, 100)))
            page.evaluate('() => { document.querySelector("#imagestudio").dataset.error = "" }')
            page.evaluate('c => { const e = document.querySelector("[data-is=cell]"); e.value = c; e.dispatchEvent(new Event("change")) }', cell)
        big = studio.studio_png_encode(2049, 2048, bytes(2049 * 2048 * 4))
        attempt(big, 2)
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
        self.assertEqual(self.status(page), '画像は4MP以下にしてください')
        fits = studio.studio_png_encode(2048, 2048, bytes(2048 * 2048 * 4))
        attempt(fits, 2)
        page.wait_for_function('() => pswbImageStudio.app.scene.layers[0].cell === 2')
        page.wait_for_timeout(300)
        self.assertEqual(self.data(page, 'error'), '', '4 MP exactly is drawn')

    def test_files_of_exactly_32_mib_are_read_and_one_byte_more_is_refused(self):
        import pysaiyanweboo as w
        limit = 32 * 1024 * 1024
        page = self.page()
        self.blank(page)
        png = bytes([137, 80, 78, 71, 13, 10, 26, 10])
        self.upload(page, '[data-is="file"]', 'big.png', png + bytes(limit - 8))
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
        self.assertEqual(self.status(page), '画像を読み込めません', 'exactly 32 MiB is read, and then cannot be decoded')
        page.evaluate('() => { document.querySelector("#imagestudio").dataset.error = "" }')
        self.upload(page, '[data-is="file"]', 'big.png', png + bytes(limit - 7))
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "画像は32MiB以下にしてください"')
        page.evaluate('() => { document.querySelector("#imagestudio").dataset.error = "" }')
        page.evaluate('() => { document.querySelector("[data-is=status]").textContent = "" }')
        self.upload(page, '[data-is="file"]', 'empty.png', b'')
        page.wait_for_function('() => document.querySelector("#imagestudio").dataset.error === "1"')
        self.assertEqual(self.status(page), '画像は32MiB以下にしてください', 'an empty file is refused with the same words')
        scene_text = studio.js_json(studio.studio_demo_scene())
        padded = scene_text + ' ' * (20000000 - len(scene_text.encode('utf-8')))
        self.paint(page, lambda: self.upload(page, '[data-is="jsonopen"]', 's.json', padded.encode('utf-8')))
        self.assertEqual(self.data(page, 'layers'), '8', 'a scene file of exactly 20,000,000 bytes is read')
        self.upload(page, '[data-is="jsonopen"]', 's.json', (padded + ' ').encode('utf-8'))
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "JSONは20MB以下にしてください"')
        history = studio.StudioHistory(studio.studio_blank())
        text = studio.studio_workspace_text(history)
        fits = text + ' ' * (limit - len(text.encode('utf-8')))
        self.paint(page, lambda: self.upload(page, '[data-is="wsopen"]', 'w.json', fits.encode('utf-8')))
        self.assertEqual(self.status(page), 'Restored the history')
        self.upload(page, '[data-is="wsopen"]', 'w.json', (fits + ' ').encode('utf-8'))
        page.wait_for_function('() => document.querySelector("[data-is=status]").textContent === "作業履歴は32MiB以下にしてください"')

    def test_trimming_the_history_asks_first_and_the_heading_names_the_layer(self):
        page = self.page(accept=False)
        self.blank(page)
        self.assertEqual(page.inner_text('[data-is="selection"]'), 'Select a layer')
        self.assertTrue(page.is_checked('[data-is="labels"]') and page.is_disabled('[data-is="labels"]'))
        self.tool(page, 'rect')
        self.press(page, 200, 200)
        self.assertEqual(page.inner_text('[data-is="selection"]'), '四角')
        self.assertTrue(page.is_checked('[data-is="labels"]'), 'the number labels box stays ticked for a layer without labels')
        before = page.evaluate('() => pswbImageStudio.app.history.items.length')
        page.click('details:has([data-is="history"]) > summary')
        page.click('[data-is="trim"]')
        page.wait_for_timeout(200)
        self.assertEqual(page.evaluate('() => pswbImageStudio.app.history.items.length'), before, 'a dismissed question keeps the history')
        accepting = self.page()
        self.blank(accepting)
        accepting.click('details:has([data-is="history"]) > summary')
        self.paint(accepting, lambda: accepting.click('[data-is="trim"]'))
        self.assertEqual(accepting.evaluate('() => pswbImageStudio.app.history.items.length'), 1)

    def test_the_examples_and_text_measuring(self):
        import pysaiyanweboo as w
        page = self.page()
        self.paint(page, lambda: page.click('[data-is="stampdemo"]'))
        scene = self.scene(page)
        self.assertEqual(scene, json.loads(studio.js_json(studio.studio_stamp_demo_scene())))
        self.assertEqual(page.evaluate('() => pswbImageStudio.app.history.items.length'), 2)
        download, data = self.download(page, '[data-is="svg"]')
        self.assertTrue(self.same(data.decode('utf-8'), studio.studio_svg(studio.studio_stamp_demo_scene())))
        # wrapped text is measured with the installed fonts in the page and with an estimate in Python: both fit the box
        layer = {**studio.studio_text_layer('a very long line of ordinary words that should wrap', 't', 0, 0, wrap=True), 'w': 200, 'fontSize': 24}
        page.evaluate('() => pswbImageStudio.useCanvasMetrics(true)')
        lines = page.evaluate('l => pswbImageStudio.textLayout(l)[0]', layer)
        self.assertGreater(len(lines), 1)
        self.assertEqual(''.join(lines).replace(' ', ''), layer['text'].replace(' ', ''))
        self.assertTrue(all(page.evaluate('([t, l]) => pswbImageStudio.measureText(t, l)', [line, layer]) <= 200 for line in lines))

    def test_the_page_fits_a_phone(self):
        page = self.page({'width': 320, 'height': 700})
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 320)
        self.assertLessEqual(page.evaluate('Math.max(...[...document.querySelectorAll("#imagestudio *:not(svg):not(svg *)")].map(e => e.getBoundingClientRect().right))'), 320.5)
        self.assertEqual(page.evaluate('getComputedStyle(document.querySelector("[data-is=board]")).touchAction'), 'pan-y')
        self.tool(page, 'rect')
        self.assertEqual(page.evaluate('getComputedStyle(document.querySelector("[data-is=board]")).touchAction'), 'none', 'placing needs the touch for itself')


class GifOrderPointerBrowserTests(unittest.TestCase):
    """gif_maker_document (#269 idea B) in this engine (PSWB_BROWSER) on a phone (390x844, taps) and a PC (1440x900, keys): reverse and
    pingpong reorder the picked images, and one pointer overlay — a preset arrow, a callout with words, a finger emoji or the visitor's
    own picture — lands with its hotspot on X %, Y % of every frame. Pillow decodes what the page made."""

    COLOURS = [(198, 40, 40), (46, 125, 50), (21, 101, 192)]

    def test_order_and_pointer_overlay_reach_the_gif_at_both_sizes(self):
        import io
        import tempfile
        from PIL import Image, ImageSequence
        from pswlib.gif import gif_maker_document
        near = lambda pixel, rgb, tolerance=40: sum(abs(a - b) for a, b in zip(pixel, rgb)) < tolerance  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
            pngs = []
            for name, colour in zip(('red', 'green', 'blue'), self.COLOURS):
                Image.new('RGB', (320, 240), colour).save(Path(tmp, f'{name}.png'))
                pngs.append(str(Path(tmp, f'{name}.png')))
            Image.new('RGB', (30, 30), (255, 0, 255)).save(Path(tmp, 'own.png'))
            origin = self.enterContext(serve_pages({'gif.html': gif_maker_document()}))
            browser = browser_engine(playwright).launch()
            try:
                for viewport, touch in (({'width': 390, 'height': 844}, True), ({'width': 1440, 'height': 900}, False)):
                    with self.subTest(viewport=viewport):
                        page = browser.new_page(viewport=viewport, has_touch=touch)
                        errors = []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.goto(origin + '/gif.html')
                        page.set_input_files('#gif-files', pngs)
                        page.select_option('#gif-size', '320x240')
                        page.select_option('#gif-delay', '200')
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)

                        def make(order, pointer, x=50, y=50, label=None, named=False):
                            page.select_option('#gif-order', order)
                            page.select_option('#gif-pointer', pointer)
                            page.fill('#gif-pointer-x', str(x))
                            page.fill('#gif-pointer-y', str(y))
                            if label is not None:
                                page.fill('#gif-pointer-label', label)
                            page.set_checked('#gif-names', named)
                            page.evaluate("document.querySelector('#gif-status').textContent = ''")
                            if touch:
                                page.locator('#gif-make').tap()
                            else:
                                page.locator('#gif-make').focus()
                                page.keyboard.press('Enter')
                            expect(page.locator('#gif-status')).to_contain_text('✅ 3枚')
                            data = base64.b64decode(page.evaluate("""async () => { const r = await fetch(document.querySelector('#gif-preview').src);
                                const b = new Uint8Array(await r.arrayBuffer()); let s = ''; for (const c of b) s += String.fromCharCode(c); return btoa(s) }"""))
                            image = Image.open(io.BytesIO(data))
                            self.assertEqual(image.size, (320, 272 if named else 240))
                            return [frame.convert('RGB') for frame in ImageSequence.Iterator(image)]

                        def colours(frames, at=(300, 220)):
                            return [next(i for i, c in enumerate(self.COLOURS) if near(f.getpixel(at), c)) for f in frames]

                        frames = make('reverse', 'none')
                        self.assertEqual(colours(frames), [2, 1, 0])                                    # ◀ backwards
                        self.assertTrue(all(near(f.getpixel((80, 60)), self.COLOURS[i]) for f, i in zip(frames, [2, 1, 0])))   # no pointer
                        frames = make('pingpong', 'arrow', 25, 25)
                        self.assertEqual(colours(frames), [0, 1, 2, 1])                                 # 🔁 there and back
                        for frame in frames:                                                             # the arrow's tip on (80, 60) in every frame
                            self.assertTrue(near(frame.getpixel((94, 74)), (255, 111, 0)), frame.getpixel((94, 74)))
                            self.assertFalse(near(frame.getpixel((76, 56)), (255, 111, 0)))
                            self.assertTrue(near(frame.getpixel((116, 76)), self.COLOURS[colours([frame])[0]]))   # a sixth of the picture tall, no more
                        frames = make('forward', 'callout', 20, 80, label='ここをタップしてね')
                        self.assertEqual(colours(frames, (300, 20)), [0, 1, 2])
                        for frame in frames:                                                             # the callout's tail tip on (64, 192), its box above right,
                            for spot in ((70, 158), (170, 158)):                                         # as wide as its words
                                self.assertTrue(near(frame.getpixel(spot), (38, 50, 56)), (spot, frame.getpixel(spot)))
                            self.assertFalse(near(frame.getpixel((60, 158)), (38, 50, 56)))
                            self.assertFalse(near(frame.getpixel((190, 158)), (38, 50, 56)))
                        forward, backward = make('forward', 'none', named=True), make('reverse', 'none', named=True)
                        caption = lambda frame: frame.crop((0, 0, 320, 32)).tobytes()  # noqa: E731
                        self.assertEqual(caption(backward[0]), caption(forward[2]))                     # each caption names its own picture ...
                        self.assertNotEqual(caption(backward[0]), caption(forward[0]))                 # ... in the new order too
                        frames = make('forward', 'finger', 75, 50)
                        box = [frames[0].getpixel((x, y)) for x in range(236, 276) for y in range(120, 160)]
                        self.assertGreater(sum(not near(p, self.COLOURS[0]) for p in box), 20)       # something drawn at the hotspot (emoji or fallback)
                        self.assertTrue(near(frames[0].getpixel((40, 120)), self.COLOURS[0]))
                        page.select_option('#gif-pointer', 'custom')
                        page.locator('#gif-make').click()
                        expect(page.locator('#gif-status')).to_have_text('🖼 指し示す画像を選んでください')   # 🖼 needs a picture first
                        page.set_input_files('#gif-pointer-file', str(Path(tmp, 'own.png')))
                        frames = make('forward', 'custom', 50, 50)
                        for frame, colour in zip(frames, self.COLOURS):                               # the visitor's picture, top left on the centre
                            self.assertTrue(near(frame.getpixel((175, 135)), (255, 0, 255)), frame.getpixel((175, 135)))
                            self.assertTrue(near(frame.getpixel((155, 115)), colour))
                        self.assertEqual(errors, [])
                        page.close()
            finally:
                browser.close()

    def test_a_pointer_asset_comes_from_a_preset_svg_image_or_text_and_says_what_is_wrong(self):
        from pswlib.gif import gif_recorder_document
        origin = self.enterContext(serve_pages({'rec.html': gif_recorder_document()}))
        with sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                page = browser.new_page()
                page.goto(origin + '/rec.html')
                got = page.evaluate("""async () => {
                    const G = UiGif, error = async f => { try { await f(); return null } catch (e) { return e.message } };
                    const svg = await G.pointerAsset({svg: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10"><rect width="20" height="10" fill="red"/></svg>', size: 30});
                    const text = await G.pointerAsset({text: 7});
                    const c = Object.assign(document.createElement('canvas'), {width: 4, height: 4});
                    const plain = await G.pointerAsset({image: c, hotspot: [0.5, 0.5], x: 0, y: 0});
                    const own = await G.pointerAsset({preset: 'arrow', hotspot: [1, 1]}), bare = await G.pointerAsset({text: 'x'});
                    const red = '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10"><rect width="20" height="10" fill="#f00"/></svg>';
                    const at = (d, x, y) => Array.from(d.data.slice((y * d.width + x) * 4, (y * d.width + x) * 4 + 3)).join();
                    const small = new G.Composer({width: 40, height: 20, caption: 0});   // a 4x4 picture sits at (18, 8): ox, oy count
                    const right = small.frame(c, {pointer: await G.pointerAsset({svg: red, size: 10, hotspot: [1, 0]})});
                    const wide = small.frame(c, {pointer: await G.pointerAsset({svg: red, size: 6, x: 0, y: 0})});
                    const captioned = new G.Composer({width: 40, height: 20, caption: 10});
                    const clipped = captioned.frame(c, {pointer: await G.pointerAsset({svg: red, size: 20, hotspot: [0, 1], x: 0, y: 0})});
                    const pixels = {left: at(right, 2, 15), beyond: at(right, 25, 15), wide: at(wide, 27, 9), caption: at(clipped, 20, 5)};
                    const blob = await G.pointerAsset({image: await new Promise(r => c.toBlob(r))});
                    const again = await G.pointerAsset(plain);
                    const finger = await G.pointerAsset('finger');
                    const callouts = [(await G.pointerAsset('callout')).image.width, (await G.pointerAsset({preset: 'callout', label: '<&"x'})).image.width];
                    const rec = new G.Recorder({width: 40, height: 20, caption: 0});
                    const png = c.toDataURL('image/png').split(',')[1];
                    await rec.add([{png, pointer: {svg: '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8" fill="#00f"/></svg>', size: 8, x: 0.5, y: 0.5}}]);
                    const comp = rec.composer.frame(c, {pointer: svg});
                    return {svg: [svg.image.width, svg.text, svg.size, svg.hotspot, svg.x, svg.y], text: text.text, plain: [plain.image === c, plain.hotspot, plain.x, plain.y],
                            blob: blob.image instanceof ImageBitmap, again: again.image === c, finger: [finger.text, finger.hotspot, finger.image],
                            stored: rec.encoder.frames.length, wide: comp.width, callouts, pixels, own: own.hotspot, bare: [bare.size, bare.text],
                            orders: [await error(() => G.frameOrder(-1)), await error(() => G.frameOrder(2, 'x')), G.frameOrder(3, 'pingpong')],
                            errors: [await error(() => G.pointerAsset('laser')), await error(() => G.pointerAsset({})), await error(() => G.pointerAsset({text: ''})), await error(() => G.pointerAsset({svg: 'not svg'}))]};
                }""")
            finally:
                browser.close()
        self.assertEqual(got['svg'], [20, '', 30, [0, 0], 0.5, 0.5])
        self.assertEqual((got['text'], got['plain'], got['blob'], got['again']), ('7', [True, [0.5, 0.5], 0, 0], True, True))
        self.assertEqual((got['own'], got['bare']), ([1, 1], [48, 'x']))                       # a preset's hotspot can be moved; 48 px by default
        self.assertEqual(got['pixels']['left'], '255,0,0')                                       # hotspot [1, 0]: drawn left of (20, 10) ...
        self.assertNotEqual(got['pixels']['beyond'], '255,0,0')                                  # ... not right of it
        self.assertEqual(got['pixels']['wide'], '255,0,0')                                       # 20x10 at 6 px tall is 12 px wide, from (18, 8)
        self.assertNotEqual(got['pixels']['caption'], '255,0,0')                                 # it never covers the caption
        self.assertEqual(got['finger'], ['👆', [0.4, 0], None])
        self.assertEqual((got['stored'], got['wide'], got['callouts']), (1, 40, [64, 96]))      # escaped words still load and size the box
        self.assertEqual(got['orders'], ['frameOrder needs a frame count', 'unknown frame order: x', [0, 1, 2, 1]])
        self.assertEqual(got['errors'], ['unknown pointer preset: laser', 'a pointer needs an image, an SVG, a text or a preset', 'a pointer needs an image, an SVG, a text or a preset', 'the pointer SVG did not load'])


class GifBrowserTests(unittest.TestCase):
    """gif.js in this engine (PSWB_BROWSER): the browser decodes, fits, captions, patches and zooms screenshots on a canvas,
    the encoder writes one GIF89a, and both this browser and Pillow (an independent decoder) read it back."""

    def test_gif_maker_imports_composited_frames_with_their_own_durations(self):
        import io
        from PIL import Image, ImageDraw
        from pswlib.gif import gif_maker_document

        source = []
        for color, rect in (("red", (0, 0, 15, 15)), ("green", (4, 4, 7, 7)), ("blue", (8, 8, 11, 11))):
            image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
            ImageDraw.Draw(image).rectangle(rect, fill=color)
            source.append(image)
        raw = io.BytesIO()
        source[0].save(raw, format="GIF", save_all=True, append_images=source[1:],
                       duration=[100, 250, 400], disposal=[1, 3, 2], loop=0, optimize=True)
        still = io.BytesIO()
        Image.new("RGB", (16, 16), "black").save(still, format="PNG")
        expected = []
        with Image.open(io.BytesIO(raw.getvalue())) as image:
            for index in range(image.n_frames):
                image.seek(index)
                expected.append(image.convert("RGBA"))
        self.assertEqual(len(expected), 3)
        expected.append(Image.new("RGBA", (16, 16), "black"))
        durations = [100, 250, 400, 200]
        rendered = []
        for image in expected:
            bg = Image.new("RGBA", (320, 240), "#eceff1")
            bg.alpha_composite(image, (152, 112))
            rendered.append(bg.convert("RGB").tobytes())

        origin = self.enterContext(serve_pages({"gif.html": gif_maker_document()}))
        with sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    page = browser.new_page(viewport={"width": width, "height": 800})
                    page.goto(origin + "/gif.html")
                    supported = page.evaluate("async () => typeof ImageDecoder === 'function' && await ImageDecoder.isTypeSupported('image/gif')")
                    page.set_input_files("#gif-files", [
                        {"name": "clip.gif", "mimeType": "image/gif", "buffer": raw.getvalue()},
                        {"name": "still.png", "mimeType": "image/png", "buffer": still.getvalue()}])
                    page.select_option("#gif-size", "320x240")
                    page.select_option("#gif-delay", "200")
                    if browser.browser_type.name == "chromium":
                        self.assertTrue(supported, "Chromium secure-context GIF decoder required for this regression")
                    if supported:
                        for order, indices in (("forward", [0, 1, 2, 3]), ("reverse", [3, 2, 1, 0]),
                                               ("pingpong", [0, 1, 2, 3, 2, 1])):
                            page.select_option("#gif-order", order)
                            page.locator("#gif-make").click()
                            expect(page.locator("#gif-status")).to_contain_text("✅ 2枚 · 🎞 4")
                            data = base64.b64decode(page.evaluate("""async () => {
                                const r=await fetch(document.querySelector('#gif-preview').src);
                                const b=new Uint8Array(await r.arrayBuffer());let s='';for(const c of b)s+=String.fromCharCode(c);
                                return btoa(s);
                            }"""))
                            with Image.open(io.BytesIO(data)) as output:
                                self.assertEqual(output.n_frames, len(indices))
                                for k, index in enumerate(indices):
                                    output.seek(k)
                                    self.assertEqual(output.info["duration"], durations[index])
                                    self.assertEqual(output.convert("RGB").tobytes(), rendered[index])
                        page.evaluate("window.ImageDecoder = undefined")
                    page.locator("#gif-make").click()
                    expect(page.locator("#gif-status")).to_contain_text("GIF frame decoding is not supported")
                    expect(page.locator("#gif-preview")).to_be_hidden()
                    expect(page.locator("#gif-save")).to_be_hidden()
                    page.close()
            finally:
                browser.close()

    def test_gif_maker_readable_labels_fit_and_control_native_output(self):
        """The labelled variant shares the actual browser encoder, including its original save link."""
        import io
        from PIL import Image, ImageSequence
        from pswlib.gif import gif_maker_document
        data = []
        for name, colour in (("red.png", "red"), ("blue.png", "blue")):
            picture = io.BytesIO(); Image.new("RGB", (16, 16), colour).save(picture, format="PNG")
            data.append({"name": name, "mimeType": "image/png", "buffer": picture.getvalue()})
        origin = self.enterContext(serve_pages({"classic.html": gif_maker_document(), "text.html": gif_maker_document(text_labels=True)}))
        with sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                for width in (320, 1280):
                    for theme in ("light", "dark"):
                        with self.subTest(width=width, theme=theme):
                            page = browser.new_page(viewport={"width": width, "height": 760}, color_scheme=theme)
                            outputs = []
                            for variant in ("classic", "text"):
                                page.goto(origin + "/" + variant + ".html")
                                if variant == "text":
                                    for name, control, role in (("📐 サイズ", "size", "combobox"), ("⏱ 間隔", "delay", "combobox"), ("🔁 再生順", "order", "combobox"), ("👆 ポインタ", "pointer", "combobox"), ("X 横位置 %", "pointer-x", "spinbutton"), ("Y 縦位置 %", "pointer-y", "spinbutton"), ("💬 吹き出し", "pointer-label", "textbox")):
                                        self.assertEqual(page.get_by_role(role, name=name, exact=True).get_attribute("id"), "gif-" + control)
                                    page.get_by_role("combobox", name="📐 サイズ", exact=True).focus()
                                    page.keyboard.press("Tab")
                                    expect(page.get_by_role("combobox", name="⏱ 間隔", exact=True)).to_be_focused()
                                overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                                self.assertLessEqual(overflow, 0, f"{variant}: " + str(page.evaluate("""() =>
                                    [...document.querySelectorAll('[data-ui-gif-controls] label, [data-ui-gif-controls] input, [data-ui-gif-controls] select')]
                                    .map(e=>({id:e.id||e.tagName,left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right,scroll:e.scrollWidth,client:e.clientWidth}))
                                    .filter(e=>e.right>innerWidth||e.scroll>e.client)""")))
                                page.set_input_files("#gif-files", data)
                                page.select_option("#gif-size", "320x240")
                                page.select_option("#gif-delay", "400")
                                page.select_option("#gif-order", "reverse")
                                page.locator("#gif-make").click()
                                expect(page.locator("#gif-status")).to_contain_text("✅ 2枚")
                                with page.expect_download() as download:
                                    page.locator("#gif-save").click()
                                content = Path(download.value.path()).read_bytes()
                                self.assertTrue(content.startswith(b"GIF89a"))
                                self.assertEqual(download.value.suggested_filename, "gif.gif")
                                image = Image.open(io.BytesIO(content))
                                self.assertEqual((image.size, image.info.get("loop")), ((320, 240), 0))
                                self.assertEqual(len(list(ImageSequence.Iterator(image))), 2)
                                outputs.append(content)
                            self.assertEqual(outputs[0], outputs[1])
                            page.close()
            finally:
                browser.close()

    def test_the_gif_maker_turns_picked_images_into_one_looping_gif(self):
        """🎞 gif_maker_document: two picked PNGs (one size, one delay, file names as captions) → one GIF89a in the page, ⬇ saved.
        ``PSWB_GIFS`` keeps page-gif-maker.gif of it."""
        import io
        import tempfile
        from PIL import Image, ImageSequence
        from pswlib.gif import gif_maker_document
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
            pngs = []
            for name, colour in (("red", (198, 40, 40)), ("blue", (21, 101, 192))):
                path = Path(tmp, f"{name}.png")
                Image.new("RGB", (64, 48), colour).save(path)
                pngs.append(str(path))
            origin = self.enterContext(serve_pages({'gif.html': gif_maker_document()}))
            browser = browser_engine(playwright).launch()
            try:
                page = browser.new_page(viewport={'width': 392, 'height': 760})
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(origin + '/gif.html')
                for width in (320, 1280):
                    page.set_viewport_size({"width": width, "height": 760})
                    controls = page.locator("[data-ui-gif-controls]").bounding_box()
                    result = page.locator("[data-ui-gif-result]").bounding_box()
                    self.assertTrue(controls and result)
                    if width == 1280:
                        self.assertGreaterEqual(result["x"] + 1, controls["x"] + controls["width"])
                    else:
                        self.assertGreaterEqual(result["y"] + 1, controls["y"] + controls["height"])
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                page.set_viewport_size({"width": 392, "height": 760})
                cam = gif_recorder.GifCamera(page)
                page.locator('#gif-make').click()
                expect(page.locator('#gif-status')).to_have_text('📂 画像を選んでください')
                page.set_input_files('#gif-files', pngs)
                expect(page.locator('#gif-status')).to_have_text('🖼 2枚')
                page.select_option('#gif-size', '320x240')
                page.select_option('#gif-delay', '400')
                page.check('#gif-names')
                cam.hold(400)
                page.locator('#gif-make').click()
                expect(page.locator('#gif-status')).to_contain_text('✅ 2枚')
                expect(page.locator('#gif-preview')).to_be_visible()
                expect(page.locator('#gif-save')).to_be_visible()
                cam.hold(800)
                with page.expect_download() as download:
                    page.locator('#gif-save').click()
                data = Path(download.value.path()).read_bytes()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                if os.environ.get('PSWB_GIFS'):
                    gif_recorder.gif_targets_from(os.environ['PSWB_GIFS'], ['page-gif-maker'])['page-gif-maker'].write_bytes(gif_recorder.encode_gif(cam.shots))
            finally:
                browser.close()
        self.assertEqual(errors, [])
        self.assertEqual(download.value.suggested_filename, 'gif.gif')
        image = Image.open(io.BytesIO(data))
        self.assertTrue(data.startswith(b'GIF89a'))
        self.assertEqual((image.size, image.info.get('loop')), ((320, 272), 0))              # 240 + the 32 px caption
        frames = list(ImageSequence.Iterator(image))
        self.assertEqual((len(frames), frames[0].info.get('duration')), (2, 400))

    def test_recorder_builds_a_gif_every_decoder_opens(self):
        import io
        from PIL import Image, ImageSequence
        from pswlib.gif import gif_recorder_document
        near = lambda pixel, rgb, tolerance=24: sum(abs(a - b) for a, b in zip(pixel, rgb)) < tolerance  # noqa: E731
        with sync_playwright() as playwright:
            browser = browser_engine(playwright).launch()
            try:
                shot = browser.new_page(viewport={'width': 400, 'height': 300})
                shot.set_content("<body style='margin:0;background:#fff'><div id=a style='position:absolute;left:40px;top:40px;width:120px;height:80px;background:#1565c0'></div>"
                                 "<div id=b style='position:absolute;left:240px;top:160px;width:60px;height:60px;background:#2e7d32'></div></body>")
                first = shot.screenshot(type='png')
                shot.evaluate("document.getElementById('b').style.background = '#c62828'")
                second = shot.screenshot(type='png')
                patch = shot.screenshot(type='png', clip={'x': 240, 'y': 160, 'width': 60, 'height': 60})
                box = shot.locator('#a').bounding_box()
                page = browser.new_page()
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.set_content(gif_recorder_document())
                b64 = lambda data: base64.b64encode(data).decode('ascii')  # noqa: E731
                stats = page.evaluate("""async items => {
                    window.rec = new UiGif.Recorder({width: 200, height: 150, caption: 24});
                    return rec.add(items);
                }""", [{'png': b64(first), 'cssWidth': 400, 'caption': '✅ one', 'delay': 500},
                       {'caption': '✅ same picture, new caption', 'delay': 300},
                       {'png': b64(second), 'cssWidth': 400, 'caption': '✅ two', 'delay': 400},
                       {'patch': {'png': b64(patch), 'x': 240, 'y': 160}, 'caption': '⏺ patch', 'delay': 100, 'group': 1},
                       {'zoom': box, 'caption': '🔍 #a', 'steps': 4, 'ms': 400, 'hold': 800, 'ok': False}])
                result = page.evaluate("() => rec.encodeBase64({comment: 'pysaiyanweboo gif.js browser test'})")
                gif = base64.b64decode(result['gif'])
                evidence = ROOT / 'build' / 'platform' / 'gif-evidence'                     # platform-matrix.yml uploads it
                evidence.mkdir(parents=True, exist_ok=True)
                (evidence / 'gif-recorder.gif').write_bytes(gif)
                opened = page.evaluate("""async src => {
                    const img = new Image(); img.src = src; await img.decode();
                    const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
                    const g = c.getContext('2d'); g.drawImage(img, 0, 0);
                    return {w: img.naturalWidth, h: img.naturalHeight, caption: Array.from(g.getImageData(190, 2, 1, 1).data)};
                }""", 'data:image/gif;base64,' + result['gif'])
            finally:
                browser.close()
        self.assertEqual(errors, [])
        self.assertEqual((stats['images'], stats['reused'], stats['patches'], stats['synthesized']), (2, 2, 1, 3))   # the repeat and the zoom reuse a screenshot
        report = result['report']
        self.assertEqual(report['bytes'], len(gif))
        self.assertTrue(gif.startswith(b'GIF89a') and gif.endswith(b';') and report['colors'] <= 255)
        self.assertEqual((opened['w'], opened['h']), (200, 174))                        # this browser opens it
        self.assertTrue(near(opened['caption'], (0x1b, 0x5e, 0x20)), opened['caption'])
        image = Image.open(io.BytesIO(gif))                                              # and so does Pillow
        self.assertEqual(image.info.get('loop'), 0)
        durations = [f.info.get('duration', 0) for f in ImageSequence.Iterator(image)]
        frames = [f.convert('RGB') for f in ImageSequence.Iterator(Image.open(io.BytesIO(gif)))]
        self.assertEqual(len(frames), report['frames'])
        self.assertGreaterEqual(min(durations), 20)
        self.assertTrue(near(frames[0].getpixel((50, 24 + 40)), (0x15, 0x65, 0xc0)))   # 400x300 fitted into 200x150
        self.assertTrue(near(frames[2].getpixel((135, 24 + 95)), (0xc6, 0x28, 0x28)))   # frame 1 changed only its caption
        last = frames[-1]
        self.assertTrue(near(last.getpixel((2, 2)), (0xb7, 0x1c, 0x1c)))               # ok False: red caption
        pixels = [last.getpixel((x, y)) for x in range(200) for y in range(24, 174)]
        self.assertGreater(sum(near(p, (0x15, 0x65, 0xc0)) for p in pixels), 200 * 150 // 4)   # zoomed in: #a fills the frame
        self.assertGreater(sum(near(p, (0xff, 0x6f, 0x00), 48) for p in pixels), 100)          # and is outlined


# ═══ 📐 layout presets ════════════════════════════════════════════════════════════════════════════════════
#
# Choosing a layout preset re-lays the viewer at once (no reload, no JavaScript), and the
# sweep clicks every preset at every width: several presets may pass, a broken one is caught.
# Invoked explicitly by the browser CI job; missing Playwright/browser is an error.

PAGES = sitelib.example_data("flutter-pages")
LAYOUT_SPEC = sitelib.example_data("layout-presets")
# A preset meant to break on phones: tiles wider than the screen.
BROKEN = {**LAYOUT_SPEC, "presets": LAYOUT_SPEC["presets"] + [{"id": "poster", "label": "Poster",
          "vars": {"--ui-matrix-col": "480px", "--ui-matrix-gap": "8px", "--ui-matrix-pad": "8px"}}]}
REPORT = {"schema": "btk-browser-matrix/1", "reference": "Linux-chromium-desktop",
          "pages": [p["adapter"] for p in PAGES["pages"]],
          "envs": ["Linux-chromium-desktop", "Windows-firefox-desktop", "macOS-webkit-iphone", "Linux-webkit-desktop"],
          "cells": []}


def _viewer_html(layouts, candidates=None):
    styles = "\n".join(sourceslib.css_source(n) for n in ("tokens.css", "base.css", "components.css", "matrix.css", "themes/github-like.css"))
    css = f"<style>{styles}</style><style>{themelib.layout_presets_css(layouts)}</style>"
    switch = themelib.layout_switch_html(layouts, candidates, legend="Tile layout")
    tiles = "".join(f"<li><strong>{env}</strong><br>no screenshot</li>" for env in REPORT["envs"])
    sections = "".join(f'<section id="{r["route"]}" class="ui-panel"><ul class="ui-matrix-tiles">{tiles}</ul></section>' for r in PAGES["pages"])
    return ('<!doctype html>\n<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Browser matrix</title>' + css + '</head><body data-ui-theme="github-like"><main class="ui-page ui-matrix-page">'
            + partslib.route_links([{k: r[k] for k in ("route", "key", "label") if r.get(k)} for r in PAGES["pages"]], label="Pages")
            + switch + '<div class="ui-matrix">' + sections + "</div></main></body></html>\n")


class LayoutPresetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.page = Path(self.tmp.name) / "viewer.html"
        self.page.write_text(_viewer_html(BROKEN), encoding="utf-8")

    def test_switching_relays_live_without_reload(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(self.page.as_uri() + "#/hub")
            page.evaluate("window.__marker = 'same document'")
            column = "() => getComputedStyle(document.querySelector('#\\\\/hub .ui-matrix-tiles')).gridTemplateColumns.split(' ').length"
            before = page.evaluate(column)
            page.get_by_label("Wide").check()
            wide = page.evaluate(column)
            page.get_by_label("Compact").check()
            compact = page.evaluate(column)
            self.assertEqual(page.evaluate("window.__marker"), "same document")  # no reload happened
            self.assertTrue(compact > before > wide, (compact, before, wide))
            browser.close()

    def test_sweep_keeps_every_passing_preset_and_catches_the_broken_one(self):
        result = layout_presets.sweep(self.page.as_uri(), BROKEN, [320, 384, 1280], items=".ui-matrix-tiles li")
        self.assertEqual(result["schema"], "pswb-layout-candidates/1")
        self.assertTrue(result["every_width_has_a_candidate"])
        self.assertGreaterEqual(len(result["by_width"]["1280"]), 2)  # several presets may pass
        self.assertIn("poster", result["by_width"]["1280"])
        self.assertEqual(result["presets"]["poster"]["failed"], [320, 384])
        self.assertTrue(all(o["items"] > 0 for o in result["observations"]))
        labelled = _viewer_html(BROKEN, candidates=result)
        self.assertIn("ok at 1280px; check at 320px, 384px", labelled)

    def assert_no_candidates(self, result):
        self.assertFalse(result["every_width_has_a_candidate"])
        self.assertEqual(result["by_width"], {"320": [], "1280": []})
        self.assertEqual(len(result["observations"]), 2 * len(LAYOUT_SPEC["presets"]))
        for row in result["observations"]:
            self.assertFalse(row["ok"])
            self.assertEqual(row["items"], 0)
            self.assertIn("no_items", row["failed"])
        for row in result["presets"].values():
            self.assertEqual(row, {"passed": [], "failed": [320, 1280]})

    def test_sweep_rejects_selector_without_matches(self):
        result = layout_presets.sweep(self.page.as_uri(), LAYOUT_SPEC, [320, 1280], items=".typo-no-tiles")
        self.assert_no_candidates(result)

    def test_sweep_rejects_unrendered_items(self):
        # Matching DOM nodes are insufficient when none have rendered boxes.
        self.page.write_text(self.page.read_text(encoding="utf-8").replace(
            "</head>", "<style>.ui-matrix-tiles{display:none}</style></head>"), encoding="utf-8")
        result = layout_presets.sweep(self.page.as_uri(), LAYOUT_SPEC, [320, 1280], items=".ui-matrix-tiles li")
        self.assert_no_candidates(result)

    def test_cli_returns_failure_and_writes_evidence_when_items_are_missing(self):
        out = Path(self.tmp.name) / "candidates.json"
        presets = Path(self.tmp.name) / "layout-presets.json"
        presets.write_text(json.dumps(LAYOUT_SPEC), encoding="utf-8")
        status = layout_presets.main(["sweep", str(self.page), "--presets",
                                      str(presets), "--widths", "320", "1280",
                                      "--items", ".typo-no-tiles", "--out", str(out)])
        self.assertEqual(status, 1)
        self.assert_no_candidates(json.loads(out.read_text(encoding="utf-8")))


# ═══ 🧭 route table ═══════════════════════════════════════════════════════════════════════════════════════
#
# The same generated route table navigates offline (file://) and over HTTP. Invoked
# explicitly by the browser CI job; missing Playwright/browser is an error.

HOME, MAP, SHADES = '\U0001F3E0', '\U0001F5FA\ufe0f', '\U0001F576'


def route_page_files(directory):
    # A classic script, not type=module: browsers block module scripts from file:// (origin null).
    table = [{'route': '/', 'key': HOME, 'label': 'Home'}, {'route': '/map', 'key': MAP, 'label': 'Map'},
             {'route': '/shades', 'key': SHADES}]
    body = (route_links(table) + f'<button type="button" data-ui-go="{SHADES}">go shades</button>'
            + '<script src="./js/navigation.js"></script>')
    document = pagelib.render_document(trusted_html=body)
    root = Path(directory)
    (root / 'index.html').write_text(document, encoding='utf-8')
    write_js(root)
    return root / 'index.html'


class RouteTableBrowserTests(unittest.TestCase):
    def walk(self, page, url):
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        nav = page.get_by_role('navigation', name='Pages')
        expect(nav.get_by_role('link', name=HOME + ' Home')).to_have_attribute('aria-current', 'page')
        nav.get_by_role('link', name=MAP + ' Map').click()
        expect(page).to_have_url(url.split('#')[0] + '#/map')
        expect(nav.get_by_role('link', name=MAP + ' Map')).to_have_attribute('aria-current', 'page')
        page.get_by_role('button', name='go shades').click()
        expect(page).to_have_url(url.split('#')[0] + '#/shades')
        # Both spellings of the map emoji resolve to one route.
        self.assertEqual(page.evaluate("k => pswbNavigation.bindRouteTable(window, {}).go(k)", '\U0001F5FA'), '/map')
        expect(page).to_have_url(url.split('#')[0] + '#/map')
        page.go_back()
        expect(page).to_have_url(url.split('#')[0] + '#/shades')
        expect(nav.get_by_role('link', name=MAP + ' Map')).not_to_have_attribute('aria-current', 'page')
        self.assertEqual(errors, [])

    def test_offline_file_and_http_navigate_the_same_table(self):
        with tempfile.TemporaryDirectory() as directory:
            index = route_page_files(directory)
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch()
                    try:
                        for url in (index.as_uri(), f'{origin}/index.html'):
                            with self.subTest(url=url.split(':')[0]):
                                context = browser.new_context()
                                requests = []
                                context.on('request', lambda request: requests.append(request.url))
                                self.walk(context.new_page(), url)
                                self.assertTrue(all(r.startswith(url.rsplit('/', 1)[0]) for r in requests), requests)
                                context.close()
                    finally:
                        browser.close()


# ═══ 📥 source panel ══════════════════════════════════════════════════════════════════════════════════════
#
# The generic source panel (doorlib.source_panel_html + source.js) with the Pokémon spec, offline (file://) and over HTTP: pasted JSON is read with no
# request, Fetch asks the spec's one address once (answered here by the browser's own network layer, never the live site), and every failure is a visible
# message. Invoked explicitly by the browser CI job; missing Playwright/browser is an error.

FIX = ROOT / 'tests' / 'fixtures' / 'source'
SOURCE_SPEC = parse_toon((FIX / 'pokeapi.spec.toon').read_text(encoding='utf-8'))
DITTO = (FIX / 'ditto.json').read_text(encoding='utf-8')
DITTO_MD = (FIX / 'ditto.md').read_text(encoding='utf-8')
API = 'https://pokeapi.co/api/v2/pokemon/'


def source_page_files(directory):
    # A classic script, not type=module: browsers block module scripts from file:// (origin null).
    body = '<main class="ui-page">' + doorlib.source_panel_html(SOURCE_SPEC) + '</main><script src="./js/source.js"></script>'
    root = Path(directory)
    (root / 'index.html').write_text(pagelib.render_document(trusted_html=body, css=bundled_css()), encoding='utf-8')
    write_js(root)
    return root / 'index.html'


class SourcePanelBrowserTests(unittest.TestCase):
    def walk(self, page, url):
        errors, requests = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))

        def answer(route):
            requests.append((route.request.url, route.request.headers.get('accept')))
            name = route.request.url.rsplit('/', 1)[-1]
            if name == 'ditto':
                route.fulfill(status=200, content_type='application/json', headers={'access-control-allow-origin': '*'}, body=DITTO)
            elif name == 'nope':
                route.fulfill(status=404, headers={'access-control-allow-origin': '*'}, body='Not Found')
            elif name == 'html':
                route.fulfill(status=200, content_type='text/html', headers={'access-control-allow-origin': '*'}, body='<html>')
            else:
                route.abort('failed')

        page.context.route(API + '**', answer)  # the context, so the new tab Open JSON makes is answered too
        page.goto(url)
        panel = page.locator('[data-ui-source]')
        name, text = panel.locator('[data-source-name]'), panel.locator('[data-source-text]')
        output, error, status = panel.locator('[data-source-output]'), panel.locator('[data-source-error]'), panel.locator('[data-source-status]')
        expect(output).to_be_hidden()
        expect(error).to_be_hidden()

        # Paste: no request at all.
        panel.locator('[data-source-extract]').click()
        expect(error).to_have_text('Paste the JSON first.')
        text.fill(DITTO)
        panel.locator('[data-source-extract]').click()
        expect(output).to_have_text(DITTO_MD.rstrip('\n'))
        expect(error).to_be_hidden()
        expect(status).to_contain_text('ditto (#132) — from pasted JSON')
        text.fill('{nope')
        panel.locator('[data-source-extract]').click()
        expect(error).to_have_text('source is not JSON')
        expect(output).to_be_hidden()
        self.assertEqual(requests, [])

        # Fetch: one request, JSON accepted, the same Markdown.
        name.fill('  Ditto ')
        panel.locator('[data-source-fetch]').click()
        expect(output).to_have_text(DITTO_MD.rstrip('\n'))
        expect(status).to_contain_text('fetched')
        self.assertEqual(requests, [(API + 'ditto', 'application/json')])

        # Every failure is a message, and a bad name sends nothing.
        for typed, message in (('nope', 'not found: nope'), ('html', 'source is not JSON'), ('boom', 'could not fetch')):
            name.fill(typed)
            panel.locator('[data-source-fetch]').click()
            expect(error).to_contain_text(message)
            expect(output).to_be_hidden()
        sent = len(requests)
        name.fill('no way!')
        panel.locator('[data-source-fetch]').click()
        expect(error).to_have_text(SOURCE_SPEC['missing'])
        self.assertEqual(len(requests), sent)

        # Open JSON: the spec's address in a new tab, without opener or referrer.
        name.fill('ditto')
        with page.expect_popup() as popup:
            panel.locator('[data-source-open]').click()
        popup.value.wait_for_load_state()
        self.assertEqual(popup.value.url, API + 'ditto')
        self.assertIsNone(popup.value.evaluate('window.opener'))
        popup.value.close()
        self.assertEqual(errors, [])

    def test_offline_and_http(self):
        with tempfile.TemporaryDirectory() as directory:
            index = source_page_files(directory)
            with serve_static(directory) as origin:
                with sync_playwright() as playwright:
                    browser = _KeptEngine(playwright.chromium).launch()
                    try:
                        for url in (index.as_uri(), f'{origin}/index.html'):
                            context = browser.new_context()
                            try:
                                self.walk(context.new_page(), url)
                            finally:
                                context.close()
                    finally:
                        browser.close()


# ═══ 📈 Plotly ES module supplied by MAKIMONO ═══════════════════════════════════════════════════════════
# The existing HTML mount calls the canonical renderer; browser observations stay in BTK.

class PlotlyBrowserTests(unittest.TestCase):
    TITLE = 'MAKIMONO Plotly 日本語ABC123'
    X_LABELS = ['申請A01', '審査B02']

    @classmethod
    def setUpClass(cls):
        cls.raw = PYLAB_RENDERER.read_bytes()
        cls.provider = json.loads((ROOT / 'build/browser-modules/plotly.build.json').read_text(encoding='utf-8'))
        if hashlib.sha256(cls.raw).hexdigest() != cls.provider['bundle']['sha256']:
            raise ValueError('renderer differs from the canonical build receipt')
        cls.playwright = sync_playwright().start()
        cls.browser = gif_recorder.launch_chromium(cls.playwright)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()  # the shared driver stops at exit

    def page_for(self, raw, *, fail=False, width=1280, theme='github-like'):
        from pswlib.browser import mount_html

        page = self.browser.new_page(viewport={'width': width, 'height': 600})
        self.addCleanup(page.close)
        ink = '#1f2328' if theme == 'github-like' else '#d1f7c4'
        spec = {'data': [{'type': 'scatter', 'x': [1, 2], 'y': [3, 4], 'mode': 'markers'}],
                'layout': {'title': {'text': self.TITLE, 'font': {'size': 16}},
                           'width': min(400, width - 32), 'height': 300,
                           'font': {'family': sharedlib.UI_FONT, 'size': 14, 'color': ink},
                           'paper_bgcolor': 'rgba(0,0,0,0)', 'plot_bgcolor': 'rgba(0,0,0,0)',
                           'margin': {'l': 50, 'r': 25, 't': 60, 'b': 50},
                           'xaxis': {'tickmode': 'array', 'tickvals': [1, 2], 'ticktext': self.X_LABELS}}}
        document = pagelib.render_document(trusted_html=mount_html('div', id='plot', module='./plotly.js',
                                      entry='renderFigure', args=[spec], attrs={'class': 'ui-panel'}),
                                      theme=theme, css=themelib.core_css(theme))
        def serve(route):
            if route.request.url == 'https://plotly-test.invalid/':
                route.fulfill(status=200, content_type='text/html', body=document)
            elif route.request.url == 'https://plotly-test.invalid/plotly.js':
                if fail:
                    route.abort('failed')
                else:
                    route.fulfill(status=200, content_type='application/javascript', body=raw,
                                  headers={'Access-Control-Allow-Origin': '*'})
            else:
                route.abort('blockedbyclient')
        page.route('**/*', serve)
        page.goto('https://plotly-test.invalid/', wait_until='load')
        return page

    def test_canonical_module_renders_json_without_a_global(self):
        from btklib.platform_adapter import evaluate_layout_checkpoint, layout_checkpoint
        from btklib.svg_text import observe_svg_text

        evidence = Path('build/gradio-dom/plotly-svg-text.json')
        evidence.parent.mkdir(parents=True, exist_ok=True)
        report = {'browser': self.browser.version, 'provider': self.provider,
                  'complete': False, 'cases': []}

        def save():
            evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

        save()
        for theme in ('github-like', 'modern'):
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    case = {'theme': theme, 'width': width, 'complete': False, 'observations': []}
                    report['cases'].append(case)
                    save()
                    page = self.page_for(self.raw, width=width, theme=theme)
                    page.wait_for_selector('#plot .point')
                    page.evaluate('document.fonts.ready')
                    version = page.evaluate('import("./plotly.js").then(module => module.default.version)')
                    case['plotly_version'] = version
                    self.assertIsInstance(version, str)
                    self.assertRegex(version, r'^\d+\.\d+\.\d+')
                    self.assertEqual(page.evaluate('typeof globalThis.Plotly'), 'undefined')
                    self.assertEqual(page.locator('#plot .point').count(), 2)
                    self.assertEqual(page.locator('#plot .gtitle').text_content(), self.TITLE)
                    self.assertEqual(page.locator('#plot .xtick text').all_text_contents(), self.X_LABELS)
                    data = page.locator('#plot').evaluate('e => e.data')
                    case['data'] = data
                    labels = page.locator('#plot .gtitle, #plot .xtick text, #plot .ytick text')

                    def observe(phase):
                        # Plotly's SVG layers are transparent over PSWB's opaque panel.
                        # BTK owns transformed text/paint; this consumer owns expected labels and data.
                        result = observe_svg_text(labels, background_selector='#plot',
                                                  minimum_css_px=12, minimum_contrast=4.5)
                        case['observations'].append({'phase': phase, **result})
                        save()  # Keep measured failures before assertions interrupt the case.
                        return result

                    baseline = observe('baseline')
                    self.assertEqual(baseline['status'], 'pass', baseline)
                    self.assertGreaterEqual(baseline['count'], 4, baseline)
                    title = page.locator('#plot .gtitle')
                    style = title.get_attribute('style')
                    for property_name, value, failure in (
                        ('font-size', '1px', 'font_css_px'),
                        ('fill-opacity', '0.01', 'contrast_ratio'),
                    ):
                        try:
                            title.evaluate('(e, args) => e.style.setProperty(...args)', [property_name, value])
                            broken = observe(property_name)
                            self.assertEqual(broken['status'], 'fail', broken)
                            self.assertTrue(any(failure in item['failed'] for item in broken['items']), broken)
                        finally:
                            title.evaluate('(e, style) => style === null ? e.removeAttribute("style") : e.setAttribute("style", style)', style)
                            restored = observe('restored-' + property_name)
                        self.assertEqual(restored['status'], 'pass', restored)
                        self.assertEqual([item['label'] for item in restored['items']],
                                         [item['label'] for item in baseline['items']])
                    # One geometry receipt per state, independent of the paint checks.
                    # Use fixed label identities, not a selector list inferred from the receipt.
                    selectors = ['#plot .gtitle',
                                 '#plot .xtick:nth-of-type(1) text',
                                 '#plot .xtick:nth-of-type(2) text']
                    ticks = [page.locator(selector) for selector in selectors[1:]]
                    self.assertEqual([tick.text_content() for tick in ticks], self.X_LABELS)
                    case['layout'] = {}

                    def geometry(phase):
                        receipt = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
                        case['layout'][phase] = receipt
                        save()
                        self.assertTrue(receipt['complete'], receipt)
                        self.assertEqual(receipt['unmatched'], [], receipt)
                        self.assertEqual(len(receipt['boxes']), len(selectors), receipt)
                        return receipt

                    normal_layout = geometry('baseline')
                    self.assertTrue(evaluate_layout_checkpoint(normal_layout)['ok'], normal_layout)
                    # Plotly positions ticks with transforms. Move one onto the other,
                    # without changing either label or the underlying figure data.
                    first_transform, second_transform = [tick.get_attribute('transform') for tick in ticks]
                    self.assertIsNotNone(first_transform)
                    self.assertIsNotNone(second_transform)
                    self.assertNotEqual(first_transform, second_transform)
                    try:
                        ticks[1].evaluate('(e, value) => e.setAttribute("transform", value)', first_transform)
                        overlap = geometry('tick-overlap')
                        self.assertFalse(evaluate_layout_checkpoint(overlap)['ok'], overlap)
                        self.assertTrue(any(set(w['selectors']) == set(selectors[1:])
                                            for w in overlap['overlaps']), overlap)
                    finally:
                        ticks[1].evaluate('(e, value) => e.setAttribute("transform", value)', second_transform)

                    # Clip the actual title against its own SVG viewport and move it
                    # beyond the page. Neither a paint pass nor overlap permission
                    # may turn this separate geometry fault into success.
                    original_x = title.get_attribute('x')
                    owner_style = title.evaluate('e => e.ownerSVGElement.getAttribute("style")')
                    try:
                        title.evaluate('e => {e.ownerSVGElement.style.overflow="hidden";e.setAttribute("x","-1000")}')
                        outside = geometry('title-clipped-outside')
                        self.assertTrue({"outside:" + selectors[0], "clipped:" + selectors[0]}
                                        <= set(outside['failed']), outside)
                        self.assertFalse(evaluate_layout_checkpoint(outside, allow_overlap=True)['ok'], outside)
                    finally:
                        title.evaluate('(e, a) => {const svg=e.ownerSVGElement;'
                                       'a[0] === null ? e.removeAttribute("x") : e.setAttribute("x", a[0]);'
                                       'a[1] === null ? svg.removeAttribute("style") : svg.setAttribute("style", a[1])}',
                                       [original_x, owner_style])
                    restored_layout = geometry('restored')
                    self.assertTrue(evaluate_layout_checkpoint(restored_layout)['ok'], restored_layout)
                    self.assertEqual([tick.text_content() for tick in ticks], self.X_LABELS)
                    previous_html = title.evaluate('e => e.innerHTML')
                    title_indexes = [i for i, item in enumerate(baseline['items']) if item['label'] == self.TITLE]
                    self.assertEqual(len(title_indexes), 1, baseline)
                    for phase, value in (
                        ('blank-title', '\u00a0\u3000\u00a0'),
                        ('zero-width-space-title', '\u00a0\u200b\u3000\u00a0'),
                        ('word-joiner-title', '\u00a0\u2060\u3000\u00a0'),
                    ):
                        try:
                            title.evaluate('(e, value) => e.textContent = value', value)
                            broken = observe(phase)
                            self.assertEqual(broken['status'], 'fail', broken)
                            self.assertEqual(broken['count'], baseline['count'], broken)
                            item = broken['items'][title_indexes[0]]
                            self.assertGreater(item['advance'], 0, item)
                            self.assertIn('blank_label', item['failed'], item)
                        finally:
                            title.evaluate('(e, html) => e.innerHTML = html', previous_html)
                        restored = observe('restored-' + phase)
                        self.assertEqual(restored['status'], 'pass', restored)
                        self.assertEqual([item['label'] for item in restored['items']],
                                         [item['label'] for item in baseline['items']])
                    self.assertEqual(page.locator('#plot').evaluate('e => e.data'), data)
                    self.assertEqual(page.locator('#plot .point').count(), 2)
                    case['complete'] = True
                    save()
        report['complete'] = len(report['cases']) == 4 and all(case['complete'] for case in report['cases'])
        save()

    def test_module_failure_cannot_draw_the_figure(self):
        page = self.page_for(self.raw, fail=True)
        self.assertEqual(page.evaluate('typeof Plotly'), 'undefined')
        self.assertEqual(page.locator('#plot svg').count(), 0)


class HTMLImportSampleBrowserTests(unittest.TestCase):
    def test_download_distinguishes_sample_paste_and_file(self):
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
            root = Path(tmp)
            for name, data in html_import.html_import_files().items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            origin = self.enterContext(serve_static(root))
            browser = browser_engine(playwright).launch()
            self.addCleanup(browser.close)
            page = browser.new_page(accept_downloads=True, viewport={"width": 390, "height": 840})
            page.goto(origin)

            def downloaded_input():
                button = page.locator("#download")
                expect(button).to_be_enabled()
                with page.expect_download() as info:
                    button.click()
                payload = json.loads(info.value.path().read_text(encoding="utf-8"))
                self.assertEqual(json.loads(page.locator("#provenance").inner_text())["input"], payload["input"])
                if payload["input"]["kind"] == "sample":
                    self.assertIn("HTML文書取込のサンプル", payload["extraction"]["text"])
                    self.assertIsNone(payload["snapshot"]["fetched_at"])
                return payload["input"]

            self.assertEqual(downloaded_input(), {"kind": "sample", "name": None})
            page.locator("#html-input").fill("<article><h1>Pasted</h1></article>")
            page.locator("#paste-load").click()
            self.assertEqual(downloaded_input(), {"kind": "paste", "name": None})
            page.locator("#file-input").set_input_files({
                "name": "local.html", "mimeType": "text/html", "buffer": b"<article><h1>Local</h1></article>",
            })
            self.assertEqual(downloaded_input(), {"kind": "file", "name": "local.html"})
            page.locator("#sample").click()
            self.assertEqual(downloaded_input(), {"kind": "sample", "name": None})


class NativeIOBrowserTests(unittest.TestCase):
    def test_workbench_reopened_preset_requires_confirmation_before_redraw(self):
        # Real generated editor, catalogue, grid validator, File chooser and
        # library listener. Keep this pixel-only fixture independent of the
        # consumer-owned slide model (the test never places art on a slide).
        masks = ("cloud", "triangle", "diamond")
        rendered = {mask: pixel_grid.pixel_grid_render(mask, "C01", "normal", 32) for mask in masks}
        rows, grids = [], {}
        for mask, grid in rendered.items():
            grids[f"{mask}/normal/32"] = list(range(len(rows), len(rows) + grid["height"]))
            rows.extend("".join(map(str, row)) for row in grid["pixels"])
        catalog = {"masks": masks, "effects": ["normal"], "sizes": [32],
                   "palettes": {"C01": rendered["cloud"]["colors"]},
                   "labels": {"C01": "C01"}, "grids": grids}
        generated = wb.workbench_pages({}, (rows, catalog))["index.html"].decode()
        assets = wb.workbench_static_assets()
        script = assets["studio.js"].decode().split("/* ⬇️ pysaiyanweboo */", 1)[0]
        generated = generated.replace('<script defer src="model.js"></script>', '')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text(generated, encoding="utf-8")
            (root / "style.css").write_bytes(assets["style.css"])
            (root / "studio.js").write_text(script, encoding="utf-8")
            with serve_static(directory) as origin, sync_playwright() as playwright:
                browser = browser_engine(playwright).launch()
                try:
                    for width in (320, 1280):
                        with self.subTest(width=width):
                            page = browser.new_page(viewport={"width": width, "height": 800})
                            dialogs, errors = [], []
                            accept = False

                            def answer(dialog):
                                dialogs.append(dialog.type)
                                dialog.accept() if accept else dialog.dismiss()

                            page.on("dialog", answer)
                            page.on("pageerror", lambda error: errors.append(str(error)))
                            page.goto(origin + "/index.html")
                            picker = page.locator("#pixel-library")
                            picker.select_option("triangle")
                            page.wait_for_function("window.IronmateWorkbench?.grid.mask === 'triangle'")
                            picker.select_option("diamond")
                            page.wait_for_function("window.IronmateWorkbench?.grid.mask === 'diamond'")
                            self.assertEqual(dialogs, [])  # untouched generated presets stay prompt-free
                            before = page.evaluate("window.IronmateWorkbench.grid")
                            self.assertEqual(before["resampling"], "procedural_mask")
                            with page.expect_download() as event:
                                page.locator("#grid-toon").click()   # no host writes TOON here: the same grid as JSON
                            exported = event.value.path()
                            self.assertEqual(json.loads(exported.read_text()), before)
                            page.locator("#grid-file").set_input_files(exported)
                            expect(page.locator("#pixel-status")).to_have_text("グリッドを読み込みました。")
                            self.assertEqual(page.evaluate("window.IronmateWorkbench.grid"), before)

                            picker.select_option("triangle")
                            self.assertEqual(dialogs, ["confirm"])
                            expect(picker).to_have_value("diamond")
                            self.assertEqual(page.evaluate("window.IronmateWorkbench.grid"), before)

                            accept = True
                            picker.select_option("triangle")
                            page.wait_for_function("window.IronmateWorkbench.grid.mask === 'triangle'")
                            self.assertEqual(dialogs, ["confirm", "confirm"])
                            self.assertFalse(page.evaluate("window.IronmateWorkbench.edited"))
                            page.locator("#undo-grid").click()
                            page.wait_for_function("window.IronmateWorkbench.grid.mask === 'diamond'")
                            self.assertEqual(page.evaluate("window.IronmateWorkbench.grid"), before)
                            self.assertTrue(page.evaluate("window.IronmateWorkbench.edited"))
                            self.assertEqual(errors, [])
                            page.close()
                finally:
                    browser.close()

    def test_design_choice_follows_late_and_early_chrome_hosting(self):
        """The same real controls work when a view binds before or after the chrome."""
        from test_pages import DESIGN_SPEC, DESIGN_VOCABULARY
        design = themelib.validate_design_presets(DESIGN_SPEC, **DESIGN_VOCABULARY)
        choices = [(p["id"], p["label"]) for p in design["presets"]]
        setting = {"key": "simulation-design", "label": "Design",
                   "options": [{"value": key, "label": label} for key, label in choices]}
        chrome = componentslib.component_parts("chrome", {"views": {"simulation": {"settings": [setting]}}})
        local = partslib.draft_select(choices, key="simulation-design", id="local-design", label="Design", selected="iconic")
        body = (chrome["html"] + '<main id="simulation" data-ui-design-scope="simulation" data-ui-design="iconic">'
                '<div data-ui-design-local>' + local + '</div><div data-ui-design-workspace>'
                '<section data-ui-design-region="conditions" data-ui-design-movable><input id="draft" value="keep"></section>'
                '<section data-ui-design-region="observation"><canvas id="live" width="8" height="8"></canvas></section>'
                '<section data-ui-design-region="result">Result</section></div></main><main id="other" hidden>Other</main>')
        script = """
import {bindDesignPresets} from './js/records.js';
import {bindChrome} from './js/chrome.js';
const root=document.getElementById('simulation'),other=document.getElementById('other');
const say=()=>document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:root.id,root}}));
document.addEventListener('ui-chrome-ready',say);
const bind=()=>bindDesignPresets(root,SPEC,{chromeKey:'simulation-design'});
if(location.search==='?early'){bindChrome();bind()}else{bind();bindChrome()}
globalThis.originalCanvas=document.getElementById('live');
globalThis.revisit=()=>{root.hidden=true;other.hidden=false;document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:other.id,root:other}}));other.hidden=true;root.hidden=false;say()};
document.body.dataset.designReady='';
""".replace("SPEC", json.dumps(design, ensure_ascii=False))
        with tempfile.TemporaryDirectory() as directory:
            sourceslib.write_js(directory)
            for theme in ("modern", "github-like"):
                (Path(directory) / (theme + ".html")).write_text(pagelib.render_document(
                    trusted_html=body + sharedlib.module_script(script), theme=theme,
                    css=sourceslib.bundled_css() + chrome["css"]), encoding="utf-8")
            with serve_static(directory) as origin, sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width in (320, 1280):
                        for theme in ("modern", "github-like"):
                            for order in ("early", "late"):
                                with self.subTest(width=width, theme=theme, order=order):
                                    context = browser.new_context(viewport={"width": width, "height": 800})
                                    page = context.new_page()
                                    errors = []
                                    page.on("pageerror", lambda error: errors.append(str(error)))
                                    page.goto(f"{origin}/{theme}.html?{order}")
                                    expect(page.locator("body")).to_have_attribute("data-design-ready", "")
                                    expect(page.locator("#local-design")).to_be_hidden()
                                    settings = page.locator('[data-menu="settings"]')
                                    settings.locator(":scope > summary").click()
                                    choice = settings.locator('[data-chrome-choice="simulation-design"]')
                                    expect(choice).to_have_count(1)
                                    expect(choice).to_have_value("iconic")
                                    choice.select_option("words")
                                    expect(page.locator("#simulation")).to_have_attribute("data-ui-design", "words")
                                    expect(page.locator("#draft")).to_have_value("keep")
                                    self.assertTrue(page.locator("#live").evaluate("el=>el===originalCanvas"))
                                    page.evaluate("revisit()")
                                    expect(page.locator("#local-design")).to_be_hidden()
                                    expect(choice).to_have_value("words")
                                    self.assertEqual(errors, [])
                                    context.close()
                finally:
                    browser.close()

    def test_native_io_rows_keep_their_identity_until_the_source_changes(self):
        """Asynchronous menu toggle must not discard a focused action or native file picker."""
        body = (
            '<main><input type="file" id="native-file" data-chrome-io="TXT" accept=".txt">'
            '<button type="button" id="native-png" data-chrome-io="PNG">PNG</button>'
            '<section id="native-extra"><button type="button" id="other-save" data-chrome-io="CSV">CSV</button></section>'
            '<canvas id="native-animation"></canvas>'
            '<script>document.getElementById("native-png").addEventListener("click",()=>document.body.dataset.saved="first");'
            'document.getElementById("native-file").addEventListener("change",e=>document.body.dataset.file=e.target.files[0].name);'
            'const ctx=document.getElementById("native-animation").getContext("2d");'
            'function frame(t){ctx.fillRect(0,0,t%100,8);requestAnimationFrame(frame)}requestAnimationFrame(frame)</script></main>'
        )
        built = pagelib.render_document(trusted_html=body, title="Native I/O", css=sourceslib.bundled_css())
        spec = {"page_formats": []}
        with serve_pages({"top.html": pagelib.add_part(built, componentslib.component_parts("chrome", spec), at="top", scope=".ui-chrome")}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width, theme in ((320, "light"), (320, "dark"), (1280, "light"), (1280, "dark")):
                        page = browser.new_page(viewport={"width": width, "height": 900}, color_scheme=theme)
                        page.goto(origin + "/top.html")
                        page.wait_for_selector('.ui-chrome[data-js]')
                        save = page.locator('.ui-chrome [data-menu="save"]')
                        opener = page.locator('.ui-chrome [data-menu="open"]')
                        png = save.locator('[data-chrome-io-row] button', has_text="PNG")
                        upload = opener.locator('[data-chrome-io-row] input')
                        png.evaluate("el=>window.nativeSaveProxy=el")
                        upload.evaluate("el=>window.nativeFileProxy=el")
                        save.locator(":scope > summary").click()
                        png.focus()
                        for _ in range(3):
                            save.evaluate("el=>el.dispatchEvent(new Event('toggle'))")
                            self.assertTrue(png.evaluate("el=>el===window.nativeSaveProxy && document.activeElement===el"))
                            self.assertTrue(upload.evaluate("el=>el===window.nativeFileProxy"))
                        page.evaluate("document.getElementById('native-extra').hidden=true")
                        save.evaluate("el=>el.dispatchEvent(new Event('toggle'))")
                        self.assertEqual(save.locator('[data-chrome-io-row] button').all_text_contents(), ["PNG"])
                        self.assertTrue(png.evaluate("el=>el===window.nativeSaveProxy"))
                        page.evaluate("document.getElementById('native-extra').hidden=false")
                        save.evaluate("el=>el.dispatchEvent(new Event('toggle'))")
                        self.assertEqual(save.locator('[data-chrome-io-row] button').all_text_contents(), ["PNG", "CSV"])
                        self.assertTrue(png.evaluate("el=>el===window.nativeSaveProxy"))
                        png.click()
                        self.assertEqual(page.evaluate("document.body.dataset.saved"), "first")
                        opener.locator(":scope > summary").click()
                        with page.expect_file_chooser() as chooser:
                            opener.locator('[data-chrome-io-row] label').click()
                        opener.evaluate("el=>el.dispatchEvent(new Event('toggle'))")
                        self.assertTrue(upload.evaluate("el=>el===window.nativeFileProxy"))
                        chooser.value.set_files({"name": "native.txt", "mimeType": "text/plain", "buffer": b"native"})
                        self.assertEqual(page.evaluate("document.body.dataset.file"), "native.txt")
                        page.evaluate("""() => {
                            const old=document.getElementById('native-png'),next=old.cloneNode(true);
                            next.dataset.chromeIo='PNG2';old.replaceWith(next);
                            next.addEventListener('click',()=>document.body.dataset.saved='second');
                            document.getElementById('native-file').accept='.md';
                        }""")
                        save.locator(":scope > summary").click()
                        expect(save.locator('[data-chrome-io-row] button').first).to_have_text("PNG2")
                        self.assertFalse(page.evaluate("window.nativeSaveProxy.isConnected || window.nativeFileProxy.isConnected"))
                        self.assertEqual(upload.get_attribute("accept"), ".md")
                        save.locator('[data-chrome-io-row] button').first.click()
                        self.assertEqual(page.evaluate("document.body.dataset.saved"), "second")
                        page.close()
                finally:
                    browser.close()

    def test_native_file_and_json_restore_are_keyboard_operable(self):
        """Use real Tab and native Enter/Space file choosers, including the ordinary JSON restore."""
        body = (
            '<main><input type="file" id="native-file" data-chrome-io="TXT" accept=".txt" multiple>'
            '<section id="unavailable" hidden><input type="file" data-chrome-io="Hidden"></section>'
            '<input type="file" data-chrome-io="Disabled" disabled>'
            '<button type="button" id="after">After</button>'
            '<script>const input=document.getElementById("native-file");'
            'for(const kind of ["input","change"])input.addEventListener(kind,e=>{document.body.dataset.events=(document.body.dataset.events||"")+kind+","});'
            'input.addEventListener("change",async()=>{document.body.dataset.forwarded=JSON.stringify(await Promise.all([...input.files].map(async f=>[f.name,await f.text()])))})</script></main>'
        )
        built = pagelib.render_document(trusted_html=body, title="Keyboard I/O", css=sourceslib.bundled_css())
        built = built.replace('<body ', '<body data-page="studio slides" ', 1)  # both existing editor rules normally hide file inputs
        scope = "keyboard-file"
        key = "keyboard-file:draft"
        spec = {"spell": {"scope": scope, "keys": [key]}}
        files = {
            "top.html": pagelib.add_part(built, componentslib.component_parts("chrome", spec), at="top", scope=".ui-chrome"),
            "artifact.html": pagelib.add_part(built, componentslib.component_parts("chrome", {**spec, "page_formats": []}), at="top", scope=".ui-chrome"),
        }
        with serve_pages(files) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    for width, theme in ((320, "light"), (320, "dark"), (1280, "light"), (1280, "dark")):
                        page = browser.new_page(viewport={"width": width, "height": 900}, color_scheme=theme)
                        # Keep the native chooser event subscribed throughout this page's life.
                        # Repeated one-shot subscriptions can race Chromium's chooser interception.
                        seen_choosers = []
                        page.on("filechooser", lambda chooser: seen_choosers.append(chooser))
                        page.goto(origin + "/top.html")
                        page.wait_for_selector('.ui-chrome[data-js]')
                        opener = page.locator('.ui-chrome [data-menu="open"]')
                        summary = opener.locator(":scope > summary")
                        native = opener.locator('[data-chrome-io-row] input[type="file"]')
                        restore = opener.locator('[data-save-load]')

                        def open_menu():
                            summary.focus()
                            if not opener.evaluate("el=>el.open"):
                                page.keyboard.press("Enter")
                            expect(opener).to_have_attribute("open", "")
                            summary.focus()

                        def tab_to(control):
                            page.keyboard.press("Tab")
                            expect(control).to_be_focused()
                            self.assertTrue(control.evaluate("""el=>!el.hidden && !el.disabled &&
                                getComputedStyle(el).display!=='none' &&
                                getComputedStyle(el).clipPath==='inset(50%)' &&
                                getComputedStyle(el.closest('label')).outlineStyle==='solid' &&
                                Number.parseFloat(getComputedStyle(el.closest('label')).outlineWidth)>=2"""))

                        for index, press in enumerate(("Enter", "Space")):
                            open_menu()
                            self.assertEqual(native.count(), 1)  # other native sources are unavailable
                            tab_to(restore)
                            tab_to(native)
                            with page.expect_file_chooser() as chooser:
                                page.keyboard.press(press)
                            self.assertTrue(chooser.value.is_multiple())
                            self.assertTrue(chooser.value.element.evaluate("el=>el.matches('[data-chrome-io-row] input[type=file]')"))
                            chosen = {"name": f"key-{index}.txt", "mimeType": "text/plain", "buffer": f"payload-{index}".encode()}
                            chooser.value.set_files(chosen)
                            page.wait_for_function("wanted=>document.body.dataset.forwarded===wanted", arg=json.dumps([[chosen["name"], f"payload-{index}"]], separators=(",", ":")))
                            self.assertEqual(page.evaluate("document.body.dataset.events"), "input,change," * (index + 1))
                        open_menu()
                        page.evaluate("document.getElementById('native-file').disabled=true")
                        opener.evaluate("el=>el.dispatchEvent(new Event('toggle'))")
                        self.assertEqual(native.count(), 0)
                        tab_to(restore)
                        with page.expect_file_chooser() as rejected:
                            page.keyboard.press("Enter")
                        self.assertTrue(rejected.value.element.evaluate("el=>el.hasAttribute('data-save-load')"))
                        rejected.value.set_files({"name": "wrong.json", "mimeType": "application/json", "buffer": b'{"schema":"wrong"}'})
                        expect(opener.locator('[data-open-said]')).to_contain_text("⚠️")
                        self.assertIsNone(page.evaluate("key=>localStorage.getItem(key)", key))
                        open_menu()
                        tab_to(restore)
                        with page.expect_file_chooser() as valid:
                            page.keyboard.press("Space")
                        self.assertTrue(valid.value.element.evaluate("el=>el.hasAttribute('data-save-load')"))
                        self.assertEqual(len(seen_choosers), 4)
                        data = {"schema": "pswb-page-save/1", "state": {"scope": scope, "📜": {key: "保存値"}}}
                        with page.expect_navigation():
                            valid.value.set_files({"name": "restore.json", "mimeType": "application/json", "buffer": json.dumps(data, ensure_ascii=False).encode()})
                        self.assertEqual(page.evaluate("key=>localStorage.getItem(key)", key), "保存値")
                        page.goto(origin + "/artifact.html")
                        page.wait_for_selector('.ui-chrome[data-js]')
                        open_menu()
                        if restore.count():
                            expect(restore).to_be_disabled()
                            expect(restore.locator("xpath=ancestor::li")).to_be_hidden()
                        tab_to(native)  # disabled JSON row cannot take a Tab stop
                        page.close()
                finally:
                    browser.close()

class CameraSessionBrowserTests(unittest.TestCase):
    def test_shared_camera_lifecycle_hidden_only_with_synthetic_stream(self):
        """No real camera, no model, no raw frame display in the tracking mode."""
        from pswlib.sources import js_source
        with sync_playwright() as p:
            browser=p.chromium.launch()
            try:
                page=browser.new_page()
                requests=[];page.on("request",lambda r:requests.append(r.url))
                page.set_content('<section id="old-camera-host"><main id="tracking"><button id="start">Start</button><button id="stop">Stop</button></main></section><section id="new-camera-host"></section>')
                page.evaluate("""()=>{
                  window.asks=[];window.streams=[];window.pending=[];
                  window.makeStream=()=>{
                    const tracks=Array.from({length:2},()=>{
                      const canvas=document.createElement('canvas');canvas.width=canvas.height=32;
                      const ctx=canvas.getContext('2d');ctx.fillRect(0,0,32,32);
                      const track=canvas.captureStream(20).getVideoTracks()[0];
                      const stop=track.stop.bind(track);track.stops=0;
                      track.stop=()=>{track.stops++;stop()};return track;
                    });
                    const stream=new MediaStream(tracks);streams.push(stream);return stream;
                  };
                  Object.defineProperty(navigator,'mediaDevices',{configurable:true,value:{getUserMedia:asked=>{
                    asks.push(asked);return new Promise((resolve,reject)=>pending.push({resolve,reject}));
                  }}});
                  window.perm=new EventTarget();perm.state='granted';
                  Object.defineProperty(navigator,'permissions',{configurable:true,value:{query:async()=>perm}});
                  window.grant=()=>pending.shift().resolve(makeStream());
                }""")
                page.add_script_tag(content=js_source("camera-session.js").replace("export function cameraSession","function cameraSession",1))
                page.evaluate("""()=>{
                  const root=document.querySelector('#tracking');
                  window.camera=cameraSession({root,view:'tracking',changed:s=>root.dataset.state=s});
                  root.querySelector('#start').onclick=()=>camera.start();
                  root.querySelector('#stop').onclick=()=>camera.stop();
                }""")
                self.assertEqual(page.evaluate("asks.length"),0)
                def begin():
                    page.click("#start");page.wait_for_function("camera.state==='requesting'")
                def ended():
                    page.wait_for_function("streams.at(-1).getTracks().every(t=>t.readyState==='ended'&&t.stops===1)")
                    self.assertTrue(page.evaluate("camera.source===null"))
                begin();page.click("#stop");page.evaluate("grant()");ended()
                begin();page.evaluate("document.dispatchEvent(new CustomEvent('ui-view-loading',{detail:{name:'other'}}))")
                page.evaluate("grant()");ended()
                begin();page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                self.assertEqual(page.evaluate("asks.at(-1)"),{"audio":False,"video":{"facingMode":{"ideal":"user"}}})
                self.assertTrue(page.evaluate("camera.source.hidden&&!camera.source.isConnected&&document.querySelectorAll('video').length===0"))
                page.evaluate("perm.state='denied';perm.dispatchEvent(new Event('change'))");ended()
                self.assertEqual(page.evaluate("camera.state"),"unavailable")
                page.evaluate("perm.state='granted'")
                begin();page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                page.evaluate("streams.at(-1).getTracks()[0].dispatchEvent(new Event('ended'))");ended()
                begin();page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                page.evaluate("document.querySelector('#tracking').hidden=true");ended()
                page.evaluate("document.querySelector('#tracking').hidden=false")
                # Move the camera root without stopping it. The next visibility
                # change belongs to its new ancestor, not the original host.
                begin();page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                page.evaluate("document.querySelector('#new-camera-host').append(document.querySelector('#tracking'))")
                self.assertEqual(page.evaluate("camera.state"),"live")
                page.evaluate("document.querySelector('#new-camera-host').hidden=true")
                ended()
                page.evaluate("document.querySelector('#new-camera-host').hidden=false;document.querySelector('#old-camera-host').append(document.querySelector('#tracking'))")
                # Same move while the permission grant is pending: invalidate
                # the request before the stream arrives, then release it once.
                begin()
                page.evaluate("document.querySelector('#new-camera-host').append(document.querySelector('#tracking'))")
                self.assertEqual(page.evaluate("camera.state"),"requesting")
                page.evaluate("document.querySelector('#new-camera-host').hidden=true")
                page.wait_for_function("camera.state==='idle'")
                page.evaluate("grant()");ended()
                page.evaluate("document.querySelector('#new-camera-host').hidden=false;document.querySelector('#old-camera-host').append(document.querySelector('#tracking'))")
                begin();page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))")
                ended();page.evaluate("delete document.hidden")
                begin();page.evaluate("window.dispatchEvent(new Event('pagehide'))");page.evaluate("grant()");ended()
                # Old grant must not stop or replace a freshly requested owner.
                begin();page.click("#stop");begin()
                page.evaluate("grant()");ended()
                self.assertEqual(page.evaluate("camera.state"),"requesting")
                page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                page.click("#stop");ended()
                begin();page.evaluate("pending.shift().reject(new DOMException('denied','NotAllowedError'))")
                page.wait_for_function("camera.state==='unavailable'")
                self.assertTrue(page.evaluate("camera.source===null"))
                begin();page.evaluate("grant()");page.wait_for_function("camera.state==='live'")
                # A second explicit hidden owner still stops the earlier one; no visible mode.
                page.evaluate("""()=>{
                  const root=document.createElement('section'),button=document.createElement('button');button.id='second-start';button.textContent='Second';
                  root.append(button);document.body.append(root);
                  window.second=cameraSession({root});button.onclick=()=>second.start();
                }""")
                page.click("#second-start");ended()
                page.evaluate("grant()");page.wait_for_function("second.state==='live'")
                self.assertTrue(page.evaluate("second.source.hidden&&!second.source.isConnected&&document.querySelectorAll('video').length===0"))
                page.evaluate("second.stop()");ended()
                page.evaluate("second.dispose();camera.dispose()")
                self.assertEqual(requests,[])
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
