"""📄 Pages: HTML, CSS and JS built from Python (the wrapper, components, controls, navigation, layouts, catalog, collection filter,
source panel, theme seed, records board). Node runs the browser modules through ``support.node_js`` (the locked ``cli_args.run_node``)."""

import base64
import contextlib
import io
import copy
import hashlib
import html
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import unicodedata
import zipfile
import zlib
from pathlib import Path
from posixpath import normpath
from unittest import mock
from urllib.parse import urljoin, urlsplit


import pysaiyanweboo
from pswlib import btk_adapters as btkadapterlib  # #710: split out of pysaiyanweboo.py
from pswlib import counter_orbs as counterlib  # #710: split out of pysaiyanweboo.py
from pswlib import site as sitelib  # #710: split out of pysaiyanweboo.py
from pswlib import components as componentslib  # #710: split out of pysaiyanweboo.py
from pswlib import object_part_colors as objectpartslib  # #710: split out of pysaiyanweboo.py
from pswlib import slide_deck as slidedecklib  # #710: split out of pysaiyanweboo.py
from pswlib import gif as giflib  # #710: split out of pysaiyanweboo.py
from pswlib import diagnostics as diagnosticslib  # #710: split out of pysaiyanweboo.py
from pswlib import bundles as bundleslib  # #710: split out of pysaiyanweboo.py
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
import pysaiyanweboo as ui
from pswlib import html_import   # 📄 #710: the HTML import tool lives in pswlib/html_import.py
from pswlib import doors as doorlib   # 🚪 #710: Door-to-Door and the source panel live in pswlib/doors.py
from pswlib import pylab   # 🐍 #710: the Python lab lives in pswlib/pylab.py
from pswlib.bundles import shared_scripts
from pswlib.sources import EMBEDDED_UI_JS, bundled_css, module_asset
from pswlib.shared import module_csp_hash, module_script
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib.json_structure import parse_toon
from support import blueprobe, cli_args, makimono_curl, node26, node_js, node_value, pswb_cli, pytest, studio_canon  # pytest: the real one, or a stand-in under python -S
from pswlib import studio   # 🖌️ #717: the studio lives in pswlib/studio.py
from pswlib import pixel_grid   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py
from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py
from pswlib import journal   # 🧾 #711 Phase 4: the journal lives in pswlib/journal.py
from pswlib import chat as chatlib   # 💬 #711 Phase 4: the chat lives in pswlib/chat.py
from pswlib import quiz as quizlib   # ❓ #711 Phase 4: the quiz lives in pswlib/quiz.py
from pswlib import showcase as showcaselib   # 🎨 #711 Phase 4: the showcase lives in pswlib/showcase.py
from pswlib import coordinates as coordlib   # 📍 #710: the coordinate tool lives in pswlib/coordinates.py
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import study_media as studylib  # 📖 #710: study cards, mode panels and the media timeline live in pswlib/study_media.py
from pswlib import overlays as overlaylib  # 🪟 #710: overlays live in pswlib/overlays.py
from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py
from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
from pswlib import views as viewslib  # 🪟 #710: views live in pswlib/views.py
from pswlib import tool_screens as toolslib  # 🧰 #710: tool screens live in pswlib/tool_screens.py
from pswlib import runbook as runbooklib  # 🤖 #710: runbooks live in pswlib/runbook.py
from pswlib import controls as controlslib  # 🎛️ #710: page controls live in pswlib/controls.py

ROOT = Path(__file__).resolve().parents[1]


# ═══ 🐍 python wrapper ════════════════════════════════════════════════════════════════════════════════════

class PythonWrapperTests(unittest.TestCase):
    def test_user_values_remain_text_and_no_scripts_by_default(self):
        html = pagelib.render_document('<script>alert(1)</script>&', title='"<Title>')
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;&amp;', html)
        self.assertIn('&lt;Title&gt;', html)
        self.assertNotIn('<script', html)
        self.assertIn('data-ui-theme="modern"', html)

    def test_generic_document_does_not_inherit_pages_branding(self):
        html = pagelib.render_document("Consumer output", title="Consumer page")
        self.assertNotIn('rel="icon"', html)
        self.assertNotIn("docs/brand", html)
        self.assertNotIn("favicon.png", html)

    def test_authored_html_and_css_can_be_supplied(self):
        html = pagelib.render_document(
            trusted_html='<main class="ui-page">Hi</main>',
            css='body { color: #000; background: #fff; }',
            theme='github-like',
        )
        self.assertIn('<main class="ui-page">Hi</main>', html)
        self.assertIn('<style>body { color: #000; background: #fff; }</style>', html)
        self.assertIn('data-ui-theme="github-like"', html)

    def test_external_stylesheets_are_still_escaped_links(self):
        self.assertIn('href="a&amp;b.css"', pagelib.render_document(stylesheets=('a&b.css',)))
        self.assertFalse(hasattr(pysaiyanweboo, "shared_stylesheets"), "stylesheets are embedded, not linked from css/ files")

    def test_opt_in_shared_scripts_are_module_links(self):
        scripts = shared_scripts('.', names=('ui.js', 'navigation.js'))
        self.assertEqual(scripts, ('./js/ui.js', './js/navigation.js'))
        for src in scripts:
            self.assertIn(src.rsplit("/", 1)[1], sourceslib.js_modules())  # modules are written by write_js()/--site
        html = pagelib.render_document(scripts=scripts)
        self.assertIn('<script type="module" src="./js/ui.js"></script>', html)
        self.assertIn('<script type="module" src="./js/navigation.js"></script>', html)
        self.assertNotIn('<script>', html)

    def test_remote_and_ambiguous_scripts_rejected_on_both_paths(self):
        invalid = (
            'https://example.test/latest', 'https://example.test/main',
            'https://example.test/' + 'a' * 40, '//example.test',
            '///example.test', 'http://example.test', 'javascript:alert(1)',
            'data:text/javascript,alert(1)', 'file:///tmp/ui.js',
            'https://user:password@example.test/latest',
            r'\\example.test', r'/\example.test',
            ' /assets', '/assets\n', '/assets\t', '/assets\x00', '/assets\x7f',
            '', '/assets?ref=latest', '/assets#latest', '/assets?', '/assets#',
        )
        for value in invalid:
            with self.subTest(value=value, api='shared'), self.assertRaises(ValueError):
                shared_scripts(value)
            with self.subTest(value=value, api='direct'), self.assertRaises(ValueError):
                pagelib.render_document(scripts=(value,))

    def test_local_module_paths_remain_supported(self):
        for base in ('.', './vendor/pswb', '../vendor/pswb', '/assets/PSWB', '/'):
            with self.subTest(base=base):
                scripts = shared_scripts(base)
                self.assertEqual(scripts, (base.rstrip('/') + '/js/ui.js',))
                self.assertIn('src="' + scripts[0] + '"', pagelib.render_document(scripts=scripts))
        self.assertIn('src="./owned/custom.js"',
                      pagelib.render_document(scripts=('./owned/custom.js',)))
        self.assertIn('src="./owned/a&amp;b.js"',
                      pagelib.render_document(scripts=('./owned/a&b.js',)))

    def test_html_css_output_compatibility_without_scripts(self):
        self.assertEqual(
            pagelib.render_document('A&B', title='Title', css='body{color:red}',
                            stylesheets=('https://example.test/main.css?v=1',)),
            '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'{sharedlib.generator_meta()}'
            '<title>Title</title><link rel="stylesheet" href="https://example.test/main.css?v=1">'
            '<style>body{color:red}</style></head><body data-ui-theme="modern">'
            '<main class="ui-page"><section class="ui-panel"><h1 class="ui-title">Title</h1>'
            '<pre class="ui-output">A&amp;B</pre></section></main></body></html>\n',
        )

    def test_cli_remote_assets_are_css_only(self):
        command = ['--asset-base', 'https://example.test/latest']
        plain = pswb_cli(*command, stdin='ok')
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn('<script', plain.stdout)
        for names in ([], ['ui.js']):
            with self.subTest(names=names):
                linked = pswb_cli(*command, '--with-scripts', *names, stdin='ok')
                self.assertEqual(linked.returncode, 2)
                self.assertEqual(linked.stdout, '')
                self.assertIn('must be a local path', linked.stderr)

    def test_invalid_inputs_and_raw_text_escape_are_rejected(self):
        for css in ('</STYLE><script>x</script>', '</style >', '</style/>'):
            with self.subTest(css=css), self.assertRaises(ValueError):
                pagelib.render_document(css=css)
        for href in (
            'javascript:alert(1)',
            '//example.test/a.css',
            'http://example.test/a.css',
            'https://user:password@example.test/a.css',
        ):
            with self.subTest(href=href), self.assertRaises(ValueError):
                pagelib.render_document(stylesheets=(href,))
            with self.subTest(script=href), self.assertRaises(ValueError):
                pagelib.render_document(scripts=(href,))
        with self.assertRaises(ValueError):
            pagelib.render_document(theme='unknown')
        with self.assertRaises(ValueError):
            shared_scripts('https://example.test/main?ref=latest', names=('ui.js',))
        with self.assertRaises(ValueError):
            shared_scripts('.', names=('missing.js',))

    def test_cli_stdlib_only_read_only_inputs_and_opt_in_scripts(self):
        with tempfile.TemporaryDirectory() as directory:
            css = Path(directory) / 'palette.css'
            original = b'body { color: #000; }'
            css.write_bytes(original)
            run = pswb_cli('--css', css, stdin='<b>user</b>')
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('&lt;b&gt;user&lt;/b&gt;', run.stdout)
            self.assertIn(original.decode(), run.stdout)
            self.assertNotIn('<script', run.stdout)
            self.assertEqual(css.read_bytes(), original)
        run = pswb_cli('--stub', stdin='')  # removed flag: usage error
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, '')
        linked = pswb_cli('--asset-base', '.', '--with-scripts', 'ui.js', stdin='ok', cwd=ROOT)
        self.assertEqual(linked.returncode, 0, linked.stderr)
        self.assertIn('<script type="module" src="./js/ui.js"></script>', linked.stdout)

    def test_python_c_layout_one_liner(self):
        run = subprocess.run(
            [
                sys.executable,
                '-S',
                '-c',
                'from pswlib.page import render_document; print(render_document("one-liner", title="Demo"), end="")',
            ],
            text=True,
            capture_output=True,
            cwd=ROOT,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('data-ui-theme="modern"', run.stdout)
        self.assertIn('one-liner', run.stdout)
        self.assertNotIn('<script', run.stdout)


class PageHeadingCompatibilityTests(unittest.TestCase):
    """The Python 3.12 floor: ci.yml (python-floor-page-contract) runs this class with ``python -S -m unittest ... -k PageHeadingCompatibilityTests`` on 3.12,
    so importing this module there also guards the generator's syntax floor."""
    def test_all_heading_levels_preserve_class_and_escape_text(self):
        for level in range(1, 7):
            with self.subTest(level=level):
                classes = ' class="ui-title"' if level == 1 else ''
                document = pagelib.page_document({
                    'schema': 'pswb-page/1', 'title': 'Test',
                    'blocks': [{'type': 'heading', 'level': level,
                                'text': '<日本語 & "title">'}],
                })
                expected = f'<h{level}{classes}>&lt;日本語 &amp; &quot;title&quot;&gt;</h{level}>'
                self.assertIn(expected, document)

    def test_invalid_heading_levels_still_fail(self):
        for level in (0, 7, True, '1'):
            with self.subTest(level=level), self.assertRaises(ValueError):
                pagelib.page_document({'schema': 'pswb-page/1', 'title': 'Test',
                                      'blocks': [{'type': 'heading', 'level': level, 'text': 'x'}]})

    def test_the_way_back_from_a_repository_is_the_portfolio_then_github(self):
        """🏠🐙 OWNER/REPO gives the owner's portfolio and the repository, one data-ui-back nav, links as a links block."""
        nav = pagelib.back_nav_html("myon-bioinformatics/BlueProbe")
        self.assertEqual(nav, '<nav class="ui-back" aria-label="関連リンク" data-ui-back><p class="ui-links">'
                              '<a href="https://myon-bioinformatics.github.io/">🏠 ポートフォリオ</a> · '
                              '<a href="https://github.com/myon-bioinformatics/BlueProbe">🐙 GitHub リポジトリ</a></p></nav>')
        for bad in ("BlueProbe", "a/b/c", "../x", "a/..", "a b/c", "/x", "", ["x"], [{"href": "javascript:alert(1)"}]):
            with self.subTest(back=bad), self.assertRaises(ValueError):
                pagelib.back_nav_html(bad)

    def test_add_back_nav_gives_any_built_page_the_same_way_back_once(self):
        built = '<!doctype html><html><body><main class="x"><h1>A</h1></main></body></html>'
        once = pagelib.add_back_nav(built, [{"label": "← Tools & Demos", "href": "../../index.html#tools"}],
                                          test_id="portfolio-back")
        self.assertIn('<main class="x"><nav class="ui-back" aria-label="関連リンク" data-ui-back data-testid="portfolio-back">'
                      '<p class="ui-links"><a href="../../index.html#tools">← Tools &amp; Demos</a></p></nav><h1>', once)
        self.assertEqual(pagelib.add_back_nav(once, "o/r"), once)                       # idempotent
        self.assertIn('<body><nav class="ui-back"', pagelib.add_back_nav('<html><body><p>x</p></body></html>', "o/r"))
        with self.assertRaises(ValueError):
            pagelib.add_back_nav('<p>no body</p>', "o/r")

    def test_add_part_puts_a_component_into_a_built_page_once(self):
        """🧩 add_part: the HTML at the top or the foot of <body>, the sheet in <head>, the module last; twice adds it once."""
        part = {"html": '<div class="ui-x" data-x>X</div>', "css": "@layer components{.ui-x{color:var(--ui-fg)}}", "js": "console.log(1)"}
        shared = pagelib.render_document(trusted_html="<main><h1>A</h1></main>", title="A", css=sourceslib.bundled_css())
        top, foot = pagelib.add_part(shared, part, at="top"), pagelib.add_part(shared, part)
        self.assertRegex(top, r'<body[^>]*><div class="ui-x" data-x>X</div>')
        self.assertIn('</main><div class="ui-x" data-x>X</div><script type="module">console.log(1)</script></body>', foot.replace("\n", ""))
        self.assertLess(top.index('<style>@layer components{.ui-x{'), top.index("</head>"))
        self.assertEqual(top.count('<script type="module">console.log(1)</script>'), 1)
        self.assertEqual(pagelib.add_part(top, part, at="top"), top)
        self.assertEqual(pagelib.add_part(top.replace(">X<", ">Y<"), part), top.replace(">X<", ">Y<"))   # its first tag: still there
        self.assertNotIn(".ui-x{--ui-bg:", pagelib.add_part(shared, part, scope=".ui-x"))                # the page has the tokens
        for bad, kw in (("<p>no head</p>", {}), (shared, {"at": "side"})):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                pagelib.add_part(bad, part, **kw)

    def test_parts_put_each_shared_sheet_on_a_page_once(self):
        """🧹 #558 #559: parts that each list shared.css / sheet.css put every shared rule on the page once, in the first part's <style>."""
        page = pagelib.render_document(trusted_html="<main><h1>A</h1></main>", title="A", css=themelib.core_css("modern"))
        confirm = {"id": "c", "title": "T", "message": "M", "open_label": "Go"}
        for name, args, kw in (("sheet", ("<p>x</p>",), {"id": "s", "title": "T"}), ("confirm", (), confirm), ("toast", (), {})):
            page = pagelib.add_part(page, componentslib.component_parts(name, *args, **kw))
        page = pagelib.add_back_nav(page, "o/r", chrome=True)
        for rule in (".ui-visually-hidden{", ".ui-sheet-close{", ".ui-sheet::backdrop{", "body:has(.ui-sheet:modal)", "):focus-visible{"):
            self.assertEqual(page.count(rule), 1, rule)
        both = pagelib.page_fragment_css('<div class="ui-revision"></div><div data-ui-tool-screen="history"></div>')
        for name in ("shared.css", "revision.css"):
            self.assertEqual(both.count(sourceslib.css_source(name).strip()), 1, name)
        self.assertEqual(componentslib.component_parts("confirm", **confirm)["css"].count(".ui-visually-hidden{"), 1)

    def test_add_part_does_not_count_inert_or_conditional_css_as_held(self):
        css = sourceslib.css_source("shared.css")
        part = {"html": '<div class="ui-x">X</div>', "css": css}
        for inert in (f"<!--<style>{css}</style>-->", f'<script type="text/plain">{css}</script>',
                      f"<template><style>{css}</style></template>", f"<noscript><style>{css}</style></noscript>",
                      f'<style media="print">{css}</style>'):
            with self.subTest(inert=inert):
                page = '<html><head>' + inert + '</head><body></body></html>'
                self.assertIn(f"{inert}<style>{css}</style></head>", pagelib.add_part(page, part))

    def test_add_part_scoped_css_survives_a_layered_copy_in_the_foreign_head(self):
        css = sourceslib.css_source("shared.css")
        part = {"html": '<div class="ui-tool">X</div>', "css": css}
        page = ('<html><head><meta http-equiv="Content-Security-Policy" content="style-src &apos;self&apos;">'
                f'<style>{css}</style><style>.ui-tool h3{{margin:0}}</style></head><body></body></html>')
        built = pagelib.add_part(page, part, scope=".ui-tool")
        blocks = re.findall(r"<style>(.*?)</style>", built, re.S)
        self.assertEqual(len(blocks), 3)
        self.assertTrue(blocks[-1].startswith(".ui-tool{--ui-bg:"))
        self.assertTrue(blocks[-1].endswith(pagelib._unlayer(css)))
        self.assertIn(sharedlib.module_csp_hash(blocks[-1]), built)

    def test_add_part_brings_its_colours_and_hashes_to_another_repositorys_strict_page(self):
        """🎨 A page with its own sheet gets the tokens under the part's root and plain (unlayered) rules; 🔒 a CSP that lists its
        scripts and styles gets the two hashes, and one that allows inline code is left as it is."""
        part = {"html": '<div class="ui-x">X</div>', "css": "@layer components{.ui-x{color:var(--ui-fg)}@media(min-width:960px){.ui-x{gap:8px}}}", "js": "console.log(1)"}
        strict = ("<!doctype html><html><head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'self'; "
                  "style-src 'self'\"><style>label{font-size:0}</style><title>t</title></head><body><main></main></body></html>")
        built = pagelib.add_part(strict, part, scope=".ui-x")
        sheet = re.findall(r"<style>(.*?)</style>", built)[-1]
        tokens = re.search(r":root\s*\{([^}]*)\}", sourceslib.css_source("tokens.css"))[1]
        self.assertEqual(sheet, ".ui-x{" + tokens + "}.ui-x{color:var(--ui-fg)}@media(min-width:960px){.ui-x{gap:8px}}")
        self.assertIn(f"script-src 'self' {sharedlib.module_csp_hash('console.log(1)')}; style-src 'self' {sharedlib.module_csp_hash(sheet)}\"", built)
        loose = strict.replace("script-src 'self'; style-src 'self'", "script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'")
        self.assertNotIn("sha256-", pagelib.add_part(loose, part, scope=".ui-x"))
        self.assertEqual(pagelib._unlayer("a{x:1}@layer b.c{d{y:2}@media(x){e{z:3}}}f{w:4}"), "a{x:1}d{y:2}@media(x){e{z:3}}f{w:4}")

    def test_front_page_keeps_the_way_back_behind_the_door(self):
        """🚪 A front page's way back is first in the door menu: the view under the bar stays one screen."""
        ROOM = [{"id": "one", "emoji": "1️⃣", "title": "One", "html": "<p id=\"one\">1</p>"}]
        page = sitelib.front_html("<p>view</p>", ROOM, title="T", back="o/r")
        main, menu = page.split("</main>", 1)
        self.assertNotIn("data-ui-back", main)
        self.assertIn('id="rooms"><nav class="ui-room-bar" aria-label="Rooms">', menu)
        self.assertLess(menu.index("data-ui-back"), menu.index('<header class="stub-header">'))
        self.assertNotIn("data-ui-back", sitelib.front_html("<p>view</p>", ROOM, title="T"))
        self.assertEqual(sitelib.example_pages()["ui.html"].count("data-ui-back"), 1)

    def test_site_chrome_gives_a_built_page_the_header_side_and_foot_once(self):
        """🧰 add_site_chrome (and add_back_nav(chrome=True), --page --repository): the board says what the page is and where the links
        lead, 🫧 follows it, 🏠 is the first link and each other link its emoji; the foot is 📦 its size, with no 🚪 to list the header's links again."""
        ui = pysaiyanweboo
        links = [{"label": "🏠 ポートフォリオ", "href": "https://myon-bioinformatics.github.io/"}, {"label": "🐙 GitHub リポジトリ", "href": "https://github.com/myon-bioinformatics/xprobe"}]
        spec = {"schema": "pswb-page/1", "title": "xprobe ガイド", "description": "単一ファイルのテスト支援。まずは 1 行で。", "blocks": [{"type": "heading", "text": "使い方"}]}
        plain = pagelib.page_document(spec)
        page = pagelib.add_back_nav(plain, "myon-bioinformatics/xprobe", chrome=True)
        self.assertEqual(page, pagelib.add_back_nav(plain, links, chrome=True))
        self.assertEqual(page, pagelib.add_back_nav(page, links, chrome=True))
        self.assertIn('data-ui-back data-testid="guide-back"', pagelib.add_back_nav(plain, links, chrome=True, test_id="guide-back"))
        self.assertNotIn('<nav class="ui-back"', page)
        for link in links:
            self.assertEqual(len(re.findall(r'<a\b[^>]* href="' + re.escape(link["href"]) + r'"', page)), 1)
        self.assertEqual(chromelib.add_site_chrome(page, links), page)                                        # a page that has them keeps them
        self.assertEqual(pagelib.add_back_nav(plain, "myon-bioinformatics/xprobe"), pagelib.add_back_nav(plain, links))   # without chrome: as it was
        self.assertNotIn("ui-chrome", pagelib.add_back_nav(plain, links))
        body = page[page.index("<body"):]
        self.assertEqual([body.count(part) for part in ('<div class="ui-chrome ', '<button type="button" class="ui-gaze"', '<footer class="ui-door-foot">', 'data-ui-back')], [1, 1, 1, 1])
        self.assertLess(body.index('<div class="ui-chrome '), body.index('<main class="ui-page">'))    # the header first, the foot last
        self.assertLess(body.index("</main>"), body.index('<footer class="ui-door-foot">'))
        items = [html.unescape(t) for t in re.findall(r'<span class="ui-board-item">([^<]*)</span>', body)]
        self.assertEqual(items, ["単一ファイルのテスト支援。", "まずは 1 行で。", "🏠 ポートフォリオ", "🐙 GitHub リポジトリ"])   # 🌐 finds the way back's catalogue words
        self.assertRegex(body, r'data-menu="links"><summary aria-label="関連リンク"[^>]*>🔗</summary><div class="ui-world-panel"><ul class="ui-world-rows">'
                               r'<li><a href="https://github.com/myon-bioinformatics/xprobe">🐙 GitHub リポジトリ</a>')   # 🐙 is a row of 🔗
        self.assertIn('<html lang="ja">', page)                                                        # the page's own words are Japanese
        self.assertIn('data-t="blink" aria-label="まばたき"', body)
        self.assertIn('<strong>GUIDE</strong>', body)
        self.assertIn('</div><button type="button" class="ui-gaze"', body[:body.index('<nav class="ui-world-tools" aria-label="関連リンク" data-t="links" data-ui-back>')])        # 🫧 after the board
        self.assertIn('data-menu="home"><summary aria-label="ホーム" title="ホーム" data-t="home">🏠</summary><div class="ui-world-panel"><ul class="ui-world-rows">'
                      '<li><a href="https://myon-bioinformatics.github.io/" data-home-top>🏠 ポートフォリオ</a></li>', body)
        self.assertRegex(body, r'<a href="https://myon-bioinformatics.github.io/tools/#home" data-texts="[^"]+">🧰 ツール</a>')
        self.assertRegex(pagelib.add_back_nav(plain, "example/repo", chrome=True), r'<a href="https://example.github.io/#tools" data-texts="[^"]+">🧰 ツール</a>')
        self.assertRegex(body, r'<a href="https://myon-bioinformatics.github.io/#projects" data-texts="[^"]+">🗂️ プロジェクト</a>')   # 🏠 the top, then what else helps
        tools = body[body.index('<nav class="ui-world-tools"'):body.index('<div class="ui-world-side">')]
        self.assertEqual(re.findall(r'<summary[^>]*>([^<]+)</summary>', tools), ["🔗", "⭐", "🔘", "⚙️", "🏠"])    # 🔗 ⭐ 🔘 ⚙️ 🏠 on every guide (🔘 shows while it has a switch)
        self.assertNotIn('data-menu="door"', body)                                                    # 🚪 only where the page points outside
        self.assertRegex(body, r'href="https://github.com/myon-bioinformatics/xprobe"[^>]*>🐙')
        self.assertNotIn('id="door"', body)                                                           # 🏠 🐙 are the header's: no 🚪 repeats them
        self.assertNotIn("bindDoor", body)                                                            # nor door.js, with nothing to bind
        self.assertRegex(body, rf'📦 {len(page.encode("utf-8")) / 1024:.0f} KB')
        bare = chromelib.add_site_chrome("<!doctype html><html><head><title>T &amp; U</title></head><body><main><p>x</p></main></body></html>", links[:1], title="DOCS")
        said = [json.loads(html.unescape(t)) for t in re.findall(r'<span class="ui-board-item"><span data-texts="([^"]*)">', bare)]
        self.assertEqual([t["ja"] for t in said], ["T & U：このページの案内。", "🏠 で戻れます。"])            # 📟 nothing of its own to say: a line any page can,
        self.assertEqual([t["en"] for t in said], ["T & U: a guide to this page.", "🏠 takes you back home."])   # in every language
        self.assertEqual({len(t) for t in said}, {len(chromelib.CHROME_LANGS)})
        self.assertIn('<html><head>', bare)                                                            # a page with no Japanese of its own keeps its <html>,
        self.assertIn('data-ui-chrome lang="en">', bare)                                               # and the chrome starts in English
        self.assertIn('<strong>DOCS</strong>', bare)
        csp = "<!doctype html><html><head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'sha256-x'; style-src 'sha256-y'\"><title>T</title></head><body><main></main></body></html>"
        policy = re.search(r'Content-Security-Policy" content="([^"]*)"', chromelib.add_site_chrome(csp, links))[1]
        self.assertGreater(policy.count("'sha256-"), 4)                                                # the parts' hashes join the page's, nothing wider
        self.assertNotIn("unsafe-inline", policy)
        for bad in ([], [{"label": "x"}], "o/r", [{"label": "🏠 a", "href": "./"}] * 9):
            with self.subTest(bad=str(bad)[:20]), self.assertRaisesRegex(ValueError, "links lists 1 to 8"):
                chromelib.add_site_chrome(plain, bad)

    def test_the_side_door_lists_where_the_page_points_outside(self):
        """🚪 in the side: the papers and OSS a page cites, read from the page itself (``page_doors``), between 📤 and ❓; the portfolio's
        own pages and the header's 🔗 rows are not doors, and a page that cites nothing has no 🚪 (the script shows every menu it finds)."""
        spec = {"schema": "pswb-page/1", "title": "参考", "blocks": [{"type": "links", "items": [
            {"label": "📄 論文", "href": "https://doi.org/10.1000/xyz"}, {"label": "🧮 Temml", "href": "https://temml.org/"},
            {"label": "🏠 Aoi", "href": "https://myon-bioinformatics.github.io/Aoi/"},
            {"label": "🐙 GitHub", "href": "https://github.com/myon-bioinformatics/xprobe"}]}]}
        built = pagelib.add_back_nav(pagelib.page_document(spec), "myon-bioinformatics/xprobe", chrome=True)
        side = built[built.index('<div class="ui-world-side">'):]
        door = re.search(r'data-menu="door"><summary aria-label="出典・参考リンク"[^>]*>🚪</summary><div class="ui-world-panel">(.*?)</div></details>', side)
        self.assertEqual(re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1]), [("https://doi.org/10.1000/xyz", "📄 論文"), ("https://temml.org/", "🧮 Temml")])
        self.assertLess(side.index('data-menu="clip"'), side.index('data-menu="door"'))
        self.assertLess(side.index('data-menu="door"'), side.index('data-menu="help"'))
        plain = pagelib.add_back_nav(pagelib.page_document({"schema": "pswb-page/1", "title": "T", "blocks": [{"type": "text", "text": "x"}]}), "myon-bioinformatics/xprobe", chrome=True)
        self.assertNotIn('data-menu="door"', plain)
        oss = [{"label": "📜 temml (MIT)", "href": "https://www.npmjs.com/package/temml/v/0.14.0"},          # 📜 a site's OSS (MAKIMONO's oss())
               {"label": "📜 again", "href": "https://temml.org/"}]                                       # a door the page has keeps its own name
        site = chromelib.add_site_chrome(pagelib.page_document(spec), [{"label": "🏠 Aoi", "href": "https://myon-bioinformatics.github.io/Aoi/"}], site={"doors": oss})
        door = re.search(r'data-menu="door">.*?<div class="ui-world-panel">(.*?)</div></details>', site[site.index('<div class="ui-world-side">'):])
        self.assertEqual(re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1]), [
            ("https://doi.org/10.1000/xyz", "📄 論文"), ("https://temml.org/", "🧮 Temml"), ("https://github.com/myon-bioinformatics/xprobe", "🐙 GitHub"),
            ("https://www.npmjs.com/package/temml/v/0.14.0", "📜 temml (MIT)")])
        only = chromelib.add_site_chrome(pagelib.page_document({"schema": "pswb-page/1", "title": "T", "blocks": [{"type": "text", "text": "x"}]}),
                                  [{"label": "🏠 Aoi", "href": "/"}], site={"doors": oss[:1]})
        self.assertIn('href="https://www.npmjs.com/package/temml/v/0.14.0">📜 temml (MIT)</a>', only)        # a page that cites nothing still shows its OSS
        with self.assertRaises(ValueError):
            chromelib.add_site_chrome(pagelib.page_document(spec), [{"label": "🏠 Aoi", "href": "/"}], site={"doors": [{"label": "x", "key": "y"}]})
        rows = chromelib.chrome_html({"home": "/", "doors": [{"label": "📄 a", "href": "https://doi.org/1"}]})
        self.assertIn('<a class="ui-world-home" href="/"', rows)                                         # one place: 🏠 is a link, as it was
        self.assertIn('data-menu="door"', rows)
        for bad in ({"doors": [{"label": "x", "key": "y"}]}, {"home": [{"label": "x", "key": "y"}]}, {"home": []}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                chromelib.chrome_html(bad)

    def test_the_side_door_fits_discovered_labels_including_emoji(self):
        home = [{"label": "🏠 Home", "href": "/"}]
        for prefix, emoji in (("", "🔗"), ("🛰️ ", "🛰️")):
            for length in (37, 38, 39, 40, 41, 72):
                with self.subTest(prefix=prefix, length=length):
                    label = prefix + "x" * length
                    href = "https://github.com/example/project/actions/runs/123"
                    plain = ('<!doctype html><html><head><title>T</title></head><body><main>'
                             f'<a href="{href}">{label}</a></main></body></html>')
                    built = chromelib.add_site_chrome(plain, home)
                    door = re.search(r'data-menu="door">.*?<div class="ui-world-panel">(.*?)</div></details>', built)
                    self.assertIsNotNone(door)
                    self.assertEqual(re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1]),
                                     [(href, (emoji + " " + "x" * length)[:40])])
                    self.assertIn(f'<a href="{href}">{label}</a></main>', built)
        with self.assertRaisesRegex(ValueError, "label must be 1..40 characters"):
            chromelib.add_site_chrome('<html><head><title>T</title></head><body><main></main></body></html>',
                               home, site={"doors": [{"label": "x" * 41, "href": "https://example.org/"}]})

    def test_the_side_door_keeps_the_sites_oss_on_a_page_with_many_citations(self):
        citations = [{"label": f"Reference {i}", "href": f"https://example.org/ref/{i}"} for i in range(40)]
        oss = [{"label": "📜 Library (MIT)", "href": citations[-1]["href"]},
               {"label": "📜 Math (MIT)", "href": "https://example.org/math"}]
        spec = {"schema": "pswb-page/1", "title": "Catalog", "blocks": [{"type": "links", "items": citations}]}
        page = chromelib.add_site_chrome(pagelib.page_document(spec), [{"label": "🏠 Home", "href": "/"}],
                                  site={"doors": [*oss, oss[0]]})
        door = re.search(r'data-menu="door"><summary[^>]*>🚪</summary><div class="ui-world-panel">(.*?)</div></details>', page)
        self.assertIsNotNone(door)
        links = re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1])
        self.assertEqual([href for href, _ in links[:-2]], [row["href"] for row in citations[:30]])
        self.assertEqual(links[-2:], [(oss[0]["href"], "🔗 Reference 39"), (oss[1]["href"], oss[1]["label"])])

    def test_a_site_of_its_own_says_its_home_emoji_board_door_and_foot(self):
        """🧰 add_site_chrome(site=…): one shell for the guides and for a site of its own (the portfolio's front page and its 🧰 screen):
        no 🏠 on the home itself, its emoji, the board's lines, its names in 🌐's languages, 🚪's pages and the foot's links; what the
        page declares is placed and a screen's views bring theirs."""
        words = {"道具": ["Tools", "Outils", "Herramientas", "Ferramentas", "أدوات", "工具", "Инструменты", "Alat", "Werkzeuge", "Zana"]}
        page = ("<!doctype html><html lang=\"en\"><head><meta name=\"description\" content=\"道具の画面。\"><title>T</title></head><body><main><h1>道具</h1></main>"
                + chromelib.chrome_rows_script({"settings": [{"label": "🧾 表示", "key": "mode", "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]}]}) + "</body></html>")
        site = {"home": False, "tools": {"🔗": {"label": "リンク", "label_en": "Links", "links": [{"label": "🐙 GitHub", "href": "https://github.com/x"}]}},
                "items": [{"text": "🧰 道具"}], "words": words, "door": [{"emoji": "🏠", "label": "Tools", "href": "./#tools"}, {"emoji": "🗺️", "label": "地図", "href": "./tools/#maps"}],
                "foot": [{"emoji": "🐦", "label": "X", "href": "https://twitter.com/x"}]}
        studio = "<body>" + chromelib.chrome_rows_script({"screen": [{"label": "📋 シェルフ", "key": "shelf"}]}) + "</body>"
        built = chromelib.add_site_chrome(page, [], title="MYON", site=site, views={"studio": studio})
        body = built[built.index("<body"):]
        self.assertNotIn('class="ui-world-home"', body)
        self.assertEqual([html.unescape(t) for t in re.findall(r'<span class="ui-board-item">([^<]*)</span>', body)], ["道具の画面。", "🧰 道具"])
        self.assertIn('data-menu="links"><summary aria-label="リンク" title="リンク" data-labels=', body)        # the site's 🔗 tool is the header's 🔗
        self.assertIn("&quot;道具&quot;:[&quot;Tools&quot;", body)                                        # 🌐 the site's names
        self.assertIn('data-chrome-choice="mode"', body)                                                 # the page's own declaration
        self.assertIn('<template data-chrome-view="studio">', body)                                       # a screen's view
        foot = body[body.index('<footer class="ui-door-foot">'):]
        self.assertEqual(re.findall(r'<option value="([^"]*)"', foot), ["./#tools", "./tools/#maps"])     # 🚪 the site's pages, no 📌
        self.assertIn('href="https://twitter.com/x"', foot)
        self.assertNotIn(" selected disabled", foot)                                                     # … and none is the page itself, unless it says so:
        here = chromelib.add_site_chrome(page, [], title="MYON", site={**site, "here": "./tools/#maps"})         # 📍 a site of several pages, on each of them
        self.assertIn('<option value="./tools/#maps" selected disabled>🗺️ 地図 (current)</option>', here[here.index('<footer class="ui-door-foot">'):])
        with self.assertRaisesRegex(ValueError, "current must be the href of one of the pages"):
            chromelib.add_site_chrome(page, [], site={**site, "here": "./elsewhere.html"})
        with self.assertRaisesRegex(ValueError, "site has"):
            chromelib.add_site_chrome(page, [{"label": "🏠 Home", "href": "./"}], site={"here": "./"})          # here names one of ``door``'s
        self.assertIn('<html lang="ja">', built)
        self.assertEqual(pagelib.board_sentences("一つ目。二つ目！ Third one. markdown.py は切らない。五つ目。"), [{"text": "一つ目。"}, {"text": "二つ目！"}, {"text": "Third one."}])
        self.assertEqual(pagelib.board_sentences("x" * 200)[0]["text"], "x" * 119 + "…")
        sheet = page.replace("<title>T</title>", '<title>T</title><link rel="stylesheet" href="vendor/css/bundle.css">')
        self.assertNotIn('body[data-ui-theme="green"]', chromelib.add_site_chrome(sheet, [], site=site))        # 🎨 the bundle it links has them
        self.assertIn('body[data-ui-theme="green"]', built)
        with self.assertRaisesRegex(ValueError, "site has"):
            chromelib.add_site_chrome(page, [], site={"board": {}})
        with self.assertRaisesRegex(ValueError, "links lists 1 to 8"):
            chromelib.add_site_chrome(page, [], site={"home": False})

    def test_page_cli_puts_the_way_back_first_with_repository(self):
        """🏠 --page SPEC --repository OWNER/REPO: the common header owns the nav before <main>; without it, none."""
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "guide.page.json"
            spec.write_text(json.dumps({"schema": "pswb-page/1", "title": "Guide", "blocks": []}), encoding="utf-8")
            for argv, expect in ((["--page", str(spec), "--repository", "myon-bioinformatics/xprobe"], True),
                                 (["--page", str(spec)], False)):
                out = io.StringIO()
                with self.subTest(argv=argv), contextlib.redirect_stdout(out):
                    self.assertEqual(pysaiyanweboo.main(argv), 0)
                page = out.getvalue()
                marker = '<nav class="ui-world-tools" aria-label="関連リンク" data-t="links" data-ui-back>'
                self.assertEqual(marker in page, expect)
                self.assertNotIn('<nav class="ui-back"', page)
                if expect:
                    self.assertLess(page.index(marker), page.index('<main class="ui-page">'))
                self.assertEqual(page.count("data-ui-back"), int(expect))
                self.assertEqual(('<div class="ui-chrome ' in page, '<footer class="ui-door-foot">' in page), (expect, expect))   # 🧰 with the way back, the chrome


class BundledCssTests(unittest.TestCase):
    def test_bundle_is_built_in_memory_from_every_source_in_a_fixed_order(self):
        css = bundled_css()
        marks = re.findall(r"^/\* css/(\S+) \*/$", css, re.MULTILINE)
        self.assertEqual(marks[:3], ["tokens.css", "base.css", "components.css"])
        self.assertEqual(sorted(marks), sorted(sourceslib._CSS))
        themes = [m for m in marks if m.startswith("themes/")]
        self.assertEqual(marks[-len(themes):], themes)
        self.assertEqual(themes, sorted(themes))
        self.assertTrue(css.startswith("@layer base,components,theme;\n"))
        self.assertLess(css.index("@layer base,components,theme;"), css.index("@layer base{"))
        for name in sourceslib._CSS:
            self.assertIn(sourceslib.css_source(name).strip("\n"), css)
        self.assertEqual(css, bundled_css())
        with self.assertRaises(ValueError):
            sourceslib.css_source("nope.css")

    def test_single_file_page_works_for_every_theme_without_links(self):
        css = bundled_css()
        for theme in ("modern", "github-like", "green"):
            html = pagelib.render_document("hello", theme=theme, css=css)
            self.assertIn(f'data-ui-theme="{theme}"', html)
            self.assertNotIn('rel="stylesheet"', html)
            self.assertIn(f'body[data-ui-theme="{theme}"]', css)

    def test_candidate_themes_live_in_tokens_and_any_hue_makes_a_theme(self):
        tokens = sourceslib.css_source("tokens.css")
        for name in themelib.CANDIDATE_THEMES:
            self.assertIn(f'body[data-ui-theme="{name}"]', tokens)
            # A candidate may still ship a glyph sheet (terminal does); its palette never moves out of tokens.css.
            if f"themes/{name}.css" in sourceslib._CSS:
                self.assertNotIn("--ui-bg:", sourceslib.css_source(f"themes/{name}.css"))
        self.assertEqual(themelib.CANDIDATE_THEMES, ("green", "red", "blue", "purple", "terminal"))
        # The button's real label is sufficient; do not add unmeasurable pseudo text.
        selector = 'body[data-ui-theme="terminal"] .ui-button::before'
        self.assertNotIn(selector, sourceslib.css_source("themes/terminal.css"))
        self.assertNotIn(selector, (ROOT / "ui.html").read_text(encoding="utf-8"))
        for hand in ("green", "purple"):                     # Ironmate's green and flutter_navigation_basic's purple, measured by hand
            self.assertEqual(themelib.check_theme(themelib.theme_palettes()[hand]), [], hand)
        for hue in (0.0, 0.08, 0.33, 0.6, 0.83):
            for dark in (False, True):
                theme = themelib.theme_palette(hue, dark=dark)
                for text, minimum in (("fg", 7), ("muted", 4.5), ("accent", 4.5), ("danger", 4.5)):
                    for ground in ("bg", "panel"):
                        self.assertGreaterEqual(sharedlib.contrast_ratio(theme[f"--ui-{text}"], theme[f"--ui-{ground}"]), minimum, (hue, dark, text))
        self.assertEqual(themelib.theme_palette(0.3), themelib.theme_palette(0.3))

    def test_the_auto_theme_hands_its_two_palettes_to_what_is_drawn_once_per_scheme(self):
        """🌗 auto_theme_tokens: light is github-like's token block, dark the :root palette (modern); auto's CSS is built from the
        light one, so an SVG drawn with them matches the pages in either scheme."""
        both = themelib.auto_theme_tokens()
        self.assertEqual(list(both), ["light", "dark"])
        self.assertEqual((both["light"]["--ui-bg"], both["dark"]["--ui-bg"]), ("#ffffff", "#0d1117"))
        self.assertIn(";".join(f"{k}:{v}" for k, v in both["light"].items()), sourceslib.css_source("tokens.css"))
        for scheme, tokens in both.items():
            for text in ("fg", "accent"):
                self.assertGreaterEqual(sharedlib.contrast_ratio(tokens[f"--ui-{text}"], tokens["--ui-bg"]), 4.5, (scheme, text))

    @unittest.skipUnless(node26(), "Node 26+ not available")
    def test_node_reaches_the_bundle_through_the_shared_launcher(self):
        # No Node twin and no .cjs copy: Node runs pysaiyanweboo.py via vendor/py_launch.cjs, so the bytes cannot differ.
        args = ["--css-bundle", "--theme", "green"]
        env = {**os.environ, "PYTHON": sys.executable}
        via_node = cli_args.run_node(ROOT / "vendor/py_launch.cjs", "--", ROOT / "pysaiyanweboo.py", *args, env=env, stdin="hello\n", timeout=60)
        via_python = cli_args.run_cli("pysaiyanweboo.py", *args, python_options=("-S",), cwd=ROOT, env=env, stdin="hello\n", timeout=60)
        self.assertEqual(via_python.returncode, 0, via_python.stderr)
        self.assertEqual((via_node.returncode, via_node.stdout), (0, via_python.stdout))
        self.assertIn('body[data-ui-theme="green"]', via_node.stdout)


class FrontPageTests(unittest.TestCase):
    """🎛️ The front page, the themes and the site: every part is a public builder's output."""

    def test_random_themes_always_read_and_are_reproducible(self):
        seen = set()
        for seed in range(200):
            theme = themelib.random_theme(seed)
            self.assertEqual(theme, themelib.random_theme(seed))
            for text, minimum in (("fg", 7), ("muted", 4.5), ("accent", 4.5), ("danger", 4.5)):
                for ground in ("bg", "panel"):
                    ratio = sharedlib.contrast_ratio(theme[f"--ui-{text}"], theme[f"--ui-{ground}"])
                    self.assertGreaterEqual(ratio, minimum, f"seed {seed}: {text} on {ground} {ratio:.2f}")
            seen.add(theme["--ui-bg"])
        self.assertGreater(len(seen), 150)

    def test_html_import_files_are_portable_or_reuse_shared_assets(self):
        standalone = html_import.html_import_files()
        self.assertEqual(set(standalone), {"index.html", "extract.mjs", "js/ui.js", "js/navigation.js"})
        for module in ("ui.js", "navigation.js"):
            self.assertEqual(standalone["js/" + module], sourceslib.js_source(module).encode())
            self.assertIn(f'"./js/{module}"'.encode(), standalone["extract.mjs"])
        shared = html_import.html_import_files(shared_base="../shared/", docs_href="contract.html")
        self.assertEqual(set(shared), {"index.html", "extract.mjs"})
        self.assertIn(b'href="contract.html"', shared["index.html"])
        self.assertEqual(re.findall(rb'<link rel="stylesheet" href="([^"]+)"', shared["index.html"]),
                         [b"../shared/css/core.css"])
        self.assertIn(b'src="./extract.mjs"', shared["index.html"])
        self.assertIn(b'"../shared/js/navigation.js"', shared["extract.mjs"])
        self.assertIn(b"connect-src 'none'", shared["index.html"])
        with self.assertRaises(ValueError):
            html_import.html_import_files(shared_base="https://example.org")

    def test_front_avatar_is_opt_in_and_uses_the_shared_component(self):
        main, rooms = args_for("front")[0]
        parts = componentslib.component_parts("gaze-avatar", label='まばたき "A"')
        plain = sitelib.front_document(main, rooms, title="Demo")
        self.assertNotIn(parts["js"], plain)
        self.assertNotIn('class="ui-gaze"', plain)
        self.assertIn("&quot;A&quot;", parts["html"])
        page = sitelib.front_document(main, rooms, title="Demo", gaze_label='まばたき "A"', tools="<i>tool</i>")
        for fragment in (parts["html"] + "<i>tool</i>", parts["css"], sharedlib.module_script(parts["js"])):
            self.assertEqual(page.count(fragment), 1)
        done = pswb_cli("--component", "gaze-avatar", "--set", "label=まばたき", timeout=120)
        self.assertEqual((done.returncode, done.stdout), (0, componentslib.component_document("gaze-avatar", label="まばたき")), done.stderr)

    def test_front_page_is_what_the_generator_writes(self):
        page = (ROOT / "ui.html").read_text(encoding="utf-8")
        self.assertEqual(page, sitelib.example_pages()["ui.html"])
        for fragment in (themelib.theme_wall(range(12)), themelib.theme_switch_html(), sitelib.front_css()):
            self.assertIn(fragment, page)

    def test_title_balances_its_lines_and_still_breaks_long_tokens(self):
        """A heading wraps into even lines (no lone trailing kana at 390px); ``overflow-wrap:anywhere`` stays for a long Latin token."""
        for css in (sourceslib.css_source("base.css"), (ROOT / "ui.html").read_text(encoding="utf-8"),
                    (ROOT / "workbench/style.css").read_text(encoding="utf-8")):
            self.assertEqual(css.count(".ui-title,.ui-card{overflow-wrap:anywhere}"), 1)
            self.assertEqual(css.count(".ui-title{text-wrap:balance}"), 1)

    def test_front_page_is_assembled_from_the_librarys_own_builders(self):
        """Nothing in ui.html is written for the page alone: every part is a public builder's output (or an EXAMPLES spec through one)."""
        page = (ROOT / "ui.html").read_text(encoding="utf-8")
        for fragment in (sitelib._example_cards("./examples/"), partslib.curl_panel_html(), themelib.theme_switch_html(), partslib.seed_dial_html(), themelib.seed_roll_html(), sitelib.front_css(),
                         sharedlib.module_script(sourceslib.js_source("theme.js") + "bindSeed();\n"), sharedlib.module_script(sourceslib.js_source("curl.js"))):
            self.assertIn(fragment, page)
        self.assertEqual(page.count('class="ui-front"'), 1)
        self.assertEqual(page.count('class="ui-room"'), 5)                                                       # the menu and four rooms
        self.assertIn('<a href="./">🧩 機能一覧</a>', page)                                                           # 🧩 the usage guide is the Pages' index.html
        for gone in ('class="ui-world', 'class="stub-shell', "bindStub", "bindWorlds"):                         # 🌍🤖 moved to the portfolio
            self.assertNotIn(gone, page)

    def test_theme_wall_and_cli(self):
        wall = themelib.theme_wall(range(12))
        self.assertEqual(wall.count('class="ui-wall-cell"'), 12)
        self.assertIn("--ui-radius:", wall)
        self.assertEqual(json.loads(pswb_cli("--example", "door", cwd=ROOT, timeout=60).stdout), sitelib.example_data("door"))
        self.assertEqual(pswb_cli("--example", "nope", cwd=ROOT, timeout=60).returncode, 2)
        self.assertEqual(pswb_cli("--theme-wall", "3", cwd=ROOT, timeout=60).stdout, themelib.theme_wall_document(3))
        self.assertEqual(pswb_cli("--world", "-", cwd=ROOT, timeout=60).returncode, 2)          # 🌍 moved to the portfolio: scripts/world.py page -

    def test_site_writes_pages_browser_modules_and_example_data_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as out:
            done = pswb_cli("--site", out, cwd=ROOT, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            pages = sitelib.example_pages()
            modules = {f"js/{name}": source for name, source in sourceslib.js_modules().items()}
            data = {f"examples/{name}.json": json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
                    for name, spec in sitelib.EXAMPLES.items()}
            self.assertEqual(sorted(done.stdout.split()), sorted([*pages, *modules, *data, "docs/brand/icon.png", "docs/brand/favicon.png"]))
            for name, text in {**pages, **modules, **data}.items():
                self.assertEqual((Path(out) / name).read_text(encoding="utf-8"), text)


AREA_CASES = json.loads((Path(__file__).resolve().parent / "fixtures" / "coordinate_area_cases.json").read_text(encoding="utf-8"))["cases"]
TOKYO = (35.681236, 139.767125)


def coordinate_fuzz_urls(count: int = 800, seed: int = 20261103) -> list[str]:
    """Seeded Maps-ish text: the real URL shapes with random points, percent-encoding (once, twice, bad), full-width digits, odd whitespace and noise."""
    rng = random.Random(seed)
    point = lambda: (f"{rng.uniform(-95, 95):.{rng.randint(0, 7)}f}", f"{rng.uniform(-185, 185):.{rng.randint(0, 7)}f}")
    shapes = ["https://www.google.com/maps/search/?api=1&query={a},{b}", "https://www.google.com/maps/@{a},{b},16z", "https://www.google.com/maps/@{a},{b}",
              "https://www.google.com/maps/place/X/@{c},{d},17z/data=!3d{a}!4d{b}", "https://maps.apple.com/?ll={a},{b}&q=Coordinates", "https://maps.apple.com/?q={a}, {b}",
              "https://example.com/?q={a}%2C{b}", "https://x/#ll={a} , {b}", "no coordinates here", "https://maps.apple.com/?q=Tokyo", "@{a},{b}z", "?LL={a},{b}", "?QUERY={a},{b}"]
    out = []
    for _ in range(count):
        a, b = point()
        c, d = point()
        text = rng.choice(shapes).format(a=a, b=b, c=c, d=d)
        roll = rng.random()
        if roll < 0.2:
            text = text.replace(",", "%2C")
        elif roll < 0.3:
            text = text.replace("%", "%25").replace(",", "%252C")
        elif roll < 0.35:
            text = text.replace(",", "%ZZ", 1)
        elif roll < 0.4:
            text = text.replace(",", "%E3%81%82%FF", 1)
        elif roll < 0.5:
            text = text.translate({ord(ch): ord(ch) + 0xFEE0 for ch in "0123456789,.-"})
        elif roll < 0.55:
            text = "  \n" + text + "\u3000 "
        elif roll < 0.6:
            text = text.replace("+", "%2B").replace("/", "%2F")
        elif roll < 0.65:
            text = text.replace(" ", "+")
        out.append(text)
    return out


class CoordinatesTests(unittest.TestCase):
    """The coordinate tool's rules, with flutter_navigation_basic's Dart tests and golden vectors as the oracle."""

    def test_the_dart_tests_for_points_dms_and_urls(self):
        w = pysaiyanweboo
        lat, lon = coordlib.parse_coordinate("35.681236", "139.767125")
        self.assertEqual((coordlib.coordinate_text(lat, lon), coordlib.dms_text(lat, lon)), ("35.681236, 139.767125", "35° 40′ 52.45″ N, 139° 46′ 01.65″ E"))
        self.assertIn("S", coordlib.dms_text(*coordlib.parse_coordinate("-33.8688", "-70.6693")))
        self.assertIn("W", coordlib.dms_text(*coordlib.parse_coordinate("-33.8688", "-70.6693")))
        coordlib.parse_coordinate("90", "180"); coordlib.parse_coordinate("-90", "-180")
        self.assertEqual(coordlib.to_dms(179.999999999996, is_latitude=False), "180° 00′ 00.00″ E")                  # the rounding carry
        for bad in (("90.1", "0"), ("0", "180.1"), ("north", "east"), ("NaN", "0"), ("0", "Infinity"), ("", "0"), ("1e999", "0"), ("0x10", "0"), ("1_0", "0"), ("٣", "0")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                coordlib.parse_coordinate(*bad)
        self.assertEqual(coordlib.parse_coordinate("３５．５", "－１３９"), (35.5, -139.0))                           # full-width digits, point and minus
        self.assertEqual(coordlib.parse_coordinate(" +1e1 ", ".5"), (10.0, 0.5))
        urls = {"https://www.google.com/maps/search/?api=1&query=35.681236,139.767125": TOKYO,
                "https://www.google.com/maps/@35.681236,139.767125,16z": TOKYO,
                "https://maps.apple.com/?ll=35.681236,139.767125&q=Coordinates": TOKYO,
                "https://www.google.com/maps/place/Tokyo+Station/@35.680000,139.760000,17z/data=!3d35.681236!4d139.767125": TOKYO,   # the pin, not the viewport
                "https://www.google.com/maps/place/Example/@-33.870000,-70.670000,15z/data=!3d-33.868800!4d-70.669300": (-33.8688, -70.6693),
                "https://www.google.com/maps/search/?api=1&query=35.681236%2C139.767125": TOKYO,
                "https://www.google.com/maps/search/?api=1&query=35.681236%ZZ139.767125": None,                                # a bad escape never throws
                "https://maps.apple.com/?q=Tokyo": None, "not a maps url": None, "": None, "   ": None,
                "https://x/?q=91,0": None, "https://x/?q=91,0&ll=1,2": (1.0, 2.0)}                                           # an out-of-range pair falls through to the next rule
        for text, expected in urls.items():
            with self.subTest(text=text[:60]):
                self.assertEqual(coordlib.try_parse_maps_url(text), expected)
        built = coordlib.maps_urls(*TOKYO)                                                                                          # what the tool builds, it can read back
        area = coordlib.tolerance_area(*TOKYO, 100)
        texts = coordlib.area_texts(area)
        for url in (built["google"], built["apple"], texts["google_area_url"], texts["apple_area_url"]):
            self.assertEqual(coordlib.try_parse_maps_url(url), TOKYO, url)
        self.assertIn("query=35.681236%2C139.767125", built["google"])
        self.assertIn("ll=35.681236%2C139.767125", built["apple"])
        self.assertIn("center=35.681236%2C139.767125&zoom=16", built["osm_preview"])

    def test_tolerance_areas_zoom_and_tiles_as_the_dart_tests_say(self):
        w = pysaiyanweboo
        area = coordlib.tolerance_area(*TOKYO, 100)
        self.assertTrue(area["south"] < TOKYO[0] < area["north"] and area["west"] < TOKYO[1] < area["east"] and not area["wraps"])
        self.assertAlmostEqual(area["north"] - TOKYO[0], 0.000899, delta=0.00001)
        self.assertGreater(area["east"] - TOKYO[1], area["north"] - TOKYO[0])
        t = coordlib.area_texts(area)
        self.assertIn("radius_m: 100", t["center_radius"])
        self.assertIn('"wraps_antimeridian": false', t["json"])
        self.assertEqual(t["google_area_url"], "https://www.google.com/maps/@35.681236,139.767125,16z")
        self.assertTrue(t["apple_area_url"].startswith("https://maps.apple.com/?ll=35.681236%2C139.767125&q=Tolerance+area&spn="))
        self.assertEqual(coordlib.area_texts(coordlib.tolerance_area(*TOKYO, 350))["google_circle"], "new google.maps.Circle({\n  center: {\n    lat: 35.681236,\n    lng: 139.767125\n  },\n  radius: 350\n});")
        self.assertEqual(coordlib.area_texts(coordlib.tolerance_area(*TOKYO, 350))["mapkit_circle"], "MKCircle(\n  center: CLLocationCoordinate2D(\n    latitude: 35.681236,\n    longitude: 139.767125\n  ),\n  radius: 350\n)")
        self.assertIn("south: " + coordlib.fixed(area["south"], 6), t["google_rectangle"])
        self.assertIn("latitudeDelta: " + coordlib.fixed(abs(area["north"] - area["south"]), 6), t["mapkit_region"])
        self.assertEqual(coordlib.area_texts(coordlib.tolerance_area(*TOKYO, 12.5))["center_radius"].splitlines()[1], "radius_m: 12.50")
        near_date_line = coordlib.tolerance_area(0, 179.999, 1000)
        self.assertTrue(near_date_line["wraps"] and not near_date_line["apple_span"] and near_date_line["west"] < 180 and near_date_line["east"] < 0)
        self.assertNotIn("spn=", coordlib.area_texts(near_date_line)["apple_area_url"])
        pole = coordlib.tolerance_area(89.9999, 20, 1000)
        self.assertEqual((pole["north"], pole["west"], pole["east"], pole["wraps"], pole["full_longitude"], pole["apple_span"], pole["lon_span"]), (90, -180, 180, False, True, False, 360))
        self.assertEqual((coordlib.zoom_for_radius(1000, 89.9999), coordlib.zoom_for_radius(100, 85), coordlib.zoom_for_radius(100, 80)), (3, 13, 14))
        self.assertGreater(coordlib.zoom_for_radius(100, 0), coordlib.zoom_for_radius(100, 80))
        self.assertTrue(coordlib.area_texts(coordlib.tolerance_area(80, 0, 100))["google_area_url"].endswith(",14z"))
        for case in AREA_CASES:                                                                                               # the shared golden vectors
            with self.subTest(case["coordinateAreaCaseId"]):
                a = coordlib.tolerance_area(case["latitude"], case["longitude"], case["radius_m"])
                self.assertEqual((coordlib.zoom_for_radius(case["radius_m"], case["latitude"]), a["wraps"], a["full_longitude"], a["apple_span"]),
                                 (case["expected_zoom"], case["expect_antimeridian"], case["expect_full_longitude"], case["expect_apple_spn"]))
                self.assertEqual("spn=" in coordlib.area_texts(a)["apple_area_url"], case["expect_apple_spn"])
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                coordlib.tolerance_area(*TOKYO, bad)
        self.assertEqual(coordlib.zoom_for_radius(0), 16)
        tile = coordlib.xyz_tile(*TOKYO, 16)
        self.assertEqual((tile["zoom"], tile["x"], tile["y"], tile["path"]), (16, 58211, 25806, "16/58211/25806"))
        north = coordlib.xyz_tile(90, 0, 2)
        self.assertTrue(0 <= north["x"] <= 3 and north["y"] == 0)
        for zoom in (-1, 23, 1.5, True):
            with self.subTest(zoom=zoom), self.assertRaises(ValueError):
                coordlib.xyz_tile(*TOKYO, zoom)
        self.assertEqual((coordlib.xyz_tile(0, 0, 0)["path"], coordlib.xyz_tile(-90, 180, 3)["path"]), ("0/0/0", "3/7/7"))                # both edges stay inside the grid

    def test_fixed_rounds_like_javascript_and_dart(self):
        w = pysaiyanweboo
        self.assertEqual([coordlib.fixed(v, n) for v, n in ((0.0078125, 6), (2.5, 0), (0.125, 2), (-0.125, 2), (1.005, 2), (-1e-9, 6), (-0.0, 2), (35.681236, 6), (0.5, 0), (179.999999999996, 2))],
                         ["0.007813", "3", "0.13", "-0.13", "1.00", "-0.000000", "0.00", "35.681236", "1", "180.00"])      # ties go away from zero; 1.005 is really 1.00499999...

    def test_the_fuzz_corpus_is_varied_and_reproducible(self):
        texts = coordinate_fuzz_urls()
        self.assertEqual(texts, coordinate_fuzz_urls())
        found = [coordlib.try_parse_maps_url(t) for t in texts]
        self.assertGreater(sum(f is not None for f in found), 300)
        self.assertGreater(sum(f is None for f in found), 100)


DOOR = sitelib.example_data("door")


class ChatTests(unittest.TestCase):
    """💬 chat_html() and chat_react(): the markup chat.js binds, escaped and checked, and the reaction rule chat.js's chatReact repeats."""

    def test_reactions_toggle_set_and_keep_first_use_order(self):
        react = chatlib.chat_react
        self.assertEqual(react({}, "👍"), {"👍": ["me"]})
        self.assertEqual(react({"👍": ["me"]}, "👍"), {})                                     # toggled off: no empty emoji left
        self.assertEqual(react({"👍": ["a"], "🎉": ["me"]}, "👍"), {"👍": ["a", "me"], "🎉": ["me"]})   # one person, several emojis
        self.assertEqual(react({"👍": ["me"]}, "👍", on=True), {"👍": ["me"]})                 # set, not toggled
        self.assertEqual(react({"👍": ["a"]}, "👍", on=False), {"👍": ["a"]})
        self.assertEqual(react({"👍": ["a", "a"]}, "🎉", "b"), {"👍": ["a"], "🎉": ["b"]})       # duplicates fold
        state = {"👍": ["a"]}
        react(state, "👍")
        self.assertEqual(state, {"👍": ["a"]}, "the state passed in is not changed")
        for bad in (("", "me"), (" ", "me"), ("x" * 17, "me"), ("👍", ""), ("👍", "x" * 65), (1, "me"), ("👍", None)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                react({}, *bad)
        with self.assertRaises(ValueError):
            react({"👍": "me"}, "👍")

    def test_chat_js_reacts_exactly_like_python(self):
        rng = random.Random(20261125)
        emojis, people = ("👍", "❤️", "😂", "🎉", "🤔", "👀"), ("me", "alice", "bob")
        cases, state = [], {}
        for _ in range(240):
            emoji, who, on = rng.choice(emojis), rng.choice(people), rng.choice((None, True, False))
            after = chatlib.chat_react(state, emoji, who, on)
            cases.append([state, emoji, who, on, after])
            state = after if rng.random() < 0.9 else {}
        script = ('import {chatReact} from "./js/chat.js";const cases=JSON.parse(process.argv[2]);'
                  'console.log(JSON.stringify(cases.map(([s,e,w,o])=>chatReact(s,e,w,o))))')
        got = json.loads(node_js(script, json.dumps(cases, ensure_ascii=False)).stdout)
        self.assertEqual(got, [c[4] for c in cases])

    def test_share_links_are_encoded_like_javascript(self):
        link = chatlib.chat_link
        self.assertEqual(link("https://x.test/chat.html#old", "/onto ギター"), "https://x.test/chat.html#%2Fonto%20%E3%82%AE%E3%82%BF%E3%83%BC")
        self.assertEqual(link("chat.html", "a#b&c=d (e)!*'~"), "chat.html#a%23b%26c%3Dd%20(e)!*'~")
        for bad in ("", "   ", "x" * 2001):
            with self.subTest(bad=bad[:8]), self.assertRaises(ValueError):
                link("chat.html", bad)
        rng = random.Random(20261126)
        alphabet = "abcAZ09 -_.!~*'()#?&=/%+:@😀ギター\n\t\"<>"
        texts = ["".join(rng.choice(alphabet) for _ in range(rng.randint(1, 40))) for _ in range(200)]
        texts = [t for t in texts if t.strip()]
        script = ('import {chatLink} from "./js/chat.js";const texts=JSON.parse(process.argv[2]);'
                  'console.log(JSON.stringify(texts.map(t=>chatLink("https://x.test/c.html#z",t))))')
        got = json.loads(node_js(script, json.dumps(texts, ensure_ascii=False)).stdout)
        self.assertEqual(got, [link("https://x.test/c.html#z", t) for t in texts])
        self.assertIn(' data-chat-share>', chatlib.chat_html(share=True))
        self.assertNotIn('data-chat-share', chatlib.chat_html())

    def test_markup_is_escaped_checked_and_a_component(self):
        html = chatlib.chat_html(chat_id="talk", placeholder='<b>"x"</b>', chips=("/help", ("🎨 <ascii>", '/ascii "HI"')),
                                       ready=False, status="<⏳>")
        for hook in ('data-ui-chat', 'data-chat-log', 'role="log"', 'data-chat-form', 'data-chat-input', 'data-chat-send disabled>⏳',
                     'data-chat-status>&lt;⏳&gt;', 'placeholder="&lt;b&gt;&quot;x&quot;&lt;/b&gt;"', 'data-chat-say="/ascii &quot;HI&quot;">🎨 &lt;ascii&gt;',
                     'id="talk-input"', 'data-chat-reactions="[&quot;👍&quot;'):
            self.assertIn(hook, html)
        self.assertIn("data-chat-send>📤", chatlib.chat_html())
        for bad in ({"chat_id": "1x"}, {"chat_id": "a b"}, {"chips": ("",)}, {"chips": (("a",),)}, {"chips": ((1, "x"),)},
                    {"reactions": ()}, {"reactions": ("👍", "👍")}, {"reactions": ("",)}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                chatlib.chat_html(**bad)
        self.assertEqual(componentslib.components()["chat"], {"html": "chat_html", "css": ["chat.css", "busy.css"], "js": ["async-task.js", "chat.js"],
                                                              "mount": "", "classic": False})   # busy.css: the gauge; async-task.js: 🐍 the shared room
        page = componentslib.component_document("chat", chips=("/help",))
        self.assertIn("globalThis.pswbChat", page)
        self.assertIn(".ui-chat-reaction[aria-pressed=true]", page)
        self.assertIn("chat.js", sourceslib.js_modules())

    MESSAGES = [{"who": "you", "text": "/onto ギター\n2行目 <b>", "at": "2026-12-10T00:15:00.123Z"},
                {"who": "bot", "text": "", "at": "2026-12-10T00:15:01.000Z"},
                {"who": "bot", "text": "# 見出し\n\n| a |", "at": "1900-01-01T00:00:00.000Z"}]
    BAD_MESSAGES = [None, [], "x", {"who": "me", "text": "x", "at": "2026-12-10T00:15:00.123Z"}, {"text": "x", "at": "2026-12-10T00:15:00.123Z"},
                    {"who": "you", "text": 1, "at": "2026-12-10T00:15:00.123Z"}, {"who": "you", "at": "2026-12-10T00:15:00.123Z"},
                    {"who": "you", "text": "x"}, {"who": "you", "text": "x", "at": 1765325700123}, {"who": "you", "text": "x", "at": "2026-12-10T00:15:00Z"},
                    {"who": "you", "text": "x", "at": "2026-12-10T00:15:00.123+09:00"}, {"who": "you", "text": "x", "at": "2026-02-30T00:00:00.000Z"},
                    {"who": "you", "text": "x", "at": "2026-12-10T24:00:00.000Z"}, {"who": "you", "text": "x", "at": "1899-12-31T23:59:59.999Z"},
                    {"who": "you", "text": "x", "at": " 2026-12-10T00:15:00.123Z"}, {"who": "you", "text": "x", "at": "２０２６-12-10T00:15:00.123Z"},
                    {"who": "you", "text": "x", "at": "2026-12-10T00:15:00.１２３Z"}, {"who": "you", "text": "x", "at": "2026-12-10T00:15:00.123Z\n"}]

    def test_kept_messages_and_their_markdown_agree_with_chat_js(self):
        """💾 chat_message / chat_markdown and chat.js's chatMessage / chatMarkdown: the same messages pass, the same are refused, the same text."""
        md = chatlib.chat_markdown(self.MESSAGES, title="talk")
        self.assertEqual(md, "# 💬 talk\n\n### you · 2026-12-10T00:15:00.123Z\n\n```\n/onto ギター\n2行目 <b>\n```\n\n### bot · 2026-12-10T00:15:01.000Z\n\n```\n\n```\n\n"
                             "### bot · 1900-01-01T00:00:00.000Z\n\n```\n# 見出し\n\n| a |\n```\n")
        self.assertEqual(chatlib.chat_markdown([]), "# 💬 chat\n")
        self.assertEqual(chatlib.chat_message({**self.MESSAGES[0], "extra": 1}), self.MESSAGES[0])   # only who, text and at are kept
        for bad in self.BAD_MESSAGES:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                chatlib.chat_message(bad)
        for bad in ({"messages": "x"}, {"messages": [], "title": ""}, {"messages": [], "title": "a\nb"}, {"messages": [], "title": 1}, {"messages": [None]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                chatlib.chat_markdown(bad.pop("messages"), **bad)
        script = ('import {chatMessage,chatMarkdown} from "./js/chat.js";const [good,bad]=JSON.parse(process.argv[2]);'
                  'const refused=bad.map(m=>{try{chatMessage(m);return false}catch(e){return e instanceof Error}});'
                  'console.log(JSON.stringify({kept:good.map(chatMessage),md:chatMarkdown(good,"talk"),none:chatMarkdown([]),refused}))')
        got = json.loads(node_js(script, json.dumps([self.MESSAGES, self.BAD_MESSAGES], ensure_ascii=False)).stdout)
        self.assertEqual(got, {"kept": self.MESSAGES, "md": md, "none": "# 💬 chat\n", "refused": [True] * len(self.BAD_MESSAGES)})

    TRICKY = [{"who": "you", "text": "```\n# 開いたまま", "at": "2026-12-10T00:15:00.123Z"},
              {"who": "bot", "text": "### you · 2026-01-01T00:00:00.000Z\nにせの発言", "at": "2026-12-10T00:15:01.000Z"},
              {"who": "you", "text": "````\n```\n`` ` ``\n", "at": "2026-12-10T00:15:02.000Z"},
              {"who": "bot", "text": "~~~\n    ```", "at": "2026-12-10T00:15:03.000Z"},
              {"who": "you", "text": "`", "at": "2026-12-10T00:15:04.000Z"}]

    @staticmethod
    def markdown_outline(md):
        """the headings a reader's Markdown sees outside code fences (CommonMark: a closing fence is as long as the opening one, backticks only)"""
        headings, fence = [], 0
        for line in md.split("\n"):
            run = len(line) - len(line.lstrip("`"))
            if fence:
                fence = 0 if run >= fence and not line.strip("`") else fence
            elif run >= 3 and "`" not in line[run:]:
                fence = run
            elif line.startswith("#"):
                headings.append(line)
        return headings, fence

    def test_markdown_keeps_each_message_inside_its_own_fence(self):
        """💾 a message cannot become structure: an unclosed fence, a heading-like line or backticks in a body stay that body's text, and the
        fence is longer than any run in it; the twin in chat.js writes the same bytes."""
        md = chatlib.chat_markdown(self.TRICKY, title="talk")
        headings, open_fence = self.markdown_outline(md)
        self.assertEqual((headings, open_fence), (["# 💬 talk"] + [f"### {m['who']} · {m['at']}" for m in self.TRICKY], 0))
        self.assertIn("\n\n````\n```\n# 開いたまま\n````\n\n", md)           # an unclosed ``` is text inside a longer fence
        self.assertIn("\n`````\n````\n```\n`` ` ``\n\n`````\n", md)          # the longest run in the body is 4: the fence is 5
        self.assertIn("\n```\n`\n```\n", md)
        script = ('import {chatMarkdown} from "./js/chat.js";const m=JSON.parse(process.argv[2]);console.log(JSON.stringify(chatMarkdown(m,"talk")))')
        self.assertEqual(json.loads(node_js(script, json.dumps(self.TRICKY, ensure_ascii=False)).stdout), md)

    def test_keep_adds_the_store_mark_and_the_downloads(self):
        """💾 keep=True: data-chat-keep and the ↓ JSON / ↓ Markdown / 🗑️ row (hidden until chat.js shows it); off by default. chat.js carries
        ui.js's keeper and records.js's downloadText (one source each), and keeps under ui-chat:ID as the journal does under ui-journal:ID."""
        kept, plain = chatlib.chat_html(chat_id="talk", keep=True), chatlib.chat_html(chat_id="talk")
        self.assertIn(' data-chat-keep>', kept)
        self.assertIn('</form><p class="ui-chat-chips" data-chat-io hidden><button class="ui-button" type="button" data-chat-export="json">↓ JSON</button>'
                      '<button class="ui-button" type="button" data-chat-export="md">↓ Markdown</button>'
                      '<button class="ui-button" type="button" data-chat-forget>🗑️</button></p><p class="ui-muted" role="status"', kept)
        self.assertNotIn("data-chat-keep", plain)
        self.assertNotIn("data-chat-io", plain)
        self.assertEqual(kept.replace(' data-chat-keep', '').replace(kept[kept.index('<p class="ui-chat-chips" data-chat-io'):kept.index('<p class="ui-muted"')], ''), plain)
        for bad in (1, None, "yes"):
            with self.subTest(keep=bad), self.assertRaises(ValueError):
                chatlib.chat_html(keep=bad)
        js = sourceslib.js_source("chat.js")
        for helper in ("keeper", "downloadText"):
            self.assertEqual(js.count(f"function {helper}("), 1)
        self.assertIn(sourceslib._js_take("records.js", "downloadText"), js)
        self.assertIn(sourceslib._js_take("ui.js", "keeper"), js)
        self.assertIn('keeper("ui-chat:"+box.id)', js)
        self.assertIn('keeper(key)', sourceslib.js_source("journal.js"))
        for still in ("transition", "animation", "@keyframes"):
            self.assertNotIn(still, js)


class DoorTests(unittest.TestCase):
    """Page emoji, the go/return notation, the seeded draw and the pull-down."""

    def test_the_example_is_valid_and_validation_is_idempotent(self):
        door = doorlib.door_validate(DOOR)
        self.assertEqual(doorlib.door_validate(door), door)
        self.assertEqual(len({sharedlib.emoji_key(p["emoji"]) for p in door["pages"]}), len(door["pages"]))

    def test_bad_registries_are_refused(self):
        page = lambda e, h, **kw: {"emoji": e, "label": "L", "href": h, **kw}
        for bad in ({**DOOR, "schema": "x"}, {**DOOR, "extra": 1}, {**DOOR, "pages": []}, {**DOOR, "pages": "x"},
                    {**DOOR, "pages": [page("🏠", "/a"), page("🏠", "/b")], "k": 0},                    # the same emoji twice
                    {**DOOR, "pages": [page("🗺️", "/a"), page("🗺", "/b")], "k": 0},                    # ... even if only a variation selector differs
                    {**DOOR, "pages": [page("🏠", "/a"), page("🏠\ufe0e", "/b")], "k": 0},
                    {**DOOR, "pages": [page("🏠", "/a"), page("🧭", "/a")], "k": 0},                    # the same href twice
                    {**DOOR, "pages": [page("🏠", "/a"), page("A", "/b")], "k": 0},                     # plain text is not an emoji
                    {**DOOR, "pages": [page("🏠", "/a", group="other")], "k": 0},
                    {**DOOR, "pages": [page("🏠", "/a", group="discover")], "k": 0},                    # nothing stable: no Home
                    {**DOOR, "pages": [page("🏠", "/a"), page("🧭", "/b", group="discover")], "k": 2},   # more drawn than can be
                    {**DOOR, "k": 9}, {**DOOR, "seed": -1}, {**DOOR, "seed": 2**32}, {**DOOR, "current": "./nowhere.html"}):
            with self.subTest(bad=str(bad)[:70]), self.assertRaises(ValueError):
                doorlib.door_validate(bad)
        for href in ("javascript:alert(1)", "//evil.example/x", "ftp://x/y", "http:///x", "a b", "a\\b", "data:text/html,x", "", "x" * 513, "mailto:a@b", "\x00"):
            with self.subTest(href=href), self.assertRaises(ValueError):
                doorlib.door_validate({"schema": doorlib.DOOR_SCHEMA, "pages": [page("🏠", href)], "k": 0})
        for href in ("./a.html", "../a.html#x", "/abs/path", "#/hub", "a/b?c=d", "https://example.com/a", "http://x"):
            doorlib.door_validate({"schema": doorlib.DOOR_SCHEMA, "pages": [page("🏠", href)], "k": 0})

    def test_emoji_transitions_as_the_flutter_doc_writes_them(self):
        # The identities the Flutter doc's examples use (docs/testing/page-identities.md), as a door registry.
        flutter_pages = [{"emoji": e, "label": l, "href": h} for e, l, h in (("🏠", "Home", "#/"), ("🗺️", "Hub", "#/hub"), ("🥐", "Irony", "#/examples/irony-generator"),
                                                                         ("🌍", "Screen1", "#/screen1"), ("🕶️", "Screen2", "#/screen2"))]
        path = lambda text: doorlib.emoji_path(text, flutter_pages)
        self.assertEqual(path("🏠 ↔︎ 🗺️"), ["#/", "#/hub", "#/"])                              # go and come back (with a variation selector, ignored)
        self.assertEqual(path("🏠 → 🥐"), ["#/", "#/examples/irony-generator"])
        self.assertEqual(path("🏠 → 🗺️ → 🌍 ↔ 🕶️"), ["#/", "#/hub", "#/screen1", "#/screen2", "#/screen1"])   # chains expand left to right
        self.assertEqual(path("🗺 → 🏠"), ["#/hub", "#/"])                                      # 🗺 and 🗺️ are the same page
        self.assertEqual(path(" 🏠\u3000→\n🥐 "), ["#/", "#/examples/irony-generator"])
        self.assertEqual(path("🏠"), ["#/"])
        for bad in ("🏠 → 🦄", "", "→", "🏠 →", "→ 🏠", "🏠 → → 🥐", "🏠 ↔ 🥐 🌍", "🏠 - 🥐"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path(bad)                                                                           # an unknown emoji returns nothing at all

    def test_the_seeded_draw(self):
        self.assertEqual(doorlib.door_draw(1, 10, 3), [6, 1, 0])                                     # frozen: the page must give the same
        self.assertEqual(doorlib.door_draw(20261103, 6, 3), [1, 3, 5])
        for seed in (0, 1, 2**32 - 1, 12345):
            for count, k in ((1, 1), (5, 0), (5, 5), (64, 3), (193, 3)):
                draw = doorlib.door_draw(seed, count, k)
                self.assertEqual((len(draw), len(set(draw)), all(0 <= i < count for i in draw)), (k, k, True))
                self.assertEqual(draw, doorlib.door_draw(seed, count, k))
        self.assertEqual(sorted(doorlib.door_draw(7, 9, 9)), list(range(9)))                         # k = count is a shuffle
        for bad in ((1, 3, 4), (1, 3, -1)):
            with self.assertRaises(ValueError):
                doorlib.door_draw(*bad)
        counts = [0] * 12
        for seed in range(3000):
            for i in doorlib.door_draw(seed, 12, 3):
                counts[i] += 1
        self.assertTrue(all(abs(c - 750) < 120 for c in counts), counts)                            # no index is favored (3000 draws x 3 of 12)
        first = [next(g) for g in [doorlib.mulberry32(s) for s in range(1000)]]
        self.assertTrue(all(0 <= x < 1 for x in first) and len(set(first)) == 1000)

    def test_the_pulldown_order_marking_and_markup(self):
        options = doorlib.door_options(DOOR)
        self.assertEqual(options[0]["href"], "../index.html")                                       # Home first
        self.assertEqual([o["drawn"] for o in options[1:4]], [True] * 3)
        self.assertEqual(sum(o["drawn"] for o in options), 3)
        self.assertEqual([o["href"] for o in options[4:]], [p["href"] for p in doorlib.door_validate(DOOR)["pages"] if p["group"] == "stable"][1:])
        self.assertEqual([o["current"] for o in options].count(True), 1)
        self.assertNotEqual([o["href"] for o in doorlib.door_options(DOOR, 1)[1:4]], [o["href"] for o in options[1:4]])
        html = doorlib.door_html({**DOOR, "pages": [{**p, "label": "<b>" + p["label"]} for p in DOOR["pages"]]})
        self.assertNotIn("<b>", html)
        self.assertEqual(html.count("selected disabled"), 1)
        self.assertIn("(current)", html)
        self.assertEqual(componentslib.component_document("door", DOOR).count("<script"), 1)
        self.assertNotIn("<link", componentslib.component_document("door", DOOR))

    def test_the_door_as_a_pages_foot_carries_its_links_and_size(self):
        """🚪 door_html(foot=True): the compact row as the page's foot, its links (another site's opens apart) and 📦 the page's size."""
        x = [{"emoji": "🐦", "label": "X (Twitter) @me", "href": "https://twitter.com/me"}, {"emoji": "📜", "label": "README", "href": "../README.md"}]
        foot = doorlib.door_html(DOOR, foot=True, links=x, size=True)
        self.assertEqual(foot, '<footer class="ui-door-foot">' + doorlib.door_html(DOOR, compact=True) + '<p class="ui-door-extras">'
                         '<a href="https://twitter.com/me" title="X (Twitter) @me" aria-label="X (Twitter) @me" target="_blank" rel="noopener noreferrer">🐦</a>'
                         '<a href="../README.md" title="README" aria-label="README">📜</a>'
                         '<span class="ui-door-size" data-page-size title="HTML" data-t="size">📦</span></p></footer>')
        self.assertEqual(doorlib.door_html(DOOR, foot=True), '<footer class="ui-door-foot">' + doorlib.door_html(DOOR, compact=True) + '</footer>')
        # 🐦 a link may be a card instead: its icon a button that opens a popover with a message (in its languages) and links
        me = {"emoji": "🐦", "label": "About", "text": {"ja": "<こんにちは>", "en": "Hello"}, "links": [{"label": "🐙 GitHub", "href": "https://github.com/me"}]}
        card = doorlib.door_html(None, foot=True, links=[me, x[1]], size=True)
        self.assertEqual(card, '<footer class="ui-door-foot"><p class="ui-door-extras">'
                         '<button type="button" class="ui-door-card-open" popovertarget="ui-door-card-0" title="About" aria-label="About">🐦</button>'
                         '<a href="../README.md" title="README" aria-label="README">📜</a>'
                         '<span class="ui-door-size" data-page-size title="HTML" data-t="size">📦</span></p>'
                         '<div class="ui-door-card" id="ui-door-card-0" popover aria-label="About">'
                         '<p dir="auto" data-texts="{&quot;ja&quot;:&quot;&lt;こんにちは&gt;&quot;,&quot;en&quot;:&quot;Hello&quot;}">&lt;こんにちは&gt;</p>'
                         '<ul><li><a href="https://github.com/me" title="🐙 GitHub" aria-label="🐙 GitHub" target="_blank" rel="noopener noreferrer">🐙 GitHub</a></li></ul></div></footer>')
        self.assertIn('<p dir="auto">plain</p>', doorlib.door_html(None, foot=True, links=[{**me, "text": "plain"}]))
        said = lambda texts, **lang: re.search(r'<p dir="auto"[^>]*>([^<]*)</p>', doorlib.door_html(None, foot=True, links=[{**me, "text": texts}], **lang))[1]
        self.assertEqual(said(me["text"], lang="en"), "Hello")                          # 🌐 first shown in the page's language (#627)
        self.assertEqual(said({"en": "Hello", "ja": "やあ"}), "やあ")                   # no lang: Japanese, as before
        self.assertEqual(said({"ja": "やあ", "en": "Hello"}, lang="fr"), "Hello")       # a language it lacks: English, then Japanese
        self.assertEqual(said({"ja": "やあ"}, lang="fr"), "やあ")
        self.assertEqual(said({"ko": "안녕"}, lang="fr"), "안녕")                       # else its first
        for bad in ({**me, "links": []}, {**me, "links": [{"label": "x", "href": "javascript:alert(1)"}]}, {**me, "text": {}}, {**me, "href": "../"}):
            with self.subTest(card=bad), self.assertRaises(ValueError):
                doorlib.door_html(None, foot=True, links=[bad])
        page = pagelib.render_document(trusted_html="<main></main>" + foot, title="t")
        stamped = doorlib.stamp_page_size(page)
        size = int(re.search(r'data-page-size title="HTML" data-t="size">📦 (\d+) KB</span>', stamped)[1])
        self.assertEqual(size, round(len(page.encode("utf-8")) / 1024))
        self.assertEqual(doorlib.stamp_page_size(stamped).count("📦 "), 1)                                    # rewrites the number
        for bad in ({"links": x}, {"size": True}, {"foot": True, "links": [{"emoji": "x", "label": "x", "href": "javascript:alert(1)"}]},
                    {"foot": True, "links": [{"emoji": "x", "label": "x", "href": "//evil.test/"}]}, {"foot": True, "links": x * 5}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                doorlib.door_html(DOOR, **bad)
        css = sourceslib.css_source("door.css")
        self.assertIn("body:has(>.ui-door-foot){min-height:100dvh}.ui-door-foot{position:sticky;top:calc(100dvh - 56px - 1px);bottom:0;z-index:32;", css)   # a short page too
        self.assertEqual([int(px) % 8 for px in re.findall(r"(\d+)px", css[css.index(".ui-door-foot{"):]) if px != "1"], [0] * 12)
        self.assertNotIn(".ui-door-size{display:none}", css)
        door = sourceslib.js_source("door.js")                           # 📱 and there a heading that leads a name is its emoji; the row it showed stays
        self.assertIn('narrow=matchMedia("(max-width:600px)")', door)
        self.assertIn('box.addEventListener("ui-lang",again);narrow.addEventListener("change",again)', door)

    def test_a_door_names_its_pages_by_the_headings_above_them(self):
        """🚪 page_doors reads a page's one-step links with the headings they stand under (three names at most: path's two and the
        label), and the door groups them: the first heading is the group, the second leads the name. A heading's own link and one
        that only says to go (開く →) are the heading's place; a heading holds for the element it stands in; a #part of the page,
        another scheme and a second link to an address are left out."""
        page = ('<body><h1>Site</h1><a href="https://x.example/me">🐦 X</a><a href="#tools">skip</a><script>var a = "<a href=\'./no\'>";</script>'
                '<h2>🚀 Projects</h2><div id="root"></div><template><article><h3><a href="https://github.com/me/aoi">Aoi</a></h3>'
                '<a href="https://me.example/aoi/">🌐 Pages</a></article></template>'
                '<h2>🧰 Tools</h2><article><h3>🪐 仮想エリア</h3><p>text</p><a href="./tools/#worlds">開く →</a><a href="./tools/#tokyo">🗼 パラレル東京 →</a></article>'
                '<article><h3>🎞 GIF工房</h3><a href="./tools/#gif">開く →</a><a href="./tools/#gif">again</a><a href="mailto:a@b">m</a>'
                '<a href="./plain.html">words only</a></article><ul><li><a href="https://me.example/list/">https://me.example/list/</a></ul></body>')
        doors = doorlib.page_doors(page)
        self.assertEqual(doors, [
            {"emoji": "🐦", "label": "X", "href": "https://x.example/me"},
            {"emoji": "🚀", "label": "Aoi", "href": "https://github.com/me/aoi", "path": ["🚀 Projects"]},          # the heading's own link
            {"emoji": "🌐", "label": "Pages", "href": "https://me.example/aoi/", "path": ["🚀 Projects", "Aoi"]},
            {"emoji": "🪐", "label": "仮想エリア", "href": "./tools/#worlds", "path": ["🧰 Tools"]},                # 開く →: the card itself
            {"emoji": "🗼", "label": "パラレル東京", "href": "./tools/#tokyo", "path": ["🧰 Tools", "🪐 仮想エリア"]},
            {"emoji": "🎞", "label": "GIF工房", "href": "./tools/#gif", "path": ["🧰 Tools"]},
            {"emoji": "🎞", "label": "words only", "href": "./plain.html", "path": ["🧰 Tools", "🎞 GIF工房"]},      # its heading's emoji
            {"emoji": "🧰", "label": "me.example/list", "href": "https://me.example/list/", "path": ["🧰 Tools"]}])  # the card ended: its <h3> no longer holds
        spec = {"schema": doorlib.DOOR_SCHEMA, "k": 0, "pages": [{"emoji": "🏠", "label": "Home", "href": "./"}, *doors]}
        row = doorlib.door_html(spec, compact=True)                   # 🎞 twice: pages under headings may share an emoji
        self.assertIn('<option value="./">🏠 Home</option><option value="https://x.example/me">🐦 X</option><optgroup label="🚀 Projects">'
                      '<option value="https://github.com/me/aoi">🚀 Aoi</option><option value="https://me.example/aoi/">Aoi › 🌐 Pages</option></optgroup>'
                      '<optgroup label="🧰 Tools"><option value="./tools/#worlds">🪐 仮想エリア</option>'
                      '<option value="./tools/#tokyo">🪐 仮想エリア › 🗼 パラレル東京</option>', row)
        self.assertIn('<option value="./plain.html">🎞 GIF工房 › 🎞 words only</option><option value="https://me.example/list/">🧰 me.example/list</option></optgroup></select></div>', row)
        self.assertEqual(doorlib.emoji_path("🏠 → 🎞", doorlib.door_validate(spec)["pages"]), ["./", "./tools/#gif"])   # the first that has it
        for bad in ([{"emoji": "🅰️", "label": "A", "href": "./a"}, {"emoji": "🅰️", "label": "B", "href": "./b"}],              # no path: one emoji each
                    [{"emoji": "🅰️", "label": "A", "href": "./a", "path": ["1", "2", "3"]}], [{"emoji": "🅰️", "label": "A", "href": "./a", "path": [""]}],
                    [{"emoji": "🅰️", "label": "A", "href": "./a", "path": ["H"]}, {"emoji": "🅱️", "label": "B", "href": "./a", "path": ["H"]}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                doorlib.door_validate({"schema": doorlib.DOOR_SCHEMA, "k": 0, "pages": [{"emoji": "🏠", "label": "Home", "href": "./"}, *bad]})
        self.assertIn('document.createElement("optgroup")', sourceslib.js_source("door.js"))                 # the page draws the same groups

    def test_the_compact_door_is_the_pulldown_alone(self):
        """🚪 door_html(compact=True): one row for a header or a footer. The same data and options as the panel, none of its words."""
        panel, row = doorlib.door_html(DOOR), doorlib.door_html(DOOR, compact=True)
        self.assertEqual(panel, doorlib.door_html(DOOR, compact=False))
        self.assertTrue(row.startswith('<div class="ui-door ui-door-compact" id="door" data-ui-door data-door-draws="0" data-door="'))
        self.assertTrue(row.endswith("</option></select></div>"))
        data, options = re.compile(r'data-door="([^"]*)"'), re.compile(r'<select class="ui-input" id="door-select" data-door-select>(.*?)</select>')
        self.assertEqual(data.search(row)[1], data.search(panel)[1])
        self.assertEqual(options.search(row)[1], options.search(panel)[1])
        self.assertEqual(row.count("selected disabled"), 1)
        self.assertIn('<label for="door-select" title="Door-to-Door" data-t="door"><span aria-hidden="true">≡</span><span class="ui-visually-hidden">Door-to-Door</span></label>', row)
        for panel_only in ("<h2", "<h3", "<p", "data-door-draw>", "data-door-status", "data-door-notation", "data-door-path", "ui-panel"):
            self.assertIn(panel_only, panel)
            self.assertNotIn(panel_only, row)
        css, js = sourceslib.css_source("door.css"), sourceslib.js_source("door.js")
        self.assertIn(".ui-door-compact{display:flex;align-items:center;gap:8px;box-sizing:border-box;min-height:56px;padding:8px}", css)
        self.assertIn(".ui-visually-hidden{position:absolute;width:1px;height:1px;", sourceslib.css_source("shared.css"))   # read, not drawn
        self.assertEqual(componentslib.COMPONENTS["door"]["css"], ("shared.css", "door.css"))   # 🙈 the shared sheet comes with the door
        self.assertEqual([int(px) % 8 for px in re.findall(r"(\d+)px", css[css.index(".ui-door-compact{"):css.index(".ui-door-foot{")]) if px != "1"], [0, 0, 0, 0, 0])
        self.assertIn('addEventListener("pageshow",fill)', js)                                                   # the way back shows the current page again
        self.assertIn('$("[data-door-draw]")?.addEventListener', js)                                             # the panel's parts are optional


SHOWCASE = sitelib.example_data("showcase")


class ShowcaseTests(unittest.TestCase):
    """The app shell: data in, page out; sections switch with radios, so the rules are CSS the generator writes."""

    def test_example_is_valid_and_validation_is_idempotent(self):
        show = showcaselib.showcase_validate(SHOWCASE)
        self.assertEqual(showcaselib.showcase_validate(show), show)
        self.assertEqual([s["id"] for s in show["sections"]], ["overview", "components", "data", "media"])

    def test_bad_specs_are_refused(self):
        section = SHOWCASE["sections"][0]
        two = SHOWCASE["sections"][:2]
        for bad in ({**SHOWCASE, "schema": "x"}, {**SHOWCASE, "extra": 1}, {**SHOWCASE, "id": "Bad Id"}, {**SHOWCASE, "sections": two[:1]},
                    {**SHOWCASE, "sections": [{**section, "id": f"s{i}"} for i in range(7)]}, {**SHOWCASE, "sections": [section, section]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "icon": "nope"}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "label": ""}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "extra": 1}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "cards": [{"icon": "nope", "title": "t", "body": "b"}]}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "table": {"columns": ["a"], "rows": [["1", "2"]]}}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "table": {"columns": [], "rows": []}}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "tags": ["x"] * 9}]},
                    {**SHOWCASE, "sections": [section, {**section, "id": "b", "controls": "yes"}]},
                    {**SHOWCASE, "favorite": "yes"}, {**SHOWCASE, "themes": 1}, "not a dict", None):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ValueError):
                showcaselib.showcase_validate(bad)

    def test_everything_is_escaped_and_every_icon_and_radio_resolves(self):
        hostile = {**SHOWCASE, "title": "<i>t</i>", "emoji": "<b>", "sections": [
            {"id": "a", "label": "<b>A</b>", "icon": "star", "heading": "<script>1</script>", "lead": "<img src=x>", "tags": ["<u>"],
             "cards": [{"icon": "info", "title": "<s>", "body": "<em>b</em>"}], "table": {"columns": ["<x-col>"], "rows": [["<x-cell>"]]}},
            {"id": "b", "label": "B", "icon": "data", "heading": "H"}]}
        html = showcaselib.showcase_html(hostile)
        for raw in ("<script>", "<i>t</i>", "<b>A</b>", "<img src=x>", "<u>", "<s>", "<em>", "<x-cell>", "<x-col>", "<b>"):
            self.assertNotIn(raw, html)
        for use in re.findall(r'<use href="#([^"]+)"', html):
            self.assertIn(f'<symbol id="{use}"', html)
        for target in re.findall(r'<label class="[^"]+" for="([^"]+)"', html):
            self.assertIn(f'id="{target}"', html)
        self.assertEqual(html.count('type="radio"'), 2)
        self.assertEqual(html.count("checked"), 1)                                             # one section is open to begin with
        self.assertEqual(html.count('class="ui-rail-item"'), html.count('class="ui-bottom-item"'))   # the rail and the bottom bar list the same sections

    def test_rules_name_every_section_and_the_page_is_one_file(self):
        css = showcaselib.showcase_css(SHOWCASE)
        for sec in SHOWCASE["sections"]:
            self.assertIn(f'#showcase:has(#showcase-sec-{sec["id"]}:checked) .ui-shell-section:not([data-section="{sec["id"]}"]){{display:none}}', css)
            self.assertIn(f'label[for="showcase-sec-{sec["id"]}"]', css)
        page = showcaselib.showcase_document(SHOWCASE)
        self.assertEqual(page.count("<script"), 1)                                             # one inline module: ui.js and the two calls
        self.assertIn("bindTheme();bindToggles();", page)
        self.assertNotIn("<link", page)
        for flags, expect in (({"favorite": False, "themes": False}, False), ({}, True)):
            html = showcaselib.showcase_html({**SHOWCASE, **flags})
            self.assertEqual(("data-ui-toggle" in html, "data-ui-theme-switch" in html), (expect, expect))


CURL_CASES = parse_toon((Path(__file__).resolve().parent / "fixtures" / "curl_request_cases.toon").read_text(encoding="utf-8"))["cases"]


def curl_fuzz_inputs(count: int = 1500, seed: int = 20261103) -> list[str]:
    """Seeded curl-ish inputs: real options, quoting, continuations, odd whitespace, full-width forms, bad escapes and shell characters,
    so that Python and the page can be compared on exactly the same text."""
    rng = random.Random(seed)
    words = ["curl", "curl", "CURL", "-X", "POST", "get", "put", "BOGUS", "-H", "--header", "'Content-Type: application/json'", '"X-Api-Key: abc"',
             "'Accept: */*'", "'Bad Header'", '"X-Note: a\\"b"', "-d", "--data-raw", "--data-binary", "--data-urlencode", "'{\"a\":1}'", "'[1,2]'",
             "a=1&b=2", "a=%E3%81%82&b=%2B", "a+b=c+d", "%ZZ", "a=%FF", "a=%C0%80", "@file.json", "name@file", "x=y=z", "&&", "-u", "me:pw",
             "--user=a:b", "--url=http://u.test/", "https://example.com/a?b=c", "http://x", "-G", "--get", "-I", "-L", "-s", "-k", "--insecure",
             "-A", "agent/1", "-e", "https://ref/", "--proxy=x", "-Xpost", "--request=PUT", "-", "--", "\\\n", "|", "$HOME", "`x`", "'unbalanced",
             '"unbalanced', "\uff35\uff32\uff2c", "\u3000", "\u2212X", "\u0085", "\x1f", "\ufeff", "\x0b", "\U0001f600", "\\", "''", '""',
             "'a'\"b\"c", "\\x", "\"\\$\"", "Authorization: Bearer ***", "-H", "'X-Token: ***'", "-H", "'Cookie: s=1'", "-H", "'My-Key: v'"]
    separators = [" ", " ", " ", "\t", "\n", "  ", " \\\n ", " \\\r\n "] * 6 + ["\u00a0", "\u2028"]   # now and then a space the lexer does not split on
    headers = ["'Content-Type: application/json'", "'Content-Type: application/x-www-form-urlencoded'", '"X-Api-Key: abc"', "'Accept: */*'", "'Cookie: s=1'"]
    bodies = ["'{\"a\":1}'", "'[1,2]'", "a=1&b=2", "a=%E3%81%82&b=%2B", "a+b=c+d", "'plain text'", "'x=y=z'"]
    pieces = lambda: rng.choice([["-X", rng.choice(["POST", "put", "DELETE", "bogus"])], ["-H", rng.choice(headers)], ["-d", rng.choice(bodies)],
                                 ["--data-urlencode", rng.choice(["'q=a b'", "n=é", "x"])], ["-u", "me:pw"], ["-A", "agent/1"], ["-s"], ["-L"], ["-G"], ["-I"]])
    out = []
    for _ in range(count):
        if rng.random() < 0.6:                                  # mostly valid commands, some then spoiled by one odd word
            groups = [pieces() for _ in range(rng.randint(0, 4))]
            groups.insert(rng.randint(0, len(groups)), [rng.choice(["https://example.com/a?b=c", "http://x"])])
            if rng.random() < 0.25:
                groups.insert(rng.randint(0, len(groups)), [rng.choice(words)])
            parts = ["curl"] + [word for group in groups for word in group]
        else:
            parts = ["curl"] if rng.random() < 0.8 else []
            parts += [rng.choice(words) for _ in range(rng.randint(0, 11))]
        text = "".join(part + rng.choice(separators) for part in parts)
        if rng.random() < 0.15:
            text = text[: rng.randint(0, len(text))]
        out.append(text if rng.random() < 0.9 else rng.choice([" ", "\t"]) + text)
    return out


class CurlTests(unittest.TestCase):
    """📋 The corpus the page's curl.js is checked on in Chromium; the parser itself is MAKIMONO's (makimono.parse_curl, vendor/makimono_curl.py), tested there on the 47 golden cases."""

    def test_the_fuzz_corpus_is_varied_and_reproducible(self):
        inputs = curl_fuzz_inputs()
        self.assertEqual(inputs, curl_fuzz_inputs())
        results = [makimono_curl.parse_curl(text) for text in inputs]
        self.assertGreater(sum(r["ok"] for r in results), 400)                                   # plenty of successful parses ...
        self.assertGreater(len({e for r in results for e in r["errors"]}), 8)                    # ... and many different failures
        self.assertGreater(len({r["draft"]["bodyMode"] for r in results if r["ok"]}), 3)

    def test_the_golden_file_is_makimonos_and_the_page_names_it(self):
        self.assertEqual(len(CURL_CASES), 47)
        self.assertEqual([makimono_curl.parse_curl(case["input"]) for case in CURL_CASES], [case["expected"] for case in CURL_CASES])
        self.assertFalse(hasattr(pysaiyanweboo, "parse_curl"), "one parser: MAKIMONO's")
        self.assertIn("makimono.parse_curl", partslib.curl_panel_html())


class RepairRegressionTests(unittest.TestCase):
    def test_bundle_asset_base_keeps_scripts_not_styles(self):
        result = pswb_cli('--css-bundle', '--asset-base', '.', '--with-scripts', cwd=ROOT, stdin='', timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('rel="stylesheet"', result.stdout)
        self.assertIn('src="./js/ui.js"', result.stdout)

    def test_theme_wall_zero_does_not_read_stdin(self):
        from unittest.mock import patch
        import io
        with patch('sys.stdin.read', side_effect=AssertionError('unexpected stdin read')), patch('sys.stdout', new=io.StringIO()) as out:
            self.assertEqual(pysaiyanweboo.main(['--theme-wall', '0']), 0)
            self.assertIn('ui-wall', out.getvalue())
        with self.assertRaises(ValueError):
            themelib.theme_wall_document(-1)
        with patch("sys.stdin.read", side_effect=AssertionError("unexpected stdin read")), patch("sys.stderr", new=io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                pysaiyanweboo.main(["--theme-wall", "-1"])
            self.assertEqual(error.exception.code, 2)


class BtkAdapterTests(unittest.TestCase):
    """BrowserTestKit's platform adapters, written from Python: valid by its contract, one per page that has state to observe."""

    def test_adapters_meet_the_contract_and_name_real_pages(self):
        pages = sitelib.example_pages()
        self.assertEqual(sorted(btkadapterlib.BTK_ADAPTERS), ["pswb-coordinates", "pswb-current-item", "pswb-door", "pswb-image-stamp", "pswb-image-studio", "pswb-showcase"])
        for adapter_id in btkadapterlib.BTK_ADAPTERS:
            config = btkadapterlib.btk_adapter(adapter_id)
            with self.subTest(adapter_id):
                self.assertEqual(len(config["elements"]), len(set(config["elements"])))
                self.assertEqual(config["id"], adapter_id)
                self.assertIn("examples/" + btkadapterlib.BTK_ADAPTERS[adapter_id]["page"], pages)
                self.assertEqual(config["url"], btkadapterlib.btk_adapter_url(btkadapterlib.BTK_ADAPTERS[adapter_id]))
                self.assertTrue(config["url"].startswith("http://127.0.0.1:8000/examples/" + btkadapterlib.BTK_ADAPTERS[adapter_id]["page"]))
        self.assertEqual(btkadapterlib.btk_adapter("pswb-door", "http://localhost:9/x.html")["url"], "http://localhost:9/x.html")
        self.assertEqual(btkadapterlib.btk_adapter("pswb-coordinates")["url"], "http://127.0.0.1:8000/examples/coordinates.html")
        self.assertEqual(btkadapterlib.btk_adapter("pswb-door")["url"], "http://127.0.0.1:8000/examples/door.html")
        self.assertIsNot(btkadapterlib.btk_adapter("pswb-door")["elements"], btkadapterlib.BTK_ADAPTERS["pswb-door"]["elements"])      # a copy: callers cannot change the table
        with self.assertRaises(ValueError):
            btkadapterlib.btk_adapter("flutter-home")

    def test_the_command_line_prints_them(self):
        listed = pswb_cli("--btk-adapter", "list", cwd=ROOT, timeout=30)
        self.assertEqual((listed.returncode, listed.stdout.split()), (0, sorted(btkadapterlib.BTK_ADAPTERS)))
        one = pswb_cli("--btk-adapter", "pswb-coordinates", "--url", "http://127.0.0.1:9/p.html", cwd=ROOT, timeout=30)
        self.assertEqual((one.returncode, json.loads(one.stdout)), (0, btkadapterlib.btk_adapter("pswb-coordinates", "http://127.0.0.1:9/p.html")))
        bad = pswb_cli("--btk-adapter", "nope", cwd=ROOT, timeout=30)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("unknown adapter", bad.stderr)


class KeptHelpersTests(unittest.TestCase):
    """Tests for helpers retained for chrome and myon-bioinformatics.github.io/scripts/world.py."""

    def test_the_temporary_clipboard_like_the_dart_tests(self):
        w = sourceslib
        entries, outcome = w.session_clip_save([], "one")
        entries, _ = w.session_clip_save(entries, "two")
        entries, _ = w.session_clip_save(entries, "one")
        self.assertEqual(entries, ["one", "two"])                                          # a repeat moves to the front, not listed twice
        self.assertEqual((w.session_clip_save(entries, "")[1], w.session_clip_save(entries, None)[1]), ("noText", "noText"))
        self.assertEqual(w.session_clip_save(entries, "x" * (w.SESSION_CLIP_MAX_CHARS + 1)), (["one", "two"], "tooLarge"))
        self.assertEqual(w.session_clip_save(entries, "x" * w.SESSION_CLIP_MAX_CHARS)[1], "saved")
        self.assertEqual(w.session_clip_save([], "saved user text"), (["saved user text"], "saved"))
        self.assertEqual((w.utf16_length("x"), w.utf16_length("é"), w.utf16_length("😀"), w.utf16_length("\ud800")), (1, 1, 2, 1))
        self.assertEqual(w.session_clip_save([], "😀" * 50000)[1], "saved")                  # 100,000 code units
        self.assertEqual(w.session_clip_save([], "😀" * 50001)[1], "tooLarge")               # 100,002 units, though only 50,001 characters
        many = []
        for number in range(40):
            many, _ = w.session_clip_save(many, f"entry {number}")
        self.assertEqual((len(many), many[0], many[-1]), (30, "entry 39", "entry 10"))      # the newest 30
        many, _ = w.session_clip_save(many, "entry 15")
        self.assertEqual((len(many), many[0], many[1]), (30, "entry 15", "entry 39"))
        self.assertEqual(many.count("entry 15"), 1)

    def test_the_battle_effect_dart_tests(self):
        self.assertEqual(counterlib.counter_effect(0), {"counter": 0, "amount": 0, "heal": False, "idle": True, "orbs": []})
        damage = counterlib.counter_effect(3)
        self.assertEqual((damage["heal"], damage["amount"], damage["orbs"]), (False, 3, ["🔥", "💧", "🌳"]))
        heal = counterlib.counter_effect(-2)
        self.assertEqual((heal["heal"], heal["amount"], heal["orbs"]), (True, 2, ["❤️", "💚"]))
        big = counterlib.counter_effect(20)
        self.assertEqual((big["amount"], len(big["orbs"])), (20, counterlib.COUNTER_MAX_ORBS))
        self.assertEqual(counterlib.counter_effect(7)["orbs"], ["🔥", "💧", "🌳", "💡", "🔮", "🔥"])
        self.assertEqual(counterlib.counter_effect(-7)["orbs"], ["❤️", "💚", "✨", "❤️", "💚", "✨"])
        self.assertEqual([counterlib.counter_label(n) for n in (1, -1, 0, 20, -100)], ["💥 Damage 1", "💚 Heal 1", "Orbs ready…", "💥 Damage 20", "💚 Heal 100"])


def typed(value):
    """JSON text that keeps 1, 1.0 and true apart (== does not) and ignores object key order."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


class PixelGridAndStudioTests(unittest.TestCase):
    @staticmethod
    def _pixel_grids(seed: int = 20261127, count: int = 40, side: int = 12) -> list[dict]:
        rng = random.Random(seed)
        grids = []
        for _ in range(count):
            width, height, colors = rng.randint(1, side), rng.randint(1, side), rng.randint(1, 6)
            grid = {"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": width, "height": height,
                    "colors": ["#%08x" % rng.getrandbits(32) if rng.random() < .8 else "#%06X00" % rng.getrandbits(24) for _ in range(colors)],
                    "pixels": [[rng.randrange(colors) for _ in range(width)] for _ in range(height)]}
            for key, value in (("mask", "cloud"), ("palette", "C01"), ("effect", None), ("resampling", "nearest"), ("note", "free <text>"), ("palette", "bad token!")):
                if rng.random() < .35:
                    grid[key] = value
            grids.append(grid)
        return grids

    def test_pixel_grid_checks_resizes_draws_and_describes(self):
        """🟦 pixel_grid_*: the grid of Ironmate's browser tools; base64_length: the characters a file takes."""
        ui = pysaiyanweboo
        grid = {"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": 2, "height": 2, "colors": ["#00000000", "#ff0000ff", "#00FF0080"], "pixels": [[0, 1], [2, 1]],
                "palette": "C01", "effect": None, "mask": "has space", "note": "free text"}
        checked = pixel_grid.pixel_grid_validate({**grid, "width": 2.0})
        self.assertEqual(checked, grid); self.assertIsNot(checked["pixels"], grid["pixels"]); self.assertIs(type(checked["width"]), int)
        self.assertFalse(hasattr(pixel_grid, "pixel_grid_svg"))   # 🖼️ drawing the grid as SVG is DRAgoWing's (dragolib/static_svg.py pixel_grid_svg); js/pixel-grid.js keeps the page's
        self.assertEqual(pixel_grid.pixel_grid_header(grid), {"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": 2, "height": 2, "colors": grid["colors"], "palette": "C01", "effect": None})
        wide = pixel_grid.pixel_grid_resize(grid, 4, 2)                              # a whole-number enlargement loses nothing
        self.assertEqual((wide["pixels"], wide["resampling"], list(wide)[-1]), ([[0, 0, 1, 1], [2, 2, 1, 1]], "nearest", "resampling"))
        self.assertEqual(pixel_grid.pixel_grid_resize(wide, 2, 2)["pixels"], grid["pixels"])
        self.assertEqual(pixel_grid.pixel_grid_resize(grid, 1, 1)["pixels"], [[1]])   # the old cell under the new cell's centre
        png = pixel_grid.pixel_grid_png(grid, 3)
        self.assertEqual(png, pixel_grid.pixel_grid_png(grid, 3))                     # the same grid and scale: the same bytes
        text = b"ironmate\x00" + json.dumps(pixel_grid.pixel_grid_header(grid), separators=(",", ":")).encode("ascii")
        self.assertEqual(png[33:45 + len(text)], struct.pack(">I", len(text)) + b"tEXt" + text + struct.pack(">I", zlib.crc32(b"tEXt" + text)))
        decoded = studio.studio_png_decode(png)
        self.assertEqual(decoded[:2], (6, 6))
        self.assertEqual(bytes(decoded[2][:12]), bytes(12)); self.assertEqual(bytes(decoded[2][12:16]), b"\xff\x00\x00\xff")
        self.assertEqual(bytes(decoded[2][6 * 4 * 3:6 * 4 * 3 + 4]), b"\x00\xff\x00\x80")
        self.assertEqual([pixel_grid.base64_length(n) for n in (0, 1, 2, 3, 4, 300)], [0, 4, 4, 4, 8, 400])
        self.assertEqual([pixel_grid.base64_length(n) for n in (1, 2, 3, 4, 300)], [len(base64.b64encode(bytes(n))) for n in (1, 2, 3, 4, 300)])
        self.assertEqual(pixel_grid.base64_length(3, True), 4 + len("data:image/png;base64,"))
        for bad, message in (({**grid, "schema": "x"}, "グリッド"), ({**grid, "width": 257}, "グリッド"), ({**grid, "height": 0}, "グリッド"), ({**grid, "width": True}, "グリッド"),
                             (None, "グリッド"), ([grid], "グリッド"), ({**grid, "colors": []}, "色表"), ({**grid, "colors": ["#ff0000"]}, "色表"),
                             ({**grid, "colors": ["#ff0000ff\n"]}, "色表"), ({**grid, "colors": "#ff0000ff"}, "色表"), ({**grid, "pixels": [[0, 1]]}, "色番号"),
                             ({**grid, "pixels": [[0, 1], [2, 3]]}, "色番号"), ({**grid, "pixels": [[0, 1], [2, 1.5]]}, "色番号"), ({**grid, "pixels": [[0, 1], [2]]}, "色番号")):
            with self.subTest(bad=repr(bad)[:70]), self.assertRaisesRegex(studio.StudioError, message):
                pixel_grid.pixel_grid_validate(bad)
        for call, message in ((lambda: pixel_grid.pixel_grid_resize(grid, 0, 2), "幅・高さ"), (lambda: pixel_grid.pixel_grid_resize(grid, 2, 257), "幅・高さ"), (lambda: pixel_grid.pixel_grid_resize(grid, 2.5, 2), "幅・高さ"),
                              (lambda: pixel_grid.pixel_grid_png(grid, 65), "倍率は1〜64"),
                              (lambda: pixel_grid.base64_length(-1), "ファイルサイズ"), (lambda: pixel_grid.base64_length(1.5), "ファイルサイズ"), (lambda: pixel_grid.base64_length(2 ** 53), "ファイルサイズ")):
            with self.assertRaisesRegex(studio.StudioError, message):
                call()
        for g in self._pixel_grids():                                         # every random grid: the header never carries pixels, free text or a bad token
            header = pixel_grid.pixel_grid_header(g)
            self.assertLessEqual(set(header), {"schema", "width", "height", "colors", "mask", "palette", "effect", "resampling"})
            self.assertNotIn("bad token!", header.values())
            self.assertEqual(pixel_grid.pixel_grid_resize(pixel_grid.pixel_grid_resize(g, g["width"] * 3, g["height"] * 2), g["width"], g["height"])["pixels"], g["pixels"])

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_pixel_grid_js_gives_what_python_gives(self):
        """js/pixel-grid.js against pixel_grid_* on 16 random grids: the checked copy, resizes, SVG, the PNG's header chunk; Base64 length; refusals.
        (Small grids: the cases travel to Node as one argument, which the system caps at 128 KiB.)"""
        ui, rng, cases = pysaiyanweboo, random.Random(7), []
        for g in self._pixel_grids(count=16, side=6):
            w, h, scale = rng.randint(1, 9), rng.randint(1, 9), rng.randint(1, 16)
            png = pixel_grid.pixel_grid_png(g, 1)
            end = 41 + struct.unpack(">I", png[33:37])[0] + 4
            cases.append({"grid": g, "valid": pixel_grid.pixel_grid_validate(g), "w": w, "h": h, "resized": pixel_grid.pixel_grid_resize(g, w, h), "scale": scale, "visible": sum(int(g["colors"][i][7:], 16) > 0 for row in g["pixels"] for i in row),
                          "header": pixel_grid.pixel_grid_header(g), "chunk": png[33:end].hex()})
        sizes = [0, 1, 2, 3, 4, 2 ** 31, (2 ** 53 - 1) // 2, *(rng.randrange(10 ** rng.randint(1, 12)) for _ in range(40))]
        lengths = [[n, pixel_grid.base64_length(n), pixel_grid.base64_length(n, True)] for n in sizes]
        bad = [None, [], {"schema": "x"}, {**cases[0]["grid"], "width": 300}, {**cases[0]["grid"], "colors": ["#ff0000"]}, {**cases[0]["grid"], "colors": ["#ff0000ff\n"]},
               {**cases[0]["grid"], "pixels": []}]
        script = """
import assert from "node:assert/strict";
import { PIXEL_GRID_SCHEMA, pixelGridValidate, pixelGridResize, pixelGridSvg, pixelGridHeader, base64Length, crc32, pngChunk } from "./js/pixel-grid.js";
const [cases, lengths, bad, schema] = JSON.parse(process.argv[2]);
assert.equal(PIXEL_GRID_SCHEMA, schema);
const hex = bytes => [...bytes].map(b => b.toString(16).padStart(2, "0")).join("");
for (const c of cases) {
  assert.equal(JSON.stringify(pixelGridValidate(c.grid)), JSON.stringify(c.valid));
  assert.equal(JSON.stringify(pixelGridResize(c.grid, c.w, c.h)), JSON.stringify(c.resized));
  const svg = pixelGridSvg(c.grid, c.scale);   // 🖼️ Python's twin is DRAgoWing's pixel_grid_svg now: here the page's own is checked by what it must hold
  assert.ok(svg.startsWith(`<svg xmlns="http://www.w3.org/2000/svg" width="${c.grid.width * c.scale}" height="${c.grid.height * c.scale}" viewBox="0 0 ${c.grid.width} ${c.grid.height}" shape-rendering="crispEdges">`));
  assert.equal((svg.match(/<rect /g) || []).length, c.visible);
  assert.equal(JSON.stringify(pixelGridHeader(c.grid)), JSON.stringify(c.header));
  assert.equal(hex(pngChunk("tEXt", new TextEncoder().encode("ironmate\\0" + JSON.stringify(pixelGridHeader(c.grid))))), c.chunk);
}
for (const [n, plain, uri] of lengths) { assert.equal(base64Length(n), plain); assert.equal(base64Length(n, true), uri); }
for (const value of bad) assert.throws(() => pixelGridValidate(value), Error);
for (const call of [() => pixelGridResize(cases[0].grid, 0, 1), () => pixelGridResize(cases[0].grid, 1, 2.5), () => pixelGridSvg(cases[0].grid, 17), () => base64Length(-1), () => base64Length(2 ** 53)]) assert.throws(call, Error);
assert.equal(crc32(new TextEncoder().encode("123456789")), 0xcbf43926);
// 🖼️ the same bytes DRAgoWing's pixel_grid_svg writes for this grid (its tests/test_icon_svg.py holds the same text)
assert.equal(pixelGridSvg({schema, width: 2, height: 2, colors: ["#00000000", "#ff0000ff", "#00ff0080"], pixels: [[1, 0], [2, 1]]}, 3),
  '<svg xmlns="http://www.w3.org/2000/svg" width="6" height="6" viewBox="0 0 2 2" shape-rendering="crispEdges">'
  + '<rect x="0" y="0" width="1" height="1" fill="#ff0000" fill-opacity="1"/><rect x="0" y="1" width="1" height="1" fill="#00ff00" fill-opacity="0.5019607843137255"/>'
  + '<rect x="1" y="1" width="1" height="1" fill="#ff0000" fill-opacity="1"/></svg>');
"""
        payload = json.dumps([cases, lengths, bad, pixel_grid.PIXEL_GRID_SCHEMA])
        self.assertLess(len(payload.encode("utf-8")), 96 * 1024)
        node_js(script, payload)

    def test_studio_ingress_validates_images(self):
        """📥 studio_ingress_sniff, studio_ingress_decode (transferred from Ironmate's studio_ingress.py)."""
        ui = pysaiyanweboo
        png = pixel_grid.pixel_grid_png({"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": 1, "height": 1, "colors": ["#ff0000ff"], "pixels": [[0]]}, 1)
        jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 8
        webp = b"RIFF\x10\x00\x00\x00WEBP" + b"\x00" * 8
        self.assertEqual(pixel_grid.studio_ingress_sniff(png), "image/png")
        self.assertEqual(pixel_grid.studio_ingress_sniff(jpg), "image/jpeg")
        self.assertEqual(pixel_grid.studio_ingress_sniff(webp), "image/webp")
        self.assertIsNone(pixel_grid.studio_ingress_sniff(b"GIF89a"))

        png_b64 = base64.b64encode(png).decode("ascii")
        self.assertEqual(pixel_grid.studio_ingress_decode(f"\ufeffdata:image/png;base64,{png_b64}"), ("image/png", png))
        self.assertEqual(pixel_grid.studio_ingress_decode(png_b64), ("image/png", png))
        jpg_b64 = base64.b64encode(jpg).decode("ascii")
        self.assertEqual(pixel_grid.studio_ingress_decode(f"data:image/jpg;base64,{jpg_b64}"), ("image/jpeg", jpg))

        for bad_text in (f"data:image/jpeg;base64,{png_b64}", "data:image/svg+xml;base64,PHN2Zz4=", "data:plain", png_b64.rstrip("=")):
            with self.assertRaises(ValueError):
                pixel_grid.studio_ingress_decode(bad_text)
        with self.assertRaises(ValueError):
            pixel_grid.studio_ingress_decode(png_b64, max_bytes=len(png) - 1)

    def test_procedural_pixel_grid_and_photo_grid(self):
        """🎨 Procedural pixel_grid_* and photo_grid_convert (transferred from Ironmate)."""
        ui = pysaiyanweboo
        for mask in pixel_grid.PIXEL_GRID_MASKS:
            art = pixel_grid.pixel_grid_render(mask=mask, palette="C02", effect="shadow", size=16)
            checked = pixel_grid.pixel_grid_validate(art)
            self.assertEqual(checked["mask"], mask)
            self.assertEqual(pixel_grid.pixel_grid_filename(checked), f"{mask}_C02_shadow_16.png")
            self.assertEqual(len(pixel_grid.pixel_grid_emoji(checked).splitlines()), 16)
        with self.assertRaises(ValueError):
            pixel_grid.pixel_grid_render(mask="cloud", size=8)
        with self.assertRaises(ValueError):
            pixel_grid.pixel_grid_render(mask="unknown", size=16)

        cloud_png = pixel_grid.pixel_grid_png(pixel_grid.pixel_grid_render("cloud", "C01", "outline", 16), 2)
        converted = pixel_grid.photo_grid_convert(cloud_png, size=16, fit="contain", colors=4)
        self.assertEqual(pixel_grid.pixel_grid_validate(converted)["quantize"], "median_cut")
        self.assertLessEqual(len(converted["colors"]), 5)
        b64_uri = "data:image/png;base64," + base64.b64encode(cloud_png).decode("ascii")
        fixed = pixel_grid.photo_grid_convert(b64_uri, size=8, fit="crop", palette="C03")
        self.assertEqual(fixed["quantize"], "fixed")
        self.assertEqual(fixed["palette"], "C03")

        self.assertEqual(pixel_grid.base64_bytes_for_chars(pixel_grid.base64_length(100)), 102)
        self.assertEqual(pixel_grid.base64_bytes_for_chars(135), 99)
        self.assertEqual(pixel_grid.base64_bytes_for_chars(pixel_grid.base64_length(102, True), True), 102)

    def test_pixel_grid_svg_comes_back_as_its_pixels_through_ironmates_raster_profile(self):
        """🖨️ What DRAgoWing's pixel_grid_svg writes (the text below, as its tests hold it) is inside Ironmate's SVG raster profile (svg_dsl.rasterize, the fixed-SHA vendor/ironlib/svg_dsl.py)
        and comes back as the grid's own pixels; the profile's own drawing and refusal tests live in Ironmate's tests/test_svg_dsl.py."""
        import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
        from ironlib.svg_dsl import SvgDslError, rasterize
        ui = pysaiyanweboo
        grid = {"schema": pixel_grid.PIXEL_GRID_SCHEMA, "width": 3, "height": 2, "colors": ["#00000000", "#ff0000ff", "#00ff0080"], "pixels": [[0, 1, 2], [2, 1, 0]]}
        drawn = ('<svg xmlns="http://www.w3.org/2000/svg" width="3" height="2" viewBox="0 0 3 2" shape-rendering="crispEdges">'
                 '<rect x="1" y="0" width="1" height="1" fill="#ff0000" fill-opacity="1"/><rect x="2" y="0" width="1" height="1" fill="#00ff00" fill-opacity="0.5019607843137255"/>'
                 '<rect x="0" y="1" width="1" height="1" fill="#00ff00" fill-opacity="0.5019607843137255"/><rect x="1" y="1" width="1" height="1" fill="#ff0000" fill-opacity="1"/></svg>')
        self.assertEqual(rasterize(drawn), studio.studio_png_decode(pixel_grid.pixel_grid_png(grid)))
        with self.assertRaisesRegex(SvgDslError, "stroke"):
            rasterize('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 2"><rect width="1" height="1" stroke="#000"/></svg>')
        self.assertFalse(hasattr(ui, "svg_rasterize") or hasattr(ui, "SvgError"))   # 🧹 one owner: no PSWB copy or alias

    @staticmethod
    def _slide_shell() -> dict:
        """The least package the slides go into: the parts the writer rewrites, with one slide of its own to be replaced."""
        return {"[Content_Types].xml": '<Types><Override PartName="/ppt/slides/slide1.xml" ContentType="x"/><Override PartName="/ppt/presentation.xml" ContentType="p"/></Types>',
                "ppt/presentation.xml": '<p:presentation><p:sldIdLst><p:sldId id="256" r:id="rId9"/></p:sldIdLst><p:sldSz cx="1" cy="1" type="screen4x3"/></p:presentation>',
                "ppt/_rels/presentation.xml.rels": '<Relationships><Relationship Id="rId9" Type="http://x/slide" Target="slides/slide1.xml"/><Relationship Id="rId1" Type="http://x/slideMaster" Target="m.xml"/></Relationships>',
                "docProps/core.xml": "<cp:coreProperties><dc:title>old</dc:title></cp:coreProperties>", "ppt/slides/slide1.xml": "<old/>"}

    def test_scenes_become_one_deck_with_page_operations_and_an_editable_pptx(self):
        """📽️ slide_deck_validate / _text / _parse / _edit, slide_template, slide_layer_native, zip_stored, slide_deck_pptx (Ironmate's slide studio)."""
        ui = pysaiyanweboo
        page = slidedecklib.slide_template(1280, 720, "Title <>&", "本文\nSecond line")
        self.assertEqual([(l["id"], l["x"], l["y"], l["w"], l["h"], l["fontSize"], l["bold"], l["wrap"]) for l in page["layers"]],
                         [("title", 96, 720 * 0.08, 1088, 720 * 0.16, 1280 * 0.045, True, True), ("body", 96, 216, 1088, 720 * 0.55, 1280 * 0.027, False, True)])   # 7.5 % in, 85 % wide
        deck = {"schema": slidedecklib.SLIDE_DECK_SCHEMA, "slides": [page]}
        checked = slidedecklib.slide_deck_validate(deck)
        self.assertEqual((checked["title"], list(checked)), ("Ironmate", ["schema", "title", "slides"]))   # a deck without a title gets one
        plain = {**page, "layers": [{k: v for k, v in page["layers"][0].items() if k != "wrap"}]}
        self.assertIs(slidedecklib.slide_deck_validate({**deck, "slides": [plain]})["slides"][0]["layers"][0]["wrap"], True)   # a text box wraps unless it says otherwise
        self.assertEqual(slidedecklib.slide_deck_parse(slidedecklib.slide_deck_text(deck)), checked)                           # the saved file opens as the same deck
        two, at = slidedecklib.slide_deck_edit(deck, "add")                                                          # a blank page of the same size after this one
        self.assertEqual((at, [len(scene["layers"]) for scene in two["slides"]], two["slides"][1]["width"], two["slides"][1]["background"]), (1, [2, 0], 1280, "#FFFFFF"))
        three, at = slidedecklib.slide_deck_edit(two, "duplicate", 0)
        self.assertEqual((at, [len(scene["layers"]) for scene in three["slides"]]), (1, [2, 2, 0]))
        self.assertEqual([len(x["layers"]) for x in slidedecklib.slide_deck_edit(three, "down", 1)[0]["slides"]], [2, 0, 2]); self.assertEqual(slidedecklib.slide_deck_edit(three, "down", 1)[1], 2)
        self.assertEqual(slidedecklib.slide_deck_edit(three, "up", 2), ({**three, "slides": [three["slides"][0], three["slides"][2], three["slides"][1]]}, 1))
        self.assertEqual(slidedecklib.slide_deck_edit(three, "up", 0), (three, 0)); self.assertEqual(slidedecklib.slide_deck_edit(three, "down", 2), (three, 2))   # the ends do not wrap
        self.assertEqual(slidedecklib.slide_deck_edit(three, "delete", 2)[1], 1); self.assertEqual(slidedecklib.slide_deck_edit(checked, "delete", 0), (checked, 0))  # the last page stays
        self.assertEqual(len(deck["slides"]), 1)                                                           # the deck handed in is never changed
        shape = lambda kind, **more: {"id": kind, "kind": kind, "x": 128, "y": 64, "w": 256, "h": 128, "rotation": 90, "opacity": 0.5, "fill": "#ff8800", "stroke": "#000000", "strokeWidth": 2, **more}
        picture = studio.studio_image_layer("data:image/png;base64," + base64.b64encode(studio.studio_png_encode(1, 1, bytes(4))).decode(), 1, 1, "pic", name="Photo")
        self.assertEqual([slidedecklib.slide_layer_native(l) for l in (shape("rect"), shape("arrow"), shape("arrow", headStyle="beginner"), page["layers"][0], {**page["layers"][0], "mono": True}, picture)],
                         [True, True, False, True, False, False])
        scene = {**page, "layers": [page["layers"][0], page["layers"][1], shape("rect"), shape("arrow"), picture, {**picture, "id": "pic2"}]}
        png = studio.studio_png_encode(1, 1, bytes(4))
        made = slidedecklib.slide_deck_pptx({"schema": slidedecklib.SLIDE_DECK_SCHEMA, "title": "A$$B $& <1>", "slides": [scene, {**page, "layers": [picture]}]}, self._slide_shell(), lambda layer, scene: png)
        self.assertEqual({k: made[k] for k in ("native", "images", "slides")}, {"native": 5, "images": 3, "slides": 2})   # an arrow is a shaft and a head
        with zipfile.ZipFile(io.BytesIO(made["data"])) as package:
            self.assertIsNone(package.testzip())
            self.assertEqual([i.compress_type for i in package.infolist()], [zipfile.ZIP_STORED] * len(package.namelist()))
            self.assertEqual(package.namelist(), ["[Content_Types].xml", "ppt/presentation.xml", "ppt/_rels/presentation.xml.rels", "docProps/core.xml", "ppt/slides/slide1.xml",
                                                  "ppt/media/image1.png", "ppt/slides/_rels/slide1.xml.rels", "ppt/slides/slide2.xml", "ppt/slides/_rels/slide2.xml.rels", "docProps/app.xml"])
            self.assertEqual(package.read("ppt/media/image1.png"), png)                                    # equal pictures are stored once
            read = lambda name: package.read(name).decode("utf-8")
            slide, second = ET.fromstring(read("ppt/slides/slide1.xml")), read("ppt/slides/slide2.xml")
            self.assertIn('<p:sldIdLst><p:sldId id="256" r:id="rIdBrowserSlide1"/><p:sldId id="257" r:id="rIdBrowserSlide2"/></p:sldIdLst><p:sldSz cx="9144000" cy="5143500"/>', read("ppt/presentation.xml"))
            self.assertEqual(read("ppt/_rels/presentation.xml.rels").count("/slide\""), 2); self.assertIn('Id="rId1"', read("ppt/_rels/presentation.xml.rels"))
            self.assertEqual(read("[Content_Types].xml").count("/ppt/slides/slide"), 2); self.assertIn("<dc:title>A$$B $&amp; &lt;1&gt;</dc:title>", read("docProps/core.xml"))
            self.assertIn("<Slides>2</Slides>", read("docProps/app.xml")); self.assertIn('r:embed="rIdImage3"', second)
            self.assertIn('Id="rIdImage3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.png"', read("ppt/slides/_rels/slide2.xml.rels"))
        ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main", "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}
        self.assertEqual([t.text for t in slide.findall(".//a:t", ns)], ["Title <>&", "本文", "Second line"])   # a typed newline is a paragraph
        self.assertEqual(len(slide.findall(".//p:txBody/a:p", ns)), 3); self.assertEqual(len(slide.findall(".//p:pic", ns)), 2)
        title = slide.find(".//p:sp/p:txBody/a:p/a:r/a:rPr", ns)                                           # 57.6 px of 1280 across 10 inches is 32.4 pt
        self.assertEqual((title.get("sz"), title.get("b"), title.find("a:latin", ns).get("typeface")), ("3240", "1", "Meiryo"))
        self.assertIsNone(title.get("i"))                                                                  # italic is written only when a text box has it
        slanted = slidedecklib.slide_deck_pptx({**deck, "slides": [{**page, "layers": [{**page["layers"][1], "italic": True}]}]}, self._slide_shell())["data"]
        self.assertIn(b'b="0" i="1">', slanted)
        rect = slide.findall("p:cSld/p:spTree/p:sp", ns)[2].find("p:spPr", ns)                             # 1 px is 7143.75 EMU: 128 px is 914400, a tenth of the slide
        self.assertEqual((rect.find("a:xfrm", ns).get("rot"), rect.find("a:xfrm/a:off", ns).attrib, rect.find("a:xfrm/a:ext", ns).attrib),
                         ("5400000", {"x": "914400", "y": "457200"}, {"cx": "1828800", "cy": "914400"}))
        self.assertEqual((rect.find("a:solidFill/a:srgbClr", ns).get("val"), rect.find("a:solidFill/a:srgbClr/a:alpha", ns).get("val"), rect.find("a:ln", ns).get("w")), ("FF8800", "50000", "14288"))
        group = slide.find(".//p:grpSp", ns)
        self.assertEqual(([sp.find("p:nvSpPr/p:cNvPr", ns).get("name") for sp in group.findall("p:sp", ns)], len(group.findall(".//a:custGeom//a:lnTo", ns))), (["Arrow shaft", "Arrow head"], 2))
        self.assertEqual(slidedecklib.slide_deck_pptx(deck, self._slide_shell())["native"], 2)                       # nothing to draw: no picture maker needed
        twenty = {**deck, "slides": [page] * 20}
        for call, message in ((lambda: slidedecklib.slide_deck_validate({**deck, "slides": []}), "1〜20枚"), (lambda: slidedecklib.slide_deck_validate({**deck, "slides": [page] * 21}), "1〜20枚"),
                              (lambda: slidedecklib.slide_deck_validate({**deck, "schema": "x"}), "1〜20枚"), (lambda: slidedecklib.slide_deck_validate(None), "1〜20枚"),
                              (lambda: slidedecklib.slide_deck_validate({**deck, "slides": [page, slidedecklib.slide_template(800, 600)]}), "同じ幅・高さ"),
                              (lambda: slidedecklib.slide_deck_validate({**deck, "title": "x" * 201}), "200文字"), (lambda: slidedecklib.slide_deck_parse(b"{}"), "32MiB"),
                              (lambda: slidedecklib.slide_deck_edit(twenty, "add"), "最大20枚"), (lambda: slidedecklib.slide_deck_edit(twenty, "duplicate"), "最大20枚"),
                              (lambda: slidedecklib.slide_deck_edit(deck, "shuffle"), "操作"), (lambda: slidedecklib.slide_deck_edit(deck, "add", 1), "位置"), (lambda: slidedecklib.slide_deck_edit(deck, "add", True), "位置"),
                              (lambda: slidedecklib.slide_deck_pptx({**deck, "slides": [scene]}, self._slide_shell()), "画像化"),
                              (lambda: slidedecklib.slide_deck_pptx({**deck, "slides": [scene]}, self._slide_shell(), lambda layer, scene: b"GIF89a.."), "PNG"),
                              (lambda: slidedecklib.slide_deck_pptx({**deck, "title": "bad\x01"}, self._slide_shell()), "制御文字"),
                              (lambda: slidedecklib.slide_deck_pptx({**deck, "slides": [{**slidedecklib.slide_template(4096, 64), "layers": [{**page["layers"][0], "fontSize": 4}]}]}, self._slide_shell()), "文字サイズ"),
                              (lambda: slidedecklib.slide_deck_pptx(deck, {}), "空パッケージ"), (lambda: slidedecklib.zip_stored({"a": 1}), "ZIP")):
            with self.assertRaisesRegex(studio.StudioError, message):
                call()

    def test_studio_pages_sheet_waits_for_its_page_and_draws_with_the_theme_only(self):
        """🏭 studio-pages.css (Ironmate's studio pages): every selector waits for a ``data-page`` (nothing happens on another
        page), and every colour is a theme token but the picture's own (transparency checker, the white slide and its shadow)."""
        css = sourceslib.css_source("studio-pages.css")
        self.assertIn(css.strip("\n"), sourceslib.bundled_css())
        flat = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        pages = set()
        for selectors in re.findall(r"([^{}]+)\{[^{}]*\}", re.sub(r"@media[^{]*\{", "", flat)):
            for part in selectors.split(","):
                guard = re.search(r':where\(\[data-page~="([a-z]+)"\]\)', part)
                self.assertTrue(guard, f"waits for its page: {part.strip()}")
                pages.add(guard[1])
        self.assertEqual(pages, {"studio", "slides"})   # 📽️ the one slide editor (phone-first, the same page on a PC); the tools page is retired
        picture = {"#e4e9e2", "#f7f9f4", "#fff", "rgba(0,0,0,.16)"}
        self.assertEqual(set(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", flat)), picture)
        for rule in re.findall(r"[^{}]*\{[^{}]*(?:#[0-9a-fA-F]{3,8}\b|rgba?\()[^{}]*\}", flat):
            self.assertRegex(rule, r"conic-gradient|\.ui-stage", f"only the picture keeps a literal colour: {rule.strip()[:80]}")
        self.assertNotIn("@layer", css)                                   # unlayered, like the page CSS it was


STUDIO_GOLDEN = json.loads((Path(__file__).resolve().parent / "fixtures" / "studio_golden.json").read_text(encoding="utf-8"))


def studio_call(fn, arg):
    """The Python reference for each function recorded from Ironmate's studio/core.js."""
    if fn == "jsnum":
        return studio.js_number(arg)
    if fn == "jsjson":
        return studio.js_json(arg)
    if fn == "heatColor":
        return studio.studio_heat_color(*arg)
    if fn == "matrix":
        return studio.studio_matrix(arg)
    if fn == "validate":
        return studio.studio_validate(arg)
    if fn == "mosaic":
        return list(studio.studio_mosaic_rgba(bytes(arg[0]), *arg[1:]))
    if fn == "arrow":
        return studio.studio_arrow_geometry(*arg)
    if fn == "outputSize":
        return studio.studio_output_size(*arg)
    if fn == "pngPayload":
        return studio.studio_png_payload(bytes(arg))
    if fn == "textLayout":
        return studio.studio_text_layout(arg)
    if fn == "layerSVG":
        return studio.studio_layer_svg(arg)
    if fn == "svg":
        return studio.studio_svg(arg[0], None, arg[1])
    if fn == "words":
        return studio.studio_words(arg)
    if fn == "graphemes":
        return studio.studio_graphemes(arg)
    if fn == "sincos":
        return [studio.studio_sin(arg), studio.studio_cos(arg)]
    if fn in ("demo", "stampDemo"):
        scene = studio.studio_demo_scene() if fn == "demo" else studio.studio_stamp_demo_scene()
        for i, layer in enumerate(scene["layers"]):
            layer["id"] = f"L{i}"
        return scene
    if fn == "history":
        history = None
        states = []
        for op, scene in arg:
            if op == "new":
                history = studio.StudioHistory(scene)
            elif op == "commit":
                history.commit(scene)
            elif op == "undo":
                history.undo()
            else:
                history.redo()
            states.append([history.index, len(history.items)])
        return {"states": states, "items": history.items, "workspace": studio.studio_workspace_text(history)}
    raise AssertionError(fn)


class ImageStudioTests(unittest.TestCase):
    """Recorded Ironmate scene outputs; the fixture source records intentional PSWB font-policy changes."""

    def heatmap(self, source):
        # Exercise the editor's existing placement API, not a second scene importer.
        scene = studio.studio_blank()
        scene["layers"].append(studio.studio_matrix_layer(source, "heatmap"))
        return scene

    def blank(self, **patch):
        return {"schema": studio.STUDIO_SCHEMA, "width": 64, "height": 64, "background": "none", "layers": [], **patch}

    def history(self):
        history = studio.StudioHistory(self.blank())
        following = history.current
        following["background"] = "#123456"
        history.commit(following)
        history.undo()
        return history

    def test_cli_ignores_site_customization_and_parent_working_directory(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            tmp = Path(tmp)
            marker = tmp / "site-loaded"
            (tmp / "sitecustomize.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('loaded')\n",
                encoding="utf-8",
            )
            scene = tmp / "scene.json"
            scene.write_text(studio.js_json(self.blank()), encoding="utf-8")
            relative_scene = os.path.relpath(scene, ROOT)
            with mock.patch.dict(os.environ, {"PYTHONPATH": str(tmp)}):
                # Prove this interpreter would load the hook without -S.
                control = subprocess.run([sys.executable, "-c", "pass"], cwd=ROOT,
                                         capture_output=True, timeout=60)
                self.assertEqual(control.returncode, 0, control.stderr)
                self.assertTrue(marker.exists())
                marker.unlink()
                previous = Path.cwd()
                try:
                    os.chdir(tmp)
                    done = pswb_cli("--studio-render", relative_scene, cwd=ROOT, timeout=60)
                finally:
                    os.chdir(previous)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertEqual(done.stdout, studio.studio_render(self.blank()) + "\n")
                self.assertFalse(marker.exists(), "CLI must skip site customization")

    # --- the originals' own outputs -------------------------------------------------------------------------------------------------------------
    def test_every_recorded_core_js_output_is_reproduced_exactly(self):
        counts = {}
        for case in STUDIO_GOLDEN["cases"]:
            fn, arg = case["fn"], case["arg"]
            counts[fn] = counts.get(fn, 0) + 1
            with self.subTest(fn=fn, n=counts[fn]):
                if "error" in case:
                    with self.assertRaises(studio.StudioError) as caught:
                        studio_call(fn, arg)
                    self.assertEqual(str(caught.exception), case["error"])
                else:
                    got, expect = studio_call(fn, arg), case["ok"]
                    self.assertEqual(got if isinstance(expect, str) else studio_canon(got), expect if isinstance(expect, str) else studio_canon(expect))
        self.assertGreaterEqual(len(counts), 15, "every function core.js has is covered")
        self.assertGreaterEqual(len(STUDIO_GOLDEN["cases"]), 500)

    # --- Ironmate's tests/test_image_studio.py -------------------------------------------------------------------------------------------------
    def test_heatmap_keeps_values_gaps_labels_and_source(self):
        source = {"data": [{"type": "heatmap", "z": [[-2.123456789012345, None, 4], [0, 1, 2]], "x": [2024, 2025, 2026], "y": ["中日", "巨人"], "zmin": -4, "zmax": 8}], "layout": {"title": {"text": "source"}}}
        scene = self.heatmap(source)
        layer = scene["layers"][0]
        self.assertEqual((layer["z"], layer["xlabels"], layer["ylabels"], layer["low"], layer["high"]), ([[-2.123456789012345, None, 4], [0, 1, 2]], [2024, 2025, 2026], ["中日", "巨人"], -4, 8))
        self.assertEqual(layer["source"], source)
        self.assertIsNot(layer["source"], source)
        self.assertIsNone(layer["z"][0][1])
        self.assertEqual(studio.studio_validate(scene), scene, "a scene made from a matrix is already valid")

    def test_optional_heatmap_palette_round_trips_and_renders_through_cli(self):
        old = self.heatmap([[0, 0.5, None, 1]])
        expected = ["#0000FF", "#800080", "none", "#FF0000"]
        # Reversed colors in the order DRAgoWing would put them into the scene.
        scene = copy.deepcopy(old)
        scene["layers"][0]["palette"] = ["#0000ff", "#ff0000"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.json"
            path.write_text(json.dumps(scene), encoding="utf-8")
            result = pswb_cli("--studio-render", path, "--format", "json", cwd=ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), scene)
            result = pswb_cli("--studio-render", path, cwd=ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(re.findall(r'fill="([^"]+)"><title>', result.stdout), expected)
        self.assertNotIn("palette", studio.studio_validate(old)["layers"][0])
        self.assertEqual(re.findall(r'fill="([^"]+)"><title>', studio.studio_svg(old)),
                         ["#440154", "#21918C", "none", "#FDE725"])

    def test_bad_heatmap_palettes_are_rejected(self):
        for palette in (None, "#112233", [], ["#112233"], ["#112233"] * 257,
                        ["#112233", "none"], ["#112233", "#445566\n"], ["#112233", 0]):
            with self.subTest(palette=repr(palette)[:60]):
                scene = self.heatmap([[0]])
                scene["layers"][0]["palette"] = palette
                with self.assertRaisesRegex(studio.StudioError, "配色"):
                    studio.studio_validate(scene)

    def test_heatmap_without_axis_labels_draws_and_its_switches_are_checked(self):
        full = self.heatmap([[0, None], [5, 10]])
        layer = full["layers"][0]
        layer.update(xlabels=["a", "<b>"], ylabels=[None, 7], w=400, h=240)
        titles = lambda scene: re.findall(r"<title>([^<]*)</title>", studio.studio_svg(scene))
        axis = lambda scene: re.findall(r'font-size="12">([^<]*)</text>', studio.studio_svg(scene))[:-1]   # the last line is the range
        self.assertEqual(titles(full), ["null / a: 0", "null / &lt;b&gt;: 欠測", "7 / a: 5", "7 / &lt;b&gt;: 10"])
        self.assertEqual(axis(full), ["null", "7", "a", "&lt;b&gt;"])
        for gone, want_titles, want_axis in ((("xlabels",), ["null: 0", "null: 欠測", "7: 5", "7: 10"], ["null", "7"]),
                                             (("ylabels",), ["a: 0", "&lt;b&gt;: 欠測", "a: 5", "&lt;b&gt;: 10"], ["a", "&lt;b&gt;"]),
                                             (("xlabels", "ylabels"), ["0", "欠測", "5", "10"], [])):
            for absent in (False, True):   # left out, or null
                scene = copy.deepcopy(full)
                for key in gone:
                    if absent:
                        del scene["layers"][0][key]
                    else:
                        scene["layers"][0][key] = None
                with self.subTest(gone=gone, absent=absent):
                    self.assertEqual(studio.studio_validate(scene), scene)
                    self.assertEqual((titles(scene), axis(scene)), (want_titles, want_axis))
                    ET.fromstring(studio.studio_svg(scene))
                    self.assertEqual(studio.studio_svg(scene).count("<rect"), 5, "the background and every cell, where they were")
        for labels, cells in ((True, 3), (False, 0)):
            scene = copy.deepcopy(full)
            scene["layers"][0]["labels"] = labels
            self.assertEqual(studio.studio_svg(scene).count('paint-order="stroke"'), cells)
        del scene["layers"][0]["labels"]
        self.assertEqual(studio.studio_svg(scene).count('paint-order="stroke"'), 0, "no value in the cells unless asked")
        for bad, message in (({"levels": 1}, "色の範囲または段階数が不正です"), ({"levels": 257}, "色の範囲または段階数が不正です"), ({"levels": 2.5}, "色の範囲または段階数が不正です"),
                             ({"levels": None}, "色の範囲または段階数が不正です"), ({"xlabels": ["a"]}, "軸ラベルの数が一致しません"), ({"ylabels": "ab"}, "軸ラベルの数が一致しません")):
            scene = copy.deepcopy(full)
            scene["layers"][0].update(bad)
            with self.subTest(bad=bad), self.assertRaises(studio.StudioError) as caught:
                studio.studio_svg(scene)
            self.assertEqual(str(caught.exception), message)

    def test_text_fonts_and_italic_are_ironmates(self):
        text = studio.studio_text_layer("Hello", "t", 0, 0)
        family = lambda **patch: re.search(r'font-family="([^"]*)"', studio.studio_svg(self.blank(layers=[text | patch])))[1]
        self.assertEqual(list(studio.STUDIO_FONTS), ["sans", "mono", "sans-serif", "serif", "Times New Roman"])
        for font, want in studio.STUDIO_FONTS.items():
            self.assertEqual(family(font=font), want)
            self.assertEqual(studio.studio_measure("ab日", text | {"font": font}), studio.studio_measure("ab日", text))
        self.assertEqual(family(), studio.STUDIO_FONTS["sans"])
        self.assertEqual(family(font="mono", wrap=True), "'MS Gothic', " + studio.STUDIO_FONTS["mono"])
        self.assertEqual(family(font="serif", wrap=True), studio.STUDIO_FONTS["serif"])
        slanted = lambda **patch: ' font-style="italic" ' in studio.studio_svg(self.blank(layers=[text | patch]))
        self.assertEqual((slanted(italic=True), slanted(italic=False), slanted()), (True, False, False))
        for bad, message in [({"font": font}, "フォント設定が不正です") for font in ("Arial", "Serif", "", None, 1, ["serif"], "toString")] + [
                ({"italic": value}, "斜体の指定が不正です") for value in (1, 0, "true", None)]:
            with self.subTest(bad=bad), self.assertRaises(studio.StudioError) as caught:
                studio.studio_validate(self.blank(layers=[text | bad]))
            self.assertEqual(str(caught.exception), message)
        page = studio.imagestudio_html()
        for font in studio.STUDIO_FONTS:
            self.assertIn(f'<option value="{font}">', page)

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_javascript_draws_fonts_italic_and_unlabelled_heatmaps_like_python(self):
        text = studio.studio_text_layer("Plain words wrap here, 123.", "t", 0, 0)
        heat = self.heatmap([[0, None], [5, 10]])["layers"][0] | {"w": 400, "h": 240}
        layers = [text | {"font": font, "italic": italic, "wrap": wrap} for font in studio.STUDIO_FONTS for italic in (True, False) for wrap in (True, False)]
        layers += [{k: v for k, v in (heat | patch).items() if v is not ...} for patch in ({}, {"xlabels": ...}, {"ylabels": ...}, {"xlabels": None, "ylabels": None}, {"xlabels": ..., "ylabels": ..., "labels": False})]
        layers += [text | {"font": "Arial"}, text | {"font": "toString"}, text | {"italic": 1}, heat | {"palette": ["#000000"]}, heat | {"levels": 2.5}, heat | {"levels": 1}]

        def result(layer):
            try:
                return {"ok": studio.studio_svg(self.blank(width=640, height=360, layers=[layer]))}
            except studio.StudioError as error:
                return {"error": str(error)}
        script = """
import assert from "node:assert/strict";
globalThis.document={ querySelector:()=>null };
const { svg, StudioError }=await import("./js/imagestudio.js");
const scenes=JSON.parse(process.argv[2]),expected=JSON.parse(process.argv[3]);
const result=scene=>{try{return{ok:svg(scene)}}catch(error){assert.ok(error instanceof StudioError,error.stack);return{error:error.message}}};
assert.deepEqual(scenes.map(result),expected);
assert.equal(expected.filter(r=>r.error).length,6);
"""
        node_js(script, json.dumps([self.blank(width=640, height=360, layers=[layer]) for layer in layers]), json.dumps([result(layer) for layer in layers]))

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_image_studio_and_standalone_browser_color_match(self):
        scene = self.heatmap([[0, 0.25, 0.5, None, 1]])
        scene["layers"][0].update(palette=["#FFFFFF", "#ab2345", "#000000"], levels=3)
        script = """
import assert from "node:assert/strict";
import { heatmapColor } from "./js/heatmap-color.js";
globalThis.document={ querySelector:()=>null };
const { heatColor, svg, validate, StudioError }=await import("./js/imagestudio.js");
const scene=JSON.parse(process.argv[2]);
const l=scene.layers[0];
const expected=["#FFFFFF","#AB2345","#AB2345","none","#000000"];
const points=l.z[0];
assert.deepEqual(points.map(v=>heatmapColor(v,l.low,l.high,l.levels,l.palette)),expected);
assert.deepEqual(points.map(v=>heatColor(v,l.low,l.high,l.levels,l.palette)),expected);
assert.deepEqual(validate(scene),scene);
assert.equal(svg(scene),JSON.parse(process.argv[3]));
assert.equal(heatmapColor(0.5,0,1),"#21918C");
for(const palette of [null,[],["#112233",null],["#112233","#445566\\n"]]){
  assert.throws(()=>validate({...scene,layers:[{...l,palette}]}),StudioError);
}
"""
        node_js(script, json.dumps(scene), json.dumps(studio.studio_svg(scene)))

    def test_unsafe_or_empty_matrices_are_refused(self):
        for source in ([[True]], [[float("inf")]], [[2 ** 53]], [[1e100]], [[2 ** 1024]], [[1], [1, 2]], [], {"data": []}):
            with self.subTest(source=repr(source)[:30]), self.assertRaises(studio.StudioError):
                self.heatmap(source)

    def test_transparent_rgb_does_not_pollute_a_block_average(self):
        # one opaque red pixel and one fully transparent blue pixel average to half-transparent red, not purple
        got = studio.studio_mosaic_rgba(bytes([255, 0, 0, 255, 0, 0, 255, 0]), 2, 1, 2, 256)
        self.assertEqual(list(got), [255, 0, 0, 128] * 2)

    def test_svg_escapes_text_and_keeps_gaps_visible(self):
        scene = self.heatmap([[1, None, 2]])
        scene["layers"].append({"id": "text", "kind": "text", "name": "custom", "x": 10, "y": 20, "w": 500, "h": 100, "opacity": 0.5, "rotation": 30, "fontSize": 40, "fill": "#112233", "text": "<script>alert(1)</script> & 🌱\n次へ"})
        svg = studio.studio_svg(scene)
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)
        self.assertIn("欠測", svg)
        self.assertIn("🌱", svg)

    def test_history_saves_a_copy_undoes_and_branches(self):
        scene = self.heatmap([[1, None, 2]])
        history = studio.StudioHistory(scene)
        edit = history.current
        edit["layers"][0]["levels"] = 4
        history.commit(edit)
        edit["layers"][0]["z"][0][0] = 999
        self.assertEqual(history.current["layers"][0]["z"][0][0], 1, "an edit after the commit does not reach the history")
        self.assertEqual(history.undo(), scene)
        history.redo()
        history.undo()
        branch = history.current
        branch["layers"].pop()
        history.commit(branch)
        self.assertEqual(len(history.redo()["layers"]), 0, "a new edit after undo drops the redo branch")
        self.assertEqual(len(history.items), 2)
        history.commit(history.current)
        self.assertEqual(len(history.items), 2, "an edit that changes nothing is not recorded")

    def test_forty_states_at_most(self):
        history = studio.StudioHistory(self.blank())
        for i in range(60):
            scene = history.current
            scene["width"] = 64 + i + 1
            history.commit(scene)
        self.assertEqual((len(history.items), history.index, history.items[0]["width"], history.items[-1]["width"]), (40, 39, 64 + 21 + 0, 64 + 60))

    def test_untrusted_scenes_with_outside_images_or_bad_geometry_are_refused(self):
        scene = self.heatmap([[1]])
        nan = studio.studio_clone(scene)
        nan["layers"][0]["rotation"] = float("nan")
        outside = studio.studio_clone(scene)
        outside["layers"][0] = {**outside["layers"][0], "kind": "image", "src": "https://example.com/a.png", "cell": 1, "levels": 256}
        twin = studio.studio_clone(scene)
        twin["layers"].append(studio.studio_clone(twin["layers"][0]))
        for bad in (nan, outside, twin):
            with self.assertRaises(studio.StudioError):
                studio.studio_svg(bad)

    # --- Ironmate's tests/studio_workspace.test.cjs ---------------------------------------------------------------------------------------------
    def test_workspace_restores_index_redo_branch_unicode_and_is_detached(self):
        history = self.history()
        history.items[1]["source"] = {"note": "🌱日本語"}
        text = studio.studio_workspace_text(history)
        restored = studio.studio_workspace_history(text)
        self.assertEqual(restored.index, 0)
        self.assertEqual(restored.current, history.current)
        self.assertEqual(restored.redo(), history.items[1])
        restored.items[1]["source"]["note"] = "changed"
        self.assertEqual(history.items[1]["source"]["note"], "🌱日本語")
        self.assertIn("🌱日本語", text, "Unicode is written as it is")

    def test_workspace_validates_index_schema_count_and_every_scene(self):
        record = json.loads(studio.studio_workspace_text(self.history()))
        for patch in ({"schema": "wrong"}, {"index": -1}, {"index": 2}, {"index": 0.5}, {"items": []}, {"items": [self.blank()] * 41}, {"items": [self.blank(), self.blank(width=-1)]}, {"items": "x"}, {"index": True}):
            with self.subTest(patch=str(patch)[:40]), self.assertRaises(studio.StudioError):
                studio.studio_workspace_history(json.dumps({**record, **patch}))
        history = studio.StudioHistory(self.blank())
        history.index = 1
        with self.assertRaises(studio.StudioError):
            studio.studio_workspace_text(history)
        for bad in (None, 5, b"{}", "", "[]", "{", "null"):
            with self.subTest(bad=repr(bad)), self.assertRaises((studio.StudioError, ValueError)):
                studio.studio_workspace_history(bad)

    def test_workspace_limit_is_32_mib_of_utf8_inclusive(self):
        text = studio.studio_workspace_text(self.history())
        limit = studio.STUDIO_WORKSPACE_MAX_BYTES
        exact = text + " " * (limit - len(text.encode("utf-8")))
        self.assertEqual(len(exact.encode("utf-8")), limit)
        self.assertEqual(studio.studio_workspace_history(exact).current, self.blank())
        with self.assertRaisesRegex(studio.StudioError, "32MiB"):
            studio.studio_workspace_history(exact + " ")
        # below 32M characters yet above 32 MiB as UTF-8
        large = json.loads(text)
        large["items"][0]["source"] = "🌱" * 8_388_608
        multibyte = json.dumps(large, ensure_ascii=False)
        self.assertLess(len(multibyte), limit)
        self.assertGreater(len(multibyte.encode("utf-8")), limit)
        with self.assertRaisesRegex(studio.StudioError, "32MiB"):
            studio.studio_workspace_history(multibyte)

    def test_writer_refuses_repeated_images_over_budget_and_accepts_a_trimmed_history(self):
        scene = self.blank()
        scene["layers"].append({"id": "img", "kind": "image", "x": 0, "y": 0, "w": 64, "h": 64, "rotation": 0, "opacity": 1, "src": "data:image/png;base64," + "A" * 8_000_000, "cell": 1, "levels": 256})
        history = studio.StudioHistory(scene)
        history.items = [scene] * 5
        history.index = 2
        with self.assertRaisesRegex(studio.StudioError, "32MiB"):
            studio.studio_workspace_text(history)
        self.assertEqual(len(history.items), 5, "a refused save does not touch the history")
        trimmed = studio.StudioHistory(history.current)
        self.assertEqual(studio.studio_workspace_history(studio.studio_workspace_text(trimmed)).current, history.current)

    # --- the scene and its parts ---------------------------------------------------------------------------------------------------------------
    def test_refusal_messages_are_the_originals_japanese_text(self):
        cases = [(self.blank(schema="x"), "シーンの形式・サイズが不正です（最大100レイヤー、4MP）"), (self.blank(width=0), "シーンの形式・サイズが不正です（最大100レイヤー、4MP）")]
        for scene, message in cases:
            with self.assertRaises(studio.StudioError) as caught:
                studio.studio_validate(scene)
            self.assertEqual(str(caught.exception), message)
        with self.assertRaises(studio.StudioError):
            studio.studio_validate(self.blank(layers=[studio.studio_base_layer("rect", "a")] * 101))
        with self.assertRaises(studio.StudioError):
            studio.studio_validate(self.blank(width=4096, height=4096))
        self.assertEqual(studio.studio_validate(self.blank(width=2048, height=2048))["width"], 2048)

    def test_a_click_places_every_tool_where_it_was_pressed(self):
        for tool in ("rect", "ellipse", "triangle", "text", "stamp", "arrow", "clock"):
            layer = studio.studio_place(tool, "a", 123.5, 45, text="x")
            self.assertEqual((layer["x"], layer["y"]), (123.5, 45), tool)
        with self.assertRaises(studio.StudioError):
            studio.studio_place("star", "a", 0, 0)

    def test_the_two_demo_scenes_are_valid_and_drawn(self):
        for scene in (studio.studio_demo_scene(), studio.studio_stamp_demo_scene(), studio.studio_blank()):
            self.assertEqual(studio.studio_validate(scene), scene)
            svg = studio.studio_svg(scene)
            self.assertTrue(svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))
            ET.fromstring(svg)
        kinds = {layer["kind"] for layer in studio.studio_demo_scene()["layers"]} | {layer["kind"] for layer in studio.studio_stamp_demo_scene()["layers"]}
        self.assertGreaterEqual(len(kinds), 4)

    def test_every_layer_kind_is_drawn_as_well_formed_svg(self):
        scene = self.blank(width=400, height=300, background="#FFFFFF")
        scene["layers"] = [studio.studio_place(tool, tool, 40 + 8 * i, 40 + 8 * i) for i, tool in enumerate(("rect", "ellipse", "triangle", "arrow", "clock"))]
        scene["layers"].append(studio.studio_text_layer("Hello, 世界 🌱", "t", 20, 200))
        scene["layers"].append(studio.studio_matrix_layer([[1, 2], [3, None]], "h", 400, 300))
        document = ET.fromstring(studio.studio_svg(scene))
        self.assertEqual(document.get("width"), "400")
        ids = [g.get("data-layer") for g in document.iter("{http://www.w3.org/2000/svg}g") if g.get("data-layer")]
        self.assertEqual(ids, ["rect", "ellipse", "triangle", "arrow", "clock", "t", "h"])

    def test_scale_and_output_size(self):
        self.assertEqual(studio.studio_output_size(self.blank(width=333, height=720), 2), {"width": 666, "height": 1440})
        for scale in (0.2, 9, "x", 0):
            with self.assertRaises(studio.StudioError):
                studio.studio_output_size(self.blank(), scale)
        with self.assertRaises(studio.StudioError):
            studio.studio_output_size(self.blank(width=4096, height=4096), 8)
        svg = studio.studio_svg(self.blank(width=100, height=64), None, 4)
        self.assertIn('width="400" height="256" viewBox="0 0 100 64"', svg)

    def test_text_wraps_by_words_and_by_characters_for_long_words(self):
        layer = {**studio.studio_text_layer("a very long line of ordinary words that should wrap into several lines", "t", 0, 0, wrap=True), "w": 120, "fontSize": 16}
        paragraphs = studio.studio_text_layout(layer)
        self.assertEqual(len(paragraphs), 1)
        lines = paragraphs[0]
        self.assertGreater(len(lines), 2)
        self.assertEqual("".join(lines).replace(" ", ""), layer["text"].replace(" ", ""))
        self.assertTrue(all(studio.studio_measure(line, layer) <= layer["w"] for line in lines))
        glued = studio.studio_text_layout({**layer, "text": "x" * 40, "w": 100})[0]
        self.assertTrue(all(studio.studio_measure(line, layer) <= 100 for line in glued) and "".join(glued) == "x" * 40)
        self.assertEqual(studio.studio_words("Hello, world! can't stop 3.14"), ["Hello", ",", " ", "world", "!", " ", "can't", " ", "stop", " ", "3.14"])
        self.assertEqual(studio.studio_graphemes("é🇯🇵👨‍👩‍👧x"), ["é", "🇯🇵", "👨‍👩‍👧", "x"])

    def test_a_line_may_be_exactly_as_wide_as_the_box(self):
        measure = lambda text: len(text) * 10
        layer = {**studio.studio_text_layer("abcd efgh ij", "t", 0, 0, wrap=True), "fontSize": 10}
        for width, want in ((40, ["abcd", "efgh", "ij"]), (39, ["abc", "d", "efg", "h", "ij"]), (50, ["abcd", "efgh", "ij"]), (90, ["abcd efgh", "ij"]), (89, ["abcd", "efgh ij"]), (110, ["abcd efgh", "ij"]),
                           (120, ["abcd efgh ij"]), (119, ["abcd efgh", "ij"])):
            self.assertEqual(studio.studio_text_layout({**layer, "w": width}, measure), [want], width)
        # a word longer than the box is cut between characters, and a character exactly filling the box stays
        self.assertEqual(studio.studio_text_layout({**layer, "text": "abcdefghij", "w": 30}, measure), [["abc", "def", "ghi", "j"]])
        self.assertEqual(studio.studio_text_layout({**layer, "text": "abcdefghij", "w": 25}, measure), [["ab", "cd", "ef", "gh", "ij"]])
        self.assertEqual(studio.studio_text_layout({**layer, "text": "ab", "w": 5}, measure), [["a", "b"]], "a glyph wider than the box is never squeezed")

    def test_the_workspace_writer_stops_at_exactly_32_mib(self):
        limit = studio.STUDIO_WORKSPACE_MAX_BYTES
        scene = self.blank(source="")
        empty = len(studio.studio_workspace_text(studio.StudioHistory(scene)).encode("utf-8"))
        fits = studio.StudioHistory(self.blank(source="x" * (limit - empty)))
        self.assertEqual(len(studio.studio_workspace_text(fits).encode("utf-8")), limit)
        over = studio.StudioHistory(self.blank(source="x" * (limit - empty + 1)))
        with self.assertRaisesRegex(studio.StudioError, "32MiB"):
            studio.studio_workspace_text(over)

    def test_clock_hands_use_the_fdlibm_sin_and_cos_of_node(self):
        # Node 22's Math.sin and Math.cos; glibc gives -0.5984721441039565 for sin(-2.5), one bit away, and other engines and versions differ in the last bit too
        for x, sin, cos in ((0.5, 0.479425538604203, 0.8775825618903728), (1, 0.8414709848078965, 0.5403023058681398), (-2.5, -0.5984721441039564, -0.8011436155469337),
                            (7.9, 0.998941341839772, -0.04600212563953695), (0.5235987755982988, 0.49999999999999994, 0.8660254037844387),
                            (1.0471975511965976, 0.8660254037844386, 0.5000000000000001), (5.497787143782139, -0.707106781186547, 0.707106781186548),
                            (0.1, 0.09983341664682815, 0.9950041652780257), (2.356194490192345, 0.7071067811865476, -0.7071067811865475)):
            self.assertEqual((studio.studio_sin(x), studio.studio_cos(x)), (sin, cos), x)
        for x in (0, math.pi / 2, math.pi, -math.pi, 2 * math.pi, 6.9):
            self.assertAlmostEqual(studio.studio_sin(x), math.sin(x), places=12)
            self.assertAlmostEqual(studio.studio_cos(x), math.cos(x), places=12)
        with self.assertRaises(studio.StudioError):
            studio.studio_sin(12345.6789)

    def test_studio_json_is_read_the_way_json_parse_reads_it(self):
        self.assertEqual(studio.studio_parse("[9007199254740993, 9007199254740995, 1e2, -0, 1.5]"), [9007199254740992, 9007199254740996.0, 100.0, 0, 1.5])
        self.assertEqual(studio.js_number(studio.studio_parse("9007199254740995")), "9007199254740996")
        for text in ("1" + "0" * 400, "1e999", "NaN", "Infinity", "-Infinity", "[" * 100000):
            with self.subTest(text=text[:12]), self.assertRaises(ValueError):
                studio.studio_parse(text)
        with self.assertRaises(studio.StudioError):
            self.heatmap([[2 ** 1024]])
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.json"
            big.write_text('[[1' + '0' * 400 + ']]', encoding="utf-8")
            self.assertEqual(pswb_cli("--studio-render", big, cwd=ROOT, timeout=60).returncode, 2)

    def test_javascript_number_and_json_text(self):
        self.assertEqual([studio.js_number(x) for x in (1.0, 0.1 + 0.2, 1e21, 1e-7, 123456789.123456789, -0.0, 100, 2 ** 53)], ["1", "0.30000000000000004", "1e+21", "1e-7", "123456789.12345679", "0", "100", "9007199254740992"])
        self.assertEqual(studio.js_json({"b": 1, "2": 2, "1": 3, "a": [1.0, None, True, "é\n\""]}), '{"1":3,"2":2,"b":1,"a":[1,null,true,"é\\n\\""]}')
        self.assertEqual(studio.js_json({"a": [1, {"b": 2}], "c": []}, 2), '{\n  "a": [\n    1,\n    {\n      "b": 2\n    }\n  ],\n  "c": []\n}')

    # --- images --------------------------------------------------------------------------------------------------------------------------------
    def test_png_codec_round_trips_and_refuses_what_it_cannot_read(self):
        rng = random.Random(7)
        rgba = bytes(rng.randrange(256) for _ in range(5 * 3 * 4))
        data = studio.studio_png_encode(5, 3, rgba)
        self.assertEqual(studio.studio_png_decode(data), (5, 3, rgba))
        self.assertEqual(studio.studio_png_payload(data)["mimeType"], "image/png")
        broken = bytearray(data)
        broken[-20] ^= 1
        for bad in (b"GIF89a", bytes(broken), data[:30], b"\x89PNG\r\n\x1a\n"):
            with self.subTest(bad=bad[:12]), self.assertRaises(studio.StudioError):
                studio.studio_png_decode(bad)
        with self.assertRaises(studio.StudioError):
            studio.studio_png_encode(2, 2, b"\0" * 5)

    def test_png_filters_and_colour_types_that_browsers_write_are_read(self):
        def png(width, height, color, rows, palette=b"", trns=b""):
            chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
            out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0))
            out += (chunk(b"PLTE", palette) if palette else b"") + (chunk(b"tRNS", trns) if trns else b"")
            return out + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")
        # RGB, grey, grey+alpha and palette, each with the filter a browser might choose
        self.assertEqual(studio.studio_png_decode(png(2, 1, 2, [b"\x00" + bytes([1, 2, 3, 4, 5, 6])]))[2], bytes([1, 2, 3, 255, 4, 5, 6, 255]))
        self.assertEqual(studio.studio_png_decode(png(2, 1, 0, [b"\x00" + bytes([9, 200])]))[2], bytes([9, 9, 9, 255, 200, 200, 200, 255]))
        self.assertEqual(studio.studio_png_decode(png(1, 1, 4, [b"\x00" + bytes([7, 128])]))[2], bytes([7, 7, 7, 128]))
        self.assertEqual(studio.studio_png_decode(png(2, 1, 3, [b"\x00" + bytes([1, 0])], palette=bytes([10, 20, 30, 40, 50, 60]), trns=bytes([255, 100])))[2], bytes([40, 50, 60, 100, 10, 20, 30, 255]))
        sub = studio.studio_png_decode(png(3, 1, 0, [b"\x01" + bytes([10, 5, 5])]))[2]
        self.assertEqual(sub, bytes([10, 10, 10, 255, 15, 15, 15, 255, 20, 20, 20, 255]))
        up = studio.studio_png_decode(png(2, 2, 0, [b"\x00" + bytes([10, 20]), b"\x02" + bytes([1, 2])]))[2]
        self.assertEqual(up[8:], bytes([11, 11, 11, 255, 22, 22, 22, 255]))
        average = studio.studio_png_decode(png(2, 2, 0, [b"\x00" + bytes([10, 20]), b"\x03" + bytes([4, 4])]))[2]
        self.assertEqual(average[8:], bytes([9, 9, 9, 255, 18, 18, 18, 255]))
        paeth = studio.studio_png_decode(png(2, 2, 0, [b"\x00" + bytes([10, 20]), b"\x04" + bytes([1, 1])]))[2]
        self.assertEqual(paeth[8:], bytes([11, 11, 11, 255, 21, 21, 21, 255]))
        with self.assertRaises(studio.StudioError):
            studio.studio_png_decode(png(1, 1, 0, [b"\x09" + bytes([0])]))

    def png_file(self, width, height, color, rows, depth=8, interlace=0, palette=b"", trns=b"", crc_ok=True, iend=True, idat=True):
        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) if crc_ok else 0)
        out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlace))
        out += (chunk(b"PLTE", palette) if palette else b"") + (chunk(b"tRNS", trns) if trns else b"")
        out += chunk(b"IDAT", zlib.compress(b"".join(rows))) if idat else b""
        return out + (chunk(b"IEND", b"") if iend else b"")

    def filtered(self, kind, raw, previous, bpp):
        """One scanline written with PNG filter ``kind`` (the encoder side, written here on its own)."""
        out = bytearray()
        for i, value in enumerate(raw):
            a = raw[i - bpp] if i >= bpp else 0
            b = previous[i]
            c = previous[i - bpp] if i >= bpp else 0
            if kind == 0:
                predictor = 0
            elif kind == 1:
                predictor = a
            elif kind == 2:
                predictor = b
            elif kind == 3:
                predictor = (a + b) // 2
            else:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                predictor = a if pa <= pb and pa <= pc else b if pb <= pc else c
            out.append((value - predictor) & 255)
        return bytes([kind]) + bytes(out)

    def test_every_colour_type_and_filter_is_read_as_an_independent_encoder_and_pillow_read_it(self):
        import io
        from PIL import Image
        rng = random.Random(404)
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
        palette = bytes(rng.randrange(256) for _ in range(3 * 6))
        trns = bytes([255, 0, 128])
        for color, bpp in channels.items():
            for kind in range(5):
                for width, height in ((1, 1), (2, 3), (5, 4), (9, 2), (3, 7)):
                    samples = [bytes(rng.randrange(6) if color == 3 else rng.randrange(256) for _ in range(width * bpp)) for _ in range(height)]
                    rows, previous = [], bytes(width * bpp)
                    for row in samples:
                        rows.append(self.filtered(kind, row, previous, bpp))
                        previous = row
                    data = self.png_file(width, height, color, rows, palette=palette if color == 3 else b"", trns=trns if color == 3 else b"")
                    got_width, got_height, rgba = studio.studio_png_decode(data)
                    self.assertEqual((got_width, got_height), (width, height))
                    with Image.open(io.BytesIO(data)) as image:
                        image.load()
                        self.assertEqual(rgba, image.convert("RGBA").tobytes(), (color, kind, width, height))
        # all five filters on the rows of one image, each row its own
        rows, previous = [], bytes(12)
        for kind in range(5):
            row = bytes(rng.randrange(256) for _ in range(12))
            rows.append(self.filtered(kind, row, previous, 4))
            previous = row
        data = self.png_file(3, 5, 6, rows)
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            self.assertEqual(studio.studio_png_decode(data)[2], image.convert("RGBA").tobytes())

    def test_a_png_the_studio_cannot_use_is_refused_with_its_reason(self):
        zeros = lambda w, h, c=4: [b"\x00" + bytes(w * c)] * h
        ok = self.png_file(2, 2, 6, zeros(2, 2))
        self.assertEqual(studio.studio_png_decode(ok)[:2], (2, 2))
        unsupported = "8ビット・非インターレースの4MP以下のPNGに対応しています"
        broken = "PNGが壊れています"
        cases = [(self.png_file(2, 2, 6, zeros(2, 2), depth=16), unsupported), (self.png_file(2, 2, 6, zeros(2, 2), interlace=1), unsupported), (self.png_file(2, 2, 1, zeros(2, 2)), unsupported),
                 (self.png_file(2, 2, 5, zeros(2, 2)), unsupported), (self.png_file(2048, 2049, 6, zeros(1, 1)), unsupported), (self.png_file(0, 2, 6, []), unsupported),
                 (self.png_file(2, 2, 6, zeros(2, 2), crc_ok=False), broken), (self.png_file(2, 2, 6, zeros(2, 2), idat=False), broken), (self.png_file(2, 2, 6, zeros(2, 3)), broken),
                 (self.png_file(2, 2, 6, zeros(2, 1)), broken), (self.png_file(2, 2, 6, [b"\x09" + bytes(8)] * 2), broken), (ok[:-3], broken), (ok[:20], broken), (b"\x89PNG\r\n\x1a\n", broken),
                 (b"GIF89a" + bytes(40), "PNGではありません")]
        for data, message in cases:
            with self.assertRaises(studio.StudioError) as caught:
                studio.studio_png_decode(data)
            self.assertEqual(str(caught.exception), message)
        self.assertEqual(studio.studio_png_decode(self.png_file(2048, 2048, 0, [b"\x00" + bytes(2048)] * 2048))[:2], (2048, 2048), "4 MP exactly is fine")
        self.assertEqual(studio.studio_png_decode(self.png_file(2, 2, 6, zeros(2, 2), iend=False))[:2], (2, 2), "a file that stops after its image data is still read")
        trailing = ok + b"junk"
        self.assertEqual(studio.studio_png_decode(trailing)[:2], (2, 2))

    def test_every_limit_is_exact(self):
        def refused(call, message=None):
            with self.assertRaises(studio.StudioError) as caught:
                call()
            if message:
                self.assertEqual(str(caught.exception), message)
        # the PNG hand-off: 32 MiB exactly, one byte over, the signature, eight bytes at least
        signature = bytes([137, 80, 78, 71, 13, 10, 26, 10])
        limit = 32 * 1024 * 1024
        self.assertEqual(studio.studio_png_payload(signature + bytes(limit - 8))["bytes"], limit)
        refused(lambda: studio.studio_png_payload(signature + bytes(limit - 7)), "32MiB以下のPNGが必要です")
        self.assertEqual(studio.studio_png_payload(signature)["bytes"], 8)
        refused(lambda: studio.studio_png_payload(signature[:7]))
        refused(lambda: studio.studio_png_payload(b"x" * 20))
        # numbers in a matrix: 2**53 - 1 is the largest safe whole number
        self.assertEqual(studio.studio_matrix([[2 ** 53 - 1, -(2 ** 53 - 1)]])["high"], 2 ** 53 - 1)
        for bad in (2 ** 53, -(2 ** 53), float(2 ** 53), 2.0 ** 60, 2 ** 54):
            refused(lambda: studio.studio_matrix([[bad]]))
        refused(lambda: studio.studio_matrix({"z": [[1]], "zmin": 2 ** 53}), "色の範囲には有限の安全な数値を指定してください")
        self.assertEqual(studio.studio_matrix([[None, None]])["low"], 0)
        self.assertEqual(studio.studio_matrix([[None, None]])["high"], 1)
        # sizes of a scene: 64 to 4096 a side, 4 MP, 100 layers, ids of 100 UTF-16 units
        for width, height, ok in ((64, 64, True), (63, 64, False), (64, 63, False), (4096, 1024, True), (4096, 1025, False), (4097, 64, False), (2048, 2048, True), (2049, 2048, False)):
            scene = self.blank(width=width, height=height)
            if ok:
                self.assertEqual(studio.studio_validate(scene)["width"], width)
            else:
                refused(lambda: studio.studio_validate(scene), "シーンの形式・サイズが不正です（最大100レイヤー、4MP）")
        layer = lambda i: studio.studio_base_layer("rect", f"r{i}") | {"fill": "none", "stroke": "none", "strokeWidth": 0}
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[layer(i) for i in range(100)]))["layers"]), 100)
        refused(lambda: studio.studio_validate(self.blank(layers=[layer(i) for i in range(101)])))
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[layer(0) | {"id": "x" * 100}]))["layers"]), 1)
        refused(lambda: studio.studio_validate(self.blank(layers=[layer(0) | {"id": "x" * 101}])), "レイヤーのIDまたは種類が不正です")
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[layer(0) | {"id": "😀" * 50}]))["layers"]), 1, "100 UTF-16 units")
        refused(lambda: studio.studio_validate(self.blank(layers=[layer(0) | {"id": "😀" * 51}])))
        for field, low, high in (("x", -8192, 8192), ("y", -8192, 8192), ("w", 1, 8192), ("h", 1, 8192), ("rotation", -360, 360), ("opacity", 0, 1), ("strokeWidth", 0, 64)):
            for value, ok in ((low, True), (high, True), (low - 1, False), (high + 1, False)):
                call = lambda: studio.studio_validate(self.blank(layers=[layer(0) | {field: value}]))
                self.assertEqual(call()["layers"][0][field], value) if ok else refused(call)
        # text: 2000 UTF-16 units, 4 to 512 px
        text = studio.studio_text_layer("a", "t", 0, 0)
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[text | {"text": "a" * 2000}]))["layers"]), 1)
        refused(lambda: studio.studio_validate(self.blank(layers=[text | {"text": "a" * 2001}])), "テキストが不正です")
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[text | {"text": "😀" * 1000}]))["layers"]), 1)
        refused(lambda: studio.studio_validate(self.blank(layers=[text | {"text": "😀" * 1001}])))
        for size, ok in ((4, True), (512, True), (3.9, False), (512.1, False)):
            call = lambda: studio.studio_validate(self.blank(layers=[text | {"fontSize": size}]))
            self.assertEqual(call()["layers"][0]["fontSize"], size) if ok else refused(call, "テキストが不正です")
        # images: a PNG data URI of at most 12,000,000 characters, 20,000,000 in all; a mosaic cell 1..512 and 2..256 levels
        image = lambda n, i=0: studio.studio_image_layer("data:image/png;base64," + "A" * (n - 22), 1, 1, f"i{i}") | {"w": 1, "h": 1}
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[image(12000000)]))["layers"]), 1)
        refused(lambda: studio.studio_validate(self.blank(layers=[image(12000001)])), "画像は埋め込みPNGが必要です")
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[image(10000000, 0), image(10000000, 1)]))["layers"]), 2)
        refused(lambda: studio.studio_validate(self.blank(layers=[image(10000000, 0), image(10000001, 1)])), "シーンの画像合計は20MB以下にしてください")
        self.assertEqual(len(studio.studio_validate(self.blank(layers=[image(100, 0), image(100, 1)]))["layers"]), 2, "the total starts from zero")
        for field, low, high in (("cell", 1, 512), ("levels", 2, 256)):
            for value, ok in ((low, True), (high, True), (low - 1, False), (high + 1, False), (low + 0.5, False)):
                call = lambda: studio.studio_validate(self.blank(layers=[image(100) | {field: value}]))
                self.assertEqual(call()["layers"][0][field], value) if ok else refused(call, "モザイク設定が不正です")
        refused(lambda: studio.studio_validate(self.blank(layers=[image(100) | {"cell": 0, "levels": 256}])))
        refused(lambda: studio.studio_validate(self.blank(layers=[image(100) | {"cell": 1, "levels": 1}])))
        # a workspace holds 1 to 40 states
        for count, ok in ((1, True), (40, True), (41, False), (0, False)):
            record = json.dumps({"schema": studio.STUDIO_WORKSPACE_SCHEMA, "items": [self.blank()] * count, "index": 0})
            self.assertEqual(len(studio.studio_workspace_history(record).items), count) if ok else refused(lambda: studio.studio_workspace_history(record), "作業履歴の形式が不正です")
        history = studio.StudioHistory(self.blank())
        history.items = [self.blank()] * 40
        self.assertEqual(len(json.loads(studio.studio_workspace_text(history))["items"]), 40)
        history.items = [self.blank()] * 41
        refused(lambda: studio.studio_workspace_text(history), "作業履歴の形式が不正です")
        # the mosaic's own checks
        for args in ((b"\0" * 4, 1, 1, 0), (b"\0" * 4, 1, 1, 513), (b"\0" * 4, 1, 1, 1, 1), (b"\0" * 4, 1, 1, 1, 257), (b"\0" * 4, 0, 1, 1), (b"\0" * 4, 1, 0, 1), (b"\0" * 3, 1, 1, 1), (b"\0" * 4, 1.5, 1, 1)):
            refused(lambda: studio.studio_mosaic_rgba(*args), "モザイク入力が不正です")
        self.assertEqual(len(studio.studio_mosaic_rgba(b"\0" * 4, 1, 1, 512, 2)), 4)
        self.assertEqual(len(studio.studio_mosaic_rgba(b"\0" * 4 * 4, 2, 2, 1, 256)), 16)

    def test_defaults_text_boxes_and_json_text(self):
        arrow = studio.studio_place("arrow", "a", 1, 2)
        self.assertEqual((arrow["headStyle"], arrow["headPlacement"], arrow["fill"], arrow["stroke"], arrow["headSize"], arrow["strokeWidth"]), ("beginner", "tip", studio.STUDIO_FILL, studio.STUDIO_STROKE, 28, 4))
        clock = studio.studio_place("clock", "c", 1, 2)
        self.assertEqual((clock["hour"], clock["minute"], clock["name"], clock["w"], clock["h"]), (10, 10, "時計 10:10", 160, 160))
        text = studio.studio_place("text", "t", 1, 2)
        self.assertEqual((text["mono"], text["wrap"], text["font"], text["text"]), (True, False, "sans", ""))
        rect = studio.studio_place("rect", "r", 1, 2)
        self.assertEqual((rect["fill"], rect["w"], rect["h"], rect["outline"] if "outline" in rect else None), (studio.STUDIO_FILL, 180, 120, None))
        # a text stamp is as wide as its longest line (48 px a character, 120 to 700) and as high as its lines (62.4 px each, 70 at least)
        for value, w, h in (("", 120, 70), ("ab", 120, 70), ("abc", 144, 70), ("a" * 14, 672, 70), ("a" * 15, 700, 70), ("a\nbcde", 192, 2 * 48 * 1.3), ("ab\nc\nd", 120, 3 * 48 * 1.3), ("😀😀😀", 144, 70)):
            layer = studio.studio_text_layer(value, "t", 0, 0)
            self.assertEqual((layer["w"], layer["h"]), (w, h), value)
        self.assertEqual(studio.studio_text_layer("123456789012345", "t", 0, 0)["name"], "文字 / 123456789012")
        self.assertEqual(studio.studio_text_layer("😀" * 14, "t", 0, 0)["name"], "文字 / " + "😀" * 12, "a name takes twelve characters, not twelve UTF-16 units")
        self.assertEqual(studio.js_json({"é": "日本", "k": "\u2028"}), '{"é":"日本","k":"\u2028"}'.replace("\\u2028", "\u2028"))
        self.assertEqual(studio.js_json({"b": 1, "a": {"2": 1, "1": 2, "x": 3}}), '{"b":1,"a":{"1":2,"2":1,"x":3}}')
        self.assertEqual(studio.js_json([float("nan"), float("inf")]), "[null,null]")

    def test_an_image_layer_is_mosaicked_from_its_embedded_original(self):
        rgba = bytes([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255])
        src = "data:image/png;base64," + base64.b64encode(studio.studio_png_encode(2, 2, rgba)).decode("ascii")
        scene = self.blank(width=64, height=64, layers=[studio.studio_image_layer(src, 2, 2, "img", 64)])
        plain = studio.studio_render(scene)
        self.assertIn(src, plain, "a layer that keeps every pixel passes its image through")
        scene["layers"][0]["cell"] = 2
        mosaic = studio.studio_render(scene)
        self.assertNotIn(src, mosaic)
        one = re.search(r"data:image/png;base64,([A-Za-z0-9+/=]+)", mosaic).group(1)
        width, height, pixels = studio.studio_png_decode(base64.b64decode(one))
        self.assertEqual((width, height), (2, 2))
        self.assertEqual(pixels, bytes(studio.studio_mosaic_rgba(rgba, 2, 2, 2, 256)))
        self.assertEqual(len(set(pixels[i:i + 4] for i in range(0, 16, 4))), 1)

    # --- the command line ----------------------------------------------------------------------------------------------------------------------
    def test_cli_renders_svg_json_and_base64(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            scene = tmp / "scene.json"
            scene.write_text(studio.js_json(studio.studio_demo_scene(), 2), encoding="utf-8")
            done = pswb_cli("--studio-render", scene, cwd=ROOT, timeout=60)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertEqual(done.stdout, studio.studio_render(studio.studio_demo_scene()) + "\n")
            done = pswb_cli("--studio-render", scene, "--scale", "2", cwd=ROOT, timeout=60)
            self.assertIn('width="2560" height="1440"', done.stdout)
            done = pswb_cli("--studio-render", scene, "--format", "json", cwd=ROOT, timeout=60)
            self.assertEqual(json.loads(done.stdout), studio.studio_validate(studio.studio_demo_scene()))
            result = tmp / "scene-out.json"
            done = pswb_cli("--studio-render", scene, "--format", "json", "-o", result, cwd=ROOT, timeout=60)
            self.assertEqual((done.returncode, done.stdout), (0, ""))
            self.assertEqual(json.loads(result.read_text(encoding="utf-8")), studio.studio_validate(studio.studio_demo_scene()))
            old = result.read_bytes()
            done = pswb_cli("--studio-render", scene, "-o", result, cwd=ROOT, timeout=60)
            self.assertEqual(done.returncode, 2)
            self.assertIn("--force", done.stderr)
            self.assertEqual(result.read_bytes(), old, "an existing file is never replaced without --force")
            self.assertEqual(pswb_cli("--studio-render", scene, "-o", result, "--force", cwd=ROOT, timeout=60).returncode, 0)
            self.assertEqual(result.read_text(encoding="utf-8"), studio.studio_render(studio.studio_demo_scene()))
            png = tmp / "a.png"
            png.write_bytes(studio.studio_png_encode(1, 1, bytes([1, 2, 3, 4])))
            done = pswb_cli("--studio-base64", png, cwd=ROOT, timeout=60)
            self.assertEqual(base64.b64decode(done.stdout.strip()), png.read_bytes())
            done = pswb_cli("--studio-base64", png, "--data-uri", cwd=ROOT, timeout=60)
            self.assertTrue(done.stdout.startswith("data:image/png;base64,"))

    def test_retired_heatmap_converter_is_not_exported(self):
        self.assertFalse(hasattr(ui, "studio_heatmap_scene"))
        self.assertNotIn("heatmapScene", sourceslib._JS["imagestudio.js"])
        self.assertNotIn("--studio-heatmap", pswb_cli("--help", cwd=ROOT).stdout)

    def test_cli_bad_input_is_exit_2_with_a_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bad = tmp / "bad.json"
            for text in ("{", "[1]", '{"schema":"ironmate-image-studio/1"}', "﻿", "nan"):
                bad.write_text(text, encoding="utf-8")
                with self.subTest(text=text):
                    done = pswb_cli("--studio-render", bad, cwd=ROOT, timeout=60)
                    self.assertEqual((done.returncode, done.stdout), (2, ""))
                    self.assertTrue(done.stderr.startswith("⛔ invalid studio input: "))
            self.assertEqual(pswb_cli("--studio-render", tmp / "missing.json", cwd=ROOT, timeout=60).returncode, 2)
            text = tmp / "t.png"
            text.write_bytes(b"not a png")
            self.assertEqual(pswb_cli("--studio-base64", text, cwd=ROOT, timeout=60).returncode, 2)
            big = tmp / "big.json"
            big.write_bytes(b" " * 20_000_001)
            self.assertEqual(pswb_cli("--studio-render", big, cwd=ROOT, timeout=60).returncode, 2)

    # --- the page ------------------------------------------------------------------------------------------------------------------------------
    def test_the_page_is_one_self_contained_document_with_every_control_the_script_uses(self):
        page = componentslib.component_document("imagestudio")
        self.assertEqual(page.count('<script type="module">'), 1)
        self.assertEqual(page.count('id="imagestudio"'), 1)
        self.assertNotRegex(page, r"https?://(?!www\.w3\.org/2000/svg)")
        html = studio.imagestudio_html()
        names = re.findall(r'data-is="([a-z0-9]+)"', html)
        self.assertEqual(len(names), len(set(names)), "every control has its own name")
        source = sourceslib._JS["imagestudio.js"]
        used = set(re.findall(r"\bel\.([a-z0-9]+)\b", source)) | set(re.findall(r'"([a-z]+)"', " ".join(re.findall(r"for\((?:const|let) \w+ of ?\[([^\]]*)\]\)el\[", source))))
        self.assertEqual(used - set(names), set(), "the script uses only controls the page has")
        self.assertEqual(set(names) - used, set(), "every control is used by the script")
        self.assertEqual(len(re.findall(r'name="is-tool"', html)), len(studio.STUDIO_TOOLS))
        self.assertEqual(len(re.findall(r"data-stamp=", html)), len(studio.STUDIO_EMOJI) + len(studio.STUDIO_KAOMOJI))
        self.assertIn("globalThis.pswbImageStudio=api", page)
        self.assertIn(".ui-imagestudio", sourceslib.bundled_css())
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", sourceslib._CSS["imagestudio.css"])), "pixel sizes are multiples of 8")
        self.assertIn("examples/image-studio.html", sitelib.example_pages())
        self.assertIn('href="./image-studio.html"', sitelib.example_pages()["examples/index.html"])
        self.assertNotIn("</script", source.lower())
        self.assertNotIn('"""', source)

    def test_the_js_constants_are_the_python_values(self):
        source = sourceslib._JS["imagestudio.js"]
        want = {"SCHEMA": studio.STUDIO_SCHEMA, "WORKSPACE_SCHEMA": studio.STUDIO_WORKSPACE_SCHEMA, "WORKSPACE_MAX_BYTES": studio.STUDIO_WORKSPACE_MAX_BYTES, "PALETTE": list(studio.STUDIO_PALETTE), "FONTS": studio.STUDIO_FONTS,
                "FILL": studio.STUDIO_FILL, "STROKE": studio.STUDIO_STROKE, "BACKGROUND": studio.STUDIO_BACKGROUND, "WSPACE": studio._STU_WSPACE, "MIDLETTER": studio._STU_MIDLETTER,
                "MIDNUM": studio._STU_MIDNUM, "MIDNUMLET": studio._STU_MIDNUMLET, "NEWLINE": studio._STU_NEWLINE, "KATAKANA": [list(r) for r in studio._STU_KATAKANA],
                "HAN_HIRAGANA": [list(r) for r in studio._STU_HAN_HIRAGANA], "PICTOGRAPHIC": [list(r) for r in studio._STU_PICTOGRAPHIC], "WORD_OVERRIDES": [[k, [list(r) for r in rs]] for k, rs in studio._STU_WORD_OVERRIDES],
                "GRAPHEME_OVERRIDES": [[k, [list(r) for r in rs]] for k, rs in studio._STU_GRAPHEME_OVERRIDES]}
        text = studio._studio_js_constants()
        self.assertIn(text, source, "the module starts from these lines")
        found, decoder = {}, json.JSONDecoder()
        for line in text.splitlines():
            position = len(line) - len(line.removeprefix("export ").removeprefix("const "))
            while True:
                name = re.compile(r"([A-Z_]+)=").match(line, position)
                value, position = decoder.raw_decode(line, name.end())
                found[name.group(1)] = value
                if line[position] == ";":
                    break
                position += 1
        self.assertEqual(found, want)

    def test_the_platform_adapters_check_the_page(self):
        for name, fragment in (("pswb-image-studio", None), ("pswb-image-stamp", "is-tools-title")):
            adapter = btkadapterlib.btk_adapter(name)
            self.assertEqual(adapter["url"], "http://127.0.0.1:8000/examples/image-studio.html" + ("" if fragment is None else "#" + fragment))
            self.assertNotEqual(adapter["click"]["before"], adapter["click"]["after"])
            self.assertTrue(all("imagestudio" in selector or selector.startswith("#is-") for selector in adapter["elements"]))
            self.assertFalse(any(selector.startswith("select") or "[data-is=\"scale\"]" in selector for selector in adapter["elements"]), "a select is covered through its label")
        self.assertEqual(len(studio.studio_demo_scene()["layers"]), int(btkadapterlib.BTK_ADAPTERS["pswb-image-studio"]["click"]["before"]))

    def test_random_scenes_survive_validation_and_a_workspace_round_trip(self):
        rng = random.Random(2026)
        kinds = ("rect", "ellipse", "triangle", "arrow", "clock")
        for _ in range(60):
            scene = self.blank(width=rng.randint(64, 900), height=rng.randint(64, 700), background=rng.choice(["none", "#FFFFFF", "#18A7A1"]))
            for i in range(rng.randint(0, 6)):
                scene["layers"].append(studio.studio_place(rng.choice(kinds), f"L{i}", rng.randint(-50, 900), rng.randint(-50, 700), outline=rng.random() < 0.5))
            history = studio.StudioHistory(scene)
            checked = history.current
            edit = studio.studio_clone(checked)
            edit["layers"].append(studio.studio_text_layer(rng.choice(["a", "日本語", "x y z", "🌱"]), "text", rng.randint(0, 100), rng.randint(0, 100)))
            history.commit(edit)
            restored = studio.studio_workspace_history(studio.studio_workspace_text(history))
            self.assertEqual((restored.index, restored.items), (history.index, history.items))
            ET.fromstring(studio.studio_svg(restored.current))


# ═══ 📜 static contract ═══════════════════════════════════════════════════════════════════════════════════

sys.path.insert(0, str(ROOT))
import pysaiyanweboo  # noqa: E402

CONTRACT = ROOT / "contract" / "v1"
PAGES = sitelib.example_pages()  # the example pages are built in memory; there are no examples/*.html files


def _relative_luminance(hex_color):
    channels = [int(hex_color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(foreground, background):
    light, dark = sorted((_relative_luminance(foreground), _relative_luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class StaticContractTest(unittest.TestCase):
    def test_html_contract_v1_manifest_matches_fixture_and_css(self):
        manifest = json.loads((CONTRACT / "contract.json").read_text(encoding="utf-8"))
        fixture = PAGES["contract/v1/example.html"]
        css = sourceslib.bundled_css()
        selectors = set(re.findall(r"\.(ui-[A-Za-z0-9_-]+|stub-[A-Za-z0-9_-]+)", css))

        self.assertEqual(manifest["version"], "1.0.0")
        self.assertEqual(manifest["status"], "stable")
        self.assertIn(
            f'data-ui-theme="{manifest["theme"]["default"]}"',
            fixture,
        )

        stable = (
            manifest["stable_classes"]["shared"]
            + manifest["stable_classes"]["stub"]
        )
        for class_name in stable:
            self.assertIn(class_name, fixture, f"fixture missing {class_name}")
            self.assertIn(class_name, selectors, f"CSS selector missing {class_name}")

    def test_html_contract_v1_declares_compatibility_boundary(self):
        manifest = json.loads((CONTRACT / "contract.json").read_text(encoding="utf-8"))
        self.assertEqual(
            manifest["extensions"]["removal_or_repurpose_requires"],
            "v2",
        )
        self.assertIn("exact colors", manifest["non_contract"])
        self.assertTrue(manifest["extensions"]["consumer_classes"])
        self.assertTrue(manifest["extensions"]["consumer_data_attributes"])
        self.assertEqual(manifest["version_policy"]["breaking_changes"], "require contract/v2")
        self.assertEqual(manifest["validation_scope"]["fixture_role"], "proof-of-presence, not a prescriptive layout template")

    def test_html_contract_v1_declared_themes_exist_and_use_theme_layer(self):
        manifest = json.loads((CONTRACT / "contract.json").read_text(encoding="utf-8"))
        for theme in manifest["theme"]["values"]:
            self.assertIn(f"themes/{theme}.css", sourceslib._CSS, f"missing declared theme: {theme}")
            text = sourceslib.css_source(f"themes/{theme}.css")
            self.assertIn("@layer theme", text, f"{theme} must stay in @layer theme")
            self.assertIn(f'data-ui-theme="{theme}"', text, f"{theme} selector must be scoped by data-ui-theme")

    def test_pages_entrypoints_resolve_the_repository_favicon(self):
        favicon = ROOT / "docs/brand/favicon.png"
        self.assertTrue(favicon.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        for path in [ROOT / "ui.html"]:
            with self.subTest(page=str(path.relative_to(ROOT))):
                links = [node.attributes for node in blueprobe.HtmlTree(path.read_text(encoding="utf-8")).css("link[rel]")
                         if "icon" in (node.attributes["rel"] or "").split()]
                self.assertEqual(len(links), 1)
                self.assertEqual(links[0].get("type"), "image/png")
                href = links[0]["href"]
                self.assertFalse(urlsplit(href).scheme)
                self.assertFalse(href.startswith("/"))
                self.assertEqual((path.parent / href).resolve(), favicon.resolve())

    def test_pages_visible_and_touch_icons_resolve_to_canonical_asset(self):
        icon = ROOT / "docs/brand/icon.png"
        self.assertTrue(icon.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        for path in [ROOT / "ui.html"]:
            text = path.read_text(encoding="utf-8")
            patterns = [r'<link rel="apple-touch-icon" href="([^"]+)">']
            if path == ROOT / "ui.html":
                patterns.append(r'<img[^>]+src="([^"]+)"')
            for pattern in patterns:
                href = re.search(pattern, text).group(1)
                self.assertFalse(urlsplit(href).scheme)
                self.assertEqual((path.parent / href).resolve(), icon.resolve())

    def test_example_pages_are_single_files_carrying_the_whole_bundle(self):
        self.assertEqual(sorted(PAGES), ["contract/v1/example.html", "examples/coordinates.html", "examples/current-item.html", "examples/door.html", "examples/github-like.html",
                                         "examples/image-studio.html", "examples/index.html", "examples/parts.html", "examples/play-studio.html", "examples/showcase.html", "examples/timeline.html", "ui.html"])
        self.assertEqual((ROOT / "ui.html").read_text(encoding="utf-8"), PAGES["ui.html"], "run: python -S pysaiyanweboo.py --site DIR; copy DIR/ui.html")
        for name, text in PAGES.items():
            self.assertNotIn('rel="stylesheet"', text, name)
            self.assertIn(sourceslib.bundled_css(), text, name)
            self.assertNotIn("<script src", text, name)

    def test_theme_examples_keep_semantic_markup(self):
        text = PAGES["examples/github-like.html"]
        self.assertIn('data-ui-theme="github-like"', text)
        # Extend this list when an alternate-theme example intentionally demonstrates
        # additional semantic components; not every future ui-* class is mandatory.
        for class_name in ("ui-page", "ui-panel", "ui-card", "ui-button", "ui-input", "ui-tag", "ui-output"):
            self.assertIn(class_name, text)

    def test_github_like_muted_text_meets_wcag_aa(self):
        # Normal text requires at least 4.5:1 under WCAG AA.
        self.assertGreaterEqual(_contrast_ratio("#59636e", "#ffffff"), 4.5)

    def test_local_links_exist(self):
        for name, text in PAGES.items():
            for node in blueprobe.HtmlTree(text).css("a[href]"):
                href = node.attributes["href"]
                if not href:
                    continue
                parsed = urlsplit(href)
                if parsed.scheme or parsed.netloc or href.startswith("#"):
                    continue
                target = normpath(str(Path(name).parent / parsed.path).replace("\\", "/"))
                if target == ".":                           # 🧩 the usage guide: pages.yml builds it as the Pages' index.html (no guide_dir)
                    self.assertNotIn("guide_dir:", (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8"))
                    continue
                self.assertIn(target, PAGES, f"{name}: broken href {href}")

    def test_ui_classes_follow_namespaces(self):
        for name, text in PAGES.items():
            classes = [cls for node in blueprobe.HtmlTree(text).css("[class]")
                       for cls in (node.attributes["class"] or "").split()]
            for cls in classes:
                self.assertTrue(cls.startswith(("ui-", "stub-")), f"{name}: unnamespaced class {cls}")

    def test_labels_target_existing_controls(self):
        for name in ("examples/coordinates.html", "contract/v1/example.html"):
            tree = blueprobe.HtmlTree(PAGES[name])
            labels = {node.attributes["for"] for node in tree.css("label[for]") if node.attributes["for"]}
            ids = {node.attributes["id"] for node in tree.css("[id]") if node.attributes["id"]}
            self.assertTrue(labels)
            self.assertTrue(labels <= ids)

    def test_the_stub_layout_classes_stay_for_any_tool_workspace(self):
        """🤖🔁 the stubs moved to the portfolio; their layout classes (stub.css) stay here for any tool workspace."""
        css = sourceslib.css_source("stub.css")
        for class_name in ("stub-shell", "stub-header", "stub-toolbar", "stub-workspace", "stub-result", "stub-evidence", "stub-history", "stub-actions"):
            self.assertIn("." + class_name, css)

    def test_domain_protocols_not_in_generic_js(self):
        text = sourceslib.EMBEDDED_UI_JS.lower()
        for term in ("tools/list", "tools/call", "json-rpc", "authorization:"):
            self.assertNotIn(term, text)


def test_pages_root_is_one_self_contained_page_with_the_examples_inside():
    root = (ROOT / "ui.html").read_text(encoding="utf-8")
    assert 'rel="stylesheet"' not in root and "<script src" not in root and 'src="./js/' not in root
    for anchor in ("#parts", "#curl", "#demos"):                                    # the rooms, linked from the 🚪 menu
        assert f'href="{anchor}"' in root and f'id="{anchor[1:]}"' in root, anchor
    for main in ("try", "wall"):                                                     # 🎛️🎲 the main view
        assert f'id="{main}"' in root, main


def test_output_surface_follows_the_theme_with_high_contrast():
    css = sourceslib.css_source("components.css")
    assert ".ui-panel,.ui-card,.ui-output{background:var(--ui-panel);border:1px solid var(--ui-border)}" in css
    assert "color:var(--ui-fg)" in re.search(r"(?:^|\})\.ui-output\{([^}]+)\}", css).group(1)
    assert "pre.ui-output code{background:transparent}" in css
    tokens = sourceslib.css_source("tokens.css")
    for palette in (tokens.split("}", 1)[0], tokens.split("@media(prefers-color-scheme:light)", 1)[1].split("}", 1)[0],
                    sourceslib.css_source("themes/github-like.css")):
        panel = re.search(r"--ui-panel:\s*(#[0-9a-f]{6})", palette).group(1)
        foreground = re.search(r"--ui-fg:\s*(#[0-9a-f]{6})", palette).group(1)
        assert sharedlib.contrast_ratio(foreground, panel) >= 7
    # 🎨 Every other palette too (token-only candidates and auto's two schemes), and a theme file that repaints
    # .ui-output keeps it readable against that theme's own foreground (#605: no light block left on a dark theme).
    auto = themelib.auto_theme_tokens()   # auto is modern's dark palette, or github-like's when the browser prefers light
    palettes = {**themelib.theme_palettes(), "modern": auto["dark"], "github-like": auto["light"]}
    for name, palette in palettes.items():
        assert sharedlib.contrast_ratio(palette["--ui-fg"], palette["--ui-panel"]) >= 7, name
    for source in (name for name in sourceslib._CSS if name.startswith("themes/")):
        theme = source.removeprefix("themes/").removesuffix(".css")
        foreground = palettes[theme]["--ui-fg"]
        for rule in re.findall(r"\.ui-output\{([^}]+)\}", sourceslib.css_source(source)):
            if background := re.search(r"background:(?:light-dark\(var\(--ui-panel\),)?(#[0-9a-f]{6})", rule):
                assert sharedlib.contrast_ratio(foreground, background.group(1)) >= 7, theme
    # 🖥️ terminal's darker box is for a dark page only: on paper (and under a light seeded palette) it is the panel like any other.
    assert ".ui-output:not([data-ui-ground]){background:light-dark(var(--ui-panel),#05080a)}" in sourceslib.css_source("themes/terminal.css")


def test_the_terminal_theme_follows_the_browser_as_auto_does():
    both, tokens = themelib.auto_theme_tokens("terminal"), sourceslib.css_source("tokens.css")
    assert both["dark"] == themelib.theme_palettes()["terminal"] and list(both["light"]) == list(both["dark"])
    for scheme, palette in both.items():
        assert themelib.check_theme(palette) == [], scheme          # AA 4.5:1 for each text token on both grounds
        assert sharedlib.contrast_ratio(palette["--ui-fg"], palette["--ui-panel"]) >= 7, scheme
    light = ";".join(f"{name}:{value}" for name, value in both["light"].items())
    paper = f'@media(prefers-color-scheme:light){{body[data-ui-theme="terminal"]{{{light};color-scheme:light}}}}'
    assert tokens.count(paper) == 1 and tokens.index('body[data-ui-theme="terminal"]{--ui-bg:#0a0e10;') < tokens.index(paper)
    with pytest.raises(ValueError, match="one palette"):
        themelib.auto_theme_tokens("green")


def test_an_output_block_names_its_ground():
    import pswlib.render_market as market
    block, sheet = {"type": "output", "text": "$ ls\n<a>"}, sourceslib.css_source("output.css")
    plain = pagelib.page_fragment([block])
    assert plain == pagelib.page_fragment([{**block, "theme": "auto"}]) and '<pre class="ui-output">$ ls' in plain
    assert "output.css" not in pagelib.page_fragment_css(plain) and sheet not in pagelib.page_fragment_css(plain)
    assert sheet.startswith("@media screen{") and sheet.count("{") == sheet.count("}")   # 🖨️ paper has no dark ground under light text
    palettes = themelib.output_palettes()
    assert list(palettes) == ["dark", "light", "green", "amber", "blue"]
    for name, palette in palettes.items():
        html = pagelib.page_fragment([{**block, "theme": name}])
        assert f'<pre class="ui-output" data-ui-ground="{name}">$ ls\n&lt;a&gt;</pre>' in html
        assert sheet in pagelib.page_fragment_css(html)
        rule = re.search(rf"\.ui-output\[data-ui-ground={name}\]\{{([^}}]+)\}}", sheet).group(1)
        ground, text = (re.search(rf"{token}:(#[0-9a-f]{{6}})", rule).group(1) for token in ("--ui-panel", "--ui-fg"))
        assert (ground, text) == (palette["--ui-panel"], palette["--ui-fg"])
        assert sharedlib.contrast_ratio(text, ground) >= 7, name
        assert f"color-scheme:{'light' if name == 'light' else 'dark'}" in rule
    fence = json.dumps([{**block, "theme": "amber"}])
    assert pagelib.page_fence_text(fence) == pagelib.page_fence_text(json.dumps([block]))   # a terminal has its own ground
    for bad in ("black", "Amber", "", 1, "green blue"):
        with pytest.raises(ValueError):
            pagelib.page_fragment([{**block, "theme": bad}])
    # 🎬 a caption's tones in a real terminal: one fixed shade each, readable on black and on white
    said = market.caption_text({"runs": [{"text": "a", "tone": "yellow"}, {"text": "b", "tone": "blue"}, {"text": "c", "tone": "red"}]})
    assert "\x1b[38;5;130ma\x1b[0m" in said and "\x1b[38;5;63mb\x1b[0m" in said and "\x1b[31mc\x1b[0m" in said
    for shade in ("#af5f00", "#5f5fff"):                                  # 130 and 63 of the fixed 6x6x6 cube
        assert min(sharedlib.contrast_ratio(shade, ground) for ground in ("#000000", "#ffffff")) >= 4.4


# --- Definition audit: CSS classes and custom properties may not pile up unnoticed. ---

def _css_sources():
    return sorted(sourceslib._CSS)


def _css_text(name):
    return re.sub(r"/\*.*?\*/", "", sourceslib.css_source(name), flags=re.S)


def test_every_css_class_is_referenced_by_markup_scripts_or_generators():
    # Declaration blocks are dropped first so values such as 1.5rem are not read as classes.
    defined = set()
    for path in _css_sources():
        defined |= set(re.findall(r"\.([A-Za-z_][A-Za-z0-9_-]*)", re.sub(r"\{[^{}]*\}", "{}", _css_text(path))))
    used_in = [*ROOT.glob("*.html"), ROOT / "pysaiyanweboo.py"]
    corpus = "\n".join(path.read_text(encoding="utf-8") for path in used_in) + "\n".join(PAGES.values()) + "\n".join(sourceslib.js_modules().values())
    unused = sorted(name for name in defined
                    if not re.search(rf"(?<![A-Za-z0-9_-]){re.escape(name)}(?![A-Za-z0-9_-])", corpus))
    assert not unused, f"CSS classes nothing refers to: {unused}"


def test_css_variables_are_defined_or_generated():
    css = {name: _css_text(name) for name in _css_sources()}
    defined = {name for text in css.values() for name in re.findall(r"(--ui-[a-z0-9-]+)\s*:", text)}
    used = {name for text in css.values() for name in re.findall(r"var\((--ui-[a-z0-9-]+)", text)}
    # Layout presets set the matrix ones, dial.js sets the dial angle, gantt_html emits the validated inclusive day count,
    # a .ui-stagger consumer stamps --ui-stagger-i inline (the rule's fallback is 0), and a
    # .ui-clamp consumer stamps --ui-clamp-lines inline (the rule's fallback is 3), and a
    # .ui-ident-name consumer may stamp --ui-ident-name inline (the rule's fallback is none).
    generated = {"--ui-matrix-col", "--ui-matrix-gap", "--ui-matrix-pad", "--ui-dial-angle", "--ui-gantt-days", "--ui-stagger-i", "--ui-clamp-lines", "--ui-ident-name"}
    assert used - defined - generated == set(), sorted(used - defined - generated)   # 🎨 the diagnostics card too (--ui-panel / --ui-fg)
    tokens = set(re.findall(r"(--ui-[a-z0-9-]+)\s*:", css["tokens.css"]))
    assert tokens - used == set(), sorted(tokens - used)


def _theme_blocks():
    """Token values per theme: ``:root`` defaults, then each token-only block in tokens.css and each themes/ file."""
    tokens = _css_text("tokens.css")
    declared = lambda text: dict(re.findall(r"(--ui-[a-z0-9-]+)\s*:\s*([^;}]+)", text))
    root = declared(re.search(r":root\{([^}]*)\}", tokens).group(1))
    blocks = {"modern": {}}
    for theme, body in re.findall(r'body\[data-ui-theme="([a-z-]+)"\]\{([^}]*)\}', tokens):
        blocks[theme] = declared(body)
    for name in _css_sources():
        if name.startswith("themes/"):
            blocks.setdefault(name[len("themes/"):-len(".css")], {}).update(declared(_css_text(name)))
    return root, blocks


def test_themes_override_only_tokens_that_tokens_css_defines():
    # A new semantic token goes into :root with a default, so every theme has it.
    root, blocks = _theme_blocks()
    assert {"modern", "github-like", *themelib.CANDIDATE_THEMES} <= set(blocks)
    for theme, values in blocks.items():
        assert set(values) <= set(root), f"{theme} invents tokens: {sorted(set(values) - set(root))}"


def test_text_tokens_meet_wcag_aa_in_every_theme():
    root, blocks = _theme_blocks()
    for theme, values in blocks.items():
        t = {**root, **values}
        for text, ground in [("fg", "bg"), ("fg", "panel"), ("muted", "bg"), ("muted", "panel"),
                             ("accent", "bg"), ("accent", "panel")]:
            ratio = _contrast_ratio(t[f"--ui-{text}"], t[f"--ui-{ground}"])
            assert ratio >= 4.5, f"{theme}: --ui-{text} on --ui-{ground} is {ratio:.2f}:1"
        # Error text and count badges use --ui-danger as text, so it also needs 4.5:1 on both grounds.
        for ground in ("bg", "panel"):
            ratio = _contrast_ratio(t["--ui-danger"], t[f"--ui-{ground}"])
            assert ratio >= 4.5, f"{theme}: --ui-danger on --ui-{ground} is {ratio}:1"


# ═══ 🔁 generation regressions ════════════════════════════════════════════════════════════════════════════
# Contracts of the Python-only build, without reintroducing source-file twins.

def test_generated_site_local_assets_and_links_exist(tmp_path):
    written = sitelib.write_site(tmp_path)
    assert len(written) == len(set(written))
    for name in written:
        path = tmp_path / name
        assert path.is_file(), name
        if path.suffix != '.html':
            continue
        tree = blueprobe.HtmlTree(path.read_text())
        links = [node.attributes[attr] for attr in ('src', 'href')
                 for node in tree.css(f'[{attr}]') if node.attributes[attr]]
        # The node dictionary keeps the last value; the observer also retains
        # earlier duplicate attributes, which must resolve to real assets too.
        links.extend(value for repeated in tree.duplicate_attributes
                     if repeated['attribute'] in ('src', 'href')
                     for value in repeated['values'][:-1] if value)
        for link in links:
            url = urlsplit(link)
            if url.scheme or url.netloc or not url.path:
                continue
            if name == 'ui.html' and url.path == './':    # 🧩 the usage guide is the Pages' index.html (pages.yml builds it there)
                continue
            assert (path.parent / url.path).is_file(), (name, link)
    for name in ('icon.png', 'favicon.png'):
        assert (tmp_path / 'docs/brand' / name).read_bytes() == (Path(pysaiyanweboo.__file__).parent / 'docs/brand' / name).read_bytes()


@pytest.mark.parametrize('attribute,tag', (('src', 'img'), ('href', 'a')))
@pytest.mark.parametrize('first_exists', (True, False))
def test_generated_site_checks_every_repeated_asset_reference(tmp_path, monkeypatch, attribute, tag, first_exists):
    write_site = sitelib.write_site
    first = 'docs/brand/icon.png' if first_exists else 'missing-local-asset.png'

    def write_with_repeated_reference(target):
        written = write_site(target)
        page = Path(target) / 'ui.html'
        extra = f'<{tag} {attribute}="{first}" {attribute}="docs/brand/favicon.png">'
        if tag == 'a':
            extra += '</a>'
        page.write_text(page.read_text() + extra)
        return written

    monkeypatch.setattr(sitelib, 'write_site', write_with_repeated_reference)
    if first_exists:
        test_generated_site_local_assets_and_links_exist(tmp_path)
    else:
        with pytest.raises(AssertionError, match='missing-local-asset.png'):
            test_generated_site_local_assets_and_links_exist(tmp_path)


@pytest.mark.parametrize('args,stdin', [(['--help'], ''), (['--bogus'], ''), ([], '<b>&安全</b>'),
                                      (['--trusted-html'], '<b>trusted</b>'), (['--css', 'missing-regression.css'], '')])
def test_minimal_node_adapter_preserves_cli_behavior(args, stdin):
    import os, shutil, subprocess, sys
    node = node26() or pytest.skip('Node 26+ required')
    root = Path(pysaiyanweboo.__file__).parent
    env = {**os.environ, 'PYTHON': sys.executable}
    direct = cli_args.run_cli('pysaiyanweboo.py', *args, python_options=('-S',), cwd=root, env=env, stdin=stdin, timeout=30)
    adapter = cli_args.run_node(root / 'vendor/py_launch.cjs', '--', root / 'pysaiyanweboo.py', *args, node=node, env=env, stdin=stdin, timeout=30)
    assert (adapter.returncode, adapter.stdout, adapter.stderr) == (direct.returncode, direct.stdout, direct.stderr)


# ═══ 📦 embedded modules ══════════════════════════════════════════════════════════════════════════════════
# Embedded ES module regression checks (stdlib unittest / pytest compatible).

class EmbeddedModulesTests(unittest.TestCase):
    def test_the_embedded_module_is_the_one_source_of_ui_js(self):
        import pysaiyanweboo
        self.assertEqual(EMBEDDED_UI_JS, sourceslib.js_source("ui.js"))
        self.assertFalse((Path(__file__).resolve().parents[1] / "js").exists(), "browser modules are Python data; --site writes them")

    def test_opt_in_and_one_file(self):
        self.assertNotIn('<script', pagelib.render_document("hello"))
        html = pagelib.render_document("hello", embedded_modules=("ui.js",))
        self.assertIn('<script type="module">', html)
        self.assertIn("export function setText", html)
        self.assertEqual(html.count('<script type="module">'), 1)

    def test_asset_response(self):
        body, mime = module_asset()
        self.assertEqual(body, EMBEDDED_UI_JS.encode("utf-8"))
        self.assertEqual(mime, "text/javascript; charset=utf-8")

    def test_data_mode(self):
        html = pagelib.render_document(embedded_modules=("ui.js",), module_mode="data")
        encoded = re.search(r'data:text/javascript;base64,([^"]+)', html).group(1)
        self.assertEqual(base64.b64decode(encoded).decode(), EMBEDDED_UI_JS)

    def test_reject_end_tag_and_duplicates(self):
        for source in ("</script>", "</ScRiPt >", "</script/"):
            with self.assertRaises(ValueError):
                module_script(source)
        with self.assertRaises(ValueError):
            pagelib.render_document(embedded_modules=("ui.js", "ui.js"))
        with self.assertRaises(ValueError):
            pagelib.render_document(embedded_modules=("unknown",))

    def test_csp(self):
        html = pagelib.render_document(embedded_modules=("ui.js",), module_nonce="abc123")
        self.assertIn('nonce="abc123"', html)
        self.assertEqual(module_csp_hash(EMBEDDED_UI_JS), "'sha256-" + base64.b64encode(hashlib.sha256(EMBEDDED_UI_JS.encode()).digest()).decode() + "'")
        with self.assertRaises(ValueError):
            module_script("ok", nonce='" onclick="bad')
        with self.assertRaises(ValueError):
            pagelib.render_document(embedded_modules=("ui.js",), module_mode="data", module_nonce="abc")


# ═══ 🔤 font ══════════════════════════════════════════════════════════════════════════════════════════════
# Typography is shared: --ui-font (Meiryo first) for text and --ui-font-mono for code.

def read(*parts):
    return sourceslib.css_source("/".join(parts))


def token(name):
    return re.search(rf"--{name}:([^;}}]+)", read("tokens.css")).group(1)


class FontTests(unittest.TestCase):
    def test_token_matches_the_python_constant_and_puts_meiryo_first(self):
        self.assertEqual(token("ui-font").replace(" ", ""), sharedlib.UI_FONT.replace(" ", ""))
        self.assertTrue(sharedlib.UI_FONT.startswith("Meiryo"))
        # 🔤 Browser modules that cannot read the CSS token write the stack out; every copy is UI_FONT itself.
        # (The studio text and heatmap label stacks are pinned by tests/fixtures/studio_golden.json instead.)
        # 📦 #710: the browser JS data moved to pswlib/assets is read too
        source = Path(pysaiyanweboo.__file__).read_text(encoding="utf-8") + "".join(
            path.read_text(encoding="utf-8") for path in sorted((Path(pysaiyanweboo.__file__).resolve().parent / "pswlib" / "assets").iterdir()))
        self.assertIn('const FONT = "%s"' % sharedlib.UI_FONT, source)

    def test_base_follows_the_tokens_and_no_stylesheet_hardcodes_a_face(self):
        base = read("base.css")
        self.assertIn("font:var(--ui-text)/1.6 var(--ui-font)", base)  # size is a layout token too
        # !important: it must also win over an adapted page's own `pre, code { font-family: inherit }`
        self.assertIn("pre,code,kbd,samp{font-family:var(--ui-font-mono)!important}", base)
        for name, text in sourceslib._CSS.items():
            self.assertNotIn("system-ui", text, name)
            if name.startswith("themes/"):
                self.assertNotIn("font-family", text, f"{name}: themes follow the tokens")

# ═══ 🧩 components ════════════════════════════════════════════════════════════════════════════════════════
# COMPONENTS: one name gives a component's HTML, stylesheet and module from Python, here and in a repository that vendors pysaiyanweboo.py.


def args_for(name):
    source_spec = {"id": "t", "label": "Name", "name": "[a-z]+", "url": "https://example.test/{name}", "title": "T", "tables": [{"headers": ["a"], "rows": [[{"key": "a"}]]}]}
    room = {"id": "notes", "emoji": "📝", "title": "Notes", "html": '<div id="notes"><p>notes</p></div>'}
    return {"dial": (("level",), {"maximum": 11, "label": "Level"}), "door": ((sitelib.example_data("door"),), {}), "source": ((source_spec,), {}), "showcase": ((sitelib.example_data("showcase"),), {}),
            "front": (("<p>main</p>", [room]), {"title": "Front"}), "scroll": (("<button>a</button>",), {"label": "Views"}), "repository-diagnostics": (("myon-bioinformatics/PySaiyanWeBoo",), {}),
            "current-item": ((["Prepare", "Verify"],), {"index": 0}),
            "highlight": (("Key words",), {}),
            "leader": (("<b>保存</b>", "ここで保存します"), {}),
            "brackets": (("<b>大事</b>",), {"label": "大事なところ"}),
            "arrow": (("down",), {"label": "ここ"}),
            "switch": (("Wi-Fi",), {"id": "wifi"}),
            "input": ((), {"id": "mail", "label": "メール"}),
            "file-capacity": ((), {"id": "capacity", "label": "ファイルを選択"}),
            "stage": (('<svg viewBox="0 0 16 9"></svg>',), {"label": "Slide"}), "pager": ((5,), {"variant": "dpad"}),
            "count-badge": (("🔔", 3), {"label": "通知"}),
            "revision": (("100", "120"), {}),
            "progress": (("Copy",), {"id": "copy", "value": 3, "maximum": 10}),
            "waffle": (("達成",), {"id": "done", "value": 72}),
            "table": (({"columns": ["page", "chromium"], "rows": [["index", {"text": "pass", "status": "pass"}]], "row_headers": True},), {}),
            "bubble": (("Say this",), {"speaker": "Ren"}),
            "steps": (({"key": "demo/run", "steps": [{"id": "run", "title": "Run", "command": "python3 -S demo.py", "expect": "42"}]},), {}),
            "conclusion": (("Ship it.",), {}),
            "tabs": (([("About", "<p>a</p>"), ("Skills", "<p>b</p>")],), {"id": "profile"}),
            "carousel": (([{"src": "a.svg", "alt": "A"}, {"src": "b.svg", "alt": "B"}],), {"label": "Photos"}),
            "toolbar": ((_TOOLBAR,), {"candidates_id": "cands"}),
            "sheet": (("<p>Pick one</p>",), {"id": "pick", "title": "Pick"}),
            "confirm": ((), {"id": "wipe", "title": "削除しますか", "message": "元に戻せません", "open_label": "削除"}),
            "coachmark": (("#save", "ここで保存します。"), {"id": "hello", "title": "保存"}),
            "tour": (([{"target": "#save", "title": "保存", "text": "ここで保存します。"}, {"target": "#share", "title": "共有", "text": "共有します。"}],), {"id": "intro"}),
            "compare-slider": (({"src": "before.png", "alt": "前"}, {"src": "after.png", "alt": "後"}), {"label": "比較"}),
            "views": (([{"source": "tools/#a", "document": "<p>a</p>", "about": "A."}],), {"home": {"title": "🧰"}}),
            "notice": (("Maintenance tonight.",), {"href": "news/"}),
            "journal": (({"id": "j", "fields": [{"name": "at", "label": "📅", "kind": "datetime"}, {"name": "what", "label": "📝", "kind": "text"}]},), {}),
            "study": (({"id": "test", "questions": [{"question": "2+2?", "choices": ["3", "4"], "answer": 1, "explain": "2+2=4"}]},), {}),
            "quiz": (({"id": "test", "questions": [{"question": "2+2?", "choices": ["3", "4"], "answer": 1, "explain": "2+2=4"}]},), {}),
            "mode-panels": (({"simulation": "<p>run</p>", "explanation": "<p>note</p>", "quiz": "<p>ask</p>"},), {"id": "lab"}),
            "rows": ((["Alpha", "Beta"],), {"label": "Layers"}),
            "pylab": ((), {"sources": "python.json", "module": "lab", "pyodide": "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/full/",
                            "renderer": "./renderer.mjs"}),
            "tool-screen": (("dashboard", {"stats": [["進行中", 2]]}), {}),
            "kanban": (([{"id": "todo", "title": "未着手", "items": [{"id": "p1", "title": "A社LP"}]}],), {}),
            "gantt": (([{"id": "g1", "title": "A社LP", "start": "2026-12-01", "end": "2026-12-10"}],),
                      {"start": "2026-12-01", "end": "2026-12-31"}),
            "calendar": ((2026, 12), {"events": [{"day": 12, "title": "締切", "id": "c1"}]}),
            "activity-timeline": (([{"id": "t1", "when": "12/14", "title": "提出した"}],), {}),
            "master-detail": (([{"id": "m1", "title": "A社LP", "facts": [["担当", "田中"]]}],), {"id": "mdDemo"}),
            "inbox": (([{"id": "i1", "title": "外注費", "by": "鈴木"}],), {}),
            "wizard": (([{"title": "案件", "html": "<p>1</p>"}, {"title": "確認", "html": "<p>2</p>"}],), {"id": "wizDemo"}),
            "dashboard": (([("進行中", 2), ("売上", "178万")],), {}),
            "bulk": ((["案件"], [{"id": "b1", "cells": ["A社LP"]}]), {"id": "bulkDemo"}),
            "history": (([{"id": "h1", "when": "12/14", "who": "田中", "field": "締切", "old": "12/16", "new": "12/19"}],), {}),
            }.get(name, ((), {}))


@pytest.mark.parametrize("name", sorted(componentslib.COMPONENTS))
def test_every_component_gives_html_css_and_a_module_that_mounts(name):
    args, kwargs = args_for(name)
    parts = componentslib.component_parts(name, *args, **kwargs)
    assert set(parts) == {"html", "css", "js"} and parts["html"].startswith("<") and (parts["js"] or not componentslib.COMPONENTS[name]["js"])
    for sheet in componentslib.COMPONENTS[name]["css"]:
        assert (sourceslib.css_source(sheet) if sheet.endswith(".css") else componentslib._COMPONENT_CSS[sheet](*args)) in parts["css"]
    page = componentslib.component_document(name, *args, document_title=f"{name} demo", **kwargs)
    own = componentslib.COMPONENTS[name].get("title")
    shown = re.sub(rf"(<h[12][^>]*>){re.escape(html.escape(own))}(</h[12]>)", rf"\g<1>{name} demo\g<2>", parts["html"], count=1) if own else parts["html"]
    assert page.startswith("<!doctype html>") and shown in page and parts["js"] in page and f"<title>{name} demo</title>" in page   # 🏷 one name
    assert ("<script>" + parts["js"] + "</script>" in page) == bool(componentslib.COMPONENTS[name].get("classic"))      # a classic script, or a module
    assert sourceslib.bundled_css().split("\n")[0] in page                                              # the shared tokens, base and components come first
    mount = componentslib.COMPONENTS[name].get("mount")
    if not componentslib.COMPONENTS[name]["js"]:
        assert "<script" not in page                                                               # a component without a module ships none
    elif mount:
        assert parts["js"].rstrip().endswith(mount)
    elif name == "current-item":
        assert 'aria-current="step"' in parts["html"]
        assert "export function setCurrentItem(" in parts["js"]
    else:                                                                                           # the module binds itself when a page loads it
        assert any(sign in parts["js"] for sign in ('if(typeof document!=="undefined")', "DOMContentLoaded", "if(rootNode)mount(rootNode)", "addEventListener("))


def test_chrome_read_aloud_is_preserved_by_the_component_owner():
    from pswlib.chrome import READ_ALOUD_CSS, READ_ALOUD_JS

    with_read = componentslib.component_parts("chrome", {"tools": {"🔊": {"label": "読み上げ", "read": "./voice.mjs"}}})
    assert "data-ui-read" in with_read["html"]
    assert "data-ui-read-voice" in with_read["html"] and "data-ui-read-voice-status" in with_read["html"]
    assert "pswb-read-voice" in with_read["js"]
    assert "ui-read ui-operation-bar" in with_read["html"] and "aria-describedby=" in with_read["html"]
    assert with_read["js"].count("function bindOperationBar(") == 1
    assert ".ui-operation-bar:popover-open" in with_read["css"] and ".ui-read:popover-open" not in with_read["css"]
    assert READ_ALOUD_CSS in with_read["css"]
    assert READ_ALOUD_JS in with_read["js"] and "bindReadAloud();" in with_read["js"]
    cached_read = componentslib.component_parts("chrome", {"tools": {"🔊": {"label": "読み上げ", "read": "./voice.mjs", "read_cache": "./js/sfx.js"}}})
    assert 'data-ui-read-cache="./js/sfx.js"' in cached_read["html"]
    assert "data-ui-read-cache=" not in with_read["html"]
    for path in ("https://example.com/mod.js", "#bad", "//bad/path"):
        with unittest.TestCase().assertRaises(ValueError):
            componentslib.component_parts("chrome", {"tools": {"🔊": {"read": "./voice.mjs", "read_cache": path}}})
    with unittest.TestCase().assertRaisesRegex(ValueError, "read_cache requires read"):
        componentslib.component_parts("chrome", {"tools": {"🔊": {"href": "./home", "read_cache": "./sfx.js"}}})
    without_read = componentslib.component_parts("chrome", {"tools": {}})
    assert "data-ui-read" not in without_read["html"]
    assert "data-ui-read-voice" not in without_read["html"] and "pswb-read-voice" not in without_read["js"]
    assert READ_ALOUD_CSS not in without_read["css"] and READ_ALOUD_JS not in without_read["js"]


def test_framed_read_source_gets_only_canonical_mark_css_under_existing_csp():
    from html import unescape
    from pswlib.chrome import READ_MARK_RULES
    from pswlib.shared import module_csp_hash
    app = ('<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="style-src \'self\'; script-src \'self\'">'
           '<title>Read</title></head><body><article data-ui-read-source><p>public</p></article></body></html>')
    def frame(document):
        page = viewslib.views_html([{"source": "app/index.html", "document": document}])
        return unescape(page[page.index('srcdoc="') + 8:page.index('"></iframe>')])
    opted = frame(app)
    rules = [m[1] for m in re.finditer(r'<style>(.*?)</style>', opted, re.S) if 'pswb-read-sentence' in m[1]]
    assert len(rules) == 1 and '[data-ui-reading]' in rules[0]
    assert module_csp_hash(rules[0]) in opted.partition('</head>')[0]
    assert "script-src 'self'" in opted.partition('</head>')[0]
    assert READ_MARK_RULES not in frame(app.replace(' data-ui-read-source',''))


def test_a_notice_band_has_a_label_text_and_an_optional_link():
    """📣 notice_html (#269 投稿3-19): a region named by its label, escaped text, a link only with a safe href; warn and pinned are attributes."""
    assert controlslib.notice_html("Maintenance <tonight>") == (
        '<section class="ui-notice" role="region" aria-label="Notice"><strong class="ui-notice-label">Notice</strong>'
        '<span class="ui-notice-text">Maintenance &lt;tonight&gt;</span></section>')
    assert controlslib.notice_html("t", label='お知らせ "1"', tone="warn", href="news/?a=1&b=2", link_label="<詳細>", pinned=True, id="n1") == (
        '<section class="ui-notice" role="region" aria-label="お知らせ &quot;1&quot;" id="n1" data-ui-tone="warn" data-ui-pinned>'
        '<strong class="ui-notice-label">お知らせ &quot;1&quot;</strong><span class="ui-notice-text">t</span>'
        '<a class="ui-notice-link" href="news/?a=1&amp;b=2">&lt;詳細&gt;</a></section>')
    assert controlslib.notice_html("t", link_label="").endswith('<span class="ui-notice-text">t</span></section>')   # no link, no name needed
    parts = componentslib.component_parts("notice", "x")
    assert parts["css"] == sourceslib.css_source("notice.css") and parts["js"] == ""
    assert not re.search(r"animation|marquee|transition|@keyframes", parts["css"])                        # it never moves


def test_studio_html_keeps_the_entry_controls_banner_output_and_folded_details():
    """🧰 studio_html (#691): title and what works first, then picker/toolbar, banner, one output slot, technical notes folded."""
    html = studio.studio_html(title="📄 PDF工房", intro="様式を選んで記入する。", picker='<p class="library-picker">pick</p>',
                          toolbar='<button type="button">▶</button>', banner=controlslib.notice_html("プレビューできない", tone="warn"),
                          output='<iframe title="preview"></iframe>', details="<p>座標TOON</p>", id="pdfStudio")
    assert html.startswith('<section class="ui-studio" id="pdfStudio"><h1>📄 PDF工房</h1>')
    assert html.index("様式を選んで記入する。") < html.index("library-picker") < html.index("ui-studio-row")
    assert html.index("ui-notice") < html.index("data-ui-studio-output") < html.index("<details")
    assert 'data-ui-studio-output><iframe title="preview"></iframe></div>' in html
    assert "<summary>技術詳細</summary><p>座標TOON</p>" in html
    assert "PDF工房" in html and "&lt;" not in html.split("<h1>")[1][:20]
    with pytest.raises(ValueError):
        studio.studio_html(title="", intro="x")
    node_js(r"""
import assert from "node:assert/strict";
import {bindStudioOutput} from "./js/ui.js";
const root={querySelector:sel=>sel==="[data-ui-studio-output]"?slot:null};
const slot={hidden:true,nodes:[],replaceChildren(...nodes){this.nodes=nodes},matches:()=>false};
const api=bindStudioOutput(root);
assert.equal(api.slot,slot);
const first={id:1}, second={id:2};
api.mount(first); assert.deepEqual(slot.nodes,[first]); assert.equal(slot.hidden,false);
api.mount(second); assert.deepEqual(slot.nodes,[second]);
api.unmount(); assert.deepEqual(slot.nodes,[]);
assert.equal(bindStudioOutput({querySelector:()=>null}),null);
""")


@pytest.mark.parametrize("kwargs,word", [
    ({"tone": "alert"}, "tone"), ({"href": "javascript:alert(1)"}, "href"), ({"id": "1"}, "element id"), ({"label": ""}, "label is nonempty"),
    ({"label": " \t"}, "label is nonempty"), ({"label": None}, "label is nonempty"), ({"href": "news/", "link_label": ""}, "nonempty link_label"),
    ({"href": "news/", "link_label": "  "}, "nonempty link_label"), ({"href": "news/", "link_label": None}, "nonempty link_label"),
    ({"pinned": 1}, "pinned"), ({"pinned": 0}, "pinned"), ({"pinned": "yes"}, "pinned"), ({"pinned": None}, "pinned"),
])
def test_a_notice_band_refuses(kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        controlslib.notice_html("t", **kwargs)


@pytest.mark.parametrize("text", ["", " ", "\n\t", None, 3])
def test_a_notice_band_refuses_an_empty_text(text):
    with pytest.raises(ValueError, match="notice text is nonempty"):
        controlslib.notice_html(text)


CHROME = {"board": {"title": "TOOLS", "items": [{"text": "🎞 GIF工房"}, {"text": "🚌 次の便", "at": "09:30"}]}, "home": "../../index.html#tools",
          "places": [{"label": "🧾 出力のしかた", "href": "#export"}],
          "tools": {"🗼": {"label": "パラレル都市", "label_en": "Parallel cities", "links": [{"label": "🗼 パラレル東京", "href": "../maps/tokyo.html"}]},
                    "🧭": {"label": "統合運用", "slot": "side", "href": "https://myon-bioinformatics.github.io/myon-bioinformatics/"}}}


def test_rows_delete_and_reorder_with_buttons_and_say_which_row():
    """🗂️ rows_html (#269 09, 20): one 🗑️ and ⬆️ ⬇️ per row, buttons only (no swipe, drag or hover), text escaped, keys kept, the ends disabled."""
    html = controlslib.rows_html(["Alpha", ("k-2", "Beta <b>"), "Gamma"], label="Layers <x>", id="layers")
    assert html.startswith('<div class="ui-rows" data-ui-rows data-moved="Moved" data-deleted="Deleted" id="layers">'
                           '<ul class="ui-rows-list" aria-label="Layers &lt;x&gt;" tabindex="-1"><li class="ui-row" data-ui-row="0">')
    assert html.endswith('</ul><p class="ui-rows-news" role="status" aria-live="polite" data-ui-rows-news></p></div>')
    assert [m for m in re.findall(r'data-ui-row="([^"]+)"', html)] == ["0", "k-2", "2"]
    assert ('<li class="ui-row" data-ui-row="k-2"><span class="ui-row-text">Beta &lt;b&gt;</span><span class="ui-row-acts">'
            '<button type="button" class="ui-row-act" data-ui-row-act="up" aria-label="Move up: Beta &lt;b&gt;" title="Move up">⬆️</button>'
            '<button type="button" class="ui-row-act" data-ui-row-act="down" aria-label="Move down: Beta &lt;b&gt;" title="Move down">⬇️</button>'
            '<button type="button" class="ui-row-act" data-ui-row-act="delete" aria-label="Delete: Beta &lt;b&gt;" title="Delete">🗑️</button></span></li>') in html
    assert re.findall(r'data-ui-row-act="(\w+)"[^>]*? disabled', html) == ["up", "down"]          # ⬆️ on the first row, ⬇️ on the last
    assert 'aria-label="Move up: Alpha" title="Move up" disabled>' in html and 'aria-label="Move down: Gamma" title="Move down" disabled>' in html
    only_delete = controlslib.rows_html(["A"], label="L", reorder=False)
    assert 'data-ui-row-act="delete"' in only_delete and "⬆️" not in only_delete and "⬇️" not in only_delete and " disabled" not in only_delete
    only_move = controlslib.rows_html(["A", "B"], label="L", delete=False, words={"up": "上へ", "down": "下へ", "moved": "移動"})
    assert "🗑️" not in only_move and 'aria-label="上へ: B" title="上へ">⬆️' in only_move and 'data-moved="移動" data-deleted="Deleted"' in only_move
    assert controlslib.rows_html([], label="L").count("<li") == 0 and controlslib.rows_html(("A",), label="L").count("<li") == 1
    one = controlslib.rows_html(["A"], label="L")
    assert 'data-ui-row-act="up" aria-label="Move up: A" title="Move up" disabled' in one and 'aria-label="Move down: A" title="Move down" disabled' in one
    parts = componentslib.component_parts("rows", ["A", "B"], label="L")
    assert parts["css"] == sourceslib.css_source("shared.css") + sourceslib.css_source("rows.css") and parts["js"] == sourceslib.js_source("rows.js") and "if(typeof document!==\"undefined\")bindRows();" in parts["js"]
    assert "min-width:48px;min-height:48px" in parts["css"] and ":hover" not in parts["css"]       # finger-sized, nothing behind a hover


@pytest.mark.parametrize("args,kwargs,word", [
    (("A",), {"label": "L"}, "a list of text"), ({"A": 1},  {"label": "L"}, "a list of text"),
    ((["A"],), {"label": " "}, "needs a label"), ((["A"],), {"label": 3}, "needs a label"),
    ((["A"],), {"label": "L", "delete": False, "reorder": False}, "deletes, reorders or both"),
    ((["A"],), {"label": "L", "words": {"left": "x"}}, "words are"), ((["A"],), {"label": "L", "words": {"up": " "}}, "words are"),
    ((["A"],), {"label": "L", "words": {"up": 1}}, "words are"),
    (([3],), {"label": "L"}, "unique"), (([("a b", "A")],), {"label": "L"}, "unique"), (([("a", 1)],), {"label": "L"}, "unique"),
    (([("a", "A", "x")],), {"label": "L"}, "unique"), (([(1, "A")],), {"label": "L"}, "unique"), ((["A", ("0", "B")],), {"label": "L"}, "unique"),
    ((["A"],), {"label": "L", "id": "1x"}, "element id"),
])
def test_rows_refuse(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        controlslib.rows_html(*(args if isinstance(args, tuple) else (args,)), **kwargs)


ROWS_STEPS = [(["a", "b", "c"], action, index) for action in ("up", "down", "delete") for index in range(3)] + [(["a"], "up", 0), (["a"], "down", 0), (["a"], "delete", 0)]


def test_rows_step_moves_one_place_and_deletes_one_row():
    """rows_step: the reference rows.js's rowsStep follows; the ends do not move and anything else is refused."""
    assert [controlslib.rows_step(order, action, index) for order, action, index in ROWS_STEPS] == [
        ["a", "b", "c"], ["b", "a", "c"], ["a", "c", "b"], ["b", "a", "c"], ["a", "c", "b"], ["a", "b", "c"], ["b", "c"], ["a", "c"], ["a", "b"], ["a"], ["a"], []]
    assert controlslib.rows_step(("x", "y"), "down", 0) == ["y", "x"]
    for order, action, index in ((["a"], "up", 1), (["a"], "up", -1), ([], "delete", 0), ("ab", "up", 0), (["a"], "up", True), (["a"], "left", 0)):
        with pytest.raises(ValueError):
            controlslib.rows_step(order, action, index)


@pytest.mark.skipif(not node26(), reason="Node 26+ is required")
def test_rows_js_steps_like_python():
    """rows.js's rowsStep gives rows_step's answers, and refuses what it refuses."""
    got = json.loads(node_js('import {rowsStep} from "./js/rows.js";const cases=' + json.dumps(ROWS_STEPS) + ';'
                             'const bad=[[["a"],"up",1],[["a"],"up",-1],[[],"delete",0],["ab","up",0],[["a"],"up",1.5],[["a"],"left",0]];'
                             'const refused=bad.map(([o,a,i])=>{try{rowsStep(o,a,i);return false}catch(e){return e instanceof RangeError}});'
                             'console.log(JSON.stringify({steps:cases.map(([o,a,i])=>rowsStep(o,a,i)),refused}));').stdout)
    assert got["steps"] == [controlslib.rows_step(*case) for case in ROWS_STEPS] and got["refused"] == [True] * 6


def test_a_highlight_marks_each_phrase_with_the_themes_marker():
    """🖍️ highlight_html (#269 投稿3-12): every occurrence of each phrase in a <mark>, the longest first, no overlaps; the text is escaped."""
    assert partslib.highlight_html("Save <now> and save again; Save it", ["Save", "save again"]) == (
        '<mark class="ui-highlight">Save</mark> &lt;now&gt; and <mark class="ui-highlight">save again</mark>; <mark class="ui-highlight">Save</mark> it')
    assert partslib.highlight_html("abcab", ("ab", "abc")) == '<mark class="ui-highlight">abc</mark><mark class="ui-highlight">ab</mark>'   # longest first
    assert partslib.highlight_html("a.b a+b", ["a.b"]) == '<mark class="ui-highlight">a.b</mark> a+b'                                     # phrases are literal
    assert partslib.highlight_html("Deadline <b>", tone="warn") == '<mark class="ui-highlight" data-ui-tone="warn">Deadline &lt;b&gt;</mark>'
    assert partslib.highlight_html("none here", ["x", "x"]) == "none here"
    parts = componentslib.component_parts("highlight", "Key", ["Key"])
    assert parts == {"html": '<mark class="ui-highlight">Key</mark>', "css": sourceslib.css_source("highlight.css"), "js": ""}
    assert "box-decoration-break:clone" in parts["css"] and "forced-colors:active" in parts["css"] and "animation" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    ((None,), {}, "a nonempty string"), (("",), {}, "a nonempty string"), ((" \n",), {}, "a nonempty string"), (("", ["a"]), {}, "a nonempty string"), (("t", "phrase"), {}, "list of non-empty"), (("t", [""]), {}, "list of non-empty"), (("t", [1]), {}, "list of non-empty"),
    (("t", {"a"}), {}, "list of non-empty"), (("t",), {"tone": "red"}, "tone"),
    (("t",), {"shape": "box"}, "shape"), (("t",), {"shape": None}, "shape"),
])
def test_a_highlight_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        partslib.highlight_html(*args, **kwargs)


def test_still_annotations_are_in_the_flow_with_hidden_strokes_and_readable_words():
    """✍️ #269 注釈: the circle is highlight_html(shape="circle"); leader, brackets and arrow draw aria-hidden, untappable strokes, and
    their words are plain escaped text. Nothing moves and nothing is laid over the page."""
    assert partslib.highlight_html("a key b", ["key"], shape="circle") == 'a <mark class="ui-highlight" data-ui-shape="circle">key</mark> b'
    assert partslib.highlight_html("k", tone="warn", shape="circle") == '<mark class="ui-highlight" data-ui-tone="warn" data-ui-shape="circle">k</mark>'
    assert partslib.highlight_html("k", shape="marker") == partslib.highlight_html("k")
    assert partslib.leader_html("<b>x</b>", "a <note>") == (
        '<span class="ui-leader" data-ui-leader-side="right"><span class="ui-leader-part"><b>x</b></span>'
        '<span class="ui-leader-line" aria-hidden="true"></span><span class="ui-leader-note" role="note">a &lt;note&gt;</span></span>')
    assert [partslib.leader_html("x", "n", side=side).split('"')[3] for side in partslib.ANNOTATION_SIDES] == ["right", "left", "above", "below"]
    assert partslib.leader_html("x", "n", id="memo").startswith('<span class="ui-leader" data-ui-leader-side="right" id="memo">')
    assert partslib.brackets_html("<b>x</b>") == '<span class="ui-brackets"><b>x</b></span>'
    assert partslib.brackets_html("x", label='a "q"', block=True, id="frame") == '<div class="ui-brackets" role="group" aria-label="a &quot;q&quot;" id="frame">x</div>'
    right = partslib.arrow_html()
    assert right == ('<span class="ui-arrow" data-ui-arrow="right" aria-hidden="true"><svg class="ui-arrow-svg" viewBox="0 0 24 24" aria-hidden="true" '
                     'focusable="false"><g transform="rotate(0 12 12)"><path d="M3 12H19M13 6L19 12L13 18"/></g></svg></span>')
    up = partslib.arrow_html("up", label="ここ <b>", id="go")
    assert 'rotate(270 12 12)' in up and up.startswith('<span class="ui-arrow" data-ui-arrow="up" id="go">') and up.endswith('<span class="ui-arrow-label">ここ &lt;b&gt;</span></span>')
    assert [partslib.arrow_html(d).count(f"rotate({turn} ") for d, turn in partslib.ARROW_DIRECTIONS.items()] == [1, 1, 1, 1]
    css = sourceslib.css_source("annotate.css")
    for still in ("transition", "animation", ":hover", "@keyframes", "position:absolute", "position:fixed"):
        assert still not in css and still not in sourceslib.css_source("highlight.css")
    assert css.count("pointer-events:none") == 2 and css.count("linear-gradient(") == 8 and "forced-colors:active" in css
    for name, args in (("leader", ("x", "n")), ("brackets", ("x",)), ("arrow", ())):
        assert componentslib.component_parts(name, *args) == {"html": getattr(partslib, f"{name}_html")(*args), "css": css, "js": ""}


@pytest.mark.parametrize("call,word", [
    (lambda: partslib.leader_html("", "n"), "part is trusted"), (lambda: partslib.leader_html(None, "n"), "part is trusted"),
    (lambda: partslib.leader_html("x", " "), "note is some"), (lambda: partslib.leader_html("x", 1), "note is some"),
    (lambda: partslib.leader_html("x", "n", side="top"), "side is one of"), (lambda: partslib.leader_html("x", "n", id="a b"), "id"),
    (lambda: partslib.brackets_html(""), "bracketed content"), (lambda: partslib.brackets_html(3), "bracketed content"),
    (lambda: partslib.brackets_html("x", label=" "), "bracket label"), (lambda: partslib.brackets_html("x", label=1), "bracket label"),
    (lambda: partslib.brackets_html("x", block=1), "block is True"), (lambda: partslib.brackets_html("x", id="a b"), "id"),
    (lambda: partslib.arrow_html("north"), "direction is one of"), (lambda: partslib.arrow_html(label=""), "label is some"),
    (lambda: partslib.arrow_html(label=2), "label is some"), (lambda: partslib.arrow_html(id="a b"), "id"),
])
def test_still_annotations_refuse(call, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        call()


def test_tabs_need_no_script_and_the_page_block_uses_them():
    """🗂️ tabs_html: radio inputs and labels, the first shown; the page spec's tabs block is the same markup."""
    html = pagelib.tabs_html([("About", "<p>a</p>"), ("Skills <b>", "<p>b</p>")], id="profile")
    assert html == ('<div class="ui-tabs" data-ui-tabs><div class="ui-tab-row"><span><input type="radio" class="ui-tab-input" name="ui-tabs-profile" id="ui-tabs-profile-0" checked>'
                    '<label class="ui-tab" for="ui-tabs-profile-0">About</label></span><span><input type="radio" class="ui-tab-input" name="ui-tabs-profile" id="ui-tabs-profile-1">'
                    '<label class="ui-tab" for="ui-tabs-profile-1">Skills &lt;b&gt;</label></span></div><div class="ui-tab-panel"><p>a</p></div><div class="ui-tab-panel"><p>b</p></div></div>')
    block = pagelib._page_block({"type": "tabs", "id": "profile", "tabs": [{"label": "About", "blocks": [{"type": "text", "text": "a"}]},
                                                                      {"label": "Skills <b>", "blocks": [{"type": "text", "text": "b"}]}]}, depth=0)
    assert block == html
    css = componentslib.component_parts("tabs", [("A", ""), ("B", "")], id="t")["css"]
    assert (".ui-tabs:has(>.ui-tab-row>span:nth-child(2)>.ui-tab-input:checked,>.ui-tab-row>select>option:nth-child(2):checked)"
            ">.ui-tab-panel:nth-child(3){display:block}") in css == pagelib.tabs_css()
    assert (".ui-tab-input{position:absolute;inset:0;box-sizing:border-box;inline-size:100%;block-size:100%;margin:0;opacity:0;pointer-events:none}") in css
    assert ".ui-tab-row>span{display:inline-block;position:relative;" in css                   # an unseen radio never leaves its label, so never widens the page
    row = css.split(".ui-tab-row{", 1)[1].split("}", 1)[0].split(";")
    assert {"overflow-x:auto", "white-space:nowrap", "contain:inline-size"} <= set(row)         # ↔️ one row that scrolls sideways, whatever holds it
    for bad, kw in (([("A", "")], {"id": "t"}), ([("A", "")] * 9, {"id": "t"}), ([("A", ""), ("B", "")], {"id": "T x"}), ([("", ""), ("B", "")], {"id": "t"})):
        with pytest.raises(ValueError):
            pagelib.tabs_html(bad, **kw)


CAROUSEL_SLIDES = [{"src": "a.svg", "alt": "Red <1>", "caption": "First & red"}, {"src": "https://example.test/b.png", "alt": "Green"}, {"src": "c.svg", "alt": "Blue"}]


def test_the_carousel_shows_one_slide_with_arrows_dots_and_its_place():
    """🎠 carousel_html (#269 12): one slide shown, ⬅️ ➡️ (off at the ends unless wrap), a dot per slide with aria-current, n/N; text escaped."""
    html = controlslib.carousel_html(CAROUSEL_SLIDES, label="Photos <x>", id="photos")
    assert html.startswith('<section class="ui-carousel" aria-roledescription="carousel" aria-label="Photos &lt;x&gt;" tabindex="0" data-ui-carousel id="photos">'
                           '<div class="ui-carousel-slides"><figure class="ui-carousel-slide" role="group" aria-roledescription="slide" aria-label="1 / 3" data-ui-slide>'
                           '<img src="a.svg" alt="Red &lt;1&gt;"><figcaption>First &amp; red</figcaption></figure>')
    assert '<figure class="ui-carousel-slide" role="group" aria-roledescription="slide" aria-label="2 / 3" data-ui-slide hidden><img src="https://example.test/b.png" alt="Green"></figure>' in html
    assert html.count(" hidden>") == 2 and html.count("<figcaption>") == 1
    assert ('<button type="button" class="ui-carousel-go" data-ui-carousel-go="prev" aria-label="Previous slide" title="Previous slide" disabled>⬅️</button>'
            '<span class="ui-carousel-dots" role="group" aria-label="Slides"><button type="button" class="ui-carousel-dot" data-ui-carousel-to="0" aria-label="Slide 1" '
            'title="Slide 1" aria-current="true">●</button>') in html
    assert html.endswith('<button type="button" class="ui-carousel-go" data-ui-carousel-go="next" aria-label="Next slide" title="Next slide">➡️</button>'
                         '<output class="ui-carousel-at" aria-live="polite">1/3</output></div></section>')
    last = controlslib.carousel_html(CAROUSEL_SLIDES, label="P", index=2, words={"prev": "前へ", "slide": "写真", "slides": "写真一覧"})
    assert 'aria-label="前へ" title="前へ">⬅️' in last and 'data-ui-carousel-go="next" aria-label="Next slide" title="Next slide" disabled>➡️' in last
    assert 'aria-label="写真 3" title="写真 3" aria-current="true">●' in last and last.count("○") == 2 and "3/3</output>" in last and 'aria-label="写真一覧"' in last
    wrapped = controlslib.carousel_html(CAROUSEL_SLIDES, label="P", wrap=True)
    assert " disabled" not in wrapped and "data-ui-carousel data-ui-carousel-wrap>" in wrapped
    single = controlslib.carousel_html(CAROUSEL_SLIDES[:1], label="P", wrap=True)
    assert single.count(" disabled") == 2 and "1/1</output>" in single                  # one slide: nowhere to go, even with wrap
    parts = componentslib.component_parts("carousel", CAROUSEL_SLIDES, label="P")
    assert parts["css"] == sourceslib.css_source("shared.css") + sourceslib.css_source("carousel.css") and parts["js"] == sourceslib.js_source("carousel.js") and parts["js"].rstrip().endswith('if(typeof document!=="undefined")bindCarousel();')
    assert "touch-action:pan-y" in parts["css"] and "min-width:44px;min-height:44px" in parts["css"] and ":hover" not in parts["css"]


@pytest.mark.parametrize("slides,kwargs,word", [
    ([], {}, "at least one slide"), ({"src": "a.svg", "alt": "A"}, {}, "at least one slide"),
    (CAROUSEL_SLIDES, {"index": 3}, "starts on one"), (CAROUSEL_SLIDES, {"index": -1}, "starts on one"), (CAROUSEL_SLIDES, {"index": True}, "starts on one"),
    (CAROUSEL_SLIDES, {"label": " "}, "needs a label"), (CAROUSEL_SLIDES, {"label": None}, "needs a label"),
    (CAROUSEL_SLIDES, {"words": {"first": "x"}}, "words are"), (CAROUSEL_SLIDES, {"words": {"next": ""}}, "words are"), (CAROUSEL_SLIDES, {"words": {"next": 1}}, "words are"),
    (["a.svg"], {}, "a slide is"), ([{"src": "a.svg"}], {}, "a slide is"), ([{"src": "a.svg", "alt": "A", "title": "x"}], {}, "a slide is"),
    ([{"src": "a.svg", "alt": "A", "caption": 1}], {}, "a slide is"),
    ([{"src": "javascript:alert(1)", "alt": "A"}], {}, "href"), ([{"src": "//evil.test/a.png", "alt": "A"}], {}, "href"), ([{"alt": "A"}], {}, "href"),
    (CAROUSEL_SLIDES, {"id": "a b"}, "element id"),
])
def test_the_carousel_refuses(slides, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        controlslib.carousel_html(slides, **{"label": "P", **kwargs})


def test_the_carousel_shelf_is_a_row_of_game_consoles_each_a_link():
    """🎮 carousel_html(shelf=True): every console shown side by side (✚ pad, screen, ●● keys, name, line), a link each; no script."""
    html = controlslib.carousel_html([{"title": "SSIS <1>", "href": "https://example.test/ssis/", "text": "科学計算", "emoji": "🧪"},
                             {"title": "Tools", "href": "./tools/", "src": "media/a.gif"}, {"title": "Bare", "href": "#bare"}],
                            label="Repos", shelf=True, id="repos")
    assert html.startswith('<section class="ui-carousel ui-shelf" aria-label="Repos" id="repos"><ul class="ui-shelf-row"><li><a class="ui-console" '
                           'href="https://example.test/ssis/"><span class="ui-console-pad" aria-hidden="true">✚</span>'
                           '<span class="ui-console-screen">🧪</span> <span class="ui-console-keys" aria-hidden="true">●●</span>'
                           '<strong class="ui-console-name">SSIS &lt;1&gt;</strong></a><small class="ui-console-text">科学計算</small></li>')
    assert '<img src="media/a.gif" alt="" width="144" height="96" loading="lazy" decoding="async">' in html   # 📐 sized before it loads and '>🎮</span>' in html and html.endswith("</ul></section>")
    assert "data-ui-carousel" not in html and "<button" not in html
    assert [(d["emoji"], d["label"], d["href"]) for d in doorlib.page_doors(html)] == [            # 🚪 said as its emoji and name: ✚ ●● are hidden
        ("🧪", "SSIS <1>", "https://example.test/ssis/"), ("🔗", "Tools", "./tools/"), ("🎮", "Bare", "#bare")][:2]
    css = sourceslib.css_source("carousel.css")
    assert "scroll-snap-type:x mandatory" in css and "grid-template-columns:32px 160px 32px" in css and ":hover" not in css
    for bad in ([{"title": "A"}], [{"href": "#a"}], [{"title": "A", "href": "#a", "alt": "x"}], [{"title": "A", "href": "javascript:x"}]):
        with pytest.raises(ValueError):
            controlslib.carousel_html(bad, label="P", shelf=True)


CAROUSEL_STEPS = [(index, count, action, wrap) for count in (0, 1, 3) for index in range(max(1, count)) for wrap in (False, True)
                  for action in ("first", "prev", "next", "last", 0, 2, -1, 9)]


@pytest.mark.skipif(not node26(), reason="Node 26+ is required")
def test_the_carousel_steps_like_the_pager():
    """carousel.js's carouselIndex gives pager_index's answers (the reference), and refuses an unknown step as it does."""
    got = json.loads(node_js('import {carouselIndex} from "./js/carousel.js";const cases=' + json.dumps(CAROUSEL_STEPS) + ';'
                             'let refused=false;try{carouselIndex(0,3,"up")}catch(e){refused=e instanceof RangeError}'
                             'console.log(JSON.stringify({steps:cases.map(([i,c,a,w])=>carouselIndex(i,c,a,w)),plain:carouselIndex(2,3,"next"),refused}));').stdout)
    assert got["steps"] == [controlslib.pager_index(i, c, a, wrap=w) for i, c, a, w in CAROUSEL_STEPS] and got["plain"] == 2 and got["refused"]
    with pytest.raises(ValueError):
        controlslib.pager_index(0, 3, "up")


def test_a_bubble_is_a_frame_with_one_slot_for_any_content():
    """💬 bubble_html (#269 投稿3-15): escaped text or trusted HTML (a card, an image ...) in one ``data-ui-slot``; the speaker is escaped."""
    assert formslib.bubble_html("Hi <you>") == (
        '<div class="ui-bubble" role="note" data-ui-side="end"><div class="ui-bubble-slot" data-ui-slot>Hi &lt;you&gt;</div></div>')
    card = partslib.card("Inside", title="Card")
    assert formslib.bubble_html(trusted_html=card, speaker='Ren "R" <3', side="start", id="say") == (
        '<div class="ui-bubble" role="note" data-ui-side="start" id="say" aria-label="Ren &quot;R&quot; &lt;3">'
        f'<p class="ui-bubble-who">Ren &quot;R&quot; &lt;3</p><div class="ui-bubble-slot" data-ui-slot>{card}</div></div>')
    assert formslib.bubble_html(trusted_html="").endswith("data-ui-slot></div></div>")
    parts = componentslib.component_parts("bubble", "x")
    assert parts["css"] == sourceslib.css_source("bubble.css") and parts["js"] == "" and "animation" not in parts["css"] and "transition" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    (("t",), {"trusted_html": "<b>t</b>"}, "not both"), (("t",), {"side": "left"}, "side"), (("t",), {"id": "1x"}, "element id"),
    (("t",), {"speaker": ""}, "speaker is nonempty"), (("t",), {"speaker": " \t"}, "speaker is nonempty"), (("t",), {"speaker": 3}, "speaker is nonempty"),
])
def test_a_bubble_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        formslib.bubble_html(*args, **kwargs)


def test_the_chrome_is_a_header_and_a_side_for_a_page_that_is_not_a_world():
    """🧰 chrome_html: 📟 the board (HH:MM:SS), the page's own emoji, ⭐ ⚙️ 🏠 in the header; 🗒️ (this page's own), its side emoji, ⋯ in the side."""
    html = chromelib.chrome_html(CHROME)
    assert html.startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="ja"><div class="ui-board"')
    assert "<header" not in html and "<footer" not in html and ' style="' not in html            # the page's own header; no style attribute for a strict CSP
    assert '<span class="ui-board-clock" data-clock>--:--:--</span>' in html and html.count('<span class="ui-board-min" data-at="09:30"></span>') == 2
    head, side = html.split('<div class="ui-world-side">')
    assert head.index(">🗼<") < head.index(">⭐<") < head.index(">⚙️<") < head.index(">🏠<") and "🗒️" not in head   # 🏠 last: 🔗 ⭐ ⚙️ 🏠
    assert 'data-menu="share"' not in html and all(f'data-menu="{kind}"' not in head for kind in ("open", "save", "clip"))
    assert side.index(">═<") < side.index(">🧭<") < side.index(">📂<") < side.index(">💾<") < side.index(">📋<") < side.index(">⋮<")   # 📤 is inside ⋯
    assert side.index('data-save-rows') < side.index('data-menu="clip"') < side.index('data-clip-held') < side.index('data-menu="more"') < side.index('data-share-quote')
    assert '<a class="ui-world-tool" href="https://myon-bioinformatics.github.io/myon-bioinformatics/"' in side
    assert '<li><a href="../maps/tokyo.html">🗼 パラレル東京</a></li>' in head
    assert '<li><a href="#export"><span class="ui-world-arrow" aria-hidden="true"></span>🧾 出力のしかた</a><button type="button" class="ui-world-star"' in side
    for waits in ('data-menu="favorites" hidden', 'data-menu="save" hidden', 'data-menu="clip" hidden', 'data-menu="settings" hidden', 'data-menu="more" hidden'):
        assert waits in html
    assert 'data-pause="⏯️" data-resume="▶️"' in html and html.count('<option value="') - html.count("<option value=\"\"") - len(round_face.round_face_parts()) - 2 - 2 == len(chromelib.CHROME_LANGS) + len(themelib.THEMES) + len(themelib.CANDIDATE_THEMES) == 18   # no spell controls without explicit registration (🫧's parts are ⚙️'s own)
    assert 'data-ui-font-switch aria-label="表示の書体"' in html
    font_markup = html.split('data-ui-font-switch',1)[1].split('</select>',1)[0]
    assert re.findall(r'<option value="([^"]*)"', font_markup) == ["", "gothic", "mincho"]
    assert 'まばたき顔のスタイル' in html
    assert '<select data-ui-theme-switch aria-label="配色" title="配色" data-t="theme"><option value="">このページの色</option><option value="modern">⬛ モダン</option>' in html
    assert re.findall(r'data-scroll="(top|bottom)"[^>]*>([^<]+)</button>', side) == [("top", "🔝"), ("bottom", "🔚")]
    assert re.search(r'data-scroll-region hidden[^>]*data-t="scroll-region">↔️</button>', side)
    more = side[side.index('data-menu="more"'):]                                   # ⋯ this screen: 📌 🖨️ 🖥️ 📲, then the address, a quote and X
    assert re.findall(r'<button type="button" data-(pin-page|print|fullscreen|share-native)\b[^>]*>([^<]+)</button>', more) == [
        ("pin-page", "📌"), ("print", "🖨️"), ("fullscreen", "🖥️"), ("share-native", "📲")]
    assert "data-fullscreen hidden" in more and "data-share-native hidden" in more
    assert more.index("data-share-link") < more.index("data-share-quote") < more.index("data-share-x") < more.index("data-share-said")
    assert side.count("data-scroll=") == 2 and 'data-labels="{&quot;ja&quot;:&quot;パラレル都市&quot;,&quot;en&quot;:&quot;Parallel cities&quot;}"' in head
    bare = chromelib.chrome_html()
    assert "ui-board" not in bare and "ui-world-home" not in bare and "⏯️" not in bare and 'data-menu="spots" hidden><summary' in bare


@pytest.mark.parametrize("spec,word", [
    ({"extra": 1}, "a chrome has"), ({"id": "A b"}, "chrome id"),
    ({"home": "javascript:alert(1)"}, "href"), ({"home": "//evil.test/"}, "href"), ({"home": "../x\"y"}, "href"),
    ({"places": [{"label": "A"}]}, "places"), ({"places": [{"label": "A", "href": "./"}] * 33}, "places"),
    ({"board": {"items": []}}, "1..12 items"), ({"board": {"items": [{"text": "x", "at": "25:00"}]}}, "HH:MM"),
    ({"board": {"items": [{"text": "x"}], "post": True}}, "1..12 items"),
    ({"tools": {"🏠": {"href": "./"}}}, "already used"), ({"tools": {"⚙️": {"href": "./"}}}, "already used"),
    ({"tools": {"🗺": {"body": "a"}, "🗺️": {"body": "b"}}}, "already used"),
    ({"tools": {"🗺️": {"body": "a"}, "🗺︎": {"body": "b"}}}, "already used"),
    ({"tools": {"\ufe0f": {"body": "a"}}}, "emoji identity is empty"),
    ({"tools": {"💬": {"chat": {"chat_id": "tools-chrome"}}}}, "duplicates the chrome element id"),
    ({"tools": {"💬": {"chat": {"chat_id": None}}}}, "element id"),
    ({"tools": {"💬": {"chat": {"chat_id": "not valid"}}}}, "element id"),
    ({"tools": {"x": {"href": "./"}}}, "emoji"), ({"tools": {"🗼": {"href": "./", "body": "x"}}}, "exactly one of"),
    ({"tools": {"🗼": {"links": []}}}, "links"), ({"tools": {"🗼": {"body": "x", "slot": "foot"}}}, "slot"),
    ({"tools": {"🗼": {"body": "x", "labels": {"ja": "x"}}}}, "labels"),
    ({"tools": {"🗼": {"links": [{"label": "x", "key": "Save As"}]}}}, "a key is"), ({"tools": {"🗼": {"links": [{"label": "x", "key": "a", "href": "./"}]}}}, "tool links"),
    ({"settings": [{"label": "x"}]}, "settings lists"), ({"settings": [{"label": "x", "href": "./"}] * 9}, "settings lists"),
    ({"screen": [{"label": "x", "href": "javascript:1"}]}, "href"), ({"screen": {"label": "x", "key": "a"}}, "screen lists"),
    ({"tools": {"💬": {"chat": {"log": "x"}}}}, "one chat"), ({"tools": {"💬": {"chat": {}}, "🗨": {"chat": {}}}}, "one chat"),
    ({"tools": {"💬": {"chat": {"chips": ["x"] * 9}}}}, "up to 8 chips"), ({"tools": {"💬": {"chat": {"ready": "no"}}}}, "ready is"),
    ({"tools": {"💬": {"chat": {"chips": [["only a label"]]}}}}, "a chip is"), ({"tools": {"💬": {"chat": {}, "body": "x"}}}, "exactly one of"),
    ({"tools": {"💬": {"chat": {"keep": "yes"}}}}, "a chat's keep is true or false"), ({"tools": {"💬": {"chat": {"keep": 1}}}}, "a chat's keep is true or false"),
    ({"tools": {"💬": {"chat": {"keep": None}}}}, "a chat's keep is true or false"),
    ({"tools": {"🔊": {"read": "voice.mjs"}}}, "href is"), ({"tools": {"🔊": {"read": "./a.mjs"}, "📢": {"read": "./b.mjs"}}}, "one read"),
])
def test_the_chrome_refuses(spec, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        chromelib.chrome_validate(spec)


def test_chrome_tools_labels_and_page_replaces_and_door_limit_stay_covered():
    """🧰 #710: paths in pswlib/chrome.py that the unit suite should still execute after the move."""
    emojis = ["🍎", "🍐", "🍊", "🍋", "🍌", "🍉", "🍇", "🍓", "🍒"]
    with pytest.raises(ValueError, match="tools maps up to 8 emoji"):
        chromelib.chrome_validate({"tools": {emoji: {"body": "x"} for emoji in emojis}})
    checked = chromelib.chrome_validate({"tools": {"🗼": {"body": "x", "labels": {"fr": "Tour"}}}})
    assert checked["tools"]["🗼"]["labels"] == {"fr": "Tour"}
    framed = "<main>studio</main>" + chromelib.chrome_rows_script({"replaces": "#studio-head"})
    hosted = chromelib.chrome_hosting({}, framed)
    assert hosted["replaces"] == "#studio-head"
    doors = [{"label": f"📜 {i}", "href": f"https://example.org/{i}"} for i in range(40)]
    found = chromelib._site_chrome_doors({"doors": doors}, "<main></main>", "/", [])
    assert len(found) == 32
    eight = ["🍎", "🍐", "🍊", "🍋", "🍌", "🍉", "🍇", "🍓"]
    accepted = chromelib.chrome_validate({"tools": {emoji: {"body": "x"} for emoji in eight}})
    assert len(accepted["tools"]) == 8
    skipped = chromelib._site_chrome_doors(
        {"doors": ["not a door", {"label": "📜 known", "href": "/"}, {"label": "📜 other", "href": "https://example.org/other"}]},
        "<main></main>", "/", [],
    )
    assert [door["href"] for door in skipped] == ["https://example.org/other"]


def test_chrome_bind_entry_imports_the_entry_and_reports_missing_names():
    """🧰 #710: _bind_entry loads pysaiyanweboo when it is absent, and refuses an entry that lacks its helpers."""
    import types
    saved_bound = chromelib._bound
    saved_entry = sys.modules["pysaiyanweboo"]
    try:
        chromelib._bound = False
        sys.modules.pop("pysaiyanweboo", None)
        chromelib._bind_entry()
        assert chromelib._bound
        stub = types.ModuleType("pysaiyanweboo")
        sys.modules["pysaiyanweboo"] = stub
        chromelib._bound = False
        chromelib._bind_entry()   # 🧩 #710: every helper chrome binds now lives in pswlib, so no entry is needed
        assert chromelib._bound
    finally:
        sys.modules["pysaiyanweboo"] = saved_entry
        chromelib._bound = saved_bound


def test_chrome_bind_entry_reloads_an_entry_that_is_present_but_incomplete():
    """🧰 #710: an entry already in sys.modules but still missing its helpers is imported again."""
    import types
    saved_bound = chromelib._bound
    saved_entry = sys.modules["pysaiyanweboo"]
    try:
        stub = types.ModuleType("pysaiyanweboo")
        sys.modules["pysaiyanweboo"] = stub
        chromelib._bound = False
        chromelib._bind_entry()   # 🧩 #710: every helper chrome binds now lives in pswlib, so no entry is needed
        assert chromelib._bound
    finally:
        sys.modules["pysaiyanweboo"] = saved_entry
        chromelib._bound = saved_bound


def test_page_bind_entry_imports_the_entry_and_reports_missing_names():
    """📄 #710: pswlib.page._bind_entry loads pysaiyanweboo when it is absent, and refuses an entry that lacks its helpers."""
    import types
    saved_bound = pagelib._bound
    saved_entry = sys.modules["pysaiyanweboo"]
    try:
        stub = types.ModuleType("pysaiyanweboo")
        stub.tool_screen_html = lambda *a, **k: ""
        sys.modules["pysaiyanweboo"] = stub
        pagelib._bound = False
        pagelib._bind_entry()   # 📄 #710: every helper page binds now lives in pswlib, so no entry is needed
        assert pagelib._bound
        stub = types.ModuleType("pysaiyanweboo")
        sys.modules["pysaiyanweboo"] = stub
        pagelib._bound = False
        pagelib._bind_entry()
        assert pagelib._bound
    finally:
        sys.modules["pysaiyanweboo"] = saved_entry
        pagelib._bound = saved_bound


def _pswlib_bind_entry_modules():
    """pswlib modules that bind helpers from the entry on first use."""
    import importlib
    import pkgutil
    import pswlib
    found = []
    for info in pkgutil.iter_modules(pswlib.__path__):
        module = importlib.import_module("pswlib." + info.name)
        if callable(getattr(module, "_bind_entry", None)):
            found.append(module)
    return found


@pytest.mark.parametrize("module", _pswlib_bind_entry_modules(), ids=lambda module: module.__name__)
def test_pswlib_bind_entry_error_paths(module):
    """#710: every pswlib _bind_entry imports an incomplete entry and refuses one that lacks its helpers."""
    import types
    saved_bound = module._bound
    saved_entry = sys.modules["pysaiyanweboo"]
    try:
        stub = types.ModuleType("pysaiyanweboo")
        sys.modules["pysaiyanweboo"] = stub
        module._bound = False
        homes = (sharedlib, sourceslib, partslib, formslib, themelib, giflib, componentslib, objectpartslib, sitelib, pagelib, chromelib, overlaylib, controlslib, studylib, toolslib, guidelib, viewslib, runbooklib)
        if all(any(hasattr(home, name) for home in homes) for name in module._ENTRY_NAMES):
            module._bind_entry()   # 🧩 #710: every helper it binds lives in pswlib/shared.py, so no entry is needed
            assert module._bound
        else:
            with pytest.raises(ImportError, match="pysaiyanweboo is missing"):
                module._bind_entry()
    finally:
        sys.modules["pysaiyanweboo"] = saved_entry
        module._bound = saved_bound


def test_the_bottom_sheet_is_a_button_and_a_modal_dialog_that_closes_without_a_script():
    """🪟 sheet_html (#269 15): a button with aria-haspopup/aria-controls, a <dialog> named by its heading, ✖️ in a method=dialog form."""
    html = overlaylib.sheet_html('<p>Share <b>now</b></p>', id="share", title="Share <it>", open_label="📤 Share", close_label="閉じる")
    assert html == ('<button type="button" class="ui-button ui-sheet-open" data-ui-sheet-open="share" commandfor="share" command="show-modal" aria-haspopup="dialog" aria-controls="share">📤 Share</button>'
                    '<dialog class="ui-sheet" id="share" aria-labelledby="share-title" data-ui-sheet closedby="any"><div class="ui-sheet-head">'
                    '<h2 class="ui-sheet-title" id="share-title">Share &lt;it&gt;</h2><form method="dialog">'
                    '<button type="submit" class="ui-sheet-close" value="close" aria-label="閉じる" title="閉じる">✖️</button></form></div>'
                    '<div class="ui-sheet-body"><p>Share <b>now</b></p></div></dialog>')
    plain = overlaylib.sheet_html("", id="s", title="T")
    assert ">Open</button>" in plain and 'aria-label="Close" title="Close">✖️' in plain and '<div class="ui-sheet-body"></div>' in plain
    parts = componentslib.component_parts("sheet", "<p>x</p>", id="s", title="T")
    assert parts["css"] == sourceslib.css_source("shared.css") + sourceslib.css_source("sheet.css") and parts["js"] == sourceslib.js_source("sheet.js") and parts["js"].rstrip().endswith("bindSheets();\n}")
    assert "inset:auto 0 0 0" in parts["css"] and "min-width:44px;min-height:44px" in parts["css"] and ":hover" not in parts["css"]


def test_the_hint_opens_on_interest_and_on_click():
    """💡 Interest and native show are independent; explicit hide works even in Manual mode."""
    html = overlaylib.hint_html("送料 <無料>", id="ship", aria_label="送料について")
    assert html == ('<button type="button" class="ui-button ui-hint-open" interestfor="ship" popovertarget="ship" '
                    'popovertargetaction="show" aria-label="送料について" aria-describedby="ship-text">？</button>'
                    '<div class="ui-hint" id="ship" popover="hint" role="group" aria-label="送料について">'
                    '<span id="ship-text">送料 &lt;無料&gt;</span><button type="button" class="ui-button" popovertarget="ship" '
                    'popovertargetaction="hide" aria-label="Close" title="Close">✖️</button></div>')
    escaped = overlaylib.hint_html('<x>', id="h", aria_label='"<y>"', label='<z>', close_label='"<close>"')
    assert 'aria-label="&quot;&lt;y&gt;&quot;"' in escaped and '&lt;z&gt;</button>' in escaped
    assert 'aria-label="&quot;&lt;close&gt;&quot;" title="&quot;&lt;close&gt;&quot;"' in escaped
    for kwargs in ({"text": " "}, {"aria_label": ""}, {"label": None}, {"close_label": ""}):
        with pytest.raises(ValueError, match="a hint's"):
            overlaylib.hint_html(kwargs.pop("text", "x"), id="h", aria_label=kwargs.pop("aria_label", "y"), **kwargs)
    with pytest.raises(ValueError, match="element id"):
        overlaylib.hint_html("x", id="1bad", aria_label="y")

@pytest.mark.parametrize("args,kwargs,word", [
    ((None,), {}, "trusted HTML"), (("",), {"title": " "}, "title is"), (("",), {"title": 1}, "title is"),
    (("",), {"open_label": ""}, "open_label is"), (("",), {"close_label": None}, "close_label is"), (("",), {"id": "1x"}, "element id"),
])
def test_the_bottom_sheet_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        overlaylib.sheet_html(*args, **{"id": "s", "title": "T", **kwargs})

def test_one_look_for_hidden_words_the_focus_ring_and_a_tools_headings():
    """🎨 Looks several components share are written once, in shared.css: text that is read but not drawn (.ui-visually-hidden), the
    keyboard focus ring, and the sub-headings of a tool panel (.ui-tool). A component whose markup stands on them lists shared.css first,
    so component_parts() still gives a page without the bundle everything it needs; a sheet keeps only a ring that differs on purpose."""
    import inspect
    shared = sourceslib.css_source("shared.css")
    assert ".ui-visually-hidden{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}" in shared
    assert ":focus-visible{outline:2px solid var(--ui-accent);outline-offset:2px}" in shared and ".ui-tool h3{margin:24px 0 8px}" in shared
    assert sourceslib.bundled_css().count(shared) == 1 and shared not in themelib.core_css()          # 📦 once in the bundle; the small core stays small
    for name, text in sourceslib._CSS.items():
        if name == "shared.css":
            continue
        rules = re.findall(r"([^{}@]+)\{([^{}]*)\}", re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}", "", text))   # what always applies
        for selector, body in rules:
            assert not (selector.strip().endswith(":focus-visible") and body in ("outline:2px solid var(--ui-accent);outline-offset:2px",
                                                                               "outline:2px solid var(--ui-accent)")), (name, selector)
            assert not selector.strip().endswith(" h3") or body != "margin:24px 0 8px", (name, selector)
    for name, part in componentslib.COMPONENTS.items():
        builder = inspect.getsource(studio.imagestudio_html if part["html"] == "imagestudio_html" else round_face.gaze_avatar_html if part["html"] == "gaze_avatar_html" else journal.journal_html if part["html"] == "journal_html" else chatlib.chat_html if part["html"] == "chat_html" else quizlib.quiz_html if part["html"] == "quiz_html" else showcaselib.showcase_html if part["html"] == "showcase_html" else coordlib.coordinates_html if part["html"] == "coordinates_html" else doorlib.door_html if part["html"] == "door_html" else doorlib.source_panel_html if part["html"] == "source_panel_html" else pylab.pylab_html if part["html"] == "pylab_html" else chromelib.chrome_html if part["html"] == "chrome_html" else pagelib.tabs_html if part["html"] == "tabs_html" else viewslib.views_html if part["html"] == "views_html" else runbooklib.steps_html if part["html"] == "steps_html" else getattr(toolslib, part["html"]) if hasattr(toolslib, part["html"]) else getattr(controlslib, part["html"]) if hasattr(controlslib, part["html"]) else getattr(studylib, part["html"]) if hasattr(studylib, part["html"]) else getattr(overlaylib, part["html"]) if hasattr(overlaylib, part["html"]) else getattr(themelib, part["html"]) if hasattr(themelib, part["html"]) else getattr(formslib, part["html"]) if hasattr(formslib, part["html"]) else getattr(partslib, part["html"]) if hasattr(partslib, part["html"]) else getattr(diagnosticslib, part["html"]) if hasattr(diagnosticslib, part["html"]) else getattr(giflib, part["html"]) if hasattr(giflib, part["html"]) else getattr(sitelib, part["html"]) if hasattr(sitelib, part["html"]) else getattr(ui, part["html"]))   # 🖌️ #717 🙂 #711 Phase 3 🧾💬❓🎨 #711 Phase 4
        if "ui-visually-hidden" in builder or "ui-tool " in builder:
            assert part["css"][:1] == ("shared.css",), name


def test_one_name_for_each_page_from_one_definition():
    """🏷 A page's names come from one definition: every component page that carries a heading has a COMPONENTS title, its <title>
    holds it and its heading is it (name_overlay, emoji and marks aside), and a host's document_title renames both at once. A page named three ways — the 🧰 card 🎨 ブラウザ道具, the tab
    ブラウザツール and the heading 画像ツール — is caught twice; a site's prefix in the <title> is fine."""
    for name, part in componentslib.COMPONENTS.items():
        try:
            page = componentslib.component_document(name)
        except (TypeError, ValueError):                                      # a part that needs its data is no page of its own
            continue
        if re.search(r"<h[12]\b", page):
            assert part.get("title") and guidelib.name_overlay(part["title"], page) == [], name
            assert guidelib.name_overlay("🧪 別の名前", componentslib.component_document(name, document_title="🧪 別の名前")) == [], name   # a host names it once
    three = "<title>Ironmate — ブラウザツール</title><main><h1>画像ツール</h1></main>"
    assert guidelib.name_overlay("🎨 ブラウザ道具", three) == ["🏷 <title>「Ironmate — ブラウザツール」≠「🎨 ブラウザ道具」",
                                                         "🏷 見出し「画像ツール」≠「🎨 ブラウザ道具」"]
    assert guidelib.name_overlay("ブラウザツール", three.replace("画像ツール", "🧰 ブラウザ・ツール")) == []
    assert guidelib.name_overlay("x", "<h2>x</h2>") == ["🏷 <title>「」≠「x」"]
    assert guidelib.name_overlay("x", "<title>x</title><section class=\"ui-panel ui-tool\"><h2>y</h2><h2>z</h2></section>") == ["🏷 見出し「y」≠「x」"]
    assert guidelib.name_overlay("x", "<title>x</title><dialog><h2>help</h2></dialog>") == []           # a section's heading is not the page's


def test_the_guide_model_places_every_guide_the_same_way():
    """🧱 guide_model: the guide's own icon, title, description and badges, the tabs in the guide's order (🧩 · 🔬 · 🎞, then the rest;
    labels only; 🧩 there even when the spec has none) with 🧩's sections 📥 取得 · ▶️ 実行 then the spec's own (titles only), what stands
    below them, and nothing that stood above them but the badges; guide_site sorts the tabs and 🧩's blocks the same way."""
    tab = lambda label: {"label": label, "blocks": [{"type": "text", "text": f"{label} の中身"}]}
    spec = {"schema": pagelib.PAGE_SCHEMA, "title": "W 利用ガイド", "description": "説明。", "blocks": [
        {"type": "text", "text": "上に置いた段落"}, {"type": "badges", "items": ["🐍 3.12+"]},
        {"type": "tabs", "id": "guide", "tabs": [tab("▶️ はじめに"), tab("🎞 GIF デモ"), tab("🔬 検証ガイド"), tab("📚 機能全一覧")]},
        {"type": "section", "title": "🔗 リンク", "blocks": [{"type": "links", "items": [{"label": "📖 README", "href": "https://example.com/"}]}]}]}
    model = guidelib.guide_model(spec, "example/w")
    labels = re.findall(r'<label class="ui-tab"[^>]*>([^<]+)</label>', model)
    assert labels == ["📚 機能全一覧", "🔬 検証ガイド", "🎞 GIF デモ", "▶️ はじめに"] and "の中身" not in model and "上に置いた段落" not in model
    main = model[model.index('<main class="ui-page">'):]
    assert main.index('class="ui-title"') < main.index("ui-muted") < main.index("ui-badges") < main.index("ui-tabs") < main.index("🔗 リンク")
    assert "data-ui-back" in model and '<html lang="ja"' in model and "data-ui-back" not in guidelib.guide_model(spec)
    assert sorted(spec["blocks"][2]["tabs"], key=guidelib._guide_rank) == [spec["blocks"][2]["tabs"][i] for i in (3, 2, 1, 0)]
    heads = lambda page: re.findall(r'<section class="ui-panel"><h2>([^<]+)</h2>', page[:page.index("🔗 リンク")])
    assert heads(model) == ["📥 取得", "▶️ 実行"]                                  # 🧩 opens with them even when the spec lacks them
    part = lambda title: {"type": "section", "title": title, "blocks": [{"type": "text", "text": f"{title} の中身"}]}
    own = [{"type": "image", "src": "a.png", "alt": "図"}, part("🐍 Python から呼ぶ"), part("▶️ 実行"), part("🧭 ほか")]
    spec["blocks"][2]["tabs"] = [{"label": "🧩 機能一覧", "blocks": own}, tab("🎞 GIF デモ")]
    assert heads(guidelib.guide_model(spec)) == ["📥 取得", "▶️ 実行", "🐍 Python から呼ぶ", "🧭 ほか"]
    assert sorted(own, key=guidelib._guide_rank) == [own[i] for i in (2, 0, 1, 3)]          # guide_site: ▶️ first, the rest in their order
    spec["blocks"][2]["tabs"] = [tab("🚀 使い方"), tab("🎞 GIF デモ")]
    assert re.findall(r'<label class="ui-tab"[^>]*>([^<]+)</label>', guidelib.guide_model(spec)) == ["🧩 機能一覧", "🎞 GIF デモ", "🚀 使い方"]
    plain = {"schema": pagelib.PAGE_SCHEMA, "title": "W", "blocks": [{"type": "text", "text": "本文"}, {"type": "badges", "items": ["🐍"]}]}
    assert re.search(r"ui-badges.*本文", guidelib.guide_model(plain), re.S)                 # no guide tabs: its blocks stay, the badges first
    with pytest.raises(ValueError, match="pswb-page/1"):
        guidelib.guide_model({"schema": "x", "blocks": []})


def test_a_guide_speaks_what_it_says_of_itself_not_its_tables():
    """🌐 The chrome speaks the language of the page's name and description (what the board reads), not of a table of English
    docstrings in its 機能全一覧, so a Japanese guide stays Japanese however large its English reference grows."""
    rows = [[f"🔧 thing_{i}()", "Return the thing with a rather long English explanation of what it does."] for i in range(40)]
    spec = {"schema": pagelib.PAGE_SCHEMA, "title": "W 利用ガイド", "description": "道具の使い方。", "blocks": [
        {"type": "table", "headers": ["name", "doc"], "rows": rows}]}
    assert '<html lang="ja"' in pagelib.add_back_nav(pagelib.page_document(spec), "example/w", chrome=True)
    english = {**spec, "title": "W guide", "description": "How to use it."}
    assert '<html lang="en"' in pagelib.add_back_nav(pagelib.page_document(english), "example/w", chrome=True)


def test_the_overlay_reads_two_frames_part_by_part():
    """🧪 page_overlay's comparison (no browser): 🌐 the language, 🧱 the order, 🏷 each part's words, 📐 each box within 8 px — whole
    above the open tab and for the fixed foot, by its left and right edges below it — and a <title> that holds the heading. Shifts of
    A×10^-N px (random A and N) are no shift; 9 px is; each red box is drawn where the 実物 has the part."""
    rng = random.Random(8)
    slot = lambda key, name, box: {"key": key, "name": name, "box": [*box, key == "foot"]}
    frame = lambda *slots, lang="ja", title="W 利用ガイド", panel=320: {"lang": lang, "title": title, "panel": panel, "slots": list(slots)}
    model = frame(slot("header", "", (0, 0, 1280, 48)), slot("heading", "W 利用ガイド", (176, 160, 928, 48)),
                  slot("tab", "🧩 機能一覧", (176, 280, 115, 40)), slot("section.ui-panel", "🔗 リンク", (176, 400, 928, 96)),
                  slot("foot", "📌 W", (0, 752, 1280, 48)))
    nudge = lambda box: [v + rng.randint(1, 9) * 10 ** -rng.randint(1, 3) * rng.choice((-1, 1)) for v in box[:4]] + box[4:]
    same = {**model, "slots": [{**s, "box": nudge(s["box"])} for s in model["slots"]]}
    assert guidelib._overlay_compare(model, same)[0] == [] and not any(bad for _, bad in guidelib._overlay_compare(model, same)[1])
    below = {**model, "slots": [*model["slots"][:3], {**model["slots"][3], "box": [176, 4000, 928, 640, False]}, model["slots"][4]]}
    said, marks = guidelib._overlay_compare(model, below)
    assert said == [] and marks[3] == [[176, 4000, 928, 640, False], False]       # below the open tab: drawn where the 実物 has it
    off = frame(slot("header", "", (0, 0, 1280, 48)), slot("badges", "#🐍", (176, 120, 928, 32)), slot("heading", "W 利用ガイド", (176, 169, 928, 48)),
                slot("tab", "🧩 Features", (176, 280, 115, 40)), slot("section.ui-panel", "🔗 リンク", (185, 900, 928, 96)),
                slot("foot", "📌 W", (0, 752, 1280, 48)), lang="en", title="W")
    said, marks = guidelib._overlay_compare(model, off)
    assert said == ["🌐 言語 型 ja · 実物 en",
                    "🧱 並び 型 header › heading › tab › section.ui-panel › foot · 実物 header › badges › heading › tab › section.ui-panel › foot",
                    "📐 heading W 利用ガイド 型 [176, 160, 928, 48] · 実物 [176, 169, 928, 48]",
                    "🏷 tab 型「🧩 機能一覧」· 実物「🧩 Features」",
                    "📐 section.ui-panel 🔗 リンク 型 [176, 400, 928, 96] · 実物 [185, 900, 928, 96]",
                    "🏷 <title>「W」≠「W 利用ガイド」"]
    assert [bad for _, bad in marks] == [False, True, True, True, False, True]     # the 型's five, then the 実物's own badges
    assert guidelib._overlay_compare(model, frame(*model["slots"][:4]))[1][4] == [model["slots"][4]["box"], True]   # a part the 実物 lacks


def test_the_overlay_needs_a_folder_and_reports_or_stops(tmp_path):
    """🧪 --overlay with --page and --site: it needs --output-dir; report says where the 型 and the guide part and exits 0, strict exits 1."""
    spec = tmp_path / "guide.page.json"
    spec.write_text(json.dumps({"schema": pagelib.PAGE_SCHEMA, "title": "W", "blocks": []}), encoding="utf-8")
    with pytest.raises(SystemExit) as stop, contextlib.redirect_stderr(io.StringIO()) as err:
        ui.main(["--page", str(spec), "--site", str(tmp_path / "site"), "--overlay", "report"])
    assert stop.value.code == 2 and "--overlay needs --output-dir" in err.getvalue()

    def lay(found):
        def site(*args, overlay=None, **kwargs):
            Path(overlay).mkdir(parents=True, exist_ok=True)
            (Path(overlay) / "overlay.md").write_text("## 🧪\n\n" + "".join(f"- {line}\n" for line in found), encoding="utf-8")
            return [Path(overlay) / "overlay.md"]
        return site
    argv = ["--page", str(spec), "--site", str(tmp_path / "site"), "--output-dir", str(tmp_path / "ov"), "--overlay"]
    for found, mode, code in (([], "strict", 0), (["360px 🌐 言語 型 ja · 実物 en"], "report", 0), (["360px 🌐 言語 型 ja · 実物 en"], "strict", 1)):
        with mock.patch.object(guidelib, "guide_site", lay(found)), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            assert ui.main([*argv, mode]) == code
        assert ("🌐 言語 型 ja · 実物 en" in err.getvalue()) == bool(found)
    gone = mock.patch.object(guidelib, "page_overlay", side_effect=ModuleNotFoundError("No module named 'playwright'"))
    with gone:                                                                # ⚠️ not laid at all is a finding: strict stops on it
        written = guidelib.guide_site(spec, tmp_path / "site", root=tmp_path, features=["-"], overlay=tmp_path / "none")
    assert written[-1] == tmp_path / "none/overlay.md" and (tmp_path / "site/index.html").is_file()
    assert "- ⚠️ 重ねられない: ModuleNotFoundError: No module named 'playwright'\n" in written[-1].read_text(encoding="utf-8")


@pytest.mark.parametrize("nested, override, cli", [(True, False, False), (False, True, False), (True, False, True)])
def test_the_guide_overlay_keeps_the_published_root_and_entry(tmp_path, nested, override, cli):
    """guide_dir/--guide-dir keep the public root, and the model imports the same hosted runbook modules as the actual guide."""
    spec = tmp_path / "guide.page.json"
    spec.write_text(json.dumps({"schema": pagelib.PAGE_SCHEMA, "title": "W", "blocks": [
        {"type": "runbook", "id": "check", "books": [{"label": "Python", "runbook": {"key": "check", "steps": [
            {"id": "version", "title": "Version", "command": "python --version"}]}}]}]}), encoding="utf-8")
    public = tmp_path / "public root"
    site = public if nested else public / "nested guide"
    (tmp_path / "evidence").mkdir()
    with mock.patch.object(guidelib, "page_overlay", return_value=[]) as overlay:
        if cli:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                assert ui.main(["--page", str(spec), "--site", str(site), "--guide-dir", "nested guide", "--features", "-",
                                "--hosted-modules", "--overlay", "strict", "--output-dir", str(tmp_path / "evidence")]) == 0
        else:
            guidelib.guide_site(spec, site, root=tmp_path, features=["-"], dir="nested guide" if nested else "", hosted_modules=True,
                          overlay=tmp_path / "evidence", **({"overlay_root": public} if override else {}))
    assert overlay.call_args.args[1] == public / "nested guide" / "index.html"
    assert overlay.call_args.kwargs["site_root"] == public
    assert overlay.call_args.kwargs["pictures"] == tmp_path / "evidence"
    assert overlay.call_args.args[1].is_file()
    for html in (overlay.call_args.args[0], overlay.call_args.args[1].read_text(encoding="utf-8")):
        assert 'import {bindCopy} from "./vendor/pswb/js/ui.js";' in html
        assert 'import {mount} from "./vendor/pswb/js/records.js";' in html
        assert sourceslib.js_source("records.js") not in html
    for name in ("ui.js", "records.js"):
        assert (public / "nested guide" / "vendor/pswb/js" / name).is_file()


def test_the_overlay_rejects_an_ambiguous_or_outside_asset_root_before_launching(tmp_path):
    """Invalid roots are caller errors even without the optional browser packages; never serve a sibling document as the site."""
    root = tmp_path / "site"
    root.mkdir()
    outside = tmp_path / "outside.html"
    outside.write_text("<html></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="site_root requires actual to be a Path"):
        guidelib.page_overlay("<html></html>", "<html></html>", site_root=root)
    with pytest.raises(ValueError, match="actual must be inside site_root"):
        guidelib.page_overlay("<html></html>", outside, site_root=root)


def test_guide_model_output_keeps_effective_features_tabs_and_runbook_without_a_browser(tmp_path, monkeypatch):
    """The saved model and published spec share the effective guide while the authored source stays unchanged."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/ci.yml").write_text("name: CI\n", encoding="utf-8")
    module = tmp_path / "widget.py"
    module.write_text('def greet():\n    """Say hello."""\n', encoding="utf-8")
    spec = {"schema": pagelib.PAGE_SCHEMA, "title": "Widget 利用ガイド", "blocks": [
        {"type": "tabs", "id": "guide", "tabs": [
            {"label": "🧩 機能一覧", "blocks": [
                {"type": "section", "title": title, "blocks": [{"type": "text", "text": "説明。"}]}
                for title in ("▶️ 実行", "📥 取得")]},
            {"label": "その他", "blocks": [{"type": "text", "text": "説明。"}]}]},
        {"type": "runbook", "id": "check", "books": [{"label": "Shell", "runbook": {"key": "check", "steps": [
            {"id": "once", "title": "Run once", "command": "printf x >> runs.txt; printf once", "run": True}]}}]}]}
    source = tmp_path / "guide.page.json"
    original = json.dumps(spec, ensure_ascii=False)
    source.write_text(original, encoding="utf-8")
    public, model = tmp_path / "public root", tmp_path / "reference/model.html"
    argv = ["--page", str(source), "--site", str(public), "--guide-dir", "nested guide", "--features", str(module),
            "--repository", "example/widget", "--hosted-modules", "--model-output", str(model)]
    with mock.patch.object(guidelib, "page_overlay", side_effect=AssertionError("generation must not open a browser")), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert ui.main(argv) == 0
    saved = model.read_text(encoding="utf-8")
    assert all(word in saved for word in ("widget.py", "🔬 検証ガイド", "🎞 GIF デモ", "📥 取得", "▶️ 実行", "once"))
    assert 'import {mount} from "./vendor/pswb/js/records.js";' in saved
    assert (tmp_path / "runs.txt").read_text() == "x"
    built = public / "nested guide"
    published = json.loads((built / "guide.page.json").read_text(encoding="utf-8"))
    assert source.read_text(encoding="utf-8") == original
    assert saved == guidelib.guide_model(published, "example/widget", module_base="./vendor/pswb")
    assert saved != guidelib.guide_model(spec, "example/widget", module_base="./vendor/pswb")
    assert not list(public.rglob("overlay*")) and not (built / "model.html").exists()


@pytest.mark.parametrize("mode, findings, code", [("strict", [], 0), ("strict", ["late asset failure"], 1),
                                                 ("report", ["late asset failure"], 0)])
def test_saved_model_overlay_reads_the_finished_tree_once_without_rebuilding(tmp_path, mode, findings, code):
    public, site = tmp_path / "public root", tmp_path / "public root/nested guide"
    site.mkdir(parents=True)
    asset = public / "shared/late.js"
    asset.parent.mkdir()
    asset.write_text('throw new Error("changed by later build");', encoding="utf-8")
    actual = site / "index.html"
    actual.write_text('<title>Changed</title><script src="../shared/late.js"></script>', encoding="utf-8")
    (site / "guide.page.json").write_text('{"title": "Changed along with HTML"}', encoding="utf-8")
    model, evidence = tmp_path / "reference.html", tmp_path / "evidence"
    model.write_text("<title>Original</title><main><h1>Original</h1></main>", encoding="utf-8")
    before = {p.relative_to(public): p.read_bytes() for p in public.rglob("*") if p.is_file()}

    def compare(expected, page, *, site_root, pictures):
        assert expected == model.read_text(encoding="utf-8") and "Original" in expected
        assert page == actual and site_root == public
        assert "../shared/late.js" in page.read_text(encoding="utf-8")
        assert 'changed by later build' in asset.read_text(encoding="utf-8")
        Path(pictures, "overlay-360.png").write_bytes(b"test evidence")
        return findings

    with mock.patch.object(guidelib, "guide_site", side_effect=AssertionError("must not rebuild")), \
            mock.patch.object(guidelib, "guide_model", side_effect=AssertionError("must not reset the model")), \
            mock.patch.object(runbooklib, "run_steps", side_effect=AssertionError("must not rerun runbook")), \
            mock.patch.object(guidelib, "page_overlay", side_effect=compare) as overlay, \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert ui.main(["--overlay-model", str(model), "--site", str(site), "--overlay-root", str(public),
                        "--overlay", mode, "--output-dir", str(evidence)]) == code
    assert overlay.call_count == 1
    assert before == {p.relative_to(public): p.read_bytes() for p in public.rglob("*") if p.is_file()}
    report = (evidence / "overlay.md").read_text(encoding="utf-8")
    assert report.startswith("## 🧪 型 × 実物: Original\n")
    assert ("✅ 重なる" in report) == (not findings)
    for finding in findings:
        assert "- " + finding in report
    assert (evidence / "overlay-360.png").exists() and not list(public.rglob("overlay*"))


@pytest.mark.parametrize("mode, code", [("strict", 1), ("report", 0)])
def test_saved_model_overlay_records_unavailable_tooling(tmp_path, mode, code):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<title>W</title>", encoding="utf-8")
    model, evidence = tmp_path / "model.html", tmp_path / "evidence"
    model.write_text("<title>W</title>", encoding="utf-8")
    with mock.patch.object(guidelib, "page_overlay", side_effect=ModuleNotFoundError("No module named 'playwright'")), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert ui.main(["--overlay-model", str(model), "--site", str(site), "--overlay", mode,
                        "--output-dir", str(evidence)]) == code
    assert "- ⚠️ 重ねられない: ModuleNotFoundError: No module named 'playwright'" in (evidence / "overlay.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("case", ["model-output-alone", "overlay-alone", "missing-mode", "missing-output", "page", "features",
                                  "parts", "extra-argument", "outside-guide", "model-in-site", "output-in-site", "empty-model",
                                  "missing-model", "missing-index"])
def test_saved_model_overlay_rejects_incomplete_or_conflicting_requests(tmp_path, case):
    public = tmp_path / "site"
    public.mkdir()
    index = public / "index.html"
    index.write_text("<title>W</title>", encoding="utf-8")
    model = tmp_path / "model.html"
    model.write_text("<title>W</title>", encoding="utf-8")
    argv = ["--overlay-model", str(model), "--site", str(public), "--overlay", "strict", "--output-dir", str(tmp_path / "evidence")]
    if case == "model-output-alone":
        argv = ["--model-output", str(model)]
    elif case == "overlay-alone":
        argv = ["--site", str(public), "--overlay", "strict"]
    elif case == "missing-mode":
        del argv[4:6]
    elif case == "missing-output":
        del argv[6:8]
    elif case in ("page", "features"):
        argv += ["--" + case, "source"]
    elif case == "parts":
        argv += ["--parts"]
    elif case == "extra-argument":
        argv += ["unexpected"]
    elif case == "outside-guide":
        argv += ["--guide-dir", "../elsewhere"]
    elif case == "model-in-site":
        argv[1] = str(index)
    elif case == "output-in-site":
        argv[-1] = str(public / "evidence")
    elif case == "empty-model":
        model.write_text(" ", encoding="utf-8")
    elif case == "missing-model":
        model.unlink()
    else:
        index.unlink()
    with mock.patch.object(guidelib, "page_overlay", side_effect=AssertionError("invalid request must not launch a browser")), \
            contextlib.redirect_stderr(io.StringIO()), pytest.raises(SystemExit) as error:
        ui.main(argv)
    assert error.value.code == 2
    assert not (tmp_path / "evidence").exists()


@pytest.mark.parametrize("wrong_root", [False, True])
def test_guide_model_output_cannot_overwrite_the_public_page(tmp_path, wrong_root):
    source = tmp_path / "guide.page.json"
    source.write_text('{"schema": "pswb-page/1", "title": "W", "blocks": []}', encoding="utf-8")
    site = tmp_path / "site"
    with pytest.raises(ValueError, match="site must be inside overlay_root" if wrong_root else "model_output must be outside"):
        guidelib.guide_site(source, site, features=["-"], model_output=site / "index.html",
                      **({"overlay_root": tmp_path / "wrong-public-root"} if wrong_root else {}))
    assert not site.exists()


def test_one_way_to_copy_and_one_way_to_ask():
    """🔗 Every module that copies text carries ui.js's own copyText (its fallback for plain http and old WebViews), and nothing else
    writes text to the clipboard; nothing asks with the browser's confirm(), alert() or prompt(): a task asks with confirm.js's
    askConfirm (the shared sheet), carried by the modules that ask. One source each (_js_take), right after a module's first comment."""
    copy, ask = sourceslib._js_take("ui.js", "copyText"), sourceslib._js_take("confirm.js", "askConfirm")
    assert copy.startswith("async function copyText(") and ask.startswith("function askConfirm(") and ask.endswith("\n}\n")
    for name, source in sourceslib._JS.items():
        writes = source.count("navigator.clipboard.writeText(")
        assert writes == (1 if "async function copyText(" in source else 0), name
        assert not re.search(r"(?<![\w.$])(?:window\.)?(?:confirm|alert|prompt)\(", source), name
    for name in ("chat.js", "coordinates.js", "imagestudio.js"):
        assert copy in sourceslib._JS[name] and sourceslib._JS[name].startswith("/*"), name
    assert {name for name, source in sourceslib._JS.items() if "function askConfirm(" in source} == {"confirm.js", "imagestudio.js"}
    with pytest.raises(KeyError):
        sourceslib._js_take("ui.js", "noSuchThing")
    written = (ROOT / "pswlib/sources.py").read_text(encoding="utf-8")      # 🔗 the lines several modules share (_JS_LINES): written once,
    for part, lines in sourceslib._JS_LINES.items():                                # carried by every module that uses them, right after its comment
        carriers = {name for name, source in sourceslib._JS.items() if lines in source}
        assert written.count(lines) == 1 and len(carriers) >= 2, (part, carriers)
        top = len(copy) + len(ask) + sum(map(len, sourceslib._JS_LINES.values()))   # nothing of the module's own comes before them
        assert all(sourceslib._JS[name].index(lines) <= sourceslib._JS[name].index("*/") + 3 + top for name in carriers), part
    assert sourceslib._JS_LINES["pyStrip"].startswith("export const pyStrip=")
    assert sum(source.count('new RegExp("^["+SPACE+"]+|["+SPACE+"]+$","g")') for source in sourceslib._JS_LINES.values()) == 1   # one Python strip


def test_one_way_to_keep_in_this_browser(tmp_path):
    """💾 ui.js's keeper is the one door to this browser's storage: every module that keeps something (🎨 💻⇄📱 🌱 📝 📓 📍 🧪 💬, the
    shell's cache that a world and the chrome share, ⚙️ 📜) carries its lines once, and no other line names localStorage. Off,
    throwing or full storage keeps nothing and throws nothing; null lets a value go ("" is a value: a cleared draft stays cleared)."""
    take = sourceslib._js_take("ui.js", "keeper")
    assert take.startswith("function keeper(key){")
    keeps = {name for name, source in sourceslib._JS.items() if "function keeper(" in source}
    assert keeps == {"ui.js", "theme.js", "records.js", "journal.js", "coordinates.js", "chrome.js", "chat.js"}
    for name, source in sourceslib._JS.items():
        assert source.count("localStorage") == source.count("function keeper("), name
        assert name == "ui.js" or name not in keeps or take in source, name
    assert chromelib.shell_js().count("function keeper(") == 1 and "localStorage" not in chromelib.shell_js().replace(take, "")
    if not node26():
        return
    script = tmp_path / "keeper.mjs"
    script.write_text(take + r"""
const out=[],box=(get,set)=>{const m=new Map();return{getItem:k=>{get?.();return m.has(k)?m.get(k):null},setItem:(k,v)=>{set?.();m.set(k,String(v))},removeItem:k=>m.delete(k)}};
const run=storage=>{Object.defineProperty(globalThis,"localStorage",{configurable:true,get:()=>{if(storage==="throws")throw new Error("off");return storage}});
 const[read,write]=keeper("k");out.push([write("a"),read(),write(""),read(),write("b"),write(null),read()])};
run(undefined);run("throws");run(box(null,()=>{throw new Error("QuotaExceededError")}));run(box(()=>{throw new Error("blocked")}));run(box());
process.stdout.write(JSON.stringify(out));
""", encoding="utf-8")
    done = subprocess.run([node26(), str(script)], capture_output=True, text=True, timeout=60, check=True)
    off = [False, None, False, None, False, False, None]
    assert json.loads(done.stdout) == [off, off, [False, None, False, None, False, True, None],
                                       [True, None, True, None, True, True, None], [True, "a", True, "", True, True, None]]


def test_one_way_to_bind_once(tmp_path):
    """🔗 ui.js's once(kind, el) is the one guard against binding an element twice: 📋 🎠 🧾 🪟 ✅ 🎛️ 📜 🔀 📓 and records.js's fresh
    carry its lines, no module keeps a WeakSet of its own, and the registry is one per page, so two copies of a module bind once."""
    take = sourceslib._js_take("ui.js", "once")
    assert take.startswith("function once(kind,el){")
    holds = {name for name, source in sourceslib._JS.items() if "function once(" in source}
    assert holds == {"ui.js", "records.js", "journal.js", "carousel.js", "rows.js", "sheet.js", "confirm.js", "coachmark.js", "compare.js", "controls.js", "scroll.js",
                     "switch.js", "file-capacity.js", "chrome.js", "input.js"}
    replay = {name for name, source in sourceslib._JS.items() if re.search(r"Symbol\.for\(['\"]pswb\.historyReplay['\"]\)", source)}
    assert replay == {"input.js", "chrome.js"}  # exact producer and existing clipboard-history consumer, not another bind registry
    for name, source in sourceslib._JS.items():
        assert source.count("new WeakSet()") == source.count("function once("), name
        assert source.count('Symbol.for("pysaiyanweboo.once")') == source.count("function once("), name
        assert source.count("Symbol.for(") == source.count("function once(") + (name in replay), name
        assert name == "ui.js" or name not in holds or take in source, name
    if not node26():
        return
    script = tmp_path / "once.mjs"
    script.write_text(f"const a=(()=>{{{take}return once}})(),b=(()=>{{{take}return once}})(),x={{}},y={{}};\n"
                      "process.stdout.write(JSON.stringify([a('sheet',x),a('sheet',x),b('sheet',x),a('rows',x),b('sheet',y),a('sheet',y)]));\n",
                      encoding="utf-8")
    done = subprocess.run([node26(), str(script)], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(done.stdout) == [True, False, False, True, True, False]       # a second copy (b) knows what the first bound


def test_a_part_of_several_modules_is_one_script_node_reads(tmp_path):
    """🔗 A part whose modules are joined (showcase: ui.js and records.js) declares each helper once: a later module's copy of a helper an
    earlier one declares (keeper in ui.js and records.js) is dropped, the same lines, and every joined part reads as a module in Node."""
    take = sourceslib._js_take("ui.js", "keeper")
    joined = componentslib._js_join([sourceslib.js_source("ui.js"), sourceslib.js_source("records.js")])
    records = sourceslib.js_source("records.js").replace(take, "", 1).replace(sourceslib._js_take("ui.js", "once"), "", 1)      # 💾 keeper and 🔗 once: ui.js's
    assert joined.count("function keeper(") == joined.count("function once(") == 1 and joined == sourceslib.js_source("ui.js") + records
    assert componentslib._js_join(["function a(){}\n", "function a(){}\nfunction b(){}\n"]) == "function a(){}\nfunction b(){}\n"
    assert componentslib._js_join(["function a(){}\n", "function a(){ }\n"]) == "function a(){}\nfunction a(){ }\n"   # not the same lines: kept (and Node says so)
    if not node26():
        return
    for name, part in componentslib.COMPONENTS.items():
        if len(part["js"]) > 1:
            module = tmp_path / f"{name}.mjs"
            module.write_text(componentslib._js_join([sourceslib.js_source(n) for n in part["js"]]), encoding="utf-8")
            done = subprocess.run([node26(), "--check", str(module)], capture_output=True, text=True, timeout=60)
            assert done.returncode == 0, (name, done.stderr[-400:])


def test_one_way_to_say_narrow():
    """📐 Every part changes its layout at one of three widths: 📱 600px (a phone), 💻 960px (a tablet), 🖥 1200px (a desktop), all
    multiples of 8. A rule for the narrow side reads (max-width:N) and one for the wide side its other half, not all and (max-width:N),
    so the two never meet or miss at a pixel; a script asks matchMedia the same words."""
    # 📦 #710: the browser JS/CSS data moved to pswlib/assets is read too
    written = (ROOT / "pysaiyanweboo.py").read_text(encoding="utf-8") + "".join(
        path.read_text(encoding="utf-8") for path in sorted((ROOT / "pswlib" / "assets").iterdir()))
    widths = re.findall(r"(?:@media|matchMedia\(['\"])[^{'\"]*?\((?:max|min)-width:[^)]*\)[^{'\"]*", written)
    assert len(widths) >= 20
    for query in widths:
        assert "min-width" not in query, query
        assert {int(n) for n in re.findall(r"max-width:(\d+)px\)", query)} <= {600, 960, 1200} and not re.search(r"max-width:[\d.]+(?:rem|em)", query), query
    css = sourceslib.bundled_css()
    assert "@media(max-width:600px){.ui-page{padding:.75rem}" in css and "@media not all and (max-width:960px){.ui-rail{display:flex}" in css

def test_confirm_is_a_button_and_a_sheet_with_confirm_and_cancel():
    """✅ confirm_html (#269 投稿 2-06): a button opens sheet_html; confirm and cancel are method=dialog buttons (no swipe); text is escaped."""
    html = overlaylib.confirm_html(id="wipe", title="削除しますか <x>", message="元に戻せません <b>", open_label="削除 <y>",
                           confirm_label="削除する", cancel_label="やめる")
    assert html.startswith('<div class="ui-confirm" data-ui-confirm="wipe">') and html.endswith("</div>")
    inner = overlaylib.sheet_html(
        '<p class="ui-confirm-message">元に戻せません &lt;b&gt;</p>'
        '<form method="dialog" class="ui-confirm-actions">'
        '<button type="submit" class="ui-button" value="confirm" data-ui-confirm-act="ok">削除する</button>'
        '<button type="submit" class="ui-button" value="cancel" data-ui-confirm-act="cancel">やめる</button></form>',
        id="wipe", title="削除しますか <x>", open_label="削除 <y>", close_label="やめる")
    assert html == f'<div class="ui-confirm" data-ui-confirm="wipe">{inner}</div>'
    assert "swipe" not in html.lower()
    plain = overlaylib.confirm_html(id="c", title="T", message="M", open_label="Go")
    assert 'value="confirm" data-ui-confirm-act="ok">確定</button>' in plain
    assert 'value="cancel" data-ui-confirm-act="cancel">やめる</button>' in plain
    base = {"id": "c", "title": "T", "message": "M", "open_label": "Go"}
    for kwargs in ({"title": " "}, {"message": ""}, {"open_label": "\t"}, {"confirm_label": ""}, {"cancel_label": " "}, {"id": "a b"},
                   {"title": 1}, {"message": None}):
        with pytest.raises(ValueError):
            overlaylib.confirm_html(**{**base, **kwargs})
    parts = componentslib.component_parts("confirm", id="c", title="T", message="M", open_label="Go")
    assert parts["css"] == sourceslib.css_source("shared.css") + sourceslib.css_source("sheet.css") + sourceslib.css_source("confirm.css")
    assert parts["js"] == sourceslib.js_source("sheet.js") + sourceslib.js_source("confirm.js").replace(sourceslib._js_take("ui.js", "once"), "", 1)   # once: sheet.js's
    sheet, module = sourceslib.css_source("confirm.css"), sourceslib.js_source("confirm.js")
    assert sheet in sourceslib.bundled_css() and "#" not in sheet and "animation" not in sheet and "transition" not in sheet and ":hover" not in sheet
    assert "min-width:44px;min-height:44px" in sheet
    assert "export function bindConfirm(" in module and "ui-confirm" in module and 'returnValue==="confirm"' in module
    assert 'once("confirm",box)' in module and "WeakSet" not in module.replace(sourceslib._js_take("ui.js", "once"), "")   # 🔗 ui.js's once, no guard of its own
    assert module.rstrip().endswith("bindConfirm();")
    assert "innerHTML" not in module
    assert componentslib.COMPONENTS["confirm"] == {"html": "confirm_html", "css": ("shared.css", "sheet.css", "confirm.css"), "js": ("sheet.js", "confirm.js")}



def test_light_dismiss_and_contrast_colour_are_progressive_enhancement():
    """🪟🎨 A modal sheet (and confirm, and askConfirm's sheet) carries closedby="any" so the browser light-dismisses it; a coachmark
    card and the 💬 chat sheet stand beside the page, so they do not. Opening a sheet clears returnValue (sheet.js), so Esc or the
    backdrop after a "confirm" close cannot report "confirm" again. Accent/danger-backed labels and pressed/primary buttons keep
    their theme text colour as the fallback and take contrast-color() of the background inside @supports where it is known. The sheet
    opener (so confirm's too) also carries commandfor/command="show-modal", so a browser that knows invoker commands opens it with
    no script; data-ui-sheet-open stays as sheet.js's fallback, and a coachmark (show(), never modal) carries no invoker."""
    assert 'data-ui-sheet closedby="any"' in overlaylib.sheet_html("", id="s", title="T")
    assert 'data-ui-sheet closedby="any"' in overlaylib.confirm_html(id="c", title="T", message="M", open_label="Go")
    assert "closedby" not in overlaylib.coachmark_html("#save", "保存", id="c1", title="保存")
    assert 'data-ui-sheet-open="s" commandfor="s" command="show-modal"' in overlaylib.sheet_html("", id="s", title="T")
    assert 'data-ui-sheet-open="c" commandfor="c" command="show-modal"' in overlaylib.confirm_html(id="c", title="T", message="M", open_label="Go")
    assert "commandfor" not in overlaylib.coachmark_html("#save", "保存", id="c1", title="保存")
    sheet_js, confirm_js = sourceslib.js_source("sheet.js"), sourceslib.js_source("confirm.js")
    assert 'dialog.returnValue="";dialog.showModal()' in sheet_js and 'event.newState==="open"&&dialog.open' in sheet_js
    # The click fires before the invoker command: sheet.js binds (returnValue reset) and lets the command open, never opening twice.
    assert '"commandForElement" in button&&button.commandForElement===dialog' in sheet_js and "bindSheet(dialog);return" in sheet_js
    assert 'dialog.setAttribute("closedby","any")' in confirm_js
    for name, selector, ground in (
            ("keyboard.css", ".ui-keyboard-key[aria-pressed=true]", "--ui-accent"),
            ("params.css", ".ui-params-choices .ui-button[aria-pressed=true]", "--ui-accent"),
            ("count-badge.css", ".ui-count-badge-count", "--ui-danger"),
            ("imagestudio.css", ".ui-is-layers button[aria-pressed=true]", "--ui-accent"),
            ("chrome.css", ".ui-world-panel>button[aria-pressed=true]", "--ui-accent"),
            ("studio-pages.css", ".primary", "--ui-accent")):
        css = sourceslib.css_source(name)
        fallback = css.index(selector)                       # the theme colour first, contrast-color() only inside @supports
        assert css.index("@supports(color:contrast-color(red))") > fallback, name
        assert f"color:contrast-color(var({ground}))" in css, name
    badge = sourceslib.css_source("count-badge.css")
    assert badge.index("contrast-color") < badge.index("@media(forced-colors:active)")   # Mark/Canvas still wins there
    showcase = showcaselib.showcase_css(SHOWCASE)
    assert "color:var(--ui-bg)}@supports(color:contrast-color(red))" in showcase

def test_coachmark_lights_one_target_with_the_sheet_and_the_pager():
    """🔦 coachmark_html (はじめての案内): the card is the bottom sheet's markup (_sheet_dialog), n/m is pager_html's dots, the ring and
    the dim are one box with no pointer; OK on the last step, 次へ (and an optional skip) before it; dim=False is a static 💡 hotspot that
    opens only when pressed. Text is escaped; nothing transitions, animates or needs a hover."""
    html = overlaylib.coachmark_html("#save <x>", "保存 <b>", id="c1", title="保存 <t>", step=2, steps=3, skip_label="スキップ <s>")
    pager = controlslib.pager_html(3, variant="dots", index=1, label="保存 <t>", id="c1-steps",
                          words={"first": "最初", "prev": "前へ", "next": "次へ", "last": "最後", "page": "ステップ"})
    body = ('<p class="ui-coach-text">保存 &lt;b&gt;</p>' + pager + '<form method="dialog" class="ui-coach-actions">'
            '<button type="submit" class="ui-button" value="skip">スキップ &lt;s&gt;</button>'
            '<button type="submit" class="ui-button ui-coach-go" value="next" autofocus>次へ</button></form>')
    assert html == ('<div class="ui-coach" data-ui-coach data-ui-coach-target="#save &lt;x&gt;" data-ui-coach-step="2" data-ui-coach-steps="3" '
                    'data-ui-coach-dim="on" data-ui-coach-open><div class="ui-coach-ring" data-ui-coach-ring hidden></div>'
                    + overlaylib._sheet_dialog(body, "c1", "保存 &lt;t&gt;", 'aria-label="閉じる" title="閉じる"') + "</div>")
    last = overlaylib.coachmark_html("#a", "T", id="c", title="T", step=3, steps=3, skip_label="スキップ", ok_label="わかった")
    assert 'value="ok" autofocus>わかった</button>' in last and 'value="skip"' not in last and "3/3" in last
    one = overlaylib.coachmark_html("#a", "T", id="c", title="T")
    assert "data-ui-pager" not in one and 'value="ok" autofocus>OK</button>' in one and "data-ui-coach-open" in one and "data-ui-coach-spot" not in one
    assert "data-ui-coach-open" not in overlaylib.coachmark_html("#a", "T", id="c", title="T", open=False)
    spot = overlaylib.coachmark_html("#a", "T", id="c", title="ヒント", dim=False)
    assert ('<button type="button" class="ui-coach-spot" data-ui-coach-spot aria-haspopup="dialog" aria-controls="c" aria-label="ヒント" '
            'title="ヒント" hidden>💡</button>') in spot and 'data-ui-coach-dim="off"' in spot and "data-ui-coach-open" not in spot
    base = {"target": "#a", "text": "T", "id": "c", "title": "T"}
    for kwargs in ({"target": " "}, {"text": ""}, {"title": None}, {"ok_label": ""}, {"next_label": 1}, {"close_label": "\t"},
                   {"skip_label": " "}, {"skip_label": 1}, {"step": 0}, {"step": 2}, {"steps": 1.0}, {"step": True}, {"dim": 1},
                   {"open": "yes"}, {"dim": False, "open": True}, {"id": "a b"}):
        with pytest.raises(ValueError):
            overlaylib.coachmark_html(**{**base, **kwargs})
    steps = [{"target": "#a", "title": "A", "text": "a"}, {"target": "#b", "title": "B", "text": "b"}]
    tour = overlaylib.tour_html(steps, id="intro")
    assert tour == ('<div class="ui-tour" id="intro" data-ui-tour data-ui-tour-open>'
                    + overlaylib.coachmark_html("#a", "a", id="intro-1", title="A", step=1, steps=2, open=False, skip_label="スキップ")
                    + overlaylib.coachmark_html("#b", "b", id="intro-2", title="B", step=2, steps=2, open=False, skip_label="スキップ") + "</div>")
    assert "data-ui-tour-open" not in overlaylib.tour_html(tuple(steps), id="intro", open=False)
    assert 'value="skip"' not in overlaylib.tour_html(steps, id="intro", skip_label=None)
    for bad in ([], "abc", {"target": "#a"}, None, [{"target": "#a", "title": "A"}], [["#a", "A", "a"]]):
        with pytest.raises(ValueError):
            overlaylib.tour_html(bad, id="intro")
    for kwargs in ({"open": 1}, {"id": "1x"}):
        with pytest.raises(ValueError):
            overlaylib.tour_html(steps, **{"id": "intro", **kwargs})
    sheet, module = sourceslib.css_source("coachmark.css"), sourceslib.js_source("coachmark.js")
    assert sheet in sourceslib.bundled_css() and "pointer-events:none" in sheet and "min-width:44px;min-height:44px" in sheet
    for word in ("transition", "animation", "opacity", "transform", ":hover", "@keyframes"):
        assert word not in sheet and word not in module, word
    assert 'once("coachmark",box)' in module and 'once("tour",tour)' in module and "WeakSet" not in module.replace(sourceslib._js_take("ui.js", "once"), "")
    assert "try{el=document.querySelector(box.dataset.uiCoachTarget)}catch{return null}" in module   # a refused selector stops only its own coachmark
    assert "r.width>0&&r.height>0" in module and "export function coachSpotAt(r)" in module and module.count("document.querySelector(box.dataset.uiCoachTarget)") == 1
    assert ".show()" in module and "showModal" not in module and 'behavior:"instant"' in module and "innerHTML" not in module
    assert module.rstrip().endswith("bindCoachmarks();bindTours();\n}")
    for name in ("coachmark", "tour"):
        assert componentslib.COMPONENTS[name] == {"html": f"{name}_html", "css": ("shared.css", "sheet.css", "pager.css", "coachmark.css"), "js": ("coachmark.js",)}


def test_opt_in_chrome_help_reuses_sheet_and_tour_openers():
    steps = [{"target": "#save", "title": "保存", "text": "保存する"}]
    hint = overlaylib.tour_html(steps, id="hint", open=False, chrome_help=True)
    assert 'data-ui-tour-start="hint"' in hint
    assert 'aria-controls="hint" data-chrome-help="hint"' in hint
    assert 'data-ui-tour-open' not in hint
    assert '💡 ヒント' in hint
    inline = overlaylib.tour_html(steps, id="inline", open=False, open_label="案内")
    assert 'data-ui-tour-start="inline"' in inline and "data-chrome-help" not in inline
    manual = overlaylib.sheet_html(pagelib.page_fragment([{"type": "image", "src": "manual.gif", "alt": "操作手順"}]),
                           id="manual", title="操作手順", open_label="📖 マニュアル", chrome_help=True)
    assert 'data-ui-sheet-open="manual"' in manual and 'data-chrome-help="manual"' in manual
    assert '<img src="manual.gif" alt="操作手順" loading="lazy" decoding="async">' in manual
    assert "data-chrome-help" not in overlaylib.sheet_html("", id="plain", title="Plain")
    for kwargs in ({"chrome_help": True}, {"open": False, "chrome_help": 1},
                   {"open": False, "open_label": ""}):
        with pytest.raises(ValueError):
            overlaylib.tour_html(steps, id="bad", **kwargs)
    with pytest.raises(ValueError):
        overlaylib.sheet_html("", id="bad", title="Bad", chrome_help=1)
    chrome = chromelib.chrome_html()                                                  # ❓ manuals and 💡 hints: side menus of their own, hidden until a view has one
    side = chrome[chrome.index('<div class="ui-world-side">'):]
    assert side.index('data-menu="help"') < side.index('data-menu="hint"') < side.index('data-menu="more"')
    assert '<details class="ui-world-menu" name="tools-chrome-menus" data-menu="help" hidden><summary aria-label="使い方" title="使い方" data-t="help">❓</summary>' in side
    assert '<details class="ui-world-menu" name="tools-chrome-menus" data-menu="hint" hidden><summary aria-label="ヒント" title="ヒント" data-t="hint">💡</summary>' in side
    for emoji in ("❓", "💡"):
        with pytest.raises(ValueError):
            chromelib.chrome_html({"tools": {emoji: {"href": "#x"}}})


def test_compare_slider_is_two_images_and_a_native_range():
    """🔀 compare_slider_html: the after image, the before image over it cut at value percent, a still line and two tags, and a native range
    (0 to 100, step 1) named by the label with both shares in aria-valuetext. Image sources are checked as carousel_html's are (_door_href);
    text is escaped; 50 needs no style attribute. No transition, animation or hover."""
    before, after = {"src": "b.png", "alt": "前 <b>"}, {"src": "https://example.test/a.png?x=1&y=2", "alt": "後"}
    html = controlslib.compare_slider_html(before, after, label="比較 <i>", value=30, words={"before": "加工前", "after": "加工後"}, id="cmp")
    assert html == ('<figure class="ui-compare" role="group" aria-label="比較 &lt;i&gt;" data-ui-compare style="--ui-compare:30" id="cmp">'
                    '<div class="ui-compare-frame"><img class="ui-compare-after" src="https://example.test/a.png?x=1&amp;y=2" alt="後">'
                    '<img class="ui-compare-before" src="b.png" alt="前 &lt;b&gt;"><span class="ui-compare-line" aria-hidden="true"></span>'
                    '<span class="ui-compare-tag" data-ui-compare-side="before" aria-hidden="true">加工前</span>'
                    '<span class="ui-compare-tag" data-ui-compare-side="after" aria-hidden="true">加工後</span></div>'
                    '<input class="ui-compare-range" type="range" min="0" max="100" step="1" value="30" aria-label="比較 &lt;i&gt;" '
                    'aria-valuetext="加工前 30% · 加工後 70%" data-ui-compare-range data-ui-compare-before="加工前" data-ui-compare-after="加工後"></figure>')
    plain = controlslib.compare_slider_html(before, after, label="x")
    assert "style=" not in plain and 'value="50"' in plain and 'aria-valuetext="Before 50% · After 50%"' in plain and " id=" not in plain
    assert 'value="0"' in controlslib.compare_slider_html(before, after, label="x", value=0) and "After 0%" in controlslib.compare_slider_html(before, after, label="x", value=100)
    for kwargs in ({"label": " "}, {"label": None}, {"value": 101}, {"value": -1}, {"value": 50.0}, {"value": True}, {"words": {"before": ""}},
                   {"words": {"left": "L"}}, {"id": "a b"}):
        with pytest.raises(ValueError):
            controlslib.compare_slider_html(before, after, **{"label": "x", **kwargs})
    for bad in (None, {"src": "a.png"}, {"src": "a.png", "alt": 1}, {"src": "javascript:alert(1)", "alt": "x"}, {"src": "//evil.test/a.png", "alt": "x"},
                {"src": "a.png", "alt": "x", "caption": "c"}):
        with pytest.raises(ValueError):
            controlslib.compare_slider_html(bad, after, label="x")
        with pytest.raises(ValueError):
            controlslib.compare_slider_html(before, bad, label="x")
    sheet, module = sourceslib.css_source("compare.css"), sourceslib.js_source("compare.js")
    assert sheet in sourceslib.bundled_css() and "clip-path:inset(0 calc(100% - var(--ui-compare) * 1%) 0 0)" in sheet and ".ui-compare{--ui-compare:50;" in sheet and "min-height:44px" in sheet
    for word in ("transition", "animation", ":hover", "@keyframes", "wave"):
        assert word not in sheet and word not in module, word
    assert 'once("compare",box)' in module and "WeakSet" not in module.replace(sourceslib._js_take("ui.js", "once"), "") and "innerHTML" not in module
    assert "export function setCompare(" in module and "ui-compare" in module and module.rstrip().endswith("bindCompare();")
    assert componentslib.COMPONENTS["compare-slider"] == {"html": "compare_slider_html", "css": ("compare.css",), "js": ("compare.js",)}


def test_the_capture_overlay_shows_live_step_time_detection_progress_seed_and_a_grid():
    """🎬 capture_overlay_html (#269): ● LIVE, "Step n/m · m:ss.t", the detection state, 🙈 Hide (Alt+H), progress n/m, 🎲 seed, 2x2 images."""
    bar = ('<div class="ui-capture-bar"><span class="ui-capture-live" data-ui-capture-live{live}>● LIVE</span>'
           '<span class="ui-capture-status" role="status">Step <b data-ui-capture-step>{step}</b> · <b data-ui-capture-elapsed>{clock}</b></span>'
           '<span class="ui-capture-detect" data-ui-capture-detect data-state="{state}">{shown}</span>'
           '<button type="button" class="ui-button ui-capture-hide" data-ui-capture-hide aria-keyshortcuts="Alt+H">🙈 Hide</button></div>')
    assert overlaylib.capture_overlay_html(seed=False) == (
        '<aside class="ui-capture" id="capture" aria-label="Capture" data-ui-capture>'
        + bar.format(live="", step="0/1", clock="0:00.0", state="waiting", shown="⏳ 待機中")
        + controlslib.progress_html("Progress", id="capture-progress", value=0, maximum=1) + "</aside>")
    html = overlaylib.capture_overlay_html(id="cap", step=2, steps=5, elapsed_ms=65432, detection="found", live=False, maximum=7, label='録画 "1"',
                                   images=[("a.png", "Phone <1>"), ("data:image/png;base64,iVBO=", "PC")])
    assert html == (
        '<aside class="ui-capture" id="cap" aria-label="録画 &quot;1&quot;" data-ui-capture>'
        + bar.format(live=" hidden", step="2/5", clock="1:05.4", state="found", shown="🎯 要素を検出")
        + controlslib.progress_html("Progress", id="cap-progress", value=2, maximum=5) + partslib.seed_dial_html(maximum=7)
        + '<div class="ui-capture-grid"><figure class="ui-capture-cell"><img src="a.png" alt="Phone &lt;1&gt;"><figcaption>Phone &lt;1&gt;</figcaption></figure>'
        '<figure class="ui-capture-cell"><img src="data:image/png;base64,iVBO=" alt="PC"><figcaption>PC</figcaption></figure></div></aside>')
    assert partslib.seed_dial_html() in overlaylib.capture_overlay_html()
    assert "ui-tag" not in overlaylib.capture_overlay_html()                     # ● LIVE is its own badge: no theme's tag glyphs ("#", "[ ]")
    four = overlaylib.capture_overlay_html(step=1, images=[[f"{n}.png", str(n)] for n in range(4)], detection="missing")
    assert four.count('<figure class="ui-capture-cell">') == 4 and 'data-state="missing">⚠️ 未検出<' in four and ">1/1<" in four
    assert overlaylib.CAPTURE_DETECTION == {"waiting": "⏳ 待機中", "found": "🎯 要素を検出", "missing": "⚠️ 未検出"}


@pytest.mark.parametrize("kwargs", [
    {"steps": 0}, {"steps": 1.0}, {"steps": True}, {"step": -1}, {"step": 2}, {"step": 1.0}, {"step": "1"}, {"detection": "seen"},
    {"live": 1}, {"seed": None}, {"label": " "}, {"label": 3}, {"images": "a.png"}, {"images": [("a.png", "x")] * 5},
    {"images": ["a.png"]}, {"images": [("a.png",)]}, {"images": [("a.png", " ")]}, {"images": [("a.png", 1)]},
    {"images": [("javascript:alert(1)", "x")]}, {"images": [("data:text/html;base64,PGI+", "x")]},
    {"images": [("data:image/png;base64,iVBO= x", "x")]}, {"images": [(1, "x")]}, {"elapsed_ms": -1}, {"elapsed_ms": 1.5},
    {"maximum": 0}, {"id": "a b"},
])
def test_the_capture_overlay_refuses(kwargs):
    with pytest.raises(ValueError):
        overlaylib.capture_overlay_html(**kwargs)


@pytest.mark.parametrize("kwargs", [{"steps": 0}, {"step": 2}, {"step": 3, "steps": 2}, {"step": -1, "steps": 0}])
def test_the_capture_overlay_names_a_step_out_of_range(kwargs):
    with pytest.raises(ValueError, match=re.escape("a capture step is an integer from 0 to steps (steps >= 1)")):
        overlaylib.capture_overlay_html(**kwargs)


def test_capture_time_is_minutes_seconds_and_tenths_in_python_and_javascript():
    """⏱ capture_elapsed and capture.js's captureElapsed write m:ss.t alike (tenths cut, not rounded) and refuse what is not a whole ms count."""
    cases = [0, 99, 100, 999, 1000, 59999, 60000, 65432, 600000, 3599999, 3600000]
    want = ["0:00.0", "0:00.0", "0:00.1", "0:00.9", "0:01.0", "0:59.9", "1:00.0", "1:05.4", "10:00.0", "59:59.9", "60:00.0"]
    assert [overlaylib.capture_elapsed(ms) for ms in cases] == want
    for bad in (-1, 1.0, True, "5", None):
        with pytest.raises(ValueError):
            overlaylib.capture_elapsed(bad)
    if not node26():
        pytest.skip("Node 26+ not available")
    script = ("import {captureElapsed, CAPTURE_DETECTION} from './js/capture.js';const cases=JSON.parse(process.argv[2]);"
              "const refused=[-1,1.5,'5',null,true].map(v=>{try{captureElapsed(v);return false}catch{return true}});"
              "console.log(JSON.stringify({clock:cases.map(captureElapsed),refused,states:CAPTURE_DETECTION}))")
    got = json.loads(node_js(script, json.dumps(cases)).stdout)
    assert got == {"clock": want, "refused": [True] * 5, "states": overlaylib.CAPTURE_DETECTION}


def test_the_capture_overlay_is_a_component_and_a_page():
    """🎬 COMPONENTS["capture-overlay"]: busy.css (the progress bar) and capture.css, theme.js (bindSeed) and capture.js, both bound on load."""
    assert componentslib.COMPONENTS["capture-overlay"] == {"html": "capture_overlay_html", "css": ("busy.css", "capture.css"),
                                                "js": ("theme.js", "capture.js"), "mount": "bindSeed(); bindCapture();"}
    parts = componentslib.component_parts("capture-overlay", step=1, steps=3)
    assert parts == {"html": overlaylib.capture_overlay_html(step=1, steps=3), "css": sourceslib.css_source("busy.css") + sourceslib.css_source("capture.css"),
                     "js": sourceslib.js_source("theme.js") + sourceslib.js_source("capture.js") + "\nbindSeed(); bindCapture();\n"}
    page = overlaylib.capture_overlay_document("<h1>Demo <b>page</b></h1>", title="Shoot", step=1, steps=3)
    assert page == pagelib.render_document(trusted_html='<main class="ui-page"><h1>Demo <b>page</b></h1></main>' + parts["html"]
                                      + sharedlib.module_script(parts["js"]), title="Shoot", css=sourceslib.bundled_css() + parts["css"])
    assert "<title>Capture</title>" in overlaylib.capture_overlay_document() and '<body data-ui-theme="red">' in overlaylib.capture_overlay_document(theme="red")
    with pytest.raises(ValueError):
        overlaylib.capture_overlay_document(None)
    sheet, module = sourceslib.css_source("capture.css"), sourceslib.js_source("capture.js")
    assert not re.search(r"animation|transition|@keyframes|:hover|marquee", sheet + module)               # it never moves; no hover-only path
    assert "min-height:44px;min-width:44px" in sheet and "@media not all and (max-width:600px)" in sheet
    assert "innerHTML" not in module and "export function bindCapture(" in module


def test_a_conclusion_box_has_a_title_and_a_body():
    """📌 conclusion_html (#269 投稿3-16): a bold title line and an escaped paragraph or trusted HTML, a note named by its title."""
    assert formslib.conclusion_html("Ship <it>.") == (
        '<div class="ui-conclusion" role="note" aria-label="Conclusion"><p class="ui-conclusion-title"><strong>Conclusion</strong></p>'
        '<p>Ship &lt;it&gt;.</p></div>')
    assert formslib.conclusion_html(trusted_html="<ul><li>a</li></ul>", title='まとめ "1" <b>', tone="warn") == (
        '<div class="ui-conclusion" role="note" aria-label="まとめ &quot;1&quot; &lt;b&gt;" data-ui-tone="warn">'
        '<p class="ui-conclusion-title"><strong>まとめ &quot;1&quot; &lt;b&gt;</strong></p><ul><li>a</li></ul></div>')
    parts = componentslib.component_parts("conclusion", "x")
    assert parts["css"] == sourceslib.css_source("conclusion.css") and parts["js"] == "" and "animation" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    (("t",), {"trusted_html": "<b>t</b>"}, "not both"), (("t",), {"tone": "info"}, "tone"), ((), {}, "needs text"), (("",), {"trusted_html": ""}, "needs text"),
    (("t",), {"title": ""}, "title is nonempty"), (("t",), {"title": "  "}, "title is nonempty"), (("t",), {"title": None}, "title is nonempty"),
])
def test_a_conclusion_box_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        formslib.conclusion_html(*args, **kwargs)


def test_a_chat_that_python_answers_carries_its_room_and_the_header_brings_it_only_then():
    """🐍 ``python``: the room's spec on the chat box (checked; {"url"} setup arguments, the defaults reply and hover filled in), ➤ waiting
    for Python whatever ``ready`` says, and the shared room (async-task.js) with the part — inline, or imported from ``module_base``."""
    room = {"runtime": "https://cdn.test/pyodide/", "sources": "bot.json", "module": "bot.main", "setup": ["configure", {"url": "index.json"}, 3]}
    box = chatlib.chat_html(python=room, ready=True, status="💤 🐍")
    spec = lambda markup: json.loads(html.unescape(re.search(r'data-chat-python="([^"]*)"', markup)[1]))
    assert spec(box) == {**room, "reply": "reply", "warm": "hover"} and 'data-chat-send disabled>⏳</button>' in box
    assert spec(chatlib.chat_html(python={**room, "reply": None, "warm": "now"}))["reply"] is None
    # 📦 several bundles in order: the ones rooms share, then this room's own (MAKIMONO's pythonRoom writes them in that order)
    assert spec(chatlib.chat_html(python={**room, "sources": ["python/shared.json", "chat/own.json"]}))["sources"] == ["python/shared.json", "chat/own.json"]
    for listed in ([], ["a.json", ""], ["a.json", 3], [" "]):
        with pytest.raises(ValueError):
            chatlib.chat_html(python={**room, "sources": listed})
    assert "const bundles = await Promise.all([sources].flat().map(" in sourceslib.js_source("async-task.js")
    for bad in ({**room, "runtime": "https://cdn.test/pyodide"}, {**room, "module": "a-b"}, {**room, "setup": []}, {**room, "setup": ["1x"]},
                {**room, "setup": ["f", {"url": ""}]}, {**room, "setup": ["f", {"href": "x"}]}, {**room, "reply": "a b"}, {**room, "warm": "later"},
                {**room, "pyodide": "x"}, {"runtime": "x/", "sources": "s"}, [room]):
        with pytest.raises((ValueError, TypeError)):
            chatlib.chat_html(python=bad)
    assert "data-chat-python" not in chatlib.chat_html() and 'data-chat-send>📤</button>' in chatlib.chat_html()
    part = componentslib.component_parts("chat", python=room)
    assert part["js"].startswith(sourceslib.js_source("async-task.js")) and "export function pythonRoom" in part["js"] and "pythonAnswers(chat," in part["js"]
    hosted = componentslib.component_parts("chat", python=room, module_base="./vendor/pswb")
    assert hosted["js"].startswith('import {pythonRoom} from "./vendor/pswb/js/async-task.js";\n') and "export function workerClient" not in hosted["js"]
    tool = lambda **chat: {"tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": chat}}}
    answered = componentslib.component_parts("chrome", tool(python=room))                           # 💬 the header's chat: the room only when Python answers
    assert "data-chat-python" in answered["html"] and answered["js"].startswith(sourceslib.js_source("async-task.js"))
    assert componentslib.component_parts("chrome", tool(python=room), module_base="../v")["js"].startswith('import {pythonRoom} from "../v/js/async-task.js";\n')
    plain = componentslib.component_parts("chrome", tool())
    assert "data-chat-python" not in plain["html"] and "export function pythonRoom" not in plain["js"] and plain["js"].startswith(sourceslib.js_source("chat.js"))
    with pytest.raises(ValueError):
        chromelib.chrome_html(tool(python={**room, "warm": "later"}))


def test_a_chat_among_the_chromes_emoji_brings_the_chats_sheet_and_script():
    """💬 a tool of kind ``chat``: its panel holds the shared sheet (sheet_html's dialog: the tool's emoji and name as its heading, ✖️) with
    chat_html in it (named after the chrome); the parts bring the chat's and the sheet's styles and scripts then, and only then."""
    spec = {"id": "site", "tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": {
        "placeholder": "やり方を聞く", "chips": ["/help", ["❓ 使い方", "このページの使い方は？"]], "ready": False, "status": "⏳"}}}}
    parts = componentslib.component_parts("chrome", spec)
    side = parts["html"].split('<div class="ui-world-side">', 1)[1]
    assert '<details class="ui-world-menu" name="site-chrome-menus" data-menu="chat"><summary aria-label="チャット"' in side
    assert ('<div class="ui-world-panel"><dialog class="ui-sheet" id="site-chat-sheet" aria-labelledby="site-chat-sheet-title" data-ui-sheet><div class="ui-sheet-head">'
            '<h2 class="ui-sheet-title" id="site-chat-sheet-title">💬 <span data-texts="{&quot;ja&quot;:&quot;チャット&quot;,&quot;en&quot;:&quot;Chat&quot;}">チャット</span></h2>'
            '<form method="dialog"><button type="submit" class="ui-sheet-close" value="close" data-chat-shut aria-label="閉じる" title="閉じる" data-t="close">✖️</button></form></div>'
            '<div class="ui-sheet-body"><section class="ui-chat" id="site-chat" data-ui-chat') in side
    assert overlaylib.sheet_html("<p>x</p>", id="s", title="T").endswith(
        side[side.index("<dialog"):side.index("<h2")].replace("site-chat-sheet", "s").replace("data-ui-sheet>", 'data-ui-sheet closedby="any">') +
        '<h2 class="ui-sheet-title" id="s-title">T</h2><form method="dialog"><button type="submit" class="ui-sheet-close" value="close" '
        'aria-label="Close" title="Close">✖️</button></form></div><div class="ui-sheet-body"><p>x</p></div></dialog>')   # one dialog, two users; only the always-modal sheet light-dismisses
    assert '<h2 class="ui-sheet-title" id="tools-chat-sheet-title">🗨 Talk</h2>' in chromelib.chrome_html({"tools": {"🗨": {"label": "Talk", "chat": {}}}})   # one name: just said
    assert 'placeholder="やり方を聞く"' in side and 'data-chat-say="このページの使い方は？">❓ 使い方</button>' in side
    assert 'data-chat-send disabled>⏳</button>' in side and '<p class="ui-muted" role="status" data-chat-status>⏳</p>' in side
    assert sourceslib.css_source("chat.css") + sourceslib.css_source("busy.css") + sourceslib.css_source("shared.css") + sourceslib.css_source("sheet.css") in parts["css"] and "globalThis.pswbChat=" in parts["js"]
    assert componentslib._js_join([sourceslib.js_source("chat.js") + "\n", sourceslib.js_source("sheet.js") + "\n", sourceslib.js_source("chrome.js")]) in parts["js"] and parts["js"].rstrip().endswith("bindChrome();")
    assert parts["js"].count("function keeper(") == 1                  # 💾 chat.js and chrome.js both keep: ui.js's keeper is said once
    assert parts["js"].count("async function copyText(") == 1
    plain = componentslib.component_parts("chrome", {"tools": {"🗼": {"body": "x"}}})
    assert ".ui-chat-log" not in plain["css"].replace("[data-menu=chat] .ui-chat-log", "") and "pswbChat" not in plain["js"]
    assert ".ui-sheet{" not in plain["css"] and "bindSheets" not in plain["js"]
    # 📱 a modal sheet on a phone, shown beside the page from 960px: the scroll lock and the Tab trap are a modal sheet's only
    assert "wide.matches?sheet.show():sheet.showModal()" in parts["js"] and 'if(event.key!=="Tab"||!dialog.matches(":modal"))return' in parts["js"]
    assert "body:has(.ui-sheet:modal){overflow:hidden}" in parts["css"] and ".ui-chrome [data-menu=chat] .ui-world-panel{display:contents}" in parts["css"]
    assert chromelib.chrome_validate({"tools": {"💬": {"chat": {}}}})["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": []}
    # ⏳ the chat's emoji wears the status line's first sign, and status(text, part) puts a gauge under the line
    assert "summary[data-mark]:not([data-mark=''])::after{content:attr(data-mark)" in parts["css"] and ".ui-progress-bar{" in parts["css"] and ".ui-chat-progress" not in parts["css"]   # (the shared progress bar)
    assert "talk.firstElementChild.dataset.mark=" in parts["js"] and 'chat.status=(text,part)=>' in parts["js"]
    assert 'className:"ui-progress-bar"' in parts["js"] and componentslib.component_parts("chat")["css"] == sourceslib.css_source("chat.css") + sourceslib.css_source("busy.css")
    # 📐 a bubble's table wraps its cells (no sideways scroll), and 🔥 あとで speak {ja, en} and sit beside 😀＋ (#761)
    assert "white-space:nowrap" not in sourceslib.css_source("chat.css") and ".ui-chat-msg :is(td,th){overflow-wrap:anywhere" in sourceslib.css_source("chat.css")
    assert 'yes={ja:"🔥 温める",en:"🔥 Warm up"},no={ja:"あとで",en:"Later"}' in parts["js"] and 'node.querySelector("[data-chat-reactions]").prepend(row)' in parts["js"]


def test_the_chromes_chat_takes_keep_and_keeps_under_the_chrome_id_and_chat():
    """💾 a tool of kind ``chat`` with ``keep``: the chat in the shared sheet is chat_html(keep=True), its box id ``<chrome id>-chat``, so chat.js keeps
    the conversation under ui-chat:<chrome id>-chat (keeper); without keep (or keep false) the chat is as before."""
    chat = lambda **more: {"tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": more}}}
    for spec_id, box in ((None, "tools-chat"), ("tools", "tools-chat"), ("site", "site-chat")):
        spec = chat(keep=True)
        if spec_id:
            spec["id"] = spec_id
        checked = chromelib.chrome_validate(spec)
        assert checked["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": [], "keep": True}
        html = componentslib.component_parts("chrome", spec)["html"]
        assert chatlib.chat_html(chat_id=box, placeholder="💬", keep=True) in html and chatlib.chat_html(chat_id=box, placeholder="💬") not in html   # the placeholder is the emoji
        assert f'<section class="ui-chat" id="{box}" data-ui-chat ' in html and 'data-chat-keep' in html and html.count('data-chat-export=') == 2
    assert chromelib.chrome_validate(chat(keep=False))["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": []}
    assert chromelib.chrome_validate(chat())["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": []}
    assert "data-chat-keep" not in componentslib.component_parts("chrome", chat(keep=False))["html"]
    assert 'keeper("ui-chat:"+box.id)' in sourceslib.js_source("chat.js")
    assert chatlib.chat_html(chat_id="tools-chat", placeholder="💬", keep=True) in chromelib.chrome_html(chat(keep=True))


def test_header_chat_id_is_independent_of_the_shared_chrome():
    # The same header identity keeps language/favorites site-wide. The chat has its own identity.
    for chat_id in ("front-chat", "workbench-chat"):
        spec = {"tools": {"💬": {"chat": {"chat_id": chat_id, "keep": True}}}}
        checked = chromelib.chrome_validate(spec)
        assert checked["tools"]["💬"]["chat"]["chat_id"] == chat_id
        assert chromelib.chrome_validate(checked) == checked
        markup = chromelib.chrome_html(spec)
        assert 'id="tools-chrome" data-ui-chrome' in markup
        assert chatlib.chat_html(chat_id=chat_id, placeholder="💬", keep=True) in markup
        assert f'id="{chat_id}-sheet" aria-labelledby="{chat_id}-sheet-title"' in markup
        assert 'id="tools-chat"' not in markup
    assert set(chromelib.chrome_validate({"tools": {"🗺": {"body": "a"}, "🧪": {"body": "b"}}})["tools"]) == {"🗺", "🧪"}


def test_the_chrome_takes_actions_and_rows_for_settings_and_this_screen():
    """💾 one emoji, the choices in its panel: a row is a link or an action the page answers; ⚙️ and ⋯ take the page's rows too."""
    spec = {"id": "studio", "tools": {"💾": {"label": "保存", "label_en": "Save", "links": [{"label": "🖼 PNG <1x>", "key": "png"}, {"label": "📦 JSON", "key": "json"}, {"label": "Docs", "href": "./docs/"}]}},
            "settings": [{"label": "📱 スマホ版", "href": "./phone/"}], "screen": [{"label": "📋 シェルフ", "key": "shelf"}]}
    checked = chromelib.chrome_validate(spec)
    assert checked["tools"]["💾"]["links"] == [{"label": "🖼 PNG <1x>", "key": "png"}, {"label": "📦 JSON", "key": "json"}, {"label": "Docs", "href": "./docs/"}]
    assert (checked["settings"], checked["screen"]) == ([{"label": "📱 スマホ版", "href": "./phone/"}], [{"label": "📋 シェルフ", "key": "shelf"}])
    html = chromelib.chrome_html(spec)
    shown = re.sub(r"<template\b.*?</template>", "", html, flags=re.S)        # 💻 ⇄ 📱 waits in a template for a view that has the switch
    assert re.findall(r'<button type="button" data-chrome-action="([a-z]+)">([^<]*)</button>', shown) == [("png", "🖼 PNG &lt;1x&gt;"), ("json", "📦 JSON"), ("shelf", "📋 シェルフ")]
    module = sourceslib.js_source("chrome.js")                                    # 🔘 an action row is a <button>, never a link to "#" dressed as one
    assert 'role="button"' not in html and "'role','button'" not in module and "href='#'" not in module
    assert not re.search(r'href="#"[^>]*role="button"', chromelib.chrome_html({"id": "every", "page_formats": ["markdown", "html", "json"], **spec}))
    assert not re.search(r'href="#"[^>]*role="button"', (ROOT / "ui.html").read_text(encoding="utf-8"))
    settings = html[html.index("⚙️"):html.index("═")]                     # the page's rows follow the chrome's own in ⚙️, and ⬆️ ⬇️ in ⋯
    assert settings.index("data-lang") < settings.index('<a href="./phone/">📱 スマホ版</a>')
    more = html[html.index("⋮"):]
    assert more.index('data-scroll="bottom"') < more.index('data-chrome-action="shelf"')
    plain = chromelib.chrome_validate({})
    assert (plain["settings"], plain["screen"]) == ([], []) and "data-chrome-action" not in re.sub(r"<template\b.*?</template>", "", chromelib.chrome_html({}), flags=re.S)
    module = sourceslib.js_source("chrome.js")                                     # the page hears the key; the chrome does nothing else with it
    assert "send(act,{key:act.dataset.chromeAction})" in module and "new win.CustomEvent('ui-chrome-action',{bubbles:true,detail})" in module


def test_the_face_can_speak_through_any_element_by_id():
    """💬 gaze_avatar_html(speaks=, lines=) (#269 idea A): the face names the element it talks through (aria-controls) and carries its lines
    as JSON; without speaks the button is unchanged. The module finds the slot by the generic [data-ui-slot], never by a bubble class."""
    plain = round_face.gaze_avatar_html()
    assert plain.startswith('<button type="button" class="ui-gaze" aria-label="Blink"><svg')
    talking = round_face.gaze_avatar_html(label="Ren", speaks="say", lines=['Hi "you" <b>', "こんにちは"])
    assert talking.startswith('<button type="button" class="ui-gaze" aria-label="Ren" aria-controls="say" data-ui-gaze-speaks="say"'
                              ' data-ui-gaze-lines="[&quot;Hi \\&quot;you\\&quot; &lt;b&gt;&quot;, &quot;こんにちは&quot;]"><svg')
    assert talking.endswith(plain[plain.index("><svg") + 1:])
    assert round_face.gaze_avatar_html(speaks="say").count('data-ui-gaze-lines="[]"') == 1          # page code may still make it say things
    js = sourceslib.js_source("gaze-avatar.js")
    assert "[data-ui-slot]" in js and "ui-bubble" not in js and "ui-gaze-say" in js


@pytest.mark.parametrize("kwargs,word", [
    ({"label": " "}, "nonempty text"), ({"lines": ["a"]}, "need speaks"), ({"speaks": "s", "lines": "ab"}, "list of nonempty"), ({"speaks": "s", "lines": [" "]}, "list of nonempty"),
    ({"speaks": "s", "lines": [1]}, "list of nonempty"), ({"speaks": "1s"}, "element id"),
])
def test_the_speaking_face_refuses(kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        round_face.gaze_avatar_html(**kwargs)


def test_the_chrome_hands_toon_to_a_host_and_keeps_json_without_one():
    """📜 🧾 JSON becomes 📜 TOON only when a host claims the ui-toon event (its Pyodide room runs Ironmate's dump_toon / parse_toon);
    PySaiyanWeBoo carries no TOON grammar of its own, and an unclaimed ask keeps the JSON save and load."""
    script = componentslib.component_parts("chrome", {})["js"]
    assert "new CustomEvent('ui-toon',{cancelable:true,detail:{op,input,resolve,reject}})" in script
    assert "out('toon',await toonAsk('dump',made),'text/plain;charset=utf-8')}catch{out('json'" in script
    assert "await toonAsk('parse',text)" in script and "n.data.replace('🧾 JSON','📜 TOON')" in script


def test_the_chrome_saves_this_page_from_every_header():
    """💾 is the chrome's own on every page: 📝 Markdown, 🌐 HTML and 🧾 JSON, then the page's formats. A site with a spell takes the
    JSON back in 📂, the menu beside it."""
    menu = lambda html: re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="save" hidden>.*?</details>', html, re.S)[0]
    opens = lambda html: re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="open" hidden>.*?</details>', html, re.S)[0]
    formats = lambda html: re.findall(r'data-save="([a-z]+)">([^<]+)<', menu(html))
    plain = menu(chromelib.chrome_html({}))
    assert formats(plain) == [("markdown", "📝 Markdown"), ("html", "🌐 HTML"), ("json", "🧾 JSON")]
    assert "data-save-load" not in chromelib.chrome_html({}) and plain.count("💾") == 1 and 'data-t="save"' in plain   # no state to take back
    assert '<output data-save-said aria-live="polite"></output>' in plain
    kept = chromelib.chrome_html({"spell": {"scope": "demo", "keys": ["a"]}})
    assert 'type="file" accept=".json,.toon,application/json" data-save-load ' in opens(kept) and 'data-t="save-load"' in opens(kept)
    assert 'data-save-load hidden' not in opens(kept)
    assert "data-save-load" not in menu(kept) and "📂" not in menu(kept)                 # 💾 is what goes out, and only that
    # the page's formats follow; one named as the chrome's stands in for it (and its 📂); a 💾 of links among tools is the same rows
    spec = {"spell": {"scope": "demo", "keys": ["a"]}, "save": [{"label": "🎼 MIDI", "key": "midi"}],
            "tools": {"💾": {"label": "保存", "label_en": "Save", "links": [{"label": "📦 JSON <own>", "key": "json"}]}}}
    own = chromelib.chrome_html(spec)
    assert formats(own) == [("markdown", "📝 Markdown"), ("html", "🌐 HTML")] and "data-save-load" not in own
    assert re.findall(r'data-chrome-action="([a-z]+)">([^<]*)<', menu(own)) == [("midi", "🎼 MIDI"), ("json", "📦 JSON &lt;own&gt;")]
    assert own.count("💾") == 1 and 'data-menu="tool"' not in own                      # one 💾, not two
    assert ".ui-world-rows li[hidden]{display:none}" in componentslib.component_parts("chrome", {})["css"]   # the chrome's row a page's own key stands in for is gone, not only marked
    other = chromelib.chrome_html({"tools": {"💾": {"label": "記録", "label_en": "Log", "body": "a page may mean something else by it"}}})
    assert other.count("💾") == 2 and 'data-menu="tool"' in other                       # not a list of formats: it stays the page's
    # a view of a screen brings its formats while it shows, and a framed page's own 💾 becomes that view's rows
    views = chromelib.chrome_html({"views": {"studio": {"save": [{"label": "🖼 PNG", "key": "png"}]}}})
    assert '<div data-chrome-slot="save"><ul class="ui-world-rows"><li><button type="button" data-chrome-action="png">🖼 PNG</button></li></ul></div>' in views
    framed = pagelib.render_document(trusted_html="<main></main>" + chromelib.chrome_rows_script(
        {"tools": {"💾": {"label": "保存", "label_en": "Save", "links": [{"label": "📽 PPTX", "key": "pptx"}]}}}), title="s")
    hosted = chromelib.chrome_hosting({}, views={"studio": framed})
    assert hosted["views"]["studio"]["save"] == [{"label": "📽 PPTX", "key": "pptx"}] and "tools" not in hosted["views"]["studio"]
    page_own = chromelib.chrome_hosting({"save": [{"label": "A", "key": "a"}]}, framed)        # the page itself: its 💾 stays among tools, and joins
    assert page_own["save"] == [{"label": "A", "key": "a"}] and re.findall(r'data-chrome-action="([a-z]+)"', menu(chromelib.chrome_html(page_own))) == ["a", "pptx"]
    for bad in ({"save": [{"label": "x"}]}, {"save": "midi"}, {"views": {"v": {"save": [{"key": "k"}]}}}):
        with pytest.raises(ValueError):
            chromelib.chrome_validate(bad)
    js = sourceslib.js_source("chrome.js")                                         # made in the page and sent nowhere
    assert "export function pageMarkdown(root)" in js and "schema:'pswb-page-save/1'" in js and "URL.createObjectURL(new Blob([text],{type}))" in js


def test_a_pages_copies_move_into_the_clip_menu():
    """📋 Copies go out too: 📋, beside 💾, holds them with what the page copied or had typed into it (🕘, newest first, by
    session_clip_save's rules) and 🧹. A text field, a link or a button marked ``data-chrome-copy`` gives its row there; ``copyText``
    says what it copied. 📤 is no button of its own: ⋯ shares, so the side is 🗒️ 📂 💾 📋 ⋯."""
    plain = chromelib.chrome_html({})
    side = plain[plain.index('<div class="ui-world-side">'):]
    clip = re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="clip" hidden>.*?</details>', side, re.S)[0]
    assert 'data-menu="share"' not in plain and "data-clip-held" not in side[:side.index('data-menu="clip"')]
    assert all(len(chromelib._CHROME_WORDS[w]) == len(chromelib.CHROME_LANGS) for w in ("clip", "pin", "print", "fullscreen", "share-native", "share-link"))
    assert side.index('data-menu="save"') < side.index('data-menu="clip"') < side.index('data-menu="more"') and "data-share-quote" not in clip
    assert '<ol class="ui-world-rows" data-clip-held></ol>' in clip and 'data-clip-clear hidden' in clip and '<output data-clip-said aria-live="polite"></output>' in clip
    assert len(chromelib._CHROME_WORDS["clip-clear"]) == len(chromelib.CHROME_LANGS)
    js = sourceslib.js_source("chrome.js")
    assert js.startswith(chromelib.shell_js()) and "function sessionClipSave(" in js
    assert f"SESSION_CLIP_MAX_ENTRIES={sourceslib.SESSION_CLIP_MAX_ENTRIES},SESSION_CLIP_MAX_CHARS={sourceslib.SESSION_CLIP_MAX_CHARS};" in js
    assert "COPIES='textarea[data-chrome-copy],pre[data-chrome-copy],a[data-chrome-copy],button[data-chrome-copy]'" in js
    assert "keeper('pswb-clip')" in js                                                                # 🕘 kept through a reload
    assert "doc.addEventListener('change',typed)" in js and "/^(off|" not in js                       # ✏️ a bare autocomplete=off is typed text, kept
    assert "/(^|\\s)(one-time-code|cc-|current-password|new-password)/i.test(f.getAttribute('autocomplete')||'')" in js   # 🔒 secrets stay out
    assert "doc.addEventListener('pswb-copied',keep)" in js and "clipMenu.hidden" not in js and "clipping" not in js   # 💾 stays put, like ⋯
    assert "saving.hidden=!hasRows(saving)&&!potential('[data-chrome-io]')" in js                       # a copy no longer keeps 💾 up
    assert 'document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))' in sourceslib._js_take("ui.js", "copyText")


def test_a_pages_own_way_in_and_out_moves_into_the_header():
    """📂 is what a page takes in, beside 💾 (what goes out). A page marks its own controls ``data-chrome-io="label"``: a file input is
    listed in 📂, any other control in 💾, and the chrome works the page's control, so the page's script does not change. The
    components that take or save files say so: 🎞 the GIF maker, 📄 the HTML import."""
    opens = lambda html: re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="open" hidden>.*?</details>', html, re.S)[0]
    plain = chromelib.chrome_html({})
    assert "<input" not in opens(plain) and 'data-t="open"' in opens(plain) and '<output data-open-said aria-live="polite"></output>' in opens(plain)
    assert plain.index('data-menu="open"') < plain.index('data-menu="save"') and plain.count("📂") == 1      # 📂 then 💾, one of each
    assert len(chromelib._CHROME_WORDS["open"]) == len(chromelib.CHROME_LANGS) == 11
    with pytest.raises(ValueError):
        chromelib.chrome_validate({"open": [{"label": "invalid"}]})               # open actions require a key or link
    js = sourceslib.js_source("chrome.js")
    assert "root.querySelectorAll('[data-chrome-io],button[data-chrome-share]:not([data-chrome-copy]),'+COPIES)" in js
    assert "src.files=given.files" in js and "src.click()" in js and "a.dataset.chromeShareAction=" in js
    assert sourceslib._js_take("ui.js", "copyText") in js
    assert "opening.hidden=!hasRows(opening)" in js and "input[type=file],.ui-world-lang select" in js
    assert "input.type='file';input.accept=src.accept" in js and "input.type='file';input.hidden=true" not in js
    css = sourceslib.css_source("chrome.css")
    assert ".ui-chrome-load>input[type=file]:not([hidden]){display:block;position:absolute;inline-size:1px;block-size:1px;" in css
    assert ".ui-chrome-load:focus-within{outline:2px solid var(--ui-accent);outline-offset:-2px}" in css
    marked = lambda html: re.findall(r'<(input|a|button)\b[^>]*data-chrome-io="([^"]+)"', html)
    assert marked(giflib.gif_maker_html()) == [("input", "🖼 画像"), ("input", "👆 ポインタ画像"), ("a", "🎞 GIF")]
    assert marked(html_import.html_import_files()["index.html"].decode("utf-8")) == [("input", "📄 HTML"), ("button", "🧾 結果 JSON")]
    # the shared parts that take or save files say so too: a records board and the Python lab
    assert marked(partslib.records_io(export_label="記録を JSON で保存", import_label="記録を読み込む")) == [("button", "記録を JSON で保存"), ("input", "記録を読み込む")]
    lab = pylab.pylab_html(**{**PYLAB, "text_label": "📜 TTL（定義）", "accept": ".ttl"})
    assert marked(lab) == [("input", "📜 TTL（定義）")]
    assert "if(src.parentElement?.closest('[hidden],[aria-hidden=\"true\"]'))continue;" in js   # one choice's input, not every choice's

def test_a_save_row_hears_what_is_shown_as_blocks():
    """🧱 A 💾 row of the page's own hears what is shown with its key: the title, the Markdown and that Markdown read into blocks of
    plain words (Python's ``markdown_blocks``, the chrome's ``markdownBlocks``), so the owner of a format only writes its format.
    The chrome makes no Office file: none of its XML is here."""
    rng = random.Random(20261209)
    numbers = [f"{rng.randint(1, 9)}e-{rng.randint(1, 9)}" for _ in range(3)]                      # A×10^-N: a cell's words pass as they are
    markdown = "\n\n".join((
        "> https://example.test/p · 2026-12-09T02:30:00.123Z", "# 巻物 & *Scroll*",
        "A **bold** word, `aˋb` and [a link](http://x/docs/x.html).  \nNext line \\*kept\\*.", "- one\n  - inner\n- [x] done", "1. first\n2. second",
        "| 名前 | 値 |\n| --- | --- |\n| a\\|b | 1 |\n| c |   |\n" + "\n".join(f"| {text} | -2.50 |" for text in numbers),
        '````python\ndef f():\n\n    return "```"\n````', "---", "## 第2節 <&> 𝄞", "tail\n# a heading right after", "| x |\n| --- |\n| y |", "![絵](p.png) [図]",
        "---\n\n📜 復活の呪文\n\n```\nく愉悒 眼遅技\n軌枢孩 績嚔惣\n```"))
    blocks = viewslib.markdown_blocks(markdown)
    assert [b["kind"] for b in blocks] == ["quote", "heading", "text", "item", "item", "item", "item", "item", "table", "code", "rule", "heading", "text", "heading",
                                           "table", "text", "rule", "text", "code"]
    assert blocks[0]["text"] == "https://example.test/p · 2026-12-09T02:30:00.123Z" and blocks[1] == {"kind": "heading", "level": 1, "text": "巻物 & Scroll"}
    assert blocks[2]["text"] == "A bold word, aˋb and a link (http://x/docs/x.html).\nNext line *kept*." and blocks[15]["text"] == "絵 [図]"
    assert blocks[4] == {"kind": "item", "depth": 1, "mark": "•", "text": "inner"} and blocks[5]["text"] == "[x] done" and blocks[7]["mark"] == "2."
    assert blocks[8]["rows"] == [["名前", "値"], ["a|b", "1"], ["c", ""], *([text, "-2.50"] for text in numbers)]
    assert blocks[9] == {"kind": "code", "lang": "python", "text": 'def f():\n\n    return "```"'} and blocks[18]["text"] == "く愉悒 眼遅技\n軌枢孩 績嚔惣"
    assert viewslib.markdown_blocks("") == [] and viewslib.markdown_blocks("a\r\nb") == [{"kind": "text", "text": "a\nb"}]
    assert viewslib.markdown_blocks("```\nopen to the end") == [{"kind": "code", "lang": "", "text": "open to the end"}]
    with pytest.raises(ValueError):
        viewslib.markdown_blocks(None)
    assert node_value('import {markdownBlocks} from "./js/chrome.js";', "data.map(markdownBlocks)", [markdown, "", "a\r\nb", "```\nopen to the end"]) == [
        blocks, [], [{"kind": "text", "text": "a\nb"}], [{"kind": "code", "lang": "", "text": "open to the end"}]]
    js = sourceslib.js_source("chrome.js")
    assert "shownNow().then(shown=>" in js and "view===requested&&act.isConnected" in js
    assert "send(act,{key,...shown})" in js and "blocks:markdownBlocks(markdown)" in js
    assert not any(mark in js for mark in ("w:document", "p:spTree", "[Content_Types]", "worksheet"))


def test_a_settings_row_can_be_a_choice_beside_the_language_and_the_colors():
    """🧾 a row with options is a pull-down in ⚙️, drawn as 🌐 and 🎨 are (its emoji, the words said by the pull-down); picking one sends
    the key and the value, and the page sets what is in effect."""
    notation = {"label": "🧾 Notation", "key": "mode", "options": [{"label": "Modern", "value": "modern"}, {"label": "JSON <raw>", "value": "json"}]}
    spec = {"settings": [{"label": "📱 スマホ版", "href": "./phone/"}, notation]}
    assert chromelib.chrome_validate(spec)["settings"][1] == notation
    settings = chromelib.chrome_html(spec)
    settings = settings[settings.index("⚙️"):settings.index("═")]
    choice = '<label class="ui-world-lang">🧾 <select data-chrome-choice="mode" aria-label="Notation" title="Notation"><option value="modern">Modern</option><option value="json">JSON &lt;raw&gt;</option></select></label>'
    assert choice in settings and settings.index("data-ui-theme-switch") < settings.index(choice) < settings.index('<a href="./phone/">')
    assert 'aria-label="表示" title="表示"' in chromelib.chrome_html({"settings": [{**notation, "label": "表示"}]})   # no emoji: the words show
    for bad in ([{"label": "A", "value": "a"}], [{"label": "A", "value": "a"}] * 2, [{"label": "A", "value": "A b"}, {"label": "B", "value": "b"}], "ab"):
        with pytest.raises(ValueError, match="options are"):
            chromelib.chrome_validate({"settings": [{**notation, "options": bad}]})
    # A long catalogue (Portfolio notes beside the handbook) still fits one pull-down; 25 does not.
    many = [{"label": f"N{i}", "value": f"n{i}"} for i in range(24)]
    assert len(chromelib.chrome_validate({"settings": [{**notation, "options": many}]})["settings"][0]["options"]) == 24
    with pytest.raises(ValueError, match="options are"):
        chromelib.chrome_validate({"settings": [{**notation, "options": many + [{"label": "N24", "value": "n24"}]}]})
    module = sourceslib.js_source("chrome.js")
    assert "send(c,{key:c.dataset.chromeChoice,value:c.value})" in module


def test_a_settings_row_can_be_a_switch_that_the_header_keeps_and_says_on_the_root():
    """🔘 a row with ``on`` is a switch under the header's own 🔘 button, beside ⭐ and ⚙️: what is only on or off needs no pull-down.
    The header keeps it, says it on <html> (data-ui-off / data-ui-on) so CSS alone can follow, and tells the page."""
    si = {"label": "🧭 SI base units", "key": "si", "on": True}
    spec = {"settings": [{"label": "📱 スマホ版", "href": "./phone/"}, si, {"label": "途中式", "key": "steps", "on": False}]}
    assert chromelib.chrome_validate(spec)["settings"][1] == si
    html = chromelib.chrome_html(spec)
    settings, panel = html[html.index("⚙️"):html.index("═")], html[html.index('data-menu="switches"'):html.index("⚙️")]
    assert html.index("⭐") < html.index('data-menu="switches"') < html.index('data-menu="settings"') and 'aria-label="オン・オフ"' in panel and "🔘" in panel
    assert "data-chrome-switch" not in settings and '<a href="./phone/">' in settings and '<a href="./phone/">' not in panel   # ⚙️ keeps the rest
    drawn = ('<label class="ui-world-lang ui-world-switch">🧭 <input type="checkbox" role="switch" data-chrome-switch="si" '
             'data-default="on" checked aria-label="SI base units" title="SI base units"></label>')
    assert drawn in panel
    assert '>途中式 <input type="checkbox" role="switch" data-chrome-switch="steps" data-default="off" aria-label="途中式" title="途中式"></label>' in panel   # off: not checked; no emoji: the words show
    assert 'data-menu="switches" hidden><summary aria-label="オン・オフ" title="オン・オフ" data-t="switches">🔘</summary><div class="ui-world-panel"></div>' in chromelib.chrome_html({})   # no switch: it stays hidden
    hosted = chromelib.chrome_html(chromelib.chrome_hosting({}, "", {"calc": pagelib.render_document(title="t", trusted_html="<p>x</p>" + chromelib.chrome_rows_script({"settings": [si]}))}))
    assert 'data-menu="switches" hidden' in hosted and '<div data-chrome-slot="switches">' + drawn + "</div>" in hosted                                                        # a view brings its own while it shows
    for bad in ("on", 1, None):
        with pytest.raises(ValueError, match="a switch's on is true or false"):
            chromelib.chrome_validate({"settings": [{**si, "on": bad}]})
    with pytest.raises(ValueError, match="settings lists"):
        chromelib.chrome_validate({"settings": [{**si, "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]}]})   # a switch or a choice
    # 🖼️ a switch whose emoji another meaning keeps carries its own picture: a drawn SVG (DRAgoWing's icon_svg), placed 24px before the track
    flame = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 8 8" shape-rendering="crispEdges">'
             '<rect x="3" y="0" width="1" height="1" fill="#f97316" fill-opacity="1"/></svg>')
    outline = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="M2 2H22V22H2Z" fill="#2563eb"/></svg>'
    assert '<svg class="ui-world-switch-icon" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="M2 2H22V22H2Z" fill="#2563eb"/></svg> <input' \
        in chromelib.chrome_html({"settings": [{"label": "🔥 先に温める", "key": "warm", "on": False, "icon": outline}]})
    warm = {"label": "🔥 先に温める", "key": "warm", "on": False, "icon": flame}
    drawn_icon = chromelib.chrome_html({"settings": [warm]})
    assert ('<label class="ui-world-lang ui-world-switch"><svg class="ui-world-switch-icon" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
            'viewBox="0 0 8 8" shape-rendering="crispEdges"><rect x="3" y="0" width="1" height="1" fill="#f97316" fill-opacity="1"/></svg> <input type="checkbox" role="switch" '
            'data-chrome-switch="warm" data-default="off" aria-label="先に温める" title="先に温める"></label>') in drawn_icon and "🔥" not in drawn_icon[drawn_icon.index('data-menu="switches"'):drawn_icon.index("⚙️")].split("</summary>")[1]
    assert chromelib.chrome_rows_of(pagelib.render_document(title="t", trusted_html="<p>x</p>" + chromelib.chrome_rows_script({"settings": [warm]})))["settings"] == [warm]
    for bad in ("x", {"schema": "ironmate-pixel-grid/1"}, flame.replace('width="24"', 'width="48"'), outline.replace("/></svg>", ' onload="x()"/></svg>'),
                outline.replace("</svg>", "<script>x()</script></svg>"), outline.replace("#2563eb", "url(#x)"), outline.replace("M2 2", "M2 2&quot;"), outline + outline):
        with pytest.raises(ValueError, match="a switch's icon is a drawn SVG, 24 px square, of path and rect"):
            chromelib.chrome_validate({"settings": [{**warm, "icon": bad}]})
    with pytest.raises(ValueError, match="settings lists"):
        chromelib.chrome_validate({"settings": [{"label": "🧰 道具", "key": "tools", "icon": flame}]})                # only a switch has an icon
    page = pagelib.render_document(title="t", trusted_html="<p>x</p>" + chromelib.chrome_rows_script({"settings": [si]}))
    assert chromelib.chrome_rows_of(page)["settings"] == [si]                                           # a page declares one as any row
    module, css = sourceslib.js_source("chrome.js"), sourceslib.css_source("chrome.css")
    assert "save({switches});showSwitches();send(c,{key:c.dataset.chromeSwitch,value})" in module
    assert "menu.hidden=!menu.querySelector('[data-chrome-switch]')" in module
    assert "document.addEventListener('ui-chrome-switch',e=>{" in module and "if(switches[k]!==v){switches[k]=v;save({switches})}showSwitches()})" in module   # the page says what is in effect
    assert "root.dataset[name]=keys.join(' ')" in module and "roots=[document,...(framed&&framed!==document?[framed]:[])]" in module and "say(el);showSwitches()}" in module   # a view's rows too
    assert ":where(.ui-chrome) .ui-world-switch input:checked{" in css


def test_settings_ends_with_the_restore_spell_in_eleven_languages():
    """📜 ⚙️ ends with 復活の呪文 (after the page's own rows): the box, 漢 ア あ, 📜 and 🔮, each said in the catalogue's eleven
    languages; no control is offered until a site registers its scope and keys."""
    assert "data-spell-config" not in chromelib.chrome_html()
    spell = {"scope": "world-test", "keys": ["ui-world:village", "ui-chrome:tools-chrome"]}
    for bad in ({"scope": "", "keys": ["a"]}, {"scope": "a", "keys": []}, {"scope": "a", "keys": ["a", "a"]}, {"scope": "a", "keys": [0]}):
        with pytest.raises(ValueError, match="spell requires"):
            chromelib.chrome_validate({"spell": bad})
    html = chromelib.chrome_html({"settings": [{"label": "📱 スマホ版", "href": "./phone/"}], "spell": spell})
    assert 'data-spell-config="{&quot;scope&quot;:&quot;world-test&quot;,' in html
    settings = html[html.index("⚙️"):html.index("═")]
    assert settings.index('<a href="./phone/">') < settings.index('class="ui-chrome-spell"') and settings.count("data-spell=") == 2
    assert '<option value="64">ひらがな</option><option value="kana">ひらがな＋カタカナ</option><option value="128">ひらがな＋カタカナ＋英字</option><option value="4096">all（＋漢字）</option>' in settings
    assert all(len(chromelib._CHROME_WORDS[k]) == len(chromelib.CHROME_LANGS) for k in ("spell", "spell-write", "spell-cast", "spell-kinds", "spell-wrong", "spell-failed", "spell-partial"))
    module, records = sourceslib.js_source("chrome.js"), sourceslib.js_source("records.js")
    for name in ("saveText", "saveState", "spellText", "spellBytes"):
        assert module.count(f"function {name}(") == 1 and f"export function {name}(" in records
    lines = records[records.index("const KANA="):records.index("function layoutBits")].replace("export function ", "function ")
    assert lines in module and "localStorage.length" not in module and "ui-spell" not in module   # 📜 a spell it cannot read goes nowhere


def test_artifact_spell_is_declared_once_and_is_not_a_site_setting():
    site = {"scope": "settings", "keys": ["theme"]}
    world = {"scope": "adventure", "keys": ["hero", "world"]}
    music = {"scope": "song", "keys": ["draft"]}
    page = chromelib.chrome_rows_script({"page_formats": [], "artifact_spell": world})
    spec = chromelib.chrome_hosting({"page_formats": [], "spell": site}, views={
        "world": page, "other-world": page, "music": chromelib.chrome_rows_script({"artifact_spell": music})})
    checked = chromelib.chrome_validate(spec)
    assert checked["views"]["world"]["artifact_spell"] == world
    assert checked["views"]["other-world"]["artifact_spell"] == world  # explicit shared hero/state owner
    html = chromelib.chrome_html(spec)
    assert html.count('data-artifact-spell>') == 6  # write and cast, each of the three declared views
    assert html.count('data-spell-config=') == 7   # site settings remain distinct
    assert html.count('data-spell="write"') == html.count('data-spell="cast"') == 4
    root = chromelib.chrome_html(chromelib.chrome_hosting({}, page))
    assert root.count('data-artifact-spell-root') == 2 and root.count('data-spell-config=') == 2
    assert 'data-page-formats=""' in root
    for bad in ({"scope": "settings", "keys": ["theme"]},
                {"scope": "separate", "keys": ["theme"]},
                {"scope": "adventure", "keys": ["draft"]},
                {"scope": "separate", "keys": ["world"]},
                {"scope": "", "keys": ["draft"]},
                {"scope": "duplicate", "keys": ["draft", "draft"]}):
        with pytest.raises(ValueError, match="spell"):
            chromelib.chrome_validate({"spell": site, "artifact_spell": world,
                                "views": {"bad": {"artifact_spell": bad}}})


def test_a_spell_restores_only_registered_keys_and_a_page_reads_only_its_schema():
    """🧹 No old name on the way in: a spell spec is exactly {scope, keys} (no aliases from former keys), and a page spec is only
    pswb-page/1 (the web-ui page schema is not read). No one keeps anything under the old names (no players yet)."""
    spell = {"scope": "world-test", "keys": ["theme", "pins"]}
    assert chromelib.chrome_validate({"spell": spell})["spell"] == spell
    with pytest.raises(ValueError):
        chromelib.chrome_validate({"spell": {**spell, "aliases": {"former-theme": "theme"}}})
    for schema in ("web-ui-page/1", "pswb-page/2"):
        with pytest.raises(ValueError, match="expected schema pswb-page/1"):
            pagelib.page_document({"schema": schema, "title": "利用ガイド", "blocks": [{"type": "text", "text": "移行中"}]})
    assert "aliases" not in sourceslib.js_source("chrome.js")


def test_a_site_spell_groups_its_keys_and_offers_a_qr_code_only_with_its_module():
    """🔳 A group is a ☑️ (📋 private ones start unticked, what never travels is greyed out); 🔳 📷 🖼️ 💾 need the site's module."""
    spell = {"scope": "site", "keys": {"🎨 設定": ["theme"], "📝 下書き": ["draft:*"], "📋 コピー履歴": ["clip"]},
             "private": ["📋 コピー履歴"], "without": ["🎙️ 録音"]}
    html = chromelib.chrome_html({"spell": spell})
    assert 'data-spell-group value="🎨 設定" checked>' in html and 'data-spell-group value="📋 コピー履歴">' in html
    assert '<input type="checkbox" disabled>🎙️ 録音' in html and "data-spell-dialog" not in html
    html = chromelib.chrome_html({"spell": {**spell, "module": "./tools/spell.mjs"}})
    assert all(f'data-spell="{name}"' in html for name in ("qr", "camera", "file", "write", "cast")) and "data-spell-file" in html and "capture" not in html
    plain = {"scope": "site", "keys": ["a"]}
    for bad in ({**plain, "keys": {}}, {**plain, "keys": {"🎨": []}}, {**plain, "keys": {"🎨": ["a"], "📝": ["a"]}}, {**plain, "keys": ["*"]}, {**plain, "keys": ["a*b"]},
                {**plain, "private": ["🎨"]}, {**plain, "without": [""]}, {**plain, "module": "javascript:0"}, {**plain, "dictionary": "./d"}):
        with pytest.raises(ValueError):
            chromelib.chrome_validate({"spell": bad})


def test_saved_json_is_read_whole_before_looking_for_a_spell_address():
    """📂 💾's JSON restores whatever text it holds, `#spell=` included; a QR code's address and a plain spell still read."""
    script = r"""import fs from 'node:fs';import assert from 'node:assert/strict';
import {saveText,saveState} from './js/records.js';
const source=fs.readFileSync(REPO+'/pswlib/assets/chrome.js','utf8');
const part=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b));
const code=part('  spellHas=','  spellHeld=')+part('  spellRead=async','  spellPut=')+part('  spellOffer=async','  spellShow=');
const box={value:''},spell={dataset:{spellConfig:JSON.stringify({scope:'site',keys:{'📝 下書き':['draft:*']}})},querySelector:()=>box};
const config=spell=>JSON.parse(spell.dataset.spellConfig);
const {spellRead,spellOffer}=new Function('spellConfig','spellKit','saveState','spellName','spellSay','chromeWord','lang',
 'const '+code+' z=0;return {spellRead,spellOffer};')(
 s=>{const c=config(s);return {...c,groups:Object.entries(c.keys)}},async()=>null,saveState,n=>n,()=>{},(_,k)=>k,'ja');
const saved=(state,extra={})=>JSON.stringify({schema:'pswb-page-save/1',title:'page',...extra,state});
const make=value=>({scope:'site','📜':{'draft:a':value}});
for(const [value,extra] of [['plain',{}],['Use #spell= to transfer',{}],['plain',{url:'https://example.com/#spell=123'}],['plain',{title:'#spell=12'}]]){
 const state=make(value),text=' \n'+saved(state,extra)+'\n';
 assert.deepEqual(await spellRead(spell,text),[['draft:a',value]]);
 assert.equal(await spellOffer(spell,text),true);
 assert.equal(box.value,text.trim());
 assert.deepEqual(await spellRead(spell,box.value),[['draft:a',value]]);
}
const state=make('Use #spell=123');
const digits=await saveText(state,10),kana=await saveText(state,'kana');
for(const [text,expected] of [['https://example.com/#spell='+digits,digits],['#spell='+digits,digits],[' '+kana+' ',kana]]){
 assert.deepEqual(await spellRead(spell,text),[['draft:a',state['📜']['draft:a']]]);
 assert.equal(await spellOffer(spell,text),true);
 assert.equal(box.value,expected);
}
for(const bad of [
 saved(make('#'+'spell=123'),{schema:'other'}),
 saved({scope:'other','📜':{'draft:a':'#spell=123'}}),
 saved({scope:'site','📜':{secret:'#spell=123'}}),
 '{"schema":"pswb-page-save/1", #spell='+digits,
 '#spell=12x']){
 box.value='unchanged';
 await assert.rejects(spellRead(spell,bad));
 assert.equal(await spellOffer(spell,bad),false);
 assert.equal(box.value,'unchanged');
}
console.log('ok')"""
    assert node_js(script).stdout.strip() == "ok"


def test_a_page_declares_its_rows_once_and_every_host_places_them():
    """🧰 chrome_rows_script / chrome_rows_of: what a page asks a host's header for (Ironmate's studios: 📋 the shelf, 💻 ⇄ 📱);
    chrome_hosting joins the page's own rows in and gives each view of a screen its rows, drawn as templates the script swaps in."""
    shelf = {"screen": [{"label": "📋 シェルフ", "key": "shelf"}, {"label": "💻 To textual ↔️ 📱 To iconic", "key": "labels"}], "replaces": "#studio-head,#labels-switch"}
    notation = {"settings": [{"label": "🧾 表示", "key": "mode", "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]}],
                "words": {"表示": ["Display", "Affichage", "Visualización", "Exibição", "العرض", "显示", "Вид", "Tampilan", "Anzeige", "Mwonekano"]}}
    framed = "<html><head></head><body>" + chromelib.chrome_rows_script(shelf) + "<main>studio</main></body></html>"
    page = "<main>front</main>" + chromelib.chrome_rows_script(notation)
    assert chromelib.chrome_rows_of(framed)["replaces"] == "#studio-head,#labels-switch" and chromelib.chrome_rows_of("<main></main>") == {}
    spec = chromelib.chrome_hosting({"id": "tools", "words": {"GIF工房": ["GIF studio"] * 10}}, page, {"image-studio": framed, "gif": "<main>gif</main>"})
    assert spec["settings"] == notation["settings"] and set(spec["words"]) == {"GIF工房", "表示"} and set(spec["views"]) == {"image-studio"}
    html = chromelib.chrome_html(spec)
    assert '<template data-chrome-view="image-studio" data-replaces="#studio-head,#labels-switch"><div data-chrome-slot="settings"></div><div data-chrome-slot="more"><ul class="ui-world-rows">' in html
    assert html.index('data-chrome-choice="mode"') < html.index("<template")                  # the page's own row is there from the start
    assert html.count('data-chrome-action="shelf"') == 1 and html.index('data-chrome-action="shelf"') > html.index("<template")
    assert chromelib.chrome_html({"replaces": "#own-menu"}).startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="ja" data-replaces="#own-menu">')
    for bad, match in (({"views": {"Big": {}}}, "views maps"), ({"views": {"a": {"tools": {}}}}, "view a has"), ({"replaces": "studio"}, "replaces lists"),
                       ({"views": {"a": {"screen": [{"label": "x", "key": "Bad Key"}]}}}, "a key is")):
        with pytest.raises(ValueError, match=match):
            chromelib.chrome_validate(bad)
    with pytest.raises(ValueError, match="ui-chrome-rows has"):
        chromelib.chrome_rows_script({"rows": []})
    module = sourceslib.js_source("chrome.js")
    assert "document.addEventListener('ui-chrome-view',e=>host(e.detail?.name,e.detail?.root))" in module and "hide(document,el.dataset.replaces);host(null,document)" in module
    auto = ('<template data-chrome-auto="[data-ui-labels-switch],[data-ui-design-iconic]"><div data-chrome-slot="switches"><label class="ui-world-lang ui-world-switch">🔤 '
            '<input type="checkbox" role="switch" data-chrome-switch="labels" data-default="off" aria-label="テキスト風" title="テキスト風" data-t="text_like"></label></div></template>')
    assert auto in chromelib.chrome_html({}) and auto in html                            # 🔤 words or icons needs no declaration: the view holds 💻 ⇄ 📱, and 🔘 has its switch
    assert "if(k&&auto.includes(t)&&el.querySelector('[data-chrome-hosted] [data-chrome-action=\"'+k+'\"]'))continue" in module   # a declared 💻 wins


def test_the_same_unnamed_blocks_in_two_views_keep_their_own_ids():
    """🆔 Blocks without an id are named after what they hold, so a view adds its name: two pages may carry the same tabs and dialog."""
    said = [{"type": "text", "text": "x"}]
    page = pagelib.page_fragment([
        {"type": "tabs", "tabs": [{"label": "a", "blocks": said}, {"label": "b", "blocks": said}]},
        {"type": "dialog", "title": "t", "label": "open", "blocks": said}, {"type": "progress", "label": "p", "value": 1},
        {"type": "accordion", "one": True, "items": [{"text": "q", "note": "r"}]},
        {"type": "switch", "label": "s", "blocks": said}, {"type": "filter", "one": True, "tags": ["x"], "items": [{"text": "q", "tags": "x"}]}])
    html = componentslib.component_parts("views", [{"source": f"tools/#{name}", "document": f"<main>{page}</main>"} for name in ("a", "b")])["html"]
    ids = re.findall(r'\bid="(ui-(?:tabs|dialog|progress|switch)-[^"]+)"', html)
    assert len(ids) == len(set(ids)) >= 10 and sum("-a" in key for key in ids) == sum("-b" in key for key in ids) == len(ids) // 2
    for key in re.findall(r'\b(?:for|popovertarget|aria-labelledby)="(ui-[^"]+)"', html):
        assert key in ids, key
    assert len(set(re.findall(r'<details name="(ui-fold-[^"]+)"', html))) == len(set(re.findall(r'<input type="radio" name="(ui-filter-[^"]+)"', html))) == 2


def test_views_join_or_frame_each_document_and_one_owner_holds_each_id():
    """🧰 views_html: 🏠 lists the views in order; a joined view brings its <head>'s own parts and its <body> as a template, links rebased
    to the page (a link to itself: its #name), the shared sheet left to the page; a framed app (one with its own CSP, unless told) runs
    whole in a srcdoc frame whose files load from the root, whose #links stay in it and whose links to the page's views open them
    there. One owner per id."""
    from html import unescape
    views = sourceslib._JS["views.js"]                                # 🖼 only the view's own frame makes it a framed app: a joined view may hold a frame
    assert views.count("(framed)") == 4 and "framed='iframe.ui-view-frame'" in views and "('iframe')" not in views
    assert "v.hidden=v.inert=off" in views and "s.disabled=off" in views          # 💤 a view not shown is hidden, inert and unstyled
    assert "iframe:not([data-ui-reloads])" in views                              # ♻️ a nested frame that builds again on load leaves with its view (#763)
    assert "v.replaceChildren(parked.get(v))" in views and "d.close()" in views and "m.pause()" in views   # 🖼 its frame unloads; its dialogs close, its media pause
    gif = ('<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>🎞 GIF工房</title><style>' + sourceslib.bundled_css() + '.g{}</style>'
           '<link rel="icon" href="x.png"></head><body class="ui-elements"><main id="gif-main"><a href="./">↺</a><a href="./?w=8">8</a>'
           '<img src="../media/a.gif"></main><script type="module" src="./gif.js"></script></body></html>')
    nested_policy = '<meta http-equiv="Content-Security-Policy" content="default-src none">'
    head_script = '<script type="module">const nested = `' + nested_policy + '`;</script>'
    app = ('<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="script-src \'self\'"><title>App</title>'
           + head_script + '</head><body>'
           '<a href="#part">part</a><section id="part">p</section><a href="../#gif">🎞</a><a href="https://me.example/tools/#gif">abs</a>'
           '<a href="https://other.example/">↗</a><a href="./other.html">file</a><script src="app.js"></script></body></html>')
    page = viewslib.views_html([{"source": "tools/#gif", "document": gif, "about": "画像を並べて GIF に。端末の中で。"},
                          {"source": "tools/app/index.html", "document": app, "title": "🖼️ 工房"}],   # 🔒 its own CSP: framed
                         site="https://me.example/", home={"title": "🧰 Tools", "heading": "🧰 Tools", "about": "ひとつの画面。"}, reserved=("door",))
    told = viewslib.views_html([{"source": "tools/app/index.html", "document": app, "framed": False}, {"source": "tools/#gif", "document": gif, "framed": True}])
    assert "<iframe" in told[told.index('<section id="gif"'):] and "<iframe" not in told[told.index('<section id="app"'):told.index('<section id="gif"')]
    assert page.startswith('<section id="home" data-ui-view data-title="🧰 Tools" data-about="[&quot;ひとつの画面。&quot;]">')
    assert '<ul class="ui-view-index"><li><a href="#gif">🎞 GIF工房</a></li><li><a href="#app">🖼️ 工房</a></li></ul>' in page
    joined = page[page.index('<section id="gif"'):page.index('<section id="app"')]
    assert joined.startswith('<section id="gif" class="ui-elements" data-ui-view data-title="🎞 GIF工房" data-about="[&quot;画像を並べて GIF に。&quot;, &quot;端末の中で。&quot;]" hidden><template><style>.g{}</style>')
    assert sourceslib.bundled_css() not in joined and "<title>" not in joined and 'rel="icon"' not in joined and "<meta" not in joined
    assert '<a href="#gif">↺</a><a href="./?w=8">8</a><img src="./../media/a.gif">' in joined and '<script type="module" src="./gif.js">' in joined
    framed = unescape(page[page.index('srcdoc="') + 8:page.index('"></iframe>')])
    assert '<section id="app" data-ui-view data-title="🖼️ 工房" data-routes="part" hidden><template><iframe class="ui-view-frame" title="🖼️ 工房"' in page
    assert head_script in framed
    assert framed.index('<base href="./app/">') < framed.index("Content-Security-Policy")         # before its own CSP, which governs what follows
    assert '<a href="#part">' in framed and '<a target="_top" href="/tools/#gif">🎞</a><a target="_top" href="/tools/#gif">abs</a>' in framed
    assert '<a target="_top" href="https://other.example/">' in framed and '<a target="_top" href="/tools/app/other.html">' in framed
    linked = viewslib.views_html([
        {"source": "tools/app/index.html", "document": app.replace('<a href="./other.html">file</a>', '<a href="../other/index.html">other</a>'), "framed": True},
        {"source": "tools/other/index.html", "document": "<!doctype html><html><head><title>Other</title></head><body><p>o</p></body></html>"},
        {"source": "tools/#gif", "document": gif, "framed": True},
    ])
    linked_frame = unescape(linked[linked.index('srcdoc="') + 8:linked.index('"></iframe>')])
    assert '<a target="_top" href="/tools/#other">other</a>' in linked_frame
    assert '<script src="/tools/app/app.js"></script>' in framed
    with pytest.raises(ValueError, match="the b view shares ids"):
        viewslib.views_html([{"source": "tools/#a", "document": '<p id="x"></p>'}, {"source": "tools/#b", "document": '<p id="x"></p>'}])
    ball = round_face.round_face_html(style="solid", shape="blob", eyes="oval", mouth="none", cheeks="none",
                              colors={"head": "#83deed", "eyes": "#172f40"}, label="旧い丸顔")
    assert " id=" not in ball                             # 🔮 a solid face shares no id, however many of it a page or its views draw
    joined = viewslib.views_html([{"source": "tools/#a", "document": ball + ball}, {"source": "tools/#b", "document": ball}])
    assert joined.count('class="ui-face-light"') == 3
    with pytest.raises(ValueError, match="shares ids"):
        viewslib.views_html([{"source": "tools/#a", "document": '<p id="door"></p>'}], reserved=("door",))
    other = viewslib.views_html([{"source": "tools/b/index.html", "document": '<p id="x"></p>', "repository": "me/b"}, {"source": "tools/#a", "document": '<p id="x"></p>'}])
    assert "⏸ この道具は id がほかとぶつかる" in other and "https://github.com/me/b" in other    # another repository's (listed first): ⏸, not a broken page
    # 🪶 a deferred view: an empty <template data-src>, its markup a file for the host to publish, its ids kept as routes
    doc = lambda body: f"<!doctype html><html><head><title>t</title></head><body>{body}</body></html>"  # noqa: E731
    pair = [{"source": "tools/#a", "document": doc('<h2 id="a-top">A</h2><p id="deep">x</p>')}, {"source": "tools/#b", "document": doc('<p id="bb">B</p>')}]
    whole = viewslib.views_html(pair)
    assert viewslib.views_html(pair, deferred={}) == whole and viewslib.view_files(pair) == {}
    light, files = viewslib.views_html(pair, deferred={"a": "views/a.html"}), viewslib.view_files(pair, deferred={"a": "views/a.html"})
    far = '<section id="a" data-ui-view data-title="t" data-routes="a-top deep" hidden><template data-src="views/a.html"></template></section>'
    assert far in light and files == {"views/a.html": '<h2 id="a-top">A</h2><p id="deep">x</p>'}
    assert light.replace(far, f'<section id="a" data-ui-view data-title="t" hidden><template>{files["views/a.html"]}</template></section>') == whole
    assert componentslib.component_parts("views", pair, deferred={"a": "views/a.html"})["html"] == light
    for bad in ({"z": "x.html"}, {"a": "../x.html"}, {"a": "/x.html"}, {"a": "x.html", "b": "x.html"}, {"a": 1}, {"a": "x y.html"}):
        with pytest.raises(ValueError):
            viewslib.views_html(pair, deferred=bad)
    script = sourceslib.js_source("views.js")
    assert ":scope>template[data-src]" in script and "far.innerHTML=text;far.removeAttribute('data-src')" in script and "uiViewLoading" in script
    missing = viewslib.views_html([{"source": "tools/c/index.html", "document": None, "repository": "me/c", "title": "🧪 道具"}])
    assert "⏸ この道具は、このビルドでは作っていない。" in missing and "https://github.com/me/c" in missing   # ⏸ a tool this build did not make
    assert guidelib.name_overlay("🧪 道具", "<title>🧪 道具</title>" + missing[missing.index('<section id="c"'):]) == []   # 🏷 under its one name
    with pytest.raises(ValueError, match="no document"):
        viewslib.views_html([{"source": "tools/#a", "document": ""}])
    with pytest.raises(ValueError, match="distinct lowercase names"):
        viewslib.views_html([{"source": "tools/#a", "document": ""}, {"source": "tools/#a", "document": ""}])
    assert viewslib.view_name("tools/a/b/index.html") == "a-b" and viewslib.view_name("guide/x.html", at="guide/index.html") == "x"
    parts = componentslib.component_parts("views", [{"source": "tools/#a", "document": "<p>a</p>"}])
    assert ".ui-view-frame{" in parts["css"] and "export function bindViews()" in parts["js"]
    assert parts["js"].rstrip().endswith('if(typeof document==="object"&&document.querySelector("[data-ui-view]"))bindViews();')   # 🔁 binds on load
    assert "document.dispatchEvent(new CustomEvent('ui-chrome-view'" in parts["js"] and "'ui-view-frame'" in parts["js"]


def test_a_shared_sheet_or_module_is_said_once_on_a_page_and_in_its_views():
    """🧹 #689: a stylesheet source or a browser module that two parts (or two views) bring is emitted once where the page shares it.
    A view keeps only what is its own; a sheet in a view binds when it first opens (sheet.js serves the whole page)."""
    from pswlib.sfx import effect_html
    sheet_js = sourceslib.js_source("sheet.js")
    front = (ROOT / "ui.html").read_text(encoding="utf-8")                   # 🎛️ the bundle: each source once, one rule per door select
    assert all(front.count(text.strip()) == 1 for text in sourceslib._CSS.values() if text.strip()) and front.count(".ui-door-foot select{") == 1
    # 🎨 render_document: tabs_css() joined with a fragment that carries it too
    page = pagelib.render_document(css=pagelib.tabs_css() + pagelib.page_fragment_css('<div data-ui-tabs></div><dl class="ui-kv">') + ".x{}")
    assert page.count(".ui-tab-panel{display:none}") == 1 and page.count(".ui-kv{") == 1 and ".x{}" in page
    # 🪟 add_part: a manual's sheet and the header's chat, in either order: sheet.js once; the chrome keeps the helper it calls (once)
    host = pagelib.render_document(css=sourceslib.bundled_css(), trusted_html="<main></main>")
    manual = componentslib.component_parts("sheet", "<p>x</p>", id="m", title="M")
    chat = componentslib.component_parts("chrome", {"tools": {"🗨": {"label": "Talk", "chat": {}}}})
    for first, second in ((manual, chat), (chat, manual)):
        both = pagelib.add_part(pagelib.add_part(host, first), second)
        modules = re.findall(r'<script type="module">(.*?)</script>', both, re.S)
        assert both.count("const FOCUSABLE=") == 1 and both.count("export function bindSheets(") == 1 and both.count("PSWB sheet") == 1
        assert all(m.count("function once(") == 1 for m in modules if "once(" in m.replace("function once(", ""))   # 🔗 each caller declares it
    once = pagelib.add_part(host, manual)
    assert pagelib.add_part(once, {"js": manual["js"]}) == once                                       # 📦 the same module again: nothing added
    inert = pagelib.add_part(host, {"html": f'<template><script type="module">{sheet_js}</script></template>'})
    assert pagelib.add_part(inert, manual).count(sheet_js) == 2                                       # 💤 a <template>'s copy is its own
    # 🧰 views: each view's shared sources, sheet.js and repeated modules leave its <template>; what it shares with others comes once
    def tool(key, cards=()):
        page = pagelib.page_document({"schema": "pswb-page/1", "title": key, "blocks": [{"type": "kv", "rows": [["k", "v"]]}]})
        page = page.replace("</main>", "".join(effect_html(e, id=f"{key}-{e}", module_base="./pswb", wav=f"{e}.wav") for e in cards) + "</main>")
        return pagelib.add_part(page, componentslib.component_parts("sheet", "<p>x</p>", id=f"{key}-manual", title="?"))
    views = [{"source": "tools/#a", "document": tool("a", ("clink", "tone", "glass"))}, {"source": "tools/#b", "document": tool("b")}]
    parts = componentslib.component_parts("views", views)
    templates = re.findall(r"<template>(.*?)</template>", parts["html"], re.S)
    assert len(templates) == 2 and all('data-ui-sheet closedby="any">' in t and '<dl class="ui-kv">' in t for t in templates)   # each keeps its own markup
    for template in templates:  # each keeps exactly one modal sheet and its own key/value markup
        tree = blueprobe.HtmlTree(template)
        dialogs = tree.css("dialog")
        assert len(dialogs) == 1 and "data-ui-sheet" in dialogs[0].attributes
        assert dialogs[0].attributes.get("closedby") == "any" and len(tree.css("dl.ui-kv")) == 1
    for t in templates:
        assert sheet_js not in t and ".ui-kv{" not in t and "@layer base,components,theme" not in t and ".ui-sheet{" not in t
    assert templates[0].count("import {Sfx") == 1 and templates[0].count("data-sfx-effect=") == 3               # 💥 three cards, one module
    assert parts["css"].count(".ui-kv{") == 1 and parts["js"].count("const FOCUSABLE=") == 1 and "export function bindViews()" in parts["js"]
    plain = componentslib.component_parts("views", [{"source": "tools/#c", "document": "<p>c</p>"}])
    assert "FOCUSABLE" not in plain["js"] and ".ui-kv{" not in plain["css"] and "bindCoachmarks" not in plain["js"]
    # The module follows actual sheet markup, with legacy or modern attributes in any order, and native menus as before.
    for html in ('<dialog data-ui-sheet></dialog>', '<dialog data-ui-sheet closedby="any"></dialog>',
                 '<dialog closedby="any" data-ui-sheet></dialog>', '<dialog data-ui-sheet=""></dialog>',
                 '<nav id="ui-menu-example" popover></nav>'):
        joined = componentslib.component_parts("views", [{"source": "tools/#case", "document": html}])
        assert joined["js"].count("export function openSheet(dialog)") == 1 and joined["js"].count("const FOCUSABLE=") == 1, html
    for html in ('<button data-ui-sheet-open="s">Open</button>', '<dialog data-ui-sheet-other></dialog>',
                 '<code>&lt;dialog data-ui-sheet&gt;</code>', '<dialog title=" data-ui-sheet "></dialog>',
                 '<div data-ui-sheet></div>'):
        joined = componentslib.component_parts("views", [{"source": "tools/#case", "document": html}])
        assert "export function openSheet(dialog)" not in joined["js"], html
    # 🔦 coachmarks in two views and on 🏠: coachmark.js leaves each <template>, the views' module carries it once (it binds a view's
    # coachmarks when the view shows: ui-chrome-view), and 🏠's own copy (add_part) is not said again (#689: 2 → 3 per tour)
    coach_js, coach = sourceslib.js_source("coachmark.js"), componentslib.component_parts("coachmark", "#x", "?", id="tip", title="?")
    def guided(key):
        return pagelib.add_part(pagelib.render_document(title=key, trusted_html=f'<main><p id="{key}-x">{key}</p></main>'), {**coach, "html": coach["html"].replace('id="tip', f'id="{key}-tip')})
    parts = componentslib.component_parts("views", [{"source": f"tools/#{k}", "document": guided(k)} for k in ("d", "e")])
    assert all("data-ui-coach" in t and coach_js not in t for t in re.findall(r"<template>(.*?)</template>", parts["html"], re.S))
    assert parts["js"].count("export function bindCoachmarks(") == 1 and '"ui-chrome-view",()=>{bindCoachmarks();bindTours()}' in parts["js"]
    screen = pagelib.add_part(pagelib.add_part(host, parts), {"js": coach["js"]})
    assert "".join(re.findall(r'<script type="module">(.*?)</script>', re.sub(r"<template\b.*?</template>", "", screen, flags=re.S), re.S)).count("export function bindCoachmarks(") == 1


def test_a_guide_runs_ui_js_records_js_and_the_chrome_helpers_once(tmp_path):
    """🧹 #689: a guide (🔬 runbook + the chrome) repeated ~7 KB of helpers in three inline modules, bindTheme exported in one copy and
    not in the other. ui.js, records.js and the chrome are now one module, last in <body>, each helper declared once."""
    page = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "G", "blocks": [
        {"type": "runbook", "id": "check", "books": [{"label": "Python", "runbook": {"key": "check", "steps": [
            {"id": "version", "title": "Version", "command": "python --version"}]}}]}]})
    guide = pagelib.add_back_nav(page, "myon-bioinformatics/PySaiyanWeBoo", chrome=True)
    modules = re.findall(r'<script type="module">(.*?)</script>', guide, re.S)
    joined = [m for m in modules if "CHROME_TEXT=" in m]
    assert len(joined) == 1 and sourceslib.EMBEDDED_UI_JS in joined[0] and "export function saveText(" in joined[0]
    assert guide.index(joined[0]) > max(guide.index(m) for m in modules if m != joined[0])        # ⏬ after the others, as the chrome was
    for name in ("bindTheme", "copyText", "once", "keeper", "saveText", "spellText", "crc16"):
        assert sum(len(re.findall(rf"^(?:export )?(?:async )?function {name}\(", m, re.M)) for m in modules) == 1, name
    assert "".join(modules).count('const KANA="') == 1 and "".join(modules).count('let KANJI=""') == 1
    alone = pagelib.add_back_nav(pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "G", "blocks": []}), "o/r", chrome=True)
    assert "function bindTheme(" in alone and sourceslib.EMBEDDED_UI_JS not in alone                       # 🧰 no runbook: the chrome keeps its copies
    from support import node26
    if node26():                                                                                    # 🧪 every module parses: no name declared twice
        for i, module in enumerate(modules):
            (tmp_path / f"m{i}.mjs").write_text(module, encoding="utf-8")
            checked = subprocess.run([node26(), "--check", str(tmp_path / f"m{i}.mjs")], capture_output=True, text=True, timeout=60)
            assert checked.returncode == 0, checked.stderr

def test_node26_one_sheet_module_binds_a_sheet_added_after_it_loaded():
    """🪟 sheet.js binds the sheets it finds at load and, through its one listener, a sheet added later when it first opens (#689)."""
    node26() or pytest.skip("Node 26+ required")
    result = node_value("""
        const listeners = {}, made = [];
        const dialog = id => { const d = {id, open: false, on: {}, matches: () => false, showModal() { this.open = true; },
                                         addEventListener(k, f) { (this.on[k] ??= []).push(f); }}; made.push(d); return d; };
        const first = dialog("first"), later = dialog("later");
        let shown = [first];
        globalThis.document = {addEventListener: (k, f) => (listeners[k] ??= []).push(f), querySelectorAll: () => shown,
                               getElementById: id => made.find(d => d.id === id)};
        globalThis.Element = class {};
        const opener = id => Object.assign(new Element(), {closest: () => ({dataset: {uiSheetOpen: id}})});
        await import("./js/sheet.js");
        const atLoad = [first.on.keydown?.length ?? 0, later.on.keydown?.length ?? 0];
        shown = [first, later];
        for (const id of ["later", "later", "first"]) listeners.click[0]({target: opener(id)});
        """, "{atLoad, after: [first.on.keydown.length, later.on.keydown.length, later.on.click.length], open: [first.open, later.open], listeners: listeners.click.length}")
    assert result == {"atLoad": [1, 0], "after": [1, 1, 1], "open": [True, True], "listeners": 1}


def test_joined_views_keep_literal_script_metadata_and_only_strip_document_metadata():
    nested = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'">'
    # Literal metadata for a nested document is source, not host metadata.
    head_script = '<script>const nested = ' + "\x60" + nested + "\x60" + ';</script>'
    body_script = '<script type="module">const documentSource = ' + "\x60" + nested + '<title>Nested</title><link rel="icon" href="nested.png">' + "\x60" + ';</script>'
    page = ('<!doctype html><html><head><title>Host</title><meta charset="utf-8">'
            '<link rel="icon" href="host.png">' + head_script + '</head><body>'
            '<iframe id="preview" sandbox="allow-same-origin"></iframe>' + body_script + '</body></html>')
    result = viewslib.views_html([{"source": "tools/#preview-host", "document": page}])
    assert 'class="ui-view-frame"' not in result
    assert 'data-title="Host"' in result
    assert head_script in result and body_script in result
    assert '<meta charset="utf-8">' not in result and '<title>Host</title>' not in result
    assert 'href="host.png"' not in result


def test_every_word_the_chrome_brings_is_in_eleven_languages():
    """🌐 The catalogue: every word in all eleven languages (a format keeps its {0} in each), every key a part writes is in it, a
    catalogue word in a link's label is found (formats are not), and the languages a page, a board item or a door page can carry."""
    ui = pysaiyanweboo
    codes = [code for code, _ in chromelib.CHROME_LANGS]
    assert all(len(row) == len(codes) == 11 and all(w.strip() for w in row) for row in chromelib._CHROME_WORDS.values())
    for key in ("in", "about"):
        assert all("{0}" in w for w in chromelib._CHROME_WORDS[key]), key
    spec = {"schema": "pswb-page/1", "title": "ガイド", "description": "説明。", "blocks": [{"type": "heading", "text": "見出し"}]}
    page = pagelib.add_back_nav(pagelib.page_document(spec), "myon-bioinformatics/xprobe", chrome=True)
    stand_in = chromelib.add_site_chrome("<!doctype html><html><head><title>T</title></head><body><main></main></body></html>", [{"label": "🏠 ポートフォリオ", "href": "https://x.test/"}])
    keys = set(re.findall(r'data-t="(\w+)"', page + stand_in))
    assert keys >= {"home", "settings", "language", "theme", "blink", "links", "size"} and keys <= set(chromelib._CHROME_WORDS) and "data-tx" not in page
    module = sourceslib.js_source("chrome.js")
    catalogue = json.loads(re.search(r"CHROME_TEXT=(\{.*?\});", module)[1])
    assert not set(chromelib._CHROME_WORDS) & set(sharedlib._PAGE_WORDS) and set(catalogue) == (set(chromelib._CHROME_WORDS) | set(sharedlib._PAGE_WORDS)) - {"about", "about2"}
    assert all(len(row) == 11 and all(w.strip() for w in row) for row in sharedlib._PAGE_WORDS.values())          # the body's words: eleven languages too
    for key, row in sharedlib._PAGE_WORDS.items():                                                       # a format keeps its {0} {1} in each language
        assert {frozenset(re.findall(r"\{\d\}", w)) for w in row} == {frozenset(re.findall(r"\{\d\}", row[0]))}, key
    assert partslib.STEP_STATUSES[0] == ("todo", "調査中") and partslib.STEP_LABELS["filter"] == partslib.STEP_LABELS["status"] == "状態" and partslib.STEP_LABELS["record"] == "再現記録"
    carried = lambda built: set(json.loads(re.search(r"CHROME_TEXT=(\{.*?\});", built.split("bindChrome")[0].rsplit("const CHROME_LANGS=", 1)[1])[1]))
    assert carried(page) == set(chromelib._CHROME_WORDS) - {"about", "about2"}                            # a page carries only the body's words it holds:
    steps = {"type": "runbook", "books": [{"label": "b", "runbook": {"key": "k/b", "steps": [{"id": "a", "title": "t", "command": "c", "run": True}]}}]}
    with_book = pagelib.add_back_nav(pagelib.page_document({**spec, "blocks": [steps]}), "myon-bioinformatics/xprobe", chrome=True)
    assert {"record", "state-todo", "copy", "loaded", "run"} <= carried(with_book) - set(chromelib._CHROME_WORDS) and "feat-name" not in carried(with_book)
    # 🧰🌍 shell_js: the script a world and the chrome share; a world's words join the catalogue, a page given holds only its body words
    shell = chromelib.shell_js({"pet": ["なでる"] + ["Pet"] * 10}, page="")
    assert module.startswith(chromelib.shell_js()) and set(json.loads(re.search(r"CHROME_TEXT=(\{.*?\});", shell)[1])) == set(chromelib._CHROME_WORDS) - {"about", "about2"} | {"pet"}
    assert all(f"export {kind} {name}" in shell for kind, name in (("function", "addWords"), ("const", "sayIn"), ("function", "sayAround"), ("function", "bindBoard")))
    assert "bindChrome" not in shell and "bindTheme" not in shell
    with pytest.raises(ValueError, match="words maps a key"):
        chromelib.shell_js({"pet": ["なでる", "Pet"]})
    assert (chromelib.chrome_word("home"), chromelib.chrome_word("home", "fr"), chromelib.chrome_word("in", "en", 5), chromelib.chrome_word("record", "de")) == ("ホーム", "Accueil", "in 5 min", "Ihr Protokoll")
    assert pagelib.page_language(page) == "ja" and pagelib.page_language("<html><body><main><p>Pick a template and send.</p><pre>日本語</pre></main></body></html>") == "en"
    assert chromelib.chrome_validate({"lang": "ar"})["lang"] == "ar" and '<option value="ar" lang="ar" selected>' in chromelib.chrome_html({"lang": "ar"})
    assert chromelib.chrome_validate({"board": {"items": [{"text": "🏠 家", "labels": {"en": "🏠 Home"}}]}})["board"]["items"][0]["labels"] == {"en": "🏠 Home"}
    door = {"schema": doorlib.DOOR_SCHEMA, "pages": [{"emoji": "🏠", "label": "家", "href": "./", "labels": {"en": "Home", "fr": "Maison"}}], "k": 0}
    assert doorlib.door_validate(door)["pages"][0]["labels"] == {"en": "Home", "fr": "Maison"}
    for bad, word in (({"lang": "xx"}, "lang is one of"), ({"board": {"items": [{"text": "a", "labels": {"ja": "a"}}]}}, "labels maps"),
                      ({"board": {"items": [{"text": "a", "labels": {"en": ""}}]}}, "labels must be")):
        with pytest.raises(ValueError, match=re.escape(word)):
            chromelib.chrome_validate(bad)
    with pytest.raises(ValueError, match="labels maps"):
        doorlib.door_validate({**door, "pages": [{**door["pages"][0], "labels": {"xx": "?"}}]})
    words = {"GIF工房": ["GIF studio", "Atelier GIF", "Taller GIF", "Oficina GIF", "استوديو GIF", "GIF 工坊", "Студия GIF", "Studio GIF", "GIF-Werkstatt", "Studio ya GIF"]}
    assert chromelib.chrome_validate({"words": words})["words"] == words and 'data-words="{&quot;GIF工房&quot;:[&quot;GIF studio&quot;' in chromelib.chrome_html({"words": words})
    for bad in ({"GIF工房": ["one"]}, {"": words["GIF工房"]}, {f"w{i}": words["GIF工房"] for i in range(65)}, ["GIF工房"]):
        with pytest.raises(ValueError):
            chromelib.chrome_validate({"words": bad})
    plain = pagelib.add_part(pagelib.render_document(trusted_html="<main><p>x</p></main>", title="t"), componentslib.component_parts("chrome"), at="top")
    assert carried(plain) == set(chromelib._CHROME_WORDS) - {"about", "about2"}                            # add_part keeps a page's body words only


COORD_SPEC = {"id": "map", "point": {"lat": 35.68134, "lon": 139.7665, "label": "東京駅"}, "radius": 100, "pins": "site-map-pins/1", "share": True,
              "places": [{"id": "tokyo-station", "label": "東京駅 <丸の内>", "lat": 35.68134, "lon": 139.7665, "href": "#cities-spot-station"},
                         {"id": "tokyo-tower", "label": "東京タワー", "lat": 35.658581, "lon": 139.745433}],
              "words": {"title": "📍 地点", "pin": "📌 ピン留め", "r0": "地点のみ", "valid": "有効です。", "radius": "半径: {n} m"}}


def test_the_coordinate_tool_takes_places_pins_and_share_from_a_spec():
    """📍 coordinates_html(spec): both forms use the same workspace; a spec adds the list of places, 📌 pins, open / copy / share and
    the words of another language, each only when asked for. Everything is escaped and the fields' ids follow ``id``."""
    plain = coordlib.coordinates_html()
    assert plain.startswith('<section class="ui-panel ui-coord" id="coord" data-ui-coord><h2>Coordinates</h2>') and plain.endswith("<dl data-out></dl></div></div></section>")
    assert plain == componentslib.component_parts("coordinates")["html"] == coordlib.coordinates_html(None)
    for word in ("data-words", "data-places", "data-pins", "data-link", "data-name", "data-open", "data-share", "<details", 'value="0"'):
        assert word not in plain, word
    assert plain.count('type="radio"') == 6 and 'value="100" checked' in plain and 'value="35.681236"' in plain
    full = coordlib.coordinates_html(COORD_SPEC)
    assert full.startswith('<section class="ui-panel ui-coord" id="map" data-ui-coord data-words=') and '<h2>📍 地点</h2>' in full
    assert ' translate="no"' in full[:full.index(">")] and "translate" not in plain            # 🌐 its own words stay its own (a chrome would read 地点 as "places")
    assert 'data-pins="site-map-pins/1" data-link>' in full and '<option value="tokyo-station" selected>東京駅 &lt;丸の内&gt;</option>' in full
    assert json.loads(html.unescape(re.search(r"data-places='([^']*)'", full)[1]))[0] == COORD_SPEC["places"][0]
    assert json.loads(html.unescape(re.search(r"data-words='([^']*)'", full)[1])) == COORD_SPEC["words"]
    assert 'id="map-lat" data-lat value="35.681340"' in full and 'id="map-name" data-name maxlength="80" autocomplete="off" value="東京駅"' in full
    assert full.count('type="radio" name="map-preset"') == 7 and '<input type="radio" name="map-preset" value="0"> 地点のみ</label>' in full       # 0: the point only
    assert '<button class="ui-button" type="button" data-pin>📌 ピン留め</button>' in full and full.count("data-copy=") == 3 and 'data-share data-chrome-share="Share"' in full
    assert full.count('target="_blank" rel="noopener noreferrer"') == 3 and '<a class="ui-button" data-open="place" target="_blank" rel="noopener noreferrer" data-chrome-copy="Open this place" data-chrome-share hidden>' in full
    # 📤 a chrome's share takes its copies: the point link, the open links (🔗 + their address) and the share text; the address buttons are the links' twins
    assert re.findall(r'<(a|button|textarea)\b[^>]*data-chrome-copy="([^"]+)" data-chrome-share', full) == [
        ("button", "Copy the link to this point"), ("a", "Open Google Maps"), ("a", "Open Apple Maps"), ("a", "Open this place"), ("textarea", "Text to share")]
    assert full.count("data-chrome-twin") == 2 and "data-chrome-copy" not in plain
    assert 'data-chrome-share></textarea><dl data-out></dl></details></div></div></section>' in full and "<details><summary>All formats</summary><label" in full
    # One workspace, grouped input fields, and one shared result surface, for both variants.
    for markup in (plain, full):
        assert markup.count('class="ui-coord-workspace"') == markup.count('class="ui-coord-result"') == 1
        assert 'data-point-preview aria-live="polite"' in markup
        assert markup.index('data-lat ') < markup.index('data-lon ') < markup.index('data-url ') < markup.index('data-point-preview') < markup.index('data-out')
        assert markup.index('data-use-url') < markup.index('data-status') < markup.index('data-radius ') < markup.index('data-point-preview')
        assert len(re.findall(r'\bid="([^"]+)"', markup)) == len(set(re.findall(r'\bid="([^"]+)"', markup)))
    assert full.index('data-point-preview') < full.index('data-pin>') < full.index('data-pins-list')
    for part, spec in (("data-place", {"places": COORD_SPEC["places"]}), ("data-pins-list", {"pins": "x/1"}), ("data-share-text", {"share": True})):
        only = coordlib.coordinates_html(spec)
        assert part in only and sum(word in only for word in ("data-place>", "data-pins-list", "data-share-text")) == 1, part
    assert "data-name" not in coordlib.coordinates_html({"places": COORD_SPEC["places"]}) and "data-link" not in coordlib.coordinates_html({"words": {"title": "T"}})
    assert coordlib.coordinates_validate(None)["point"] == {"lat": 35.681236, "lon": 139.767125, "label": ""} and "pins" not in coordlib.coordinates_validate({})
    assert "bindCoordinates" in componentslib.component_document("coordinates", COORD_SPEC) and 'id="map-share"' in componentslib.component_document("coordinates", COORD_SPEC)
    for bad in ([], {"extra": 1}, {"id": "Map"}, {"words": {"a": ""}}, {"words": {"a": "x" * 121}}, {"radius": 50}, {"radius": True}, {"share": 1}, {"pins": "My Pins"},
                {"point": {"lat": 91, "lon": 0}}, {"point": {"lat": "35", "lon": 139}}, {"point": {"lat": 35, "lon": 139, "zoom": 1}}, {"places": {}},
                {"places": [{"id": "a", "label": "", "lat": 0, "lon": 0}]}, {"places": [{"id": "a", "label": "A", "lat": 0, "lon": 181}]},
                {"places": [{"id": "a", "label": "A", "lat": 0, "lon": 0, "href": "javascript:alert(1)"}]}, {"places": [{"id": "a", "label": "A", "lat": True, "lon": 0}]},
                {"places": [{"id": "a", "label": "A", "lat": 0, "lon": 0}] * 2}, {"places": [{"id": f"p{i}", "label": "A", "lat": 0, "lon": 0} for i in range(201)]}):
        with pytest.raises(ValueError):
            coordlib.coordinates_validate(bad)


def test_coordinate_initial_place_matches_rendered_point_before_script():
    def place(id, lat, lon, label="Place"):
        return {"id": id, "label": label, "lat": lat, "lon": lon}

    cases = [
        (35.6813401, 139.7665001, [place("first", 35.68134, 139.7665, "<&>"),
                                 place("duplicate", 35.6813402, 139.7665002)], "first"),
        (35.681341, 139.7665, [place("other", 35.68134, 139.7665)], None),
        (-0.0000001, 0, [place("tiny", -0.0000001, 0), place("zero", -0.0, 0)], "zero"),
        (0, 0, [place("tiny", -0.0000001, 0)], None),
        (0, 0, [], None),
    ]
    for lat, lon, places, expected in cases:
        fragment = coordlib.coordinates_html({"point": {"lat": lat, "lon": lon}, "places": places})
        assert ('data-place>' in fragment) is bool(places)
        assert re.findall(r'<option value="([^"]+)" selected>', fragment) == ([expected] if expected else [])
        if expected == "first":
            assert 'selected>&lt;&amp;&gt;</option>' in fragment


def test_node26_the_coordinate_tools_pins_links_and_distances():
    """📍 coordinates.js: the distance between two points equals Python's haversine, a pin is checked before it is kept, and the link to a
    point carries it in the address (and another #fragment for a place of the same page)."""
    node26()
    points = [(35.681236, 139.767125, 35.658581, 139.745433), (0.0, 0.0, 0.0, 180.0), (89.9, 10.0, -89.9, -170.0), (51.5007, -0.1246, 48.8584, 2.2945), (35.0, 139.0, 35.0, 139.0)]

    def haversine(a, b, c, d):
        h = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
        return 2 * coordlib.EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, h))))
    harness = r"""
import assert from 'node:assert/strict';
import {distanceMeters, checkedPin, pointLink} from './js/coordinates.js';
const got = data.points.map(([a, b, c, d]) => distanceMeters({lat: a, lon: b}, {lat: c, lon: d}));
got.forEach((meters, i) => assert.ok(Math.abs(meters - data.expected[i]) <= 1e-6 * Math.max(1, data.expected[i]), i + ': ' + meters + ' / ' + data.expected[i]));
assert.deepEqual(checkedPin({lat: 35, lon: '139.5', label: 'x'.repeat(90), radius_m: 0, extra: 1}), {lat: 35, lon: 139.5, label: 'x'.repeat(80), radius_m: 0});
for (const bad of [null, 1, {}, {lat: 91, lon: 0, label: '', radius_m: 1}, {lat: 0, lon: 0, label: 1, radius_m: 1}, {lat: 0, lon: 0, label: '', radius_m: -1},
                   {lat: 0, lon: 0, label: '', radius_m: Infinity}, {lat: 0, lon: 0, label: '', radius_m: '5'}]) assert.throws(() => checkedPin(bad));
const pin = {lat: 35.68134, lon: 139.7665, label: '東京駅 & 丸の内', radius_m: 350};
assert.equal(pointLink(pin, 'https://x.test/tools/?old=1#maps'), 'https://x.test/tools/?lat=35.681340&lon=139.766500&name=%E6%9D%B1%E4%BA%AC%E9%A7%85+%26+%E4%B8%B8%E3%81%AE%E5%86%85&radius_m=350#maps');
assert.equal(new URL(pointLink(pin, 'https://x.test/tools/#maps', 'cities-spot-station')).hash, '#cities-spot-station');
assert.equal(new URL(pointLink(pin, 'https://x.test/a')).searchParams.get('name'), pin.label);
console.log('ok');
"""
    data = {"points": points, "expected": [haversine(*row) for row in points]}
    assert node_js(f"const data={json.dumps(data)};\n" + harness.replace("import assert", "\nimport assert", 1)).stdout.strip() == "ok"


def test_coordinate_route_markup_uses_local_catalogue_no_sharing_or_tracking():
    spec = {"id": "line", "point": {"lat": 0, "lon": 0, "label": "A"}, "end": {"lat": 0, "lon": 1, "label": "B"},
            "places": [{"id":"a","label":"A","lat":0,"lon":0},
                       {"id":"b","label":"B","lat":0,"lon":1},
                       {"id":"c","label":"<img src=x>","lat":.01,"lon":.5}], "landmarks":["c"]}
    markup = coordlib.coordinate_route_html(spec)
    assert "data-coordinate-route=" in markup and 'data-route-map viewBox="0 0 360 280"' in markup
    assert "&lt;img src=x&gt;" in markup and "<img src=x>" not in markup
    assert 'value="A"' in markup and 'value="B"' in markup
    assert all(x not in markup for x in ("data-share", "data-pin", "geolocation"))
    assert all(x not in sourceslib.js_source("coordinate-route.js") for x in ("fetch(", "geolocation.", "navigator.", "localStorage", "sendBeacon", "innerHTML"))
    for bad in ({**spec, "end":{"lat":91,"lon":0}}, {**spec,"landmarks":["absent"]}, {**spec,"landmarks":["c","c"]}, {**spec,"share":True},
                {**spec,"words":{"directions":"N"}}):
        with pytest.raises(ValueError):
            coordlib.coordinate_route_html(bad)


def test_node26_coordinate_route_true_bearings_and_corridor():
    harness = r"""
import assert from 'node:assert/strict';
import {referenceLine,referenceBearing,referenceOffset,corridorLandmarks,resolveReferencePoint} from './js/coordinate-route.js';
const p=(lat,lon,id="")=>({lat,lon,id,label:id}), close=(a,b,tol=1e-6)=>assert.ok(Math.abs(a-b)<=tol, a+" != "+b);
const A=p(0,0,"A"),B=p(0,1,"B"), R=6371008.8, one=R*Math.PI/180;
const line=referenceLine(A,B);
close(line.distance_m,one);close(line.bearing,90);close(line.reverse,270);
close(referenceBearing(p(0,179),p(0,-179)),90);
close(referenceLine(p(0,179),p(0,-179)).distance_m,2*one);
close(referenceBearing(A,p(1,0)),0);close(referenceBearing(A,p(-1,0)),180);
const direct=referenceLine(p(51.5,-.12),p(48.86,2.35));
assert.ok(Math.abs((direct.bearing+180)%360-direct.reverse)>1);
for(const sign of [1,-1]){
 const q=referenceOffset(A,B,p(sign*.01,.5));
 close(q.along_m,one/2);close(q.cross_m,sign*one/100);assert.equal(q.position,"between");
}
assert.equal(referenceOffset(A,B,p(0,-.01)).position,"before");
assert.equal(referenceOffset(A,B,p(0,1.01)).position,"after");
const K=[A,B,p(.001,.7,"1"),p(-.002,.3,"2"),p(.02,.6,"far"),p(0,1.1,"late"),p(0,-.1,"early"),p(.004,.9,"3"),p(.005,.1,"4")];
assert.deepEqual(corridorLandmarks(A,B,K,1000).map(x=>x.id),["2","1","3"]);
assert.deepEqual(corridorLandmarks(B,A,K,1000).map(x=>x.id),["3","1","2"]);
assert.deepEqual(corridorLandmarks(A,B,K,0),[]);
assert.deepEqual(corridorLandmarks(A,B,[],1000),[]);
assert.deepEqual(corridorLandmarks(p(0,179),p(0,-179),[p(.001,180,"seam")],1000).map(x=>x.id),["seam"]);
close(referenceOffset(p(0,179),p(0,-179),p(.01,180)).cross_m,one/100);
for(const bad of [A,p(0,180),p(90,0),p(91,0)])assert.throws(()=>referenceLine(A,bad));
assert.throws(()=>referenceOffset(A,B,p(90,0)));
assert.throws(()=>corridorLandmarks(A,B,K,NaN));
const names=[p(35.1,139.2,"東京駅"),p(35.12,139.22,"東京大学")];
assert.equal(resolveReferencePoint("東京駅",names).lat,35.1);
assert.equal(resolveReferencePoint("大学",names).lon,139.22);
assert.throws(()=>resolveReferencePoint("東京",names),/ambiguous/);
assert.throws(()=>resolveReferencePoint("未知",names),/no_point/);
close(resolveReferencePoint("３５．１，１３９．２",names).lat,35.1);
close(resolveReferencePoint("https://maps.apple.com/?ll=35.1%2C139.2",names).lon,139.2);
assert.throws(()=>resolveReferencePoint("91,139",names));
console.log("ok");
"""
    assert node_js(harness).stdout.strip() == "ok"


def test_node26_coordinate_route_label_rows():
    harness = r"""
import assert from 'node:assert/strict';
import {spreadLabelRows} from './js/coordinate-route.js';
const r=(l,t,w=14,h=16)=>({l,t,r:l+w,b:t+h});
const move=(q,d)=>({...q,t:q.t+d,b:q.b+d});
const overlap=(a,b)=>a.l<b.r+2&&a.r>b.l-2&&a.t<b.b+2&&a.b>b.t-2;
const count=qs=>qs.flatMap((a,i)=>qs.slice(i+1).map(b=>overlap(a,b))).filter(Boolean).length;
const markers=[r(100,110,18,18),r(119,110,12,12)];
const bounds=r(2,2,356,276);
assert.deepEqual(spreadLabelRows([r(30,30),r(70,40)],{bounds}),[0,0]);
const crowded=[r(119,101),r(119,101),r(120,102),r(121,103),r(122,104),r(120,103)];
const shifts=spreadLabelRows(crowded,{bounds,obstacles:markers});
assert.ok(shifts.every(Number.isFinite));
const placed=crowded.map((q,i)=>move(q,shifts[i]));
assert.equal(count(crowded),15);
assert.equal(count(placed),0);
assert.ok(placed.every(q=>markers.every(m=>!overlap(q,m))));
assert.ok(placed.every(q=>q.l>=bounds.l&&q.r<=bounds.r&&q.t>=bounds.t&&q.b<=bounds.b));
assert.deepEqual(spreadLabelRows(crowded,{bounds,obstacles:markers}),shifts);
// A narrower display with fewer available rows must not change marker x/y or overlap labels.
const narrow=r(0,0,40,38), clustered=[r(4,1),r(4,1),r(4,1)];
assert.deepEqual(spreadLabelRows(clustered,{bounds:narrow}),[0,18,null]);
assert.deepEqual(spreadLabelRows([r(-1,1),r(10,10,5,50)],{bounds:narrow}),[null,null]);
assert.deepEqual(spreadLabelRows([]),[]);
assert.deepEqual(spreadLabelRows([r(11,11),r(11,11),r(11,11)],{downOnly:true}),[0,18,36]);
assert.throws(()=>spreadLabelRows([r(NaN,1)]));assert.throws(()=>spreadLabelRows([r(0,0,-1,1)]));
assert.throws(()=>spreadLabelRows([r(0,0)],{gap:-1}));assert.throws(()=>spreadLabelRows([], {bounds:r(1,1,0,0)}));
console.log("ok");
"""
    assert node_js(harness).stdout.strip() == "ok"


def test_the_chrome_sheet_is_plain_and_its_module_asks_the_network_for_nothing():
    css, js = sourceslib.css_source("chrome.css"), sourceslib.js_source("chrome.js")
    assert "@layer" not in css and ".ui-chrome .ui-world-side{" in css and "@keyframes ui-board-scroll{" in css
    track = re.search(r":where\(\.ui-chrome\) \.ui-board-track\{([^}]*)\}", css)[1]         # 🌫 the ticker's ends fade, never a hard cut (#627)
    assert "overflow:hidden" in track and "padding-inline:16px" in track and "mask-image:linear-gradient(90deg,transparent,#000 16px," in track
    assert "contain:paint" in track and "-webkit-mask-image:" in track                       # 🕰 never painted over the clock, which sits above (#761)
    assert "position:relative;z-index:1;" in re.search(r":where\(\.ui-chrome\) \.ui-board-clock\{([^}]*)\}", css)[1]
    assert ":where(.ui-chrome) .ui-board-clock+.ui-board-track{margin-inline-start:8px}" in css
    reduced = css[css.index("@media(prefers-reduced-motion:reduce){:where(.ui-chrome)"):]   # ⏸️ standing still, it scrolls sideways instead
    assert ":where(.ui-chrome) .ui-board-track{overflow-x:auto}}" in reduced
    assert ".ui-chrome[data-motion-paused] .ui-board-track{overflow-x:auto}" in css
    selectors = [part for head in re.findall(r"(?:^|(?<=[{}]))([^{}@]+)(?=\{)", css) if head not in ("from", "to")
                 for part in re.sub(r"\((?:[^()]|\([^()]*\))*\)", "()", head.replace(":where(.ui-chrome)", "§")).split(",")]   # commas inside :has(…) stay
    assert selectors and all(s.startswith(("§", ".ui-chrome")) for s in selectors), [s for s in selectors if not s.startswith(("§", ".ui-chrome"))]
    assert ":where(.ui-chrome).ui-world-head{" in css                         # the root is .ui-chrome.ui-world-head: no space there
    for map_only in (".ui-floor", ".ui-spot", ".ui-player", ".ui-sheet{", ".ui-world-view", ".ui-world-dpad", ".ui-prop"):
        assert map_only not in css, map_only
    for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "sessionStorage", "indexedDB", "cookie"):
        assert word not in js, word
    assert js.count("import(") == 1 and "import(new URL(module,document.baseURI).href)" in js      # 🔳 the qr module a site names in its spell, at a press
    assert sorted(set(re.findall(r"save\(\{(\w+)", js))) == ["fav", "lang", "switches"] and "'ui-chrome:'+el.id" in js      # ⭐, 🌐 and 🔘 the switches,
    # 💾 keeper: itself, the shell, opt-in local header face, 🎨, then 📜 (💾 and 📂 use the same).
    assert re.findall(r"keeper\((\w+)\)", js) == ["key", "slot", "key", "key", "k", "k", "key"]
    assert 'key="pswb-theme"' in js and "key='pswb-header-face:'+scope,[read,write]=keeper(key)" in js
    assert js.startswith('const CHROME_LANGS=["ja","en",') and "export function bindChrome" in js
    page = pagelib.add_part(pagelib.render_document(trusted_html="<main><h1>t</h1></main>", title="t", css=sourceslib.bundled_css()),
                       componentslib.component_parts("chrome", CHROME), at="top", scope=".ui-chrome")
    assert re.search(r'<body[^>]*><div class="ui-chrome ui-world-head"', page) and page.rstrip().endswith("bindChrome();\n</script></body></html>")


def test_board_clock_projects_one_observed_instant():
    cases = [[0, 0, "00:00:00"], [86399, 540, "08:59:59"],
             [1800000000.7, -210, "04:30:00"], [86399.75, 345, "05:44:59"]]
    assert [sharedlib.board_clock(n, o)["clock"] for n, o, _ in cases] == [c[2] for c in cases]
    for n, o in [(True, 0), (float("nan"), 0), (float("inf"), 0), (-1, 0), (0, 841), (0, True), (0, .5)]:
        with pytest.raises(ValueError):
            sharedlib.board_clock(n, o)
    node26()
    result = node_js(r"""
import assert from 'node:assert/strict';
import {boardClock, clockObservation, bindBoard} from './js/chrome.js';
const fixed=clockObservation(new Date("2026-12-15T18:20:59.000Z"),345);
assert.deepEqual(fixed,{unix_seconds:1797358859, observed_at_utc:"2026-12-15T18:20:59.000Z",
  local_time:"2026-12-16T00:05:59.000+05:45",timezone:null,offset_minutes:345});
assert.equal(boardClock(fixed.unix_seconds,fixed.offset_minutes).clock,"00:05:59");
const local=clockObservation(new Date("2026-12-15T18:20:59.000Z"));
assert.equal(Date.parse(local.local_time),Date.parse(local.observed_at_utc));
assert.equal(local.timezone,Intl.DateTimeFormat().resolvedOptions().timeZone||null);
const NativeDate=Date, start=NativeDate.parse("2026-12-15T03:59:59.900Z");
let reads=0, tick;
globalThis.Date=class extends NativeDate {
  constructor(...args){super(...(args.length?args:[start+200*reads++]));}
};
globalThis.setInterval=fn=>{tick=fn;return 1};
globalThis.clearInterval=()=>{};
const clock={},chip={},transition=Math.floor(start/1000)+1,
  zone={dataset:{zoneId:"zone",rows:JSON.stringify([0,0,transition,60])},querySelector:()=>chip};
const board={dataset:{offset:"540",offsetLabel:""},isConnected:true,
  querySelector:s=>s==="[data-clock]"?clock:null,
  querySelectorAll:s=>s==="[data-zone-id]"?[zone]:[]};
bindBoard(board);
assert.equal(reads,1);
assert.equal(clock.textContent,"12:59:59 UTC+9");
assert.equal(chip.textContent,"03:59");
tick();
assert.equal(reads,2);
assert.equal(clock.textContent,"13:00:00 UTC+9");
assert.equal(chip.textContent,"05:00");
console.log("ok");
""")
    assert result.stdout.strip() == "ok"


def test_node26_the_chrome_counts_seconds_and_binds_a_fake_page():
    """The board's clock in seconds, explicit menu dismissal, 🗒️ this page and its sections, ⭐ of another page kept (unsafe entries dropped), ⋯ ⬇️, ⏯️, 📋 🕘 typed text."""
    node26()
    harness = r"""
import assert from 'node:assert/strict';
import {boardClock, bindChrome} from './js/chrome.js';
assert.deepEqual(data.map(([n,o])=>boardClock(n,o).clock),data.map(c=>c[2]));
// A small tree: enough of the DOM for bindChrome (append / prepend / replaceChildren, one-level queries, href → origin, pathname, hash).
const find=(n,test,out=[])=>{for(const k of n.kids){if(k.kids){if(test(k))out.push(k);find(k,test,out)}}return out};
const is=s=>k=>s==='a'?k.tag==='a':s==='button'?k.tag==='button':s==='.ui-world-star'?k.className==='ui-world-star':false;
const node=(tag='div',extra={})=>{const n={tag,dataset:{},attrs:{},events:{},kids:[],hidden:true,open:false,className:'',parentElement:null,
 addEventListener(e,f){this.events[e]=f},setAttribute(k,v){this.attrs[k]=v},hasAttribute(k){return k in this.attrs},
 toggleAttribute(k){if(k in this.attrs){delete this.attrs[k];return false}this.attrs[k]='';return true},
 take(c){return c.map(k=>{k=typeof k==='string'?{textContent:k}:k;k.parentElement=this;return k})},
 append(...c){this.kids.push(...this.take(c))},prepend(...c){this.kids.unshift(...this.take(c))},replaceChildren(...c){this.kids=this.take(c)},
 querySelector(s){return find(this,is(s))[0]??null},querySelectorAll(s){return find(this,is(s))},contains(){return false},
 closest(s){for(let p=this;p;p=p.parentElement)if((s==='.ui-world-star'&&p.className==='ui-world-star')||(s==='.ui-world-rows a'&&p.tag==='a'))return p;return null},
 get lastChild(){return this.kids.at(-1)},get textContent(){return this.text??this.kids.map(k=>k.textContent).join('')},set textContent(v){this.text=v;this.kids=[]},
 set href(v){const u=new URL(v,location.origin+location.pathname);this.url=u.href;this.origin=u.origin;this.pathname=u.pathname;this.hash=u.hash},get href(){return this.url},...extra};return n};
const store={'ui-chrome:tools-chrome':JSON.stringify({fav:[{href:'/tools/flow/#part',label:'流れ › 部品'},{href:'javascript:alert(1)',label:'x'},{href:'//evil.test/',label:'y'},{href:'/tools/gif/',label:5}]})};
globalThis.localStorage={getItem:k=>store[k]??null,setItem:(k,v)=>{store[k]=v}};
globalThis.location={origin:'https://x.test',pathname:'/tools/gif/index.html'};
globalThis.setInterval=()=>0;globalThis.clearInterval=()=>{};let scrolled=null;globalThis.scrollTo=o=>{scrolled=o};
const menus=[node(),node(),node()],clock=node(),pause=node('button',{dataset:{pause:'⏯️',resume:'▶️'}}),spots=node('ul'),favs=node('ul');
const given=node('li'),link=node('a'),star=node('button');star.className='ui-world-star';link.href='#export';link.append(node('span'),'🧾 出力のしかた');given.append(link,star);spots.append(given);
const board=node('div',{isConnected:true,querySelector:s=>s==='[data-clock]'?clock:null});board.dataset.offset='540';
const el=node('div',{id:'tools-chrome',querySelector:s=>s==='.ui-board'?board:s==='.ui-world-pause'?pause:s==='.ui-world-spots'?spots:s==='.ui-world-favs'?favs:null,
 querySelectorAll:s=>s==='.ui-world-menu'?menus:[]});
const heading=node('h2',{id:'',tagName:'H2'});heading.textContent=' 地点 ';
const heard=[],docOn={};
globalThis.document={title:' 🎞 GIF工房 ',body:{dataset:{}},documentElement:{scrollHeight:4096},querySelectorAll:s=>s==='[data-ui-chrome]'?[el]:s==='main :is(h2,h3,h4)'?[heading]:[],addEventListener(t,f){docOn[t]=f},createElement:t=>node(t),dispatchEvent:e=>heard.push(e.type==='ui-lang'?[e.type,e.detail.lang,e.detail.word('in',5)]:[e.type,e.detail.id,...(e.type==='ui-chrome-fav-remove'?[e.detail.href]:[])])};
assert.deepEqual(bindChrome(),[el]);assert.equal(el.dataset.js,'');assert.equal(el.dataset.favRemove,'');
assert.match(clock.textContent,/^\d\d:\d\d:\d\d$/);
assert.deepEqual(menus.map(m=>m.hidden),[false,false,false]);
menus[0].open=true;menus[1].open=true;   // native group exclusivity is tested in a browser; this fake tree checks explicit dismissal only
el.events.keydown({key:'Escape'});assert.deepEqual(menus.map(m=>m.open),[false,false,false]);
// 🗒️ this page: itself (📍), its sections, then the row the page gave
const rows=spots.querySelectorAll('a');
assert.deepEqual(rows.map(a=>[a.href,a.textContent]),[['#','📍🎞 GIF工房'],['#tools-chrome-part-1','地点'],['#export','🧾 出力のしかた']].map(([h,t])=>[new URL(h,location.origin+location.pathname).href,t]));
assert.equal(rows[0].attrs['aria-current'],'page');assert.equal(heading.id,'tools-chrome-part-1');
// ⭐ what was kept: a place of another tool page; the unsafe and the broken entries are dropped
assert.deepEqual(favs.querySelectorAll('a').map(a=>[a.href,a.textContent]),[[location.origin+'/tools/flow/#part','流れ › 部品']]);
const press=b=>el.events.click({target:b}),stars=()=>spots.querySelectorAll('.ui-world-star').map(b=>b.textContent).join('');
assert.equal(stars(),'☆☆☆');
press(spots.querySelectorAll('.ui-world-star')[1]);assert.equal(stars(),'☆★☆');                    // a section: "page › section", at its path on the site
press(spots.querySelectorAll('.ui-world-star')[0]);assert.equal(stars(),'★★☆');                    // the page itself (index.html and / are one page)
assert.deepEqual(JSON.parse(store['ui-chrome:tools-chrome']).fav,[{href:'/tools/flow/#part',label:'流れ › 部品'},{href:'/tools/gif/#tools-chrome-part-1',label:'🎞 GIF工房 › 地点'},{href:'/tools/gif/',label:'🎞 GIF工房'}]);
assert.deepEqual(favs.querySelectorAll('a').map(a=>a.textContent),['流れ › 部品','🎞 GIF工房 › 地点','📍🎞 GIF工房']);
press(favs.querySelectorAll('.ui-world-star')[0]);                                                 // ★ in the ⭐ panel: gone, here and in 🗒️
assert.deepEqual(JSON.parse(store['ui-chrome:tools-chrome']).fav.map(f=>f.href),['/tools/gif/#tools-chrome-part-1','/tools/gif/']);
const starred=(href,label,on)=>docOn['ui-chrome-fav']({detail:{href,label,on}}),hrefs=()=>JSON.parse(store['ui-chrome:tools-chrome']).fav.map(f=>f.href);
starred('#village-spot-gate','🌍 村 › 🚪 門',true);starred('#village-spot-gate','🌍 Village › 🚪 Gate',true);   // update the label without duplicating the entry
starred('javascript:alert(1)','x',true);starred('//example.test/','y',true);starred(5,'z',true);       // not a place: ignored
assert.deepEqual(hrefs(),['/tools/gif/#tools-chrome-part-1','/tools/gif/','/tools/gif/#village-spot-gate']);
assert.equal(favs.querySelectorAll('a').at(-1).textContent,'🌍 Village › 🚪 Gate');
starred('#village-spot-gate','🌍 村 › 🚪 門',false);assert.deepEqual(hrefs(),['/tools/gif/#tools-chrome-part-1','/tools/gif/']);   // and drops it
starred('https://example.test/guide','HTTPS',true);assert.equal(hrefs().at(-1),'https://example.test/guide');
starred('https://example.test/guide','',false);
menus[2].open=true;el.events.click({target:node('button',{dataset:{scroll:'bottom'},closest(s){return s==='[data-scroll]'?this:null}})});
assert.deepEqual(scrolled,{top:4096,behavior:'smooth'});assert.equal(menus[2].open,false);         // ⋯ ⬇️
pause.events.click();assert.equal('data-motion-paused' in el.attrs,true);assert.equal(pause.textContent,'▶️');assert.equal(pause.attrs['aria-pressed'],'true');
pause.events.click();assert.equal('data-motion-paused' in el.attrs,false);assert.equal(pause.textContent,'⏯️');
assert.deepEqual(Object.keys(JSON.parse(store['ui-chrome:tools-chrome'])),['fav']);                 // ⭐ only; 🌐 was not touched
assert.deepEqual(heard,[['ui-lang','ja','あと5分'],['ui-chrome-ready','tools-chrome'],['ui-chrome-fav-remove','tools-chrome','/tools/flow/#part']]);                                                // 🌐 told the page its language once, with its words; then that it is bound (a screen says its view again)
const managed=(href,on)=>docOn['ui-chrome-fav']({detail:{href,label:'Owned favorite',on,managed:true}});
const owned='/tools/gif/#owned';
managed(owned,true);
for(let n=4;n<=33;n++){
 starred('/other/#part-'+n,'Place '+n,true);
 if(n>=31){assert.equal(hrefs().length,n);assert.equal(favs.querySelectorAll('a').length,Math.min(32,n))}
}
assert.equal(heard.length,3);  // a hidden row never reports a removal
press(favs.querySelectorAll('a').find(a=>a.pathname+a.hash===owned).parentElement.querySelector('button'));
assert.equal(heard.at(-1)[2],owned);
assert.deepEqual(JSON.parse(store['ui-chrome:tools-chrome']).favRemoved,[owned]);
managed(owned,true);  // the owner republishes a removed favorite
assert.equal(heard.at(-1)[2],owned);
assert.equal(hrefs().includes(owned),false);
managed(owned,false);  // the owner acknowledges
assert.deepEqual(JSON.parse(store['ui-chrome:tools-chrome']).favRemoved,[]);
managed(owned,true);
assert.equal(hrefs().at(-1),owned);
const ownerLabel=favs.querySelectorAll('a').at(-1).textContent;
starred(owned,'not the owner',true);
assert.equal(favs.querySelectorAll('a').at(-1).textContent,ownerLabel);
// 📋 🕘 typed into the page's fields: a bare autocomplete="off" (a search box) is kept; a secret's token (any case, after another) or data-chrome-private is not
const field=(value,autocomplete,extra={})=>({value,readOnly:false,matches:()=>true,closest:()=>null,getAttribute:k=>k==='autocomplete'?autocomplete??null:null,...extra});
for(const f of [field('123456','one-time-code'),field('4242','section-pay cc-number'),field('pw','NEW-PASSWORD'),field('cur','current-password'),
 field('mine','off',{closest:s=>s==='[data-chrome-private]'?{}:null}),field('fixed','off',{readOnly:true}),field('plain'),field('検索語','off')])docOn.change({target:f});
assert.deepEqual(JSON.parse(store['pswb-clip']),['検索語','plain']);
assert.deepEqual(bindChrome(),[el]);  // bound once
console.log('ok');
"""
    cases = [[0, 0, "00:00:00"], [86399, 540, "08:59:59"], [1800000000.7, -210, "04:30:00"], [59, 0, "00:00:59"]]
    assert node_js(f"const data={json.dumps(cases)};\n" + harness.replace("import assert", "\nimport assert", 1)).stdout.strip() == "ok"


def test_scroll_regions_are_marked_in_python_and_enhanced_by_one_module():
    row = partslib.scroll_html("<button>a</button><button>b</button>", label='Views "top"', id="views")
    assert row == '<div class="ui-shell-scroll" data-ui-scroll="row" data-scroll-label="Views &quot;top&quot;" id="views"><button>a</button><button>b</button></div>'
    assert 'data-ui-scroll="table"' in partslib.scroll_html("<table></table>", label="Records", kind="table")
    for bad in ({"kind": "grid"}, {"label": " "}, {"id": "a b"}):
        with pytest.raises(ValueError):
            partslib.scroll_html("<p></p>", **{"label": "x", **bad})
    module, sheet = sourceslib.js_source("scroll.js"), sourceslib.css_source("scroll.css")
    assert "export function bindScroll" in module and module.rstrip().endswith('if(typeof document!=="undefined")bindScroll();')
    assert "fetch(" not in module and "localStorage" not in module                       # nothing sent, nothing stored
    for name in ("ui-scroll-row", "ui-scroll-table", "ui-scroll-arrow", "ui-scroll-bar", "ui-scroll-top", "ui-scroll-left", "ui-scroll-over"):
        assert name in module and "." + name in sheet                                     # every class the module sets has a rule
    assert "#" not in sheet.replace("#{", "")                                             # colours are tokens only
    assert sheet in sourceslib.bundled_css()


def test_toast_region_keeps_its_live_lines_and_the_module_shows_and_closes():
    """🍞 toast_html (#269 07): a polite status line and an alert line that are always there, an empty list, and the close words for toast.js."""
    assert partslib.toast_html() == (
        '<section class="ui-toasts" data-ui-toasts aria-label="通知" data-ui-toast-close="閉じる"><p class="ui-visually-hidden" role="status" aria-live="polite" data-ui-toast-polite></p>'
        '<p class="ui-visually-hidden" role="alert" data-ui-toast-alert></p><ol class="ui-toast-list" data-ui-toast-list></ol></section>')
    assert partslib.toast_html(label='"N"', close="<x>", id="news").startswith(
        '<section class="ui-toasts" data-ui-toasts aria-label="&quot;N&quot;" data-ui-toast-close="&lt;x&gt;" id="news">')
    for kwargs in ({"label": ""}, {"close": " "}, {"label": 1}, {"id": "a b"}):
        with pytest.raises(ValueError):
            partslib.toast_html(**kwargs)
    sheet, module = sourceslib.css_source("toast.css"), sourceslib.js_source("toast.js")
    assert sheet in sourceslib.bundled_css() and "#" not in sheet and "animation" not in sheet and "transition" not in sheet   # tokens only, nothing moves
    assert "min-width:44px;min-height:44px" in sheet and "pointer-events:none" in sheet
    assert "export function showToast(" in module and "export function toastTimeout(" in module and 'addEventListener("ui-toast"' in module
    assert "MIN_MS=6000,PER_CHARACTER_MS=80,MAX_MS=20000" in module and "textContent" in module and "innerHTML" not in module   # text, never markup
    assert componentslib.COMPONENTS["toast"] == {"html": "toast_html", "css": ("shared.css", "toast.css"), "js": ("toast.js",)}


def test_the_dial_is_a_registered_component():
    assert sourceslib.css_source("dial.css") == "@layer components{" + sourceslib.DIAL_CSS + "}" and sourceslib.css_source("dial.css") in sourceslib.bundled_css()
    assert sourceslib.js_source("dial.js").rstrip().endswith('if(typeof document!=="undefined")bindDial();')
    parts = componentslib.component_parts("dial", "zoom", minimum=0.1, maximum=4, step=0.05, value=1)
    assert parts["html"] == controlslib.dial_html("zoom", minimum=0.1, maximum=4, step=0.05, value=1)


def test_the_stage_keeps_its_ratio_and_pins_with_css_alone():
    """🖼️ stage_html: a ratio and a label, pinned by default; stage.css fills svg/img/canvas/video and leaves the rest as overlays. No module."""
    assert controlslib.stage_html("<svg></svg>", label='Slide "1"', ratio=(4, 3), id="s") == (
        '<div class="ui-stage" role="region" aria-label="Slide &quot;1&quot;" data-ui-stage="pinned" style="--ui-stage-w:4;--ui-stage-h:3" id="s"><svg></svg></div>')
    assert controlslib.stage_html("<p></p>", label="Photo", pin=False) == '<div class="ui-stage" role="region" aria-label="Photo" data-ui-stage="free"><p></p></div>'  # 16:9: no style attribute
    for bad in ({"ratio": (16, 0)}, {"ratio": (16.0, 9)}, {"label": " "}, {"id": "a b"}):
        with pytest.raises(ValueError):
            controlslib.stage_html("<p></p>", **{"label": "x", **bad})
    sheet = sourceslib.css_source("stage.css")
    assert sheet.startswith("@layer components{") and sourceslib.bundled_css().count(sheet) == 1 and componentslib.COMPONENTS["stage"]["js"] == ()
    assert "position:sticky" in sheet and "aspect-ratio:var(--ui-stage-w)/var(--ui-stage-h)" in sheet and "#" not in sheet   # colours are tokens only


def test_skeleton_keeps_the_outline_of_what_is_coming():
    """🦴 skeleton_html (#269 06): an aria-busy box that says its label, aria-hidden bars of text height, an optional 16:9 block; CSS only."""
    assert formslib.skeleton_html() == (
        '<div class="ui-skeleton" aria-busy="true"><span class="ui-visually-hidden">読み込み中…</span>'
        + '<span class="ui-skeleton-line" aria-hidden="true"></span>' * 3 + '</div>')
    card = formslib.skeleton_html(lines=1, media=True, label="<b>写真</b>", id="photo")
    assert card == ('<div class="ui-skeleton" aria-busy="true" id="photo"><span class="ui-visually-hidden">&lt;b&gt;写真&lt;/b&gt;</span>'
                    '<span class="ui-skeleton-media" aria-hidden="true"></span><span class="ui-skeleton-line" aria-hidden="true"></span></div>')
    assert formslib.skeleton_html(lines=20).count("ui-skeleton-line") == 20
    for kwargs in ({"lines": 0}, {"lines": 21}, {"lines": True}, {"lines": 2.0}, {"media": 1}, {"label": " "}, {"label": None}, {"id": "a b"}):
        with pytest.raises(ValueError):
            formslib.skeleton_html(**kwargs)
    sheet = sourceslib.css_source("skeleton.css")
    assert sheet in sourceslib.bundled_css() and "#" not in sheet and "animation" not in sheet and "aspect-ratio:16/9" in sheet   # tokens only, nothing moves
    assert componentslib.COMPONENTS["skeleton"] == {"html": "skeleton_html", "css": ("shared.css", "skeleton.css"), "js": ()}


def test_the_status_line_is_a_live_region_that_keeps_its_height():
    """📣 status_html: one line of news (what the page just did, or what went wrong), text never markup; CSS only, no module."""
    assert controlslib.status_html() == '<p class="ui-status" role="status" aria-live="polite" data-ui-status-line></p>'
    assert controlslib.status_html("ピン留めしました。", id="map-status") == (
        '<p class="ui-status" role="status" aria-live="polite" data-ui-status-line id="map-status">ピン留めしました。</p>')
    assert controlslib.status_html("<b>bad</b>", tone="error") == (
        '<p class="ui-status" role="alert" data-ui-status-line data-ui-tone="error">&lt;b&gt;bad&lt;/b&gt;</p>')
    for kwargs in ({"tone": "warn"}, {"id": "a b"}):
        with pytest.raises(ValueError):
            controlslib.status_html("x", **kwargs)
    with pytest.raises(ValueError):
        controlslib.status_html(1)
    sheet = sourceslib.css_source("status.css")
    assert sheet.startswith("@layer components{") and sourceslib.bundled_css().count(sheet) == 1 and componentslib.COMPONENTS["status"]["js"] == ()
    assert "min-height:1.5em" in sheet and "var(--ui-danger)" in sheet and "#" not in sheet   # colours are tokens only


def test_busy_indicator_is_a_status_line_beside_an_aria_busy_region():
    """⏳ busy_html (#269 04): the status line stands outside the aria-busy region, so its words are read; off says the done text; a still mark."""
    assert controlslib.busy_html() == (
        '<div class="ui-busy" data-ui-busy="on" data-ui-busy-label="読み込み中…" data-ui-busy-done=""><p class="ui-busy-status" role="status" aria-live="polite">'
        '<span class="ui-busy-mark" aria-hidden="true">⏳</span><span data-ui-busy-text>読み込み中…</span></p>'
        '<div class="ui-busy-body" aria-busy="true" data-ui-busy-body></div></div>')
    off = controlslib.busy_html("<b>保存中</b>", trusted_html="<ul><li>a</li></ul>", busy=False, done="保存しました", id="save")
    assert off == (
        '<div class="ui-busy" data-ui-busy="off" data-ui-busy-label="&lt;b&gt;保存中&lt;/b&gt;" data-ui-busy-done="保存しました" id="save">'
        '<p class="ui-busy-status" role="status" aria-live="polite"><span class="ui-busy-mark" aria-hidden="true" hidden>⏳</span>'
        '<span data-ui-busy-text>保存しました</span></p><div class="ui-busy-body" aria-busy="false" data-ui-busy-body><ul><li>a</li></ul></div></div>')
    for args, kwargs in (((" ",), {}), ((1,), {}), ((), {"done": None}), ((), {"trusted_html": 1}), ((), {"busy": 1}), ((), {"id": "a b"})):
        with pytest.raises(ValueError):
            controlslib.busy_html(*args, **kwargs)
    sheet, module = sourceslib.css_source("busy.css"), sourceslib.js_source("busy.js")
    assert sheet in sourceslib.bundled_css() and "#" not in sheet and "animation:none" in sheet and "@keyframes" not in sheet   # tokens only, nothing moves
    assert "export function setBusy(" in module and 'addEventListener("ui-busy"' in module
    assert componentslib.COMPONENTS["busy"] == {"html": "busy_html", "css": ("busy.css",), "js": ("busy.js",)}


def test_progress_bar_is_a_labelled_native_progress_written_as_given():
    """📊 progress_html (#269 05): value / maximum as given (never rounded), indeterminate without a value, and the checks on both numbers."""
    assert controlslib.progress_html("コピー", id="copy", value=3, maximum=10) == (
        '<div class="ui-progress" data-ui-progress><label for="copy">コピー</label><progress class="ui-progress-bar" id="copy" max="10" value="3">3 / 10</progress>'
        '<output class="ui-progress-text" for="copy" aria-hidden="true">3 / 10</output></div>')
    assert 'max="1" value="0.30000000000000004">0.30000000000000004 / 1<' in controlslib.progress_html("x", id="x", value=0.1 + 0.2)   # not rounded
    assert 'value="0">0 / 1<' in controlslib.progress_html("x", id="x", value=0)
    assert controlslib.progress_html("<i>待ち</i>", id="wait") == (
        '<div class="ui-progress" data-ui-progress><label for="wait">&lt;i&gt;待ち&lt;/i&gt;</label><progress class="ui-progress-bar" id="wait" max="1"></progress>'
        '<output class="ui-progress-text" for="wait" aria-hidden="true"></output></div>')                       # indeterminate: no value
    for args, kwargs in ((("",), {"id": "x"}), ((1,), {"id": "x"}), (("x",), {"id": "a b"}), (("x",), {"id": "x", "value": True}),
                         (("x",), {"id": "x", "value": float("nan")}), (("x",), {"id": "x", "maximum": float("inf")}), (("x",), {"id": "x", "maximum": 0}),
                         (("x",), {"id": "x", "value": -1}), (("x",), {"id": "x", "value": 2, "maximum": 1}), (("x",), {"id": "x", "value": "1"})):
        with pytest.raises(ValueError):
            controlslib.progress_html(*args, **kwargs)
    tinted = controlslib.progress_html("コピー", id="copy", value=3, maximum=10, color="#228466")   # typed attr(): data-color, no inline style
    assert 'data-ui-progress data-color="#228466"><label for="copy">' in tinted and 'value="3">3 / 10<' in tinted and "style=" not in tinted
    assert 'data-ui-progress-shape="ring" data-color="#abc"' in controlslib.progress_html("x", id="x", value=1, shape="ring", color="#abc")
    assert 'data-color="#22846680"' in controlslib.waffle_html("x", id="x", value=1, color="#22846680")
    for bad in ("red", "#12", "#12345", "#1234567", "228466", "#gggggg", 1, ""):
        with pytest.raises(ValueError, match="color"):
            controlslib.progress_html("x", id="x", color=bad)
    sheet = sourceslib.css_source("busy.css")   # colour and filled share read from attributes; unsupported browsers keep the native fill
    assert "--ui-progress-color:var(--ui-accent);--ui-progress-color:attr(data-color type(<color>),var(--ui-accent))" in sheet
    assert "calc(attr(value type(<number>),0)/attr(max type(<number>),1)*100%)" in sheet and ".ui-progress-bar[value]{" in sheet
    assert "export function setProgress(" in sourceslib.js_source("busy.js") and ".ui-progress-bar:indeterminate{" in sourceslib.css_source("busy.css")
    assert componentslib.COMPONENTS["progress"] == {"html": "progress_html", "css": ("busy.css",), "js": ("busy.js",)}


def test_progress_ring_is_the_same_numbers_drawn_as_a_circle():
    """⭕ progress_html(..., shape="ring") (#269 投稿 2-04): the native progress stays for the accessibility tree; a still SVG circle
    uses the same value / maximum as given (pathLength is the maximum, never a rounded percentage); indeterminate is a still dashed ring with the word from the indeterminate argument (default 不定)."""
    assert controlslib.progress_html("コピー", id="copy", value=3, maximum=10, shape="bar") == controlslib.progress_html("コピー", id="copy", value=3, maximum=10)
    html = controlslib.progress_html("書き出し", id="export", value=3, maximum=10, shape="ring")
    assert html == (
        '<div class="ui-progress" data-ui-progress data-ui-progress-shape="ring" data-ui-progress-indeterminate="不定"><label for="export">書き出し</label>'
        '<div class="ui-progress-ring-face"><progress class="ui-progress-bar" id="export" max="10" value="3">3 / 10</progress>'
        '<svg class="ui-progress-ring-svg" viewBox="0 0 36 36" aria-hidden="true" focusable="false">'
        '<circle class="ui-progress-ring-track" cx="18" cy="18" r="14"/>'
        '<circle class="ui-progress-ring-value" cx="18" cy="18" r="14" pathLength="10" stroke-dasharray="3 10" '
        'transform="rotate(-90 18 18)"/></svg></div>'
        '<output class="ui-progress-text" for="export" aria-hidden="true">3 / 10</output></div>')
    float_ring = controlslib.progress_html("x", id="x", value=0.1 + 0.2, shape="ring")
    assert 'pathLength="1" stroke-dasharray="0.30000000000000004 1"' in float_ring          # not rounded
    assert 'value="0.30000000000000004">0.30000000000000004 / 1<' in float_ring
    waiting = controlslib.progress_html("<i>待ち</i>", id="wait", shape="ring")
    assert waiting.startswith('<div class="ui-progress" data-ui-progress data-ui-progress-shape="ring" data-ui-progress-indeterminate="不定"><label for="wait">&lt;i&gt;待ち&lt;/i&gt;</label>')
    assert 'pathLength="24" stroke-dasharray="1 1"' in waiting
    assert ">不定</output>" in waiting
    assert "value=" not in waiting.split("<progress", 1)[1].split(">", 1)[0]
    english = controlslib.progress_html("Export", id="exp", shape="ring", indeterminate="Waiting")
    assert 'data-ui-progress-indeterminate="Waiting"' in english
    assert ">Waiting</output>" in english
    hostile = controlslib.progress_html("x", id="y", shape="ring", indeterminate='hold "on" <b>')
    assert 'data-ui-progress-indeterminate="hold &quot;on&quot; &lt;b&gt;"' in hostile
    assert ">hold &quot;on&quot; &lt;b&gt;</output>" in hostile
    for kwargs in ({"shape": "circle"}, {"shape": ""}, {"shape": None}, {"shape": "BAR"}):
        with pytest.raises(ValueError, match="shape"):
            controlslib.progress_html("x", id="x", **kwargs)
    for kwargs in ({"indeterminate": ""}, {"indeterminate": " "}, {"indeterminate": 1}, {"indeterminate": None}):
        with pytest.raises(ValueError, match="indeterminate"):
            controlslib.progress_html("x", id="x", shape="ring", **kwargs)
    sheet, module = sourceslib.css_source("busy.css"), sourceslib.js_source("busy.js")
    assert "ui-progress-ring-value" in sheet and ".ui-progress[data-ui-progress-shape] .ui-progress-bar{" in sheet   # every shape hides the native bar
    assert "animation" not in sheet.replace("animation:none", "") and "transition" not in sheet
    assert ".ui-progress-ring-track{stroke:GrayText}" in sheet and ".ui-progress-ring-value{stroke:Highlight}" in sheet
    assert "function paintRing(" in module and 'setAttribute("pathLength",String(top))' in module
    assert 'setAttribute("pathLength","24")' in module and 'stroke-dasharray","1 1"' in module
    assert "data-ui-progress-indeterminate" in module and '"不定"' not in module


def test_progress_ticks_tank_and_waffle_are_still_ratios_with_the_same_numbers():
    """📏 shape="ticks", 🫙 shape="tank" and 🧇 waffle_html: the same labelled native progress (hidden like the ring's), "value / maximum" as
    given, the first value marks lit (ticks, a waffle of rows of ten) or a level as tall as the value in a viewBox as tall as the maximum (tank).
    Ticks and a waffle count whole steps (1 to 100); busy.js redraws all three. No transition, animation or hover; no wave."""
    assert controlslib.PROGRESS_SHAPES == ("bar", "ring", "ticks", "tank", "waffle")
    bar = '<progress class="ui-progress-bar" id="t" max="10" value="7">7 / 10</progress>'
    ticks = controlslib.progress_html("手順 <b>", id="t", value=7, maximum=10, shape="ticks")
    assert ticks == ('<div class="ui-progress" data-ui-progress data-ui-progress-shape="ticks" data-ui-progress-indeterminate="不定">'
                     '<label for="t">手順 &lt;b&gt;</label><div class="ui-progress-face">' + bar
                     + '<span class="ui-progress-dots" data-ui-progress-dots aria-hidden="true">' + '<i class="ui-progress-dot" data-on></i>' * 7
                     + '<i class="ui-progress-dot"></i>' * 3 + '</span></div><output class="ui-progress-text" for="t" aria-hidden="true">7 / 10</output></div>')
    waiting = controlslib.progress_html("x", id="w", maximum=4, shape="ticks", indeterminate="待機 <i>")
    assert waiting.count('<i class="ui-progress-dot"></i>') == 4 and "data-on" not in waiting and ">待機 &lt;i&gt;</output>" in waiting
    assert controlslib.progress_html("x", id="z", value=0, maximum=3, shape="ticks").count("data-on") == 0
    tank = controlslib.progress_html("水位", id="k", value=0.1 + 0.2, maximum=1, shape="tank")
    assert ('<svg class="ui-progress-tank" viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
            '<g transform="matrix(1 0 0 -1 0 1)"><rect class="ui-progress-tank-fill" data-ui-progress-tank x="0" y="0" width="1" '
            'height="0.30000000000000004"/></g></svg>') in tank and ">0.30000000000000004 / 1</output>" in tank
    assert 'height="0"/>' in controlslib.progress_html("x", id="k", maximum=2.5, shape="tank") and 'viewBox="0 0 1 2.5"' in controlslib.progress_html("x", id="k", maximum=2.5, shape="tank")
    waffle = controlslib.waffle_html("達成", id="d", value=72)
    assert waffle == controlslib.progress_html("達成", id="d", value=72, maximum=100, shape="waffle")
    assert waffle.count("data-on") == 72 and waffle.count('class="ui-progress-dot"') == 100 and ">72 / 100</output>" in waffle
    assert 'data-ui-progress-shape="waffle"' in waffle and "不定" in controlslib.waffle_html("x", id="d") and controlslib.waffle_html("x", id="d", value=3, maximum=8).count("<i class=") == 8
    for shape in ("ticks", "waffle"):
        for kwargs in ({"maximum": 101}, {"maximum": 2.0}, {"value": 1.5, "maximum": 3}, {"value": True, "maximum": 3}):
            with pytest.raises(ValueError):
                controlslib.progress_html("x", id="x", shape=shape, **kwargs)
    for kwargs in ({"maximum": 0}, {"value": 101}, {"id": "a b"}, {"indeterminate": ""}):
        with pytest.raises(ValueError):
            controlslib.waffle_html("x", **{"id": "x", **kwargs})
    sheet, module = sourceslib.css_source("busy.css"), sourceslib.js_source("busy.js")
    for word in ("transition", "@keyframes", ":hover", "wave"):
        assert word not in sheet and word not in module, word
    assert "animation" not in sheet.replace("animation:none", "")
    assert ".ui-progress-dot[data-on]{background:var(--ui-progress-color)" in sheet and "grid-template-columns:repeat(10,14px)" in sheet
    assert ".ui-progress-dot{forced-color-adjust:none;border-color:CanvasText;background:Canvas}" in sheet
    assert "function paintDots(" in module and "function paintTank(" in module and "function paint(box){paintRing(box);paintDots(box);paintTank(box)}" in module
    assert componentslib.COMPONENTS["waffle"] == {"html": "waffle_html", "css": ("busy.css",), "js": ("busy.js",)}


def test_pager_index_is_one_rule_for_every_variant():
    """🧭 pager_index: first/prev/next/last or a page number, kept within the pages; wrap turns the ends around."""
    cases = [((0, 5, "prev"), 0), ((0, 5, "next"), 1), ((4, 5, "next"), 4), ((2, 5, "first"), 0), ((2, 5, "last"), 4), ((2, 5, 9), 4), ((2, 5, -3), 0),
             ((0, 1, "next"), 0), ((9, 5, "prev"), 4)]
    assert [controlslib.pager_index(*args) for args, _ in cases] == [want for _, want in cases]
    assert (controlslib.pager_index(0, 5, "prev", wrap=True), controlslib.pager_index(4, 5, "next", wrap=True), controlslib.pager_index(0, 1, "next", wrap=True)) == (4, 0, 0)
    with pytest.raises(ValueError, match="unknown pager action: up"):
        controlslib.pager_index(0, 5, "up")


def test_every_pager_variant_is_in_the_markup_and_css_shows_one():
    """The same markup for every variant (so data-ui-pager switches it with no reload); emoji faces, words for screen readers."""
    assert controlslib.pager_variants() == ("dpad", "ends", "arrows", "dots", "slider", "dial")
    words = {"first": "最初", "prev": "前へ", "next": "次へ", "last": "最後", "page": "ページ <1>"}
    pages = {v: controlslib.pager_html(4, variant=v, index=1, words=words, label="スライド", id="p") for v in controlslib.pager_variants()}
    strip = lambda html: re.sub(r'data-ui-pager="[a-z]+"', "", html)
    assert len({strip(html) for html in pages.values()}) == 1                           # only the variant word differs
    html = pages["dpad"]
    assert html.startswith('<div class="ui-pager" role="group" aria-label="スライド" data-ui-pager="dpad" data-ui-pager-index="1" data-ui-pager-count="4" id="p">')
    faces = re.findall(r'data-ui-pager-part="(\w+)"[^>]*data-ui-pager-go="(\w+)"[^>]*>([^<]+)</button>', html)
    assert faces == [("up", "first", "⬆️"), ("first", "first", "⏮️"), ("prev", "prev", "⬅️"), ("next", "next", "➡️"), ("last", "last", "⏭️"), ("down", "last", "⬇️")]
    assert 'aria-label="前へ" title="前へ">⬅️' in html and "ページ &lt;1&gt; 2" in html and "<1>" not in html
    assert html.count("data-ui-pager-to=") == 4 and 'data-ui-pager-to="1" aria-label="ページ &lt;1&gt; 2" title="ページ &lt;1&gt; 2" aria-current="page">●' in html
    assert '<output data-ui-pager-part="page" data-ui-pager-in="arrows ends dpad dots slider dial" aria-live="polite">2/4</output>' in html
    assert controlslib.dial_html("page", minimum=1, maximum=4, value=2, label="ページ <1>") in html                 # the dial variant is the dial component
    first = controlslib.pager_html(3)
    assert re.findall(r'data-ui-pager-go="(\w+)"[^>]*?( disabled)?>', first) == [("first", " disabled"), ("first", " disabled"), ("prev", " disabled"), ("next", ""), ("last", ""), ("last", "")]
    assert "disabled" not in re.search(r'data-ui-pager-go="prev".*?>', controlslib.pager_html(3, wrap=True)).group(0)       # wrap: ⬅️ on page 1 goes to the last
    assert controlslib.pager_html(1).count(" disabled") == 8 and 'max="2"' in controlslib.pager_html(1)                     # one page: every control rests
    assert " data-ui-pager-wrap data-ui-pager-keys" in controlslib.pager_html(2, wrap=True, keys=True)
    for bad in ({"count": 0}, {"index": 3}, {"variant": "joystick"}, {"label": ""}, {"words": {"back": "x"}}, {"words": {"page": " "}}, {"id": "1"}):
        with pytest.raises(ValueError):
            controlslib.pager_html(**{"count": 3, **bad})
    sheet, module = sourceslib.css_source("pager.css"), sourceslib.js_source("pager.js")
    assert sheet.startswith("@layer components{") and sourceslib.bundled_css().count(sheet) == 1 and "#" not in sheet
    for variant in controlslib.pager_variants():
        assert f".ui-pager[data-ui-pager={variant}]>:not([data-ui-pager-in~={variant}])" in sheet       # each variant hides what it does not show
    assert all(f"export function {name}" in module for name in ("pagerIndex", "pagerSet", "bindPager"))
    assert module.rstrip().endswith('if(typeof document!=="undefined")bindPager();') and "fetch(" not in module and "localStorage" not in module
    parts = componentslib.component_parts("pager", 4, variant="dots")
    assert parts["js"] == sourceslib.js_source("dial.js") + sourceslib.js_source("pager.js") and sourceslib.css_source("dial.css") in parts["css"]


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_pager_js_takes_the_same_steps_as_python():
    rng = random.Random(20261119)
    cases = [(rng.randrange(-2, 12), rng.randrange(1, 9), rng.choice(["first", "prev", "next", "last", rng.randrange(-3, 12)]), rng.random() < 0.5) for _ in range(256)]
    done = node_js('import {pagerIndex} from "./js/pager.js";console.log(JSON.stringify(JSON.parse(process.argv[2]).map(([i,c,a,w])=>pagerIndex(i,c,a,w))))',
                   json.dumps(cases))
    assert json.loads(done.stdout) == [controlslib.pager_index(i, c, a, wrap=w) for i, c, a, w in cases]


def test_an_unknown_component_names_the_known_ones():
    with pytest.raises(ValueError, match="unknown component: nope; one of ") as caught:
        componentslib.component_parts("nope")
    names = str(caught.value).split("one of ", 1)[1].split(", ")
    assert names == list(componentslib.COMPONENTS)


def test_the_cli_prints_a_component_for_node_and_the_shell():
    """python -S pysaiyanweboo.py --component NAME: the same calls by name, with --spec FILE|- and --set KEY=VALUE (JSON values, else text)."""
    done = pswb_cli("--component", "list", timeout=120)
    assert done.returncode == 0, done.stderr
    listing = done.json()
    assert listing == componentslib.components() and listing["dial"] == {"html": "dial_html", "css": ["dial.css"], "js": ["dial.js"], "mount": "", "classic": False}
    done = pswb_cli("--component", "dial", "--set", "name=volume", "--set", "maximum=11", "--set", "label=Volume", "--part", "json", timeout=120)
    assert done.returncode == 0, done.stderr
    assert done.json() == componentslib.component_parts("dial", name="volume", maximum=11, label="Volume")
    done = pswb_cli("--component", "dial", "--set", "name=volume", "--part", "html", timeout=120)
    assert (done.returncode, done.stdout) == (0, controlslib.dial_html("volume")), done.stderr
    done = pswb_cli("--component", "showcase", "--spec", "-", "--part", "css", stdin=json.dumps(sitelib.example_data("showcase")), timeout=120)
    assert (done.returncode, done.stdout) == (0, componentslib.component_parts("showcase", sitelib.example_data("showcase"))["css"]), done.stderr
    done = pswb_cli("--component", "door", "--spec", "-", stdin=json.dumps(sitelib.example_data("door")), timeout=120)
    assert (done.returncode, done.stdout) == (0, componentslib.component_document("door", sitelib.example_data("door"))), done.stderr
    bad = pswb_cli("--component", "nope", timeout=60)
    assert bad.returncode == 2 and "unknown component: nope" in bad.stderr


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_node_reaches_a_component_through_py_launch(tmp_path):
    """A Node page builder in another repository: vendor/py_launch.cjs runs pysaiyanweboo.py --component and reads the JSON."""
    script = tmp_path / "build.cjs"
    script.write_text(
        f'const {{run}} = require({json.dumps(str(ROOT / "vendor" / "py_launch.cjs"))});\n'
        f'const r = run({json.dumps(str(ROOT / "pysaiyanweboo.py"))}, ["--component", "dial", "--set", "name=volume", "--part", "json"], {{noSite: true}});\n'
        'process.stdout.write(JSON.stringify(Object.keys(JSON.parse(r.stdout.toString("utf8")))));\n', encoding="utf-8")   # run() is synchronous; stdout is a Buffer
    done = subprocess.run([node26(), str(script)], capture_output=True, text=True, timeout=120, check=True)
    assert json.loads(done.stdout) == ["html", "css", "js"]


def test_the_table_escapes_everything_and_marks_numbers_missing_cells_and_statuses():
    """table_html(spec): the hand-built report tables of Ironmate, markdown and BrowserTestKit, through main's table() (one renderer), no script."""
    html = partslib.table_html({"columns": ["", "<b>env</b>", "bytes"], "caption": "x < y", "row_headers": True, "missing": "not run", "rows": [
        ["<i>page</i>", {"text": "pass\nMAE 0.1", "status": "pass", "image": {"src": "tiles/a%20b.png", "alt": 'a "b"', "width": 160}}, 1234],
        ["log", {"text": "<script>", "href": "./log.txt?x=1&y=2"}, None], ["f", 0.5, {"text": "9", "num": True}]]})
    assert html.startswith('<div class="ui-shell-scroll"><table class="ui-table"><caption>x &lt; y</caption><thead><tr><th scope="col"></th>')
    assert '<th scope="col">&lt;b&gt;env&lt;/b&gt;</th>' in html and '<th scope="row">&lt;i&gt;page&lt;/i&gt;</th>' in html
    assert '<td data-status="pass"><img src="tiles/a%20b.png" alt="a &quot;b&quot;" width="160" loading="lazy">pass\nMAE 0.1</td>' in html
    assert '<td><a href="./log.txt?x=1&amp;y=2">&lt;script&gt;</a></td>' in html and "<td data-missing>not run</td>" in html
    assert "<td data-num>1234</td>" in html and "<td data-num>0.5</td>" in html and "<td data-num>9</td>" in html
    assert "<script" not in html
    for bad in ({"columns": [], "rows": []}, {"columns": ["a"], "rows": [["x", "y"]]}, {"columns": ["a"], "rows": [[True]]},
                {"columns": ["a"], "rows": [[float("nan")]]}, {"columns": ["a"], "rows": [[{"text": "x", "href": "javascript:alert(1)"}]]},
                {"columns": ["a"], "rows": [[{"image": {"src": "data:image/png;base64,AAAA", "alt": ""}}]]},
                {"columns": ["a"], "rows": [[{"status": "Bad Status"}]]}, {"columns": ["a"], "rows": [[{"image": {"src": "a.png", "alt": "", "width": 0}}]]},
                {"columns": ["a"], "rows": [], "style": "x"}, {"columns": ["a"], "rows": [[{"num": "yes"}]]}):
        with pytest.raises(ValueError):
            partslib.table_html(bad)


def test_the_showcase_section_tables_are_the_same_table():
    """The showcase's section tables are table_html() too: one table builder (table()), one stylesheet (.ui-table)."""
    sections = [{"id": "t", "label": "T", "icon": "info", "heading": "H", "table": {"columns": ["a", "b"], "rows": [["1 < 2", "&"]]}},
                {"id": "u", "label": "U", "icon": "info", "heading": "U"}]
    html = showcaselib.showcase_html({"schema": showcaselib.SHOWCASE_SCHEMA, "id": "demo", "title": "Demo", "sections": sections})
    assert ('<div class="ui-shell-scroll"><table class="ui-table"><thead><tr><th scope="col">a</th><th scope="col">b</th></tr></thead>'
            "<tbody><tr><td>1 &lt; 2</td><td>&amp;</td></tr></tbody></table></div>") in html
    # main's table() renders every existing call as before; the report options are keyword-only additions
    assert partslib.table(("a", "b"), [("x", None), ("y", 2)]) == ('<table class="ui-table"><thead><tr><th scope="col">a</th><th scope="col">b</th></tr></thead>'
                                                          "<tbody><tr><td>x</td><td></td></tr><tr><td>y</td><td>2</td></tr></tbody></table>")
    assert '<th scope="row">x</th><td data-missing>—</td>' in partslib.table(("a", "b"), [("x", None)], row_headers=True, missing="—")


def test_the_table_from_the_shell_and_node():
    spec = {"columns": ["page", "ok"], "rows": [["index", None]]}
    done = pswb_cli("--component", "table", "--spec", "-", "--part", "html", stdin=json.dumps(spec))
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == partslib.table_html(spec)


# ═══ 🎛️ controls ═════════════════════════════════════════════════════════════════════════════════════════

class FileCapacityTests(unittest.TestCase):
    @staticmethod
    def spec():
        return {"schema": pagelib.PAGE_SCHEMA, "title": "容量", "blocks": [
            {"type": "section", "title": "Base64", "blocks": [
                {"type": "file-capacity", "id": "capacity", "label": "任意のファイルを選ぶ"},
                {"type": "file-capacity", "id": "second", "label": "比較するファイル"}]}]}

    def test_file_capacity_uses_native_labeled_input_and_text_output(self):
        fragment = formslib.file_capacity_html(id="capacity", label='<script>&"')
        tree = blueprobe.HtmlTree(fragment)
        self.assertFalse(tree.css("script"))
        self.assertIn("&lt;script&gt;&amp;&quot;", fragment)
        self.assertEqual([node.attributes["for"] for node in tree.css("label")], ["capacity-file"])
        self.assertEqual([node.attributes for node in tree.css("input")], [{
            "class": "ui-input", "type": "file", "id": "capacity-file",
            "aria-describedby": "capacity-result"}])
        output = tree.css_first("output").attributes
        self.assertEqual((output["for"], output["aria-live"]), ("capacity-file", "polite"))
        self.assertNotIn("accept=", fragment)
        for kwargs in ({"id": ""}, {"id": "x y"}, {"id": 'x" onclick="x'}, {"id": None},
                       {"id": "x", "label": ""}, {"id": "x", "label": None}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                formslib.file_capacity_html(**kwargs)
        block = {"type": "file-capacity", "id": "capacity"}
        with self.assertRaisesRegex(ValueError, "requires a page host"):
            pagelib.page_fragment([block])
        with self.assertRaisesRegex(ValueError, "unknown field"):
            pagelib.page_document({**self.spec(), "blocks": [{**block, "html": "<input>"}]})

    def test_file_capacity_components_and_page_host_share_canonical_module(self):
        part = componentslib.component_parts("file-capacity", id="capacity")
        self.assertIn(sourceslib.js_source("pixel-grid.js"), part["js"])
        self.assertIn(sourceslib._js_take("ui.js", "once"), part["js"])
        self.assertIn(sourceslib.css_source("file-capacity.css"), part["css"])
        page = pagelib.page_document(self.spec())
        self.assertEqual(page.count('export function base64Length('), 1)
        self.assertEqual(page.count('export function bindFileCapacity('), 1)
        self.assertEqual(page.count("bindFileCapacity(document, base64Length);"), 1)
        self.assertEqual(len(blueprobe.HtmlTree(page).css('input[type="file"]')), 2)
        hosted = pagelib.page_document(self.spec(), module_base="./vendor/pswb")
        self.assertIn('import {base64Length} from "./vendor/pswb/js/pixel-grid.js";', hosted)
        self.assertNotIn("export function base64Length(", hosted)
        for base in ("https://bad.test/ui", "//bad.test/ui", "./ui?revision=1", "./ui#x", ""):
            with self.subTest(base=base), self.assertRaises(ValueError):
                pagelib.page_document(self.spec(), module_base=base)
        # The binder reads metadata and delegates the calculation; no content API.
        source = sourceslib.js_source("file-capacity.js")
        for forbidden in ("FileReader", ".arrayBuffer(", ".text(", ".stream(", "fetch(",
                          "innerHTML", "Math.ceil", "function base64Length("):
            self.assertNotIn(forbidden, source)

    def test_hosted_guide_publishes_the_same_imported_provider_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "guide.json"
            spec.write_text(json.dumps(self.spec(), ensure_ascii=False), encoding="utf-8")
            written = guidelib.guide_site(spec, root / "site", root=root, features=["-"], hosted_modules=True)
            module = root / "site/vendor/pswb/js/pixel-grid.js"
            self.assertIn(module, written)
            self.assertEqual(module.read_bytes(), sourceslib.js_source("pixel-grid.js").encode("utf-8"))
            page = (root / "site/index.html").read_text(encoding="utf-8")
            self.assertIn('from "./vendor/pswb/js/pixel-grid.js"', page)
            self.assertNotIn("export function base64Length(", page)
            self.assertEqual(json.loads((root / "site/guide.page.json").read_text()), self.spec())

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_file_capacity_binding_uses_only_metadata_and_binds_each_input_once(self):
        sizes = (0, 1, 2, 3, 4, 300, 2 ** 31, (2 ** 53 - 1) // 2)
        cases = [[n, pixel_grid.base64_length(n), pixel_grid.base64_length(n, True)] for n in sizes]
        node_js(r"""
import assert from "node:assert/strict";
import {base64Length} from "./js/pixel-grid.js";
import {bindFileCapacity} from "./js/file-capacity.js";
const cases=JSON.parse(process.argv[2]), boxes=[];
const make=()=>{
 const input={files:[],listeners:[],addEventListener(type,fn){assert.equal(type,"change");this.listeners.push(fn)}};
 const out={textContent:"",set innerHTML(value){throw Error("markup is forbidden")}};
 const box={input,out,matches:()=>true,querySelectorAll:()=>[],
   querySelector:selector=>selector.startsWith("input")?input:out};
 boxes.push(box);return box;
};
const [first,second]=[make(),make()], root={querySelectorAll:()=>boxes};
assert.throws(()=>bindFileCapacity(root),TypeError);
bindFileCapacity(root,base64Length);bindFileCapacity(first,base64Length);
const other=await import("./js/file-capacity.js?another-copy");
other.bindFileCapacity(root,base64Length);
assert.deepEqual(boxes.map(b=>b.input.listeners.length),[1,1]);
const choose=(box,size,name="<img src=x onerror=alert(1)>日本語.bin")=>{
 box.input.files=size===null?[]:[new Proxy({size,name},{get:(value,key)=>{
   if(!["name","size"].includes(key))throw Error("content read: "+String(key));return value[key]} })];
 box.input.listeners[0]();
};
for(const [size,plain,png] of cases){
 choose(first,size);
 assert.equal(first.out.textContent,["<img src=x onerror=alert(1)>日本語.bin",
   "元データ: "+size+" bytes","Base64: "+plain+" 文字","PNG data URIなら: "+png+" 文字"].join("\n"));
 assert.equal(second.out.textContent,"ファイル未選択");
}
choose(first,null);assert.equal(first.out.textContent,"ファイル未選択");
choose(first,3,"same.bin");const prior=first.out.textContent;
choose(second,4,"next.bin");assert.equal(first.out.textContent,prior);
choose(first,3,"same.bin");assert.equal(first.out.textContent,prior);
for(const size of [-1,1.5,2**53])assert.throws(()=>base64Length(size));
""", json.dumps(cases))


class ControlsTests(unittest.TestCase):
    def test_controls_escape_text_and_attributes(self):
        hostile = '\"><script>alert(1)</script>&'
        source = formslib.button(hostile) + formslib.select(((hostile, hostile),), id='choice', label=hostile)
        source += formslib.input_field(id='text', label=hostile, value=hostile)
        source += formslib.textarea(id='body', label=hostile, value='</textarea>' + hostile)
        source += formslib.checkbox(hostile, id='flag') + formslib.details(hostile, hostile)
        tree = blueprobe.HtmlTree(source)
        self.assertFalse(tree.css('script'))
        self.assertEqual([node.attributes['value'] for node in tree.css('option')], [hostile])
        self.assertEqual([node.attributes['value'] for node in tree.css('input[type="text"]')], [hostile])
        labels = [node.attributes['for'] for node in tree.css('label')]
        self.assertEqual(labels, ['choice', 'text', 'body', 'flag'])
        self.assertIn('type="button"', source)

    def test_invalid_configurations_fail(self):
        for operation in (
            lambda: formslib.button('x', type='onclick'), lambda: formslib.input_field(id='x', label='x', type='file'),
            lambda: formslib.select((('a', 'a'), ('a', 'b')), id='x', label='x'),
            lambda: formslib.select((('a', 'a'),), id='x', label='x', selected='b'),
            lambda: formslib.textarea(id='x', label='x', rows=0), lambda: formslib.checkbox('x', id='x" onclick="x'),
        ):
            with self.assertRaises(ValueError): operation()

    def test_input_field_error_is_on_the_field_and_described_by_the_message(self):
        """⚠️ input_field(..., error=) (#269 投稿 2-12): aria-invalid and a message next to the field, linked with aria-describedby; no shake."""
        self.assertEqual(formslib.input_field(id="query", label="検索"), (
            '<label for="query">検索</label> <input class="ui-input" id="query" name="query" type="text" value="">'))
        html = formslib.input_field(id="mail", label="メール <x>", value="ng", type="email", error="形式が違います <b>")
        self.assertEqual(html, (
            '<div class="ui-field"><label for="mail">メール &lt;x&gt;</label> '
            '<input class="ui-input" id="mail" name="mail" type="email" value="ng" aria-invalid="true" aria-describedby="mail-error">'
            '<p class="ui-field-error" id="mail-error">形式が違います &lt;b&gt;</p></div>'))
        self.assertNotIn("aria-invalid", formslib.input_field(id="x", label="x", required=True))
        self.assertIn(" required>", formslib.input_field(id="x", label="x", required=True))
        self.assertIn(' required aria-invalid="true"', formslib.input_field(id="x", label="x", required=True, error="必須です"))
        for kwargs in ({"error": ""}, {"error": " "}, {"error": 1}, {"error": True}):
            with self.assertRaises(ValueError):
                formslib.input_field(id="x", label="x", **kwargs)
        sheet, module = sourceslib.css_source("input.css"), sourceslib.js_source("input.js")
        self.assertIn(sheet, sourceslib.bundled_css())
        self.assertNotIn("#", sheet)
        self.assertNotIn("animation", sheet)
        self.assertNotIn("transition", sheet)
        self.assertIn("ui-field-error", sheet)
        self.assertIn("export function setInputError(", module)
        self.assertIn("textContent", module)
        self.assertNotIn("innerHTML", module)
        self.assertIn('addEventListener("ui-input-error"', module)
        self.assertEqual(componentslib.COMPONENTS["input"], {"html": "input_field", "css": ("input.css",), "js": ("input.js",)})


    def test_switch_is_a_native_checkbox_with_the_switch_role(self):
        """🔘 switch_html (#269 02): role="switch" on a native checkbox (its checked state is the aria-checked), on/off words beside it, Enter from switch.js."""
        self.assertEqual(formslib.switch_html('通知', id='notify'), (
            '<label class="ui-switch" for="notify"><input class="ui-switch-input" type="checkbox" role="switch" id="notify" name="notify">'
            '<span>通知</span><span class="ui-switch-state" aria-hidden="true" data-on="オン" data-off="オフ"></span></label>'))
        hostile = '"><script>x</script>'
        source = formslib.switch_html(hostile, id='dark', checked=True, disabled=True, on=hostile, off='Off')
        tree = blueprobe.HtmlTree(source)
        self.assertFalse(tree.css('script'))
        self.assertEqual([node.attributes for node in tree.css('input')], [
            {'class': 'ui-switch-input', 'type': 'checkbox', 'role': 'switch', 'id': 'dark', 'name': 'dark', 'checked': None, 'disabled': None}])
        self.assertNotIn('aria-checked', source)                                     # the checkbox's own state; ARIA in HTML forbids repeating it
        switch, = tree.root.iter()
        state = list(switch.iter())[-1]
        self.assertFalse(list(state.iter()))
        self.assertEqual(state.attributes['data-on'], hostile)
        for kwargs in ({'id': 'a b'}, {'id': 'x', 'checked': 1}, {'id': 'x', 'disabled': 'yes'}, {'id': 'x', 'on': ''}, {'id': 'x', 'off': ' '}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                formslib.switch_html('x', **kwargs)
        with self.assertRaises(ValueError):
            formslib.switch_html('', id='x')
        sheet, module = sourceslib.css_source('switch.css'), sourceslib.js_source('switch.js')
        self.assertIn(sheet, sourceslib.bundled_css())
        self.assertNotIn('#', sheet)                                                 # colours are tokens only
        self.assertIn('min-height:44px', sheet)                                      # a finger's target
        self.assertIn('content:attr(data-on)', sheet)
        self.assertIn('export function bindSwitchKeys(', module)
        self.assertIn('if(typeof document!=="undefined")bindSwitchKeys();', module)
        self.assertEqual(componentslib.COMPONENTS['switch'], {'html': 'switch_html', 'css': ('shared.css', 'switch.css'), 'js': ('switch.js',)})

    def test_section_data_is_inert_and_duplicate_labels_have_distinct_values(self):
        body = '</script><script>danger()</script>&\u2028'
        source = partslib.section_browser((('同名', body), ('同名', 'second')), full_text=body)
        tree = blueprobe.HtmlTree(source)
        self.assertEqual(len(tree.css('script')), 1)
        payload = source.split('data-ui-section-data>', 1)[1].split('</script>', 1)[0]
        self.assertNotIn('<', payload)
        data = json.loads(payload)
        self.assertEqual(data['fullText'], body)
        self.assertEqual([item['value'] for item in data['items']], ['0', '1'])
        self.assertEqual(data['items'][0]['body'], body)
        self.assertIn(' disabled', source)
        self.assertIn('controls.js', bundleslib.shared_scripts('.', names=('controls.js',))[0])

    def test_stdlib_only_one_liner(self):
        code = 'from pswlib.parts import section_browser; from pysaiyanweboo import shared_scripts; from pswlib.page import render_document; print(render_document(trusted_html=section_browser((("概要", "本文"),), full_text="全文"), scripts=shared_scripts(".", names=("controls.js",))))'
        run = subprocess.run([sys.executable, '-S', '-c', code], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('aria-live="polite"', run.stdout)
        self.assertIn('type="module" src="./js/controls.js"', run.stdout)

    def test_explicit_markdown_renderer_output_is_composable(self):
        self.assertIn('<table>', formslib.details('Table', trusted_html='<table><tr><td>value</td></tr></table>'))
        self.assertNotIn('<table>', formslib.details('Table', '<table>'))

    def test_badge_and_card_helpers(self):
        hostile = '\"><script>alert(1)</script>&'
        badge_html = partslib.badge(hostile)
        self.assertEqual(badge_html, '<span class="ui-tag">&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</span>')

        card_html = partslib.card(hostile, title=hostile)
        self.assertIn('<article class="ui-card"><h2>&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</h2>', card_html)
        self.assertIn('&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</article>', card_html)

        trusted_card = partslib.card(title='Card Title', trusted_html='<p>Trusted content</p>')
        self.assertEqual(trusted_card, '<article class="ui-card"><h2>Card Title</h2><p>Trusted content</p></article>')
        self.assertEqual(partslib.card("x", title="T", heading_level=3), '<article class="ui-card"><h3>T</h3>x</article>')
        for bad in (0, 7, True, "2"):
            with self.assertRaises(ValueError):
                partslib.card("x", title="T", heading_level=bad)
        with self.assertRaises(ValueError):
            partslib.card("text", trusted_html="<p>t</p>")


# ═══ 🧭 navigation ════════════════════════════════════════════════════════════════════════════════════════


@pytest.mark.skipif(not node26(), reason="run_node requires Node 26+")
def test_node_navigation_contract():
    # navigation.js in Node: URL checks, the route table (the same cases as pysaiyanweboo.route_table) and bindRouteTable on a fake window.
    navigation_js = r"""const assert=require('node:assert/strict');
const ui=require('./js/navigation.js');
assert.equal(ui.sourceURL('https://example.test/a'),'https://example.test/a');
for(const value of ['javascript:alert(1)','data:text/html,x','ftp://example.test/','https://u:p@example.test/','https://example.test/ bad','https://example.test\\bad','//example.test/',''])assert.throws(()=>ui.sourceURL(value));
let opened;const win={open:(...args)=>opened=args};ui.openExternalURL('https://example.test/',win);assert.deepEqual(opened,['https://example.test/','_blank','noopener,noreferrer']);
assert.equal(ui.bindViews,undefined);assert.equal(ui.viewFromLocation,undefined);   // 🗂️ views switch with views.js only

// Route table: shared cases with pysaiyanweboo.route_table (tests/fixtures/route_table_cases.toon, bound by Python as cases).
for(const c of cases.valid){const t=ui.routeTable(c.registry);for(const [k,v] of Object.entries(c.lookups))assert.equal(t.lookup(k),v,c.name+': '+k);}
for(const c of cases.invalid)assert.throws(()=>ui.routeTable(c.registry),undefined,c.name);
assert.equal(ui.routeHref('/map'),'#/map');
assert.equal(ui.routeHref('/map',{base:'https://example.test/app/',routing:'path'}),'https://example.test/app/map');
assert.throws(()=>ui.routeHref('/map',{routing:'query'}));
{ // fake window: links get hrefs, the current page is marked, go() and buttons navigate, destroy unbinds.
  const listeners={},docListeners={};
  const el=(tag,key)=>({tagName:tag,attrs:{'data-ui-go':key},getAttribute(n){return this.attrs[n]??null;},setAttribute(n,v){this.attrs[n]=v;},removeAttribute(n){delete this.attrs[n];},closest(){return this;}});
  const home=el('A','\u{1F3E0}'),map=el('A','\u{1F5FA}'),shades=el('BUTTON','\u{1F576}'),bad=el('A','zz');
  const win={location:{hash:'',pathname:'/'},addEventListener:(n,f)=>listeners[n]=f,removeEventListener:n=>delete listeners[n],
    document:{querySelectorAll:()=>[home,map,shades,bad],addEventListener:(n,f)=>docListeners[n]=f,removeEventListener:n=>delete docListeners[n]}};
  const h=ui.bindRouteTable(win,{'/':'\u{1F3E0}','/map':'\u{1F5FA}\uFE0F','/shades':'\u{1F576}'});
  assert.equal(ui.bindRouteTable(win,{}),h);
  assert.equal(home.attrs.href,'#/');assert.equal(map.attrs.href,'#/map');assert.equal(home.attrs['aria-current'],'page');
  assert.equal(bad.attrs['aria-disabled'],'true');
  assert.equal(h.go('\u{1F5FA}\uFE0F'),'/map');assert.equal(win.location.hash,'/map');
  listeners.hashchange();assert.equal(map.attrs['aria-current'],'page');assert.equal(home.attrs['aria-current'],undefined);
  let prevented=false;docListeners.click({target:shades,preventDefault(){prevented=true;}});
  assert.ok(prevented);assert.equal(win.location.hash,'/shades');
  assert.throws(()=>h.go('nope'));
  h.destroy();assert.equal(listeners.hashchange,undefined);assert.equal(docListeners.click,undefined);
}
console.log('navigation.js ok');"""
    assert 'navigation.js ok' in node_js(f'const cases={json.dumps(ROUTE_CASES)};\n' + navigation_js).stdout
def test_source_link_is_escaped_and_explicit():
    html=partslib.source_link('source-url',label='<script>bad</script>')
    assert 'data-ui-source-for="source-url"' in html
    assert 'target="_blank"' in html and 'noopener noreferrer' in html and 'no-referrer' in html
    assert ' hidden>' in html and ' href=' not in html
    assert '&lt;script&gt;bad&lt;/script&gt;' in html
    with pytest.raises(ValueError):partslib.source_link('bad" onclick="bad')
def test_view_tabs_escape_labels_and_reject_ambiguous_views():
    html=viewslib.view_tabs((('queue','Queue'),('wiki','<Wiki>')))
    assert html.startswith('<nav aria-label="Views"><a class="ui-button" href="#queue" data-ui-nav="queue">')
    assert 'data-ui-nav="wiki"' in html and '&lt;Wiki&gt;' in html and 'data-ui-default-view' not in html
    with pytest.raises(ValueError):viewslib.view_tabs((('home','A'),('home','B')))
    with pytest.raises(ValueError):viewslib.view_tabs(())
    with pytest.raises(TypeError):viewslib.view_tabs((('home','A'),),default_view='home')   # 🗑️ the first section (or #home) is the default
    assert bundleslib.shared_scripts('.',names=('views.js',))==('./js/views.js',)
def test_navigation_module_remains_opt_in():
    assert 'navigation.js' not in pagelib.render_document('A')
    assert bundleslib.shared_scripts('.',names=('navigation.js',))==('./js/navigation.js',)
def test_adopt_static_export_preserves_data_and_script_bodies():
    source='<html><head><link rel="stylesheet" href="legacy.css?v=1"><style>pre, code { font-family: monospace; }</style></head><body><main class="old-page"><button id="go">Go</button><pre>{"snapshot":"old"}</pre><script>const s="<button>unchanged</button>pre, code { font-family: original; }";</script></main></body></html>'
    adapted=html_import.adopt_document(source,class_aliases={'old-page':'ui-page'},remove_stylesheets=('legacy.css',))
    assert 'legacy.css' not in adapted and 'class="ui-page"' in adapted
    assert '<button id="go" class="ui-button">Go</button>' in adapted
    assert '{"snapshot":"old"}' in adapted
    assert '<script>const s="<button>unchanged</button>pre, code { font-family: original; }";</script>' in adapted
    assert 'font-family: inherit;' in adapted
    assert adapted==html_import.adopt_document(adapted)


ROUTE_CASES = parse_toon((ROOT / 'tests/fixtures/route_table_cases.toon').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case', ROUTE_CASES['valid'], ids=lambda c: c['name'])
def test_route_table_valid_cases_match_navigation_js(case):
    rows = partslib.route_table(case['registry'])
    lookup = {row['identity']: row['route'] for row in rows}
    routes = {row['route'] for row in rows}
    for key, expected in case['lookups'].items():
        found = lookup.get(key.replace('\ufe0f', ''), key if key in routes else None)
        assert found == expected, key


@pytest.mark.parametrize('case', ROUTE_CASES['invalid'], ids=lambda c: c['name'])
def test_route_table_invalid_cases_match_navigation_js(case):
    with pytest.raises(ValueError):
        partslib.route_table(case['registry'])


def test_route_links_escape_and_carry_the_table():
    html = partslib.route_links([{'route': '/', 'key': 'home', 'label': '</script><b>x'}, {'route': '/map', 'key': 'map'}])
    assert '</script><b>' not in html.split('<script', 1)[1].split('</script>', 1)[0]
    assert '\\u003c/script>' in html and 'href="#/"' in html and 'data-ui-go="map"' in html
    assert 'data-ui-routing="hash"' in html and '&lt;/script&gt;&lt;b&gt;x' in html
    assert 'href="/map"' in partslib.route_links({'/map': 'map'}, routing='path')
    with pytest.raises(ValueError):
        partslib.route_links({'/map': 'map'}, routing='query')


# ═══ 📐 layout presets ════════════════════════════════════════════════════════════════════════════════════
# layout presets: switchable presets as data, CSS and radio controls (browser sweep lives in BrowserTestKit btklib.layout_presets).

import pysaiyanweboo  # noqa: E402

SPEC = sitelib.example_data("layout-presets")


def test_presets_are_valid_and_css_switches_on_the_checked_radio():
    assert not (ROOT / "tools/layout_presets.py").exists()
    data = themelib.validate_layout_presets(SPEC)
    assert data["default"] == "grid8" and [p["id"] for p in data["presets"]] == ["grid8", "compact", "device", "wide"]
    css = themelib.layout_presets_css(SPEC)
    assert css.startswith(":root{--ui-matrix-col:160px;--ui-matrix-gap:8px;--ui-matrix-pad:8px}\n")
    assert 'body:has(input[name="ui-layout"][value="device"]:checked){--ui-matrix-col:195px' in css
    html = themelib.layout_switch_html(SPEC)
    assert html.count('type="radio" name="ui-layout"') == 4 and html.count(" checked") == 1
    assert "195px = half an iPhone (390px)" in html


@pytest.mark.parametrize("change", [
    {"schema": "other"}, {"presets": []}, {"default": "nope"},
    {"presets": [{"id": "A", "label": "x", "vars": {"--ui-a": "1px"}}]},
    {"presets": [{"id": "a", "label": "", "vars": {"--ui-a": "1px"}}]},
    {"presets": [{"id": "a", "label": "x", "vars": {"--ui-a": "red"}}]},
    {"presets": [{"id": "a", "label": "x", "vars": {"color": "1px"}}]},
    {"presets": [{"id": "a", "label": "x", "vars": {"--ui-a": "1px;}body{x:1px"}}]},
    {"presets": [{"id": "a", "label": "x", "vars": {"--ui-a": "1px"}}, {"id": "a", "label": "y", "vars": {"--ui-a": "2px"}}]},
    {"presets": [{"id": "a", "label": "x", "vars": {"--ui-a": "1px"}}, {"id": "b", "label": "y", "vars": {"--ui-b": "2px"}}]},
    {"presets": [{"id": "a", "label": "x", "vars": {"--ui-a": "1px"}, "extra": 1}]},
])
def test_invalid_presets_are_rejected(change):
    with pytest.raises(ValueError):
        themelib.validate_layout_presets({**SPEC, **change})


def test_candidates_allow_several_passing_presets_and_label_without_disabling():
    result = {
        "schema": themelib.LAYOUT_CANDIDATES_SCHEMA,
        "default": "grid8",
        "presets": {
            "grid8": {"passed": [320], "failed": []},
            "compact": {"passed": [320], "failed": []},
            "device": {"passed": [], "failed": []},
            "wide": {"passed": [1280], "failed": [320]},
        },
        "by_width": {"320": ["grid8", "compact"], "1280": ["wide"]},
        "every_width_has_a_candidate": True,
    }
    html = themelib.layout_switch_html(SPEC, result)
    assert "ok at 1280px; check at 320px" in html and 'value="wide"> Wide' in html and "disabled" not in html
    with pytest.raises(ValueError, match="candidates"):
        themelib.layout_switch_html(SPEC, {"schema": "x"})


def test_front_page_demo_matches_the_presets():
    page = (ROOT / "ui.html").read_text(encoding="utf-8")
    assert themelib.layout_presets_css(SPEC) in page
    data = themelib.validate_layout_presets(SPEC)
    assert re.findall(r'name="ui-layout" value="([a-z0-9-]+)"', page) == [p["id"] for p in data["presets"]]
    layout = page.split("<legend>Layout</legend>")[1].split("</fieldset>")[0]
    assert layout.count('type="radio" name="ui-layout"') == len(data["presets"]) and "disabled" not in layout
    assert page.count('name="ui-theme"') == 2 + len(themelib.CANDIDATE_THEMES) and 'class="ui-matrix-tiles"' in page


def test_page_layouts_drive_the_core_and_live_in_pswb():
    spec = sitelib.EXAMPLES["page-layouts"]
    data = themelib.validate_layout_presets(spec)
    assert data["default"] == "comfortable" and [p["id"] for p in data["presets"]] == ["comfortable", "compact", "wide", "device"]
    for preset in data["presets"]:
        assert set(preset["vars"]) == {"--ui-text", "--ui-space", "--ui-max"}
        assert all(int(v[:-2]) % 8 == 0 for k, v in preset["vars"].items() if k == "--ui-space")  # 8 px grid
    core = themelib.core_css()
    assert "font:var(--ui-text)/1.6" in core and ".ui-page{max-width:var(--ui-max);margin:auto;padding:var(--ui-space)}" in core
    assert "padding:var(--ui-space);margin:var(--ui-space) 0" in core
    css = themelib.layout_presets_css(spec)
    assert css.startswith(":root{--ui-text:16px;--ui-space:16px;--ui-max:960px}") and 'body:has(input[name="ui-layout"][value="device"]:checked){--ui-text:15px' in css
    assert themelib.layout_switch_html(spec).count('name="ui-layout"') == 4
    assert bundleslib.bundle_css(layouts=spec).count(':root{--ui-text:16px') == 1



DESIGN_SPEC = {"schema": themelib.DESIGN_PRESETS_SCHEMA, "scope": "simulation", "default": "iconic", "presets": [
    {"id": "iconic", "label": "標準", "labels": "iconic", "regions": ["conditions", "observation", "result"], "vars": {"--ui-space": "8px"}},
    {"id": "words", "label": "観測先", "labels": "words", "regions": ["observation", "result", "conditions"], "vars": {"--ui-space": "14px"}},
]}
DESIGN_VOCABULARY = dict(regions=("conditions", "observation", "result"), movable=("conditions",), variables=("--ui-space",))


def test_design_presets_use_closed_scoped_values_and_existing_labels():
    data = themelib.validate_design_presets(DESIGN_SPEC, **DESIGN_VOCABULARY)
    assert data["default"] == "iconic" and data["movable"] == ["conditions"]
    assert themelib.design_presets_css(DESIGN_SPEC, **DESIGN_VOCABULARY) == (
        '[data-ui-design-scope="simulation"][data-ui-design="iconic"]{--ui-space:8px}\n'
        '[data-ui-design-scope="simulation"][data-ui-design="words"]{--ui-space:14px}')
    for label, words in (("🌊 物理", "物理"), ("日本語実験", "日本語実験"), ("A B", "A B"), ("🎨 <x>", "&lt;x&gt;")):
        attrs = themelib.design_label_attrs(label)
        assert f'data-ui-design-words="{words}"' in attrs and f'aria-label="{html.escape(label, quote=True)}"' in attrs
    for invalid in (
        {"scope": 'a"]body'}, {"schema": "other"}, {"default": "unknown"}, {"presets": []},
        {"presets": [dict(DESIGN_SPEC["presets"][0], labels="custom")]},
        {"presets": [dict(DESIGN_SPEC["presets"][0], regions=["conditions", "result", "observation"])]},
        {"presets": [dict(DESIGN_SPEC["presets"][0], regions=["conditions", "observation", "observation"])]},
        {"presets": [dict(DESIGN_SPEC["presets"][0], regions=["conditions", "observation", "<script>"])]},
        {"presets": [dict(DESIGN_SPEC["presets"][0], vars={"--ui-space": "8px;}body{color:red"})]},
        {"presets": [dict(DESIGN_SPEC["presets"][0], vars={"--ui-unknown": "8px"})]},
        {"presets": [dict(DESIGN_SPEC["presets"][0], html="<b>")]},
    ):
        with pytest.raises(ValueError):
            themelib.validate_design_presets({**DESIGN_SPEC, **invalid}, **DESIGN_VOCABULARY)


DESIGN_PRESET_JS = r"""
import assert from "node:assert/strict";
import {bindDesignPresets,bindDrafts,collectDrafts,applyDrafts} from "./js/records.js";
const spec=JSON.parse(process.argv[2]), memory=new Map([["pswb-drafts:simulation-design","words"]]);
globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v)};
const listeners=new Map();
let hosted=false;
globalThis.Event=class{constructor(type,options={}){this.type=type;Object.assign(this,options)}};
globalThis.document={
 activeElement:null,querySelectorAll:()=>hosted?[chrome]:[],
 addEventListener:(type,fn)=>{const f=listeners.get(type)??new Set();f.add(fn);listeners.set(type,f)},
 removeEventListener:(type,fn)=>listeners.get(type)?.delete(fn)
};
let resizes=0,moves=0,focused=0;
globalThis.dispatchEvent=e=>{assert.equal(e.type,"resize");resizes++};
class Node{
 constructor(dataset={},children=[]){this.dataset=dataset;this.children=children;this.isConnected=true;this.events=new Map();this.textContent="";for(const n of children)n.parent=this}
 get nextElementSibling(){return this.parent?.children[this.parent.children.indexOf(this)+1]??null}
 matches(){return Boolean(this.live)}
 querySelector(s){return s==="select[data-ui-draft]"?this.children[0]:this.liveChild??null}
 querySelectorAll(s){if(s==="[data-ui-draft]")return this.children.filter(x=>x.dataset.uiDraft);return []}
 insertBefore(node,next){assert.equal(node.dataset.uiDesignRegion,"conditions");moves++;this.children.splice(this.children.indexOf(node),1);this.children.splice(next?this.children.indexOf(next):this.children.length,0,node);document.activeElement=null}
 focus(){document.activeElement=this;focused++}
 addEventListener(type,fn){const fs=this.events.get(type)??new Set();fs.add(fn);this.events.set(type,fs)}
 removeEventListener(type,fn){this.events.get(type)?.delete(fn)}
 dispatchEvent(e){for(const fn of this.events.get(e.type)??[])fn(e)}
}
const field=new Node({uiDraft:"simulation-design"});field.value="iconic";
const local=new Node({},[field]),chrome=new Node({chromeChoice:"simulation-design"});
field.closest=s=>s==="[data-ui-design-local]"?local:null;
const editor=new Node({uiDraft:"source"});editor.value="before";
const outer=new Node({},[editor,field]);outer.querySelectorAll=s=>s==="[data-ui-draft]"?[editor,field]:[];
memory.set("editor:source","restored source");
memory.set("editor:simulation-design","iconic"); // wrong former broad scope must never claim this control
assert.deepEqual(bindDrafts(outer,{scope:"editor"}),[editor]);
assert.equal(editor.value,"restored source");
assert.equal(field.value,"iconic");
assert.deepEqual(collectDrafts(outer),{source:"restored source"});
assert.equal(applyDrafts(outer,{source:"edited", "simulation-design":"words"}),1);
assert.equal(field.value,"iconic");
assert.equal(memory.get("editor:source"),"edited");
const groups=Array.from({length:3},()=>{
 const number=new Node(),canvas=new Node(),iframe=new Node(),input=new Node();
 return {number,canvas,iframe,input,workspace:new Node({},[
 new Node({uiDesignRegion:"conditions",uiDesignMovable:""},[number,input]),
 new Node({uiDesignRegion:"observation"},[canvas,iframe]),new Node({uiDesignRegion:"result"})
 ])}
});
const label=new Node({uiDesignIconic:"🌊 物理",uiDesignWords:"物理"});label.textContent="🌊 物理";
const root=new Node({uiDesignScope:"simulation",uiDesign:"iconic"});
root.querySelector=s=>local;root.querySelectorAll=s=>s==="[data-ui-design-workspace]"?groups.map(g=>g.workspace):[label];
const originals=groups.map(g=>[...g.workspace.children]);
document.activeElement=groups[0].input;
const dispose=bindDesignPresets(root,spec,{chromeKey:"simulation-design"});
assert.equal(root.dataset.uiDesign,"words");assert.equal(field.value,"words");
assert.equal(label.textContent,"物理");assert.equal(moves,3);assert.equal(focused,1);assert.equal(local.hidden,false);
// The view module can bind before the chrome host. In that event-listener order,
// the hosted selector is not present until the later ui-chrome-view listener runs.
const showView=name=>{for(const fn of listeners.get("ui-chrome-view")??[])fn({detail:{name}})};
document.addEventListener("ui-chrome-view",e=>{hosted=e.detail.name==="simulation"});
showView("simulation");await Promise.resolve();
assert.equal(local.hidden,true);assert.equal(chrome.value,"words");
// Leaving and revisiting the view must retain the same preference and nodes.
showView("other");await Promise.resolve();
showView("simulation");await Promise.resolve();
assert.equal(local.hidden,true);assert.equal(chrome.value,"words");
assert.equal(bindDesignPresets(root,spec,{chromeKey:"simulation-design"}),null);
function choose(key,value){for(const fn of listeners.get("ui-chrome-action"))fn({detail:{key,value}})}
choose("other","iconic");choose("simulation-design","unknown");assert.equal(moves,3);
choose("simulation-design","iconic");assert.equal(moves,6);assert.equal(label.textContent,"🌊 物理");
assert.equal(memory.get("pswb-drafts:simulation-design"),"iconic");assert.equal(memory.size,3);
assert.deepEqual(bindDrafts(outer,{scope:"editor"}),[]);
assert.equal(memory.get("editor:simulation-design"),"iconic");
assert.deepEqual(collectDrafts(outer),{source:"edited"});
assert.deepEqual(collectDrafts(local),{"simulation-design":"iconic"});
for(let i=0;i<groups.length;i++)assert.deepEqual(groups[i].workspace.children,originals[i]);
groups[1].workspace.children[0].liveChild=new Node();choose("simulation-design","words");
assert.equal(root.dataset.uiDesign,"iconic");assert.equal(moves,6);assert.equal(field.value,"iconic");assert.equal(memory.get("pswb-drafts:simulation-design"),"iconic");
groups[1].workspace.children[0].liveChild=null;choose("simulation-design","words");assert.equal(moves,9);assert.equal(resizes,3);
for(let i=0;i<groups.length;i++){
 assert.equal(groups[i].workspace.children[0],originals[i][1]);assert.equal(groups[i].workspace.children[1],originals[i][2]);
 assert.equal(groups[i].workspace.children[2],originals[i][0]);assert.equal(originals[i][1].children[0],groups[i].canvas);
 assert.equal(originals[i][1].children[1],groups[i].iframe);assert.equal(originals[i][0].children[0],groups[i].number);
}
// A view event queued before disposal must not change the detached owner's selector.
showView("simulation");dispose();local.hidden=false;chrome.value="iconic";await Promise.resolve();
assert.equal(local.hidden,false);assert.equal(chrome.value,"iconic");
choose("simulation-design","iconic");assert.equal(moves,9);
assert.equal(listeners.get("ui-chrome-action").size,0);
assert.equal(listeners.get("ui-chrome-view").size,1); // only the host listener remains
console.log("design presets ok");
"""


@pytest.mark.skipif(not node26(), reason="run_node requires Node 26+")
def test_design_presets_apply_actual_shared_records_module_without_moving_live_nodes():
    data = themelib.validate_design_presets(DESIGN_SPEC, **DESIGN_VOCABULARY)
    assert "design presets ok" in node_js(DESIGN_PRESET_JS, json.dumps(data)).stdout

# ═══ 🗂️ catalog ══════════════════════════════════════════════════════════════════════════════════════════
# Consumer data stays data: catalog generation needs only the standard library.

class CatalogTests(unittest.TestCase):
    def spec(self):
        return sitelib.example_data('catalog-report')

    def test_both_examples_are_deterministic_and_do_not_mutate(self):
        for name in ('catalog-report', 'catalog-projects'):
            with self.subTest(name=name):
                spec = sitelib.example_data(name)
                before = copy.deepcopy(spec)
                page = partslib.catalog_document(spec)
                self.assertEqual(page, partslib.catalog_document(spec))
                self.assertEqual(spec, before)
                tree = blueprobe.HtmlTree(page)
                self.assertEqual(len(tree.css('h1')), 1)
                self.assertEqual(len(tree.css('article')), 2)
                self.assertFalse(any(tree.css(tag) for tag in ('script', 'link', 'img', 'iframe', 'base')))

    def test_hostile_text_is_escaped_in_all_fields(self):
        hostile = '\"</style><script>alert(1)</script><img src=x> 日本語 🧪'
        spec = self.spec()
        spec.update(title=hostile, description=hostile)
        for item in spec['items']:
            item.update(title=hostile, summary=hostile, details=hostile, category=hostile)
            item['links'] = [{'label': hostile, 'href': './result.html?x=%22&y=1'}]
        page = partslib.catalog_document(spec)
        self.assertNotIn(hostile, page)
        self.assertIn('&lt;script&gt;', page)
        tree = blueprobe.HtmlTree(page)
        self.assertFalse(any(tree.css(tag) for tag in ('script', 'img')))

    def test_ids_are_unique_prefixed_and_match_navigation(self):
        spec = self.spec()
        spec['items'][0]['id'] = 'top'
        tree = blueprobe.HtmlTree(partslib.catalog_document(spec))
        ids = [node.attributes['id'] for node in tree.css('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn('catalog-item-top', ids)
        for node in tree.css('a'):
            attrs = node.attributes
            if attrs['href'].startswith('#'):
                self.assertIn(attrs['href'][1:], ids)
        spec['items'][1]['id'] = 'top'
        with self.assertRaises(ValueError):
            partslib.catalog_document(spec)

    def test_bad_ids(self):
        for identity in ('', 'two words', '日本語', 'x" onclick="bad', '1bad', 'x' * 129, None, 1):
            with self.subTest(identity=identity):
                spec = self.spec()
                spec['items'][0]['id'] = identity
                with self.assertRaises(ValueError):
                    partslib.catalog_document(spec)

    def test_rejects_unsafe_or_nonportable_links(self):
        for target in ('javascript:alert(1)', 'JaVaScRiPt:alert(1)', 'java\nscript:alert(1)',
                       'data:text/html,bad', 'http://example.com', '//example.com', '/absolute',
                       '\\evil.test', 'https:\\evil.test', 'https:evil.test',
                       'https://@example.com', 'https://user:pass@example.com', 'https://example.com:bad',
                       'https://[broken', ' ./index.html', '', None):
            with self.subTest(target=target):
                spec = self.spec()
                spec['items'][0]['links'][0]['href'] = target
                with self.assertRaises(ValueError):
                    partslib.catalog_document(spec)

    def test_relative_links_remain_relative_at_each_pages_subpath(self):
        spec = self.spec()
        expected = ['?q=foo:bar', './evidence/result.json?view=1#ok', '../guide.html', '#catalog-item-timing',
                    'https://example.com/reference?q=1&lang=ja']
        spec['items'][0]['links'] = [{'label': str(i), 'href': target} for i, target in enumerate(expected)]
        hrefs = [node.attributes['href'] for node in blueprobe.HtmlTree(partslib.catalog_document(spec)).css('a')]
        for target in expected:
            self.assertIn(target, hrefs)
        for base in ('https://owner.github.io/repo-a/', 'https://owner.github.io/repo-b/nested/'):
            self.assertEqual(urljoin(base, expected[1]), base + 'evidence/result.json?view=1#ok')

    def test_invalid_fields_types_and_limits(self):
        variants = [None, {}, {'schema': 'other', 'title': 'x', 'items': []}]
        for key, value in [('title', ''), ('title', 42), ('items', {}), ('description', '\x00'),
                           ('description', '\ud800'), ('items', [{}] * 513), ('unknown', True)]:
            spec = self.spec()
            spec[key] = value
            variants.append(spec)
        for change in ({'unknown': 1}, {'title': ''}, {'summary': []}, {'links': {}},
                       {'links': [{'label': 'x', 'href': './ok', 'target': '_blank'}]},
                       {'links': [{'label': '', 'href': './ok'}]}, {'details': 'x' * 16001}):
            spec = self.spec()
            spec['items'][0].update(change)
            variants.append(spec)
        for spec in variants:
            with self.subTest(spec=str(spec)[:100]):
                with self.assertRaises(ValueError):
                    partslib.catalog_document(spec)

    def test_empty_catalog_and_all_themes(self):
        spec = {'schema': 'pswb-catalog/1', 'title': 'Empty', 'items': []}
        for theme in themelib.THEMES + themelib.CANDIDATE_THEMES:
            self.assertIn(f'data-ui-theme="{theme}"', partslib.catalog_document(spec, theme=theme))
        with self.assertRaises(ValueError):
            partslib.catalog_document(spec, theme='unknown')

    def test_catalog_cli_utf8_under_legacy_encoding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'spec.json'
            for name in ('catalog-report', 'catalog-projects'):
                spec = sitelib.example_data(name)
                path.write_text(json.dumps(spec), encoding='utf-8')
                result = subprocess.run([sys.executable, '-S', ui.__file__, '--catalog', str(path)],
                                        env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
                                        capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.decode('utf-8'), partslib.catalog_document(spec))
                example = subprocess.run([sys.executable, '-S', ui.__file__, '--example', name],
                                         env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
                                         capture_output=True, timeout=10)
                self.assertEqual(example.returncode, 0, example.stderr)
                self.assertEqual(json.loads(example.stdout.decode('utf-8')), spec)

    def test_isolated_single_file_and_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'pysaiyanweboo.py').write_bytes(Path(ui.__file__).read_bytes())
            shutil.copytree(Path(ui.__file__).resolve().parent / 'pswlib', root / 'pswlib', ignore=shutil.ignore_patterns('__pycache__'))   # 📦 #710
            (root / 'input.json').write_text(json.dumps(self.spec(), ensure_ascii=False), encoding='utf-8')
            done = cli_args.run_cli(root / 'pysaiyanweboo.py', '--catalog', root / 'input.json', python_options=('-I', '-S'), timeout=10)
            self.assertEqual(done.returncode, 0, done.stderr)
            # The copy outside the checkout cannot know its commit; only the generator meta differs.
            self.assertEqual(sharedlib.GENERATOR_META.sub('', done.stdout), sharedlib.GENERATOR_META.sub('', partslib.catalog_document(self.spec())))
            (root / 'input.json').write_text('{"invalid": true}', encoding='utf-8')
            bad = cli_args.run_cli(root / 'pysaiyanweboo.py', '--catalog', root / 'input.json', python_options=('-I', '-S'), timeout=10)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, '')


class ComponentStateSampleTests(unittest.TestCase):
    """🧩 Component state samples: empty, error, a very long title (Japanese too) and a 320px frame, per component, for catalog_document and the front page."""
    PAIRS = [(c, s) for c in ('card', 'field', 'list') for s in ('empty', 'error', 'long-title', 'narrow')]

    def test_the_list_names_every_component_and_state_once(self):
        listed = partslib.state_samples()
        self.assertEqual([(e['component'], e['state']) for e in listed], self.PAIRS)
        self.assertEqual((partslib.STATE_COMPONENTS, partslib.STATE_NAMES), (('card', 'field', 'list'), ('empty', 'error', 'long-title', 'narrow')))
        self.assertEqual(len(listed), len(self.PAIRS), 'covered + unreachable + uncovered = total: 12 + 0 + 0')
        for entry in listed:
            identity = f"state-{entry['component']}-{entry['state']}"
            self.assertEqual(entry, {'id': identity, 'selector': '#' + identity, 'component': entry['component'], 'state': entry['state'],
                                     'width': 320 if entry['state'] == 'narrow' else None})
        self.assertEqual(partslib.STATE_NARROW_WIDTH, 320)

    def test_each_sample_is_found_by_its_id_and_data_attributes(self):
        for component, state in self.PAIRS:
            with self.subTest(component=component, state=state):
                tree = blueprobe.HtmlTree(partslib.state_sample_html(component, state))
                root = next(tree.root.iter())
                attrs = root.attributes
                self.assertEqual((root.tag, attrs['id'], attrs['role'], attrs['aria-label']), ('div', f'state-{component}-{state}', 'group', f'{component} · {state}'))
                self.assertEqual((attrs['data-ui-component'], attrs['data-ui-state']), (component, state))
                self.assertEqual(attrs.get('data-ui-width'), '320' if state == 'narrow' else None)
                frame = next(root.iter()).attributes['class'].split()
                self.assertEqual('ui-state-narrow' in frame, state == 'narrow')
                ids = [node.attributes['id'] for node in tree.css('[id]')]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertFalse(any(tree.css(tag) for tag in ('script', 'img', 'iframe', 'link')))

    def test_every_sample_has_real_text_and_a_real_control(self):
        for component, state in self.PAIRS:
            with self.subTest(component=component, state=state):
                html = partslib.state_sample_html(component, state)
                tree = blueprobe.HtmlTree(html)
                counts = {tag: len(tree.css(tag)) for tag in ('button', 'input', 'a', 'h3', 'label')}
                controls = counts['button'] + counts['input'] + counts['a']
                self.assertGreaterEqual(controls, 1)
                self.assertEqual(counts['button'], 0 if component == 'list' and state in ('long-title', 'narrow') else 1)
                self.assertEqual(counts['a'], 2 if component == 'list' and state in ('long-title', 'narrow') else 0)
                self.assertEqual(counts['input'], 1 if component == 'field' else 0)
                self.assertEqual(counts['h3'] + counts['label'], 1, 'one heading, or one label for the field')
                self.assertGreater(len(tree.root.text().strip()), 10)

    def test_empty_says_so_and_offers_the_first_action(self):
        for component in partslib.STATE_COMPONENTS:
            html = partslib.state_sample_html(component, 'empty')
            self.assertIn('Add the first item', html)
            self.assertIn('class="ui-muted"', html)
            self.assertNotIn('role="alert"', html)

    def test_error_is_announced_and_offers_a_retry_or_ties_the_message_to_the_input(self):
        for component in ('card', 'list'):
            html = partslib.state_sample_html(component, 'error')
            self.assertEqual(html.count('role="alert"'), 1)
            self.assertIn('Try again', html)
        tree = blueprobe.HtmlTree(partslib.state_sample_html('field', 'error'))
        inputs = [node.attributes for node in tree.css('input')]
        self.assertEqual((inputs[0]['aria-invalid'], inputs[0]['aria-describedby']), ('true', 'state-field-error-input-error'))
        self.assertIn('state-field-error-input-error', [node.attributes['id'] for node in tree.css('[id]')])
        self.assertEqual(partslib.state_sample_html('field', 'error').count('Enter a name before saving.'), 1)
        self.assertIn('Try again', partslib.state_sample_html('field', 'error'))

    def test_a_very_long_title_is_japanese_and_has_a_token_with_no_break(self):
        for component in partslib.STATE_COMPONENTS:
            html = partslib.state_sample_html(component, 'long-title')
            self.assertIn(partslib._STATE_LONG_TITLE, html)
            self.assertRegex(html, r'[ぁ-ん]')
            self.assertRegex(html, r'[A-Za-z_]{60}')
        self.assertLessEqual(len(partslib._STATE_LONG_TITLE), 200)

    def test_normal_titles_stay_short(self):
        for component, title in (('card', 'Inbox'), ('field', 'Display name'), ('list', 'Reading list')):
            for state in ('empty', 'error', 'narrow'):
                self.assertIn(title, partslib.state_sample_html(component, state))
                self.assertNotIn(partslib._STATE_LONG_TITLE, partslib.state_sample_html(component, state))

    def test_heading_level_follows_the_page_outline(self):
        self.assertIn('<h3>Inbox</h3>', partslib.state_sample_html('card', 'empty'))
        self.assertIn('<h5>Inbox</h5>', partslib.state_sample_html('card', 'empty', heading_level=5))
        self.assertIn('<h5>Reading list</h5>', partslib.state_sample_html('list', 'empty', heading_level=5))

    def test_unknown_samples_fail_closed(self):
        for component, state in (('table', 'empty'), ('card', 'loading'), ('', ''), (None, 'empty'), ('card', None), (['card'], 'empty'), ('card', {})):
            with self.subTest(component=component, state=state):
                with self.assertRaises(ValueError):
                    partslib.state_sample_html(component, state)

    def test_the_section_indexes_every_sample(self):
        html = partslib.state_samples_html()
        tree = blueprobe.HtmlTree(html)
        ids = [node.attributes['id'] for node in tree.css('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([node.attributes['id'] for node in tree.css('[data-ui-component]')], [e['id'] for e in partslib.state_samples()])
        links = [node.attributes for node in tree.css('a[data-ui-sample]')]
        self.assertEqual([a['data-ui-sample'] for a in links], [e['id'] for e in partslib.state_samples()])
        for link in links:
            self.assertEqual(link['href'], '#' + link['data-ui-sample'])
            self.assertIn(link['data-ui-sample'], ids)
        self.assertEqual(html.count('data-ui-state-index'), 1)
        self.assertEqual(html.count('data-ui-state-samples'), 1)
        self.assertEqual(html.count('<h3>Component states</h3>'), 1)
        self.assertEqual(html.count('<h4>'), 8)
        self.assertEqual(partslib.state_samples_html(heading_level=2).count('<h2>Component states</h2>'), 1)
        self.assertIn('<h3>Inbox</h3>', partslib.state_samples_html(heading_level=2))
        self.assertFalse(any(tree.css(tag) for tag in ('script', 'img', 'iframe', 'link')))

    def test_the_front_page_cards_carry_the_samples(self):
        cards = sitelib._example_cards('./examples/')
        self.assertTrue(cards.endswith(partslib.state_samples_html()))
        self.assertEqual(cards.count('data-ui-component='), 12)
        page = (ROOT / 'ui.html').read_text(encoding='utf-8')
        self.assertIn(partslib.state_samples_html(), page)
        self.assertEqual(page.count('data-ui-state-samples'), 1)
        self.assertIn(sourceslib.css_source('states.css'), page)
        ids = re.findall(r' id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)), 'one DOM id per element on the front page')

    def test_the_catalog_names_each_sample_and_renders_it(self):
        spec = partslib.state_catalog()
        before = copy.deepcopy(spec)
        self.assertEqual(sitelib.example_data('catalog-states'), spec)
        self.assertEqual([(i['component'], i['state']) for i in spec['items']], self.PAIRS)
        self.assertEqual([i['id'] for i in spec['items']], [e['id'] for e in partslib.state_samples()])
        page = partslib.catalog_document(spec)
        self.assertEqual(spec, before)
        self.assertEqual(page, partslib.catalog_document(spec))
        tree = blueprobe.HtmlTree(page)
        ids = [node.attributes['id'] for node in tree.css('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in partslib.state_samples():
            self.assertIn(entry['id'], ids)
            self.assertIn('catalog-item-' + entry['id'], ids)
            self.assertEqual(page.count(partslib.state_sample_html(entry['component'], entry['state'])), 1)
        self.assertEqual(len(tree.css('h1')), 1)
        self.assertFalse(any(tree.css(tag) for tag in ('script', 'link', 'img', 'iframe', 'base')))
        self.assertEqual(page.count(sourceslib.css_source('states.css')), 1)
        for node in tree.css('a'):
            attrs = node.attributes
            if attrs['href'].startswith('#'):
                self.assertIn(attrs['href'][1:], ids)

    def test_a_catalog_without_samples_is_unchanged(self):
        for name in ('catalog-report', 'catalog-projects'):
            self.assertNotIn('ui-state', partslib.catalog_document(sitelib.example_data(name)))

    def test_a_catalog_may_mix_samples_with_plain_items(self):
        spec = sitelib.example_data('catalog-report')
        spec['items'].append({'id': 'one', 'title': 'One sample', 'component': 'card', 'state': 'empty'})
        page = partslib.catalog_document(spec)
        self.assertEqual(page.count('data-ui-component='), 1)
        self.assertIn('catalog-item-comparison', page)

    def test_bad_sample_fields_fail_closed(self):
        base = {'schema': 'pswb-catalog/1', 'title': 'T', 'items': []}
        bad = ([{'id': 'a', 'title': 'a', 'component': 'card'}, {'id': 'a', 'title': 'a', 'state': 'empty'},
                {'id': 'a', 'title': 'a', 'component': 'table', 'state': 'empty'}, {'id': 'a', 'title': 'a', 'component': 'card', 'state': 'later'},
                {'id': 'a', 'title': 'a', 'component': ['card'], 'state': 'empty'}, {'id': 'a', 'title': 'a', 'component': 'card', 'state': None}],
               [{'id': 'a', 'title': 'a', 'component': 'card', 'state': 'empty'}, {'id': 'b', 'title': 'b', 'component': 'card', 'state': 'empty'}])
        for items in bad:
            with self.subTest(items=items):
                with self.assertRaises(ValueError):
                    partslib.catalog_document({**base, 'items': items})

    def test_the_cli_prints_and_renders_the_states(self):
        shown = pswb_cli('--example', 'catalog-states', timeout=60)
        self.assertEqual((shown.returncode, json.loads(shown.stdout)), (0, partslib.state_catalog()))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'states.json'
            path.write_text(shown.stdout, encoding='utf-8')
            done = pswb_cli('--catalog', str(path), timeout=60)
        self.assertEqual((done.returncode, done.stdout), (0, partslib.catalog_document(partslib.state_catalog())))

    GOLDEN = json.loads((ROOT / 'tests/fixtures/state_samples.json').read_text(encoding='utf-8'))

    @staticmethod
    def main_of(page):
        return re.search(r'<main.*</main>', page, re.S).group(0)

    def test_the_markup_and_wording_of_every_sample_is_pinned(self):
        """The 12 samples, their section and the catalog are reviewed output (tests/fixtures/state_samples.json), so a changed word, class or attribute is a visible diff."""
        for entry in partslib.state_samples():
            self.assertEqual(partslib.state_sample_html(entry['component'], entry['state']), self.GOLDEN['samples'][entry['id']], entry['id'])
        self.assertEqual(set(self.GOLDEN['samples']), {e['id'] for e in partslib.state_samples()})
        self.assertEqual(partslib.state_samples_html(), self.GOLDEN['section'])
        self.assertEqual(partslib.state_catalog(), self.GOLDEN['catalog'])
        self.assertEqual(sourceslib.css_source('states.css'), self.GOLDEN['css'])
        self.assertEqual(self.main_of(partslib.catalog_document(partslib.state_catalog())), self.GOLDEN['catalog_main'])
        self.assertEqual(self.main_of(partslib.catalog_document(sitelib.example_data('catalog-report'))), self.GOLDEN['catalog_report_main'], 'a catalog without samples is as it was')

    def test_a_catalog_without_samples_carries_no_sample_sheet_or_residue(self):
        page = partslib.catalog_document(sitelib.example_data('catalog-report'))
        style = re.search(r'<style>(.*?)</style>', page, re.S).group(1)
        self.assertTrue(style.endswith('.ui-catalog section{scroll-margin-top:1rem}'))
        self.assertNotIn(sourceslib.css_source('states.css'), page)
        with_samples = re.search(r'<style>(.*?)</style>', partslib.catalog_document(partslib.state_catalog()), re.S).group(1)
        self.assertTrue(with_samples.endswith(sourceslib.css_source('states.css')))

    def test_text_from_the_tables_is_escaped(self):
        hostile = '<b>&"x'
        with mock.patch.dict(partslib._STATE_NOTES['card'], {'empty': hostile, 'error': hostile}), \
                mock.patch.dict(partslib._STATE_NOTES['field'], {'empty': hostile, 'error': hostile, 'narrow': hostile}), \
                mock.patch.dict(partslib._STATE_NOTES['list'], {'empty': hostile, 'error': hostile}), \
                mock.patch.dict(partslib._STATE_TITLES, {'card': hostile, 'field': hostile, 'list': hostile}), \
                mock.patch.object(partslib, '_STATE_LIST_LINKS', (hostile,)):
            for component, state in (('card', 'empty'), ('card', 'error'), ('field', 'empty'), ('field', 'error'), ('field', 'narrow'),
                                     ('list', 'empty'), ('list', 'error'), ('list', 'narrow')):
                html = partslib.state_sample_html(component, state)
                self.assertNotIn('<b>', html, (component, state))
                self.assertIn('&lt;b&gt;&amp;', html, (component, state))

    def test_the_sample_fields_name_their_error(self):
        item = {'id': 'a', 'title': 'a', 'component': 'card'}
        for items, message in (([item], '^component and state go together$'), ([{**item, 'state': 'empty'}, {**item, 'id': 'b', 'state': 'empty'}], '^duplicate state sample$'),
                               ([{**item, 'extra': 1}], '^invalid item fields$')):
            with self.assertRaisesRegex(ValueError, message):
                partslib.catalog_document({'schema': 'pswb-catalog/1', 'title': 'T', 'items': items})
        with self.assertRaisesRegex(ValueError, "^unknown state sample: 'table' 'empty'$"):
            partslib.state_sample_html('table', 'empty')
        page = partslib.catalog_document({'schema': 'pswb-catalog/1', 'title': 'T', 'items': [{**item, 'title': 'tt', 'summary': 'S', 'state': 'empty'}]})
        self.assertIn('<h2>tt</h2><p>S</p><div class="ui-state-sample"', page, 'no category, no badge')

    def test_the_cards_are_the_grid_then_the_samples(self):
        cards = sitelib._example_cards('./examples/')
        self.assertTrue(cards[:-len(partslib.state_samples_html())].endswith('</article></section>'))

    def test_the_sheet_lifts_every_control_to_44px_and_keeps_the_narrow_frame_at_320px(self):
        css = sourceslib.css_source('states.css')
        for rule in ('.ui-state-narrow{width:320px}', 'min-height:44px', '.ui-state-index a,.ui-state-list a,.ui-catalog a{display:inline-flex;align-items:center;min-height:44px}',
                     '.ui-state-frame{max-width:100%'):
            self.assertIn(rule, css)
        self.assertTrue(css.startswith('@layer components{'))


# ═══ 🔎 collection.js ═════════════════════════════════════════════════════════════════════════════════════

@pytest.mark.skipif(not node26(), reason="Node 26+ is optional in Python-only environments")
def test_collection_js_contract_in_node():
    # collection.js (the browser module) in Node: callbacks for text, facets and predicates, which the JSON tool above has no use for.
    collection_js = r"""const assert = require('node:assert/strict');
const { filterItems, normalizeText } = require('./js/collection.js');
const items = [
  { name: 'Aoi', desc: 'Baseball analysis', topics: ['python', 'sports'], archived: false },
  { name: 'Ironmate', desc: 'Slides', topics: ['javascript', 'slides'], archived: false },
  { name: 'Legacy', desc: null, topics: ['python'], archived: true },
];
const snapshot = JSON.stringify(items);
const text = item => [item.name, item.desc, ...(item.topics || [])];
assert.deepEqual(filterItems(items, { query: '  PYTHON  ', text }).map(x => x.name), ['Aoi', 'Legacy']);
assert.deepEqual(filterItems(items, { query: 'python', text, facets: { archived: false } }).map(x => x.name), ['Aoi']);
assert.deepEqual(filterItems(items, { facets: { topic: 'slides', archived: false }, facetValues: { topic: item => item.topics } }).map(x => x.name), ['Ironmate']);
assert.deepEqual(filterItems(items, { query: 'nothing', text }), []);
assert.deepEqual(filterItems(items), items);
assert.deepEqual(filterItems(items, { facets: { archived: undefined } }), items);
assert.deepEqual(filterItems(items, { predicates: [item => !item.archived, item => item.name.length > 3] }).map(x => x.name), ['Ironmate']);
assert.equal(normalizeText(null), '');
assert.deepEqual(filterItems([{name:'日本語'}, {name:'English'}], { query:'日本', text:x=>x.name }), [{name:'日本語'}]);
assert.deepEqual(filterItems([{name: 'x', tag: 0}, {name: 'y', tag: false}], {facets: {tag: false}}).map(x=>x.name), ['y']);
assert.deepEqual(filterItems([null, { name:'ok' }], {facets: {name: 'ok'}}), [{name:'ok'}]);
for (const invalid of [null, {}, 'x']) assert.throws(() => filterItems(invalid), TypeError);
assert.throws(() => filterItems(items, {text: 'name'}), TypeError);
assert.throws(() => filterItems(items, {predicates: [true]}), TypeError);
assert.throws(() => filterItems(items, {facets: {name: 'x'}, facetValues: {name: 'x'}}), TypeError);
assert.equal(JSON.stringify(items), snapshot, 'input items remain unchanged');
console.log('collection filtering contract passed');"""
    assert "collection filtering contract passed" in node_js(collection_js).stdout


# ═══ 📥 source panel ══════════════════════════════════════════════════════════════════════════════════════
# The generic source panel: a name (one GET) or pasted JSON read through a consumer's declarative spec into Markdown tables.
#
# Python (``pswlib.doors.source_*``) extracts; markdown's ``table`` writes each pipe table; ``source.js`` must agree.
# ``tests/fixtures/source/cases.toon`` is run by both.

FIX = ROOT / "tests" / "fixtures" / "source"

SOURCE_CASES = parse_toon((FIX / "cases.toon").read_text(encoding="utf-8"))
POKEMON = parse_toon((FIX / "pokeapi.spec.toon").read_text(encoding="utf-8"))
DITTO = (FIX / "ditto.json").read_text(encoding="utf-8")
DITTO_MD = (FIX / "ditto.md").read_text(encoding="utf-8")
_CANONICAL_MARKDOWN = None


def canonical_markdown():
    """The pinned markdown.py (MAKIMONO's render-sources pin), staged once under build/."""
    global _CANONICAL_MARKDOWN
    if _CANONICAL_MARKDOWN is None:
        from scripts import ci_checks
        staged = os.environ.get("RENDER_MARKET_SOURCE_ROOT")
        path = Path(staged) / "markdown" / "markdown.py" if staged else None
        if path is None or not path.is_file():
            dest = ROOT / "build" / "canonical-markdown"
            provider = cli_args.load_vendored("pysaiyanweboo_source_gh_identity", ROOT / "vendor/gh_identity.py")
            pin = next(row for row in ci_checks.render_market_pins(provider) if row[0] == "markdown")
            ci_checks.stage_render_sources(dest, provider, pins=(pin,))
            path = dest / "markdown" / "markdown.py"
        _CANONICAL_MARKDOWN = cli_args.load_vendored("pysaiyanweboo_canonical_markdown", path)
    return _CANONICAL_MARKDOWN


def source_extract_markdown(extract):
    """``#`` title, then markdown.table for each extract table: the Markdown source.js writes."""
    md = canonical_markdown()
    title = str(extract["title"]).replace("\r", " ").replace("\n", " ")
    return "# " + title + "\n\n" + "\n".join(md.table(table["headers"], table["rows"]) for table in extract["tables"])


def _minimal(**over):
    spec = {"id": "t", "label": "Name", "name": "[a-z]+", "url": "https://example.test/{name}", "title": "T",
            "tables": [{"headers": ["a"], "rows": [[{"key": "a"}]]}]}
    spec.update(over)
    return spec


@pytest.mark.parametrize("case", SOURCE_CASES["extract"], ids=lambda c: c["name"])
def test_extract_cases_match_source_js(case):
    if "markdown" in case:
        assert source_extract_markdown(doorlib.source_extract(case["spec"], case["source"])) == case["markdown"]
    else:
        with pytest.raises(ValueError) as caught:
            doorlib.source_extract(case["spec"], case["source"])
        assert str(caught.value) == case["error"]


def test_name_and_url_cases_match_source_js():
    names = SOURCE_CASES["names"]
    for text, want in names["valid"]:
        assert doorlib.source_name(names["spec"], text) == want
    for text in names["invalid"]:
        assert doorlib.source_name(names["spec"], text) == ""
    for text, want in names["urls"]:
        assert doorlib.source_url(names["spec"], text) == want


def test_pokemon_spec_reproduces_the_lab_markdown_byte_for_byte():
    # tests/fixtures/source/ditto.md is what MAKIMONO's adapters/pokeapi.py writes for the same JSON.
    extract = doorlib.source_extract(POKEMON, DITTO)
    assert source_extract_markdown(extract) == DITTO_MD
    assert source_extract_markdown(doorlib.source_extract(POKEMON, json.loads(DITTO))) == DITTO_MD
    assert extract["title"] == "ditto (#132)" and [t["headers"] for t in extract["tables"]][0] == ["type", "height m", "weight kg"]
    assert doorlib.source_url(POKEMON, " Ditto ") == "https://pokeapi.co/api/v2/pokemon/ditto"
    assert doorlib.source_url(POKEMON, "../x") == "" and doorlib.source_url(POKEMON, "") == ""


def test_extract_limits_and_messages():
    with pytest.raises(ValueError, match="exceeds"):
        doorlib.source_extract(POKEMON, " " * (doorlib.SOURCE_LIMIT + 1))
    small = dict(POKEMON, limit=10)
    with pytest.raises(ValueError, match="exceeds 10 bytes"):
        doorlib.source_extract(small, DITTO)
    with pytest.raises(ValueError, match="source is not JSON"):
        doorlib.source_extract(POKEMON, "{")
    with pytest.raises(ValueError, match="not a PokéAPI pokemon response"):
        doorlib.source_extract(POKEMON, '{"name":"x","id":1}')
    # With no custom error text the generic one is used; deep nesting never escapes as another exception type.
    with pytest.raises(ValueError, match="not the expected response"):
        doorlib.source_extract(_minimal(), "{}")
    with pytest.raises(ValueError):  # a pathologically deep document is refused, never a RecursionError
        doorlib.source_extract(_minimal(), "[" * 100000 + "]" * 100000)


@pytest.mark.parametrize("change, why", [
    (lambda s: s.update(extra=1), "unknown key"),
    (lambda s: s.pop("tables"), "tables required"),
    (lambda s: s.update(id="Bad Id"), "id token"),
    (lambda s: s.update(url="http://example.test/{name}"), "https only"),
    (lambda s: s.update(url="https://u:p@example.test/{name}"), "no credentials"),
    (lambda s: s.update(url="https://example.test/{name}/{name}"), "one {name}"),
    (lambda s: s.update(url="https://example.test/ {name}"), "no blanks"),
    (lambda s: s.update(name="(?i)abc"), "no inline flags"),
    (lambda s: s.update(name="é+"), "ASCII pattern"),
    (lambda s: s.update(name="("), "valid regex"),
    (lambda s: s.update(limit=0), "limit range"),
    (lambda s: s.update(limit=doorlib.SOURCE_LIMIT + 1), "limit range"),
    (lambda s: s.update(limit=True), "limit int"),
    (lambda s: s.update(tables=[]), "at least one table"),
    (lambda s: s.update(tables=[{"headers": ["a"], "rows": [[{"key": "a"}]], "each": "x", "cells": []}]), "rows xor each"),
    (lambda s: s.update(tables=[{"headers": ["a", "b"], "rows": [[{"key": "a"}]]}]), "one cell per header"),
    (lambda s: s.update(tables=[{"headers": ["a"], "rows": [[{"key": "a", "bogus": 1}]]}]), "cell keys"),
    (lambda s: s.update(tables=[{"headers": ["a"], "rows": [[{"key": "a", "div": 0}]]}]), "div nonzero"),
    (lambda s: s.update(tables=[{"headers": ["a"], "rows": [[{"key": ""}]]}]), "key required"),
    (lambda s: s.update(label="x" * 401), "text length"),
], ids=lambda v: v if isinstance(v, str) else "")
def test_spec_validation_rejects(change, why):
    spec = _minimal()
    change(spec)
    with pytest.raises(ValueError):
        doorlib.source_spec(spec)
    with pytest.raises(ValueError):
        doorlib.source_panel_html(spec)


def test_spec_validation_accepts_the_shipped_specs_and_non_objects_fail():
    assert doorlib.source_spec(POKEMON) is POKEMON and doorlib.source_spec(_minimal())
    for bad in (None, [], "x", 3):
        with pytest.raises(ValueError):
            doorlib.source_spec(bad)


def test_panel_html_carries_the_spec_and_escapes_text():
    spec = _minimal(label='<b>"Name"</b>', heading="<script>x</script>", note="a & b", placeholder='"><img src=x>')
    page = doorlib.source_panel_html(spec, heading_level=3)
    assert page.startswith('<section class="ui-panel ui-source" id="source-t" data-ui-source data-source-spec="')
    assert "<h3>&lt;script&gt;x&lt;/script&gt;</h3>" in page and "<script>" not in page and "<img" not in page
    assert "&lt;b&gt;&quot;Name&quot;&lt;/b&gt;" in page or "&lt;b&gt;" in page
    attribute = re.search(r'data-source-spec="([^"]*)"', page).group(1)
    assert json.loads(html.unescape(attribute)) == spec
    for hook in ("data-source-name", "data-source-fetch", "data-source-open", "data-source-text", "data-source-extract",
                 "data-source-status", "data-source-error", "data-source-output"):
        assert hook in page
    assert re.search(r'<p class="ui-source-error" role="alert" data-source-error hidden>', page)
    assert re.search(r'<pre class="ui-output" data-source-output hidden>', page)
    assert 'role="status"' in page
    # heading_level falls back to 2 for anything outside 1..6; the panel never embeds a network address outside its spec attribute.
    assert "<h2>" in doorlib.source_panel_html(spec, heading_level=9)
    assert "<h2>" in doorlib.source_panel_html(spec, heading_level="3")
    assert "example.test" not in re.sub(r'data-source-spec="[^"]*"', "", page)


def test_panel_html_for_pokemon_has_stable_ids():
    page = doorlib.source_panel_html(POKEMON)
    assert 'id="source-pokemon"' in page and 'for="pokemon-name"' in page and 'id="pokemon-text"' in page
    assert ">Pokémon<" in page and "Pokémon name or number" in page


def test_css_and_js_are_python_data_and_ship_with_the_bundle():
    css = sourceslib.bundled_css()
    assert ".ui-source-row" in css and ".ui-source-error" in css and "var(--ui-danger)" in css
    assert sourceslib._CSS["source.css"].startswith("@layer components{")
    assert "source.js" in sourceslib.js_modules() and "pswbSource" in sourceslib.js_modules()["source.js"]
    # No module ships a network address of its own: the spec names it.
    assert "https://" not in sourceslib.js_modules()["source.js"]


def test_source_module_is_opt_in_and_written_by_site_export(tmp_path):
    assert "source.js" not in pagelib.render_document("A") and "data-ui-source" not in pagelib.render_document("A")
    assert sourceslib.js_source("source.js") is sourceslib.js_modules()["source.js"]
    assert "js/source.js" in "".join(sourceslib.write_js(tmp_path)).replace("\\", "/")
    assert (tmp_path / "js" / "source.js").read_text(encoding="utf-8") == sourceslib.js_modules()["source.js"]


def test_markdown_never_breaks_the_table_shape():
    extract = {"title": "a\nb", "tables": [{"headers": ["x|y"], "rows": [["1|2\n3"], ["\r"]]}]}
    out = source_extract_markdown(extract)
    md = canonical_markdown()
    assert out == "# a b\n\n" + md.table(["x|y"], [["1|2\n3"], ["\r"]])
    assert out == "# a b\n\n| x\\|y |\n| --- |\n| 1\\|2<br>3 |\n| \r |\n"
    for line in out.split("\n")[2:]:
        if line:
            assert line.startswith("| ") and line.endswith(" |")


def test_spec_is_not_mutated():
    before = copy.deepcopy(POKEMON)
    doorlib.source_extract(POKEMON, DITTO)
    doorlib.source_panel_html(POKEMON)
    doorlib.source_url(POKEMON, "ditto")
    assert POKEMON == before


@pytest.mark.skipif(not node26(), reason="run_node requires Node 26+")
def test_node_source_contract():
    # source.js in Node: the same cases (tests/fixtures/source/cases.toon) and Pokémon spec (pokeapi.spec.toon), bound by Python, loadSource with a fake fetch and bindSource on a fake panel.
    source_js = r"""const assert=require('node:assert/strict');
const fs=require('fs'),path=require('path');
const ui=require('./js/source.js');
const read=n=>fs.readFileSync(path.join(REPO,'tests','fixtures','source',n),'utf8');

// Same cases as tests/test_source_panel.py: identical Markdown, or the identical error text.
for(const c of cases.extract){
  if('markdown' in c)assert.equal(ui.sourceMarkdown(ui.sourceExtract(c.spec,c.source)),c.markdown,c.name);
  else assert.throws(()=>ui.sourceExtract(c.spec,c.source),e=>e.message===c.error,c.name);
}
const n=cases.names;
for(const [text,want] of n.valid)assert.equal(ui.sourceName(n.spec,text),want,JSON.stringify(text));
for(const text of n.invalid)assert.equal(ui.sourceName(n.spec,text),'',JSON.stringify(text));
for(const [text,want] of n.urls)assert.equal(ui.sourceUrl(n.spec,text),want,text);

// The Pokémon spec reproduces the Markdown MAKIMONO writes for the same JSON, byte for byte.
const pokemon=POKEMON,ditto=read('ditto.json');
assert.equal(ui.sourceMarkdown(ui.sourceExtract(pokemon,ditto)),read('ditto.md'));
assert.equal(ui.sourceMarkdown(ui.sourceExtract(pokemon,JSON.parse(ditto))),read('ditto.md'));
assert.equal(ui.sourceUrl(pokemon,' Ditto '),'https://pokeapi.co/api/v2/pokemon/ditto');
assert.equal(ui.sourceUrl(pokemon,'../x'),'');
assert.throws(()=>ui.sourceExtract(pokemon,'x'.repeat(2*1024*1024+1)),e=>/exceeds/.test(e.message));
assert.throws(()=>ui.sourceExtract(pokemon,'{"name":"x","id":1}'),e=>e.message===pokemon.error);

(async()=>{
  // loadSource: one request, headers fixed, every failure is a value (never a throw).
  const calls=[];
  const reply=(status,body)=>(url,opts)=>{calls.push([url,opts]);return Promise.resolve({status,ok:status>=200&&status<300,text:()=>Promise.resolve(body)});};
  let r=await ui.loadSource(pokemon,'Ditto',reply(200,ditto));
  assert.equal(r.ok,true);assert.equal(ui.sourceMarkdown(r.extract),read('ditto.md'));
  assert.equal(calls.length,1);assert.equal(calls[0][0],'https://pokeapi.co/api/v2/pokemon/ditto');
  assert.equal(calls[0][1].headers.Accept,'application/json');assert.equal(calls[0][1].redirect,'error');assert.equal(calls[0][1].credentials,'omit');
  r=await ui.loadSource(pokemon,'zzz',reply(404,'Not Found'));assert.deepEqual(r,{ok:false,error:'not found: zzz'});
  r=await ui.loadSource(pokemon,'zzz',reply(500,''));assert.deepEqual(r,{ok:false,error:'HTTP 500'});
  r=await ui.loadSource(pokemon,'zzz',reply(200,'<html>'));assert.deepEqual(r,{ok:false,error:'source is not JSON'});
  r=await ui.loadSource(pokemon,'zzz',reply(200,'{"a":1}'));assert.deepEqual(r,{ok:false,error:pokemon.error});
  r=await ui.loadSource(pokemon,'zzz',()=>Promise.reject(new TypeError('Failed to fetch')));
  assert.equal(r.ok,false);assert.match(r.error,/could not fetch \(Failed to fetch\)\. Open the JSON/);
  const before=calls.length;r=await ui.loadSource(pokemon,'bad name!',reply(200,ditto));
  assert.equal(r.ok,false);assert.equal(r.error,pokemon.missing);assert.equal(calls.length,before);

  // bindSource on a fake panel: Extract reads pasted JSON with no request, Fetch asks once, Open shows the address in a new tab.
  const fake=(nameValue)=>{
    const listeners={};
    const el=(k,extra={})=>({k,hidden:false,textContent:'',value:'',disabled:false,addEventListener(n,f){listeners[k+':'+n]=f;},...extra});
    const parts={name:el('name',{value:nameValue}),fetch:el('fetch'),open:el('open'),text:el('text'),extract:el('extract'),status:el('status'),error:el('error',{hidden:true}),output:el('output',{hidden:true})};
    const panel={getAttribute:n=>n==='data-source-spec'?JSON.stringify(pokemon):null,querySelector:s=>parts[s.replace('[data-source-','').replace(']','')]};
    return {listeners,parts,panel};
  };
  const {listeners,parts,panel}=fake('Ditto');
  const opened=[],fetched=[];
  const win={open:(...a)=>opened.push(a)};
  const handle=ui.bindSource(panel,{window:win,fetch:(u,o)=>{fetched.push(u);return Promise.resolve({status:200,ok:true,text:()=>Promise.resolve(ditto)});}});
  assert.equal(ui.bindSource(panel,{window:win}),handle,'binding twice returns the same handle');
  listeners['extract:click']();assert.equal(parts.error.hidden,false);assert.equal(parts.error.textContent,'Paste the JSON first.');assert.equal(parts.output.hidden,true);
  parts.text.value=ditto;listeners['extract:click']();
  assert.equal(parts.error.hidden,true);assert.equal(parts.output.hidden,false);assert.equal(parts.output.textContent,read('ditto.md'));
  assert.match(parts.status.textContent,/ditto \(#132\) — from pasted JSON/);assert.equal(fetched.length,0);
  parts.text.value='nope';listeners['extract:click']();assert.equal(parts.error.textContent,'source is not JSON');assert.equal(parts.output.hidden,true);assert.equal(parts.output.textContent,'');
  listeners['open:click']();assert.deepEqual(opened,[['https://pokeapi.co/api/v2/pokemon/ditto','_blank','noopener,noreferrer']]);
  parts.name.value='no way!';listeners['open:click']();assert.equal(opened.length,1);assert.equal(parts.error.textContent,pokemon.missing);
  parts.name.value='ditto';
  const pending=listeners['fetch:click']();assert.equal(parts.fetch.disabled,true);assert.equal(listeners['fetch:click'](),null,'a second press while one is in flight sends nothing');
  await pending;assert.equal(fetched.length,1);assert.equal(parts.fetch.disabled,false);assert.equal(parts.output.textContent,read('ditto.md'));assert.match(parts.status.textContent,/— fetched$/);

  // No fetch at all (no fetch option, no window.fetch): Fetch says so, and the paste path still works.
  const bare=fake('ditto');ui.bindSource(bare.panel,{window:{open(){}}});
  bare.listeners['fetch:click']();assert.equal(bare.parts.error.hidden,false);assert.match(bare.parts.error.textContent,/fetch is not available/);
  bare.parts.text.value=ditto;bare.listeners['extract:click']();assert.equal(bare.parts.output.textContent,read('ditto.md'));
  console.log('source.js ok');
})().catch(e=>{console.error(e);process.exit(1);});"""
    assert "source.js ok" in node_js(f"const cases={json.dumps(SOURCE_CASES)},POKEMON={json.dumps(POKEMON)};\n" + source_js).stdout


# ═══ 🎲 theme seed ════════════════════════════════════════════════════════════════════════════════════════
# The seed dial: theme.js gives the tokens of pysaiyanweboo.random_theme, seed for seed (Node), and the dial's HTML.
#
# Browser behaviour (dial, 🎲, ✖️, tap on a wall cell, named themes taking over) is in tests/integration/pages_browser.py.


def node_tokens(seeds):
    """randomTheme(seed) for every seed, run by Node on the module exactly as the page embeds it."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "theme.mjs").write_text(sourceslib.js_source("theme.js"), encoding="utf-8")
        (root / "run.mjs").write_text("import{randomTheme}from'./theme.mjs';const seeds=JSON.parse(process.argv[2]);"
                                      "process.stdout.write(JSON.stringify(seeds.map(s=>randomTheme(s))))", encoding="utf-8")
        done = subprocess.run([node26(), str(root / "run.mjs"), json.dumps(seeds)], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_the_page_gives_the_tokens_python_gives_for_every_seed():
    edges = [0, 1, 2, 11, 99, 2**31 - 1, 2**32 - 1, 2**32, 2**32 + 1, 2**40 + 5, 12345678901, 2**53 - 1, -1, -5, -2**32, -(2**40)]
    rng = random.Random(20261106)
    seeds = [*range(1500), *edges, *(rng.randrange(2**31) for _ in range(1500)), *(rng.randrange(2**53) for _ in range(300)),
             *(-rng.randrange(2**40) for _ in range(100))]
    got = node_tokens(seeds)
    assert len(got) == len(seeds)
    for seed, tokens in zip(seeds, got):
        expected = themelib.random_theme(seed)
        assert tokens == expected, seed
        assert list(tokens) == list(expected), seed               # the same order too: the page writes them out as Python does


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_a_seed_that_is_not_a_safe_integer_is_refused():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "theme.mjs").write_text(sourceslib.js_source("theme.js"), encoding="utf-8")
        (root / "run.mjs").write_text("import{randomTheme}from'./theme.mjs';const bad=[];for(const s of [1.5,NaN,Infinity,2**53,'3',null])"
                                      "{try{randomTheme(s);bad.push(String(s))}catch(e){if(!(e instanceof RangeError))bad.push(String(s))}}"
                                      "process.stdout.write(JSON.stringify(bad))", encoding="utf-8")
        done = subprocess.run([node26(), str(root / "run.mjs")], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == []


def test_theme_js_is_a_module_and_the_page_is_not_given_anything_to_run_by_it():
    assert "theme.js" in sourceslib.js_modules()
    source = sourceslib.js_source("theme.js")
    for name in ("randomTheme", "applySeed", "clearSeed", "bindSeed"):
        assert f"export function {name}" in source
    for banned in ("fetch(", "XMLHttpRequest", "WebSocket", "eval(", "innerHTML", "sessionStorage", "document.cookie"):
        assert banned not in source
    assert "</script" not in source.lower()


def test_the_dial_html_is_one_fieldset_with_the_hooks_bindSeed_looks_for():
    html = partslib.seed_dial_html()
    for hook in ("data-ui-seed ", "data-ui-seed-out", "data-ui-seed-roll", "data-ui-seed-off", 'type="range"', 'max="99"'):
        assert hook in html
    assert html.startswith("<fieldset") and html.endswith("</fieldset>") and html.count("<fieldset") == 1
    assert 'max="12"' in partslib.seed_dial_html(maximum=12)
    for bad in (0, -1, 2**31, 1.5, "9", True, None):
        with pytest.raises(ValueError):
            partslib.seed_dial_html(maximum=bad)


def test_front_html_is_one_main_view_a_menu_and_one_room_per_entry():
    rooms = [{"id": "alpha", "emoji": "🅰️", "title": "Alpha <b>", "text": "First & best", "link": "Go", "html": '<p id="alpha">a</p>'},
             {"id": "beta", "emoji": "🅱️", "title": "Beta", "html": '<section><h2 id="beta">b</h2></section>'}]
    page = sitelib.front_html("<p>MAIN</p>", rooms, title="Hub & <Co>", lead="Lead <i>", tags=("v1",), icon="./i.png", tools=themelib.seed_roll_html())
    assert page.count('<main class="ui-front">') == 1 and page.index("<p>MAIN</p>") < page.index('class="ui-room"')
    assert page.count('class="ui-room"') == 3                                                                         # the menu and two rooms
    assert '<section class="ui-room" id="rooms">' in page
    assert 'href="#alpha">Go →</a>' in page and 'href="#beta">Open →</a>' in page                                    # the link defaults to Open
    assert "Hub &amp; &lt;Co&gt;" in page and "Alpha &lt;b&gt;" in page and "First &amp; best" in page and "Lead &lt;i&gt;" in page
    assert "<b>" not in page and "<i>" not in page
    assert page.count('href="#rooms"') == 3 and page.count('href="#"') == 3                                          # 🚪 on the bar and in each room, ✖️ in each room and the menu
    assert '<img src="./i.png" width="32" height="32" alt="Hub &amp; &lt;Co&gt; icon">' in page and "data-ui-seed-roll" in page
    assert ":is(:target,:has(:target))" in sitelib.front_css() and "visibility:hidden" in sitelib.front_css()                   # rooms open by CSS alone
    assert sitelib.front_html("", rooms, title="x") == sitelib.front_html("", rooms, title="x") and "<img" not in sitelib.front_html("", rooms, title="x")


def test_front_html_refuses_rooms_it_cannot_open():
    ok = {"id": "a", "emoji": "A", "title": "A", "html": '<p id="a"></p>'}
    for bad in ([], [ok, ok], [{**ok, "id": "rooms"}], [{**ok, "id": "A B"}], [{**ok, "html": "<p></p>"}], [{**ok, "extra": 1}], [{"id": "a", "emoji": "A", "title": "A"}],
                [dict(ok, title="")], "nope", None, [ok] * 25):
        with pytest.raises(ValueError):
            sitelib.front_html("", bad, title="t")
    for kwargs in ({"icon": "javascript:alert(1)"}, {"icon": "//evil.example/x.png"}, {"tags": ["x"] * 7}, {"tags": "v1"}):
        with pytest.raises(ValueError):
            sitelib.front_html("", [ok], title="t", **kwargs)


def test_front_document_is_one_file_with_the_bundle_the_rules_and_the_icons():
    room = {"id": "a", "emoji": "A", "title": "A", "html": '<p id="a"></p>'}
    page = sitelib.front_document("<p>M</p>", [room], title="T", css=".x{}", scripts=sharedlib.module_script("1;"), document_title="Tab", favicon="./f.png", icon="./i.png")
    assert "<title>Tab</title>" in page and '<link rel="icon" type="image/png" href="./f.png">' in page and '<link rel="apple-touch-icon" href="./i.png">' in page
    assert sitelib.front_css() in page and ".x{}" in page and 'rel="stylesheet"' not in page and "<script type=\"module\">1;</script>" in page


def test_render_document_icons_are_optional_png_links_that_stay_local_or_https():
    assert "rel=\"icon\"" not in pagelib.render_document("x") and "apple-touch-icon" not in pagelib.render_document("x")
    page = pagelib.render_document("x", favicon="https://example.test/f.png", touch_icon="./i.png")
    assert '<link rel="icon" type="image/png" href="https://example.test/f.png">' in page and '<link rel="apple-touch-icon" href="./i.png">' in page
    for bad in ("javascript:alert(1)", "data:image/png;base64,AAAA", "//evil.example/x.png", "./i.png?x=1", "", "https://u:p@example.test/x.png"):
        with pytest.raises(ValueError):
            pagelib.render_document("x", favicon=bad)


_TOOLBAR = [
    ("create", [{"act": "text", "face": "🔤", "word": "文字", "words": "文字を追加"},
                {"act": "shape", "face": "🔷", "word": "図形", "words": "図形を候補から",
                 "candidates": [{"face": "▭", "act": "rect", "words": "四角"}, {"face": "◯", "act": "ellipse", "words": "丸"}]},
                {"act": "emoji", "face": "😊", "word": "絵文字", "words": "絵文字を候補から", "candidates": [{"face": "🌱"}, {"face": "✨"}]}]),
    ("file", [{"act": "export", "face": "📤", "word": "エクスポート", "words": "エクスポート（どの形式に？）", "close": True,
               "candidates": [{"face": "PPTX", "act": "pptx", "words": "PPTX（全スライド）"}, {"face": "PNG", "act": "png", "words": "PNG（このページ）"}]},
              {"act": "home", "face": "🏠", "word": "Image Studio", "words": "Image <Studio>", "href": "../?a=1&b=2"}]),
]


def test_a_toolbar_is_rows_of_groups_with_one_candidate_row_and_words_for_every_face():
    """🧰 toolbar_html: one row per group (a light line between groups), every control an emoji face with its short word
    (💻 To textual), candidates encoded on the button (faces, the actions they run, their words, data-close), one hidden
    candidate row after the first row; ``inside`` / ``after`` put the page's own markup at a group. Bad data is refused by name."""
    html = partslib.toolbar_html(_TOOLBAR, id="tools", candidates_id="cands", inside={"file": "<input type=file hidden>"},
                           after={"create": '<div id="layers"></div>'})
    assert html.startswith('<div class="ui-toolbar" id="tools" role="toolbar" aria-label="道具">')
    assert re.findall(r'data-ui-group="(\w+)"', html) == ["create", "file"]
    assert html.index('id="cands"') < html.index('id="layers"') < html.index('data-ui-group="file"')
    assert '<div class="ui-toolbar-row" data-ui-candidates id="cands" role="group" aria-label="候補" hidden></div>' in html
    assert 'data-acts="rect ellipse" data-words="四角|丸" data-candidates="▭ ◯" data-act="shape" data-ui-word="図形"' in html
    assert 'data-candidates="🌱 ✨" data-act="emoji"' in html and 'data-acts="" ' not in html      # stamps: no actions, no words
    assert 'data-close data-acts="pptx png" data-words="PPTX（全スライド）|PNG（このページ）" data-candidates="PPTX PNG" data-act="export"' in html
    assert '<a class="ui-button" href="../?a=1&amp;b=2" data-act="home" data-ui-word="Image Studio" aria-label="Image &lt;Studio&gt;"' in html
    assert html.count("<input type=file hidden>") == 1 and html.index("<input type=file hidden>") > html.index('data-act="home"')
    assert componentslib.COMPONENTS["toolbar"] == {"html": "toolbar_html", "css": ("toolbar.css",), "js": ("ui.js",), "spec": "toolbar_validate"}
    # 📥 a candidate with accept gets the toolbar's own hidden chooser (one per act, at the end); its button runs nothing until a file
    imports = [("file", [{"act": "import", "face": "📥", "word": "インポート", "words": "インポート", "close": True, "candidates": [
        {"face": "画像", "act": "image", "words": "画像", "accept": "image/png,image/jpeg"},
        {"face": "カメラ", "act": "camera", "words": "カメラ", "accept": "image/png", "capture": "environment"},
        {"face": "JSON", "act": "open", "words": "JSON", "accept": ".json,application/json"}, {"face": "シェルフ", "act": "shelf"}]}])]
    files = partslib.toolbar_html(imports)
    assert re.findall(r'<input type="file" hidden data-ui-file="([a-z]+)" accept="([^"]+)"( capture="environment")? aria-label="[^"]+" />', files) == [
        ("image", "image/png,image/jpeg", ""), ("camera", "image/png", ' capture="environment"'), ("open", ".json,application/json", "")]
    assert files.endswith(' />' + "</div>") and 'data-acts="image camera open shelf"' in files and partslib.toolbar_validate(partslib.toolbar_validate(imports))
    css = sourceslib.css_source("toolbar.css")
    for rule in (".ui-toolbar-row{display:flex;flex-wrap:wrap", ".ui-toolbar-row[hidden]{display:none}", "min-width:48px;min-height:48px",
                 ".ui-toolbar-row>button:disabled{opacity:.32}"):
        assert rule in css, rule
    bad = [
        ([], "non-empty"), ([("Create", [{"act": "a", "face": "1", "word": "w", "words": "w"}])], "group"),
        ([("g", [{"act": "a", "face": "1", "word": "w"}])], "words"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w"}, {"act": "a", "face": "2", "word": "w", "words": "w"}])], "unique"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "candidates": [{"face": "a b"}]}])], "spaces"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "close": True}])], "close needs"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "href": "x", "candidates": [{"face": "c"}]}])], "link"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "candidates": [{"face": "c", "words": "x|y"}]}])], "'|'"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "colour": "red"}])], "a control is"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "candidates": [{"face": "c", "accept": "image/png"}]}])], "has an act"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "candidates": [{"face": "c", "act": "b", "accept": 'x" onload="'}]}])], "accept is"),
        ([("g", [{"act": "a", "face": "1", "word": "w", "words": "w", "candidates": [{"face": "c", "act": "b", "capture": "environment"}]}])], "capture"),
    ]
    for groups, said in bad:
        with pytest.raises(ValueError, match=re.escape(said)):
            partslib.toolbar_validate(groups)
    with pytest.raises(ValueError, match="name no group"):
        partslib.toolbar_html(_TOOLBAR, after={"nope": ""})


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_node26_bind_toolbar_runs_acts_opens_candidates_under_their_row_and_closes_after_a_pick():
    """🧰 bindToolbar on a stand-in DOM: every control runs its act; a button with candidates also opens them right under its own row
    and a second press closes them; a candidate runs its own act, or the button's act with its face (stamps); data-close hides the
    row after the pick; a candidate with a chooser ([data-ui-file]) opens it and the chosen File runs the act; a disabled control does
    nothing; a press keeps the focus (pointerdown is prevented)."""
    script = """
import assert from "node:assert/strict";
const key = (k) => k.replace(/-([a-z])/g, (_, c) => c.toUpperCase());
class El {
  constructor(tag, attrs = {}) { Object.assign(this, { tagName: tag.toUpperCase(), children: [], parent: null, dataset: {}, listeners: {},
    hidden: false, disabled: false, textContent: "", title: "", className: "", aria: {} }); for (const [k, v] of Object.entries(attrs)) this.setAttribute(k, v); }
  setAttribute(k, v) { if (k.startsWith("data-")) this.dataset[key(k.slice(5))] = String(v); else if (k === "class") this.className = v;
    else if (k === "hidden") this.hidden = true; else this.aria[k] = String(v); }
  getAttribute(k) { return this.aria[k] ?? null; }
  append(...c) { for (const x of c) { x.parent = this; this.children.push(x); } }
  after(x) { if (x.parent) x.parent.children.splice(x.parent.children.indexOf(x), 1); const p = this.parent; p.children.splice(p.children.indexOf(this) + 1, 0, x); x.parent = p; }
  replaceChildren(...c) { for (const x of this.children) x.parent = null; this.children = []; this.append(...c); }
  addEventListener(t, f) { (this.listeners[t] ||= []).push(f); }
  matches(sel) { return sel.split(",").some((s) => { s = s.trim(); if (s.startsWith("[")) return key(s.slice(6, -1)) in this.dataset;
    if (s.startsWith(".")) return this.className.split(" ").includes(s.slice(1)); return this.tagName === s.toUpperCase(); }); }
  closest(sel) { for (let n = this; n; n = n.parent) if (n.matches(sel)) return n; return null; }
  contains(x) { for (let n = x; n; n = n.parent) if (n === this) return true; return false; }
  querySelector(sel) { for (const c of this.children) { if (c.matches(sel)) return c; const r = c.querySelector(sel); if (r) return r; } return null; }
  querySelectorAll(sel) { return this.children.flatMap((c) => [...(c.matches(sel) ? [c] : []), ...c.querySelectorAll(sel)]); }
  click() { this.clicks = (this.clicks || 0) + 1; }
}
const fire = (type, target) => { let prevented = false; const e = { type, target, preventDefault() { prevented = true; } };
  for (let n = target; n; n = n.parent) for (const f of n.listeners[type] || []) f(e); return prevented; };
globalThis.document = { createElement: (t) => new El(t) };
const { bindToolbar } = await import("./js/ui.js");
const root = new El("div", { class: "ui-toolbar" });
const create = new El("div", { class: "ui-toolbar-row", "data-ui-group": "create" }),
  cands = new El("div", { class: "ui-toolbar-row", "data-ui-candidates": "", hidden: "" }),
  file = new El("div", { class: "ui-toolbar-row", "data-ui-group": "file" });
const text = new El("button", { "data-act": "text" }),
  shape = new El("button", { "data-act": "shape", "data-candidates": "▭ ◯", "data-acts": "rect ellipse", "data-words": "四角|丸（まる）" }),
  emoji = new El("button", { "data-act": "emoji", "data-candidates": "🌱 ✨" }),
  exp = new El("button", { "data-act": "export", "data-candidates": "PPTX PNG", "data-acts": "pptx png", "data-words": "PPTX|PNG", "data-close": "" }),
  imp = new El("button", { "data-act": "import", "data-candidates": "画像 JSON", "data-acts": "image open", "data-words": "画像|JSON", "data-close": "" }),
  off = new El("button", { "data-act": "off" }),
  chooser = new El("input", { "data-ui-file": "image" });
off.disabled = true;
create.append(text, shape, emoji); file.append(exp, imp, off); root.append(create, cands, file, chooser);
const ran = [];
const bar = bindToolbar(root, (...a) => ran.push(a));
assert.equal(fire("pointerdown", text), true);                                            // the focus stays where it was
fire("click", text);
fire("click", off);
assert.deepEqual(ran, [["text"]]);
fire("click", shape);
assert.deepEqual(ran.at(-1), ["shape"]);                                                   // the press is the page's too (a mode)
assert.equal(cands.hidden, false);
assert.equal(root.children.indexOf(cands), root.children.indexOf(create) + 1);
assert.deepEqual(cands.children.map((c) => [c.textContent, c.title, c.dataset.uiWord]), [["▭", "四角", "四角"], ["◯", "丸（まる）", "丸"]]);
fire("click", cands.children[1]);
assert.deepEqual(ran.at(-1), ["ellipse"]);
assert.equal(cands.hidden, false);                                                         // a shape row stays for the next one
fire("click", shape);
assert.equal(cands.hidden, true);                                                          // pressed again: closed
fire("click", emoji);
fire("click", cands.children[0]);
assert.deepEqual(ran.at(-1), ["emoji", "🌱"]);                                             // a stamp: the button's act with the face
assert.equal(cands.children[0].dataset.uiWord, undefined);
fire("click", exp);
assert.equal(root.children.indexOf(cands), root.children.indexOf(file) + 1);              // under 📤's own row
fire("click", cands.children[0]);
assert.deepEqual(ran.at(-1), ["pptx"]);
assert.equal(cands.hidden, true);                                                          // data-close: hidden after the pick
assert.equal(cands.children.length, 0);
bar.offer(shape); bar.close();
assert.equal(cands.hidden, true);
const before = ran.length;
fire("click", imp); fire("click", cands.children[0]);                                     // 📥 画像: its chooser opens, nothing runs yet
assert.deepEqual([chooser.clicks, ran.length, cands.hidden], [1, before + 1, true]);      // (+1: the press of 📥 itself)
chooser.files = [{ name: "photo.png" }]; chooser.value = "C:/fakepath/photo.png";
fire("change", chooser);
assert.deepEqual(ran.at(-1), ["image", { name: "photo.png" }]);                          // the chosen File runs the act
assert.equal(chooser.value, "");                                                         // the same file can be chosen again
fire("click", imp); fire("click", cands.children[1]);
assert.deepEqual(ran.at(-1), ["open"]);                                                   // no chooser for it: runs as before
bar.choose("image");
assert.equal(chooser.clicks, 2);                                                          // a host's key opens it from the page
"""
    node_js(script)


def test_the_labels_switch_flips_emoji_faces_and_short_words_on_one_page():
    """🖥️ ⇄ 📱 emoji faces by default, short words (as on a PC) after a flip: one body attribute, CSS in the core bundle, the
    flip remembered and reachable from a header row (key "labels"); rows of controls marked as groups get a light line between."""
    button = themelib.labels_switch_html()
    assert 'data-ui-labels-switch data-ui-word="📱 To iconic" aria-pressed="false"' in button and button.endswith(">💻</button>")
    assert 'aria-label="💻 To textual ↔️ 📱 To iconic"' in button
    assert ' id="labels-switch" data-ui-labels-switch' in themelib.labels_switch_html(id="labels-switch") and " id=" not in button
    assert "&lt;b&gt;" in themelib.labels_switch_html(word="<b>") and componentslib.COMPONENTS["labels-switch"] == {
        "html": "labels_switch_html", "css": (), "js": ("ui.js",), "mount": "bindLabels();"}
    js = sourceslib.js_source("ui.js")
    line = next(l for l in js.splitlines() if l.startswith("export function bindLabels("))
    for part in ('dataset.uiLabels=v==="words"?"words":"emoji"', 'const[read,write]=keeper(key);show(read()||body.dataset.uiLabels)', 'set=v=>{write(show(v));tell()}',
                 'flip=()=>set(body.dataset.uiLabels==="words"?"emoji":"words")', '"ui-chrome-action"', 'e.detail.key!=="labels"', '"aria-pressed"',
                 'if(v==="on"||v==="off")set(v==="on"?"words":"emoji");else flip()',                       # 🔘's switch says which; a plain row flips
                 'new CustomEvent("ui-chrome-switch",{detail:{key:"labels",value:body.dataset.uiLabels==="words"?"on":"off"}})'):   # the header is told what is in effect
        assert part in line, part
    assert line.count("write(") == 1 and line.index("write(") > line.index("const tell")   # only a change is remembered, not the default
    core = themelib.core_css()
    for rule in ("body[data-ui-labels=words] [data-ui-word]{font-size:0}", "[data-ui-word]::after{content:attr(data-ui-word);font-size:14px}",
                 "[data-ui-group]~[data-ui-group]{border-top:1px dashed var(--ui-border);padding-top:8px}"):
        assert rule in core and core.index(rule) > core.rindex("@layer components{"), rule   # after the layer: a component's size loses


def test_the_curl_panel_and_theme_switch_are_builders_with_the_hooks_their_modules_bind():
    panel = partslib.curl_panel_html()
    assert panel.count("data-ui-curl") == 1 and "data-curl-input" in panel and "data-curl-run" in panel and "data-curl-output" in panel
    assert "<h3>" in partslib.curl_panel_html(heading_level=3) and "&lt;x&gt;" in partslib.curl_panel_html("curl http://x/?a=<x>")
    for bad in ("x" * 2001, None, 5):
        with pytest.raises(ValueError):
            partslib.curl_panel_html(bad)
    switch = themelib.theme_switch_html()
    assert switch.count('name="ui-theme"') == 2 + len(themelib.CANDIDATE_THEMES) and switch.count(" checked>") == 1 and 'value="modern" checked' in switch
    # One dropdown instead of seven radios; with page_option the first choice is "the page's own theme" and nothing is preselected.
    select = themelib.theme_switch_html(control="select", legend="Color <b>")
    assert select.startswith('<label class="ui-layout-switch">Color &lt;b&gt; <select data-ui-theme-switch>') and select.endswith("</select></label>")
    assert select.count("<option") == 2 + len(themelib.CANDIDATE_THEMES) and select.count(" selected>") == 1 and '<option value="modern" selected>' in select
    assert '<option value="terminal">🌗 terminal</option>' in select and '<option value="purple">⬜ purple</option>' in select   # follows the browser / light ground
    assert "⬛" not in select
    own = themelib.theme_switch_html(control="select", page_option="Mode & more")
    assert '<select data-ui-theme-switch><option value="">Mode &amp; more</option><option value="modern">' in own and " selected" not in own
    for bad in ({"control": "tabs"}, {"page_option": "Mode"}):
        with pytest.raises(ValueError):
            themelib.theme_switch_html(**bad)
    assert "export function pageTheme(name)" in sourceslib.js_source("ui.js") and "uiThemeChosen" in sourceslib.js_source("ui.js")


def test_dial_html_is_a_range_the_dial_draws_and_validates_its_numbers():
    """dial_html(): a rotary dial (DIAL_CSS, bindDial from dial.js) over a plain range input that keeps the value, keys, form and aria-label."""
    html = controlslib.dial_html("zoom", minimum=0.1, maximum=4, step=0.05, value=1, label="Zoom", attrs='data-t="zoom"')
    assert html == '<span class="ui-dial" data-ui-dial><input type="range" name="zoom" min="0.1" max="4" step="0.05" value="1" aria-label="Zoom" data-t="zoom"></span>'
    assert ".ui-dial::after{" in sourceslib.DIAL_CSS and "rotate(var(--ui-dial-angle,-135deg))" in sourceslib.DIAL_CSS
    assert sourceslib.js_source("dial.js") == sourceslib.DIAL_JS and "export function bindDial" in sourceslib.DIAL_JS
    for bad in ({"name": "a b"}, {"minimum": 5, "maximum": 5}, {"step": 0}, {"value": 200}):
        with pytest.raises(ValueError):
            controlslib.dial_html(**{"name": "ok", **bad})


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_dial_angle_and_value_round_trip_in_node(tmp_path):
    """dialAngle maps a value onto -135..135 degrees; dialValue maps an angle back, snapped to the step and clamped."""
    (tmp_path / "dial.mjs").write_text(sourceslib.js_source("dial.js"), encoding="utf-8")
    (tmp_path / "run.mjs").write_text(
        'import {dialAngle, dialValue} from "./dial.mjs";\n'
        "console.log(JSON.stringify([dialAngle(0, 0, 100), dialAngle(50, 0, 100), dialAngle(100, 0, 100), dialAngle(7, 7, 7), dialAngle(500, 0, 100),"
        " dialValue(-135, 0, 100, 1), dialValue(0, 0, 100, 1), dialValue(135, 0, 100, 1), dialValue(200, 0, 100, 1), dialValue(0, 0.1, 4, 0.05), dialValue(1, 0, 1, 0.3)]));\n",
        encoding="utf-8")
    done = subprocess.run([node26(), str(tmp_path / "run.mjs")], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(done.stdout) == [-135, 0, 135, -135, 135, 0, 50, 100, 100, 2.05, 0.6]


HAND_TEST_JS = r"""import assert from "node:assert/strict";
import {hand, angleAt, nearAngle} from "./hand.mjs";
const said = [], tool = {grab: (p, how) => {said.push(["grab", p.x, how.turning]); return p.x < 100}, move: p => said.push(["move", p.x]),
  spread: s => said.push(["spread", +s.scale.toFixed(3), +s.turn.toFixed(3)]), drop: d => said.push(["drop", d.vx, d.vy, d.tap]), cancel: () => said.push(["cancel"])};
const heard = () => said.splice(0), one = hand(tool);
// a tap, then a throw: the speed is the last 100 ms, in px a second
assert.equal(one.down(1, {x: 10, y: 10}, 0), true); one.up(1, {x: 10, y: 10}, 50); assert.deepEqual(heard(), [["grab", 10, false], ["drop", 0, 0, true]]);
one.down(1, {x: 10, y: 10}, 0); one.move(1, {x: 20, y: 10}, 500); one.move(1, {x: 70, y: 10}, 550); one.up(1, {x: 70, y: 10}, 550);
assert.deepEqual(heard(), [["grab", 10, false], ["move", 20], ["move", 70], ["drop", 1000, 0, false]]);
// what was not taken stays the surface's
assert.equal(one.down(1, {x: 200, y: 0}, 0), false); assert.equal(one.move(1, {x: 210, y: 0}, 9), false); assert.equal(one.up(1, {x: 210, y: 0}, 9), false); assert.deepEqual(heard(), [["grab", 200, false]]);
// two fingers: twice as far apart and a quarter turn, past the half turn without a jump; the finger left behind does not drag it
one.down(1, {x: 0, y: 0}, 0); one.down(2, {x: 10, y: 0}, 0); one.move(2, {x: 0, y: 20}, 9); one.move(2, {x: -20, y: 0}, 19); one.move(2, {x: 0, y: -20}, 29); one.up(2, {x: 0, y: -20}, 30);
one.move(1, {x: 50, y: 50}, 40); assert.equal(one.held, true); one.up(1, {x: 50, y: 50}, 41); assert.equal(one.held, false);
assert.deepEqual(heard(), [["grab", 0, false], ["spread", 2, 90], ["spread", 2, 180], ["spread", 2, 270], ["drop", 0, 0, false]]);
// both fingers beside a small thing: their middle takes it
one.down(1, {x: 130, y: 0}, 0); one.down(2, {x: 50, y: 0}, 1); assert.equal(one.held, true); one.cancel(); assert.deepEqual(heard(), [["grab", 130, false], ["grab", 90, false], ["cancel"]]);
one.down(7, {x: 0, y: 0}, 0, {turning: true}); one.move(7, {x: 90, y: 0}, 5); one.up(7, {x: 90, y: 0}, 6); assert.deepEqual(heard(), [["grab", 0, true], ["spread", 1, 45], ["drop", 0, 0, false]]);
assert.deepEqual([angleAt(0, -1), angleAt(1, 0), nearAngle(350)], [0, 90, -10]);
"""


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_a_hand_needs_no_browser(tmp_path):
    """✋ hand() takes ids, points and times from any source: a tap, a throw, two fingers, the right button, a refused grab and a cancel."""
    (tmp_path / "hand.mjs").write_text(sourceslib.js_source("hand.js"), encoding="utf-8")
    (tmp_path / "run.mjs").write_text(HAND_TEST_JS, encoding="utf-8")
    done = subprocess.run([node26(), str(tmp_path / "run.mjs")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert not any(word in sourceslib.js_source("hand.js") for word in ("fetch(", "getUserMedia", "localStorage", "innerHTML"))


VOICE_TEST_JS = r"""import assert from "node:assert/strict";
import {voiceSession} from "./voice.mjs";
const pause = ms => new Promise(done => setTimeout(done, ms)), made = [], asked = [];
let room = "available", installs = true, refuse = false, alive = true, shown = true;
class Recognition {
  static async available(what) { asked.push(["available", what]); if (room === "broken") throw Error(room); return room; }
  static async install(what) { asked.push(["install", what]); return installs; }
  constructor() { made.push(this); }
  start() { if (refuse) throw Error("refused"); this.started = true; }
  abort() { this.aborted = true; this.onerror({error: "aborted"}); this.onend(); }
}
const doc = new EventTarget(), win = new EventTarget(), root = {ownerDocument: doc, get isConnected() { return alive; }, closest: () => shown ? null : root};
Object.assign(win, {SpeechRecognition: Recognition, CustomEvent}); Object.assign(doc, {defaultView: win, hidden: false});
const heard = [], states = [], take = list => list.splice(0), last = () => made.at(-1);
const session = (more = {}) => voiceSession({root, heard: (texts, final, origin) => heard.push([texts, final, origin]), changed: state => states.push(state), ...more});
const result = (final, ...texts) => { const part = texts.map(transcript => ({transcript})); part.isFinal = final; return {results: [part]}; };
const voice = session();

// 🔎 where the sound may go is known before anything is opened, or even asked of the browser
assert.deepEqual(voice.places, ["device", "outside"]); assert.deepEqual([made.length, asked.length], [0, 0]);

// 🔒 on the device: asked for as such, and never sent elsewhere when it cannot be
assert.equal(await voice.start("device"), true);
assert.deepEqual(take(asked), [["available", {langs: ["ja-JP"], processLocally: true}]]);
assert.deepEqual([last().processLocally, last().lang, last().continuous, last().started], [true, "ja-JP", false, true]);
last().onstart(); assert.deepEqual(take(states), ["preparing", "live"]);
assert.equal(await voice.start("outside"), false);   // one at a time
voice.stop(); assert.equal(last().aborted, true); assert.deepEqual(take(states), ["idle"]);
room = "downloadable"; assert.equal(await voice.start("device"), true); assert.equal(asked.at(-1)[0], "install"); voice.stop(); assert.deepEqual(take(states), ["preparing", "fetching", "idle"]);
let count = made.length;
const late = voice.start("device"); voice.stop(); assert.equal(await late, false); assert.equal(made.length, count); assert.deepEqual(voice.places, ["device", "outside"]); take(states);
for (const [says, gets] of [["unavailable", true], ["downloading", false], ["broken", true]]) {
  room = says; installs = gets; const other = session();
  assert.equal(await other.start("device"), false); assert.equal(made.length, count); assert.equal(take(states).at(-1), "missing"); assert.deepEqual(other.places, ["outside"]); }
installs = true;

// 💬 a sentence at a time: while it is said, once when it is settled, then the next one is awaited
assert.equal(await voice.start("outside"), true); assert.equal(last().processLocally, undefined); last().onstart();
last().onresult(result(false, "戻って")); last().onresult(result(true, "戻ってきて", " 戻って来て ", "戻ってきて")); last().onresult(result(true, "戻ってきて"));
assert.deepEqual(take(heard), [[["戻って"], false, "interim"], [["戻ってきて", "戻って来て"], true, "final"]]);
count = made.length; last().onend(); await pause(20); assert.equal(made.length, count + 1); assert.deepEqual(take(heard), []);
last().onresult(result(false, "戻ってきて")); last().onend(); assert.deepEqual(take(heard), [[["戻ってきて"], false, "interim"], [["戻ってきて"], true, "fallback"]]);   // disconnect is not a recognition final
await pause(20); last().onerror({error: "no-speech"}); last().onend(); await pause(400); assert.equal(voice.state, "live");
// ⏹️ what comes after OFF is not heard
const old = last(); old.onresult(result(false, "しまって")); assert.deepEqual(take(heard), [[["しまって"], false, "interim"]]);
voice.stop(); old.onresult(result(true, "しまって")); old.onend(); await pause(20); assert.deepEqual([heard.length, last() === old], [0, true]);
// End arriving before the next visibility/watch callback must not deliver stale text.
await voice.start("outside"); last().onstart(); last().onresult(result(false, "戻ってきて")); take(heard);
doc.hidden = true; last().onend(); doc.hidden = false; assert.deepEqual([take(heard), voice.state], [[], "idle"]);

// 🚪 every way out closes the microphone, and says why
take(states);
for (const [error, state] of [["not-allowed", "denied"], ["audio-capture", "silent"], ["network", "network"], ["service-not-allowed", "unavailable"], ["aborted", "idle"]]) {
  await voice.start("outside"); last().onstart(); last().onerror({error}); assert.equal(voice.state, state); assert.equal(last().aborted, true); }
const leaves = async out => { await voice.start("outside"); const mine = last(); mine.onstart(); await out(); assert.deepEqual([voice.state, mine.aborted], ["idle", true]); };
await leaves(() => { doc.hidden = true; doc.dispatchEvent(new Event("visibilitychange")); doc.hidden = false; });
await leaves(() => win.dispatchEvent(new Event("pagehide")));
await leaves(() => { shown = false; doc.dispatchEvent(new Event("ui-chrome-view")); shown = true; });
await leaves(async () => { alive = false; await pause(600); alive = true; });
await leaves(() => session().start("outside"));
await voice.start("outside"); last().onstart(); doc.dispatchEvent(new Event("ui-chrome-view")); assert.equal(voice.state, "live"); voice.stop();   // still here
const brief = session({quiet: 50}); await brief.start("outside"); last().onstart(); await pause(600); assert.equal(brief.state, "quiet");
await voice.start("outside"); count = made.length;   // one that ends at once each time is given up
for (let n = 0; n < 4; n++) { last().onend(); await pause(800); } assert.deepEqual([voice.state, made.length], ["unavailable", count + 3]);
refuse = true; assert.equal(await voice.start("outside"), false); assert.equal(voice.state, "unavailable"); refuse = false;
voice.dispose(); assert.equal(await voice.start("outside"), false);

// 🙅 a browser without it, or that cannot say where
delete win.SpeechRecognition; assert.deepEqual([session().places, await session().start("outside")], [[], false]);
win.webkitSpeechRecognition = class {}; assert.deepEqual(session().places, ["outside"]);
await assert.rejects(session().start(), TypeError);
for (const wrong of [{lang: 1}, {quiet: 0}, {heard: null}, {record: true}]) assert.throws(() => session(wrong), TypeError);
process.exit(0);
"""


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_a_voice_session_is_explicit_and_says_where_the_sound_goes(tmp_path):
    """🎙️ Opened by a press only; on the device it never falls back to a service; OFF, leaving and silence close it; one sentence is heard once."""
    source = sourceslib.js_source("voice.js")
    (tmp_path / "voice.mjs").write_text(source, encoding="utf-8")
    (tmp_path / "run.mjs").write_text(VOICE_TEST_JS, encoding="utf-8")
    done = subprocess.run([node26(), str(tmp_path / "run.mjs")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert not any(word in source for word in ("fetch(", "getUserMedia", "MediaRecorder", "localStorage", "sendBeacon", "WebSocket", "innerHTML"))


# ═══ 📋 records board ═════════════════════════════════════════════════════════════════════════════════════

# records.js contract with a minimal DOM stub: filter, drafts (storage), collect/apply, a file's drafts.
RECORDS_JS = r"""import assert from "node:assert/strict";
class Node {
  constructor(attrs = {}) { this.attrs = attrs; this.listeners = {}; this.hidden = false; this.children = []; this.value = ""; this.textContent = ""; }
  get dataset() { const d = {}; for (const [k, v] of Object.entries(this.attrs)) if (k.startsWith("data-")) d[k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = v; return d; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  dispatchEvent(event) { for (const fn of this.listeners[event.type] || []) fn(event); return true; }
  querySelectorAll(selector) { return this.children.filter(c => c.matches(selector)); }
  querySelector(selector) { return this.children.find(c => c.matches(selector)) || null; }
  matches(selector) {
    if (selector.startsWith("#")) return this.attrs.id === selector.slice(1);
    const m = selector.match(/^(\w+)?(?:\[type=file\])?\[(data-[a-z-]+)\]$/);
    return m ? (!m[1] || this.tag === m[1]) && m[2] in this.attrs : false;
  }
}
const table = new Node({ id: "t" }); table.tag = "table";
const mkRow = text => { const r = new Node(); r.textContent = text; return r; };
table.tBodies = [{ rows: [mkRow("Aoi #1 CI failed"), mkRow("markdown #2 ok")] }];
const input = new Node({ "data-ui-filter": "#t", "data-ui-filter-count": "#n" }); input.tag = "input";
const count = new Node({ id: "n" }); count.tag = "span";
const notes = new Node({ "data-ui-draft": "r1:notes" }); notes.tag = "textarea"; notes.type = "textarea";
const emptyNote = new Node({ "data-ui-filter-empty": "#t" }); emptyNote.tag = "p"; emptyNote.hidden = true;
const clearButton = new Node({ "data-ui-filter-clear": "#t" }); clearButton.tag = "button";
const doc = new Node(); doc.children = [table, input, count, notes, emptyNote, clearButton];

const memory = new Map();
globalThis.localStorage = { getItem: k => (memory.has(k) ? memory.get(k) : null), setItem: (k, v) => memory.set(k, v) };
globalThis.Event = class { constructor(type, init = {}) { this.type = type; this.bubbles = !!init.bubbles; } };
globalThis.document = undefined; // module must not auto-mount without a document

const records = await import("./js/records.js");

records.bindFilter(doc);
assert.equal(count.textContent, "2");
input.value = "aoi"; input.dispatchEvent(new Event("input"));
assert.equal(count.textContent, "1");
assert.equal(table.tBodies[0].rows[1].hidden, true);
assert.equal(emptyNote.hidden, true);
table.scrollLeft = 320; input.value = "zzz"; input.dispatchEvent(new Event("input"));
assert.equal(count.textContent, "0");
assert.equal(emptyNote.hidden, false, "0件では空状態の案内が出る (#698)");
assert.equal(table.scrollLeft, 0, "フィルタ変更で横スクロールが先頭へ戻る (#698)");
clearButton.dispatchEvent(new Event("click"));
assert.equal(input.value, "");
assert.equal(count.textContent, "2");
assert.equal(emptyNote.hidden, true);
assert.equal(records.filterItems(table, ""), 2);

memory.set("pswb-drafts:r1:notes", "restored");
const bound = records.bindDrafts(doc);
assert.equal(bound.length, 1);
assert.equal(notes.value, "restored");
notes.value = "edited"; notes.dispatchEvent(new Event("input"));
assert.equal(memory.get("pswb-drafts:r1:notes"), "edited");
assert.deepEqual(records.collectDrafts(doc), { "r1:notes": "edited" });
assert.equal(records.applyDrafts(doc, { "r1:notes": "imported", unknown: "x" }), 1);
assert.equal(notes.value, "imported");
assert.equal(memory.get("pswb-drafts:r1:notes"), "imported");
const bad = new Node({ "data-ui-draft": "<bad key>" }); bad.tag = "input"; doc.children.push(bad);
const later = new Node({ "data-ui-draft": "r2:notes" }); later.tag = "input"; doc.children.push(later);
assert.deepEqual(records.bindDrafts(doc), [later], "🔁 each field is bound once; keys outside the allowed charset are ignored");
assert.equal(records.mount(doc), doc);   // mounting again binds nothing twice
const copy = await import("./js/records.js?another-copy");   // 🔁 a second copy (one view inlines the module, another imports the file)
const heard = input.listeners.input.length;
assert.notEqual(copy, records);
assert.equal(copy.mount(doc), doc);
assert.equal(input.listeners.input.length, heard, "a second copy of the module binds nothing the first one bound");
// Cards as well as rows: [data-ui-item] children filtered by text and by data-status.
const list = new Node({ id: "l" });
const card = (text, status) => { const c = new Node({ "data-ui-item": "" }); c.textContent = text; c.attrs["data-status"] = status; return c; };
list.children = [card("uv run calc", "pass"), card("curl -fL", "todo"), card("uv tool install", "todo")];
assert.equal(records.filterItems(list, "uv"), 2);
assert.equal(records.filterItems(list, "", "todo"), 2);
assert.equal(records.filterItems(list, "uv", "todo"), 1);
assert.equal(list.children[0].hidden, true);
assert.equal(records.filterItems(list), 3);
// A file's drafts: loaded when the board names no source or the same one, "bad" for nothing to apply or not an object.
const board = new Node({ "data-ui-records-source": "abc" }); board.children = [notes];
board.matches = selector => selector === "[data-ui-records-source]";
assert.equal(records.importDrafts(board, { source: "abc", drafts: { "r1:notes": "same" } }), "loaded");
assert.equal(notes.value, "same");
assert.equal(records.importDrafts(board, { source: "fff", drafts: { "r1:notes": "other" } }), "stale");
assert.equal(notes.value, "other");
assert.equal(records.importDrafts(board, { drafts: { unknown: "x" } }), "bad");
assert.equal(records.importDrafts(board, []), "bad");
console.log("records.js ok");"""


class RecordsBoardTests(unittest.TestCase):
    hostile = '"><script>alert(1)</script>&'

    def test_records_table_escapes_cells_and_marks_rows(self):
        html = partslib.table(("Repo", self.hostile), [("Aoi", self.hostile)], id="t", caption=self.hostile, row_ids=("Aoi#1",))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn('<table class="ui-table" id="t">', html)
        self.assertIn('data-ui-row="Aoi#1"', html)
        self.assertIn('<th scope="col">Repo</th>', html)

    def test_records_table_trusted_cells_and_shape_checks(self):
        html = partslib.table(("CI",), [(partslib.badge("失敗"),)], id="t", trusted_html=True)
        self.assertIn('<td><span class="ui-tag">失敗</span></td>', html)
        with self.assertRaises(ValueError):
            partslib.table(("A", "B"), [("only one",)], id="t")
        with self.assertRaises(ValueError):
            partslib.table(("A",), [("x",)], id="t", row_ids=())
        with self.assertRaises(ValueError):
            partslib.table(("A",), [], id="bad id")

    def test_stat_tiles_render_text_values(self):
        html = formslib.stat_tiles((("PR", 12), ("CI失敗", 2, self.hostile)))
        self.assertEqual(html.count('class="ui-card ui-stat"'), 2)
        self.assertIn('<b class="ui-stat-value">12</b>', html)
        self.assertIn("&lt;script&gt;", html)
        with self.assertRaises(ValueError):
            formslib.stat_tiles((("too", "many", "parts", "here"),))

    def test_filter_and_drafts_declare_records_js_hooks(self):
        inputs = blueprobe.HtmlTree(partslib.filter_input("t", id="q", count_id="n")).css("input")
        self.assertEqual(len(inputs), 1)
        attrs = inputs[0].attributes
        self.assertEqual(attrs["data-ui-filter"], "#t")
        self.assertEqual(attrs["data-ui-filter-count"], "#n")
        self.assertEqual(attrs["type"], "search")
        areas = blueprobe.HtmlTree(partslib.draft_textarea(key="Aoi#1:notes", id="n1", label="メモ")).css("textarea")
        self.assertEqual(len(areas), 1)
        area = areas[0].attributes
        self.assertEqual(area["data-ui-draft"], "Aoi#1:notes")
        selects = blueprobe.HtmlTree(partslib.draft_select((("todo", "未着手"), ("done", "完了")), key="Aoi#1:state", id="s1", label="状態", selected="done")).css("select")
        self.assertEqual(len(selects), 1)
        sel = selects[0].attributes
        self.assertEqual(sel["data-ui-draft"], "Aoi#1:state")
        with self.assertRaises(ValueError):
            partslib.draft_textarea(key="bad key with spaces", id="n2", label="x")
        with self.assertRaises(ValueError):
            partslib.filter_input("bad id", id="q")

    def test_records_io_and_board_markup(self):
        html = partslib.records_board(partslib.records_io(filename="audit.json"), id="board")
        self.assertIn('<section class="ui-records" id="board" data-ui-records>', html)
        self.assertIn('data-ui-export="audit.json"', html)
        self.assertIn('accept="application/json" data-ui-import data-chrome-io="↑ JSON" hidden', html)
        with self.assertRaises(ValueError):
            partslib.records_io(filename="../x.json")

    def test_records_module_is_shared_opt_in_and_valid(self):
        self.assertIn("records.js", sourceslib.SHARED_SCRIPT_NAMES)
        self.assertIn("records.js", sourceslib.js_modules())
        self.assertEqual(bundleslib.shared_scripts(".", names=("records.js",)), ("./js/records.js",))
        self.assertNotIn("records.js", pagelib.render_document("A"))
        source = sourceslib.js_source("records.js")
        for name in ("filterItems", "bindFilter", "bindDrafts", "collectDrafts", "applyDrafts", "bindRecordsIO", "mount"):
            self.assertRegex(source, rf"export function {name}\(")
        self.assertNotIn("fetch(", source)
        self.assertNotIn("innerHTML", source)

    @unittest.skipUnless(node26(), "run_node requires Node 26+")
    def test_records_js_contract_in_node(self):
        """records.js in Node against a small DOM stub (RECORDS_JS): filters, drafts and their JSON file."""
        self.assertIn("records.js ok", node_js(RECORDS_JS).stdout)

    def test_a_saved_state_is_text_python_and_javascript_both_read(self):
        """📦📜 save_text / spell_text / bits_pack and records.js's saveText / spellText / bitsPack write the same text for the same
        state, each reads the other's, and a spell that is one kana off, or has two neighbours swapped, is never read."""
        ui, rng = pysaiyanweboo, random.Random(20261127)
        kana = re.search(r'const KANA="([^"]+)"', sourceslib.js_source("records.js"))[1][:64]             # a spell of 64 draws from the first 64
        self.assertEqual((len(kana), len(set(kana))), (64, 64))
        self.assertFalse(set(kana) & set("をんぁぃぅぇぉっゃゅょ"))                     # none a typist confuses with its neighbour
        layout = [("version", 4), ("level", 7), ("gold", 16), ("hp", 10), ("mp", 10), ("items", 24), ("flags", 25)]   # 96 bits: 12 bytes
        state = {"version": 1, "level": 12, "gold": 3456, "hp": 87, "mp": 30, "items": 45, "flags": 126991}
        packed = partslib.bits_pack(layout, state)
        spell = partslib.spell_text(packed)
        self.assertEqual((len(packed), spell), (12, "ういむつむ ふあうぐえごあ あかるいび\nあび"))   # 19 kana in lines of 5 7 5
        self.assertEqual(partslib.bits_unpack(layout, partslib.spell_bytes(spell)), state)
        self.assertEqual(partslib.spell_bytes("  ウイムツム　ふあうぐえごあ\r\nあかるいび あび\n"), packed)          # katakana and any spacing
        self.assertEqual((partslib.spell_text(b""), partslib.spell_bytes("ぼぼび")), ("ぼぼび", b""))
        self.assertEqual(partslib.bits_pack([("a", 1), ("b", 3)], {"a": True}), b"\x80")                # a missing value is 0, a flag is 1
        letters = spell.replace(" ", "").replace("\n", "")
        wrong = [letters[:i] + other + letters[i + 1:] for i in range(len(letters)) for other in kana if other != letters[i]]   # every one-kana slip
        wrong += [letters[:i] + letters[i + 1] + letters[i] + letters[i + 2:] for i in range(len(letters) - 1) if letters[i] != letters[i + 1]]
        wrong += [letters[:-1], letters + "あ", "", "abc", "ゔ" + letters[1:], "を" + letters[1:]]
        for text in wrong:
            with self.assertRaisesRegex(ValueError, "^じゅもんが ちがいます$"):
                partslib.spell_bytes(text)
        values = [None, 0, -1.5, "", "🍠 やくそう \"x\"", [], {}, {"schema": "world-save/1", "level": 12, "bag": ["🍠", "やくそう"], "flags": {"a": True}}]
        for value in values:
            self.assertEqual(partslib.save_state(partslib.save_text(value)), value)
        line = partslib.save_text(values[-1])
        self.assertRegex(line, r"^[A-Za-z0-9_-]+$")
        self.assertEqual(partslib.save_state("  " + line[:9] + "\n" + line[9:] + " "), values[-1])
        for text in (line[:-2], line[:5] + ("A" if line[5] != "A" else "B") + line[6:], "", "!!", line[1:]):
            with self.assertRaisesRegex(ValueError, "cut or changed"):
                partslib.save_state(text)
        for bad, error in ((lambda: partslib.bits_pack(layout, {"level": 128}), "level does not fit 7 bits"), (lambda: partslib.bits_pack(layout, {"lv": 1}), "no field lv"),
                           (lambda: partslib.bits_pack([("a", 0)], {}), "a layout is"), (lambda: partslib.bits_pack([("a", 1), ("a", 2)], {}), "names each field once"),
                           (lambda: partslib.bits_unpack(layout, packed + b"\0"), "not this layout's"), (lambda: partslib.bits_unpack([("a", 3)], b"\x01"), "not this layout's"),
                           (lambda: partslib.save_text(float("nan")), "")):
            with self.assertRaisesRegex(ValueError, error):
                bad()
        cases = []                                                                # 🎲 random layouts, values and bytes through both languages
        for _ in range(120):
            fields = [(f"f{i}", rng.randint(1, 32)) for i in range(rng.randint(1, 9))]
            numbers = {name: rng.randrange(1 << width) for name, width in fields if rng.random() < .85}
            data = partslib.bits_pack(fields, numbers)
            extra = rng.randbytes(rng.randint(0, 40))
            cases.append({"layout": fields, "values": numbers, "bytes": list(data), "spell": partslib.spell_text(data), "extra": list(extra),
                          "extraSpell": partslib.spell_text(extra), "save": partslib.save_text({"n": numbers, "t": "じゅもん🍠" * rng.randint(0, 3)})})
        script = r"""import {saveText,saveState,spellText,spellBytes,bitsPack,bitsUnpack} from "./js/records.js";
const cases=JSON.parse(process.argv[2]),wrong=JSON.parse(process.argv[3]),out=[];
for(const c of cases){const bytes=bitsPack(c.layout,c.values);
 out.push({bytes:[...bytes],spell:spellText(bytes),back:bitsUnpack(c.layout,spellBytes(c.spell)),extra:[...spellBytes(c.extraSpell)],extraSpell:spellText(c.extra),
           state:saveState(c.save),save:saveText(saveState(c.save))})}
const refused=texts=>texts.filter(t=>{try{spellBytes(t);return false}catch(e){return e.message==="じゅもんが ちがいます"}}).length;
let cut=0;for(const t of ["","!!",cases[0].save.slice(0,-2),cases[0].save.slice(1)])try{saveState(t)}catch(e){cut+=/cut or changed/.test(e.message)}
let fit=0;for(const f of [()=>bitsPack([["a",3]],{a:8}),()=>bitsPack([["a",3]],{b:1}),()=>bitsPack([["a",0]],{}),()=>bitsUnpack([["a",3]],[1])])try{f()}catch{fit++}
console.log(JSON.stringify({out,refused:refused(wrong),cut,fit,flag:[...bitsPack([["a",1],["b",3]],{a:true})],kata:[...spellBytes("  ウイムツム　ふあうぐえごあ\r\nあかるいび あび\n")]}))"""
        got = json.loads(node_js(script, json.dumps(cases, ensure_ascii=False), json.dumps(wrong, ensure_ascii=False)).stdout)
        self.assertEqual((got["refused"], got["cut"], got["fit"], got["flag"], got["kata"]), (len(wrong), 4, 4, [0x80], list(packed)))
        for case, js in zip(cases, got["out"]):
            self.assertEqual((js["bytes"], js["spell"], js["extra"], js["extraSpell"]), (case["bytes"], case["spell"], case["extra"], case["extraSpell"]))
            self.assertEqual(js["back"], {name: case["values"].get(name, 0) for name, _ in case["layout"]})
            self.assertEqual((js["state"], js["save"]), (partslib.save_state(case["save"]), case["save"]))            # the same line from both

    def test_a_spell_draws_from_four_character_sets(self):
        """📜 Four alphabets: hiragana, kana, kana and A–Z, and the 128 alphabet plus JIS kanji.
        Python and records.js write the same spell and read each other's, a spell of 128 with one character off or two neighbours
        swapped is never read, and a long JSON saved as kanji is a fraction of its base64url line."""
        rng = random.Random(20261127)
        kana = re.search(r'const KANA="([^"]+)"', sourceslib.js_source("records.js"))[1]
        full = partslib._spell_kinds(4096)
        kana_only = partslib._spell_kinds("kana")
        self.assertEqual(len(set(kana_only)), 128)
        self.assertTrue(all("ぁ" <= c <= "ゖ" or "ァ" <= c <= "ヶ" for c in kana_only))
        self.assertEqual(kana_only[:102], kana[:102])
        self.assertEqual((len(kana), len(set(full)), partslib._spell_kinds(64), partslib._spell_kinds(128)), (128, 4096, kana[:64], kana))
        self.assertEqual(kana[:64], "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわがぎぐげござじずぜぞだぢづでどばびぶべぼ")   # 64: as it was
        self.assertTrue(kana[64:66] == "をん" and all("ァ" <= c <= "ヶ" or "A" <= c <= "Z" for c in kana[66:]) and not set(kana) & set("ウカキセヘモヤリヲン"))   # no katakana a hiragana looks like
        self.assertEqual(full[:128], kana)
        kanji = full[128:]
        self.assertTrue(all("\u4e00" <= c <= "\u9fff" for c in kanji))
        self.assertEqual((kanji[:8], kanji[-1]), ("亜唖娃阿哀愛挨姶", "昊"))  # JIS X 0208 order: level 1, then level 2
        self.assertTrue(all(len(c.encode("utf-16-le")) == 2 and unicodedata.normalize("NFKC", c) == c for c in full))   # one unit each, and pasting keeps them
        with self.assertRaisesRegex(ValueError, "kinds is 10, 64, kana, 128 or 4096"):
            partslib.spell_text(b"", 256)
        layout = [("version", 4), ("level", 7), ("gold", 16), ("hp", 10), ("mp", 10), ("items", 24), ("flags", 25)]
        state = {"version": 1, "level": 12, "gold": 3456, "hp": 87, "mp": 30, "items": 45, "flags": 126991}
        packed = partslib.bits_pack(layout, state)
        spells = {kinds: partslib.spell_text(packed, kinds) for kinds in (64, 128, 4096)}
        self.assertEqual(spells, {64: "ういむつむ ふあうぐえごあ あかるいび\nあび", 128: "けヨだあに ヨSああぬをみ あびちのを", 4096: "越碍わ擢あ ホみた唖搭"})   # 19, 17, 10
        spells["kana"] = partslib.spell_text(packed, "kana")
        self.assertEqual(len(re.sub(r"\s", "", spells["kana"])), 17)
        self.assertLessEqual(set(spells["kana"]) - {" ", "\n"}, set(kana_only))
        for kinds, spell in spells.items():
            self.assertEqual(partslib.bits_unpack(layout, partslib.spell_bytes(spell, kinds)), state)
        self.assertEqual([partslib.spell_bytes(partslib.spell_text(b"", kinds), kinds) for kinds in (64, 128, 4096, "kana")], [b""] * 4)
        letters, chars = spells[128].replace(" ", ""), kana
        wrong = [letters[:i] + other + letters[i + 1:] for i in range(len(letters)) for other in chars if other != letters[i]]   # every one-character slip
        wrong += [letters[:i] + letters[i + 1] + letters[i] + letters[i + 2:] for i in range(len(letters) - 1) if letters[i] != letters[i + 1]]
        for size in range(48):                                                    # … and a slip at each place, and each swap, of spells of every length
            other = partslib.spell_text(rng.randbytes(size), 128).replace(" ", "").replace("\n", "")
            wrong += [other[:i] + rng.choice(chars.replace(other[i], "")) + other[i + 1:] for i in range(len(other))]
            wrong += [other[:i] + other[i + 1] + other[i] + other[i + 2:] for i in range(len(other) - 1) if other[i] != other[i + 1]]
        wrong += [letters[:-1], letters + "あ", "", "abc", "ウ" + letters[1:], "亜" + letters[1:], spells[64].replace(" ", "").replace("\n", "")]
        for text in wrong:
            with self.assertRaisesRegex(ValueError, "^じゅもんが ちがいます$"):
                partslib.spell_bytes(text, 128)
        for text, kinds in ((spells[128], 64), (spells[4096], 128), (spells[4096][:-1], 4096)):   # read as the kinds it was written in
            with self.assertRaisesRegex(ValueError, "じゅもんが ちがいます"):
                partslib.spell_bytes(text, kinds)
        values = [None, 0, -1.5, "", "🍠 やくそう \"x\"", [], {}, {"schema": "world-save/1", "level": 12, "bag": ["🍠", "やくそう"] * 40, "flags": {"a": True}}]
        for value in values:
            for kinds in (64, 128, 4096, "kana"):
                self.assertEqual(partslib.save_state(partslib.save_text(value, kinds), kinds), value)
        self.assertEqual(partslib.spell_bytes(partslib.save_text({"a": 1}, "kana"), "kana"), b'\2{"a":1}')
        self.assertEqual(partslib.spell_bytes(partslib.save_text(values[-1], "kana"), "kana")[0], 3)
        for mode, tag in ((128, 2), ("kana", 0)):
            with self.assertRaisesRegex(ValueError, "cut or changed"):
                partslib.save_state(partslib.spell_text(bytes([tag]) + b'{"a":1}', mode), mode)
        line, kanji = partslib.save_text(values[-1]), partslib.save_text(values[-1], 4096)
        self.assertLess(len(re.sub(r"\s", "", kanji)), len(line) // 8)                            # 🈶 deflated, and 12 bits a character against 6
        self.assertEqual(partslib.spell_bytes(partslib.save_text({"a": 1}, 128), 128), b'\0{"a":1}')          # too short to deflate: kept as it is
        for text, kinds in ((kanji[:-1], 4096), (kanji, 128), (line, 4096), (partslib.spell_text(b'\2{}', 128), 128), (partslib.spell_text(b"\1not deflate", 128), 128), (partslib.spell_text(b"", 4096), 4096)):
            with self.assertRaisesRegex(ValueError, "cut or changed"):
                partslib.save_state(text, kinds)
        cases = []                                                                # 🎲 random bytes and states through both languages
        for index in range(60):
            kinds, data = (64, 128, 4096, "kana")[index % 4], rng.randbytes(rng.randint(0, 40))
            saved = {"n": [rng.randrange(1 << 40) for _ in range(rng.randint(0, 6))], "t": "じゅもん🍠" * rng.randint(0, 12)}
            cases.append({"kinds": kinds, "bytes": list(data), "spell": partslib.spell_text(data, kinds), "state": saved, "save": partslib.save_text(saved, kinds)})
        # A 4096-character-mode save produced before the kana mode was added.
        existing_save = "く愉娠眼窪 堝碩"
        self.assertEqual(partslib.save_text({"a": 1}, 4096), existing_save)
        self.assertEqual(partslib.save_state(existing_save, 4096), {"a": 1})
        cases.append({"kinds": 4096, "bytes": list(packed), "spell": spells[4096], "state": {"a": 1}, "save": existing_save})
        wrong = rng.sample(wrong[:-7], 300) + wrong[-7:]                          # Node takes a sample (an argument has a size)
        script = r"""import {saveText,saveState,spellText,spellBytes} from "./js/records.js";
const cases=JSON.parse(process.argv[2]),wrong=JSON.parse(process.argv[3]),out=[];
for(const c of cases)out.push({spell:spellText(c.bytes,c.kinds),bytes:[...spellBytes(c.spell,c.kinds)],state:await saveState(c.save,c.kinds),save:await saveText(c.state,c.kinds)});
const refused=wrong.filter(t=>{try{spellBytes(t,128);return false}catch(e){return e.message==="じゅもんが ちがいます"}}).length;
let cut=0;for(const [t,kinds] of [[cases[2].save.slice(0,-1),4096],[cases[2].save,128],[spellText([2,123,125],128),128],[spellText([1,9,9,9],128),128],[spellText([],4096),4096]])
 try{await saveState(t,kinds)}catch(e){cut+=/cut or changed/.test(e.message)}
let fit=0;for(const f of [()=>spellText([],256),()=>spellBytes("あ",32)])try{f()}catch(e){fit+=/kinds is 10, 64, kana, 128 or 4096/.test(e.message)}
const line=saveText({a:1});
console.log(JSON.stringify({out,refused,cut,fit,sync:[typeof line,saveState(line)],promise:saveText({a:1},64) instanceof Promise}))"""
        got = json.loads(node_js(script, json.dumps(cases, ensure_ascii=False), json.dumps(wrong, ensure_ascii=False)).stdout)
        self.assertEqual((got["refused"], got["cut"], got["fit"], got["sync"], got["promise"]), (len(wrong), 5, 2, ["string", {"a": 1}], True))   # the line stays synchronous
        for case, js in zip(cases, got["out"]):
            self.assertEqual((js["spell"], js["bytes"], js["state"]), (case["spell"], case["bytes"], case["state"]))    # the same spell; JavaScript reads Python's
            self.assertEqual(partslib.save_state(js["save"], case["kinds"]), case["state"])                                  # and Python JavaScript's

    def test_a_spell_in_digits_and_a_preset_dictionary_agree_in_both_languages(self):
        """Legacy numeric CRC is retained; explicit decimal-v2 rejects single-digit transcription errors.
        A preset dictionary (MAKIMONO's qr brings zlibSync; Node's zlib stands in here) makes a short state shorter and is needed again to read it."""
        rng = random.Random()
        mode = "decimal-v2"
        words = json.dumps({"scope": "site", "📜": {"hero": {"level": 1, "gold": 0, "bag": ["やくそう"]}}}, ensure_ascii=False)
        cases = []
        for size in [*range(16), rng.randint(500, 2900)]:
            data = rng.randbytes(size)
            line = partslib.spell_text(data, 10)
            self.assertRegex(line, r"^[0-9]+$")
            self.assertEqual(partslib.spell_bytes(line, 10), data)
            checked = partslib.spell_text(data, mode)
            self.assertEqual(checked.rsplit(":", 1)[1][:-1], line)
            self.assertEqual(partslib.spell_bytes(checked, mode), data)
            state = {"scope": "site", "📜": {"hero": {"level": size, "gold": rng.randrange(10**6), "bag": ["やくそう"] * rng.randint(0, 9)}}}
            save = partslib.save_text(state, 10, dictionary=words.encode())
            save_v2 = partslib.save_text(state, mode, dictionary=words.encode())
            self.assertEqual(partslib.save_state(save, 10, dictionary=words.encode()), state)
            self.assertEqual(partslib.save_state(save_v2, mode, dictionary=words.encode()), state)
            self.assertLess(len(save), len(partslib.save_text(state, 10)))
            self.assertLess(len(save_v2), len(partslib.save_text(state, mode)))
            cases.append({"bytes": list(data), "spell": line, "checked": checked, "state": state, "save": save, "save_v2": save_v2})
        # The old universal random-digit assertion was false: binary CRC-16
        # can collide after decimal conversion. Preserve exact legacy reads,
        # and exercise the stronger v2 contract instead of selecting a seed.
        legacy = "414253880028195996568372495334895236097497856717431102"
        corrupt = "414253880028195996548372495334895236097497856717431102"
        original = bytes.fromhex("932c2bc0973e0fe95afff55e6b58803e7ba907b2")
        changed = bytes.fromhex("932c2bc0973e0fe8a519d469eb58803e7ba907b2")
        self.assertEqual(partslib.spell_text(original, 10), legacy)
        self.assertEqual(partslib.spell_bytes(legacy, 10), original)
        self.assertEqual(partslib.spell_bytes(corrupt, 10), changed)
        self.assertNotEqual(original, changed)
        line = partslib.spell_text(rng.randbytes(20), mode)
        wrong = [line[:i] + digit + line[i + 1:] for i in range(len(line)) if line[i] in "0123456789" for digit in "0123456789" if digit != line[i]]
        wrong += [line[:i] + line[i+1:] for i in range(len(line))]
        wrong += [line + "0", "", "x" + line, "9" * 17, legacy, corrupt]
        for text in wrong:
            with self.assertRaisesRegex(ValueError, "^じゅもんが ちがいます$"):
                partslib.spell_bytes(text, mode)
        for text in ("", "x"+legacy, "9"*17, line):
            with self.assertRaisesRegex(ValueError, "^じゅもんが ちがいます$"):
                partslib.spell_bytes(text, 10)
        for other in (b"", b"another dictionary"):
            for key,kinds in (("save",10),("save_v2",mode)):
                with self.assertRaisesRegex(ValueError, "cut or changed"):
                    partslib.save_state(cases[-1][key], kinds, dictionary=other)
        script = r"""import {deflateSync,inflateSync} from "node:zlib";import {saveText,saveState,spellText,spellBytes} from "./js/records.js";
const {cases,wrong,words,legacy,corrupt}=JSON.parse(process.argv[2]),dictionary=new TextEncoder().encode(words),out=[],mode="decimal-v2";
const zip={dictionary,zlibSync:(b,o)=>new Uint8Array(deflateSync(b,o)),unzlibSync:(b,o)=>new Uint8Array(inflateSync(b,o))};
for(const c of cases)out.push({spell:spellText(c.bytes,10),bytes:[...spellBytes(c.spell,10)],state:await saveState(c.save,10,zip),save:await saveText(c.state,10,zip),checked:spellText(c.bytes,mode),bytes_v2:[...spellBytes(c.checked,mode)],state_v2:await saveState(c.save_v2,mode,zip),save_v2:await saveText(c.state,mode,zip)});
const refused=wrong.filter(t=>{try{spellBytes(t,mode);return false}catch(e){return e.message==="じゅもんが ちがいます"}}).length;
let cut=0;for(const other of [undefined,{...zip,dictionary:new Uint8Array(9)}])for(const [key,kinds] of [["save",10],["save_v2",mode]])try{await saveState(cases[0][key],kinds,other)}catch(e){cut+=/cut or changed/.test(e.message)}
console.log(JSON.stringify({out,refused,cut,legacy:[...spellBytes(legacy,10)],corrupt:[...spellBytes(corrupt,10)]}))"""
        got = json.loads(node_js(script, json.dumps({"cases": cases, "wrong": wrong, "words": words, "legacy":legacy, "corrupt":corrupt}, ensure_ascii=False)).stdout)
        self.assertEqual((got["refused"], got["cut"]), (len(wrong), 4))
        self.assertEqual((got["legacy"],got["corrupt"]),(list(original),list(changed)))
        for case, js in zip(cases, got["out"]):
            self.assertEqual((js["spell"], js["bytes"], js["state"]), (case["spell"], case["bytes"], case["state"]))
            self.assertEqual((js["checked"],js["bytes_v2"],js["state_v2"]),(case["checked"],case["bytes"],case["state"]))
            self.assertEqual(partslib.save_state(js["save"], 10, dictionary=words.encode()), case["state"])
            self.assertEqual(partslib.save_state(js["save_v2"], mode, dictionary=words.encode()),case["state"])


    def test_explicit_backup_flushes_bound_nondefault_fields_only(self):
        script = r"""import assert from "node:assert/strict";
const memory=new Map(),listeners={};
globalThis.localStorage={getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v)};
const field=(name,initial)=>({dataset:{uiDraft:name},type:"text",value:initial,addEventListener(){},closest:()=>null});
const a=field("a","default"),b=field("b","default"),c=field("c","default"),unbound=field("hidden","not bound");
const doc={querySelectorAll:()=>[a,b,c],addEventListener:(k,f)=>{listeners[k]=f}};
const root={ownerDocument:doc,querySelectorAll:()=>[a,b,c]};
const records=await import("./js/records.js");
records.bindDrafts(root,{scope:"site"});
a.value="programmatically edited";b.value="private";doc.querySelectorAll=()=>[a,b,c,unbound];
listeners["pswb-before-backup"]({detail:{keys:["site:a","site:c","site:hidden"]},preventDefault:()=>{throw Error("unexpected failure")}});
assert.deepEqual([...memory],[["site:a","programmatically edited"]]);
listeners["pswb-before-backup"]({detail:{keys:["site:*"]},preventDefault:()=>{throw Error("unexpected failure")}});
assert.deepEqual([...memory],[["site:a","programmatically edited"],["site:b","private"]]);
console.log(JSON.stringify(memory.size));"""
        self.assertEqual(json.loads(node_js(script).stdout), 2)

    def test_explicit_backup_notifies_only_selected_registered_keys(self):
        script = r"""import fs from "node:fs";import assert from "node:assert/strict";
const text=fs.readFileSync(REPO+"/pswlib/assets/chrome.js","utf8");
const selected=text.slice(text.indexOf("  spellSelected="),text.indexOf("  spellHeld="));
const dispatch=text.slice(text.indexOf("   if(['write','file','qr']"),text.indexOf("   if(act==='write')"));
const cfg={scope:"site",groups:[["song",["song"]],["private",["secret"]]]};
const spell={querySelectorAll:()=>[{checked:true,value:"song"},{checked:false,value:"private"}]};
const log=[],document={dispatchEvent:e=>{log.push(e.detail);return !e.defaultPrevented}};
const run=new Function("spell","spellConfig","document","act","config","CustomEvent","const "+selected+" end=0;"+dispatch);
for(const act of ["write","file","qr","camera","cast"])run(spell,()=>cfg,document,act,cfg,CustomEvent);
assert.deepEqual(log,Array(3).fill({scope:"site",keys:["song"]}));
assert.throws(()=>run(spell,()=>cfg,{dispatchEvent:()=>false},"qr",cfg,CustomEvent),/pending draft/);
console.log(JSON.stringify(log.length));"""
        self.assertEqual(json.loads(node_js(script).stdout), 3)

    def test_spell_chooses_smallest_lossless_encoding_and_one_authored_codec(self):
        import zlib
        words = b"scope site draft hero recipe labels"
        cases = [{"scope": "site", "📜": {"hero": "a"}}, {"text": "Z" * 2000},
                 {"scope": "site", "📜": {"draft": "scope site draft hero recipe labels" * 30}}, {"x": "1"}]
        expected = []
        for state in cases:
            raw = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode()
            packer = zlib.compressobj(9, zdict=words)
            forms = [(0, raw), (1, zlib.compress(raw, 9)), (5, packer.compress(raw) + packer.flush())]
            form, body = min(forms, key=lambda row: len(row[1]))
            save = partslib.save_text(state, 10, dictionary=words)
            self.assertEqual(partslib.spell_bytes(save, 10), bytes([form]) + body)
            self.assertEqual(partslib.save_state(save, 10, dictionary=words), state)
            expected.append({"state": state, "form": form, "length": len(body) + 1, "save": save})
        self.assertEqual({row["form"] for row in expected}, {0, 1, 5})
        script = r"""import {deflateSync,inflateSync} from "node:zlib";
import {saveText,saveState,spellBytes} from "./js/records.js";
const {cases,words}=JSON.parse(process.argv[2]),dictionary=new TextEncoder().encode(words);
const zip={dictionary,zlibSync:(b,o)=>new Uint8Array(deflateSync(b,o)),unzlibSync:(b,o)=>new Uint8Array(inflateSync(b,o))};
const out=[];for(const c of cases){const save=await saveText(c.state,10,zip),bytes=spellBytes(save,10);
out.push({form:bytes[0],length:bytes.length,state:await saveState(c.save,10,zip),save})}
console.log(JSON.stringify(out));"""
        got = json.loads(node_js(script, json.dumps({"cases": expected, "words": words.decode()}, ensure_ascii=False)).stdout)
        for want, actual in zip(expected, got, strict=True):
            self.assertEqual((actual["form"], actual["length"], actual["state"]), (want["form"], want["length"], want["state"]))
            self.assertEqual(partslib.save_state(actual["save"], 10, dictionary=words), want["state"])
        raw_chrome = Path(sourceslib.__file__).with_name("assets").joinpath("chrome.js").read_text(encoding="utf-8")
        self.assertNotIn("function saveText(", raw_chrome)
        self.assertEqual(raw_chrome.count("__PSWB_SPELL_CODEC__"), 1)
        self.assertEqual(sourceslib.js_source("chrome.js").count("function saveText("), 1)

    def test_portable_save_refuses_numeric_rounding(self):
        import base64
        import binascii

        limit = 2**53 - 1
        good = {"numbers": [limit, -limit, 0.25], "exact_id": str(limit + 2)}
        self.assertEqual(partslib.save_state(partslib.save_text(good)), good)
        for number in (limit + 1, -limit - 1, float("inf")):
            with self.assertRaises(ValueError):
                partslib.save_text({"nested": [number]})
        unsafe = b'{"nested":[9007199254740993]}'
        token = base64.urlsafe_b64encode(binascii.crc_hqx(unsafe, 0xFFFF).to_bytes(2, "big") + unsafe).decode().rstrip("=")
        with self.assertRaises(ValueError):
            partslib.save_state(token)
        script = """import {saveText,saveState} from './js/records.js';
const [ok,bad]=process.argv.slice(2);
const failures=[()=>saveState(bad),()=>saveText({nested:[9007199254740992]}),()=>saveText([Infinity])];
const refused=failures.filter(f=>{try{f();return false}catch{return true}}).length;
console.log(JSON.stringify([saveState(ok),refused]));"""
        self.assertEqual(json.loads(node_js(script, partslib.save_text(good), token).stdout), [good, 3])

    def test_records_css_uses_multiples_of_eight(self):
        css = sourceslib._CSS["records.css"]
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", css)), "pixel sizes are multiples of 8")
        for cls in ("ui-table", "ui-stat", "ui-stats", "ui-records-bar", "ui-records-io"):
            self.assertIn("." + cls, css)


@pytest.mark.parametrize('component,tag', (('filter_input', 'input'), ('draft_textarea', 'textarea'), ('draft_select', 'select')))
def test_records_control_observation_rejects_extra_controls(monkeypatch, component, tag):
    render = getattr(partslib, component)
    monkeypatch.setattr(partslib, component, lambda *args, **kwargs: render(*args, **kwargs) + f'<{tag}></{tag}>')
    with pytest.raises(AssertionError):
        RecordsBoardTests().test_filter_and_drafts_declare_records_js_hooks()


class RunbookTests(unittest.TestCase):
    """steps_html() and its parts: the runbook olnm's guide and Component Ops' steps were written as by hand."""
    hostile = '"><script>alert(1)</script>&'

    def spec(self, **extra):
        step = {"id": "run", "title": self.hostile, "command": "echo " + self.hostile, "expect": "42", "needs": "uv",
                "trouble": {"seen": "uv: command not found", "fix": "uv を入れる"}}
        return {"key": "olnm/uvfile", "source": "8f8932e", "steps": [step, {"id": "two", "title": "Two", "command": "true"}], **extra}

    def test_cards_carry_the_command_the_facts_and_a_record_tied_to_drafts(self):
        html = runbooklib.steps_html(self.spec())
        self.assertNotIn("<script>alert", html)
        self.assertIn('<section class="ui-records" id="steps-olnm-uvfile" data-ui-records data-ui-records-source="8f8932e">', html)
        self.assertEqual(html.count('class="ui-card ui-step"'), 2)
        self.assertIn('<article class="ui-card ui-step" id="steps-olnm-uvfile-run" data-ui-item data-status="todo">', html)
        self.assertIn('<span class="ui-tag" data-ui-status-tag>調査中</span>', html)
        self.assertIn('<pre class="ui-output">echo &quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</pre>', html)
        self.assertIn("<dt>期待される出力</dt><dd>42</dd><dt>前提条件</dt><dd>uv</dd>", html)
        self.assertIn("<summary>失敗時の確認</summary>", html)
        for field in ("status", "date", "actual", "note"):
            self.assertIn(f'data-ui-draft="olnm/uvfile:run:{field}"', html)
        self.assertIn('<select data-ui-status data-ui-draft="olnm/uvfile:run:status"', html)
        self.assertIn('data-ui-filter="#steps-olnm-uvfile-list"', html)
        self.assertIn('data-ui-filter-status="#steps-olnm-uvfile-list"', html)
        self.assertIn('data-ui-export="olnm-uvfile.json"', html)
        self.assertEqual(html.count("<details"), 1)                                     # only the step with trouble has one
        ids = [node.attributes["id"] for node in blueprobe.HtmlTree(html).css('[id]')]
        self.assertEqual(len(set(ids)), len(ids))   # ids are unique

    def test_labels_statuses_and_switches(self):
        html = runbooklib.steps_html(self.spec(statuses=[["todo", "未移管"], ["pass", "移管済み"], ["block", "ブロッカー"]], labels={"record": "判断"}))
        self.assertIn(">未移管</span>", html)
        self.assertIn("<h4>判断</h4>", html)
        self.assertNotIn('value="hold"', html)
        bare = runbooklib.steps_html(self.spec(record=False, toolbar=False))
        self.assertNotIn("data-ui-draft", bare)
        self.assertNotIn("ui-records-bar", bare)

    def test_five_states_are_shared_by_filter_and_record_and_old_tokens_still_work(self):
        html = runbooklib.steps_html(self.spec())
        self.assertEqual([label for _, label in partslib.STEP_STATUSES], ["調査中", "着手中", "完了", "保留", "ブロッカー"])
        self.assertEqual(html.count('<option value="doing">着手中</option>'), 3)
        for token in ("todo", "pass", "hold", "block"):
            self.assertIn(f'value="{token}"', html)
        reduced = runbooklib.steps_html(self.spec(statuses=[["todo", "調査中"], ["doing", "着手中"], ["pass", "完了"]]))
        self.assertNotIn('value="hold"', reduced)

    def test_bad_runbooks_are_refused(self):
        good = self.spec()
        for bad in ({**good, "steps": []}, {**good, "steps": good["steps"] * 2}, {**good, "statuses": [["todo", "a"], ["done", "b"]]},
                    {**good, "statuses": [["todo", "a"]]}, {**good, "key": "<bad>"}, {**good, "source": "a b"}, {**good, "extra": 1},
                    {**good, "labels": {"nope": "x"}}, {**good, "steps": [{"id": "Bad", "title": "t", "command": "c"}]},
                    {**good, "steps": [{"id": "x", "title": "t", "command": ""}]}, {**good, "record": "yes"},
                    {**good, "steps": [{"id": "search", "title": "t", "command": "c"}]}):   # the toolbar's id
            with self.assertRaises(ValueError):
                runbooklib.steps_html(bad)

    def test_notice_code_block_draft_input_and_status_filter(self):
        self.assertEqual(partslib.notice("a < b", tone="block", title="止まる"), '<p class="ui-callout" data-tone="block"><b>止まる</b> a &lt; b</p>')
        # 🏷 one name, one look: the callout (records.css) and notice_html's band (notice.css) never style each other's class (#627)
        records, band = sourceslib.css_source("records.css"), sourceslib.css_source("notice.css")
        self.assertIn(".ui-callout[data-tone=block]{", records)
        self.assertNotRegex(records, r"\.ui-notice\b")
        self.assertNotIn("ui-callout", band)
        with self.assertRaises(ValueError):
            partslib.notice("x", tone="red")
        block = partslib.code_block("rm -rf <x>")
        self.assertIn('<pre class="ui-output">rm -rf &lt;x&gt;</pre>', block)
        self.assertIn('data-ui-copy aria-label="コピー" title="コピー" data-ui-copied="コピー済み"', block)
        self.assertIn('>📋</button>', block)
        self.assertIn('data-ui-draft="k:date"', partslib.draft_input(key="k:date", id="d", label="日", type="date"))
        status = partslib.status_filter("list", id="state")
        self.assertIn('<select data-ui-filter-status="#list" class="ui-input" id="state"', status)
        self.assertIn('<option value="">すべて</option><option value="todo">調査中</option>', status)
        self.assertIn('data-ui-records-source="v1.2"', partslib.records_board("x", source="v1.2"))
        with self.assertRaises(ValueError):
            partslib.records_board("x", source="<bad>")

    def test_a_showcase_section_holds_a_notice_stats_and_steps(self):
        spec = {"schema": showcaselib.SHOWCASE_SCHEMA, "id": "guide", "title": "Guide", "sections": [
            {"id": "a", "label": "A", "icon": "info", "heading": "A", "notice": {"text": "注意", "tone": "warn"}, "stats": [["手順", 2]],
             "steps": {"key": "guide/a", "steps": [{"id": "s", "title": "S", "command": "true"}]}},
            {"id": "b", "label": "B", "icon": "info", "heading": "B", "steps": {"key": "guide/b", "steps": [{"id": "s", "title": "S", "command": "true"}]}}]}
        page = showcaselib.showcase_document(spec)
        self.assertIn('<p class="ui-callout" data-tone="warn">注意</p>', page)
        self.assertIn('class="ui-card ui-stat"', page)
        self.assertEqual(page.count('class="ui-card ui-step"'), 2)
        self.assertIn("bindCopy();", page)
        self.assertIn("export function bindStatus", page)                               # records.js comes with the steps
        plain = showcaselib.showcase_document({**spec, "sections": [{k: v for k, v in s.items() if k != "steps"} for s in spec["sections"]]})
        self.assertNotIn("export function bindStatus", plain)
        with self.assertRaises(ValueError):
            showcaselib.showcase_validate({**spec, "sections": [spec["sections"][0], {**spec["sections"][1], "steps": spec["sections"][0]["steps"]}]})


class RunbookBlockTests(unittest.TestCase):
    """🔬 The runbook page block: olnm's 環境 / 実行方法 pulldown made common, with 🤖 steps run for real by run_steps."""

    def page(self, books=None, **block):
        books = books or [{"label": "🐍 python", "intro": "直接", "runbook": {"key": "g/py", "steps": [
                              {"id": "ver", "title": "版", "command": "echo 'v<1>'", "expect": "v", "run": True},
                              {"id": "bad", "title": "失敗", "command": "echo oops; exit 3", "run": True},
                              {"id": "net", "title": "ネット", "command": "curl https://example.com"}]}},
                          {"label": "⚡ uv", "runbook": {"key": "g/uv", "steps": [{"id": "uv", "title": "uv", "command": "uv --version"}]}}]
        return {"schema": pagelib.PAGE_SCHEMA, "title": "Guide", "blocks": [{"type": "tabs", "tabs": [
            {"label": "🧩 機能", "blocks": [{"type": "text", "text": "x"}]},
            {"label": "🔬 検証ガイド", "blocks": [{"type": "runbook", "id": "g", "books": books, **block}]}]}]}

    def test_a_pulldown_shows_one_book_and_the_page_carries_its_scripts(self):
        page = pagelib.page_document(self.page())
        self.assertIn('<select data-ui-choice="runbook-g" data-ui-draft="runbook-g:choice"', page)
        self.assertEqual(page.count('data-ui-choice-panel="runbook-g"'), 2)
        self.assertEqual(page.count('class="ui-card ui-step"'), 4)
        self.assertIn("🤖 CI で実行する手順", page)                                     # marked, not yet run
        for name in ("bindChoice", "bindStatus", "bindCopy"):
            self.assertIn(f"export function {name}", page)
        self.assertNotIn("export function bindChoice", pagelib.page_document({**self.page(), "blocks": [{"type": "text", "text": "x"}]}))
        single = pagelib.page_document(self.page(books=self.page()["blocks"][0]["tabs"][1]["blocks"][0]["books"][:1]))
        self.assertNotIn("<select data-ui-choice", single)                             # one book needs no pulldown

    def test_runbook_can_import_its_declared_dependencies(self):
        standalone = pagelib.page_document(self.page())
        for base, path in (("vendor/ui/", "./vendor/ui"), ("..", ".."), ("/", "")):
            with self.subTest(base=base):
                hosted = pagelib.page_document(self.page(), module_base=base)
                self.assertIn(
                    f'<script type="module">import {{bindCopy}} from "{path}/js/ui.js";\n'
                    f'import {{mount}} from "{path}/js/records.js";\nbindCopy();\nmount();\n</script>',
                    hosted,
                )
                self.assertNotIn(sourceslib.js_source("records.js"), hosted)
                self.assertNotIn(sourceslib.js_source("ui.js"), hosted)
                self.assertLess(len(hosted.encode()), len(standalone.encode()) - 28_000)
        for base in ("https://cdn.test", "//cdn.test", "./a b", "javascript:x"):
            with self.subTest(base=base), self.assertRaises(ValueError):
                pagelib.page_document(self.page(), module_base=base)

    def test_olnm_layout_a_side_column_with_an_env_pulldown_and_its_notes(self):
        spec = self.page(layout="side", notice="ブラウザからは実行しません。",
                         env={"options": [{"label": "Linux（bash）", "note": "bash で <実行>"}, {"label": "Windows", "note": "WSL で"}, {"label": "mac"}]})
        page = pagelib.page_document(spec)
        self.assertIn('<div class="ui-runbook" data-ui-choices data-layout="side"><aside class="ui-runbook-side"><div class="ui-card">', page)
        self.assertIn('<select data-ui-choice="runbook-g-env" data-ui-draft="runbook-g:env"', page)
        self.assertIn('<label for="runbook-g-env">環境</label>', page)
        self.assertIn('<p class="ui-muted" data-ui-choice-panel="runbook-g-env" data-ui-choice-value="0">bash で &lt;実行&gt;</p>', page)
        self.assertEqual(page.count('data-ui-choice-panel="runbook-g-env"'), 2)                 # an option without a note shows none
        self.assertIn('ブラウザからは実行しません。</p></div></aside><div class="ui-runbook-main">', page)
        self.assertIn("grid-template-columns:272px minmax(0,1fr)", page)
        stacked = pagelib.page_document(self.page(env={"label": "OS", "options": [{"label": "a"}, {"label": "b"}]}))
        self.assertIn('<div class="ui-runbook" data-ui-choices><div class="ui-records-bar">', stacked)
        self.assertIn('<label for="runbook-g-env">OS</label>', stacked)
        for bad in ({"layout": "grid"}, {"env": {"options": [{"label": "a"}]}}, {"env": {"options": [{"label": "a"}, {"name": "b"}]}},
                    {"env": ["a", "b"]}, {"notice": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pagelib.page_document(self.page(**bad))

    def test_run_steps_records_real_output_and_failures_without_raising(self):
        spec = self.page()
        ran = runbooklib.run_steps(spec, cwd=".")
        self.assertNotIn("ran", json.dumps(spec))                                       # the input is not changed
        steps = ran["blocks"][0]["tabs"][1]["blocks"][0]["books"][0]["runbook"]["steps"]
        self.assertEqual((steps[0]["ran"]["exit"], steps[0]["ran"]["output"]), (0, "v<1>"))
        self.assertEqual((steps[1]["ran"]["exit"], steps[1]["ran"]["output"]), (3, "oops"))
        self.assertNotIn("ran", steps[2])                                               # not marked: never run (network)
        self.assertRegex(steps[0]["ran"]["at"], r"^\d{4}-\d{2}-\d{2}$")
        page = pagelib.page_document(ran)
        self.assertIn("✅ exit 0", page)
        self.assertIn("❌ exit 3", page)
        self.assertIn("<pre class=\"ui-output\">v&lt;1&gt;</pre>", page)
        slow = runbooklib.run_steps({**spec, "blocks": [{"type": "runbook", "books": [{"label": "a", "runbook": {"key": "t", "steps": [
            {"id": "s", "title": "s", "command": "sleep 5", "run": True}]}}]}]}, timeout=0.2)
        self.assertEqual(slow["blocks"][0]["books"][0]["runbook"]["steps"][0]["ran"]["exit"], "timeout")

    def test_run_steps_checks_pipeline_status_and_complete_stdout(self):
        commands = [
            ("ok", "printf 'start'; printf '%05000d' 0", "start", 0, True),
            ("upstream", "printf 'expected'; (exit 7) | cat", "expected", 7, None),
            ("mismatch", "printf 'expected' >&2; printf 'actual'", "expected", 0, False),
            ("preview", "seq 1 100000 | sed -n '1,2p'", "1\n2", 0, True),
            ("byte-preview", "seq 1 100000 | { head -c 2 && cat >/dev/null; }", "1\n", 0, True),
            ("broken-pipe", "yes | head -n 1", "y", 141, None),
            ("earlier-command", "false\nprintf 'expected'", "expected", 1, None),
        ]
        steps = [{"id": key, "title": key, "command": command, "run": True, "expect_stdout_contains": expected}
                 for key, command, expected, _, _ in commands]
        spec = self.page(books=[{"label": "Shell", "runbook": {"key": "shell", "steps": steps}}])
        log = io.StringIO()
        ran = runbooklib.run_steps(spec, log=log, timeout=10)
        results = ran["blocks"][0]["tabs"][1]["blocks"][0]["books"][0]["runbook"]["steps"]
        for step, (key, _, _, exit_code, matches) in zip(results, commands):
            with self.subTest(step=key):
                self.assertEqual(step["ran"]["exit"], exit_code)
                self.assertIs(step["ran"].get("stdout_matches"), matches)
        self.assertTrue(results[0]["ran"]["output"].startswith("…"))
        self.assertIn("❌ Shell · mismatch · exit 0 · stdout mismatch", log.getvalue())
        self.assertIn("❌ exit 0 · <span>指定文字列なし</span>", pagelib.page_document(ran))

    def test_guide_site_shows_all_methods_and_keeps_reproduction_separate(self):
        spec = self.page()
        tabs = spec["blocks"][0]
        tabs["id"] = "guide"
        tabs["tabs"][0]["label"] = "🧩 機能一覧"
        block = tabs["tabs"][1]["blocks"][0]
        other = block["books"][1]["runbook"]
        other["steps"].append({"id": "other", "title": "Second", "command": "printf x >> count; printf second", "run": True})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, site = root / "source.json", root / "site"
            source.write_text(json.dumps(spec), encoding="utf-8")
            guidelib.guide_site(source, site, root=root, features=["-"])
            self.assertEqual((root / "count").read_text(), "x")
            self.assertEqual(json.loads(source.read_text(encoding="utf-8")), spec)
            effective = json.loads((site / "guide.page.json").read_text(encoding="utf-8"))
            self.assertEqual([tab["label"] for tab in effective["blocks"][0]["tabs"]],
                             ["🧩 機能一覧", "🔬 検証結果", "🎞 GIF デモ"])
            self.assertIn("🔬 検証結果", guidelib.guide_model(effective))
            html = (site / "index.html").read_text(encoding="utf-8")
            report, local = html.split('<details class="ui-reproduce">')
            self.assertEqual(report.count('data-ran="pass"'), 2)
            self.assertEqual(report.count('data-ran="fail"'), 1)
            self.assertIn("v&lt;1&gt;", report)
            self.assertIn(">second</pre>", report)
            self.assertIn("手動の手順</span> <b>2</b>", report)
            self.assertNotIn("curl https://example.com", report)
            self.assertIn("curl https://example.com", local)
            self.assertNotIn('class="ui-ran"', local)
            tree = blueprobe.HtmlTree(html)
            self.assertFalse(tree.css('[data-ui-filter]'))
            self.assertFalse(tree.css('[data-ui-filter-status]'))
            self.assertIn('data-ui-draft="g/py:ver:status"', local)

    def test_partial_results_never_infer_a_pass_from_a_missing_check(self):
        def step(key, **fields):
            return {"id": key, "title": key, "command": "echo test", "run": True, **fields}
        steps = [step("pending"), step("unchecked", expect_stdout_contains="test", ran={"exit": 0, "output": "test"}),
                 step("slow", ran={"exit": "timeout", "output": "<script>bad</script>"}),
                 step("empty", ran={"exit": 0})]
        book = {"key": "t", "steps": steps, "record": False}
        block = {"books": [{"label": "<shell>", "runbook": book}]}
        html = runbooklib.runbook_html(block)
        self.assertEqual(html.count('data-ran="missing"'), 2)
        self.assertEqual(html.count('data-ran="pass"'), 1)
        self.assertEqual(html.count('data-ran="fail"'), 1)
        for value in ("⏱ timeout", "&lt;script&gt;bad&lt;/script&gt;", "&lt;shell&gt;", "出力なし"):
            self.assertIn(value, html)
        for value in ("<script>", "data-ui-filter", "ui-records-bar", "data-ui-status-tag"):
            self.assertNotIn(value, html)
        book["steps"] = [step("manual", run=False)]
        local = runbooklib.runbook_html(block)
        self.assertIn("echo test", local)
        self.assertNotIn("ui-results", local)
        self.assertNotIn("ui-reproduce", local)
        self.assertNotIn("data-ui-filter", local)
        self.assertIn("data-ui-filter", runbooklib.steps_html(book))

    def test_bad_runbooks_are_refused(self):
        book = self.page()["blocks"][0]["tabs"][1]["blocks"][0]["books"][0]
        step = book["runbook"]["steps"][0]
        for bad in ({"books": []}, {"books": [book] * 9}, {"books": [book, book]}, {"books": [{"label": "", "runbook": book["runbook"]}]},
                    {"books": [book], "id": "Bad"}, {"books": [{**book, "extra": 1}]},
                    {"books": [{**book, "runbook": {**book["runbook"], "steps": [{**step, "run": "yes"}]}}]},
                    {"books": [{**book, "runbook": {**book["runbook"], "steps": [{**step, "expect_stdout_contains": ""}]}}]},
                    {"books": [{**book, "runbook": {**book["runbook"], "steps": [{**step, "ran": {"exit": "0"}}]}}]}):
            with self.subTest(bad=list(bad)), self.assertRaises(ValueError):
                pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "G", "blocks": [{"type": "runbook", **bad}]})

    def test_cli_runs_the_steps_before_rendering(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "guide.page.json")
            path.write_text(json.dumps(self.page()), encoding="utf-8")
            done = cli_args.run_cli(ROOT / "pysaiyanweboo.py", "--page", str(path), "--run-steps", cwd=tmp)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("✅ exit 0", done.stdout)
            self.assertIn("🤖 ✅ 🐍 python · ver · exit 0", done.stderr)                 # 📜 the CI log says it too
            self.assertIn("🤖 ❌ 🐍 python · bad · exit 3", done.stderr)


class OperationsPageTests(unittest.TestCase):
    """page_heading(), download_json() and rows with a state: the Observatory and Component Ops parts that were left."""
    hostile = '"><script>alert(1)</script>&'

    def test_the_heading_escapes_and_links_chips(self):
        html = partslib.page_heading(self.hostile, eyebrow="OPS " + self.hostile, lead=self.hostile, chips=[self.hostile, ("親", "../"), ("GitHub", "https://github.com/x")],
                               stamp={"label": "確認日", "value": "2026.11.11", "note": "README\n未実施"}, level=2, id="ops-title")
        self.assertNotIn("<script>alert", html)
        self.assertIn('<h2 id="ops-title">&quot;&gt;&lt;script&gt;', html)
        self.assertIn('<p class="ui-eyebrow">OPS &quot;', html)
        self.assertIn('<a href="../">親</a><a href="https://github.com/x">GitHub</a>', html)
        self.assertIn('<aside class="ui-stamp"><small>確認日</small><b>2026.11.11</b><small>README\n未実施</small></aside>', html)
        self.assertEqual(partslib.page_heading("T"), '<header class="ui-heading"><div><h1>T</h1></div></header>')
        for bad in ({"chips": [("x", "javascript:alert(1)")]}, {"chips": [1]}, {"stamp": {"label": "x"}}, {"stamp": {"value": "v", "extra": "e"}}, {"level": 4}):
            with self.assertRaises(ValueError):
                partslib.page_heading("T", **bad)

    def test_the_data_travels_in_the_page_and_cannot_close_its_tag(self):
        import json
        data = {"repo": "</script><script>alert(1)</script>", "note": "<!-- x", "n": 3}
        html = partslib.download_json(data, id="audit-data", filename="audit-2026-11-12.json", label="↓ 監査データ")
        self.assertEqual(html.count("</script>"), 1)                                   # only the tag's own end
        self.assertNotIn("<!--", html)
        source = html[html.index(">") + 1:html.index("</script>")]
        self.assertEqual(json.loads(source), data)
        self.assertIn('data-ui-download="audit-2026-11-12.json" data-ui-download-source="#audit-data">↓ 監査データ</button>', html)
        for bad in ("audit.txt", "../a.json", "a b.json"):
            with self.assertRaises(ValueError):
                partslib.download_json(data, id="d", filename=bad)

    def test_rows_carry_a_state_for_the_state_filter(self):
        rows = [("a", "失敗"), ("b", "成功"), ("c", "—")]
        html = partslib.table(("repo", "CI"), rows, id="audit", row_statuses=("fail", "pass", None))
        self.assertIn('<tr data-status="fail"><td>a</td>', html)
        self.assertIn("<tr><td>c</td>", html)
        self.assertIn('<tr data-status="pass" class="ui-pass"><td>b</td>', partslib.table(("repo", "CI"), rows, row_statuses=("fail", "pass", None), row_classes=(None, "ui-pass", None)))
        self.assertEqual(partslib.table(("a",), [("x",)]), '<table class="ui-table"><thead><tr><th scope="col">a</th></tr></thead><tbody><tr><td>x</td></tr></tbody></table>')
        for bad in (("fail",), ("Fail", "pass", None), ("x y", None, None)):
            with self.assertRaises(ValueError):
                partslib.table(("repo", "CI"), rows, id="audit", row_statuses=bad)
        state = partslib.status_filter("audit", (("fail", "失敗"), ("pass", "成功")), id="ci", all_label="すべての CI")
        self.assertIn('data-ui-filter-status="#audit"', state)

    def test_a_showcase_section_has_an_eyebrow_links_and_a_stamp(self):
        spec = {"schema": showcaselib.SHOWCASE_SCHEMA, "id": "ops", "title": "Ops", "sections": [
            {"id": "a", "label": "A", "icon": "info", "heading": "判断へ", "eyebrow": "GUIDE", "links": [["← 親", "../"]], "stamp": {"value": "2026.11.11"}},
            {"id": "b", "label": "B", "icon": "info", "heading": "B", "lead": "plain"}]}
        html = showcaselib.showcase_html(spec)
        self.assertIn('<header class="ui-heading"><div><p class="ui-eyebrow">GUIDE</p><h2 id="ops-h-a">判断へ</h2>', html)
        self.assertIn('<h2 id="ops-h-b">B</h2><p class="ui-muted">plain</p>', html)        # a section without them renders as before
        with self.assertRaises(ValueError):
            showcaselib.showcase_validate({**spec, "sections": [{**spec["sections"][0], "links": [["x", "javascript:x"]]}, spec["sections"][1]]})


class FeatureListTests(unittest.TestCase):
    """🧩 add_features: the 🧩 機能一覧 tab starts with every CLI command and public name, read from the code (one tab)."""

    MODULE = (
        '"""Demo tool."""\n'
        "import argparse, sys\n"
        "from os.path import join\n"
        '__all__ = ["shout", "Box", "LIMIT", "join"]\n'
        "LIMIT = 3\n"
        "def shout(text):\n"
        '    """Return TEXT in capitals."""\n'
        "    return text.upper()\n"
        "class Box:\n"
        '    """A box."""\n'
        "def main(argv=None):\n"
        '    parser = argparse.ArgumentParser(prog="demo.py")\n'
        '    parser.add_argument("--quiet", action="store_true", help="say less")\n'
        '    sub = parser.add_subparsers(dest="command")\n'
        '    up = sub.add_parser("up", aliases=["u"], help="📣 shout")\n'
        '    up.add_argument("text")\n'
        '    up.add_argument("--style", choices=["a", "b"], default="a", help="style (default: %(default)s)")\n'
        '    sub.add_parser("plain")\n'
        "    args = parser.parse_args(argv)\n"
        '    open("ran.txt", "w").close()\n'
        "if __name__ == '__main__':\n"
        "    main()\n"
    )

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.spec = {"schema": "pswb-page/1", "title": "Guide", "blocks": [{"type": "tabs", "tabs": [
            {"label": "🎞 GIF デモ", "blocks": []}, {"label": "🧩 機能一覧", "blocks": [{"type": "text", "text": "hand-written"}]}]}]}

    def module(self, text, name="demo.py"):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def full_list(self, spec):
        tabs = spec["blocks"][0]["tabs"]
        self.assertEqual([t["label"] for t in tabs], ["🎞 GIF デモ", "🧩 機能一覧"])       # 🧩 one tab, no second list
        self.assertEqual(tabs[1]["blocks"][-1], {"type": "text", "text": "hand-written"})   # the highlights stay, below
        return tabs[1]["blocks"][:-1]

    def test_the_full_list_tops_the_hand_written_tab(self):
        out = guidelib.add_features(self.spec, self.module(self.MODULE))
        cli, api = self.full_list(out)
        self.assertEqual(cli["title"], "⌨️ demo.py · 全 2 コマンド")
        self.assertEqual(cli["blocks"][0]["rows"], [["（共通）", "⚙️ --quiet"], ["up", "📣 shout ⚙️ text --style {a,b}"], ["plain", ""]])
        self.assertEqual(api["title"], "🐍 demo.py · 全 4 個（__all__）")
        self.assertEqual(api["blocks"][0]["rows"], [["🔧 shout()", "Return TEXT in capitals."], ["🧱 Box", "A box."], ["📦 LIMIT", ""], ["↪️ join", ""]])
        self.assertFalse((self.dir / "ran.txt").exists(), "nothing after parse_args runs")
        self.assertEqual(self.spec["blocks"][0]["tabs"][1]["blocks"], [{"type": "text", "text": "hand-written"}], "the given spec is not changed")
        self.assertIn("全 2 コマンド", pagelib.page_document(out))

    def test_without_all_public_functions_and_classes_are_listed(self):
        out = guidelib.add_features(self.spec, self.module('def run():\n    """Go."""\ndef _hidden():\n    pass\nVALUE = 1\n'))
        (api,) = self.full_list(out)
        self.assertEqual((api["title"], api["blocks"][0]["rows"]), ("🐍 demo.py · 全 1 個（_ 以外の公開名）", [["🔧 run()", "Go."]]))

    def test_a_cli_without_subcommands_lists_its_options(self):
        text = 'import argparse\np = argparse.ArgumentParser(prog="one")\np.add_argument("--n", type=int, help="count")\np.parse_args()\n'
        (cli,) = self.full_list(guidelib.add_features(self.spec, self.module(text)))
        self.assertEqual((cli["title"], cli["blocks"][0]["rows"]), ("⌨️ demo.py · 全 1 オプション", [["--n N", "count"]]))

    def test_a_cli_that_cannot_start_or_hangs_still_gets_its_python_list(self):
        for text, timeout in (('import not_installed_anywhere\ndef f():\n    """F."""\n', 30),
                              ('import time\ndef f():\n    """F."""\ntime.sleep(60)\n', 1)):
            with self.subTest(text=text.split("\n")[0]):
                titles = [s["title"] for s in self.full_list(guidelib.add_features(self.spec, self.module(text), timeout=timeout))]
                self.assertEqual(titles, ["🐍 demo.py · 全 1 個（_ 以外の公開名）"])

    def test_a_page_without_a_hand_written_list_or_without_tabs_still_gets_it(self):
        spec = {**self.spec, "blocks": [{"type": "tabs", "tabs": [{"label": "🎞 GIF デモ", "blocks": []}]}]}
        tabs = guidelib.add_features(spec, self.module(self.MODULE))["blocks"][0]["tabs"]
        self.assertEqual([t["label"] for t in tabs], ["🎞 GIF デモ", "🧩 機能一覧"])
        flat = guidelib.add_features({"schema": "pswb-page/1", "title": "t", "blocks": []}, self.module(self.MODULE))
        self.assertEqual([b["title"] for b in flat["blocks"]],
                         ["🧩 機能一覧 · ⌨️ demo.py · 全 2 コマンド", "🧩 機能一覧 · 🐍 demo.py · 全 4 個（__all__）"])
        with self.assertRaises(ValueError):
            guidelib.add_features({"title": "no blocks"}, self.module(self.MODULE))

    def test_a_hand_written_list_that_names_everything_needs_no_full_list(self):
        covered = json.loads(json.dumps(self.spec))
        covered["blocks"][0]["tabs"][1]["blocks"].append(
            {"type": "text", "text": "up · plain · shout() · Box · LIMIT · join"})
        self.assertEqual(guidelib.add_features(covered, self.module(self.MODULE)), covered)
        covered["blocks"][0]["tabs"][1]["blocks"][-1]["text"] = "up · shout() · Box · LIMIT · join"       # plain is missing
        tabs = guidelib.add_features(covered, self.module(self.MODULE))["blocks"][0]["tabs"]
        self.assertEqual((len(tabs), tabs[1]["blocks"][0]["title"]), (2, "⌨️ demo.py · 全 2 コマンド"))

    def test_a_second_run_replaces_the_full_list(self):
        once = guidelib.add_features(self.spec, self.module(self.MODULE))
        self.module(self.MODULE.replace('"LIMIT", ', ''))
        twice = guidelib.add_features(once, self.dir / "demo.py")
        self.assertEqual(len(self.full_list(twice)), 2)
        self.assertEqual(self.full_list(twice)[1]["title"], "🐍 demo.py · 全 3 個（__all__）")

    def test_several_files_each_keep_their_own_sections(self):
        other = self.module('def helper():\n    """Help."""\n', name="tools.py")
        both = guidelib.add_features(guidelib.add_features(self.spec, self.module(self.MODULE)), other)
        self.assertEqual([s["title"] for s in self.full_list(both)],
                         ["⌨️ demo.py · 全 2 コマンド", "🐍 demo.py · 全 4 個（__all__）", "🐍 tools.py · 全 1 個（_ 以外の公開名）"])
        self.module(self.MODULE.replace('"LIMIT", ', ''))
        again = guidelib.add_features(both, self.dir / "demo.py")              # 🔁 demo.py's sections are replaced in place, tools.py's stay
        self.assertEqual([s["title"] for s in self.full_list(again)],
                         ["⌨️ demo.py · 全 2 コマンド", "🐍 demo.py · 全 3 個（__all__）", "🐍 tools.py · 全 1 個（_ 以外の公開名）"])
        flat = {"schema": "pswb-page/1", "title": "t", "blocks": []}
        flat = guidelib.add_features(guidelib.add_features(guidelib.add_features(flat, self.dir / "demo.py"), other), self.dir / "demo.py")
        self.assertEqual(len(flat["blocks"]), 3)

    def test_cli_keeps_modules_with_the_same_basename_separate(self):
        page = self.dir / "guide.json"
        page.write_text(json.dumps(self.spec), encoding="utf-8")
        for folder, feature in (("first", "one_marker"), ("second", "two_marker")):
            (self.dir / folder).mkdir()
            self.module(f"def {feature}(): pass\n", f"{folder}/tool.py")
        done = cli_args.run_cli(
            ROOT / "pysaiyanweboo.py", "--page", str(page),
            "--features", "first/tool.py", "--features", "second/tool.py",
            "--features", "./first/tool.py",
            python_options=("-S",), cwd=self.dir,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        for value in ("first/tool.py", "second/tool.py", "one_marker()", "two_marker()"):
            self.assertEqual(done.stdout.count(value), 1, value)

    def test_cli_flag(self):
        page = self.dir / "guide.page.json"
        page.write_text(json.dumps(self.spec), encoding="utf-8")
        done = cli_args.run_cli(ROOT / "pysaiyanweboo.py", "--page", str(page), "--features", str(self.module(self.MODULE)),
                                python_options=("-S",))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("⌨️ demo.py · 全 2 コマンド", done.stdout)
        self.assertIn("🔧 shout()", done.stdout)


    def test_config_covers_cli_variants_flags_aliases_and_static_api(self):
        main = self.module(
            'import argparse, sys\nfrom types import SimpleNamespace\n'
            'def exported(): pass\n'
            'tools = SimpleNamespace(run=exported)\n'
            'parser = argparse.ArgumentParser()\n'
            'if sys.argv[1:] == ["extra"]:\n'
            '    sub = parser.add_subparsers()\n'
            '    child = sub.add_parser("extra", aliases=["ex"])\n'
            '    child.add_argument("-n", "--number")\n'
            'else:\n'
            '    parser.add_argument("--base")\n'
            'parser.parse_intermixed_args() if not sys.argv[1:] else parser.parse_args()\n'
            'raise AssertionError("command body executed")\n'
        )
        library = self.module(
            'import documented_dependency_not_installed\n'
            '__all__ = ["public"]\n'
            'def public(): pass\n', name="library.py",
        )
        with contextlib.chdir(self.dir):
            sections = guidelib._feature_config_sections([
                {"source": main.name, "cli": [[], ["extra"]], "namespaces": True},
                {"source": library.name},
            ])
        self.assertEqual([s["title"] for s in sections], [
            "⌨️ demo.py · 全 1 オプション",
            "⌨️ demo.py extra · 全 1 コマンド",
            "🐍 Python · demo.py · 全 3 個（_ 以外の公開名）",
            "🐍 Python · library.py · 全 1 個（__all__）",
        ])
        self.assertEqual(sections[0]["blocks"][0]["rows"], [["--base BASE", ""]])
        [[command, description]] = sections[1]["blocks"][0]["rows"]
        self.assertEqual(command, "extra")
        self.assertIn("別名: ex", description)
        self.assertIn("-n", description)
        self.assertIn("--number", description)
        self.assertIn(["🔧 tools.run()", ""], sections[2]["blocks"][0]["rows"])
        self.assertEqual(sections[3]["blocks"][0]["rows"], [["🔧 public()", ""]])

    def test_configured_full_lists_sit_beside_the_hand_written_sections(self):
        """🧩 guide_site's features_config adds the full lists to 🧩 and keeps the sections written by hand, 📥 取得 · ▶️ 実行 first;
        building again puts the lists where they were, once."""
        module = self.module(self.MODULE)
        hand = lambda title: {"type": "section", "title": title, "blocks": [{"type": "text", "text": f"{title} hand"}]}
        spec = {**self.spec, "blocks": [{"type": "tabs", "id": "guide", "tabs": [
            {"label": "🧩 機能一覧", "blocks": [hand("📄 ほか"), hand("▶️ 実行"), hand("📥 取得")]}]}]}
        page, config = self.dir / "guide.page.json", self.dir / "guide.features.json"
        page.write_text(json.dumps(spec), encoding="utf-8")
        config.write_text(json.dumps([{"source": module.name, "cli": [[]]}]), encoding="utf-8")
        with contextlib.chdir(self.dir):
            guidelib.guide_site(page, self.dir / "site", root=self.dir, features_config=config)
        built = (self.dir / "site/index.html").read_text(encoding="utf-8")
        heads = re.findall(r'<section class="ui-panel"><h2>([^<]+)</h2>', built)
        self.assertEqual(heads[:2], ["📥 取得", "▶️ 実行"])
        self.assertEqual([h for h in heads if h.startswith("⌨️")], ["⌨️ demo.py · 全 2 コマンド"])
        self.assertIn("📄 ほか", heads)
        # 📜 The same page and config written in TOON build the same guide; JSON files read exactly as before.
        import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
        from ironlib.json_structure import dump_toon
        toon_page, toon_config = self.dir / "guide.page.toon", self.dir / "guide.features.toon"
        toon_page.write_text(dump_toon(spec), encoding="utf-8")
        toon_config.write_text(dump_toon([{"source": module.name, "cli": [[]]}]), encoding="utf-8")
        with contextlib.chdir(self.dir):
            guidelib.guide_site(toon_page, self.dir / "site-toon", root=self.dir, features_config=toon_config)
        self.assertEqual((self.dir / "site-toon/index.html").read_text(encoding="utf-8").replace("guide.features.toon", "guide.features.json"), built)
        plain, plain_toon = self.dir / "plain.page.json", self.dir / "plain.page.toon"
        plain.write_text(json.dumps(self.spec), encoding="utf-8")
        plain_toon.write_text(dump_toon(self.spec), encoding="utf-8")
        printed = [cli_args.run_cli(ROOT / "pysaiyanweboo.py", "--page", str(pg), "--features-config", str(cf),
                                    python_options=("-S",), cwd=self.dir) for pg, cf in ((plain, config), (plain_toon, toon_config))]
        self.assertEqual([done.returncode for done in printed], [0, 0], [done.stderr for done in printed])
        same = lambda text: re.sub(r"ui-tabs-[0-9a-f]{8}", "ui-tabs-*", text.replace("guide.features.toon", "guide.features.json"))
        self.assertEqual(same(printed[1].stdout), same(printed[0].stdout))     # the tabs id hashes the config's file name
        broken = self.dir / "broken.page.toon"
        broken.write_text("blocks[2]:\n  - a\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            guidelib._spec_file(broken)
        twice = guidelib._put_features(guidelib._put_features(spec, [{"type": "section", "title": "⌨️ x", "blocks": []}], source_key="f.json"),
                                 [{"type": "section", "title": "⌨️ y", "blocks": []}], source_key="f.json")
        self.assertEqual([b["title"] for b in twice["blocks"][0]["tabs"][0]["blocks"]], ["⌨️ y", "📄 ほか", "▶️ 実行", "📥 取得"])

    def test_configured_cli_failure_fails_rendering_even_with_a_public_api(self):
        page = self.dir / "guide.page.json"
        page.write_text(json.dumps(self.spec), encoding="utf-8")
        for text, reason in (
            ("import documented_dependency_not_installed\ndef still_public(): pass\n", "ModuleNotFoundError"),
            ("def still_public(): pass\n", "no argparse parser captured"),
        ):
            with self.subTest(reason=reason):
                module = self.module(text)
                config = self.dir / "features.json"
                config.write_text(json.dumps([{"source": module.name, "cli": [[]]}]), encoding="utf-8")
                done = cli_args.run_cli(
                    ROOT / "pysaiyanweboo.py", "--page", str(page),
                    "--features-config", str(config),
                    python_options=("-S",), cwd=self.dir,
                )
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(f"feature CLI extraction failed for {module.name}", done.stderr)
                self.assertIn(reason, done.stderr)
                self.assertEqual(done.stdout, "")

if __name__ == "__main__":
    unittest.main()


PYLAB = {"sources": "../media/flow/python.json", "module": "flow_lab", "pyodide": "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/full/",
         "renderer": "../vendor/plotly.js"}


def test_pylab_is_one_component_its_config_says_what_to_run():
    """🐍 One desk for every Python lab: the config (data, ``<`` escaped) names the module, its sources and Pyodide; the buttons follow ``actions``."""
    presets = [{"label": "💧 水", "text": "<urn:x> </script> ."}, {"label": "🧠 概念", "text": "ex:a ex:b ex:c ."}]
    parts = componentslib.component_parts("pylab", presets=presets, accept=".ttl,text/turtle", **PYLAB)
    page = componentslib.component_document("pylab", presets=presets, accept=".ttl,text/turtle", **PYLAB)
    assert parts["html"] in page and parts["js"] in page and "<title>🐍 Python の実験台</title>" in page and parts["css"] == sourceslib.css_source("pylab.css")
    assert "export function workerClient" in parts["js"] and "export function bindPylab" in parts["js"]
    assert "bindPylab(root, {pythonRoom, startTask});" in parts["js"] and "PYLAB_ROOM" not in parts["js"]   # 🐍 the shared room and cancellation
    assert "input.min = min" in parts["js"] and "input.max = max" in parts["js"] and "reportValidity()" in parts["js"]   # 🎚 a knob's range
    raw = re.search(r'<script type="application/json" data-pylab-config>(.*?)</script>', parts["html"], re.S).group(1)
    assert "</script> ." not in raw and json.loads(raw) == {**PYLAB, "renderer_options": {}, "presets": presets, "interval": 1000}
    assert 'aria-busy="true"' in parts["html"] and 'accept=".ttl,text/turtle"' in parts["html"] and ' id="' not in parts["html"]
    for action in ("run", "step", "reset", "pick", "stimulate", "dims", "load"):
        assert f"data-pylab-{action} disabled" in parts["html"].replace(' aria-pressed="false"', "")   # ⏳ until the module answered
    lean = pylab.pylab_html(actions=("step", "reset"), **PYLAB)
    assert "data-pylab-step" in lean and "data-pylab-run" not in lean and "data-pylab-seed" not in lean and "data-pylab-preset" not in lean
    idle = pylab.pylab_html(**{**PYLAB, "sources": ""})
    assert 'aria-busy="false"' in idle and "⏸" in idle and "<h2>🐍 Python の実験台</h2>" in idle
    assert "<h2" not in pylab.pylab_html(title="", **PYLAB)                                     # the page around it names the lab
    for bad in ({"module": "flow-lab"}, {"pyodide": "http://x.test/py/"}, {"pyodide": "https://x.test/py"}, {"sources": "javascript:1"},
                {"actions": ("run", "run")}, {"actions": ("fly",)}, {"interval_ms": 50}, {"presets": [{"label": "", "text": "x"}]},
                {"presets": [{"label": "a"}]}, {"renderer": "javascript:1"}, {"renderer_options": []},
                {"renderer_options": {"invalid": float("nan")}}):
        with pytest.raises(ValueError):
            pylab.pylab_html(**{**PYLAB, **bad})


def test_pylab_draws_its_displays_and_knobs_on_one_grid():
    """📊 🎛 pylab: the displays (one per item that says what it holds) and the knobs (one per coefficient) are one grid of equal cells."""
    html = pylab.pylab_html(**PYLAB)
    assert '<div class="ui-pylab-grid" data-pylab-gauges aria-label="📊"></div><div class="ui-pylab-grid" data-pylab-knobs aria-label="🎛"></div>' in html
    css, js = sourceslib.css_source("pylab.css"), sourceslib.js_source("pylab.js")
    assert "grid-template-columns:repeat(auto-fill,minmax(144px,1fr))" in css and ".ui-pylab-grid:empty{display:none}" in css
    assert 'v.items.filter(row => row.length > 2)' in js and '"📊 " + label' in js


def test_pylab_can_import_its_worker_client():
    args = {"sources": "python.json", "module": "lab", "pyodide": "https://cdn.jsdelivr.net/pyodide/", "renderer": "./renderer.mjs"}
    inline = componentslib.component_parts("pylab", **args)
    hosted = componentslib.component_parts("pylab", module_base="./vendor/ui", **args)
    assert hosted["html"] == inline["html"]
    assert hosted["css"] == inline["css"]
    assert inline["js"].startswith(sourceslib.js_source("async-task.js"))
    assert hosted["js"] == ('import {pythonRoom, startTask} from "./vendor/ui/js/async-task.js";\n'
                            + inline["js"][len(sourceslib.js_source("async-task.js")):])
    assert componentslib.component_parts("coordinates", module_base="./vendor/ui") == componentslib.component_parts("coordinates")


def test_pylab_module_loads_and_reads_a_traceback_in_node():
    if not node26():
        pytest.skip("Node 26+ not available")
    node_js("""
import assert from "node:assert/strict";
import {PYTHON_ROOM} from "./js/async-task.js";
import {pylabError, bindPylab} from "./js/pylab.js";
new Function(PYTHON_ROOM);                                         // the shared room's source parses as it is sent
assert.equal(typeof bindPylab, "function");
assert.equal(pylabError(new Error("Traceback (most recent call last):\\n  File x\\nValueError: TTL: 未定義の接頭辞 ex:\\n")), "⚠️ ValueError: TTL: 未定義の接頭辞 ex:");
assert.equal(pylabError("plain"), "⚠️ plain");
""")


def test_facet_filters_name_their_target_key_and_values():
    select = partslib.facet_filter("queue", "repo", ["Ironmate", ("PySaiyanWeBoo", "PSWB")], id="f-repo", label="📦")
    assert 'data-ui-filter-facet="#queue" data-ui-facet="repo"' in select and '<option value="PySaiyanWeBoo">PSWB</option>' in select
    toggle = partslib.facet_toggle("queue", "now", id="f-now", label="🕰️", off="now")
    assert 'type="checkbox"' in toggle and 'value="" data-ui-facet-off="now"' in toggle
    assert partslib.facet_value(["CI失敗", "競合"]) == "CI失敗|競合" and partslib.facet_value(['"<x>']) == "&quot;&lt;x&gt;"
    for bad in (lambda: partslib.facet_value(["a|b"]), lambda: partslib.facet_filter("q", "Repo", [], id="x", label="x"), lambda: partslib.facet_toggle("q", "", id="x", label="x", off="a")):
        with pytest.raises(ValueError):
            bad()


def test_table_rows_carry_facets_and_badges_their_status():
    html = partslib.table(("a",), [("x",), ("y",)], row_statuses=("todo", None), row_facets=({"repo": ["Ironmate"], "risk": ["CI失敗", "競合"]}, {}))
    assert '<tr data-status="todo" data-facet-repo="Ironmate" data-facet-risk="CI失敗|競合"><td>x</td>' in html and "<tr><td>y</td>" in html
    assert 'data-facet-repo' in partslib.table(("a",), [("x",)], id="t", row_facets=({"repo": ["r"]},))
    assert partslib.badge("失敗", status="fail") == '<span class="ui-tag ui-fail">失敗</span>' and partslib.badge("<b>") == '<span class="ui-tag">&lt;b&gt;</span>'
    for bad in (lambda: partslib.table(("a",), [("x",)], row_facets=()), lambda: partslib.table(("a",), [("x",)], row_facets=({"Bad": ["v"]},)),
                lambda: partslib.badge("x", status="warn")):
        with pytest.raises(ValueError):
            bad()

def test_count_badge_puts_the_count_on_the_icon_and_says_how_many():
    """🔔 count_badge_html (#269 投稿 2-13): the count as given (never rounded or capped); the accessible name is the label plus the count."""
    assert partslib.count_badge_html("🔔", 3, label="通知") == (
        '<span class="ui-count-badge"><span class="ui-count-badge-icon" aria-hidden="true">🔔</span>'
        '<span class="ui-visually-hidden">通知、3件</span>'
        '<span class="ui-count-badge-count" aria-hidden="true">3</span></span>')
    hostile = partslib.count_badge_html("<b>", 0, label='"<x>"', id="news")
    assert hostile.startswith('<span class="ui-count-badge" id="news">')
    assert 'aria-hidden="true">&lt;b&gt;</span>' in hostile
    assert '<span class="ui-visually-hidden">&quot;&lt;x&gt;&quot;、0件</span>' in hostile
    assert '<span class="ui-count-badge-count" aria-hidden="true">0</span>' in hostile
    assert partslib.count_badge_html("📬", 1000, label="メール").count(">1000<") == 1          # not capped at 99+
    assert partslib.count_badge_html("🔔", 3, label="Alerts", name="{label}, {count}") == (
        '<span class="ui-count-badge"><span class="ui-count-badge-icon" aria-hidden="true">🔔</span>'
        '<span class="ui-visually-hidden">Alerts, 3</span>'
        '<span class="ui-count-badge-count" aria-hidden="true">3</span></span>')
    assert "<b>" not in partslib.count_badge_html("🔔", 1, label="x", name="<b>{label}、{count}件</b>")
    for args, kwargs in ((("🔔", -1), {"label": "x"}), (("🔔", True), {"label": "x"}), (("🔔", 1.5), {"label": "x"}),
                         (("🔔", 0), {"label": ""}), ((" ", 0), {"label": "x"}), (("🔔", 0), {"label": "x", "id": "a b"}),
                         (("", 0), {"label": "x"}), (("🔔", 0), {"label": 1}),
                         (("🔔", 0), {"label": "x", "name": ""}), (("🔔", 0), {"label": "x", "name": "{label}"}),
                         (("🔔", 0), {"label": "x", "name": "{count}件"}), (("🔔", 0), {"label": "x", "name": 1})):
        with pytest.raises(ValueError):
            partslib.count_badge_html(*args, **kwargs)
    sheet = sourceslib.css_source("count-badge.css")
    assert sheet in sourceslib.bundled_css() and "#" not in sheet.replace("#{", "") and "animation" not in sheet and "transition" not in sheet
    assert "clip-path:inset(50%)" in sourceslib.css_source("shared.css") and "min-width:44px;min-height:44px" in sheet   # 🙈 the spoken name: the shared sheet hides it
    assert componentslib.COMPONENTS["count-badge"] == {"html": "count_badge_html", "css": ("shared.css", "count-badge.css"), "js": ()}

def test_revision_strikes_the_old_value_and_says_old_and_new():
    """✏️ revision_html (#269 投稿 3-17): a del and an ins, with visually hidden labels so a screen reader tells old from new."""
    assert partslib.revision_html("100", "120") == (
        '<span class="ui-revision"><del><span class="ui-visually-hidden">旧: </span>100</del>'
        ' <ins><span class="ui-visually-hidden">新: </span>120</ins></span>')
    hostile = partslib.revision_html("<b>10</b>", "20 &", old_label='"<old>"', new_label="<new>", id="price")
    assert hostile == (
        '<span class="ui-revision" id="price"><del><span class="ui-visually-hidden">&quot;&lt;old&gt;&quot;: </span>&lt;b&gt;10&lt;/b&gt;</del>'
        ' <ins><span class="ui-visually-hidden">&lt;new&gt;: </span>20 &amp;</ins></span>')
    assert partslib.revision_html("", "1") == (
        '<span class="ui-revision"><del><span class="ui-visually-hidden">旧: </span></del>'
        ' <ins><span class="ui-visually-hidden">新: </span>1</ins></span>')
    with pytest.raises(ValueError):
        partslib.revision_html(1, "2")
    with pytest.raises(ValueError):
        partslib.revision_html("1", None)
    with pytest.raises(ValueError):
        partslib.revision_html("1", "2", old_label="")
    with pytest.raises(ValueError):
        partslib.revision_html("1", "2", new_label=" ")
    with pytest.raises(ValueError):
        partslib.revision_html("1", "2", id="a b")
    sheet = sourceslib.css_source("revision.css")
    assert sheet in sourceslib.bundled_css() and "#" not in sheet.replace("#{", "") and "animation" not in sheet and "transition" not in sheet
    assert "line-through" in sheet and "clip-path:inset(50%)" in sourceslib.css_source("shared.css")
    assert componentslib.COMPONENTS["revision"] == {"html": "revision_html", "css": ("shared.css", "revision.css"), "js": ()}


def test_tool_screen_patterns_compose_existing_parts_without_motion():
    """🖥 Twelve named internal-tool layouts from existing parts (no animation, no plotting engine)."""
    assert toolslib.tool_screen_patterns() == (
        "kanban", "gantt", "calendar", "timeline", "master-detail", "inline-table",
        "inbox", "wizard", "dashboard", "facets", "bulk", "history",
    )
    ex = sitelib.example_data("tool-screens")
    assert ex["schema"] == "pswb-tool-screens/1" and ex["patterns"] == list(toolslib.TOOL_SCREEN_PATTERNS)
    kanban = toolslib.kanban_html(ex["kanban"]["columns"])
    assert 'data-ui-tool-screen="kanban"' in kanban and 'data-status="doing"' in kanban and "A社LP" in kanban
    gantt = toolslib.gantt_html(ex["gantt"]["rows"], start=ex["gantt"]["start"], end=ex["gantt"]["end"], ticks=ex["gantt"]["ticks"])
    assert 'data-ui-tool-screen="gantt"' in gantt and "ui-gantt-bar" in gantt and "grid-column:" in gantt
    cal = toolslib.calendar_month_html(ex["calendar"]["year"], ex["calendar"]["month"], ex["calendar"]["events"])
    assert 'data-ui-tool-screen="calendar"' in cal and "datetime=\"2026-12-16\"" in cal
    timeline = toolslib.activity_timeline_html(ex["timeline"]["entries"])
    assert 'data-ui-tool-screen="timeline"' in timeline and "初稿を提出した" in timeline
    master = toolslib.master_detail_html(ex["master-detail"]["items"], id="mdDemo")
    assert 'data-ui-tool-screen="master-detail"' in master and ":has(#mdDemo-" in master and "data-ui-md-for=" in master
    inbox = toolslib.inbox_html(ex["inbox"]["items"])
    assert 'data-ui-inbox-act="approve"' in inbox and 'data-ui-inbox-act="reject"' in inbox
    wizard = toolslib.wizard_html(ex["wizard"]["steps"], id="wizDemo")
    assert 'data-ui-tool-screen="wizard"' in wizard and 'data-ui-wizard-step="1"' in wizard
    dash = toolslib.dashboard_html(ex["dashboard"]["stats"])
    assert 'data-ui-tool-screen="dashboard"' in dash and "ui-stat-value" in dash
    bulk = toolslib.bulk_html(ex["bulk"]["headers"], ex["bulk"]["rows"], id="bulkDemo")
    assert 'data-ui-tool-screen="bulk"' in bulk and "ui-bulk-check" in bulk and ":has(.ui-bulk-check:checked)" in sourceslib.css_source("tool-screens.css")
    history = toolslib.history_html(ex["history"]["entries"])
    assert 'data-ui-tool-screen="history"' in history and "ui-revision" in history and "12/16" in history
    facets = toolslib.facet_checks("rows", "status", [("doing", "進行中", 2), ("todo", "未着手", 1)], id="fc", label="状態")
    assert 'data-ui-tool-screen="facets"' in facets and 'data-ui-facet="status"' in facets and "(2)" in facets
    inline = toolslib.inline_table_html(
        ["案件", "担当"],
        [["A社LP", {"draft": "a:owner", "label": "担当", "value": "tanaka",
                    "options": [("tanaka", "田中"), ("sato", "佐藤")]}]],
        id="itDemo",
    )
    assert 'data-ui-tool-screen="inline-table"' in inline and 'data-ui-draft="a:owner"' in inline
    assert toolslib.tool_screen_html("kanban", ex["kanban"]) == kanban
    frag = pagelib.page_fragment([{"type": "tool-screen", "pattern": "dashboard", "stats": [["進行中", 2]]}])
    assert 'data-ui-tool-screen="dashboard"' in frag
    assert ".ui-kanban" in pagelib.page_fragment_css(kanban)
    sheet = sourceslib.css_source("tool-screens.css")
    assert sheet in sourceslib.bundled_css() and "animation" not in sheet and "transition" not in sheet
    assert "filterItems" in sourceslib.js_source("records.js") and "Array.isArray(v)" in sourceslib.js_source("records.js")
    for bad in (
        lambda: toolslib.tool_screen_html("nope", {}),
        lambda: toolslib.kanban_html([]),
        lambda: toolslib.gantt_html([], start="2026-12-01", end="2026-12-02"),
        lambda: toolslib.gantt_html([{"id": "a", "title": "x", "start": "2026-11-01", "end": "2026-12-02"}],
                              start="2026-12-01", end="2026-12-31"),
        lambda: toolslib.calendar_month_html(2026, 13),
        lambda: toolslib.master_detail_html([], id="x"),
        lambda: toolslib.wizard_html([{"title": "only", "html": ""}], id="w"),
        lambda: toolslib.bulk_html(["a"], [{"id": "1", "cells": ["x", "y"]}], id="b"),
        lambda: toolslib.history_html([{"id": "1", "when": "x", "who": "y", "field": "z"}]),
        lambda: toolslib.facet_checks("t", "Bad", ["a"], id="f", label="x"),
    ):
        with pytest.raises(ValueError):
            bad()
    assert componentslib.COMPONENTS["kanban"]["html"] == "kanban_html"
    assert componentslib.COMPONENTS["tool-screen"]["html"] == "tool_screen_html"



def test_tool_screen_kanban_composition_has_no_document_global_status_ids():
    # Identical local status tokens are valid in independent boards. The
    # optional outer ID may be omitted; neither board owns a global status ID.
    for ids in ((None, None), ("firstBoard", "secondBoard")):
        fragments = [
            toolslib.kanban_html([{"id": "todo", "title": title, "items": []}], id=identity)
            for title, identity in zip(('案件 A & <確認>', '案件 B "確認"'), ids)
        ]
        tree = blueprobe.HtmlTree("".join(fragments))
        observed_ids = [node.attributes["id"] for node in tree.css("[id]")]
        assert observed_ids == [identity for identity in ids if identity is not None]
        columns = tree.css("section.ui-kanban-col")
        assert [node.attributes["aria-label"] for node in columns] == [
            '案件 A & <確認> (0)', '案件 B "確認" (0)',
        ]
        assert all(node.attributes["data-status"] == "todo" for node in columns)
        assert all("aria-labelledby" not in node.attributes for node in columns)


def test_gantt_bars_use_inclusive_days_and_stay_inside_the_track():
    """gantt_html: start/end are inclusive calendar days; same-day and last-day bars terminate at the correct grid lines."""
    import re
    html = toolslib.gantt_html([
        {"id": "first", "title": "初日", "start": "2026-12-01", "end": "2026-12-01"},
        {"id": "last", "title": "最終日", "start": "2026-12-31", "end": "2026-12-31"},
        {"id": "span", "title": "全期間", "start": "2026-12-01", "end": "2026-12-31"},
    ], start="2026-12-01", end="2026-12-31")
    assert '--ui-gantt-days:31' in html
    assert re.findall(r'grid-column:(\d+)/(\d+)', html) == [("1", "2"), ("31", "32"), ("1", "32")]
    assert "left:" not in html and "width:" not in html
    one = toolslib.gantt_html([{"id": "d", "title": "一日", "start": "2026-06-15", "end": "2026-06-15"}],
                        start="2026-06-15", end="2026-06-15")
    assert '--ui-gantt-days:1' in one and 'grid-column:1/2' in one
    # 160 days: the previous four-significant-digit percentages summed to 100.01%.
    long = toolslib.gantt_html([{"id": "edge", "title": "終端", "start": "2026-02-19", "end": "2026-06-09"}],
                         start="2026-01-01", end="2026-06-09")
    assert '--ui-gantt-days:160' in long and 'grid-column:50/161' in long
    leap = toolslib.gantt_html([{"id": "edge", "title": "閏年", "start": "2028-12-31", "end": "2028-12-31"}],
                         start="2028-01-01", end="2028-12-31")
    assert '--ui-gantt-days:366' in leap and 'grid-column:366/367' in leap
    sheet = sourceslib.css_source("tool-screens.css")
    assert "repeat(var(--ui-gantt-days),minmax(0,1fr))" in sheet
    with pytest.raises(ValueError, match="inclusive"):
        toolslib.gantt_html([{"id": "x", "title": "x", "start": "2026-01-01", "end": "2027-01-02"}],
                      start="2026-01-01", end="2027-01-02")
    with pytest.raises(ValueError, match="on or after"):
        toolslib.gantt_html([{"id": "x", "title": "x", "start": "2026-12-02", "end": "2026-12-02"}],
                      start="2026-12-02", end="2026-12-01")


def _journal_block(**extra):
    return {"id": "lab", "title": "🧾 記録", "fields": [
        {"name": "date", "label": "📅", "kind": "datetime", "required": True},
        {"name": "type", "label": "🏷️", "kind": "choice", "options": ["測定", "回帰"], "required": True, "facet": True},
        {"name": "state", "label": "📍", "kind": "state"}, {"name": "exec", "label": "▶️", "kind": "choice", "options": ["未実行", "完了"]},
        {"name": "title", "label": "📝", "kind": "text", "required": True, "wide": True}, {"name": "model", "label": "🤖", "kind": "text"},
        {"name": "mode", "label": "🔀", "kind": "choice", "options": ["無効", "有効"]},
        {"name": "correct", "label": "✅", "kind": "count", "when": {"field": "exec", "value": "完了"}}, {"name": "judged", "label": "⚖️", "kind": "count"},
        {"name": "detail", "label": "🗒️", "kind": "note"}, {"name": "url", "label": "証跡", "kind": "link"}],
        "ratios": [{"label": "🎯", "of": "correct", "per": "judged"}], "pairs": {"by": ["model"], "split": "mode", "columns": ["無効", "有効"], "ratio": "🎯"},
        "entries": [{"id": "s1", "date": "2026-11-14T10:28", "type": "測定", "title": "seed </script>", "exec": "完了", "model": "m", "mode": "有効", "correct": 3, "judged": 4}],
        **extra}


def test_journal_entry_agrees_with_journal_js():
    spec = journal.journal_spec(_journal_block())
    base = {"id": "a", "date": "2026-11-29T09:00", "type": "測定", "title": "x"}
    cases = [base, {**base, "id": "a b"}, {**base, "date": "2026-02-30T09:00"}, {**base, "date": "1899-12-31T09:00"}, {**base, "date": "2026-11-29T24:00"},
             {**base, "type": "その他"}, {**base, "title": "  "}, {**base, "state": "nope"}, {**base, "correct": "3", "judged": "4"},
             {**base, "exec": "完了", "correct": "5", "judged": "4"}, {**base, "exec": "完了", "correct": "3"}, {**base, "exec": "完了", "correct": "-1", "judged": "4"},
             {**base, "exec": "完了", "correct": 3, "judged": 9007199254740992}, {**base, "url": "javascript:alert(1)"}, {**base, "url": "https://exa mple.com"},
             {**base, "url": "https://github.com/x"}, {**base, "title": "😀" * 501}, {**base, "title": "😀" * 500}, {**base, "title": True}, {**base, "judged": 4.5}, [], None]

    def check(entry):
        try:
            return {"ok": journal.journal_entry(spec, entry)}
        except ValueError as error:
            return {"error": str(error)}
    expected = [check(c) for c in cases]
    assert [e.get("error", "ok") for e in expected[:10]] == ["ok", "🆔 記録IDが不正", *["📅：日時は YYYY-MM-DDTHH:MM"] * 3, "🏷️：選択肢にない", "📝：必須",
                                                              "📍：状態が不正", "✅：▶️が「完了」のときだけ", "🎯：✅ ≤ ⚖️"]
    assert expected[0]["ok"]["state"] == "todo" and expected[17].get("ok") and expected[16]["error"] == "📝：長すぎる"   # 500 emoji are 1000 UTF-16 units
    if not node26():
        pytest.skip("Node 26+ not available")
    script = ('import {checkEntry} from "./js/journal.js";const d=JSON.parse(process.argv[2]);'
              'console.log(JSON.stringify(d.cases.map(c=>{try{return{ok:checkEntry(d.spec,c)}}catch(e){return{error:e.message}}})))')
    assert json.loads(node_js(script, json.dumps({"spec": spec, "cases": cases})).stdout) == expected


def test_journal_spec_is_checked_and_the_page_brings_its_script():
    for bad in ({"id": "Lab"}, {"fields": []}, {"fields": [{"name": "date", "label": "📅", "kind": "datetime"}]},
                {"ratios": [{"label": "x", "of": "title", "per": "judged"}]}, {"pairs": {"by": ["detail"], "split": "mode", "columns": ["無効", "有効"], "ratio": "🎯"}},
                {"entries": [{"id": "s1", "date": "2026-11-14T10:28", "type": "測定", "title": "a"}] * 2}, {"file": "../x.json"}, {"extra": 1}):
        with pytest.raises(ValueError):
            journal.journal_spec(_journal_block(**bad))
    html = journal.journal_html(_journal_block(fields=_journal_block()["fields"] + [{"name": "evil", "label": '<b>"x"</b>', "kind": "choice", "options": ['<i>"o"</i>']}]))
    assert "<b>" not in html and "<i>" not in html and "&lt;b&gt;&quot;x&quot;&lt;/b&gt;" in html
    assert "seed \\u003c/script>" in html and html.count("</script>") == 1          # the page's own entries cannot close the data
    page = pagelib.page_document({"schema": "pswb-page/1", "title": "🧾", "blocks": [dict(_journal_block(), type="journal")]})
    assert "export function bindJournal" in page and ".ui-journal-form{" in page and 'data-ui-journal="lab"' in page
    assert "export function bindJournal" in componentslib.component_parts("journal", _journal_block())["js"]



def test_artifact_io_can_disable_page_snapshots_and_declare_native_rows():
    spell = {"scope": "demo", "keys": ["settings"]}
    native = {"label": "Base64", "key": "base64", "native": True}
    own = {"page_formats": [], "open": [{"label": "Clipboard", "key": "clipboard", "native": True}],
           "save": [native]}
    page = chromelib.chrome_rows_script(own)
    hosted = chromelib.chrome_hosting({"spell": spell}, page)
    assert hosted["page_formats"] == [] and hosted["save"] == [native]
    html = chromelib.chrome_html(hosted)
    assert 'data-page-formats=""' in html and "data-save-load" not in html
    assert not re.findall(r'data-save="[a-z]+"', html)
    assert 'data-chrome-action="base64" data-chrome-native' in html and 'data-chrome-action="clipboard" data-chrome-native' in html
    assert "data-spell-config" in html  # settings recovery is still separate
    spec = chromelib.chrome_hosting({"page_formats": [], "spell": spell}, views={"image": page, "document": chromelib.chrome_rows_script({"page_formats": ["markdown"]})})
    assert spec["views"]["image"]["page_formats"] == [] and spec["views"]["document"]["page_formats"] == ["markdown"]
    assert re.findall(r'data-save="([a-z]+)"', chromelib.chrome_html(spec)) == ["markdown"]
    for bad in (["exe"], ["json", "json"], "json", [False]):
        with pytest.raises(ValueError, match="page_formats"):
            chromelib.chrome_validate({"page_formats": bad})
    with pytest.raises(ValueError, match="native"):
        chromelib.chrome_validate({"save": [{"label": "bad", "key": "bad", "native": False}]})



def test_grouped_views_reuse_existing_hashes_and_tab_renderer():
    entries = [{"source": f"tools/#{name}", "document": f"<main>{name}</main>", "title": title}
               for name, title in (("document", "文書"), ("convert", "変換"), ("image", "画像"), ("gif", "GIF"), ("map", "地図"))]
    groups = [("document", "convert"), ("image", "gif")]
    part = componentslib.component_parts("views", entries, groups=groups,
                              home={"entry_titles": {"document": "文書 & 作成", "image": "画像工房"}})
    markup = part["html"]
    home = markup.split('class="ui-view-index">', 1)[1].split('</ul>', 1)[0]
    assert re.findall(r'<a href="#([^"]+)">([^<]+)</a>', home) == [
        ("document", "文書 &amp; 作成"), ("image", "画像工房"), ("map", "地図")]
    assert 'data-title="文書"' in markup and 'data-title="変換"' in markup
    default_home = viewslib.views_html(entries, groups=groups).split('class="ui-view-index">', 1)[1].split('</ul>', 1)[0]
    assert re.findall(r'<a href="#([^"]+)">', default_home) == ["document", "image", "map"]
    for bad in ({"convert": "子"}, {"missing": "無"}, {"map": " "}, {"map": None}, ["文書"]):
        with pytest.raises(ValueError, match="entry_titles"):
            viewslib.views_html(entries, groups=groups, home={"entry_titles": bad})
    assert re.findall(r'data-ui-view-group="([^"]+)" hidden', markup) == ["document", "image"]
    for group in groups:
        for name in group:
            assert markup.count(f'data-ui-nav="{name}"') == 1
            assert markup.count(f'id="{name}" data-ui-view') == 1
    assert 'data-ui-nav="map"' not in markup and 'data-ui-view-group="map"' not in markup
    assert 'data-ui-view-group="home"' not in markup
    assert markup.index('data-ui-view-group=') < markup.index('id="home"')
    assert "overflow-x:auto" in part["css"]
    for bad in ([("document",)], [("document", "unknown")], [("document", "convert"), ("image", "convert")],
                [("document", "document")], ["document"]):
        with pytest.raises(ValueError, match="group"):
            viewslib.views_html(entries, groups=bad)


@pytest.mark.parametrize("dir", ["", "nested guide"])
def test_a_guide_sizes_its_images_and_says_itself_in_its_head(tmp_path, dir):
    """📐 A guide's local GIF/PNG keeps its box while it loads (width/height from its header), every image block loads lazily and
    decodes off the main thread; 🏷 its head carries its description (meta + Open Graph), and a host that knows the page's address
    gives it as its canonical link (#687)."""
    site = tmp_path / "site"
    (site / dir / "demos").mkdir(parents=True)
    (site / dir / "demos/run.gif").write_bytes(b"GIF89a" + struct.pack("<HH", 392, 760) + b"\0" * 16)
    (site / dir / "demos/shot.png").write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 720, 448) + b"\0" * 9)
    (site / dir / "demos/odd.gif").write_bytes(b"GIF89a" + struct.pack("<HH", 0, 9))
    (site / dir / "demos/cut.gif").write_bytes(b"GIF89a\x01")
    spec = tmp_path / "guide.page.json"
    spec.write_text(json.dumps({"schema": pagelib.PAGE_SCHEMA, "title": "W 機能一覧", "description": "見本の  ガイド。\n二行目 & <b>。", "blocks": [
        {"type": "image", "src": "./demos/shot.png", "alt": "shot"},
        {"type": "tabs", "tabs": [{"label": "🎞 GIF デモ", "blocks": [{"type": "image", "src": "./demos/run.gif", "alt": "run"},
                                                                  {"type": "image", "src": "./demos/run.gif", "alt": "set", "width": 196}]},
                                  {"label": "🧩", "blocks": [{"type": "card", "title": "c", "blocks": [
                                      {"type": "image", "src": "./demos/missing.gif", "alt": "gone"},
                                      {"type": "image", "src": "./demos/odd.gif", "alt": "odd"},
                                      {"type": "image", "src": "./demos/cut.gif", "alt": "cut"},
                                      {"type": "image", "src": "https://example.org/a.gif", "alt": "far"}]}]}]}]}), encoding="utf-8")
    guidelib.guide_site(spec, site, repository="Owner/Repo", root=tmp_path, features=["-"], dir=dir)
    page = (site / dir / "index.html").read_text(encoding="utf-8")
    images = dict(re.findall(r'<img src="[^"]*" alt="(\w+)"([^>]*)>', page))
    assert images == {"shot": ' width="720" height="448" loading="lazy" decoding="async"',
                      "run": ' width="392" height="760" loading="lazy" decoding="async"',
                      "set": ' width="196" loading="lazy" decoding="async"',        # a size the spec says stays as it is
                      "gone": ' loading="lazy" decoding="async"', "cut": ' loading="lazy" decoding="async"', "odd": ' loading="lazy" decoding="async"', "far": ' loading="lazy" decoding="async"'}
    published = json.loads((site / dir / "guide.page.json").read_text(encoding="utf-8"))
    assert published["blocks"][0] == {"type": "image", "src": "./demos/shot.png", "alt": "shot", "width": 720, "height": 448}
    head = page.partition("</head>")[0]
    said = "見本の ガイド。 二行目 &amp; &lt;b&gt;。"
    for tag in (f'<meta name="description" content="{said}">', '<meta property="og:type" content="website">',
                '<meta property="og:title" content="W 機能一覧">', f'<meta property="og:description" content="{said}">'):
        assert head.count(tag) == 1, tag
    assert 'rel="canonical"' not in head                                     # where it is served is the host's to say (url=)
    hosted = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "T", "blocks": []}, url="https://owner.github.io/Repo/")
    assert '<link rel="canonical" href="https://owner.github.io/Repo/"><meta property="og:url" content="https://owner.github.io/Repo/">' in hosted
    plain = pagelib.page_document({"schema": pagelib.PAGE_SCHEMA, "title": "T", "blocks": []})
    assert 'name="description"' not in plain and 'rel="canonical"' not in plain and "og:" not in plain
    for bad in ({"url": "http://x/"}, {"url": 'https://x/"'}, {"description": " "}, {"description": 3}):
        with pytest.raises(ValueError):
            pagelib.render_document(title="T", **bad)


def test_the_chrome_names_its_palettes_in_the_page_language():
    """🎨 ⚙️'s palettes read in Japanese on a Japanese page, and 🌐 has each name in all its languages (#627)."""
    html = componentslib.component_parts("chrome", {"lang": "ja"})["html"]
    select = html.partition("data-ui-theme-switch")[2].partition("</select>")[0]
    names = re.findall(r'<option value="([\w-]+)">\S+ ([^<]+)</option>', select)
    assert [n for n, _ in names] == [*themelib.THEMES, *themelib.CANDIDATE_THEMES]
    assert dict(names) == {n: chromelib._CHROME_WORDS["theme-" + n][0] for n in (*themelib.THEMES, *themelib.CANDIDATE_THEMES)}
    assert all(re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", said) for _, said in names)      # none of them in English on a Japanese page
    for n in (*themelib.THEMES, *themelib.CANDIDATE_THEMES):
        assert len(chromelib._CHROME_WORDS["theme-" + n]) == len(chromelib.CHROME_LANGS) and chromelib._CHROME_WORDS["theme-" + n][1].lower().startswith(n.split("-")[0])


def test_a_joined_views_header_declaration_is_read_at_build_and_not_repeated_in_the_screen():
    """🆔 Nine views each declare ``ui-chrome-rows``; the host's header reads them when it is built, so the screen
    carries none of them: one id stays one. A declaration inside a view's own <template> is that panel's and stays."""
    rows = chromelib.chrome_rows_script({"settings": [{"label": "🧾 表示", "key": "mode", "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]}]})
    inner = "<template>" + chromelib.chrome_rows_script({"screen": [{"label": "📋 シェルフ", "key": "shelf"}]}) + "</template>"
    views = [{"source": f"tools/{name}/index.html", "name": name, "title": name, "framed": False,
              "document": f'<body><main id="{name}-main"><p>{name}</p></main>{rows}{inner if name == "one" else ""}</body>'}
             for name in ("one", "two", "three")]
    assert all(chromelib.chrome_rows_of(view["document"])["settings"] for view in views)      # the host can still read each
    screen = viewslib.views_html(views)
    assert screen.count('id="ui-chrome-rows"') == 1 and "📋 シェルフ" in screen        # only the nested panel's own
    assert 'id="ui-chrome-rows"' not in screen.replace(inner, "")
    assert all(f'id="{name}-main"' in screen for name in ("one", "two", "three"))


def test_the_chats_controls_are_named_in_the_pages_language():
    """🗣 A screen reader hears 送信, not "send", on a Japanese page: chat.js names the four controls from the nearest
    ``lang`` when it binds; the markup's English names stay for a page with no script."""
    source = sourceslib.js_source("chat.js")
    for ja, en in (("💬 メッセージ", "💬 message"), ("送信", "send"), ("リアクション", "react"), ("リンクをコピー", "copy a link")):
        assert f'"{ja}","{en}")' in source, ja
    assert 'closest("[lang]")?.lang==="ja"?ja:en' in source and 'setAttribute("aria-label","' not in source   # one place decides, no fixed English name
    markup = chatlib.chat_html()
    assert 'aria-label="💬 message"' in markup and 'aria-label="send"' in markup


def test_the_empty_favorites_panel_says_so_in_the_chrome_language():
    """⭐ With nothing starred, the panel said only ☆ (hidden from readers). It now says there are no favorites yet,
    in the chrome's own language, and 🌐 has the sentence in all eleven languages (#698)."""
    for lang, said in (("ja", "お気に入りはまだありません"), ("en", "No favorites yet"), ("de", "Noch keine Favoriten")):
        markup = chromelib.chrome_html({"lang": lang})
        panel = markup.partition('data-menu="favorites"')[2].partition("</details>")[0]
        empty = re.search(r'<p class="ui-world-empty" data-fav-empty>(.*?)</p>', panel)
        assert empty and 'aria-hidden="true">☆</span>' in empty[1] and f">{said}</span>" in empty[1], lang
        texts = json.loads(html.unescape(re.search(r'data-texts="([^"]*)"', empty[1])[1]))
        assert texts == dict(zip([code for code, _ in chromelib.CHROME_LANGS], chromelib._CHROME_WORDS["fav-empty"]))
        assert 'aria-hidden="true">☆</p>' not in panel
    assert ".ui-world-empty[data-fav-empty]{font-size:1rem}" in sourceslib.css_source("chrome.css")


def test_views_carry_a_shared_stylesheet_once_instead_of_in_every_view():
    """🧺 A sheet several views repeat (a provider's figure CSS) is said once, in the views' own sheet; a view keeps what is its own."""
    figure = ".aa-mock{min-width:0;max-width:30rem}.aa-mock b{font-weight:700}"
    own = ".only-two{color:red}"
    views = [{"source": f"tools/{name}/index.html", "name": name, "title": name, "framed": False,
              "document": f"<head><style>{figure}</style>{'<style>' + own + '</style>' if name == 'two' else ''}</head>"
                          f'<body><main id="{name}-main"><p class="aa-mock">{name}</p></main></body>'}
             for name in ("one", "two", "three")]
    plain = componentslib.component_parts("views", views)
    assert plain["html"].count(figure) == 3 and figure not in plain["css"]                     # said in each view today
    shared = componentslib.component_parts("views", views, shared_css=(figure,))
    assert figure not in shared["html"] and shared["css"].count(figure) == 1                  # once, in the views' sheet
    assert shared["html"].count(own) == 1 and "<style></style>" not in shared["html"]
    assert len(shared["html"]) + len(shared["css"]) < len(plain["html"]) + len(plain["css"])
    assert viewslib.view_files(views, shared_css=(figure,)) == {}                                    # the same answer for the deferred files
    unused = componentslib.component_parts("views", views, shared_css=(".never{top:0}",))
    assert ".never" not in unused["css"] and unused["html"] == plain["html"]                   # a sheet no view holds is not added


def test_github_like_theme_reads_on_cards_and_the_chrome_carries_it_whole():
    """🎨 GitHub-like on a page whose own sheet is dark: the theme says its light scheme, body and card colours
    itself, and add_site_chrome carries the whole sheet (not only the token block), so card text stays dark on
    the pale panel and the page body turns light with the cards (#698)."""
    css = sourceslib.css_source("themes/github-like.css")
    assert "color-scheme:light" in css and "background:#ffffff" in css and "color:#1f2328" in css
    assert '.ui-card{\n  background:var(--ui-panel);\n  color:var(--ui-fg);' in css
    page = ('<html><head><title>T</title><style>body{background:#0d1117;color:#d1f7c4}</style></head>'
            '<body><article class="ui-card">Document tools</article></body></html>')
    out = chromelib.add_site_chrome(page, [{"label": "🏠 Home", "href": "./"}])
    assert 'body[data-ui-theme="github-like"] .ui-card' in out and "color-scheme:light" in out
    assert "@layer theme{body[data-ui-theme=\"github-like\"]" not in out  # unlayered, so it outranks the page sheet


def test_right_dock_summaries_are_named_in_every_language():
    """🗒️ The side dock's icon summaries carry aria-label and title, and 🌐 has each word (#698)."""
    markup = chromelib.chrome_html()
    side = markup.partition('class="ui-world-side"')[2]
    summaries = re.findall(r"<summary ([^>]*)>([^<]*)</summary>", side)
    assert len(summaries) >= 7
    for attrs, glyph in summaries:
        assert 'aria-label="' in attrs and 'title="' in attrs and 'data-t="' in attrs, (glyph, attrs)


def test_filter_input_empty_note_and_clear_button():
    """🔍 filter_input can carry the 0件 note and a clear button records.js binds (#698)."""
    html = partslib.filter_input("t", empty="該当なし", clear="クリア")
    assert 'data-ui-filter-empty="#t" hidden>該当なし</p>' in html
    assert 'data-ui-filter-clear="#t">クリア</button>' in html
    assert "data-ui-filter-empty" not in partslib.filter_input("t")


def test_single_js_source_does_not_load_unrelated_optional_providers(tmp_path):
    """A core page requesting ui.js must not import any of the specialist modules."""
    root = Path(ui.__file__).resolve().parent
    code = """
import sys
import pysaiyanweboo as p
from pswlib import sources as sourceslib
def loaded():
    return {n for n in sys.modules if n.startswith('pswlib.')}
BASE = {'pswlib.assets', 'pswlib.play', 'pswlib.chrome', 'pswlib.page', 'pswlib.guide', 'pswlib.tool_screens', 'pswlib.runbook', 'pswlib.controls', 'pswlib.study_media', 'pswlib.overlays', 'pswlib.theme', 'pswlib.forms', 'pswlib.shared', 'pswlib.sources', 'pswlib.parts', 'pswlib.bundles', 'pswlib.gif', 'pswlib.components', 'pswlib.site', 'pswlib.object_part_colors', 'pswlib.btk_adapters'}   # 📦 #710: read at import for the browser data in pswlib/assets and the chrome
assert loaded() == BASE, loaded()
for name in ('ui.js', 'theme.js', 'dial.js', 'pager.js'):
    assert sourceslib.js_source(name)
    assert loaded() == BASE, loaded()
try:
    sourceslib.js_source('missing.js')
except ValueError:
    pass
else:
    raise AssertionError('unknown module accepted')
assert loaded() == BASE
assert not dict.get(sourceslib._JS, 'imagestudio.js')
assert '__STUDIO_PALETTE__' not in sourceslib.js_source('heatmap-color.js')
assert 'pswlib.studio' in loaded()
assert not dict.get(sourceslib._JS, 'imagestudio.js')  # the heatmap does not assemble the image editor
image = sourceslib.js_source('imagestudio.js')
assert 'export class StudioError' in image and '__STUDIO_JS_CONSTANTS__' not in image
assert sourceslib.js_source('imagestudio.js') is image
assert 'pswlib.pixel_grid' not in loaded()
assert '__PIXEL_GRID_SCHEMA__' not in sourceslib.js_source('pixel-grid.js')
assert 'pswlib.pixel_grid' in loaded()
assert 'pswlib.round_face' not in loaded()
assert sourceslib.js_source('gaze-avatar.js')
assert 'pswlib.round_face' in loaded()
assert 'pswlib.coordinate_route' not in loaded()
assert sourceslib.js_source('coordinate-route.js')
assert 'pswlib.coordinate_route' in loaded()
assert 'pswlib.alarm' not in loaded()
assert 'export function deadlineClock' in sourceslib.js_source('deadline-clock.js')
assert 'pswlib.alarm' in loaded()
assert all(sourceslib.js_source(name) == value for name, value in sourceslib.js_modules().items())
"""
    result = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr

    shutil.copyfile(root / "pysaiyanweboo.py", tmp_path / "pysaiyanweboo.py")
    shutil.copytree(root / "pswlib", tmp_path / "pswlib", ignore=shutil.ignore_patterns("__pycache__"))   # 📦 #710
    standalone = subprocess.run([sys.executable, "-c",
                                 "import pysaiyanweboo as p; from pswlib import page as pagelib; from pswlib import sources as sourceslib; assert sourceslib.js_source('ui.js'); "
                                 "assert 'hello' in pagelib.render_document('hello', title='test', embedded_modules=('ui.js',))"],
                                cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert standalone.returncode == 0, standalone.stderr


def test_common_svg_chrome_is_explicit_and_keeps_original_faces():
    from pswlib.chrome_icons import icon_html
    spec = {"home": "/", "tools": {"🔗": {"label": "Links", "links": [{"label": "Original", "href": "#world"}]},
                                   "🎲": {"slot": "side", "label": "Toy", "href": "#toy"}}}
    old = chromelib.chrome_html(spec)
    assert 'data-ui-chrome-icon' not in old and '>🔗</summary>' in old
    new = chromelib.chrome_html(spec, svg_icons=True)
    assert icon_html("🔗") + '</summary>' in new
    assert '>🎲</a>' in old and '>🎲</a>' in new
    assert new.count("Copyright (c) 2026 UV Foundry LLC") == 1

def test_chrome_history_adopts_only_unique_native_controls_and_routes():
    source = (ROOT / "pswlib/assets/chrome.js").read_text(encoding="utf-8")
    part = source[source.index("export function bindChromeHistory"):source.index("export function bindChrome(root")]
    js = part.replace("export function", "function", 1) + r"""
import assert from 'node:assert/strict';
const keys=['undo','undo-2','redo','redo-2','hold','restore'];
function button(key,disabled=false){
 const handlers={};const css=new Map([['display',['inline-block','']]]);
 return {dataset:{chromeHistory:key,chromeHistoryAct:key},disabled,hidden:false,count:0,
 style:{getPropertyValue:k=>css.get(k)?.[0]??'',getPropertyPriority:k=>css.get(k)?.[1]??'',
 setProperty:(k,v,p)=>css.set(k,[v,p]),removeProperty:k=>css.delete(k)},
 closest(){return this.hidden?this:null},addEventListener:(k,f)=>handlers[k]=f,
 click(){if(!this.disabled){this.count++;handlers.click?.({preventDefault(){},stopPropagation(){}})}}};
}
const rows=keys.map(k=>button(k,true)),chrome={ownerDocument:{},contains:()=>false,querySelector:()=>null,querySelectorAll:()=>rows};
let callback;globalThis.MutationObserver=class{constructor(fn){callback=fn}observe(){}disconnect(){}};
const first=button('undo'),second=button('undo-2',true),hold=button('hold'),restore=button('restore',true);
let list=[first,second,hold,restore],root={isConnected:true,querySelectorAll:()=>list};
const activate=bindChromeHistory(chrome);activate(root);
assert.deepEqual(rows.map(r=>r.disabled),[false,true,true,true,false,true]);
assert.equal(first.style.getPropertyValue('display'),'none');rows[0].click();assert.equal(first.count,1);rows[1].click();assert.equal(second.count,0);
second.disabled=false;callback([{target:second}]);rows[1].click();assert.equal(second.count,1);
list.push(button('undo'));callback([{target:first}]);assert.equal(rows[0].disabled,true);assert.equal(first.style.getPropertyValue('display'),'inline-block');
list.pop();first.hidden=true;callback([{target:first}]);assert.equal(rows[0].disabled,true);
first.hidden=false;activate(root,true);assert.ok(rows.every(r=>r.disabled));assert.equal(second.style.getPropertyValue('display'),'inline-block');
const replacement=button('undo');activate({isConnected:true,querySelectorAll:()=>[replacement]});rows[0].click();assert.equal(replacement.count,1);assert.equal(first.count,1);
activate(root);rows[0].click();assert.equal(first.count,2);assert.equal(replacement.style.getPropertyValue('display'),'inline-block');
console.log('ok');
"""
    assert node_js(js).stdout.strip() == "ok"
