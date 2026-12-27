"""üìÑ Pages in Chromium (required contract): python tests/integration/pages_browser.py -v

Controls, layout presets, the route table, the source panel and MAKIMONO's Plotly ES module (the unit side: tests/test_pages.py, tests/test_media.py)."""

import atexit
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
from pswlib import studio   # üñåÔ∏è #717: the studio lives in pswlib/studio.py

_start_playwright = _sync_api.sync_playwright


class sync_playwright:
    """‚ö° One Playwright driver for the whole run: starting it is 0.4 s and ~170 tests opened their own. Browsers are still launched and closed per test.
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
# Reads any CSS colour back as #rrggbb through a 1√ó1 canvas (shared by the colour-contrast browser tests).
RGB = ("c => { const g = Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d'); g.fillStyle = c; g.fillRect(0, 0, 1, 1);"
       " return '#' + [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)].map(v => v.toString(16).padStart(2, '0')).join('') }")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

import pysaiyanweboo
import pysaiyanweboo as ui
from pswlib import workbench as wb
import pswlib   # üè∑ a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib.json_structure import parse_toon
from pysaiyanweboo import (
    bundled_css, contrast_ratio, render_document, route_links, section_browser, shared_scripts, source_panel_html,
    theme_wall_document, write_js,
)
from btk import serve_static
from btklib import layout_presets
from support import PYLAB_LAB, PYLAB_RENDERER, PYLAB_RENDERER_OPTIONS, PYLAB_RUNTIME, studio_canon
from pswlib import pixel_grid   # üü¶ #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py
from pswlib import round_face   # üôÇ #711 Phase 3: the round face lives in pswlib/round_face.py
from pswlib.showcase import SHOWCASE_SCHEMA, showcase_document   # üé® #711 Phase 4: the showcase lives in pswlib/showcase.py
from pswlib import chat as chatlib   # üí¨ #711 Phase 4: the chat lives in pswlib/chat.py


# ‚ïê‚ïê‚ïê üéõÔ∏è controls ‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê‚ïê
#
# Invoked explicitly by the browser CI job; missing Playwright/browser is an error.
# The ordinary dependency-light unit suite does not discover this module.

def browser_engine(playwright):
    """The browser the page tests run in: ``PSWB_BROWSER`` = chromium (default), firefox or webkit. CI runs each engine; a laptop usually has only Chromium.
    ‚ö° ``.launch()`` keeps one browser per engine for the run (Firefox and WebKit take seconds to start; ~130 tests started their own). Each test still gets new contexts,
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
    """‚úÖ askConfirm's sheet (confirm.js) answered as soon as it opens, as a person would: its confirm, or its cancel. What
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
                                   await press("stamp","ÊñáÂ≠ó"),await press("image",{size:81,[Symbol.toStringTag]:"File"})];
                    return {foreignInstance:foreign instanceof Blob,calls,errors,results};
                }''', [workbench_file_dispatch_source(), WORKBENCH_CHOOSER_PNG])
                self.assertFalse(observed["foreignInstance"])
                self.assertEqual(observed["results"], [True, True, True, False])
                self.assertEqual(observed["calls"], [
                    ["fixture.png", 81, 19, 13], ["fixture.png", 81, 19, 13], ["stamp", "ÊñáÂ≠ó"],
                ])
                self.assertEqual(observed["errors"], ["„Éï„Ç°„Ç§„É´„Åæ„Åü„ÅØÊñáÂ≠óÂàó„ÅåÂøÖË¶Å„Åß„Åô„ÄÇ"])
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
            ui.write_js(root)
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
                                    palette = ui.auto_theme_tokens()["light" if scheme == "light" else "dark"]
                                    # The body attribute alone is not evidence of the theme. Compare
                                    # actual computed foreground/background to its canonical palette.
                                    rgb = lambda color: "rgb(" + ", ".join(str(int(color[i:i+2], 16)) for i in (1, 3, 5)) + ")"
                                    for current, colors in (("green", ui.theme_palettes()["green"]), (theme, palette)):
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
                                    editor.evaluate("el=>{el.hidden=false;el.value='Á∑®ÈõÜ‰∏≠';el.focus();el.setSelectionRange(1,3)}")
                                    page.evaluate("""() => document.dispatchEvent(new CustomEvent('ui-chrome-action',
                                        {detail:{key:'workbench-design',value:'standard'}}))""")
                                    expect(body).to_have_attribute("data-ui-design", "standard")
                                    self.assertEqual(editor.evaluate("el=>[el.value,el.selectionStart,el.selectionEnd,document.activeElement===el]"),
                                                     ["Á∑®ÈõÜ‰∏≠",1,3,True])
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
        sections = (('ÂêåÂêç', 'first section'), ('ÂêåÂêç', hostile))
        full = 'Full extract: ' + hostile
        automatic = section_browser(sections, id='automatic', full_text=full)
        manual = section_browser(sections, id='manual', full_text=full).replace(' data-ui-section-browser', '')
        document = render_document(trusted_html=automatic + manual,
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
                        self.assertEqual(select.locator('option').all_text_contents(), ['(full extract)', 'ÂêåÂêç', 'ÂêåÂêç'])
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

    def test_media_position_selects_every_lane_and_clears_without_a_clock(self):
        tracks = [ui.media_frame_track([200, 300, 500]),
                  ui.media_audio_track([{"note": "C4", "start_us": 200000, "duration_us": 300000}]),
                  {"id": "lf", "label": "Â∑¶Ââç", "clips": [
                      {"id": "on", "label": "Êé•Âú∞", "start_us": 0, "duration_us": 350000}]}]
        times = [0, 199999, 200000, 349999, 350000, 500000, 999999, 1000000, 1000001, None, 0, 200000]
        with sync_playwright() as playwright, gif_recorder.launch_chromium(playwright) as browser:
            page = browser.new_page()
            page.set_content('<div id="host"></div>')
            page.add_script_tag(type="module", content=ui.js_source("media-timeline.js")
                                + '\nwindow.timeline = createMediaTimeline(document.querySelector("#host"));')
            page.wait_for_function("() => !!window.timeline")
            page.evaluate("tracks => timeline.render(tracks, 1000000)", tracks)
            for at in times:
                with self.subTest(at=at):
                    expected = {} if at is None else ui.media_timeline_at(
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
        from pysaiyanweboo import theme_switch_html
        html = (theme_switch_html(control='select', page_option='Mode')
                + '<script type="module">import{bindTheme,pageTheme}from"./js/ui.js";globalThis.ui={pageTheme};bindTheme()</script>')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'index.html').write_text(render_document(trusted_html=html, css=bundled_css()), encoding='utf-8')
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
            (root / 'index.html').write_text(render_document(trusted_html=self.PAGE, css=bundled_css()), encoding='utf-8')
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
    """üé≤ The random theme wall in Chromium: every cell reads and nothing overflows."""

    def test_random_theme_wall_reads_in_every_cell_without_overflow(self):
        with serve_pages({'wall.html': theme_wall_document(24)}) as origin:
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
        from pysaiyanweboo import CANDIDATE_THEMES, THEMES
        body = '<main class="ui-page"><div class="ui-panel" id="panel">panel</div></main>'
        with serve_pages({'danger.html': render_document(trusted_html=body, title='Danger token', css=bundled_css())}) as origin:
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
    """üß© The component state samples (empty, error, very long title, 320px) on the front page and in a catalog: found by their ids, they read at 4.5:1,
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
                'states.html': ui.catalog_document(ui.example_data('catalog-states'))}

    def test_parameter_choices_keep_their_selected_colors_in_light_and_dark_themes(self):
        from btklib.ui_contracts import check, validate

        fragment = ui.parameter_controls_html(choices=[
            {'id': 'fluidized', 'label': 'ÊµÅÂãïÊÄß„ÇçÊùê („Ç®„Ç¢Âæ™Áí∞)', 'value': 'fluidized', 'selected': True},
            {'id': 'roll', 'label': '„É≠„Éº„É´„ÇçÊùê (Âõ∫ÂÆöÂºè)', 'value': 'roll'},
        ], title='„ÇçÊùê„ÅÆÊù°‰ª∂', id='parameters')
        body = '<main class="ui-page">' + fragment + '<button class="ui-button" id="ordinary">ÈÄöÂ∏∏„ÅÆÊìç‰Ωú</button></main>'
        pages = {f'{mode}-{theme}.html': render_document(
            trusted_html=body, title='Parameter choice colors', theme=theme,
            css=bundled_css() if mode == 'bundle' else ui.core_css(theme) + ui.parameter_controls_css(),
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
        from pysaiyanweboo import CANDIDATE_THEMES, THEMES
        wanted = [(e['id'], e['component'], e['state'], None if e['width'] is None else str(e['width'])) for e in ui.state_samples()]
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
    """üìã The request draft on the front page reads curl exactly like Python and never sends it."""

    def test_curl_in_the_page_reads_exactly_like_python_and_masks_credentials(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_pages import CURL_CASES, curl_fuzz_inputs
        from support import makimono_curl          # üìã MAKIMONO's parser, vendored: the reference curl.js must equal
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
    """The front page: üéõÔ∏è the switches and üé≤ the wall fill one viewport, everything else is a room behind üö™, and the seed dial wears Python's palettes."""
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
        # üñ± Playwright's mouse starts at (0, 0) and Chromium may replay it as a pointermove after load, between the
        # touch and its frame (gaze ‚àí4.96 = looking at the corner). Park it where the touch lands, then rest (blur).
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
            page.click('.ui-front-bar a[href="#rooms"]')                                                                    # üö™
            expect(page.locator('#rooms')).to_be_visible()
            for room in self.ROOMS:
                page.goto(f'{self.origin}/ui.html#rooms')
                page.click(f'#rooms a[href="#{room}"]')
                expect(page.locator(f'#{room}')).to_be_visible()
                expect(page.locator('#rooms')).to_be_hidden()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollHeight'), viewport['height'])
                page.click(f'.ui-room:has(#{room}) .ui-room-bar a[href="#"]')                                               # ‚úñÔ∏è back to the switches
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
        expect(page.locator('[data-ui-seed-out]')).to_have_text('‚Äì')
        self.assertEqual(self.tokens(page), {name: '' for name in self.TOKENS})                                          # no seed: the named theme rules
        for seed in (7, 0, 99, 3):
            page.locator('[data-ui-seed]').fill(str(seed))
            self.assertEqual(self.tokens(page), pysaiyanweboo.random_theme(seed), seed)
            expect(page.locator('[data-ui-seed-out]')).to_have_text(str(seed))
            expect(page.locator('body')).to_have_attribute('data-ui-seeded', str(seed))
            bg = pysaiyanweboo.random_theme(seed)['--ui-bg']
            self.assertEqual(page.evaluate('getComputedStyle(document.body).backgroundColor'),
                             'rgb(%d, %d, %d)' % tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)))                       # the page really repaints
        page.reload()                                                                                                       # remembered in this browser
        self.assertEqual(self.tokens(page), pysaiyanweboo.random_theme(3))
        expect(page.locator('[data-ui-seed]')).to_have_value('3')
        page.check('input[name="ui-theme"][value="green"]')                                                                 # a named theme takes over
        self.assertEqual(self.tokens(page), {name: '' for name in self.TOKENS})
        expect(page.locator('[data-ui-seed-out]')).to_have_text('‚Äì')
        self.assertIsNone(page.evaluate('localStorage.getItem("pswb-seed")'))
        expect(page.locator('body')).not_to_have_attribute('data-ui-seeded', re.compile('.'))
        page.locator('[data-ui-seed]').fill('12')
        page.click('[data-ui-seed-off]')                                                                                    # ‚úñÔ∏è
        self.assertEqual(self.tokens(page), {name: '' for name in self.TOKENS})
        page.close()

    def test_the_bar_dice_rolls_a_seed_and_a_wall_cell_is_picked_by_a_tap(self):
        import pysaiyanweboo
        page = self.open()
        page.evaluate('Math.random = () => 0.5')
        page.click('.ui-front-bar [data-ui-seed-roll]')                                                                     # üé≤ on the main page: floor(0.5 * 100)
        self.assertEqual(self.tokens(page), pysaiyanweboo.random_theme(50))
        bg = pysaiyanweboo.random_theme(50)['--ui-bg']
        self.assertEqual(page.evaluate('getComputedStyle(document.querySelector(".ui-front")).backgroundColor'),
                         'rgb(%d, %d, %d)' % tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)))
        page.goto(f'{self.origin}/ui.html#wall')
        page.click('.ui-wall-cell[data-seed="5"] h3')
        self.assertEqual(self.tokens(page), pysaiyanweboo.random_theme(5))
        expect(page.locator('.ui-wall-cell[data-picked]')).to_have_count(1)
        expect(page.locator('.ui-wall-cell[data-seed="5"]')).to_have_attribute('data-picked', '')
        page.click('.ui-wall-cell[data-seed="11"] h3')
        expect(page.locator('.ui-wall-cell[data-seed="11"]')).to_have_attribute('data-picked', '')
        expect(page.locator('.ui-wall-cell[data-picked]')).to_have_count(1)
        page.close()


class GeneratedSiteBrowserTests(unittest.TestCase):
    def test_generated_front_page_works_offline_without_external_modules(self):
        from pysaiyanweboo import write_site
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
        from pysaiyanweboo import catalog_document, example_data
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
        from pysaiyanweboo import repository_diagnostics_page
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
                    expect(page.locator('#summary')).to_have_text('Auth: anonymous ¬∑ Status: ok')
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
    fetch = {'id': 'file', 'title': 'olnm.py „ÇíÁî®ÊÑè„Åô„Çã', 'command': 'mkdir -p "$HOME/.local/share/olnm"\ncurl -fL https://example.invalid/olnm.py -o "$HOME/.local/share/olnm/olnm.py"',
             'expect': '„ÉÄ„Ç¶„É≥„É≠„Éº„Éâ„ÅåÊàêÂäü„Åô„Çã„ÄÇ', 'needs': 'Python 3.12 ‰ª•Èôç„ÄÅcurl„ÄÇ', 'trouble': {'seen': 'curl: command not found', 'fix': 'curl „ÇíÂÖ•„Çå„Å¶ÂÜçÂÆüË°å„ÄÇ'}}
    run = {'id': 'run', 'title': 'uv „ÅßÂÆüË°å„Åô„Çã', 'command': 'uv run --no-project "$OLNM_PY" calc 6 mul 7', 'expect': '42ÔºàÁµÇ‰∫Ü„Ç≥„Éº„Éâ 0Ôºâ'}
    call = {'id': 'call', 'title': 'Python „Åã„ÇâÈñ¢Êï∞„ÇíÂëº„Å∂', 'command': "python3 -c 'import olnm, sys; sys.exit(olnm.calculate(\"6\", \"mul\", \"7\"))'", 'expect': '42'}
    return {'schema': SHOWCASE_SCHEMA, 'id': 'guide', 'title': 'Âà©Áî®„ÉªÊ§úË®º„Ç¨„Ç§„Éâ', 'themes': True, 'sections': [
        {'id': 'uvfile', 'label': 'uv run', 'icon': 'info', 'heading': 'uv „Åß„Éï„Ç°„Ç§„É´ÂÆüË°å', 'lead': '„ÉÑ„Éº„É´ÁôªÈå≤„Åõ„Åö„ÄÅ‰øùÂ≠ò„Åó„Åü„Éï„Ç°„Ç§„É´„ÇíÂÆüË°å„Åó„Åæ„Åô„ÄÇ',
         'notice': {'text': 'Ë®òÈå≤„ÅØ„Åì„ÅÆ„Éñ„É©„Ç¶„Ç∂ÂÜÖ„Å´‰øùÂ≠ò„Åï„Çå„Åæ„Åô„ÄÇJSON „ÅßÊéß„Åà„Çí‰øùÂ≠ò„Åß„Åç„Åæ„Åô„ÄÇ', 'tone': 'warn', 'title': 'Ë®òÈå≤'},
         'stats': [['ÊâãÈ†Ü', 2], ['ÊñπÊ≥ï', 2]], 'steps': {'key': 'guide/uvfile', 'source': 'abc1234', 'steps': [fetch, run]}},
        {'id': 'python', 'label': 'Python', 'icon': 'info', 'heading': 'Python „ÉØ„É≥„É©„Ç§„Éä„Éº', 'steps': {'key': 'guide/python', 'source': 'abc1234', 'steps': [call]}}]}


class RunbookBrowserTests(unittest.TestCase):
    """steps_html() in a showcase: sections switch without a reload, üìã copies a command, a step's state is kept in this browser, shown on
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
                    expect(page.locator('.ui-callout[data-tone="warn"]')).to_contain_text('Ë®òÈå≤')
                    cam.hold(500)
                    # üìã copy: the command lands on the clipboard and the button says so
                    first = cards.nth(0)
                    first.locator('[data-ui-copy]').click()
                    expect(first.locator('[data-ui-copy]')).to_have_text('„Ç≥„Éî„ÉºÊ∏à„Åø')
                    self.assertEqual(page.evaluate('navigator.clipboard.readText()'), 'mkdir -p "$HOME/.local/share/olnm"\ncurl -fL https://example.invalid/olnm.py -o "$HOME/.local/share/olnm/olnm.py"')
                    cam.hold(400)
                    # a record: the state moves to the card's tag and to data-status, the note is kept
                    first.locator('select[data-ui-status]').select_option('doing')
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('ÁùÄÊâã‰∏≠')
                    expect(first).to_have_attribute('data-status', 'doing')
                    first.locator('select[data-ui-status]').select_option('pass')
                    first.locator('textarea').first.fill('42')
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('ÂÆå‰∫Ü')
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
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('ÂÆå‰∫Ü')
                    expect(first.locator('textarea').first).to_have_value('42')
                    # JSON out (with the source) and a file from another version back in: states reset, notes kept, the message says so
                    with page.expect_download() as info:
                        page.locator('#steps-guide-uvfile [data-ui-export]').click()
                    saved = json.loads(Path(info.value.path()).read_text(encoding='utf-8'))
                    self.assertEqual((saved['schema'], saved['source'], saved['drafts']['guide/uvfile:file:status']), ('pswb-drafts/1', 'abc1234', 'pass'))
                    other = Path(tempfile.mkdtemp()) / 'other.json'
                    other.write_text(json.dumps({**saved, 'source': 'fff0000'}), encoding='utf-8')
                    page.locator('#steps-guide-uvfile input[type=file][data-ui-import]').set_input_files(str(other))
                    expect(page.locator('#steps-guide-uvfile [data-ui-records-message]')).to_have_text('Âà•„ÅÆÁâà„ÅÆË®òÈå≤„ÇíË™≠„ÅøËæº„Åø„ÄÅÁä∂ÊÖã„ÇíÊàª„Åó„Åæ„Åó„Åü„ÄÇ')
                    expect(first.locator('[data-ui-status-tag]')).to_have_text('Ë™øÊüª‰∏≠')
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
        """üî¨ The runbook page block in a üî¨ Ê§úË®ºÁµêÊûú tab: the pulldown shows one way to run at a time and is kept over a reload, and the
        steps run_steps executed show their real output (‚úÖ and ‚ùå). ``PSWB_GIFS`` keeps page-verify-guide.gif."""
        from pysaiyanweboo import PAGE_SCHEMA, page_document, run_steps
        step = lambda i, t, c, **k: {'id': i, 'title': t, 'command': c, **k}
        spec = {'schema': PAGE_SCHEMA, 'title': 'üî¨ Ê§úË®ºÁµêÊûú', 'blocks': [{'type': 'tabs', 'tabs': [
            {'label': 'üéû GIF', 'blocks': [{'type': 'text', 'text': 'demo'}]},
            {'label': 'üî¨ Ê§úË®ºÁµêÊûú', 'blocks': [{'type': 'runbook', 'id': 'demo', 'layout': 'side', 'notice': '„Éñ„É©„Ç¶„Ç∂„Åã„Çâ„ÅØÂÆüË°å„Åó„Åæ„Åõ„Çì„ÄÇ',
             'env': {'options': [{'label': 'üêß LinuxÔºàbashÔºâ', 'note': 'bash „ÅÆ„Çø„Éº„Éü„Éä„É´„ÅßÂÆüË°å„Åó„Åæ„Åô„ÄÇ'}, {'label': 'ü™ü Windows', 'note': 'WSL „ÅÆ bash „ÅßÂÆüË°å„Åó„Åæ„Åô„ÄÇ'}]},
             'books': [
                {'label': 'üêç python', 'intro': 'python „ÅßÁõ¥Êé•', 'runbook': {'key': 'demo/python', 'steps': [
                    step('ver', 'Áâà„ÇíË¶ã„Çã', 'python3 -c "import sys; print(sys.version_info[0])"', expect='3', expect_stdout_contains='3', run=True),
                    step('bad', 'Â§±Êïó„ÇíË¶ã„Çã', 'echo nope >&2; exit 2', run=True),
                    step('net', '„Éç„ÉÉ„Éà„ÅåË¶Å„Çã', 'curl -fsS https://example.invalid')]}},
                {'label': '‚ö° uv', 'runbook': {'key': 'demo/uv', 'steps': [
                    step('env', 'Âá∫Âäõ„ÇíÁ¢∫Ë™ç', 'printf ready', run=True),
                    step('uv', 'uv „ÅßÂãï„Åã„Åô', 'uv run x.py', needs='uv')]}}]}]}]}]}
        # A guide may also give the full commit outside the runbook, as in olnm's evidence note.
        spec['blocks'][0]['tabs'][1]['blocks'].append(
            {'type': 'section', 'title': 'Ê†πÊã†', 'blocks': [{'type': 'text', 'muted': True, 'text': 'a' * 40}]})
        with serve_pages({'guide.html': page_document(run_steps(spec, cwd=ROOT))}) as origin:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 392, 'height': 760})
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(origin + '/guide.html')
                    cam = gif_recorder.GifCamera(page)
                    page.get_by_text('üî¨ Ê§úË®ºÁµêÊûú', exact=True).last.click()
                    python, uv = (page.locator(f'section[data-ui-choice-panel="runbook-demo"][data-ui-choice-value="{i}"]') for i in (0, 1))
                    results = page.locator('.ui-results')
                    expect(results.locator('.ui-output')).to_have_text(['3', 'nope', 'ready'])
                    expect(results.locator('[data-ran="fail"] summary')).to_contain_text('‚ùå exit 2')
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
                    page.get_by_text('üî¨ Ê§úË®ºÁµêÊûú', exact=True).last.click()
                    expect(results.locator('.ui-output')).to_have_text(['3', 'nope', 'ready'])
                    reopen.click()
                    expect(page.locator('#runbook-demo-choice')).to_have_value('1')
                    expect(uv).to_be_visible()
                    expect(python).to_be_hidden()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    page.locator('#runbook-demo-choice').select_option('0')
                    expect(python).to_be_visible()
                    expect(record).to_have_value('block')
                    # üß≠ Áí∞Â¢É: its note follows the pulldown and is kept over a reload
                    note = page.locator('[data-ui-choice-panel="runbook-demo-env"]')
                    expect(note.nth(0)).to_be_visible()
                    expect(note.nth(1)).to_be_hidden()
                    page.locator('#runbook-demo-env').select_option('1')
                    expect(note.nth(1)).to_have_text('WSL „ÅÆ bash „ÅßÂÆüË°å„Åó„Åæ„Åô„ÄÇ')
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
            guide = root / "Êó•Êú¨Ë™û guide"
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
                self.assertEqual(ui.page_overlay(model, page, site_root=root, widths=(360,)), [])
                fixture_server.assert_called_once_with(root)
            (assets / "icon.svg").unlink()  # same missing image on both sides
            (assets / "guide.css").unlink()
            (assets / "title.mjs").unlink()  # transitive module request
            (assets / "broken.png").write_bytes(b"invalid PNG with HTTP 200")
            (assets / "bad.txt").write_text("export default 1;", encoding="utf-8")
            page.write_text(actual + '<img src="../assets/broken.png"><script type="module" src="../assets/bad.txt"></script>'
                            '<script>throw new Error("guide startup failed")</script>', encoding="utf-8")
            findings = "\n".join(ui.page_overlay(model, page, site_root=root, widths=(360,)))
            for expected in ("Âûã ‚ö†Ô∏è Ë≥áÁî£ HTTP 404 /assets/icon.svg", "ÂÆüÁâ© ‚ö†Ô∏è Ë≥áÁî£ HTTP 404 /assets/icon.svg",
                             "ÂÆüÁâ© ‚ö†Ô∏è Ë≥áÁî£ HTTP 404 /assets/guide.css", "ÂÆüÁâ© ‚ö†Ô∏è Ë≥áÁî£ HTTP 404 /assets/title.mjs",
                             "ÂÆüÁâ© ‚ö†Ô∏è Ë≥áÁî£ ÁîªÂÉè„ÇíË™≠„ÅøËæº„ÇÅ„Å™„ÅÑ /assets/broken.png", "ÂÆüÁâ© ‚ö†Ô∏è Ë≥áÁî£ resource load /assets/bad.txt"):
                self.assertIn(expected, findings)
            self.assertRegex(findings, r"360px ÂÆüÁâ© ‚ö†Ô∏è JavaScript [^\n]*guide startup failed")

    def test_the_guide_lies_on_its_model_and_a_moved_part_does_not(self):
        """üß™ guide_site's overlay at 360 and 1280 px: a guide whose Ê©üËÉΩÂÖ®‰∏ÄË¶ß is a long table of English docstrings still speaks its
        own Japanese and opens its üß© with üì• ÂèñÂæó ¬∑ ‚ñ∂Ô∏è ÂÆüË°å (written the other way round: guide_site places them), so its Âûã (guide_model)
        lies on it ‚Äî ‚úÖ Èáç„Å™„Çã, with a picture each. The same page with its badges moved below the tabs, its language said to be English
        and ‚ñ∂Ô∏è under another name does not: üåê üß± üè∑ üìê, and the picture carries red boxes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'widget.py').write_text('\n'.join(f'def thing_{i}():\n    """Return the thing with a rather long English explanation."""\n'
                                                      for i in range(40)), encoding='utf-8')
            spec = {'schema': ui.PAGE_SCHEMA, 'title': 'Widget Âà©Áî®„Ç¨„Ç§„Éâ', 'description': 'Â∞è„Åï„Å™ÈÅìÂÖ∑„ÅÆ‰Ωø„ÅÑÊñπ„Å®Á¢∫„Åã„ÇÅÊñπ„ÄÇ', 'blocks': [
                {'type': 'badges', 'items': ['üêç Python 3.12+', 'üì¶ uv']},
                {'type': 'tabs', 'id': 'guide', 'tabs': [{'label': 'üéû GIF „Éá„É¢', 'blocks': [{'type': 'text', 'text': '„Åæ„Å†„ÅÇ„Çä„Åæ„Åõ„Çì„ÄÇ'}]},
                                                         {'label': 'üß© Ê©üËÉΩ‰∏ÄË¶ß', 'blocks': [  # ‚ñ∂Ô∏è before üì•: guide_site places them
                    {'type': 'section', 'title': '‚ñ∂Ô∏è ÂÆüË°å', 'blocks': [{'type': 'text', 'text': 'uv run widget.py'}]},
                    {'type': 'section', 'title': 'üì• ÂèñÂæó', 'blocks': [{'type': 'text', 'text': 'git clone https://example.com/widget'}]}]}]},
                {'type': 'section', 'title': 'üîó „É™„É≥„ÇØ', 'blocks': [{'type': 'links', 'items': [{'label': 'üìñ README', 'href': 'https://example.com/'}]}]}]}
            (root / 'guide.page.json').write_text(json.dumps(spec, ensure_ascii=False), encoding='utf-8')
            written = ui.guide_site(root / 'guide.page.json', root / 'site', repository='example/widget', root=root,
                                    features=[root / 'widget.py'], overlay=root / 'overlay')
            self.assertIn(root / 'overlay' / 'overlay.md', written)
            self.assertEqual((root / 'overlay' / 'overlay.md').read_text(encoding='utf-8'), '## üß™ Âûã √ó ÂÆüÁâ©: Widget Âà©Áî®„Ç¨„Ç§„Éâ\n\n‚úÖ Èáç„Å™„Çã\n')
            for width in (360, 1280):
                self.assertTrue((root / 'overlay' / f'overlay-{width}.png').read_bytes().startswith(b'\x89PNG'))
            built = (root / 'site' / 'index.html').read_text(encoding='utf-8')
            self.assertIn('<html lang="ja"', built)
            badges = re.search(r'<p class="ui-badges">.*?</p>', built)[0]
            moved = built.replace(badges, '', 1).replace('<section class="ui-panel">', badges + '<section class="ui-panel">', 1)
            moved = moved.replace('<html lang="ja"', '<html lang="en"', 1).replace('data-ui-chrome lang="ja"', 'data-ui-chrome lang="en"', 1)
            moved = moved.replace('<h2>‚ñ∂Ô∏è ÂÆüË°å</h2>', '<h2>‚ñ∂Ô∏è „Çà„Åè‰Ωø„ÅÜ„Ç≥„Éû„É≥„Éâ</h2>', 1)
            found = ui.page_overlay(ui.guide_model(spec, 'example/widget'), moved, widths=(360,), pictures=root / 'moved')
            said = ' | '.join(found)
            self.assertLess(built.index('<h2>üì• ÂèñÂæó</h2>'), built.index('<h2>‚ñ∂Ô∏è ÂÆüË°å</h2>'))
            for mark in ('360px üåê Ë®ÄË™û Âûã ja ¬∑ ÂÆüÁâ© en', '360px üß± ‰∏¶„Å≥', 'üè∑ tab Âûã„Äåüß© Ê©üËÉΩ‰∏ÄË¶ß„Äç¬∑ ÂÆüÁâ©„Äåüß© Features„Äç', 'üìê tab',
                         'üè∑ section Âûã„Äå‚ñ∂Ô∏è ÂÆüË°å„Äç¬∑ ÂÆüÁâ©„Äå‚ñ∂Ô∏è „Çà„Åè‰Ωø„ÅÜ„Ç≥„Éû„É≥„Éâ„Äç'):
                self.assertIn(mark, said)
            width, height, rgba = studio.studio_png_decode((root / 'moved' / 'overlay-360.png').read_bytes())
            red = sum(1 for i in range(0, len(rgba), 4) if rgba[i] > 200 and rgba[i + 1] < 80 and rgba[i + 2] < 80)
            self.assertGreater(red, 200)


    def test_guide_overlay_keeps_optional_runbook_actions_out_of_shared_navigation(self):
        # The model keeps the verification tab but omits its interactive records.
        spec = {"schema": ui.PAGE_SCHEMA, "title": "Widget", "blocks": [
            {"type": "tabs", "id": "guide", "tabs": [
                {"label": "üß© Ê©üËÉΩ‰∏ÄË¶ß", "blocks": [
                    {"type": "section", "title": "üì• ÂèñÂæó", "blocks": [{"type": "text", "text": "Get"}]},
                    {"type": "section", "title": "‚ñ∂Ô∏è ÂÆüË°å", "blocks": [{"type": "text", "text": "Run"}]}]},
                {"label": "üî¨ Ê§úË®º„Ç¨„Ç§„Éâ", "blocks": [
                    {"type": "runbook", "id": "check", "books": [
                        {"label": "Check", "runbook": {"key": "guide/check", "steps": [
                            {"id": "check", "title": "Check", "command": "python --version"}]}}]}]}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "page.json"
            source.write_text(json.dumps(spec), encoding="utf-8")
            ui.guide_site(source, root / "site", repository="example/widget", features=["-"])
            actual = root / "site" / "index.html"
            effective = json.loads(actual.with_name("guide.page.json").read_text(encoding="utf-8"))
            model = ui.guide_model(effective, "example/widget")
            self.assertIn('data-chrome-io', actual.read_text(encoding="utf-8"))
            self.assertEqual(ui.page_overlay(model, actual, widths=(320, 360, 1280)), [])

    def test_the_overlay_loads_the_published_assets_at_the_same_document_url(self):
        """Both pages load real relative CSS, images and module imports over HTTP, including an authored base href.
        The model gets the actual page's URL without writing into the published tree; browser storage stays isolated."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'public root'
            guide = root / 'ÊâãÂºï„Åç #?'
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
            read = ui.overlay_frame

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
                    with mock.patch.object(ui, 'overlay_frame', side_effect=inspect):
                        self.assertEqual(ui.page_overlay(html, entry, site_root=root, widths=widths, pictures=pictures), [])
                    self.assertEqual(len(seen), 2 * len(widths))
                    self.assertEqual({row['url'] for row in seen}, {seen[0]['url']})
                    self.assertTrue(seen[0]['url'].startswith('http://127.0.0.1:'))
                    for row in seen:
                        self.assertEqual(row['path'], '/ÊâãÂºï„Åç #?/index.html')
                        self.assertEqual(row['base'], '/ÊâãÂºï„Åç #?/assets/' if base else '/ÊâãÂºï„Åç #?/index.html')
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
            read, seen = ui.overlay_frame, []

            def inspect(page):
                seen.append(page.evaluate('''() => ({heading: document.querySelector("h1").textContent,
                    fetched: document.querySelector("#fetched").textContent, reloaded: globalThis.overlayReloaded})'''))
                return read(page)

            with mock.patch.object(ui, 'overlay_frame', side_effect=inspect):
                found = ui.page_overlay(document('Expected model'), entry, site_root=root, widths=(360,))
            self.assertEqual(seen, [
                {'heading': 'Expected model', 'fetched': 'Actual wrong', 'reloaded': True},
                {'heading': 'Actual wrong', 'fetched': 'Actual wrong', 'reloaded': True}])
            self.assertIn('360px üè∑ heading Âûã„ÄåExpected model„Äç¬∑ ÂÆüÁâ©„ÄåActual wrong„Äç', found)
            self.assertFalse(any('‚ö†Ô∏è' in line for line in found), found)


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
                found = ui.page_overlay(html, entry, site_root=root, widths=(360,), pictures=pictures)
                collisions.assert_called_once()
            self.assertEqual(len(found), 1, found)
            self.assertIn('360px üí• „Å∂„Å§„Åã„Çã', found[0])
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
            found = ui.page_overlay(html, entry, site_root=root, widths=(360,))
            for side in ('Âûã', 'ÂÆüÁâ©'):
                lines = '\n'.join(line for line in found if line.startswith(f'360px {side} '))
                for name in ('missing.css', 'missing.js', 'missing.png', 'broken.png', 'network.js', 'overlay fixture exploded'):
                    self.assertIn(name, lines, (side, found))
                self.assertIn('HTTP 404', lines)
                self.assertIn('requestfailed', lines)
                self.assertIn('JavaScript', lines)
            self.assertFalse(any(mark in '\n'.join(found) for mark in ('üåê', 'üß±', 'üè∑', 'üìê', 'üí•')), found)


    def test_saved_guide_model_checks_assets_changed_by_a_later_build_without_regeneration(self):
        """The guide is built once, then final relative image bytes are checked once; neither mode repairs the publication."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public, site = root / 'public root', root / 'public root/nested guide'
            image = public / 'shared/logo.png'
            image.parent.mkdir(parents=True)
            image.write_bytes(studio.studio_png_encode(16, 8, bytes([32, 128, 64, 255]) * 128))
            source, model = root / 'source.page.json', root / 'reference/model.html'
            source.write_text(json.dumps({'schema': ui.PAGE_SCHEMA, 'title': 'Final artifact guide', 'blocks': [
                {'type': 'image', 'src': '../shared/logo.png', 'alt': 'Published logo'}]}), encoding='utf-8')
            with mock.patch.object(ui, 'page_overlay', side_effect=AssertionError('no browser during generation')), \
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
                    with mock.patch.object(ui, 'guide_site', side_effect=AssertionError('must not regenerate')), \
                            mock.patch.object(ui, 'page_overlay', wraps=ui.page_overlay) as overlay, \
                            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(ui.main(['--overlay-model', str(model), '--site', str(site), '--overlay-root', str(public),
                                                  '--overlay', mode, '--output-dir', str(evidence)]), code)
                    self.assertEqual(overlay.call_count, 1)
                    self.assertEqual(model.read_bytes(), saved)
                    self.assertEqual(before, {p.relative_to(public): p.read_bytes() for p in public.rglob('*') if p.is_file()})
                    report = (evidence / 'overlay.md').read_text(encoding='utf-8')
                    if changed:
                        for side in ('Âûã', 'ÂÆüÁâ©'):
                            self.assertIn(f'{side} ‚ö†Ô∏è Ë≥áÁî£ ÁîªÂÉè„ÇíË™≠„ÅøËæº„ÇÅ„Å™„ÅÑ /shared/logo.png', report)
                        self.assertNotIn('‚úÖ Èáç„Å™„Çã', report)
                    else:
                        self.assertIn('‚úÖ Èáç„Å™„Çã', report)
                    for width in (360, 1280):
                        w, h, _ = studio.studio_png_decode((evidence / f'overlay-{width}.png').read_bytes())
                        self.assertEqual((w, h), (width, 800))
                        self.assertEqual((w % 8, h % 8), (0, 0))
                    self.assertFalse(list(public.rglob('overlay*')))


    def test_the_lab_draws_one_display_per_tank_and_one_knob_per_pipe_on_one_grid(self):
        """üêç pylab without Pyodide (a stand-in Worker answers the module's JSON): üìä one per item that says what it holds and üéõ one per
        knob, both on one grid of equal cells. A case with 8 tanks and 13 pipes adds cells on the same columns, and at 360 and 1280 px
        nothing lies on anything (overlay_frame ‚Üí BTK overlay_collisions)."""
        from btklib.element_overlay import overlay_collisions

        def answer(tanks, pipes):
            return json.dumps({"figures": [], "status": f"{tanks} ÊßΩ ¬∑ {pipes} ÁÆ°", "details": "", "focus": "t0", "text": "",
                               "items": [[f"t{i}", f"ÊßΩ{i}", f"{i * 1.5:g} L"] for i in range(tanks)],
                               "knobs": [{"index": i, "label": f"ÁÆ°{i}‚Üí{i + 1} rate" + (" „Å®Èï∑„ÅÑÂêçÂâç„ÅÆÁÆ°" * (i % 3)), "value": i + 1} for i in range(pipes)]}, ensure_ascii=False)
        cases = {"small": answer(3, 2), "large": answer(8, 13)}
        stand_in = ("const cases = " + json.dumps(cases, ensure_ascii=False) + """; let last = null;
            globalThis.Worker = class { constructor() { this.l = {}; } addEventListener(t, f) { (this.l[t] ??= []).push(f); }
              removeEventListener() {} terminate() {}
              postMessage([n, name, args]) { const reply = name === "boot" ? "ok" : name === "load" ? (last = cases[args[0]]) : last;
                setTimeout(() => (this.l.message || []).forEach(f => f({data: [n, null, reply]})), 0); } };""")
        page_html = ui.component_document("pylab", sources="python.json", module="lab", pyodide="https://cdn.jsdelivr.net/pyodide/",
                                          renderer="./renderer.mjs",
                                          presets=[{"label": "üß™ small", "text": "small"}, {"label": "üß™ large", "text": "large"}])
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
                        self.assertEqual([t for _, _, t, *_ in small["gauges"]], ["üìä ÊßΩ0 0 L", "üìä ÊßΩ1 1.5 L", "üìä ÊßΩ2 3 L"])
                        self.assertEqual(len(small["knobs"]), 2)
                        page.select_option('[data-pylab-preset]', label='üß™ large')
                        page.wait_for_function("document.querySelectorAll('[data-pylab-knobs] > *').length === 13")
                        large = page.evaluate(read)
                        self.assertEqual((len(large["gauges"]), len(large["knobs"])), (8, 13))
                        cell = small["gauges"][0][1]
                        columns = {round(left) for left, *_ in large["gauges"] + large["knobs"]}
                        for left, w, *_ in small["gauges"] + small["knobs"] + large["gauges"] + large["knobs"]:
                            self.assertLess(abs(w - cell), 1, width)                                     # üìê equal cells
                            self.assertIn(round(left), columns)                                          # üìê on the same columns
                        for row in (large["gauges"], large["knobs"]):                                    # üìê one row's fields at one height
                            for top in {round(t) for *_, t, _ in row}:
                                self.assertEqual(len({round(f) for *_, t, f in row if round(t) == top}), 1, (width, top))
                        self.assertGreaterEqual(len(columns), 2)                                       # üì± two columns even at 360 px
                        self.assertEqual(overlay_collisions(ui.overlay_frame(page)["groups"]), ([], []), width)   # üí• nothing lies on anything
                        self.assertEqual(errors, [])
                        context.close()
                finally:
                    browser.close()

class PylabRecoveryBrowserTests(unittest.TestCase):
    """Public pylab and a real module Worker, Pyodide and Plotly: failed startup stays stopped until „ÄåÈÅ©Áî®„Äç.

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
        document = ui.component_document('pylab', sources='python.json', module='lab', pyodide=PYLAB_RUNTIME,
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
        expect(page.locator('[data-pylab-status]')).to_contain_text('„ÄåÈÅ©Áî®„Äç')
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
        expect(page.locator('[data-pylab-status]')).to_contain_text('„ÄåÈÅ©Áî®„Äç')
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


AUDIT_ROWS = [('Aoi', 'Â§±Êïó', 'pins'), ('Ironmate', 'ÊàêÂäü', '‚Äî'), ('markdown', 'ÂÆüË°å‰∏≠', 'pages'), ('olnm', 'ÊàêÂäü', 'guide'), ('xprobe', 'Â§±Êïó', 'lock')]
AUDIT_STATES = (('fail', 'Â§±Êïó'), ('pass', 'ÊàêÂäü'), ('running', 'ÂÆüË°å‰∏≠'))


def operations_page():
    """The Observatory's audit view as PSWB parts: heading with a stamp, a notice, a table whose rows carry a state, a state filter and
    the page's data as a JSON download. No script of its own: records.js binds the filter and the download."""
    from pysaiyanweboo import (bundled_css, download_json, filter_input, module_script, js_source, notice, page_heading, records_board,
                        render_document, status_filter, table)
    state = {label: token for token, label in AUDIT_STATES}
    data = {'schema': 'audit-demo/1', 'rows': [dict(zip(('repo', 'ci', 'issue'), r)) for r in AUDIT_ROWS]}
    body = ('<main class="ui-page">'
            + page_heading('Ë¶™Â≠ê„É™„Éù„Ç∏„Éà„É™Áõ£Êüª', eyebrow='ENGINEERING HEALTH', lead='Ê∞ó„Å•„Åè„ÄÇÊèÉ„Åà„Çã„ÄÇÊ¨°„ÅÆÈÄ±„Å∏„Å§„Å™„Åê„ÄÇ',
                           chips=[('Âà©Áî®Â∞éÁ∑ö„ÉªË≤¨ÂãôÁßªÁÆ° ‚Üó', './component-ops/'), 'Ëá™ÂãïÊõ¥Êñ∞„Å™„Åó'],
                           stamp={'label': 'Ë¶≥Ê∏¨Êó• / JST', 'value': '2026.11.12', 'note': 'gh_identity „ÅÆÂåøÂêçË¶≥Ê∏¨\nGitHub „Å∏„ÅÆÊõ∏Ëæº„Åø„Å™„Åó'})
            + notice('Â§±Êïó„Åå 2 ‰ª∂„ÅÇ„Çä„Åæ„Åô„ÄÇÂõ∫ÂÆö SHA „ÅÆÊõ¥Êñ∞„ÇíÂÖà„Å´„ÄÇ', tone='block', title='ÂÑ™ÂÖà')
            + records_board('<div class="ui-records-bar">' + filter_input('audit', id='audit-search', label='Ê§úÁ¥¢')
                            + status_filter('audit', AUDIT_STATES, id='audit-ci', label='CI', all_label='„Åô„Åπ„Å¶„ÅÆ CI')
                            + download_json(data, id='audit-data', filename='audit-2026-11-12.json', label='‚Üì Áõ£Êüª„Éá„Éº„Çø') + '</div>'
                            + table(('„É™„Éù„Ç∏„Éà„É™', 'CI', 'Ë™≤È°å'), AUDIT_ROWS, id='audit', row_statuses=[state[r[1]] for r in AUDIT_ROWS]), id='audit-board')
            + '</main>' + module_script(js_source('records.js')))
    return render_document(trusted_html=body, title='Áõ£Êüª', css=bundled_css()), data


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
    """üñºÔ∏è stage_html + üß≠ pager_html on a phone: the slide keeps 16:9 and stays at the top while the page scrolls, every pager variant is one
    data-ui-pager word away (no reload) and fits without overflow or overlap, each moves the page its own way, a tap keeps a text field's focus,
    and on its side the stage takes the whole height. ``PSWB_GIFS`` keeps component-stage-pager.gif (btklib.gif_recorder.gif_targets_from naming)."""

    def test_the_stage_stays_put_and_every_pager_variant_moves_the_page(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        from pysaiyanweboo import PAGER_PARTS, bundled_css, component_parts, module_script, pager_variants, render_document
        faces = ['1Ô∏è‚É£', '2Ô∏è‚É£', '3Ô∏è‚É£', '4Ô∏è‚É£', '5Ô∏è‚É£', '6Ô∏è‚É£']
        svg = ('<svg viewBox="0 0 160 90" xmlns="http://www.w3.org/2000/svg"><rect width="160" height="90" fill="#fff"/>'
               '<text id="face" x="80" y="58" text-anchor="middle" font-size="40">1Ô∏è‚É£</text></svg>')
        stage, pager = component_parts('stage', svg, label='Slide'), component_parts('pager', 5, keys=True, label='Slides', id='pager')
        glue = (f'const faces={json.dumps(faces)};window.seen=[];window.pagerSet=pagerSet;'
                'document.addEventListener("ui-pager",e=>{seen.push(e.detail.index);document.getElementById("face").textContent=faces[e.detail.index]});')
        filler = ''.join(f'<p>{i}</p>' for i in range(40))
        html = render_document(trusted_html='<main class="ui-page">' + stage['html'] + '<p>' + pager['html'] + '</p><textarea id="note" rows="2"></textarea>'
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
                    self.assertEqual((at(), page.evaluate('seen'), page.locator('#face').text_content()), ('3/5', [1, 2], '3Ô∏è‚É£'))
                    page.mouse.wheel(0, 900)
                    page.wait_for_function('scrollY > 400')
                    cam.hold(400)
                    self.assertEqual(round(box()['y']), 0)                                       # pinned: the slide stays at the top
                    page.evaluate('scrollTo(0, 0)')
                    shown = lambda: nav.evaluate('e => [...e.children].filter(c => c.checkVisibility()).map(c => c.dataset.uiPagerPart)')
                    rects = lambda: nav.evaluate('e => [...e.children].filter(c => c.checkVisibility()).map(c => { const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom] })')
                    moves = {'dpad': [('down', '5/5'), ('up', '1/5')], 'ends': [('last', '5/5'), ('first', '1/5')], 'arrows': [('next', '2/5')]}
                    for variant in pager_variants():
                        nav.evaluate('(e, v) => e.dataset.uiPager = v', variant)                  # no reload: one attribute
                        self.assertEqual(shown(), [p for p, _, _, shows in PAGER_PARTS if variant in shows.split()], variant)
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
                    self.assertEqual(at(), '5/5')                                                  # keys: ‚Üê/‚Üí/Home/End off a text field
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
            ("capacity", "‰ªªÊÑè„ÅÆ„Éï„Ç°„Ç§„É´„ÇíÈÅ∏„Å∂_LongLabel" * 4), ("second", "ÊØîËºÉ„Åô„Çã„Éï„Ç°„Ç§„É´"))]
        selectors = [selector for key in ("capacity", "second")
                     for selector in (f"#{key} > label", f"#{key}-file", f"#{key}-result")]
        filename = '<img src=x onerror=alert(1)>Êó•Êú¨Ë™û„Å®Ëã±Êï∞Â≠ó_very_long_filename' * 2 + ".bin"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for theme in ("modern", "github-like"):
                spec = {"schema": ui.PAGE_SCHEMA, "title": "„Éï„Ç°„Ç§„É´„ÅÆÂÆπÈáè", "theme": theme,
                        "blocks": [{"type": "section", "title": "Base64„ÅÆÈï∑„Åï", "blocks": blocks}]}
                source = root / "guide.json"
                source.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
                for hosted in (False, True):
                    ui.guide_site(source, root / f"{theme}-{int(hosted)}", root=root,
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
                                            expect(output).to_have_text("„Éï„Ç°„Ç§„É´Êú™ÈÅ∏Êäû")
                                            first.set_input_files({"name": filename, "mimeType": "application/octet-stream", "buffer": b"1234"})
                                            expected = (filename + "\nÂÖÉ„Éá„Éº„Çø: 4 bytes\nBase64: 8 ÊñáÂ≠ó\nPNG data URI„Å™„Çâ: 30 ÊñáÂ≠ó")
                                            self.assertEqual(output.text_content(), expected)
                                            expect(page.locator("#second-result")).to_have_text("„Éï„Ç°„Ç§„É´Êú™ÈÅ∏Êäû")
                                            expect(output.locator("img,script")).to_have_count(0)
                                            second.set_input_files({"name": "empty.bin", "mimeType": "application/octet-stream", "buffer": b""})
                                            expect(page.locator("#second-result")).to_have_text(
                                                "empty.bin\nÂÖÉ„Éá„Éº„Çø: 0 bytes\nBase64: 0 ÊñáÂ≠ó\nPNG data URI„Å™„Çâ: 22 ÊñáÂ≠ó")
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
                                            self.assertGreaterEqual(ui.contrast_ratio(*colors), 4.5)
                                            first.set_input_files([])
                                            expect(output).to_have_text("„Éï„Ç°„Ç§„É´Êú™ÈÅ∏Êäû")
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
    """‚ö†Ô∏è input_field(..., error=) (#269 ÊäïÁ®ø 2-12) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the field is
    invalid, the message sits next to it and is the describedby, the keyboard can reach the field and hear the message, setInputError
    and the ui-input-error event set or clear it, and nothing shakes."""

    def test_the_error_is_on_the_field_on_both_sizes(self):
        parts = ui.component_parts('input', id='mail', label='„É°„Éº„É´', value='ng', type='email', error='ÂΩ¢Âºè„ÅåÈÅï„ÅÑ„Åæ„Åô')
        clear = ui.input_field(id='name', label='ÂêçÂâç', value='a')
        body = ('<main class="ui-page">' + parts['html'] + clear + '</main>'
                + ui.module_script(parts['js'] + 'window.setInputError=setInputError;'))
        with serve_pages({'input.html': render_document(trusted_html=body, title='Input error', css=bundled_css())}) as origin:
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
                            expect(message).to_have_text('ÂΩ¢Âºè„ÅåÈÅï„ÅÑ„Åæ„Åô')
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
                            page.evaluate('setInputError(document.querySelector("#name"), "Áü≠„Åô„Åé„Åæ„Åô")')
                            expect(page.locator('#name')).to_have_attribute('aria-invalid', 'true')
                            expect(page.locator('#name')).to_have_attribute('aria-describedby', 'name-error')
                            expect(page.locator('#name-error')).to_have_text('Áü≠„Åô„Åé„Åæ„Åô')
                            page.evaluate('setInputError(document.querySelector("#mail"), "„ÇÇ„ÅÜ‰∏ÄÂ∫¶")')
                            expect(page.locator('#mail-error')).to_have_text('„ÇÇ„ÅÜ‰∏ÄÂ∫¶')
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
                            page.evaluate('setInputError(document.querySelector("#mail"), "ÂΩ¢Âºè„ÅåÈÅï„ÅÑ„Åæ„Åô")')
                            from pysaiyanweboo import CANDIDATE_THEMES, THEMES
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
    """‚úÖ askConfirm (confirm.js, carried by the image studio) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the shared
    sheet asks, its confirm says yes, cancel, ‚úñÔ∏è, Esc and the backdrop say no, and each answer takes the sheet away. ``PSWB_GIFS`` keeps ask-confirm.gif."""

    def test_the_shared_sheet_asks_and_every_way_out_answers(self):
        body = ('<main class="ui-page"><button id="go" class="ui-button" type="button">go</button><output id="said"></output></main>'
                + ui.module_script('import{askConfirm}from"./js/confirm.js";const said=document.getElementById("said");'
                                   'document.getElementById("go").onclick=async()=>{said.textContent="‚Ä¶";'
                                   'said.textContent=String(await askConfirm("ÁΩÆ„ÅçÊèõ„Åà„Åæ„Åô„ÅãÔºü",{confirmLabel:"ÁΩÆ„ÅçÊèõ„Åà„Çã"}))};'))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'index.html').write_text(render_document(trusted_html=body, title='Ask', css=bundled_css()), encoding='utf-8')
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
                                    self.assertEqual(sheet.get_attribute('aria-label'), 'ÁΩÆ„ÅçÊèõ„Åà„Åæ„Åô„ÅãÔºü')
                                    self.assertEqual(sheet.locator('.ui-confirm-message').text_content(), 'ÁΩÆ„ÅçÊèõ„Åà„Åæ„Åô„ÅãÔºü')
                                    self.assertEqual(sheet.locator('button').all_text_contents(), ['‚úñÔ∏è', 'ÁΩÆ„ÅçÊèõ„Åà„Çã', '„ÇÑ„ÇÅ„Çã'])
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
    """üîò switch_html (#269 02) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): a tap or a click on the track or the words,
    Space and Enter toggle it, the role is switch and the state its aria-checked, a disabled one stays put, and without scripts it is still a checkbox."""

    def test_the_switch_toggles_by_touch_click_and_keys_on_both_sizes(self):
        parts = ui.component_parts('switch', 'ÈÄöÁü•', id='notify')
        locked = ui.switch_html('Ê©üÂÜÖ„É¢„Éº„Éâ', id='locked', checked=True, disabled=True, on='ON', off='OFF')
        body = ('<main class="ui-page"><form id="form">' + parts['html'] + '<br>' + locked + '</form></main>'
                + ui.module_script(parts['js'] + 'window.changes=0;document.getElementById("notify").addEventListener("change",()=>changes++);'))
        with serve_pages({'switch.html': render_document(trusted_html=body, title='Switch', css=bundled_css()),
                                      'plain.html': render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>', title='Switch', css=bundled_css())}) as origin:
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
                            switch = page.get_by_role('switch', name='ÈÄöÁü•')
                            word = lambda: page.locator('#notify ~ .ui-switch-state').evaluate('e => getComputedStyle(e, "::before").content')
                            press = (lambda target: target.tap()) if touch else (lambda target: target.click())
                            expect(switch).not_to_be_checked()
                            self.assertEqual(word(), '"„Ç™„Éï"')                                   # the state in words, not colour alone
                            press(switch)
                            expect(switch).to_be_checked()
                            self.assertEqual(word(), '"„Ç™„É≥"')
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
                            frozen = page.get_by_role('switch', name='Ê©üÂÜÖ„É¢„Éº„Éâ')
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
                    switch = page.get_by_role('switch', name='ÈÄöÁü•')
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
        rows = [("Ironmate", "CIÂ§±Êïó|Á´∂Âêà", "now", "todo", "alpha"), ("Ironmate", "", "past", "todo", "beta"), ("PySaiyanWeBoo", "Á´∂Âêà", "now", "block", "gamma")]
        body = "".join(f'<tr data-status="{st}" data-facet-repo="{r}" data-facet-risk="{risk}" data-facet-now="{now}"><td>{name}</td></tr>' for r, risk, now, st, name in rows)
        page = render_document(trusted_html=ui.records_board(
            ui.filter_input("rows", id="q", count_id="n") + ui.status_filter("rows", id="st") + ui.facet_filter("rows", "repo", ["Ironmate", "PySaiyanWeBoo"], id="repo", label="üì¶")
            + ui.facet_filter("rows", "risk", ["CIÂ§±Êïó", "Á´∂Âêà"], id="risk", label="‚ö†Ô∏è") + ui.facet_toggle("rows", "now", id="past", label="üï∞Ô∏è", off="now")
            + f'<output id="n"></output><table id="rows"><tbody>{body}</tbody></table>') + ui.module_script(ui.js_source("records.js")), title="facets")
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
                    p.select_option("#risk", "Á´∂Âêà")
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
        cells = [(name, ui.draft_select(ui.STEP_STATUSES, key=f"v:{name}", id=f"s-{name}", label="üìç", selected=st, status=True))
                 for name, st, _ in rows]
        board = ui.records_board(ui.facet_filter("t", "repo", ["Ironmate", "Aoi"], id="repo", label="üì¶") + ui.status_filter("t", id="st")
                                 + ui.records_io(filename="v.json") + ui.table(("name", "state"), cells, id="t", trusted_html=True,
                                 row_statuses=[st for _, st, _ in rows], row_facets=[{"repo": [r]} for *_, r in rows]), id="b")
        view = render_document(trusted_html=board, title="üìã board")
        parts = ui.component_parts("views", [{"source": "index.html#board", "document": view}], at="index.html")
        page = render_document(trusted_html=parts["html"] + '<script type="module" src="r.js"></script>' + ui.module_script(parts["js"]) +
                               ui.module_script('import {mount} from "./r.js";mount(document);mount(document);'), title="views", css=ui.bundled_css() + parts["css"])
        with serve_pages({"index.html": page, "r.js": ui.js_source("records.js")}) as origin:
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
                    self.assertEqual(len(downloads), 1)                               # üîÅ mounted three times, bound once
                    self.assertEqual(errors, [])
                    gif = gif_recorder.encode_gif(cam.shots)
                    self.assertTrue(gif.startswith(b"GIF89a"))
                    if os.environ.get("PSWB_GIFS"):
                        gif_recorder.gif_targets_from(os.environ["PSWB_GIFS"], ["component-records-views"])["component-records-views"].write_bytes(gif)
                finally:
                    browser.close()


class JournalBrowserTests(unittest.TestCase):
    """üßæ journal (a pswb-page/1 block) on a phone: record, filter, edit, delete with two taps, keep over a reload, ‚Üì‚Üë JSON, the üÜö pair table."""

    def test_record_filter_edit_delete_reload_and_round_trip(self):
        block = {"type": "journal", "id": "lab", "title": "üßæ Ë®òÈå≤", "fields": [
            {"name": "date", "label": "üìÖ", "kind": "datetime", "required": True},
            {"name": "type", "label": "üè∑Ô∏è", "kind": "choice", "options": ["Ê∏¨ÂÆö", "ÂõûÂ∏∞"], "required": True, "facet": True},
            {"name": "exec", "label": "‚ñ∂Ô∏è", "kind": "choice", "options": ["Êú™ÂÆüË°å", "ÂÆå‰∫Ü"]}, {"name": "title", "label": "üìù", "kind": "text", "required": True, "wide": True},
            {"name": "model", "label": "ü§ñ", "kind": "text"}, {"name": "mode", "label": "üîÄ", "kind": "choice", "options": ["ÁÑ°Âäπ", "ÊúâÂäπ"]},
            {"name": "correct", "label": "‚úÖ", "kind": "count", "when": {"field": "exec", "value": "ÂÆå‰∫Ü"}}, {"name": "judged", "label": "‚öñÔ∏è", "kind": "count"}],
            "ratios": [{"label": "üéØ", "of": "correct", "per": "judged"}], "pairs": {"by": ["model"], "split": "mode", "columns": ["ÁÑ°Âäπ", "ÊúâÂäπ"], "ratio": "üéØ"},
            "entries": [{"id": "s1", "date": "2026-11-14T10:28", "type": "Ê∏¨ÂÆö", "title": "üìå seed", "exec": "ÂÆå‰∫Ü", "model": "m", "mode": "ÊúâÂäπ", "correct": 3, "judged": 4}]}
        page = ui.page_document({"schema": "pswb-page/1", "title": "üßæ journal", "theme": "green", "blocks": [block]})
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
                    form.locator("[name=type]").select_option("ÂõûÂ∏∞")
                    form.locator("[name=title]").fill("off run")
                    form.locator("[name=model]").fill("m")
                    form.locator("[name=mode]").select_option("ÁÑ°Âäπ")
                    form.locator("[name=correct]").fill("2")
                    form.locator("[name=judged]").fill("4")
                    p.click("[data-ui-journal-save]")
                    expect(p.locator("[data-ui-journal-status]")).to_have_text("‚ö†Ô∏è ‚úÖÔºö‚ñ∂Ô∏è„Åå„ÄåÂÆå‰∫Ü„Äç„ÅÆ„Å®„Åç„Å†„Åë")   # the check the Python side shares
                    form.locator("[name=exec]").select_option("ÂÆå‰∫Ü")
                    p.click("[data-ui-journal-save]")
                    expect(p.locator("[data-ui-journal-status]")).to_have_text("‚úÖ Ë®òÈå≤")
                    expect(entries).to_have_count(2)
                    expect(p.locator("[data-ui-journal-pairs] td").nth(1)).to_have_text("2/4 (50.00%)")
                    cam.hold(400)
                    p.select_option("[data-ui-journal-facet]", "ÂõûÂ∏∞")
                    expect(entries).to_have_count(1)
                    p.click("[data-ui-journal-edit]")
                    form.locator("[name=title]").fill("off run ‚úèÔ∏è")
                    p.click("[data-ui-journal-save]")
                    expect(entries.first.locator("h3")).to_have_text("off run ‚úèÔ∏è")
                    cam.hold(400)
                    p.reload()
                    expect(entries).to_have_count(2)                                    # kept in this browser
                    with p.expect_download() as saved:
                        p.click("[data-ui-journal-export]")
                    exported = Path(saved.value.path()).read_bytes()
                    self.assertEqual([e["title"] for e in json.loads(exported)["entries"]], ["off run ‚úèÔ∏è"])
                    p.click("[data-ui-journal-delete]")
                    expect(entries).to_have_count(2)                                    # the first tap only arms it
                    p.click("[data-ui-journal-delete]")
                    expect(entries).to_have_count(1)
                    cam.hold(400)
                    p.set_input_files("[data-ui-journal-import]", files=[{"name": "lab-journal.json", "mimeType": "application/json", "buffer": exported}])
                    expect(p.locator("[data-ui-journal-status]")).to_have_text("‚Üë 1")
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
        from pysaiyanweboo import component_document
        html = component_document('rows', ['Alpha', 'Beta <b>', 'Gamma', 'Delta' + 'wide' * 40], label='Layers', document_title='Rows')
        parts = ui.component_parts('rows', ['One', 'Two'], label='Linked')
        linked = ui.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main><script type="module">import {bindRows, refreshRows} from "./rows.js";'
                                    'window.rowsApi = {bindRows, refreshRows};</script>', title='Rows', css=ui.bundled_css() + parts['css'])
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
                            press(row('0').locator('[data-ui-row-act="down"]'))                         # ‚¨áÔ∏è Alpha: one place down
                            self.assertEqual(self.order(page), ['1', '0', '2', '3'])
                            expect(row('0').locator('[data-ui-row-act="down"]')).to_be_focused()
                            expect(row('0').locator('[data-ui-row-act="up"]')).to_be_enabled()
                            expect(row('1').locator('[data-ui-row-act="up"]')).to_be_disabled()
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Moved: Alpha (2/4)')
                            page.keyboard.press('Shift+Tab')                                            # keys: back to ‚¨ÜÔ∏è Alpha, Enter, then Space
                            expect(row('0').locator('[data-ui-row-act="up"]')).to_be_focused()
                            page.keyboard.press('Enter')
                            self.assertEqual(self.order(page), ['0', '1', '2', '3'])
                            expect(row('0').locator('[data-ui-row-act="down"]')).to_be_focused()           # ‚¨ÜÔ∏è is off at the top: the focus goes to ‚¨áÔ∏è
                            page.keyboard.press('Space')
                            self.assertEqual(self.order(page), ['1', '0', '2', '3'])
                            press(row('2').locator('[data-ui-row-act="down"]'))
                            self.assertEqual(self.order(page), ['1', '0', '3', '2'])
                            expect(row('2').locator('[data-ui-row-act="up"]')).to_be_focused()           # ‚¨áÔ∏è is off at the bottom: the focus goes to ‚¨ÜÔ∏è
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Moved: Gamma (4/4)')
                            page.evaluate("document.addEventListener('ui-rows', e => { if (e.detail.key === '3') e.preventDefault() }, {once: true})")
                            press(row('3').locator('[data-ui-row-act="delete"]'))                       # the page says no: nothing changes
                            self.assertEqual(self.order(page), ['1', '0', '3', '2'])
                            press(row('0').locator('[data-ui-row-act="delete"]'))                       # üóëÔ∏è Alpha: the next row's üóëÔ∏è takes the focus
                            self.assertEqual(self.order(page), ['1', '3', '2'])
                            expect(row('3').locator('[data-ui-row-act="delete"]')).to_be_focused()
                            expect(page.locator('[data-ui-rows-news]')).to_have_text('Deleted: Alpha')
                            page.keyboard.press('Enter')                                                # üóëÔ∏è by key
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
            {"question": "Q" + str(i+1), "choices": ["ÈÅï„ÅÜ", "Ê≠£Ëß£ " + "Èï∑„ÅÑÈÅ∏ÊäûËÇ¢" * 25],
             "answer": 1, "explain": "Ëß£Ë™¨ < 2", "formula": "Var(Y)=a¬≤Var(X)"}
            for i in range(3)
        ]
        spec = {"schema": ui.PAGE_SCHEMA, "title": "ÊºîÁøí", "blocks": [
            {"type": "study", "id": "first", "page_size": 2, "questions": questions},
            {"type": "study", "id": "second", "questions": questions[:1]},
        ]}
        with serve_pages({"study.html": ui.page_document(spec)}) as origin:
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
                            expect(root.locator("[data-study-score]")).to_have_text("1 / 3 Ê≠£Ëß£„ÉªË™§Á≠î 1„ÉªÊú™ÂõûÁ≠î 1")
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
                    self.assertIn("Ëß£Ë™¨ < 2", solution.inner_text())
                    context.close()
                finally:
                    browser.close()


class QuizBrowserTests(unittest.TestCase):
    """Real browser: mode tabs, immediate quiz grading, hints, score and retry."""

    def test_quiz_and_mode_panels_on_phone_and_desktop(self):
        spec = {"schema": ui.PAGE_SCHEMA, "title": "Â∑•Êàø", "blocks": [{
            "type": "mode-panels", "id": "lab", "panels": [
                {"mode": "simulation", "blocks": [
                    {"type": "text", "text": "Êù°‰ª∂„Å®Ë¶≥Ê∏¨"},
                    {"type": "tabs", "id": "nested", "tabs": [
                        {"label": "A", "blocks": [{"type": "text", "text": "inner A"}]},
                        {"label": "B", "blocks": [{"type": "text", "text": "inner B"}]},
                    ]},
                ]},
                {"mode": "explanation", "blocks": [{"type": "text", "text": "Ëß£Ë™¨„Éé„Éº„Éà"}]},
                {"mode": "quiz", "blocks": [{"type": "quiz", "id": "affine", "title": "Ë®àÁÆó„ÇØ„Ç§„Ç∫", "questions": [
                    {"question": "Var(Y) „ÅØÔºü", "choices": ["5", "20", "107"], "answer": 1,
                     "hints": ["ÂÆöÊï∞„ÅÆÂä†ÁÆó„Å´Ê≥®ÁõÆ", "ÂàÜÊï£„ÅØ a¬≤ ÂÄç"], "explain": "2¬≤ √ó 5 = 20"},
                    {"kind": "number", "question": "g „ÅØÔºü", "answer": 9.8, "tolerance": 0.05,
                     "unit": "m/s¬≤", "hint": "Âú∞ÁêÉË°®Èù¢", "explain": "„Åä„Çà„Åù 9.8 m/s¬≤"},
                    {"kind": "multi", "question": "ÂÅ∂Êï∞Ôºü", "choices": ["2", "3", "4"],
                     "answer": [2, 0], "explain": "2 „Å® 4"},
                    {"kind": "text", "question": "Ë®òÂè∑Ôºü", "answer": ["A&B", "A„Å®B"],
                     "explain": "ÊñáÂ≠óÂàó‰∏ÄËá¥"},
                ]}]},
            ]}]}
        with serve_pages({"quiz.html": ui.page_document(spec)}) as origin:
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
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("Ê≠£Ëß£")
                            expect(card.locator("[data-quiz-explain]")).to_be_visible()
                            card.locator("[data-quiz-submit]").click()
                            card = root.locator(".ui-quiz-card").nth(1)
                            card.locator("[data-quiz-number]").fill("9.8")
                            page.evaluate("document.addEventListener('ui-quiz-complete', e => window.quizResult=e.detail)")
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("Ê≠£Ëß£")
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
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("‰∏çÊ≠£Ëß£„ÄÇÊ≠£Ëß£: A. 2 / C. 4")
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
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("‰∏çÊ≠£Ëß£„ÄÇÊ≠£Ëß£: A&B / A„Å®B")
                            card.locator("[data-quiz-submit]").click()
                            expect(root.locator("[data-quiz-score]")).to_have_text("2 / 4 Ê≠£Ëß£")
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
                            expect(multi.locator("[data-quiz-feedback]")).to_have_text("Ê≠£Ëß£")
                            multi.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-text]")).to_have_value("")
                            card.locator("[data-quiz-text]").fill("A„Å®B")
                            card.locator("[data-quiz-submit]").click()
                            expect(card.locator("[data-quiz-feedback]")).to_have_text("Ê≠£Ëß£")
                            card.locator("[data-quiz-submit]").click()
                            expect(root.locator("[data-quiz-score]")).to_have_text("2 / 2 Ê≠£Ëß£")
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
                    self.assertIn("2¬≤ √ó 5 = 20", root.locator("[data-quiz-static]").first.inner_text())
                    context.close()
                finally:
                    browser.close()


class BusyProgressBrowserTests(unittest.TestCase):
    """‚è≥ busy_html (#269 04) and üìä progress_html (#269 05) outside the chat, on a phone (mobile-390x844) and a PC (desktop-1440x900): the status line
    is read while the region is aria-busy and says the done text after, the bar is a progressbar whose value, 0 and maximum reach the accessibility
    tree, value / maximum is written beside it as given, and indeterminate drops the value. Pages without an import use the ui-busy / ui-progress events."""

    def test_busy_and_progress_on_both_sizes(self):
        busy = ui.component_parts('busy', 'ÂÜôÁúü„ÇíË™≠„ÅøËæº„Åø‰∏≠‚Ä¶', trusted_html='<ul id="photos"><li>1</li></ul>', done='Ë™≠„ÅøËæº„Åø„Åæ„Åó„Åü', id='photos-busy')
        progress = ui.component_parts('progress', 'Êõ∏„ÅçÂá∫„Åó', id='export', value=0, maximum=8)
        body = ('<main class="ui-page">' + busy['html'] + progress['html'] + '</main>'
                + ui.module_script(busy['js'] + 'window.setProgress=setProgress;'))
        with serve_pages({'busy.html': render_document(trusted_html=body, title='Busy and progress', css=bundled_css())}) as origin:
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
                            expect(status).to_match_aria_snapshot('- status: ÂÜôÁúü„ÇíË™≠„ÅøËæº„Åø‰∏≠‚Ä¶')            # the mark is aria-hidden
                            expect(page.locator('#photos-busy [data-ui-busy-body]')).to_have_attribute('aria-busy', 'true')
                            self.assertTrue(page.locator('.ui-busy-mark').is_visible())
                            fire('#photos', 'ui-busy', {'busy': False})   # an event from inside the region
                            expect(status).to_match_aria_snapshot('- status: Ë™≠„ÅøËæº„Åø„Åæ„Åó„Åü')
                            expect(page.locator('#photos-busy [data-ui-busy-body]')).to_have_attribute('aria-busy', 'false')
                            self.assertFalse(page.locator('.ui-busy-mark').is_visible())
                            fire('#photos-busy', 'ui-busy', {'busy': True, 'text': '„ÇÇ„ÅÜ‰∏ÄÂ∫¶‚Ä¶'})
                            expect(status).to_match_aria_snapshot('- status: „ÇÇ„ÅÜ‰∏ÄÂ∫¶‚Ä¶')
                            bar = page.get_by_role('progressbar', name='Êõ∏„ÅçÂá∫„Åó')
                            expect(bar).to_have_count(1)
                            text = page.locator('.ui-progress-text')
                            expect(text).to_have_text('0 / 8')
                            self.assertEqual(ax('progressbar'), [{'name': 'Êõ∏„ÅçÂá∫„Åó', 'value': 0, 'valuemin': 0, 'valuemax': 8}])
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
    """‚≠ï progress_html(..., shape="ring") (#269 ÊäïÁ®ø 2-04) on a phone (mobile-390x844) and a PC (desktop-1440x900): the circle is a
    progressbar whose value, 0 and maximum reach the accessibility tree, value / maximum is written as given, the arc uses those same
    numbers (never rounded), and indeterminate drops the value. Pages without an import use the ui-progress event. Nothing moves."""

    def test_the_ring_reports_the_same_numbers_on_both_sizes(self):
        progress = ui.component_parts('progress', 'Êõ∏„ÅçÂá∫„Åó', id='export', value=0, maximum=8, shape='ring')
        waiting = ui.progress_html('Export', id='exp', shape='ring', indeterminate='Waiting')
        body = ('<main class="ui-page">' + progress['html'] + waiting + '</main>'
                + ui.module_script(progress['js'] + 'window.setProgress=setProgress;'))
        with serve_pages({'ring.html': render_document(trusted_html=body, title='Progress ring', css=bundled_css())}) as origin:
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
                            expect(page.get_by_role('progressbar', name='Êõ∏„ÅçÂá∫„Åó')).to_have_count(1)
                            expect(page.get_by_role('progressbar', name='Export')).to_have_count(1)
                            box = page.locator('[data-ui-progress]').filter(has=page.locator('#export'))
                            face = box.locator('.ui-progress-ring-face')
                            arc = box.locator('.ui-progress-ring-value')
                            text = box.locator('.ui-progress-text')
                            export_ax = lambda: next(row for row in ax() if row['name'] == 'Êõ∏„ÅçÂá∫„Åó')
                            expect(text).to_have_text('0 / 8')
                            self.assertEqual(export_ax(), {'name': 'Êõ∏„ÅçÂá∫„Åó', 'value': 0, 'valuemin': 0, 'valuemax': 8})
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
                            expect(text).to_have_text('‰∏çÂÆö')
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
    """üìè progress_html(shape="ticks"), ü´ô shape="tank" and üßá waffle_html on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): each is a
    progressbar with its value and maximum in the accessibility tree, "value / maximum" as given, the first value marks lit (filled, the rest
    outlined) or the tank's level at value of maximum; setProgress and the ui-progress event redraw them (marks made and dropped with the maximum);
    ticks and a waffle refuse a part step; nothing transitions or animates and nothing overflows."""

    def test_ticks_tank_and_waffle_show_the_same_numbers_on_both_sizes(self):
        ticks = ui.component_parts('progress', 'ÊâãÈ†Ü', id='ticks', value=7, maximum=10, shape='ticks')
        body = ('<main class="ui-page">' + ticks['html'] + ui.progress_html('Ê∞¥‰Ωç', id='tank', value=3, maximum=8, shape='tank')
                + ui.waffle_html('ÈÅîÊàê', id='waffle', value=72) + ui.progress_html('ÂæÖ„Å°', id='wait', maximum=4, shape='ticks')
                + ui.progress_html('Ê£í', id='plain', value=1, maximum=2) + '</main>'
                + ui.module_script(ticks['js'] + 'window.setProgress=setProgress;'))
        with serve_pages({'shapes.html': render_document(trusted_html=body, title='Progress shapes', css=bundled_css())}) as origin:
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

                            for key, label in (('ticks', 'ÊâãÈ†Ü'), ('tank', 'Ê∞¥‰Ωç'), ('waffle', 'ÈÅîÊàê'), ('wait', 'ÂæÖ„Å°')):
                                expect(page.get_by_role('progressbar', name=label)).to_have_count(1)
                            # üìè 7 of 10 ticks lit: filled, the rest outlined, all on the screen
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
                            # üßá 72 of 100 as 10 rows of 10
                            expect(text('waffle')).to_have_text('72 / 100')
                            self.assertEqual(native('waffle'), [72, 100])
                            self.assertEqual(marks('waffle'), [100, 72])
                            spots = box('waffle').locator('.ui-progress-dot').evaluate_all(
                                'ds => ds.map(d => { const r = d.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)] })')
                            self.assertEqual((len({x for x, _ in spots}), len({y for _, y in spots})), (10, 10))
                            self.assertEqual(spots[10][1] > spots[9][1], True)                     # the 11th dot starts the second row
                            # ü´ô 3 of 8: the level is 3/8 of the inside and stands on the floor
                            expect(text('tank')).to_have_text('3 / 8')
                            level = box('tank').locator('[data-ui-progress-tank]')
                            self.assertEqual((level.get_attribute('height'), box('tank').locator('svg').get_attribute('viewBox')), ('3', '0 0 1 8'))
                            inside = box('tank').locator('svg').evaluate('s => { const r = s.getBoundingClientRect(), b = parseFloat(getComputedStyle(s).borderTopWidth); return [r.top + b, r.bottom - b] }')
                            fill = level.bounding_box()
                            self.assertAlmostEqual(fill['height'], (inside[1] - inside[0]) * 3 / 8, delta=0.6)
                            self.assertAlmostEqual(fill['y'] + fill['height'], inside[1], delta=0.6)
                            # indeterminate ticks: none lit, and ‰∏çÂÆö beside them
                            expect(text('wait')).to_have_text('‰∏çÂÆö')
                            self.assertEqual(marks('wait'), [4, 0])
                            # setProgress and ui-progress redraw them, as given
                            set_('ticks', 3, 5)
                            expect(text('ticks')).to_have_text('3 / 5')
                            self.assertEqual(marks('ticks'), [5, 3])
                            set_('ticks', 12, 12)
                            self.assertEqual(marks('ticks'), [12, 12])
                            set_('ticks', None)
                            expect(text('ticks')).to_have_text('‰∏çÂÆö')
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
                            expect(text('tank')).to_have_text('‰∏çÂÆö')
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
        from pysaiyanweboo import CANDIDATE_THEMES, THEMES, component_document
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
    """component_document("carousel", slides, label=...) (#269 12): on a phone (390x844) a tap on ‚¨ÖÔ∏è ‚û°Ô∏è or a dot and a real touch swipe on the
    slide change it; on a PC (1440x900) clicks and ‚Üê/‚Üí/Home/End do. One slide shows at a time, the dots and n/N follow, ‚¨ÖÔ∏è ‚û°Ô∏è turn off at the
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
        """üéÆ carousel_html(shelf=True): on a phone the row of consoles scrolls sideways (the page itself never gets wider),
        each console snaps to the start, ‚úö screen ‚óè‚óè sit in one line with the name under them, and a tap opens the console's own page.
        ``PSWB_GIFS`` keeps component-console-shelf.gif."""
        from pysaiyanweboo import component_document
        cards = [{'title': name, 'href': f'{name.lower()}.html', 'text': text, 'emoji': emoji} for name, text, emoji in
                 (('SSIS', 'ÁßëÂ≠¶Ë®àÁÆó', 'üß™'), ('DRAgoWing', 'ÊèèÁîª', 'üêâ'), ('PSWB', 'ÂÖ±ÈÄöUI', 'üß©'), ('MAKIMONO', 'Â∑ªÁâ©', 'üìú'))]
        pages = {f'{c["title"].lower()}.html': ui.render_document(trusted_html=f'<main class="ui-page"><h1>{c["title"]}</h1></main>', title=c['title'])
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
                    self.assertEqual(first.locator('.ui-console-screen').evaluate('s => [s.clientWidth, s.clientHeight]'), [144, 96])   # üìê an <img>'s width and height
                    cam.hold(500)
                    page.mouse.move(300, boxes['screen']['y'] + boxes['screen']['height'] / 2)   # üñ±Ô∏è a sideways wheel over the row
                    for _ in range(2):
                        page.mouse.wheel(240, 0)
                        page.wait_for_timeout(400)
                        cam.hold(400)
                    page.wait_for_function('r => r.scrollLeft > 200', arg=row.element_handle())
                    page.wait_for_timeout(300)                                                       # üß≤ the snap settles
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
        from pysaiyanweboo import component_document
        slides = [{'src': 'red.svg', 'alt': 'Red', 'caption': 'A red card ' + 'wide' * 30}, {'src': 'green.svg', 'alt': 'Green'}, {'src': 'blue.svg', 'alt': 'Blue'}]
        files = {f'{c}.svg': self.SVG.format(c) for c in ('red', 'green', 'blue')}
        parts = ui.component_parts('carousel', slides, label='Linked', wrap=True)
        linked = ui.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main><script type="module">import {bindCarousel, showSlide} from "./carousel.js";'
                                    'window.carouselApi = {bindCarousel, showSlide};</script>', title='Carousel', css=ui.bundled_css() + parts['css'])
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
                            self.assertEqual(self.shown(page), [[0], [0], '1/3 ‚óè‚óã‚óã'])
                            prev, nxt = page.locator('[data-ui-carousel-go="prev"]'), page.locator('[data-ui-carousel-go="next"]')
                            expect(prev).to_be_disabled()
                            image = page.locator('[data-ui-slide]:not([hidden]) img')
                            if touch:
                                session = context.new_cdp_session(page)
                                nxt.tap()
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
                                box = page.locator('[data-ui-slide]:not([hidden]) img').bounding_box()
                                y = box['y'] + box['height'] / 2
                                self.swipe(session, 300, 100, y)                                        # ‚¨Ö a finger to the left: the next slide
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ‚óã‚óã‚óè'])
                                expect(nxt).to_be_disabled()
                                self.swipe(session, 300, 100, y)                                        # the last slide: no further
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ‚óã‚óã‚óè'])
                                self.swipe(session, 100, 300, y)                                        # ‚û° back
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
                                self.swipe(session, 200, 230, y)                                        # too short
                                self.swipe(session, 200, 260, y, y - 120)                               # mostly up and down: the page's own
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
                                page.locator('[data-ui-carousel-to="0"]').tap()
                                self.assertEqual(self.shown(page), [[0], [0], '1/3 ‚óè‚óã‚óã'])
                                self.assertEqual(page.evaluate('seen'), [{'index': i, 'count': 3} for i in (1, 2, 1, 0)])
                            else:
                                image.click()                                                           # a mouse press or drag on the slide is not a swipe
                                box = image.bounding_box()
                                page.mouse.move(box['x'] + 250, box['y'] + 60)
                                page.mouse.down()
                                page.mouse.move(box['x'] + 50, box['y'] + 60, steps=4)
                                page.mouse.up()
                                self.assertEqual(self.shown(page), [[0], [0], '1/3 ‚óè‚óã‚óã'])
                                session = context.new_cdp_session(page)
                                pen = lambda kind, x, y: session.send('Input.dispatchMouseEvent', {'type': kind, 'x': box['x'] + x, 'y': box['y'] + y, 'button': 'left',
                                                                                                   'buttons': 0 if kind == 'mouseReleased' else 1, 'clickCount': 1, 'pointerType': 'pen'})
                                for x0, y0, x1, y1 in ((250, 20, 190, 140), (250, 60, 50, 60)):                 # a pen: mostly down is not a swipe; to the left is
                                    pen('mousePressed', x0, y0)
                                    pen('mouseMoved', x1, y1)
                                    pen('mouseReleased', x1, y1)
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
                                prev.click()
                                nxt.click()
                                nxt.click()
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ‚óã‚óã‚óè'])
                                expect(nxt).to_be_disabled()
                                expect(page.locator('[data-ui-carousel]')).to_be_focused()            # ‚û°Ô∏è went off under the focus: the slider keeps it
                                page.keyboard.press('ArrowLeft')
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
                                page.keyboard.press('Home')
                                self.assertEqual(self.shown(page), [[0], [0], '1/3 ‚óè‚óã‚óã'])
                                page.keyboard.press('End')
                                page.keyboard.press('ArrowRight')
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ‚óã‚óã‚óè'])
                                page.keyboard.press('Control+Home')                                     # a shortcut with a modifier is the browser's
                                page.keyboard.press('a')
                                self.assertEqual(self.shown(page), [[2], [2], '3/3 ‚óã‚óã‚óè'])
                                page.locator('[data-ui-carousel-to="1"]').focus()
                                page.keyboard.press('Enter')
                                self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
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
                    self.assertEqual(self.shown(page), [[2], [2], '3/3 ‚óã‚óã‚óè'])
                    page.locator('[data-ui-carousel-go="next"]').click()
                    self.assertEqual(self.shown(page), [[0], [0], '1/3 ‚óè‚óã‚óã'])
                    page.evaluate("document.querySelector('[data-ui-slide]:not([hidden]) figcaption').append(Object.assign(document.createElement('input'), {value: 'abc'}))")
                    page.locator('[data-ui-carousel] input').focus()
                    page.keyboard.press('ArrowLeft')                                            # the text field keeps its arrows
                    self.assertEqual(self.shown(page), [[0], [0], '1/3 ‚óè‚óã‚óã'])
                    self.assertEqual(page.evaluate("carouselApi.showSlide(document.querySelector('[data-ui-carousel]'), 1)"), 1)
                    self.assertEqual(self.shown(page), [[1], [1], '2/3 ‚óã‚óè‚óã'])
                    self.assertEqual(errors, [])
                finally:
                    browser.close()


class CompareSliderBrowserTests(unittest.TestCase):
    """üîÄ compare_slider_html on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): the native range moves the cut of the before image
    (hit testing follows the clip, so what is under a point is what shows there), a tap or a click on its track and ‚Üê/‚Üí/Home/End move it,
    aria-valuetext says both shares, ui-compare reports each move, setCompare takes whole numbers 0 to 100; nothing overflows, transitions or
    animates, and with no script the cut stays where the page put it."""

    SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"><rect width="320" height="180" fill="{}"/></svg>'

    def test_the_range_moves_the_cut_on_both_sizes(self):
        before, after = {"src": "before.svg", "alt": "Âä†Â∑•Ââç„ÅÆÂÜôÁúü"}, {"src": "after.svg", "alt": "Âä†Â∑•Âæå„ÅÆÂÜôÁúü"}
        parts = ui.component_parts('compare-slider', before, after, label='Âä†Â∑•Ââç„Å®Âä†Â∑•Âæå', value=30, words={"before": "Ââç", "after": "Âæå"})
        page_html = render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>'
                                    + ui.module_script(parts['js'] + 'window.cmp={setCompare,bindCompare};window.moves=[];'
                                                       "document.addEventListener('ui-compare',e=>moves.push(e.detail.value));"),
                                    title='Compare', css=bundled_css() + parts['css'])
        bare = render_document(trusted_html='<main class="ui-page">' + parts['html'] + ui.compare_slider_html(before, after, label='Êó¢ÂÆö', id='plain') + '</main>',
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
                            expect(page.get_by_role('slider', name='Âä†Â∑•Ââç„Å®Âä†Â∑•Âæå')).to_have_count(1)
                            expect(page.get_by_role('group', name='Âä†Â∑•Ââç„Å®Âä†Â∑•Âæå')).to_have_count(1)
                            page.wait_for_function("() => [...document.images].every(i => i.complete && i.naturalWidth)")

                            def cut(value):
                                """the slider, the value text, the line and what shows on either side of the cut agree on value"""
                                self.assertEqual(rng.input_value(), str(value))
                                self.assertEqual(rng.get_attribute('aria-valuetext'), f'Ââç {value}% ¬∑ Âæå {100 - value}%')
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
                            # the keys: ‚Üê ‚Üí Home End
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
            body += ui.compare_slider_html({"src": f"{key}-before.svg", "alt": "Ââç"}, {"src": f"{key}-after.svg", "alt": "Âæå"}, label=key, value=30, id=key)
        script = ui.module_script(ui.js_source('compare.js') + 'window.cmp={setCompare};')
        css = bundled_css() + ui.css_source('compare.css')
        for name, style in (('page', ''), ('full', ' style="--ui-max:100%"')):
            files[f'{name}.html'] = render_document(trusted_html=f'<main class="ui-page"{style}>{body}</main>{script}', title='Compare', css=css)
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
        from pysaiyanweboo import example_data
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
    """üîî count_badge_html (#269 ÊäïÁ®ø 2-13) on a phone (mobile-390x844) and a PC (desktop-1440x900): the accessible name includes
    the count, the number is visible on the icon, and a keyboard user can reach a control that holds it."""

    def test_the_count_is_read_on_both_sizes(self):
        badge = ui.component_parts('count-badge', 'üîî', 3, label='ÈÄöÁü•', id='news')
        empty = ui.count_badge_html('üì¨', 0, label='„É°„Éº„É´')
        huge = ui.count_badge_html('‚úâÔ∏è', 1000, label='Êú™Ë™≠')
        english = ui.count_badge_html('üìå', 3, label='Alerts', id='alerts', name='{label}, {count}')
        body = ('<main class="ui-page"><button type="button" class="ui-button" aria-labelledby="news">' + badge['html']
                + '</button><button type="button" class="ui-button" aria-labelledby="alerts">' + english
                + '</button>' + empty + huge + '</main>')
        with serve_pages({'badge.html': render_document(trusted_html=body, title='Count badge', css=bundled_css())}) as origin:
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
                            button = page.get_by_role('button', name='ÈÄöÁü•„ÄÅ3‰ª∂')
                            expect(button).to_have_count(1)
                            expect(page.locator('#news .ui-count-badge-count')).to_have_text('3')
                            self.assertTrue(page.locator('#news .ui-count-badge-count').is_visible())
                            name_style = page.locator('#news .ui-visually-hidden').evaluate(
                                "e => { const s = getComputedStyle(e); return [s.width, s.height, s.clipPath] }")
                            self.assertEqual(name_style[0], '1px')
                            self.assertEqual(name_style[1], '1px')
                            self.assertIn('inset(50%)', name_style[2])
                            names = page.evaluate("() => [...document.querySelectorAll('.ui-count-badge .ui-visually-hidden')].map(el => el.textContent)")
                            self.assertEqual(names, ['ÈÄöÁü•„ÄÅ3‰ª∂', 'Alerts, 3', '„É°„Éº„É´„ÄÅ0‰ª∂', 'Êú™Ë™≠„ÄÅ1000‰ª∂'])
                            expect(page.get_by_role('button', name='Alerts, 3')).to_have_count(1)
                            expect(page.locator('.ui-count-badge-count').nth(3)).to_have_text('1000')
                            from pysaiyanweboo import CANDIDATE_THEMES, THEMES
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
                                    blocks = [{"type": "dialog", "id": key, "title": f"Ë™¨Êòé {n}",
                                               "label": f"Èñã„Åè {n}"} for n, key in enumerate(ids)]
                                    fragment = ui.page_fragment(blocks)
                                    page.set_content(render_document(
                                        trusted_html='<main class="ui-page">' + fragment + '</main>',
                                        title="Dialog blocks", theme=theme,
                                        css=ui.core_css(theme) + ui.page_fragment_css(fragment)))
                                    for n in range(2):
                                        page.get_by_role("button", name=f"Èñã„Åè {n}", exact=True).click()
                                        dialog = page.get_by_role("dialog", name=f"Ë™¨Êòé {n}", exact=True)
                                        expect(dialog).to_be_visible()
                                        expect(page.locator("[popover]:popover-open")).to_have_count(1)
                                        dialog.get_by_role("button", name="Èñâ„Åò„Çã").click()
                                        expect(page.locator("[popover]:popover-open")).to_have_count(0)
                        finally:
                            page.close()
            finally:
                browser.close()

    def test_switch_and_filter_blocks_act_with_no_script(self):
        """üîòüè∑Ô∏è By tap and keys, with scripts off and a CSP that lists only the sheet's own hash."""
        rows = [{"text": text, "tags": tags} for text, tags in (("Á¥ô", "‰Ωú„Çã"), ("ÂàÜÂ≠ê", "Ë™ø„Åπ„Çã|ÁßëÂ≠¶"), ("Ë®àÁÆó", "ÁßëÂ≠¶"), ("Êõ≤", "‰Ωú„Çã"), ("‰ªñ", ""))]
        said = lambda text: [{"type": "text", "text": text}]
        fragment = ui.page_fence_html(json.dumps([
            {"type": "switch", "label": "Ë©≥„Åó„Åè", "on": True, "blocks": [*said("„Åè„Çè„Åó„ÅÑ"), {"type": "switch", "label": "‰∏≠", "blocks": said("‰∏≠„Ç™„É≥"), "off": said("‰∏≠„Ç™„Éï")}], "off": said("„Åø„Åò„Åã„ÅÑ")},
            {"type": "filter", "label": "Â∑•Êàø", "tags": ["‰Ωú„Çã", "Ë™ø„Åπ„Çã", "ÁßëÂ≠¶", "Êú™ÂÖ¨Èñã", "„Å®„Å¶„ÇÇÈï∑„ÅÑÂêçÂâç„ÅÆÊú≠„Åù„ÅÆ‰∏Ä", "„Å®„Å¶„ÇÇÈï∑„ÅÑÂêçÂâç„ÅÆÊú≠„Åù„ÅÆ‰∫å"], "items": rows},
            {"type": "filter", "label": "„Å≤„Å®„Å§", "one": True, "tags": ["‰Ωú„Çã", "Ë™ø„Åπ„Çã", "ÁßëÂ≠¶"], "items": rows}], ensure_ascii=False))
        css = ui.core_css("auto") + ui.page_fragment_css(fragment)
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
                            outer, inner = page.get_by_role("switch", name="Ë©≥„Åó„Åè"), page.get_by_role("switch", name="‰∏≠")
                            for on, gone in ((True, "„Åø„Åò„Åã„ÅÑ"), (False, "„Åè„Çè„Åó„ÅÑ")):
                                expect(outer).to_be_checked(checked=on)
                                expect(page.get_by_text(gone, exact=True)).to_be_hidden()
                                expect(page.get_by_text("„Åè„Çè„Åó„ÅÑ" if on else "„Åø„Åò„Åã„ÅÑ", exact=True)).to_be_visible()
                                expect(page.locator(".ui-toggle-state >> visible=true")).to_have_count(0)
                                fits()
                                outer.focus()
                                page.keyboard.press("Space")
                            expect(page.get_by_text("‰∏≠„Ç™„Éï", exact=True)).to_be_visible()                 # the inner one follows its own state
                            page.locator(".ui-toggle .ui-toggle .ui-switch").click()
                            expect(inner).to_be_checked()
                            expect(page.get_by_text("‰∏≠„Ç™„É≥", exact=True)).to_be_visible()
                            expect(page.get_by_text("‰∏≠„Ç™„Éï", exact=True)).to_be_hidden()
                            page.emulate_media(media="print")                                             # paper: both, each under its word
                            for text in ("„Åè„Çè„Åó„ÅÑ", "„Åø„Åò„Åã„ÅÑ", "‰∏≠„Ç™„É≥", "‰∏≠„Ç™„Éï"):
                                expect(page.get_by_text(text, exact=True)).to_be_visible()
                            expect(page.locator(".ui-toggle-state >> visible=true")).to_have_count(4)
                            page.emulate_media(media="screen")

                            many, one = page.locator(".ui-filter").first, page.locator(".ui-filter").last
                            chip = lambda name: many.get_by_role("checkbox", name=name)
                            none = many.locator(".ui-filter-none")
                            self.assertEqual(seen(many), ["Á¥ô", "ÂàÜÂ≠ê", "Ë®àÁÆó", "Êõ≤", "‰ªñ"])
                            chip("‰Ωú„Çã").focus()
                            page.keyboard.press("Space")
                            self.assertEqual(seen(many), ["Á¥ô", "Êõ≤"])
                            page.keyboard.press("Tab")
                            page.keyboard.press("Space")
                            self.assertEqual(seen(many), ["Á¥ô", "ÂàÜÂ≠ê", "Êõ≤"])                              # any of the chosen ones
                            chip("‰Ωú„Çã").click()
                            chip("Ë™ø„Åπ„Çã").click()
                            many.locator("label", has_text="Êú™ÂÖ¨Èñã").click()
                            self.assertEqual(seen(many), [])
                            expect(none).to_be_visible()
                            fits()
                            chip("ÁßëÂ≠¶").click()
                            self.assertEqual(seen(many), ["ÂàÜÂ≠ê", "Ë®àÁÆó"])
                            expect(none).to_be_hidden()
                            one.get_by_role("radio", name="„Åô„Åπ„Å¶").focus()
                            page.keyboard.press("ArrowRight")
                            self.assertEqual(seen(one), ["Á¥ô", "Êõ≤"])
                            self.assertEqual(seen(many), ["ÂàÜÂ≠ê", "Ë®àÁÆó"])                                  # each filter its own rows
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


class PartsBrowserTests(unittest.TestCase):
    """üß± The page parts that run on HTML and CSS alone, all on one page and worked by hand in this engine (PSWB_BROWSER): taps on a phone, then clicks and
    keys on a PC. In WebKit the phone is Playwright's iPhone 13 profile (Firefox has no mobile emulation, so there it is a touch screen of that width).
    What differs by engine is printed, never skipped: which key reached a control, and what closed a popover. ``swipe`` is not portable in Playwright,
    so the phone reaches the last card by focusing it and the PC by the arrow keys."""

    PAGE = """schema: pswb-page/1
title: ÈÉ®ÂìÅ
theme: github-like
blocks[19]:
  - type: nav
    look: sticky
    items[9]{label,href,here}:
      ‰ªä,"",true
      Áî≤,#nav-a,""
      ‰πô,#nav-b,""
      Èï∑„ÅÑÂêçÂâç„ÅÆË°å„ÅçÂÖà„Åù„ÅÆ‰∏Ä,#nav-1,""
      Èï∑„ÅÑÂêçÂâç„ÅÆË°å„ÅçÂÖà„Åù„ÅÆ‰∫å,#nav-2,""
      Èï∑„ÅÑÂêçÂâç„ÅÆË°å„ÅçÂÖà„Åù„ÅÆ‰∏â,#nav-3,""
      Èï∑„ÅÑÂêçÂâç„ÅÆË°å„ÅçÂÖà„Åù„ÅÆÂõõ,#nav-4,""
      Èï∑„ÅÑÂêçÂâç„ÅÆË°å„ÅçÂÖà„Åù„ÅÆ‰∫î,#nav-5,""
      Èï∑„ÅÑÂêçÂâç„ÅÆË°å„ÅçÂÖà„Åù„ÅÆÂÖ≠,#nav-6,""
  - type: breadcrumb
    items[3]{label,href}:
      Ë°®Á¥ô,#top
      ÈÉ®ÂìÅ,#parts
      Ë¶ãÊú¨,""
  - type: tabs
    id: rooms
    tabs[3]:
      - label: ‰∏Ä „Å®„Å¶„ÇÇÈï∑„ÅÑÂêçÂâç„ÅÆÈÉ®Â±ã
        blocks[1]{type,text}:
          text,‰∏Ä„ÅÆ‰∏≠Ë∫´
      - label: ‰∫å „Å®„Å¶„ÇÇÈï∑„ÅÑÂêçÂâç„ÅÆÈÉ®Â±ã
        blocks[1]{type,text}:
          text,‰∫å„ÅÆ‰∏≠Ë∫´
      - label: ‰∏â „Å®„Å¶„ÇÇÈï∑„ÅÑÂêçÂâç„ÅÆÈÉ®Â±ã
        blocks[1]{type,text}:
          text,‰∏â„ÅÆ‰∏≠Ë∫´
  - type: tabs
    id: picks
    look: select
    tabs[3]:
      - label: Êò•
        blocks[1]{type,text}:
          text,Ê°ú
      - label: Â§è
        blocks[1]{type,text}:
          text,Êµ∑
      - label: Áßã
        blocks[1]{type,text}:
          text,Êúà
  - type: accordion
    one: true
    look: strong
    items[3]{text,note,open}:
      „ÅÇ,„ÅÇ„ÅÆ‰∏≠Ë∫´,true
      „ÅÑ,„ÅÑ„ÅÆ‰∏≠Ë∫´,""
      „ÅÜ,„ÅÜ„ÅÆ‰∏≠Ë∫´,""
  - type: checklist
    title: Á¢∫Ë™ç
    items[3]{text,checked}:
      ÂπÖ,true
      „É™„É≥„ÇØ,""
      Á´ØÊú´,""
  - type: switch
    label: ÁÅØ„Çä
    blocks[1]{type,text}:
      text,Êòé„Çã„ÅÑÈÉ®Â±ã
    off[1]{type,text}:
      text,Êöó„ÅÑÈÉ®Â±ã
  - type: filter
    label: ÊûúÁâ©
    tags[3]: Ëµ§,ÈªÑ,Èùí
    items[4]{text,tags}:
      „Çä„Çì„Åî,Ëµ§
      „Éê„Éä„Éä,ÈªÑ
      Ê°É,Ëµ§|ÈªÑ
      Ê¢®,""
  - type: filter
    label: ‰∏Ä„Å§„Å†„Åë
    one: true
    tags[2]: Áîò„ÅÑ,Ëæõ„ÅÑ
    items[2]{text,tags}:
      È£¥,Áîò„ÅÑ
      ÂîêËæõÂ≠ê,Ëæõ„ÅÑ
  - type: gallery
    label: Â∫É„ÅÑÊú≠
    look: wide
    items[3]:
      - title: Êú≠„ÅÆ‰∏≠
        blocks[1]:
          - type: checklist
            title: Êú≠„ÅÆÁ¢∫Ë™ç
            items[2]{text}:
              Êäº„Åõ„Çã
              Êï∞„Åà„Çã
      - title: ‰∫åÊûöÁõÆ„ÅÆÊú≠
      - title: ‰∏âÊûöÁõÆ„ÅÆÊú≠
  - type: gallery
    label: Ë¶ãÊú¨
    look: shadow
    items[8]{art,title}:
      üçé,‰∏ÄÊûöÁõÆ
      üçä,‰∫åÊûöÁõÆ
      üçã,‰∏âÊûöÁõÆ
      üçâ,ÂõõÊûöÁõÆ
      üçá,‰∫îÊûöÁõÆ
      üçì,ÂÖ≠ÊûöÁõÆ
      üçí,‰∏ÉÊûöÁõÆ
      ü•ù,ÂÖ´ÊûöÁõÆ
  - type: dialog
    id: howto
    label: üìú Èñã„Åè
    title: Êõ∏„ÅçÊñπ
    note: Á™ì„ÅÆ‰∏≠Ë∫´
  - type: menu
    label: ÁåÆÁ´ã
    items[2]{icon,text,href}:
      üçö,„Åî„ÅØ„Çì,#rice
      üçú,„ÇÅ„Çì,#noodle
  - type: pager
    prev: Ââç„ÅÆÁ´†
    prev_href: "#before"
    next: Ê¨°„ÅÆÁ´†
    next_href: "#after"
    up: ÁõÆÊ¨°
    up_href: "#index"
  - type: search
    label: „Åï„Åå„Åô
    action: "https://search.invalid/find"
    name: term
    placeholder: Ë®ÄËëâ
    hidden[1]{name,value}:
      lang,ja
  - type: rating
    items[1]{label,value}:
      ËªΩ„Åï,4.5
  - type: bubbles
    items[2]{text,who,side}:
      „Å©„ÅÜ,Áõ∏Êâã,""
      „Çà„ÅÑ,"",right
  - type: divider
    text: „Åì„Åì„Åã„ÇâÊû†
  - type: screen
    chrome: phone
    title: ÁîªÈù¢
    note: Êû†„ÅÆ‰∏≠Ë∫´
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
                        print(f'‚å®Ô∏è {self.engine}: {key} ‚Üí {target}')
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
                        print(f'‚å®Ô∏è {self.engine}: {key} ‚Üí {target}')
                        return
                    observed.append((key, page.evaluate("document.activeElement?.outerHTML.slice(0, 240) ?? ''")))
        self.fail(f'no key reaches {target}; focus sequence: {observed[-80:]}')

    def assert_count(self, page, box, number, rule=".ui-checklist::after{{content:'‚òë ' '{0}' ' / ' '3'!important}}"):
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

    def test_every_part_works_by_tap_click_and_keys_on_one_page(self):
        html = ui.page_document(parse_toon(self.PAGE))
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

        # üß≠ one row, wider than a phone; it stays at the top and marks where you are
        nav = page.locator('.ui-navbar')
        expect(nav.locator('[aria-current=page]')).to_have_text('‰ªä')
        self.assertEqual(len({round(box['y']) for box in (item.bounding_box() for item in nav.locator('li').all())}), 1)
        self.assertGreater(nav.evaluate('e => e.scrollWidth - e.clientWidth'), 0)
        press(nav.get_by_role('link', name='Áî≤'))
        page.wait_for_url('**/parts.html#nav-a')
        if touch:
            nav.get_by_role('link').last.scroll_into_view_if_needed()
            expect(nav.get_by_role('link').last).to_be_in_viewport(ratio=.9)
        else:
            self.reach(page, nav.get_by_role('link', name='‰πô'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#nav-b')
            self.reach(page, nav.get_by_role('link').last)
            expect(nav.get_by_role('link').last).to_be_in_viewport()   # the focus brings it in; WebKit is content with a part of it
        self.assertEqual(page.evaluate('scrollX'), 0)

        # üß≠ the way down: two links, the page itself is none
        crumbs = page.locator('.ui-breadcrumb')
        expect(crumbs.get_by_role('link')).to_have_text(['Ë°®Á¥ô', 'ÈÉ®ÂìÅ'])
        expect(crumbs.locator('[aria-current=page]')).to_have_text('Ë¶ãÊú¨')
        if not touch:
            self.reach(page, crumbs.get_by_role('link', name='ÈÉ®ÂìÅ'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#parts')

        # üóÇÔ∏è one panel at a time; the heads are one row that scrolls sideways when it must (the keys stop at the last one in WebKit, elsewhere they go round)
        rooms, picks = page.locator('.ui-tabs').first, page.locator('.ui-tabs').last
        heads, panels = rooms.locator('.ui-tab'), rooms.locator('.ui-tab-panel')
        self.assertEqual(len({round(head.bounding_box()['y']) for head in heads.all()}), 1)
        self.assertEqual(rooms.locator('.ui-tab-row').evaluate('e => e.scrollWidth > e.clientWidth'), touch)
        for n, label in reversed(list(enumerate('‰∏Ä‰∫å‰∏â'))):
            press(heads.filter(has_text=label))
            expect(panels.filter(visible=True)).to_have_text([label + '„ÅÆ‰∏≠Ë∫´'])
        if not touch:
            self.reach(page, page.get_by_role('radio', name='‰∏Ä'))
            for key, label in (('ArrowRight', '‰∫å'), ('ArrowRight', '‰∏â'), ('ArrowLeft', '‰∫å')):
                keys.press(key)
                expect(panels.filter(visible=True)).to_have_text([label + '„ÅÆ‰∏≠Ë∫´'])

        pull, shown = picks.get_by_role('combobox'), picks.locator('.ui-tab-panel').filter(visible=True)
        expect(shown).to_have_text(['Ê°ú'])
        for season, word in (('Áßã', 'Êúà'), ('Â§è', 'Êµ∑')):
            pull.select_option(season)
            expect(shown).to_have_text([word])
        if not touch:
            self.reach(page, pull)
            keys.press('ArrowDown')
            expect(shown).to_have_text(['Êúà'])

        # ü™ó one: true keeps one open, and a second press closes it
        fold = page.locator('.ui-accordion')
        for label in '„ÅÑ„ÅÜ„ÅÇ':
            press(fold.locator('summary', has_text=label))
            expect(fold.locator('details[open] > summary')).to_have_text([label])
            expect(fold.get_by_text(label + '„ÅÆ‰∏≠Ë∫´')).to_be_visible()
        if not touch:
            for label, key in (('„ÅÑ', 'Enter'), ('„ÅÜ', 'Space')):
                self.reach(page, fold.locator('summary', has_text=label))
                keys.press(key)
                expect(fold.locator('details[open] > summary')).to_have_text([label])
            keys.press('Enter')
            expect(fold.locator('details[open]')).to_have_count(0)

        # ‚òëÔ∏è the row is the target, and CSS counts
        checks = page.locator('.ui-page > .ui-checklist')
        boxes = checks.get_by_role('checkbox')
        self.assert_count(page, checks, 1)
        press(checks.locator('label', has_text='„É™„É≥„ÇØ'))
        expect(boxes.nth(1)).to_be_checked()
        self.assert_count(page, checks, 2)
        press(checks.locator('label', has_text='ÂπÖ'))
        expect(boxes.nth(0)).not_to_be_checked()
        self.assert_count(page, checks, 1)
        if not touch:
            self.reach(page, boxes.nth(2))
            keys.press('Space')
            expect(boxes.nth(2)).to_be_checked()
            self.assert_count(page, checks, 2)

        # üîò the switch shows its own side
        lamp, lit, dark = page.get_by_role('switch', name='ÁÅØ„Çä'), page.get_by_text('Êòé„Çã„ÅÑÈÉ®Â±ã'), page.get_by_text('Êöó„ÅÑÈÉ®Â±ã')

        def lamp_is(on):
            expect(lamp).to_be_checked(checked=on)
            expect(lit).to_be_visible(visible=on)
            expect(dark).to_be_visible(visible=not on)
        lamp_is(False)
        press(page.locator('.ui-switch', has_text='ÁÅØ„Çä'))
        lamp_is(True)
        press(page.locator('.ui-switch', has_text='ÁÅØ„Çä'))
        lamp_is(False)
        if not touch:
            self.reach(page, lamp)
            keys.press('Space')
            lamp_is(True)

        # üè∑Ô∏è chips: any of them, none is all, a tag of no row says ü≥à; the count is of what shows
        fruit, single = (page.locator('.ui-filter', has_text=text) for text in ('ÊûúÁâ©', '‰∏Ä„Å§„Å†„Åë'))
        rows = fruit.locator('.ui-list > li').filter(visible=True)
        chip = lambda box, text: box.locator('.ui-filter-chips label', has_text=text)  # noqa: E731
        counted = ".ui-filter-count::before{{content:'{0}'!important}}"
        for text, left in (('', ['„Çä„Çì„Åî', '„Éê„Éä„Éä', 'Ê°É', 'Ê¢®']), ('Ëµ§', ['„Çä„Çì„Åî', 'Ê°É']), ('ÈªÑ', ['„Çä„Çì„Åî', '„Éê„Éä„Éä', 'Ê°É']), ('Ëµ§', ['„Éê„Éä„Éä', 'Ê°É']),
                           ('ÈªÑ', ['„Çä„Çì„Åî', '„Éê„Éä„Éä', 'Ê°É', 'Ê¢®']), ('Èùí', [])):
            if text:
                press(chip(fruit, text))
            expect(rows).to_have_text(left)
            expect(fruit.locator('.ui-filter-none')).to_be_visible(visible=not left)
            self.assert_count(page, fruit.locator('.ui-filter-count'), len(left), counted)
        if not touch:
            self.reach(page, fruit.get_by_role('checkbox', name='Èùí'))
            keys.press('Space')
            expect(rows).to_have_count(4)
        for text, left in (('Ëæõ„ÅÑ', ['ÂîêËæõÂ≠ê']), ('Áîò„ÅÑ', ['È£¥']), ('„Åô„Åπ„Å¶', ['È£¥', 'ÂîêËæõÂ≠ê'])):
            press(chip(single, text))
            expect(single.locator('.ui-list > li').filter(visible=True)).to_have_text(left)
        if not touch:
            self.reach(page, single.get_by_role('radio', name='„Åô„Åπ„Å¶'))
            keys.press('ArrowRight')
            expect(single.locator('.ui-list > li').filter(visible=True)).to_have_text(['È£¥'])

        # üß© a real part inside a wide card
        wide = page.get_by_role('region', name='Â∫É„ÅÑÊú≠')
        inner = wide.locator('.ui-checklist')
        press(inner.locator('label', has_text='Êäº„Åõ„Çã'))
        expect(inner.get_by_role('checkbox').first).to_be_checked()
        self.assertAlmostEqual(wide.locator('li').first.bounding_box()['width'], min(480, wide.locator('> ul').evaluate(
            "e => e.clientWidth - parseFloat(getComputedStyle(e).paddingLeft) * 2") * .88), delta=1)
        if not touch:
            self.reach(page, inner.get_by_role('checkbox').last)
            keys.press('Space')
            expect(inner.get_by_role('checkbox').last).to_be_checked()

        # üñº the row moves sideways, the page does not
        row = page.get_by_role('region', name='Ë¶ãÊú¨')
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

        # ü™ü opened by its button; closed by ‚úï, by a press outside and by Esc, and the focus goes back
        opener, window = page.get_by_role('button', name='üìú Èñã„Åè'), page.locator('.ui-dialog')
        shut = window.get_by_role('button', name='Èñâ„Åò„Çã')

        def beside(box, button):
            spot = page.viewport_size['width'] - 4, 4
            page.touchscreen.tap(*spot) if touch else page.mouse.click(*spot)
            if touch and self.engine == 'webkit' and box.is_visible():   # older iPhones do not close a popover this way (WebKit bug 267688); its button does
                print(f'üëÜ webkit: a tap beside leaves {box} open')
                press(button)
        for close in (lambda: press(shut), lambda: beside(window, shut)):
            expect(window).to_be_hidden()
            press(opener)
            expect(window).to_be_visible()
            expect(window).to_contain_text('Á™ì„ÅÆ‰∏≠Ë∫´')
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

        # ‚ò∞ the menu opens beside its button, inside the screen, and its links go
        opener, menu = page.get_by_role('button', name='ÁåÆÁ´ã'), page.locator('.ui-menu')
        for close in (lambda: press(opener), lambda: beside(menu, opener)):
            press(opener)
            expect(menu).to_be_visible()
            box = menu.bounding_box()
            self.assertGreaterEqual(box['x'], 0)
            self.assertLessEqual(box['x'] + box['width'], page.viewport_size['width'])
            close()
            expect(menu).to_be_hidden()
        press(opener)
        press(menu.get_by_role('link', name='„Åî„ÅØ„Çì'))
        page.wait_for_url('**/parts.html#rice')
        if menu.is_visible():   # a link to the same page leaves the popover open
            beside(menu, opener)
        if not touch:
            self.reach(page, opener)
            keys.press('Enter')
            self.reach(page, menu.get_by_role('link', name='„ÇÅ„Çì'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#noodle')
            keys.press('Escape')
            expect(menu).to_be_hidden()

        # üìñ before, after and up
        series = page.locator('.ui-series')
        for text, place in (('Ââç„ÅÆÁ´†', 'before'), ('Ê¨°„ÅÆÁ´†', 'after'), ('ÁõÆÊ¨°', 'index')):
            press(series.get_by_role('link', name=text))
            page.wait_for_url('**/parts.html#' + place)
        if not touch:
            self.reach(page, series.get_by_role('link', name='Ê¨°„ÅÆÁ´†'))
            keys.press('Enter')
            page.wait_for_url('**/parts.html#after')

        # üîç only what the form would send: nothing leaves this test
        form = page.get_by_role('search')
        self.assertFalse(form.evaluate('e => e.checkValidity()'))
        form.get_by_role('searchbox', name='„Åï„Åå„Åô').fill('Ê°É „Å® Ê¢®')
        self.assertEqual(form.evaluate("e => [e.checkValidity(), e.method, e.action, e.target, e.rel, String(new URLSearchParams(new FormData(e)))]"),
                         [True, 'get', 'https://search.invalid/find', '_blank', 'noopener noreferrer', 'term=%E6%A1%83+%E3%81%A8+%E6%A2%A8&lang=ja'])

        # üëÄ what only shows
        for part, words in (('.ui-rating', '4.5 / 5'), ('.ui-bubbles', '„Çà„ÅÑ'), ('p.ui-rule', '„Åì„Åì„Åã„ÇâÊû†'), ('.ui-screen', 'Êû†„ÅÆ‰∏≠Ë∫´')):
            expect(page.locator(part)).to_be_visible()
            expect(page.locator(part)).to_contain_text(words)
        expect(page.get_by_role('meter', name='ËªΩ„Åï')).to_be_visible()
        look = lambda part, name: page.locator(part).last.evaluate('(e, name) => getComputedStyle(e)[name]', name)  # noqa: E731
        self.assertEqual(look('.ui-accordion', 'borderTopWidth'), '4px')
        self.assertNotEqual(look('.ui-gallery-card', 'boxShadow'), 'none')
        self.assertNotEqual(look('.ui-screen', 'boxShadow'), 'none')
        self.assertEqual(look('.ui-screen', 'backgroundColor'), 'rgba(0, 0, 0, 0)')


class RevisionBrowserTests(unittest.TestCase):
    """‚úèÔ∏è revision_html (#269 ÊäïÁ®ø 3-17) on a phone (mobile-390x844) and a PC (desktop-1440x900): the old value is struck through,
    the new value stands beside it, and the accessible name tells old from new."""

    def test_static_revision_fences_fit_and_detect_bad_layout(self):
        """The existing page-block path supplies its own minimal CSS, including long escaped text."""
        from btklib.platform_adapter import layout_checkpoint

        revisions = [
            {'type': 'revision', 'id': 'path-revision',
             'old': 'scripts/ÁßªË®≠Ââç„ÅÆÈï∑„ÅÑÊó•Êú¨Ë™ûÂá¶ÁêÜÂêç_ÂÖ•ÂäõÊ§úË®º<&>_bracket_chunk.py',
             'new': 'talklib/ÁßªË®≠Âæå„ÅÆÈï∑„ÅÑÊó•Êú¨Ë™ûÂá¶ÁêÜÂêç_ÂÖ•ÂäõÊ§úË®º<&>_bracket_chunk.py',
             'old_label': 'ÂâäÈô§Ââç', 'new_label': 'ËøΩÂä†Âæå'},
            {'type': 'revision', 'id': 'entry-revision',
             'old': 'generate_light("Êóß‰∫íÊèõÂá¶ÁêÜ") & <script>window.bad=1</script>',
             'new': 'Ê±éÁî® callable „Åã„Çâ ASCII ÊèèÁîª„ÉªÂá∫ÂäõÊï¥ÂΩ¢„Å∏Ê∏°„Åô',
             'old_label': 'ÂæìÊù•', 'new_label': 'Áµ±ÂêàÂæå'},
        ]
        blocks = [{'type': 'card', 'title': title, 'blocks': [revision]}
                  for title, revision in zip(('„Éï„Ç°„Ç§„É´„ÅÆÁßªË®≠ <&>', 'ÂÖ•Âè£„ÅÆÁµ±Âêà'), revisions)]
        fragment = ui.page_fence_html(json.dumps(blocks, ensure_ascii=False))
        selectors = [f'main > .ui-card:nth-child({i})' for i in (1, 2)]

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                for theme in ('github-like', 'modern'):
                    for width in (320, 1280):
                        with self.subTest(theme=theme, width=width):
                            page = browser.new_page(viewport={'width': width, 'height': 1000})
                            try:
                                page.set_content(render_document(
                                    trusted_html='<main class="ui-page">' + fragment + '</main>',
                                    title='Revision blocks', theme=theme,
                                    css=ui.core_css(theme) + ui.page_fragment_css(fragment)))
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
        part = ui.component_parts('revision', '100', '120', id='price')
        body = '<main class="ui-page"><p>‰æ°Ê†º„ÅØ ' + part['html'] + ' „Åß„Åô„ÄÇ</p></main>'
        with serve_pages({'revision.html': render_document(trusted_html=body, title='Revision', css=bundled_css())}) as origin:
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
                            self.assertEqual(spoken, 'Êóß: 100 Êñ∞: 120')
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                            self.assertEqual(errors, [])
                            context.close()
                finally:
                    browser.close()

class SkeletonBrowserTests(unittest.TestCase):
    """ü¶¥ skeleton_html (#269 06) on a phone (mobile-390x844) and a PC (desktop-1440x900): the box is busy and says only its label, the bars keep
    text lines' pitch and stay inside the box, the media block keeps 16:9, the last bar is shorter, nothing moves, and the content takes its place."""

    def test_the_placeholder_keeps_its_outline_on_both_sizes(self):
        parts = ui.component_parts('skeleton', lines=3, media=True, label='Ë®ò‰∫ã„ÇíË™≠„ÅøËæº„Åø‰∏≠‚Ä¶', id='post')
        self.assertEqual(parts['js'], '')
        body = '<main class="ui-page"><article class="ui-card" id="card">' + parts['html'] + '</article><p id="after">Âæå„Çç„ÅÆÊÆµËêΩ</p></main>'
        with serve_pages({'skeleton.html': render_document(trusted_html=body, title='Skeleton', css=bundled_css())}) as origin:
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
                            expect(page.locator('#card')).to_match_aria_snapshot('- article: Ë®ò‰∫ã„ÇíË™≠„ÅøËæº„Åø‰∏≠‚Ä¶')   # the bars are hidden from AT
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
                            page.locator('#card').evaluate('e => e.innerHTML = `<p>${"Êú¨Êñá".repeat(2)}</p>`')   # the content lands in its place
                            expect(page.locator('#post')).to_have_count(0)
                            self.assertLess(page.locator('#after').bounding_box()['y'], before)
                            context.close()
                finally:
                    browser.close()


class SheetBrowserTests(unittest.TestCase):
    """component_document("sheet", html, id=, title=) (#269 15): on a phone (390x844, taps) and a PC (1440x900, clicks and keys) the button opens
    a modal sheet held to the bottom edge; Tab and Shift+Tab stay inside it; ‚úñÔ∏è, Esc and the backdrop close it and the focus goes back to the
    button. ‚úñÔ∏è also closes it with no script (a method=dialog form)."""

    BODY = ('<p class="plain">Pick where to send it. ' + 'long' * 40 + '</p><a href="#mail">‚úâÔ∏è Mail</a> <input aria-label="Note"> <button type="button" id="act">Do</button> '
            '<button type="button" disabled>Off</button><p>Last line</p><div style="height:1600px"></div><span hidden><button type="button">Hidden</button></span>')

    def test_the_sheet_opens_from_the_bottom_and_closes_by_tap_click_and_keys_at_both_sizes(self):
        from pysaiyanweboo import component_document
        page_html = component_document('sheet', self.BODY, id='share', title='Share ' + 'far' * 40, open_label='üì§ Share', document_title='Sheet')
        page_html = page_html.replace('<main class="ui-page">', '<main class="ui-page"><button type="button" id="behind">Behind</button>', 1)
        parts = ui.component_parts('sheet', '<p>Linked</p>', id='linked', title='Linked')
        linked = ui.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main><script type="module">import {bindSheets, openSheet} from "./sheet.js";'
                                    'window.sheetApi = {bindSheets, openSheet};</script>', title='Sheet', css=ui.bundled_css() + parts['css'])
        bare = ui.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>', title='Sheet', css=ui.bundled_css() + parts['css'])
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
                            self.assertEqual(focused(), 'Close')                                    # the dialog starts on ‚úñÔ∏è
                            page.keyboard.press('Tab'); self.assertEqual(focused(), '‚úâÔ∏è Mail')
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Note')
                            page.keyboard.type('hi')                                                # other keys are the field's own
                            self.assertEqual(page.locator('#share input').input_value(), 'hi')
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Do')
                            page.keyboard.press('Tab'); self.assertEqual(focused(), 'Close')       # past the last (the disabled one is skipped): round to ‚úñÔ∏è
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), 'Do')    # and back
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), 'Note')
                            page.keyboard.press('Shift+Tab'); self.assertEqual(focused(), '‚úâÔ∏è Mail')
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
                            press(close)                                                            # ‚úñÔ∏è
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#share').returnValue"), 'close')
                            expect(trigger).to_be_focused()
                            press(trigger)
                            at(viewport['width'] / 2, 20)                                           # the backdrop above the sheet
                            expect(sheet).not_to_be_visible()
                            self.assertEqual(page.evaluate("document.querySelector('#share').returnValue"), 'backdrop')
                            expect(trigger).to_be_focused()
                            self.assertEqual(page.evaluate("getComputedStyle(document.body).overflow"), 'visible')
                            self.assertEqual(errors, [])
                            context.close()
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # no script: ‚úñÔ∏è still closes it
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
    """‚úÖ confirm_html (#269 ÊäïÁ®ø 2-06) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): a button opens the bottom
    sheet; confirm and cancel, ‚úñÔ∏è, Escape and the backdrop close it; only confirm sends confirmed:true; Tab stays inside; targets are
    44px; no swipe or hover-only path. Confirm and cancel still close it with no script (method=dialog)."""

    def test_confirm_and_cancel_on_both_sizes(self):
        page_html = ui.component_document('confirm', id='wipe', title='ÂâäÈô§„Åó„Åæ„Åô„Åã', message='„Åì„ÅÆÊìç‰Ωú„ÅØÂÖÉ„Å´Êàª„Åõ„Åæ„Åõ„Çì„ÄÇ',
                                          open_label='ÂâäÈô§', confirm_label='ÂâäÈô§„Åô„Çã', cancel_label='„ÇÑ„ÇÅ„Çã', document_title='Confirm')
        page_html = page_html.replace('<main class="ui-page">', '<main class="ui-page"><button type="button" id="behind">Behind</button>', 1)
        parts = ui.component_parts('confirm', id='wipe', title='ÂâäÈô§„Åó„Åæ„Åô„Åã', message='„Åì„ÅÆÊìç‰Ωú„ÅØÂÖÉ„Å´Êàª„Åõ„Åæ„Åõ„Çì„ÄÇ',
                                   open_label='ÂâäÈô§', confirm_label='ÂâäÈô§„Åô„Çã', cancel_label='„ÇÑ„ÇÅ„Çã')
        bare = ui.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>', title='Confirm', css=bundled_css() + parts['css'])
        linked = ui.render_document(trusted_html='<main class="ui-page">' + parts['html'] + '</main>'
                                    + ui.module_script(parts['js'] + 'window.confirmApi={bindConfirm};'),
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
                            expect(page.locator('.ui-confirm-message')).to_have_text('„Åì„ÅÆÊìç‰Ωú„ÅØÂÖÉ„Å´Êàª„Åõ„Åæ„Åõ„Çì„ÄÇ')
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
    """üî¶ coachmark_html and tour_html („ÅØ„Åò„ÇÅ„Å¶„ÅÆÊ°àÂÜÖ) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): one target ringed at a
    time with the rest dimmed by a box that takes no pointer, so the target itself still takes a tap or a click; the card (the bottom sheet's
    markup, not modal) stands on the free side; n/m, Ê¨°„Å∏, OK, skip, a dot, ‚úñÔ∏è and Esc; a static üí° hotspot opens a ringed, undimmed card only
    when pressed; nothing transitions or animates; the focus goes back."""

    STEPS = [{"target": "#save", "title": "‰øùÂ≠ò", "text": "„Åì„Åì„Åß‰øùÂ≠ò„Åó„Åæ„Åô„ÄÇ"},
             {"target": "#share", "title": "ÂÖ±Êúâ", "text": "„Åß„Åç„Åü„ÇâÂÖ±Êúâ„Åó„Åæ„Åô„ÄÇ"},
             {"target": "#nowhere", "title": "„Éò„É´„Éó", "text": "Âõ∞„Å£„Åü„Çâ„ÅÑ„Å§„Åß„ÇÇ ? „ÇíÊäº„Åó„Å¶„Åè„Å†„Åï„ÅÑ„ÄÇ"}]

    @staticmethod
    def single_html():
        """one coachmark by itself (open on load: the default with the dim)"""
        main = '<main class="ui-page"><p>Êú¨Êñá</p><button type="button" id="save" class="ui-button">‰øùÂ≠ò</button></main>'
        return ui.render_document(trusted_html=main + ui.coachmark_html("#save", "„Åì„Åì„Åß‰øùÂ≠ò„Åó„Åæ„Åô„ÄÇ", id="hello", title="„Çà„ÅÜ„Åì„Åù")
                                  + ui.module_script(ui.js_source("coachmark.js")), title="Coachmark", css=bundled_css() + ui.css_source("coachmark.css"))

    @staticmethod
    def page_html(script=True):
        main = ('<main class="ui-page"><button type="button" id="save" class="ui-button">‰øùÂ≠ò</button>'
                '<button type="button" id="replay" class="ui-button">Ê°àÂÜÖ„ÇíË¶ã„Çã</button>'
                '<p style="height:700px">Êú¨Êñá</p><button type="button" id="later" class="ui-button">„ÅÇ„Å®„ÅßË™≠„ÇÄ</button>'
                '<p style="height:700px">Êú¨Êñá</p><button type="button" id="share" class="ui-button">ÂÖ±Êúâ</button></main>')
        marks = (ui.tour_html(CoachmarkBrowserTests.STEPS, id="tour")
                 + ui.coachmark_html("#later", "„ÅÇ„Å®„ÅßË™≠„ÇÄË®ò‰∫ã„ÅØ„Åì„Åì„Å´ÈõÜ„Åæ„Çä„Åæ„Åô„ÄÇ", id="spot", title="„ÅÇ„Å®„ÅßË™≠„ÇÄ", dim=False)
                 + ui.coachmark_html("#ghost", "Ë¶ã„Åà„Å™„ÅÑÂØæË±°", id="ghostmark", title="Ë¶ã„Åà„Å™„ÅÑ", dim=False))
        js = (ui.module_script(ui.js_source("coachmark.js") + "window.coach={openCoachmark,startTour,bindCoachmarks,bindTours};"
                               "document.getElementById('replay').addEventListener('click',()=>startTour(document.getElementById('tour')));"
                               "window.taps=0;document.getElementById('save').addEventListener('click',()=>taps++);"
                               "document.getElementById('share').addEventListener('click',()=>taps++);"
                               "window.coachEvents=[];window.tourEvents=[];"
                               "document.addEventListener('ui-coachmark',e=>coachEvents.push(e.detail));"
                               "document.addEventListener('ui-tour',e=>tourEvents.push(e.detail));")
              if script else "")
        return ui.render_document(trusted_html=main + marks + js, title="Coachmark", css=bundled_css() + ui.css_source("coachmark.css"))

    @staticmethod
    def edges_html():
        """targets at the edges for üí°, a selector the browser refuses (first, so it is bound before the rest), and targets with no box"""
        fixed = 'position:fixed;margin:0;height:44px;'
        main = ('<main class="ui-page">'
                f'<button type="button" id="top" class="ui-button" style="{fixed}top:0;left:0;width:100%">‰∏äÁ´Ø</button>'
                f'<button type="button" id="small" class="ui-button" style="{fixed}top:150px;left:0;width:44px;min-width:0;padding:0">s</button>'
                f'<button type="button" id="edge" class="ui-button" style="{fixed}top:150px;right:0;width:44px;min-width:0;padding:0">e</button>'
                f'<button type="button" id="wide" class="ui-button" style="{fixed}top:300px;left:0;width:100%">Â∫É„ÅÑ</button>'
                '<button type="button" id="gone" style="display:none">Èö†„Çå„Åü</button><span id="flat" style="display:inline-block;width:40px;height:0"></span></main>')
        spots = "".join(ui.coachmark_html(f"#{t}", "„Åì„Åì„Åß„Åô„ÄÇ", id=f"{t}mark", title=t, dim=False) for t in ("top", "small", "edge", "wide"))
        marks = (ui.coachmark_html("#a[", "Â£ä„Çå„Åü„Çª„É¨„ÇØ„Çø", id="badmark", title="Â£ä„Çå„Åü", dim=False) + spots
                 + ui.coachmark_html("#gone", "Èö†„Çå„ÅüÂØæË±°", id="gonemark", title="Èö†„Çå„Åü", open=False)
                 + ui.coachmark_html("#flat", "È´ò„Åï 0 „ÅÆÂØæË±°", id="flatmark", title="È´ò„Åï 0", open=False)
                 + ui.tour_html([{"target": "#a[", "title": "Â£ä„Çå„Åü", "text": "Â£ä„Çå„Åü„Çª„É¨„ÇØ„Çø„ÅÆÊâãÈ†Ü"},
                                 {"target": "#small", "title": "Â∞è„Åï„ÅÑ", "text": "Â∞è„Åï„ÅÑ„Éú„Çø„É≥"}], id="edgetour"))
        js = ui.module_script(ui.js_source("coachmark.js") + "window.coach={openCoachmark};")
        return ui.render_document(trusted_html=main + marks + js, title="Coachmark edges", css=bundled_css() + ui.css_source("coachmark.css"))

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
                            # üí° outside its target: right of a small one, left of one at the right edge, above a full-width one, below one at the top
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
                            expect(go('tour-1')).to_have_text('Ê¨°„Å∏')
                            expect(page.locator('#tour-1 button[value="skip"]')).to_have_text('„Çπ„Ç≠„ÉÉ„Éó')
                            expect(page.locator('#spot').locator('xpath=..').locator('.ui-coach-spot')).to_be_visible()
                            expect(page.locator('#ghostmark').locator('xpath=..').locator('.ui-coach-spot')).to_be_hidden()
                            page.keyboard.press('Shift')                                          # a key that is not Esc closes nothing
                            opened(['tour-1'])
                            # Ê¨°„Å∏: 2/3, #share at the very end of the page, so the card goes to the top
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
                            # Ê°àÂÜÖ„ÇíË¶ã„Çã starts it again; Esc, skip and ‚úñÔ∏è end it, and the focus goes back to the button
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
                            # the hotspot: nothing blocks the page until üí° is pressed; then a ringed card with no dim, and the tour it replaces ends
                            page.evaluate('scrollTo(0, 0)')
                            press(page.locator('#replay'))
                            spot = page.locator('#spot').locator('xpath=..').locator('.ui-coach-spot')
                            box = spot.bounding_box()
                            self.assertTrue(box['width'] >= 44 and box['height'] >= 44)
                            page.evaluate("scrollTo(0, document.getElementById('later').getBoundingClientRect().top + scrollY - 120)")   # üí° near the top, clear of the card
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
                    page = browser.new_page(viewport={'width': 390, 'height': 844})            # no script: nothing opens and no üí° shows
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
    """üé¨ capture_overlay_document (#269) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900): a sheet at the bottom on the phone and
    a box at the top right on the PC, ‚óè LIVE in white on red, "Step n/m ¬∑ m:ss.t", the detection state readable in every theme, a 2x2 grid of
    the supplied images, üôà Hide (a tap or a click, 44px), Alt+H and the ui-capture event (hide, show, toggle, remove, set); nothing moves."""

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
        from pysaiyanweboo import CANDIDATE_THEMES
        images = [(self.PNG, "Phone"), ("shot.svg", "PC"), (self.PNG, "Theme A"), (self.PNG, "Theme B")]
        page_html = ui.capture_overlay_document('<h1 id="under">Page under capture</h1>' + self.FIELDS + '<p>' + "Body text. " * 80 + "</p>", title="Capture",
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
                            self.assertEqual(self.state(page), {"hidden": False, "step": "1/4", "elapsed": "0:01.2", "detect": ["waiting", "‚è≥ ÂæÖÊ©ü‰∏≠"],
                                                                "live": False, "bar": [1, 4, "1 / 4", "1 / 4"], "seed": ["0", "‚Äì"]})
                            expect(page.locator(".ui-capture-status")).to_have_text("Step 1/4 ¬∑ 0:01.2")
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
                            for keys in ("KeyH", "Control+Alt+KeyH", "Meta+Alt+KeyH", "Alt+KeyJ"):                  # only Alt+H (no Ctrl, no ‚åò)
                                page.keyboard.press(keys)
                                expect(box).to_be_hidden()
                            page.keyboard.press("Alt+KeyH")
                            expect(box).to_be_visible()
                            self.assertEqual(page.evaluate("window.prevented"), [True, True, False, False, False, True])
                            # üî§ Never while typing: Option+H types Àô on a Mac, so in a field (an open shadow root too) Alt+H passes through untouched.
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
                            self.assertEqual(self.state(page), {"hidden": False, "step": "3/4", "elapsed": "1:05.4", "detect": ["found", "üéØ Ë¶ÅÁ¥†„ÇíÊ§úÂá∫"],
                                                                "live": True, "bar": [3, 4, "3 / 4", "3 / 4"], "seed": ["5", "5"]})
                            expect(page.locator("[data-ui-capture-live]")).to_be_hidden()
                            send({"steps": 10, "live": True, "detection": "missing"})
                            self.assertEqual(self.state(page), {"hidden": False, "step": "3/10", "elapsed": "1:05.4", "detect": ["missing", "‚ö†Ô∏è Êú™Ê§úÂá∫"],
                                                                "live": False, "bar": [3, 10, "3 / 10", "3 / 10"], "seed": ["5", "5"]})
                            expect(page.locator(".ui-capture-status")).to_have_text("Step 3/10 ¬∑ 1:05.4")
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
        """‚óè LIVE is not a .ui-tag: no theme puts "#" (modern) or "[ ]" (terminal) around it, and it stays white on red; a .ui-tag on the same
        page keeps its glyphs exactly as before. On a phone (390x844) and a PC (1440x900)."""
        from pysaiyanweboo import CANDIDATE_THEMES, THEMES
        page_html = ui.capture_overlay_document('<p><span class="ui-tag" id="plain">tag</span> <span class="ui-tag ui-pass" id="pass">ok</span></p>')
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
                                self.assertEqual(got["live"], ["none", "none", "#ffffff", "#b71c1c", "‚óè LIVE", "block", True, "1px", "#b71c1c"], theme)
                                self.assertEqual(got["plain"], want.get(theme, ["none", "none"]), theme)   # a tag's glyphs as before
                                self.assertEqual(got["pass"], ["none", "none"], theme)                      # status tags never had them
                            box = page.locator("[data-ui-capture-live]").bounding_box()
                            self.assertGreater(box["width"], 0)
                            self.assertGreater(box["height"], 0)
                            page.close()
                finally:
                    browser.close()

    def test_bind_capture_gives_controls_that_check_before_they_write(self):
        overlay = ui.capture_overlay_html(id="cap", step=1, steps=4, maximum=9)
        bare = ui.capture_overlay_html(id="bare", seed=False)
        js = ui.js_source("theme.js") + ui.js_source("capture.js") + "window.captureApi = {bindCapture, bindSeed};"
        page_html = ui.render_document(trusted_html='<main class="ui-page"></main>' + overlay + bare + ui.module_script(js), title="Capture",
                                       css=bundled_css() + ui.css_source("busy.css") + ui.css_source("capture.css"))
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
    """üçû toast_html (#269 07) on a phone (mobile-390x844, touch) and a PC (desktop-1440x900), on Playwright's clock: a notice is read from the live
    line and shown with a ‚úñÔ∏è that a tap or a click, Enter and Escape take away; info stays its whole time (paused under the pointer, with the focus,
    on a hidden page), an error stays until closed, the ui-toast event shows one too, and the region never takes the page's clicks."""

    def test_notices_show_wait_and_close_without_hover_on_both_sizes(self):
        parts = ui.component_parts('toast')
        body = ('<main class="ui-page"><button class="ui-button" type="button" id="save">‰øùÂ≠ò</button></main>' + parts['html']
                + ui.module_script(parts['js'] + 'window.showToast=showToast;window.toastTimeout=toastTimeout;window.gone=[];'
                                   'document.addEventListener("ui-toast-close",e=>gone.push(e.detail.message));'
                                   'document.getElementById("save").addEventListener("click",()=>showToast("‰øùÂ≠ò„Åó„Åæ„Åó„Åü"));'))
        with serve_pages({'toast.html': render_document(trusted_html=body, title='Toast', css=bundled_css())}) as origin:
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
                            self.assertEqual(page.evaluate('[toastTimeout("‰øùÂ≠ò„Åó„Åæ„Åó„Åü"), toastTimeout("„ÅÇ".repeat(100)), toastTimeout("„ÅÇ".repeat(400)), toastTimeout("x", "error")]'),
                                             [6000, 8000, 20000, 0])                               # longer words, longer time; errors stay
                            press(page.locator('#save'))
                            expect(page.locator('.ui-toast-text')).to_have_text(['‰øùÂ≠ò„Åó„Åæ„Åó„Åü'])
                            expect(page.get_by_role('status')).to_have_text('‰øùÂ≠ò„Åó„Åæ„Åó„Åü')       # read from the live line
                            close = page.get_by_role('button', name='Èñâ„Åò„Çã: ‰øùÂ≠ò„Åó„Åæ„Åó„Åü')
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
                            page.evaluate('showToast("Esc „ÅßÈñâ„Åò„Çã")')
                            page.get_by_role('button', name='Èñâ„Åò„Çã: Esc „ÅßÈñâ„Åò„Çã').focus()
                            page.keyboard.press('Escape')
                            expect(toasts).to_have_count(0)
                            if not touch:
                                page.evaluate('showToast("‰∏ä„Å´‰πó„Åõ„Çã")')
                                toasts.first.hover()
                                page.clock.run_for(30000)
                                expect(toasts).to_have_count(1)                                    # paused under the pointer
                                page.mouse.move(5, 5)
                                page.clock.run_for(6100)
                                expect(toasts).to_have_count(0)
                            page.evaluate('showToast("Èö†„Çå„Å¶„ÅÑ„ÇãÈñì")')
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
                            page.evaluate('document.dispatchEvent(new CustomEvent("ui-toast", {detail: {message: "‰øùÂ≠ò„Åß„Åç„Åæ„Åõ„Çì", tone: "error"}}))')
                            expect(page.get_by_role('alert')).to_have_text('‰øùÂ≠ò„Åß„Åç„Åæ„Åõ„Çì')
                            expect(page.locator('.ui-toast-text')).to_have_text(['‰øùÂ≠ò„Åß„Åç„Åæ„Åõ„Çì'])
                            self.assertEqual(toasts.first.locator('.ui-toast-text').evaluate('e => getComputedStyle(e, "::before").content'), '"‚õî "')
                            page.clock.run_for(120000)
                            expect(toasts).to_have_count(1)                                        # an error stays until closed
                            press(page.get_by_role('button', name='Èñâ„Åò„Çã: ‰øùÂ≠ò„Åß„Åç„Åæ„Åõ„Çì'))
                            expect(toasts).to_have_count(0)
                            page.evaluate('showToast("<b>x</b>", {timeout: 0})')
                            expect(toasts.locator('b')).to_have_count(0)                           # text, never markup
                            page.clock.run_for(120000)
                            expect(toasts).to_have_count(1)
                            page.get_by_role('button', name='Èñâ„Åò„Çã: <b>x</b>').focus()
                            page.keyboard.press('Space')
                            expect(toasts).to_have_count(0)
                            self.assertEqual(page.evaluate('gone'), ['‰øùÂ≠ò„Åó„Åæ„Åó„Åü', '‰øùÂ≠ò„Åó„Åæ„Åó„Åü', '‰øùÂ≠ò„Åó„Åæ„Åó„Åü', 'Esc „ÅßÈñâ„Åò„Çã', *([] if touch else ['‰∏ä„Å´‰πó„Åõ„Çã']),
                                                                       'Èö†„Çå„Å¶„ÅÑ„ÇãÈñì', '‰øùÂ≠ò„Åß„Åç„Åæ„Åõ„Çì', '<b>x</b>'])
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
    """highlight_html (#269 ÊäïÁ®ø3-12) in Chromium on a phone (390x844) and a PC (1440x900): the marker follows every theme with readable text
    (WCAG 4.5:1 against the marker), a phrase broken over two lines is marked on both, nothing moves and nothing spills out of the window."""

    def test_the_marker_is_readable_in_every_theme_and_wraps_at_both_sizes(self):
        from pysaiyanweboo import CANDIDATE_THEMES, THEMES, component_document
        text = 'Plain words, then a key phrase that is long enough to break over two lines on a narrow phone screen, and a deadline at the end.'
        page_html = component_document('highlight', text, ['a key phrase that is long enough to break over two lines on a narrow phone screen', 'words'],
                                       document_title='Highlight')
        warn = ui.highlight_html('deadline', tone='warn')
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
                            lines = marks.nth(1).evaluate('m => m.getClientRects().length'◊Õu„ÜÚµÎ(ö+my“6“ÊÜˆ∆BÉcê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬6vñbrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁFóF∆R””“	¯È‚tîbr"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2í¬µ≤	˘8ﬂ	¯È‚tîbr¬r6vñbu“¬≤~8é8(û8br¬r6vñb◊'B”u“¬≤~YÀx+ír¬r6÷∂Ru’“í2óG2˜v‚6V7FñˆÁ3¢FÜ˜6RóB6Ü˜w2¬2FÜWí&V@¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“‚7V÷÷'írê¢&˜r“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊7˜G2∆ír¬Ü5˜FWáC“~8é8(û8brê¢6V∆bÊ76W'Dw&VFW"á&˜rÊ&˜VÊFñÊuˆ&˜ÇÇï≤vÜVñváBu“¬í26Ü˜v‚¬&W6ñFRFÜRv˜&∆Bw26ÜVW@¢6“ÊÜˆ∆BÉÉê¢&˜rÊ∆ˆ6F˜"ÇrÁVí◊v˜&∆B◊7F"ríÊ6∆ñ6≤Çí2)àbFÜR6V7Fñˆ‚¬VÊFW"óG2fñWrw2Ê÷P¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇt•4Ù‚Á'6RÜ∆ˆ6≈7F˜&vRÊvWDóFV“Ç'Ví÷6á&ˆ÷SßFˆˆ«2÷6á&ˆ÷R"ííÊfbrí¿¢∑≤vá&Vbs¢r˜67&VV‚ÊáF÷¬6vñb◊'B”r¬v∆&V¬s¢	¯È‚tîb(¢8é8(û8bw’“ê¢6“ÊÜˆ∆BÉcê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2ï≥%“¬≤~YÀx+ír¬r6÷∂Ru“í2)àb&VG&WrFÜR&˜w3¢7Fñ∆¬FÜRÜVFñÊrw2˜v‚v˜&@¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊7˜G2r¬Ü5˜FWáC“~YÀx+íríÊ6∆ñ6≤Çí2&˜r∆VG2FÚóG26V7Fñˆ‚ÊB6∆˜6W2	˘y.˚à¢vRÁvóEˆf˜%˜W&¬Çr¢¢˜67&VV‚ÊáF÷¬6÷∂Rrê¢6V∆bÊ76W'D∆W72ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷∂RríÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜"í¬#Cê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS’¬'7˜G5¬%“ríÊ˜V‚"íê¢6“ÊÜˆ∆BÉsê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬77GVFñÚrí2	˘k¬g&÷VBfñWr∂VW2óG26V7FñˆÁ2FÚóG6V∆`¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁFóF∆R””“	˘k¬7GVFñÚr"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2í¬µ≤	˘8ﬂ	˘k¬7GVFñÚr¬r77GVFñÚu’“ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&ff˜&óFW2%“‚7V÷÷'írí2*Ÿg&ˆ“Ê˜FÜW"fñWs¢FÜRfñWr˜VÁ2¬FÜV‚FÜR6V7Fñˆ‡¢6“ÊÜˆ∆BÉsê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷fg2r¬Ü5˜FWáC“~8é8(û8bríÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&∆ˆ6Fñˆ‚ÊÜ6Ç””“r6vñb◊'B”rbbFˆ7V÷VÁBÁFóF∆R””“	¯È‚tîbr"ê¢6V∆bÊ76W'D∆W72ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvvñb◊'B”ríÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜"í¬#Cê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2ï≥“¬≤	˘8ﬂ	¯È‚tîbr¬r6vñbu“ê¢6“ÊÜˆ∆BÉÉê¢vRÊv˜FÚÇv&˜WC¶&∆Ê≤rí2	˘IbFÜR6÷RFG&W72ñ‚ÊWrF ¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬6vñb◊'B”rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&∆ˆ6Fñˆ‚ÊÜ6Ç””“r6vñb◊'B”rbbFˆ7V÷VÁBÁFóF∆R””“	¯È‚tîbr"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvvñb◊'B”ríÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜¬#C"ê¢vRÊv˜FÚÇv&˜WC¶&∆Ê≤rí2fñWr˜VÊVB'íóG2˜v‚FG&W73¢FÜR6÷R&˜w0¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬6vñbrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊7˜G2ríÊ∆VÊwFÇ””“2"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2í¬µ≤	˘8ﬂ	¯È‚tîbr¬r6vñbu“¬≤~8é8(û8br¬r6vñb◊'B”u“¬≤~YÀx+ír¬r6÷∂Ru’“ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2ê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤v6ˆ◊ˆÊVÁB÷6á&ˆ÷R◊fñWw2u“ï≤v6ˆ◊ˆÊVÁB÷6á&ˆ÷R◊fñWw2u“Áw&óFUˆ'óFW2Üvñbê¢f˜"vñGFÇ¬ÜVñváBñ‚ÇÉ3#¬ScÇí¬É3ì¬ÉCBí¬É#É¬Éí¬É#É¬3#íì¢26Ü˜'BfñWs¢FÜRfˆ˜BBFÜRvñÊF˜rw2fˆ˜@¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ÜVñváG“ê¢vRÊv˜FÚÇv&˜WC¶&∆Ê≤rê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢fˆ˜B“vRÊ∆ˆ6F˜"ÇrÁVí÷Fˆ˜"÷fˆ˜BríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'DWV¬ÇÜfˆ˜E≤wÇu“¬&˜VÊBÜfˆ˜E≤wvñGFÇu“í¬&˜VÊBÜfˆ˜E≤wíu“≤fˆ˜E≤vÜVñváBu“íí¬É¬vñGFÇ¬ÜVñváBí¬ávñGFÇ¬ÜVñváBíê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆ƒÜVñváB“Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ6∆ñVÁDÜVñváBrí¬¬ávñGFÇ¬ÜVñváBíê¢ñbÜVñváB‚C¢2	˘y.˚àÚ(∫Ú&RÊ˜BVÊFW"ó@¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜÜóB¬rÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“‚7V÷÷'írí¬ávñGFÇ¬ÜVñváBíê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜÜóB¬rÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“‚7V÷÷'írí¬ávñGFÇ¬ÜVñváBíê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬6vñbrí2∆ˆÊrˆÊS¢FÜW&RFˆÚ¬g&ˆ“F˜FÚVÊ@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁFóF∆R””“	¯È‚tîbr"ê¢f˜"F˜ñ‚É¬ììììíì†¢vRÊWf«VFRÇwí”‚67&ˆ∆≈FÚÉ¬íír¬F˜ê¢fˆ˜B“vRÊ∆ˆ6F˜"ÇrÁVí÷Fˆ˜"÷fˆ˜BríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'DWV¬á&˜VÊBÜfˆ˜E≤wíu“≤fˆ˜E≤vÜVñváBu“í¬ÜVñváB¬ávñGFÇ¬ÜVñváB¬F˜íê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢7FFñ6÷WFÜˆ@¢FVbF∆≤Çì†¢""$vRvÜ˜6RÜVFW"Üˆ∆G2	˘*√¢FÜRvRÁ7vW'2¬ÊB7F'G2óG2Á7vW&W"FÜRfó'7BFñ÷RFÜR6ÜB˜VÁ2è	˘*B¬FÜV‚(˚2@¢v˜&≤¬(˚2Ü∆bvívóFÇvVvR¬)»Rí‚"" ¢Á7vW"“Ç#«67&óCÊFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R÷6ÜBr∆S”Á≤ávñÊF˜rÁ6ñCÛÛ’µ“íÁW6ÇÜRÊFWFñ¬Ê˜V‚ì∂ñbÇRÊFWFñ¬Ê˜VÁ««vñÊF˜rÊ&˜Bó&WGW&„∑vñÊF˜rÊ&˜C”≤ ¢&6ˆÁ7E∂6ÜE”◊7v$6ÜBÊ&ñÊD6ÜBÜFˆ7V÷VÁB«∑&W7ˆÊCßFWáC”‚	˘z2r∑FWáBÊ∆VÊwFÇ≤rih~ZŸrw“ì∂6ÜBÁ7FGW2Ç~(˚2	˘z2r«∑“ì≤ ¢'6WEFñ÷V˜WBÇÇì”Ê6ÜBÁ7FGW2Ç~(˚2	˘z2SRr«∑f«VS£∆÷É£'“í√Cì∑6WEFñ÷V˜WBÇÇì”Á∂6ÜBÁ7FGW2Ç~)»R	˘z2rì∂6ÜBÁ&VGíÇó“√Éó“ì¬˜67&óC‚"ê¢&ˆGí“s∆÷ñ‚6∆73“'Ví◊vR#„∆ÉÔ	¯È‚tîc¬ˆÉ„«„∆ñC“&6≤"á&Vc“"7Fˆˆ«2÷6ÜB#Ô	˘*¬8(N8(Æikû8).àÓ8Û¬ˆ„¬˜‚r≤rrÊ¶ˆñ‚Übs∆É#Á∑”¬ˆÉ#„«7Gñ∆S“&÷ñ‚÷ÜVñváC£CÉÇ#Á∑ﬁ(
c¬˜‚rf˜"ñ‚Ç~8é8(û8br¬~8N8˛8(≤ríí≤s¬ˆ÷ñ„‚p¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí≤Á7vW"¬FóF∆S“	¯È‚tîbr¬773◊VíÊ'VÊF∆VEˆ772Çíê¢6á&ˆ÷R“≤v&ˆ&Bs¢≤wFóF∆Rs¢uDÙÙ≈2r¬vóFV◊2s¢∑≤wFWáBs¢	¯È‚tîbw’◊“¬wFˆˆ«2s¢≤	˘*¬s¢≤v∆&V¬s¢~888:>88>88Çr¬v∆&V≈ˆV‚s¢t6ÜBr¬w6∆˜Bs¢w6ñFRr¬v6ÜBs¢∞¢w∆6VÜˆ∆FW"s¢~8(N8(Æikû8).àÓ8Úr¬v6Üó2s¢≤Ç~)Ÿ2K€˛8Nikír¬~8>8Ó89Æ8;Œ8+é8ÓK€˛8Nikû8˛˚…Úrï“¬w&VGís¢f«6R¬w7FGW2s¢	˘*B	˘z2w◊◊◊–¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬6á&ˆ÷Rí¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rrê¢Fˆ˜"“≤w66ÜV÷s¢w7v"÷Fˆ˜"Ûr¬v7W'&VÁBs¢r‚ˆvñbÊáF÷¬r¬v≤s¢¬wvW2s¢∑≤vV÷ˆ¶ís¢	¯È‚r¬v∆&V¬s¢ttîbr¬vá&Vbs¢r‚ˆvñbÊáF÷¬w’◊–¢&WGW&‚VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2ÇvFˆ˜"r¬Fˆ˜"¬fˆ˜C’G'VR¬6ó¶S’G'VRí¬66˜S“rÁVí÷Fˆ˜"÷fˆ˜Brê†¢FVbFW7Eˆˆ6ÜEˆ÷ˆÊu˜FÜUˆV÷ˆ¶ï˜7Fó5ˆ˜VÂˆ&W6ñFU˜FÜU˜vRá6V∆bì†¢""/	˘*¬ñ‚FÜRÜVFW"ÜFˆˆ¬ˆb∂ñÊB6ÜFì¢óB˜VÁ26ˆÁfW'6Fñˆ‚FÜRvRÁ7vW'2ÊB6ó26ÚˆÊ6RáVí÷6á&ˆ÷R÷6ÜB(	BFÜRvP¢7F'G2óG2Á7vW&W"FÜV‚í‚óB6óG2ñ‚FÜR6Ü&VB&˜GFˆ“6ÜVWBá6ÜVWEˆáF÷¬w2Fñ∆ˆrí‚ˆ‚ÜˆÊRFÜBó2÷ˆF¬6ÜVWBBFÜP¢vñÊF˜rw2fˆ˜C¢F"7Fó2ñ‚óB¬FÜRvR&VÜñÊBFˆW2Ê˜B67&ˆ∆¬¬ÊB)…n˚àÚ¬W66R˜"F&W6ñFRóB6áWG2óB‚g&ˆ“ìcÇóBó2¢6ˆ«V÷‚&W6ñFRFÜR6ñFR&"FÜBfˆ∆∆˜w2FÜR67&ˆ∆¬ÊB7Fó2˜V‚vÜñ∆Rñ˜Rv˜&≤&W6ñFRóC¢6∆ñ6≤ˆ‚FÜRvRFˆW2Ê˜B6áW@¢óC≤)…n˚àÚ¬W66R¬óG2˜v‚V÷ˆ¶í˜"Ê˜FÜW"÷VÁRFˆW2‚FÜR6ˆÁfW'6Fñˆ‚ó27Fñ∆¬FÜW&RvÜV‚óB˜VÁ2vñ‚¬ÊBvñÊF˜rFÜ@¢w&˜w2˜"6á&ñÊ∑27&˜72ìcÇ∂VW2óB˜V‚¬FÜR˜FÜW"ví‚óG2FG&W72ó2óG2&˜Çw2ñC¢∆ñÊ≤FÚ7Fˆˆ«2÷6ÜF˜VÁ2ó@¢vÜW&Rñ˜R&R¬ÊBvR˜VÊVBBóB7F'G2vóFÇóB˜V‚‚(˚2óG2V÷ˆ¶ívV'2FÜRfó'7B6ñv‚ˆbFÜR7FGW2∆ñÊP¢è	˘*B(i"(˚2(i")»Rí¬6áWB˜"˜V‚¬ÊB7FGW2áFWáB¬'Bñ6Ü˜w2vVvRVÊFW"FÜR∆ñÊS¢Bv˜&≤á∑“í¬Ü˜rf"á∑f«VR¬÷á“í¿¢ÊˆÊRvÜV‚FˆÊR‚5t%Ùtîe6∂VW26ˆ◊ˆÊVÁB÷6á&ˆ÷R÷6ÜBÊvñb‚"" ¢ó5ˆ˜V‚“&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“ríÊ˜V‚ ¢÷ˆF¬“"ÜB”‚BÊ˜V‚bbBÊ÷F6ÜW2Çs¶÷ˆF¬rííÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“Fñ∆ˆrríí ¢&W6ñFR“"ÜB”‚BÊ˜V‚bbBÊ÷F6ÜW2Çs¶÷ˆF¬rííÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“Fñ∆ˆrríí ¢∆ˆ6∂VB“&vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ&ˆGííÊ˜fW&f∆˜r””“vÜñFFV‚r ¢ÜV∆B“&Fˆ7V÷VÁBÊ7FófTV∆V÷VÁBÊ6∆˜6W7BÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“Fñ∆ˆrrí”“ÁV∆¬ ¢'V&&∆W2“%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷RÁVí÷6ÜB÷◊6rrï“Ê÷Ü‚”‚‚ÁVW'ï6V∆V7F˜"ÇrÁVí÷6ÜB÷&ˆGíríÁFWáD6ˆÁFVÁBí ¢ÜóB“Ç'2”‚≤6ˆÁ7B‚“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"á2í¬"“‚ÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇí¬B“Fˆ7V÷VÁBÊV∆V÷VÁDg&ˆ’ˆñÁBá"ÁÇ≤"ÁvñGFÇÚ"¬"Áí≤"ÊÜVñváBÚ"ì≤ ¢"&WGW&‚‚””“B«¬‚Ê6ˆÁFñÁ2áBí“"ê¢vóFÇ6W'fU˜vW2á≤vvñbÊáF÷¬s¢6V∆bÁF∆≤Çó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢Sc¬vÜVñváBs¢cC“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÜó5ˆ˜V‚íê¢6V∆bÊ76W'Dó4ÊˆÊRávRÊWf«VFRÇwvñÊF˜rÊ&˜BÛÚÁV∆¬ríí2Ê˜FÜñÊr7F'G2&Vf˜&RóBó2˜VÊV@¢÷&≤“&vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írí¬s£¶gFW"ríÊ6ˆÁFVÁB ¢vVvR“"Ü"”‚"bb"ÊÜñFFV‚Ú∂"ÊÜ4GG&ñ'WFRÇwf«VRrí¬"Áf«VR¬"Ê÷Ö“¢ÁV∆¬íÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊&ˆw&W75“ríí ¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ÷&≤í¬r/	˘*B"rí2	˘*BóG2V÷ˆ¶í6ó26ÚvÜñ∆RóBó26áW@¢6V∆bÊ76W'Dó4ÊˆÊRávRÊWf«VFRÜvVvRíê¢6“ÊÜˆ∆BÉSê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írí2	˘*¬˜VÁ3¢FÜRvRÜV'2óB¬ÊB7F'G0¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üb'∂÷&∑“””“u¬.(˚5¬"r"í2(˚2Bv˜&≥¢vVvRvóFÇÊÚÁV÷&W"ñW@¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜvVvRí¬¥f«6R¬¬“ê¢6“ÊÜˆ∆BÉ#ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊7FGW5“ríÁFWáD6ˆÁFVÁB””“~(˚2	˘z2SRr"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜvVvRí¬µG'VR¬¬%“í2(
bFÜV‚Ü˜rf ¢6“ÊÜˆ∆BÉ#ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊7FGW5“ríÁFWáD6ˆÁFVÁB””“~)»R	˘z2r"ê¢6V∆bÊ76W'DWV¬Ö∑vRÊWf«VFRÜ÷&≤í¬vRÊWf«VFRÜvVvRï“¬≤r.)»R"r¬ÊˆÊU“í2)»RFˆÊS¢FÜR6ñv‚6ÜÊvW2¬FÜRvVvRvˆW0¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwvñÊF˜rÁ6ñBrí¬µG'VU“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊ7FófTV∆V÷VÁBÊñBrí¬wFˆˆ«2÷6ÜB÷ñÁWBrê¢6“ÊÜˆ∆BÉcê¢vRÊ∂Wñ&ˆ&BÁGóRÇ~8>8)>8æ88Úrê¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtVÁFW"rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üb'∂'V&&∆W7“ÊñÊ6«VFW2Ç	˘z2Rih~ZŸrrí"ê¢6“ÊÜˆ∆BÉcê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6ï“rí26Üó6VÊG2óG2FWá@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üb'∂'V&&∆W7“ÊñÊ6«VFW2Ç	˘z2ih~ZŸrrí"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ'V&&∆W2í¬≤~8>8)>8æ88Úr¬	˘z2Rih~ZŸrr¬~8>8Ó89Æ8;Œ8+é8ÓK€˛8Nikû8˛˚…Úr¬	˘z2ih~ZŸru“ê¢6“ÊÜˆ∆BÉsê¢6V∆bÊ76W'DWV¬Ö∑vRÊWf«VFRÜ÷ˆF¬í¬vRÊWf«VFRÜ∆ˆ6∂VBï“¬µG'VR¬G'VU“í2	˘;÷ˆF¬6ÜVWC¢FÜRvRvóG2&VÜñÊBó@¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊6ÜVWB◊FóF∆RríÁFWáD6ˆÁFVÁB"í¬	˘*¬888:>88>88Çrê¢f˜"Úñ‚&ÊvRÉ"ì¢2F"vˆW2&˜VÊBñÁ6ñFRó@¢vRÊ∂Wñ&ˆ&BÁ&W72ÇuF"rê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜÜV∆Bíê¢vRÊ÷˜W6RÊ6∆ñ6≤É#É¬#Bí2F&W6ñFRóBáFÜR&6∂G&˜í6áWG2ó@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Çrr≤ó5ˆ˜V‚ê¢6V∆bÊ76W'DWV¬Ö∑vRÊWf«VFRÜ÷&≤í¬vRÊWf«VFRÜ∆ˆ6∂VBï“¬≤r.)»R"r¬f«6U“í26áWB¬óG2V÷ˆ¶í7Fñ∆¬6ó2óBó2&VGê¢6“ÊÜˆ∆BÉSê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írí2(
bÊBFÜR6ˆÁfW'6Fñˆ‚ó27Fñ∆¬FÜW&P¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ü÷ˆF¬ê¢6V∆bÊ76W'DWV¬Ü∆V‚ávRÊWf«VFRÜ'V&&∆W2íí¬Bê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6áWE“rí2)…n˚à¢6V∆bÊ76W'Df«6RávRÊWf«VFRÜó5ˆ˜V‚íê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊ7FófTV∆V÷VÁBÊñB””“wFˆˆ«2÷6ÜB÷ñÁWBr"ê¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtW66Rrí2W66R¬g&ˆ“óG2&˜Ä¢6V∆bÊ76W'Df«6RávRÊWf«VFRÜó5ˆ˜V‚íê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇwvñÊF˜rÁ6ñBÊ∆VÊwFÇ””“brê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwvñÊF˜rÁ6ñBrí¬µG'VR¬f«6R¬G'VR¬f«6R¬G'VR¬f«6U“ê¢6“ÊÜˆ∆BÉSê¢vRÊ6∆ñ6≤Çr66≤rí2	˘Ir∆ñÊ≤FÚóG2FG&W72˜VÁ2óB¬ÜW&P¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üó5ˆ˜V‚ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇv∆ˆ6Fñˆ‚ÊÜ6Çrí¬rrê¢6“ÊÜˆ∆BÉcê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6áWE“rê¢vRÊ6∆ñ6≤Çr66≤rí2(
bWfW'íFñ÷P¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üó5ˆ˜V‚ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6áWE“rê¢'&ófVB“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢Sc¬vÜVñváBs¢cC“í2(
bÊBvR˜VÊVBBóB7F'G2vóFÇóB˜V‡¢'&ófVBÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬7Fˆˆ«2÷6ÜBrê¢'&ófVBÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊7FGW5“ríÁFWáD6ˆÁFVÁB””“~)»R	˘z2r"ê¢6V∆bÊ76W'EG'VRÜ'&ófVBÊWf«VFRÜó5ˆ˜V‚íê¢'&ófVBÊ6∆˜6RÇê¢f˜"vñGFÇ¬ÜVñváBñ‚ÇÉ3#¬ScÇí¬É3ì¬ÉCBí¬É#É¬Éíì†¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ÜVñváG“ê¢vRÊWf«VFRÇw67&ˆ∆≈FÚÉ¬írê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ü÷ˆF¬ñbvñGFÇ¬ìcV«6R&W6ñFRê¢vRÊWf«VFRÜbw∑vñGFá“¬ìc«¬67&ˆ∆≈FÚÉ¬Círí2g&ˆ“ìcÇóBfˆ∆∆˜w2FÜR67&ˆ∆¿¢&˜Ç“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“r≤ÇrÁVí◊6ÜVWBrñbvñGFÇ¬ìcV«6RrÁVí◊v˜&∆B◊ÊV¬rííÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'EG'VRÜ&˜Ö≤wÇu“„“ÊB&˜Ö≤wíu“„“ÊB&˜Ö≤wÇu“≤&˜Ö≤wvñGFÇu“√“vñGFÇÊB&˜Ö≤wíu“≤&˜Ö≤vÜVñváBu“√“ÜVñváB¬ávñGFÇ¬ÜVñváB¬&˜Çíê¢6V∆bÊ76W'Dw&VFW$WV¬Ü&˜Ö≤vÜVñváBu“¬3#¬ávñGFÇ¬ÜVñváBíê¢f˜"'Bñ‚Çu∂FF÷6ÜB÷ñÁWE“r¬u∂FF÷6ÜB◊6VÊE“r¬u∂FF÷6ÜB◊6áWE“rì¢2óG2&˜Ç¬)ÍBÊB)…n˚àÚ6‚&R&V6ÜV@¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜÜóB¬rÁVí÷6á&ˆ÷Rr≤'Bí¬ávñGFÇ¬ÜVñváB¬'Bíê¢∆ˆr“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí÷6ÜB÷∆ˆrríÊ&˜VÊFñÊuˆ&˜ÇÇí2FÜR∆ˆrF∂W2FÜR&ˆˆ“FÜBó2∆Vg@¢6V∆bÊ76W'Dw&VFW$WV¬Ü∆ˆu≤vÜVñváBu“¬ìb¬ávñGFÇ¬ÜVñváBíê¢ñbvñGFÇ¬ìc¢2	˘;FÜR6Ü&VB6ÜVWB¬BFÜRvñÊF˜rw2fˆ˜@¢6V∆bÊ76W'DWV¬Ö∂&˜Ö≤wÇu“¬&˜Ö≤wvñGFÇu“¬&˜VÊBÜ&˜Ö≤wíu“≤&˜Ö≤vÜVñváBu“ï“¬≥¬vñGFÇ¬ÜVñváE“¬ávñGFÇ¬ÜVñváBíê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜ∆ˆ6∂VBí¬ávñGFÇ¬ÜVñváBíê¢6“ÊÜˆ∆BÉìê¢V«6S¢26ˆ«V÷‚&W6ñFRFÜR6ñFR& ¢6ñFR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W74WV¬Ü&˜Ö≤wÇu“≤&˜Ö≤wvñGFÇu“¬6ñFU≤wÇu“¬ávñGFÇ¬ÜVñváBíê¢6V∆bÊ76W'DWV¬Ö∑vRÊWf«VFRÜ∆ˆ6∂VBí¬vRÊWf«VFRÇw67&ˆ∆≈írï“¬¥f«6R¬C“ê¢vRÊ6∆ñ6≤Çv÷ñ‚É"rí2v˜&≤&W6ñFRóC¢óB7Fó0¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜó5ˆ˜V‚íê¢vRÊfˆ7W2ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6VÊE“rí2(
bÊBF"∆VfW2óBf˜"FÜRvP¢f˜"Úñ‚&ÊvRÉBì†¢vRÊ∂Wñ&ˆ&BÁ&W72ÇuF"rê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÜÜV∆Bíê¢6“ÊÜˆ∆BÉìê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷÷˜&U“‚7V÷÷'írí2Ê˜FÜW"÷VÁS¢ˆÊR˜V‚BFñ÷P¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übr∂ó5ˆ˜VÁ“bb∂&W6ñFW“rê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ü&W6ñFRê¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢3ì¬vÜVñváBs¢ÉCG“í2FÜRvñÊF˜r6á&ñÊ∑3¢7Fñ∆¬˜V‚¬6ÜVWBÊ˜p¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ü÷ˆF¬ê¢6V∆bÊ76W'DWV¬Ü∆V‚ávRÊWf«VFRÜ'V&&∆W2íí¬Bê¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ÜVñváG“í2(
bÊBw&˜w3¢&W6ñFRFÜRvRvñ‡¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ü&W6ñFRê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜó5ˆ˜V‚íê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6áWE“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übr∂ó5ˆ˜VÁ“rê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2ê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤v6ˆ◊ˆÊVÁB÷6á&ˆ÷R÷6ÜBu“ï≤v6ˆ◊ˆÊVÁB÷6á&ˆ÷R÷6ÜBu“Áw&óFUˆ'óFW2Üvñbê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆˆ6ÜG5˜v&’ˆ6∑5ˆˆÊ6U˜vÜVÂˆóEˆ˜VÁ5ˆÊE˜'VÁ5ˆˆÊ«ïˆˆÂˆ˜ñW2á6V∆bì†¢""/	˘JR6ÜBÁv&“á∂6≤¬'VÁ“ñ¢Ê˜FÜñÊró26∂VB˜"'V‚vÜñ∆RFÜR6ÜBó26áWC≤FÜRfó'7BFñ÷R	˘*¬˜VÁ2¬&˜B'V&&∆R6∑26∂ ¢vóFÇ	˘JRkäû8(8(≤ÊB8.8é8r¬ÊBFÜR&˜ÇF∂W2FWáB÷VÁvÜñ∆R‚8.8é8s¢FÜR'V&&∆RvˆW2¬Ê˜FÜñÊr'VÁ2¬ÊBFÜR6ÜB˜VÁ2vñ‚vóFÜ˜W@¢6∂ñÊrÜf˜"FÜó2vRí‚ˆ‚ÊWrfó6óB	˘JRkäû8(8(≤'VÁ2óB¬ˆÊ6R¬ÊBFÜR'V&&∆R∂VW2vÜBv26Ü˜6V‚‚5t%Ùtîe6∂VW0¢6ˆ◊ˆÊVÁB÷6ÜB◊v&“Êvñb‚"" ¢'V&&∆W2“%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷RÁVí÷6ÜB÷◊6rrï“Ê÷Ü‚”‚‚ÁVW'ï6V∆V7F˜"ÇrÁVí÷6ÜB÷&ˆGíríÁFWáD6ˆÁFVÁBí ¢ˆffW"“Ç"ÇÇí”‚≤6ˆÁ7B∂6ÜE““7v$6ÜBÊ&ñÊD6ÜBÜFˆ7V÷VÁBì≤vñÊF˜rÁ&‚“≤ ¢"6ÜBÁv&“á∂6≥¢	˙IbXXé8æä™ﬁ8(˚…Ú	˘:b{HBSc‘"+r	˘;bví‘fíhÍéZZÇr¬'V„¢7ñÊ2Çí”‚≤vñÊF˜rÁ&‚≤≤◊“í“íÇí"ê¢7V÷÷'í¬6≤“rÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'ír¬	˙IbXXé8æä™ﬁ8(˚…Ú	˘:b{HBSc‘"+r	˘;bví‘fíhÍéZZÇp¢6÷U˜&˜r“Ç"ÇÇí”‚≤6ˆÁ7B◊6r“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷RÁVí÷6ÜB÷◊6rrí¬F˜“R”‚÷FÇÁ&˜VÊBÜRÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜ì≤ ¢"&WGW&‚ÊWr6WBÖ≤‚‚Ê◊6rÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷6ÜB◊v&’“'WGFˆ‚¬∂FF÷6ÜB◊&V7E“rï“Ê÷áF˜ííÁ6ó¶R““íÇí"ê¢vóFÇ6W'fU˜vW2á≤vvñbÊáF÷¬s¢6V∆bÁF∆≤Çó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢#É¬vÜVñváBs¢É“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢f˜"∆&V¬¬∂WB¬&‚ñ‚ÇÇ~8.8é8rr¬µ“¬í¬Ç	˘JRkäû8(8(≤r¬∂6≤≤r(i"	˘JRkäû8(8(≤u“¬íì†¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÊWf«VFRÜˆffW"ê¢6V∆bÊ76W'DWV¬Ö∑vRÊWf«VFRÜ'V&&∆W2í¬vRÊWf«VFRÇwvñÊF˜rÁ&‚rï“¬µµ“¬“í26áWC¢Ê˜FÜñÊr6∂VB¬Ê˜FÜñÊr'V‡¢vRÊ6∆ñ6≤á7V÷÷'íí2	˘*¬˜VÁ3¢'V&&∆R6∑0¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übw∂'V&&∆W7“Ê∆VÊwFÇ””“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ'V&&∆W2í¬∂6µ“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6÷U˜&˜rí¬í2	˘JR8.8é8r	˘à˚»≤ˆ‚ˆÊR&˜rÇ3scê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB÷ñÁWE“r¬~8Ó8hô>8n8(≤rí2(
bÊBFÜR&˜Ç7Fñ∆¬F∂W2FWá@¢6“ÊÜˆ∆BÉsê¢vRÊ6∆ñ6≤ÜbrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊v&’“'WGFˆ„ßFWáB÷ó2Ç'∂∆&V«“"írê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜbwvñÊF˜rÁ&‚””“∑&Á“bbFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"ÁVí÷6á&ˆ÷R∂FF÷6ÜB◊v&’“"írê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ'V&&∆W2í¬∂WBê¢6“ÊÜˆ∆BÉCê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6áWE“rí26áWBÊB˜V‚vñ„¢6∂VBˆÊ6RˆÊ«ê¢vRÊ6∆ñ6≤á7V÷÷'íê¢vRÁvóEˆf˜%˜Fñ÷V˜WBÉ3ê¢6V∆bÊ76W'DWV¬Ö∑vRÊWf«VFRÜ'V&&∆W2í¬vRÊWf«VFRÇwvñÊF˜rÁ&‚rï“¬∂∂WB¬&Â“ê¢2	¯…FÜRˆffW"7V∑2FÜR6á&ˆ÷Rw2∆ÊwVvRá∂¶¬VÁ“í¬óG2˜v‚'WGFˆÁ2FˆÚ¬ÊBfˆ∆∆˜w2	¯…vÜV‚óB6ÜÊvW2Ç3scê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'íríÊ6∆ñ6≤Çê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“ríÁ6V∆V7Eˆ˜Fñˆ‚ÇvV‚rê¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtW66Rrê¢vRÊWf«VFRÜˆffW"Á&W∆6RÇ&6≥¢r"≤6≤≤"r"¬&6≥¢∂¶¢r"≤6≤≤"r¬V„¢	˙Ib&VBóBfó'7CÚ	˘:b&˜WBSc‘"+r	˘;bví‘fíw“"íê¢vRÊ6∆ñ6≤á7V÷÷'íê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übw∂'V&&∆W7“Ê∆VÊwFÇ””“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ'V&&∆W2í¬≤	˙Ib&VBóBfó'7CÚ	˘:b&˜WBSc‘"+r	˘;bví‘fíu“ê¢WáV7BávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊v&’“'WGFˆ‚rííÁFıˆÜfU˜FWáBÖ≤	˘JRv&“Wr¬t∆FW"u“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6÷U˜&˜rí¬ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6áWE“rê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'íríÊ6∆ñ6≤Çê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“ríÁ6V∆V7Eˆ˜Fñˆ‚Çv¶rê¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtW66Rrê¢vRÊ6∆ñ6≤á7V÷÷'íê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ'V&&∆W2í¬∂6µ“ê¢WáV7BávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊v&’“'WGFˆ‚rííÁFıˆÜfU˜FWáBÖ≤	˘JRkäû8(8(≤r¬~8.8é8ru“ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2ê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤v6ˆ◊ˆÊVÁB÷6ÜB◊v&“u“ï≤v6ˆ◊ˆÊVÁB÷6ÜB◊v&“u“Áw&óFUˆ'óFW2Üvñbê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆ˜F&∆UˆñÂˆˆ6ÜEˆ'V&&∆U˜w&5ˆñÁ7FVEˆˆe˜67&ˆ∆∆ñÊu˜6ñFWvó2á6V∆bì†¢""/	˘9&˜Bw2F&∆RÜˆÜV«ˆb6ˆ÷÷ÊG2ÊBvÜBV6ÇFˆW2ífóG2ÜˆÊRw2'V&&∆S¢óG26V∆«2w&¬∆ˆÊr6ˆFRFˆÚ¬Ê@¢Ê˜FÜñÊrñ‚FÜR∆ˆr67&ˆ∆«26ñFWvó2Ç3scí‚"" ¢&˜w2“rrÊ¶ˆñ‚Übs«G#„«FCÁ∂ñ6ˆÁ”¬˜FC„«FC„∆6ˆFSÁ∂6÷G”¬ˆ6ˆFS„¬˜FC„«FCÁ∂FˆW7”¬˜FC„¬˜G#‚rf˜"ñ6ˆ‚¬6÷B¬FˆW2ñ‚Ä¢Ç	˘H¬r¬rˆ÷7æäàâí¬DÙÙ¬X
B¬DÙÙ¬¥•4ÙÁ“¬∆ˆu“r¬~89Æ8;Œ8+é8ÓKäﬁ8‚‘58+^8;Œ898;Œ8éäõ8û˚»áFˆˆ«2ˆ∆ó7N8;∑Fˆˆ«2ˆ6∆Œ8%vñ∂óVFñ8;µˆº:îû8;∂ÙV÷&VN8;µvñ∂ñFF8;µVÊï&˜N8;¥vóDáV.˚»ír¢"í¿¢Ç	˙{rr¬rˆˆ∆Ê“∂«2¬w&W¬∆ñ∂R¬6Ü˜r¬6∆2¬6V7FñˆÁ2¬ÊWE“(
br¬~z∫˛i æ8Ó8:˛8;>8:û8*N88Æ8;Œô∏bÙƒ‰“8).Xπ^8æ8û˚»éhÍ.8û8;æä™ﬁ8(8;æ8(.8~8æ8~8n8;æôªæXŸ>˚»írííê¢F&∆R“bs«F&∆S„«FÜVC„«G#„«FÉ„¬˜FÉ„«FÉÓ8+>89Ó8;>88ì¬˜FÉ„«FÉÓ8û8(æ8>8É¬˜FÉ„¬˜G#„¬˜FÜVC„«F&ˆGìÁ∑&˜w7”¬˜F&ˆGì„¬˜F&∆S‚p¢vóFÇ6W'fU˜vW2á≤vvñbÊáF÷¬s¢6V∆bÁF∆≤Çó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢3ì"¬vÜVñváBs¢sc“ê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6ÜE“‚7V÷÷'írê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB◊6VÊE“ríÁFWáD6ˆÁFVÁB””“	˘:Br"ê¢vRÊWf«VFRÇwF&∆R”‚7v$6ÜBÊ&ñÊD6ÜBÜFˆ7V÷VÁB¬∑&W7ˆÊC¢Çí”‚F&∆W“ír¬F&∆Rê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB÷ñÁWE“r¬rˆÜV«rê¢vRÁ&W72ÇrÁVí÷6á&ˆ÷R∂FF÷6ÜB÷ñÁWE“r¬tVÁFW"rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷RÁVí÷6ÜB÷&˜BF&∆Rrê¢vñFR“vRÊWf«VFRÇ"""Çí”‚≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷RÁVí÷6ÜB÷∆ˆr¬ÁVí÷6á&ˆ÷RÁVí÷6ÜB÷◊6r¬ÁVí÷6á&ˆ÷RÁVí÷6ÜB÷◊6rF&∆Rrï–¢Êfñ«FW"ÜR”‚RÁ67&ˆ∆≈vñGFÇ‚RÊ6∆ñVÁEvñGFÇ≤íÊ÷ÜR”‚RÊ6∆74Ê÷R«¬RÁFtÊ÷Rí"""ê¢6V∆bÊ76W'DWV¬ávñFR¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆ÷˜&Uˆ÷VÁUˆ∆ñÊ∑5˜FıˆÂˆ˜fW&f∆˜vñÊu˜67&ˆ∆≈˜&VvñˆÂˆˆÊ«íá6V∆bì†¢vñFR“s«7‚7Gñ∆S“&Fó7∆ì¶ñÊ∆ñÊR÷&∆ˆ6≥∑vñGFÉ£#É∂ÜVñváC£CáÇ#ÂvñFR6ˆÁFVÁC¬˜7„‚p¢'B“VíÊ6ˆ◊ˆÊVÁE˜'G2Çw67&ˆ∆¬r¬vñFR¬∆&V√“uvñFR&˜rr¬ñC“wvñFRrê¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vR#„∆FóbÜñFFV„‚r≤VíÁ67&ˆ∆≈ˆáF÷¬ávñFR¬∆&V√“tÜñFFV‚&˜rr¬ñC“vÜñFFV‚◊&˜rrí≤s¬ˆFóc‚p¢≤VíÁ67&ˆ∆≈ˆáF÷¬Çs«7„‰fóG3¬˜7„‚r¬∆&V√“u6Ü˜'B&˜rr¬ñC“w6Ü˜'B◊&˜rrê¢≤s«7Gñ∆S“&÷ñ‚÷ÜVñváC£ìÇ#Â76W#¬˜„∆FóbñC“'vñFR÷Ü˜7B#‚r≤'E≤váF÷¬u“≤s¬ˆFóc„¬ˆ÷ñ„‚rê¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí≤VíÊ÷ˆGV∆U˜67&óBá'E≤vß2u“í¬FóF∆S“u67&ˆ∆¬6Ü˜'F7WBr¬773◊VíÊ'VÊF∆VEˆ772Çíê¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rrí¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rrê¢vóFÇ6W'fU˜vW2á≤w67&ˆ∆¬ÊáF÷¬s¢'Vñ«G“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢VÊvñÊR“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢f˜"FÜV÷Rñ‚Çv÷ˆFW&‚r¬vvóFáV"÷∆ñ∂Rrì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇ¬FÜV÷S◊FÜV÷Rì†¢vR“VÊvñÊRÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢É“ê¢G'ì†¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&ˆ∆¬ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÊWf«VFRÇ'B”‚Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷R“B"¬FÜV÷Rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr7vñFRríÊ6∆˜6W7BÇrÁVí◊67&ˆ∆¬÷˜fW"rí”“ÁV∆¬"ê¢÷VÁR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“rê¢ßV◊“÷VÁRÊ∆ˆ6F˜"Çu∂FF◊67&ˆ∆¬◊&VvñˆÂ“rê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr7vñFR÷Ü˜7BríÊÜñFFV‚“G'VR"ê¢÷VÁRÊ∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢WáV7BÜßV◊íÁFıˆ&UˆÜñFFV‚Çê¢÷VÁRÊ∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr7vñFR÷Ü˜7BríÊÜñFFV‚“f«6R"ê¢÷VÁRÊ∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢WáV7BÜ÷VÁRÊ∆ˆ6F˜"Çu∂FF◊67&ˆ∆√“'F˜%“rííÁFıˆÜfU˜FWáBÇ	˘I“rê¢WáV7BÜ÷VÁRÊ∆ˆ6F˜"Çu∂FF◊67&ˆ∆√“&&˜GFˆ“%“rííÁFıˆÜfU˜FWáBÇ	˘I¢rê¢WáV7BÜßV◊íÁFıˆ&U˜fó6ñ&∆RÇê¢ßV◊Ê6∆ñ6≤Çê¢&Vvñˆ‚“vRÊ∆ˆ6F˜"Çr7vñFRrê¢WáV7Bá&Vvñˆ‚íÁFıˆ&Uˆfˆ7W6VBÇê¢WáV7BÜ÷VÁRíÊÊ˜E˜FıˆÜfUˆGG&ñ'WFRÇv˜V‚r¬rrê¢&Vvñˆ‚Á&W72ÇtVÊBrê¢6V∆bÊ76W'Dw&VFW"á&Vvñˆ‚ÊWf«VFRÇvR”‚RÁ67&ˆ∆ƒ∆VgBrí¬ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ6∆ñVÁEvñGFÇrí¬ê¢&Vvñˆ‚Á&W72ÇtÜˆ÷Rrê¢6V∆bÊ76W'DWV¬á&Vvñˆ‚ÊWf«VFRÇvR”‚RÁ67&ˆ∆ƒ∆VgBrí¬ê¢fñÊ∆«ì†¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢VÊvñÊRÊ6∆˜6RÇê†¢FVbFW7E˜FÜUˆ6á&ˆ÷UˆÊE˜FÜUˆFˆ˜'5ˆfˆ˜Eˆfˆ∆∆˜uˆg&ˆ’˜vU˜Fı˜vRá6V∆bì†¢vóFÇ6W'fU˜vW2á6V∆bÁvW2Çíí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢Sc¬vÜVñváBs¢CÉ“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢6∆ˆ6≤“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6∆ˆ6µ“rê¢fó'7B“6∆ˆ6≤ÊñÊÊW%˜FWáBÇê¢6V∆bÊ76W'E&VvWÇÜfó'7B¬"uÂ∆E∆C•∆E∆C•∆E∆BBrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'B”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6∆ˆ6µ“ríÁFWáD6ˆÁFVÁB”“B"¬&s÷fó'7B¬Fñ÷V˜WC”3ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇtˆ&¶V7BÊ∂Wó2Ü∆ˆ6≈7F˜&vRírí¬µ“ê¢6“ÊÜˆ∆BÉcê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“‚7V÷÷'írí2	˘y.˚àÚFÜó2vR¬FÜV‚óG26V7FñˆÁ0¢&˜w2“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊7˜G2rê¢6V∆bÊ76W'DWV¬Ö∑BÁ&W∆6RÇu∆‚r¬rríf˜"Bñ‚&˜w2Ê∆ˆ6F˜"ÇvríÊ∆≈ˆñÊÊW%˜FWáG2Çï“¬≤	˘8ﬂ	¯È‚tîbr¬~8é8(û8br¬~8Æ8(û8û8(≤r¬~8N8˛8(≤u“ê¢&˜w2Ê∆ˆ6F˜"Çv∆ír¬Ü5˜FWáC“~8N8˛8(≤ríÊ∆ˆ6F˜"ÇrÁVí◊v˜&∆B◊7F"ríÊ6∆ñ6≤Çê¢vRÊWf«VFRÇ&f˜"Ü6ˆÁ7Bˆ‚ˆb∑G'VR¬f«6R¬G'VU“íFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R÷fbr¬ ¢'∂FWFñ√¢∂á&Vc¢r6vñb◊7˜B÷FV÷Úr¬∆&V√¢	¯È‚tîb(¢ähæi ¬r¬ˆÁ◊“íí"í2*Ÿ∆6RFÜRvR7F'2óG6V∆`¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷fg2ríÊ∆≈˜FWáEˆ6ˆÁFVÁG2Çí¬≤	¯È‚tîb(¢8N8˛8(≤r¬	¯È‚tîb(¢ähæi ¬u“ê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R÷fbr¬∂FWFñ√¢∂á&Vc¢r6vñb◊7˜B÷FV÷Úr¬∆&V√¢rr¬ˆ„¢f«6W◊“íí"ê¢6“ÊÜˆ∆BÉsê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“r¬vV‚rê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷Üˆ÷Rr¬v&ñ÷∆&V¬rí¬tÜˆ÷Rrê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'Fˆˆ¬%“‚7V÷÷'ír¬wFóF∆Rrí¬u&∆∆V¬6óFñW2rê¢6“ÊÜˆ∆BÉsê¢6V∆bÊ76W'E&VvWÇávRÊ∆ˆ6F˜"ÇrÁVí÷Fˆ˜"◊6ó¶RríÊñÊÊW%˜FWáBÇí¬"uÔ	˘:b∆B≤¥"Brê¢vRÊ∆ˆ6F˜"ÇrÁVí÷Fˆ˜"÷fˆ˜B∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯»¢f∆˜rrí2	˘™¢FÚFÜRÊWáBvP¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆf∆˜rÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6“ÊÜˆ∆BÉcê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷Üˆ÷Rr¬v&ñ÷∆&V¬rí¬tÜˆ÷Rrí2	¯…fˆ∆∆˜vV@¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&ff˜&óFW2%“‚7V÷÷'írê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷fg2ríÊ∆≈ˆñÊÊW%˜FWáG2Çí¬≤	¯È‚tîb(¢8N8˛8(≤u“í2*Ÿfˆ∆∆˜vV@¢∂WB“vRÊWf«VFRÇt•4Ù‚Á'6RÜ∆ˆ6≈7F˜&vRÊvWDóFV“Ç'Ví÷6á&ˆ÷SßFˆˆ«2÷6á&ˆ÷R"íírê¢6V∆bÊ76W'DWV¬Ü∂WB¬≤vfbs¢∑≤vá&Vbs¢rˆvñbÊáF÷¬7Fˆˆ«2÷6á&ˆ÷R◊'B”2r¬v∆&V¬s¢	¯È‚tîb(¢8N8˛8(≤w’“¬v∆Êrs¢vV‚w“ê¢6“ÊÜˆ∆BÉÉê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B÷fg2ríÊ6∆ñ6≤Çí2*Ÿ∆VG2FÚFÜR6V7Fñˆ‡¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆvñbÊáF÷¬7Fˆˆ«2÷6á&ˆ÷R◊'B”2rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'D∆W72ávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr7Fˆˆ«2÷6á&ˆ÷R◊'B”2ríÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜"í¬#Cê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“‚7V÷÷'írê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF◊67&ˆ∆√“&&˜GFˆ“%“rí2(∫Ú*»~˚à¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚67&ˆ∆≈í≤ñÊÊW$ÜVñváB„“Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆ƒÜVñváB“rê¢6“ÊÜˆ∆BÉsê¢vRÊWf«VFRÇ"""Çí”‚ÊWr&ˆ÷ó6RÜFˆÊR”‚≤6ˆÁ7Bb“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvñg&÷Rrì≤ÚÚ	˘kŒ˚àÚ&WfñWrFÜRvR6Ü˜w0¢bÁ6WDGG&ñ'WFRÇw6ÊF&˜Çr¬v∆∆˜r◊6÷R÷˜&ñvñ‚rì≤bÁ7Gñ∆RÊ775FWáB“vFó7∆ì¶&∆ˆ6≥∑vñGFÉ£S∂ÜVñváC£cÉ∂&˜&FW#£s∞¢bÁ7&6Fˆ2“s∆É"ñC“&g&÷R÷ˆÊR#ÓiÍ8ÓKà¬ˆÉ#„«7Gñ∆S“&ÜVñváC£#Ç#„¬˜„∆É2ñC“&g&÷R◊GvÚ#ÓiÍ8ÓK®√¬ˆÉ3„∆ÉCÓYﬁ8Æ8s¬ˆÉC‚s∞¢bÊˆÊ∆ˆB“FˆÊS≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çv÷ñ‚ríÊVÊBÜbì≤67&ˆ∆≈FÚÉ¬í“í"""ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“‚7V÷÷'írí2	˘y.˚àÚ&VG2vñ‚2óB˜VÁ0¢WáV7Bá&˜w2Ê∆ˆ6F˜"ÇvríÊ∆7BíÁFıˆÜfU˜FWáBÇ~iÍ8ÓK®¬rê¢FWáG2“∑BÁ&W∆6RÇu∆‚r¬rríf˜"Bñ‚&˜w2Ê∆ˆ6F˜"ÇvríÊ∆≈ˆñÊÊW%˜FWáG2Çï–¢6V∆bÊ76W'DWV¬áFWáG5≤”#•“¬≤~iÍ8ÓKàr¬~iÍ8ÓK®¬u“í2óG2ÜVFñÊw2vóFÇ‚ñB¬gFW"FÜRvRw2˜v‡¢6V∆bÊ76W'D∆W72áFWáG2ÊñÊFWÇÇ~8N8˛8(≤rí¬FWáG2ÊñÊFWÇÇ~iÍ8ÓKàríê¢6V∆bÊ76W'DWV¬á&˜w2Ê∆ˆ6F˜"Çv∆ír¬Ü5˜FWáC“~iÍ8ÓK®¬ríÊ∆ˆ6F˜"ÇrÁVí◊v˜&∆B◊7F"ríÊ6˜VÁBÇí¬í2ÊÚ)àc¢&WfñWr6ˆ÷W2ÊBvˆW0¢&˜w2Ê∆ˆ6F˜"Çvr¬Ü5˜FWáC“~iÍ8ÓK®¬ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊7˜G5“ríÊ˜V‚"íê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"""Çí”‚≤6ˆÁ7Bb“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çv÷ñ‚ñg&÷Rrí¬Ç“bÊ6ˆÁFVÁDFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvg&÷R◊GvÚrì∞¢6ˆÁ7BF˜“bÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜≤ÇÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜≤&WGW&‚F˜„“”bbF˜¬ñÊÊW$ÜVñváB“"""ê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç”“r6g&÷R◊GvÚr"íí2FÜRvRw2˜v‚FG&W727Fó0¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2ê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤v6ˆ◊ˆÊVÁB÷6á&ˆ÷Ru“ï≤v6ˆ◊ˆÊVÁB÷6á&ˆ÷Ru“Áw&óFUˆ'óFW2Üvñbê¢f˜"vñGFÇ¬ÜVñváBñ‚ÇÉ3#¬ScÇí¬É3ì¬ÉCBí¬É#É¬Éíì¢2FÜRvR∂VW2óG2vñGFÇ¬FÜRfˆ˜BóG2&˜p¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ÜVñváG“ê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ6∆ñVÁEvñGFÇrí¬¬vñGFÇê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRrííÁ˜6óFñˆ‚"í¿¢vfóÜVBrñbvñGFÇ„“ìcV«6Rw7FFñ2rê¢fˆ˜B“vRÊ∆ˆ6F˜"ÇrÁVí÷Fˆ˜"÷fˆ˜BríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'DWV¬ÇÜfˆ˜E≤wÇu“¬&˜VÊBÜfˆ˜E≤wvñGFÇu“í¬&˜VÊBÜfˆ˜E≤wíu“≤fˆ˜E≤vÜVñváBu“íí¬É¬vñGFÇ¬ÜVñváBíê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“‚7V÷÷'írê¢&˜Ç“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“ÁVí◊v˜&∆B◊ÊV¬ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'EG'VRÜ&˜Ö≤wÇu“„“ÊB&˜Ö≤wÇu“≤&˜Ö≤wvñGFÇu“√“vñGFÇÊB&˜Ö≤wíu“≤&˜Ö≤vÜVñváBu“√“ÜVñváB¬ávñGFÇ¬&˜Çíê¢ñbvñGFÇ„“ìc¢2)©û˚àÚñ‚FÜRÜVFW"˜VÁ2&W6ñFRFÜR6ñFR&"¿¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊Fˆˆ«2∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írí2(
b6Ú	˘y.˚àÚVÊFW"óB6‚7Fñ∆¬&R&W76V@¢ÊV¬“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊Fˆˆ«2∂FF÷÷VÁS“'6WGFñÊw2%“ÁVí◊v˜&∆B◊ÊV¬ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6ñFR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷RÁVí◊v˜&∆B◊6ñFRríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W74WV¬áÊV≈≤wÇu“≤ÊV≈≤wvñGFÇu“¬6ñFU≤wÇu“¬ávñGFÇ¬ÊV¬¬6ñFRíê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'7˜G2%“‚7V÷÷'írê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊7˜G5“ríÊ˜V‚"íê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¢FVbFW7Eˆˆ6Üˆñ6UˆñÂ˜6WGFñÊw5˜&V6ÜW5˜FÜU˜vUˆÊE˜FÜUˆ6ˆ∆˜'5ˆfˆ∆∆˜u˜Fı˜FÜUˆÊWáBá6V∆bì†¢""/	˙{‚6Üˆñ6R&˜rˆb)©û˚àÚÜvRw2Ê˜FFñˆ‚íFV∆«2FÜRvRFÜRf«VS≤	¯ÍÇñ6∂VBˆ‚ˆÊRvRó2FÜR6ˆ∆˜'2ˆbFÜRÊWáBˆÊR¬Ê@¢'FÜó2vRw2˜v‚"FÜW&Ró2óG2˜v‚∆ˆˆ≤vñ‚ávUFÜV÷Rw26ˆÁG&7C¢FF◊Ví◊FÜV÷R◊vRí‚"" ¢Ê˜FFñˆ‚“≤v∆&V¬s¢	˙{‚Ê˜FFñˆ‚r¬v∂Wís¢v÷ˆFRr¬v˜FñˆÁ2s¢∑≤v∆&V¬s¢t÷ˆFW&‚r¬wf«VRs¢v÷ˆFW&‚w“¬≤v∆&V¬s¢t•4Ù‚r¬wf«VRs¢vß6ˆ‚w’◊–¢∆ó7FV‚“Ç#«67&óCÊFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R÷7Fñˆ‚r∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊÜV&C÷RÊFWFñ¬Ê∂Wí≤s“r∂RÊFWFñ¬Áf«VS≤ ¢&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷UvS÷RÊFWFñ¬Áf«VS””“vß6ˆ‚sÚvvóFáV"÷∆ñ∂Rs¢v÷ˆFW&‚s≤ ¢&ñbÜFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷T6Ü˜6V„””◊VÊFVfñÊVBñFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷S÷Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷UvW“ì¬˜67&óC‚"ê¢FVbvRá7V2¬67&óC“rrì†¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√“s∆÷ñ‚6∆73“'Ví◊vR#„∆ÉÂ¬ˆÉ„¬ˆ÷ñ„‚r≤67&óB¬FóF∆S“ur¬773◊VíÊ'VÊF∆VEˆ772Çíê¢&WGW&‚VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬7V2í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rrê¢vóFÇ6W'fU˜vW2á≤wF˜ÊáF÷¬s¢vRá≤w6WGFñÊw2s¢∂Ê˜FFñˆÂ◊“¬∆ó7FV‚í¬wFˆˆ¬ÊáF÷¬s¢vRá∑“ó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vUÚ“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vUÚÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vUÚÊv˜FÚÜ˜&ñvñ‚≤r˜F˜ÊáF÷¬rê¢vUÚÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vUÚÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írê¢vUÚÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷6Üˆñ6S“&÷ˆFR%“r¬vß6ˆ‚rê¢6V∆bÊ76W'DWV¬ávUÚÊWf«VFRÇu∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊÜV&B¬Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷U“rí¬≤v÷ˆFS÷ß6ˆ‚r¬vvóFáV"÷∆ñ∂Ru“ê¢vUÚÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF◊Ví◊FÜV÷R◊7vóF6Ö“r¬vw&VV‚rí2	¯ÍÇFÜRfó6óF˜"w26ˆ∆˜'2vñ‡¢vUÚÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷6Üˆñ6S“&÷ˆFR%“r¬v÷ˆFW&‚rê¢6V∆bÊ76W'DWV¬ávUÚÊWf«VFRÇvFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷Rrí¬vw&VV‚rê¢vUÚÊv˜FÚÜ˜&ñvñ‚≤r˜Fˆˆ¬ÊáF÷¬rí2FÜRÊWáBvRˆbFÜR6óFP¢vUÚÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávUÚÊWf«VFRÇvFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷Rrí¬vw&VV‚rê¢vUÚÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írê¢6V∆bÊ76W'DWV¬ávUÚÊñÁWE˜f«VRÇrÁVí÷6á&ˆ÷R∂FF◊Ví◊FÜV÷R◊7vóF6Ö“rí¬vw&VV‚rê¢vUÚÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF◊Ví◊FÜV÷R◊7vóF6Ö“r¬rrí2	¯ÍÇóG2˜v‚vñ‚¬FÜW&RÊB&6∞¢vUÚÊv˜FÚÜ˜&ñvñ‚≤r˜F˜ÊáF÷¬rê¢vUÚÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávUÚÊWf«VFRÇvFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷Rrí¬v÷ˆFW&‚rê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¢FVbFW7E˜FÜUˆÜVFW%˜6fW5˜FÜó5˜vUˆ5ˆ÷&∂F˜vÂˆáF÷≈ˆÊEˆß6ˆÂˆÊE˜F∂W5˜FÜUˆß6ˆÂˆ&6≤á6V∆bì†¢""/	˘+‚ˆ‚ÁívS¢vÜBó26Ü˜v‚2÷&∂F˜v‚¬FÜRvR2ÖD‘¬¬&˜FÇÊBFÜR&Vvó7FW&VB7FFR2•4Ù„≤	˘8"F∂W2FÜB•4Ù‡¢&6≤ÊBÊÚ˜FÜW#≤vRw2˜v‚f˜&÷Bó2óG2˜v‚FÚÁ7vW"¬ÊBóG2&˜rÜV'2vÜBó26Ü˜v‚áFóF∆R¬÷&∂F˜v‚¬&∆ˆ6∑2í‡¢fñ∆W2&R÷FRñ‚FÜRvS≤Ê˜FÜñÊró2&WVW7FVB‚5t%Ùtîe6∂VW2ÜVFW"◊6fRÊvñb‚"" ¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vR#„∆ÉÓ[{æxöíf◊≤∆V”Â67&ˆ∆√¬ˆV”„¬ˆÉ„«‰«7G&ˆÊsÊ&ˆ∆C¬˜7G&ˆÊs‚v˜&B¬∆6ˆFSÊ#¬ˆ6ˆFS‚ÊBp¢s∆á&Vc“&Fˆ72˜ÇÊáF÷¬#Ê∆ñÊ≥¬ˆ‚„∆'#‰ÊWáB∆ñÊR¶∂WB¢„¬˜„«ÜñFFV„Á6V7&WC¬˜‚p¢s«V√„∆∆ìÊˆÊS«V√„∆∆ìÊñÊÊW#¬ˆ∆ì„¬˜V√„¬ˆ∆ì„∆∆ì„∆ñÁWBGóS“&6ÜV6∂&˜Ç"6ÜV6∂VC‚FˆÊS¬ˆ∆ì„¬˜V√„∆ˆ√„∆∆ìÊfó'7C¬ˆ∆ì„∆∆ìÁ6V6ˆÊC¬ˆ∆ì„¬ˆˆ√‚p¢s«F&∆S„«FÜVC„«G#„«FÉÓYﬁXò”¬˜FÉ„«FÉÓX
C¬˜FÉ„¬˜G#„¬˜FÜVC„«F&ˆGì„«G#„«FCÊ∆#¬˜FC„«FC„¬˜FC„¬˜G#„«G#„«FCÊ3¬˜FC„¬˜G#„¬˜F&ˆGì„¬˜F&∆S‚p¢s«&S„∆6ˆFR6∆73“&∆ÊwVvR◊óFÜˆ‚#ÊFVbbÇì•∆‚&WGW&‚&#¬ˆ6ˆFS„¬˜&S„∆&∆ˆ6∑V˜FS„«ÁV˜FVC¬˜„¬ˆ&∆ˆ6∑V˜FS‚p¢s∆÷FÉ„∆÷g&3„∆÷ìÊ¬ˆ÷ì„∆÷ìÊ#¬ˆ÷ì„¬ˆ÷g&3„¬ˆ÷FÉ„«„∆ñ÷r7&3“'ñ2ÁÊr"«C“.{[R#‚∆6Áf2&ñ÷∆&V√“.Yª2#„¬ˆ6Áf3„¬˜‚p¢s∆FWFñ«2˜V„„«7V÷÷'ì‰÷˜&S¬˜7V÷÷'ì„«ÊñÁ6ñFS¬˜„¬ˆFWFñ«3„«FWáF&VÁGóVBf«C∂ÜW&RfwC≥¬˜FWáF&V‚p¢s«ñC“&ñÚ#„∆∆&V¬ñC“'w&#‰•VÊóB∆ñÁWBñC“&ßVÊóB"GóS“&fñ∆R"66WC“"ÁÜ÷¬«FWáB˜Ü÷¬"◊V«Fó∆RFF÷6á&ˆ÷R÷ñÛ“/	˙{‚•VÊóB#„¬ˆ∆&V√‚p¢s∆∆&V¬ñC“&f˜""f˜#“&ˆÊR#‰ˆÊS¬ˆ∆&V√„∆ñÁWBñC“&ˆÊR"GóS“&fñ∆R"66WC“"ÁGáB"FF÷6á&ˆ÷R÷ñÛ“/	˘82EÖB#‚p¢s∆'WGFˆ‚ñC“&77b"GóS“&'WGFˆ‚"Fó6&∆VBFF÷6á&ˆ÷R÷ñÛ“/	˙z‚55b#‰55c¬ˆ'WGFˆ„„¬˜‚p¢s«67&óCÊFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Ç'Ví÷6á&ˆ÷R÷7Fñˆ‚"∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ6∂VC÷RÊFWFñ¬Ê∂Wì∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊÜV&C‘•4Ù‚Á7G&ñÊvñgíÜRÊFWFñ¬ó“ì≤p¢vFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&ßVÊóB"íÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"∆7ñÊ2S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊfñ∆W3‘•4Ù‚Á7G&ñÊvñgíÜvóB&ˆ÷ó6RÊ∆¬Ö≤‚‚ÊRÁF&vWBÊfñ∆W5“Ê÷Ü7ñÊ2c”Â∂bÊÊ÷R∆vóBbÁFWáBÇï“ííì≤p¢vFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&77b"íÊFó6&∆VC÷f«6W“ì∂Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&77b"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ&W76VC“&77b'“ì¬˜67&óC„¬ˆ÷ñ„‚rê¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“uÚ'6fR#Úr¬773◊VíÊ'VÊF∆VEˆ772Çíê¢∂Wó2¬66˜R¬f˜&Vñv‚“≤w7v"◊FÜV÷Rr¬wVí◊v˜&∆Cßfñ∆∆vRu“¬w6fR◊FW7Br¬v˜FÜW"◊&ˆ¶V7C¶G&gBp¢7V2“≤w7V∆¬s¢≤w66˜Rs¢66˜R¬v∂Wó2s¢∂Wó7“¬w6fRs¢∑≤v∆&V¬s¢	¯Î¬‘îDír¬v∂Wís¢v÷ñFíw’◊–¢÷VÁR“rÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“‚7V÷÷'íp¢7F˜&VB“"Çí”‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñˆ&¶V7BÊ∂Wó2Ü∆ˆ6≈7F˜&vRíÊ÷Ü≤”‚∂≤¬∆ˆ6≈7F˜&vRÊvWDóFV“Ü≤ï“íí ¢vóFÇ6W'fU˜vW2á≤wF˜ÊáF÷¬s¢VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬7V2í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rró“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2¬6∂VB“µ“¬µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊˆ‚Çw&WVW7Br¬∆÷&F&WVW7C¢6∂VBÊVÊBá&WVW7BÁW&¬íê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜F˜ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÁvóEˆf˜%ˆ∆ˆE˜7FFRÇvÊWGv˜&∂ñF∆Rrê¢6∂VBÊ6∆V"Çí2g&ˆ“ÜW&Rˆ„¢ˆÊ«ívÜB	˘+‚óG6V∆b6∑2f˜ ¢vRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÁ6WDóFV“Çw7v"◊FÜV÷Rr¬vw&VV‚rì∂∆ˆ6≈7F˜&vRÁ6WDóFV“ÇwVí◊v˜&∆Cßfñ∆∆vRr¬•4Ù‚Á7G&ñÊvñgíá∂vˆ∆C¢cW“íí"ê¢vRÊWf«VFRÇ&∂Wí”‚∆ˆ6≈7F˜&vRÁ6WDóFV“Ü∂Wí¬vf˜&Vñv‚G&gBrí"¬f˜&Vñv‚ê¢∂WB“≤w7v"◊FÜV÷Rs¢vw&VV‚r¬wVí◊v˜&∆Cßfñ∆∆vRs¢w≤&vˆ∆B#£cW“w–¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“∂FF◊6fU“ríÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”‚ÊFF6WBÁ6fRí"í¬≤v÷&∂F˜v‚r¬váF÷¬r¬vß6ˆ‚u“ê†¢FVb6fRÜ∂ñÊBì†¢vRÊ6∆ñ6≤Ü÷VÁRê¢vóFÇvRÊWáV7EˆF˜vÊ∆ˆBÇí2F˜vÊ∆ˆC†¢vRÊ6∆ñ6≤ÜbrÁVí÷6á&ˆ÷R∂FF◊6fS“'∂∂ñÊG“%“rê¢&WGW&‚F˜vÊ∆ˆBÁf«VRÁ7VvvW7FVEˆfñ∆VÊ÷R¬FÇÜF˜vÊ∆ˆBÁf«VRÁFÇÇííÁ&VE˜FWáBÜVÊ6ˆFñÊs“wWFb”Çrê†¢Ê÷R¬÷&∂F˜v‚“6fRÇv÷&∂F˜v‚rê¢6V∆bÊ76W'DWV¬ÜÊ÷R¬u6fRÊ÷Brí2fñ∆RÊ÷RÁí7ó7FV“F∂W0¢ÜVB¬6Ü˜v‚¬7V∆¬“&RÊgV∆∆÷F6Çá"r2Ú'6fR%√ı∆Â∆„‚Ö≈2≤í+r≈2µ∆Â∆‚Ç‚¢ï∆Â∆‚““’∆Â∆Ô	˘9¬[ÍûkKæ8ÓYÆihu∆Â∆Ê∆‚Ç‚¢ï∆Ê∆‚r¬÷&∂F˜v‚¬&RÂ2íÊw&˜W2Çê¢6V∆bÊ76W'DWV¬ÜÜVB¬˜&ñvñ‚≤r˜F˜ÊáF÷¬rê¢6V∆bÊ76W'DWV¬á6Ü˜v‚¬u∆Â∆‚rÊ¶ˆñ‚ÇÄ¢r2[{æxöíb•67&ˆ∆¬¢r¿¢t¢¶&ˆ∆B¢¢v˜&B¬∏∂&ÊB∂∆ñÊµ“Çr≤˜&ñvñ‚≤rˆFˆ72˜ÇÊáF÷¬í‚∆‰ÊWáB∆ñÊR≈¬¶∂WE≈¬¢‚r¿¢r“ˆÊU∆‚“ñÊÊW%∆‚“∑Ö“FˆÊRr¿¢s‚fó'7E∆„"‚6V6ˆÊBr¿¢w¬YﬁXò“¬X
B≈∆Á¬“““¬“““≈∆Á¬≈«∆"¬≈∆Á¬2¬¬r¿¢vóFÜˆÂ∆ÊFVbbÇì•∆‚&WGW&‚&%∆Êr¿¢s‚V˜FVBr¿¢v&r¿¢ræ{[U“Çr≤˜&ñvñ‚≤r˜ñ2ÁÊríæYª5“r¿¢r¢§÷˜&R¢¢r¿¢vñÁ6ñFRr¿¢wGóVB∆ÜW&S‚rííê¢6V∆bÊ76W'DÊ˜Dñ‚Çw6V7&WBr¬÷&∂F˜v‚ê¢6V∆bÊ76W'DWV¬áVíÁ6fU˜7FFRá7V∆¬¬cBí¬≤	˘9¬s¢∂WB¬w66˜Rs¢66˜W“í2óFÜˆ‚&VG2FÜR7V∆¬ñ‚FÜRfñ∆P¢Ê÷R¬FWáB“6fRÇvß6ˆ‚rê¢6fVB“ß6ˆ‚Ê∆ˆG2áFWáBê¢6V∆bÊ76W'DWV¬ÇÜÊ÷R¬6fVE≤w66ÜV÷u“¬6fVE≤wFóF∆Ru“¬6fVE≤wW&¬u“¬6fVE≤v÷&∂F˜v‚u“í¬Çu6fRÊß6ˆ‚r¬w7v"◊vR◊6fRÛr¬uÚ'6fR#Úr¬˜&ñvñ‚≤r˜F˜ÊáF÷¬r¬6Ü˜v‚íê¢6V∆bÊ76W'DWV¬Çá6fVE≤w7FFRu“¬VíÁ6fU˜7FFRá6fVE≤w7V∆¬u“¬cBíí¬á≤w66˜Rs¢66˜R¬	˘9¬s¢∂WG“¬≤	˘9¬s¢∂WB¬w66˜Rs¢66˜W“íê¢Ê÷R¬áF÷¬“6fRÇváF÷¬rê¢6V∆bÊ76W'EG'VRÜÊ÷R”“u6fRÊáF÷¬rÊBáF÷¬Á7F'G7vóFÇÇs¬Fˆ7GóRáF÷√Â∆„∆áF÷¬ríÊBbs∆ÜVC„∆&6Rá&Vc“'∂˜&ñvñÁ“˜F˜ÊáF÷¬#‚rñ‚áF÷¬ê¢6V∆bÊ76W'EG'VRÇs∆ÉÓ[{æxöíf◊≤∆V”Â67&ˆ∆√¬ˆV”„¬ˆÉ‚rñ‚áF÷¬ÊBvFF÷÷VÁS“'6fR"˜V‚rÊ˜Bñ‚áF÷¬ê¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢vRÊ6∆ñ6≤Ü÷VÁRê¢6“ÊÜˆ∆BÉCê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“∂FF÷6á&ˆ÷R÷7Fñˆ„“&÷ñFí%“rí2FÜRvRw2˜v‚f˜&÷C¢FÜRvRÁ7vW'0¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ6∂VB””“v÷ñFír"ê¢6“ÊÜˆ∆BÉCê¢ÜV&B“ß6ˆ‚Ê∆ˆG2ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊÜV&B"íí2	˙{ÊBóBÜV'2vÜBó26Ü˜v‡¢6V∆bÊ76W'DWV¬á6˜'FVBÜÜV&Bí¬≤v&∆ˆ6∑2r¬v∂Wír¬v÷&∂F˜v‚r¬w6fVBr¬wFóF∆Ru“ê¢Fˆ∆B“÷&∂F˜vÂ∂∆V‚Çr2Ú'6fR#ı∆Â∆‚rì¢”“Á&W∆6Rá&RÁ6V&6Çá"r+rÖ≈2≤ír¬÷&∂F˜v‚ï≥“¬ÜV&E≤w6fVBu“¬ê¢6V∆bÊ76W'DWV¬ÇÜÜV&E≤wFóF∆Ru“¬ÜV&E≤v÷&∂F˜v‚u“í¬ÇuÚ'6fR#Úr¬Fˆ∆Bíí2FÜR÷&∂F˜v‚fñ∆R¬vóFÜ˜WBóG2FóF∆R∆ñÊP¢6V∆bÊ76W'DWV¬ÜÜV&E≤v&∆ˆ6∑2u“¬VíÊ÷&∂F˜vÂˆ&∆ˆ6∑2áFˆ∆Bíí2&VB2óFÜˆ‚&VG2ó@¢6V∆bÊ76W'DWV¬Ö∂%≤v∂ñÊBu“f˜""ñ‚ÜV&E≤v&∆ˆ6∑2u’’≥£E“¬≤wV˜FRr¬vÜVFñÊrr¬wFWáBr¬vóFV“u“ê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2ê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤vÜVFW"◊6fRu“ï≤vÜVFW"◊6fRu“Áw&óFUˆ'óFW2Üvñbê¢6V∆bÊ76W'DWV¬Ö∑W&¬f˜"W&¬ñ‚6∂VBñbÊ˜BW&¬Á7F'G7vóFÇÇv&∆ˆ#¢rï“¬µ“í2fñ∆W2÷FRñ‚FÜRvS¢Ê˜FÜñÊr6∂VBˆbFÜRÊWGv˜&∞†¢2	˘8"	˘+‚FÜRvRw2˜v‚víñ‚ÊB˜WB÷˜fVBñÁFÚFÜRÜVFW#¢óG26ˆÁG&ˆ«2&R˜WBˆb6ñváB¬ÊBFÜR&˜w2v˜&≤FÜV–¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷˜VÂ“ñÁWE∑GóS÷fñ∆U“rï“Ê÷Üí”‚∂íÊ6∆˜6W7BÇv∆&V¬ríÁFWáD6ˆÁFVÁB¬íÊ66WB¬íÊ◊V«Fó∆U“í"í¿¢µ≤	˙{‚•4Ù‚r¬rÊß6ˆ‚¬ÁFˆˆ‚∆∆ñ6Fñˆ‚ˆß6ˆ‚r¬f«6U“¬≤	˙{‚•VÊóBr¬rÁÜ÷¬«FWáB˜Ü÷¬r¬G'VU“¬≤	˘82EÖBr¬rÁGáBr¬f«6U’“ê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷˜VÂ“ríÊÜñFFV‚"íê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ%≤ww&r¬vf˜"r¬vˆÊRr¬v77bu“Ê÷ÜñB”‚vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜñBííÊFó7∆íí"í¬≤vÊˆÊRu“¢Bê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊6fU“ñÁWE∑GóS÷fñ∆U“ríÊ∆VÊwFÇ"í¬ê¢&˜w2“%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊6fU“∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚rï“Ê÷Ü”‚ÁFWáD6ˆÁFVÁBí ¢vRÊ6∆ñ6≤Ü÷VÁRê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊6fU“ríÊ˜V‚"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2í¬µ“í2	˙z‚Ê˜B&VGì¢ÊÚ&˜rñW@¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“‚7V÷÷'írê¢vóFÇvRÊWáV7Eˆfñ∆Uˆ6Üˆ˜6W"Çí26Üˆ˜6W#†¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“∆&V√¶Ü2◊FWáBÇ/	˙{‚•VÊóB"írê¢6V∆bÊ76W'EG'VRÜ6Üˆ˜6W"Áf«VRÊó5ˆ◊V«Fó∆RÇíê¢6Üˆ˜6W"Áf«VRÁ6WEˆfñ∆W2Ö∑≤vÊ÷Rs¢vÁÜ÷¬r¬v÷ñ÷UGóRs¢wFWáB˜Ü÷¬r¬v'VffW"s¢"s«FW7G7VóFRÊ÷S“&"Û‚w“¬≤vÊ÷Rs¢v"ÁÜ÷¬r¬v÷ñ÷UGóRs¢wFWáB˜Ü÷¬r¬v'VffW"s¢s«FW7G7VóFRÊ÷S“.[{æxöí"Û‚rÊVÊ6ˆFRÇó’“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊfñ∆W2"í2FÜRvRw2˜v‚ñÁWBÜV&BóG26ÜÊvP¢6V∆bÊ76W'DWV¬Üß6ˆ‚Ê∆ˆG2ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊfñ∆W2"íí¬µ≤vÁÜ÷¬r¬s«FW7G7VóFRÊ÷S“&"Û‚u“¬≤v"ÁÜ÷¬r¬s«FW7G7VóFRÊ÷S“.[{æxöí"Û‚u’“ê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷˜VÂ“ríÊ˜V‚"íê¢vRÊ6∆ñ6≤Ü÷VÁRí2	˘+‚2FÜRvRó2Ê˜s¢óG26fR&V6÷R˜76ñ&∆P¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚á&˜w2≤"Ê∆VÊwFÇ””“"í2áFÜR÷VÁR∆ˆˆ∑2vñ‚vÜV‚óB˜VÁ2ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2í¬≤	˙z‚55bu“ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ%∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ&W76VB¬Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊6fU“ríÊ˜VÂ“"í¬≤v77br¬f«6U“ê¢2	˘8≤6˜ñW2vÚFÚ	˘+‚FˆÚ¬&V∆˜rFÜRfñ∆W3¢FV6∆&VBFWáB6˜W&6RÊVVG2ÊÚ'WGFˆ‚˜"∆ó7FVÊW"ñ‚FÜR6ˆÁ7V÷W"ÜóB6˜ñW2FÜP¢27W'&VÁBf«VR¬Ê˜BFÜRñÊóFñ¬DÙ“FWáB¬ÊB7Fó2ñ‚∆6Rì≤∆ñÊ≤∆VfW2f˜"	˘Ir≤	˘8≤ÜóG2FG&W72ì≤'WGFˆ‚∆VfW2Ê@¢2óG2&˜r&W76W2óC≤Gvñ‚∆VfW2‚	˘YÇ∂VW2vÜBv26˜ñVBá7v"÷6˜ñVBí¬ÊWvW7Bfó'7B¬Fá&˜VvÇ&V∆ˆC≤	˙{íf˜&vWG2óB‡¢vRÊ6ˆÁFWáBÊw&ÁE˜W&÷ó76ñˆÁ2Ö≤v6∆ó&ˆ&B◊&VBr¬v6∆ó&ˆ&B◊w&óFRu“¬˜&ñvñ„÷˜&ñvñ‚ê¢vRÊWf«VFRÇ"""Çí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çv÷ñ‚ríÊñÁ6W'DF¶6VÁDÖD‘¬Çv&Vf˜&VVÊBr¿¢s«FWáF&VñC“&6˜í◊6˜W&6R"FF÷6á&ˆ÷R÷6˜ì“$÷&∂F˜v‚#ÊñÊóFñ√¬˜FWáF&V‚p¢≤s«&RFF÷6á&ˆ÷R÷6˜ì“$•4Ù‚#Á≤gV˜C∂gV˜C≥£”¬˜&S‚p¢≤s«FWáF&VÜñFFV‚FF÷6á&ˆ÷R÷6˜ì“$ÜñFFV‚#Á6V7&WC¬˜FWáF&V‚p¢≤s«FWáF&VFó6&∆VBFF÷6á&ˆ÷R÷6˜ì“$Fó6&∆VB#ÊFó6&∆VC¬˜FWáF&V‚p¢≤s∆ñÁWBGóS“'77v˜&B"FF÷6á&ˆ÷R÷6˜ì“%77v˜&B"f«VS“'6V7&WB#‚p¢≤s∆ñC“&6˜í÷∆ñÊ≤"á&Vc“&áGG3¢ÚˆWÜ◊∆RÊ6ˆ“ˆˆ#”"FF÷6á&ˆ÷R÷6˜ì“$WÜ◊∆R#‰˜V‚WÜ◊∆S¬ˆ‚p¢≤s∆'WGFˆ‚ñC“&6˜í÷'WGFˆ‚"GóS“&'WGFˆ‚"FF÷6á&ˆ÷R÷6˜ì“%ˆñÁB#‰6˜íFÜRˆñÁC¬ˆ'WGFˆ„‚p¢≤s∆'WGFˆ‚ñC“'Gvñ‚"GóS“&'WGFˆ‚"FF÷6á&ˆ÷R◊Gvñ„‰6˜íFÜRWÜ◊∆RFG&W73¬ˆ'WGFˆ„‚p¢≤s∆ñC“'6Ü&R÷∆ñÊ≤"á&Vc“&áGG3¢ÚˆWÜ◊∆RÊ6ˆ“Ûˆ∆C”"FF÷6á&ˆ÷R÷6˜ì“$÷ˆñÁB"FF÷6á&ˆ÷R◊6Ü&S‰˜V‚FÜR÷ˆñÁC¬ˆ‚rì∞¢Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv6˜í÷'WGFˆ‚ríÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬7ñÊ2Çí”‚≤vóBÊfñvF˜"Ê6∆ó&ˆ&BÁw&óFUFWáBÇwˆñÁB÷∆ñÊ≤rì∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇw7v"÷6˜ñVBr¬∂FWFñ√¢∑FWáC¢wˆñÁB÷∆ñÊ≤w◊“íí“ì≤“"""ê¢6Ü&Uˆ÷VÁR“rÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“r2(∫Ú6˜í÷&∂VBFF÷6á&ˆ÷R◊6Ü&Ró2∆ó7FVBFÜW&R¬&˜fRFÜRFG&W72ÊBFÜRV˜FP¢vRÊ6∆ñ6≤á6Ü&Uˆ÷VÁR≤r‚7V÷÷'írê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷÷˜&U“ríÊ˜V‚"ê¢WáV7BávRÊ∆ˆ6F˜"á6Ü&Uˆ÷VÁR≤r∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“‚∆í‚'WGFˆ„¶Ê˜BÖ∂6∆75“írííÁFıˆÜfU˜FWáBÖ≤	˘Ir÷ˆñÁBu“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"á6Ü&Uˆ÷VÁR≤rÁVí◊v˜&∆B◊&˜w2ríÊfó'7BÊ∆ˆ6F˜"Çv'WGFˆ‚ríÊfó'7BÊñÊÊW%˜FWáBÇí¬	˘Ir÷ˆñÁBrê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇw6Ü&R÷∆ñÊ≤rííÊFó7∆í"í¬vÊˆÊRrê¢6∆óˆ÷VÁR“rÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&6∆ó%“p¢6˜ñW2“6∆óˆ÷VÁR≤r∂FF÷6á&ˆ÷R÷ñÚ◊&˜u”¶Ü2Ö∂FF÷6á&ˆ÷R÷6˜í◊&˜u“í‚∆í‚'WGFˆ„¶Ê˜BÖ∂6∆75“íp¢vRÊ6∆ñ6≤Ü6∆óˆ÷VÁR≤r‚7V÷÷'írí2	˘8≤&W6ñFR	˘+„≤˜VÊñÊróB&VG2FÜRvR2óBó2Ê˜p¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS÷6∆ó“ríÊ˜V‚"ê¢WáV7BávRÊ∆ˆ6F˜"Ü6˜ñW2ííÁFıˆÜfU˜FWáBÖ≤	˘8≤÷&∂F˜v‚r¬	˘8≤•4Ù‚r¬	˘IrWÜ◊∆Rr¬	˘8≤ˆñÁBu“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Ü6∆óˆ÷VÁR≤r∂FF◊6Ü&R◊V˜FU“ríÊ6˜VÁBÇí¬í2	˘:Bó2ñÁ6ñFR(∫¢6V∆bÊ76W'EG'VRávRÊ∆ˆ6F˜"Çr66˜í◊6˜W&6RríÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ%≤v6˜í÷∆ñÊ≤r¬v6˜í÷'WGFˆ‚r¬wGvñ‚u“Ê÷ÜñB”‚vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜñBííÊFó7∆íí"í¬≤vÊˆÊRu“¢2ê¢6ñB“&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6∆ó◊6ñE“ríÁFWáD6ˆÁFVÁB ¢ÜV∆B“b%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çw∂6∆óˆ÷VÁW“∂FF÷6∆ó÷ÜV∆E“'WGFˆ‚rï“Ê÷Ü”‚ÁFóF∆Rí ¢FWáB“.[{æxöí«&sÂ∆‚¢¶VFóFVB¢¢ ¢vRÊWf«VFRÇ"áFWáBí”‚≤Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv6˜í◊6˜W&6RríÁf«VR“FWáB“"¬FWáBê¢6˜ï˜&˜w2“vRÊ∆ˆ6F˜"Ü6˜ñW2ê¢6˜ï˜&˜w2ÊÁFÇÉíÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚á6ñB≤"””“	˘8≤)»Rr"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvÊfñvF˜"Ê6∆ó&ˆ&BÁ&VEFWáBÇírí¬FWáBê¢6˜ï˜&˜w2ÊÁFÇÉíÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜÜV∆B≤"Ê∆VÊwFÇ””“""ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvÊfñvF˜"Ê6∆ó&ˆ&BÁ&VEFWáBÇírí¬w≤&#£“rê¢vRÊ6∆ñ6≤Ü6∆óˆ÷VÁR≤r∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚ÁVí÷6á&ˆ÷R÷6∆ó÷6˜írí2	˘8≤&W6ñFR	˘Is¢FÜR∆ñÊ≤w2FG&W70¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜÜV∆B≤"Ê∆VÊwFÇ””“2"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvÊfñvF˜"Ê6∆ó&ˆ&BÁ&VEFWáBÇírí¬váGG3¢ÚˆWÜ◊∆RÊ6ˆ“ˆˆ#”rê¢6˜ï˜&˜w2ÊÁFÇÉ2íÊ6∆ñ6≤Çí2FÜRvRw2˜v‚'WGFˆ‚6˜ñW0¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜÜV∆B≤"Ê∆VÊwFÇ””“B"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜÜV∆Bí¬≤wˆñÁB÷∆ñÊ≤r¬váGG3¢ÚˆWÜ◊∆RÊ6ˆ“ˆˆ#”r¬w≤&#£“r¬FWáE“ê¢vRÊ∆ˆ6F˜"Ü6∆óˆ÷VÁR≤r∂FF÷6∆ó÷ÜV∆E“'WGFˆ‚ríÊÁFÇÉ2íÊ6∆ñ6≤Çí2	˘YÇ6˜ñVBvñ„¢&6≤ˆ‚F˜¬Ê˜BGvñ6P¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜÜV∆B≤%≥“””“"≤ß6ˆ‚ÊGV◊2áFWáBíê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜÜV∆Bí¬∑FWáB¬wˆñÁB÷∆ñÊ≤r¬váGG3¢ÚˆWÜ◊∆RÊ6ˆ“ˆˆ#”r¬w≤&#£“u“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvÊfñvF˜"Ê6∆ó&ˆ&BÁ&VEFWáBÇírí¬FWáBê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÁFÜÊ÷R"í¬r˜F˜ÊáF÷¬rí2Ê˜FÜñÊr˜VÊVB˜"∆Vg@¢∂WEˆÊ˜r“∑FWáB¬wˆñÁB÷∆ñÊ≤r¬váGG3¢ÚˆWÜ◊∆RÊ6ˆ“ˆˆ#”r¬w≤&#£“u–¢6V∆bÊ76W'DWV¬Üß6ˆ‚Ê∆ˆG2ávRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÊvWDóFV“Çw7v"÷6∆órí"íí¬∂WEˆÊ˜rí2	˘YÇ∂WBñ‚FÜó2'&˜w6W ¢vóFÇvRÊ6ˆÁFWáBÊWáV7E˜vRÇí2˜VÊVC¢2Ê˜FÜW"∆ˆBˆbFÜRvRáFÜR6÷R'&˜w6W"ê¢vRÊWf«VFRÇ'vñÊF˜rÊ˜V‚Ü∆ˆ6Fñˆ‚Êá&Vbí"ê¢vñ‚“˜VÊVBÁf«VP¢vñ‚ÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜÜV∆B≤"Ê∆VÊwFÇ””“B"ê¢6V∆bÊ76W'DWV¬Üvñ‚ÊWf«VFRÜÜV∆Bí¬∂WEˆÊ˜rí2vÜBv26˜ñVBó2FÜW&RgFW"∆ˆ@¢vñ‚Ê6∆˜6RÇê¢vRÊ6∆ñ6≤Ü6∆óˆ÷VÁR≤r∂FF÷6∆ó÷6∆V%“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜÜV∆Bí¬µ“ê¢6V∆bÊ76W'Dó4ÊˆÊRávRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÊvWDóFV“Çw7v"÷6∆órí"íí2	˙{í∆WG2óBv¢6V∆bÊ76W'EG'VRávRÊWf«VFRÜb&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çw∂6∆óˆ÷VÁW“∂FF÷6∆ó÷6∆V%“ríÊÜñFFV‚"íê¢vRÊWf«VFRÇ"""Çí”‚≤ˆ&¶V7BÊFVfñÊU&˜W'GíÜÊfñvF˜"¬v6∆ó&ˆ&Br¬∂6ˆÊfñwW&&∆S¢G'VR¿¢f«VS¢∑w&óFUFWáC¢7ñÊ2Çí”‚≤Fá&˜rW'&˜"ÇvFVÊñVBrí◊◊“ì≤Fˆ7V÷VÁBÊWÜV46ˆ÷÷ÊB“Çí”‚f«6S≤“"""ê¢6˜ï˜&˜w2ÊÁFÇÉíÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚á6ñB≤"””“	˘8≤)™˚àÚr"ê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇr66˜í◊6˜W&6Rrí¬FWáBê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜÜV∆Bí¬µ“í2&VgW6VC¢Ê˜FÜñÊr∂W@¢2)»˛˚àÚ	˘YÇvÜBó2GóVBñÁFÚFÜRvRw2fñV∆G2¬ˆÊ6RóB6ÜÊvW3¢&&RWFˆ6ˆ◊∆WFS“&ˆfb"Ü6V&6Ç&˜Çíó2∂WC∞¢2ˆÊR◊Fñ÷R6ˆFR¬6&B¬ÊWr77v˜&BÜÁíFˆ∂V‚¬Áí66RíÊBFF÷6á&ˆ÷R◊&ófFRfñV∆B&RÊ˜@¢vRÊWf«VFRÇ"""Çí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çv÷ñ‚ríÊñÁ6W'DF¶6VÁDÖD‘¬Çv&Vf˜&VVÊBr¿¢s∆ñÁWBñC“'GóVB÷ˆfb"GóS“'6V&6Ç"WFˆ6ˆ◊∆WFS“&ˆfb#„∆ñÁWBñC“'GóVB◊∆ñ‚#‚p¢≤s∆ñÁWBñC“'GóVB÷˜G"WFˆ6ˆ◊∆WFS“&ˆÊR◊Fñ÷R÷6ˆFR#„∆ñÁWBñC“'GóVB÷6&B"WFˆ6ˆ◊∆WFS“'6V7Fñˆ‚◊í62÷ÁV÷&W"#‚p¢≤s∆ñÁWBñC“'GóVB÷ÊWr"GóS“'FWáB"WFˆ6ˆ◊∆WFS“$‰Ur’55tı$B#„∆FóbFF÷6á&ˆ÷R◊&ófFS„∆ñÁWBñC“'GóVB◊&ófFR"WFˆ6ˆ◊∆WFS“&ˆfb#„¬ˆFóc‚rí“"""ê¢f˜"fñV∆B¬f«VRñ‚ÇÇwGóVB÷˜Gr¬s#3CSbrí¬ÇwGóVB÷6&Br¬sC#C"rí¬ÇwGóVB÷ÊWrr¬wrrí¬ÇwGóVB◊&ófFRr¬v÷ñÊRrí¬ÇwGóVB◊∆ñ‚r¬w∆ñ‚rí¬ÇwGóVB÷ˆfbr¬~jIŒ{J.ä©‚ríì†¢vRÊfñ∆¬Çr2r≤fñV∆B¬f«VRê¢vRÊFó7F6ÖˆWfVÁBÇr2r≤fñV∆B¬v6ÜÊvRrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÜÜV∆B≤"Ê∆VÊwFÇ””“""ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜÜV∆Bí¬≤~jIŒ{J.ä©‚r¬w∆ñ‚u“ê¢vRÊWf«VFRÜb&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çw∂6∆óˆ÷VÁW“∂FF÷6∆ó÷6∆V%“ríÊ6∆ñ6≤Çí"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜÜV∆Bí¬µ“ê¢6V∆bÊ76W'DWV¬Ö∑W&¬f˜"W&¬ñ‚6∂VBñbÊ˜BW&¬Á7F'G7vóFÇÇv&∆ˆ#¢rï“¬µ“ê¢vRÊ6∆ñ6≤Ü÷VÁRê¢F∂R“∆÷&FFF¢vRÁ6WEˆñÁWEˆfñ∆W2ÇrÁVí÷6á&ˆ÷R∂FF◊6fR÷∆ˆE“r¬≤vÊ÷Rs¢w6fRÊß6ˆ‚r¬v÷ñ÷UGóRs¢v∆ñ6Fñˆ‚ˆß6ˆ‚r¬v'VffW"s¢ß6ˆ‚ÊGV◊2ÜFFíÊVÊ6ˆFRÇó“ê¢vRÊWf«VFRÇ&∂Wó2”‚∂Wó2Êf˜$V6ÇÜ∂Wí”‚∆ˆ6≈7F˜&vRÁ&V÷˜fTóFV“Ü∂Wííí"¬∂Wó2ê¢f˜"w&ˆÊrñ‚á≤¢ß6fVB¬w66ÜV÷s¢v˜FÜW"Ûw“¬≤¢ß6fVB¬w7FFRs¢≤w66˜Rs¢vV«6WvÜW&Rr¬	˘9¬s¢∂WG◊“¿¢≤¢ß6fVB¬w7FFRs¢≤w66˜Rs¢66˜R¬	˘9¬s¢≤¢¶∂WB¬f˜&Vñv„¢wÇw◊◊“¬≤¢ß6fVB¬w7FFRs¢≤w66˜Rs¢66˜R¬	˘9¬s¢≤w7v"◊FÜV÷Rs¢◊◊“¬wFWáBrì†¢F∂Ráw&ˆÊrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷˜V‚◊6ñE“ríÁFWáD6ˆÁFVÁBÁ7F'G5vóFÇÇ	˘8")™˚àÚrí"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬∂f˜&Vñv„¢vf˜&Vñv‚G&gBw“í2&VgW6VBvÜˆ∆S¢Ê˜FÜñÊrw&óGFV‡¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷˜V‚◊6ñE“ríÁFWáD6ˆÁFVÁB“rr"ê¢vóFÇvRÊWáV7EˆÊfñvFñˆ‚Çì†¢F∂Rá6fVBí2	˘8"óG2˜v‚6fS¢&6≤¬FÜV‚FÜRvR7F'G2vñ‡¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬≤¢¶∂WB¬f˜&Vñv„¢vf˜&Vñv‚G&gBw“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷R"í¬vw&VV‚rê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆ'Fñf7Eˆf˜&÷G5˜7vóF6Ö˜vóFÜ˜WE˜6óFU˜6Ê6Ü˜Eˆ˜%˜7V∆≈˜ñ∆ˆBá6V∆bì†¢fñWw2“∞¢&ñ÷vR#¢s∆÷ñ„‰ñ÷vS¬ˆ÷ñ„‚r≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤'vUˆf˜&÷G2#¢µ“¿¢&˜V‚#¢∑≤&∆&V¬#¢$6∆ó&ˆ&B"¬&∂Wí#¢&6∆ó&ˆ&B"¬&ÊFófR#¢G'VW’“¿¢'6fR#¢∑≤&∆&V¬#¢$&6ScB"¬&∂Wí#¢&&6ScB"¬&ÊFófR#¢G'VW“¬≤&∆&V¬#¢$FV6≤•4Ù‚"¬&∂Wí#¢&ß6ˆ‚"¬&ÊFófR#¢G'VW’◊“í¿¢&Fˆ7V÷VÁB#¢s∆÷ñ„‰Fˆ7V÷VÁC¬ˆ÷ñ„‚r≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤'vUˆf˜&÷G2#¢≤&÷&∂F˜v‚%“¿¢'6fR#¢∑≤&∆&V¬#¢%v˜&B"¬&∂Wí#¢&Fˆ7Ç'’◊“í¿¢&fñ∆R#¢s∆÷ñ„„∆∆&V√ÂEÖC∆ñÁWBñC“&'Fñf7B÷fñ∆R"GóS“&fñ∆R"FF÷6á&ˆ÷R÷ñÛ“%EÖB"66WC“"ÁGáB#„¬ˆ∆&V√„¬ˆ÷ñ„‚r¿¢&V◊Gí#¢s∆÷ñ„„∆ñÁWBGóS“&fñ∆R"FF÷6á&ˆ÷R÷ñÛ“$Fó6&∆VB"Fó6&∆VC„¬ˆ÷ñ„‚r¿¢–¢&ˆGí“""Ê¶ˆñ‚Übs«6V7Fñˆ‚ñC“'∂Ê÷W“"ÜñFFV„Á∑vW”¬˜6V7Fñˆ„‚rf˜"Ê÷R¬vRñ‚fñWw2ÊóFV◊2Çíê¢&ˆGí≥“""#«67&óC‡¶gVÊ7Fñˆ‚6Ü˜rÜÊ÷Ró∂f˜"Ü6ˆÁ7B6V7Fñˆ‚ˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çw6V7Fñˆ‚ríó6V7Fñˆ‚ÊÜñFFV„◊6V7Fñˆ‚ÊñB”÷Ê÷S∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷R«&ˆ˜C¶Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷Ró◊“íó–¶Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R÷7Fñˆ‚r∆S”Á∑vñÊF˜rÊÜV&C÷RÊFWFñ«“ì∞£¬˜67&óC‚"" ¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“$'Fñf7G2"¬773◊VíÊ'VÊF∆VEˆ772Çíê¢7V2“VíÊ6á&ˆ÷UˆÜ˜7FñÊrá≤'vUˆf˜&÷G2#¢µ“¬'7V∆¬#¢≤'66˜R#¢'FW7B"¬&∂Wó2#¢≤'6V7&WB◊6WGFñÊw2%◊◊“¬fñWw3◊fñWw2ê¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬7V2í¬C“'F˜"¬66˜S“"ÁVí÷6á&ˆ÷R"ê¢vóFÇ6W'fU˜vW2á≤'67&VV‚ÊáF÷¬#¢'Vñ«G“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ÉCá“ê¢vRÊv˜FÚÜ˜&ñvñ‚≤"˜67&VV‚ÊáF÷¬"ê¢vRÁvóEˆf˜%˜6V∆V7F˜"Ç"ÁVí÷6á&ˆ÷U∂FF÷ß5“"ê¢vRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÁ6WDóFV“Çw6V7&WB◊6WGFñÊw2r¬v◊W7BÊ˜BWá˜'Brì∑6Ü˜rÇvñ÷vRrí"ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“‚7V÷÷'írê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&6∆ó&ˆ&B%“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&ÜV&BÊ∂Wí"í¬&6∆ó&ˆ&B"ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“‚7V÷÷'írê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊6fU”ßfó6ñ&∆RríÊ6˜VÁBÇí¬ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&&6ScB%“rê¢6V∆bÊ76W'DWV¬á6˜'FVBávRÊWf«VFRÇ$ˆ&¶V7BÊ∂Wó2ÜÜV&Bí"íí¬≤&∂Wí"¬'6fVB"¬'FóF∆R%“ê¢vRÊWf«VFRÇ'6Ü˜rÇvFˆ7V÷VÁBrí"ê¢6V∆bÊ76W'Df«6RávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“ríÊó5˜fó6ñ&∆RÇíê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“‚7V÷÷'írê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊6fU”ßfó6ñ&∆RríÊWf«VFUˆ∆¬Ç'&˜w3”Á&˜w2Ê÷Ü”ÊÊFF6WBÁ6fRí"í¬≤&÷&∂F˜v‚%“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&&6ScB%“ríÊ6˜VÁBÇí¬ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&Fˆ7Ç%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&ÜV&BÊ∂Wí””“vFˆ7Çr"ê¢6V∆bÊ76W'DÊ˜Dñ‚Ç&◊W7BÊ˜BWá˜'B"¬vRÊWf«VFRÇ$•4Ù‚Á7G&ñÊvñgíÜÜV&Bí"íê¢6V∆bÊ76W'DÊ˜Dñ‚Ç'6V7&WB◊6WGFñÊw2"¬vRÊWf«VFRÇ$•4Ù‚Á7G&ñÊvñgíÜÜV&Bí"íê¢vRÊWf«VFRÇ'6Ü˜rÇvfñ∆Rrí"ê¢˜VÊñÊr“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“rê¢6V∆bÊ76W'EG'VRÜ˜VÊñÊrÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'Df«6RávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“ríÊó5˜fó6ñ&∆RÇíê¢˜VÊñÊrÊ∆ˆ6F˜"Çsß66˜R‚7V÷÷'íríÊ6∆ñ6≤Çê¢6V∆bÊ76W'EG'VRÜ˜VÊñÊrÊ∆ˆ6F˜"Çv∆&V¬ÁVí÷6á&ˆ÷R÷∆ˆBríÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'Df«6RÜ˜VÊñÊrÊ∆ˆ6F˜"ÇvñÁWE∑GóS÷fñ∆U“ríÊó5˜fó6ñ&∆RÇíê¢vóFÇvRÊWáV7Eˆfñ∆Uˆ6Üˆ˜6W"Çí26Üˆ˜6W#†¢˜VÊñÊrÊ∆ˆ6F˜"Çv∆&V¬ÁVí÷6á&ˆ÷R÷∆ˆBríÊ6∆ñ6≤Çê¢6Üˆ˜6W"Áf«VRÁ6WEˆfñ∆W2Ö∑≤&Ê÷R#¢'&ˆ&RÁGáB"¬&÷ñ÷UGóR#¢'FWáB˜∆ñ‚"¬&'VffW"#¢"&FV6∆&VB'Fñf7B'’“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6'Fñf7B÷fñ∆RríÊWf«VFRÇ&7ñÊ2R”‚vóBRÊfñ∆W5≥“ÁFWáBÇí"í¬&FV6∆&VB'Fñf7B"ê¢vRÊWf«VFRÇ'6Ü˜rÇvV◊Gírí"ê¢6V∆bÊ76W'Df«6RÜ˜VÊñÊrÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'Df«6RávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“ríÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊7V∆¬÷6ˆÊfñu“ríÊ6˜VÁBÇí¬ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¢FVbFW7Eˆ'Fñf7E˜7V∆≈ˆ÷VÁW5ˆfˆ∆∆˜u˜FÜU˜fñWuˆÊE˜&W7F˜&UˆˆÊ«ïˆóG5ˆ˜vÊW"á6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2Vê†¢v˜&∆B“≤'66˜R#¢&GfVÁGW&R"¬&∂Wó2#¢≤&ÜW&Ú"¬'v˜&∆B%◊–¢6ˆÊr“≤'66˜R#¢'6ˆÊr"¬&∂Wó2#¢≤'6ˆÊr÷G&gB%◊–¢6WGFñÊw2“≤'66˜R#¢'6WGFñÊw2"¬&∂Wó2#¢≤'FÜV÷R◊FW7B%◊–¢fñWw2“∞¢'v˜&∆B#¢#∆÷ñ„Âv˜&∆C¬ˆ÷ñ„‚"≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤'vUˆf˜&÷G2#¢µ“¬&'Fñf7E˜7V∆¬#¢v˜&∆G“í¿¢'6ˆÊr#¢#∆÷ñ„Â6ˆÊs¬ˆ÷ñ„‚"≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤'vUˆf˜&÷G2#¢µ“¬&'Fñf7E˜7V∆¬#¢6ˆÊw“í¿¢&V◊Gí#¢#∆÷ñ„‰V◊Gì¬ˆ÷ñ„‚"¿¢–¢&ˆGí“""Ê¶ˆñ‚Übs«6V7Fñˆ‚ñC“'∂Ê÷W“"ÜñFFV„Á∂÷&∑W”¬˜6V7Fñˆ„‚rf˜"Ê÷R¬÷&∑Wñ‚fñWw2ÊóFV◊2Çíê¢&ˆGí≥“""#«67&óC‡¶gVÊ7Fñˆ‚6Ü˜rÜÊ÷Ró∂f˜"Ü6ˆÁ7B6V7Fñˆ‚ˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çw6V7Fñˆ‚ríó6V7Fñˆ‚ÊÜñFFV„◊6V7Fñˆ‚ÊñB”÷Ê÷S∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷R«&ˆ˜C¶Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷Ró◊“íó–£¬˜67&óC‚"" ¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“$'Fñf7G2"¬773◊VíÊ'VÊF∆VEˆ772Çíê¢7V2“VíÊ6á&ˆ÷UˆÜ˜7FñÊrá≤'vUˆf˜&÷G2#¢µ“¬'7V∆¬#¢6WGFñÊw7“¬fñWw3◊fñWw2ê¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬7V2í¬C“'F˜"¬66˜S“"ÁVí÷6á&ˆ÷R"ê¢vóFÇ6W'fU˜vW2á≤'67&VV‚ÊáF÷¬#¢'Vñ«G“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢f˜"FÜV÷Rñ‚Ç&∆ñváB"¬&F&≤"ì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇ¬FÜV÷S◊FÜV÷Rì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ÉCá“¬6ˆ∆˜%˜66ÜV÷S◊FÜV÷Rê¢vRÊv˜FÚÜ˜&ñvñ‚≤"˜67&VV‚ÊáF÷¬"ê¢vRÁvóEˆf˜%˜6V∆V7F˜"Ç"ÁVí÷6á&ˆ÷U∂FF÷ß5“"ê¢vRÊWf«VFRÇ"""Çí”‚∂f˜"Ü6ˆÁ7B∂∂Wí«f«VU“ˆbˆ&¶V7BÊVÁG&ñW2á∞¢ÜW&Û¢vÜW&Ú÷˜&ñvñÊ¬r«v˜&∆C¢wv˜&∆B÷˜&ñvñÊ¬r¬w6ˆÊr÷G&gBs¢w6ˆÊr÷˜&ñvñÊ¬r¬wFÜV÷R◊FW7Bs¢wFÜV÷R÷˜&ñvñÊ¬w“íê¢∆ˆ6≈7F˜&vRÁ6WDóFV“Ü∂Wí«f«VRì∑6Ü˜rÇwv˜&∆Bró“"""ê¢6fR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“rê¢˜VÊñÊr“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“rê¢6fRÊ∆ˆ6F˜"Çsß66˜R‚7V÷÷'íríÊ6∆ñ6≤Çê¢ÊV¬“6fRÊ∆ˆ6F˜"Çu∂FF÷'Fñf7B◊7V∆≈“rê¢ÊV¬Ê∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢WáV7BáÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬÷∂ñÊG5“rííÁFıˆÜfU˜f«VRÇ#cB"ê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬÷∂ñÊG5“ríÁ6V∆V7Eˆ˜Fñˆ‚Ç&∂Ê"ê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆√“'w&óFR%“ríÊ6∆ñ6≤Çê¢WáV7BáÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊6ñE“rííÁFıˆÜfU˜FWáBÇ	˘9¬"rê¢7V∆¬“ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊FWáE“ríÊñÁWE˜f«VRÇê¢6V∆bÊ76W'DWV¬áVíÁ6fU˜7FFRá7V∆¬¬&∂Ê"í¬∞¢'66˜R#¢&GfVÁGW&R"¬/	˘9¬#¢≤&ÜW&Ú#¢&ÜW&Ú÷˜&ñvñÊ¬"¬'v˜&∆B#¢'v˜&∆B÷˜&ñvñÊ¬'◊“ê¢vRÊWf«VFRÇ'6Ü˜rÇw6ˆÊrrí"ê¢6V∆bÊ76W'DWV¬á6fRÊ∆ˆ6F˜"Çu∂FF÷'Fñf7B◊7V∆≈“ríÊ6˜VÁBÇí¬ê¢ñbÊ˜B˜VÊñÊrÊWf«VFRÇ&V¬”‚V¬Ê˜V‚"ì†¢˜VÊñÊrÊ∆ˆ6F˜"Çsß66˜R‚7V÷÷'íríÊ6∆ñ6≤Çê¢ÊV¬“˜VÊñÊrÊ∆ˆ6F˜"Çu∂FF÷'Fñf7B◊7V∆≈“rê¢ÊV¬Ê∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊FWáE“ríÊfñ∆¬á7V∆¬ê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆√“&67B%“ríÊ6∆ñ6≤Çê¢WáV7BáÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊6ñE“rííÁFıˆ6ˆÁFñÂ˜FWáBÇ~)™˚àÚrê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÊvWDóFV“Çw6ˆÊr÷G&gBrí"í¬'6ˆÊr÷˜&ñvñÊ¬"ê¢vRÊWf«VFRÇ'6Ü˜rÇvV◊Gírí"ê¢6V∆bÊ76W'Df«6Rá6fRÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'Df«6RÜ˜VÊñÊrÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF÷'Fñf7B◊7V∆≈“ríÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF÷÷VÁS“'6WGFñÊw2%“∂FF◊7V∆¬÷6ˆÊfñu“ríÊ6˜VÁBÇí¬ê¢vRÊWf«VFRÇ'6Ü˜rÇwv˜&∆Brì∂∆ˆ6≈7F˜&vRÁ6WDóFV“ÇvÜW&Úr¬vÜW&Ú÷6ÜÊvVBrí"ê¢˜VÊñÊrÊ∆ˆ6F˜"Çsß66˜R‚7V÷÷'íríÊ6∆ñ6≤Çê¢ÊV¬“˜VÊñÊrÊ∆ˆ6F˜"Çu∂FF÷'Fñf7B◊7V∆≈“rê¢ÊV¬Ê∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢f˜&vVB“VíÁ6fU˜FWáBá≤'66˜R#¢&GfVÁGW&R"¬/	˘9¬#¢≤&ÜW&Ú#¢&&B"¬'6ˆÊr÷G&gB#¢&&B'◊“¬cBê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊FWáE“ríÊfñ∆¬Üf˜&vVBê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆√“&67B%“ríÊ6∆ñ6≤Çê¢WáV7BáÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊6ñE“rííÁFıˆ6ˆÁFñÂ˜FWáBÇ~)™˚àÚrê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÊvWDóFV“ÇvÜW&Úrí"í¬&ÜW&Ú÷6ÜÊvVB"ê¢27vóF6ÇGW&ñÊrFV6ˆ◊&W76ñˆ‚¬&Vf˜&RFÜR&W7F˜&R6‚6ˆ÷÷óB‚FÜó0¢2WÜW&6ó6W2FÜR&V¬7ñÊ2&˜VÊF'ívóFÜ˜WBFñ÷VB6∆VW‡¢FV∆ñVB“VíÁ6fU˜FWáBá≤'66˜R#¢&GfVÁGW&R"¬/	˘9¬#¢≤&ÜW&Ú#¢'7F∆R"¢#Sg◊“¬cBê¢6V∆bÊ76W'DWV¬áVíÁ7V∆≈ˆ'óFW2ÜFV∆ñVB¬cBï≥“¬ê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊FWáE“ríÊfñ∆¬ÜFV∆ñVBê¢vRÊWf«VFRÇ"""Çí”‚∞¢6ˆÁ7B˜&ñvñÊ¬“&W7ˆÁ6RÁ&˜F˜GóRÊ'&î'VffW#∞¢&W7ˆÁ6RÁ&˜F˜GóRÊ'&î'VffW"“7ñÊ2gVÊ7Fñˆ‚Çí∞¢6ˆÁ7B'óFW2“vóB˜&ñvñÊ¬Ê6∆¬áFÜó2ì∞¢&W7ˆÁ6RÁ&˜F˜GóRÊ'&î'VffW"“˜&ñvñÊ√∞¢6Ü˜rÇw6ˆÊrrì∞¢6WEFñ÷V˜WBÇÇí”‚≤Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ7V∆≈&6U6WGF∆VB“wñW2r“¬ì∞¢&WGW&‚'óFW3∞¢”∞¢“"""ê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆√“&67B%“ríÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ7V∆≈&6U6WGF∆VB””“wñW2r"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"""Çí”‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ä¢≤vÜW&Úr¬wv˜&∆Br¬w6ˆÊr÷G&gBr¬wFÜV÷R◊FW7Bu“Ê÷Ü≥”Â∂≤∆∆ˆ6≈7F˜&vRÊvWDóFV“Ü≤ï“íí"""í¿¢≤&ÜW&Ú#¢&ÜW&Ú÷6ÜÊvVB"¬'v˜&∆B#¢'v˜&∆B÷˜&ñvñÊ¬"¿¢'6ˆÊr÷G&gB#¢'6ˆÊr÷˜&ñvñÊ¬"¬'FÜV÷R◊FW7B#¢'FÜV÷R÷˜&ñvñÊ¬'“ê¢vRÊWf«VFRÇ'6Ü˜rÇwv˜&∆Brí"ê¢ñbÊ˜B˜VÊñÊrÊWf«VFRÇ&V¬”‚V¬Ê˜V‚"ì†¢˜VÊñÊrÊ∆ˆ6F˜"Çsß66˜R‚7V÷÷'íríÊ6∆ñ6≤Çê¢ÊV¬“˜VÊñÊrÊ∆ˆ6F˜"Çu∂FF÷'Fñf7B◊7V∆≈“rê¢ÊV¬Ê∆ˆ6F˜"Çw7V÷÷'íríÊ6∆ñ6≤Çê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆¬◊FWáE“ríÊfñ∆¬á7V∆¬ê¢vóFÇvRÊWáV7EˆÊfñvFñˆ‚Çì†¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊7V∆√“&67B%“ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"""Çí”‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ä¢≤vÜW&Úr¬wv˜&∆Br¬w6ˆÊr÷G&gBr¬wFÜV÷R◊FW7Bu“Ê÷Ü≥”Â∂≤∆∆ˆ6≈7F˜&vRÊvWDóFV“Ü≤ï“íí"""í¿¢≤&ÜW&Ú#¢&ÜW&Ú÷˜&ñvñÊ¬"¬'v˜&∆B#¢'v˜&∆B÷˜&ñvñÊ¬"¿¢'6ˆÊr÷G&gB#¢'6ˆÊr÷˜&ñvñÊ¬"¬'FÜV÷R◊FW7B#¢'FÜV÷R÷˜&ñvñÊ¬'“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜&W7F˜&U˜7V∆≈ˆˆÊ«ï˜G&Á6fW'5˜&Vvó7FW&VEˆ∂Wó5ˆÊE˜&VgW6W5ˆWfW'ïˆ˜FÜW%˜7V∆¬á6V∆bì†¢""$‚˜FVB÷ñ‚6óFR&W7F˜&W2óG26WGFñÊw2ÊBv˜&∆B6fW2¬'WBÊWfW"Ê˜FÜW"&ˆ¶V7Bw2FF≤7V∆¬FÜBó2Ê˜BFÜR6óFRw2ó0¢&VgW6VB¬ÊBÊ˜FÜñÊr76W2óBˆ‚FÚFÜRvRÜvRFÜB7Fñ∆¬∆ó7FVÁ2f˜"óBÜV'2Ê˜FÜñÊrí‚"" ¢∆ó7FV‚“Ç#«67&óCÊFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí◊7V∆¬r∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁFˆˆ≥÷RÊFWFñ¬ÁFWáG“ì¬˜67&óC‚"ê¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√“s∆÷ñ‚6∆73“'Ví◊vR#„∆ÉÂ¬ˆÉ„¬ˆ÷ñ„‚r≤∆ó7FV‚¬FóF∆S“ur¬773◊VíÊ'VÊF∆VEˆ772Çíê¢∂Wó2“≤w7v"◊FÜV÷Rr¬wVí÷6á&ˆ÷SßFˆˆ«2÷6á&ˆ÷Rr¬wVí◊v˜&∆Cßfñ∆∆vRr¬wVí◊v˜&∆Cß66Üˆˆ¬u–¢66˜R“w7V∆¬◊FW7Bp¢7V2“≤w7V∆¬s¢≤w66˜Rs¢66˜R¬v∂Wó2s¢∂Wó7◊–¢f˜&Vñv‚“v˜FÜW"◊&ˆ¶V7C¶G&gBp¢6WGFñÊw2¬7V∆¬“rÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'ír¬rÁVí÷6á&ˆ÷RÁVí÷6á&ˆ÷R◊7V∆¬p¢7F˜&VB“"Çí”‚ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñˆ&¶V7BÊ∂Wó2Ü∆ˆ6≈7F˜&vRíÊ÷Ü≤”‚∂≤¬∆ˆ6≈7F˜&vRÊvWDóFV“Ü≤ï“íí ¢vóFÇ6W'fU˜vW2á≤wF˜ÊáF÷¬s¢VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬7V2í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rró“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜F˜ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢vRÊ6∆ñ6≤á6WGFñÊw2ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF◊Ví◊FÜV÷R◊7vóF6Ö“r¬vw&VV‚rí2	¯ÍÇÊB	¯…¢FÜR6á&ˆ÷Rw2˜v‚∂Wó0¢vRÊ6∆ñ6≤á7V∆¬≤r‚7V÷÷'írê¢∂ñÊG5˜6V∆V7B“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬÷∂ñÊG5“rê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“r¬v¶rê¢∂ñÊG5˜6V∆V7BÁ6V∆V7Eˆ˜Fñˆ‚Çv∂Êrê¢WáV7BÜ∂ñÊG5˜6V∆V7BÊ∆ˆ6F˜"Çv˜Fñˆ‚rííÁFıˆÜfU˜FWáBÖ∞¢~8.8(û8Œ8¢r¬~8.8(û8Œ8Æ˚»æ8*æ8+˛8*æ88¢r¬~8.8(û8Œ8Æ˚»æ8*æ8+˛8*æ88Æ˚»æàªZŸrr¬v∆Œ˚»é˚»æk .ZŸ~˚»íu“ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“r¬vV‚rê¢WáV7BÜ∂ñÊG5˜6V∆V7BÊ∆ˆ6F˜"Çv˜Fñˆ‚rííÁFıˆÜfU˜FWáBÖ∞¢tÜó&vÊr¬tÜó&vÊ≤∂F∂Êr¬tÜó&vÊ≤∂F∂Ê≤∆Fñ‚∆WGFW'2r¬t∆¬Ç≤∂Ê¶ííu“ê¢WáV7BÜ∂ñÊG5˜6V∆V7BíÁFıˆÜfU˜f«VRÇv∂Êrê¢WáV7BÜ∂ñÊG5˜6V∆V7BÊ∆ˆ6F˜"Çv˜Fñˆ‚rííÁFıˆÜfUˆ6˜VÁBÉBê¢6V∆bÊ76W'DWV¬Ü∂ñÊG5˜6V∆V7BÊ∆ˆ6F˜"Çv˜Fñˆ‚ríÊWf«VFUˆ∆¬ÇrÜÊˆFW2í”‚ÊˆFW2Ê÷Ü‚”‚‚Áf«VRírí¬≤scBr¬v∂Êr¬s#Çr¬sCìbu“ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“r¬v¶rê¢WáV7BÜ∂ñÊG5˜6V∆V7BÊ∆ˆ6F˜"Çv˜Fñˆ‚rííÁFıˆÜfU˜FWáBÖ∞¢~8.8(û8Œ8¢r¬~8.8(û8Œ8Æ˚»æ8*æ8+˛8*æ88¢r¬~8.8(û8Œ8Æ˚»æ8*æ8+˛8*æ88Æ˚»æàªZŸrr¬v∆Œ˚»é˚»æk .ZŸ~˚»íu“ê¢∂ñÊG5˜6V∆V7BÁ6V∆V7Eˆ˜Fñˆ‚ÇscBrê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷∆Êu“r¬vg"rê¢vRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÁ6WDóFV“ÇwVí◊v˜&∆Cßfñ∆∆vRr¬•4Ù‚Á7G&ñÊvñgíá∂vˆ∆C¢cR¬&s¢≤~8(N8˛8ﬁ8bu◊“íí"í2vRw2˜v‡¢vRÊWf«VFRÇ&∂Wí”‚∆ˆ6≈7F˜&vRÁ6WDóFV“Ü∂Wí¬vf˜&Vñv‚G&gBrí"¬f˜&Vñv‚ê¢∂WB“∂≥¢bf˜"≤¬bñ‚vRÊWf«VFRá7F˜&VBíÊóFV◊2Çíñb≤ñ‚∂Wó7–¢6V∆bÊ76W'DWV¬á6WBÜ∂WBí„“≤w7v"◊FÜV÷Rr¬wVí◊v˜&∆Cßfñ∆∆vRw“¬G'VRê¢FWáG2“∑–¢f˜"∂ñÊG2¬÷&≤ñ‚ÇÉcB¬~8"rí¬ÉCìb¬~k "ríì†¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬÷∂ñÊG5“r¬7G"Ü∂ñÊG2íê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆√“'w&óFR%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“ríÁf«VR”“rr"ê¢FWáG5∂∂ñÊG5““vRÊñÁWE˜f«VRÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“rê¢6V∆bÊ76W'DWV¬áVíÁ6fU˜7FFRáFWáG5∂∂ñÊG5“¬∂ñÊG2í¬≤	˘9¬s¢∂WB¬w66˜Rs¢66˜W“í2óFÜˆ‚&VG2FÜR'&˜w6W"w27V∆¿¢6V∆bÊ76W'DWV¬ávRÁFWáEˆ6ˆÁFVÁBÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊6ñE“rí¬b	˘9¬∂∆V‚Ü∂WBó“rê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“r¬rrê¢6V∆bÊ76W'EG'VRá6WBáFWáG5≥cE“í√“6WBÇ~8.8N8n8é8Æ8æ8ﬁ8˛88>8^8~8û8æ8ﬁ8˛88N8n8é8Æ8æ8Œ8ﬁ8Ó8˛8.8^8é8æ8Ó8˛8(8(8(.8(N8(n8(é8(û8(Æ8(æ8(Œ8(ﬁ8(˛8Œ8Ó88.8N8n8é8Æ8Œ8Ó88.8^8~8û88>8n8û8¬∆‚ríê¢6V∆bÊ76W'D∆W72Ü∆V‚áFWáG5≥Cìe“í¬∆V‚áFWáG5≥cE“íí2k #¢FÜR6Ü˜'FW7B¬FÚ7FP¢f˜"∂ñÊG2ñ‚ÉcB¬Cìbì¢2	˘J‚ˆ‚‚V◊FñVB'&˜w6W ¢vRÊWf«VFRÇ&∂Wó2”‚∂Wó2Êf˜$V6ÇÜ∂Wí”‚∆ˆ6≈7F˜&vRÁ&V÷˜fTóFV“Ü∂Wííí"¬∂Wó2ê¢vRÁ&V∆ˆBÇê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬∂f˜&Vñv„¢vf˜&Vñv‚G&gBw“ê¢vRÊ6∆ñ6≤á6WGFñÊw2ê¢vRÊ6∆ñ6≤á7V∆¬≤r‚7V÷÷'írê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“r¬FWáG5∂∂ñÊG5“ê¢vóFÇvRÊWáV7EˆÊfñvFñˆ‚Çì†¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆√“&67B%“rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬≤¢¶∂WB¬f˜&Vñv„¢vf˜&Vñv‚G&gBw“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇu∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷R¬Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"ÁVí÷6á&ˆ÷R"íÊ∆Êu“rí¬≤vw&VV‚r¬vg"u“ê¢vRÊ6∆ñ6≤á6WGFñÊw2ê¢vRÊ6∆ñ6≤á7V∆¬≤r‚7V÷÷'írê¢&˜Ç“rÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“p¢67B“rÁVí÷6á&ˆ÷R∂FF◊7V∆√“&67B%“p¢7FGW2“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊6ñE“rê¢f˜"w&ˆÊu˜66˜R¬f«VW2ñ‚Ä¢ÇvÊ˜FÜW"◊6óFRr¬≤w7v"◊FÜV÷Rs¢v÷ˆFW&‚w“í¿¢á66˜R¬≤w7v"◊FÜV÷Rs¢v÷ˆFW&‚r¬f˜&Vñv„¢vÊ˜B÷ñÊRw“í¿¢á66˜R¬≤w7v"◊FÜV÷Rs¢v÷ˆFW&‚r¬wVí◊v˜&∆Cßfñ∆∆vRs¢µ◊“í¿¢ì†¢vRÊfñ∆¬Ü&˜Ç¬VíÁ6fU˜FWáBá≤	˘9¬s¢f«VW2¬w66˜Rs¢w&ˆÊu˜66˜W“¬Cìbíê¢vRÊ6∆ñ6≤Ü67Bê¢WáV7Bá7FGW2íÁFıˆÜfU˜FWáBÇ.)™˚àÚ6WGFRf˜&◊V∆R‚vW7B2∆&ˆÊÊR"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬≤¢¶∂WB¬f˜&Vñv„¢vf˜&Vñv‚G&gBw“ê¢vRÊWf«VFRÇ"""Çí”‚∞¢6ˆÁ7B6WB“7F˜&vRÁ&˜F˜GóRÁ6WDóFV”∞¢7F˜&vRÁ&˜F˜GóRÁ6WDóFV““gVÊ7Fñˆ‚Ü∂Wí¬f«VRí∞¢ñbÜ∂Wí””“wVí◊v˜&∆Cß66Üˆˆ¬rbbf«VR””“wFˆÚ∆&vRrê¢Fá&˜rÊWrDÙ‘WÜ6WFñˆ‚ÇwFW7BV˜Fr¬uV˜FWÜ6VVFVDW'&˜"rì∞¢&WGW&‚6WBÊ6∆¬áFÜó2¬∂Wí¬f«VRì∞¢”∞¢“"""ê¢2‚˜fW'w&óGFV‚∂WíÊBÊWv«í7&VFVB∂Wí&R&˜FÇ&ˆ∆∆VB&6≤‡¢vRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÁ&V÷˜fTóFV“ÇwVí◊v˜&∆Cßfñ∆∆vRrí"ê¢&Vf˜&Uˆfñ«W&R“vRÊWf«VFRá7F˜&VBê¢vRÊfñ∆¬Ü&˜Ç¬VíÁ6fU˜FWáBá≤w66˜Rs¢66˜R¬	˘9¬s¢∞¢w7v"◊FÜV÷Rs¢v÷ˆFW&‚r¬wVí◊v˜&∆Cßfñ∆∆vRs¢vÊWrr¬wVí◊v˜&∆Cß66Üˆˆ¬s¢wFˆÚ∆&vRr¿¢◊“¬Cìbíê¢vRÊ6∆ñ6≤Ü67Bê¢WáV7Bá7FGW2íÁFıˆÜfU˜FWáBÇ/	˘J‚)™˚àÚ&W7FW&Fñˆ‚ñ◊˜76ñ&∆R‚∆W2FˆÊÏ:ñW2N(	ñ˜&ñvñÊR6ˆÁB6ˆÁ6W'l:ñW2"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬&Vf˜&Uˆfñ«W&Rê¢vRÊWf«VFRÇ'f«VR”‚∆ˆ6≈7F˜&vRÁ6WDóFV“ÇwVí◊v˜&∆Cßfñ∆∆vRr¬f«VRí"¬∂WE≤wVí◊v˜&∆Cßfñ∆∆vRu“ê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“r¬~8^8>8æ8Brí2ÊÚˆÊRw3¢óB6ó26Ú¬ñ‚g&VÊ6Ä¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆√“&67B%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊6ñE“ríÁFWáD6ˆÁFVÁBÁ7F'G5vóFÇÇ~)™˚àÚrí"ê¢6V∆bÊ76W'DWV¬ávRÁFWáEˆ6ˆÁFVÁBÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊6ñE“rí¬.)™˚àÚ6WGFRf˜&◊V∆R‚vW7B2∆&ˆÊÊR"ê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“r¬rrê¢vRÊfñ∆¬ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊FWáE“r¬~8Œ8n88)>8‚8~8(æ8rrí2FÜRvRw2˜v„¢&VgW6VB∆¬FÜR6÷P¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊6ñE“ríÁFWáD6ˆÁFVÁB“rr"ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆√“&67B%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊7V∆¬◊6ñE“ríÁFWáD6ˆÁFVÁBÁ7F'G5vóFÇÇ~)™˚àÚrí"ê¢6V∆bÊ76W'Dó4ÊˆÊRávRÊWf«VFRÇvFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁFˆˆ≤ÛÚÁV∆¬ríê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá7F˜&VBí¬≤¢¶∂WB¬f˜&Vñv„¢vf˜&Vñv‚G&gBw“í2Ê˜FÜñÊrV«6Rv2F˜V6ÜV@¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆˆÊU˜vUˆˆe˜fñWw5˜&˜WFW5ˆ∆ˆG5ˆ∆¶ñ«ïˆg&÷W5ˆ5ˆÊE˜FV∆«5˜FÜUˆ6á&ˆ÷Rá6V∆bì†¢""/	˙{fñWw3¢6Ê÷R6Ü˜w2fñWrÜóG2FV◊∆FR÷˜VÁG2¬óG267&óG2'V‚ñ‚FÜRvRw2˜&FW"í¬76V7Fñˆ‚˜VÁ2FÜRfñWrFÜBÜˆ∆G0¢óB¬FÜRF"ÊB	˘9ÚFÜR&ˆ&Bfˆ∆∆˜r¬	˘™¢ˆñÁG2BóB¬FÜR6á&ˆ÷RÜV'2óC≤g&÷VB∂VW2óG26∆ñÊ∑2ñÁ6ñFRóG2g&÷RÊ@¢FV∆«2FÜRÜ˜7BvÜV‚óB∆ˆG3≤VïfñWw2Á6Ü˜r÷˜fW2g&ˆ“FÜRÜ˜7B‚"" ¢ñ◊˜'BáF÷¬2áF÷≈¢Fó&V7F˜'í“FV◊fñ∆RÊ÷∂GFV◊Çê¢ÖFÇÜFó&V7F˜'ííÚvríÊ÷∂Fó"Çê¢ÖFÇÜFó&V7F˜'ííÚvÊß2ríÁw&óFU˜FWáBÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ˜&FW#“ÜFˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ˜&FW'«¬rrí≤w7&3≤r"¬VÊ6ˆFñÊs“wWFb”Çrê¢¶ˆñÊVB“Çs¬Fˆ7GóRáF÷√„∆áF÷√„∆ÜVC„«FóF∆SÔ	¯[˚àÚ¬˜FóF∆S„«7Gñ∆SÊ&ˆGó∂˜WF∆ñÊS£7Ç6ˆ∆ñB&v"É¬"¬2ó”¬˜7Gñ∆S„¬ˆÜVC„∆&ˆGì„∆÷ñ„„«ñC“&◊FWáB#Ê¬˜„«6V7Fñˆ‚ñC“&FVW#ÊFVW¬˜6V7Fñˆ„‚p¢s∆∆&V¬f˜#“'FW7B÷Ê˜FW2#‰Ê˜FW3¬ˆ∆&V√„«FWáF&VñC“'FW7B÷Ê˜FW2#„¬˜FWáF&V‚p¢s∆ñÁWBñC“&WÜ◊∆R"∆6VÜˆ∆FW#“&RÊr‚2BR"f«VS“$b#„∆ñÁWBñC“'W∆ˆB"GóS“&fñ∆R#‚p¢s∆ñC“&7&VFóB"FóF∆S“%&V6˜&FñÊs¢42%í2„"á&Vc“"‚ˆ7&VFóG2#Ï*ì¬ˆ„∆VFñÚñC“&÷VFñÚ#„¬ˆVFñÛ„¬ˆ÷ñ„‚p¢s«67&óB7&3“"‚ˆÊß2#„¬˜67&óC„«67&óBGóS“&÷ˆGV∆R#ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ˜&FW"≥“&÷ˆGV∆S≤#¬˜67&óC„¬ˆ&ˆGì„¬ˆáF÷√‚rê¢“Çs¬Fˆ7GóRáF÷√„∆áF÷√„∆ÜVC„«FóF∆S‰¬˜FóF∆S„¬ˆÜVC„∆&ˆGì„∆ñC“&vÚ"á&Vc“"7'B#Á'C¬ˆ„«6V7Fñˆ‚ñC“''B"7Gñ∆S“&÷&vñ‚◊F˜£#Ç#Á¬˜6V7Fñˆ„‚p¢s∆ñC“&˜WB"á&Vc“"‚‚ˆñÊFWÇÊáF÷¬6#Ê¬ˆ„∆ñÁWBñC“'FW7B◊FóF∆R"&ñ÷∆&V√“%FóF∆R#„¬ˆ&ˆGì„¬ˆáF÷√‚rê¢fñWw2“∑≤w6˜W&6Rs¢vÊáF÷¬r¬vFˆ7V÷VÁBs¢¶ˆñÊVB¬v&˜WBs¢t8).ähæ8(æ8.K®Œ8Ny∫Ó8"w“¬≤w6˜W&6Rs¢vˆñÊFWÇÊáF÷¬r¬vFˆ7V÷VÁBs¢¬vg&÷VBs¢G'VR¬wFóF∆Rs¢	˘kŒ˚àÚw’–¢Fˆ˜"“Çs«6V∆V7BFF÷Fˆ˜"◊6V∆V7C„∆˜Fñˆ‚f«VS“"2#Ô	¯˙¬ˆ˜Fñˆ„„∆˜Fñˆ‚f«VS“"‚ˆñÊFWÇÊáF÷¬6#‰¬ˆ˜Fñˆ„„∆˜Fñˆ‚f«VS“"‚ˆñÊFWÇÊáF÷¬6#‰¬ˆ˜Fñˆ„‚p¢s∆˜Fw&˜W∆&V√“$#„∆˜Fñˆ‚f«VS“"‚ˆñÊFWÇÊáF÷¬6FVW#‰(¢FVW¬ˆ˜Fñˆ„„¬ˆ˜Fw&˜W„¬˜6V∆V7C‚p¢#«67&óCÊFˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí◊fñWr÷g&÷Rr∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊg&÷S÷RÊFWFñ¬ÊÊ÷W“ì∂Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊fñWrr∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ6á&ˆ÷S÷RÊFWFñ¬ÊÊ÷W“ì¬˜67&óC‚"ê¢vR“VíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“	˙{r¬G'W7FVEˆáF÷√÷Fˆ˜"¬773◊VíÊ'VÊF∆VEˆ772Çíê¢vR“VíÊFE˜'BávR¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬≤v&ˆ&Bs¢≤wFóF∆Rs¢uBr¬vóFV◊2s¢∑≤wFWáBs¢bv6&B∂Á“w“f˜"‚ñ‚&ÊvRÉ¬2ï◊◊“í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rrê¢vR“VíÊFE˜'BávR¬VíÊ6ˆ◊ˆÊVÁE˜'G2ÇwfñWw2r¬fñWw2¬C“vñÊFWÇÊáF÷¬r¬Üˆ÷S◊≤wFóF∆Rs¢	˙{Üˆ÷Rr¬vÜVFñÊrs¢tÜˆ÷Rr¬v&˜WBs¢~8>8>8˛ZÎn8"w“íê¢ÖFÇÜFó&V7F˜'ííÚvñÊFWÇÊáF÷¬ríÁw&óFU˜FWáBávR¬VÊ6ˆFñÊs“wWFb”Çrê¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆñÊFWÇÊáF÷¬rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÁFóF∆R””“	˙{Üˆ÷Rr"ê¢&ˆ&B“"Çí”‚≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷&ˆ&B◊'V‚‚ÁVí÷&ˆ&B÷óFV”¶Ê˜BÖ∂&ñ÷ÜñFFVÂ“írï“Ê÷Ü‚”‚‚ÁFWáD6ˆÁFVÁBí ¢6V∆bÊ76W'EG'VRávRÊó5˜fó6ñ&∆RÇr6Üˆ÷RÁVí◊fñWr÷ñÊFWÇ∂á&Vc“"6%“ríê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6◊FWáBríÊ6˜VÁBÇí¬í2	˘*BfñWr÷˜VÁG2vÜV‚fó'7B˜VÊV@¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷&ˆ&B◊'V‚ríÊvWDÊñ÷FñˆÁ2ÇíÊf˜$V6ÇÜ”‚≤Ê7W'&VÁEFñ÷R“c“í"ê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vr"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ˜&FW"””“w7&3∂÷ˆGV∆S≤r"í2)kn˚àÚóG267&óG2¬ñ‚FÜRvRw2˜&FW ¢6V∆bÊ76W'DWV¬ÇávRÁFóF∆RÇí¬vRÊñÁWE˜f«VRÇu∂FF÷Fˆ˜"◊6V∆V7E“rí¬vRÊWf«VFRÜ&ˆ&Bï≥“í¬Ç	¯[˚àÚr¬r‚ˆñÊFWÇÊáF÷¬6r¬t8).ähæ8(æ8"ríê¢6ñB“vRÊWf«VFRÜ&ˆ&Bí2	˘9Ú"∆ñÊW2B÷˜7B¬g&ˆ“FÜRfó'7Bv˜&Bvñ‚Ç3c#rê¢6V∆bÊ76W'DWV¬ÇÜ∆V‚á6ñBí¬6ñE≥£5“¬6ñE≤”“í¬É"¬≤t8).ähæ8(æ8"r¬~K®Œ8Ny∫Ó8"r¬v6&B"u“¬v6&Bríê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"Çí”‚≤6ˆÁ7B'V‚“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷&ˆ&B◊'V‚rì≤&WGW&‚¥ÁV÷&W"á'V‚Ê6∆˜6W7BÇrÁVí÷&ˆ&BríÊFF6WBÊ6Ü'2í¬ ¢"'V‚ÊvWDÊñ÷FñˆÁ2ÇíÊWfW'íÜ”‚Ê7W'&VÁEFñ÷R¬cï““"í¬∑7V“Ü÷Ü∆V‚¬6ñBíí¬G'VU“ê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇv&ˆGír¬vFF÷6á&ˆ÷Rrí¬vrê¢WáV7BávRÊ∆ˆ6F˜"Çr7FW7B÷Ê˜FW2rííÁFıˆÜfUˆGG&ñ'WFRÇw∆6VÜˆ∆FW"r¬tÊ˜FW2rê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7FW7B÷Ê˜FW2ríÊñÁWE˜f«VRÇí¬rrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7W∆ˆBríÊvWEˆGG&ñ'WFRÇw∆6VÜˆ∆FW"rí¬ÊˆÊRê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6WÜ◊∆RríÊvWEˆGG&ñ'WFRÇw∆6VÜˆ∆FW"rí¬vRÊr‚2BRrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6WÜ◊∆RríÊñÁWE˜f«VRÇí¬tbrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr67&VFóBríÊvWEˆGG&ñ'WFRÇwFóF∆Rrí¬u&V6˜&FñÊs¢42%í2„rê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv◊FWáBríÊVÊBÑˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvrí¬∂ñC¢vFFVB÷∆ñÊ≤r¬á&Vc¢r˜6˜W&6Rr¬FWáD6ˆÁFVÁC¢u&VfW&VÊ6Rw“íí"ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6FFVB÷∆ñÊ≤ríÊvWEˆGG&ñ'WFRÇwFóF∆Rrí¬ÊˆÊRí2	˙{íÊÚ÷V6ÜÊñ6¬á&Vb6˜íñÁFÚFóF∆RÇ3cÉrê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvFFVB÷∆ñÊ≤ríÊá&Vb“r˜WFFVBr"ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6FFVB÷∆ñÊ≤ríÊvWEˆGG&ñ'WFRÇwFóF∆Rrí¬ÊˆÊRê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vÜˆ÷Rr"ê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vFVWr"í276V7Fñˆ‚˜VÁ2FÜRfñWrFÜBÜˆ∆G2ó@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvríÊÜñFFV‚"ê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷Fˆ˜"◊6V∆V7E“rí¬r‚ˆñÊFWÇÊáF÷¬6FVWrí2	˘™¢FÜR∆6RñÁ6ñFRFÜRfñWrÜ2&˜s¢FÜBˆÊP¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷VFñÚríÁW6R“Çí”‚≤Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁW6VB“vr“"ê¢vRÊWf«VFRÇ'VïfñWw2Á6Ü˜rÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvríí"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊg&÷R””“vr"ê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇv&ˆGír¬vFF◊W6VBrí¬vrí2	˘HróG2VFñÚÊBfñFVÚW6R2óB∆VfW0¢6V∆bÊ76W'DWV¬ÇávRÁFóF∆RÇí¬vRÊvWEˆGG&ñ'WFRÇv&ˆGír¬vFF÷6á&ˆ÷Rríí¬Ç	˘kŒ˚àÚr¬vríê¢g&÷R¬&Vf˜&R“vRÊg&÷Uˆ∆ˆ6F˜"Çr6ñg&÷Rrí¬vRÊWf«VFRÇv∆ˆ6Fñˆ‚ÊÜ6Çrê¢g&÷RÊ∆ˆ6F˜"Çr6vÚríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇv∆ˆ6Fñˆ‚ÊÜ6Çrí¬&Vf˜&Rí2	˘kŒ˚àÚóG26∆ñÊ≤7FñVBñ‚óG2g&÷P¢6V∆bÊ76W'DWV¬ávRÊg&÷Uˆ∆ˆ6F˜"Çr6ñg&÷RríÊ∆ˆ6F˜"Çv&ˆGíríÊWf«VFRÇrÇí”‚∆ˆ6Fñˆ‚ÊÜ6Çrí¬r7'Brê¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çr6˜WBríÊvWEˆGG&ñ'WFRÇwF&vWBrí¬u˜F˜rê¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çr6˜WBríÊvWEˆGG&ñ'WFRÇvá&Vbrí¬rÚ6rê¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çr6˜WBríÊvWEˆGG&ñ'WFRÇwFóF∆Rrí¬ÊˆÊRê¢WáV7BÜg&÷RÊ∆ˆ6F˜"Çr7FW7B◊FóF∆RrííÁFıˆÜfUˆGG&ñ'WFRÇw∆6VÜˆ∆FW"r¬uFóF∆Rrê¢2	˘*BfñWrÊ˜B6Ü˜v‚FˆW2Ê˜FÜñÊs¢ÜñFFV‚ÊBñÊW'B¬óG27Gñ∆W2ÊBÊˆFW2˜WBˆbFÜRFˆ7V÷VÁBé)õæ˚àÚ3cÉíí¬óG2g&÷RVÊ∆ˆFVBVÁFñ¬óB6Ü˜w2vñ‡¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"Çí”‚≤6ˆÁ7B“Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvrì≤&WGW&‚∂ÊÜñFFV‚¬ÊñÊW'B¬ÁVW'ï6V∆V7F˜"Çw7Gñ∆Rrí¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv◊FWáBrí¬vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ&ˆGííÊ˜WF∆ñÊT6ˆ∆˜"””“w&v"É¬"¬2íu““"í¿¢µG'VR¬G'VR¬ÊˆÊR¬ÊˆÊR¬f«6U“ê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vr"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvríÊÜñFFV‚"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"Çí”‚∂Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvríÊñÊW'B¬vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ&ˆGííÊ˜WF∆ñÊT6ˆ∆˜"¬Fˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çr6ñg&÷RríÊ∆VÊwFÇ¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvríÊñÊW'B¬Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊ˜&FW"¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvFFVB÷∆ñÊ≤rï“"í¿¢¥f«6R¬w&v"É¬"¬2ír¬¬G'VR¬w7&3∂÷ˆGV∆S≤r¬G'VU“í2)õæ˚àÚ&6≤2óBv2∆VgC¢óG267&óG2FñBÊ˜B'V‚vñ‡¢vRÊWf«VFRÇ'VïfñWw2Á6Ü˜rÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvríí"ê¢WáV7BávRÊg&÷Uˆ∆ˆ6F˜"Çr6ñg&÷RríÊ∆ˆ6F˜"Çr6vÚrííÁFıˆ&U˜fó6ñ&∆RÇí2	˘k¬6Ü˜v‚vñ„¢óG2g&÷R∆ˆG2vñ‡¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆFVfW'&VEˆÜ6Ö˜&˜WFU˜6Ü˜w5˜VÊFñÊu˜F&vWEˆÊEˆ∂VW5ˆ∆FW7Eˆg&v÷VÁBá6V∆bì†¢""$6∆˜rFVfW'&VBÊfñvFñˆ‚◊W7BÊWfW"∆VfRFÜR&Wfñ˜W2Fˆˆ¬ñÁFW&7FófRVÊFW"FÜRÊWrU$¬‚"" ¢Fˆ2“∆÷&FFóF∆R¬&ˆGì¢bs∆áF÷√„∆ÜVC„«FóF∆SÁ∑FóF∆W”¬˜FóF∆S„¬ˆÜVC„∆&ˆGìÁ∂&ˆGó”¬ˆ&ˆGì„¬ˆáF÷√‚p¢fñWw2“∞¢≤w6˜W&6Rs¢vñÊFWÇÊáF÷¬76V&6Çr¬vFˆ7V÷VÁBs¢Fˆ2Çu6V&6Çr¬s∆÷ñ„„∆ñÁWBñC“&G&gB"&ñ÷∆&V√“$G&gB#‚p¢s∆ñÁWBGóS“&fñ∆R"FF÷6á&ˆ÷R÷ñÛ“%6V&6Çfñ∆R#„∆Fñ∆ˆrñC“&ˆ∆B÷Fñ∆ˆr#‰ˆ∆C¬ˆFñ∆ˆs„¬ˆ÷ñ„‚ró“¿¢≤w6˜W&6Rs¢vñÊFWÇÊáF÷¬6Fˆ7V÷VÁBr¬vFˆ7V÷VÁBs¢Fˆ2ÇtFˆ7V÷VÁBr¬s∆÷ñ„„«‰Fˆ7V÷VÁC¬˜„∆É"ñC“&Fˆ2÷FVW"7Gñ∆S“&÷&vñ‚◊F˜£ÉÇ#‰FVW¬ˆÉ#„¬ˆ÷ñ„‚ró“¿¢≤w6˜W&6Rs¢vñÊFWÇÊáF÷¬6˜FÜW"r¬vFˆ7V÷VÁBs¢Fˆ2Çt˜FÜW"r¬s∆÷ñ„„«ñC“&˜FÜW"÷6ˆÁFVÁB#‰˜FÜW#¬˜„¬ˆ÷ñ„‚ró“¿¢≤w6˜W&6Rs¢vñÊFWÇÊáF÷¬6÷ó76ñÊrr¬vFˆ7V÷VÁBs¢Fˆ2Çt÷ó76ñÊrr¬s∆÷ñ„„«‰Ê˜BfWF6ÜVC¬˜„¬ˆ÷ñ„‚ró“¿¢–¢FVfW'&VB“∂Ê÷S¢bwfñWw2˜∂Ê÷W“ÊáF÷¬rf˜"Ê÷Rñ‚ÇvFˆ7V÷VÁBr¬v˜FÜW"r¬v÷ó76ñÊrró–¢Fˆ˜"“s«6V∆V7BFF÷Fˆ˜"◊6V∆V7C‚r≤rrÊ¶ˆñ‚Übs∆˜Fñˆ‚f«VS“"7∂Ê÷W“#Á∂Ê÷W”¬ˆ˜Fñˆ„‚rf˜"Ê÷Rñ‚ÇvÜˆ÷Rr¬w6V&6Çr¬vFˆ7V÷VÁBr¬vFˆ2÷FVWr¬v˜FÜW"r¬v÷ó76ñÊrríí≤s¬˜6V∆V7C‚p¢vUˆáF÷¬“VíÊFE˜'BáVíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“tÜ˜7Br¬G'W7FVEˆáF÷√÷Fˆ˜"¬773◊VíÊ'VÊF∆VEˆ772Çíí¿¢VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬∑“í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rrê¢vUˆáF÷¬“VíÊFE˜'BávUˆáF÷¬¬VíÊ6ˆ◊ˆÊVÁE˜'G2ÇwfñWw2r¬fñWw2¬C“vñÊFWÇÊáF÷¬r¬FVfW'&VC÷FVfW'&VBíê¢fñ∆W2“VíÁfñWuˆfñ∆W2áfñWw2¬C“vñÊFWÇÊáF÷¬r¬FVfW'&VC÷FVfW'&VBê¢vóFÇ6W'fU˜vW2á≤vñÊFWÇÊáF÷¬s¢vUˆáF÷¬¬¢¶fñ∆W7“í2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢f˜"FÜV÷Rñ‚ÇwFW&÷ñÊ¬r¬vvóFáV"÷∆ñ∂Rrì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢É“ê¢W'&˜'2¬VÊFñÊr“µ“¬∑–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÁ&˜WFRÇr¢¢˜fñWw2Ú¢ÊáF÷¬r¬∆÷&F&˜WFS¢VÊFñÊrÁ6WFFVfV«Bá&˜WFRÁ&WVW7BÁW&¬Á'7∆óBÇrÚr¬ï≤”“¬&˜WFRíê¢&6R“˜&ñvñ‚≤rˆñÊFWÇÊáF÷¬p¢vRÊv˜FÚÜ&6R≤r76V&6Çrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&v∆ˆ&≈FÜó2ÁVïfñWw3ÚÊ7W'&VÁB””“w6V&6Çr"ê¢6WGFñÊw2“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“rê¢6WGFñÊw2Ê∆ˆ6F˜"Çs‚7V÷÷'íríÊ6∆ñ6≤Çê¢6WGFñÊw2Ê∆ˆ6F˜"Çu∂FF◊Ví◊FÜV÷R◊7vóF6Ö“ríÁ6V∆V7Eˆ˜Fñˆ‚áFÜV÷Rê¢6WGFñÊw2Ê∆ˆ6F˜"Çs‚7V÷÷'íríÊ6∆ñ6≤Çê¢vRÊfñ∆¬Çr6G&gBr¬wVÁ6fVBrê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvˆ∆B÷Fñ∆ˆrríÁ6Ü˜rÇí"ê¢vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“‚7V÷÷'íríÊ6∆ñ6≤Çê¢vRÊv˜FÚÜ&6R≤r6Fˆ7V÷VÁCˆVFóC◊6V&6Çrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊr””“vFˆ7V÷VÁBr"ê¢WáV7BávRÊ∆ˆ6F˜"Çr6Fˆ7V÷VÁB∑&ˆ∆S◊7FGW5“rííÁFıˆ&U˜fó6ñ&∆RÇê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"""Çí”‚∂Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF◊Ví◊fñWu”¶Ê˜BÖ∂ÜñFFVÂ“íríÊñB¿¢Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇw6V&6ÇríÊñÊW'B¬VïfñWw2Ê7W'&VÁB¬Fˆ7V÷VÁBÁFóF∆U“"""í¬≤vFˆ7V÷VÁBr¬G'VR¬w6V&6Çr¬tFˆ7V÷VÁBu“ê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷Fˆ˜"◊6V∆V7E“rí¬r6Fˆ7V÷VÁBrê¢6V∆bÊ76W'Df«6RávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“ríÊWf«VFRÇvV√”ÊV¬Ê˜V‚ríê¢WáV7BávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“rííÁFıˆ&UˆÜñFFV‚Çê¢vRÊv˜FÚÜ&6R≤r6Fˆ2÷FVWrí26÷RFVfW'&VBfñWr¬'WBFÜRÊWvW7B&WVW7BñÊ6«VFW2g&v÷VÁ@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁf«VR””“r6Fˆ2÷FVWr"ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊Ví◊fñWr◊vóE“ríÊ6˜VÁBÇí¬ê¢VÊFñÊrÁ˜ÇvFˆ7V÷VÁBÊáF÷¬ríÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“wFWáBˆáF÷¬r¬&ˆGì÷fñ∆W5≤wfñWw2ˆFˆ7V÷VÁBÊáF÷¬u“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“vFˆ7V÷VÁBrbbFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊrbb67&ˆ∆≈ì„S"ê¢WáV7BávRÊ∆ˆ6F˜"Çr6Fˆ2÷FVWrííÁFıˆ&U˜fó6ñ&∆RÇê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊Ví◊fñWr◊vóE“ríÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'Dó4ÊˆÊRávRÊ∆ˆ6F˜"Çr6Fˆ7V÷VÁBríÊvWEˆGG&ñ'WFRÇv&ñ÷'W7íríê¢27F∆R6ˆ◊∆WFñˆ‚6ÊÊ˜B7FV¬7FófRfñWr¬óG2DÙ“˜"óG2VÁ6VÁBG&gB‡¢vRÊv˜FÚÜ&6R≤r6˜FÜW"rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊr””“v˜FÜW"r"ê¢vRÊv˜FÚÜ&6R≤r76V&6Çrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“w6V&6Çr"ê¢VÊFñÊrÁ˜Çv˜FÜW"ÊáF÷¬ríÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“wFWáBˆáF÷¬r¬&ˆGì÷fñ∆W5≤wfñWw2ˆ˜FÜW"ÊáF÷¬u“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr6˜FÜW"FV◊∆FRríÊÜ4GG&ñ'WFRÇvFF◊7&2rí"ê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇr6G&gBrí¬wVÁ6fVBrê¢6V∆bÊ76W'Df«6RávRÊ∆ˆ6F˜"Çr6ˆ∆B÷Fñ∆ˆrríÊWf«VFRÇvV√”ÊV¬Ê˜V‚ríê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷Fˆ˜"◊6V∆V7E“rí¬r76V&6Çrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊Ví◊fñWr◊vóE“ríÊ6˜VÁBÇí¬ê¢vRÊv˜FÚÜ&6R≤r6÷ó76ñÊrrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊr””“v÷ó76ñÊrr"ê¢VÊFñÊrÁ˜Çv÷ó76ñÊrÊáF÷¬ríÊgV∆fñ∆¬á7FGW3”CB¬6ˆÁFVÁE˜GóS“wFWáB˜∆ñ‚r¬&ˆGì“vÊ˜Bf˜VÊBrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“v÷ó76ñÊrrbbFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFF6WBÁVïfñWt∆ˆFñÊr"ê¢WáV7BávRÊ∆ˆ6F˜"Çr6÷ó76ñÊrrííÁFıˆÜfU˜FWáBÇ~(˚Çrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊Ví◊fñWr◊vóE“ríÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜7vóF6ÜñÊu˜fñWw5ˆ&6µˆÊEˆf˜'FÖˆFG5ˆÊı˜7Gñ∆U˜67&óEˆ6Áf5ˆñ÷vUˆñEˆ˜%ˆ∆ó7FVÊW"á6V∆bì†¢"".)õæ˚àÚ3cÉì¢¶ˆñÊVBfñWr∆VfW2FÜRFˆ7V÷VÁBvÜV‚Ê˜FÜW"6Ü˜w2ÜóG2«7Gñ∆S‚¬«67&óC‚¬6Áf2¬ñ÷vRÊBñG2vóFÇóBíÊB6ˆ÷W0¢&6≤2óBv2∆VgB¬óG267&óG2Ê˜B'V‚vñ„¢Fá&VR&˜VÊG2˜fW"FÜRfñWw2∆VfR	¯˙2óB7F'FVB¬FÜR6V6ˆÊBÊBFÜó&B&˜VÊG0¢6˜VÁBFÜR6÷RÜ∆ófR∆ó7FVÊW'2FˆÚ¬gFW"t2í¬76V7Fñˆ‚ˆbfñWrFÜBó2˜WBˆbFÜRFˆ7V÷VÁB7Fñ∆¬˜VÁ2óC≤	¯˙∆VfW2FˆÚ¬6¢ˆÊR∆÷ñ„‚ó2ˆ‚FÜRvR¬ÊBfñWrvÜ˜6R67&óG2&‚6ó26ÚÜFF◊Ví◊fñWr◊&‚¬3sC2í‚"" ¢FVbFˆ2ÜÊ÷Rì†¢ñ÷r“&FF¶ñ÷vR˜7fr∑Ü÷¬¬S477frÜ÷∆Á3“váGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7frrvñGFÉ“sÇrÜVñváC“sÇrÚS4R ¢&WGW&‚Übs¬Fˆ7GóRáF÷√„∆áF÷√„∆ÜVC„«FóF∆SÁ∂Ê÷RÁWW"Çó”¬˜FóF∆S„«7Gñ∆S‚7∂Ê÷W“÷&˜á∑∂˜WF∆ñÊS£7Ç6ˆ∆ñB&v"É¬"¬2ó◊”¬˜7Gñ∆S„¬ˆÜVC„∆&ˆGì„∆÷ñ„‚p¢bs«ñC“'∂Ê÷W“÷&˜Ç#Á∂Ê÷W”¬˜„∆6Áf2ñC“'∂Ê÷W“÷6Áf2"vñGFÉ“#Ç"ÜVñváC“#Ç#„¬ˆ6Áf3„∆ñ÷rñC“'∂Ê÷W“÷ñ÷r"«C“'∂Ê÷W“"7&3“'∂ñ÷w“#‚p¢bs∆ñÁWBñC“'∂Ê÷W“÷fñV∆B"&ñ÷∆&V√“'∂Ê÷W“#„¬ˆ÷ñ„„«67&óCÊFDWfVÁD∆ó7FVÊW"Ç'&W6ó¶R"¬Çì”Á∑∑◊“ì∂Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"Ç&∂WñF˜v‚"¬Çì”Á∑∑◊“ì≤p¢brÜv∆ˆ&≈FÜó2Á'VÁ3ÛÛ◊∑∑◊“íÁ∂Ê÷W”“á'VÁ2Á∂Ê÷W◊«√í≥∂Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ'∂Ê÷W“÷6Áf2"íÊvWD6ˆÁFWáBÇ#&B"íÊfñ∆≈&V7BÉ√√Ç√Çì¬˜67&óC‚p¢bs«67&óBGóS“&÷ˆGV∆R#ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ&„“ÜFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ&Á«¬""í≤'∂Ê÷W”≤#¬˜67&óC„¬ˆ&ˆGì„¬ˆáF÷√‚rê¢Ê÷W2“Çvr¬v"r¬v2rê¢vR“VíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“	˙{r¬G'W7FVEˆáF÷√“rr¬773◊VíÊ'VÊF∆VEˆ772Çíê¢vR“VíÊFE˜'BávR¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬∑“í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rrê¢vR“VíÊFE˜'BávR¬VíÊ6ˆ◊ˆÊVÁE˜'G2ÇwfñWw2r¬∑≤w6˜W&6Rs¢bw∂Á“ÊáF÷¬r¬vFˆ7V÷VÁBs¢Fˆ2Ü‚ó“f˜"‚ñ‚Ê÷W5“¬C“vñÊFWÇÊáF÷¬ríê¢6VÁ7W2“"""Çí”‚≤6ˆÁ7BñG2“≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂ñE“rï“Ê÷Ü‚”‚‚ÊñBì∞¢&WGW&‚∂Fˆ7V÷VÁBÁ67&óG2Ê∆VÊwFÇ¬Fˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çw7Gñ∆R∆∆ñÊµ∑&V«„◊7Gñ∆W6ÜVWE“ríÊ∆VÊwFÇ¬Fˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çv6Áf2ríÊ∆VÊwFÇ¿¢Fˆ7V÷VÁBÊñ÷vW2Ê∆VÊwFÇ¬ñG2Ê∆VÊwFÇ“ÊWr6WBÜñG2íÁ6ó¶R¬Fˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çv÷ñ‚ríÊ∆VÊwFÖ““"" ¢6WGF∆VB“""&Ê÷R”‚VïfñWw2Ê7W'&VÁB””“Ê÷RbbÜÊ÷R””“vÜˆ÷Rr«¬ÜFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ&‚«¬rríÊñÊ6«VFW2ÜÊ÷R≤s≤ríê¢bb≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví◊fñWu’∂ÜñFFVÂ“rï“ÊWfW'íáb”‚bÁVW'ï6V∆V7F˜"Çv6Áf2ríí"" ¢Fó&V7F˜'í“FV◊fñ∆RÊ÷∂GFV◊Çê¢ÖFÇÜFó&V7F˜'ííÚvñÊFWÇÊáF÷¬ríÁw&óFU˜FWáBávR¬VÊ6ˆFñÊs“wWFb”Çrê¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢6G“vRÊ6ˆÁFWáBÊÊWuˆ6G˜6W76ñˆ‚ávRê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê†¢FVbfó6óBÜÊ÷Rì†¢vRÊWf«VFRÇvÊ÷R”‚≤∆ˆ6Fñˆ‚ÊÜ6Ç“Ê÷R“r¬Ê÷Rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übrá∑6WGF∆VG“íá∂ß6ˆ‚ÊGV◊2ÜÊ÷Ró“írê¢6GÁ6VÊBÇtÜV&ˆfñ∆W"Ê6ˆ∆∆V7Dv&&vRrê¢vRÁvóEˆf˜%˜Fñ÷V˜WBÉSê¢6GÁ6VÊBÇtÜV&ˆfñ∆W"Ê6ˆ∆∆V7Dv&&vRrê¢&WGW&‚vRÊWf«VFRÜ6VÁ7W2í¬6GÁ6VÊBÇt÷V÷˜'íÊvWDDÙ‘6˜VÁFW'2rï≤vß4WfVÁD∆ó7FVÊW'2u–†¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆñÊFWÇÊáF÷¬rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚v∆ˆ&≈FÜó2ÁVïfñWw2bbVïfñWw2Ê7W'&VÁB””“&Üˆ÷R"rê¢7F'B“vRÊWf«VFRÜ6VÁ7W2ê¢&˜VÊG2“µ–¢f˜"GW&‚ñ‚&ÊvRÉ2ì†¢&˜VÊG2ÊVÊBá∂Ê÷S¢fó6óBÜÊ÷Ríf˜"Ê÷Rñ‚Ç¶Ê÷W2¬vÜˆ÷Rró“ê¢ñbGW&‚”“†¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vr"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übrá∑6WGF∆VG“íÇ&"írê¢vRÊfñ∆¬Çr6÷fñV∆Br¬v∂WBrê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“v"r"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übrá∑6WGF∆VG“íÇ&""írê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"Çí”‚∂Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷6Áf2rí¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷ñ÷rrí¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷fñV∆Brï“"í¿¢¥ÊˆÊR¬ÊˆÊR¬ÊˆÊU“í2	˙{íFÜRfñWrFÜB∆VgBFˆˆ≤óG26Áf2¬ñ÷vRÊBfñV∆G2∆ˆÊp¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“v÷&˜Çr"í276V7Fñˆ‚ˆbfñWr˜WBˆbFÜRFˆ7V÷VÁB˜VÁ2ó@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übrá∑6WGF∆VG“íÇ&"írê¢f˜"GW&‚ñ‚&˜VÊG3†¢6V∆bÊ76W'DWV¬áGW&Â≤vÜˆ÷Ru’≥“¬7F'Bí2	¯˙2óB7F'FVC¢Ê˜FÜñÊrfñWr'&˜VváB7Fó0¢f˜"Ê÷Rñ‚Ê÷W3†¢6V∆bÊ76W'DWV¬áGW&Â∂Ê÷U’≥’≥E“¬¬Ê÷Rí2	¯iBÊÚñBGvñ6P¢6V∆bÊ76W'DWV¬áGW&Â∂Ê÷U’≥’≥U“¬¬Ê÷Rí2	¯˙˜WBFˆÛ¢ˆÊR∆÷ñ„‚Ç3sC2ê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇvÊ÷R”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷RíÊÜ4GG&ñ'WFRÇ&FF◊Ví◊fñWr◊&‚"ír¬Ê÷Rí¬Ê÷Rê¢6V∆bÊ76W'DWV¬á∂„¢2f˜"‚¬Ü2¬Úíñ‚&˜VÊG5≥“ÊóFV◊2Çó“¬∂„¢2f˜"‚¬Ü2¬Úíñ‚&˜VÊG5≥“ÊóFV◊2Çó“í2ÊÚ«7Gñ∆S‚Û«67&óC‚ñ∆W2W¬g&ˆ“FÜRfó'7B&˜VÊ@¢6V∆bÊ76W'DWV¬á&˜VÊG5≥“¬&˜VÊG5≥%“í2	˘HFÜR6÷R6˜VÁG2vñ‚¬∆ófR∆ó7FVÊW'2ñÊ6«VFV@¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vr"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Übrá∑6WGF∆VG“íÇ&"írê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"Çí”‚∑'VÁ2¬Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ&‚¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷fñV∆BríÁf«VR¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷6Áf2ríÊvWD6ˆÁFWáBÇs&BríÊvWDñ÷vTFFÉB¬B¬¬íÊFF≥5“¬vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv÷&˜ÇrííÊ˜WF∆ñÊT6ˆ∆˜%“"í¿¢∑≤vs¢¬v"s¢¬v2s¢“¬v∂#∂3≤r¬v∂WBr¬#SR¬w&v"É¬"¬2íu“í2)õæ˚àÚ&WW6VC¢67&óG2&‚ˆÊ6R¬óG2fñV∆B¬G&vñÊrÊB7Gñ∆R∂W@¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆ¶ˆñÊVE˜fñWu˜&W6W'fW5ˆÊW7FVEˆg&÷Uˆ77á6V∆bì†¢""$&V¬ÊW7FVBFˆ7V÷VÁBVÊf˜&6W2óG2ˆ∆ñ7ígFW"FÜRfñWró2÷˜VÁFVB‚"" ¢&V÷˜FR“&áGG3¢ÚˆWÜ◊∆RÊñÁf∆ñB˜7v"÷77◊&ˆ&RÁ7fr ¢ˆ∆ñ7í“s∆÷WFáGG÷WVóc“$6ˆÁFVÁB’6V7W&óGí’ˆ∆ñ7í"6ˆÁFVÁC“&FVfV«B◊7&2¬vÊˆÊU¬s≤ñ÷r◊7&2FF¢#‚p¢ñ÷vR“bs∆ñ÷rñC“'&ˆ&R"7&3“'∑&V÷˜FW“"«C“'&ˆ&R#‚p¢2G'W7FVB6ˆÁ7V÷W"6˜W&6R‚FÜR¶ˆñÊVB◊fñWr'Vñ∆FW"◊W7BÊ˜B7G&óFÜP¢2∆óFW&¬÷WFñ‚FÜRñÊ∆ñÊR÷ˆGV∆RFÜB6ˆÁ7G'V7G2FÜR&WfñWr‡¢6˜W&6R“Çs¬Fˆ7GóRáF÷√„∆áF÷√„∆ÜVC„«FóF∆S‰ÊW7FVB&WfñWs¬˜FóF∆S„¬ˆÜVC„∆&ˆGì‚p¢s∆ñg&÷RñC“'&WfñWr"6ÊF&˜É“&∆∆˜r◊6÷R÷˜&ñvñ‚#„¬ˆñg&÷S‚p¢s∆ñg&÷RñC“&6ˆÁG&ˆ¬"6ÊF&˜É“&∆∆˜r◊6÷R÷˜&ñvñ‚#„¬ˆñg&÷S‚p¢s«67&óBGóS“&÷ˆGV∆R#Ê6ˆÁ7B&WfñWr“Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ'&WfñWr"ì≤p¢w&WfñWrÁ7&6Fˆ2“r≤%«Éc"≤s¬Fˆ7GóRáF÷√‚r≤ˆ∆ñ7í≤ñ÷vR≤%«Éc"≤s≤p¢vFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&6ˆÁG&ˆ¬"íÁ7&6Fˆ2“r≤%«Éc"≤s¬Fˆ7GóRáF÷√‚r≤ñ÷vR≤%«Éc"∞¢s≥¬˜67&óC„¬ˆ&ˆGì„¬ˆáF÷√‚rê¢vUˆáF÷¬“VíÊFE˜'BáVíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“$Ü˜7B"¬G'W7FVEˆáF÷√“""í¿¢VíÊ6ˆ◊ˆÊVÁE˜'G2Ç'fñWw2"¬∑≤'6˜W&6R#¢&ÊW7FVBÊáF÷¬"¬&Fˆ7V÷VÁB#¢6˜W&6W’“¬C“&ñÊFWÇÊáF÷¬"íê¢vóFÇ6W'fU˜vW2á≤&ñÊFWÇÊáF÷¬#¢vUˆáF÷«“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢6∂VB“µ–¢FVb&W7ˆÊBá&˜WFRì†¢6∂VBÊVÊBá&˜WFRÁ&WVW7BÁW&¬ê¢&˜WFRÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“&ñ÷vR˜7fr∑Ü÷¬"¿¢&ˆGì“s«7frÜ÷∆Á3“&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7fr"vñGFÉ“#"ÜVñváC“#"Û‚rê¢vRÁ&˜WFRá&V÷˜FR¬&W7ˆÊBê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆñÊFWÇÊáF÷¬6ÊW7FVB"ê¢&WfñWr“vRÊg&÷Uˆ∆ˆ6F˜"Ç"7&WfñWr"ê¢6ˆÁG&ˆ¬“vRÊg&÷Uˆ∆ˆ6F˜"Ç"66ˆÁG&ˆ¬"ê¢WáV7BÜ6ˆÁG&ˆ¬Ê∆ˆ6F˜"Ç"7&ˆ&R"ííÁFıˆÜfUˆß5˜&˜W'GíÇ&ÊGW&≈vñGFÇ"¬ê¢6V∆bÊ76W'Dñ‚Ç&FVfV«B◊7&2vÊˆÊRr"¬&WfñWrÊ∆ˆ6F˜"Çv÷WF∂áGG÷WVóc“$6ˆÁFVÁB’6V7W&óGí’ˆ∆ñ7í%“ríÊvWEˆGG&ñ'WFRÇ&6ˆÁFVÁB"íê¢WáV7Bá&WfñWrÊ∆ˆ6F˜"Ç"7&ˆ&R"ííÁFıˆÜfUˆß5˜&˜W'GíÇ&6ˆ◊∆WFR"¬G'VRê¢6V∆bÊ76W'DWV¬á&WfñWrÊ∆ˆ6F˜"Ç"7&ˆ&R"íÊWf«VFRÇ&ñ÷vR”‚ñ÷vRÊÊGW&≈vñGFÇ"í¬ê¢6V∆bÊ76W'DWV¬Ü6∂VB¬∑&V÷˜FU“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆ˜fñWu˜vÜ˜6UˆÊW7FVEˆg&÷U˜&V∆ˆG5ˆ∆VfW5˜FÜUˆFˆ7V÷VÁBá6V∆bì†¢"".)õæ˚àÚ3sc3¢¶ˆñÊVBfñWrÜˆ∆FñÊrÊW7FVBg&÷R7Fó2ñ‚FÜRFˆ7V÷VÁBáFÜRg&÷Rv˜V∆B&V∆ˆBí¬VÊ∆W72FÜRg&÷R6ó0¢FF◊Ví◊&V∆ˆG3¢FÜV‚FÜRfñWr∆VfW2vÜV‚Ê˜FÜW"6Ü˜w2ÜóG2ñG2vóFÇóBíÊBóG2g&÷R∆ˆG2vñ‚vÜV‚óB6ˆ÷W2&6≤‚"" ¢FVbFˆ2ÜÊ÷R¬&V∆ˆG2ì†¢÷&≤“"FF◊Ví◊&V∆ˆG2"ñb&V∆ˆG2V«6R" ¢&WGW&‚Übs¬Fˆ7GóRáF÷√„∆áF÷√„∆ÜVC„«FóF∆SÁ∂Ê÷W”¬˜FóF∆S„¬ˆÜVC„∆&ˆGì„∆÷ñ„„«ñC“'∂Ê÷W“÷&˜Ç#Á∂Ê÷W”¬˜‚p¢bs∆ñg&÷RñC“'∂Ê÷W“÷g&÷R'∂÷&∑“6ÊF&˜É“&∆∆˜r◊6÷R÷˜&ñvñ‚"7&6Fˆ3“"f«C∑fwC∑∂Ê÷W“#„¬ˆñg&÷S„¬ˆ÷ñ„„¬ˆ&ˆGì„¬ˆáF÷√‚rê¢vUˆáF÷¬“VíÊFE˜'BáVíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“/	˙{"¬G'W7FVEˆáF÷√“""¬773◊VíÊ'VÊF∆VEˆ772Çíí¿¢VíÊ6ˆ◊ˆÊVÁE˜'G2Ç'fñWw2"¬∑≤'6˜W&6R#¢&∆ófRÊáF÷¬"¬&Fˆ7V÷VÁB#¢Fˆ2Ç&∆ófR"¬G'VRó“¿¢≤'6˜W&6R#¢&∂WBÊáF÷¬"¬&Fˆ7V÷VÁB#¢Fˆ2Ç&∂WB"¬f«6Ró’“¬C“&ñÊFWÇÊáF÷¬"íê¢∆ˆFVB“""&Ê÷R”‚≤6ˆÁ7Bb“Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷R≤r÷g&÷Rrì≤&WGW&‚VïfñWw2Ê7W'&VÁB””“Ê÷P¢bbcÚÊ6ˆÁFVÁDFˆ7V÷VÁCÚÁ&VGï7FFR””“v6ˆ◊∆WFRrbbbÊ6ˆÁFVÁDFˆ7V÷VÁBÊ&ˆGìÚÁFWáD6ˆÁFVÁB””“Ê÷R“"" ¢vóFÇ6W'fU˜vW2á≤&ñÊFWÇÊáF÷¬#¢vUˆáF÷«“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆñÊFWÇÊáF÷¬6∆ófR"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üb"á∂∆ˆFVG“íÇv∆ófRrí"ê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∆ófR÷g&÷RríÊ6ˆÁFVÁEvñÊF˜rÁ6VV‚“"í2	¯˚rvˆÊRˆÊ6RFÜRg&÷R∆ˆG2vñ‡¢f˜"Ê÷Rñ‚Ç&∂WB"¬&Üˆ÷R"ì†¢vRÊWf«VFRÇ&Ê÷R”‚≤∆ˆ6Fñˆ‚ÊÜ6Ç“Ê÷R“"¬Ê÷Rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Ê÷R”‚VïfñWw2Ê7W'&VÁB””“Ê÷RbbFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜÊ÷RíÊÜñFFV‚"¬&s÷Ê÷Rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∆ófRríÊ6Üñ∆DÊˆFW2Ê∆VÊwFÇ"í2	˙{í∆VgB¬óG2g&÷RvóFÇó@¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ"Çí”‚∂Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∆ófR÷&˜Çrí¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∆ófR÷g&÷Rrï“"í¬¥ÊˆÊR¬ÊˆÊU“ê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇ"Çí”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∂WB÷g&÷Rrí"íí2	˘k¬g&÷RFÜBv˜V∆BˆÊ«í&V∆ˆC¢7Fó0¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“v∆ófRr"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Üb"á∂∆ˆFVG“íÇv∆ófRríbbFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∆ófR÷g&÷RríÊ6ˆÁFVÁEvñÊF˜rÁ6VV‚"í2(jû˚àÚ&6≤¬∆ˆFVBvñ‡¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜∆ñÂ˜6V7FñˆÁ5˜7vóF6Ö˜vóFÖ˜fñWw5ˆß5ˆÊE˜FÜVó%˜F'5ˆfˆ∆∆˜rá6V∆bì†¢""/	˘x.˚àÚˆÊRvíFÚ7vóF6ÇfñWw3¢fñWu˜F'2≤«6V7Fñˆ‚ñBFF◊Ví◊fñWs‚≤fñWw2Êß2ÜÊÚÊfñvFñˆ‚Êß2í‚FÜRfó'7B6V7Fñˆ‚6Ü˜w2¿¢F"˜VÁ2óG2fñWrÊBó2÷&∂VB&ñ÷7W'&VÁB¬76V7Fñˆ‚ñÁ6ñFRfñWr˜VÁ2óB¬‚VÊ∂Ê˜v‚Ü6Ç∂VW2FÜR˜V‚fñWrÜvP¢˜VÊVBBˆÊR6Ü˜w2FÜRfó'7Bí¬FF◊FóF∆P¢Ê÷W2FÜRvRˆÊ«ívÜW&R6V7Fñˆ‚Ü2ˆÊR‚÷ˆ&ñ∆R”3ì'ÉÉÊBFW6∑F˜”CCÉìC≤5t%Ùtîe2∂VW26ˆ◊ˆÊVÁB◊fñWr◊F'2ÊvñbáFÜRÜˆÊRí‚"" ¢Fó&V7F˜'í“FV◊fñ∆RÊ÷∂GFV◊Çê¢ÖFÇÜFó&V7F˜'ííÚvß2ríÊ÷∂Fó"Çê¢ÖFÇÜFó&V7F˜'ííÚvß2rÚwfñWw2Êß2ríÁw&óFU˜FWáBáVíÊß5˜6˜W&6RÇwfñWw2Êß2rí¬VÊ6ˆFñÊs“wWFb”Çrê¢&ˆGí“áVíÁfñWu˜F'2ÇÇÇwVWVRr¬	˘:RVWVRrí¬ÇvFˆÊRr¬~)»RFˆÊRrí¬Çw'V∆W2r¬	˘8Ú'V∆W2rííê¢≤s«6V7Fñˆ‚ñC“'VWVR"FF◊Ví◊fñWs„∆É#Ô	˘:S¬ˆÉ#„«ñC“'VWVR◊FWáB#Ê˜V‚óFV◊3¬˜„¬˜6V7Fñˆ„‚p¢≤s«6V7Fñˆ‚ñC“&FˆÊR"FF◊Ví◊fñWrÜñFFV„„∆É#Ó)»S¬ˆÉ#„«ñC“&FVW#ÊfñÊó6ÜVC¬˜„¬˜6V7Fñˆ„‚p¢≤s«6V7Fñˆ‚ñC“''V∆W2"FF◊Ví◊fñWrFF◊FóF∆S“/	˘8Ú'V∆W2"ÜñFFV„„∆É#Ô	˘8Û¬ˆÉ#„¬˜6V7Fñˆ„‚rê¢vUˆáF÷¬“VíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“	˘8≤&ˆ&Br¬G'W7FVEˆáF÷√÷&ˆGí¬773◊VíÊ'VÊF∆VEˆ772Çí¬67&óG3◊VíÁ6Ü&VE˜67&óG2Çr‚r¬Ê÷W3“ÇwfñWw2Êß2r¬ííê¢6V∆bÊ76W'DÊ˜Dñ‚ÇvÊfñvFñˆ‚Êß2r¬vUˆáF÷¬ê¢ÖFÇÜFó&V7F˜'ííÚvñÊFWÇÊáF÷¬ríÁw&óFU˜FWáBávUˆáF÷¬¬VÊ6ˆFñÊs“wWFb”Çrê¢6Ü˜v‚“"Çí”‚≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví◊fñWu“rï“Êfñ«FW"áb”‚bÊÜñFFV‚íÊ÷áb”‚bÊñBí ¢7W'&VÁB“"Çí”‚≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂&ñ÷7W'&VÁC◊vU“rï“Ê÷Ü‚”‚‚ÊFF6WBÁVîÊbí ¢g&÷W2“µ–¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"∆&V¬¬6ó¶Rñ‚ÇÇv÷ˆ&ñ∆R”3ì'ÉÉr¬≤wvñGFÇs¢3ì"¬vÜVñváBs¢É“í¬ÇvFW6∑F˜”CCÉìBr¬≤wvñGFÇs¢CC¬vÜVñváBs¢ìG“íì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊6ó¶Rê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆñÊFWÇÊáF÷¬rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚v∆ˆ&≈FÜó2ÁVïfñWw2"ê¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢6V∆bÊ76W'DWV¬ÇávRÊWf«VFRá6Ü˜v‚í¬vRÊWf«VFRÜ7W'&VÁBí¬vRÁFóF∆RÇíí¬Ö≤wVWVRu“¬≤wVWVRu“¬	˘8≤&ˆ&Brí¬∆&V¬ê¢6“ÊÜˆ∆BÉ#Cê¢vRÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S“~)»RFˆÊRríÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvFˆÊRríÊÜñFFV‚"ê¢6V∆bÊ76W'DWV¬ÇávRÊWf«VFRá6Ü˜v‚í¬vRÊWf«VFRÜ7W'&VÁBí¬vRÁFóF∆RÇíí¬Ö≤vFˆÊRu“¬≤vFˆÊRu“¬	˘8≤&ˆ&Brí¬∆&V¬ê¢6“ÊÜˆ∆BÉ#Cê¢vRÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S“	˘8Ú'V∆W2ríÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÁFóF∆R””“	˘8Ú'V∆W2r"í2	¯˚~˚àÚFF◊FóF∆RÊ÷W2FÜRvP¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ7W'&VÁBí¬≤w'V∆W2u“¬∆&V¬ê¢6“ÊÜˆ∆BÉ#Cê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vFVWr"í276V7Fñˆ‚˜VÁ2FÜRfñWrFÜBÜˆ∆G2ó@¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvFˆÊRríÊÜñFFV‚"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÜ7W'&VÁBí¬≤vFˆÊRu“¬∆&V¬ê¢vRÊWf«VFRÇ&∆ˆ6Fñˆ‚ÊÜ6Ç“vÊ˜vÜW&Rr"í2‚VÊ∂Ê˜v‚Ü6Ç∂VW2FÜR˜V‚fñWp¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6Ü˜v‚í¬≤vFˆÊRu“¬∆&V¬ê¢vRÊv˜FÚÇv&˜WC¶&∆Ê≤rê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆñÊFWÇÊáF÷¬6Ê˜vÜW&Rrí2(jû˚àÚ˜VÊVBB‚VÊ∂Ê˜v‚Ü6É¢FÜRfó'7B6V7Fñˆ‡¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç"Çí”‚v∆ˆ&≈FÜó2ÁVïfñWw2"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6Ü˜v‚í¬≤wVWVRu“¬∆&V¬ê¢6“ÊÜˆ∆BÉ#Cê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇrí¬6ó¶U≤wvñGFÇu“¬∆&V¬ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“¬∆&V¬ê¢g&÷W2“g&÷W2˜"6“Á6Ü˜G22	¯ÈÓ˚àÚFÜRÜˆÊRw2'V‡¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜg&÷W2ê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤v6ˆ◊ˆÊVÁB◊fñWr◊F'2u“ï≤v6ˆ◊ˆÊVÁB◊fñWr◊F'2u“Áw&óFUˆ'óFW2Üvñbê†¢FVbFW7Eˆw&˜WVE˜F'5˜7vóF6Ö˜FÜUˆVÁFó&U˜fñWuˆÊEˆóG5ˆÜVFW%˜VÊFW%ˆˆÊUˆFˆ˜%ˆFW7FñÊFñˆ‚á6V∆bì†¢6˜W&6R“∞¢&Fˆ7V÷VÁB#¢#∆÷ñ„„«FWáF&VñC“vG&gBsÓXÈ˛zãÛ¬˜FWáF&V„¬ˆ÷ñ„‚"≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBÄ¢≤'vUˆf˜&÷G2#¢µ“¬'6fR#¢∑≤&∆&V¬#¢%v˜&B"¬&∂Wí#¢&Fˆ7Ç"¬&ÊFófR#¢G'VW’◊“í¿¢&6ˆÁfW'B#¢#∆÷ñ„„«ñC“v6ˆÁfW'FVBs‰ÖD‘ŒZHûh˘≥¬˜„¬ˆ÷ñ„‚"≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBÄ¢≤'vUˆf˜&÷G2#¢µ“¬'6fR#¢∑≤&∆&V¬#¢$ÖD‘¬"¬&∂Wí#¢&áF÷¬"¬&ÊFófR#¢G'VW’◊“í¿¢&ñ÷vR#¢#∆÷ñ„„«ñC“v6Áf2sÓyKæX8Û¬˜„¬ˆ÷ñ„‚"≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBÄ¢≤'vUˆf˜&÷G2#¢µ“¬'6fR#¢∑≤&∆&V¬#¢%‰r"¬&∂Wí#¢'Êr"¬&ÊFófR#¢G'VW’◊“í¿¢&vñb#¢#∆÷ñ„„«ñC“vÊñ÷Fñˆ‚s‰tîc¬˜„¬ˆ÷ñ„‚"≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBÄ¢≤'vUˆf˜&÷G2#¢µ“¬'6fR#¢∑≤&∆&V¬#¢$tîb"¬&∂Wí#¢&vñb"¬&ÊFófR#¢G'VW’◊“í¿¢&÷#¢#∆÷ñ„„«ñC“v÷÷6ˆÁFVÁBsÓYÀYª3¬˜„¬ˆ÷ñ„‚"¿¢–¢fñWw2“∑≤'6˜W&6R#¢b"7∂Ê÷W“"¬&Ê÷R#¢Ê÷R¬&Fˆ7V÷VÁB#¢áF÷¬¬'FóF∆R#¢Ê÷R¬&g&÷VB#¢Ê÷R”“&vñb'–¢f˜"Ê÷R¬áF÷¬ñ‚6˜W&6RÊóFV◊2Çï–¢Fˆ˜"“≤'66ÜV÷#¢Ví‰DÙı%ı44ÑT‘¬&≤#¢¬'vW2#¢∞¢≤&V÷ˆ¶í#¢/	¯˙"¬&∆&V¬#¢$Üˆ÷R"¬&á&Vb#¢"‚ˆñÊFWÇÊáF÷¬6Üˆ÷R'“¿¢≤&V÷ˆ¶í#¢/	˘9“"¬&∆&V¬#¢$Fˆ7V÷VÁB"¬&á&Vb#¢"‚ˆñÊFWÇÊáF÷¬6Fˆ7V÷VÁB'“¿¢≤&V÷ˆ¶í#¢/	˘kŒ˚àÚ"¬&∆&V¬#¢$ñ÷vR"¬&á&Vb#¢"‚ˆñÊFWÇÊáF÷¬6ñ÷vR'“¿¢≤&V÷ˆ¶í#¢/	˘8“"¬&∆&V¬#¢$÷"¬&á&Vb#¢"‚ˆñÊFWÇÊáF÷¬6÷'’◊–¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáFóF∆S“$w&˜WVBv˜&∑6Ü˜2"¬G'W7FVEˆáF÷√“""¬773◊VíÊ'VÊF∆VEˆ772Çíê¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&Fˆ˜""¬Fˆ˜"¬fˆ˜C’G'VRí¬66˜S“"ÁVí÷Fˆ˜"÷fˆ˜B"ê¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬VíÊ6á&ˆ÷UˆÜ˜7FñÊrá≤'vUˆf˜&÷G2#¢µ◊“¬fñWw3◊6˜W&6Ríí¬C“'F˜"ê¢'Vñ«B“VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç'fñWw2"¬fñWw2¬C“&ñÊFWÇÊáF÷¬"¿¢w&˜W3’≤Ç&Fˆ7V÷VÁB"¬&6ˆÁfW'B"í¬Ç&ñ÷vR"¬&vñb"ï“¿¢Üˆ÷S◊≤&VÁG'ï˜FóF∆W2#¢≤&Fˆ7V÷VÁB#¢$Fˆ7V÷VÁBv˜&∑6Ü˜"¬&ñ÷vR#¢$ñ÷vRv˜&∑6Ü˜'◊“íê¢vóFÇ6W'fU˜vW2á≤&ñÊFWÇÊáF÷¬#¢'Vñ«G“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ÉCá“ê¢W'&˜'2“µ–¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆñÊFWÇÊáF÷¬6Üˆ÷R"ê¢vRÁvóEˆf˜%˜6V∆V7F˜"Ç"6Fˆ˜%∂FF÷Fˆ˜%˜&VGï“"ê¢Üˆ÷R“vRÊ∆ˆ6F˜"Ç"6Üˆ÷RÁVí◊fñWr÷ñÊFWÇ"ê¢6V∆bÊ76W'DWV¬ÜÜˆ÷RÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”Â∂ÊvWDGG&ñ'WFRÇvá&Vbrí∆ÁFWáD6ˆÁFVÁE“í"í¿¢µ≤"6Fˆ7V÷VÁB"¬$Fˆ7V÷VÁBv˜&∑6Ü˜%“¬≤"6ñ÷vR"¬$ñ÷vRv˜&∑6Ü˜%“¬≤"6÷"¬&÷%’“ê¢Üˆ÷RÊfó'7BÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&v∆ˆ&≈FÜó2ÁVïfñWw3ÚÊ7W'&VÁB””“vFˆ7V÷VÁBr"ê¢F'2“vRÊ∆ˆ6F˜"Çu∂FF◊Ví◊fñWr÷w&˜W”ßfó6ñ&∆Rrê¢6fR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“∂FF÷6á&ˆ÷R÷7FñˆÂ“rê¢6V∆bÊ76W'DWV¬áF'2ÊvWEˆGG&ñ'WFRÇ&FF◊Ví◊fñWr÷w&˜W"í¬&Fˆ7V÷VÁB"ê¢6V∆bÊ76W'DWV¬á6fRÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”ÊÊFF6WBÊ6á&ˆ÷T7Fñˆ‚í"í¬≤&Fˆ7Ç%“ê¢vRÊ∆ˆ6F˜"Ç"6G&gB"íÊfñ∆¬Ç.ZHûiªNKä“"ê¢2	˙z“3ÉÉ¢	˘+‚∆VgB˜V‚¬óG2v˜&G2ÊB˜˜fW"˜WG6ñFRFÜRfñWw2FÚÊ˜B˜WF∆ófR&˜WFR6ÜÊvP¢÷VÁR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“rê¢÷VÁRÊ∆ˆ6F˜"Ç#‚7V÷÷'í"íÊ6∆ñ6≤Çê¢vRÊWf«VFRÇ"""Çí”‚∂Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊6fR◊6ñE“ríÁFWáD6ˆÁFVÁB“~(˚2	˘“s∞¢6ˆÁ7B6&B“ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvFóbrí¬∂ñC¢w7G&ír¬˜˜fW#¢v÷ÁV¬r¬FWáD6ˆÁFVÁC¢	¯8Úw“ì∞¢Fˆ7V÷VÁBÊ&ˆGíÊVÊBÜ6&Bì≤6&BÁ6Ü˜u˜˜fW"Çó“"""ê¢6V∆bÊ76W'EG'VRÜ÷VÁRÊWf«VFRÇ&B”‚BÊ˜V‚"íÊBvRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇw7G&íríÊ÷F6ÜW2Çsß˜˜fW"÷˜V‚rí"íê¢vRÊ∆ˆ6F˜"Çu∂FF◊Ví÷Êc“&6ˆÁfW'B%“ríÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“v6ˆÁfW'Br"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ""%∂Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS◊6fU“ríÊ˜V‚¿¢Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF◊6fR◊6ñE“ríÁFWáD6ˆÁFVÁB¬Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇw7G&íríÊ÷F6ÜW2Çsß˜˜fW"÷˜V‚rï“"""í¬¥f«6R¬""¬f«6U“ê¢6V∆bÊ76W'EG'VRávRÊ∆ˆ6F˜"Ç"66ˆÁfW'FVB"íÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'Df«6RávRÊ∆ˆ6F˜"Ç"6G&gB"íÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'DWV¬á6fRÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”ÊÊFF6WBÊ6á&ˆ÷T7Fñˆ‚í"í¬≤&áF÷¬%“ê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇ"6Fˆ˜"◊6V∆V7B"í¬"‚ˆñÊFWÇÊáF÷¬6Fˆ7V÷VÁB"ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊Ví÷Êc“&6ˆÁfW'B%“ríÊvWEˆGG&ñ'WFRÇ&&ñ÷7W'&VÁB"í¬'vR"ê¢vRÊ∆ˆ6F˜"Çu∂FF◊Ví÷Êc“&Fˆ7V÷VÁB%“ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Ç"6G&gB"íÊñÁWE˜f«VRÇí¬.ZHûiªNKä“"ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6Fˆ˜"◊6V∆V7B"¬"‚ˆñÊFWÇÊáF÷¬6ñ÷vR"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“vñ÷vRr"ê¢6V∆bÊ76W'DWV¬áF'2ÊvWEˆGG&ñ'WFRÇ&FF◊Ví◊fñWr÷w&˜W"í¬&ñ÷vR"ê¢6V∆bÊ76W'DWV¬á6fRÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”ÊÊFF6WBÊ6á&ˆ÷T7Fñˆ‚í"í¬≤'Êr%“ê¢÷VÁRÊ∆ˆ6F˜"Ç#‚7V÷÷'í"íÊ6∆ñ6≤Çí2	˘+‚˜V‚ˆ‚6ñ÷vR¬FÜV‚FÜRg&÷VB6vñ`¢vRÊ∆ˆ6F˜"Çu∂FF◊Ví÷Êc“&vñb%“ríÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“vvñbr"ê¢6V∆bÊ76W'Df«6RÜ÷VÁRÊWf«VFRÇ&B”‚BÊ˜V‚"íê¢6V∆bÊ76W'DÊ˜Dñ‚Ç'Êr"¬6fRÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”ÊÊFF6WBÊ6á&ˆ÷T7Fñˆ‚í"íí2vÜñ∆RóG2g&÷R∆ˆG2Fˆ¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“vvñbrbbFˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„÷vñe“rí"ê¢6V∆bÊ76W'DWV¬á6fRÊWf«VFUˆ∆¬Ç'&˜w2”‚&˜w2Ê÷Ü”ÊÊFF6WBÊ6á&ˆ÷T7Fñˆ‚í"í¬≤&vñb%“í2óG2˜v‚VÁG&ñW2ˆÊ«ê¢6V∆bÊ76W'EG'VRávRÊg&÷Uˆ∆ˆ6F˜"Ç"6vñbñg&÷R"íÊ∆ˆ6F˜"Ç"6Êñ÷Fñˆ‚"íÊó5˜fó6ñ&∆RÇíê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇ"6Fˆ˜"◊6V∆V7B"í¬"‚ˆñÊFWÇÊáF÷¬6ñ÷vR"ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6Fˆ˜"◊6V∆V7B"¬"‚ˆñÊFWÇÊáF÷¬6÷"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'VïfñWw2Ê7W'&VÁB””“v÷r"ê¢6V∆bÊ76W'DWV¬áF'2Ê6˜VÁBÇí¬ê¢6V∆bÊ76W'DWV¬á6fRÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ"í¬vñGFÇê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆV6Ö˜fñWuˆˆeˆ˜67&VVÂˆ'&ñÊw5ˆóG5˜&˜w5ˆÊEˆóG5ˆ∂Wó5ˆvı˜FıˆóBá6V∆bì†¢""/	˙{67&VV‚ˆbGvÚfñWw3¢ÊV¬ˆbóG2˜v‚ÊBg&÷VB‚V6ÇFV6∆&W2óG2&˜w2Ü6á&ˆ÷U˜&˜w5˜67&óBì≤FÜR6á&ˆ÷R∆6W0¢FÜR6Ü˜v‚ˆÊRw2ñ‚)©û˚àÚÊB(∫ÚÜ6á&ˆ÷UˆÜ˜7FñÊrí¬6VÊG2óG2∂Wó2FÚFÜBfñWráFÜRg&÷Rw2Fˆ7V÷VÁBf˜"FÜRí¬ÊBÜñFW2vÜ@¢FÜWí7FÊBñ‚f˜"FÜW&S≤FÜRvRw2˜v‚FV6∆&Fñˆ‚Üˆ∆G2Fá&˜VvÜ˜WB‚"" ¢7GVFñÚ“Ç#¬Fˆ7GóRáF÷√„∆áF÷√„∆ÜVC„∆÷WFáGG÷WVóc“t6ˆÁFVÁB’6V7W&óGí’ˆ∆ñ7ír6ˆÁFVÁC’¬'7Gñ∆R◊7&2w6V∆bu¬#„¬ˆÜVC„∆&ˆGì‚"2	˘∫˚àÚ7GVFñÚw255¢ÊÚñÊ∆ñÊR7Gñ∆P¢#∆ÜVFW"ñC“w7GVFñÚ÷ÜVBsÔ	¯˙“˜v‚&#¬ˆÜVFW#„∆÷ñ„Á7GVFñÚ∆'WGFˆ‚ñC“v˜v‚÷∆&V«2rFF◊Ví÷∆&V«2◊7vóF6ÉÔ	˘+≥¬ˆ'WGFˆ„„¬ˆ÷ñ„‚ ¢≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤w67&VV‚s¢∑≤v∆&V¬s¢	˘8≤8+~8*~8:æ89Rr¬v∂Wís¢w6ÜV∆bw’“¬w&W∆6W2s¢r77GVFñÚ÷ÜVBw“ê¢≤#«67&óCÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷S“vw&VV‚s∂Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R÷7Fñˆ‚r∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊÜV&C÷RÊFWFñ¬Ê∂Wó“ì¬˜67&óC„¬ˆ&ˆGì„¬ˆáF÷√‚"ê¢Ê˜FW2“Çs∆'WGFˆ‚ñC“&˜v‚÷∆ñ˜WB#Ô	˘H¬ˆ'WGFˆ„„∆'WGFˆ‚FF◊Ví÷∆&V«2◊7vóF6ÉÔ	˘+≥¬ˆ'WGFˆ„‚r2óG2˜v‚	˘+≤&˜r¬FV6∆&VC¢ˆÊR&˜r¬Ê˜BGv¢≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤w6WGFñÊw2s¢∑≤v∆&V¬s¢	˘H∆ñ˜WBr¬v∂Wís¢v∆ñ˜WBr¬v˜FñˆÁ2s¢∑≤v∆&V¬s¢tw&ñBr¬wf«VRs¢vw&ñBw“¬≤v∆&V¬s¢t∆ó7Br¬wf«VRs¢v∆ó7Bw’◊’“¿¢w67&VV‚s¢∑≤v∆&V¬s¢	˘+≤(xB	˘;Ê˜FW2r¬v∂Wís¢v∆&V«2w’“¬w&W∆6W2s¢r6˜v‚÷∆ñ˜WBw“íê¢67&VV‚“Ç#«67&óCÊ6ˆÁ7B6Ü˜s÷„”Á∂f˜"Ü6ˆÁ7B2ˆbFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çv÷ñ‚‚6V7Fñˆ‚ríó2ÊÜñFFV„◊2ÊñB”÷„∂6ˆÁ7B÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÜ‚í«C◊ÁVW'ï6V∆V7F˜"Çsß66˜SÁFV◊∆FRrì≤ ¢&ñbáBóÁ&W∆6T6Üñ∆G&V‚áBÊ6ˆÁFVÁBÊ6∆ˆÊTÊˆFRáG'VRíì∂6ˆÁ7Bc◊ÁVW'ï6V∆V7F˜"Çvñg&÷Rrí¬ ¢'FV∆√“Çì”ÊFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷S¶‚«&ˆ˜C¶cˆbÊ6ˆÁFVÁDFˆ7V÷VÁCß◊“íì∂ñbÜbbbbÊFF6WBÁ&VGíñbÊFDWfVÁD∆ó7FVÊW"Çv∆ˆBr¬Çì”Á∂bÊFF6WBÁ&VGì”∑FV∆¬Çó“«∂ˆÊ6SßG'VW“ì∂V«6RFV∆¬Çó”≤ ¢&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÊ˜FW2ríÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R÷7Fñˆ‚r∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊÜV&C÷RÊFWFñ¬Ê∂Wí≤s“r∂RÊFWFñ¬Áf«VW“ì¬˜67&óC‚"ê¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vR#„∆ÉÂ67&VV„¬ˆÉ„∆ÊbñC“&˜v‚÷÷VÁR#Êˆ∆B)©ì¬ˆÊc„«6V7Fñˆ‚ñC“'7GVFñÚ"ÜñFFV„„«FV◊∆FS„∆ñg&÷R7&6Fˆ3“"r≤ıˆñ◊˜'EıÚÇváF÷¬ríÊW66Rá7GVFñÚí≤r#„¬ˆñg&÷S„¬˜FV◊∆FS„¬˜6V7Fñˆ„‚p¢≤s«6V7Fñˆ‚ñC“&Ê˜FW2"ÜñFFV„„«FV◊∆FS‚r≤Ê˜FW2≤s¬˜FV◊∆FS„¬˜6V7Fñˆ„„¬ˆ÷ñ„‚r≤67&VV‚≤VíÊ6á&ˆ÷U˜&˜w5˜67&óBá≤w&W∆6W2s¢r6˜v‚÷÷VÁRw“íê¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“u67&VV‚r¬773◊VíÊ'VÊF∆VEˆ772Çíê¢7V2“VíÊ6á&ˆ÷UˆÜ˜7FñÊrá∑“¬'Vñ«B¬≤w7GVFñÚs¢7GVFñÚ¬vÊ˜FW2s¢Ê˜FW7“ê¢vóFÇ6W'fU˜vW2á≤w67&VV‚ÊáF÷¬s¢VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Çv6á&ˆ÷Rr¬7V2í¬C“wF˜r¬66˜S“rÁVí÷6á&ˆ÷Rró“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜67&VV‚ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6V∆bÊ76W'Df«6RávRÊó5˜fó6ñ&∆RÇr6˜v‚÷÷VÁRríí2FÜRvRw2˜v‚FV6∆&Fñˆ‡¢vRÊWf«VFRÇ'6Ü˜rÇw7GVFñÚrí"ê¢g&÷R“vRÊg&÷Uˆ∆ˆ6F˜"Çr77GVFñÚñg&÷Rrê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“∂FF÷6á&ˆ÷R÷7Fñˆ„“'6ÜV∆b%“r¬7FFS“vGF6ÜVBrê¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çr77GVFñÚ÷ÜVBríÊWf«VFRÇ&‚”‚vWD6ˆ◊WFVE7Gñ∆RÜ‚íÊFó7∆í"í¬vÊˆÊRrê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“‚7V÷÷'írê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“'6ÜV∆b%“rê¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çv&ˆGíríÊvWEˆGG&ñ'WFRÇvFF÷ÜV&Brí¬w6ÜV∆brí2FÜR∂WívVÁBñÁFÚFÜRg&÷P¢6V∆bÊ76W'Dó4ÊˆÊRávRÊvWEˆGG&ñ'WFRÇv&ˆGír¬vFF÷ÜV&Bríê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&÷˜&R%“‚7V÷÷'írê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&∆&V«2%“ríÊ6˜VÁBÇí¬ê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&∆&V«2%“rí2	˘+≤(xB	˘;¢ÊÚFV6∆&Fñˆ‚¬FÜR7vóF6Çó2FÜW&P¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çv&ˆGíríÊvWEˆGG&ñ'WFRÇvFF÷ÜV&Brí¬v∆&V«2rê¢6V∆bÊ76W'EG'VRÜg&÷RÊ∆ˆ6F˜"Çr6˜v‚÷∆&V«2ríÊó5˜fó6ñ&∆RÇíí2(∫Ú6ó2óBFˆÛ≤FÜR7GVFñÚ∂VW2óG2˜v‡¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF◊Ví◊FÜV÷R◊7vóF6Ö“r¬w&VBrí2	¯ÍÇ&V6ÜW2FÜRg&÷P¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çv&ˆGíríÊvWEˆGG&ñ'WFRÇvFF◊Ví◊FÜV÷Rrí¬w&VBrê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF◊Ví◊FÜV÷R◊7vóF6Ö“r¬rrí2ÊB&óG2˜v‚"ó2FÜR7GVFñÚw2vñ‡¢6V∆bÊ76W'DWV¬Üg&÷RÊ∆ˆ6F˜"Çv&ˆGíríÊvWEˆGG&ñ'WFRÇvFF◊Ví◊FÜV÷Rrí¬vw&VV‚rê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írê¢vRÊWf«VFRÇ'6Ü˜rÇvÊ˜FW2rí"ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“'6ÜV∆b%“ríÊ6˜VÁBÇí¬í2FÜR7GVFñÚw2&˜w2∆VgBvóFÇó@¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷7Fñˆ„“&∆&V«2%“ríÊ∆≈˜FWáEˆ6ˆÁFVÁG2Çí¬≤	˘+≤(xB	˘;Ê˜FW2u“ê¢6V∆bÊ76W'Df«6RávRÊó5˜fó6ñ&∆RÇr6˜v‚÷∆ñ˜WBríê¢vRÊ6∆ñ6≤ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6WGFñÊw2%“‚7V÷÷'írê¢vRÁ6V∆V7Eˆ˜Fñˆ‚ÇrÁVí÷6á&ˆ÷R∂FF÷6á&ˆ÷R÷6Üˆñ6S“&∆ñ˜WB%“r¬v∆ó7Brê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇv&ˆGír¬vFF÷ÜV&Brí¬v∆ñ˜WC÷∆ó7Brê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆726á&ˆ÷TÜV«'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢FVbFW7EˆÜV«ˆÊEˆ÷ÁV≈ˆfˆ∆∆˜u˜FÜU˜fñWuˆÊE˜&WW6U˜FÜUˆWÜó7FñÊuˆFñ∆ˆw2á6V∆bì†¢""$WÜó7FñÊr%D≤6W'fW"ÊB6á&ˆ÷óV”≤3#Û#É9r∆ñváBˆF&≤‚ÊÚ6ÜB˜"v˜&∂W"‚"" ¢FVbfñWrÜ∂Wí¬∆&V¬ì†¢7FW2“∑≤'F&vWB#¢b"7∂∂Wó“◊F&vWB"¬'FóF∆R#¢∆&V¬≤"89.8;>88Ç"¬'FWáB#¢.i8ﬁKŸŒZ˚Óã'“¿¢≤'F&vWB#¢b"7∂∂Wó“◊F&vWB"¬'FóF∆R#¢∆&V¬≤"j 8Óhòæöb"¬'FWáB#¢.z+Æä®“'’–¢wVñFR“VíÁF˜W%ˆáF÷¬á7FW2¬ñC÷∂Wí≤"÷ÜñÁB"¬˜V„‘f«6R¬6á&ˆ÷UˆÜV«’G'VRê¢2FñÁíñ÷vRfóáGW&RFW7G2FÜR6ÜVWBw2Fó7∆í&˜VÊF'í¬Ê˜B%D≤&V6˜&FñÊr‡¢ñ÷vR“Çs∆ñ÷rvñGFÉ“#ìc"ÜVñváC“#CÉ"«C“.i8ﬁKŸŒhòæöb"7&3“&FF¶ñ÷vRˆvñc∂&6ScB¬p¢u#ƒtÙF∆Ñ$îÚÚ˜îÉT$Tƒ$Tî%$r#‚rê¢÷ÁV¬“VíÁ6ÜVWEˆáF÷¬Üñ÷vR¬ñC÷∂Wí≤"÷÷ÁV¬"¬FóF∆S÷∆&V¬≤"89Ó88æ8:^8*.8:≤"¿¢˜VÂˆ∆&V√“/	˘9b89Ó88æ8:^8*.8:≤"¬6á&ˆ÷UˆÜV«’G'VRê¢&WGW&‚bs∆'WGFˆ‚ñC“'∂∂Wó“◊F&vWB#Ói8ﬁKŸ√¬ˆ'WGFˆ„‚r≤wVñFR≤÷ÁV¿†¢&ˆGí“Çs∆÷ñ‚6∆73“'Ví◊vR#„«6V7Fñˆ‚ñC“&fó'7B#‚r≤fñWrÇ&"¬$"í≤s¬˜6V7Fñˆ„‚p¢s«6V7Fñˆ‚ñC“'6V6ˆÊB"ÜñFFV„‚r≤fñWrÇ&""¬$""í≤s¬˜6V7Fñˆ„„¬ˆ÷ñ„‚p¢≤VíÊ÷ˆGV∆U˜67&óBáVíÊß5˜6˜W&6RÇ'6ÜVWBÊß2"íê¢≤VíÊ÷ˆGV∆U˜67&óBáVíÊß5˜6˜W&6RÇ&6ˆ6Ü÷&≤Êß2"ííê¢FVbvUˆáF÷¬áFÜV÷R¬6á&ˆ÷S’G'VRì†¢vR“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“$ÜV«"¬FÜV÷S◊FÜV÷R¬773÷'VÊF∆VEˆ772Çíê¢&WGW&‚VíÊFE˜'BávR¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬∑“í¬C“'F˜"¬66˜S“"ÁVí÷6á&ˆ÷R"íñb6á&ˆ÷RV«6RvP†¢vW2“∑FÜV÷R≤"ÊáF÷¬#¢vUˆáF÷¬áFÜV÷Ríf˜"FÜV÷Rñ‚Ç&vóFáV"÷∆ñ∂R"¬'FW&÷ñÊ¬"ó–¢vW5≤'7FÊF∆ˆÊRÊáF÷¬%““vUˆáF÷¬Ç&vóFáV"÷∆ñ∂R"¬6á&ˆ÷S‘f«6Rê¢vóFÇ6W'fU˜vW2ávW2í2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"FÜV÷Rñ‚Ç&vóFáV"÷∆ñ∂R"¬'FW&÷ñÊ¬"ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vóFÇ'&˜w6W"ÊÊWuˆ6ˆÁFWáBáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ì“í26ˆÁFWáC†¢vR“6ˆÁFWáBÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤"Ú"≤FÜV÷R≤"ÊáF÷¬"ê¢6≤“vRÊ∆ˆ6F˜"Çu∂FF◊Ví÷6á&ˆ÷U“∂FF÷÷VÁS“&ÜV«%“‚7V÷÷'írí2)Ÿ2FÜRfñWrw2÷ÁV¿¢Fó“vRÊ∆ˆ6F˜"Çu∂FF◊Ví÷6á&ˆ÷U“∂FF÷÷VÁS“&ÜñÁB%“‚7V÷÷'írí2	˘*óG2ÜñÁG0¢ÜñÁB“vRÊ∆ˆ6F˜"Çu∂FF÷÷VÁS“&ÜñÁB%“∂FF÷6á&ˆ÷R÷ÜV«◊&˜s“&ÜñÁB%“'WGFˆ‚rê¢÷ÁV¬“vRÊ∆ˆ6F˜"Çu∂FF÷÷VÁS“&ÜV«%“∂FF÷6á&ˆ÷R÷ÜV«◊&˜s“&÷ÁV¬%“'WGFˆ‚rê¢WáV7BÜÜñÁBíÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BÜ÷ÁV¬íÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BávRÊ∆ˆ6F˜"Çu∂FF÷÷VÁS“&÷˜&R%“∂FF÷6á&ˆ÷R÷ÜV«◊&˜u“rííÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BÜ6≤íÁFıˆ&U˜fó6ñ&∆RÇê¢WáV7BáFóíÁFıˆ&U˜fó6ñ&∆RÇê¢WáV7BávRÊ∆ˆ6F˜"Çr6fó'7B∂FF÷6á&ˆ÷R÷ÜV«“ríÊfó'7BíÁFıˆ&UˆÜñFFV‚Çê¢WáV7BávRÊ∆ˆ6F˜"Ç&Fñ∆ˆu∂˜VÂ“"ííÁFıˆÜfUˆ6˜VÁBÉê¢6≤Ê6∆ñ6≤Çí2ˆÊR÷ÁV√¢)Ÿ2˜VÁ2óBBˆÊ6P¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷÷ÁV¬"ííÁFıˆ&U˜fó6ñ&∆RÇê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷÷ÁV¬ñ÷r"ííÁFıˆ&U˜fó6ñ&∆RÇê¢76W'BvRÊ∆ˆ6F˜"Ç"6÷÷ÁV¬ñ÷r"íÊWf«VFRÇ&‚”‚‚Ê6ˆ◊∆WFRbb‚ÊÊGW&≈vñGFÇ‚"ê¢76W'BvRÊ∆ˆ6F˜"Ç"6÷÷ÁV¬"íÊWf«VFRÇ&‚”‚‚Á67&ˆ∆≈vñGFÇ√“‚Ê6∆ñVÁEvñGFÇ≤"ê¢vRÊ∂Wñ&ˆ&BÁ&W72Ç$W66R"ê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷÷ÁV¬"ííÊÊ˜E˜Fıˆ&U˜fó6ñ&∆RÇê¢FóÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷ÜñÁB”"ííÁFıˆ&U˜fó6ñ&∆RÇê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷ÜñÁB∂FF◊Ví÷6ˆ6Ç◊&ñÊu“"íÊfó'7BíÁFıˆ&U˜fó6ñ&∆RÇê¢vRÊ∆ˆ6F˜"Çr6÷ÜñÁB”∑f«VS“&ÊWáB%“ríÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷ÜñÁB”""ííÁFıˆ&U˜fó6ñ&∆RÇê¢vRÊWf«VFRÇ"""Çí”‚∞¢Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvfó'7BríÊÜñFFV‚“G'VS∞¢6ˆÁ7B&ˆ˜B“Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇw6V6ˆÊBrì∞¢&ˆ˜BÊÜñFFV‚“f«6S∞¢Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷S¢w6V6ˆÊBr«&ˆ˜G◊“íì∞¢“"""ê¢WáV7BávRÊ∆ˆ6F˜"Ç&Fñ∆ˆu∂˜VÂ“"ííÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BÜÜñÁBíÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BÜ÷ÁV¬íÁFıˆÜfUˆ6˜VÁBÉê¢FóÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6"÷ÜñÁB”"ííÁFıˆ&U˜fó6ñ&∆RÇê¢vRÊ∂Wñ&ˆ&BÁ&W72Ç$W66R"ê¢6≤Ê6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6"÷÷ÁV¬"ííÁFıˆ&U˜fó6ñ&∆RÇê¢76W'BvRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ√“ñÊÊW%vñGFÇ≤"ê¢76W'BÊ˜BW'&˜'2¬W'&˜'0¢vóFÇ'&˜w6W"ÊÊWuˆ6ˆÁFWáBáfñWw˜'C◊≤'vñGFÇ#¢3#¬&ÜVñváB#¢ì“í26ˆÁFWáC†¢vR“6ˆÁFWáBÊÊWu˜vRÇê¢vRÊv˜FÚÜ˜&ñvñ‚≤"˜7FÊF∆ˆÊRÊáF÷¬"ê¢vRÊ∆ˆ6F˜"Çr6fó'7B∂FF÷6á&ˆ÷R÷ÜV«“&ÜñÁB%“ríÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷ÜñÁB”"ííÁFıˆ&U˜fó6ñ&∆RÇê¢vRÊ∂Wñ&ˆ&BÁ&W72Ç$W66R"ê¢vRÊ∆ˆ6F˜"Çr6fó'7B∂FF÷6á&ˆ÷R÷ÜV«“&÷ÁV¬%“ríÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6÷÷ÁV¬"ííÁFıˆ&U˜fó6ñ&∆RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆72'V&&∆T'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""&'V&&∆UˆáF÷¬Ç3#cíh©^zãÛ2”Ríñ‚6á&ˆ÷óV“ˆ‚ÜˆÊRÉ3ìÉÉCBíÊB2ÉCCÉìì¢&W6ñFRFÜR&ˆGíFWáBˆ‚2ÜVóFÜW"6ñFR¬Fñ¿¢F˜v&BFÜRFWáBí¬gV∆¬vñGFÇ&WGvVV‚&w&á2ˆ‚ÜˆÊS≤FÜR6∆˜BÜˆ∆G26&B¬‚ñ÷vRÊB∆ñÊ≤vóFÜ˜WB7ñ∆∆ñÊs≤&VF&∆Rñ‡¢WfW'íFÜV÷S≤F"&V6ÜW2FÜR∆ñÊ≤ñÁ6ñFS≤Ê˜FÜñÊr÷˜fW2‚"" †¢$U4îDR“Ç"Ü"¬í”‚≤6ˆÁ7B"“Fˆ7V÷VÁBÊ7&VFU&ÊvRÇì≤"Á6V∆V7DÊˆFT6ˆÁFVÁG2áì≤6ˆÁ7B&˜Ç“"ÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇì≤ ¢"6ˆÁ7B∆ñÊW2“≤‚‚Á"ÊvWD6∆ñVÁE&V7G2Çï“Êfñ«FW"Ü¬”‚¬Ê&˜GFˆ“‚&˜ÇÁF˜bb¬ÁF˜¬&˜ÇÊ&˜GFˆ“ì≤ ¢"&WGW&‚∂∆ñÊW2Ê∆VÊwFÇ¬∆ñÊW2ÊWfW'íÜ¬”‚¬Á&ñváB√“&˜ÇÊ∆VgB“#«¬¬Ê∆VgB„“&˜ÇÁ&ñváB≤#ï““"ê†¢FVbFW7E˜FÜUˆ'V&&∆U˜7FÊG5ˆ&W6ñFU˜FÜU˜FWáEˆˆÂˆ˜5ˆÊEˆ&WGvVVÂ˜&w&á5ˆˆÂˆ˜ÜˆÊRá6V∆bì†¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B4‰DîDDUıDÑT‘U2¬DÑT‘U2¬6&B¬6ˆ◊ˆÊVÁEˆFˆ7V÷VÁ@¢v˜&G2“rrÊ¶ˆñ‚Ö≤uFÜR&ˆGíFWáBvˆW2ˆ‚ÊBˆ‚6ÚFÜBóBw&2&˜VÊBFÜR'V&&∆Rf˜"fWr∆ñÊW2ˆ‚vñFR67&VV‚‚u“¢Bê¢ñ÷vR“Çs∆ñ÷r«C“'vñFR"vñGFÉ“##"ÜVñváC“#3"7&3“&FF¶ñ÷vR˜7fr∑Ü÷¬¬S477frÜ÷∆Á3“S#&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7frS#"p¢rvñGFÉ“S###S#"ÜVñváC“S##3S#"S4RS47&V7BvñGFÉ“S###S#"ÜVñváC“S##3S#"fñ∆√“S#'FV¬S#"ÚS4RS42˜7frS4R#‚rê¢6V6ˆÊB“VíÊ'V&&∆UˆáF÷¬áG'W7FVEˆáF÷√÷6&BÇtñ‚6&Br¬FóF∆S“t6&Brí≤ñ÷vR≤s«F&∆S„«G#‚r≤s«FCÊ6V∆≈˜vóFÜ˜WEˆ'&V∑5Úr¢3≤s¬˜G#„¬˜F&∆S„«„∆ñC“&ñÁ6ñFR"á&Vc“"6ñÁ6ñFR#Ê∆ñÊ≥¬ˆ„¬˜‚r¿¢7V∂W#“u&V‚r¬6ñFS“w7F'Br¬ñC“v#"rê¢vUˆáF÷¬“6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇv'V&&∆Rr¬t6Ü˜'B&V÷&≤&W6ñFRFÜRFWáB‚r¬7V∂W#“t◊ñˆ‚r¬ñC“v#r¬Fˆ7V÷VÁE˜FóF∆S“t'V&&∆Rrê¢vUˆáF÷¬“vUˆáF÷¬Á&W∆6RÇs¬ˆ÷ñ„‚r¬bs«ñC“'#Á∑v˜&G7”¬˜Á∑6V6ˆÊG”«ñC“'"#Á∑v˜&G7”¬˜„¬ˆ÷ñ„‚r¬ê¢vóFÇ6W'fU˜vW2á≤v'V&&∆RÊáF÷¬s¢vUˆáF÷«“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"fñWw˜'B¬F˜V6Çñ‚Çá≤wvñGFÇs¢3ì¬vÜVñváBs¢ÉCG“¬G'VRí¬á≤wvñGFÇs¢CC¬vÜVñváBs¢ì“¬f«6Ríì†¢vóFÇ6V∆bÁ7V%FW7BáfñWw˜'C◊fñWw˜'Bì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊fñWw˜'B¬Ü5˜F˜V6É◊F˜V6Ç¬ó5ˆ÷ˆ&ñ∆S◊F˜V6Çê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ'V&&∆RÊáF÷¬rê¢#¬#"¬¬"“ávRÊ∆ˆ6F˜"á2íf˜"2ñ‚Çr6#r¬r6#"r¬r7r¬r7"ríê¢6V∆bÊ76W'DWV¬Ü#ÊvWEˆGG&ñ'WFRÇw&ˆ∆Rrí¬vÊ˜FRrê¢6V∆bÊ76W'DWV¬Ü#ÊvWEˆGG&ñ'WFRÇv&ñ÷∆&V¬rí¬t◊ñˆ‚rê¢&˜É¬&˜É"¬÷ñ‚“#Ê&˜VÊFñÊuˆ&˜ÇÇí¬#"Ê&˜VÊFñÊuˆ&˜ÇÇí¬vRÊ∆ˆ6F˜"Çv÷ñ‚ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢Fñ¬“#ÊWf«VFRÇ&"”‚≤6ˆÁ7B2“vWD6ˆ◊WFVE7Gñ∆RÜ"¬s£¶&Vf˜&Rrì≤&WGW&‚∑2Ê6ˆÁFVÁB¬2Ê∆VgB¬2ÁF˜““"ê¢ñbF˜V6É†¢f˜"&˜Çñ‚Ü&˜É¬&˜É"ì¢2gV∆¬vñGFÇ&WGvVV‚&w&á0¢6V∆bÊ76W'Dw&VFW"Ü&˜Ö≤wvñGFÇu“¬÷ñÂ≤wvñGFÇu““cê¢6V∆bÊ76W'Dw&VFW$WV¬áÊ&˜VÊFñÊuˆ&˜ÇÇï≤wíu“¬&˜É≤wíu“≤&˜É≤vÜVñváBu“ê¢6V∆bÊ76W'Dw&VFW$WV¬á"Ê&˜VÊFñÊuˆ&˜ÇÇï≤wíu“¬&˜É%≤wíu“≤&˜É%≤vÜVñváBu“ê¢6V∆bÊ76W'DWV¬áFñ¬¬≤r""r¬s#GÇr¬r”áÇu“í2Fñ¬WF˜v&BFÜRFWáB&˜fP¢V«6S†¢f˜"'V&&∆R¬&¬EˆVÊBñ‚ÇÜ#¬¬G'VRí¬Ü#"¬"¬f«6Ríì†¢&˜Ç“'V&&∆RÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W72Ü&˜Ö≤wvñGFÇu“¬÷ñÂ≤wvñGFÇu“¢„CRê¢6V∆bÊ76W'Dw&VFW"Ü&˜Ö≤wvñGFÇu“¬÷ñÂ≤wvñGFÇu“¢„2ê¢∆ñÊW2¬6∆V"“'V&&∆RÊWf«VFRá6V∆b‰$U4îDR¬&ÊV∆V÷VÁEˆÜÊF∆RÇíê¢6V∆bÊ76W'Dw&VFW"Ü∆ñÊW2¬í2FÜRFWáB'VÁ2&W6ñFRóB‚‚‡¢6V∆bÊ76W'EG'VRÜ6∆V"í2‚‚‚vóFÜ˜WBF˜V6ÜñÊró@¢ñbEˆVÊC†¢6V∆bÊ76W'Dw&VFW"Ü&˜Ö≤wÇu“¬÷ñÂ≤wÇu“≤÷ñÂ≤wvñGFÇu“Ú"ê¢V«6S†¢6V∆bÊ76W'D∆W72Ü&˜Ö≤wÇu“≤&˜Ö≤wvñGFÇu“¬÷ñÂ≤wÇu“≤÷ñÂ≤wvñGFÇu“Ú"ê¢6V∆bÊ76W'DWV¬áFñ¬¬≤r""r¬r”áÇr¬sgÇu“í2Fñ¬F˜v&BFÜRFWáBˆ‚óG2∆Vg@¢∆VgB¬&ñváB“#"ÊWf«VFRÇ&"”‚≤6ˆÁ7B2“vWD6ˆ◊WFVE7Gñ∆RÜ"¬s£¶&Vf˜&Rrì≤&WGW&‚∑2Ê∆VgB¬2Á&ñváE““"ê¢6V∆bÊ76W'DWV¬á&ñváB¬r”áÇrí2FÜR7F'B'V&&∆Rw2Fñ¬ˆñÁG2&ñvá@¢6V∆bÊ76W'Dw&VFW"Üf∆ˆBÜ∆VgE≥¢”%“í¬&˜É%≤wvñGFÇu“Ú"ê¢6∆˜B“#"Ê∆ˆ6F˜"Çu∂FF◊Ví◊6∆˜E“ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢vÜÚ“#"Ê∆ˆ6F˜"ÇrÁVí÷'V&&∆R◊vÜÚríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W72Ü#"Ê∆ˆ6F˜"ÇrÁVí÷6&BríÊ&˜VÊFñÊuˆ&˜ÇÇï≤wíu““vÜı≤wíu““vÜı≤vÜVñváBu“¬Rí2ÊÚ7G&í÷&vñ‚BFÜRF˜‚‚‡¢∆7B¬&˜É"“#"Ê∆ˆ6F˜"Çu∂FF◊Ví◊6∆˜E“‚ríÊ&˜VÊFñÊuˆ&˜ÇÇí¬#"Ê&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W72Ü&˜É%≤wíu“≤&˜É%≤vÜVñváBu““∆7E≤wíu““∆7E≤vÜVñváBu“¬Bí2‚‚‚˜"FÜR&˜GFˆ“ˆbFÜR6∆˜@¢ñbF˜V6É†¢&˜Ç“Ê&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'Dw&VFW$WV¬Ü&˜É%≤wíu““&˜Ö≤wíu““&˜Ö≤vÜVñváBu“¬íí2&ˆˆ“f˜"FÜRFñ¿¢f˜"ñÊÊW"ñ‚ÇrÁVí÷6&Br¬vñ÷rr¬wF&∆Rrì†¢ñ&˜Ç“#"Ê∆ˆ6F˜"ÜñÊÊW"íÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'Dw&VFW$WV¬Üñ&˜Ö≤wÇu“¬6∆˜E≤wÇu““„Rê¢6V∆bÊ76W'D∆W74WV¬Üñ&˜Ö≤wÇu“≤ñ&˜Ö≤wvñGFÇu“¬6∆˜E≤wÇu“≤6∆˜E≤wvñGFÇu“≤„Rê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇrí¬fñWw˜'E≤wvñGFÇu“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊvWDÊñ÷FñˆÁ2ÇíÊ∆VÊwFÇrí¬ê¢f˜"Úñ‚&ÊvRÉ"ì¢2∂Wñ&ˆ&C¢F"&V6ÜW2FÜR∆ñÊ≤ñÁ6ñFP¢vRÊ∂Wñ&ˆ&BÁ&W72ÇuF"rê¢ñbvRÊWf«VFRÇvFˆ7V÷VÁBÊ7FófTV∆V÷VÁBÊñBrí”“vñÁ6ñFRs†¢'&V∞¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊ7FófTV∆V÷VÁBÊñBrí¬vñÁ6ñFRrê¢f˜"FÜV÷Rñ‚Ç•DÑT‘U2¬§4‰DîDDUıDÑT‘U2ì†¢vRÊWf«VFRÇwB”‚Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷R“Br¬FÜV÷Rê¢fr¬vÜÚ¬&r“#ÊWf«VFRÜb&"”‚∑≤6ˆÁ7B&v"“µ$t'”≤&WGW&‚∑&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜ"íÊ6ˆ∆˜"í¬ ¢b"&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜ"ÁVW'ï6V∆V7F˜"ÇrÁVí÷'V&&∆R◊vÜÚrííÊ6ˆ∆˜"í¬&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜ"íÊ&6∂w&˜VÊD6ˆ∆˜"ï“◊“"ê¢6V∆bÊ76W'Dw&VFW$WV¬Ü6ˆÁG&7E˜&FñÚÜfr¬&rí¬B„R¬áFÜV÷R¬fr¬&ríê¢6V∆bÊ76W'Dw&VFW$WV¬Ü6ˆÁG&7E˜&FñÚávÜÚ¬&rí¬B„R¬áFÜV÷R¬vÜÚ¬&ríê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢3ì¬vÜVñváBs¢ÉCG“¬f˜&6VEˆ6ˆ∆˜'3“v7FófRrê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ'V&&∆RÊáF÷¬rê¢Fñ¬“vRÊ∆ˆ6F˜"Çr6#ríÊWf«VFRÇ&"”‚≤6ˆÁ7B2“vWD6ˆ◊WFVE7Gñ∆RÜ"¬s£¶&Vf˜&Rrì≤&WGW&‚∑2Ê&˜&FW%F˜6ˆ∆˜"¬2Ê&˜&FW%&ñváD6ˆ∆˜%““"ê¢6V∆bÊ76W'DWV¬áFñ≈≥“¬vRÊWf«VFRÇ&2”‚≤6ˆÁ7BR“Fˆ7V÷VÁBÊ&ˆGíÊVÊD6Üñ∆BÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvíríì≤RÁ7Gñ∆RÊ6ˆ∆˜"“3≤ ¢"&WGW&‚vWD6ˆ◊WFVE7Gñ∆RÜRíÊ6ˆ∆˜"“"¬t6Áf5FWáBríí2FÜRFñ¬∂VW2óG2˜WF∆ñÊR‚‚‡¢6V∆bÊ76W'DWV¬áFñ≈≥“¬w&v&É¬¬¬írí2‚‚‚ÊB7Fó26˜&ÊW"¬Ê˜BFñ÷ˆÊ@¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢TDtU2“Ç&"”‚≤6ˆÁ7B2“vWD6ˆ◊WFVE7Gñ∆RÜ"¬s£¶&Vf˜&Rrí¬B“ÊWrDÙ‘÷G&óÇá2ÁG&Á6f˜&“í¬ˆ‚“2”‚2”“w&v&É¬¬¬ís≤ ¢"&WGW&‚µ∂ˆ‚á2Ê&˜&FW%F˜6ˆ∆˜"í¬ˆ‚á2Ê&˜&FW%&ñváD6ˆ∆˜"í¬ˆ‚á2Ê&˜&FW$&˜GFˆ‘6ˆ∆˜"í¬ˆ‚á2Ê&˜&FW$∆VgD6ˆ∆˜"ï“¬ ¢"÷FÇÁ&˜VÊBÑ÷FÇÊF„"áBÊ"¬BÊí¢ÉÚ÷FÇÂíí¬2Ê∆VgB¬2Á&ñváE““"ê†¢FVbFW7E˜FÜUˆ'V&&∆Uˆfˆ∆∆˜w5˜FÜU˜w&óFñÊuˆFó&V7FñˆÂˆÊEˆ∂VW5ˆóG5ˆ6˜&ÊW%ˆñÂˆf˜&6VEˆ6ˆ∆˜'2á6V∆bì†¢""'6ñFS“ó2∆ˆvñ6√¢ñ‚&ñváB◊FÚ÷∆VgBvR&VÊB"ó2ˆ‚FÜR∆VgBÊB'7F'B"ˆ‚FÜR&ñváB¬ÊBWfW'íFñ¬7Fñ∆¬ˆñÁG2BFÜP¢FWáBáFÜR7V&RGW&Á2FÜR˜FÜW"víÊBFÜR6ˆ∆˜W&VBVFvW2&R∆ˆvñ6¬í¬«6ÚvÜV‚f˜&6VB6ˆ∆˜W'2ñÁBFÜV“6Áf5FWáB‚"" ¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B6ˆ◊ˆÊVÁEˆFˆ7V÷VÁ@¢v˜&G2“rrÊ¶ˆñ‚Ö≤uFÜR&ˆGíFWáBvˆW2ˆ‚ÊBˆ‚6ÚFÜBóBw&2&˜VÊBFÜR'V&&∆Rf˜"fWr∆ñÊW2ˆ‚vñFR67&VV‚‚u“¢Bê¢vUˆáF÷¬“6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇv'V&&∆Rr¬t&V÷&≤‚r¬7V∂W#“t◊ñˆ‚r¬ñC“v#r¬Fˆ7V÷VÁE˜FóF∆S“t'V&&∆Rrê¢vUˆáF÷¬“vUˆáF÷¬Á&W∆6RÇs¬ˆ÷ñ„‚r¬bs«ñC“'#Á∑v˜&G7”¬˜Á∑VíÊ'V&&∆UˆáF÷¬Ç$Ê˜FÜW"‚"¬6ñFS“'7F'B"¬ñC“&#""ó”«ñC“'"#Á∑v˜&G7”¬˜„¬ˆ÷ñ„‚r¬ê¢'F¬“&RÁ7V"á"s∆áF÷≈∆"r¬s∆áF÷¬Fó#“''F¬"r¬vUˆáF÷¬¬6˜VÁC”ê¢B¬"¬"¬¬“&ÊvRÉBê¢6˜&ÊW"“∆÷&Fß6ñFW3¢∂íñ‚6ñFW2f˜"íñ‚&ÊvRÉBï“2Ê˜¢Ss3¢2ávR¬vñGFÇí”‚Ü#VFvW2¬#GW&‚¬#"VFvW2¬#"GW&‚ì¢FÜR6ˆ∆˜W&VBVFvW2÷VWBBFÜR6˜&ÊW"FÜBˆñÁG2BFÜRFWá@¢WáV7FVB“≤Çv«G"r¬3ìì¢Ü6˜&ÊW"ÖB¬¬í¬CR¬6˜&ÊW"ÖB¬¬í¬CRí¬Çw'F¬r¬3ìì¢Ü6˜&ÊW"ÖB¬"í¬”CR¬6˜&ÊW"ÖB¬"í¬”CRí¿¢Çv«G"r¬CCì¢Ü6˜&ÊW"Ñ¬¬"í¬CR¬6˜&ÊW"ÖB¬"í¬CRí¬Çw'F¬r¬CCì¢Ü6˜&ÊW"Ö"¬"í¬”CR¬6˜&ÊW"ÖB¬¬í¬”CRó–¢vóFÇ6W'fU˜vW2á≤v«G"ÊáF÷¬s¢vUˆáF÷¬¬w'F¬ÊáF÷¬s¢'F«“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"ÜÊ÷R¬vñGFÇí¬ÜVFvW3¬GW&„¬VFvW3"¬GW&„"íñ‚WáV7FVBÊóFV◊2Çì†¢f˜"f˜&6VBñ‚ÇvÊˆÊRr¬v7FófRrì†¢vóFÇ6V∆bÁ7V%FW7BávS÷Ê÷R¬vñGFÉ◊vñGFÇ¬f˜&6VC÷f˜&6VBì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ì“¬f˜&6VEˆ6ˆ∆˜'3÷f˜&6VBê¢vRÊv˜FÚÜbw∂˜&ñvñÁ“˜∂Ê÷W“ÊáF÷¬rê¢#¬#"¬÷ñ‚“vRÊ∆ˆ6F˜"Çr6#rí¬vRÊ∆ˆ6F˜"Çr6#"rí¬vRÊ∆ˆ6F˜"Çv÷ñ‚ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢v˜C¬v˜C"“#ÊWf«VFRá6V∆b‰TDtU2í¬#"ÊWf«VFRá6V∆b‰TDtU2ê¢6V∆bÊ76W'DWV¬Üv˜C≥£%“¬∂VFvW3¬GW&„“ê¢6V∆bÊ76W'DWV¬Üv˜C%≥£%“¬∂VFvW3"¬GW&„%“ê¢ñbf˜&6VB”“v7FófRs†¢6ˆ∆˜W"“#ÊWf«VFRÇ&"”‚vWD6ˆ◊WFVE7Gñ∆RÜ"¬s£¶&Vf˜&RríÊ&˜&FW%F˜6ˆ∆˜""ñbVFvW3µE“V«6P¢&"”‚vWD6ˆ◊WFVE7Gñ∆RÜ"¬s£¶&Vf˜&RríÊ&˜&FW$&˜GFˆ‘6ˆ∆˜""ê¢6V∆bÊ76W'DWV¬Ü6ˆ∆˜W"¬vRÊWf«VFRÇ&2”‚≤6ˆÁ7BR“Fˆ7V÷VÁBÊ&ˆGíÊVÊD6Üñ∆BÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇvíríì≤ ¢"RÁ7Gñ∆RÊ6ˆ∆˜"“3≤&WGW&‚vWD6ˆ◊WFVE7Gñ∆RÜRíÊ6ˆ∆˜"“"¬t6Áf5FWáBríê¢ñbvñGFÇ”“CC†¢&˜É¬&˜É"“#Ê&˜VÊFñÊuˆ&˜ÇÇí¬#"Ê&˜VÊFñÊuˆ&˜ÇÇê¢÷ñFF∆R“÷ñÂ≤wÇu“≤÷ñÂ≤wvñGFÇu“Ú ¢VÊEˆ∆VgB“Ê÷R”“w'F¬p¢6V∆bÊ76W'DWV¬Ü&˜É≤wÇu“≤&˜É≤wvñGFÇu“¬÷ñFF∆R¬VÊEˆ∆VgBí2&VÊB"fˆ∆∆˜w2FÜRFó&V7Fñˆ‡¢6V∆bÊ76W'DWV¬Ü&˜É%≤wÇu“≤&˜É%≤wvñGFÇu“¬÷ñFF∆R¬Ê˜BVÊEˆ∆VgBê¢f˜"'V&&∆R¬&ñ‚ÇÜ#¬r7rí¬Ü#"¬r7"ríì†¢∆ñÊW2¬6∆V"“'V&&∆RÊWf«VFRá6V∆b‰$U4îDR¬vRÊ∆ˆ6F˜"á&íÊV∆V÷VÁEˆÜÊF∆RÇíê¢6V∆bÊ76W'Dw&VFW"Ü∆ñÊW2¬ê¢6V∆bÊ76W'EG'VRÜ6∆V"ê¢6V∆bÊ76W'DWV¬Üv˜C≥2ñbVÊEˆ∆VgBV«6R%“¬r”áÇrí2FÜRFñ¬7Fñ6∑2˜WBF˜v&BFÜRFWá@¢6V∆bÊ76W'DWV¬Üv˜C%≥"ñbVÊEˆ∆VgBV«6R5“¬r”áÇrê¢V«6S†¢6V∆bÊ76W'DWV¬Üv˜C≥2ñbÊ÷R”“w'F¬rV«6R%“¬s#GÇrê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆72Fˆ˜$'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""$Fˆ˜"◊FÚ‘Fˆ˜"ñ‚6á&ˆ÷óV”¢FÜRvRw26VVFVBG&r¬Ê˜FFñˆ‚ÊBV∆¬÷F˜v‚WV¬óFÜˆ‚w2¬ÊBFÜRV∆¬÷F˜v‚&V∆«ívˆW2FÜW&R‚"" †¢FVbFW7E˜FÜU˜6VVFVEˆG&u˜FÜUˆ˜FñˆÁ5ˆÊE˜FÜUˆÊ˜FFñˆÂˆWV≈˜óFÜˆÁ2á6V∆bì†¢ñ◊˜'B&ÊFˆ–¢ñ◊˜'Bó6óñÁvV&ˆ¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B6ˆ◊ˆÊVÁEˆFˆ7V÷VÁB¬Fˆ˜%ˆG&r¬Fˆ˜%ˆ˜FñˆÁ2¬Fˆ˜%˜f∆ñFFR¬V÷ˆ¶ï˜FÇ¬WÜ◊∆UˆFF¬◊V∆&W''ì3 ¢Fˆ˜"“Fˆ˜%˜f∆ñFFRÜWÜ◊∆UˆFFÇvFˆ˜"ríê¢vóFÇ6W'fU˜vW2á≤vFˆ˜"ÊáF÷¬s¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&Fˆ˜""¬Fˆ˜"ó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆFˆ˜"ÊáF÷¬rê¢6VVG2“≥¬¬"¬r¬"¢¢3¬"¢¢3"“¬##c2¬C#ìCìcs#ìR“#3CU“≤∑&ÊFˆ“Â&ÊFˆ“ÉíÁ&ÊG&ÊvRÉ"¢¢3"íf˜"Úñ‚&ÊvRÉ#ï–¢v˜B“vRÊWf«VFRÇw6VVG2”‚6VVG2Ê÷á2”‚≤6ˆÁ7Br“7v$Fˆ˜"Ê◊V∆&W''ì3"á2ì≤&WGW&‚'&íÊg&ˆ“á∂∆VÊwFÉ¢'“¬Çí”‚rÇíí“ír¬6VVG2ê¢f˜"6VVB¬&˜rñ‚¶óá6VVG2¬v˜Bì†¢vV‚“◊V∆&W''ì3"á6VVBê¢6V∆bÊ76W'DWV¬á&˜r¬∂ÊWáBÜvV‚íf˜"Úñ‚&ÊvRÉ"ï“¬6VVBí2FÜR6÷Rf∆ˆG2¬&óBf˜"&ó@¢6ÜW2“≤É¬í¬ÉR¬í¬ÉR¬Rí¬Éb¬2í¬ÉB¬2í¬ÉcB¬Çí¬Éì2¬2ï–¢66W2“µ∑6VVB¬6˜VÁB¬µ“f˜"6VVBñ‚6VVG2f˜"6˜VÁB¬≤ñ‚6ÜW5–¢v˜B“vRÊWf«VFRÇv66W2”‚66W2Ê÷Ü2”‚7v$Fˆ˜"ÊFˆ˜$G&rÇ‚‚Ê2íír¬66W2ê¢6V∆bÊ76W'DWV¬Üv˜B¬∂Fˆ˜%ˆG&rÇ¶2íf˜"2ñ‚66W5“ê¢v˜B“vRÊWf«VFRÇrÖ∂Fˆ˜"¬6VVG5“í”‚6VVG2Ê÷á2”‚7v$Fˆ˜"ÊFˆ˜$˜FñˆÁ2ÜFˆ˜"¬2íÊ÷ÜÚ”‚∂ÚÊá&Vb¬ÚÊ7W'&VÁB¬ÚÊG&vÂ“íír¬∂Fˆ˜"¬6VVG5≥£c’“ê¢6V∆bÊ76W'DWV¬Üv˜B¬µµ∂ı≤vá&Vbu“¬ı≤v7W'&VÁBu“¬ı≤vG&v‚u’“f˜"Úñ‚Fˆ˜%ˆ˜FñˆÁ2ÜFˆ˜"¬2ï“f˜"2ñ‚6VVG5≥£c’“ê¢2Ê˜FFñˆ„¢&ÊFˆ“÷óÜW2ˆb∂Ê˜v‚ÊBVÊ∂Ê˜v‚V÷ˆ¶í¬'&˜w2¬76W2ÊBf&ñFñˆ‚6V∆V7F˜'2‡¢&Êr“&ÊFˆ“Â&ÊFˆ“ÉRê¢∂Ê˜v‚“∑≤vV÷ˆ¶íu“f˜"ñ‚Fˆ˜%≤wvW2u’“≤≤	˘{¢r¬	¯˙«VfSRr¬	˘[Çr¬	¯È≤u–¢&óG2“∂Ê˜v‚≤≤	˙hBr¬~(i"r¬~(iBr¬~(i"r¬~(iBr¬rr¬u«S3r¬u∆‚r¬u«VfSbr¬rr¬r“r¬vu–¢Ê˜FFñˆÁ2“≤rrÊ¶ˆñ‚á&ÊrÊ6Üˆñ6RÜ&óG2í≤&ÊrÊ6Üˆñ6RÖ≤rr¬ru“íf˜"Úñ‚&ÊvRá&ÊrÁ&ÊFñÁBÉ¬ríííf˜"Úñ‚&ÊvRÉcï–¢Ê˜FFñˆÁ2≥“≤	¯˙(iN˚à‚	˙z“r¬	¯˙(i"	˙z“(i"	¯ÍÇ(iB	˘8≤r¬~(i"r¬	¯˙(i"r¬	¯…(iB	¯…u–¢v˜B“vRÊWf«VFRÇ"""Ö∂Ê˜FW2¬vW5“í”‚Ê˜FW2Ê÷Ü‚”‚≤G'í≤&WGW&‚∂ˆ≥¢7v$Fˆ˜"ÊV÷ˆ¶ïFÇÜ‚¬vW2ó““6F6ÇÜRí≤&WGW&‚∂W'&˜#¢G'VW“““í"""¬∂Ê˜FFñˆÁ2¬Fˆ˜%≤wvW2u’“ê¢f˜"Ê˜FR¬&W7V«Bñ‚¶óÜÊ˜FFñˆÁ2¬v˜Bì†¢G'ì†¢WáV7FVB“≤vˆ≤s¢V÷ˆ¶ï˜FÇÜÊ˜FR¬Fˆ˜%≤wvW2u“ó–¢WÜ6WBf«VTW'&˜#†¢WáV7FVB“≤vW'&˜"s¢G'VW–¢6V∆bÊ76W'DWV¬á&W7V«B¬WáV7FVB¬&W"ÜÊ˜FRíê¢6V∆bÊ76W'Dw&VFW"á7V“Çvˆ≤rñ‚"f˜""ñ‚v˜Bí¬Sê¢6V∆bÊ76W'Dw&VFW"á7V“ÇvW'&˜"rñ‚"f˜""ñ‚v˜Bí¬Sê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇw7v$Fˆ˜"ÊV÷ˆ¶î∂WíÇ/	˘{•«VfSe«S3«VfSR"írí¬ó6óñÁvV&ˆÚÊV÷ˆ¶ïˆ∂WíÇ	˘{•«VfSe«S3«VfSRríê¢2FÜRvRw2fó'7B&VÊFW"WV«2FÜRóFÜˆ‚◊&VÊFW&VB˜FñˆÁ2‡¢áF÷¬“6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&Fˆ˜""¬Fˆ˜"ê¢ñ◊˜'B&P¢6W'fW%˜6ñFR“&RÊfñÊF∆¬á"s∆˜Fñˆ‚f«VS“"Öµ‚%“¢í"r¬áF÷¬ê¢vU˜6ñFR“vRÊWf«VFRÇ%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷Fˆ˜"◊6V∆V7E“˜Fñˆ‚rï“Ê÷ÜÚ”‚ÚÊvWDGG&ñ'WFRÇwf«VRríí"ê¢6V∆bÊ76W'DWV¬Ö∑bÁ&W∆6RÇrf◊≤r¬rbríf˜"bñ‚6W'fW%˜6ñFU“¬vU˜6ñFRê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜FÜUˆFˆ˜%ˆG&w5˜FÜUˆÜVFñÊw5˜óFÜˆÂ˜w&˜FUˆÊE˜6ó5˜FÜV’ˆñÂ˜FÜUˆ∆ÊwVvRá6V∆bì†¢""/	˘™¢Fˆ˜"vÜ˜6RvW27FÊBVÊFW"ÜVFñÊw2áFÇì¢Fˆ˜"Êß2G&w2FÜRw&˜W2ÊBÊ÷W2Fˆ˜%ˆáF÷¬w&˜FR¬ÊB	¯…w2v˜&G2&V6Ä¢FÜRw&˜W¬FÜR6V6ˆÊBÜVFñÊrÊBFÜRÊ÷R‚	˘;ˆ‚Ê'&˜rvñÊF˜rÜVFñÊrFÜB∆VG2Ê÷Ró2óG2V÷ˆ¶í¬FÜR&˜róB6Ü˜vV@¢7Fó2¬ÊB2FÜRvRw2fˆ˜BFÜRV∆¬÷F˜v‚F∂W2	˘:bw2&ˆˆ“‚"" ¢ñ◊˜'Bó6óñÁvV&ˆ¢7V2“≤w66ÜV÷s¢w7v"÷Fˆ˜"Ûr¬v7W'&VÁBs¢r‚ˆÊáF÷¬r¬v≤s¢¬wvW2s¢∞¢≤vV÷ˆ¶ís¢	¯˙r¬v∆&V¬s¢tÜˆ÷Rr¬vá&Vbs¢r‚ˆÜˆ÷RÊáF÷¬w“¬≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢tr¬vá&Vbs¢r‚ˆÊáF÷¬r¬wFÇs¢≤	˙{ò>X[ru◊“¿¢≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢~YÀYª2r¬vá&Vbs¢r‚ˆ"ÊáF÷¬r¬wFÇs¢≤	˙{ò>X[rr¬	˙©8*é8:Æ8*"u◊“¬≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢t2r¬vá&Vbs¢r‚ˆ2ÊáF÷¬r¬wFÇs¢≤	˘®&ˆ¶V7G2u◊’◊–¢&˜r“ó6óñÁvV&ˆÚÊFˆ˜%ˆáF÷¬á7V2¬6ˆ◊7C’G'VRê¢Fˆ2“ó6óñÁvV&ˆÚÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√“s∆÷ñ‚6∆73“'Ví◊vR#„∆É‰¬ˆÉ„¬ˆ÷ñ„‚r≤&˜p¢≤ó6óñÁvV&ˆÚÊ÷ˆGV∆U˜67&óBáó6óñÁvV&ˆÚÊß5˜6˜W&6RÇvFˆ˜"Êß2ríí¬FóF∆S“tr¬773◊ó6óñÁvV&ˆÚÊ'VÊF∆VEˆ772Çíê¢fˆ˜B“ó6óñÁvV&ˆÚÁ7F◊˜vU˜6ó¶Ráó6óñÁvV&ˆÚÁ&VÊFW%ˆFˆ7V÷VÁBÇ2FÜR6÷RFˆ˜"2FÜRvRw2fˆ˜B¬vóFÇ∆ñÊ≤ÊB	˘:`¢G'W7FVEˆáF÷√“s∆÷ñ‚6∆73“'Ví◊vR#„∆É‰¬ˆÉ„¬ˆ÷ñ„‚p¢≤ó6óñÁvV&ˆÚÊFˆ˜%ˆáF÷¬á7V2¬fˆ˜C’G'VR¬∆ñÊ∑3’∑≤vV÷ˆ¶ís¢	˘
br¬v∆&V¬s¢uÇr¬vá&Vbs¢váGG3¢ÚˆWÜ◊∆RÊ6ˆ“Úw’“¬6ó¶S’G'VRê¢≤ó6óñÁvV&ˆÚÊ÷ˆGV∆U˜67&óBáó6óñÁvV&ˆÚÊß5˜6˜W&6RÇvFˆ˜"Êß2ríí¬FóF∆S“tr¬773◊ó6óñÁvV&ˆÚÊ'VÊF∆VEˆ772Çííê¢vóFÇ6W'fU˜vW2á≤vÊáF÷¬s¢Fˆ2¬vfˆ˜BÊáF÷¬s¢fˆ˜G“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢scÇ¬vÜVñváBs¢cC“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çr6Fˆ˜%∂FF÷Fˆ˜%˜&VGï“rê¢G&v‚“vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÊñÊÊW$ÖD‘¬"ê¢6V∆bÊ76W'DWV¬ÜG&v‚Á&W∆6RÇr6V∆V7FVC“""r¬rríÁ&W∆6RÇrFó6&∆VC“""r¬rrí¬&RÁ6V&6Çá"vFF÷Fˆ˜"◊6V∆V7C‚Ç‚¢ì¬˜6V∆V7C‚r¬&˜rï≥“Á&W∆6RÇr6V∆V7FVBFó6&∆VBr¬rríê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7FVD˜FñˆÁ5≥“ÁFWáD6ˆÁFVÁB"í¬	¯[˚àÚÜ7W'&VÁBírê¢vRÊWf«VFRÇ"""Çí”‚≤6ˆÁ7B&˜Ç“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr6Fˆ˜"rì≤&˜ÇÊFF6WBÊ∆Êr“vV‚s∞¢&˜ÇÊFF6WBÁv˜&G2“•4Ù‚Á7G&ñÊvñgíá≤~ò>X[rs¢uFˆˆ«2r¬~8*é8:Æ8*"s¢t&V2r¬~YÀYª2s¢t÷w“ì≤&˜ÇÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇwVí÷∆Êrríí“"""ê¢6ñB“vRÊWf«VFRÇ%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷Fˆ˜"◊6V∆V7E“˜Fw&˜Wrï“Ê÷Ür”‚∂rÊ∆&V¬¬≤‚‚ÊrÊ6Üñ∆G&VÂ“Ê÷ÜÚ”‚ÚÁFWáD6ˆÁFVÁBï“í"ê¢6V∆bÊ76W'DWV¬á6ñB¬µ≤	˙{Fˆˆ«2r¬≤	¯[˚àÚÜ7W'&VÁBír¬	˙©&V2(¢	¯[˚àÚ÷u’“¬≤	˘®&ˆ¶V7G2r¬≤	¯[˚àÚ2u’’“ê¢&˜w2“%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF÷Fˆ˜"◊6V∆V7E“˜Fñˆ‚rï“Ê÷ÜÚ”‚∂ÚÁFWáD6ˆÁFVÁB¬ÚÊvWDGG&ñ'WFRÇv&ñ÷∆&V¬rï“í ¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁf«VR“r‚ˆ"ÊáF÷¬r"í2∆6RvR6WBÜfñWrw2ê¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢3ì"¬vÜVñváBs¢cC“í2	˘;Ê'&˜s¢FÜRÜVFñÊró2óG2V÷ˆ¶í¿¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7FVD˜FñˆÁ5≥“ÁFWáD6ˆÁFVÁB””“	˙©(¢	¯[˚àÚ÷r"í2ÊBFÜR&˜r7Fó0¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2í¬µ≤	¯˙Üˆ÷Rr¬ÊˆÊU“¬≤	¯[˚àÚÜ7W'&VÁBír¬ÊˆÊU“¬≤	˙©(¢	¯[˚àÚ÷r¬	˙©&V2(¢	¯[˚àÚ÷u“¬≤	¯[˚àÚ2r¬ÊˆÊU’“ê¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢scÇ¬vÜVñváBs¢cC“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7FVD˜FñˆÁ5≥“ÁFWáD6ˆÁFVÁB””“	˙©&V2(¢	¯[˚àÚ÷r"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá&˜w2ï≥%“¬≤	˙©&V2(¢	¯[˚àÚ÷r¬ÊˆÊU“ê¢fóG2“"""Çí”‚≤6ˆÁ7Bfˆ˜B“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"ÇrÁVí÷Fˆ˜"÷fˆ˜Brí¬6V∆V7B“fˆ˜BÁVW'ï6V∆V7F˜"Çw6V∆V7Brì∞¢&WGW&‚∂vWD6ˆ◊WFVE7Gñ∆RÜfˆ˜BÁVW'ï6V∆V7F˜"ÇrÁVí÷Fˆ˜"◊6ó¶RrííÊFó7∆í¬÷FÇÁ&˜VÊBá6V∆V7BÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁvñGFÇí¬fˆ˜BÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÊÜVñváB¿¢vWD6ˆ◊WFVE7Gñ∆Rá6V∆V7BíÁFWáD˜fW&f∆˜r¬Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ√“ñÊÊW%vñGFÖ““"" ¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆfˆ˜BÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çr6Fˆ˜%∂FF÷Fˆ˜%˜&VGï“rê¢6Ü˜v‚¬vñFR¬F∆¬¬7WB¬ñÁ6ñFR“vRÊWf«VFRÜfóG2ê¢6V∆bÊ76W'DWV¬Çá6Ü˜v‚¬7WB¬ñÁ6ñFRí¬Çv&∆ˆ6≤r¬vV∆∆ó6ó2r¬G'VRíê¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢3ì"¬vÜVñváBs¢cC“ê¢6Ü˜v‚¬Ê'&˜r¬ÜVñváB¬7WB¬ñÁ6ñFR“vRÊWf«VFRÜfóG2ê¢6V∆bÊ76W'DWV¬Çá6Ü˜v‚¬ÜVñváB¬7WB¬ñÁ6ñFRí¬Çv&∆ˆ6≤r¬F∆¬¬vV∆∆ó6ó2r¬G'VRíê¢6V∆bÊ76W'EG'VRÉ¬Ê'&˜r¬vñFRê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜FÜUˆ6ˆ◊7E˜V∆∆F˜vÂˆvˆW5˜FÜW&UˆÊE˜FÜU˜6÷UˆFˆ˜%ˆ˜VÁ5ˆgFW%˜FÜU˜vïˆ&6≤á6V∆bì†¢""/	˘™¢Fˆ˜%ˆáF÷¬Ü6ˆ◊7C’G'VRíˆ‚GvÚvW3¢ˆÊ«í	˘™¢ÊBFÜRV∆¬÷F˜v‚&RG&v‚ÜˆÊRSgÇ&˜rí¬6Üˆñ6RvˆW2FÜW&R¬FÜR'&˜w6W"w0¢˜v‚ví&6≤6Ü˜w2FÜR7W'&VÁBvRvñ‚¬FÜR6÷RFˆ˜"˜VÁ26V6ˆÊBFñ÷R¬ÊBwV&B6‚7Fñ∆¬7F˜G&ó‚"" ¢ñ◊˜'Bó6óñÁvV&ˆ¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'BFˆ˜%ˆáF÷¿¢vW5ˆˆb“∆÷&F7W'&VÁC¢≤w66ÜV÷s¢w7v"÷Fˆ˜"Ûr¬v7W'&VÁBs¢7W'&VÁB¬v≤s¢¬wvW2s¢∞¢≤vV÷ˆ¶ís¢	¯˙r¬v∆&V¬s¢tÜˆ÷Rr¬vá&Vbs¢r‚ˆÜˆ÷RÊáF÷¬w“¬≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢tr¬vá&Vbs¢r‚ˆÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢t"r¬vá&Vbs¢r‚ˆ"ÊáF÷¬w’◊–¢Fˆ2“∆÷&F7W'&VÁB¬v˜&G3¢ó6óñÁvV&ˆÚÁ&VÊFW%ˆFˆ7V÷VÁBÄ¢G'W7FVEˆáF÷√÷bs∆÷ñ‚6∆73“'Ví◊vR#„∆ÉñC“&ÜW&R#Á∑v˜&G7”¬ˆÉ„¬ˆ÷ñ„‚r≤Fˆ˜%ˆáF÷¬ávW5ˆˆbÜ7W'&VÁBí¬6ˆ◊7C’G'VRê¢≤ó6óñÁvV&ˆÚÊ÷ˆGV∆U˜67&óBáó6óñÁvV&ˆÚÊß5˜6˜W&6RÇvFˆ˜"Êß2ríí¬FóF∆S◊v˜&G2¬773◊ó6óñÁvV&ˆÚÊ'VÊF∆VEˆ772Çíê¢6Ü˜v‚“"Çí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7FVD˜FñˆÁ5≥“ÁFWáD6ˆÁFVÁB ¢vóFÇ6W'fU˜vW2á≤vÊáF÷¬s¢Fˆ2Çr‚ˆÊáF÷¬r¬trí¬v"ÊáF÷¬s¢Fˆ2Çr‚ˆ"ÊáF÷¬r¬t"rí¬vÜˆ÷RÊáF÷¬s¢s«ñC÷ÜW&S‰ÑÙ‘S¬˜‚w“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢cC“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çr6Fˆ˜%∂FF÷Fˆ˜%˜&VGï“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6Ü˜v‚í¬	¯[˚àÚÜ7W'&VÁBírê¢G&v‚“vRÊWf«VFRÇ%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çr6Fˆ˜"¢rï“Êfñ«FW"ÜR”‚RÊˆfg6WE&VÁBbbRÁFtÊ÷R”“tıDîÙ‚rbbRÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁvñGFÇ‚íÊ÷ÜR”‚RÁFtÊ÷Rí"ê¢6V∆bÊ76W'DWV¬ÜG&v‚¬≤tƒ$T¬r¬u5‚r¬u4TƒT5Bu“í2	˘™¢ÊBFÜRV∆¬÷F˜v„¢ÊÚÜVFñÊr¬'WGFˆ‚˜"Ê˜FFñˆ‡¢&˜Ç¬6V∆V7B“vRÊ∆ˆ6F˜"Çr6Fˆ˜"ríÊ&˜VÊFñÊuˆ&˜ÇÇí¬vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü&˜Ö≤vÜVñváBu“¬Sb¬FV«F”í2ˆÊR&˜p¢6V∆bÊ76W'Dw&VFW$WV¬á6V∆V7E≤vÜVñváBu“¬Cê¢6V∆bÊ76W'D∆W74WV¬á6V∆V7E≤wÇu“≤6V∆V7E≤wvñGFÇu“¬vñGFÇê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ6∆ñVÁEvñGFÇrí¬ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÊWf«VFRÇvR”‚RÊ∆&V«5≥“ÁFWáD6ˆÁFVÁBrí¬	˘™§Fˆ˜"◊FÚ‘Fˆ˜"rí2óG2Ê÷Ró2&V@¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯[˚àÚ"rê¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆ"ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çr6Fˆ˜%∂FF÷Fˆ˜%˜&VGï“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6Ü˜v‚í¬	¯[˚àÚ"Ü7W'&VÁBírê¢vRÊvıˆ&6≤Çí2FÜR'&˜w6W"w2˜v‚ví&6∞¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆÊáF÷¬rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚á6Ü˜v‚≤"””“	¯[˚àÚÜ7W'&VÁBír"ê¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯[˚àÚ"rí2FÜR6÷RFˆ˜"¬6V6ˆÊBFñ÷P¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆ"ÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çr6Fˆ˜%∂FF÷Fˆ˜%˜&VGï“rê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF◊Ví÷Fˆ˜%“ríÊFDWfVÁD∆ó7FVÊW"ÇwVí÷Fˆ˜"÷∆VfRr¬R”‚RÁ&WfVÁDFVfV«BÇí¬∂ˆÊ6S¢G'VW“í"ê¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯˙Üˆ÷Rrí2wV&B7F˜2FÜRG&ó≤ÊÚ7FGW2∆ñÊRó2ÊVVFV@¢6V∆bÊ76W'DWV¬ávRÁW&¬¬˜&ñvñ‚≤rˆ"ÊáF÷¬rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRá6Ü˜v‚í¬	¯[˚àÚ"Ü7W'&VÁBírê¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“ríÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯˙Üˆ÷Rrê¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆÜˆ÷RÊáF÷¬rê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6ÜW&RríÁFWáEˆ6ˆÁFVÁBÇí¬tÑÙ‘Rrê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜FÜU˜V∆∆F˜vÂˆvˆW5˜FÜW&Uˆ6Âˆ&U˜7F˜VEˆÊEˆG&w5ˆvñ‚á6V∆bì†¢ñ◊˜'Bß6ˆ‡¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B6ˆ◊ˆÊVÁEˆFˆ7V÷VÁB¬Fˆ˜%ˆ˜FñˆÁ2¬Fˆ˜%˜f∆ñFFP¢7V2“≤w66ÜV÷s¢w7v"÷Fˆ˜"Ûr¬v7W'&VÁBs¢r‚ˆFˆ˜"ÊáF÷¬r¬v≤s¢"¬w6VVBs¢2¬wvW2s¢∞¢≤vV÷ˆ¶ís¢	¯˙r¬v∆&V¬s¢tÜˆ÷Rr¬vá&Vbs¢r‚ˆÜˆ÷RÊáF÷¬w“¬≤vV÷ˆ¶ís¢	˘™¢r¬v∆&V¬s¢tFˆ˜"r¬vá&Vbs¢r‚ˆFˆ˜"ÊáF÷¬w“¿¢≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢tr¬vá&Vbs¢r‚ˆÊáF÷¬r¬vw&˜Ws¢vFó66˜fW"w“¬≤vV÷ˆ¶ís¢	¯[˚àÚr¬v∆&V¬s¢t"r¬vá&Vbs¢r‚ˆ"ÊáF÷¬r¬vw&˜Ws¢vFó66˜fW"w“¿¢≤vV÷ˆ¶ís¢	¯h‚r¬v∆&V¬s¢t2r¬vá&Vbs¢r‚ˆ2ÊáF÷¬r¬vw&˜Ws¢vFó66˜fW"w“¬≤vV÷ˆ¶ís¢	¯ir¬v∆&V¬s¢tBr¬vá&Vbs¢r‚ˆBÊáF÷¬6g&rr¬vw&˜Ws¢vFó66˜fW"w’◊–¢Fˆ˜"“Fˆ˜%˜f∆ñFFRá7V2ê¢vW2“≤vFˆ˜"ÊáF÷¬s¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&Fˆ˜""¬7V2í¬vÜˆ÷RÊáF÷¬s¢s«FóF∆SÊÜˆ÷S¬˜FóF∆S„«ñC÷ÜW&S‰ÑÙ‘S¬˜‚r¬vÊáF÷¬s¢s«ñC÷ÜW&S‰¬˜‚r¿¢v"ÊáF÷¬s¢s«ñC÷ÜW&S‰#¬˜‚r¬v2ÊáF÷¬s¢s«ñC÷ÜW&S‰3¬˜‚r¬vBÊáF÷¬s¢s«ñC÷ÜW&S‰C¬˜‚w–¢vóFÇ6W'fU˜vW2ávW2í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢vRÊFEˆñÊóE˜67&óBÇwvñÊF˜rÂı˜&ÊB“≥„#R¬„U”≤÷FÇÁ&ÊFˆ““Çí”‚vñÊF˜rÂı˜&ÊBÁ6ÜñgBÇíÛÚ„sRrê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆFˆ˜"ÊáF÷¬rê¢6V∆V7B“vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“rê¢∆&V«2“∆÷&F¢∂ÚÁFWáEˆ6ˆÁFVÁBÇíf˜"Úñ‚vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“˜Fñˆ‚ríÊ∆¬Çï–¢6V∆bÊ76W'DWV¬Ü∆&V«2Çï≥“¬	¯˙Üˆ÷Rrê¢6V∆bÊ76W'Dñ‚Ç	˘™¢Fˆ˜"Ü7W'&VÁBír¬∆&V«2Çíê¢6V∆bÊ76W'EG'VRávRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊6V∆V7E“˜Fñˆ„¶Fó6&∆VBríÁFWáEˆ6ˆÁFVÁBÇíÊVÊG7vóFÇÇrÜ7W'&VÁBíríê¢2G&rvñ„¢FÜRvRñ6∑26VVBvóFÇ÷FÇÁ&ÊFˆ“ÊB6Ü˜w2WÜ7F«ívÜBóFÜˆ‚G&w2f˜"FÜB6VVB‡¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"÷G&u“ríÊ6∆ñ6≤Çê¢6VVB“ñÁBÉ„#R¢C#ìCìcs#ìbê¢WáV7FVB“∂b'∂ı≤vV÷ˆ¶íu◊“∂ı≤v∆&V¬u◊“"≤ÇrÜ7W'&VÁBírñbı≤v7W'&VÁBu“V«6Rrríf˜"Úñ‚Fˆ˜%ˆ˜FñˆÁ2ÜFˆ˜"¬6VVBï–¢6V∆bÊ76W'DWV¬Ü∆&V«2Çí¬WáV7FVBê¢6V∆bÊ76W'Dñ‚Übw6VVB∑6VVG“r¬vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊7FGW5“ríÁFWáEˆ6ˆÁFVÁBÇíê¢2wV&B6‚7F˜FÜRG&ó¢Ê˜FÜñÊr˜VÁ2ÊBFÜRV∆¬÷F˜v‚vˆW2&6≤‡¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF◊Ví÷Fˆ˜%“ríÊFDWfVÁD∆ó7FVÊW"ÇwVí÷Fˆ˜"÷∆VfRr¬R”‚RÁ&WfVÁDFVfV«BÇí¬∂ˆÊ6S¢G'VW“í"ê¢6V∆V7BÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯˙Üˆ÷Rrê¢6V∆bÊ76W'DWV¬ávRÁW&¬¬˜&ñvñ‚≤rˆFˆ˜"ÊáF÷¬rê¢6V∆bÊ76W'Dñ‚Çu7FññÊrÜW&Rr¬vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊7FGW5“ríÁFWáEˆ6ˆÁFVÁBÇíê¢2˜FÜW'vó6RóBvˆW2FÜW&R¬g&v÷VÁBñÊ6«VFVB‡¢6V∆V7BÁ6V∆V7Eˆ˜Fñˆ‚Ü∆&V√“	¯˙Üˆ÷Rrê¢vRÁvóEˆf˜%˜W&¬Çr¢¢ˆÜˆ÷RÊáF÷¬rê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr6ÜW&RríÁFWáEˆ6ˆÁFVÁBÇí¬tÑÙ‘Rrê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆFˆ˜"ÊáF÷¬rê¢F&vWB“ÊWáBÜÚf˜"Úñ‚Fˆ˜%ˆ˜FñˆÁ2ÜFˆ˜"íñbı≤vG&v‚u“ê¢6V∆V7BÁ6V∆V7Eˆ˜Fñˆ‚ÜñÊFWÉ’∂íf˜"í¬Úñ‚VÁV÷W&FRÜFˆ˜%ˆ˜FñˆÁ2ÜFˆ˜"ííñbı≤vá&Vbu“”“F&vWE≤vá&Vbu’’≥“ê¢vRÁvóEˆf˜%˜W&¬Çr¢¢r≤F&vWE≤vá&Vbu“Ê«7G&óÇr‚ríê¢2FÜRÊ˜FFñˆ‚ÊV¬6Ü˜w2FÜRvW2ñ‚˜&FW"¬vóFÇFÜRví&6≥≤‚VÊ∂Ê˜v‚V÷ˆ¶í6Ü˜w2FÜR&ˆ&∆V“ÊBÊÚ∆ó7B‡¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆFˆ˜"ÊáF÷¬rê¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"÷Ê˜FFñˆÂ“ríÊfñ∆¬Ç	¯˙(iB	¯[˚àÚrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊FÖ“ríÊ∆≈˜FWáEˆ6ˆÁFVÁG2Çí¬≤r‚ˆÜˆ÷RÊáF÷¬r¬r‚ˆÊáF÷¬r¬r‚ˆÜˆ÷RÊáF÷¬u“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊FÖ“ríÊfó'7BÊvWEˆGG&ñ'WFRÇvá&Vbrí¬r‚ˆÜˆ÷RÊáF÷¬rê¢vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"÷Ê˜FFñˆÂ“ríÊfñ∆¬Ç	¯˙(i"	˙hBrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"◊FÖ“∆íríÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'Dñ‚ÇwVÊ∂Ê˜v‚vRV÷ˆ¶ír¬vRÊ∆ˆ6F˜"Çu∂FF÷Fˆ˜"÷Ê˜FU“ríÁFWáEˆ6ˆÁFVÁBÇíê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆726ˆÊ6«W6ñˆ‰'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""&6ˆÊ6«W6ñˆÂˆáF÷¬Ç3#cíh©^zãÛ2”bíñ‚6á&ˆ÷óV“ˆ‚ÜˆÊRÉ3ìÉÉCBíÊB2ÉCCÉìì¢gV∆¬◊vñGFÇ&˜ÇvóFÇFÜñ6≤7F'FñÊr&"ñ‡¢FÜRFÜV÷Rw26ˆ∆˜W"¬&ˆ∆BFóF∆R¬&VF&∆RFWáBÊBFóF∆Rñ‚WfW'íFÜV÷Ráv&‚ñ‚óG2˜v‚6ˆ∆˜W"í¬ÊÚ˜fW&f∆˜r¬Ê˜FÜñÊr÷˜fW2‚"" †¢FVbFW7E˜FÜUˆ&˜Öˆó5ˆgV∆≈˜vñGFÖˆÊE˜&VF&∆UˆñÂˆWfW'ï˜FÜV÷Rá6V∆bì†¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B4‰DîDDUıDÑT‘U2¬DÑT‘U2¬6ˆ◊ˆÊVÁEˆFˆ7V÷VÁ@¢vUˆáF÷¬“6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇv6ˆÊ6«W6ñˆ‚r¬tˆ6ˆÊ6«W6ñˆÂ˜vóFÖˆˆ∆ˆÊu˜VÊ'&ˆ∂VÂ˜v˜&EÚr¢B¬Fˆ7V÷VÁE˜FóF∆S“t6ˆÊ6«W6ñˆ‚rê¢v&‚“VíÊ6ˆÊ6«W6ñˆÂˆáF÷¬áG'W7FVEˆáF÷√“s«V√„∆∆ì‰6ÜV6≤FÜRFVF∆ñÊR„¬ˆ∆ì„¬˜V√‚r¬FóF∆S“t6WFñˆ‚r¬FˆÊS“wv&‚rê¢vUˆáF÷¬“vUˆáF÷¬Á&W∆6RÇs¬ˆ÷ñ„‚r¬bs«ñC“&&Vf˜&R#‰&ˆGíFWáB„¬˜Á∑v&Á”¬ˆ÷ñ„‚r¬ê¢vóFÇ6W'fU˜vW2á≤v6ˆÊ6«W6ñˆ‚ÊáF÷¬s¢vUˆáF÷«“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"fñWw˜'B¬F˜V6Çñ‚Çá≤wvñGFÇs¢3ì¬vÜVñváBs¢ÉCG“¬G'VRí¬á≤wvñGFÇs¢CC¬vÜVñváBs¢ì“¬f«6Ríì†¢vóFÇ6V∆bÁ7V%FW7BáfñWw˜'C◊fñWw˜'Bì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊fñWw˜'B¬Ü5˜F˜V6É◊F˜V6Ç¬ó5ˆ÷ˆ&ñ∆S◊F˜V6Çê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ6ˆÊ6«W6ñˆ‚ÊáF÷¬rê¢&˜ÜW2“vRÊ∆ˆ6F˜"ÇrÁVí÷6ˆÊ6«W6ñˆ‚rê¢WáV7BÜ&˜ÜW2íÁFıˆÜfUˆ6˜VÁBÉ"ê¢WáV7BávRÊvWEˆ'ï˜&ˆ∆RÇvÊ˜FRr¬Ê÷S“t6WFñˆ‚rííÁFıˆÜfUˆ6˜VÁBÉê¢÷ñ‚“vRÊ∆ˆ6F˜"Çr6&Vf˜&RríÊ&˜VÊFñÊuˆ&˜ÇÇê¢f˜"íñ‚É¬ì†¢&˜Ç“&˜ÜW2ÊÁFÇÜííÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü&˜Ö≤wvñGFÇu“¬÷ñÂ≤wvñGFÇu“¬FV«F”í2gV∆¬vñGFÇˆbFÜRFWáB6ˆ«V÷‡¢v“&˜ÜW2ÊÁFÇÉíÊ&˜VÊFñÊuˆ&˜ÇÇï≤wíu““÷ñÂ≤wíu““÷ñÂ≤vÜVñváBu–¢6V∆bÊ76W'Dw&VFW$WV¬Üv¬#2í26WB'Bg&ˆ“FÜR&ˆGíFWá@¢7Gñ∆R“&˜ÜW2ÊÁFÇÉíÊWf«VFRÇ&"”‚≤6ˆÁ7B2“vWD6ˆ◊WFVE7Gñ∆RÜ"ì≤&WGW&‚∑2Ê&˜&FW$∆VgEvñGFÇ¬2Ê&˜&FW%F˜vñGFÇ¬ ¢"vWD6ˆ◊WFVE7Gñ∆RÜ"ÁVW'ï6V∆V7F˜"Çw7G&ˆÊrrííÊfˆÁEvVñváB¬ ¢""Ê∆7DV∆V÷VÁD6Üñ∆BÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÊ&˜GFˆ““"ÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÊ&˜GFˆ“¬ ¢""Êfó'7DV∆V÷VÁD6Üñ∆BÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜“"ÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁF˜¬ ¢"'6Tf∆ˆBÜvWD6ˆ◊WFVE7Gñ∆RÜ"Êfó'7DV∆V÷VÁD6Üñ∆BíÊfˆÁE6ó¶RíÚ'6Tf∆ˆBÜvWD6ˆ◊WFVE7Gñ∆RÜ"Ê∆7DV∆V÷VÁD6Üñ∆BíÊfˆÁE6ó¶Rï““"ê¢6V∆bÊ76W'DWV¬á7Gñ∆U≥£%“¬≤sgÇr¬sÇu“ê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFó"“w'F¬r"í2FÜR&"ó2ˆ‚FÜR7F'FñÊrVFvP¢6V∆bÊ76W'DWV¬Ü&˜ÜW2ÊÁFÇÉíÊWf«VFRÇ&"”‚∂vWD6ˆ◊WFVE7Gñ∆RÜ"íÊ&˜&FW%&ñváEvñGFÇ¬vWD6ˆ◊WFVE7Gñ∆RÜ"íÊ&˜&FW$∆VgEvñGFÖ“"í¬≤sgÇr¬sÇu“ê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊFó"“v«G"r"ê¢6V∆bÊ76W'Dw&VFW$WV¬ÜñÁBá7Gñ∆U≥%“í¬sê¢6V∆bÊ76W'D∆W72Ü'2á7Gñ∆U≥5“≤≤"í¬í2ÊÚ7G&í÷&vñ‚VÊFW"FÜR&ˆGí‚‚‡¢6V∆bÊ76W'D∆W72Ü'2á7Gñ∆U≥E“““"í¬í2‚‚‚˜"˜fW"FÜRFóF∆P¢6V∆bÊ76W'D∆÷˜7DWV¬á7Gñ∆U≥U“¬„R¬∆6W3”"í2FÜRFóF∆R∆óGF∆R∆&vW ¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇrí¬fñWw˜'E≤wvñGFÇu“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊvWDÊñ÷FñˆÁ2ÇíÊ∆VÊwFÇrí¬ê¢f˜"FÜV÷Rñ‚Ç•DÑT‘U2¬§4‰DîDDUıDÑT‘U2ì†¢vRÊWf«VFRÇwB”‚Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷R“Br¬FÜV÷Rê¢6VV‚“µ–¢f˜"íñ‚É¬ì†¢fr¬FóF∆R¬&r¬&"¬66VÁB¬vUˆ&r“&˜ÜW2ÊÁFÇÜííÊWf«VFRÄ¢b&"”‚∑≤6ˆÁ7B&v"“µ$t'“¬2“vWD6ˆ◊WFVE7Gñ∆RÜ"í¬B“vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ&ˆGíì≤ ¢"&WGW&‚∑&v"á2Ê6ˆ∆˜"í¬&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜ"ÁVW'ï6V∆V7F˜"Çw7G&ˆÊrrííÊ6ˆ∆˜"í¬&v"á2Ê&6∂w&˜VÊD6ˆ∆˜"í¬ ¢"&v"á2Ê&˜&FW$∆VgD6ˆ∆˜"í¬&v"ÜBÊvWE&˜W'Gïf«VRÜ"ÊFF6WBÁVïFˆÊRÚr“◊Ví÷FÊvW"r¢r“◊Ví÷66VÁBríí¬ ¢"&v"ÜBÊ&6∂w&˜VÊD6ˆ∆˜"ï““"ê¢6V∆bÊ76W'Dw&VFW$WV¬Ü6ˆÁG&7E˜&FñÚÜfr¬&rí¬B„R¬áFÜV÷R¬í¬fr¬&ríê¢6V∆bÊ76W'Dw&VFW$WV¬Ü6ˆÁG&7E˜&FñÚáFóF∆R¬&rí¬B„R¬áFÜV÷R¬í¬FóF∆R¬&ríê¢6V∆bÊ76W'DWV¬Ü&"¬66VÁB¬áFÜV÷R¬ííí2FÜR&"ó2FÜRFÜV÷Rw26ˆ∆˜W ¢6V∆bÊ76W'DÊ˜DWV¬Ü&r¬vUˆ&r¬áFÜV÷R¬ííí2vóFÇv6Ç&VÜñÊBFÜRFWá@¢6VV‚ÊVÊBÜ&"ê¢6V∆bÊ76W'DÊ˜DWV¬á6VVÂ≥“¬6VVÂ≥“¬FÜV÷Rí2v&‚Ü2óG2˜v‚6ˆ∆˜W ¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆72Ê˜Fñ6T'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""&Ê˜Fñ6UˆáF÷¬Ç3#cíh©^zãÛ2”ííñ‚6á&ˆ÷óV“ˆ‚ÜˆÊRÉ3ìÉÉCB¬F˜V6ÇíÊB2ÉCCÉì¬÷˜W6RÊB∂Wó2ì¢FÜR&ÊB7FÊG27Fñ∆¬Ê@¢w&2¬óG2∆ñÊ≤ó2B∆V7BCGÇÊBó2&V6ÜVB'íF¬6∆ñ6≤˜"F"ÊBVÁFW"¬óBó2&VF&∆Rñ‚WfW'íFÜV÷R¬ÊBñÊÊVB&Ê@¢7Fó2BFÜR&˜GFˆ“ˆbFÜRvñÊF˜rvÜñ∆RFÜRvR67&ˆ∆«2‚"" †¢FVbFW7E˜FÜUˆ&ÊE˜7FÊG5˜7Fñ∆≈˜w&5ˆÊEˆóG5ˆ∆ñÊµ˜v˜&∑5ˆ'ï˜Fˆ6∆ñ6µˆÊEˆ∂Wó2á6V∆bì†¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B4‰DîDDUıDÑT‘U2¬DÑT‘U2¬6ˆ◊ˆÊVÁEˆFˆ7V÷VÁ@¢FWáB“u66ÜVGV∆VB÷ñÁFVÊÊ6RFˆÊñváBg&ˆ“##£FÚ#3£≤6fñÊr÷ífñ¬GW&ñÊrFÜBÜ˜W"¬6Ú∆V6R6fRñ˜W"v˜&≤fó'7B‚p¢vUˆáF÷¬“6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇvÊ˜Fñ6Rr¬FWáB¬á&Vc“r6ÊWw2r¬∆ñÊµˆ∆&V√“u&VB÷˜&Rr¬ñC“v„r¬Fˆ7V÷VÁE˜FóF∆S“tÊ˜Fñ6Rrê¢ñÊÊVB“VíÊÊ˜Fñ6UˆáF÷¬ÇuñÊÊVEˆ&ÊE˜vóFÖˆÂ˜VÊ'&ˆ∂VÂ˜v˜&EÚr¢2¬∆&V√“uv&ÊñÊrr¬FˆÊS“wv&‚r¬ñÊÊVC’G'VR¬ñC“v„"r¬á&Vc“r6VÊBr¬∆ñÊµˆ∆&V√“~(¢rê¢fñ∆∆W"“s«‰fñ∆∆W"„¬˜‚r¢É ¢vUˆáF÷¬“vUˆáF÷¬Á&W∆6RÇs¬ˆ÷ñ„‚r¬bw∂fñ∆∆W'”∆É"ñC“&ÊWw2#‰ÊWw3¬ˆÉ#Á∂fñ∆∆W'◊∑ñÊÊVG”«ñC“&VÊB#‰VÊB„¬˜„¬ˆ÷ñ„‚r¬ê¢vóFÇ6W'fU˜vW2á≤vÊ˜Fñ6RÊáF÷¬s¢vUˆáF÷«“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"fñWw˜'B¬F˜V6Çñ‚Çá≤wvñGFÇs¢3ì¬vÜVñváBs¢ÉCG“¬G'VRí¬á≤wvñGFÇs¢CC¬vÜVñváBs¢ì“¬f«6Ríì†¢vóFÇ6V∆bÁ7V%FW7BáfñWw˜'C◊fñWw˜'Bì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊fñWw˜'B¬Ü5˜F˜V6É◊F˜V6Ç¬ó5ˆ÷ˆ&ñ∆S◊F˜V6Çê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆÊ˜Fñ6RÊáF÷¬rê¢&ÊB“vRÊvWEˆ'ï˜&ˆ∆RÇw&Vvñˆ‚r¬Ê÷S“tÊ˜Fñ6Rrê¢∆ñÊ≤“&ÊBÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S“u&VB÷˜&Rrê¢FWáEˆ&˜Ç“&ÊBÊ∆ˆ6F˜"ÇrÁVí÷Ê˜Fñ6R◊FWáBríÊ&˜VÊFñÊuˆ&˜ÇÇê¢∆ñÊR“&ÊBÊ∆ˆ6F˜"ÇrÁVí÷Ê˜Fñ6R◊FWáBríÊWf«VFRÇwB”‚'6Tf∆ˆBÜvWD6ˆ◊WFVE7Gñ∆RáBíÊ∆ñÊTÜVñváBírê¢ñbF˜V6É†¢6V∆bÊ76W'Dw&VFW"áFWáEˆ&˜Ö≤vÜVñváBu“¬∆ñÊR¢„Rí2óBw&2ñÁ7FVBˆb67&ˆ∆∆ñÊp¢V«6S†¢6V∆bÊ76W'D∆W72áFWáEˆ&˜Ö≤vÜVñváBu“¬∆ñÊR¢"„Rí2B÷˜7BGvÚ∆ñÊW2ˆ‚0¢∆&V¬¬∆&˜Ç“&ÊBÊ∆ˆ6F˜"ÇrÁVí÷Ê˜Fñ6R÷∆&V¬ríÊ&˜VÊFñÊuˆ&˜ÇÇí¬∆ñÊ≤Ê&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W72Ü'2Ü∆&V≈≤wíu“≤∆&V≈≤vÜVñváBu“Ú"“∆&˜Ö≤wíu““∆&˜Ö≤vÜVñváBu“Ú"í¬"í2∆&V¬¬FWáB¬∆ñÊ≤ñ‚&˜p¢vVˆ÷WG'í“&ÊBÊWf«VFRÇ""&"”‚≤6ˆÁ7B"“R”‚RÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇí¬“"ÁVW'ï6V∆V7F˜"Çvrí¬B“Fˆ7V÷VÁBÊ7&VFU&ÊvRÇì∞¢BÁ6V∆V7DÊˆFT6ˆÁFVÁG2Üì≤6ˆÁ7Bv˜&B“BÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇì∞¢&WGW&‚∂&ÊC¢"Ü"í¬∆&V√¢"Ü"Êfó'7DV∆V÷VÁD6Üñ∆Bí¬FWáC¢"Ü"Ê6Üñ∆G&VÂ≥“í¬∆ñÊ≥¢"Üí¬v˜&G““"""ê¢r“vVˆ÷WG'ê¢6V∆bÊ76W'Dw&VFW$WV¬Üu≤v∆&V¬u’≤v∆VgBu““u≤v&ÊBu’≤v∆VgBu“¬bí2FFñÊrñÁ6ñFRFÜR&Ê@¢6V∆bÊ76W'D∆W72Üu≤v∆&V¬u’≤vÜVñváBu“¬3í2FÜR∆&V¬ó2Ê˜B7G&WF6ÜV@¢6V∆bÊ76W'D∆W72Ü'2Üu≤wv˜&Bu’≤v∆VgBu““u≤v∆ñÊ≤u’≤v∆VgBu““Çí¬í2FÜR∆ñÊ≤Ü2&ˆˆ“&˜VÊBóG2v˜&B‚‚‡¢6V∆bÊ76W'D∆W72Ü'2ÇÜu≤wv˜&Bu’≤wF˜u“≤u≤wv˜&Bu’≤v&˜GFˆ“u“íÚ"“Üu≤v∆ñÊ≤u’≤wF˜u“≤u≤v∆ñÊ≤u’≤v&˜GFˆ“u“íÚ"í¬í2‚‚‚6VÁG&V@¢ñbF˜V6É†¢6V∆bÊ76W'Dw&VFW$WV¬Üu≤v∆ñÊ≤u’≤wF˜u“¬u≤wFWáBu’≤v&˜GFˆ“u““í2FÜR∆ñÊ≤w&2ˆÁFÚóG2˜v‚∆ñÊP¢V«6S†¢6V∆bÊ76W'Dw&VFW$WV¬Üu≤wFWáBu’≤v∆VgBu““u≤v∆&V¬u’≤w&ñváBu“¬"í2v&WGvVV‚∆&V¬ÊBFWá@¢f˜"F&vWBñ‚Ü∆ñÊ≤¬vRÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S“~(¢ríì†¢&˜Ç“F&vWBÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'Dw&VFW$WV¬Ü&˜Ö≤vÜVñváBu“¬CBê¢6V∆bÊ76W'Dw&VFW$WV¬Ü&˜Ö≤wvñGFÇu“¬CBê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇrí¬fñWw˜'E≤wvñGFÇu“ê¢7Fñ∆¬“vRÊWf«VFRÇ%≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬ÇrÁVí÷Ê˜Fñ6R¬ÁVí÷Ê˜Fñ6R¢rï“Ê÷ÜR”‚≤6ˆÁ7B2“vWD6ˆ◊WFVE7Gñ∆RÜRì≤ ¢"&WGW&‚∑2ÊÊñ÷Fñˆ‰Ê÷R¬2ÁG&Á6f˜&“¬2ÁvÜóFU76R¬2Ê˜fW&f∆˜uÖ““í"ê¢6V∆bÊ76W'DWV¬á∑GW∆Rá2íf˜"2ñ‚7Fñ∆«“¬≤ÇvÊˆÊRr¬vÊˆÊRr¬vÊ˜&÷¬r¬wfó6ñ&∆Rró“í2Ê˜FÜñÊr÷˜fW2˜"67&ˆ∆«0¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊvWDÊñ÷FñˆÁ2ÇíÊ∆VÊwFÇrí¬ê¢f˜"FÜV÷Rñ‚Ç•DÑT‘U2¬§4‰DîDDUıDÑT‘U2ì†¢vRÊWf«VFRÇwB”‚Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷R“Br¬FÜV÷Rê¢&'2“µ–¢f˜"Ê÷Rñ‚ÇtÊ˜Fñ6Rr¬uv&ÊñÊrrì†¢fr¬∆&V¬¬∆ñÊ∂2¬&r¬&"¬vUˆ&r“vRÊvWEˆ'ï˜&ˆ∆RÇw&Vvñˆ‚r¬Ê÷S÷Ê÷RíÊWf«VFRÄ¢b&"”‚∑≤6ˆÁ7B&v"“µ$t'“¬2“vWD6ˆ◊WFVE7Gñ∆RÜ"í¬“"ÁVW'ï6V∆V7F˜"Çvrí«¬#≤ ¢"&WGW&‚∑&v"á2Ê6ˆ∆˜"í¬&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜ"Êfó'7DV∆V÷VÁD6Üñ∆BíÊ6ˆ∆˜"í¬&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜíÊ6ˆ∆˜"í¬ ¢"&v"á2Ê&6∂w&˜VÊD6ˆ∆˜"í¬&v"á2Ê&˜&FW%F˜6ˆ∆˜"í¬&v"ÜvWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ&ˆGííÊ&6∂w&˜VÊD6ˆ∆˜"ï““"ê¢f˜"6ˆ∆˜W"ñ‚Üfr¬∆&V¬¬∆ñÊ∂2ì†¢6V∆bÊ76W'Dw&VFW$WV¬Ü6ˆÁG&7E˜&FñÚÜ6ˆ∆˜W"¬&rí¬B„R¬áFÜV÷R¬Ê÷R¬6ˆ∆˜W"¬&ríê¢6V∆bÊ76W'DÊ˜DWV¬Ü&r¬vUˆ&r¬áFÜV÷R¬Ê÷Ríê¢&'2ÊVÊBÜ&"ê¢6V∆bÊ76W'DÊ˜DWV¬Ü&'5≥“¬&'5≥“¬FÜV÷Rí2v&‚Ü2óG2˜v‚6ˆ∆˜W ¢ñ‚“vRÊvWEˆ'ï˜&ˆ∆RÇw&Vvñˆ‚r¬Ê÷S“uv&ÊñÊrrê¢vRÊWf«VFRÇwvñÊF˜rÁ67&ˆ∆≈FÚÉ¬írê¢&˜Ç“ñ‚Ê&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W72Ü'2á&˜Ö≤wíu“≤&˜Ö≤vÜVñváBu““fñWw˜'E≤vÜVñváBu“í¬í2ñÊÊVBFÚFÜR&˜GFˆ“BFÜRF˜‚‚‡¢vRÊWf«VFRÇwvñÊF˜rÁ67&ˆ∆≈FÚÉ¬Fˆ7V÷VÁBÊ&ˆGíÁ67&ˆ∆ƒÜVñváBÚ2írê¢&˜Ç“ñ‚Ê&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'D∆W72Ü'2á&˜Ö≤wíu“≤&˜Ö≤vÜVñváBu““fñWw˜'E≤vÜVñváBu“í¬í2‚‚‚ÊBvÜñ∆R67&ˆ∆∆ñÊp¢fó'7B“&ÊBÊ&˜VÊFñÊuˆ&˜ÇÇê¢vRÊWf«VFRÇwvñÊF˜rÁ67&ˆ∆≈FÚÉ¬írê¢6V∆bÊ76W'Dw&VFW"Ü&ÊBÊ&˜VÊFñÊuˆ&˜ÇÇï≤wíu“¬fó'7E≤wíu“í2FÜR∆ñ‚&ÊB67&ˆ∆«2vívóFÇFÜRvP¢ñbF˜V6É†¢∆ñÊ≤ÁFÇê¢V«6S†¢∆ñÊ≤Ê6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&∆ˆ6Fñˆ‚ÊÜ6Ç””“r6ÊWw2r"ê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆÊ˜Fñ6RÊáF÷¬rê¢ñbÊ˜BF˜V6É†¢f˜"Úñ‚&ÊvRÉì¢2∂Wñ&ˆ&C¢F"FÚFÜR∆ñÊ≤¬VÁFW ¢vRÊ∂Wñ&ˆ&BÁ&W72ÇuF"rê¢ñbvRÊWf«VFRÇ&Fˆ7V÷VÁBÊ7FófTV∆V÷VÁBÊ6∆74∆ó7BÊ6ˆÁFñÁ2ÇwVí÷Ê˜Fñ6R÷∆ñÊ≤rí"ì†¢'&V∞¢˜WF∆ñÊR“vRÊWf«VFRÇ%∂vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ7FófTV∆V÷VÁBíÊ˜WF∆ñÊU7Gñ∆R¬vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÊ7FófTV∆V÷VÁBíÊ˜WF∆ñÊUvñGFÖ“"ê¢6V∆bÊ76W'DWV¬Ü˜WF∆ñÊR¬≤w6ˆ∆ñBr¬s7Çu“ê¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtVÁFW"rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç&∆ˆ6Fñˆ‚ÊÜ6Ç””“r6ÊWw2r"ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆726ˆ˜&FñÊFW4'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""%FÜR6ˆ˜&FñÊFRFˆˆ¬ñ‚6á&ˆ÷óV”¢WfW'í'V∆RWV«2óFÜˆ‚w2ÜÊB6ÚFÜRF'BFW7G2rí¬ÊBFÜRvRv˜&∑2‚"" †¢FVb6W'fU˜vRá6V∆bì†¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B6ˆ◊ˆÊVÁEˆFˆ7V÷VÁ@¢&WGW&‚6W'fU˜vW2á≤v6ˆ˜&BÊáF÷¬s¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&6ˆ˜&FñÊFW2"ó“ê†¢FVbFW7E˜7G&ñváE˜&VfW&VÊ6U˜vóFÖˆ˜FñˆÊ≈ˆ∆ÊF÷&∑5˜vóFÜ˜WEˆ∆ˆ6Fñˆ‚á6V∆bì†¢∆6W2“∑≤&ñB#¢&"¬&∆&V¬#¢%7F'B"¬&∆B#¢¬&∆ˆ‚#¢“¿¢≤&ñB#¢&""¬&∆&V¬#¢$FW7FñÊFñˆ‚""¬&∆B#¢¬&∆ˆ‚#¢“¿¢≤&ñB#¢&2"¬&∆&V¬#¢%V&∆ñ27FFñˆ‚2"¬&∆B#¢„¬&∆ˆ‚#¢„W“¿¢≤&ñB#¢&B"¬&∆&V¬#¢$˜WG6ñFRB"¬&∆B#¢„"¬&∆ˆ‚#¢„W’–¢7V2“≤&ñB#¢'&˜WFR"¬'ˆñÁB#¢≤&∆B#£¬&∆ˆ‚#£¬&∆&V¬#¢%7F'B'“¬&VÊB#ß≤&∆B#£¬&∆ˆ‚#£¬&∆&V¬#¢$FW7FñÊFñˆ‚"'“¿¢'&FóW2#£3S¬'∆6W2#ß∆6W2¬&∆ÊF÷&∑2#•≤&2"¬&B%◊–¢FVbFˆ7V÷VÁBÜFFì†¢&WGW&‚VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√◊VíÊ6ˆ˜&FñÊFU˜&˜WFUˆáF÷¬ÜFFí¿¢67&óG3“Ç"‚ˆß2ˆ6ˆ˜&FñÊFR◊&˜WFRÊß2"¬í¿¢773◊VíÊ'VÊF∆VEˆ772Çí∑VíÊ6ˆ˜&FñÊFU˜&˜WFUˆ772Çíê¢÷ˆGV∆W2“∂b&ß2˜∂Ê÷W“#¢VíÊß5˜6˜W&6RÜÊ÷Ríf˜"Ê÷Rñ‚Ç&6ˆ˜&FñÊFW2Êß2"¬&6ˆ˜&FñÊFR◊&˜WFRÊß2"ó–¢vóFÇ6W'fU˜vW2á≤'&˜WFRÊáF÷¬#¢Fˆ7V÷VÁBá7V2í¬&V◊GíÊáF÷¬#¢Fˆ7V÷VÁBá≤¢ß7V2¬&∆ÊF÷&∑2#•µ◊“í¬¢¶÷ˆGV∆W7“í2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇ¬FÜV÷Rñ‚ÇÉ3#¬&÷ˆFW&‚"í¬É#É¬&vóFáV"÷∆ñ∂R"íì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇ¬FÜV÷S◊FÜV÷Rì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#ßvñGFÇ¬&ÜVñváB#£É“ê¢W'&˜'2¬˜WG6ñFR“µ“¬µ–¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊˆ‚Ç'&WVW7B"¬∆÷&F&WVW7C¢˜WG6ñFRÊVÊBá&WVW7BÁW&¬íñbÊ˜B&WVW7BÁW&¬Á7F'G7vóFÇÜ˜&ñvñ‚íV«6RÊˆÊRê¢vRÊFEˆñÊóE˜67&óBÇ""'vñÊF˜rÊ∆ˆ6Fñˆ‰6∆«3”∂f˜"Ü6ˆÁ7BÊ÷Rˆb≤&vWD7W'&VÁE˜6óFñˆ‚"¬'vF6Ö˜6óFñˆ‚%“ê¢ÊfñvF˜"ÊvVˆ∆ˆ6FñˆÂ∂Ê÷U”“Çì”Á∑vñÊF˜rÊ∆ˆ6Fñˆ‰6∆«2≤≥∑Fá&˜rW'&˜"Ç&∆ˆ6Fñˆ‚&WVW7FVB"ó”≤"""ê¢vRÊv˜FÚÜ˜&ñvñ‚≤"˜&˜WFRÊáF÷¬"ê¢vRÊWf«VFRÇ'FÜV÷S”ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁVïFÜV÷S◊FÜV÷R"«FÜV÷Rê¢&W7V«C◊vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊&W7V«E“"ê¢WáV7Bá&W7V«BíÁFıˆ&U˜fó6ñ&∆RÇê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7V÷÷'ï“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ#„#∂“ÚRì„+"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7V÷÷'ï“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ%r#s„+"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷∆ÊF÷&∑5“∆í"ííÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷∆ÊF÷&∑5“∆í"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ%V&∆ñ27FFñˆ‚2"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷÷&∂W%“"ííÁFıˆÜfUˆ6˜VÁBÉ2ê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊ñ6µ“"íÁ6V∆V7Eˆ˜Fñˆ‚Ç&2"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷ˆ'6W'fFñˆÂ“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ#„"“Ú∆VgB"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF÷ˆ'6W'fFñˆ‚÷∆ñÊU“"ííÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷÷&∂W%“"ííÁFıˆÜfUˆ6˜VÁBÉ2í26V∆V7FVB∆ÊF÷&≤Ê˜BGW∆ñ6FR6ó&6∆P¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7v“"íÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7V÷÷'ï“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ#„#∂“Úr#s„+"ê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊ñ6µ“"íÁ6V∆V7Eˆ˜Fñˆ‚Ç&2"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷ˆ'6W'fFñˆÂ“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ#„"“Ú&ñváB"ê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7F'E“"íÊfñ∆¬Ç#ì√3í"ê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊6Ü˜u“"íÊ6∆ñ6≤Çê¢WáV7Bá&W7V«BíÁFıˆ&UˆÜñFFV‚Çê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷÷&∂W%“"ííÁFıˆÜfUˆ6˜VÁBÉê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7F'E“"íÊfñ∆¬Ç#√sí"ê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷VÊE“"íÊfñ∆¬Ç#¬”sí"ê¢vRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊6Ü˜u“"íÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR◊7V÷÷'ï“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ###"„3í∂“ÚRì„+"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷∆ÊF÷&≤◊7FGW5“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ$ÊÚ6F∆ˆwVR∆ÊF÷&∑2"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷÷&∂W%“"ííÁFıˆÜfUˆ6˜VÁBÉ"ê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ√“ñÊÊW%vñGFÇ"íê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ'vñÊF˜rÊ∆ˆ6Fñˆ‰6∆«2"í√ê¢6V∆bÊ76W'DWV¬Ü˜WG6ñFR≈µ“ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2≈µ“ê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆV◊GíÊáF÷¬"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷∆ÊF÷&≤◊7FGW5“"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ$ÊÚ∆ÊF÷&≤6F∆ˆwVR7W∆ñVB"ê¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊&˜WFR÷÷&∂W%“"ííÁFıˆÜfUˆ6˜VÁBÉ"ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆñÊóFñ≈˜∆6Uˆ÷F6ÜW5ˆ&Vf˜&UˆÊEˆgFW%ˆ&ñÊFñÊrá6V∆bì†¢FVb∆6RÜñB¬∆B¬∆ˆ‚ì†¢&WGW&‚≤&ñB#¢ñB¬&∆&V¬#¢ñB≤"¬c‚"¬&∆B#¢∆B¬&∆ˆ‚#¢∆ˆÁ–†¢66W2“∞¢Ç&÷F6ÜVB"¬3R„cÉ3C¬3í„sccS¿¢∑∆6RÇ&fó'7B"¬3R„cÉ3B¬3í„sccRí¬∆6RÇ&GW∆ñ6FR"¬3R„cÉ3C"¬3í„sccS"í¿¢∆6RÇ&˜FÜW""¬3R„r¬3í„rï“¬&fó'7B"í¿¢Ç'VÊ÷F6ÜVB"¬3R„cÉ3C¬3í„sccR¬∑∆6RÇ&˜FÜW""¬3R„cÉ3B¬3í„sccRï“¬""í¿¢Ç'¶W&Ú"¬”„¬¬∑∆6RÇ'FñÁí"¬”„¬í¬∆6RÇ'¶W&Ú"¬¬ï“¬'¶W&Ú"í¿¢Ç&V◊Gí"¬¬¬µ“¬ÊˆÊRí¿¢–¢vW2“∑–¢f˜"FÜV÷Rñ‚Ç&÷ˆFW&‚"¬&vóFáV"÷∆ñ∂R"ì†¢f˜"∆Êrñ‚Ç&¶"¬&V‚"ì†¢v˜&G2“≤'∆6R#¢.YÀx+í"¬&g&VR#¢.àzÆyKXZ^X©≤'“ñb∆Êr”“&¶"V«6R≤'∆6R#¢%∆6R"¬&g&VR#¢$g&VRñÁWB'–¢'G2“VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6ˆ˜&FñÊFW2"ê¢&ˆGí“""Ê¶ˆñ‚áVíÊ6ˆ˜&FñÊFW5ˆáF÷¬á≤&ñB#¢ñB¬'v˜&G2#¢v˜&G2¬'ˆñÁB#¢≤&∆B#¢∆B¬&∆ˆ‚#¢∆ˆÁ“¿¢'∆6W2#¢∆6W7“íf˜"ñB¬∆B¬∆ˆ‚¬∆6W2¬Úñ‚66W2ê¢vW5∂b'∑FÜV÷W“◊∂∆Êw“ÊáF÷¬%““VíÁ&VÊFW%ˆFˆ7V÷VÁBáFÜV÷S◊FÜV÷R¬773◊VíÊ'VÊF∆VEˆ772Çí≤'G5≤&772%“¿¢G'W7FVEˆáF÷√“s∆÷ñ‚6∆73“'Ví◊vR#‚r≤&ˆGí≤s¬ˆ÷ñ„‚r≤VíÊ÷ˆGV∆U˜67&óBá'G5≤&ß2%“íê¢vóFÇ6W'fU˜vW2ávW2í2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢f˜"Ê÷Rñ‚vW3†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇ¬vS÷Ê÷Rì†¢f˜"VÊ&∆VBñ‚Ñf«6R¬G'VRì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢É“¬¶f˜67&óEˆVÊ&∆VC÷VÊ&∆VB¿¢∆ˆ6∆S“&¶‘•"ñbÊ÷RÊVÊG7vóFÇÇ"÷¶ÊáF÷¬"íV«6R&V‚’U2"ê¢W'&˜'2“µ–¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤"Ú"≤Ê÷Rê¢ñbVÊ&∆VC†¢WáV7BávRÊ∆ˆ6F˜"Ç%∂FF◊Ví÷6ˆ˜&E’∂FF÷ß5“"ííÁFıˆÜfUˆ6˜VÁBÜ∆V‚Ü66W2íê¢f˜"ñB¬Ú¬Ú¬Ú¬WáV7FVBñ‚66W3†¢6V∆V7B“vRÊ∆ˆ6F˜"Üb"7∂ñG“∂FF◊∆6U“"ê¢ñbWáV7FVBó2ÊˆÊS†¢WáV7Bá6V∆V7BíÁFıˆÜfUˆ6˜VÁBÉê¢V«6S†¢WáV7Bá6V∆V7BíÁFıˆÜfU˜f«VRÜWáV7FVBê¢ñbVÊ&∆VC†¢&˜Ç“vRÊ∆ˆ6F˜"Ç"6÷F6ÜVB"ê¢&˜ÇÊ∆ˆ6F˜"Ç%∂FF◊∆6U“"íÁ6V∆V7Eˆ˜Fñˆ‚Ç&˜FÜW""ê¢WáV7BÜ&˜ÇÊ∆ˆ6F˜"Ç%∂FF÷∆E“"ííÁFıˆÜfU˜f«VRÇ#3R„s"ê¢&˜ÇÊ∆ˆ6F˜"Ç%∂FF◊∆6U“"íÁ6V∆V7Eˆ˜Fñˆ‚Ç&fó'7B"ê¢WáV7BÜ&˜ÇÊ∆ˆ6F˜"Ç%∂FF◊∆6U“"ííÁFıˆÜfU˜f«VRÇ&fó'7B"ê¢WáV7BÜ&˜ÇÊ∆ˆ6F˜"Ç%∂FF÷∆E“"ííÁFıˆÜfU˜f«VRÇ#3R„cÉ3C"ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜∆6W5˜ñÁ5ˆÊE˜6Ü&Uˆg&ˆ’ˆ˜7V5ˆñÂˆÊ˜FÜW%ˆ∆ÊwVvRá6V∆bì†¢""/	˘8“6ˆ˜&FñÊFW5ˆáF÷¬á7V2ì¢∆6Rñ6∂VBg&ˆ“FÜR∆ó7Bfñ∆«2FÜRˆñÁB¬	˘8¬ñÁ27Fíñ‚FÜó2'&˜w6W"ÜÊB6ˆ÷R&6≤gFW"&V∆ˆBí¿¢FÜR∆ñÊ≤FÚˆñÁB˜VÁ2óBvóFÇóG2Ê÷RÊB&FóW2¬FÜR∆6W2ñÁ6ñFRFÜR&FóW2&R∆ó7FVB¬ÊBFÜRv˜&G2&RFÜR7V2w2˜v‚‡¢5t%Ùtîe6∂VW26ˆ◊ˆÊVÁB÷6ˆ˜&FñÊFW2ÊvñbÜ'F∂∆ñ"Êvñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“í‚"" ¢7V2“≤vñBs¢v÷r¬wˆñÁBs¢≤v∆Bs¢3R„cÉ3B¬v∆ˆ‚s¢3í„sccR¬v∆&V¬s¢~i€K™ŒöxRw“¬wñÁ2s¢w7v"◊FW7B◊ñÁ2Ûr¬w6Ü&Rs¢G'VR¿¢w∆6W2s¢∑≤vñBs¢wFˆ∑ñÚ◊7FFñˆ‚r¬v∆&V¬s¢~i€K™ŒöxRr¬v∆Bs¢3R„cÉ3B¬v∆ˆ‚s¢3í„sccR¬vá&Vbs¢r66óFñW2◊7˜B◊7FFñˆ‚w“¿¢≤vñBs¢wFˆ∑ñÚ◊F˜vW"r¬v∆&V¬s¢~i€K™Œ8+˛8:˛8;¬r¬v∆Bs¢3R„cSÉSÉ¬v∆ˆ‚s¢3í„sCSC37’“¿¢wv˜&G2s¢≤wFóF∆Rs¢	˘8“YÀYª5U$Œ8;æ[™~jâû89N8;>yYû8(r¬v∆VBs¢~{z˛[™n8;æ{XŒ[™n8æ8(í∆R÷28Çvˆˆv∆R÷28‚U$¬8).KŸŒhâ8"r¬w∆6Rs¢~YÀx+û8).8é8(û8br¬vg&VRs¢~àzÆyKXZ^X©≤r¿¢vÊ÷Rs¢~YÀx+ûYﬁ˚»éKªæhH˛˚»ír¬wñ‚s¢	˘8¬89N8;>yYû8(r¬w&Wñ‚s¢	˘8¬89N8;>8).iªNikr¬wVÁñ‚s¢~äz>ôöBr¬wñÊÊVBs¢~89N8;>yYû8(8~8Ó8~8˛8"r¬vÊı˜ñÁ2s¢~89N8;>8˛8Ó88.8(Æ8Ó8æ8)>8"r¿¢w6fVBs¢~8>8Ó89n8:û8*n8+n8æK˘ﬁZŸé8~8Ó8~8˛8"r¬w#s¢~YÀx+û8Ó8Úr¬wˆñÁEˆˆÊ«ís¢~YÀx+û8Ó8Úr¬w&FóW2s¢~XÿÆ[ËC¢∂Á““r¬wvóFÜñ‚s¢w∂ÁﬁKªn˚»éKäﬁ[¯>8æ8(û8ÓyªN{yÆãyﬁô∫.˚»ír¿¢v6˜ñVBs¢~8+>89N8;Œ8~8Ó8~8˛8"r¬wf∆ñBs¢~i»ûX´û8~8û8"r¬v&E˜ˆñÁBs¢~{z˛[™n8˛(â#ì8	√ì8{XŒ[™n8˛(â#É8	√É8Ói[X
N8).XZ^X©æ8~8n8˛88^8N8"r¬v∆ñÊ≤s¢~YÀx+û8:Æ8;>8*Úw◊–¢vóFÇ6W'fU˜vW2á≤v÷ÊáF÷¬s¢VíÊ6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&6ˆ˜&FñÊFW2"¬7V2ó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢6ˆÁFWáB“'&˜w6W"ÊÊWuˆ6ˆÁFWáBáfñWw˜'C◊≤wvñGFÇs¢Sc¬vÜVñváBs¢CÉ“¬W&÷ó76ñˆÁ3’≤v6∆ó&ˆ&B◊&VBr¬v6∆ó&ˆ&B◊w&óFRu“ê¢vR“6ˆÁFWáBÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ÷ÊáF÷¬rê¢&˜Ç“vRÊ∆ˆ6F˜"Çr6÷∂FF◊Ví÷6ˆ˜&E’∂FF÷ß5“rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇw7v$6ˆ˜&FñÊFW2Ê&ñÊD6ˆ˜&FñÊFW2ÇíÊ∆VÊwFÇrí¬í2&˜VÊBˆÊ6S¢6V6ˆÊB6∆¬fñÊG2Ê˜FÜñÊrÊWp¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"ÇvÉ"ríÊñÊÊW%˜FWáBÇí¬	˘8“YÀYª5U$Œ8;æ[™~jâû89N8;>yYû8(rê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊7FGW5“ríÊñÊÊW%˜FWáBÇí¬~i»ûX´û8~8û8"rê¢6V∆bÊ76W'Dñ‚Ç~i€K™ŒöxRr¬&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ˆñÁB◊&WfñWu“ríÊñÊÊW%˜FWáBÇíê¢6V∆bÊ76W'Dñ‚Çs3R„cÉ3Cr¬&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ˆñÁB◊&WfñWu“ríÊñÊÊW%˜FWáBÇíê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊∆6U“ríÊñÁWE˜f«VRÇí¬wFˆ∑ñÚ◊7FFñˆ‚rí2FÜR7F'FñÊrˆñÁBó2∆6RˆbFÜR∆ó7@¢6V∆bÊ76W'Dñ‚Çs3R„cÉ3Cr¬&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“&vˆˆv∆R%“ríÊvWEˆGG&ñ'WFRÇvá&Vbríê¢∆ñÊ≤“˜&ñvñ‚≤rˆ÷ÊáF÷√ˆ∆C”3R„cÉ3Cf∆ˆ„”3í„sccSfÊ÷S“TSbSîBT#TSBT$T2TSíTrSÉRg&FóW5ˆ””p¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“'∆6R%“ríÊvWEˆGG&ñ'WFRÇvá&Vbrí¬∆ñÊ≤≤r66óFñW2◊7˜B◊7FFñˆ‚rí2∆6RˆbFÜó2vR∂VW2FÜRˆñÁ@¢6V∆bÊ76W'Dó4ÊˆÊRÜ&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“'∆6R%“ríÊvWEˆGG&ñ'WFRÇwF&vWBríí2(
bÊB˜VÁ2ÜW&R¬Ê˜Bñ‚ÊWrF ¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“&vˆˆv∆R%“ríÊvWEˆGG&ñ'WFRÇwF&vWBrí¬uˆ&∆Ê≤rê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF÷ÊV&'í÷6˜VÁE“ríÊñÊÊW%˜FWáBÇí¬sKªn˚»éKäﬁ[¯>8æ8(û8ÓyªN{yÆãyﬁô∫.˚»írê¢6V∆bÊ76W'Dñ‚Ç~YÀx+û8:Æ8;>8*Û¢r≤∆ñÊ≤¬&˜ÇÊ∆ˆ6F˜"Çu∂FF◊6Ü&R◊FWáE“ríÊñÁWE˜f«VRÇíê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆íríÊ∆≈ˆñÊÊW%˜FWáG2Çí¬≤~89N8;>8˛8Ó88.8(Æ8Ó8æ8)>8"u“ê¢6“ÊÜˆ∆BÉìê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÂ“ríÊ6∆ñ6≤Çí2	˘8¬∂WB¬vóFÇóG2Ê÷RÊB&FóW0¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF÷Ê˜FU“ríÊñÊÊW%˜FWáBÇí¬~89N8;>yYû8(8~8Ó8~8˛8"rê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÂ“ríÊñÊÊW%˜FWáBÇí¬	˘8¬89N8;>8).iªNikrê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñ‚◊7F˜&vU“ríÊñÊÊW%˜FWáBÇí¬~8>8Ó89n8:û8*n8+n8æK˘ﬁZŸé8~8Ó8~8˛8"rê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“ríÁ67&ˆ∆≈ˆñÁFı˜fñWuˆñeˆÊVVFVBÇê¢6“ÊÜˆ∆BÉìê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊∆6U“ríÁ6V∆V7Eˆ˜Fñˆ‚ÇwFˆ∑ñÚ◊F˜vW"rí2Ê˜FÜW"∆6S¢FÜRfñV∆G2fˆ∆∆˜p¢6V∆bÊ76W'DWV¬Ö∂&˜ÇÊ∆ˆ6F˜"Übu∂FF◊∂∑’“ríÊñÁWE˜f«VRÇíf˜"≤ñ‚Çv∆Br¬v∆ˆ‚r¬vÊ÷Rrï“¬≤s3R„cSÉSÉr¬s3í„sCSC32r¬~i€K™Œ8+˛8:˛8;¬u“ê¢6V∆bÊ76W'EG'VRÜ&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“'∆6R%“ríÊó5ˆÜñFFV‚Çíí2FÜó2ˆÊRÜ2ÊÚvRˆbóG2˜v‡¢&˜ÇÊ∆ˆ6F˜"ÇvñÁWE∑GóS“'&FñÚ%’∑f«VS“#%“ríÊ6ÜV6≤Çí2FÜRˆñÁBˆÊ«ì¢ÊÚ&V¬ÊÚ∆ó7@¢6V∆bÊ76W'EG'VRÜ&˜ÇÊ∆ˆ6F˜"Çu∂FF÷ÊV&'ï“ríÊó5ˆÜñFFV‚Çíê¢6V∆bÊ76W'DÊ˜Dñ‚Ç~XÿÆ[ËBr¬&˜ÇÊ∆ˆ6F˜"Çu∂FF◊6Ü&R◊FWáE“ríÊñÁWE˜f«VRÇíê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÂ“ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬Ö∑FWáBÁ7∆óBÇu∆‚rï≥“f˜"FWáBñ‚&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆íríÊ∆≈ˆñÊÊW%˜FWáG2Çï“¬≤~i€K™ŒöxRr¬~i€K™Œ8+˛8:˛8;¬u“ê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆í7‚ríÊ∆≈ˆñÊÊW%˜FWáG2Çí¬≤~XÿÆ[ËC¢“r¬~YÀx+û8Ó8Úu“ê¢&˜ÇÊ∆ˆ6F˜"ÇvñÁWE∑GóS“'&FñÚ%’∑f«VS“&7W7Fˆ“%“ríÊ6ÜV6≤Çê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊&FóW5“ríÊfñ∆¬Çs3Srí2&˜FÇ∆6W2&RñÁ6ñFR2„R∂“ˆbFÜRF˜vW ¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF÷ÊV&'í÷6˜VÁE“ríÊñÊÊW%˜FWáBÇí¬s.Kªn˚»éKäﬁ[¯>8æ8(û8ÓyªN{yÆãyﬁô∫.˚»írê¢ÊV"“&˜ÇÊ∆ˆ6F˜"Çu∂FF÷ÊV&'í÷∆ó7E“∆írê¢6V∆bÊ76W'DWV¬ÜÊV"ÊÁFÇÉíÊñÊÊW%˜FWáBÇí¬~i€K™Œ8+˛8:˛8;¬É“írê¢6V∆bÊ76W'E&VvWÇÜÊV"ÊÁFÇÉíÊñÊÊW%˜FWáBÇí¬"uÓi€K™ŒöxR¬É5≥’∆E∆B’¬íBrê¢6V∆bÊ76W'DWV¬ÜÊV"ÊÁFÇÉíÊ∆ˆ6F˜"ÇvríÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'DWV¬ÜÊV"ÊÁFÇÉíÊ∆ˆ6F˜"ÇvríÊ6˜VÁBÇí¬ê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷6˜ì“&∆ñÊ≤%“ríÊ6∆ñ6≤Çê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷Ê˜FU“r¬Ü5˜FWáC“~8+>89N8;Œ8~8Ó8~8˛8"ríÁvóEˆf˜"Çí2FÜR6∆ó&ˆ&BÁ7vW'2÷ˆ÷VÁB∆FW ¢6˜ñVB“vRÊWf«VFRÇvÊfñvF˜"Ê6∆ó&ˆ&BÁ&VEFWáBÇírê¢6V∆bÊ76W'DWV¬Ü6˜ñVB¬˜&ñvñ‚≤rˆ÷ÊáF÷√ˆ∆C”3R„cSÉSÉf∆ˆ„”3í„sCSC32fÊ÷S“TSbSîBT#TSBT$T2TS2SÉ"T$bTS2SÉ2TbTS2SÉ2T$2g&FóW5ˆ””3Srê¢vRÊWf«VFRÇ"""Çí”‚≤ˆ&¶V7BÊFVfñÊU&˜W'GíÜÊfñvF˜"¬v6∆ó&ˆ&Br¬∑f«VS¢∑w&óFUFWáC¢7ñÊ2Çí”‚≤Fá&˜rW'&˜"ÇvFVÊñVBrì≤◊◊“ì∞¢Fˆ7V÷VÁBÊWÜV46ˆ÷÷ÊB“6ˆ÷÷ÊB”‚≤vñÊF˜rÊˆ∆Eví“Fˆ7V÷VÁBÊ7FófTV∆V÷VÁBÁf«VS≤&WGW&‚6ˆ÷÷ÊB””“v6˜ís≤”≤“"""ê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷6˜ì“&∆R%“ríÊ6∆ñ6≤Çí2ÊÚ6∆ó&ˆ&C¢FÜRˆ∆Bví¬6V∆V7FVBfñV∆@¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷Ê˜FU“r¬Ü5˜FWáC“~8+>89N8;Œ8~8Ó8~8˛8"ríÁvóEˆf˜"Çê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwvñÊF˜rÊˆ∆Evírí¬&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“&∆R%“ríÊvWEˆGG&ñ'WFRÇvá&Vbríê¢vRÊWf«VFRÇ"Çí”‚≤Fˆ7V÷VÁBÊWÜV46ˆ÷÷ÊB“Çí”‚f«6S≤“"ê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷6˜ì“&vˆˆv∆R%“ríÊ6∆ñ6≤Çí2ÊVóFÜW#¢FÜRFWáBó2∆VgB6V∆V7FV@¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷Ê˜FU“r¬Ü5˜FWáC“t6˜V∆BÊ˜B6˜íríÁvóEˆf˜"Çê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊6Ü&R◊FWáE“ríÊñÁWE˜f«VRÇí¬&˜ÇÊ∆ˆ6F˜"Çu∂FF÷˜V„“&vˆˆv∆R%“ríÊvWEˆGG&ñ'WFRÇvá&Vbríê¢6V∆bÊ76W'EG'VRÜ&˜ÇÊ∆ˆ6F˜"Çu∂FF◊6Ü&R◊FWáE“ríÊWf«VFRÇvfñV∆B”‚Fˆ7V÷VÁBÊ7FófTV∆V÷VÁB””“fñV∆BbbfñV∆BÁ6V∆V7Fñˆ‰VÊB“fñV∆BÁ6V∆V7FñˆÂ7F'B””“fñV∆BÁf«VRÊ∆VÊwFÇríê¢vRÁ&V∆ˆBÇí2FÜRñÁ2&RFÜó2'&˜w6W"w0¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆íríÊ6˜VÁBÇí¬"ê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆í'WGFˆ‚ríÊÁFÇÉ"íÊ6∆ñ6≤Çí2˜V‚FÜRF˜vW"w2ñ„¢ˆñÁBˆÊ«ê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF÷∆E“ríÊñÁWE˜f«VRÇí¬s3R„cSÉSÉrê¢6V∆bÊ76W'EG'VRÜ&˜ÇÊ∆ˆ6F˜"ÇvñÁWE∑GóS“'&FñÚ%’∑f«VS“#%“ríÊó5ˆ6ÜV6∂VBÇíê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆íríÊÁFÇÉíÊvWEˆ'ï˜&ˆ∆RÇv'WGFˆ‚r¬Ê÷S“~äz>ôöC¢i€K™Œ8+˛8:˛8;¬ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“∆íríÊ6˜VÁBÇí¬ê¢6V∆bÊ76W'DWV¬Ü∆V‚ávRÊWf«VFRÇ$•4Ù‚Á'6RÜ∆ˆ6≈7F˜&vRÊvWDóFV“Çw7v"◊FW7B◊ñÁ2Ûríí"íí¬ê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñÁ2÷∆ó7E“ríÁ67&ˆ∆≈ˆñÁFı˜fñWuˆñeˆÊVVFVBÇê¢6“ÊÜˆ∆BÉìê¢vRÊv˜FÚÜ6˜ñVBí2FÜR6˜ñVB∆ñÊ≤˜VÁ2FÜR6÷RˆñÁ@¢6V∆bÊ76W'DWV¬Ö∂&˜ÇÊ∆ˆ6F˜"Übu∂FF◊∂∑’“ríÊñÁWE˜f«VRÇíf˜"≤ñ‚Çv∆Br¬v∆ˆ‚r¬vÊ÷Rr¬w&FóW2rï“¬≤s3R„cSÉSÉr¬s3í„sCSC32r¬~i€K™Œ8+˛8:˛8;¬r¬s3Su“ê¢6V∆bÊ76W'EG'VRÜ&˜ÇÊ∆ˆ6F˜"ÇvñÁWE∑GóS“'&FñÚ%’∑f«VS“&7W7Fˆ“%“ríÊó5ˆ6ÜV6∂VBÇíê¢6“ÊÜˆ∆BÉìê¢&˜ÇÊ∆ˆ6F˜"Çu∂FF÷∆E“ríÊfñ∆¬Çsìrê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊7FGW5“ríÊñÊÊW%˜FWáBÇí¬~{z˛[™n8˛(â#ì8	√ì8{XŒ[™n8˛(â#É8	√É8Ói[X
N8).XZ^X©æ8~8n8˛88^8N8"rê¢f˜"Ê÷Rñ‚Çwñ‚r¬w6Ü&Rrì†¢6V∆bÊ76W'EG'VRÜ&˜ÇÊ∆ˆ6F˜"Übu∂FF◊∂Ê÷W’“ríÊó5ˆFó6&∆VBÇíê¢vRÊWf«VFRÇ&∆ˆ6≈7F˜&vRÁ6WDóFV“Çw7v"◊FW7B◊ñÁ2Ûr¬w∂Ê˜Bß6ˆ‚rí"ê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ÷ÊáF÷¬rê¢6V∆bÊ76W'DWV¬Ü&˜ÇÊ∆ˆ6F˜"Çu∂FF◊ñ‚◊7F˜&vU“ríÊñÊÊW%˜FWáBÇí¬uFÜR6fVBñÁ26˜V∆BÊ˜B&R&VB‚rí2v˜&BFÜR7V2FñBÊ˜BvófS¢VÊv∆ó6Ä¢f˜"vñGFÇñ‚É3#¬3ì¬#Éì†¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢cC“ê¢fñV∆G2“&˜ÇÊ∆ˆ6F˜"ÇrÁVí÷6ˆ˜&B÷fñV∆G2ríÊÁFÇÉê¢6V∆bÊ76W'DWV¬ÜfñV∆G2Ê∆ˆ6F˜"Çu∂FF÷∆E“ríÊ&˜VÊFñÊuˆ&˜ÇÇï≤wíu“¬fñV∆G2Ê∆ˆ6F˜"Çu∂FF÷∆ˆÂ“ríÊ&˜VÊFñÊuˆ&˜ÇÇï≤wíu“ê¢&W7V«B“&˜ÇÊ∆ˆ6F˜"ÇrÁVí÷6ˆ˜&B◊&W7V«BríÊ&˜VÊFñÊuˆ&˜ÇÇê¢ñÁWG2“&˜ÇÊ∆ˆ6F˜"ÇrÁVí÷6ˆ˜&B◊v˜&∑76R‚FóbríÊfó'7BÊ&˜VÊFñÊuˆ&˜ÇÇê¢ñbvñGFÇ”“#É†¢6V∆bÊ76W'Dw&VFW$WV¬á&W7V«E≤wÇu“¬ñÁWG5≤wÇu“≤ñÁWG5≤wvñGFÇu“ê¢V«6S†¢6V∆bÊ76W'Dw&VFW$WV¬á&W7V«E≤wíu“¬ñÁWG5≤wíu“≤ñÁWG5≤vÜVñváBu“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÊ6∆ñVÁEvñGFÇrí¬¬vñGFÇê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vñb“vñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2ê¢6V∆bÊ76W'DWV¬Üvñe≥£e“¬"ttîcÉñrê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤v6ˆ◊ˆÊVÁB÷6ˆ˜&FñÊFW2u“ï≤v6ˆ◊ˆÊVÁB÷6ˆ˜&FñÊFW2u“Áw&óFUˆ'óFW2Üvñbê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆWfW'ï˜'V∆UˆñÂ˜FÜU˜vUˆWV«5˜óFÜˆÁ2á6V∆bì†¢ñ◊˜'B&ÊFˆ–¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢7ó2ÁFÇÊñÁ6W'BÉ¬7G"Ö$ÙıBÚwFW7G2ríê¢g&ˆ“FW7E˜vW2ñ◊˜'B$TÙ44U2¬6ˆ˜&FñÊFUˆgWß•˜W&«0¢vóFÇ6V∆bÁ6W'fU˜vRÇí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ6ˆ˜&BÊáF÷¬rê¢FVbw&VRÜÊ÷R¬í¬6∆«2¬6∆˜6S‘f«6Rì†¢v˜B“vRÊWf«VFRÜb""&6∆«2”‚6∆«2Ê÷Ü”‚∑≤G'í∑≤&WGW&‚∑∂ˆ≥¢7v$6ˆ˜&FñÊFW2Á∂Ê÷W“Ç‚‚Êó◊“◊“6F6ÇÜRí∑≤&WGW&‚∑∂W'&˜#¢G'VW◊“◊“◊“í"""¬6∆«2ê¢f˜"6∆¬¬&W7V«Bñ‚¶óÜ6∆«2¬v˜Bì†¢G'ì†¢WáV7FVB“≤vˆ≤s¢íÇ¶6∆¬ó–¢WÜ6WBf«VTW'&˜#†¢WáV7FVB“≤vW'&˜"s¢G'VW–¢ñbó6ñÁ7FÊ6RÜWáV7FVBÊvWBÇvˆ≤rí¬GW∆Rì†¢WáV7FVB“≤vˆ≤s¢∆ó7BÜWáV7FVE≤vˆ≤u“ó–¢ñbó6ñÁ7FÊ6RÜWáV7FVBÊvWBÇvˆ≤rí¬Fñ7BíÊB6∆˜6S¢2f∆ˆG3¢FÜR6÷RWFÚFÜR∆7BFñvóB˜"Gv¢6V∆bÊ76W'DWV¬á&W7V«BÊ∂Wó2Çí¬WáV7FVBÊ∂Wó2Çíê¢f˜"∂Wí¬f«VRñ‚WáV7FVE≤vˆ≤u“ÊóFV◊2Çì†¢˜FÜW"“&W7V«E≤vˆ≤u’∂∂Wï–¢ñbó6ñÁ7FÊ6Ráf«VR¬f∆ˆBì†¢6V∆bÊ76W'D∆÷˜7DWV¬Ü˜FÜW"¬f«VR¬FV«F”R”í¢÷ÇÉ¬'2áf«VRíí¬◊6s“ÜÊ÷R¬6∆¬¬∂Wííê¢V«6S†¢6V∆bÊ76W'DWV¬Ü˜FÜW"¬f«VR¬ÜÊ÷R¬6∆¬¬∂Wííê¢V«6S†¢6V∆bÊ76W'DWV¬á&W7V«B¬WáV7FVB¬ÜÊ÷R¬6∆¬íê¢&WGW&‚v˜@¢&Êr“&ÊFˆ“Â&ÊFˆ“Éíê¢ÁV÷&W'2“≤s3R„cÉ#3br¬r”r¬sr¬sìr¬r”ìr¬sì„r¬sÉr¬r”É„Rr¬r„Rr¬sR‚r¬r≥Sr¬sSììír¬r”R”Rr¬}ö2r¬sÉr¬sÛr¬r"r¬~˚…>˚…^˚»Ó˚…Rr¬~˚»ﬁ˚…˚…>˚…ír¬tÊ‚r¬tñÊfñÊóGír¬r‘ñÊfñÊóGír¿¢rr¬vÊ˜'FÇr¬sRr¬vSr¬r“”r¬s„"„2r¬s%«Sr¬u«VfVfcrr¬s√Ru–¢w&VRÇw'6T6ˆ˜&FñÊFRr¬rÁ'6Uˆ6ˆ˜&FñÊFR¬µ∂¬%“f˜"ñ‚ÁV÷&W'2f˜""ñ‚ÁV÷&W'5“ê¢FWáG2“6ˆ˜&FñÊFUˆgWß•˜W&«2Çí≤≤váGG3¢Ú˜wwrÊvˆˆv∆RÊ6ˆ“ˆ÷2˜∆6RıFˆ∑ñÚµ7FFñˆ‚Ù3R„cÉ√3í„sc√w¢ˆFF“6C3R„cÉ#3bFC3í„scs#Rr¬váGG3¢Ú˜ÇÛ˜”ì√f∆√”√"r¬rr¬rr¿¢váGG3¢Úˆ÷2Ê∆RÊ6ˆ“Û˜’Fˆ∑ñÚr¬váGG3¢Ú˜ÇÛˆ∆√”√"Rr¬váGG3¢Ú˜ÇÛˆ∆√“S#S#S$3r¬váGG3¢Ú˜ÇÛ˜”S$3"S$32r¬t√"r¬t√'¢r¬t√%∆‚u–¢w&VRÇwG'ï'6T÷5W&¬r¬rÁG'ï˜'6Uˆ÷5˜W&¬¬µ∑E“f˜"Bñ‚FWáG5“ê¢f«VW2“≥¬”„¬R”"¬„R¬3R„cÉ#3b¬”32„ÉcÉÇ¬Éí„ìììììììí¬ì¬”ì¬sí„ìììììììììììb¬”sí„R¬É¬Sí„ììììí¬„ìììììììí¬"„3CScsÖ“≤∑&ÊrÁVÊñf˜&“Ç”É¬Éíf˜"Úñ‚&ÊvRÉCï–¢w&VRÇwFÙF◊2r¬∆÷&Fb¬∆C¢rÁFıˆF◊2áb¬ó5ˆ∆FóGVFS÷∆Bí¬µ∑b¬∆E“f˜"bñ‚f«VW2f˜"∆Bñ‚ÖG'VR¬f«6Rï“ê¢6V6ˆÊG5ˆVFvR“∂B≤“Úc≤6V2Ú3cf˜"Bñ‚É¬3R¬sííf˜"“ñ‚É¬Sííf˜"6V2ñ‚É¬Sí„ìí¬Sí„ììCììí¬Sí„ììR¬Sí„ììS¬Sí„ìììììíï–¢w&VRÇwFÙF◊2r¬∆÷&Fb¬∆C¢rÁFıˆF◊2áb¬ó5ˆ∆FóGVFS÷∆Bí¬µ∑b¬G'VU“f˜"bñ‚6V6ˆÊG5ˆVFvU“ê¢w&VRÇvfóÜVBr¬rÊfóÜVB¬µ∑b¬Â“f˜"bñ‚≥„sÉ#R¬"„R¬„#R¬”„#R¬„R¬”R”í¬„R¬3R„cÉ#3e“≤∑&ÊrÁVÊñf˜&“Ç”#¬#íf˜"Úñ‚&ÊvRÉ#ï“≤∂≤Ú#Çf˜"≤ñ‚&ÊvRÇ”C¬Cï“f˜"‚ñ‚É¬"¬bï“ê¢ˆñÁG2“≤á&ÊrÁVÊñf˜&“Ç”ì¬ìí¬&ÊrÁVÊñf˜&“Ç”É¬Éí¬&ÊrÊ6Üˆñ6RÖ≥¬#R¬¬3S¬¬3¬"„R¬¬VSb¬&ÊrÁVÊñf˜&“É¬&Sbï“ííf˜"Úñ‚&ÊvRÉSï–¢ˆñÁG2≥“≤Ü∆¬∆Ú¬"íf˜"∆ñ‚É¬Éí„ìììí¬”Éí„ìììí¬ì¬”ì¬É¬ÉR¬3R„cÉ#3bíf˜"∆Úñ‚É¬sí„ììí¬”sí„ììí¬É¬”É¬#íf˜""ñ‚É¬¬¬Sbï–¢ˆñÁG2≥“≤Ü66U≤v∆FóGVFRu“¬66U≤v∆ˆÊvóGVFRu“¬66U≤w&FóW5ˆ“u“íf˜"66Rñ‚$TÙ44U5–¢w&VRÇwFˆ∆W&Ê6T&Vr¬rÁFˆ∆W&Ê6Uˆ&V¬∂∆ó7Báíf˜"ñ‚ˆñÁG5“¬6∆˜6S’G'VRê¢FWáG5ˆv˜B“vRÊWf«VFRÇwˆñÁG2”‚ˆñÁG2Ê÷á”‚7v$6ˆ˜&FñÊFW2Ê&VFWáG2á7v$6ˆ˜&FñÊFW2ÁFˆ∆W&Ê6T&VÇ‚‚Áííír¬∂∆ó7Báíf˜"ñ‚ˆñÁG5“ê¢f˜"ˆñÁB¬v˜Bñ‚¶óáˆñÁG2¬FWáG5ˆv˜Bì†¢6V∆bÊ76W'DWV¬Üv˜B¬rÊ&V˜FWáG2árÁFˆ∆W&Ê6Uˆ&VÇßˆñÁBíí¬ˆñÁBí2WfW'í6˜ñ&∆RFWáB¬'óFRf˜"'óFP¢¶ˆˆ◊2“≤á"¬∆Bíf˜""ñ‚É¬2¬¬#R¬¬3S¬¬3¬SR¬Sr¬¬”R¬f∆ˆBÇvÊ‚rííf˜"∆Bñ‚É¬3R„cÉ#3b¬c¬É¬ÉR¬Éí„ìììí¬ì¬”CRï“≤≤á&ÊrÁVÊñf˜&“É¬6SRí¬&ÊrÁVÊñf˜&“Ç”ì¬ìííf˜"Úñ‚&ÊvRÉSï–¢w&VRÇw¶ˆˆ‘f˜%&FóW2r¬rÁ¶ˆˆ’ˆf˜%˜&FóW2¬∂∆ó7Bá¢íf˜"¢ñ‚¶ˆˆ◊5“ê¢7FW2“≤ÉCsSb„cÉbÚÉB¢"¢¢≤í¬íf˜"≤ñ‚&ÊvRÉ¬#"ï“2&FñíBWÜ7B˜vW'2ˆbGv¢w&VRÇw¶ˆˆ‘f˜%&FóW2r¬rÁ¶ˆˆ’ˆf˜%˜&FóW2¬∂∆ó7Bá¢íf˜"¢ñ‚7FW5“ê¢Fñ∆W2“≤á&ÊrÁVÊñf˜&“Ç”ì¬ìí¬&ÊrÁVÊñf˜&“Ç”É¬Éí¬&ÊrÁ&ÊFñÁBÉ¬#"ííf˜"Úñ‚&ÊvRÉÉï“≤≤Ü∆¬∆Ú¬¢íf˜"∆ñ‚Ç”ì¬”ÉR„S#ÉsÇ¬¬ÉR„b¬ìíf˜"∆Úñ‚Ç”É¬¬Éíf˜"¢ñ‚É¬¬#"¬#2¬”ï–¢w&VRÇwáó•Fñ∆Rr¬rÁáó•˜Fñ∆R¬∂∆ó7BáBíf˜"Bñ‚Fñ∆W5“ê¢w&VRÇv÷5W&«2r¬rÊ÷5˜W&«2¬µ∂∆¬∆ı“f˜"∆¬∆Úñ‚≤á≥“¬≥“íf˜"ñ‚ˆñÁG5≥£#’’“ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜FÜU˜vUˆ6ÜV6∑5ˆf˜&÷G5ˆÊE˜&VG5˜W&«2á6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vóFÇ6V∆bÁ6W'fU˜vRÇí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢É¬vÜVñváBs¢#“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆ6ˆ˜&BÊáF÷¬rê¢˜WB“∆÷&F¢∂GBÁFWáEˆ6ˆÁFVÁBÇì¢FBÁFWáEˆ6ˆÁFVÁBÇíf˜"GB¬FBñ‚¶óávRÊ∆ˆ6F˜"Çu∂FF÷˜WE“GBríÊ∆¬Çí¬vRÊ∆ˆ6F˜"Çu∂FF÷˜WE“FBríÊ∆¬Çíó–¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊7FGW5“ríÁFWáEˆ6ˆÁFVÁBÇí¬uf∆ñB‚rê¢fó'7B“˜WBÇê¢6V∆bÊ76W'DWV¬Üfó'7E≤tFV6ñ÷¬FVw&VW2u“¬s3R„cÉ#3b¬3í„scs#Rrê¢6V∆bÊ76W'DWV¬Üfó'7E≤tFVw&VW2¬÷ñÁWFW2¬6V6ˆÊG2u“¬s3\+C("S"„C^(2‚¬3ú+Cn("„c^(2Rrê¢6V∆bÊ76W'DWV¬Üfó'7E≤uÖï¢Fñ∆Ru“¬sbÛSÉ#Û#SÉbrê¢6V∆bÊ76W'DWV¬Üfó'7E≤tvˆˆv∆R÷2&V∆ñÊ≤u“¬váGG3¢Ú˜wwrÊvˆˆv∆RÊ6ˆ“ˆ÷2Ù3R„cÉ#3b√3í„scs#R√g¢rê¢6V∆bÊ76W'DWV¬Üfó'7E≤uFˆ∆W&Ê6S¢•4Ù‚u“¬rÊ&V˜FWáG2árÁFˆ∆W&Ê6Uˆ&VÇßrÁ'6Uˆ6ˆ˜&FñÊFRÇs3R„cÉ#3br¬s3í„scs#Rrí¬íï≤vß6ˆ‚u“ê¢2&Bf«VR6ó26ÚÊB6Ü˜w2ÊÚ&W7V«G3≤fóÜñÊróB'&ñÊw2FÜV“&6≤‡¢vRÊ∆ˆ6F˜"Çu∂FF÷∆E“ríÊfñ∆¬ÇsìRrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊7FGW5“ríÁFWáEˆ6ˆÁFVÁBÇí¬t∆FóGVFR◊W7B&R&WGvVV‚”ìÊBì‚rê¢6V∆bÊ76W'DWV¬Ü˜WBÇí¬∑“ê¢vRÊ∆ˆ6F˜"Çu∂FF÷∆E“ríÊfñ∆¬Ç~˚…>˚…^˚»Ó˚…Rrí2gV∆¬◊vñGFÇFñvóG2&R&V@¢vRÊ∆ˆ6F˜"Çu∂FF÷∆ˆÂ“ríÊfñ∆¬Çssrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊7FGW5“ríÁFWáEˆ6ˆÁFVÁBÇí¬uf∆ñB‚rê¢2&W6WG2ÊB7W7Fˆ“&FóW26ÜÊvRFÜR&V≤FFR÷∆ñÊR&˜Ç6ó26ÚÊBˆffW'2ÊÚ∆R7‚‡¢vRÊ∆ˆ6F˜"ÇvñÁWE∂Ê÷S“&6ˆ˜&B◊&W6WB%’∑f«VS“#%“ríÊ6ÜV6≤Çê¢6V∆bÊ76W'Dñ‚Çw&FóW5ˆ”¢r¬˜WBÇï≤uFˆ∆W&Ê6S¢6VÁG&RÊB&FóW2u“ê¢6V∆bÊ76W'Dñ‚Çww&5ˆÁFñ÷W&ñFñ„¢f«6Rr¬˜WBÇï≤uFˆ∆W&Ê6S¢&˜VÊG2u“ê¢vRÊ∆ˆ6F˜"Çu∂FF÷∆E“ríÊfñ∆¬Çsrê¢vRÊ∆ˆ6F˜"Çu∂FF÷∆ˆÂ“ríÊfñ∆¬Çssí„ììírê¢6V∆bÊ76W'Dñ‚Çww&5ˆÁFñ÷W&ñFñ„¢G'VRr¬˜WBÇï≤uFˆ∆W&Ê6S¢&˜VÊG2u“ê¢6V∆bÊ76W'DÊ˜Dñ‚Çw7„“r¬˜WBÇï≤t∆R÷2&V∆ñÊ≤u“ê¢vRÊ∆ˆ6F˜"ÇvñÁWE∂Ê÷S“&6ˆ˜&B◊&W6WB%’∑f«VS“&7W7Fˆ“%“ríÊ6ÜV6≤Çê¢vRÊ∆ˆ6F˜"Çu∂FF◊&FóW5“ríÊfñ∆¬Çs"„Rrê¢6V∆bÊ76W'Dñ‚Çw&FóW5ˆ”¢"„Sr¬˜WBÇï≤uFˆ∆W&Ê6S¢6VÁG&RÊB&FóW2u“ê¢vRÊ∆ˆ6F˜"Çu∂FF◊&FóW5“ríÊfñ∆¬Çsrê¢6V∆bÊ76W'DWV¬Ü˜WBÇï≤uFˆ∆W&Ê6Ru“¬uFˆ∆W&Ê6R&FóW2◊W7B&Rw&VFW"FÜ‚¶W&Ú‚rê¢vRÊ∆ˆ6F˜"Çu∂FF◊¶ˆˆ’“ríÊfñ∆¬Çs#2rê¢6V∆bÊ76W'DWV¬Ü˜WBÇï≤uÖï¢Fñ∆Ru“¬uÖï¢Fñ∆R¶ˆˆ“◊W7B&R&WGvVV‚ÊB#"‚rê¢2&VFñÊr÷2U$¬fñ∆«2&˜FÇfñV∆G2ÊB&Vg&W6ÜW2WfW'í&W7V«B‡¢vRÊ∆ˆ6F˜"Çu∂FF◊W&≈“ríÊfñ∆¬ÇváGG3¢Ú˜wwrÊvˆˆv∆RÊ6ˆ“ˆ÷2˜∆6RıFˆ∑ñÚµ7FFñˆ‚Ù3R„cÉ√3í„sc√w¢ˆFF“6C3R„cÉ#3bFC3í„scs#Rrê¢vRÊ∆ˆ6F˜"Çu∂FF◊W6R◊W&≈“ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ÇávRÊ∆ˆ6F˜"Çu∂FF÷∆E“ríÊñÁWE˜f«VRÇí¬vRÊ∆ˆ6F˜"Çu∂FF÷∆ˆÂ“ríÊñÁWE˜f«VRÇíí¬Çs3R„cÉ#3br¬s3í„scs#Rríê¢vRÊ∆ˆ6F˜"Çu∂FF◊W&≈“ríÊfñ∆¬ÇváGG3¢Úˆ÷2Ê∆RÊ6ˆ“Û˜’Fˆ∑ñÚrê¢vRÊ∆ˆ6F˜"Çu∂FF◊W6R◊W&≈“ríÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çu∂FF◊7FGW5“ríÁFWáEˆ6ˆÁFVÁBÇí¬t6˜V∆BÊ˜BfñÊB∆FóGVFRˆ∆ˆÊvóGVFRñ‚FÜB÷2U$¬‚rê¢6V∆bÊ76W'DWV¬ÇávRÊWf«VFRÇv∆ˆ6≈7F˜&vRÊ∆VÊwFÇ≤6W76ñˆÂ7F˜&vRÊ∆VÊwFÇrí¬W'&˜'2í¬É¬µ“íê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¶6∆72'F¥FFW$'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""$V6ÇFFW"vñÁ7BóG2vR¬vóFÇ'&˜w6W%FW7D∂óBw2˜v‚6ÜV6∑3¢ˆÊRV∆V÷VÁBW"6V∆V7F˜"¬∆¬fó6ñ&∆RñÁ6ñFRFÜR67&VV‚vóFÜ˜WB6∆óñÊr˜"˜fW&∆¬ÊBFÜR6∆ñ6∞¢6ÜÊvW2WÜ7F«ívÜBFÜRFFW"6ó2‚ÖFÜR&ˆ&RóG6V∆b'VÁ2ñ‚FÜR∆Ff˜&“÷÷G&óÇv˜&∂f∆˜r¬ˆ‚WfW'íVÊvñÊRÊB&ˆfñ∆R‚í"" †¢FVbFW7Eˆg&÷U˜&V∆FófUˆ76WE˜7W'fófW5˜vU˜&V∆ˆ6Fñˆ‚á6V∆bì†¢""$fó6ñ&∆Rf˜&◊V∆ó2Ê˜BWfñFVÊ6RFÜBóG2552ñ÷vR∆ˆFVB‚"" ¢g&ˆ“GóW2ñ◊˜'B6ñ◊∆TÊ÷W76P¢g&ˆ“7v∆ñ"ñ◊˜'B&VÊFW%ˆ÷&∂WB2÷&∂W@†¢÷&∂F˜v‚“6ñ◊∆TÊ÷W76RÄ¢FˆˆÂˆfVÊ6U˜&VÊFW&W#÷∆÷&F6ˆFV2¬¢¶∑s¢∑u≤'f«VU˜&VÊFW&W'2%’≤&g&÷R%“¿¢÷&∂F˜vÂ˜FıˆáF÷√÷÷ˆ6≤‰÷ˆ6≤Çí¿¢ê¢&VÊFW"“÷&∂WBÊfVÊ6U˜&VÊFW&W'2Ü÷&∂F˜v„÷÷&∂F˜v‚¬Fˆˆ„÷ˆ&¶V7BÇí¬&∆ˆ6∑3‘f«6Rï≤'Fˆˆ‚%–¢g&v÷VÁB“&VÊFW"á≤&ñ÷vR#¢&76WG2˜G&ñ“Á7fr"¬'6∆ñ6R#¢Ç¬&÷FÇ#¢≤&g&2#¢≤'Ç"¬%◊◊“ê¢Fˆ7V÷VÁB“s¬Fˆ7GóRáF÷√„∆÷WF6Ü'6WC“'WFb”Ç#‚r≤g&v÷VÁ@¢7fr“s«7frÜ÷∆Á3“&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7fr"vñGFÉ“##B"ÜVñváC“##B#„«&V7BvñGFÉ“##B"ÜVñváC“##B"fñ∆√“&Êgí"Û„¬˜7fs‚p¢vW2“≤&ñÊFWÇÊáF÷¬#¢Fˆ7V÷VÁB¬&76WG2˜G&ñ“Á7fr#¢7fr¿¢&÷˜fVBˆñÊFWÇÊáF÷¬#¢Fˆ7V÷VÁB¬&÷˜fVBˆ76WG2˜G&ñ“Á7fr#¢7fr¿¢&÷ó76ñÊrˆñÊFWÇÊáF÷¬#¢Fˆ7V÷VÁG–¢vóFÇ6W'fU˜vW2ávW2í2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"&VfóÇ¬7FGW2ñ‚ÇÇ""¬#í¬Ç&÷˜fVBÚ"¬#í¬Ç&÷ó76ñÊrÚ"¬CBíì†¢vóFÇ6V∆bÁ7V%FW7Bá&VfóÉ◊&VfóÇ¬7FGW3◊7FGW2ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢3#¬&ÜVñváB#¢cC“ê¢G'ì†¢WáV7FVB“˜&ñvñ‚≤"Ú"≤&VfóÇ≤&76WG2˜G&ñ“Á7fr ¢vóFÇvRÊWáV7E˜&W7ˆÁ6RÜ∆÷&F&W7ˆÁ6S¢&W7ˆÁ6RÁW&¬”“WáV7FVB¬Fñ÷V˜WC”í276WC†¢6V∆bÊ76W'EG'VRávRÊv˜FÚÜ˜&ñvñ‚≤"Ú"≤&VfóÇ≤&ñÊFWÇÊáF÷¬"íÊˆ≤ê¢&W7ˆÁ6R“76WBÁf«VP¢6V∆bÊ76W'DWV¬á&W7ˆÁ6RÁ7FGW2¬7FGW2ê¢ñb7FGW2”“#†¢6V∆bÊ76W'DWV¬á&W7ˆÁ6RÊ&ˆGíÇí¬7frÊVÊ6ˆFRÇ'WFb”Ç"íê¢g&÷R“vRÊ∆ˆ6F˜"Ç"ÁVí÷g&÷R"ê¢WáV7BÜg&÷RÊ∆ˆ6F˜"Ç&÷g&2"ííÁFıˆÜfUˆ6˜VÁBÉê¢6V∆bÊ76W'Dñ‚ÜWáV7FVB¬g&÷RÊWf«VFRÇ"ÜRí”‚vWD6ˆ◊WFVE7Gñ∆RÜRíÊ&˜&FW$ñ÷vU6˜W&6R"íê¢fñÊ∆«ì†¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê¢÷&∂F˜v‚Ê÷&∂F˜vÂ˜FıˆáF÷¬Ê76W'EˆÊ˜Eˆ6∆∆VBÇê†¢FVbFW7Eˆ7W'&VÁE˜7FWˆfVVF&6µˆñÂˆ'Fµˆvñbá6V∆bì†¢""%&V6˜&B7GV¬ñÁWBÊBÜñvÜ∆ñváBFÜR&W7V«FñÊr7W'&VÁB7FW6W&FV«í‚"" ¢g&ˆ“'F∂∆ñ"ñ◊˜'BWfñFVÊ6Uˆvñb¬ñÁWEˆáV@†¢6ˆÊFóFñˆÁ2¬∆ˆvñ2“ˆ'&˜w6W%˜&˜˜6óFñˆÁ2Çê¢&V6˜&B“6V∆bÊVÁFW$6ˆÁFWáBÜ÷ˆ6≤ÁF6ÇÊˆ&¶V7BÜWfñFVÊ6Uˆvñb¬w&V6˜&Br¬w&3÷WfñFVÊ6UˆvñbÁ&V6˜&Bíê¢÷˜VÁG2“6V∆bÊVÁFW$6ˆÁFWáBÜ÷ˆ6≤ÁF6ÇÊˆ&¶V7BÜñÁWEˆáVB¬v÷˜VÁEˆˆ'6W'fVEˆáVBr¬w&3÷ñÁWEˆáVBÊ÷˜VÁEˆˆ'6W'fVEˆáVBíê¢6Ü“˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ù4ÑT4¥ıUEı4Ñrê¢ñb6Üó2Ê˜BÊˆÊS†¢6V∆bÊ76W'E&VvWÇá6Ü¬"uÂ≥”ñ÷e◊≥C’≈¢rê†¢7V2“Ví‰%DµÙDDU%5≤w7v"÷7W'&VÁB÷óFV“u–¢6∆ñ6≤“7V5≤v6∆ñ6≤u–¢7W'&VÁB“bu∑∂6∆ñ6µ≤&GG&ñ'WFR%◊”“'∂6∆ñ6µ≤&gFW"%◊“%“p¢÷&≤“≤wBs¢¬wvñGFÇs¢"¬v6ˆ∆˜"s¢r3#ÜsCRw–¢2∆VfR&ˆˆ“&V∆˜r&˜FÇ∆ó7G2f˜"FÜRÖTBBFÜR˜&ñvñÊ¬ÜˆÊRvñGFá2‡¢∆‚“∑≤v∆&V¬s¢tÊWáB7FWr¬wW&¬s¢rÚr≤7V5≤wvRu“¬wfñWw˜'Bs¢fñWw˜'B¿¢w7FW2s¢∞¢≤vg&÷Rs¢≤¢¶÷&≤¬w6V∆V7F˜"s¢r7&ˆ6W72◊7FW2‚∆ì¶fó'7B÷6Üñ∆Br≤7W'&VÁG◊“¿¢≤wˆñÁFW"s¢≤w6V∆V7F˜"s¢6∆ñ6µ≤wF&vWBu“¬v7Fñˆ‚s¢7FñˆÁ◊“¿¢≤vg&÷Rs¢≤¢¶÷&≤¬w6V∆V7F˜"s¢6∆ñ6µ≤vˆ'6W'fRu“≤7W'&VÁG◊“¿¢◊“f˜"fñWw˜'B¬7Fñˆ‚ñ‚≤ÇsCÉÉÉcBr¬v6∆ñ6≤rí¬Çs3#ÉÉcBr¬wFrï’–¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2Fó&V7F˜'ì†¢&ˆ˜B“FÇÜFó&V7F˜'íê¢á&ˆ˜BÚ7V5≤wvRu“íÁw&óFU˜FWáBáVíÊ7W'&VÁEˆóFV’ˆFˆ7V÷VÁBÇí¬VÊ6ˆFñÊs“wWFb”Çrê¢&V6VóB“&V6˜&BÖ$ÙıBÚv'Vñ∆Bˆw&FñÚ÷Fˆ“ˆ7W'&VÁB◊7FWÊvñbr¬WfñFVÊ6UˆvñbÊ6ÜV6µ˜∆‚á∆‚í¬∆„◊∆‚¬6Ü◊6Ü¿¢6W'fUˆFó#◊&ˆ˜B¬vñGFÉ”CÉ¬ÜVñváC”ÉcB¬WÜV7WF&∆S“v'VÊF∆VBr¬6Ü˜uˆñÁWEˆáVC’G'VRê¢2FÜRñÁWBÖTBFW67&ñ&W2FÜR∂Wí‚FÜRfˆ7W6VB'WGFˆ‚ÊB7W'&VÁBóFV–¢2ñÊFWVÊFVÁF«íW7F&∆ó6ÇFÜBFÜR'&˜w6W"7FVBˆ‚óB‡¢∂Wñ&ˆ&B“∑≤¢ß∆Â≥“¬wfñWw˜'Bs¢sÉcGÉìì"r¬w7FW2s¢∞¢∆Â≥’≤w7FW2u’≥“¬≤w&W72s¢uF"w“¿¢≤vg&÷Rs¢≤¢¶÷&≤¬w6V∆V7F˜"s¢6∆ñ6µ≤wF&vWBu“≤s¶fˆ7W2w◊“¿¢≤w&W72s¢tVÁFW"w“¬∆Â≥’≤w7FW2u’≤”“¿¢◊’–¢∂Wó2“&V6˜&BÖ$ÙıBÚv'Vñ∆Bˆw&FñÚ÷Fˆ“ˆ7W'&VÁB◊7FW÷∂Wó2Êvñbr¬WfñFVÊ6UˆvñbÊ6ÜV6µ˜∆‚Ü∂Wñ&ˆ&Bí¬∆„÷∂Wñ&ˆ&B¬6Ü◊6Ü¿¢6W'fUˆFó#◊&ˆ˜B¬vñGFÉ”ÉcB¬ÜVñváC”ìì"¬WÜV7WF&∆S“v'VÊF∆VBr¬6Ü˜uˆñÁWEˆáVC’G'VRê¢6V∆bÊ76W'DWV¬Çá&V6VóE≤v6ˆ÷÷óBu“¬∂Wó5≤v6ˆ÷÷óBu“í¬á6Ü¬6Üíê¢6V∆bÊ76W'DWV¬Ü∂Wó5≤w7V÷÷'íu“¬≤w72s¢¬vfñ¬s¢“¬∂Wó5≤w6Ü˜G2u“ê¢6V∆bÊ76W'DWV¬Ü∂Wó5≤vg&÷W2u“¬bê¢6V∆bÊ76W'Dw&VFW"Ü∂Wó5≤v'óFW2u“¬ê¢6V∆bÊ76W'DWV¬á&V6VóE≤w7V÷÷'íu“¬≤w72s¢"¬vfñ¬s¢“¬&V6VóE≤w6Ü˜G2u“ê¢6V∆bÊ76W'Dw&VFW"á&V6VóE≤v'óFW2u“¬ê¢6V∆bÊ76W'DWV¬á&V6VóE≤vg&÷W2u“¬Çê¢2ˆÊ«íFÜRGvÚ7GV¬ˆñÁFW"7FñˆÁ2÷í6Ü˜rÜóB¬ÊWfW"FÜRÊÊ˜FFñˆÁ2˜"∂Wó2‡¢7FFW2“∂6∆¬Ê&w5≥“f˜"6∆¬ñ‚÷˜VÁG2Ê6∆≈ˆ&w5ˆ∆ó7E–¢ÜóG2“∑2f˜"2ñ‚7FFW2ñb5≤vÜóE˜FW7Bu’≤w7FGW2u“”“vÜóBu–¢f˜"6Ü˜B¬áVB¬7Fñˆ‚¬FWfñ6Rñ‚¶óá&V6VóE≤w6Ü˜G2u“¬ÜóG2¬Çv6∆ñ6≤r¬wFrí¬Çv÷˜W6Rr¬wF˜V6Çrí¬7G&ñ7C’G'VRì†¢6V∆bÊ76W'DWV¬ÜáVE≤w7FWu’≤v7Fñˆ‚u“¬wˆñÁFW"rê¢6V∆bÊ76W'DWV¬ÜáVE≤wF˜V6Çu’≤v7FófRu“¬FWfñ6R”“wF˜V6Çrê¢6V∆bÊ76W'DWV¬ÇÜáVE≤vÜóE˜FW7Bu’≤wF&vWBu“¬áVE≤vÜóE˜FW7Bu’≤v7GV¬u“í¬Ü6∆ñ6µ≤wF&vWBu“¬v'WGFˆ‚ríê¢ˆñÁFW"¬“6Ü˜E≤wˆñÁFW%ˆ7FñˆÁ2u–¢WfVÁG2“ˆñÁFW%≤vWfVÁG2u–¢2FVÊG2ˆ‚F˜V6Ç&V∆V6R‚óG27V'6WVVÁB6ˆ◊Fñ&ñ∆óGí6∆ñ6≤6‚&W˜'B÷˜W6R‡¢˜&FW"“≤wˆñÁFW&F˜v‚r¬wˆñÁFW'Wr¬v6∆ñ6≤u“ñb7Fñˆ‚”“wFrV«6R≤wˆñÁFW&F˜v‚r¬v6∆ñ6≤u–¢6ˆÁF7B“WfVÁG5≥–¢6V∆bÊ76W'DWV¬Ü6ˆÁF7E≤vñÁWBu“¬FWfñ6Rê¢ñb7Fñˆ‚”“wFs†¢6V∆bÊ76W'Dó2Ü6ˆÁF7E≤w6÷U˜F&vWBu“¬G'VRê¢6V∆bÊ76W'Dó2áGóRÜ6ˆÁF7E≤wˆñÁFW%ˆñBu“í¬ñÁBê¢6V∆bÊ76W'DWV¬Ü6ˆÁF7E≤wˆñÁFW%ˆñBu“¬WfVÁG5≥’≤wˆñÁFW%ˆñBu“ê¢ˆñÁB¬“áVE≤wF˜V6Çu’≤wˆñÁG2u–¢6V∆bÊ76W'DWV¬áˆñÁE≤vñBu“¬6ˆÁF7E≤wˆñÁFW%ˆñBu“ê¢6V∆bÊ76W'DWV¬á∂≥¢ˆñÁFW%≤v÷&∂W"u’∂µ“f˜"≤ñ‚ÇwÇr¬wíró“¬6ˆÁF7E≤w˜6óFñˆ‚u“ê¢f7G2“≤v7Fñˆ‚s¢ˆñÁFW%≤v7Fñˆ‚u“¬w7FGW2s¢ˆñÁFW%≤w7FGW2u“¬w6Ü˜Bs¢6Ü˜E≤w7FGW2u“¿¢vWfVÁG2s¢∂U≤vWfVÁBu“f˜"Rñ‚WfVÁG5“¬vñÁWBs¢WfVÁG5≥“ÊvWBÇvñÁWBrí¿¢v7W'6˜"s¢6ˆÁF7BÊvWBÇv7W'6˜"rí¬v÷&∂W"s¢ˆñÁFW%≤v÷&∂W"u’≤w&W6WBu◊–¢FV6∆&VB“∞¢v7Fñˆ‚s¢≤v6ˆ¬s¢v7Fñˆ‚r¬v˜s¢s”“r¬wf«VRs¢7FñˆÁ“¿¢w7FGW2s¢≤v6ˆ¬s¢w7FGW2r¬v˜s¢s”“r¬wf«VRs¢vˆ'6W'fVBw“¿¢w6Ü˜Bs¢≤v6ˆ¬s¢w6Ü˜Br¬v˜s¢s”“r¬wf«VRs¢w72w“¿¢vWfVÁG2s¢≤v6ˆ¬s¢vWfVÁG2r¬v˜s¢w6WVVÊ6UˆWV«2r¬wf«VRs¢˜&FW'“¿¢vñÁWBs¢≤v6ˆ¬s¢vñÁWBr¬v˜s¢s”“r¬wf«VRs¢FWfñ6W“¿¢v7W'6˜"s¢≤v6ˆ¬s¢v7W'6˜"r¬v˜s¢s”“r¬wf«VRs¢wˆñÁFW"w“¿¢v÷&∂W"s¢≤v6ˆ¬s¢v÷&∂W"r¬v˜s¢s”“r¬wf«VRs¢vfñÊvW"w“¿¢–¢ßVFvR“∆ˆvñ2Á&W&Uˆf7EˆWf«VF˜"Ö≤t‰Br¬¶FV6∆&VE“ê¢ˆ'6W'fVB“6ˆÊFóFñˆÁ2Ê6ˆ◊&Uˆ6ˆÊFóFñˆÁ2Üf7G2¬FV6∆&VBê¢6V∆bÊ76W'DWV¬ÜßVFvRÜˆ'6W'fVBï≤wfW&Fñ7Bu“¬vÜˆ∆G2r¬ˆ'6W'fVBê¢26ÜÊvRˆÊR&V6˜&FVBf7BBFñ÷R‚f∆ñB÷&∂W"6ÊÊ˜BW7F&∆ó6Ä¢26ˆÁF7B¬7V66W76gV¬G&Á6óFñˆ‚¬˜"÷ó76ñÊr552ˆ'6W'fFñˆ‚‡¢f˜"∂Wí¬f«VRñ‚ÇÇv7Fñˆ‚r¬vÜ˜fW"rí¬Çw7FGW2r¬vÊ˜Eˆˆ'6W'fVBrí¬Çw6Ü˜Br¬vfñ¬rí¿¢ÇvWfVÁG2r¬µ“í¬ÇvWfVÁG2r¬˜&FW%≥£¢”“í¬ÇvWfVÁG2r¬˜&FW%≥£“≤˜&FW%≥#•“í¿¢ÇvñÁWBr¬wV‚rí¬Çv7W'6˜"r¬ÊˆÊRí¬Çv÷&∂W"r¬v'&˜rríì†¢vóFÇ6V∆bÁ7V%FW7BÜ7Fñˆ„÷7Fñˆ‚¬∂Wì÷∂Wí¬f«VS◊f«VRì†¢6ÜÊvVB“6ˆÊFóFñˆÁ2Ê6ˆ◊&Uˆ6ˆÊFóFñˆÁ2á≤¢¶f7G2¬∂Wì¢f«VW“¬FV6∆&VBê¢6V∆bÊ76W'DWV¬Ü6ÜÊvVB¬≤¢¶ˆ'6W'fVB¬∂Wì¢ÊˆÊRñbf«VRó2ÊˆÊRV«6Rf«6W“ê¢6V∆bÊ76W'DWV¬ÜßVFvRÜ6ÜÊvVBï≤wfW&Fñ7Bu“¬wVÊ∂Ê˜v‚rñbf«VRó2ÊˆÊRV«6Rwfñˆ∆FVBrê¢6V∆bÊ76W'DWV¬á&V6˜&BÊ6∆≈ˆ6˜VÁB¬"í2ˆÊRˆñÁFW"∆‚ÊBˆÊR∂Wñ&ˆ&B∆‡†¢FVbFW7Eˆ'Fµˆ∆ˆG5˜FÜUˆWá˜'FVEˆFFW%˜6WEˆÊE˜&V¶V7G5ˆ'&ˆ∂VÂˆ6∆ñ6∑5ˆÊE˜W&«2á6V∆bì†¢g&ˆ“'F∂∆ñ"Á∆Ff˜&’ˆFFW"ñ◊˜'B∆ˆEˆFFW"¬∆ˆEˆFFW'0¢g&ˆ“67&óG2Ê6ïˆ6ÜV6∑2ñ◊˜'B∆Ff˜&’ˆFFW%ˆFˆ7V÷VÁ@†¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2Fó&V7F˜'ì†¢F&vWB“FÇÜFó&V7F˜'ííÚ&FFW'2Êß6ˆ‚ ¢Fˆ7V÷VÁB“∆Ff˜&’ˆFFW%ˆFˆ7V÷VÁBÇê¢F&vWBÁw&óFU˜FWáBÜß6ˆ‚ÊGV◊2ÜFˆ7V÷VÁBí¬VÊ6ˆFñÊs“'WFb”Ç"ê¢6V∆bÊ76W'DWV¬Ü∆ˆEˆFFW'2áF&vWBí¬Fˆ7V÷VÁE≤&FFW'2%“ê¢Fˆ˜"“Fˆ7V÷VÁE≤&FFW'2%’≤'7v"÷Fˆ˜"%–¢6∆ñ6≤“Fˆ˜%≤&6∆ñ6≤%–¢f˜"6ÜÊvRñ‚á≤'W&¬#¢&fñ∆S¢ÚÚ˜ÇÊáF÷¬'“¬≤&6∆ñ6≤#¢≤¢¶6∆ñ6≤¬&gFW"#¢6∆ñ6µ≤&&Vf˜&R%◊◊“ì†¢vóFÇ6V∆bÁ7V%FW7BÜ6ÜÊvS÷6ÜÊvRì†¢F&vWBÁw&óFU˜FWáBÜß6ˆ‚ÊGV◊2á≤¢¶Fˆ˜"¬¢¶6ÜÊvW“í¬VÊ6ˆFñÊs“'WFb”Ç"ê¢vóFÇ6V∆bÊ76W'E&ó6W2Öf«VTW'&˜"ì†¢∆ˆEˆFFW"áF&vWBê†¢FVbFW7EˆWfW'ïˆFFW%ˆfóG5ˆóG5˜vUˆÊEˆóG5ˆ6∆ñ6µˆFˆW5˜vÜEˆóE˜6ó2á6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆ¢g&ˆ“'F∂∆ñ"ÊñÁFW&7Fñˆ‚ñ◊˜'B&W72¬&W75˜ˆñÁ@¢g&ˆ“'F∂∆ñ"Á∆Ff˜&’ˆFFW"ñ◊˜'B6∆ñ6µˆ6ÜV6≤¬∆ñ˜W@¢vW2“ó6óñÁvV&ˆÚÊWÜ◊∆U˜vW2Çê¢vóFÇ6W'fU˜vW2á∑ó6óñÁvV&ˆÚ‰%DµÙDDU%5∂ï’≤wvRu”¢vW5≤vWÜ◊∆W2Úr≤ó6óñÁvV&ˆÚ‰%DµÙDDU%5∂ï’≤wvRu’“f˜"íñ‚ó6óñÁvV&ˆÚ‰%DµÙDDU%7“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"FFW%ˆñBñ‚6˜'FVBáó6óñÁvV&ˆÚ‰%DµÙDDU%2ì†¢f˜"vñGFÇ¬ÜVñváBñ‚ÇÉ#É¬Éí¬ÉC"¬É3íí¬É3ì¬ccBí¬É3#¬ccBíì†¢vóFÇ6V∆bÁ7V%FW7BÜFFW#÷FFW%ˆñB¬fñWw˜'C“ávñGFÇ¬ÜVñváBíì†¢6ˆÊfñr“ó6óñÁvV&ˆÚÊ'FµˆFFW"ÜFFW%ˆñB¬ó6óñÁvV&ˆÚÊ'FµˆFFW%˜W&¬áó6óñÁvV&ˆÚ‰%DµÙDDU%5∂FFW%ˆñE“¬˜&ñvñ‚≤rÚríê¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ÜVñváG“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢G'ì†¢vRÊv˜FÚÜ6ˆÊfñu≤wW&¬u“ê¢vRÁvóEˆf˜%˜Fñ÷V˜WBÉê¢&V6VóB“∆ñ˜WBávR¬6ˆÊfñrê¢6V∆bÊ76W'EG'VRá&V6VóE≤vˆ≤u“¬&V6VóBê¢6V∆bÊ76W'DWV¬á&V6VóE≤vfñ∆VBu“¬µ“ê¢6V∆bÊ76W'DWV¬Ö∂&˜Ö≤w6V∆V7F˜"u“f˜"&˜Çñ‚&V6VóE≤v&˜ÜW2u’“¬6ˆÊfñu≤vV∆V÷VÁG2u“ê¢6∆ñ6≤“6ˆÊfñu≤v6∆ñ6≤u–¢ñbFFW%ˆñB”“w7v"◊6Ü˜v66RrÊBvñGFÇñ‚É3#¬#Éì†¢2÷˜fR6˜íˆbFÜR÷V7W&VB&˜Ç¬Ê˜BFÜRvR˜"óG27FFR‡¢2W&÷ó76ófRfó6ñ&ñ∆óGí&FñÚ6ÊÊ˜BWFÜ˜&ó¶R‚ˆfb◊67&VV‚6VÁG&R‡¢&˜Ç“ÊWáBÜ&˜Çf˜"&˜Çñ‚&V6VóE≤v&˜ÜW2u“ñb&˜Ö≤w6V∆V7F˜"u“”“6∆ñ6µ≤wF&vWBu“ê¢«FW&VB“≤¢¶&˜Ç¬wÇs¢vñGFÇ“&˜Ö≤wvñGFÇu“ÚG–¢vóFÇ6V∆bÊ76W'E&ó6W5&VvWÇÖf«VTW'&˜"¬v6VÁG&R‚¢˜WG6ñFRFÜRfñWw˜'Brì†¢&W75˜ˆñÁBÜ«FW&VB¬vRÁfñWw˜'E˜6ó¶R¬&FñÛ”„"ê¢&VB“∆÷&F¢vRÊ∆ˆ6F˜"Ü6∆ñ6µ≤vˆ'6W'fRu“íÊñÊÊW%˜FWáBÇíñb6∆ñ6µ≤vGG&ñ'WFRu“”“wFWáD6ˆÁFVÁBrV«6RvRÊ∆ˆ6F˜"Ü6∆ñ6µ≤vˆ'6W'fRu“íÊvWEˆGG&ñ'WFRÜ6∆ñ6µ≤vGG&ñ'WFRu“ê¢6V∆bÊ76W'DWV¬á&VBÇí¬6∆ñ6µ≤v&Vf˜&Ru“ê¢ñbFFW%ˆñB”“w7v"◊6Ü˜v66RrÊBvñGFÇñ‚É3#¬#Éì†¢2WÜW&6ó6RFÜR7GV¬FFW"¬Ê˜BˆÊ«í6˜ñVB&V7FÊv∆R‡¢F&vWB“vRÊ∆ˆ6F˜"Ü6∆ñ6µ≤wF&vWBu“ê¢&Wfñ˜W2“F&vWBÊWf«VFRÇ"ÜR¬GÇí”‚≤6ˆÁ7Bˆ∆B“RÊvWDGG&ñ'WFRÇw7Gñ∆Rrì≤RÁ7Gñ∆RÁ6WE&˜W'GíÇwG&Á6f˜&“r¬wG&Á6∆FUÇÇr≤GÇ≤wÇír¬vñ◊˜'FÁBrì≤&WGW&‚ˆ∆C≤“"¿¢“Ü&˜Ö≤wÇu“≤&˜Ö≤wvñGFÇu“Ú"≤„#Ríê¢G'ì†¢÷˜fVB“F&vWBÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'Dó4Ê˜DÊˆÊRÜ÷˜fVBê¢6VÁG&R“÷˜fVE≤wÇu“≤÷˜fVE≤wvñGFÇu“Ú ¢6V∆bÊ76W'EG'VRÇ”¬6VÁG&R¬¬÷˜fVBê¢&V¶V7FVB“6∆ñ6µˆ6ÜV6≤ávR¬6ˆÊfñr¬f«6Rê¢6V∆bÊ76W'Df«6Rá&V¶V7FVE≤vˆ≤u“¬&V¶V7FVBê¢6V∆bÊ76W'DWV¬Çá&V¶V7FVE≤wˆñÁBu“¬&V¶V7FVE≤v6˜VÁBu“í¬Öµ“¬íê¢6V∆bÊ76W'DWV¬á&VBÇí¬6∆ñ6µ≤v&Vf˜&Ru“ê¢fñÊ∆«ì†¢F&vWBÊWf«VFRÇ"ÜR¬ˆ∆Bí”‚ˆ∆B””“ÁV∆¬ÚRÁ&V÷˜fTGG&ñ'WFRÇw7Gñ∆Rrí¢RÁ6WDGG&ñ'WFRÇw7Gñ∆Rr¬ˆ∆Bí"¬&Wfñ˜W2ê¢6V∆bÊ76W'EG'VRÜ∆ñ˜WBávR¬6ˆÊfñrï≤vˆ≤u“ê¢ñbFFW%ˆñB”“w7v"÷7W'&VÁB÷óFV“rÊBvñGFÇ”“3#†¢26ˆÁ7V÷RßW7BˆÊRG'W7FVB6∆ñ6≤vóFÜ˜WBGfÊ6ñÊrFÜR∆ó7B‡¢F&vWB“vRÊ∆ˆ6F˜"Ü6∆ñ6µ≤wF&vWBu“ê¢F&vWBÊWf«VFRÇ""&V¬”‚V¬ÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬WfVÁB”‚∞¢WfVÁBÁ7F˜ñ÷÷VFñFU&˜vFñˆ‚Çì∞¢V¬ÊFF6WBÊ&∆ˆ6∂VB“7G&ñÊrÜWfVÁBÊó5G'W7FVBì∞¢“¬∂6GW&S¢G'VR¬ˆÊ6S¢G'VW“í"""ê¢6V∆bÊ76W'EG'VRá&W72ávR¬F&vWB¬F˜V6É‘f«6Rï≤vÜóBu’≤w6V∆bu“ê¢6V∆bÊ76W'DWV¬áF&vWBÊvWEˆGG&ñ'WFRÇvFF÷&∆ˆ6∂VBrí¬wG'VRrê¢6V∆bÊ76W'DWV¬á&VBÇí¬6∆ñ6µ≤v&Vf˜&Ru“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7&ˆ6W72◊7FW2‚∆ì¶fó'7B÷6Üñ∆BríÊvWEˆGG&ñ'WFRÇv&ñ÷7W'&VÁBrí¬w7FWrê¢ˆñÁFW"“&W72ávR¬vRÊ∆ˆ6F˜"Ü6∆ñ6µ≤wF&vWBu“í¬F˜V6É‘f«6Rê¢6V∆bÊ76W'EG'VRáˆñÁFW%≤vÜóBu’≤w6V∆bu“¬ˆñÁFW"ê¢ˆ'6W'fVB“vRÊ∆ˆ6F˜"Ü6∆ñ6µ≤vˆ'6W'fRu“ê¢ñb6∆ñ6µ≤vGG&ñ'WFRu“”“wFWáD6ˆÁFVÁBs†¢WáV7BÜˆ'6W'fVBíÁFıˆÜfU˜FWáBÜ6∆ñ6µ≤vgFW"u“¬W6UˆñÊÊW%˜FWáC’G'VRê¢V«6S†¢WáV7BÜˆ'6W'fVBíÁFıˆÜfUˆGG&ñ'WFRÜ6∆ñ6µ≤vGG&ñ'WFRu“¬6∆ñ6µ≤vgFW"u“ê¢6V∆bÊ76W'DWV¬á&VBÇí¬6∆ñ6µ≤vgFW"u“ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢fñÊ∆«ì†¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††•5ETDîııDUÖE2“≤vÜV∆∆Úv˜&∆Br¬$ÜV∆∆Ú¬v˜&∆B6‚wB7F˜"¬vfW'í∆ˆÊr∆ñÊRˆb˜&FñÊ'ív˜&G2FÜB6Ü˜V∆Bw&ñÁFÚ6WfW&¬∆ñÊW2r¬w7WW&6∆ñg&vñ∆ó7Fñ6Wáñ∆ñFˆ6ñ˜W5ˆó5ˆ˜v˜&Br¬v6l:íÊ:˜fR,:ó7V‹:ír¿¢s2„BRÊr‚Ê"WÜ◊∆RÊ6ˆ“r¬s«Fs‚b'V˜FR"¬w6ñÊv∆U¬rr¬~ŸYŒ´Zﬁ…kBÿXﬁ»™Nÿ´Ç…Ë^∏∏é∏∫Br¬wÖ∆Áï∆Â∆Á¢r¬wF%«FÜW&Rr¬	¯ÀV÷ˆ¶í	˘ﬂ	¯˚“f∆r	¯zˇ	¯{Rr¬v∆ñÊRˆÊU«%∆Ê∆ñÊRGvÚr¬ru–††¶FVb7GVFñı˜&ÊFˆ’˜66VÊRá"¬w&’G'VRì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢66VÊR“7GVFñÚÁ7GVFñıˆ&∆Ê≤Çê¢66VÊRÁWFFRávñGFÉ◊"Á&ÊFñÁBÉcB¬ìí¬ÜVñváC◊"Á&ÊFñÁBÉcB¬sí¬&6∂w&˜VÊC◊"Ê6Üˆñ6RÖ≤vÊˆÊRr¬r4dddddbr¬r3Ñtr¬r6cÜcvc"u“íê¢ÁV÷&W"“∆÷&F∆˜r¬ÜñvÉ¢"Ê6Üˆñ6RÖ∑"Á&ÊFñÁBÜ∆˜r¬ÜñvÇí¬&˜VÊBá"ÁVÊñf˜&“Ü∆˜r¬ÜñvÇí¬"Ê6Üˆñ6RÖ≥¬"¬5“íï“ê¢f˜"íñ‚&ÊvRá"Á&ÊFñÁBÉ¬ríì†¢∂ñÊB“"Ê6Üˆñ6RÖ≤w&V7Br¬vV∆∆ó6Rr¬wG&ñÊv∆Rr¬v'&˜rr¬v6∆ˆ6≤r¬wFWáBr¬wFWáBr¬vÜVF÷r¬vñ÷vRu“ê¢∆ñB“bt«∂ó“r≤"Ê6Üˆñ6RÖ≤rr¬|:ír¬	˘àu“ê¢ñb∂ñÊB”“vÜVF÷s†¢6ˆ«2“"Á&ÊFñÁBÉ¬Bê¢∆ñW"“7GVFñÚÁ7GVFñıˆ÷G&óÖˆ∆ñW"á≤w¢s¢µ¥ÊˆÊRñb"Á&ÊFˆ“Çí¬„RV«6R"Ê6Üˆñ6RÖ∑"Á&ÊFñÁBÇ”R¬íí¬&˜VÊBá"ÁVÊñf˜&“Ç”R¬íí¬2ï“íf˜"Úñ‚&ÊvRÜ6ˆ«2ï“f˜"Úñ‚&ÊvRá"Á&ÊFñÁBÉ¬Bíï◊“¬∆ñBê¢∆ñW%≤v∆WfV«2u““"Ê6Üˆñ6RÖ≥¬¬"¬R¬#Se“ê¢∆ñW%≤v∆&V«2u““"Ê6Üˆñ6RÖµG'VR¬f«6U“ê¢V∆ñb∂ñÊB”“vñ÷vRs†¢∆ñW"“7GVFñÚÁ7GVFñıˆñ÷vUˆ∆ñW"ÇvFF¶ñ÷vR˜Ês∂&6ScB¬r≤&6ScBÊ#cFVÊ6ˆFRá7GVFñÚÁ7GVFñı˜ÊuˆVÊ6ˆFRÉ"¬"¬'óFW2á"Á&ÊG&ÊvRÉ#Sbíf˜"Úñ‚&ÊvRÉbííííÊFV6ˆFRÇv66ñírí¬"¬"¬∆ñB¬66VÊU≤wvñGFÇu“ê¢∆ñW"ÁWFFRÜ6V∆√◊"Ê6Üˆñ6RÖ≥¬"¬Ö“í¬∆WfV«3◊"Ê6Üˆñ6RÖ≥#Sb¬E“í¬6◊∆ñÊs◊"Ê6Üˆñ6RÖ≤wóÜV∆FVBr¬w6÷ˆ˜FÇu“í¬÷ˆÊÛ◊"Ê6Üˆñ6RÖµG'VR¬f«6U“í¬fñ∆√◊"Ê6Üˆñ6RÖ≤r3Üvr¬r4dddddbu“íê¢V∆ñb∂ñÊB”“wFWáBs†¢∆ñW"“7GVFñÚÁ7GVFñı˜∆6RÇwFWáBr¬∆ñB¬¬¬fñ∆√◊"Ê6Üˆñ6RÖ≤r3Üvr¬r4dddddbr¬vÊˆÊRu“í¬FWáC◊"Ê6Üˆñ6RÖ5ETDîııDUÖE2í¬fˆÁC◊"Ê6Üˆñ6RÖ≤w6Á2r¬v÷ˆÊÚu“í¬÷ˆÊÛ◊"Ê6Üˆñ6RÖµG'VR¬f«6U“í¬w&◊w&ÊB"Ê6Üˆñ6RÖµG'VR¬f«6U“íê¢∆ñW"ÁWFFRÜfˆÁE6ó¶S÷ÁV÷&W"Éb¬ìbí¬s◊"Ê6Üˆñ6RÖ≥C¬#¬3¬s“íê¢ñb"Á&ÊFˆ“Çí¬„3†¢∆ñW%≤v&ˆ∆Bu““"Ê6Üˆñ6RÖµG'VR¬f«6U“ê¢V«6S†¢∆ñW"“7GVFñÚÁ7GVFñı˜∆6RÜ∂ñÊB¬∆ñB¬¬¬˜WF∆ñÊS◊"Á&ÊFˆ“Çí¬„2¬'&˜u˜7Gñ∆S◊"Ê6Üˆñ6RÖ≤v&VvñÊÊW"r¬wG&ñÊv∆Ru“í¬'&˜u˜∆6V÷VÁC◊"Ê6Üˆñ6RÖ≤wFór¬v÷ñFF∆Ru“í¿¢6∆ˆ6µ˜Fñ÷S÷bw∑"Á&ÊFñÁBÉ¬#2ó”ß∑"Á&ÊFñÁBÉ¬Síì£&G“r¬fñ∆√◊"Ê6Üˆñ6RÖ≤r3Üvr¬r4dddddbr¬vÊˆÊRu“íê¢∆ñW"ÁWFFRá7G&ˆ∂UvñGFÉ◊"Ê6Üˆñ6RÖ≥¬¬2¬b¬cE“íê¢ñb∂ñÊB”“v'&˜rs†¢∆ñW%≤vÜVE6ó¶Ru““"Ê6Üˆñ6RÖ≥¬#Ç¬C¬S"¬r„U“ê¢∆ñW"ÁWFFRáÉ÷ÁV÷&W"Ç”3¬Cí¬ì÷ÁV÷&W"Ç”3¬Éí¬&˜FFñˆ„◊"Ê6Üˆñ6RÖ≥¬¬R¬”ì¬32„R¬3c¬”3c“í¬˜6óGì◊"Ê6Üˆñ6RÖ≥¬¬„R¬„#R¬“íê¢ñb∂ñÊB“vÜVF÷rÊB∂ñÊB“vñ÷vRrÊB∂ñÊB“wFWáBr˜"∂ñÊB”“wFWáBs†¢∆ñW"ÁWFFRás÷∆ñW%≤wru“ñb∂ñÊB”“wFWáBrV«6RÁV÷&W"ÉÇ¬ìí¬É÷ÁV÷&W"ÉÇ¬cíê¢V«6S†¢∆ñW"ÁWFFRás÷ÁV÷&W"ÉÇ¬ìí¬É÷ÁV÷&W"ÉÇ¬cíê¢66VÊU≤v∆ñW'2u“ÊVÊBÜ∆ñW"ê¢&WGW&‚66VÊP††¶FVb7GVFñıˆF÷vRá"¬66VÊRì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢66VÊR“7GVFñÚÁ7GVFñıˆ6∆ˆÊRá66VÊRê¢&B“¥ÊˆÊR¬¬”¬ìììí¬wÇr¬G'VR¬µ“¬∑“¬„R¬r3#3CVrr¬rr¬"¢¢C¬„R¬¬vÊˆÊRr¬r4dddddbu–¢∆ñW'2“66VÊU≤v∆ñW'2u–¢ñbÊ˜B∆ñW'2˜""Á&ÊFˆ“Çí¬„3†¢66VÊU∑"Ê6Üˆñ6RÖ≤wvñGFÇr¬vÜVñváBr¬v&6∂w&˜VÊBr¬w66ÜV÷r¬v∆ñW'2u“ï““"Ê6Üˆñ6RÜ&Bê¢V∆ñb"Á&ÊFˆ“Çí¬„ì†¢∆ñW"“"Ê6Üˆñ6RÜ∆ñW'2ê¢∂Wí“"Ê6Üˆñ6RÜ∆ó7BÜ∆ñW"íê¢∆ñW%∂∂Wï““"Ê6Üˆñ6RÜ&Bê¢ñb"Á&ÊFˆ“Çí¬„3†¢FV¬∆ñW%∂∂Wï–¢V«6S†¢∆ñW'2ÊVÊBÜ∆ñW'5≥“ê¢&WGW&‚66VÊP††¶6∆72ñ÷vU7GVFñÙ'&˜w6W%FW7G2ÖvT66Rì†¢""%FÜRñ÷vR7GVFñÚvRñ‚&V¬'&˜w6W#¢óG2Gvñ‚vófW2óFÜˆ‚w2Á7vW"áFÜR&V6˜&FVB6˜&RÊß2˜WGWG2¬ÊB6VVFVB&ÊFˆ“66VÊW2¬∆ñW'2¬Üó7F˜&ñW2ÊB&VgW6«2vóFÇFÜVó"FWáBí¬ÊBFÜP¢VFóF˜"∆6W2¬÷˜fW2¬VFóG2¬ñ◊˜'G2¬Wá˜'G2ÊB&W7F˜&W2∆ñW'2‚"" †¢FVb6WEWá6V∆bì†¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'B6ˆ◊ˆÊVÁEˆFˆ7V÷VÁ@¢6V∆bÊ˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜vW2á≤vñ÷vR◊7GVFñÚÊáF÷¬s¢6ˆ◊ˆÊVÁEˆFˆ7V÷VÁBÇ&ñ÷vW7GVFñÚ"ó“íê¢6V∆bÁ∆ów&ñváEˆ÷ÊvW"“7ñÊ5˜∆ów&ñváBÇê¢6V∆bÁ∆ów&ñváB“6V∆bÁ∆ów&ñváEˆ÷ÊvW"ÂıˆVÁFW%ıÚÇê¢6V∆bÊ'&˜w6W"“'&˜w6W%ˆVÊvñÊRá6V∆bÁ∆ów&ñváBíÊ∆VÊ6ÇÇê¢6V∆bÊ6ˆÁFWáB“6V∆bÊ'&˜w6W"ÊÊWuˆ6ˆÁFWáBáfñWw˜'C◊≤wvñGFÇs¢ì¬vÜVñváBs¢C“¬66WEˆF˜vÊ∆ˆG3’G'VRê¢6V∆bÊW'&˜'2¬6V∆bÊWáFW&Ê¬“µ“¬µ–†¢FVbvRá6V∆b¬6ó¶S‘ÊˆÊR¬66WC’G'VRì†¢vR“6V∆bÊ6ˆÁFWáBÊÊWu˜vRÇê¢ñb6ó¶S†¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá6ó¶Rê¢6V∆bÁvF6ÇávRê¢vRÊˆ‚ÇvFñ∆ˆrr¬∆÷&FFñ∆ˆs¢6V∆bÊW'&˜'2ÊVÊBÇv'&˜w6W"Fñ∆ˆs¢r≤Fñ∆ˆrÊ÷W76vRíí2óB6∑2vóFÇFÜR6Ü&VB6ÜVW@¢Á7vW%˜6ÜVWG2ávR¬66WBê¢vRÊv˜FÚá6V∆bÊ˜&ñvñ‚≤rˆñ÷vR◊7GVFñÚÊáF÷¬rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çu∂FF◊Ví÷ñ÷vW7GVFñı’∂FF◊&VGï“rê¢&WGW&‚vP†¢FVbFW7Eˆ&ˆ&EˆfóG5ˆóG5˜7fuˆEˆg&7FñˆÊ≈ˆÜVñváG2á6V∆bì†¢g&ˆ“'F∂∆ñ"Á∆Ff˜&’ˆFFW"ñ◊˜'B∆ñ˜WEˆ6ÜV6∑ˆñÁ@†¢vR“6V∆bÁvRÇê¢6V∆V7F˜"“r6ñ÷vW7GVFñÚ∂FF÷ó3“&&ˆ&B%“p¢&ˆ&B“vRÊ∆ˆ6F˜"á6V∆V7F˜"ê¢WáV7BÜ&ˆ&BÊ∆ˆ6F˜"Çsß66˜R‚7frrííÁFıˆ&U˜fó6ñ&∆RÇê¢f˜"vñGFÇñ‚É3#¬3ÉB¬#Éì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇì†¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢É“ê¢&V6VóB“∆ñ˜WEˆ6ÜV6∑ˆñÁBávR¬∑6V∆V7F˜%“¬F&vWG3’µ“¬GW&FñˆÂˆ◊3”cBê¢6V∆bÊ76W'EG'VRá&V6VóE≤vˆ≤u“¬&V6VóBê¢6V∆bÊ76W'DWV¬Ü&ˆ&BÊWf«VFRÇ&R”‚vWD6ˆ◊WFVE7Gñ∆RÜRíÊ˜fW&f∆˜uí"í¬vÜñFFV‚rê†¢2“““ÜV«W'2“““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““–¢FVbW∆ˆBá6V∆b¬vR¬6V∆V7F˜"¬Ê÷R¬FFì†¢"".)™FÜRfñ∆RvˆW22FÇˆ‚Fó6≥¢∆ów&ñváBÜÊG2∆ˆ6¬'&˜w6W"FÜRFÇñÁ7FVBˆb6VÊFñÊrFÜR'óFW22&6ScBá„#‘"f˜"FÜR6ó¶R∆ñ÷óG2í‚"" ¢fˆ∆FW"“FÇáFV◊fñ∆RÊ÷∂GFV◊Çíí2ˆÊRfˆ∆FW"W"fñ∆S¢FÜRvR÷í7Fñ∆¬Üˆ∆BFÜR&Wfñ˜W2fñ∆RˆbFÜR6÷RÊ÷P¢6V∆bÊFD6∆VÁWá6áWFñ¬Á&◊G&VR¬fˆ∆FW"¬G'VRê¢Üfˆ∆FW"ÚÊ÷RíÁw&óFUˆ'óFW2ÜFFê¢vRÁ6WEˆñÁWEˆfñ∆W2á6V∆V7F˜"¬fñ∆W3’∑7G"Üfˆ∆FW"ÚÊ÷Rï“ê†¢FVb66VÊRá6V∆b¬vRì†¢&WGW&‚vRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRrê†¢FVbFFá6V∆b¬vR¬Ê÷Rì†¢&WGW&‚vRÊvWEˆGG&ñ'WFRÇr6ñ÷vW7GVFñÚr¬vFF“r≤Ê÷Rê†¢FVb7FGW2á6V∆b¬vRì†¢&WGW&‚vRÊñÊÊW%˜FWáBÇu∂FF÷ó3“'7FGW2%“rê†¢FVbñÁFVBá6V∆b¬vRì†¢&WGW&‚ñÁBá6V∆bÊFFávR¬wñÁFVBríê†¢FVbñÁBá6V∆b¬vR¬7Fñˆ‚ì†¢""%'V‚‚7Fñˆ‚ÊBvóBVÁFñ¬FÜR&ˆ&BÜ2&VV‚G&v‚vñ‚‚"" ¢&Vf˜&R“6V∆bÁñÁFVBávRê¢7Fñˆ‚Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Çv"”‚∂Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF◊Ví÷ñ÷vW7GVFñı“"íÊFF6WBÁñÁFVB‚"r¬&s÷&Vf˜&Rê†¢FVbBá6V∆b¬vR¬Ç¬íì†¢&˜Ç“vRÊWf«VFRÇrÇí”‚≤6ˆÁ7B"“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷&ˆ&E“7fr"íÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇì≤&WGW&‚∑"ÁÇ¬"Áí¬"ÁvñGFÇ¬"ÊÜVñváE““rê¢66VÊR“6V∆bÁ66VÊRávRê¢&WGW&‚&˜Ö≥“≤Ç¢&˜Ö≥%“Ú66VÊU≤wvñGFÇu“¬&˜Ö≥“≤í¢&˜Ö≥5“Ú66VÊU≤vÜVñváBu–†¢FVb&W72á6V∆b¬vR¬Ç¬íì†¢7Ç¬7í“6V∆bÊBávR¬Ç¬íê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ÷˜W6RÊ6∆ñ6≤á7Ç¬7ííê†¢FVbFˆˆ¬á6V∆b¬vR¬Ê÷Rì†¢vRÊ6ÜV6≤ÜbvñÁWE∂Ê÷S“&ó2◊Fˆˆ¬%’∑f«VS“'∂Ê÷W“%“rê†¢FVbG&uˆÜÊF∆Rá6V∆b¬vR¬7F'B¬VÊBì†¢""%&W72FÜR&W6ó¶RÜÊF∆RB7F'FÊB&V∆V6RBVÊFá66VÊR6ˆ˜&FñÊFW2ívóFÇWfVÁG26VÁBFÚFÜRÜÊF∆RóG6V∆b¬6ÚFÜRVÊvñÊRw2ÜóBFW7FñÊrˆb&˜FFVB6˜&ÊW"ó2Ê˜B'BˆbFÜR6ÜV6≤‚"" ¢á7Ç¬7íí¬ÜWÇ¬Wíí“6V∆bÊBávR¬ß7F'Bí¬6V∆bÊBávR¬¶VÊBê¢vRÊWf«VFRÇ"""Ö∑7Ç¬7í¬WÇ¬Wï“í”‚≤6ˆÁ7B&ˆ&B“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çu∂FF÷ó3÷&ˆ&E“rí¬ÜÊF∆R“&ˆ&BÁVW'ï6V∆V7F˜"Çu∂FF÷ÜÊF∆U“rì∞¢6ˆÁ7B÷∂R“áGóR¬Ç¬íí”‚ÊWrˆñÁFW$WfVÁBáGóR¬∂6∆ñVÁEÉ¢Ç¬6∆ñVÁEì¢í¬'WGFˆ„¢¬'V&&∆W3¢G'VR¬6Ê6V∆&∆S¢G'VR¬ˆñÁFW$ñC¢¬ˆñÁFW%GóS¢v÷˜W6Rr¬ó5&ñ÷'ì¢G'VW“ì∞¢ÜÊF∆RÊFó7F6ÑWfVÁBÜ÷∂RÇwˆñÁFW&F˜v‚r¬7Ç¬7ííì≤&ˆ&BÊFó7F6ÑWfVÁBÜ÷∂RÇwˆñÁFW&÷˜fRr¬á7Ç≤WÇíÚ"¬á7í≤WííÚ"íì≤&ˆ&BÊFó7F6ÑWfVÁBÜ÷∂RÇwˆñÁFW&÷˜fRr¬WÇ¬Wííì≤&ˆ&BÊFó7F6ÑWfVÁBÜ÷∂RÇwˆñÁFW'Wr¬WÇ¬Wííí“"""¬∑7Ç¬7í¬WÇ¬Wï“ê†¢FVb&∆Ê≤á6V∆b¬vRì†¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&∆Ê≤%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬srê†¢FVb6∆¬á6V∆b¬vR¬¶ˆ'2ì†¢7GVFñıˆ6∆¬“""&¶ˆ'2”‚≤6ˆÁ7B2“7v$ñ÷vU7GVFñÛ≤2ÁW6T6Áf4÷WG&ñ72Üf«6Rì≤6ˆÁ7BWáÊB“b”‚'&íÊó4'&íábíÚbÊ÷ÜWáÊBí¢bbbGóVˆbb””“vˆ&¶V7BrÚÇuı˜&WVBrñ‚bÚbÂı˜&WVE≥“≤bÂı˜&WVE≥“Á&WVBábÂı˜&WVE≥%“í¢ˆ&¶V7BÊg&ˆ‘VÁG&ñW2Ñˆ&¶V7BÊVÁG&ñW2ábíÊ÷ÇÖ∂≤¬Ö“í”‚∂≤¬WáÊBáÇï“ííí¢cµ∆‚&WGW&‚¶ˆ'2Ê÷ÇÖ∂f‚¬&s“í”‚≤6ˆÁ7B&r“WáÊBÜ&sì≤G'í≤&WGW&‚∂ˆ≥¢ÇÇí”‚≤7vóF6ÇÜf‚í∞¢66Rvß6ÁV“s¢&WGW&‚7G&ñÊrÜ&rì≤66Rvß6ß6ˆ‚s¢&WGW&‚•4Ù‚Á7G&ñÊvñgíÜ&rì≤66RvÜVD6ˆ∆˜"s¢&WGW&‚2ÊÜVD6ˆ∆˜"Ç‚‚Ê&rì≤66Rv÷G&óÇs¢&WGW&‚2Ê÷G&óÇÜ&rì≤66Rwf∆ñFFRs¢&WGW&‚2Áf∆ñFFRÜ&rì∞¢66Rv÷˜6ñ2s¢&WGW&‚≤‚‚Â2Ê÷˜6ñ5$t$Ü&u≥“¬‚‚Ê&rÁ6∆ñ6RÉíï”≤66Rv'&˜rs¢&WGW&‚2Ê'&˜tvVˆ÷WG'íÇ‚‚Ê&rì≤66Rv˜WGWE6ó¶Rs¢&WGW&‚2Ê˜WGWE6ó¶RÇ‚‚Ê&rì≤66RwÊuñ∆ˆBs¢&WGW&‚2ÁÊuñ∆ˆBÜ&rì∞¢66RwFWáD∆ñ˜WBs¢&WGW&‚2ÁFWáD∆ñ˜WBÜ&rì≤66Rv∆ñW%5drs¢&WGW&‚2Ê∆ñW%5drÜ&rì≤66Rw7frs¢&WGW&‚2Á7frÜ&u≥“¬VÊFVfñÊVB¬&u≥“ì≤66Rwv˜&G2s¢&WGW&‚2Áv˜&G2Ü&rì≤66Rvw&ÜV÷W2s¢&WGW&‚2Êw&ÜV÷W2Ü&rì∞¢66RvÜó7F˜'ís¢≤∆WBÉ≤6ˆÁ7B7FFW2“µ”≤f˜"Ü6ˆÁ7B∂˜¬66VÊU“ˆb&rí≤ñbÜ˜””“vÊWrríÇ“ÊWr2‰Üó7F˜'íá66VÊRì≤V«6RñbÜ˜””“v6ˆ÷÷óBríÇÊ6ˆ÷÷óBá66VÊRì≤V«6RñbÜ˜””“wVÊFÚríÇÁVÊFÚÇì≤V«6RÇÁ&VFÚÇì∞¢7FFW2ÁW6ÇÖ∂ÇÊñÊFWÇ¬ÇÊóFV◊2Ê∆VÊwFÖ“í“&WGW&‚∑7FFW2¬óFV◊3¢ÇÊóFV◊2¬v˜&∑76S¢2Áv˜&∑76UFWáBÜÇó“–¢66Rw∆6Rs¢&WGW&‚2Á∆6RÜ&u≥“¬&u≥“¬&u≥%“¬&u≥5“¬&u≥E“ì≤66RwFWáD∆ñW"s¢&WGW&‚2ÁFWáD∆ñW"Ç‚‚Ê&rì≤66Rv÷G&óÑ∆ñW"s¢&WGW&‚2Ê÷G&óÑ∆ñW"Ç‚‚Ê&rì≤66Rvñ÷vT∆ñW"s¢&WGW&‚2Êñ÷vT∆ñW"Ç‚‚Ê&rì∞¢66RvFV÷Ús¢&WGW&‚2ÊFV÷ı66VÊRÇì≤66Rw7F◊FV÷Ús¢&WGW&‚2Á7F◊FV÷ı66VÊRÇì≤66Rv&∆Ê≤s¢&WGW&‚2Ê&∆Ê≤Çì∞¢66Rw6ñÊ6˜2s¢&WGW&‚µ2Á6ñ‚Ü&rí¬2Ê6˜2Ü&rï”∞¢66RwFWáD∆ñ˜WD“s¢&WGW&‚2ÁFWáD∆ñ˜WBÜ&u≥“¬B”‚'&íÊg&ˆ“áBíÊ∆VÊwFÇ¢&u≥“ì∞¢66RvÜó7F˜'ï'V‚s¢≤6ˆÁ7BÇ“ÊWr2‰Üó7F˜'íÜ&u≥“í¬6VV‚“µ”≤f˜"Ü6ˆÁ7B∂˜¬66VÊU“ˆb&rÁ6∆ñ6RÉíí≤ñbÜ˜””“v6ˆ÷÷óBríÇÊ6ˆ÷÷óBá66VÊRì≤V«6RñbÜ˜””“wVÊFÚríÇÁVÊFÚÇì≤V«6RñbÜ˜””“w&VFÚríÇÁ&VFÚÇì≤V«6RñbÜ˜””“wG&ñ“rí≤ÇÊóFV◊2“ÇÊóFV◊2Á6∆ñ6RÇ”ì≤ÇÊñÊFWÇ““6VV‚ÁW6ÇÖ∂ÇÊñÊFWÇ¬ÇÊóFV◊2Ê∆VÊwFÇ¬•4Ù‚Á7G&ñÊvñgíÜÇÊ7W'&VÁBï“í“&WGW&‚6VV‚–¢66Rwv˜&∑76Rs¢≤6ˆÁ7BÇ“ÊWr2‰Üó7F˜'íÜ&u≥“ì≤f˜"Ü6ˆÁ7B2ˆb&rÁ6∆ñ6RÉííÇÊ6ˆ÷÷óBá2ì≤&WGW&‚2Áv˜&∑76UFWáBÜÇí–¢FVfV«C¢Fá&˜rÊWrW'&˜"ÇwVÊ∂Ê˜v‚r≤f‚í““íÇí““6F6ÇÜRí≤&WGW&‚∂W'&˜#¢RÊ÷W76vW“““í“"" ¢&WGW&‚vRÊWf«VFRá7GVFñıˆ6∆¬¬¶ˆ'2ê†¢FVb6÷Rá6V∆b¬v˜B¬WáV7Bì†¢&WGW&‚v˜B”“WáV7@†¢FVbóÜV«2á6V∆b¬FFì†¢ñ◊˜'Bñ¢g&ˆ“î¬ñ◊˜'Bñ÷vP¢vóFÇñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜFFíí2ñ÷vS†¢ñ÷vRÊ∆ˆBÇê¢&WGW&‚ñ÷vRÊ6ˆÁfW'BÇu$t$rê†¢FVbF˜vÊ∆ˆBá6V∆b¬vR¬6V∆V7F˜"ì†¢vóFÇvRÊWáV7EˆF˜vÊ∆ˆBÇí2F˜vÊ∆ˆC†¢vRÊ6∆ñ6≤á6V∆V7F˜"ê¢&WGW&‚F˜vÊ∆ˆBÁf«VR¬˜V‚ÜF˜vÊ∆ˆBÁf«VRÁFÇÇí¬w&"ríÁ&VBÇê†¢2“““FÜRGvñ‚vófW2óFÜˆ‚w2Á7vW"“““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““–¢FVbFW7EˆWfW'ï˜&V6˜&FVEˆ6˜&Uˆß5ˆ˜WGWEˆó5˜&W&ˆGV6VEˆñÂ˜FÜU˜vRá6V∆bì†¢7GVFñıˆvˆ∆FV‚“ß6ˆ‚Ê∆ˆG2ÇÖFÇÖıˆfñ∆UıÚíÁ&W6ˆ«fRÇíÁ&VÁG5≥“ÚvfóáGW&W2rÚw7GVFñıˆvˆ∆FV‚Êß6ˆ‚ríÁ&VE˜FWáBÜVÊ6ˆFñÊs“wWFb”Çríê¢vR“6V∆bÁvRÇê¢66W2“7GVFñıˆvˆ∆FVÂ≤v66W2u–¢˜WF6ˆ÷W2“6V∆bÊ6∆¬ávR¬µ∂5≤vf‚u“¬5≤v&ru’“f˜"2ñ‚66W5“ê¢&B“µ–¢f˜"66R¬v˜Bñ‚¶óÜ66W2¬˜WF6ˆ÷W2ì†¢ñb66U≤vf‚u“ñ‚ÇvFV÷Úr¬w7F◊FV÷ÚríÊBvˆ≤rñ‚v˜C†¢f˜"í¬∆ñW"ñ‚VÁV÷W&FRÜv˜E≤vˆ≤u’≤v∆ñW'2u“ì†¢∆ñW%≤vñBu““bt«∂ó“p¢ñbvW'&˜"rñ‚66S†¢ˆ≤“v˜BÊvWBÇvW'&˜"rí”“66U≤vW'&˜"u–¢V«6S†¢ˆ≤“vˆ≤rñ‚v˜BÊBÜv˜E≤vˆ≤u“”“66U≤vˆ≤u“ñbó6ñÁ7FÊ6RÜ66U≤vˆ≤u“¬7G"íV«6R7GVFñıˆ6Êˆ‚Üv˜E≤vˆ≤u“í”“7GVFñıˆ6Êˆ‚Ü66U≤vˆ≤u“íê¢ñbÊ˜Bˆ≥†¢&BÊVÊBÇÜ66U≤vf‚u“¬ß6ˆ‚ÊGV◊2Ü66U≤v&ru“¬VÁ7W&Uˆ66ñì‘f«6Rï≥£#“¬7G"Üv˜Bï≥£#“íê¢6V∆bÊ76W'DWV¬Ü&E≥£U“¬µ“ê¢6V∆bÊ76W'Dw&VFW$WV¬Ü∆V‚Ü66W2í¬Sê†¢FVbFW7E˜&ÊFˆ’˜66VÊW5ˆG&u˜FÜU˜6÷U˜7fuˆñÂ˜óFÜˆÂˆÊE˜FÜU˜vRá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ◊7frrê¢¶ˆ'2¬WáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉ#Sì†¢66VÊR“7GVFñı˜&ÊFˆ’˜66VÊRá"ê¢66∆R“"Ê6Üˆñ6RÖ≥¬¬"¬„R¬B¬„#U“ê¢¶ˆ'2ÊVÊBÖ≤w7frr¬∑66VÊR¬66∆U’“ê¢G'ì†¢WáV7BÊVÊBá≤vˆ≤s¢7GVFñÚÁ7GVFñı˜7frá66VÊR¬ÊˆÊR¬66∆Ró“ê¢WÜ6WB7GVFñÚÂ7GVFñÙW'&˜"2W'&˜#†¢WáV7BÊVÊBá≤vW'&˜"s¢7G"ÜW'&˜"ó“ê¢f˜"vÁB¬v˜B¬¶ˆ"ñ‚¶óÜWáV7B¬6V∆bÊ6∆¬ávR¬¶ˆ'2í¬¶ˆ'2ì†¢ñbvW'&˜"rñ‚vÁC†¢6V∆bÊ76W'DWV¬Üv˜BÊvWBÇvW'&˜"rí¬vÁE≤vW'&˜"u“ê¢V«6S†¢6V∆bÊ76W'EG'VRÇvˆ≤rñ‚v˜BÊB6V∆bÁ6÷RÜv˜E≤vˆ≤u“¬vÁE≤vˆ≤u“í¬Ü¶ˆ%≥’≥“¬v˜Bíê¢6V∆bÊ76W'Dw&VFW"á7V“Çvˆ≤rñ‚Rf˜"Rñ‚WáV7Bí¬#¬v÷˜7B&ÊFˆ“66VÊW2&Rf∆ñBrê†¢FVbFW7EˆF÷vVE˜66VÊW5ˆ&U˜&VgW6VE˜vóFÖ˜FÜU˜6÷U˜FWáBá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ◊f∆ñFFRrê¢¶ˆ'2¬WáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉCì†¢66VÊR“7GVFñıˆF÷vRá"¬7GVFñı˜&ÊFˆ’˜66VÊRá"íê¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬66VÊU“ê¢G'ì†¢WáV7BÊVÊBá≤vˆ≤s¢7GVFñÚÁ7GVFñı˜f∆ñFFRá66VÊRó“ê¢WÜ6WB7GVFñÚÂ7GVFñÙW'&˜"2W'&˜#†¢WáV7BÊVÊBá≤vW'&˜"s¢7G"ÜW'&˜"ó“ê¢f˜"vÁB¬v˜B¬¶ˆ"ñ‚¶óÜWáV7B¬6V∆bÊ6∆¬ávR¬¶ˆ'2í¬¶ˆ'2ì†¢ñbvW'&˜"rñ‚vÁC†¢6V∆bÊ76W'DWV¬Üv˜BÊvWBÇvW'&˜"rí¬vÁE≤vW'&˜"u“¬¶ˆ%≥“ê¢V«6S†¢6V∆bÊ76W'DWV¬á7GVFñıˆ6Êˆ‚Üv˜BÊvWBÇvˆ≤ríí¬7GVFñıˆ6Êˆ‚ávÁE≤vˆ≤u“í¬¶ˆ%≥“ê¢&VgW6VB“7V“ÇvW'&˜"rñ‚Rf˜"Rñ‚WáV7Bê¢6V∆bÊ76W'EG'VRÉ¬&VgW6VB¬3ì¬&VgW6VBê†¢FVbFW7E˜w&VE˜FWáEˆ'&V∑5˜FÜU˜6÷UˆñÂ˜óFÜˆÂˆÊE˜FÜU˜vUˆf˜%ˆ∆FñÂˆÊEˆÜÊwV¬á6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ◊w&rê¢¶ˆ'2¬WáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉ3ì†¢∆ñW"“7GVFñÚÁ7GVFñı˜FWáEˆ∆ñW"á"Ê6Üˆñ6RÖ5ETDîııDUÖE2í¬wBr¬¬¬w&’G'VRê¢∆ñW"ÁWFFRás◊"Ê6Üˆñ6RÖ≥C¬É¬#¬3¬s“í¬fˆÁE6ó¶S◊"Ê6Üˆñ6RÖ≥Ç¬b¬#B¬CÖ“í¬fˆÁC◊"Ê6Üˆñ6RÖ≤w6Á2r¬v÷ˆÊÚu“íê¢¶ˆ'2ÊVÊBÖ≤wFWáD∆ñ˜WBr¬∆ñW%“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜FWáEˆ∆ñ˜WBÜ∆ñW"íê¢«Ü&WB“∆ó7BÇv&4"í‚√≥•¬uÚ’«B"rí≤≤|:ír¬|;r¬|»r¬~ŸY¬r¬~´Z“r¬~…kBr¬	˘àr¬	˘“r¬~(“r¬~˚àÚr¬	¯zÚr¬	¯{Rr¬rr¬rÇr¬~8r¬~8"r¬~8*"r¬~k "u–¢f˜"Úñ‚&ÊvRÉ3ì†¢FWáB“rrÊ¶ˆñ‚á"Ê6Üˆñ6RÜ«Ü&WBíf˜"Úñ‚&ÊvRá"Á&ÊFñÁBÉ¬Bííê¢¶ˆ'2ÊVÊBÖ≤wv˜&G2r¬FWáE“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜v˜&G2áFWáBíê¢¶ˆ'2ÊVÊBÖ≤vw&ÜV÷W2r¬FWáE“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñıˆw&ÜV÷W2áFWáBíê¢f˜"Úñ‚&ÊvRÉ3ì†¢∆ñW"“7GVFñÚÁ7GVFñı˜FWáEˆ∆ñW"á"Ê6Üˆñ6RÖ5ETDîııDUÖE2≤≤v&6BVfvÇñ¢r¬v&6FVfvÜñ¢r¬v"6BVbvÇu“í¬wBr¬¬¬w&’G'VRê¢W"“"Ê6Üˆñ6RÖ≥¬R¬“ê¢∆ñW"ÁWFFRás◊W"¢"Ê6Üˆñ6RÖ≥¬"¬2¬B¬R¬Ç¬í¬¬¬"¬#¬C“í≤"Ê6Üˆñ6RÖ≥¬¬”¬“íê¢¶ˆ'2ÊVÊBÖ≤wFWáD∆ñ˜WD“r¬∂∆ñW"¬W%’“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜FWáEˆ∆ñ˜WBÜ∆ñW"¬∆÷&FFWáB¬W#◊W#¢∆V‚áFWáBí¢W"íê¢v˜B“6V∆bÊ6∆¬ávR¬¶ˆ'2ê¢f˜"¶ˆ"¬vÁB¬˜WBñ‚¶óÜ¶ˆ'2¬WáV7B¬v˜Bì†¢6V∆bÊ76W'DWV¬Ü˜WBÊvWBÇvˆ≤rí¬vÁB¬¶ˆ"ê†¢FVbFW7Eˆ∆ñW'5ˆFV÷˜5ˆÜó7F˜'ïˆÊE˜v˜&∑76U˜FWáEˆ&U˜FÜU˜6÷Rá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ÷f7F˜&ñW2rê¢¶ˆ'2¬WáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉ#ì†¢˜G2“Fñ7BÜfñ∆√◊"Ê6Üˆñ6RÖ≤r3Üvr¬r4dddddbr¬vÊˆÊRu“í¬7G&ˆ∂S◊"Ê6Üˆñ6RÖ≤r3É63C"r¬r3u“í¬˜WF∆ñÊS◊"Á&ÊFˆ“Çí¬„B¬FWáC◊"Ê6Üˆñ6RÖ5ETDîııDUÖE5≥£u“≤≤	¯À	¯À	¯À	¯À	¯À	¯À	¯À	¯Àr¬ru“í¬fˆÁC◊"Ê6Üˆñ6RÖ≤w6Á2r¬v÷ˆÊÚu“í¿¢'&˜u˜7Gñ∆S◊"Ê6Üˆñ6RÖ≤v&VvñÊÊW"r¬wG&ñÊv∆Ru“í¬'&˜u˜∆6V÷VÁC◊"Ê6Üˆñ6RÖ≤wFór¬v÷ñFF∆Ru“í¬6∆ˆ6µ˜Fñ÷S÷bw∑"Á&ÊFñÁBÉ¬#2ó”ß∑"Á&ÊFñÁBÉ¬Síì£&G“r¬÷ˆÊÛ◊"Á&ÊFˆ“Çí¬„R¬w&◊"Á&ÊFˆ“Çí¬„Rê¢Fˆˆ¬“"Ê6Üˆñ6RÖ≤w&V7Br¬vV∆∆ó6Rr¬wG&ñÊv∆Rr¬wFWáBr¬w7F◊r¬v'&˜rr¬v6∆ˆ6≤u“ê¢Ç¬í“"Ê6Üˆñ6RÖ∑"Á&ÊFñÁBÇ”S¬ìí¬&˜VÊBá"ÁVÊñf˜&“Ç”S¬ìí¬2ï“í¬"Á&ÊFñÁBÉ¬cê¢6÷V¬“≤v'&˜u7Gñ∆Rs¢˜G5≤v'&˜u˜7Gñ∆Ru“¬v'&˜u∆6V÷VÁBs¢˜G5≤v'&˜u˜∆6V÷VÁBu“¬v6∆ˆ6µFñ÷Rs¢˜G5≤v6∆ˆ6µ˜Fñ÷Ru“¬¢ß∂≥¢bf˜"≤¬bñ‚˜G2ÊóFV◊2Çíñb≤Ê˜Bñ‚Çv'&˜u˜7Gñ∆Rr¬v'&˜u˜∆6V÷VÁBr¬v6∆ˆ6µ˜Fñ÷Rró◊–¢¶ˆ'2ÊVÊBÖ≤w∆6Rr¬∑Fˆˆ¬¬bvñGµ˜“r¬Ç¬í¬6÷V≈’“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜∆6RáFˆˆ¬¬bvñGµ˜“r¬Ç¬í¬¢¶˜G2íê¢f˜"Fˆˆ¬ñ‚Çw&V7Br¬vV∆∆ó6Rr¬wG&ñÊv∆Rr¬wFWáBr¬w7F◊r¬v'&˜rr¬v6∆ˆ6≤rì†¢¶ˆ'2ÊVÊBÖ≤w∆6Rr¬∑Fˆˆ¬¬vBr¬2¬B¬∑’’“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜∆6RáFˆˆ¬¬vBr¬2¬Bíê¢¶ˆ'2ÊVÊBÖ≤w∆6Rr¬∑Fˆˆ¬¬wr¬2¬B¬≤vfñ∆¬s¢r3##32r¬wFWáBs¢wÇr¬v˜WF∆ñÊRs¢G'VW’’“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜∆6RáFˆˆ¬¬wr¬2¬B¬fñ∆√“r3##32r¬FWáC“wÇr¬˜WF∆ñÊS’G'VRíê¢¶ˆ'2ÊVÊBÖ≤w∆6Rr¬≤w7F"r¬wÇr¬¬¬∑’’“ê¢¶ˆ'2≥“µ≤vFV÷Úr¬ÊˆÊU“¬≤w7F◊FV÷Úr¬ÊˆÊU“¬≤v&∆Ê≤r¬ÊˆÊU“¬≤v÷G&óÑ∆ñW"r¬µµ≥¬%“¬≥2¬E’“¬v“r¬cC¬CÉ’“¬≤v÷G&óÑ∆ñW"r¬∑≤vFFs¢∑≤wGóRs¢vÜVF÷r¬w¢s¢µ≥¬’◊’◊“¬v“u’“¿¢≤vñ÷vT∆ñW"r¬≤vFF¶ñ÷vR˜Ês∂&6ScBƒr¬C¬3¬vír¬cC’“¬≤vñ÷vT∆ñW"r¬≤vFF¶ñ÷vR˜Ês∂&6ScBƒr¬¬2¬víu’“¬≤wFWáD∆ñW"r¬≤vÜï∆ÁFÜW&Rr¬wBr¬R¬e’’–¢WáV7B≥“¥ÊˆÊR¬7GVFñÚÁ7GVFñıˆFV÷ı˜66VÊRÇí¬7GVFñÚÁ7GVFñı˜7F◊ˆFV÷ı˜66VÊRÇí¬7GVFñÚÁ7GVFñıˆ&∆Ê≤Çí¬7GVFñÚÁ7GVFñıˆ÷G&óÖˆ∆ñW"Öµ≥¬%“¬≥2¬E’“¬v“r¬cC¬CÉí¿¢7GVFñÚÁ7GVFñıˆ÷G&óÖˆ∆ñW"á≤vFFs¢∑≤wGóRs¢vÜVF÷r¬w¢s¢µ≥¬’◊’◊“¬v“rí¬7GVFñÚÁ7GVFñıˆñ÷vUˆ∆ñW"ÇvFF¶ñ÷vR˜Ês∂&6ScBƒr¬C¬3¬vír¬cCí¬7GVFñÚÁ7GVFñıˆñ÷vUˆ∆ñW"ÇvFF¶ñ÷vR˜Ês∂&6ScBƒr¬¬2¬vírí¿¢7GVFñÚÁ7GVFñı˜FWáEˆ∆ñW"ÇvÜï∆ÁFÜW&Rr¬wBr¬R¬bï–¢f˜"¶ˆ"¬vÁB¬˜WBñ‚¶óÜ¶ˆ'2¬WáV7B¬6V∆bÊ6∆¬ávR¬¶ˆ'2íì†¢ñbvÁBó2ÊˆÊS†¢6V∆bÊ76W'DWV¬Ü˜WB¬≤vW'&˜"s¢~ò>X[~8ŒKàﬁj⁄>8~8íw“ê¢V«6S†¢6V∆bÊ76W'DWV¬Ü˜WE≤vˆ≤u“ñbvˆ≤rñ‚˜WBV«6R˜WB¬ß6ˆ‚Ê∆ˆG2á7GVFñÚÊß5ˆß6ˆ‚ávÁBíí¬¶ˆ%≥“ê¢6V∆bÊ76W'DWV¬Üß6ˆ‚ÊGV◊2Ü˜WE≤vˆ≤u“¬6W&F˜'3“Çr¬r¬s¢rí¬VÁ7W&Uˆ66ñì‘f«6Rí¬7GVFñÚÊß5ˆß6ˆ‚ávÁBí¬wFÜR∂Wí˜&FW"ó2FÜR6÷RFˆÚrê¢2Üó7F˜&ñW2ÊBv˜&∑76Rfñ∆W3¢FÜR6÷RFWáBg&ˆ“FÜR6÷RVFóG0¢Öˆ¶ˆ'2¬ÖˆWáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉCì†¢&6R“7GVFñı˜&ÊFˆ’˜66VÊRá"¬w&‘f«6Rê¢7FW2“∑7GVFñı˜&ÊFˆ’˜66VÊRá"¬w&‘f«6Ríf˜"Úñ‚&ÊvRá"Á&ÊFñÁBÉ¬Bíï–¢Öˆ¶ˆ'2ÊVÊBÖ≤wv˜&∑76Rr¬∂&6R¬ß7FW5’“ê¢Üó7F˜'í“7GVFñÚÂ7GVFñÙÜó7F˜'íÜ&6Rê¢f˜"7FWñ‚7FW3†¢Üó7F˜'íÊ6ˆ÷÷óBá7FWê¢ÖˆWáV7BÊVÊBá7GVFñÚÁ7GVFñı˜v˜&∑76U˜FWáBÜÜó7F˜'ííê¢f˜"¶ˆ"¬vÁB¬˜WBñ‚¶óÜÖˆ¶ˆ'2¬ÖˆWáV7B¬6V∆bÊ6∆¬ávR¬Öˆ¶ˆ'2íì†¢6V∆bÊ76W'EG'VRÇvˆ≤rñ‚˜WBÊB6V∆bÁ6÷RÜ˜WE≤vˆ≤u“¬vÁBí¬˜WBê†¢FVbFW7E˜6ñÂˆÊEˆ6˜5ˆ&U˜FÜU˜6÷U˜˜'G5ˆñÂ˜óFÜˆÂˆÊE˜FÜU˜vRá6V∆bì†¢ñ◊˜'B÷FÄ¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ◊6ñÊ6˜2rê¢á2“∑"ÁVÊñf˜&“Ç”Ç¬Çíf˜"Úñ‚&ÊvRÉCï“≤∑"ÁVÊñf˜&“É¬„Çíf˜"Úñ‚&ÊvRÉ3ï“≤∂í¢÷FÇÁíÚbf˜"íñ‚&ÊvRÇ”"¬2ï“≤≥¬R”í¬÷FÇÁíÚ"¬÷÷FÇÁíÚ"¬÷FÇÁí¬"¢÷FÇÁí¬Ç¬”Ç¬"„R¬”"„U–¢v˜B“vRÊWf«VFRÇwá2”‚á2Ê÷áÇ”‚∑7v$ñ÷vU7GVFñÚÁ6ñ‚áÇí¬7v$ñ÷vU7GVFñÚÊ6˜2áÇï“ír¬á2ê¢6V∆bÊ76W'DWV¬Öµ∑7GVFñÚÁ7GVFñı˜6ñ‚áÇí¬7GVFñÚÁ7GVFñıˆ6˜2áÇï“f˜"Çñ‚á5“¬v˜Bê¢f˜"Çñ‚ÉÇ„R¬”í¬¬Sbì†¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwÇ”‚≤G'í≤7v$ñ÷vU7GVFñÚÁ6ñ‚áÇí“6F6ÇÜRí≤&WGW&‚RÊ÷W76vR““r¬Çí¬~äy.[™n8ŒZJ~8ﬁ8û8Ó8Ó8írê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwÇ”‚≤G'í≤7v$ñ÷vU7GVFñÚÊ6˜2áÇí“6F6ÇÜRí≤&WGW&‚RÊ÷W76vR““r¬Çí¬~äy.[™n8ŒZJ~8ﬁ8û8Ó8Ó8írê¢vóFÇ6V∆bÊ76W'E&ó6W2á7GVFñÚÂ7GVFñÙW'&˜"ì†¢7GVFñÚÁ7GVFñı˜6ñ‚áÇê†¢FVbFW7EˆWfW'ïˆ∆ñ÷óEˆó5ˆWÜ7EˆÊE˜FÜU˜6÷UˆñÂ˜FÜU˜vRá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢&∆Ê≤“∆÷&F¢ßF6É¢≤w66ÜV÷s¢7GVFñÚÂ5ETDîıı44ÑT‘¬wvñGFÇs¢cB¬vÜVñváBs¢cB¬v&6∂w&˜VÊBs¢vÊˆÊRr¬v∆ñW'2s¢µ“¬¢ßF6á–¢∆ñW"“∆÷&Fì”¬¢ßF6É¢≤¢ß7GVFñÚÁ7GVFñıˆ&6Uˆ∆ñW"Çw&V7Br¬bw'∂ó“rí¬vfñ∆¬s¢vÊˆÊRr¬w7G&ˆ∂Rs¢vÊˆÊRr¬w7G&ˆ∂UvñGFÇs¢¬¢ßF6á–¢FWáB“7GVFñÚÁ7GVFñı˜FWáEˆ∆ñW"Çvr¬wBr¬¬ê¢ñ÷vR“∆÷&F‚¬ì”¬¢ßF6É¢≤¢ß7GVFñÚÁ7GVFñıˆñ÷vUˆ∆ñW"ÇvFF¶ñ÷vR˜Ês∂&6ScB¬r≤tr¢Ü‚“#"í¬¬¬bvó∂ó“rí¬wrs¢¬vÇs¢¬¢ßF6á–¢¶ˆ'2“µ–¢f˜"vñGFÇ¬ÜVñváBñ‚ÇÉcB¬cBí¬Éc2¬cBí¬ÉcB¬c2í¬ÉCìb¬#Bí¬ÉCìb¬#Rí¬ÉCìr¬cBí¬É#CÇ¬#CÇí¬É#Cí¬#CÇí¬ÉcB„R¬cBí¬ÉcB¬scBríì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤ávñGFÉ◊vñGFÇ¬ÜVñváC÷ÜVñváBï“ê¢f˜"6˜VÁBñ‚É¬¬ìí¬¬ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂∆ñW"Üííf˜"íñ‚&ÊvRÜ6˜VÁBï“ï“ê¢f˜"6ó¶Rñ‚Éìí¬¬ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂∆ñW"É¬ñC“wÇr¢6ó¶Rï“ï“ê¢f˜"6ó¶Rñ‚ÉCí¬S¬Sì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂∆ñW"É¬ñC“	˘àr¢6ó¶Rï“ï“ê¢f˜"fñV∆B¬∆˜r¬ÜñvÇñ‚ÇÇwÇr¬”Éì"¬Éì"í¬Çwír¬”Éì"¬Éì"í¬Çwrr¬¬Éì"í¬ÇvÇr¬¬Éì"í¬Çw&˜FFñˆ‚r¬”3c¬3cí¬Çv˜6óGír¬¬í¬Çw7G&ˆ∂UvñGFÇr¬¬cBíì†¢f˜"f«VRñ‚Ü∆˜r¬ÜñvÇ¬∆˜r“¬ÜñvÇ≤¬∆˜r“„¬ÜñvÇ≤„ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂∆ñW"É¬¢ß∂fñV∆C¢f«VW“ï“ï“ê¢f˜"6ó¶Rñ‚Éììí¬#¬#ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∑≤¢ßFWáB¬wFWáBs¢vr¢6ó¶W’“ï“ê¢f˜"6ó¶Rñ‚Éììí¬¬ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∑≤¢ßFWáB¬wFWáBs¢	˘àr¢6ó¶W’“ï“ê¢f˜"6ó¶Rñ‚ÉB¬S"¬2„í¬S"„¬2¬S2ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∑≤¢ßFWáB¬vfˆÁE6ó¶Rs¢6ó¶W’“ï“ê¢f˜"F6Çñ‚á≤v÷ˆÊÚs¢“¬≤v÷ˆÊÚs¢wÇw“¬≤ww&s¢“¬≤v&ˆ∆Bs¢ÊˆÊW“¬≤vfˆÁBs¢w6W&ñbw“¬≤vfˆÁBs¢v÷ˆÊÚw“¬≤v÷ˆÊÚs¢G'VR¬vfñ∆¬s¢w&VBw“ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∑≤¢ßFWáB¬¢ßF6á’“ï“ê¢f˜"‚ñ‚É#¬#ì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂ñ÷vRÜ‚ï“ï“ê¢f˜"¬"ñ‚ÇÉ¬í¬É¬í¬É¬í¬É#¬Éí¬É#¬Éíì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂ñ÷vRÜ¬í¬ñ÷vRÜ"¬ï“ï“ê¢f˜"fñV∆B¬∆˜r¬ÜñvÇñ‚ÇÇv6V∆¬r¬¬S"í¬Çv∆WfV«2r¬"¬#Sbíì†¢f˜"f«VRñ‚Ü∆˜r¬ÜñvÇ¬∆˜r“¬ÜñvÇ≤¬∆˜r≤„R¬s2r¬ÊˆÊRì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂ñ÷vRÉ¬¬¢ß∂fñV∆C¢f«VW“ï“ï“ê¢f˜"6◊∆ñÊrñ‚ÇwóÜV∆FVBr¬w6÷ˆ˜FÇr¬vÊˆÊRr¬Rì†¢¶ˆ'2ÊVÊBÖ≤wf∆ñFFRr¬&∆Ê≤Ü∆ñW'3’∂ñ÷vRÉ¬¬6◊∆ñÊs◊6◊∆ñÊrï“ï“ê¢f˜"f«VRñ‚É"¢¢S2“¬“É"¢¢S2“í¬"¢¢S2¬"„¢¢c¬"¢¢SB¬S3ì†¢¶ˆ'2ÊVÊBÖ≤v÷G&óÇr¬µ∑f«VU’’“ê¢¶ˆ'2≥“µ≤v÷G&óÇr¬≤w¢s¢µ≥’“¬w¶÷ñ‚s¢"¢¢S7’“¬≤v÷G&óÇr¬≤w¢s¢µ≥’“¬w¶÷Çs¢"¢¢S2“’“¬≤v÷G&óÇr¬µ¥ÊˆÊR¬ÊˆÊU’’“¬≤v÷G&óÇr¬µ≥¬%“¬≥5’’“¬≤v÷G&óÇr¬≤w¢s¢µ≥¬%’“¬wÇs¢≤vu◊’“¬≤v÷G&óÇr¬≤w¢s¢µ≥¬%’“¬wís¢≤vr¬v"u◊’’–¢f˜"&w2ñ‚ÇÖ≥“¢B¬¬¬í¬Ö≥“¢B¬¬¬S2í¬Ö≥“¢B¬¬¬¬í¬Ö≥“¢B¬¬¬¬#Srí¬Ö≥“¢B¬¬¬í¬Ö≥“¢B¬¬¬í¬Ö≥“¢2¬¬¬í¬Ö≥“¢B¬„R¬¬í¬Ö≥“¢B¬¬¬S"¬"í¬Ö≥“¢B¬¬¬¬#Sbíì†¢¶ˆ'2ÊVÊBÖ≤v÷˜6ñ2r¬∆ó7BÜ&w2ï“ê¢f˜"ñ‚ÇÉ¬¬#Ç¬wFórí¬É¬¬#Ç¬wFórí¬ÉÉì"¬¬#Ç¬v÷ñFF∆Rrí¬ÉÉì2¬¬#Ç¬wFórí¬É¬¬¬wFórí¬É¬¬S"¬wFórí¬É¬¬S2¬wFórí¬É¬¬#Ç¬vVÊBrí¬É2¬B¬#Ç¬v÷ñFF∆Rríì†¢¶ˆ'2ÊVÊBÖ≤v'&˜rr¬∆ó7BÜï“ê¢f˜"66∆Rñ‚É„#R¬Ç¬„#B¬Ç„¬¬¬”ì†¢¶ˆ'2ÊVÊBÖ≤v˜WGWE6ó¶Rr¬∂&∆Ê≤ávñGFÉ”cC¬ÜVñváC”CÉí¬66∆U’“ê¢f˜"vñGFÇ¬ÜVñváB¬66∆Rñ‚ÇÉ¬¬Çí¬É#B¬#B¬Çí¬É#R¬#R¬Çí¬ÉCìb¬Cìb¬"í¬ÉCìb¬#CÇ¬"í¬É#CÇ¬#CÇ¬Bí¬É#Cí¬#CÇ¬Bíì†¢¶ˆ'2ÊVÊBÖ≤v˜WGWE6ó¶Rr¬∑≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢ÜVñváG“¬66∆U’“ê¢WáV7B“µ–¢f˜"∂ñÊB¬&rñ‚¶ˆ'3†¢G'ì†¢WáV7BÊVÊBá≤vˆ≤s¢≤wf∆ñFFRs¢7GVFñÚÁ7GVFñı˜f∆ñFFR¬v÷G&óÇs¢7GVFñÚÁ7GVFñıˆ÷G&óÇ¬v÷˜6ñ2s¢∆÷&F¢∆ó7Bá7GVFñÚÁ7GVFñıˆ÷˜6ñ5˜&v&Ü'óFW2Ü≥“í¬¶≥•“íí¬v'&˜rs¢∆÷&F¢7GVFñÚÁ7GVFñıˆ'&˜uˆvVˆ÷WG'íÇ¶í¿¢v˜WGWE6ó¶Rs¢∆÷&F¢7GVFñÚÁ7GVFñıˆ˜WGWE˜6ó¶RÇ¶ó’∂∂ñÊE“Ü&ró“ê¢WÜ6WB7GVFñÚÂ7GVFñÙW'&˜"2W'&˜#†¢WáV7BÊVÊBá≤vW'&˜"s¢7G"ÜW'&˜"ó“ê¢FVbvó&Ráf«VRì†¢ñbó6ñÁ7FÊ6Ráf«VR¬7G"íÊBf«VRÁ7F'G7vóFÇÇvFF¶ñ÷vR˜Ês∂&6ScBƒríÊB∆V‚áf«VRí‚†¢&WGW&‚≤uı˜&WVBs¢≤vFF¶ñ÷vR˜Ês∂&6ScB¬r¬tr¬∆V‚áf«VRí“#%◊–¢ñbó6ñÁ7FÊ6Ráf«VR¬∆ó7Bì†¢&WGW&‚∑vó&Rábíf˜"bñ‚f«VU–¢ñbó6ñÁ7FÊ6Ráf«VR¬Fñ7Bì†¢&WGW&‚∂≥¢vó&Rábíf˜"≤¬bñ‚f«VRÊóFV◊2Çó–¢&WGW&‚f«VP¢v˜B“6V∆bÊ6∆¬ávR¬∑vó&RÜ¶ˆ"íf˜"¶ˆ"ñ‚¶ˆ'5“ê¢f˜"¶ˆ"¬vÁB¬˜WBñ‚¶óÜ¶ˆ'2¬WáV7B¬v˜Bì†¢6V∆bÊ76W'DWV¬ÇvW'&˜"rñ‚vÁB¬vW'&˜"rñ‚˜WB¬Ü¶ˆ%≥“¬7G"Ü¶ˆ%≥“ï≥£#“¬vÁBñbvW'&˜"rñ‚vÁBV«6Rrr¬˜WBíê¢ñbvW'&˜"rñ‚vÁC†¢6V∆bÊ76W'DWV¬Ü˜WE≤vW'&˜"u“¬vÁE≤vW'&˜"u“¬Ü¶ˆ%≥“¬7G"Ü¶ˆ%≥“ï≥£#“íê¢V«6S†¢6V∆bÊ76W'DWV¬á7GVFñıˆ6Êˆ‚Ü˜WE≤vˆ≤u“í¬7GVFñıˆ6Êˆ‚ávÁE≤vˆ≤u“í¬Ü¶ˆ%≥“¬7G"Ü¶ˆ%≥“ï≥£#“íê¢6V∆bÊ76W'Dw&VFW"á7V“ÇvW'&˜"rñ‚Rf˜"Rñ‚WáV7Bí¬Cê¢6V∆bÊ76W'Dw&VFW"á7V“Çvˆ≤rñ‚Rf˜"Rñ‚WáV7Bí¬Cê¢2FÜR6ó¶W2ˆbFÜRÜÊB÷ˆfb¬FÜRÜó7F˜'íÊBFÜRv˜&∑76Rfñ∆R¬'Vñ«Bñ‚FÜRvP¢ÜVgí“vRÊWf«VFRÇ"""Çí”‚≤6ˆÁ7B2“7v$ñ÷vU7GVFñÚ¬∆ñ÷óB“3"¢#B¢#B¬˜WB“∑“¬6ñr“≥3r¬É¬sÇ¬s¬2¬¬#b¬“¬G&ñVB“b”‚≤G'í≤&WGW&‚∂ˆ≥¢bÇó““6F6ÇÜRí≤&WGW&‚∂W'&˜#¢RÊ÷W76vW““”∞¢6ˆÁ7BÊr“‚”‚≤6ˆÁ7B“ÊWrVñÁCÑ'&íÜ‚ì≤Á6WBá6ñrì≤&WGW&‚”∞¢˜WBÁñ∆ˆB“∂∆ñ÷óB¬∆ñ÷óB≤¬Ç¬u“Ê÷Ü‚”‚≤6ˆÁ7B"“G&ñVBÇÇí”‚2ÁÊuñ∆ˆBÜ‚””“rÚÊrÉÇíÁ7V&'&íÉ¬rí¢ÊrÜ‚ííì≤&WGW&‚"Êˆ≤Ú"Êˆ≤Ê'óFW2¢"ÊW'&˜"“ì∞¢6ˆÁ7B&∆Ê≤“∑66ÜV÷¢2Â44ÑT‘¬vñGFÉ¢cB¬ÜVñváC¢cB¬&6∂w&˜VÊC¢vÊˆÊRr¬∆ñW'3¢µ◊”∞¢6ˆÁ7BÜó7F˜'í“‚”‚≤6ˆÁ7BÇ“ÊWr2‰Üó7F˜'íÜ&∆Ê≤ì≤ÇÊóFV◊2“'&íÜ‚íÊfñ∆¬Ü&∆Ê≤ì≤&WGW&‚Ç”∞¢˜WBÁ7FFW2“≥¬C¬C“Ê÷Ü‚”‚≤6ˆÁ7B"“G&ñVBÇÇí”‚2Áv˜&∑76UFWáBÜÜó7F˜'íÜ‚ííì≤&WGW&‚"Êˆ≤Ú•4Ù‚Á'6Rá"Êˆ≤íÊóFV◊2Ê∆VÊwFÇ¢"ÊW'&˜"“ì∞¢6ˆÁ7B&V6˜&B“‚”‚•4Ù‚Á7G&ñÊvñgíá∑66ÜV÷¢2Âtı$µ54Uı44ÑT‘¬óFV◊3¢'&íÜ‚íÊfñ∆¬Ü&∆Ê≤í¬ñÊFWÉ¢“ì∞¢˜WBÁ&VB“≥¬¬C¬C“Ê÷Ü‚”‚≤6ˆÁ7B"“G&ñVBÇÇí”‚2Áv˜&∑76TÜó7F˜'íá&V6˜&BÜ‚ííì≤&WGW&‚"Êˆ≤Ú"Êˆ≤ÊóFV◊2Ê∆VÊwFÇ¢"ÊW'&˜"“ì∞¢6ˆÁ7B&6R“2Áv˜&∑76UFWáBÜÜó7F˜'íÉíí¬B“‚”‚&6R≤rrÁ&WVBÜ‚“ÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRÜ&6RíÊ∆VÊwFÇì∞¢˜WBÊ'óFW2“∂∆ñ÷óB¬∆ñ÷óB≤“Ê÷Ü‚”‚≤6ˆÁ7B"“G&ñVBÇÇí”‚2Áv˜&∑76TÜó7F˜'íáBÜ‚ííì≤&WGW&‚"Êˆ≤Úvˆ≤r¢"ÊW'&˜"“ì∞¢6ˆÁ7B&ñr“•4Ù‚Á'6RÜ&6Rì≤&ñrÊóFV◊5≥“Á6˜W&6R“	¯ÀrÁ&WVBÉÉ3ÉÉcÇì≤6ˆÁ7B◊V«Fñ'óFR“•4Ù‚Á7G&ñÊvñgíÜ&ñrì∞¢˜WBÁWFcÇ“∂◊V«Fñ'óFRÊ∆VÊwFÇ¬∆ñ÷óB¬ÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRÜ◊V«Fñ'óFRíÊ∆VÊwFÇ‚∆ñ÷óB¬G&ñVBÇÇí”‚2Áv˜&∑76TÜó7F˜'íÜ◊V«Fñ'óFRííÊW'&˜%”∞¢6ˆÁ7B66VÊR“≤‚‚Ê&∆Ê≤¬∆ñW'3¢µ2Êñ÷vT∆ñW"ÇvFF¶ñ÷vR˜Ês∂&6ScB¬r≤trÁ&WVBÉÉ“#"í¬¬¬vñ÷rr¬cBï◊”≤66VÊRÊ∆ñW'5≥“Ár“≤66VÊRÊ∆ñW'5≥“ÊÇ“∞¢6ˆÁ7BÉR“ÊWr2‰Üó7F˜'íá66VÊRì≤ÉRÊóFV◊2“'&íÉRíÊfñ∆¬á66VÊRì≤ÉRÊñÊFWÇ“#∞¢˜WBÁ&WVFVB“∑G&ñVBÇÇí”‚2Áv˜&∑76UFWáBÜÉRííÊW'&˜"¬ÉRÊóFV◊2Ê∆VÊwFÇ¬G&ñVBÇÇí”‚2Áv˜&∑76UFWáBÜÊWr2‰Üó7F˜'íÜÉRÊ7W'&VÁBíííÊˆ≤”“VÊFVfñÊVE”∞¢˜WBÊ÷WG&ñ72“µ2ÁW6T6Áf4÷WG&ñ72áG'VRí¬2ÁW6T6Áf4÷WG&ñ72Üf«6Rï”∞¢6ˆÁ7BV◊Gî∆VÊwFÇ“ÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRÖ2Áv˜&∑76UFWáBÜÊWr2‰Üó7F˜'íá≤‚‚Ê&∆Ê≤¬6˜W&6S¢rw“íííÊ∆VÊwFÉ∞¢˜WBÁw&óFW"“∂∆ñ÷óB“V◊Gî∆VÊwFÇ¬∆ñ÷óB“V◊Gî∆VÊwFÇ≤“Ê÷Ü‚”‚≤6ˆÁ7B"“G&ñVBÇÇí”‚2Áv˜&∑76UFWáBÜÊWr2‰Üó7F˜'íá≤‚‚Ê&∆Ê≤¬6˜W&6S¢wÇrÁ&WVBÜ‚ó“ííì≤&WGW&‚"Êˆ≤ÚÊWrFWáDVÊ6ˆFW"ÇíÊVÊ6ˆFRá"Êˆ≤íÊ∆VÊwFÇ¢"ÊW'&˜"“ì∞¢&WGW&‚˜WB“"""ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤w7FFW2u“¬≥¬C¬~KŸŒjZﬁ[^j€N8Ó[⁄.[»˛8ŒKàﬁj⁄>8~8íu“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤w&VBu“¬≤~KŸŒjZﬁ[^j€N8Ó[⁄.[»˛8ŒKàﬁj⁄>8~8ír¬¬C¬~KŸŒjZﬁ[^j€N8Ó[⁄.[»˛8ŒKàﬁj⁄>8~8íu“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤v'óFW2u“¬≤vˆ≤r¬~KŸŒjZﬁ[^j€N8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8N8.[^j€N8).i[Nyn8~8nXhﬁK˘ﬁZŸé8~8ﬁ8Ó8íu“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤wWFcÇu“¬µG'VR¬G'VR¬~KŸŒjZﬁ[^j€N8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8N8.[^j€N8).i[Nyn8~8nXhﬁK˘ﬁZŸé8~8ﬁ8Ó8íu“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤w&WVFVBu“¬≤~KŸŒjZﬁ[^j€N8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8N8.[^j€N8).i[Nyn8~8nXhﬁK˘ﬁZŸé8~8ﬁ8Ó8ír¬R¬G'VU“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤v÷WG&ñ72u“¬µG'VR¬f«6U“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤ww&óFW"u“¬≥3"¢#B¢#B¬~KŸŒjZﬁ[^j€N8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8N8.[^j€N8).i[Nyn8~8nXhﬁK˘ﬁZŸé8~8ﬁ8Ó8íu“ê¢6V∆bÊ76W'DWV¬ÜÜVgï≤wñ∆ˆBu“¬≥3"¢#B¢#B¬s3$÷î.K∫^Kàæ8Â‰~8Œ[¯^äh8~8ír¬Ç¬s3$÷î.K∫^Kàæ8Â‰~8Œ[¯^äh8~8íu“ê†¢FVbFW7E˜&ÊFˆ’ˆÜó7F˜&ñW5˜7FW˜FÜU˜6÷UˆñÂ˜óFÜˆÂˆÊE˜FÜU˜vRá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ÷Üó7F˜'írê¢¶ˆ'2¬WáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉ#ì†¢66VÊW2“∑7GVFñı˜&ÊFˆ’˜66VÊRá"¬w&‘f«6Ríf˜"Úñ‚&ÊvRÉBï–¢˜2“µ≤v6ˆ÷÷óBr¬"Ê6Üˆñ6Rá66VÊW2ï“ñb"Á&ÊFˆ“Çí¬„CRV«6R∑"Ê6Üˆñ6RÖ≤wVÊFÚr¬w&VFÚr¬wVÊFÚr¬w&VFÚr¬v6ˆ÷÷óBu“í¬ÊˆÊU“f˜"Úñ‚&ÊvRá"Á&ÊFñÁBÉ¬cíï–¢˜2“µ∂˜¬66VÊRñb˜”“v6ˆ÷÷óBrÊB66VÊRó2Ê˜BÊˆÊRV«6R"Ê6Üˆñ6Rá66VÊW2ï“ñb˜”“v6ˆ÷÷óBrV«6R∂˜¬ÊˆÊU“f˜"˜¬66VÊRñ‚˜5–¢¶ˆ'2ÊVÊBÖ≤vÜó7F˜'ï'V‚r¬∑66VÊW5≥“¬¶˜5’“ê¢Üó7F˜'í¬6VV‚“7GVFñÚÂ7GVFñÙÜó7F˜'íá66VÊW5≥“í¬µ–¢f˜"˜¬66VÊRñ‚˜3†¢ñb˜”“v6ˆ÷÷óBs†¢Üó7F˜'íÊ6ˆ÷÷óBá66VÊRê¢V∆ñb˜”“wVÊFÚs†¢Üó7F˜'íÁVÊFÚÇê¢V«6S†¢Üó7F˜'íÁ&VFÚÇê¢6VV‚ÊVÊBÖ∂Üó7F˜'íÊñÊFWÇ¬∆V‚ÜÜó7F˜'íÊóFV◊2í¬7GVFñÚÊß5ˆß6ˆ‚ÜÜó7F˜'íÊ7W'&VÁBï“ê¢WáV7BÊVÊBá6VV‚ê¢27BFÜRf˜'Gí◊7FFR∆ñ÷ó@¢66VÊW2“∂Fñ7Bá7GVFñÚÁ7GVFñıˆ&∆Ê≤Çí¬vñGFÉ”cB≤ííf˜"íñ‚&ÊvRÉsï–¢¶ˆ'2ÊVÊBÖ≤vÜó7F˜'ï'V‚r¬∑66VÊW5≥“¬•µ≤v6ˆ÷÷óBr¬5“f˜"2ñ‚66VÊW5≥•’“¬≤wVÊFÚr¬ÊˆÊU“¬≤v6ˆ÷÷óBr¬66VÊW5≥U’“¬≤w&VFÚr¬ÊˆÊU’’“ê¢Üó7F˜'í¬6VV‚“7GVFñÚÂ7GVFñÙÜó7F˜'íá66VÊW5≥“í¬µ–¢f˜"˜¬66VÊRñ‚≤•≤Çv6ˆ÷÷óBr¬2íf˜"2ñ‚66VÊW5≥•’“¬ÇwVÊFÚr¬ÊˆÊRí¬Çv6ˆ÷÷óBr¬66VÊW5≥U“í¬Çw&VFÚr¬ÊˆÊRï”†¢Üó7F˜'íÊ6ˆ÷÷óBá66VÊRíñb˜”“v6ˆ÷÷óBrV«6RÜó7F˜'íÁVÊFÚÇíñb˜”“wVÊFÚrV«6RÜó7F˜'íÁ&VFÚÇê¢6VV‚ÊVÊBÖ∂Üó7F˜'íÊñÊFWÇ¬∆V‚ÜÜó7F˜'íÊóFV◊2í¬7GVFñÚÊß5ˆß6ˆ‚ÜÜó7F˜'íÊ7W'&VÁBï“ê¢WáV7BÊVÊBá6VV‚ê¢f˜"¶ˆ"¬vÁB¬˜WBñ‚¶óÜ¶ˆ'2¬WáV7B¬6V∆bÊ6∆¬ávR¬¶ˆ'2íì†¢6V∆bÊ76W'DWV¬Ü˜WBÊvWBÇvˆ≤rí¬vÁBê¢6V∆bÊ76W'DWV¬Ö∂VÁG'ï≥£%“f˜"VÁG'íñ‚WáV7E≤”’≤”C•’“¬µ≥3í¬C“¬≥3Ç¬C“¬≥3í¬C“¬≥3í¬C’“ê†¢FVbFW7Eˆ÷˜6ñ5ˆÊE˜Êu˜ñ∆ˆEˆw&VUˆˆÂ˜&ÊFˆ’ˆñÁWBá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢"“&ÊFˆ“Â&ÊFˆ“Çw7GVFñÚ÷÷˜6ñ2rê¢¶ˆ'2¬WáV7B“µ“¬µ–¢f˜"Úñ‚&ÊvRÉSì†¢vñGFÇ¬ÜVñváB“"Á&ÊFñÁBÉ¬"í¬"Á&ÊFñÁBÉ¬"ê¢FF“∑"Á&ÊG&ÊvRÉ#Sbíñb"Á&ÊFˆ“Çí¬„rV«6R"Ê6Üˆñ6RÖ≥¬#SU“íf˜"Úñ‚&ÊvRávñGFÇ¢ÜVñváB¢Bï–¢f˜"≤ñ‚&ÊvRÉ2¬∆V‚ÜFFí¬Bì†¢ñb"Á&ÊFˆ“Çí¬„C†¢FF∂µ““"Ê6Üˆñ6RÖ≥¬#SR¬#Ö“ê¢6V∆¬¬∆WfV«2“"Ê6Üˆñ6RÖ≥¬"¬2¬B¬r¬S%“í¬"Ê6Üˆñ6RÖ≥#Sb¬"¬2¬b¬#SU“ê¢¶ˆ'2ÊVÊBÖ≤v÷˜6ñ2r¬∂FF¬vñGFÇ¬ÜVñváB¬6V∆¬¬∆WfV«5’“ê¢WáV7BÊVÊBÜ∆ó7Bá7GVFñÚÁ7GVFñıˆ÷˜6ñ5˜&v&Ü'óFW2ÜFFí¬vñGFÇ¬ÜVñváB¬6V∆¬¬∆WfV«2ííê¢f˜"Úñ‚&ÊvRÉ#ì†¢ñ∆ˆB“'óFW2Ö≥3r¬É¬sÇ¬s¬2¬¬#b¬“í≤'óFW2á"Á&ÊG&ÊvRÉ#Sbíf˜"Úñ‚&ÊvRá"Ê6Üˆñ6RÖ≥¬¬S¬#“ííê¢¶ˆ'2ÊVÊBÖ≤wÊuñ∆ˆBr¬∆ó7Báñ∆ˆBï“ê¢WáV7BÊVÊBá7GVFñÚÁ7GVFñı˜Êu˜ñ∆ˆBáñ∆ˆBíê¢f˜"¶ˆ"¬vÁB¬˜WBñ‚¶óÜ¶ˆ'2¬WáV7B¬6V∆bÊ6∆¬ávR¬¶ˆ'2íì†¢6V∆bÊ76W'DWV¬Ü˜WBÊvWBÇvˆ≤rí¬vÁB¬¶ˆ%≥“ê¢6V∆bÊ76W'DWV¬á6V∆bÊ6∆¬ávR¬µ≤wÊuñ∆ˆBr¬≥¬"¬5’’“ï≥“¬≤vW'&˜"s¢s3$÷î.K∫^Kàæ8Â‰~8Œ[¯^äh8~8íw“ê†¢2“““FÜRVFóF˜"“““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““““–¢FVbFW7E˜FÜU˜vU˜7F'G5˜vóFÖ˜FÜUˆWÜ◊∆UˆÊEˆWá˜'G5˜FÜU˜óFÜˆÂ˜7frá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ76W'DWV¬Çá6V∆bÊFFávR¬v∆ñW'2rí¬6V∆bÊFFávR¬wFˆˆ¬rí¬6V∆bÊFFávR¬v÷WG&ñ72rí¬6V∆bÁ7FGW2ávRíí¬ÇsÇr¬w6V∆V7Br¬v6Áf2r¬u&VGí‚ríê¢6V∆bÊ76W'DWV¬ÇávRÊñÁWE˜f«VRÇu∂FF÷ó3“&6V∆¬%“rí¬vRÊñÊÊW%˜FWáBÇu∂FF÷ó3“&6V∆∆˜WB%“rí¬vRÊñÁWE˜f«VRÇu∂FF÷ó3“&∆WfV«2%“rí¬vRÊñÊÊW%˜FWáBÇu∂FF÷ó3“&∆WfV«6˜WB%“ríí¬Çsr¬sÇr¬s#Sbr¬s#Sbrí¬wvóFÇÊ˜FÜñÊr6V∆V7FVBFÜR6∆ñFW'2&W7BBFÜVó"FVfV«G2rê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRí¬ß6ˆ‚Ê∆ˆG2á7GVFñÚÊß5ˆß6ˆ‚á7GVFñÚÁ7GVFñıˆFV÷ı˜66VÊRÇíííê¢6V∆bÊ76W'DWV¬ávRÊñÊÊW%˜FWáBÇu∂FF÷ó3“'6ó¶R%“rí¬s#É9rs#Çrê¢f˜"66∆Rñ‚É¬"¬Bì†¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“'66∆R%“r¬7G"á66∆Ríê¢F˜vÊ∆ˆB¬FF“6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“'7fr%“rê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆBÁ7VvvW7FVEˆfñ∆VÊ÷R¬vó&ˆÊ÷FR÷ñ÷vRÁ7frrê¢6V∆bÊ76W'DWV¬ÜFFÊFV6ˆFRÇwWFb”Çrí¬7GVFñÚÁ7GVFñı˜7frá7GVFñÚÁ7GVFñıˆFV÷ı˜66VÊRÇí¬ÊˆÊR¬66∆Ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬u6fVBFÜR5drrê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“'66∆R%“r¬sÇrê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'7fr%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.X{ÆX©æ8˛YNãÎ£Éì'é8;æYéäàÉd’K∫^Kàæ8æ8~8n8˛88^8B"rê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬vW'&˜"rí¬sr¬s#ÉÇÇó2vñFW"FÜ‚Éì"óÜV«2rê†¢FVbFW7EˆV6Ö˜Fˆˆ≈˜∆6W5ˆóG5ˆ∆ñW%˜vÜW&U˜FÜUˆ6Áf5˜v5˜&W76VBá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢vRÊfñ∆¬Çu∂FF÷ó3“&fñ∆¬%“r¬r3##32rê¢vRÊfñ∆¬Çu∂FF÷ó3“'7G&ˆ∂R%“r¬r3CCSScbrê¢vRÊfñ∆¬Çu∂FF÷ó3“'FWáB%“r¬tÜíFÜW&Rrê¢vRÊfñ∆¬Çu∂FF÷ó3“&6∆ˆ6≤%“r¬s3£CRrê¢66W2“≤Çw&V7Br¬¬Éí¬ÇvV∆∆ó6Rr¬3¬Éí¬ÇwG&ñÊv∆Rr¬S¬Éí¬ÇwFWáBr¬¬3í¬Çv'&˜rr¬C¬3í¬Çv6∆ˆ6≤r¬É¬3ï–¢f˜"Fˆˆ¬¬Ç¬íñ‚66W3†¢6V∆bÁFˆˆ¬ávR¬Fˆˆ¬ê¢6V∆bÁ&W72ávR¬Ç¬íê¢66VÊR“6V∆bÁ66VÊRávRê¢6V∆bÊ76W'DWV¬Ö∂≈≤v∂ñÊBu“f˜"¬ñ‚66VÊU≤v∆ñW'2u’“¬≤w&V7Br¬vV∆∆ó6Rr¬wG&ñÊv∆Rr¬wFWáBr¬v'&˜rr¬v6∆ˆ6≤u“ê¢f˜"∆ñW"¬áFˆˆ¬¬Ç¬ííñ‚¶óá66VÊU≤v∆ñW'2u“¬66W2ì†¢6V∆bÊ76W'D∆÷˜7DWV¬Ü∆ñW%≤wÇu“¬Ç¬FV«F”„Rê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü∆ñW%≤wíu“¬í¬FV«F”„Rê¢WáV7B“7GVFñÚÁ7GVFñı˜∆6RáFˆˆ¬¬∆ñW%≤vñBu“¬∆ñW%≤wÇu“¬∆ñW%≤wíu“¬fñ∆√“r3##32r¬7G&ˆ∂S“r3CCSScbr¬FWáC“tÜíFÜW&Rr¬6∆ˆ6µ˜Fñ÷S“s3£CRrê¢6V∆bÊ76W'DWV¬Ü∆ñW"¬ß6ˆ‚Ê∆ˆG2á7GVFñÚÊß5ˆß6ˆ‚ÜWáV7Bíí¬Fˆˆ¬ê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬sbrê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬w6V∆V7FVBrí¬66VÊU≤v∆ñW'2u’≤”’≤vñBu“ê¢6V∆bÊ76W'DWV¬Çá66VÊU≤v∆ñW'2u’≤”’≤vÜ˜W"u“¬66VÊU≤v∆ñW'2u’≤”’≤v÷ñÁWFRu“í¬É2¬CRíê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢vRÊ6ÜV6≤Çu∂FF÷ó3“&˜WF∆ñÊR%“rê¢6V∆bÁ&W72ávR¬c¬Sê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”’≤vfñ∆¬u“¬vÊˆÊRrê†¢FVbFW7Eˆ˜7F◊ˆó5˜&W76VEˆvñÂˆÊEˆvñÂˆÊEˆˆ∆ñW%ˆ6Âˆ&V6ˆ÷U˜FÜU˜7F◊á6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢vRÊ6∆ñ6≤Çu∂FF◊7F◊“/	¯À%“rê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬wFˆˆ¬rí¬w7F◊rê¢6V∆bÊ76W'Dñ‚Ç	¯Àr¬vRÊñÊÊW%˜FWáBÇu∂FF÷ó3“'7F◊Ê˜FR%“ríê¢6V∆bÁ&W72ávR¬#¬#ê¢6V∆bÁ&W72ávR¬C¬#ê¢66VÊR“6V∆bÁ66VÊRávRê¢6V∆bÊ76W'DWV¬Ö∂≈≤wFWáBu“f˜"¬ñ‚66VÊU≤v∆ñW'2u’“¬≤	¯Àr¬	¯Àu“ê¢6V∆bÊ76W'EG'VRÜ∆¬Ü≈≤v÷ˆÊÚu“f˜"¬ñ‚66VÊU≤v∆ñW'2u“íê¢vRÊ6∆ñ6≤Çu∂FF◊7F◊“/	˘K%“rê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷ó3“&fñ∆¬%“rí¬r3r¬wFÜR∆V&ÊW"÷&≤ó2&∆6≤rê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÁ&W72ávR¬c¬Cê¢&V7B“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”–¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&7W7Fˆ“%“rê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬wFˆˆ¬rí¬w7F◊rê¢6V∆bÁ&W72ávR¬ì¬Sê¢6˜í“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”–¢6V∆bÊ76W'DWV¬ÇÜ6˜ï≤v∂ñÊBu“¬6˜ï≤wru“¬6˜ï≤vÇu“¬6˜ï≤vÊ÷Ru“í¬Çw&V7Br¬&V7E≤wru“¬&V7E≤vÇu“¬&V7E≤vÊ÷Ru“íê¢6V∆bÊ76W'DÊ˜DWV¬Ü6˜ï≤vñBu“¬&V7E≤vñBu“ê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü6˜ï≤wÇu“≤6˜ï≤wru“Ú"¬ì¬FV«F”„Rê†¢FVbFW7E˜6V∆V7Eˆ÷˜fU˜&W6ó¶UˆÊE˜VÊFÚá6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÁ&W72ávR¬#¬#ê¢&V7B“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÁFˆˆ¬ávR¬w6V∆V7Brê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ÷˜W6RÊ6∆ñ6≤Çß6V∆bÊBávR¬3¬#cííê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬w6V∆V7FVBrí¬&V7E≤vñBu“ê¢7Ç¬7í“6V∆bÊBávR¬3¬#cê¢WÇ¬Wí“6V∆bÊBávR¬C#¬3Cê¢vRÊ÷˜W6RÊ÷˜fRá7Ç¬7íê¢vRÊ÷˜W6RÊF˜v‚Çê¢vRÊ÷˜W6RÊ÷˜fRÇá7Ç≤WÇíÚ"¬á7í≤WííÚ"ê¢vRÊ÷˜W6RÊ÷˜fRÜWÇ¬Wíê¢vRÊ÷˜W6RÁWÇê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊñÊFWÇ””“2rê¢÷˜fVB“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊ76W'D∆÷˜7DWV¬Ü÷˜fVE≤wÇu““&V7E≤wÇu“¬#¬FV«F”"ê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü÷˜fVE≤wíu““&V7E≤wíu“¬É¬FV«F”"ê¢6V∆bÊ76W'DWV¬ÇÜ÷˜fVE≤wru“¬÷˜fVE≤vÇu“í¬á&V7E≤wru“¬&V7E≤vÇu“íê¢2FÜR&«VR6˜&ÊW"BFÜR&˜GFˆ“&ñváB&W6ó¶W0¢áÇ¬áí“6V∆bÊBávR¬÷˜fVE≤wÇu“≤÷˜fVE≤wru“¬÷˜fVE≤wíu“≤÷˜fVE≤vÇu“ê¢vRÊ÷˜W6RÊ÷˜fRÜáÇ¬áíê¢vRÊ÷˜W6RÊF˜v‚Çê¢vRÊ÷˜W6RÊ÷˜fRÜáÇ≤C¬áí≤#Bê¢vRÊ÷˜W6RÊ÷˜fRÜáÇ≤É¬áí≤CÇê¢vRÊ÷˜W6RÁWÇê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊñÊFWÇ””“Brê¢&ñvvW"“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢66∆R“6V∆bÊBávR¬¬ï≥““6V∆bÊBávR¬¬ï≥–¢6V∆bÊ76W'D∆÷˜7DWV¬Ü&ñvvW%≤wru““÷˜fVE≤wru“¬ÉÚ66∆R¬FV«F”"ê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü&ñvvW%≤vÇu““÷˜fVE≤vÇu“¬CÇÚ66∆R¬FV«F”"ê¢6V∆bÊ76W'DWV¬ÇÜ&ñvvW%≤wÇu“¬&ñvvW%≤wíu“í¬Ü÷˜fVE≤wÇu“¬÷˜fVE≤wíu“í¬v‚VÁ&˜FFVB∆ñW"w&˜w2g&ˆ“óG2F˜∆VgB6˜&ÊW"rê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'VÊFÚ%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wru“¬÷˜fVE≤wru“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'&VFÚ%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wru“¬&ñvvW%≤wru“ê¢2&W76ñÊrV◊Gí6Áf2FW6V∆V7G0¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ÷˜W6RÊ6∆ñ6≤Çß6V∆bÊBávR¬#¬Cííê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬w6V∆V7FVBrí¬rrê†¢FVbFW7E˜&W6ó¶ñÊuˆ˜&˜FFVEˆ∆ñW%ˆ∂VW5ˆóG5˜F˜ˆ∆VgEˆ6˜&ÊW%ˆÊEˆ˜FWáEˆ∆ñW%˜66∆W5ˆóG5ˆfˆÁBá6V∆bì†¢ñ◊˜'B÷FÄ¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÁ&W72ávR¬3¬#ê¢6V∆bÁFˆˆ¬ávR¬w6V∆V7Brê¢f˜"Êv∆Rñ‚ÉCR¬ì¬”3ì†¢6V∆bÁñÁBávR¬∆÷&F¢vRÊfñ∆¬Çu∂FF÷ó3“'&˜FFñˆ‚%“r¬7G"ÜÊv∆Ríí˜"vRÊFó7F6ÖˆWfVÁBÇu∂FF÷ó3“'&˜FFñˆ‚%“r¬v6ÜÊvRríê¢∆ñW"“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6˜&ÊW"“∆÷&F√¢Ü≈≤wÇu“≤≈≤wru“Ú"≤÷FÇÊ6˜2Ü÷FÇÁ&FñÁ2Ü≈≤w&˜FFñˆ‚u“íí¢Ç÷≈≤wru“Ú"í“÷FÇÁ6ñ‚Ü÷FÇÁ&FñÁ2Ü≈≤w&˜FFñˆ‚u“íí¢Ç÷≈≤vÇu“Ú"í¿¢≈≤wíu“≤≈≤vÇu“Ú"≤÷FÇÁ6ñ‚Ü÷FÇÁ&FñÁ2Ü≈≤w&˜FFñˆ‚u“íí¢Ç÷≈≤wru“Ú"í≤÷FÇÊ6˜2Ü÷FÇÁ&FñÁ2Ü≈≤w&˜FFñˆ‚u“íí¢Ç÷≈≤vÇu“Ú"íê¢ÜÊF∆R“Ü∆ñW%≤wru“¬∆ñW%≤vÇu“ê¢áÇ“∆ñW%≤wÇu“≤∆ñW%≤wru“Ú"≤÷FÇÊ6˜2Ü÷FÇÁ&FñÁ2ÜÊv∆Ríí¢ÜÜÊF∆U≥“Ú"í“÷FÇÁ6ñ‚Ü÷FÇÁ&FñÁ2ÜÊv∆Ríí¢ÜÜÊF∆U≥“Ú"ê¢áí“∆ñW%≤wíu“≤∆ñW%≤vÇu“Ú"≤÷FÇÁ6ñ‚Ü÷FÇÁ&FñÁ2ÜÊv∆Ríí¢ÜÜÊF∆U≥“Ú"í≤÷FÇÊ6˜2Ü÷FÇÁ&FñÁ2ÜÊv∆Ríí¢ÜÜÊF∆U≥“Ú"ê¢6V∆bÊG&uˆÜÊF∆RávR¬ÜáÇ¬áíí¬ÜáÇ≤c¬áí≤3bíê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Çv¬”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'5≥“Ár”“¬r¬&s÷∆ñW%≤wru“ê¢gFW"“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊ76W'DÊ˜DWV¬ÇÜgFW%≤wru“¬gFW%≤vÇu“í¬Ü∆ñW%≤wru“¬∆ñW%≤vÇu“í¬Êv∆Rê¢&Vf˜&Uˆ6˜&ÊW"¬gFW%ˆ6˜&ÊW"“6˜&ÊW"Ü∆ñW"í¬6˜&ÊW"ÜgFW"ê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü&Vf˜&Uˆ6˜&ÊW%≥“¬gFW%ˆ6˜&ÊW%≥“¬FV«F”„R¬◊6s÷Êv∆Rê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü&Vf˜&Uˆ6˜&ÊW%≥“¬gFW%ˆ6˜&ÊW%≥“¬FV«F”„R¬◊6s÷Êv∆Rê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬wFWáBrê¢vRÊfñ∆¬Çu∂FF÷ó3“'FWáB%“r¬u&W6ó¶R÷Rrê¢6V∆bÁ&W72ávR¬#¬#ê¢6V∆bÁFˆˆ¬ávR¬w6V∆V7Brê¢FWáB“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊG&uˆÜÊF∆RávR¬áFWáE≤wÇu“≤FWáE≤wru“¬FWáE≤wíu“≤FWáE≤vÇu“í¬áFWáE≤wÇu“≤FWáE≤wru““#¬FWáE≤wíu“≤FWáE≤vÇu““cíê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Çw2”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'5≥“ÊfˆÁE6ó¶R”“2r¬&s◊FWáE≤vfˆÁE6ó¶Ru“ê¢w&˜v‚“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢&FñÚ“÷ñ‚Üw&˜vÂ≤wru“ÚFWáE≤wru“¬w&˜vÂ≤vÇu“ÚFWáE≤vÇu“ê¢6V∆bÊ76W'D∆÷˜7DWV¬Üw&˜vÂ≤vfˆÁE6ó¶Ru“¬÷ÇÉB¬÷ñ‚ÉS"¬FWáE≤vfˆÁE6ó¶Ru“¢&FñÚíí¬∆6W3”bê¢6V∆bÊ76W'D∆W72Üw&˜vÂ≤vfˆÁE6ó¶Ru“¬FWáE≤vfˆÁE6ó¶Ru“ê¢6V∆bÊ76W'Dw&VFW$WV¬Üw&˜vÂ≤vfˆÁE6ó¶Ru“¬Bê†¢FVbFW7Eˆˆ6Ê6V∆∆VEˆG&u˜WG5˜FÜUˆ∆ñW%ˆ&6µˆÊE˜FÜUˆ∆ó7E˜6Ü˜w5ˆ˜FWáEˆ∆ñW%ˆñÂ˜FÜUˆ&˜Çá6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÁ&W72ávR¬#¬#ê¢6V∆bÁFˆˆ¬ávR¬w6V∆V7Brê¢7F'B“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢&Vf˜&R“vRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrê¢7Ç¬7í“6V∆bÊBávR¬#c¬#Sê¢vRÊ÷˜W6RÊ÷˜fRá7Ç¬7íê¢vRÊ÷˜W6RÊF˜v‚Çê¢vRÊ÷˜W6RÊ÷˜fRá7Ç≤C¬7í≤3ê¢vRÊ÷˜W6RÊ÷˜fRá7Ç≤É¬7í≤cê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇwÇ”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'5≥“ÁÇ”“Çr¬&s◊7F'E≤wÇu“ê¢vRÊWf«VFRÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷&ˆ&E“"íÊFó7F6ÑWfVÁBÜÊWrˆñÁFW$WfVÁBÇ'ˆñÁFW&6Ê6V¬"¬∂'V&&∆W3¢G'VW“íírê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇwÇ”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'5≥“ÁÇ””“Çr¬&s◊7F'E≤wÇu“ê¢vRÊ÷˜W6RÁWÇê¢6V∆bÊ76W'DWV¬Çá6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wÇu“¬6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wíu“í¬á7F'E≤wÇu“¬7F'E≤wíu“íê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrí¬&Vf˜&R¬vÊ˜FÜñÊrv2&V6˜&FVBrê¢6V∆bÁFˆˆ¬ávR¬wFWáBrê¢vRÊfñ∆¬Çu∂FF÷ó3“'FWáB%“r¬tfó'7Bv˜&G2rê¢6V∆bÁ&W72ávR¬S¬Cê¢vRÊfñ∆¬Çu∂FF÷ó3“'FWáB%“r¬w6ˆ÷WFÜñÊrV«6Rrê¢ñG2“∂≈≤vñBu“f˜"¬ñ‚6V∆bÁ66VÊRávRï≤v∆ñW'2u’–¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Übu∂FF÷ó3“&∆ñW'2%“'WGFˆÂ∂FF÷∆ñW"÷ñC“'∂ñG5≥◊“%“ríê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷ó3“'FWáB%“rí¬w6ˆ÷WFÜñÊrV«6Rr¬v∆ñW"vóFÜ˜WBFWáB∆VfW2FÜR&˜Ç∆ˆÊRrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Übu∂FF÷ó3“&∆ñW'2%“'WGFˆÂ∂FF÷∆ñW"÷ñC“'∂ñG5≥◊“%“ríê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷ó3“'FWáB%“rí¬tfó'7Bv˜&G2r¬vFWáB∆ñW"WG2óG2FWáBñ‚FÜR&˜Çrê†¢FVbFW7Eˆ∂Wñ&ˆ&EˆÁVFvW5ˆFV∆WFW5ˆÊE˜VÊFˆW2á6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬vV∆∆ó6Rrê¢6V∆bÁ&W72ávR¬3¬3ê¢7F'B“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢vRÊfˆ7W2Çu∂FF÷ó3“&&ˆ&B%“rê¢6V∆bÁFˆˆ¬ávR¬w6V∆V7Brê¢vRÊfˆ7W2Çu∂FF÷ó3“&&ˆ&B%“rê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ∂Wñ&ˆ&BÁ&W72Çt'&˜u&ñváBríê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ∂Wñ&ˆ&BÁ&W72Çu6ÜñgB¥'&˜tF˜v‚ríê¢÷˜fVB“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊ76W'DWV¬ÇÜ÷˜fVE≤wÇu““7F'E≤wÇu“¬÷˜fVE≤wíu““7F'E≤wíu“í¬ÉÇ¬íê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ∂Wñ&ˆ&BÁ&W72Çt6ˆÁG&ˆ¬∑¢ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wíu“¬7F'E≤wíu“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ∂Wñ&ˆ&BÁ&W72Çt6ˆÁG&ˆ¬µ6ÜñgB∑¢ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wíu“¬7F'E≤wíu“≤ê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬w6V∆V7FVBrí¬rr¬wVÊFÚÊB&VFÚ∆VfRÊ˜FÜñÊr6V∆V7FVBrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&∆ñW'2%“'WGFˆ‚ríê¢vRÊfˆ7W2Çu∂FF÷ó3“&&ˆ&B%“rê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtFV∆WFRríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬srê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'VÊFÚ%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬srê†¢FVbFW7Eˆ∆ñW%ˆ∆ó7Eˆ˜&FW%ˆGW∆ñ6FUˆFV∆WFUˆÊE˜FÜUˆáVÊG&VEˆ∆ñW%ˆ∆ñ÷óBá6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢f˜"í¬Fˆˆ¬ñ‚VÁV÷W&FRÖ≤w&V7Br¬vV∆∆ó6Rr¬wG&ñÊv∆Ru“ì†¢6V∆bÁFˆˆ¬ávR¬Fˆˆ¬ê¢6V∆bÁ&W72ávR¬≤¢í¬ê¢Ê÷W2“∆÷&F¢∂"ÊvWEˆGG&ñ'WFRÇvFF÷∆ñW"÷ñBríf˜""ñ‚vRÁVW'ï˜6V∆V7F˜%ˆ∆¬Çu∂FF÷ó3“&∆ñW'2%“'WGFˆ‚rï–¢ñG2“∂≈≤vñBu“f˜"¬ñ‚6V∆bÁ66VÊRávRï≤v∆ñW'2u’–¢6V∆bÊ76W'DWV¬ÜÊ÷W2Çí¬ñG5≥£¢”“¬wFÜRF˜∆ñW"ó2∆ó7FVBfó'7Brê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Übu∂FF÷ó3“&∆ñW'2%“'WGFˆÂ∂FF÷∆ñW"÷ñC“'∂ñG5≥◊“%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬w6V∆V7FVBrí¬ñG5≥“ê¢6V∆bÊ76W'DWV¬Ö∂"ÊvWEˆGG&ñ'WFRÇv&ñ◊&W76VBríf˜""ñ‚vRÁVW'ï˜6V∆V7F˜%ˆ∆¬Çu∂FF÷ó3“&∆ñW'2%“'WGFˆ‚rï“¬≤vf«6Rr¬vf«6Rr¬wG'VRu“¬wFÜR6V∆V7FVB∆ñW"ó2FÜR&W76VB'WGFˆ‚rê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&g&ˆÁB%“ríê¢6V∆bÊ76W'DWV¬Ö∂≈≤vñBu“f˜"¬ñ‚6V∆bÁ66VÊRávRï≤v∆ñW'2u’“¬∂ñG5≥“¬ñG5≥“¬ñG5≥%’“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&6≤%“ríê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&6≤%“ríê¢6V∆bÊ76W'DWV¬Ö∂≈≤vñBu“f˜"¬ñ‚6V∆bÁ66VÊRávRï≤v∆ñW'2u’“¬∂ñG5≥“¬ñG5≥“¬ñG5≥%’“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&GW∆ñ6FR%“ríê¢66VÊR“6V∆bÁ66VÊRávRê¢6˜í¬˜&ñvñÊ¬“66VÊU≤v∆ñW'2u’≤”“¬66VÊU≤v∆ñW'2u’≥–¢6V∆bÊ76W'DWV¬ÇÜ6˜ï≤wÇu““˜&ñvñÊ≈≤wÇu“¬6˜ï≤wíu““˜&ñvñÊ≈≤wíu“¬6˜ï≤v∂ñÊBu“í¬É#B¬#B¬˜&ñvñÊ≈≤v∂ñÊBu“íê¢6V∆bÊ76W'DWV¬Ü∆V‚á∂≈≤vñBu“f˜"¬ñ‚66VÊU≤v∆ñW'2u◊“í¬Bê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&FV∆WFR%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬s2rê¢vRÊWf«VFRÇrrv7ñÊ2Çí”‚≤6ˆÁ7B2“7v$ñ÷vU7GVFñÚÊ&∆Ê≤Çì≤f˜"Ü∆WBí“≤í¬≤í≤≤í2Ê∆ñW'2ÁW6Çá7v$ñ÷vU7GVFñÚÁ∆6RÇw&V7Br¬w"r≤í¬í¬ííì≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“rrrê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬srê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢7Ç¬7í“6V∆bÊBávR¬¬ê¢vRÊ÷˜W6RÊ6∆ñ6≤á7Ç¬7íê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.8:Œ8*N8:N8;Œ8ÛKªn8Ó8~8~8í"rê¢6V∆bÊ76W'DWV¬Çá6V∆bÊFFávR¬v∆ñW'2rí¬6V∆bÊFFávR¬vW'&˜"ríí¬Çsr¬sríê†¢FVbFW7E˜FÜUˆñÁ7V7F˜%ˆVFóG5˜FÜU˜6V∆V7FVEˆ∆ñW%ˆÊE˜&VgW6W5˜vÜE˜FÜU˜66VÊU˜&VgW6W2á6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÊ76W'EG'VRávRÊó5ˆFó6&∆VBÇu∂FF÷ó3“'Ç%“ríê¢6V∆bÁFˆˆ¬ávR¬wFWáBrê¢vRÊfñ∆¬Çu∂FF÷ó3“'FWáB%“r¬tVFóB÷Rrê¢6V∆bÁ&W72ávR¬¬ê¢6V∆bÊ76W'Df«6RávRÊó5ˆFó6&∆VBÇu∂FF÷ó3“'Ç%“ríê¢6V∆bÊ76W'Df«6RávRÊó5ˆFó6&∆VBÇu∂FF÷ó3“&fˆÁG6ó¶R%“ríê¢f˜"fñV∆B¬f«VRñ‚ÇÇwÇr¬s#rí¬Çwír¬r”3rí¬Çw&˜FFñˆ‚r¬sCRrí¬Çv˜6óGír¬s„Rrí¬ÇvfˆÁG6ó¶Rr¬s#Bríì†¢6V∆bÁñÁBávR¬∆÷&F¢vRÊfñ∆¬Übu∂FF÷ó3“'∂fñV∆G“%“r¬f«VRí˜"vRÊFó7F6ÖˆWfVÁBÜbu∂FF÷ó3“'∂fñV∆G“%“r¬v6ÜÊvRríê¢∆ñW"“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊ76W'DWV¬ÇÜ∆ñW%≤wÇu“¬∆ñW%≤wíu“¬∆ñW%≤w&˜FFñˆ‚u“¬∆ñW%≤v˜6óGíu“¬∆ñW%≤vfˆÁE6ó¶Ru“í¬É#¬”3¬CR¬„R¬#Bíê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“&fˆÁFf÷ñ«í%“r¬v÷ˆÊÚríê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁVÊ6ÜV6≤Çu∂FF÷ó3“&÷ˆÊÚ%“ríê¢6V∆bÊ76W'DWV¬Çá6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤vfˆÁBu“¬6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤v÷ˆÊÚu“í¬Çv÷ˆÊÚr¬f«6Ríê¢vRÊfñ∆¬Çu∂FF÷ó3“'FWáB%“r¬t6ÜÊvVBrê¢vRÊfñ∆¬Çu∂FF÷ó3“&fñ∆¬%“r¬r6fcrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&«í%“ríê¢6V∆bÊ76W'DWV¬Çá6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤wFWáBu“¬6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤vfñ∆¬u“í¬Çt6ÜÊvVBr¬r6fcríê¢&Vf˜&R“6V∆bÁ66VÊRávRê¢vRÊfñ∆¬Çu∂FF÷ó3“'r%“r¬srê¢vRÊFó7F6ÖˆWfVÁBÇu∂FF÷ó3“'r%“r¬v6ÜÊvRrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.8+^8*N8+Æ8ŒKàﬁj⁄>8~8í"rê¢6V∆bÊ76W'DWV¬Çá6V∆bÁ66VÊRávRí¬6V∆bÊFFávR¬vW'&˜"ríí¬Ü&Vf˜&R¬sríê¢vRÊfñ∆¬Çu∂FF÷ó3“'&˜FFñˆ‚%“r¬sììírê¢vRÊFó7F6ÖˆWfVÁBÇu∂FF÷ó3“'&˜FFñˆ‚%“r¬v6ÜÊvRrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.äy.[™n8Ó8˛8˛Kàﬁò˛iàÓ[™n8ŒKàﬁj⁄>8~8í"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRí¬&Vf˜&Rê†¢FVbFW7Eˆ'&˜uˆ6∆ˆ6µˆÊEˆÜVF÷˜6WGFñÊw2á6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬v'&˜rrê¢6V∆bÁ&W72ávR¬¬ê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷ó3“&'&˜w7Gñ∆R%“rí¬v&VvñÊÊW"rê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“&'&˜w7Gñ∆R%“r¬wG&ñÊv∆Rríê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“&'&˜w∆6V÷VÁB%“r¬v÷ñFF∆Rríê¢'&˜r“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊ76W'DWV¬ÇÜ'&˜u≤vÜVE7Gñ∆Ru“¬'&˜u≤vÜVE∆6V÷VÁBu“í¬ÇwG&ñÊv∆Rr¬v÷ñFF∆Rríê¢6V∆bÁFˆˆ¬ávR¬v6∆ˆ6≤rê¢6V∆bÁ&W72ávR¬S¬ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊfñ∆¬Çu∂FF÷ó3“&6∆ˆ6≤%“r¬ss£#rí˜"vRÊFó7F6ÖˆWfVÁBÇu∂FF÷ó3“&6∆ˆ6≤%“r¬v6ÜÊvRríê¢6∆ˆ6≤“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”–¢6V∆bÊ76W'DWV¬ÇÜ6∆ˆ6µ≤vÜ˜W"u“¬6∆ˆ6µ≤v÷ñÁWFRu“¬6∆ˆ6µ≤v∂ñÊBu“í¬Ér¬#¬v6∆ˆ6≤ríê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ÜVF÷%“ríê¢ÜVB“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”–¢6V∆bÊ76W'DWV¬ÇÜÜVE≤v∂ñÊBu“¬ÜVE≤w¢u“¬ÜVE≤v∆WfV«2u“¬ÜVE≤v∆&V«2u“í¬ÇvÜVF÷r¬µ≥¬¬"¬5“¬≥2¬"¬¬“¬≥¬ÊˆÊR¬"¬5’“¬¬G'VRíê¢6V∆bÊ76W'DWV¬ávRÊñÊÊW%˜FWáBÇu∂FF÷ó3“&∆WfV«6˜WB%“rí¬v6ˆÁFñÁV˜W2rê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷ó3“&∆WfV«2%“rí¬s#Sbr¬v6ˆÁFñÁV˜W2ÜVF÷6Ü˜w2FÜR6∆ñFW"BóG2f"VÊBrê¢vRÊWf«VFRÇrÇí”‚≤6ˆÁ7B¬“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷∆WfV«5“"ì≤¬Áf«VR“C≤¬ÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇ&6ÜÊvR"íí“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'2ÊBÇ”íÊ∆WfV«2””“Brê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁVÊ6ÜV6≤Çu∂FF÷ó3“&∆&V«2%“ríê¢6V∆bÊ76W'Df«6Rá6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”’≤v∆&V«2u“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&6ˆÁFñÁV˜W2%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≤”’≤v∆WfV«2u“¬ê¢f˜"FWáB¬÷W76vRñ‚ÇÇuµ≥√%“≈≥5’“r¬s8	√Cìn8+æ8:æ8Óô[~ikû[⁄.8Ói[X
NäŒXâ~8Œ[¯^äh8~8írí¬Çw≤&FF#¢µ◊“r¬vÜVF÷88é8:Œ8;Œ8+û8Û8N8æ8~8n8˛88^8Bríì†¢vRÊfñ∆¬Çu∂FF÷ó3“&÷G&óÇ%“r¬FWáBê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ÜVF÷%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Çv“”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””““r¬&s÷÷W76vRê¢vRÊfñ∆¬Çu∂FF÷ó3“&÷G&óÇ%“r¬w∂Ê˜Rrê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ÜVF÷%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"bbFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁBÊñÊ6«VFW2Ç$•4Ù‚"írê†¢FVbFW7Eˆ6Áf5˜6ó¶Uˆ&6∂w&˜VÊEˆÊE˜FÜU˜VÊFıˆÜó7F˜'íá6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÁñÁBávR¬∆÷&F¢ávRÊfñ∆¬Çu∂FF÷ó3“'vñGFÇ%“r¬scCrí¬vRÊfñ∆¬Çu∂FF÷ó3“&ÜVñváB%“r¬sCÉrí¬vRÊ6∆ñ6≤Çu∂FF÷ó3“'&W6ó¶R%“rííê¢66VÊR“6V∆bÁ66VÊRávRê¢6V∆bÊ76W'DWV¬Çá66VÊU≤wvñGFÇu“¬66VÊU≤vÜVñváBu“í¬ÉcC¬CÉíê¢6V∆bÊ76W'DWV¬ávRÊñÊÊW%˜FWáBÇu∂FF÷ó3“'6ó¶R%“rí¬scC9rCÉÇrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6ÜV6≤Çu∂FF÷ó3“'G&Á7&VÁB%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v&6∂w&˜VÊBu“¬vÊˆÊRrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁVÊ6ÜV6≤Çu∂FF÷ó3“'G&Á7&VÁB%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v&6∂w&˜VÊBu“¬r6cÜcvc"rê¢vRÊfñ∆¬Çu∂FF÷ó3“'vñGFÇ%“r¬srê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'&W6ó¶R%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤wvñGFÇu“¬cCê¢vRÊ6∆ñ6≤ÇvFWFñ«3¶Ü2Ö∂FF÷ó3“&Üó7F˜'í%“í‚7V÷÷'írê¢óFV◊2“vRÁVW'ï˜6V∆V7F˜%ˆ∆¬Çu∂FF÷ó3“&Üó7F˜'í%“∆í'WGFˆ‚rê¢6V∆bÊ76W'DWV¬Ü∆V‚ÜóFV◊2í¬Bê¢6V∆bÊ76W'EG'VRÜóFV◊5≤”“ÊñÊÊW%˜FWáBÇíÁ7F'G7vóFÇÇ~)xÚ7FFRBríê¢6V∆bÁñÁBávR¬∆÷&F¢óFV◊5≥“Ê6∆ñ6≤Çíê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤wvñGFÇu“¬#Éê¢6V∆bÊ76W'DWV¬ávRÊvWEˆGG&ñ'WFRÇu∂FF÷ó3“&Üó7F˜'í%“∆í'WGFˆ‚r¬v&ñ÷7W'&VÁBrí¬w7FWrê¢6V∆bÊ76W'EG'VRávRÊó5ˆFó6&∆VBÇu∂FF÷ó3“'VÊFÚ%“ríê¢6V∆bÊ76W'Df«6RávRÊó5ˆFó6&∆VBÇu∂FF÷ó3“'&VFÚ%“ríê†¢FVbFW7Eˆ˜Ü˜Fıˆó5ˆFFVEˆ∂WEˆWÜ7F«ïˆÊEˆ÷˜6ñ6∂VEˆg&ˆ’˜FÜUˆ˜&ñvñÊ¬á6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢&Êr“&ÊFˆ“Â&ÊFˆ“ÉRê¢&v&“'óFW2ábf˜"Úñ‚&ÊvRÉb¢"íf˜"bñ‚á&ÊrÁ&ÊG&ÊvRÉ#Sbí¬&ÊrÁ&ÊG&ÊvRÉ#Sbí¬&ÊrÁ&ÊG&ÊvRÉ#Sbí¬#SRíê¢Êr“7GVFñÚÁ7GVFñı˜ÊuˆVÊ6ˆFRÉb¬"¬&v&ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6WEˆñÁWEˆfñ∆W2Çu∂FF÷ó3“&fñ∆R%“r¬fñ∆W3’∑≤vÊ÷Rs¢wÜ˜FÚÁÊrr¬v÷ñ÷UGóRs¢vñ÷vR˜Êrr¬v'VffW"s¢Êw’“íê¢∆ñW"“6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥–¢6V∆bÊ76W'DWV¬ÇÜ∆ñW%≤v∂ñÊBu“¬∆ñW%≤v6V∆¬u“¬∆ñW%≤v∆WfV«2u“¬∆ñW%≤w6◊∆ñÊru“¬∆ñW%≤v÷ˆÊÚu“¬∆ñW%≤vÊ÷Ru“í¬Çvñ÷vRr¬¬#Sb¬wóÜV∆FVBr¬f«6R¬wÜ˜FÚÁÊrríê¢6V∆bÊ76W'D∆÷˜7DWV¬Ü∆ñW%≤wru“Ú∆ñW%≤vÇu“¬bÚ"¬∆6W3”Rê¢6V∆bÊ76W'DWV¬Ü∆ñW%≤wru“¬#É¢„cRñb#É¢„cR¬sV«6Rsê¢FV6ˆFVB“6V∆bÁóÜV«2Ü&6ScBÊ#cFFV6ˆFRÜ∆ñW%≤w7&2u“Á7∆óBÇr¬r¬ï≥“íê¢6V∆bÊ76W'DWV¬ÜFV6ˆFVBÁFˆ'óFW2Çí¬&v&¬wFÜRvR∂VW2WfW'íóÜV¬rê¢f˜"6V∆¬¬∆WfV«2ñ‚ÇÉB¬#Sbí¬É2¬Bí¬É#Ç¬"íì†¢vRÊWf«VFRÇrÖ∂6V∆¬¬∆WfV«5“í”‚≤f˜"Ü6ˆÁ7B∂Ê÷R¬e“ˆbµ≤&6V∆¬"¬6V∆≈“¬≤&∆WfV«2"¬∆WfV«5’“í≤6ˆÁ7BR“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ü∂FF÷ó3“G∂Ê÷W’÷ì≤RÁf«VR“c≤RÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇ&6ÜÊvR"íí““r¬∂6V∆¬¬∆WfV«5“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÖ∂6V∆¬¬∆WfV«5“í”‚≤6ˆÁ7B¬“7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'5≥”≤&WGW&‚¬Ê6V∆¬””“6V∆¬bb¬Ê∆WfV«2””“∆WfV«2“r¬&s’∂6V∆¬¬∆WfV«5“ê¢6˜W&6R“vRÊWf«VFRÇv7ñÊ2Çí”‚≤6ˆÁ7B2“7v$ñ÷vU7GVFñÚÊÁ66VÊS≤&WGW&‚ÜvóB7v$ñ÷vU7GVFñÚÊÊñ÷vU6˜W&6Rá2ííá2Ê∆ñW'5≥“í“rê¢v˜B“6V∆bÁóÜV«2Ü&6ScBÊ#cFFV6ˆFRá6˜W&6RÁ7∆óBÇr¬r¬ï≥“ííÁFˆ'óFW2Çê¢6V∆bÊ76W'DWV¬Üv˜B¬'óFW2á7GVFñÚÁ7GVFñıˆ÷˜6ñ5˜&v&á&v&¬b¬"¬6V∆¬¬∆WfV«2íí¬Ü6V∆¬¬∆WfV«2íê¢6V∆bÊ76W'DWV¬á7GVFñÚÁ7GVFñı˜ÊuˆFV6ˆFRÜ&6ScBÊ#cFFV6ˆFRá6˜W&6RÁ7∆óBÇr¬r¬ï≥“íï≥%“¬v˜B¬wFÜRóFÜˆ‚FV6ˆFW"&VG2vÜBFÜR'&˜w6W"w&˜FRrê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤w7&2u“¬∆ñW%≤w7&2u“¬wFÜR˜&ñvñÊ¬ó2ÊWfW"&Ww&óGFV‚rê¢∆ñ‚“vRÊWf«VFRÇv7ñÊ27&2”‚≤6ˆÁ7B2“7v$ñ÷vU7GVFñÚÊÁ66VÊS≤2Ê∆ñW'5≥“Ê6V∆¬“≤2Ê∆ñW'5≥“Ê∆WfV«2“#Sc≤&WGW&‚ÜvóB7v$ñ÷vU7GVFñÚÊÊñ÷vU6˜W&6Rá2ííá2Ê∆ñW'5≥“í“r¬∆ñW%≤w7&2u“ê¢6V∆bÊ76W'DWV¬á∆ñ‚¬∆ñW%≤w7&2u“¬v∆ñW"FÜB∂VW2WfW'íóÜV¬76W2óG2˜v‚ñ÷vRFá&˜VvÇrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“'6◊∆ñÊr%“r¬w6÷ˆ˜FÇríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤w6◊∆ñÊru“¬w6÷ˆ˜FÇrê¢vRÁ6WEˆñÁWEˆfñ∆W2Çu∂FF÷ó3“&fñ∆R%“r¬fñ∆W3’∑≤vÊ÷Rs¢wÇÁÊrr¬v÷ñ÷UGóRs¢vñ÷vR˜Êrr¬v'VffW"s¢"vÊ˜B‚ñ÷vRB∆¬w’“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬~yKæX8˛[⁄.[»˛8Ó8˛8Ù‘î‘^ZÍ>äà8ŒZÈ˛88~8;Œ8+˛8éKàà{N8~8Ó8æ8)2rê¢vRÁ6WEˆñÁWEˆfñ∆W2Çu∂FF÷ó3“&fñ∆R%“r¬fñ∆W3’∑≤vÊ÷Rs¢wíÁÊrr¬v÷ñ÷UGóRs¢vñ÷vRˆßVrr¬v'VffW"s¢Êw’“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.yKæX8˛[⁄.[»˛8Ó8˛8Ù‘î‘^ZÍ>äà8ŒZÈ˛88~8;Œ8+˛8éKàà{N8~8Ó8æ8)2"rê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬srê†¢FVbFW7Eˆ&6ScE˜FWáEˆó5ˆFFVEˆ5ˆÂˆñ÷vUˆÊEˆˆ&EˆˆÊUˆó5˜&VgW6VBá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢Êr“7GVFñÚÁ7GVFñı˜ÊuˆVÊ6ˆFRÉB¬B¬'óFW2Ö≥#¬3¬c¬#SU“í¢bê¢FWáB“&6ScBÊ#cFVÊ6ˆFRáÊríÊFV6ˆFRÇv66ñírê¢f˜"f«VRñ‚ÇvFF¶ñ÷vR˜Ês∂&6ScB¬r≤FWáB¬FWáB¬r∆‚rÊ¶ˆñ‚Ö∑FWáE≥£#“¬FWáE≥#•’“íì†¢6V∆bÁñÁBávR¬∆÷&F¢ávRÊfñ∆¬Çu∂FF÷ó3“&#cFñ‚%“r¬f«VRí¬vRÊ6∆ñ6≤Çu∂FF÷ó3“&#cFñ◊˜'B%“rííê¢∆ñW'2“6V∆bÁ66VÊRávRï≤v∆ñW'2u–¢6V∆bÊ76W'DWV¬Ö∂≈≤vÊ÷Ru“f˜"¬ñ‚∆ñW'5“¬≤t&6ScNyKæX8Úu“¢2ê¢f˜"&Bñ‚Çrr¬vÜV∆∆Úr¬vFF¶ñ÷vRˆvñc∂&6ScB¬r≤FWáB¬vFF¶ñ÷vR˜Ês∂&6ScB¬r≤&6ScBÊ#cFVÊ6ˆFRÜ"ttîcÉñ‚‚‚‚ríÊFV6ˆFRÇí¬FWáE≥¢”%“ì†¢vRÊfñ∆¬Çu∂FF÷ó3“&#cFñ‚%“r¬&Bê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&#cFñ◊˜'B%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'EG'VRá6V∆bÁ7FGW2ávRíÁ7F'G7vóFÇÇtÊ˜B‰r¬•Tr˜"vV%ñ÷vRñ‚&6ScBÇrí¬&E≥£#“ê¢vRÊfñ∆¬Çu∂FF÷ó3“&#cFñ‚%“r¬FWáBê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&#cFñ◊˜'B%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬vW'&˜"rí¬rrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'VÊFÚ%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬s2rê†¢FVbFW7E˜7FñÊuˆÂˆñ÷vUˆg&ˆ’˜FÜUˆ6∆ó&ˆ&Bá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢Êr“7GVFñÚÁ7GVFñı˜ÊuˆVÊ6ˆFRÉ"¬"¬'óFW2Ö≥¬"¬2¬#SU“í¢Bê¢vRÊWf«VFRÇrrwFWáB”‚≤ˆ&¶V7BÊFVfñÊU&˜W'GíÜÊfñvF˜"¬&6∆ó&ˆ&B"¬∂6ˆÊfñwW&&∆S¢G'VR¬f«VS¢∑&VEFWáC¢7ñÊ2Çí”‚FWáG◊“í“rrr¬vFF¶ñ÷vR˜Ês∂&6ScB¬r≤&6ScBÊ#cFVÊ6ˆFRáÊríÊFV6ˆFRÇíê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'7FR%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRï≤v∆ñW'2u’≥’≤vÊ÷Ru“¬~8*˛8:Æ88>89~89Œ8;Œ88ûyKæX8Úrê¢vRÊWf«VFRÇrrrÇí”‚≤ˆ&¶V7BÊFVfñÊU&˜W'GíÜÊfñvF˜"¬&6∆ó&ˆ&B"¬∂6ˆÊfñwW&&∆S¢G'VR¬f«VS¢∑&VEFWáC¢7ñÊ2Çí”‚&ßW7Bv˜&G2'◊“í“rrrê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'7FR%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬uFÜR6∆ó&ˆ&BÜ2ÊÚ‰r¬•Tr˜"vV%ñ÷vR¬˜"ñ÷vRFWáB‚rê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬srê†¢FVbFW7E˜ÊuˆÊEˆ&6ScEˆWá˜'G5ˆÜˆ∆E˜vÜE˜FÜUˆ&ˆ&E˜6Ü˜w2á6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢66VÊR“7GVFñÚÁ7GVFñıˆ&∆Ê≤Çê¢66VÊRÁWFFRávñGFÉ”#Ç¬ÜVñváC”ìb¬&6∂w&˜VÊC“r4dddddbrê¢66VÊU≤v∆ñW'2u““∑≤¢ß7GVFñÚÁ7GVFñıˆ&6Uˆ∆ñW"Çw&V7Br¬w&VBr¬¬¬cB¬CÇí¬vfñ∆¬s¢r4dcr¬w7G&ˆ∂Rs¢vÊˆÊRr¬w7G&ˆ∂UvñGFÇs¢“¬≤¢ß7GVFñÚÁ7GVFñıˆ&6Uˆ∆ñW"Çw&V7Br¬v&«VRr¬cB¬CÇ¬cB¬CÇí¬vfñ∆¬s¢r3dbr¬w7G&ˆ∂Rs¢vÊˆÊRr¬w7G&ˆ∂UvñGFÇs¢’–¢vRÊWf«VFRÇv7ñÊ22”‚≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“r¬66VÊRê¢ÊV"“∆÷&F¬#¢∆¬Ü'2áÇ“íí√“"f˜"Ç¬íñ‚¶óÜ¬"íê¢f˜"66∆Rñ‚É¬"¬Bì†¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“'66∆R%“r¬7G"á66∆Ríê¢F˜vÊ∆ˆB¬FF“6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“'Êr%“rê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆBÁ7VvvW7FVEˆfñ∆VÊ÷R¬vó&ˆÊ÷FR÷ñ÷vRÁÊrrê¢ñ÷vR“6V∆bÁóÜV«2ÜFFê¢6V∆bÊ76W'DWV¬Üñ÷vRÁ6ó¶R¬É#Ç¢66∆R¬ìb¢66∆Ríê¢6V∆bÊ76W'EG'VRÜÊV"Üñ÷vRÊvWGóÜV¬ÇÉb¢66∆R¬"¢66∆Ríí¬É#SR¬¬¬#SRííê¢6V∆bÊ76W'EG'VRÜÊV"Üñ÷vRÊvWGóÜV¬ÇÉ¢66∆R¬É¢66∆Ríí¬É¬¬#SR¬#SRííê¢6V∆bÊ76W'EG'VRÜÊV"Üñ÷vRÊvWGóÜV¬ÇÉ¢66∆R¬¢66∆Ríí¬É#SR¬#SR¬#SR¬#SRííê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“'66∆R%“r¬s"rê¢66VÊU≤v&6∂w&˜VÊBu““vÊˆÊRp¢vRÊWf«VFRÇv7ñÊ22”‚≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“r¬66VÊRê¢66VÊU≤v&6∂w&˜VÊBu““r4dddddbp¢vRÊWf«VFRÇv7ñÊ22”‚≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“r¬66VÊRê¢VFvR“6V∆bÁóÜV«2á6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“'Êr%“rï≥“ê¢f˜"ˆñÁB¬6ˆ∆˜W"ñ‚ÇÇÉ¬í¬É#SR¬¬¬#SRíí¬ÇÉ#r¬ìRí¬É#SR¬¬¬#SRíí¬ÇÉ#Ç¬ìRí¬É#SR¬#SR¬#SR¬#SRíí¬ÇÉ#r¬ìbí¬É#SR¬#SR¬#SR¬#SRíí¬ÇÉ#Ç¬ìbí¬É¬¬#SR¬#SRíí¿¢ÇÉ#SR¬ìí¬É¬¬#SR¬#SRíí¬ÇÉ#SB¬ìí¬É¬¬#SR¬#SRíí¬ÇÉ#SR¬í¬É#SR¬#SR¬#SR¬#SRíí¬ÇÉ¬ìí¬É#SR¬#SR¬#SR¬#SRííì†¢6V∆bÊ76W'EG'VRÜÊV"ÜVFvRÊvWGóÜV¬áˆñÁBí¬6ˆ∆˜W"í¬áˆñÁB¬VFvRÊvWGóÜV¬áˆñÁBí¬6ˆ∆˜W"íê¢66VÊU≤v&6∂w&˜VÊBu““vÊˆÊRp¢vRÊWf«VFRÇv7ñÊ22”‚≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“r¬66VÊRê¢6V∆bÊ76W'DWV¬á6V∆bÁóÜV«2á6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“'Êr%“rï≥“íÊvWGóÜV¬ÇÉ#¬#íí¬É¬¬¬í¬vG&Á7&VÁB&6∂w&˜VÊB7Fó2G&Á7&VÁBrê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&6ScB%“rê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷#cGÊV≈“"íÊ˜V‚rê¢FWáB“vRÊñÁWE˜f«VRÇu∂FF÷ó3“&#cGFWáB%“rê¢6V∆bÊ76W'EG'VRáFWáBÁ7F'G7vóFÇÇvFF¶ñ÷vR˜Ês∂&6ScB¬ríê¢Êr“&6ScBÊ#cFFV6ˆFRáFWáBÁ7∆óBÇr¬r¬ï≥“ê¢6V∆bÊ76W'DWV¬á6V∆bÁóÜV«2áÊríÁ6ó¶R¬É#Sb¬ì"íê¢6V∆bÊ76W'DWV¬á7GVFñÚÁ7GVFñı˜Êu˜ñ∆ˆBáÊrï≤vFFW&íu“¬FWáBê¢6V∆bÊ76W'Dñ‚Übw∂∆V‚áÊrì¢«“r¬vRÊñÊÊW%˜FWáBÇu∂FF÷ó3“&#cG7FGW2%“ríê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çu∂FF÷ó3“&#cF÷ˆFR%“r¬v&6ScBrê¢6V∆bÊ76W'DWV¬ávRÊñÁWE˜f«VRÇu∂FF÷ó3“&#cGFWáB%“rí¬FWáBÁ7∆óBÇr¬r¬ï≥“ê¢Ú¬6fVB“6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“&#cG6fR%“rê¢6V∆bÊ76W'DWV¬á6fVBÊFV6ˆFRÇí¬FWáBÁ7∆óBÇr¬r¬ï≥“ê†¢FVbFW7Eˆß6ˆÂˆÊE˜v˜&∑76Uˆfñ∆W5˜&˜VÊE˜G&óˆÊEˆ&Eˆfñ∆W5ˆ6ÜÊvUˆÊ˜FÜñÊrá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢f˜"Fˆˆ¬¬Çñ‚ÇÇw&V7Br¬í¬ÇvV∆∆ó6Rr¬3í¬ÇwFWáBr¬Síì†¢6V∆bÁFˆˆ¬ávR¬Fˆˆ¬ê¢6V∆bÁ&W72ávR¬Ç¬ê¢66VÊR“6V∆bÁ66VÊRávRê¢F˜vÊ∆ˆB¬FF“6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“&ß6ˆÁ6fR%“rê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆBÁ7VvvW7FVEˆfñ∆VÊ÷R¬vó&ˆÊ÷FR◊66VÊRÊß6ˆ‚rê¢6V∆bÊ76W'DWV¬ÜFFÊFV6ˆFRÇwWFb”Çrí¬7GVFñÚÊß5ˆß6ˆ‚á7GVFñÚÁ7GVFñı˜f∆ñFFRá66VÊRí¬"í¬wFÜR6÷RFWáB2FÜR6ˆ÷÷ÊB∆ñÊRrê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊFó'Gírí¬f«6Rê¢Ú¬v˜&∑76R“6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“'w76fR%“rê¢&W7F˜&VB“7GVFñÚÁ7GVFñı˜v˜&∑76UˆÜó7F˜'íáv˜&∑76RÊFV6ˆFRÇwWFb”Çríê¢6V∆bÊ76W'DWV¬Çá&W7F˜&VBÊñÊFWÇ¬∆V‚á&W7F˜&VBÊóFV◊2í¬&W7F˜&VBÊ7W'&VÁBí¬ÉB¬R¬66VÊRíê¢6V∆bÊ76W'DWV¬áv˜&∑76RÊFV6ˆFRÇwWFb”Çrí¬7GVFñÚÁ7GVFñı˜v˜&∑76U˜FWáBá&W7F˜&VBíê¢2˜V‚FñffW&VÁB66VÊR¬FÜV‚'&ñÊrFÜR6fVBÜó7F˜'í&6∞¢˜FÜW"“7GVFñÚÁ7GVFñıˆFV÷ı˜66VÊRÇê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6WEˆñÁWEˆfñ∆W2Çu∂FF÷ó3“&ß6ˆÊ˜V‚%“r¬fñ∆W3’∑≤vÊ÷Rs¢w2Êß6ˆ‚r¬v÷ñ÷UGóRs¢v∆ñ6Fñˆ‚ˆß6ˆ‚r¬v'VffW"s¢7GVFñÚÊß5ˆß6ˆ‚Ü˜FÜW"íÊVÊ6ˆFRÇó’“íê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬sÇrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'VÊFÚ%“ríê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRí¬66VÊR¬v˜VÊñÊrfñ∆Ró2‚VFóBFÜB6‚&RVÊFˆÊRrê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'&VFÚ%“ríê¢Üó7F˜'í“7GVFñÚÂ7GVFñÙÜó7F˜'íÜ˜FÜW"ê¢Üó7F˜'íÊ6ˆ÷÷óBá66VÊRê¢6V∆bÁñÁBávR¬∆÷&F¢vRÁ6WEˆñÁWEˆfñ∆W2Çu∂FF÷ó3“'w6˜V‚%“r¬fñ∆W3’∑≤vÊ÷Rs¢wrÊß6ˆ‚r¬v÷ñ÷UGóRs¢v∆ñ6Fñˆ‚ˆß6ˆ‚r¬v'VffW"s¢7GVFñÚÁ7GVFñı˜v˜&∑76U˜FWáBÜÜó7F˜'ííÊVÊ6ˆFRÇó’“íê¢6V∆bÊ76W'DWV¬Çá6V∆bÁ66VÊRávRí¬vRÊWf«VFRÇrÇí”‚∑7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊñÊFWÇ¬7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÖ“ríí¬á66VÊR¬≥¬%“íê¢&Vf˜&R“6V∆bÁ66VÊRávRê¢f˜"fñV∆B¬6ˆÁFVÁB¬÷W76vRñ‚ÇÇvß6ˆÊ˜V‚r¬"w≤'66ÜV÷#¢'Ç'“r¬~8+~8;Œ8;>8Ó[⁄.[»˛8;æ8+^8*N8+Æ8ŒKàﬁj⁄>8~8û˚»éi»ZJs8:Œ8*N8:N8;Œ8D’˚»írí¬Çvß6ˆÊ˜V‚r¬"w∂Ê˜Rr¬ÊˆÊRí¬Çww6˜V‚r¬"w≤'66ÜV÷#¢&ó&ˆÊ÷FR◊7GVFñÚ◊v˜&∑76RÛ"¬&óFV◊2#¢µ“¬&ñÊFWÇ#¢“r¬~KŸŒjZﬁ[^j€N8Ó[⁄.[»˛8ŒKàﬁj⁄>8~8írí¿¢Çww6˜V‚r¬"vÊ˜Bß6ˆ‚r¬ÊˆÊRíì†¢vRÊWf«VFRÇrÇí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"“""“rê¢vRÁ6WEˆñÁWEˆfñ∆W2Übu∂FF÷ó3“'∂fñV∆G“%“r¬fñ∆W3’∑≤vÊ÷Rs¢v&BÊß6ˆ‚r¬v÷ñ÷UGóRs¢v∆ñ6Fñˆ‚ˆß6ˆ‚r¬v'VffW"s¢6ˆÁFVÁG’“ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢ñb÷W76vS†¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬÷W76vRê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRí¬&Vf˜&Rê¢vRÊWf«VFRÇrÇí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"“""“rê¢vRÊ6∆ñ6≤ÇvFWFñ«3¶Ü2Ö∂FF÷ó3“&Üó7F˜'í%“í‚7V÷÷'írê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'G&ñ“%“ríê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrí¬ê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊFó'Gírí¬wG&ñ÷÷ñÊró2‚VFóBˆbFÜRÜó7F˜'írê¢6V∆bÊ76W'DWV¬á6V∆bÁ66VÊRávRí¬&Vf˜&Rê†¢FVbFW7E˜VÁ6fVE˜v˜&µˆó5ˆf∆vvVEˆf˜%ˆ∆VfñÊu˜FÜU˜vRá6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊFó'Gíríê¢f∆vvVB“vRÊWf«VFRÇrÇí”‚≤6ˆÁ7BR“ÊWrWfVÁBÇ&&Vf˜&WVÊ∆ˆB"¬∂6Ê6V∆&∆S¢G'VW“ì≤vñÊF˜rÊFó7F6ÑWfVÁBÜRì≤&WGW&‚RÊFVfV«E&WfVÁFVB“rê¢6V∆bÊ76W'Df«6RÜf∆vvVBê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&∆Ê≤%“ríê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊFó'Gíríê¢f∆vvVB“vRÊWf«VFRÇrÇí”‚≤6ˆÁ7BR“ÊWrWfVÁBÇ&&Vf˜&WVÊ∆ˆB"¬∂6Ê6V∆&∆S¢G'VW“ì≤vñÊF˜rÊFó7F6ÑWfVÁBÜRì≤&WGW&‚RÊFVfV«E&WfVÁFVB“rê¢6V∆bÊ76W'EG'VRÜf∆vvVBê†¢FVbFW7EˆWfW'ïˆVFóEˆ÷&∑5˜FÜU˜v˜&µ˜VÁ6fVEˆÊE˜6fñÊuˆ6∆V'5ˆóBá6V∆bì†¢vR“6V∆bÁvRÇê¢Fó'Gí“∆÷&F¢vRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊFó'Gírê¢6V∆bÊ76W'Df«6RÜFó'GíÇíê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÁ&W72ávR¬#¬#ê¢6V∆bÊ76W'EG'VRÜFó'GíÇíê¢f˜"7Fñˆ‚ñ‚ÇwVÊFÚr¬w&VFÚrì†¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ß6ˆÁ6fR%“rê¢6V∆bÊ76W'Df«6RÜFó'GíÇíê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Übu∂FF÷ó3“'∂7FñˆÁ“%“ríê¢6V∆bÊ76W'EG'VRÜFó'GíÇí¬7Fñˆ‚ê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ß6ˆÁ6fR%“rê¢6V∆bÁFˆˆ¬ávR¬w6V∆V7Brê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ÷˜W6RÊ6∆ñ6≤Çß6V∆bÊBávR¬3¬#cííê¢7Ç¬7í“6V∆bÊBávR¬3¬#cê¢vRÊ÷˜W6RÊ÷˜fRá7Ç¬7íê¢vRÊ÷˜W6RÊF˜v‚Çê¢vRÊ÷˜W6RÊ÷˜fRá7Ç≤3¬7í≤#ê¢vRÊ÷˜W6RÁWÇê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊFó'Gírê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ß6ˆÁ6fR%“rê¢6V∆bÊ76W'Df«6RÜFó'GíÇíê¢vRÊ6∆ñ6≤ÇvFWFñ«3¶Ü2Ö∂FF÷ó3“&Üó7F˜'í%“í‚7V÷÷'írê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&Üó7F˜'í%“∆í'WGFˆ‚ríê¢6V∆bÊ76W'EG'VRÜFó'GíÇí¬vvˆñÊrFÚ‚ˆ∆FW"7FFRó2‚VFóBFˆÚrê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&ß6ˆÁ6fR%“rê¢vRÊWf«VFRÇv7ñÊ22”‚≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“r¬6V∆bÁ66VÊRávRíê¢6V∆bÊ76W'EG'VRÜFó'GíÇíê†¢FVbFW7Eˆˆ∆ñW%ˆ÷˜fW5ˆˆÊU˜∆6Uˆ&6∑v&EˆÊEˆf˜'v&Bá6V∆bì†¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢f˜"í¬Fˆˆ¬ñ‚VÁV÷W&FRÖ≤w&V7Br¬vV∆∆ó6Rr¬wG&ñÊv∆Ru“ì†¢6V∆bÁFˆˆ¬ávR¬Fˆˆ¬ê¢6V∆bÁ&W72ávR¬≤¢í¬ê¢ñG2“∂≈≤vñBu“f˜"¬ñ‚6V∆bÁ66VÊRávRï≤v∆ñW'2u’–¢˜&FW"“∆÷&F¢∂≈≤vñBu“f˜"¬ñ‚6V∆bÁ66VÊRávRï≤v∆ñW'2u’–¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&6≤%“ríê¢6V∆bÊ76W'DWV¬Ü˜&FW"Çí¬∂ñG5≥“¬ñG5≥%“¬ñG5≥’“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&6≤%“ríê¢6V∆bÊ76W'DWV¬Ü˜&FW"Çí¬∂ñG5≥%“¬ñG5≥“¬ñG5≥’“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&&6≤%“ríê¢6V∆bÊ76W'DWV¬Ü˜&FW"Çí¬∂ñG5≥%“¬ñG5≥“¬ñG5≥’“¬wFÜR&˜GFˆ“∆ñW"7Fó2BFÜR&˜GFˆ“rê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&g&ˆÁB%“ríê¢6V∆bÊ76W'DWV¬Ü˜&FW"Çí¬∂ñG5≥“¬ñG5≥%“¬ñG5≥’“ê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&g&ˆÁB%“ríê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“&g&ˆÁB%“ríê¢6V∆bÊ76W'DWV¬Ü˜&FW"Çí¬∂ñG5≥“¬ñG5≥“¬ñG5≥%’“¬wFÜRF˜∆ñW"7Fó2BFÜRF˜rê†¢FVbFW7EˆÂˆñ÷vU˜FÜEˆó5˜Fˆıˆ∆&vU˜FıˆG&uˆó5˜&W˜'FVEˆñÂ˜FÜU˜7FGW5ˆ∆ñÊRá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢FVbGFV◊BáÊr¬6V∆¬ì†¢7&2“vFF¶ñ÷vR˜Ês∂&6ScB¬r≤&6ScBÊ#cFVÊ6ˆFRáÊríÊFV6ˆFRÇv66ñírê¢66VÊR“7GVFñÚÁ7GVFñıˆ&∆Ê≤Çê¢66VÊU≤v∆ñW'2u““∑7GVFñÚÁ7GVFñıˆñ÷vUˆ∆ñW"á7&2¬¬¬vñ÷rr¬#Éï–¢vRÊWf«VFRÇv7ñÊ22”‚≤vóB7v$ñ÷vU7GVFñÚÊÁ&W∆6U66VÊRá2í“r¬66VÊRê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ÷˜W6RÊ6∆ñ6≤Çß6V∆bÊBávR¬¬ííê¢vRÊWf«VFRÇrÇí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"“""“rê¢vRÊWf«VFRÇv2”‚≤6ˆÁ7BR“Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷6V∆≈“"ì≤RÁf«VR“3≤RÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇ&6ÜÊvR"íí“r¬6V∆¬ê¢&ñr“7GVFñÚÁ7GVFñı˜ÊuˆVÊ6ˆFRÉ#Cí¬#CÇ¬'óFW2É#Cí¢#CÇ¢Bíê¢GFV◊BÜ&ñr¬"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬~yKæX8˛8ÛD’K∫^Kàæ8æ8~8n8˛88^8Brê¢fóG2“7GVFñÚÁ7GVFñı˜ÊuˆVÊ6ˆFRÉ#CÇ¬#CÇ¬'óFW2É#CÇ¢#CÇ¢Bíê¢GFV◊BÜfóG2¬"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚7v$ñ÷vU7GVFñÚÊÁ66VÊRÊ∆ñW'5≥“Ê6V∆¬””“"rê¢vRÁvóEˆf˜%˜Fñ÷V˜WBÉ3ê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬vW'&˜"rí¬rr¬sB’WÜ7F«íó2G&v‚rê†¢FVbFW7Eˆfñ∆W5ˆˆeˆWÜ7F«ïÛ3%ˆ÷ñ%ˆ&U˜&VEˆÊEˆˆÊUˆ'óFUˆ÷˜&Uˆó5˜&VgW6VBá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢∆ñ÷óB“3"¢#B¢#@¢vR“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤ávRê¢Êr“'óFW2Ö≥3r¬É¬sÇ¬s¬2¬¬#b¬“ê¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“&fñ∆R%“r¬v&ñrÁÊrr¬Êr≤'óFW2Ü∆ñ÷óB“Çíê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬~yKæX8˛8).ä™ﬁ8˛ãÎŒ8(8Ó8æ8)2r¬vWÜ7F«í3"÷î"ó2&VB¬ÊBFÜV‚6ÊÊ˜B&RFV6ˆFVBrê¢vRÊWf«VFRÇrÇí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"“""“rê¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“&fñ∆R%“r¬v&ñrÁÊrr¬Êr≤'óFW2Ü∆ñ÷óB“ríê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.yKæX8˛8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8B"rê¢vRÊWf«VFRÇrÇí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"“""“rê¢vRÊWf«VFRÇrÇí”‚≤Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB“""“rê¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“&fñ∆R%“r¬vV◊GíÁÊrr¬"rrê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç"6ñ÷vW7GVFñÚ"íÊFF6WBÊW'&˜"””“#"rê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬~yKæX8˛8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8Br¬v‚V◊Gífñ∆Ró2&VgW6VBvóFÇFÜR6÷Rv˜&G2rê¢66VÊU˜FWáB“7GVFñÚÊß5ˆß6ˆ‚á7GVFñÚÁ7GVFñıˆFV÷ı˜66VÊRÇíê¢FFVB“66VÊU˜FWáB≤rr¢É#“∆V‚á66VÊU˜FWáBÊVÊ6ˆFRÇwWFb”Çrííê¢6V∆bÁñÁBávR¬∆÷&F¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“&ß6ˆÊ˜V‚%“r¬w2Êß6ˆ‚r¬FFVBÊVÊ6ˆFRÇwWFb”Çrííê¢6V∆bÊ76W'DWV¬á6V∆bÊFFávR¬v∆ñW'2rí¬sÇr¬v66VÊRfñ∆RˆbWÜ7F«í#√√'óFW2ó2&VBrê¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“&ß6ˆÊ˜V‚%“r¬w2Êß6ˆ‚r¬áFFVB≤rríÊVÊ6ˆFRÇwWFb”Çríê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“$•4ÙÓ8Û#‘.K∫^Kàæ8æ8~8n8˛88^8B"rê¢Üó7F˜'í“7GVFñÚÂ7GVFñÙÜó7F˜'íá7GVFñÚÁ7GVFñıˆ&∆Ê≤Çíê¢FWáB“7GVFñÚÁ7GVFñı˜v˜&∑76U˜FWáBÜÜó7F˜'íê¢fóG2“FWáB≤rr¢Ü∆ñ÷óB“∆V‚áFWáBÊVÊ6ˆFRÇwWFb”Çrííê¢6V∆bÁñÁBávR¬∆÷&F¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“'w6˜V‚%“r¬wrÊß6ˆ‚r¬fóG2ÊVÊ6ˆFRÇwWFb”Çrííê¢6V∆bÊ76W'DWV¬á6V∆bÁ7FGW2ávRí¬u&W7F˜&VBFÜRÜó7F˜'írê¢6V∆bÁW∆ˆBávR¬u∂FF÷ó3“'w6˜V‚%“r¬wrÊß6ˆ‚r¬ÜfóG2≤rríÊVÊ6ˆFRÇwWFb”Çríê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚ÇrÇí”‚Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3◊7FGW5“"íÁFWáD6ˆÁFVÁB””“.KŸŒjZﬁ[^j€N8Û3$÷î.K∫^Kàæ8æ8~8n8˛88^8B"rê†¢FVbFW7E˜G&ñ÷÷ñÊu˜FÜUˆÜó7F˜'ïˆ6∑5ˆfó'7EˆÊE˜FÜUˆÜVFñÊuˆÊ÷W5˜FÜUˆ∆ñW"á6V∆bì†¢vR“6V∆bÁvRÜ66WC‘f«6Rê¢6V∆bÊ&∆Ê≤ávRê¢6V∆bÊ76W'DWV¬ávRÊñÊÊW%˜FWáBÇu∂FF÷ó3“'6V∆V7Fñˆ‚%“rí¬u6V∆V7B∆ñW"rê¢6V∆bÊ76W'EG'VRávRÊó5ˆ6ÜV6∂VBÇu∂FF÷ó3“&∆&V«2%“ríÊBvRÊó5ˆFó6&∆VBÇu∂FF÷ó3“&∆&V«2%“ríê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÁ&W72ávR¬#¬#ê¢6V∆bÊ76W'DWV¬ávRÊñÊÊW%˜FWáBÇu∂FF÷ó3“'6V∆V7Fñˆ‚%“rí¬~Yπæäy"rê¢6V∆bÊ76W'EG'VRávRÊó5ˆ6ÜV6∂VBÇu∂FF÷ó3“&∆&V«2%“rí¬wFÜRÁV÷&W"∆&V«2&˜Ç7Fó2Fñ6∂VBf˜"∆ñW"vóFÜ˜WB∆&V«2rê¢&Vf˜&R“vRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrê¢vRÊ6∆ñ6≤ÇvFWFñ«3¶Ü2Ö∂FF÷ó3“&Üó7F˜'í%“í‚7V÷÷'írê¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'G&ñ“%“rê¢vRÁvóEˆf˜%˜Fñ÷V˜WBÉ#ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrí¬&Vf˜&R¬vFó6÷ó76VBVW7Fñˆ‚∂VW2FÜRÜó7F˜'írê¢66WFñÊr“6V∆bÁvRÇê¢6V∆bÊ&∆Ê≤Ü66WFñÊrê¢66WFñÊrÊ6∆ñ6≤ÇvFWFñ«3¶Ü2Ö∂FF÷ó3“&Üó7F˜'í%“í‚7V÷÷'írê¢6V∆bÁñÁBÜ66WFñÊr¬∆÷&F¢66WFñÊrÊ6∆ñ6≤Çu∂FF÷ó3“'G&ñ“%“ríê¢6V∆bÊ76W'DWV¬Ü66WFñÊrÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrí¬ê†¢FVbFW7E˜FÜUˆWÜ◊∆W5ˆÊE˜FWáEˆ÷V7W&ñÊrá6V∆bì†¢ñ◊˜'Bó6óñÁvV&ˆÚ2p¢vR“6V∆bÁvRÇê¢6V∆bÁñÁBávR¬∆÷&F¢vRÊ6∆ñ6≤Çu∂FF÷ó3“'7F◊FV÷Ú%“ríê¢66VÊR“6V∆bÁ66VÊRávRê¢6V∆bÊ76W'DWV¬á66VÊR¬ß6ˆ‚Ê∆ˆG2á7GVFñÚÊß5ˆß6ˆ‚á7GVFñÚÁ7GVFñı˜7F◊ˆFV÷ı˜66VÊRÇíííê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÊÊÜó7F˜'íÊóFV◊2Ê∆VÊwFÇrí¬"ê¢F˜vÊ∆ˆB¬FF“6V∆bÊF˜vÊ∆ˆBávR¬u∂FF÷ó3“'7fr%“rê¢6V∆bÊ76W'EG'VRá6V∆bÁ6÷RÜFFÊFV6ˆFRÇwWFb”Çrí¬7GVFñÚÁ7GVFñı˜7frá7GVFñÚÁ7GVFñı˜7F◊ˆFV÷ı˜66VÊRÇíííê¢2w&VBFWáBó2÷V7W&VBvóFÇFÜRñÁ7F∆∆VBfˆÁG2ñ‚FÜRvRÊBvóFÇ‚W7Fñ÷FRñ‚óFÜˆ„¢&˜FÇfóBFÜR&˜Ä¢∆ñW"“≤¢ß7GVFñÚÁ7GVFñı˜FWáEˆ∆ñW"ÇvfW'í∆ˆÊr∆ñÊRˆb˜&FñÊ'ív˜&G2FÜB6Ü˜V∆Bw&r¬wBr¬¬¬w&’G'VRí¬wrs¢#¬vfˆÁE6ó¶Rs¢#G–¢vRÊWf«VFRÇrÇí”‚7v$ñ÷vU7GVFñÚÁW6T6Áf4÷WG&ñ72áG'VRírê¢∆ñÊW2“vRÊWf«VFRÇv¬”‚7v$ñ÷vU7GVFñÚÁFWáD∆ñ˜WBÜ¬ï≥“r¬∆ñW"ê¢6V∆bÊ76W'Dw&VFW"Ü∆V‚Ü∆ñÊW2í¬ê¢6V∆bÊ76W'DWV¬ÇrrÊ¶ˆñ‚Ü∆ñÊW2íÁ&W∆6RÇrr¬rrí¬∆ñW%≤wFWáBu“Á&W∆6RÇrr¬rríê¢6V∆bÊ76W'EG'VRÜ∆¬ávRÊWf«VFRÇrÖ∑B¬≈“í”‚7v$ñ÷vU7GVFñÚÊ÷V7W&UFWáBáB¬¬ír¬∂∆ñÊR¬∆ñW%“í√“#f˜"∆ñÊRñ‚∆ñÊW2íê†¢FVbFW7E˜FÜU˜vUˆfóG5ˆ˜ÜˆÊRá6V∆bì†¢vR“6V∆bÁvRá≤wvñGFÇs¢3#¬vÜVñváBs¢s“ê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇrí¬3#ê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇt÷FÇÊ÷ÇÇ‚‚Â≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Ç"6ñ÷vW7GVFñÚ£¶Ê˜Bá7frì¶Ê˜Bá7fr¢í"ï“Ê÷ÜR”‚RÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁ&ñváBíírí¬3#„Rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvvWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷&ˆ&E“"ííÁF˜V6Ñ7Fñˆ‚rí¬w‚◊írê¢6V∆bÁFˆˆ¬ávR¬w&V7Brê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇvvWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Ç%∂FF÷ó3÷&ˆ&E“"ííÁF˜V6Ñ7Fñˆ‚rí¬vÊˆÊRr¬w∆6ñÊrÊVVG2FÜRF˜V6Çf˜"óG6V∆brê††¶6∆72vñd˜&FW%ˆñÁFW$'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""&vñeˆ÷∂W%ˆFˆ7V÷VÁBÇ3#cíñFV"íñ‚FÜó2VÊvñÊRÖ5t%Ù%$ıu4U"íˆ‚ÜˆÊRÉ3ìÉÉCB¬F2íÊB2ÉCCÉì¬∂Wó2ì¢&WfW'6RÊ@¢ñÊwˆÊr&V˜&FW"FÜRñ6∂VBñ÷vW2¬ÊBˆÊRˆñÁFW"˜fW&∆í(	B&W6WB'&˜r¬6∆∆˜WBvóFÇv˜&G2¬fñÊvW"V÷ˆ¶í˜"FÜRfó6óF˜"w0¢˜v‚ñ7GW&R(	B∆ÊG2vóFÇóG2Ü˜G7˜Bˆ‚ÇR¬íRˆbWfW'íg&÷R‚ñ∆∆˜rFV6ˆFW2vÜBFÜRvR÷FR‚"" †¢4ÙƒıU%2“≤ÉìÇ¬C¬Cí¬ÉCb¬#R¬Sí¬É#¬¬ì"ï–†¢FVbFW7Eˆ˜&FW%ˆÊE˜ˆñÁFW%ˆ˜fW&∆ï˜&V6Ö˜FÜUˆvñeˆEˆ&˜FÖ˜6ó¶W2á6V∆bì†¢ñ◊˜'Bñ¢ñ◊˜'BFV◊fñ∆P¢g&ˆ“î¬ñ◊˜'Bñ÷vR¬ñ÷vU6WVVÊ6P¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'Bvñeˆ÷∂W%ˆFˆ7V÷VÁ@¢ÊV"“∆÷&FóÜV¬¬&v"¬Fˆ∆W&Ê6S”C¢7V“Ü'2Ü“"íf˜"¬"ñ‚¶óáóÜV¬¬&v"íí¬Fˆ∆W&Ê6R2Ê˜¢Ss3¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2F◊¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢Êw2“µ–¢f˜"Ê÷R¬6ˆ∆˜W"ñ‚¶óÇÇw&VBr¬vw&VV‚r¬v&«VRrí¬6V∆b‰4ÙƒıU%2ì†¢ñ÷vRÊÊWrÇu$t"r¬É3#¬#Cí¬6ˆ∆˜W"íÁ6fRÖFÇáF◊¬bw∂Ê÷W“ÁÊrríê¢Êw2ÊVÊBá7G"ÖFÇáF◊¬bw∂Ê÷W“ÁÊrrííê¢ñ÷vRÊÊWrÇu$t"r¬É3¬3í¬É#SR¬¬#SRííÁ6fRÖFÇáF◊¬v˜v‚ÁÊrríê¢˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜vW2á≤vvñbÊáF÷¬s¢vñeˆ÷∂W%ˆFˆ7V÷VÁBÇó“íê¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"fñWw˜'B¬F˜V6Çñ‚Çá≤wvñGFÇs¢3ì¬vÜVñváBs¢ÉCG“¬G'VRí¬á≤wvñGFÇs¢CC¬vÜVñváBs¢ì“¬f«6Ríì†¢vóFÇ6V∆bÁ7V%FW7BáfñWw˜'C◊fñWw˜'Bì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊fñWw˜'B¬Ü5˜F˜V6É◊F˜V6Çê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢vRÁ6WEˆñÁWEˆfñ∆W2Çr6vñb÷fñ∆W2r¬Êw2ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb◊6ó¶Rr¬s3#É#Crê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb÷FV∆ír¬s#rê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“ñÊÊW%vñGFÇrí¬ê†¢FVb÷∂RÜ˜&FW"¬ˆñÁFW"¬É”S¬ì”S¬∆&V√‘ÊˆÊR¬Ê÷VC‘f«6Rì†¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb÷˜&FW"r¬˜&FW"ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb◊ˆñÁFW"r¬ˆñÁFW"ê¢vRÊfñ∆¬Çr6vñb◊ˆñÁFW"◊Çr¬7G"áÇíê¢vRÊfñ∆¬Çr6vñb◊ˆñÁFW"◊ír¬7G"áííê¢ñb∆&V¬ó2Ê˜BÊˆÊS†¢vRÊfñ∆¬Çr6vñb◊ˆñÁFW"÷∆&V¬r¬∆&V¬ê¢vRÁ6WEˆ6ÜV6∂VBÇr6vñb÷Ê÷W2r¬Ê÷VBê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr6vñb◊7FGW2ríÁFWáD6ˆÁFVÁB“rr"ê¢ñbF˜V6É†¢vRÊ∆ˆ6F˜"Çr6vñb÷÷∂RríÁFÇê¢V«6S†¢vRÊ∆ˆ6F˜"Çr6vñb÷÷∂RríÊfˆ7W2Çê¢vRÊ∂Wñ&ˆ&BÁ&W72ÇtVÁFW"rê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊7FGW2rííÁFıˆ6ˆÁFñÂ˜FWáBÇ~)»R>iÈ¢rê¢FF“&6ScBÊ#cFFV6ˆFRávRÊWf«VFRÇ""&7ñÊ2Çí”‚≤6ˆÁ7B"“vóBfWF6ÇÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr6vñb◊&WfñWrríÁ7&2ì∞¢6ˆÁ7B"“ÊWrVñÁCÑ'&íÜvóB"Ê'&î'VffW"Çíì≤∆WB2“rs≤f˜"Ü6ˆÁ7B2ˆb"í2≥“7G&ñÊrÊg&ˆ‘6Ü$6ˆFRÜ2ì≤&WGW&‚'Fˆá2í“"""íê¢ñ÷vR“ñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜFFíê¢6V∆bÊ76W'DWV¬Üñ÷vRÁ6ó¶R¬É3#¬#s"ñbÊ÷VBV«6R#Cíê¢&WGW&‚∂g&÷RÊ6ˆÁfW'BÇu$t"ríf˜"g&÷Rñ‚ñ÷vU6WVVÊ6R‰óFW&F˜"Üñ÷vRï–†¢FVb6ˆ∆˜W'2Üg&÷W2¬C“É3¬##íì†¢&WGW&‚∂ÊWáBÜíf˜"í¬2ñ‚VÁV÷W&FRá6V∆b‰4ÙƒıU%2íñbÊV"ÜbÊvWGóÜV¬ÜBí¬2ííf˜"bñ‚g&÷W5–†¢g&÷W2“÷∂RÇw&WfW'6Rr¬vÊˆÊRrê¢6V∆bÊ76W'DWV¬Ü6ˆ∆˜W'2Üg&÷W2í¬≥"¬¬“í2)x&6∑v&G0¢6V∆bÊ76W'EG'VRÜ∆¬ÜÊV"ÜbÊvWGóÜV¬ÇÉÉ¬cíí¬6V∆b‰4ÙƒıU%5∂ï“íf˜"b¬íñ‚¶óÜg&÷W2¬≥"¬¬“ííí2ÊÚˆñÁFW ¢g&÷W2“÷∂RÇwñÊwˆÊrr¬v'&˜rr¬#R¬#Rê¢6V∆bÊ76W'DWV¬Ü6ˆ∆˜W'2Üg&÷W2í¬≥¬¬"¬“í2	˘HFÜW&RÊB&6∞¢f˜"g&÷Rñ‚g&÷W3¢2FÜR'&˜rw2Fóˆ‚ÉÉ¬cíñ‚WfW'íg&÷P¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷RÊvWGóÜV¬ÇÉìB¬sBíí¬É#SR¬¬íí¬g&÷RÊvWGóÜV¬ÇÉìB¬sBííê¢6V∆bÊ76W'Df«6RÜÊV"Üg&÷RÊvWGóÜV¬ÇÉsb¬Sbíí¬É#SR¬¬ííê¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷RÊvWGóÜV¬ÇÉb¬sbíí¬6V∆b‰4ÙƒıU%5∂6ˆ∆˜W'2Ö∂g&÷U“ï≥’“íí26óáFÇˆbFÜRñ7GW&RF∆¬¬ÊÚ÷˜&P¢g&÷W2“÷∂RÇvf˜'v&Br¬v6∆∆˜WBr¬#¬É¬∆&V√“~8>8>8).8+˛88>89~8~8n8“rê¢6V∆bÊ76W'DWV¬Ü6ˆ∆˜W'2Üg&÷W2¬É3¬#íí¬≥¬¬%“ê¢f˜"g&÷Rñ‚g&÷W3¢2FÜR6∆∆˜WBw2Fñ¬Fóˆ‚ÉcB¬ì"í¬óG2&˜Ç&˜fR&ñváB¿¢f˜"7˜Bñ‚ÇÉs¬SÇí¬És¬SÇíì¢22vñFR2óG2v˜&G0¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷RÊvWGóÜV¬á7˜Bí¬É3Ç¬S¬Sbíí¬á7˜B¬g&÷RÊvWGóÜV¬á7˜Bííê¢6V∆bÊ76W'Df«6RÜÊV"Üg&÷RÊvWGóÜV¬ÇÉc¬SÇíí¬É3Ç¬S¬Sbííê¢6V∆bÊ76W'Df«6RÜÊV"Üg&÷RÊvWGóÜV¬ÇÉì¬SÇíí¬É3Ç¬S¬Sbííê¢f˜'v&B¬&6∑v&B“÷∂RÇvf˜'v&Br¬vÊˆÊRr¬Ê÷VC’G'VRí¬÷∂RÇw&WfW'6Rr¬vÊˆÊRr¬Ê÷VC’G'VRê¢6Fñˆ‚“∆÷&Fg&÷S¢g&÷RÊ7&˜ÇÉ¬¬3#¬3"ííÁFˆ'óFW2Çí2Ê˜¢Ss3¢6V∆bÊ76W'DWV¬Ü6Fñˆ‚Ü&6∑v&E≥“í¬6Fñˆ‚Üf˜'v&E≥%“íí2V6Ç6Fñˆ‚Ê÷W2óG2˜v‚ñ7GW&R‚‚‡¢6V∆bÊ76W'DÊ˜DWV¬Ü6Fñˆ‚Ü&6∑v&E≥“í¬6Fñˆ‚Üf˜'v&E≥“íí2‚‚‚ñ‚FÜRÊWr˜&FW"Fˆ¢g&÷W2“÷∂RÇvf˜'v&Br¬vfñÊvW"r¬sR¬Sê¢&˜Ç“∂g&÷W5≥“ÊvWGóÜV¬ÇáÇ¬íííf˜"Çñ‚&ÊvRÉ#3b¬#sbíf˜"íñ‚&ÊvRÉ#¬cï–¢6V∆bÊ76W'Dw&VFW"á7V“ÜÊ˜BÊV"á¬6V∆b‰4ÙƒıU%5≥“íf˜"ñ‚&˜Çí¬#í26ˆ÷WFÜñÊrG&v‚BFÜRÜ˜G7˜BÜV÷ˆ¶í˜"f∆∆&6≤ê¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷W5≥“ÊvWGóÜV¬ÇÉC¬#íí¬6V∆b‰4ÙƒıU%5≥“íê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb◊ˆñÁFW"r¬v7W7Fˆ“rê¢vRÊ∆ˆ6F˜"Çr6vñb÷÷∂RríÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊7FGW2rííÁFıˆÜfU˜FWáBÇ	˘k¬h»~8~zKÆ8ûyKæX8˛8).òé8)>8~8˛88^8Brí2	˘k¬ÊVVG2ñ7GW&Rfó'7@¢vRÁ6WEˆñÁWEˆfñ∆W2Çr6vñb◊ˆñÁFW"÷fñ∆Rr¬7G"ÖFÇáF◊¬v˜v‚ÁÊrrííê¢g&÷W2“÷∂RÇvf˜'v&Br¬v7W7Fˆ“r¬S¬Sê¢f˜"g&÷R¬6ˆ∆˜W"ñ‚¶óÜg&÷W2¬6V∆b‰4ÙƒıU%2ì¢2FÜRfó6óF˜"w2ñ7GW&R¬F˜∆VgBˆ‚FÜR6VÁG&P¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷RÊvWGóÜV¬ÇÉsR¬3Ríí¬É#SR¬¬#SRíí¬g&÷RÊvWGóÜV¬ÇÉsR¬3Rííê¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷RÊvWGóÜV¬ÇÉSR¬Ríí¬6ˆ∆˜W"íê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆ˜ˆñÁFW%ˆ76WEˆ6ˆ÷W5ˆg&ˆ’ˆ˜&W6WE˜7fuˆñ÷vUˆ˜%˜FWáEˆÊE˜6ó5˜vÜEˆó5˜w&ˆÊrá6V∆bì†¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'Bvñe˜&V6˜&FW%ˆFˆ7V÷VÁ@¢˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜vW2á≤w&V2ÊáF÷¬s¢vñe˜&V6˜&FW%ˆFˆ7V÷VÁBÇó“íê¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRÇê¢vRÊv˜FÚÜ˜&ñvñ‚≤r˜&V2ÊáF÷¬rê¢v˜B“vRÊWf«VFRÇ""&7ñÊ2Çí”‚∞¢6ˆÁ7Br“Vîvñb¬W'&˜"“7ñÊ2b”‚≤G'í≤vóBbÇì≤&WGW&‚ÁV∆¬“6F6ÇÜRí≤&WGW&‚RÊ÷W76vR“”∞¢6ˆÁ7B7fr“vóBrÁˆñÁFW$76WBá∑7fs¢s«7frÜ÷∆Á3“&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7fr"vñGFÉ“##"ÜVñváC“##„«&V7BvñGFÉ“##"ÜVñváC“#"fñ∆√“'&VB"Û„¬˜7fs‚r¬6ó¶S¢3“ì∞¢6ˆÁ7BFWáB“vóBrÁˆñÁFW$76WBá∑FWáC¢w“ì∞¢6ˆÁ7B2“ˆ&¶V7BÊ76ñv‚ÜFˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv6Áf2rí¬∑vñGFÉ¢B¬ÜVñváC¢G“ì∞¢6ˆÁ7B∆ñ‚“vóBrÁˆñÁFW$76WBá∂ñ÷vS¢2¬Ü˜G7˜C¢≥„R¬„U“¬É¢¬ì¢“ì∞¢6ˆÁ7B˜v‚“vóBrÁˆñÁFW$76WBá∑&W6WC¢v'&˜rr¬Ü˜G7˜C¢≥¬◊“í¬&&R“vóBrÁˆñÁFW$76WBá∑FWáC¢wÇw“ì∞¢6ˆÁ7B&VB“s«7frÜ÷∆Á3“&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7fr"vñGFÉ“##"ÜVñváC“##„«&V7BvñGFÉ“##"ÜVñváC“#"fñ∆√“"6c"Û„¬˜7fs‚s∞¢6ˆÁ7BB“ÜB¬Ç¬íí”‚'&íÊg&ˆ“ÜBÊFFÁ6∆ñ6RÇáí¢BÁvñGFÇ≤Çí¢B¬áí¢BÁvñGFÇ≤Çí¢B≤2ííÊ¶ˆñ‚Çì∞¢6ˆÁ7B6÷∆¬“ÊWrr‰6ˆ◊˜6W"á∑vñGFÉ¢C¬ÜVñváC¢#¬6Fñˆ„¢“ì≤ÚÚGÉBñ7GW&R6óG2BÉÇ¬Çì¢˜Ç¬˜í6˜VÁ@¢6ˆÁ7B&ñváB“6÷∆¬Êg&÷RÜ2¬∑ˆñÁFW#¢vóBrÁˆñÁFW$76WBá∑7fs¢&VB¬6ó¶S¢¬Ü˜G7˜C¢≥¬◊“ó“ì∞¢6ˆÁ7BvñFR“6÷∆¬Êg&÷RÜ2¬∑ˆñÁFW#¢vóBrÁˆñÁFW$76WBá∑7fs¢&VB¬6ó¶S¢b¬É¢¬ì¢“ó“ì∞¢6ˆÁ7B6FñˆÊVB“ÊWrr‰6ˆ◊˜6W"á∑vñGFÉ¢C¬ÜVñváC¢#¬6Fñˆ„¢“ì∞¢6ˆÁ7B6∆óVB“6FñˆÊVBÊg&÷RÜ2¬∑ˆñÁFW#¢vóBrÁˆñÁFW$76WBá∑7fs¢&VB¬6ó¶S¢#¬Ü˜G7˜C¢≥¬“¬É¢¬ì¢“ó“ì∞¢6ˆÁ7BóÜV«2“∂∆VgC¢Bá&ñváB¬"¬Rí¬&WñˆÊC¢Bá&ñváB¬#R¬Rí¬vñFS¢BávñFR¬#r¬íí¬6Fñˆ„¢BÜ6∆óVB¬#¬Ró”∞¢6ˆÁ7B&∆ˆ"“vóBrÁˆñÁFW$76WBá∂ñ÷vS¢vóBÊWr&ˆ÷ó6Rá"”‚2ÁFÙ&∆ˆ"á"íó“ì∞¢6ˆÁ7Bvñ‚“vóBrÁˆñÁFW$76WBá∆ñ‚ì∞¢6ˆÁ7BfñÊvW"“vóBrÁˆñÁFW$76WBÇvfñÊvW"rì∞¢6ˆÁ7B6∆∆˜WG2“≤ÜvóBrÁˆñÁFW$76WBÇv6∆∆˜WBrííÊñ÷vRÁvñGFÇ¬ÜvóBrÁˆñÁFW$76WBá∑&W6WC¢v6∆∆˜WBr¬∆&V√¢s¬b'Çw“ííÊñ÷vRÁvñGFÖ”∞¢6ˆÁ7B&V2“ÊWrrÂ&V6˜&FW"á∑vñGFÉ¢C¬ÜVñváC¢#¬6Fñˆ„¢“ì∞¢6ˆÁ7BÊr“2ÁFÙFFU$¬Çvñ÷vR˜ÊrríÁ7∆óBÇr¬rï≥”∞¢vóB&V2ÊFBÖ∑∑Êr¬ˆñÁFW#¢∑7fs¢s«7frÜ÷∆Á3“&áGG¢Ú˜wwrÁs2Ê˜&rÛ#˜7fr"vñGFÉ“#Ç"ÜVñváC“#Ç#„«&V7BvñGFÉ“#Ç"ÜVñváC“#Ç"fñ∆√“"3b"Û„¬˜7fs‚r¬6ó¶S¢Ç¬É¢„R¬ì¢„W◊’“ì∞¢6ˆÁ7B6ˆ◊“&V2Ê6ˆ◊˜6W"Êg&÷RÜ2¬∑ˆñÁFW#¢7fw“ì∞¢&WGW&‚∑7fs¢∑7frÊñ÷vRÁvñGFÇ¬7frÁFWáB¬7frÁ6ó¶R¬7frÊÜ˜G7˜B¬7frÁÇ¬7frÁï“¬FWáC¢FWáBÁFWáB¬∆ñ„¢∑∆ñ‚Êñ÷vR””“2¬∆ñ‚ÊÜ˜G7˜B¬∆ñ‚ÁÇ¬∆ñ‚Áï“¿¢&∆ˆ#¢&∆ˆ"Êñ÷vRñÁ7FÊ6Vˆbñ÷vT&óF÷¬vñ„¢vñ‚Êñ÷vR””“2¬fñÊvW#¢∂fñÊvW"ÁFWáB¬fñÊvW"ÊÜ˜G7˜B¬fñÊvW"Êñ÷vU“¿¢7F˜&VC¢&V2ÊVÊ6ˆFW"Êg&÷W2Ê∆VÊwFÇ¬vñFS¢6ˆ◊ÁvñGFÇ¬6∆∆˜WG2¬óÜV«2¬˜v„¢˜v‚ÊÜ˜G7˜B¬&&S¢∂&&RÁ6ó¶R¬&&RÁFWáE“¿¢˜&FW'3¢∂vóBW'&˜"ÇÇí”‚rÊg&÷T˜&FW"Ç”íí¬vóBW'&˜"ÇÇí”‚rÊg&÷T˜&FW"É"¬wÇríí¬rÊg&÷T˜&FW"É2¬wñÊwˆÊrrï“¿¢W'&˜'3¢∂vóBW'&˜"ÇÇí”‚rÁˆñÁFW$76WBÇv∆6W"ríí¬vóBW'&˜"ÇÇí”‚rÁˆñÁFW$76WBá∑“íí¬vóBW'&˜"ÇÇí”‚rÁˆñÁFW$76WBá∑FWáC¢rw“íí¬vóBW'&˜"ÇÇí”‚rÁˆñÁFW$76WBá∑7fs¢vÊ˜B7frw“íï◊”∞¢“"""ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê¢6V∆bÊ76W'DWV¬Üv˜E≤w7fru“¬≥#¬rr¬3¬≥¬“¬„R¬„U“ê¢6V∆bÊ76W'DWV¬ÇÜv˜E≤wFWáBu“¬v˜E≤w∆ñ‚u“¬v˜E≤v&∆ˆ"u“¬v˜E≤vvñ‚u“í¬Çsrr¬µG'VR¬≥„R¬„U“¬¬“¬G'VR¬G'VRíê¢6V∆bÊ76W'DWV¬ÇÜv˜E≤v˜v‚u“¬v˜E≤v&&Ru“í¬Ö≥¬“¬≥CÇ¬wÇu“íí2&W6WBw2Ü˜G7˜B6‚&R÷˜fVC≤CÇÇ'íFVfV«@¢6V∆bÊ76W'DWV¬Üv˜E≤wóÜV«2u’≤v∆VgBu“¬s#SR√√rí2Ü˜G7˜B≥¬”¢G&v‚∆VgBˆbÉ#¬í‚‚‡¢6V∆bÊ76W'DÊ˜DWV¬Üv˜E≤wóÜV«2u’≤v&WñˆÊBu“¬s#SR√√rí2‚‚‚Ê˜B&ñváBˆbó@¢6V∆bÊ76W'DWV¬Üv˜E≤wóÜV«2u’≤wvñFRu“¬s#SR√√rí2#ÉBbÇF∆¬ó2"ÇvñFR¬g&ˆ“ÉÇ¬Çê¢6V∆bÊ76W'DÊ˜DWV¬Üv˜E≤wóÜV«2u’≤v6Fñˆ‚u“¬s#SR√√rí2óBÊWfW"6˜fW'2FÜR6Fñˆ‡¢6V∆bÊ76W'DWV¬Üv˜E≤vfñÊvW"u“¬≤	˘br¬≥„B¬“¬ÊˆÊU“ê¢6V∆bÊ76W'DWV¬ÇÜv˜E≤w7F˜&VBu“¬v˜E≤wvñFRu“¬v˜E≤v6∆∆˜WG2u“í¬É¬C¬≥cB¬ìe“íí2W66VBv˜&G27Fñ∆¬∆ˆBÊB6ó¶RFÜR&˜Ä¢6V∆bÊ76W'DWV¬Üv˜E≤v˜&FW'2u“¬≤vg&÷T˜&FW"ÊVVG2g&÷R6˜VÁBr¬wVÊ∂Ê˜v‚g&÷R˜&FW#¢Çr¬≥¬¬"¬’“ê¢6V∆bÊ76W'DWV¬Üv˜E≤vW'&˜'2u“¬≤wVÊ∂Ê˜v‚ˆñÁFW"&W6WC¢∆6W"r¬vˆñÁFW"ÊVVG2‚ñ÷vR¬‚5dr¬FWáB˜"&W6WBr¬vˆñÁFW"ÊVVG2‚ñ÷vR¬‚5dr¬FWáB˜"&W6WBr¬wFÜRˆñÁFW"5drFñBÊ˜B∆ˆBu“ê††¶6∆72vñd'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢""&vñbÊß2ñ‚FÜó2VÊvñÊRÖ5t%Ù%$ıu4U"ì¢FÜR'&˜w6W"FV6ˆFW2¬fóG2¬6FñˆÁ2¬F6ÜW2ÊB¶ˆˆ◊267&VVÁ6Ü˜G2ˆ‚6Áf2¿¢FÜRVÊ6ˆFW"w&óFW2ˆÊRtîcÉñ¬ÊB&˜FÇFÜó2'&˜w6W"ÊBñ∆∆˜rÜ‚ñÊFWVÊFVÁBFV6ˆFW"í&VBóB&6≤‚"" †¢FVbFW7Eˆvñeˆ÷∂W%ˆñ◊˜'G5ˆ6ˆ◊˜6óFVEˆg&÷W5˜vóFÖ˜FÜVó%ˆ˜vÂˆGW&FñˆÁ2á6V∆bì†¢ñ◊˜'Bñ¢g&ˆ“î¬ñ◊˜'Bñ÷vR¬ñ÷vTG&p¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'Bvñeˆ÷∂W%ˆFˆ7V÷VÁ@†¢6˜W&6R“µ–¢f˜"6ˆ∆˜"¬&V7Bñ‚ÇÇ'&VB"¬É¬¬R¬Ríí¬Ç&w&VV‚"¬ÉB¬B¬r¬ríí¬Ç&&«VR"¬ÉÇ¬Ç¬¬ííì†¢ñ÷vR“ñ÷vRÊÊWrÇ%$t$"¬Éb¬bí¬É¬¬¬íê¢ñ÷vTG&r‰G&rÜñ÷vRíÁ&V7FÊv∆Rá&V7B¬fñ∆√÷6ˆ∆˜"ê¢6˜W&6RÊVÊBÜñ÷vRê¢&r“ñÚ‰'óFW4îÚÇê¢6˜W&6U≥“Á6fRá&r¬f˜&÷C“$tîb"¬6fUˆ∆√’G'VR¬VÊEˆñ÷vW3◊6˜W&6U≥•“¿¢GW&Fñˆ„’≥¬#S¬C“¬Fó7˜6√’≥¬2¬%“¬∆ˆ˜”¬˜Fñ÷ó¶S’G'VRê¢7Fñ∆¬“ñÚ‰'óFW4îÚÇê¢ñ÷vRÊÊWrÇ%$t""¬Éb¬bí¬&&∆6≤"íÁ6fRá7Fñ∆¬¬f˜&÷C“%‰r"ê¢WáV7FVB“µ–¢vóFÇñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚá&rÊvWGf«VRÇííí2ñ÷vS†¢f˜"ñÊFWÇñ‚&ÊvRÜñ÷vRÊÂˆg&÷W2ì†¢ñ÷vRÁ6VV≤ÜñÊFWÇê¢WáV7FVBÊVÊBÜñ÷vRÊ6ˆÁfW'BÇ%$t$"íê¢6V∆bÊ76W'DWV¬Ü∆V‚ÜWáV7FVBí¬2ê¢WáV7FVBÊVÊBÑñ÷vRÊÊWrÇ%$t$"¬Éb¬bí¬&&∆6≤"íê¢GW&FñˆÁ2“≥¬#S¬C¬#–¢&VÊFW&VB“µ–¢f˜"ñ÷vRñ‚WáV7FVC†¢&r“ñ÷vRÊÊWrÇ%$t$"¬É3#¬#Cí¬"6V6Vfc"ê¢&rÊ«Üˆ6ˆ◊˜6óFRÜñ÷vR¬ÉS"¬"íê¢&VÊFW&VBÊVÊBÜ&rÊ6ˆÁfW'BÇ%$t""íÁFˆ'óFW2Çíê†¢˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜vW2á≤&vñbÊáF÷¬#¢vñeˆ÷∂W%ˆFˆ7V÷VÁBÇó“íê¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢É“ê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆvñbÊáF÷¬"ê¢7W˜'FVB“vRÊWf«VFRÇ&7ñÊ2Çí”‚GóVˆbñ÷vTFV6ˆFW"””“vgVÊ7Fñˆ‚rbbvóBñ÷vTFV6ˆFW"Êó5GóU7W˜'FVBÇvñ÷vRˆvñbrí"ê¢vRÁ6WEˆñÁWEˆfñ∆W2Ç"6vñb÷fñ∆W2"¬∞¢≤&Ê÷R#¢&6∆óÊvñb"¬&÷ñ÷UGóR#¢&ñ÷vRˆvñb"¬&'VffW"#¢&rÊvWGf«VRÇó“¿¢≤&Ê÷R#¢'7Fñ∆¬ÁÊr"¬&÷ñ÷UGóR#¢&ñ÷vR˜Êr"¬&'VffW"#¢7Fñ∆¬ÊvWGf«VRÇó’“ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6vñb◊6ó¶R"¬#3#É#C"ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6vñb÷FV∆í"¬##"ê¢ñb'&˜w6W"Ê'&˜w6W%˜GóRÊÊ÷R”“&6á&ˆ÷óV“#†¢6V∆bÊ76W'EG'VRá7W˜'FVB¬$6á&ˆ÷óV“6V7W&R÷6ˆÁFWáBtîbFV6ˆFW"&WVó&VBf˜"FÜó2&Vw&W76ñˆ‚"ê¢ñb7W˜'FVC†¢f˜"˜&FW"¬ñÊFñ6W2ñ‚ÇÇ&f˜'v&B"¬≥¬¬"¬5“í¬Ç'&WfW'6R"¬≥2¬"¬¬“í¿¢Ç'ñÊwˆÊr"¬≥¬¬"¬2¬"¬“íì†¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6vñb÷˜&FW""¬˜&FW"ê¢vRÊ∆ˆ6F˜"Ç"6vñb÷÷∂R"íÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6vñb◊7FGW2"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ.)»R.iÈ¢+r	¯È‚B"ê¢FF“&6ScBÊ#cFFV6ˆFRávRÊWf«VFRÇ""&7ñÊ2Çí”‚∞¢6ˆÁ7B#÷vóBfWF6ÇÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr6vñb◊&WfñWrríÁ7&2ì∞¢6ˆÁ7B#÷ÊWrVñÁCÑ'&íÜvóB"Ê'&î'VffW"Çíì∂∆WB3“rs∂f˜"Ü6ˆÁ7B2ˆb"ó2≥’7G&ñÊrÊg&ˆ‘6Ü$6ˆFRÜ2ì∞¢&WGW&‚'Fˆá2ì∞¢“"""íê¢vóFÇñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜFFíí2˜WGWC†¢6V∆bÊ76W'DWV¬Ü˜WGWBÊÂˆg&÷W2¬∆V‚ÜñÊFñ6W2íê¢f˜"≤¬ñÊFWÇñ‚VÁV÷W&FRÜñÊFñ6W2ì†¢˜WGWBÁ6VV≤Ü≤ê¢6V∆bÊ76W'DWV¬Ü˜WGWBÊñÊfı≤&GW&Fñˆ‚%“¬GW&FñˆÁ5∂ñÊFWÖ“ê¢6V∆bÊ76W'DWV¬Ü˜WGWBÊ6ˆÁfW'BÇ%$t""íÁFˆ'óFW2Çí¬&VÊFW&VE∂ñÊFWÖ“ê¢vRÊWf«VFRÇ'vñÊF˜r‰ñ÷vTFV6ˆFW"“VÊFVfñÊVB"ê¢vRÊ∆ˆ6F˜"Ç"6vñb÷÷∂R"íÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6vñb◊7FGW2"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ$tîbg&÷RFV6ˆFñÊró2Ê˜B7W˜'FVB"ê¢WáV7BávRÊ∆ˆ6F˜"Ç"6vñb◊&WfñWr"ííÁFıˆ&UˆÜñFFV‚Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6vñb◊6fR"ííÁFıˆ&UˆÜñFFV‚Çê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7Eˆvñeˆ÷∂W%˜&VF&∆Uˆ∆&V«5ˆfóEˆÊEˆ6ˆÁG&ˆ≈ˆÊFófUˆ˜WGWBá6V∆bì†¢""%FÜR∆&V∆∆VBf&ñÁB6Ü&W2FÜR7GV¬'&˜w6W"VÊ6ˆFW"¬ñÊ6«VFñÊróG2˜&ñvñÊ¬6fR∆ñÊ≤‚"" ¢ñ◊˜'Bñ¢g&ˆ“î¬ñ◊˜'Bñ÷vR¬ñ÷vU6WVVÊ6P¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'Bvñeˆ÷∂W%ˆFˆ7V÷VÁ@¢FF“µ–¢f˜"Ê÷R¬6ˆ∆˜W"ñ‚ÇÇ'&VBÁÊr"¬'&VB"í¬Ç&&«VRÁÊr"¬&&«VR"íì†¢ñ7GW&R“ñÚ‰'óFW4îÚÇì≤ñ÷vRÊÊWrÇ%$t""¬Éb¬bí¬6ˆ∆˜W"íÁ6fRáñ7GW&R¬f˜&÷C“%‰r"ê¢FFÊVÊBá≤&Ê÷R#¢Ê÷R¬&÷ñ÷UGóR#¢&ñ÷vR˜Êr"¬&'VffW"#¢ñ7GW&RÊvWGf«VRÇó“ê¢˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜vW2á≤&6∆76ñ2ÊáF÷¬#¢vñeˆ÷∂W%ˆFˆ7V÷VÁBÇí¬'FWáBÊáF÷¬#¢vñeˆ÷∂W%ˆFˆ7V÷VÁBáFWáEˆ∆&V«3’G'VRó“íê¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢f˜"FÜV÷Rñ‚Ç&∆ñváB"¬&F&≤"ì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇ¬FÜV÷S◊FÜV÷Rì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢sc“¬6ˆ∆˜%˜66ÜV÷S◊FÜV÷Rê¢˜WGWG2“µ–¢f˜"f&ñÁBñ‚Ç&6∆76ñ2"¬'FWáB"ì†¢vRÊv˜FÚÜ˜&ñvñ‚≤"Ú"≤f&ñÁB≤"ÊáF÷¬"ê¢ñbf&ñÁB”“'FWáB#†¢f˜"Ê÷R¬6ˆÁG&ˆ¬¬&ˆ∆Rñ‚ÇÇ/	˘98+^8*N8+¢"¬'6ó¶R"¬&6ˆ÷&ˆ&˜Ç"í¬Ç.(˚ôi>ô©B"¬&FV∆í"¬&6ˆ÷&ˆ&˜Ç"í¬Ç/	˘HXhﬁyI˛öb"¬&˜&FW""¬&6ˆ÷&ˆ&˜Ç"í¬Ç/	˘b89ﬁ8*N8;>8+Ú"¬'ˆñÁFW""¬&6ˆ÷&ˆ&˜Ç"í¬Ç%ÇjäÆKÿﬁ{⁄‚R"¬'ˆñÁFW"◊Ç"¬'7ñÊ'WGFˆ‚"í¬Ç%í{änKÿﬁ{⁄‚R"¬'ˆñÁFW"◊í"¬'7ñÊ'WGFˆ‚"í¬Ç/	˘*¬Yû8ﬁX{Æ8r"¬'ˆñÁFW"÷∆&V¬"¬'FWáF&˜Ç"íì†¢6V∆bÊ76W'DWV¬ávRÊvWEˆ'ï˜&ˆ∆Rá&ˆ∆R¬Ê÷S÷Ê÷R¬WÜ7C’G'VRíÊvWEˆGG&ñ'WFRÇ&ñB"í¬&vñb“"≤6ˆÁG&ˆ¬ê¢vRÊvWEˆ'ï˜&ˆ∆RÇ&6ˆ÷&ˆ&˜Ç"¬Ê÷S“/	˘98+^8*N8+¢"¬WÜ7C’G'VRíÊfˆ7W2Çê¢vRÊ∂Wñ&ˆ&BÁ&W72Ç%F""ê¢WáV7BávRÊvWEˆ'ï˜&ˆ∆RÇ&6ˆ÷&ˆ&˜Ç"¬Ê÷S“.(˚ôi>ô©B"¬WÜ7C’G'VRííÁFıˆ&Uˆfˆ7W6VBÇê¢˜fW&f∆˜r“vRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“ñÊÊW%vñGFÇ"ê¢6V∆bÊ76W'D∆W74WV¬Ü˜fW&f∆˜r¬¬b'∑f&ñÁG”¢"≤7G"ávRÊWf«VFRÇ"""Çí”‡¢≤‚‚ÊFˆ7V÷VÁBÁVW'ï6V∆V7F˜$∆¬Çu∂FF◊Ví÷vñb÷6ˆÁG&ˆ«5“∆&V¬¬∂FF◊Ví÷vñb÷6ˆÁG&ˆ«5“ñÁWB¬∂FF◊Ví÷vñb÷6ˆÁG&ˆ«5“6V∆V7Brï–¢Ê÷ÜS”‚á∂ñC¶RÊñG«∆RÁFtÊ÷R∆∆VgC¶RÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÊ∆VgB«&ñváC¶RÊvWD&˜VÊFñÊt6∆ñVÁE&V7BÇíÁ&ñváB«67&ˆ∆√¶RÁ67&ˆ∆≈vñGFÇ∆6∆ñVÁC¶RÊ6∆ñVÁEvñGFá“íê¢Êfñ«FW"ÜS”ÊRÁ&ñváCÊñÊÊW%vñGFá«∆RÁ67&ˆ∆√ÊRÊ6∆ñVÁBí"""ííê¢vRÁ6WEˆñÁWEˆfñ∆W2Ç"6vñb÷fñ∆W2"¬FFê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6vñb◊6ó¶R"¬#3#É#C"ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6vñb÷FV∆í"¬#C"ê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Ç"6vñb÷˜&FW""¬'&WfW'6R"ê¢vRÊ∆ˆ6F˜"Ç"6vñb÷÷∂R"íÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Ç"6vñb◊7FGW2"ííÁFıˆ6ˆÁFñÂ˜FWáBÇ.)»R.iÈ¢"ê¢vóFÇvRÊWáV7EˆF˜vÊ∆ˆBÇí2F˜vÊ∆ˆC†¢vRÊ∆ˆ6F˜"Ç"6vñb◊6fR"íÊ6∆ñ6≤Çê¢6ˆÁFVÁB“FÇÜF˜vÊ∆ˆBÁf«VRÁFÇÇííÁ&VEˆ'óFW2Çê¢6V∆bÊ76W'EG'VRÜ6ˆÁFVÁBÁ7F'G7vóFÇÜ"$tîcÉñ"íê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆBÁf«VRÁ7VvvW7FVEˆfñ∆VÊ÷R¬&vñbÊvñb"ê¢ñ÷vR“ñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜ6ˆÁFVÁBíê¢6V∆bÊ76W'DWV¬ÇÜñ÷vRÁ6ó¶R¬ñ÷vRÊñÊfÚÊvWBÇ&∆ˆ˜"íí¬ÇÉ3#¬#Cí¬íê¢6V∆bÊ76W'DWV¬Ü∆V‚Ü∆ó7BÑñ÷vU6WVVÊ6R‰óFW&F˜"Üñ÷vRííí¬"ê¢˜WGWG2ÊVÊBÜ6ˆÁFVÁBê¢6V∆bÊ76W'DWV¬Ü˜WGWG5≥“¬˜WGWG5≥“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜FÜUˆvñeˆ÷∂W%˜GW&Á5˜ñ6∂VEˆñ÷vW5ˆñÁFıˆˆÊUˆ∆ˆ˜ñÊuˆvñbá6V∆bì†¢""/	¯È‚vñeˆ÷∂W%ˆFˆ7V÷VÁC¢GvÚñ6∂VB‰w2ÜˆÊR6ó¶R¬ˆÊRFV∆í¬fñ∆RÊ÷W226FñˆÁ2í(i"ˆÊRtîcÉññ‚FÜRvR¬*»r6fVB‡¢5t%Ùtîe6∂VW2vR÷vñb÷÷∂W"ÊvñbˆbóB‚"" ¢ñ◊˜'Bñ¢ñ◊˜'BFV◊fñ∆P¢g&ˆ“î¬ñ◊˜'Bñ÷vR¬ñ÷vU6WVVÊ6P¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'Bvñeˆ÷∂W%ˆFˆ7V÷VÁ@¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2F◊¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢Êw2“µ–¢f˜"Ê÷R¬6ˆ∆˜W"ñ‚ÇÇ'&VB"¬ÉìÇ¬C¬Cíí¬Ç&&«VR"¬É#¬¬ì"ííì†¢FÇ“FÇáF◊¬b'∂Ê÷W“ÁÊr"ê¢ñ÷vRÊÊWrÇ%$t""¬ÉcB¬CÇí¬6ˆ∆˜W"íÁ6fRáFÇê¢Êw2ÊVÊBá7G"áFÇíê¢˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜vW2á≤vvñbÊáF÷¬s¢vñeˆ÷∂W%ˆFˆ7V÷VÁBÇó“íê¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢3ì"¬vÜVñváBs¢sc“ê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤rˆvñbÊáF÷¬rê¢f˜"vñGFÇñ‚É3#¬#Éì†¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢sc“ê¢6ˆÁG&ˆ«2“vRÊ∆ˆ6F˜"Ç%∂FF◊Ví÷vñb÷6ˆÁG&ˆ«5“"íÊ&˜VÊFñÊuˆ&˜ÇÇê¢&W7V«B“vRÊ∆ˆ6F˜"Ç%∂FF◊Ví÷vñb◊&W7V«E“"íÊ&˜VÊFñÊuˆ&˜ÇÇê¢6V∆bÊ76W'EG'VRÜ6ˆÁG&ˆ«2ÊB&W7V«Bê¢ñbvñGFÇ”“#É†¢6V∆bÊ76W'Dw&VFW$WV¬á&W7V«E≤'Ç%“≤¬6ˆÁG&ˆ«5≤'Ç%“≤6ˆÁG&ˆ«5≤'vñGFÇ%“ê¢V«6S†¢6V∆bÊ76W'Dw&VFW$WV¬á&W7V«E≤'í%“≤¬6ˆÁG&ˆ«5≤'í%“≤6ˆÁG&ˆ«5≤&ÜVñváB%“ê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“ñÊÊW%vñGFÇ"í¬ê¢vRÁ6WE˜fñWw˜'E˜6ó¶Rá≤'vñGFÇ#¢3ì"¬&ÜVñváB#¢sc“ê¢6““vñe˜&V6˜&FW"‰vñd6÷W&ávRê¢vRÊ∆ˆ6F˜"Çr6vñb÷÷∂RríÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊7FGW2rííÁFıˆÜfU˜FWáBÇ	˘8"yKæX8˛8).òé8)>8~8˛88^8Brê¢vRÁ6WEˆñÁWEˆfñ∆W2Çr6vñb÷fñ∆W2r¬Êw2ê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊7FGW2rííÁFıˆÜfU˜FWáBÇ	˘k¬.iÈ¢rê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb◊6ó¶Rr¬s3#É#Crê¢vRÁ6V∆V7Eˆ˜Fñˆ‚Çr6vñb÷FV∆ír¬sCrê¢vRÊ6ÜV6≤Çr6vñb÷Ê÷W2rê¢6“ÊÜˆ∆BÉCê¢vRÊ∆ˆ6F˜"Çr6vñb÷÷∂RríÊ6∆ñ6≤Çê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊7FGW2rííÁFıˆ6ˆÁFñÂ˜FWáBÇ~)»R.iÈ¢rê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊&WfñWrrííÁFıˆ&U˜fó6ñ&∆RÇê¢WáV7BávRÊ∆ˆ6F˜"Çr6vñb◊6fRrííÁFıˆ&U˜fó6ñ&∆RÇê¢6“ÊÜˆ∆BÉÉê¢vóFÇvRÊWáV7EˆF˜vÊ∆ˆBÇí2F˜vÊ∆ˆC†¢vRÊ∆ˆ6F˜"Çr6vñb◊6fRríÊ6∆ñ6≤Çê¢FF“FÇÜF˜vÊ∆ˆBÁf«VRÁFÇÇííÁ&VEˆ'óFW2Çê¢6V∆bÊ76W'D∆W74WV¬ávRÊWf«VFRÇvFˆ7V÷VÁBÊFˆ7V÷VÁDV∆V÷VÁBÁ67&ˆ∆≈vñGFÇ“ñÊÊW%vñGFÇrí¬ê¢ñb˜2ÊVÁfó&ˆ‚ÊvWBÇu5t%Ùtîe2rì†¢vñe˜&V6˜&FW"Êvñe˜F&vWG5ˆg&ˆ“Ü˜2ÊVÁfó&ˆÂ≤u5t%Ùtîe2u“¬≤wvR÷vñb÷÷∂W"u“ï≤wvR÷vñb÷÷∂W"u“Áw&óFUˆ'óFW2Üvñe˜&V6˜&FW"ÊVÊ6ˆFUˆvñbÜ6“Á6Ü˜G2íê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆBÁf«VRÁ7VvvW7FVEˆfñ∆VÊ÷R¬vvñbÊvñbrê¢ñ÷vR“ñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜFFíê¢6V∆bÊ76W'EG'VRÜFFÁ7F'G7vóFÇÜ"ttîcÉñríê¢6V∆bÊ76W'DWV¬ÇÜñ÷vRÁ6ó¶R¬ñ÷vRÊñÊfÚÊvWBÇv∆ˆ˜ríí¬ÇÉ3#¬#s"í¬íí2#C≤FÜR3"Ç6Fñˆ‡¢g&÷W2“∆ó7BÑñ÷vU6WVVÊ6R‰óFW&F˜"Üñ÷vRíê¢6V∆bÊ76W'DWV¬ÇÜ∆V‚Üg&÷W2í¬g&÷W5≥“ÊñÊfÚÊvWBÇvGW&Fñˆ‚ríí¬É"¬Cíê†¢FVbFW7E˜&V6˜&FW%ˆ'Vñ∆G5ˆˆvñeˆWfW'ïˆFV6ˆFW%ˆ˜VÁ2á6V∆bì†¢ñ◊˜'Bñ¢g&ˆ“î¬ñ◊˜'Bñ÷vR¬ñ÷vU6WVVÊ6P¢g&ˆ“ó6óñÁvV&ˆÚñ◊˜'Bvñe˜&V6˜&FW%ˆFˆ7V÷VÁ@¢ÊV"“∆÷&FóÜV¬¬&v"¬Fˆ∆W&Ê6S”#C¢7V“Ü'2Ü“"íf˜"¬"ñ‚¶óáóÜV¬¬&v"íí¬Fˆ∆W&Ê6R2Ê˜¢Ss3¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢6Ü˜B“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢C¬vÜVñváBs¢3“ê¢6Ü˜BÁ6WEˆ6ˆÁFVÁBÇ#∆&ˆGí7Gñ∆S“v÷&vñ„£∂&6∂w&˜VÊC¢6ffbs„∆FóbñC÷7Gñ∆S“w˜6óFñˆ„¶'6ˆ«WFS∂∆VgC£CÉ∑F˜£CÉ∑vñGFÉ£#É∂ÜVñváC£ÉÉ∂&6∂w&˜VÊC¢3ScV3s„¬ˆFóc‚ ¢#∆FóbñC÷"7Gñ∆S“w˜6óFñˆ„¶'6ˆ«WFS∂∆VgC£#CÉ∑F˜£cÉ∑vñGFÉ£cÉ∂ÜVñváC£cÉ∂&6∂w&˜VÊC¢3&SvC3"s„¬ˆFóc„¬ˆ&ˆGì‚"ê¢fó'7B“6Ü˜BÁ67&VVÁ6Ü˜BáGóS“wÊrrê¢6Ü˜BÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv"ríÁ7Gñ∆RÊ&6∂w&˜VÊB“r63c#É#Çr"ê¢6V6ˆÊB“6Ü˜BÁ67&VVÁ6Ü˜BáGóS“wÊrrê¢F6Ç“6Ü˜BÁ67&VVÁ6Ü˜BáGóS“wÊrr¬6∆ó◊≤wÇs¢#C¬wís¢c¬wvñGFÇs¢c¬vÜVñváBs¢c“ê¢&˜Ç“6Ü˜BÊ∆ˆ6F˜"Çr6ríÊ&˜VÊFñÊuˆ&˜ÇÇê¢vR“'&˜w6W"ÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÁ6WEˆ6ˆÁFVÁBÜvñe˜&V6˜&FW%ˆFˆ7V÷VÁBÇíê¢#cB“∆÷&FFF¢&6ScBÊ#cFVÊ6ˆFRÜFFíÊFV6ˆFRÇv66ñírí2Ê˜¢Ss3¢7FG2“vRÊWf«VFRÇ""&7ñÊ2óFV◊2”‚∞¢vñÊF˜rÁ&V2“ÊWrVîvñbÂ&V6˜&FW"á∑vñGFÉ¢#¬ÜVñváC¢S¬6Fñˆ„¢#G“ì∞¢&WGW&‚&V2ÊFBÜóFV◊2ì∞¢“"""¬∑≤wÊrs¢#cBÜfó'7Bí¬v775vñGFÇs¢C¬v6Fñˆ‚s¢~)»RˆÊRr¬vFV∆ís¢S“¿¢≤v6Fñˆ‚s¢~)»R6÷Rñ7GW&R¬ÊWr6Fñˆ‚r¬vFV∆ís¢3“¿¢≤wÊrs¢#cBá6V6ˆÊBí¬v775vñGFÇs¢C¬v6Fñˆ‚s¢~)»RGvÚr¬vFV∆ís¢C“¿¢≤wF6Çs¢≤wÊrs¢#cBáF6Çí¬wÇs¢#C¬wís¢c“¬v6Fñˆ‚s¢~(˚¢F6Çr¬vFV∆ís¢¬vw&˜Ws¢“¿¢≤w¶ˆˆ“s¢&˜Ç¬v6Fñˆ‚s¢	˘H“6r¬w7FW2s¢B¬v◊2s¢C¬vÜˆ∆Bs¢É¬vˆ≤s¢f«6W’“ê¢&W7V«B“vRÊWf«VFRÇ"Çí”‚&V2ÊVÊ6ˆFT&6ScBá∂6ˆ÷÷VÁC¢wó6óñÁvV&ˆÚvñbÊß2'&˜w6W"FW7Bw“í"ê¢vñb“&6ScBÊ#cFFV6ˆFRá&W7V«E≤vvñbu“ê¢WfñFVÊ6R“$ÙıBÚv'Vñ∆BrÚw∆Ff˜&“rÚvvñb÷WfñFVÊ6Rr2∆Ff˜&“÷÷G&óÇÁñ÷¬W∆ˆG2ó@¢WfñFVÊ6RÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢ÜWfñFVÊ6RÚvvñb◊&V6˜&FW"ÊvñbríÁw&óFUˆ'óFW2Üvñbê¢˜VÊVB“vRÊWf«VFRÇ""&7ñÊ27&2”‚∞¢6ˆÁ7Bñ÷r“ÊWrñ÷vRÇì≤ñ÷rÁ7&2“7&3≤vóBñ÷rÊFV6ˆFRÇì∞¢6ˆÁ7B2“Fˆ7V÷VÁBÊ7&VFTV∆V÷VÁBÇv6Áf2rì≤2ÁvñGFÇ“ñ÷rÊÊGW&≈vñGFÉ≤2ÊÜVñváB“ñ÷rÊÊGW&ƒÜVñváC∞¢6ˆÁ7Br“2ÊvWD6ˆÁFWáBÇs&Brì≤rÊG&tñ÷vRÜñ÷r¬¬ì∞¢&WGW&‚∑s¢ñ÷rÊÊGW&≈vñGFÇ¬É¢ñ÷rÊÊGW&ƒÜVñváB¬6Fñˆ„¢'&íÊg&ˆ“ÜrÊvWDñ÷vTFFÉì¬"¬¬íÊFFó”∞¢“"""¬vFF¶ñ÷vRˆvñc∂&6ScB¬r≤&W7V«E≤vvñbu“ê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢6V∆bÊ76W'DWV¬Çá7FG5≤vñ÷vW2u“¬7FG5≤w&WW6VBu“¬7FG5≤wF6ÜW2u“¬7FG5≤w7ñÁFÜW6ó¶VBu“í¬É"¬"¬¬2íí2FÜR&WVBÊBFÜR¶ˆˆ“&WW6R67&VVÁ6Ü˜@¢&W˜'B“&W7V«E≤w&W˜'Bu–¢6V∆bÊ76W'DWV¬á&W˜'E≤v'óFW2u“¬∆V‚Üvñbíê¢6V∆bÊ76W'EG'VRÜvñbÁ7F'G7vóFÇÜ"ttîcÉñríÊBvñbÊVÊG7vóFÇÜ"s≤ríÊB&W˜'E≤v6ˆ∆˜'2u“√“#SRê¢6V∆bÊ76W'DWV¬ÇÜ˜VÊVE≤wru“¬˜VÊVE≤vÇu“í¬É#¬sBíí2FÜó2'&˜w6W"˜VÁ2ó@¢6V∆bÊ76W'EG'VRÜÊV"Ü˜VÊVE≤v6Fñˆ‚u“¬ÉÉ"¬ÉVR¬É#íí¬˜VÊVE≤v6Fñˆ‚u“ê¢ñ÷vR“ñ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜvñbíí2ÊB6ÚFˆW2ñ∆∆˜p¢6V∆bÊ76W'DWV¬Üñ÷vRÊñÊfÚÊvWBÇv∆ˆ˜rí¬ê¢GW&FñˆÁ2“∂bÊñÊfÚÊvWBÇvGW&Fñˆ‚r¬íf˜"bñ‚ñ÷vU6WVVÊ6R‰óFW&F˜"Üñ÷vRï–¢g&÷W2“∂bÊ6ˆÁfW'BÇu$t"ríf˜"bñ‚ñ÷vU6WVVÊ6R‰óFW&F˜"Ññ÷vRÊ˜V‚ÜñÚ‰'óFW4îÚÜvñbííï–¢6V∆bÊ76W'DWV¬Ü∆V‚Üg&÷W2í¬&W˜'E≤vg&÷W2u“ê¢6V∆bÊ76W'Dw&VFW$WV¬Ü÷ñ‚ÜGW&FñˆÁ2í¬#ê¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷W5≥“ÊvWGóÜV¬ÇÉS¬#B≤Cíí¬ÉÉR¬ÉcR¬Ü3ííí2CÉ3fóGFVBñÁFÚ#ÉS ¢6V∆bÊ76W'EG'VRÜÊV"Üg&÷W5≥%“ÊvWGóÜV¬ÇÉ3R¬#B≤ìRíí¬ÉÜ3b¬É#Ç¬É#Çííí2g&÷R6ÜÊvVBˆÊ«íóG26Fñˆ‡¢∆7B“g&÷W5≤”–¢6V∆bÊ76W'EG'VRÜÊV"Ü∆7BÊvWGóÜV¬ÇÉ"¬"íí¬ÉÜ#r¬É2¬É2ííí2ˆ≤f«6S¢&VB6Fñˆ‡¢óÜV«2“∂∆7BÊvWGóÜV¬ÇáÇ¬íííf˜"Çñ‚&ÊvRÉ#íf˜"íñ‚&ÊvRÉ#B¬sBï–¢6V∆bÊ76W'Dw&VFW"á7V“ÜÊV"á¬ÉÉR¬ÉcR¬Ü3ííf˜"ñ‚óÜV«2í¬#¢SÚÚBí2¶ˆˆ÷VBñ„¢6fñ∆«2FÜRg&÷P¢6V∆bÊ76W'Dw&VFW"á7V“ÜÊV"á¬ÉÜfb¬Éfb¬Éí¬CÇíf˜"ñ‚óÜV«2í¬í2ÊBó2˜WF∆ñÊV@††¢2)Y)Y)Y	˘9∆ñ˜WB&W6WG2)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y ¢0¢26Üˆ˜6ñÊr∆ñ˜WB&W6WB&R÷∆ó2FÜRfñWvW"BˆÊ6RÜÊÚ&V∆ˆB¬ÊÚ¶f67&óBí¬ÊBFÜP¢27vVW6∆ñ6∑2WfW'í&W6WBBWfW'ívñGFÉ¢6WfW&¬&W6WG2÷í72¬'&ˆ∂V‚ˆÊRó26VváB‡¢2ñÁfˆ∂VBWá∆ñ6óF«í'íFÜR'&˜w6W"4í¶ˆ#≤÷ó76ñÊr∆ów&ñváBˆ'&˜w6W"ó2‚W'&˜"‡†•tU2“ó6óñÁvV&ˆÚÊWÜ◊∆UˆFFÇ&f«WGFW"◊vW2"ê§ƒîıUEı5T2“ó6óñÁvV&ˆÚÊWÜ◊∆UˆFFÇ&∆ñ˜WB◊&W6WG2"ê¢2&W6WB÷VÁBFÚ'&V≤ˆ‚ÜˆÊW3¢Fñ∆W2vñFW"FÜ‚FÜR67&VV‚‡§%$Ù¥T‚“≤¢§ƒîıUEı5T2¬'&W6WG2#¢ƒîıUEı5T5≤'&W6WG2%“≤∑≤&ñB#¢'˜7FW""¬&∆&V¬#¢%˜7FW""¿¢'f'2#¢≤"“◊Ví÷÷G&óÇ÷6ˆ¬#¢#CÉÇ"¬"“◊Ví÷÷G&óÇ÷v#¢#áÇ"¬"“◊Ví÷÷G&óÇ◊B#¢#áÇ'◊’◊–•$Uı%B“≤'66ÜV÷#¢&'F≤÷'&˜w6W"÷÷G&óÇÛ"¬'&VfW&VÊ6R#¢$∆ñÁWÇ÷6á&ˆ÷óV“÷FW6∑F˜"¿¢'vW2#¢∑≤&FFW"%“f˜"ñ‚tU5≤'vW2%’“¿¢&VÁg2#¢≤$∆ñÁWÇ÷6á&ˆ÷óV“÷FW6∑F˜"¬%vñÊF˜w2÷fó&Vf˜Ç÷FW6∑F˜"¬&÷4ı2◊vV&∂óB÷óÜˆÊR"¬$∆ñÁWÇ◊vV&∂óB÷FW6∑F˜%“¿¢&6V∆«2#¢µ◊–††¶FVb˜fñWvW%ˆáF÷¬Ü∆ñ˜WG2¬6ÊFñFFW3‘ÊˆÊRì†¢7Gñ∆W2“%∆‚"Ê¶ˆñ‚áó6óñÁvV&ˆÚÊ775˜6˜W&6RÜ‚íf˜"‚ñ‚Ç'Fˆ∂VÁ2Ê772"¬&&6RÊ772"¬&6ˆ◊ˆÊVÁG2Ê772"¬&÷G&óÇÊ772"¬'FÜV÷W2ˆvóFáV"÷∆ñ∂RÊ772"íê¢772“b#«7Gñ∆SÁ∑7Gñ∆W7”¬˜7Gñ∆S„«7Gñ∆SÁ∑ó6óñÁvV&ˆÚÊ∆ñ˜WE˜&W6WG5ˆ772Ü∆ñ˜WG2ó”¬˜7Gñ∆S‚ ¢7vóF6Ç“ó6óñÁvV&ˆÚÊ∆ñ˜WE˜7vóF6ÖˆáF÷¬Ü∆ñ˜WG2¬6ÊFñFFW2¬∆VvVÊC“%Fñ∆R∆ñ˜WB"ê¢Fñ∆W2“""Ê¶ˆñ‚Üb#∆∆ì„«7G&ˆÊsÁ∂VÁg”¬˜7G&ˆÊs„∆'#ÊÊÚ67&VVÁ6Ü˜C¬ˆ∆ì‚"f˜"VÁbñ‚$Uı%E≤&VÁg2%“ê¢6V7FñˆÁ2“""Ê¶ˆñ‚Übs«6V7Fñˆ‚ñC“'∑%≤'&˜WFR%◊“"6∆73“'Ví◊ÊV¬#„«V¬6∆73“'Ví÷÷G&óÇ◊Fñ∆W2#Á∑Fñ∆W7”¬˜V√„¬˜6V7Fñˆ„‚rf˜""ñ‚tU5≤'vW2%“ê¢&WGW&‚Çs¬Fˆ7GóRáF÷√Â∆„∆áF÷¬∆Ês“&¶#„∆ÜVC„∆÷WF6Ü'6WC“'WFb”Ç#„∆÷WFÊ÷S“'fñWw˜'B"6ˆÁFVÁC“'vñGFÉ÷FWfñ6R◊vñGFÇ∆ñÊóFñ¬◊66∆S”#‚p¢s«FóF∆S‰'&˜w6W"÷G&óÉ¬˜FóF∆S‚r≤772≤s¬ˆÜVC„∆&ˆGíFF◊Ví◊FÜV÷S“&vóFáV"÷∆ñ∂R#„∆÷ñ‚6∆73“'Ví◊vRVí÷÷G&óÇ◊vR#‚p¢≤ó6óñÁvV&ˆÚÁ&˜WFUˆ∆ñÊ∑2Ö∑∂≥¢%∂µ“f˜"≤ñ‚Ç'&˜WFR"¬&∂Wí"¬&∆&V¬"íñb"ÊvWBÜ≤ó“f˜""ñ‚tU5≤'vW2%’“¬∆&V√“%vW2"ê¢≤7vóF6Ç≤s∆Fób6∆73“'Ví÷÷G&óÇ#‚r≤6V7FñˆÁ2≤#¬ˆFóc„¬ˆ÷ñ„„¬ˆ&ˆGì„¬ˆáF÷√Â∆‚"ê††¶6∆72∆ñ˜WE&W6WEFW7G2áVÊóGFW7BÂFW7D66Rì†¢FVb6WEWá6V∆bì†¢6V∆bÁF◊“FV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇê¢6V∆bÊFD6∆VÁWá6V∆bÁF◊Ê6∆VÁWê¢6V∆bÁvR“FÇá6V∆bÁF◊ÊÊ÷RíÚ'fñWvW"ÊáF÷¬ ¢6V∆bÁvRÁw&óFU˜FWáBÖ˜fñWvW%ˆáF÷¬Ñ%$Ù¥T‚í¬VÊ6ˆFñÊs“'WFb”Ç"ê†¢FVbFW7E˜7vóF6ÜñÊu˜&V∆ó5ˆ∆ófU˜vóFÜ˜WE˜&V∆ˆBá6V∆bì†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2s†¢'&˜w6W"“rÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢#É¬&ÜVñváB#¢É“ê¢vRÊv˜FÚá6V∆bÁvRÊ5˜W&íÇí≤"2ˆáV""ê¢vRÊWf«VFRÇ'vñÊF˜rÂıˆ÷&∂W"“w6÷RFˆ7V÷VÁBr"ê¢6ˆ«V÷‚“"Çí”‚vWD6ˆ◊WFVE7Gñ∆RÜFˆ7V÷VÁBÁVW'ï6V∆V7F˜"Çr5≈≈≈¬ˆáV"ÁVí÷÷G&óÇ◊Fñ∆W2rííÊw&ñEFV◊∆FT6ˆ«V÷Á2Á7∆óBÇrríÊ∆VÊwFÇ ¢&Vf˜&R“vRÊWf«VFRÜ6ˆ«V÷‚ê¢vRÊvWEˆ'ïˆ∆&V¬Ç%vñFR"íÊ6ÜV6≤Çê¢vñFR“vRÊWf«VFRÜ6ˆ«V÷‚ê¢vRÊvWEˆ'ïˆ∆&V¬Ç$6ˆ◊7B"íÊ6ÜV6≤Çê¢6ˆ◊7B“vRÊWf«VFRÜ6ˆ«V÷‚ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ'vñÊF˜rÂıˆ÷&∂W""í¬'6÷RFˆ7V÷VÁB"í2ÊÚ&V∆ˆBÜVÊV@¢6V∆bÊ76W'EG'VRÜ6ˆ◊7B‚&Vf˜&R‚vñFR¬Ü6ˆ◊7B¬&Vf˜&R¬vñFRíê¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7E˜7vVWˆ∂VW5ˆWfW'ï˜76ñÊu˜&W6WEˆÊEˆ6F6ÜW5˜FÜUˆ'&ˆ∂VÂˆˆÊRá6V∆bì†¢&W7V«B“∆ñ˜WE˜&W6WG2Á7vVWá6V∆bÁvRÊ5˜W&íÇí¬%$Ù¥T‚¬≥3#¬3ÉB¬#É“¬óFV◊3“"ÁVí÷÷G&óÇ◊Fñ∆W2∆í"ê¢6V∆bÊ76W'DWV¬á&W7V«E≤'66ÜV÷%“¬'7v"÷∆ñ˜WB÷6ÊFñFFW2Û"ê¢6V∆bÊ76W'EG'VRá&W7V«E≤&WfW'ï˜vñGFÖˆÜ5ˆˆ6ÊFñFFR%“ê¢6V∆bÊ76W'Dw&VFW$WV¬Ü∆V‚á&W7V«E≤&'ï˜vñGFÇ%’≤##É%“í¬"í26WfW&¬&W6WG2÷í70¢6V∆bÊ76W'Dñ‚Ç'˜7FW""¬&W7V«E≤&'ï˜vñGFÇ%’≤##É%“ê¢6V∆bÊ76W'DWV¬á&W7V«E≤'&W6WG2%’≤'˜7FW"%’≤&fñ∆VB%“¬≥3#¬3ÉE“ê¢6V∆bÊ76W'EG'VRÜ∆¬Üı≤&óFV◊2%“‚f˜"Úñ‚&W7V«E≤&ˆ'6W'fFñˆÁ2%“íê¢∆&V∆∆VB“˜fñWvW%ˆáF÷¬Ñ%$Ù¥T‚¬6ÊFñFFW3◊&W7V«Bê¢6V∆bÊ76W'Dñ‚Ç&ˆ≤B#ÉÉ≤6ÜV6≤B3#Ç¬3ÉGÇ"¬∆&V∆∆VBê†¢FVb76W'EˆÊıˆ6ÊFñFFW2á6V∆b¬&W7V«Bì†¢6V∆bÊ76W'Df«6Rá&W7V«E≤&WfW'ï˜vñGFÖˆÜ5ˆˆ6ÊFñFFR%“ê¢6V∆bÊ76W'DWV¬á&W7V«E≤&'ï˜vñGFÇ%“¬≤#3##¢µ“¬##É#¢µ◊“ê¢6V∆bÊ76W'DWV¬Ü∆V‚á&W7V«E≤&ˆ'6W'fFñˆÁ2%“í¬"¢∆V‚ÑƒîıUEı5T5≤'&W6WG2%“íê¢f˜"&˜rñ‚&W7V«E≤&ˆ'6W'fFñˆÁ2%”†¢6V∆bÊ76W'Df«6Rá&˜u≤&ˆ≤%“ê¢6V∆bÊ76W'DWV¬á&˜u≤&óFV◊2%“¬ê¢6V∆bÊ76W'Dñ‚Ç&ÊıˆóFV◊2"¬&˜u≤&fñ∆VB%“ê¢f˜"&˜rñ‚&W7V«E≤'&W6WG2%“Áf«VW2Çì†¢6V∆bÊ76W'DWV¬á&˜r¬≤'76VB#¢µ“¬&fñ∆VB#¢≥3#¬#É◊“ê†¢FVbFW7E˜7vVW˜&V¶V7G5˜6V∆V7F˜%˜vóFÜ˜WEˆ÷F6ÜW2á6V∆bì†¢&W7V«B“∆ñ˜WE˜&W6WG2Á7vVWá6V∆bÁvRÊ5˜W&íÇí¬ƒîıUEı5T2¬≥3#¬#É“¬óFV◊3“"ÁGóÚ÷ÊÚ◊Fñ∆W2"ê¢6V∆bÊ76W'EˆÊıˆ6ÊFñFFW2á&W7V«Bê†¢FVbFW7E˜7vVW˜&V¶V7G5˜VÁ&VÊFW&VEˆóFV◊2á6V∆bì†¢2÷F6ÜñÊrDÙ“ÊˆFW2&RñÁ7Vffñ6ñVÁBvÜV‚ÊˆÊRÜfR&VÊFW&VB&˜ÜW2‡¢6V∆bÁvRÁw&óFU˜FWáBá6V∆bÁvRÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íÁ&W∆6RÄ¢#¬ˆÜVC‚"¬#«7Gñ∆S‚ÁVí÷÷G&óÇ◊Fñ∆W7∂Fó7∆ì¶ÊˆÊW”¬˜7Gñ∆S„¬ˆÜVC‚"í¬VÊ6ˆFñÊs“'WFb”Ç"ê¢&W7V«B“∆ñ˜WE˜&W6WG2Á7vVWá6V∆bÁvRÊ5˜W&íÇí¬ƒîıUEı5T2¬≥3#¬#É“¬óFV◊3“"ÁVí÷÷G&óÇ◊Fñ∆W2∆í"ê¢6V∆bÊ76W'EˆÊıˆ6ÊFñFFW2á&W7V«Bê†¢FVbFW7Eˆ6∆ï˜&WGW&Á5ˆfñ«W&UˆÊE˜w&óFW5ˆWfñFVÊ6U˜vÜVÂˆóFV◊5ˆ&Uˆ÷ó76ñÊrá6V∆bì†¢˜WB“FÇá6V∆bÁF◊ÊÊ÷RíÚ&6ÊFñFFW2Êß6ˆ‚ ¢&W6WG2“FÇá6V∆bÁF◊ÊÊ÷RíÚ&∆ñ˜WB◊&W6WG2Êß6ˆ‚ ¢&W6WG2Áw&óFU˜FWáBÜß6ˆ‚ÊGV◊2ÑƒîıUEı5T2í¬VÊ6ˆFñÊs“'WFb”Ç"ê¢7FGW2“∆ñ˜WE˜&W6WG2Ê÷ñ‚Ö≤'7vVW"¬7G"á6V∆bÁvRí¬"“◊&W6WG2"¿¢7G"á&W6WG2í¬"“◊vñGFá2"¬#3#"¬##É"¿¢"“÷óFV◊2"¬"ÁGóÚ÷ÊÚ◊Fñ∆W2"¬"“÷˜WB"¬7G"Ü˜WBï“ê¢6V∆bÊ76W'DWV¬á7FGW2¬ê¢6V∆bÊ76W'EˆÊıˆ6ÊFñFFW2Üß6ˆ‚Ê∆ˆG2Ü˜WBÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"ííê††¢2)Y)Y)Y	˙z“&˜WFRF&∆R)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y ¢0¢2FÜR6÷RvVÊW&FVB&˜WFRF&∆RÊfñvFW2ˆff∆ñÊRÜfñ∆S¢ÚÚíÊB˜fW"ÖEE‚ñÁfˆ∂V@¢2Wá∆ñ6óF«í'íFÜR'&˜w6W"4í¶ˆ#≤÷ó76ñÊr∆ów&ñváBˆ'&˜w6W"ó2‚W'&˜"‡†§ÑÙ‘R¬‘¬4ÑDU2“u≈Sc4Sr¬u≈ScTd«VfSbr¬u≈ScSsbp††¶FVb&˜WFU˜vUˆfñ∆W2ÜFó&V7F˜'íì†¢26∆76ñ267&óB¬Ê˜BGóS÷÷ˆGV∆S¢'&˜w6W'2&∆ˆ6≤÷ˆGV∆R67&óG2g&ˆ“fñ∆S¢ÚÚÜ˜&ñvñ‚ÁV∆¬í‡¢F&∆R“∑≤w&˜WFRs¢rÚr¬v∂Wís¢ÑÙ‘R¬v∆&V¬s¢tÜˆ÷Rw“¬≤w&˜WFRs¢rˆ÷r¬v∂Wís¢‘¬v∆&V¬s¢t÷w“¿¢≤w&˜WFRs¢r˜6ÜFW2r¬v∂Wís¢4ÑDU7’–¢&ˆGí“á&˜WFUˆ∆ñÊ∑2áF&∆Rí≤bs∆'WGFˆ‚GóS“&'WGFˆ‚"FF◊Ví÷vÛ“'µ4ÑDU7“#ÊvÚ6ÜFW3¬ˆ'WGFˆ„‚p¢≤s«67&óB7&3“"‚ˆß2ˆÊfñvFñˆ‚Êß2#„¬˜67&óC‚rê¢Fˆ7V÷VÁB“&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGíê¢&ˆ˜B“FÇÜFó&V7F˜'íê¢á&ˆ˜BÚvñÊFWÇÊáF÷¬ríÁw&óFU˜FWáBÜFˆ7V÷VÁB¬VÊ6ˆFñÊs“wWFb”Çrê¢w&óFUˆß2á&ˆ˜Bê¢&WGW&‚&ˆ˜BÚvñÊFWÇÊáF÷¬p††¶6∆72&˜WFUF&∆T'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢FVbv∆≤á6V∆b¬vR¬W&¬ì†¢W'&˜'2“µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚáW&¬ê¢Êb“vRÊvWEˆ'ï˜&ˆ∆RÇvÊfñvFñˆ‚r¬Ê÷S“uvW2rê¢WáV7BÜÊbÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S‘ÑÙ‘R≤rÜˆ÷RrííÁFıˆÜfUˆGG&ñ'WFRÇv&ñ÷7W'&VÁBr¬wvRrê¢ÊbÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S‘‘≤r÷ríÊ6∆ñ6≤Çê¢WáV7BávRíÁFıˆÜfU˜W&¬áW&¬Á7∆óBÇr2rï≥“≤r2ˆ÷rê¢WáV7BÜÊbÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S‘‘≤r÷rííÁFıˆÜfUˆGG&ñ'WFRÇv&ñ÷7W'&VÁBr¬wvRrê¢vRÊvWEˆ'ï˜&ˆ∆RÇv'WGFˆ‚r¬Ê÷S“vvÚ6ÜFW2ríÊ6∆ñ6≤Çê¢WáV7BávRíÁFıˆÜfU˜W&¬áW&¬Á7∆óBÇr2rï≥“≤r2˜6ÜFW2rê¢2&˜FÇ7V∆∆ñÊw2ˆbFÜR÷V÷ˆ¶í&W6ˆ«fRFÚˆÊR&˜WFR‡¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&≤”‚7v$ÊfñvFñˆ‚Ê&ñÊE&˜WFUF&∆RávñÊF˜r¬∑“íÊvÚÜ≤í"¬u≈ScTdrí¬rˆ÷rê¢WáV7BávRíÁFıˆÜfU˜W&¬áW&¬Á7∆óBÇr2rï≥“≤r2ˆ÷rê¢vRÊvıˆ&6≤Çê¢WáV7BávRíÁFıˆÜfU˜W&¬áW&¬Á7∆óBÇr2rï≥“≤r2˜6ÜFW2rê¢WáV7BÜÊbÊvWEˆ'ï˜&ˆ∆RÇv∆ñÊ≤r¬Ê÷S‘‘≤r÷rííÊÊ˜E˜FıˆÜfUˆGG&ñ'WFRÇv&ñ÷7W'&VÁBr¬wvRrê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê†¢FVbFW7Eˆˆff∆ñÊUˆfñ∆UˆÊEˆáGGˆÊfñvFU˜FÜU˜6÷U˜F&∆Rá6V∆bì†¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2Fó&V7F˜'ì†¢ñÊFWÇ“&˜WFU˜vUˆfñ∆W2ÜFó&V7F˜'íê¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"W&¬ñ‚ÜñÊFWÇÊ5˜W&íÇí¬bw∂˜&ñvñÁ“ˆñÊFWÇÊáF÷¬rì†¢vóFÇ6V∆bÁ7V%FW7BáW&√◊W&¬Á7∆óBÇs¢rï≥“ì†¢6ˆÁFWáB“'&˜w6W"ÊÊWuˆ6ˆÁFWáBÇê¢&WVW7G2“µ–¢6ˆÁFWáBÊˆ‚Çw&WVW7Br¬∆÷&F&WVW7C¢&WVW7G2ÊVÊBá&WVW7BÁW&¬íê¢6V∆bÁv∆≤Ü6ˆÁFWáBÊÊWu˜vRÇí¬W&¬ê¢6V∆bÊ76W'EG'VRÜ∆¬á"Á7F'G7vóFÇáW&¬Á'7∆óBÇrÚr¬ï≥“íf˜""ñ‚&WVW7G2í¬&WVW7G2ê¢6ˆÁFWáBÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¢2)Y)Y)Y	˘:R6˜W&6RÊV¬)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y ¢0¢2FÜRvVÊW&ñ26˜W&6RÊV¬áó6óñÁvV&ˆÚÁ6˜W&6U˜ÊV≈ˆáF÷¬≤6˜W&6RÊß2ívóFÇFÜRˆº:ñ÷ˆ‚7V2¬ˆff∆ñÊRÜfñ∆S¢ÚÚíÊB˜fW"ÖEE¢7FVB•4Ù‚ó2&VBvóFÇÊ¢2&WVW7B¬fWF6Ç6∑2FÜR7V2w2ˆÊRFG&W72ˆÊ6RÜÁ7vW&VBÜW&R'íFÜR'&˜w6W"w2˜v‚ÊWGv˜&≤∆ñW"¬ÊWfW"FÜR∆ófR6óFRí¬ÊBWfW'ífñ«W&Ró2fó6ñ&∆P¢2÷W76vR‚ñÁfˆ∂VBWá∆ñ6óF«í'íFÜR'&˜w6W"4í¶ˆ#≤÷ó76ñÊr∆ów&ñváBˆ'&˜w6W"ó2‚W'&˜"‡†§dïÇ“$ÙıBÚwFW7G2rÚvfóáGW&W2rÚw6˜W&6Rp•4ıU$4Uı5T2“'6U˜Fˆˆ‚ÇÑdïÇÚwˆ∂VíÁ7V2ÁFˆˆ‚ríÁ&VE˜FWáBÜVÊ6ˆFñÊs“wWFb”Çríê§DïEDÚ“ÑdïÇÚvFóGFÚÊß6ˆ‚ríÁ&VE˜FWáBÜVÊ6ˆFñÊs“wWFb”Çrê§DïEDıÙ‘B“ÑdïÇÚvFóGFÚÊ÷BríÁ&VE˜FWáBÜVÊ6ˆFñÊs“wWFb”Çrê§í“váGG3¢Ú˜ˆ∂VíÊ6Úˆí˜c"˜ˆ∂V÷ˆ‚Úp††¶FVb6˜W&6U˜vUˆfñ∆W2ÜFó&V7F˜'íì†¢26∆76ñ267&óB¬Ê˜BGóS÷÷ˆGV∆S¢'&˜w6W'2&∆ˆ6≤÷ˆGV∆R67&óG2g&ˆ“fñ∆S¢ÚÚÜ˜&ñvñ‚ÁV∆¬í‡¢&ˆGí“s∆÷ñ‚6∆73“'Ví◊vR#‚r≤6˜W&6U˜ÊV≈ˆáF÷¬Ö4ıU$4Uı5T2í≤s¬ˆ÷ñ„„«67&óB7&3“"‚ˆß2˜6˜W&6RÊß2#„¬˜67&óC‚p¢&ˆ˜B“FÇÜFó&V7F˜'íê¢á&ˆ˜BÚvñÊFWÇÊáF÷¬ríÁw&óFU˜FWáBá&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬773÷'VÊF∆VEˆ772Çíí¬VÊ6ˆFñÊs“wWFb”Çrê¢w&óFUˆß2á&ˆ˜Bê¢&WGW&‚&ˆ˜BÚvñÊFWÇÊáF÷¬p††¶6∆726˜W&6UÊVƒ'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢FVbv∆≤á6V∆b¬vR¬W&¬ì†¢W'&˜'2¬&WVW7G2“µ“¬µ–¢vRÊˆ‚ÇwvVW'&˜"r¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê†¢FVbÁ7vW"á&˜WFRì†¢&WVW7G2ÊVÊBÇá&˜WFRÁ&WVW7BÁW&¬¬&˜WFRÁ&WVW7BÊÜVFW'2ÊvWBÇv66WBrííê¢Ê÷R“&˜WFRÁ&WVW7BÁW&¬Á'7∆óBÇrÚr¬ï≤”–¢ñbÊ÷R”“vFóGFÚs†¢&˜WFRÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“v∆ñ6Fñˆ‚ˆß6ˆ‚r¬ÜVFW'3◊≤v66W72÷6ˆÁG&ˆ¬÷∆∆˜r÷˜&ñvñ‚s¢r¢w“¬&ˆGì‘DïEDÚê¢V∆ñbÊ÷R”“vÊ˜Rs†¢&˜WFRÊgV∆fñ∆¬á7FGW3”CB¬ÜVFW'3◊≤v66W72÷6ˆÁG&ˆ¬÷∆∆˜r÷˜&ñvñ‚s¢r¢w“¬&ˆGì“tÊ˜Bf˜VÊBrê¢V∆ñbÊ÷R”“váF÷¬s†¢&˜WFRÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“wFWáBˆáF÷¬r¬ÜVFW'3◊≤v66W72÷6ˆÁG&ˆ¬÷∆∆˜r÷˜&ñvñ‚s¢r¢w“¬&ˆGì“s∆áF÷√‚rê¢V«6S†¢&˜WFRÊ&˜'BÇvfñ∆VBrê†¢vRÊ6ˆÁFWáBÁ&˜WFRÑí≤r¢¢r¬Á7vW"í2FÜR6ˆÁFWáB¬6ÚFÜRÊWrF"˜V‚•4Ù‚÷∂W2ó2Á7vW&VBFˆ¢vRÊv˜FÚáW&¬ê¢ÊV¬“vRÊ∆ˆ6F˜"Çu∂FF◊Ví◊6˜W&6U“rê¢Ê÷R¬FWáB“ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷Ê÷U“rí¬ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R◊FWáE“rê¢˜WGWB¬W'&˜"¬7FGW2“ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷˜WGWE“rí¬ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷W'&˜%“rí¬ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R◊7FGW5“rê¢WáV7BÜ˜WGWBíÁFıˆ&UˆÜñFFV‚Çê¢WáV7BÜW'&˜"íÁFıˆ&UˆÜñFFV‚Çê†¢27FS¢ÊÚ&WVW7BB∆¬‡¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷WáG&7E“ríÊ6∆ñ6≤Çê¢WáV7BÜW'&˜"íÁFıˆÜfU˜FWáBÇu7FRFÜR•4Ù‚fó'7B‚rê¢FWáBÊfñ∆¬ÑDïEDÚê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷WáG&7E“ríÊ6∆ñ6≤Çê¢WáV7BÜ˜WGWBíÁFıˆÜfU˜FWáBÑDïEDıÙ‘BÁ'7G&óÇu∆‚ríê¢WáV7BÜW'&˜"íÁFıˆ&UˆÜñFFV‚Çê¢WáV7Bá7FGW2íÁFıˆ6ˆÁFñÂ˜FWáBÇvFóGFÚÇ33"í(	Bg&ˆ“7FVB•4Ù‚rê¢FWáBÊfñ∆¬Çw∂Ê˜Rrê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷WáG&7E“ríÊ6∆ñ6≤Çê¢WáV7BÜW'&˜"íÁFıˆÜfU˜FWáBÇw6˜W&6Ró2Ê˜B•4Ù‚rê¢WáV7BÜ˜WGWBíÁFıˆ&UˆÜñFFV‚Çê¢6V∆bÊ76W'DWV¬á&WVW7G2¬µ“ê†¢2fWF6É¢ˆÊR&WVW7B¬•4Ù‚66WFVB¬FÜR6÷R÷&∂F˜v‚‡¢Ê÷RÊfñ∆¬ÇrFóGFÚrê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷fWF6Ö“ríÊ6∆ñ6≤Çê¢WáV7BÜ˜WGWBíÁFıˆÜfU˜FWáBÑDïEDıÙ‘BÁ'7G&óÇu∆‚ríê¢WáV7Bá7FGW2íÁFıˆ6ˆÁFñÂ˜FWáBÇvfWF6ÜVBrê¢6V∆bÊ76W'DWV¬á&WVW7G2¬≤Ñí≤vFóGFÚr¬v∆ñ6Fñˆ‚ˆß6ˆ‚rï“ê†¢2WfW'ífñ«W&Ró2÷W76vR¬ÊB&BÊ÷R6VÊG2Ê˜FÜñÊr‡¢f˜"GóVB¬÷W76vRñ‚ÇÇvÊ˜Rr¬vÊ˜Bf˜VÊC¢Ê˜Rrí¬ÇváF÷¬r¬w6˜W&6Ró2Ê˜B•4Ù‚rí¬Çv&ˆˆ“r¬v6˜V∆BÊ˜BfWF6Çríì†¢Ê÷RÊfñ∆¬áGóVBê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷fWF6Ö“ríÊ6∆ñ6≤Çê¢WáV7BÜW'&˜"íÁFıˆ6ˆÁFñÂ˜FWáBÜ÷W76vRê¢WáV7BÜ˜WGWBíÁFıˆ&UˆÜñFFV‚Çê¢6VÁB“∆V‚á&WVW7G2ê¢Ê÷RÊfñ∆¬ÇvÊÚvírê¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷fWF6Ö“ríÊ6∆ñ6≤Çê¢WáV7BÜW'&˜"íÁFıˆÜfU˜FWáBÖ4ıU$4Uı5T5≤v÷ó76ñÊru“ê¢6V∆bÊ76W'DWV¬Ü∆V‚á&WVW7G2í¬6VÁBê†¢2˜V‚•4Ù„¢FÜR7V2w2FG&W72ñ‚ÊWrF"¬vóFÜ˜WB˜VÊW"˜"&VfW'&W"‡¢Ê÷RÊfñ∆¬ÇvFóGFÚrê¢vóFÇvRÊWáV7E˜˜WÇí2˜W†¢ÊV¬Ê∆ˆ6F˜"Çu∂FF◊6˜W&6R÷˜VÂ“ríÊ6∆ñ6≤Çê¢˜WÁf«VRÁvóEˆf˜%ˆ∆ˆE˜7FFRÇê¢6V∆bÊ76W'DWV¬á˜WÁf«VRÁW&¬¬í≤vFóGFÚrê¢6V∆bÊ76W'Dó4ÊˆÊRá˜WÁf«VRÊWf«VFRÇwvñÊF˜rÊ˜VÊW"ríê¢˜WÁf«VRÊ6∆˜6RÇê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê†¢FVbFW7Eˆˆff∆ñÊUˆÊEˆáGGá6V∆bì†¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2Fó&V7F˜'ì†¢ñÊFWÇ“6˜W&6U˜vUˆfñ∆W2ÜFó&V7F˜'íê¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“Ù∂WDVÊvñÊRá∆ów&ñváBÊ6á&ˆ÷óV“íÊ∆VÊ6ÇÇê¢G'ì†¢f˜"W&¬ñ‚ÜñÊFWÇÊ5˜W&íÇí¬bw∂˜&ñvñÁ“ˆñÊFWÇÊáF÷¬rì†¢6ˆÁFWáB“'&˜w6W"ÊÊWuˆ6ˆÁFWáBÇê¢G'ì†¢6V∆bÁv∆≤Ü6ˆÁFWáBÊÊWu˜vRÇí¬W&¬ê¢fñÊ∆«ì†¢6ˆÁFWáBÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê††¢2)Y)Y)Y	˘8Ç∆˜F«íU2÷ˆGV∆R7W∆ñVB'í‘¥î‘Ù‰Ú)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y)Y ¢2FÜRWÜó7FñÊrÖD‘¬÷˜VÁB6∆«2FÜR6ÊˆÊñ6¬&VÊFW&W#≤'&˜w6W"ˆ'6W'fFñˆÁ27Fíñ‚%D≤‡†¶6∆72∆˜F«î'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢DïDƒR“t‘¥î‘Ù‰Ú∆˜F«íiz^i Œä©‰$3#2p¢ÖÙƒ$T≈2“≤~yK>ä∏¥r¬~Z˙ûi˚¥#"u–†¢6∆76÷WFÜˆ@¢FVb6WEW6∆72Ü6«2ì†¢6«2Á&r“îƒ%ı$T‰DU$U"Á&VEˆ'óFW2Çê¢6«2Á&˜fñFW"“ß6ˆ‚Ê∆ˆG2ÇÖ$ÙıBÚv'Vñ∆Bˆ'&˜w6W"÷÷ˆGV∆W2˜∆˜F«íÊ'Vñ∆BÊß6ˆ‚ríÁ&VE˜FWáBÜVÊ6ˆFñÊs“wWFb”Çríê¢ñbÜ6Ü∆ñ"Á6Ü#SbÜ6«2Á&ríÊÜWÜFñvW7BÇí“6«2Á&˜fñFW%≤v'VÊF∆Ru’≤w6Ü#Sbu”†¢&ó6Rf«VTW'&˜"Çw&VÊFW&W"FñffW'2g&ˆ“FÜR6ÊˆÊñ6¬'Vñ∆B&V6VóBrê¢6«2Á∆ów&ñváB“7ñÊ5˜∆ów&ñváBÇíÁ7F'BÇê¢6«2Ê'&˜w6W"“vñe˜&V6˜&FW"Ê∆VÊ6Öˆ6á&ˆ÷óV“Ü6«2Á∆ów&ñváBê†¢6∆76÷WFÜˆ@¢FVbFV$F˜v‰6∆72Ü6«2ì†¢6«2Ê'&˜w6W"Ê6∆˜6RÇí2FÜR6Ü&VBG&ófW"7F˜2BWÜó@†¢FVbvUˆf˜"á6V∆b¬&r¬¢¬fñ√‘f«6R¬vñGFÉ”#É¬FÜV÷S“vvóFáV"÷∆ñ∂Rrì†¢g&ˆ“7v∆ñ"Ê'&˜w6W"ñ◊˜'B÷˜VÁEˆáF÷¿†¢vR“6V∆bÊ'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤wvñGFÇs¢vñGFÇ¬vÜVñváBs¢c“ê¢6V∆bÊFD6∆VÁWávRÊ6∆˜6Rê¢ñÊ≤“r3c#3#ÇrñbFÜV÷R”“vvóFáV"÷∆ñ∂RrV«6Rr6Ccv3Bp¢7V2“≤vFFs¢∑≤wGóRs¢w66GFW"r¬wÇs¢≥¬%“¬wís¢≥2¬E“¬v÷ˆFRs¢v÷&∂W'2w’“¿¢v∆ñ˜WBs¢≤wFóF∆Rs¢≤wFWáBs¢6V∆bÂDïDƒR¬vfˆÁBs¢≤w6ó¶Rs¢g◊“¿¢wvñGFÇs¢÷ñ‚ÉC¬vñGFÇ“3"í¬vÜVñváBs¢3¿¢vfˆÁBs¢≤vf÷ñ«ís¢VíÂTïÙdÙÂB¬w6ó¶Rs¢B¬v6ˆ∆˜"s¢ñÊ∑“¿¢wW%ˆ&v6ˆ∆˜"s¢w&v&É√√√ír¬w∆˜Eˆ&v6ˆ∆˜"s¢w&v&É√√√ír¿¢v÷&vñ‚s¢≤v¬s¢S¬w"s¢#R¬wBs¢c¬v"s¢S“¿¢wÜÜó2s¢≤wFñ6∂÷ˆFRs¢v'&ír¬wFñ6∑f«2s¢≥¬%“¬wFñ6∑FWáBs¢6V∆bÂÖÙƒ$T≈7◊◊–¢Fˆ7V÷VÁB“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷÷˜VÁEˆáF÷¬ÇvFóbr¬ñC“w∆˜Br¬÷ˆGV∆S“r‚˜∆˜F«íÊß2r¿¢VÁG'ì“w&VÊFW$fñwW&Rr¬&w3’∑7V5“¬GG'3◊≤v6∆72s¢wVí◊ÊV¬w“í¿¢FÜV÷S◊FÜV÷R¬773◊VíÊ6˜&Uˆ772áFÜV÷Ríê¢FVb6W'fRá&˜WFRì†¢ñb&˜WFRÁ&WVW7BÁW&¬”“váGG3¢Ú˜∆˜F«í◊FW7BÊñÁf∆ñBÚs†¢&˜WFRÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“wFWáBˆáF÷¬r¬&ˆGì÷Fˆ7V÷VÁBê¢V∆ñb&˜WFRÁ&WVW7BÁW&¬”“váGG3¢Ú˜∆˜F«í◊FW7BÊñÁf∆ñB˜∆˜F«íÊß2s†¢ñbfñ√†¢&˜WFRÊ&˜'BÇvfñ∆VBrê¢V«6S†¢&˜WFRÊgV∆fñ∆¬á7FGW3”#¬6ˆÁFVÁE˜GóS“v∆ñ6Fñˆ‚ˆ¶f67&óBr¬&ˆGì◊&r¿¢ÜVFW'3◊≤t66W72‘6ˆÁG&ˆ¬‘∆∆˜r‘˜&ñvñ‚s¢r¢w“ê¢V«6S†¢&˜WFRÊ&˜'BÇv&∆ˆ6∂VF'ñ6∆ñVÁBrê¢vRÁ&˜WFRÇr¢¢Ú¢r¬6W'fRê¢vRÊv˜FÚÇváGG3¢Ú˜∆˜F«í◊FW7BÊñÁf∆ñBÚr¬vóE˜VÁFñ√“v∆ˆBrê¢&WGW&‚vP†¢FVbFW7Eˆ6ÊˆÊñ6≈ˆ÷ˆGV∆U˜&VÊFW'5ˆß6ˆÂ˜vóFÜ˜WEˆˆv∆ˆ&¬á6V∆bì†¢g&ˆ“'F∂∆ñ"Á∆Ff˜&’ˆFFW"ñ◊˜'BWf«VFUˆ∆ñ˜WEˆ6ÜV6∑ˆñÁB¬∆ñ˜WEˆ6ÜV6∑ˆñÁ@¢g&ˆ“'F∂∆ñ"Á7fu˜FWáBñ◊˜'Bˆ'6W'fU˜7fu˜FWá@†¢WfñFVÊ6R“FÇÇv'Vñ∆Bˆw&FñÚ÷Fˆ“˜∆˜F«í◊7fr◊FWáBÊß6ˆ‚rê¢WfñFVÊ6RÁ&VÁBÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢&W˜'B“≤v'&˜w6W"s¢6V∆bÊ'&˜w6W"ÁfW'6ñˆ‚¬w&˜fñFW"s¢6V∆bÁ&˜fñFW"¿¢v6ˆ◊∆WFRs¢f«6R¬v66W2s¢µ◊–†¢FVb6fRÇì†¢WfñFVÊ6RÁw&óFU˜FWáBÜß6ˆ‚ÊGV◊2á&W˜'B¬VÁ7W&Uˆ66ñì‘f«6R¬ñÊFVÁC”"í≤u∆‚r¬VÊ6ˆFñÊs“wWFb”Çrê†¢6fRÇê¢f˜"FÜV÷Rñ‚ÇvvóFáV"÷∆ñ∂Rr¬v÷ˆFW&‚rì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vóFÇ6V∆bÁ7V%FW7BáFÜV÷S◊FÜV÷R¬vñGFÉ◊vñGFÇì†¢66R“≤wFÜV÷Rs¢FÜV÷R¬wvñGFÇs¢vñGFÇ¬v6ˆ◊∆WFRs¢f«6R¬vˆ'6W'fFñˆÁ2s¢µ◊–¢&W˜'E≤v66W2u“ÊVÊBÜ66Rê¢6fRÇê¢vR“6V∆bÁvUˆf˜"á6V∆bÁ&r¬vñGFÉ◊vñGFÇ¬FÜV÷S◊FÜV÷Rê¢vRÁvóEˆf˜%˜6V∆V7F˜"Çr7∆˜BÁˆñÁBrê¢vRÊWf«VFRÇvFˆ7V÷VÁBÊfˆÁG2Á&VGírê¢fW'6ñˆ‚“vRÊWf«VFRÇvñ◊˜'BÇ"‚˜∆˜F«íÊß2"íÁFÜV‚Ü÷ˆGV∆R”‚÷ˆGV∆RÊFVfV«BÁfW'6ñˆ‚írê¢66U≤w∆˜F«ï˜fW'6ñˆ‚u““fW'6ñˆ‡¢6V∆bÊ76W'Dó4ñÁ7FÊ6RáfW'6ñˆ‚¬7G"ê¢6V∆bÊ76W'E&VvWÇáfW'6ñˆ‚¬"uÂ∆Bµ¬Â∆Bµ¬Â∆B≤rê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwGóVˆbv∆ˆ&≈FÜó2Â∆˜F«írí¬wVÊFVfñÊVBrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7∆˜BÁˆñÁBríÊ6˜VÁBÇí¬"ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7∆˜BÊwFóF∆RríÁFWáEˆ6ˆÁFVÁBÇí¬6V∆bÂDïDƒRê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7∆˜BÁáFñ6≤FWáBríÊ∆≈˜FWáEˆ6ˆÁFVÁG2Çí¬6V∆bÂÖÙƒ$T≈2ê¢FF“vRÊ∆ˆ6F˜"Çr7∆˜BríÊWf«VFRÇvR”‚RÊFFrê¢66U≤vFFu““FF¢∆&V«2“vRÊ∆ˆ6F˜"Çr7∆˜BÊwFóF∆R¬7∆˜BÁáFñ6≤FWáB¬7∆˜BÁóFñ6≤FWáBrê†¢FVbˆ'6W'fRáÜ6Rì†¢2∆˜F«íw25dr∆ñW'2&RG&Á7&VÁB˜fW"5t"w2˜VRÊV¬‡¢2%D≤˜vÁ2G&Á6f˜&÷VBFWáB˜ñÁC≤FÜó26ˆÁ7V÷W"˜vÁ2WáV7FVB∆&V«2ÊBFF‡¢&W7V«B“ˆ'6W'fU˜7fu˜FWáBÜ∆&V«2¬&6∂w&˜VÊE˜6V∆V7F˜#“r7∆˜Br¿¢÷ñÊñ◊V’ˆ775˜É”"¬÷ñÊñ◊V’ˆ6ˆÁG&7C”B„Rê¢66U≤vˆ'6W'fFñˆÁ2u“ÊVÊBá≤wÜ6Rs¢Ü6R¬¢ß&W7V«G“ê¢6fRÇí2∂VW÷V7W&VBfñ«W&W2&Vf˜&R76W'FñˆÁ2ñÁFW''WBFÜR66R‡¢&WGW&‚&W7V«@†¢&6V∆ñÊR“ˆ'6W'fRÇv&6V∆ñÊRrê¢6V∆bÊ76W'DWV¬Ü&6V∆ñÊU≤w7FGW2u“¬w72r¬&6V∆ñÊRê¢6V∆bÊ76W'Dw&VFW$WV¬Ü&6V∆ñÊU≤v6˜VÁBu“¬B¬&6V∆ñÊRê¢FóF∆R“vRÊ∆ˆ6F˜"Çr7∆˜BÊwFóF∆Rrê¢7Gñ∆R“FóF∆RÊvWEˆGG&ñ'WFRÇw7Gñ∆Rrê¢f˜"&˜W'GïˆÊ÷R¬f«VR¬fñ«W&Rñ‚Ä¢ÇvfˆÁB◊6ó¶Rr¬sÇr¬vfˆÁEˆ775˜Çrí¿¢Çvfñ∆¬÷˜6óGír¬s„r¬v6ˆÁG&7E˜&FñÚrí¿¢ì†¢G'ì†¢FóF∆RÊWf«VFRÇrÜR¬&w2í”‚RÁ7Gñ∆RÁ6WE&˜W'GíÇ‚‚Ê&w2ír¬∑&˜W'GïˆÊ÷R¬f«VU“ê¢'&ˆ∂V‚“ˆ'6W'fRá&˜W'GïˆÊ÷Rê¢6V∆bÊ76W'DWV¬Ü'&ˆ∂VÂ≤w7FGW2u“¬vfñ¬r¬'&ˆ∂V‚ê¢6V∆bÊ76W'EG'VRÜÁíÜfñ«W&Rñ‚óFV’≤vfñ∆VBu“f˜"óFV“ñ‚'&ˆ∂VÂ≤vóFV◊2u“í¬'&ˆ∂V‚ê¢fñÊ∆«ì†¢FóF∆RÊWf«VFRÇrÜR¬7Gñ∆Rí”‚7Gñ∆R””“ÁV∆¬ÚRÁ&V÷˜fTGG&ñ'WFRÇ'7Gñ∆R"í¢RÁ6WDGG&ñ'WFRÇ'7Gñ∆R"¬7Gñ∆Rír¬7Gñ∆Rê¢&W7F˜&VB“ˆ'6W'fRÇw&W7F˜&VB“r≤&˜W'GïˆÊ÷Rê¢6V∆bÊ76W'DWV¬á&W7F˜&VE≤w7FGW2u“¬w72r¬&W7F˜&VBê¢6V∆bÊ76W'DWV¬Ö∂óFV’≤v∆&V¬u“f˜"óFV“ñ‚&W7F˜&VE≤vóFV◊2u’“¿¢∂óFV’≤v∆&V¬u“f˜"óFV“ñ‚&6V∆ñÊU≤vóFV◊2u’“ê¢2ˆÊRvVˆ÷WG'í&V6VóBW"7FFR¬ñÊFWVÊFVÁBˆbFÜRñÁB6ÜV6∑2‡¢2W6RfóÜVB∆&V¬ñFVÁFóFñW2¬Ê˜B6V∆V7F˜"∆ó7BñÊfW'&VBg&ˆ“FÜR&V6VóB‡¢6V∆V7F˜'2“≤r7∆˜BÊwFóF∆Rr¿¢r7∆˜BÁáFñ6≥¶ÁFÇ÷ˆb◊GóRÉíFWáBr¿¢r7∆˜BÁáFñ6≥¶ÁFÇ÷ˆb◊GóRÉ"íFWáBu–¢Fñ6∑2“∑vRÊ∆ˆ6F˜"á6V∆V7F˜"íf˜"6V∆V7F˜"ñ‚6V∆V7F˜'5≥•’–¢6V∆bÊ76W'DWV¬Ö∑Fñ6≤ÁFWáEˆ6ˆÁFVÁBÇíf˜"Fñ6≤ñ‚Fñ6∑5“¬6V∆bÂÖÙƒ$T≈2ê¢66U≤v∆ñ˜WBu““∑–†¢FVbvVˆ÷WG'íáÜ6Rì†¢&V6VóB“∆ñ˜WEˆ6ÜV6∑ˆñÁBávR¬6V∆V7F˜'2¬GW&FñˆÂˆ◊3”¬F&vWG3’µ“ê¢66U≤v∆ñ˜WBu’∑Ü6U““&V6Vó@¢6fRÇê¢6V∆bÊ76W'EG'VRá&V6VóE≤v6ˆ◊∆WFRu“¬&V6VóBê¢6V∆bÊ76W'DWV¬á&V6VóE≤wVÊ÷F6ÜVBu“¬µ“¬&V6VóBê¢6V∆bÊ76W'DWV¬Ü∆V‚á&V6VóE≤v&˜ÜW2u“í¬∆V‚á6V∆V7F˜'2í¬&V6VóBê¢&WGW&‚&V6Vó@†¢Ê˜&÷≈ˆ∆ñ˜WB“vVˆ÷WG'íÇv&6V∆ñÊRrê¢6V∆bÊ76W'EG'VRÜWf«VFUˆ∆ñ˜WEˆ6ÜV6∑ˆñÁBÜÊ˜&÷≈ˆ∆ñ˜WBï≤vˆ≤u“¬Ê˜&÷≈ˆ∆ñ˜WBê¢2∆˜F«í˜6óFñˆÁ2Fñ6∑2vóFÇG&Á6f˜&◊2‚÷˜fRˆÊRˆÁFÚFÜR˜FÜW"¿¢2vóFÜ˜WB6ÜÊvñÊrVóFÜW"∆&V¬˜"FÜRVÊFW&«ññÊrfñwW&RFF‡¢fó'7E˜G&Á6f˜&“¬6V6ˆÊE˜G&Á6f˜&““∑Fñ6≤ÊvWEˆGG&ñ'WFRÇwG&Á6f˜&“ríf˜"Fñ6≤ñ‚Fñ6∑5–¢6V∆bÊ76W'Dó4Ê˜DÊˆÊRÜfó'7E˜G&Á6f˜&“ê¢6V∆bÊ76W'Dó4Ê˜DÊˆÊRá6V6ˆÊE˜G&Á6f˜&“ê¢6V∆bÊ76W'DÊ˜DWV¬Üfó'7E˜G&Á6f˜&“¬6V6ˆÊE˜G&Á6f˜&“ê¢G'ì†¢Fñ6∑5≥“ÊWf«VFRÇrÜR¬f«VRí”‚RÁ6WDGG&ñ'WFRÇ'G&Á6f˜&“"¬f«VRír¬fó'7E˜G&Á6f˜&“ê¢˜fW&∆“vVˆ÷WG'íÇwFñ6≤÷˜fW&∆rê¢6V∆bÊ76W'Df«6RÜWf«VFUˆ∆ñ˜WEˆ6ÜV6∑ˆñÁBÜ˜fW&∆ï≤vˆ≤u“¬˜fW&∆ê¢6V∆bÊ76W'EG'VRÜÁíá6WBáu≤w6V∆V7F˜'2u“í”“6WBá6V∆V7F˜'5≥•“ê¢f˜"rñ‚˜fW&∆≤v˜fW&∆2u“í¬˜fW&∆ê¢fñÊ∆«ì†¢Fñ6∑5≥“ÊWf«VFRÇrÜR¬f«VRí”‚RÁ6WDGG&ñ'WFRÇ'G&Á6f˜&“"¬f«VRír¬6V6ˆÊE˜G&Á6f˜&“ê†¢26∆óFÜR7GV¬FóF∆RvñÁ7BóG2˜v‚5drfñWw˜'BÊB÷˜fRó@¢2&WñˆÊBFÜRvR‚ÊVóFÜW"ñÁB72Ê˜"˜fW&∆W&÷ó76ñˆ‡¢2÷íGW&‚FÜó26W&FRvVˆ÷WG'ífV«BñÁFÚ7V66W72‡¢˜&ñvñÊ≈˜Ç“FóF∆RÊvWEˆGG&ñ'WFRÇwÇrê¢˜vÊW%˜7Gñ∆R“FóF∆RÊWf«VFRÇvR”‚RÊ˜vÊW%5dtV∆V÷VÁBÊvWDGG&ñ'WFRÇ'7Gñ∆R"írê¢G'ì†¢FóF∆RÊWf«VFRÇvR”‚∂RÊ˜vÊW%5dtV∆V÷VÁBÁ7Gñ∆RÊ˜fW&f∆˜s“&ÜñFFV‚#∂RÁ6WDGG&ñ'WFRÇ'Ç"¬"”"ó“rê¢˜WG6ñFR“vVˆ÷WG'íÇwFóF∆R÷6∆óVB÷˜WG6ñFRrê¢6V∆bÊ76W'EG'VRá≤&˜WG6ñFS¢"≤6V∆V7F˜'5≥“¬&6∆óVC¢"≤6V∆V7F˜'5≥◊–¢√“6WBÜ˜WG6ñFU≤vfñ∆VBu“í¬˜WG6ñFRê¢6V∆bÊ76W'Df«6RÜWf«VFUˆ∆ñ˜WEˆ6ÜV6∑ˆñÁBÜ˜WG6ñFR¬∆∆˜uˆ˜fW&∆’G'VRï≤vˆ≤u“¬˜WG6ñFRê¢fñÊ∆«ì†¢FóF∆RÊWf«VFRÇrÜR¬í”‚∂6ˆÁ7B7fs÷RÊ˜vÊW%5dtV∆V÷VÁC≤p¢v≥“””“ÁV∆¬ÚRÁ&V÷˜fTGG&ñ'WFRÇ'Ç"í¢RÁ6WDGG&ñ'WFRÇ'Ç"¬≥“ì≤p¢v≥“””“ÁV∆¬Ú7frÁ&V÷˜fTGG&ñ'WFRÇ'7Gñ∆R"í¢7frÁ6WDGG&ñ'WFRÇ'7Gñ∆R"¬≥“ó“r¿¢∂˜&ñvñÊ≈˜Ç¬˜vÊW%˜7Gñ∆U“ê¢&W7F˜&VEˆ∆ñ˜WB“vVˆ÷WG'íÇw&W7F˜&VBrê¢6V∆bÊ76W'EG'VRÜWf«VFUˆ∆ñ˜WEˆ6ÜV6∑ˆñÁBá&W7F˜&VEˆ∆ñ˜WBï≤vˆ≤u“¬&W7F˜&VEˆ∆ñ˜WBê¢6V∆bÊ76W'DWV¬Ö∑Fñ6≤ÁFWáEˆ6ˆÁFVÁBÇíf˜"Fñ6≤ñ‚Fñ6∑5“¬6V∆bÂÖÙƒ$T≈2ê¢&Wfñ˜W5ˆáF÷¬“FóF∆RÊWf«VFRÇvR”‚RÊñÊÊW$ÖD‘¬rê¢FóF∆UˆñÊFWÜW2“∂íf˜"í¬óFV“ñ‚VÁV÷W&FRÜ&6V∆ñÊU≤vóFV◊2u“íñbóFV’≤v∆&V¬u“”“6V∆bÂDïDƒU–¢6V∆bÊ76W'DWV¬Ü∆V‚áFóF∆UˆñÊFWÜW2í¬¬&6V∆ñÊRê¢f˜"Ü6R¬f«VRñ‚Ä¢Çv&∆Ê≤◊FóF∆Rr¬u«S«S3«Srí¿¢Çw¶W&Ú◊vñGFÇ◊76R◊FóF∆Rr¬u«S«S#%«S3«Srí¿¢Çwv˜&B÷¶ˆñÊW"◊FóF∆Rr¬u«S«S#c«S3«Srí¿¢ì†¢G'ì†¢FóF∆RÊWf«VFRÇrÜR¬f«VRí”‚RÁFWáD6ˆÁFVÁB“f«VRr¬f«VRê¢'&ˆ∂V‚“ˆ'6W'fRáÜ6Rê¢6V∆bÊ76W'DWV¬Ü'&ˆ∂VÂ≤w7FGW2u“¬vfñ¬r¬'&ˆ∂V‚ê¢6V∆bÊ76W'DWV¬Ü'&ˆ∂VÂ≤v6˜VÁBu“¬&6V∆ñÊU≤v6˜VÁBu“¬'&ˆ∂V‚ê¢óFV““'&ˆ∂VÂ≤vóFV◊2u’∑FóF∆UˆñÊFWÜW5≥’–¢6V∆bÊ76W'Dw&VFW"ÜóFV’≤vGfÊ6Ru“¬¬óFV“ê¢6V∆bÊ76W'Dñ‚Çv&∆Êµˆ∆&V¬r¬óFV’≤vfñ∆VBu“¬óFV“ê¢fñÊ∆«ì†¢FóF∆RÊWf«VFRÇrÜR¬áF÷¬í”‚RÊñÊÊW$ÖD‘¬“áF÷¬r¬&Wfñ˜W5ˆáF÷¬ê¢&W7F˜&VB“ˆ'6W'fRÇw&W7F˜&VB“r≤Ü6Rê¢6V∆bÊ76W'DWV¬á&W7F˜&VE≤w7FGW2u“¬w72r¬&W7F˜&VBê¢6V∆bÊ76W'DWV¬Ö∂óFV’≤v∆&V¬u“f˜"óFV“ñ‚&W7F˜&VE≤vóFV◊2u’“¿¢∂óFV’≤v∆&V¬u“f˜"óFV“ñ‚&6V∆ñÊU≤vóFV◊2u’“ê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7∆˜BríÊWf«VFRÇvR”‚RÊFFrí¬FFê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7∆˜BÁˆñÁBríÊ6˜VÁBÇí¬"ê¢66U≤v6ˆ◊∆WFRu““G'VP¢6fRÇê¢&W˜'E≤v6ˆ◊∆WFRu““∆V‚á&W˜'E≤v66W2u“í”“BÊB∆¬Ü66U≤v6ˆ◊∆WFRu“f˜"66Rñ‚&W˜'E≤v66W2u“ê¢6fRÇê†¢FVbFW7Eˆ÷ˆGV∆Uˆfñ«W&Uˆ6ÊÊ˜EˆG&u˜FÜUˆfñwW&Rá6V∆bì†¢vR“6V∆bÁvUˆf˜"á6V∆bÁ&r¬fñ√’G'VRê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇwGóVˆb∆˜F«írí¬wVÊFVfñÊVBrê¢6V∆bÊ76W'DWV¬ávRÊ∆ˆ6F˜"Çr7∆˜B7frríÊ6˜VÁBÇí¬ê††¶6∆72ÖD‘ƒñ◊˜'E6◊∆T'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢FVbFW7EˆF˜vÊ∆ˆEˆFó7FñÊwVó6ÜW5˜6◊∆U˜7FUˆÊEˆfñ∆Rá6V∆bì†¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2F◊¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢&ˆ˜B“FÇáF◊ê¢f˜"Ê÷R¬FFñ‚VíÊáF÷≈ˆñ◊˜'Eˆfñ∆W2ÇíÊóFV◊2Çì†¢FÇ“&ˆ˜BÚÊ÷P¢FÇÁ&VÁBÊ÷∂Fó"á&VÁG3’G'VR¬WÜó7Eˆˆ≥’G'VRê¢FÇÁw&óFUˆ'óFW2ÜFFê¢˜&ñvñ‚“6V∆bÊVÁFW$6ˆÁFWáBá6W'fU˜7FFñ2á&ˆ˜Bíê¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢6V∆bÊFD6∆VÁWÜ'&˜w6W"Ê6∆˜6Rê¢vR“'&˜w6W"ÊÊWu˜vRÜ66WEˆF˜vÊ∆ˆG3’G'VR¬fñWw˜'C◊≤'vñGFÇ#¢3ì¬&ÜVñváB#¢ÉC“ê¢vRÊv˜FÚÜ˜&ñvñ‚ê†¢FVbF˜vÊ∆ˆFVEˆñÁWBÇì†¢'WGFˆ‚“vRÊ∆ˆ6F˜"Ç"6F˜vÊ∆ˆB"ê¢WáV7BÜ'WGFˆ‚íÁFıˆ&UˆVÊ&∆VBÇê¢vóFÇvRÊWáV7EˆF˜vÊ∆ˆBÇí2ñÊfÛ†¢'WGFˆ‚Ê6∆ñ6≤Çê¢ñ∆ˆB“ß6ˆ‚Ê∆ˆG2ÜñÊfÚÁf«VRÁFÇÇíÁ&VE˜FWáBÜVÊ6ˆFñÊs“'WFb”Ç"íê¢6V∆bÊ76W'DWV¬Üß6ˆ‚Ê∆ˆG2ávRÊ∆ˆ6F˜"Ç"7&˜fVÊÊ6R"íÊñÊÊW%˜FWáBÇíï≤&ñÁWB%“¬ñ∆ˆE≤&ñÁWB%“ê¢ñbñ∆ˆE≤&ñÁWB%’≤&∂ñÊB%“”“'6◊∆R#†¢6V∆bÊ76W'Dñ‚Ç$ÖD‘Œih~iªéX˘nãÎŒ8Ó8+^8;>89~8:≤"¬ñ∆ˆE≤&WáG&7Fñˆ‚%’≤'FWáB%“ê¢6V∆bÊ76W'Dó4ÊˆÊRáñ∆ˆE≤'6Ê6Ü˜B%’≤&fWF6ÜVEˆB%“ê¢&WGW&‚ñ∆ˆE≤&ñÁWB%–†¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆFVEˆñÁWBÇí¬≤&∂ñÊB#¢'6◊∆R"¬&Ê÷R#¢ÊˆÊW“ê¢vRÊ∆ˆ6F˜"Ç"6áF÷¬÷ñÁWB"íÊfñ∆¬Ç#∆'Fñ6∆S„∆ÉÂ7FVC¬ˆÉ„¬ˆ'Fñ6∆S‚"ê¢vRÊ∆ˆ6F˜"Ç"77FR÷∆ˆB"íÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆFVEˆñÁWBÇí¬≤&∂ñÊB#¢'7FR"¬&Ê÷R#¢ÊˆÊW“ê¢vRÊ∆ˆ6F˜"Ç"6fñ∆R÷ñÁWB"íÁ6WEˆñÁWEˆfñ∆W2á∞¢&Ê÷R#¢&∆ˆ6¬ÊáF÷¬"¬&÷ñ÷UGóR#¢'FWáBˆáF÷¬"¬&'VffW"#¢"#∆'Fñ6∆S„∆É‰∆ˆ6√¬ˆÉ„¬ˆ'Fñ6∆S‚"¿¢“ê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆFVEˆñÁWBÇí¬≤&∂ñÊB#¢&fñ∆R"¬&Ê÷R#¢&∆ˆ6¬ÊáF÷¬'“ê¢vRÊ∆ˆ6F˜"Ç"76◊∆R"íÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ÜF˜vÊ∆ˆFVEˆñÁWBÇí¬≤&∂ñÊB#¢'6◊∆R"¬&Ê÷R#¢ÊˆÊW“ê††¶6∆72ÊFófTîÙ'&˜w6W%FW7G2áVÊóGFW7BÂFW7D66Rì†¢FVbFW7E˜v˜&∂&VÊ6Ö˜&V˜VÊVE˜&W6WE˜&WVó&W5ˆ6ˆÊfó&÷FñˆÂˆ&Vf˜&U˜&VG&rá6V∆bì†¢2&V¬vVÊW&FVBVFóF˜"¬6F∆ˆwVR¬w&ñBf∆ñFF˜"¬fñ∆R6Üˆ˜6W"Ê@¢2∆ñ'&'í∆ó7FVÊW"‚∂VWFÜó2óÜV¬÷ˆÊ«ífóáGW&RñÊFWVÊFVÁBˆbFÜP¢26ˆÁ7V÷W"÷˜vÊVB6∆ñFR÷ˆFV¬áFÜRFW7BÊWfW"∆6W2'Bˆ‚6∆ñFRí‡¢÷6∑2“Ç&6∆˜VB"¬'G&ñÊv∆R"¬&Fñ÷ˆÊB"ê¢&VÊFW&VB“∂÷6≥¢óÜV≈ˆw&ñBÁóÜV≈ˆw&ñE˜&VÊFW"Ü÷6≤¬$3"¬&Ê˜&÷¬"¬3"íf˜"÷6≤ñ‚÷6∑7–¢&˜w2¬w&ñG2“µ“¬∑–¢f˜"÷6≤¬w&ñBñ‚&VÊFW&VBÊóFV◊2Çì†¢w&ñG5∂b'∂÷6∑“ˆÊ˜&÷¬Û3"%““∆ó7Bá&ÊvRÜ∆V‚á&˜w2í¬∆V‚á&˜w2í≤w&ñE≤&ÜVñváB%“íê¢&˜w2ÊWáFVÊBÇ""Ê¶ˆñ‚Ü÷á7G"¬&˜rííf˜"&˜rñ‚w&ñE≤'óÜV«2%“ê¢6F∆ˆr“≤&÷6∑2#¢÷6∑2¬&VffV7G2#¢≤&Ê˜&÷¬%“¬'6ó¶W2#¢≥3%“¿¢'∆WGFW2#¢≤$3#¢&VÊFW&VE≤&6∆˜VB%’≤&6ˆ∆˜'2%◊“¿¢&∆&V«2#¢≤$3#¢$3'“¬&w&ñG2#¢w&ñG7–¢vVÊW&FVB“v"Áv˜&∂&VÊ6Ö˜vW2á∑“¬á&˜w2¬6F∆ˆríï≤&ñÊFWÇÊáF÷¬%“ÊFV6ˆFRÇê¢76WG2“v"Áv˜&∂&VÊ6Ö˜7FFñ5ˆ76WG2Çê¢67&óB“76WG5≤'7GVFñÚÊß2%“ÊFV6ˆFRÇíÁ7∆óBÇ"Ú¢*»~˚àÚó6óñÁvV&ˆÚ¢Ú"¬ï≥–¢vVÊW&FVB“vVÊW&FVBÁ&W∆6RÇs«67&óBFVfW"7&3“&÷ˆFV¬Êß2#„¬˜67&óC‚r¬rrê¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2Fó&V7F˜'ì†¢&ˆ˜B“FÇÜFó&V7F˜'íê¢á&ˆ˜BÚ&ñÊFWÇÊáF÷¬"íÁw&óFU˜FWáBÜvVÊW&FVB¬VÊ6ˆFñÊs“'WFb”Ç"ê¢á&ˆ˜BÚ'7Gñ∆RÊ772"íÁw&óFUˆ'óFW2Ü76WG5≤'7Gñ∆RÊ772%“ê¢á&ˆ˜BÚ'7GVFñÚÊß2"íÁw&óFU˜FWáBÇ&6ˆÁ7B7GVFñÙ6˜&R“∑”µ∆‚"≤67&óB¬VÊ6ˆFñÊs“'WFb”Ç"ê¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“'&˜w6W%ˆVÊvñÊRá∆ów&ñváBíÊ∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢É“ê¢Fñ∆ˆw2¬W'&˜'2“µ“¬µ–¢66WB“f«6P†¢FVbÁ7vW"ÜFñ∆ˆrì†¢Fñ∆ˆw2ÊVÊBÜFñ∆ˆrÁGóRê¢Fñ∆ˆrÊ66WBÇíñb66WBV«6RFñ∆ˆrÊFó6÷ó72Çê†¢vRÊˆ‚Ç&Fñ∆ˆr"¬Á7vW"ê¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆñÊFWÇÊáF÷¬"ê¢ñ6∂W"“vRÊ∆ˆ6F˜"Ç"7óÜV¬÷∆ñ'&'í"ê¢ñ6∂W"Á6V∆V7Eˆ˜Fñˆ‚Ç'G&ñÊv∆R"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÉÚÊw&ñBÊ÷6≤””“wG&ñÊv∆Rr"ê¢ñ6∂W"Á6V∆V7Eˆ˜Fñˆ‚Ç&Fñ÷ˆÊB"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÉÚÊw&ñBÊ÷6≤””“vFñ÷ˆÊBr"ê¢6V∆bÊ76W'DWV¬ÜFñ∆ˆw2¬µ“í2VÁF˜V6ÜVBvVÊW&FVB&W6WG27Fí&ˆ◊B÷g&VP¢&Vf˜&R“vRÊWf«VFRÇ'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊw&ñB"ê¢6V∆bÊ76W'DWV¬Ü&Vf˜&U≤'&W6◊∆ñÊr%“¬'&ˆ6VGW&≈ˆ÷6≤"ê¢vóFÇvRÊWáV7EˆF˜vÊ∆ˆBÇí2WfVÁC†¢vRÊ∆ˆ6F˜"Ç"6w&ñB÷ß6ˆ‚"íÊ6∆ñ6≤Çê¢Wá˜'FVB“WfVÁBÁf«VRÁFÇÇê¢6V∆bÊ76W'DWV¬Üß6ˆ‚Ê∆ˆG2ÜWá˜'FVBÁ&VE˜FWáBÇíí¬&Vf˜&Rê¢vRÊ∆ˆ6F˜"Ç"6w&ñB÷fñ∆R"íÁ6WEˆñÁWEˆfñ∆W2ÜWá˜'FVBê¢WáV7BávRÊ∆ˆ6F˜"Ç"7óÜV¬◊7FGW2"ííÁFıˆÜfU˜FWáBÇ.8+8:Æ88>88î•4ÙÓ8).ä™ﬁ8˛ãÎŒ8˛8Ó8~8˛8""ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊw&ñB"í¬&Vf˜&Rê†¢ñ6∂W"Á6V∆V7Eˆ˜Fñˆ‚Ç'G&ñÊv∆R"ê¢6V∆bÊ76W'DWV¬ÜFñ∆ˆw2¬≤&6ˆÊfó&“%“ê¢WáV7Báñ6∂W"íÁFıˆÜfU˜f«VRÇ&Fñ÷ˆÊB"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊw&ñB"í¬&Vf˜&Rê†¢66WB“G'VP¢ñ6∂W"Á6V∆V7Eˆ˜Fñˆ‚Ç'G&ñÊv∆R"ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊw&ñBÊ÷6≤””“wG&ñÊv∆Rr"ê¢6V∆bÊ76W'DWV¬ÜFñ∆ˆw2¬≤&6ˆÊfó&“"¬&6ˆÊfó&“%“ê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇ'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊVFóFVB"íê¢vRÊ∆ˆ6F˜"Ç"7VÊFÚ÷w&ñB"íÊ6∆ñ6≤Çê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊw&ñBÊ÷6≤””“vFñ÷ˆÊBr"ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊw&ñB"í¬&Vf˜&Rê¢6V∆bÊ76W'EG'VRávRÊWf«VFRÇ'vñÊF˜r‰ó&ˆÊ÷FUv˜&∂&VÊ6ÇÊVFóFVB"íê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆFW6ñvÂˆ6Üˆñ6Uˆfˆ∆∆˜w5ˆ∆FUˆÊEˆV&«ïˆ6á&ˆ÷UˆÜ˜7FñÊrá6V∆bì†¢""%FÜR6÷R&V¬6ˆÁG&ˆ«2v˜&≤vÜV‚fñWr&ñÊG2&Vf˜&R˜"gFW"FÜR6á&ˆ÷R‚"" ¢g&ˆ“FW7E˜vW2ñ◊˜'BDU4îtÂı5T2¬DU4îtÂıdÙ4%Tƒ%ê¢FW6ñv‚“VíÁf∆ñFFUˆFW6ñvÂ˜&W6WG2ÑDU4îtÂı5T2¬¢§DU4îtÂıdÙ4%Tƒ%íê¢6Üˆñ6W2“≤á≤&ñB%“¬≤&∆&V¬%“íf˜"ñ‚FW6ñvÂ≤'&W6WG2%’–¢6WGFñÊr“≤&∂Wí#¢'6ñ◊V∆Fñˆ‚÷FW6ñv‚"¬&∆&V¬#¢$FW6ñv‚"¿¢&˜FñˆÁ2#¢∑≤'f«VR#¢∂Wí¬&∆&V¬#¢∆&V«“f˜"∂Wí¬∆&V¬ñ‚6Üˆñ6W5◊–¢6á&ˆ÷R“VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬≤'fñWw2#¢≤'6ñ◊V∆Fñˆ‚#¢≤'6WGFñÊw2#¢∑6WGFñÊu◊◊◊“ê¢∆ˆ6¬“VíÊG&gE˜6V∆V7BÜ6Üˆñ6W2¬∂Wì“'6ñ◊V∆Fñˆ‚÷FW6ñv‚"¬ñC“&∆ˆ6¬÷FW6ñv‚"¬∆&V√“$FW6ñv‚"¬6V∆V7FVC“&ñ6ˆÊñ2"ê¢&ˆGí“Ü6á&ˆ÷U≤&áF÷¬%“≤s∆÷ñ‚ñC“'6ñ◊V∆Fñˆ‚"FF◊Ví÷FW6ñv‚◊66˜S“'6ñ◊V∆Fñˆ‚"FF◊Ví÷FW6ñv„“&ñ6ˆÊñ2#‚p¢s∆FóbFF◊Ví÷FW6ñv‚÷∆ˆ6√‚r≤∆ˆ6¬≤s¬ˆFóc„∆FóbFF◊Ví÷FW6ñv‚◊v˜&∑76S‚p¢s«6V7Fñˆ‚FF◊Ví÷FW6ñv‚◊&Vvñˆ„“&6ˆÊFóFñˆÁ2"FF◊Ví÷FW6ñv‚÷÷˜f&∆S„∆ñÁWBñC“&G&gB"f«VS“&∂VW#„¬˜6V7Fñˆ„‚p¢s«6V7Fñˆ‚FF◊Ví÷FW6ñv‚◊&Vvñˆ„“&ˆ'6W'fFñˆ‚#„∆6Áf2ñC“&∆ófR"vñGFÉ“#Ç"ÜVñváC“#Ç#„¬ˆ6Áf3„¬˜6V7Fñˆ„‚p¢s«6V7Fñˆ‚FF◊Ví÷FW6ñv‚◊&Vvñˆ„“'&W7V«B#Â&W7V«C¬˜6V7Fñˆ„„¬ˆFóc„¬ˆ÷ñ„„∆÷ñ‚ñC“&˜FÜW""ÜñFFV„‰˜FÜW#¬ˆ÷ñ„‚rê¢67&óB“"" ¶ñ◊˜'B∂&ñÊDFW6ñvÂ&W6WG7“g&ˆ“r‚ˆß2˜&V6˜&G2Êß2s∞¶ñ◊˜'B∂&ñÊD6á&ˆ÷W“g&ˆ“r‚ˆß2ˆ6á&ˆ÷RÊß2s∞¶6ˆÁ7B&ˆ˜C÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇw6ñ◊V∆Fñˆ‚rí∆˜FÜW#÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv˜FÜW"rì∞¶6ˆÁ7B6ì“Çì”ÊFˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷Sß&ˆ˜BÊñB«&ˆ˜G◊“íì∞¶Fˆ7V÷VÁBÊFDWfVÁD∆ó7FVÊW"ÇwVí÷6á&ˆ÷R◊&VGír«6íì∞¶6ˆÁ7B&ñÊC“Çì”Ê&ñÊDFW6ñvÂ&W6WG2á&ˆ˜B≈5T2«∂6á&ˆ÷T∂Wì¢w6ñ◊V∆Fñˆ‚÷FW6ñv‚w“ì∞¶ñbÜ∆ˆ6Fñˆ‚Á6V&6É””“sˆV&«író∂&ñÊD6á&ˆ÷RÇì∂&ñÊBÇó÷V«6W∂&ñÊBÇì∂&ñÊD6á&ˆ÷RÇó–¶v∆ˆ&≈FÜó2Ê˜&ñvñÊƒ6Áf3÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇv∆ófRrì∞¶v∆ˆ&≈FÜó2Á&Wfó6óC“Çì”Á∑&ˆ˜BÊÜñFFV„◊G'VS∂˜FÜW"ÊÜñFFV„÷f«6S∂Fˆ7V÷VÁBÊFó7F6ÑWfVÁBÜÊWr7W7Fˆ‘WfVÁBÇwVí÷6á&ˆ÷R◊fñWrr«∂FWFñ√ß∂Ê÷S¶˜FÜW"ÊñB«&ˆ˜C¶˜FÜW'◊“íì∂˜FÜW"ÊÜñFFV„◊G'VS∑&ˆ˜BÊÜñFFV„÷f«6S∑6íÇó”∞¶Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊFW6ñvÂ&VGì“rs∞¢"""Á&W∆6RÇ%5T2"¬ß6ˆ‚ÊGV◊2ÜFW6ñv‚¬VÁ7W&Uˆ66ñì‘f«6Ríê¢vóFÇFV◊fñ∆RÂFV◊˜&'îFó&V7F˜'íÇí2Fó&V7F˜'ì†¢VíÁw&óFUˆß2ÜFó&V7F˜'íê¢f˜"FÜV÷Rñ‚Ç&÷ˆFW&‚"¬&vóFáV"÷∆ñ∂R"ì†¢ÖFÇÜFó&V7F˜'ííÚáFÜV÷R≤"ÊáF÷¬"ííÁw&óFU˜FWáBáVíÁ&VÊFW%ˆFˆ7V÷VÁBÄ¢G'W7FVEˆáF÷√÷&ˆGí≤VíÊ÷ˆGV∆U˜67&óBá67&óBí¬FÜV÷S◊FÜV÷R¿¢773◊VíÊ'VÊF∆VEˆ772Çí≤6á&ˆ÷U≤&772%“í¬VÊ6ˆFñÊs“'WFb”Ç"ê¢vóFÇ6W'fU˜7FFñ2ÜFó&V7F˜'íí2˜&ñvñ‚¬7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇñ‚É3#¬#Éì†¢f˜"FÜV÷Rñ‚Ç&÷ˆFW&‚"¬&vóFáV"÷∆ñ∂R"ì†¢f˜"˜&FW"ñ‚Ç&V&«í"¬&∆FR"ì†¢vóFÇ6V∆bÁ7V%FW7BávñGFÉ◊vñGFÇ¬FÜV÷S◊FÜV÷R¬˜&FW#÷˜&FW"ì†¢6ˆÁFWáB“'&˜w6W"ÊÊWuˆ6ˆÁFWáBáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢É“ê¢vR“6ˆÁFWáBÊÊWu˜vRÇê¢W'&˜'2“µ–¢vRÊˆ‚Ç'vVW'&˜""¬∆÷&FW'&˜#¢W'&˜'2ÊVÊBá7G"ÜW'&˜"ííê¢vRÊv˜FÚÜb'∂˜&ñvñÁ“˜∑FÜV÷W“ÊáF÷√˜∂˜&FW'“"ê¢WáV7BávRÊ∆ˆ6F˜"Ç&&ˆGí"ííÁFıˆÜfUˆGG&ñ'WFRÇ&FF÷FW6ñv‚◊&VGí"¬""ê¢WáV7BávRÊ∆ˆ6F˜"Ç"6∆ˆ6¬÷FW6ñv‚"ííÁFıˆ&UˆÜñFFV‚Çê¢6WGFñÊw2“vRÊ∆ˆ6F˜"Çu∂FF÷÷VÁS“'6WGFñÊw2%“rê¢6WGFñÊw2Ê∆ˆ6F˜"Ç#ß66˜R‚7V÷÷'í"íÊ6∆ñ6≤Çê¢6Üˆñ6R“6WGFñÊw2Ê∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷6Üˆñ6S“'6ñ◊V∆Fñˆ‚÷FW6ñv‚%“rê¢WáV7BÜ6Üˆñ6RíÁFıˆÜfUˆ6˜VÁBÉê¢WáV7BÜ6Üˆñ6RíÁFıˆÜfU˜f«VRÇ&ñ6ˆÊñ2"ê¢6Üˆñ6RÁ6V∆V7Eˆ˜Fñˆ‚Ç'v˜&G2"ê¢WáV7BávRÊ∆ˆ6F˜"Ç"76ñ◊V∆Fñˆ‚"ííÁFıˆÜfUˆGG&ñ'WFRÇ&FF◊Ví÷FW6ñv‚"¬'v˜&G2"ê¢WáV7BávRÊ∆ˆ6F˜"Ç"6G&gB"ííÁFıˆÜfU˜f«VRÇ&∂VW"ê¢6V∆bÊ76W'EG'VRávRÊ∆ˆ6F˜"Ç"6∆ófR"íÊWf«VFRÇ&V√”ÊV√””÷˜&ñvñÊƒ6Áf2"íê¢vRÊWf«VFRÇ'&Wfó6óBÇí"ê¢WáV7BávRÊ∆ˆ6F˜"Ç"6∆ˆ6¬÷FW6ñv‚"ííÁFıˆ&UˆÜñFFV‚Çê¢WáV7BÜ6Üˆñ6RíÁFıˆÜfU˜f«VRÇ'v˜&G2"ê¢6V∆bÊ76W'DWV¬ÜW'&˜'2¬µ“ê¢6ˆÁFWáBÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆÊFófUˆñı˜&˜w5ˆ∂VW˜FÜVó%ˆñFVÁFóGï˜VÁFñ≈˜FÜU˜6˜W&6Uˆ6ÜÊvW2á6V∆bì†¢""$7ñÊ6á&ˆÊ˜W2÷VÁRFˆvv∆R◊W7BÊ˜BFó66&Bfˆ7W6VB7Fñˆ‚˜"ÊFófRfñ∆Rñ6∂W"‚"" ¢&ˆGí“Ä¢s∆÷ñ„„∆ñÁWBGóS“&fñ∆R"ñC“&ÊFófR÷fñ∆R"FF÷6á&ˆ÷R÷ñÛ“%EÖB"66WC“"ÁGáB#‚p¢s∆'WGFˆ‚GóS“&'WGFˆ‚"ñC“&ÊFófR◊Êr"FF÷6á&ˆ÷R÷ñÛ“%‰r#Â‰s¬ˆ'WGFˆ„‚p¢s«6V7Fñˆ‚ñC“&ÊFófR÷WáG&#„∆'WGFˆ‚GóS“&'WGFˆ‚"ñC“&˜FÜW"◊6fR"FF÷6á&ˆ÷R÷ñÛ“$55b#‰55c¬ˆ'WGFˆ„„¬˜6V7Fñˆ„‚p¢s∆6Áf2ñC“&ÊFófR÷Êñ÷Fñˆ‚#„¬ˆ6Áf3‚p¢s«67&óCÊFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&ÊFófR◊Êr"íÊFDWfVÁD∆ó7FVÊW"Ç&6∆ñ6≤"¬Çì”ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ6fVC“&fó'7B"ì≤p¢vFˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&ÊFófR÷fñ∆R"íÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"∆S”ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÊfñ∆S÷RÁF&vWBÊfñ∆W5≥“ÊÊ÷Rì≤p¢v6ˆÁ7B7GÉ÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&ÊFófR÷Êñ÷Fñˆ‚"íÊvWD6ˆÁFWáBÇ#&B"ì≤p¢vgVÊ7Fñˆ‚g&÷RáBó∂7GÇÊfñ∆≈&V7BÉ√«BS√Çì∑&WVW7DÊñ÷Fñˆ‰g&÷RÜg&÷Ró◊&WVW7DÊñ÷Fñˆ‰g&÷RÜg&÷Rì¬˜67&óC„¬ˆ÷ñ„‚p¢ê¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“$ÊFófRíÙÚ"¬773◊VíÊ'VÊF∆VEˆ772Çíê¢7V2“≤'vUˆf˜&÷G2#¢µ◊–¢vóFÇ6W'fU˜vW2á≤'F˜ÊáF÷¬#¢VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬7V2í¬C“'F˜"¬66˜S“"ÁVí÷6á&ˆ÷R"ó“í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇ¬FÜV÷Rñ‚ÇÉ3#¬&∆ñváB"í¬É3#¬&F&≤"í¬É#É¬&∆ñváB"í¬É#É¬&F&≤"íì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ì“¬6ˆ∆˜%˜66ÜV÷S◊FÜV÷Rê¢vRÊv˜FÚÜ˜&ñvñ‚≤"˜F˜ÊáF÷¬"ê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢6fR“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“'6fR%“rê¢˜VÊW"“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“rê¢Êr“6fRÊ∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚r¬Ü5˜FWáC“%‰r"ê¢W∆ˆB“˜VÊW"Ê∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“ñÁWBrê¢ÊrÊWf«VFRÇ&V√”ÁvñÊF˜rÊÊFófU6fU&˜áì÷V¬"ê¢W∆ˆBÊWf«VFRÇ&V√”ÁvñÊF˜rÊÊFófTfñ∆U&˜áì÷V¬"ê¢6fRÊ∆ˆ6F˜"Ç#ß66˜R‚7V÷÷'í"íÊ6∆ñ6≤Çê¢ÊrÊfˆ7W2Çê¢f˜"Úñ‚&ÊvRÉ2ì†¢6fRÊWf«VFRÇ&V√”ÊV¬ÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇwFˆvv∆Rríí"ê¢6V∆bÊ76W'EG'VRáÊrÊWf«VFRÇ&V√”ÊV√””◊vñÊF˜rÊÊFófU6fU&˜áíbbFˆ7V÷VÁBÊ7FófTV∆V÷VÁC””÷V¬"íê¢6V∆bÊ76W'EG'VRáW∆ˆBÊWf«VFRÇ&V√”ÊV√””◊vñÊF˜rÊÊFófTfñ∆U&˜áí"íê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÊFófR÷WáG&ríÊÜñFFV„◊G'VR"ê¢6fRÊWf«VFRÇ&V√”ÊV¬ÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇwFˆvv∆Rríí"ê¢6V∆bÊ76W'DWV¬á6fRÊ∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚ríÊ∆≈˜FWáEˆ6ˆÁFVÁG2Çí¬≤%‰r%“ê¢6V∆bÊ76W'EG'VRáÊrÊWf«VFRÇ&V√”ÊV√””◊vñÊF˜rÊÊFófU6fU&˜áí"íê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÊFófR÷WáG&ríÊÜñFFV„÷f«6R"ê¢6fRÊWf«VFRÇ&V√”ÊV¬ÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇwFˆvv∆Rríí"ê¢6V∆bÊ76W'DWV¬á6fRÊ∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚ríÊ∆≈˜FWáEˆ6ˆÁFVÁG2Çí¬≤%‰r"¬$55b%“ê¢6V∆bÊ76W'EG'VRáÊrÊWf«VFRÇ&V√”ÊV√””◊vñÊF˜rÊÊFófU6fU&˜áí"íê¢ÊrÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ6fVB"í¬&fó'7B"ê¢˜VÊW"Ê∆ˆ6F˜"Ç#ß66˜R‚7V÷÷'í"íÊ6∆ñ6≤Çê¢vóFÇvRÊWáV7Eˆfñ∆Uˆ6Üˆ˜6W"Çí26Üˆ˜6W#†¢˜VÊW"Ê∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“∆&V¬ríÊ6∆ñ6≤Çê¢˜VÊW"ÊWf«VFRÇ&V√”ÊV¬ÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇwFˆvv∆Rríí"ê¢6V∆bÊ76W'EG'VRáW∆ˆBÊWf«VFRÇ&V√”ÊV√””◊vñÊF˜rÊÊFófTfñ∆U&˜áí"íê¢6Üˆ˜6W"Áf«VRÁ6WEˆfñ∆W2á≤&Ê÷R#¢&ÊFófRÁGáB"¬&÷ñ÷UGóR#¢'FWáB˜∆ñ‚"¬&'VffW"#¢"&ÊFófR'“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊfñ∆R"í¬&ÊFófRÁGáB"ê¢vRÊWf«VFRÇ"""Çí”‚∞¢6ˆÁ7Bˆ∆C÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÊFófR◊Êrrí∆ÊWáC÷ˆ∆BÊ6∆ˆÊTÊˆFRáG'VRì∞¢ÊWáBÊFF6WBÊ6á&ˆ÷TñÛ“u‰s"s∂ˆ∆BÁ&W∆6UvóFÇÜÊWáBì∞¢ÊWáBÊFDWfVÁD∆ó7FVÊW"Çv6∆ñ6≤r¬Çì”ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ6fVC“w6V6ˆÊBrì∞¢Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÊFófR÷fñ∆RríÊ66WC“rÊ÷Bs∞¢“"""ê¢6fRÊ∆ˆ6F˜"Ç#ß66˜R‚7V÷÷'í"íÊ6∆ñ6≤Çê¢WáV7Bá6fRÊ∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚ríÊfó'7BíÁFıˆÜfU˜FWáBÇ%‰s""ê¢6V∆bÊ76W'Df«6RávRÊWf«VFRÇ'vñÊF˜rÊÊFófU6fU&˜áíÊó46ˆÊÊV7FVB«¬vñÊF˜rÊÊFófTfñ∆U&˜áíÊó46ˆÊÊV7FVB"íê¢6V∆bÊ76W'DWV¬áW∆ˆBÊvWEˆGG&ñ'WFRÇ&66WB"í¬"Ê÷B"ê¢6fRÊ∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“'WGFˆ‚ríÊfó'7BÊ6∆ñ6≤Çê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÁ6fVB"í¬'6V6ˆÊB"ê¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¢FVbFW7EˆÊFófUˆfñ∆UˆÊEˆß6ˆÂ˜&W7F˜&Uˆ&Uˆ∂Wñ&ˆ&Eˆ˜W&&∆Rá6V∆bì†¢""%W6R&V¬F"ÊBÊFófRVÁFW"ı76Rfñ∆R6Üˆ˜6W'2¬ñÊ6«VFñÊrFÜR˜&FñÊ'í•4Ù‚&W7F˜&R‚"" ¢&ˆGí“Ä¢s∆÷ñ„„∆ñÁWBGóS“&fñ∆R"ñC“&ÊFófR÷fñ∆R"FF÷6á&ˆ÷R÷ñÛ“%EÖB"66WC“"ÁGáB"◊V«Fó∆S‚p¢s«6V7Fñˆ‚ñC“'VÊfñ∆&∆R"ÜñFFV„„∆ñÁWBGóS“&fñ∆R"FF÷6á&ˆ÷R÷ñÛ“$ÜñFFV‚#„¬˜6V7Fñˆ„‚p¢s∆ñÁWBGóS“&fñ∆R"FF÷6á&ˆ÷R÷ñÛ“$Fó6&∆VB"Fó6&∆VC‚p¢s∆'WGFˆ‚GóS“&'WGFˆ‚"ñC“&gFW"#‰gFW#¬ˆ'WGFˆ„‚p¢s«67&óCÊ6ˆÁ7BñÁWC÷Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇ&ÊFófR÷fñ∆R"ì≤p¢vf˜"Ü6ˆÁ7B∂ñÊBˆb≤&ñÁWB"¬&6ÜÊvR%“ññÁWBÊFDWfVÁD∆ó7FVÊW"Ü∂ñÊB∆S”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊWfVÁG3“ÜFˆ7V÷VÁBÊ&ˆGíÊFF6WBÊWfVÁG7«¬""í∂∂ñÊB≤"¬'“ì≤p¢vñÁWBÊFDWfVÁD∆ó7FVÊW"Ç&6ÜÊvR"∆7ñÊ2Çì”Á∂Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊf˜'v&FVC‘•4Ù‚Á7G&ñÊvñgíÜvóB&ˆ÷ó6RÊ∆¬Ö≤‚‚ÊñÁWBÊfñ∆W5“Ê÷Ü7ñÊ2c”Â∂bÊÊ÷R∆vóBbÁFWáBÇï“ííó“ì¬˜67&óC„¬ˆ÷ñ„‚p¢ê¢'Vñ«B“VíÁ&VÊFW%ˆFˆ7V÷VÁBáG'W7FVEˆáF÷√÷&ˆGí¬FóF∆S“$∂Wñ&ˆ&BíÙÚ"¬773◊VíÊ'VÊF∆VEˆ772Çíê¢'Vñ«B“'Vñ«BÁ&W∆6RÇs∆&ˆGír¬s∆&ˆGíFF◊vS“'7GVFñÚ6∆ñFW2"r¬í2&˜FÇWÜó7FñÊrVFóF˜"'V∆W2Ê˜&÷∆«íÜñFRfñ∆RñÁWG0¢66˜R“&∂Wñ&ˆ&B÷fñ∆R ¢∂Wí“&∂Wñ&ˆ&B÷fñ∆S¶G&gB ¢7V2“≤'7V∆¬#¢≤'66˜R#¢66˜R¬&∂Wó2#¢∂∂Wï◊◊–¢fñ∆W2“∞¢'F˜ÊáF÷¬#¢VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬7V2í¬C“'F˜"¬66˜S“"ÁVí÷6á&ˆ÷R"í¿¢&'Fñf7BÊáF÷¬#¢VíÊFE˜'BÜ'Vñ«B¬VíÊ6ˆ◊ˆÊVÁE˜'G2Ç&6á&ˆ÷R"¬≤¢ß7V2¬'vUˆf˜&÷G2#¢µ◊“í¬C“'F˜"¬66˜S“"ÁVí÷6á&ˆ÷R"í¿¢–¢vóFÇ6W'fU˜vW2Üfñ∆W2í2˜&ñvñ„†¢vóFÇ7ñÊ5˜∆ów&ñváBÇí2∆ów&ñváC†¢'&˜w6W"“∆ów&ñváBÊ6á&ˆ÷óV“Ê∆VÊ6ÇÇê¢G'ì†¢f˜"vñGFÇ¬FÜV÷Rñ‚ÇÉ3#¬&∆ñváB"í¬É3#¬&F&≤"í¬É#É¬&∆ñváB"í¬É#É¬&F&≤"íì†¢vR“'&˜w6W"ÊÊWu˜vRáfñWw˜'C◊≤'vñGFÇ#¢vñGFÇ¬&ÜVñváB#¢ì“¬6ˆ∆˜%˜66ÜV÷S◊FÜV÷Rê¢2∂VWFÜRÊFófR6Üˆ˜6W"WfVÁB7V'67&ñ&VBFá&˜VvÜ˜WBFÜó2vRw2∆ñfR‡¢2&WVFVBˆÊR◊6Ü˜B7V'67&óFñˆÁ26‚&6R6á&ˆ÷óV“w26Üˆ˜6W"ñÁFW&6WFñˆ‚‡¢6VVÂˆ6Üˆ˜6W'2“µ–¢vRÊˆ‚Ç&fñ∆V6Üˆ˜6W""¬∆÷&F6Üˆ˜6W#¢6VVÂˆ6Üˆ˜6W'2ÊVÊBÜ6Üˆ˜6W"íê¢vRÊv˜FÚÜ˜&ñvñ‚≤"˜F˜ÊáF÷¬"ê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢˜VÊW"“vRÊ∆ˆ6F˜"ÇrÁVí÷6á&ˆ÷R∂FF÷÷VÁS“&˜V‚%“rê¢7V÷÷'í“˜VÊW"Ê∆ˆ6F˜"Ç#ß66˜R‚7V÷÷'í"ê¢ÊFófR“˜VÊW"Ê∆ˆ6F˜"Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“ñÁWE∑GóS“&fñ∆R%“rê¢&W7F˜&R“˜VÊW"Ê∆ˆ6F˜"Çu∂FF◊6fR÷∆ˆE“rê†¢FVb˜VÂˆ÷VÁRÇì†¢7V÷÷'íÊfˆ7W2Çê¢ñbÊ˜B˜VÊW"ÊWf«VFRÇ&V√”ÊV¬Ê˜V‚"ì†¢vRÊ∂Wñ&ˆ&BÁ&W72Ç$VÁFW""ê¢WáV7BÜ˜VÊW"íÁFıˆÜfUˆGG&ñ'WFRÇ&˜V‚"¬""ê¢7V÷÷'íÊfˆ7W2Çê†¢FVbF%˜FÚÜ6ˆÁG&ˆ¬ì†¢vRÊ∂Wñ&ˆ&BÁ&W72Ç%F""ê¢WáV7BÜ6ˆÁG&ˆ¬íÁFıˆ&Uˆfˆ7W6VBÇê¢6V∆bÊ76W'EG'VRÜ6ˆÁG&ˆ¬ÊWf«VFRÇ""&V√”‚V¬ÊÜñFFV‚bbV¬ÊFó6&∆VBb`¢vWD6ˆ◊WFVE7Gñ∆RÜV¬íÊFó7∆í”“vÊˆÊRrb`¢vWD6ˆ◊WFVE7Gñ∆RÜV¬íÊ6∆óFÉ””“vñÁ6WBÉSRírb`¢vWD6ˆ◊WFVE7Gñ∆RÜV¬Ê6∆˜6W7BÇv∆&V¬rííÊ˜WF∆ñÊU7Gñ∆S””“w6ˆ∆ñBrb`¢ÁV÷&W"Á'6Tf∆ˆBÜvWD6ˆ◊WFVE7Gñ∆RÜV¬Ê6∆˜6W7BÇv∆&V¬rííÊ˜WF∆ñÊUvñGFÇì„”""""íê†¢f˜"ñÊFWÇ¬&W72ñ‚VÁV÷W&FRÇÇ$VÁFW""¬%76R"íì†¢˜VÂˆ÷VÁRÇê¢6V∆bÊ76W'DWV¬ÜÊFófRÊ6˜VÁBÇí¬í2˜FÜW"ÊFófR6˜W&6W2&RVÊfñ∆&∆P¢F%˜FÚá&W7F˜&Rê¢F%˜FÚÜÊFófRê¢vóFÇvRÊWáV7Eˆfñ∆Uˆ6Üˆ˜6W"Çí26Üˆ˜6W#†¢vRÊ∂Wñ&ˆ&BÁ&W72á&W72ê¢6V∆bÊ76W'EG'VRÜ6Üˆ˜6W"Áf«VRÊó5ˆ◊V«Fó∆RÇíê¢6V∆bÊ76W'EG'VRÜ6Üˆ˜6W"Áf«VRÊV∆V÷VÁBÊWf«VFRÇ&V√”ÊV¬Ê÷F6ÜW2Çu∂FF÷6á&ˆ÷R÷ñÚ◊&˜u“ñÁWE∑GóS÷fñ∆U“rí"íê¢6Ü˜6V‚“≤&Ê÷R#¢b&∂Wí◊∂ñÊFWá“ÁGáB"¬&÷ñ÷UGóR#¢'FWáB˜∆ñ‚"¬&'VffW"#¢b'ñ∆ˆB◊∂ñÊFWá“"ÊVÊ6ˆFRÇó–¢6Üˆ˜6W"Áf«VRÁ6WEˆfñ∆W2Ü6Ü˜6V‚ê¢vRÁvóEˆf˜%ˆgVÊ7Fñˆ‚Ç'vÁFVC”ÊFˆ7V÷VÁBÊ&ˆGíÊFF6WBÊf˜'v&FVC””◊vÁFVB"¬&s÷ß6ˆ‚ÊGV◊2Öµ∂6Ü˜6VÂ≤&Ê÷R%“¬b'ñ∆ˆB◊∂ñÊFWá“%’“¬6W&F˜'3“Ç"¬"¬#¢"ííê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&Fˆ7V÷VÁBÊ&ˆGíÊFF6WBÊWfVÁG2"í¬&ñÁWB∆6ÜÊvR¬"¢ÜñÊFWÇ≤íê¢˜VÂˆ÷VÁRÇê¢vRÊWf«VFRÇ&Fˆ7V÷VÁBÊvWDV∆V÷VÁD'îñBÇvÊFófR÷fñ∆RríÊFó6&∆VC◊G'VR"ê¢˜VÊW"ÊWf«VFRÇ&V√”ÊV¬ÊFó7F6ÑWfVÁBÜÊWrWfVÁBÇwFˆvv∆Rríí"ê¢6V∆bÊ76W'DWV¬ÜÊFófRÊ6˜VÁBÇí¬ê¢F%˜FÚá&W7F˜&Rê¢vóFÇvRÊWáV7Eˆfñ∆Uˆ6Üˆ˜6W"Çí2&V¶V7FVC†¢vRÊ∂Wñ&ˆ&BÁ&W72Ç$VÁFW""ê¢6V∆bÊ76W'EG'VRá&V¶V7FVBÁf«VRÊV∆V÷VÁBÊWf«VFRÇ&V√”ÊV¬ÊÜ4GG&ñ'WFRÇvFF◊6fR÷∆ˆBrí"íê¢&V¶V7FVBÁf«VRÁ6WEˆfñ∆W2á≤&Ê÷R#¢'w&ˆÊrÊß6ˆ‚"¬&÷ñ÷UGóR#¢&∆ñ6Fñˆ‚ˆß6ˆ‚"¬&'VffW"#¢"w≤'66ÜV÷#¢'w&ˆÊr'“w“ê¢WáV7BÜ˜VÊW"Ê∆ˆ6F˜"Çu∂FF÷˜V‚◊6ñE“rííÁFıˆ6ˆÁFñÂ˜FWáBÇ.)™˚àÚ"ê¢6V∆bÊ76W'Dó4ÊˆÊRávRÊWf«VFRÇ&∂Wì”Ê∆ˆ6≈7F˜&vRÊvWDóFV“Ü∂Wíí"¬∂Wííê¢˜VÂˆ÷VÁRÇê¢F%˜FÚá&W7F˜&Rê¢vóFÇvRÊWáV7Eˆfñ∆Uˆ6Üˆ˜6W"Çí2f∆ñC†¢vRÊ∂Wñ&ˆ&BÁ&W72Ç%76R"ê¢6V∆bÊ76W'EG'VRáf∆ñBÁf«VRÊV∆V÷VÁBÊWf«VFRÇ&V√”ÊV¬ÊÜ4GG&ñ'WFRÇvFF◊6fR÷∆ˆBrí"íê¢6V∆bÊ76W'DWV¬Ü∆V‚á6VVÂˆ6Üˆ˜6W'2í¬Bê¢FF“≤'66ÜV÷#¢'7v"◊vR◊6fRÛ"¬'7FFR#¢≤'66˜R#¢66˜R¬/	˘9¬#¢∂∂Wì¢.K˘ﬁZŸéX
B'◊◊–¢vóFÇvRÊWáV7EˆÊfñvFñˆ‚Çì†¢f∆ñBÁf«VRÁ6WEˆfñ∆W2á≤&Ê÷R#¢'&W7F˜&RÊß6ˆ‚"¬&÷ñ÷UGóR#¢&∆ñ6Fñˆ‚ˆß6ˆ‚"¬&'VffW"#¢ß6ˆ‚ÊGV◊2ÜFF¬VÁ7W&Uˆ66ñì‘f«6RíÊVÊ6ˆFRÇó“ê¢6V∆bÊ76W'DWV¬ávRÊWf«VFRÇ&∂Wì”Ê∆ˆ6≈7F˜&vRÊvWDóFV“Ü∂Wíí"¬∂Wíí¬.K˘ﬁZŸéX
B"ê¢vRÊv˜FÚÜ˜&ñvñ‚≤"ˆ'Fñf7BÊáF÷¬"ê¢vRÁvóEˆf˜%˜6V∆V7F˜"ÇrÁVí÷6á&ˆ÷U∂FF÷ß5“rê¢˜VÂˆ÷VÁRÇê¢ñb&W7F˜&RÊ6˜VÁBÇì†¢WáV7Bá&W7F˜&RíÁFıˆ&UˆFó6&∆VBÇê¢WáV7Bá&W7F˜&RÊ∆ˆ6F˜"Ç'áFÉ÷Ê6W7F˜#£¶∆í"ííÁFıˆ&UˆÜñFFV‚Çê¢F%˜FÚÜÊFófRí2Fó6&∆VB•4Ù‚&˜r6ÊÊ˜BF∂RF"7F˜ ¢vRÊ6∆˜6RÇê¢fñÊ∆«ì†¢'&˜w6W"Ê6∆˜6RÇê†¶ñbıˆÊ÷UıÚ”“%ıˆ÷ñÂıÚ#†¢VÊóGFW7BÊ÷ñ‚Çê