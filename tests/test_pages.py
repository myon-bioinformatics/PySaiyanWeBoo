"""📄 Pages: HTML, CSS and JS built from Python (the wrapper, components, controls, navigation, layouts, catalog, collection filter,
source panel, theme seed, records board). Node runs the browser modules through ``support.node_js`` (the locked ``cli_args.run_node``)."""

import base64
import contextlib
import io
import copy
import hashlib
import html
import importlib.util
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
import pysaiyanweboo as ui
from pysaiyanweboo import (
    EMBEDDED_UI_JS, bundled_css, filter_request, module_asset, module_csp_hash, module_script, render_document,
    shared_scripts,
)
from support import blueprobe, cli_args, fleet, flutter_case, node26, node_js, node_value, pswb_cli, pytest  # pytest: the real one, or a stand-in under python -S

ROOT = Path(__file__).resolve().parents[1]


# ═══ 🐍 python wrapper ════════════════════════════════════════════════════════════════════════════════════

class PythonWrapperTests(unittest.TestCase):
    def test_user_values_remain_text_and_no_scripts_by_default(self):
        html = render_document('<script>alert(1)</script>&', title='"<Title>')
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;&amp;', html)
        self.assertIn('&lt;Title&gt;', html)
        self.assertNotIn('<script', html)
        self.assertIn('data-ui-theme="modern"', html)

    def test_generic_document_does_not_inherit_pages_branding(self):
        html = render_document("Consumer output", title="Consumer page")
        self.assertNotIn('rel="icon"', html)
        self.assertNotIn("docs/brand", html)
        self.assertNotIn("favicon.png", html)

    def test_authored_html_and_css_can_be_supplied(self):
        html = render_document(
            trusted_html='<main class="ui-page">Hi</main>',
            css='body { color: #000; background: #fff; }',
            theme='github-like',
        )
        self.assertIn('<main class="ui-page">Hi</main>', html)
        self.assertIn('<style>body { color: #000; background: #fff; }</style>', html)
        self.assertIn('data-ui-theme="github-like"', html)

    def test_external_stylesheets_are_still_escaped_links(self):
        self.assertIn('href="a&amp;b.css"', render_document(stylesheets=('a&b.css',)))
        self.assertFalse(hasattr(pysaiyanweboo, "shared_stylesheets"), "stylesheets are embedded, not linked from css/ files")

    def test_opt_in_shared_scripts_are_module_links(self):
        scripts = shared_scripts('.', names=('ui.js', 'navigation.js'))
        self.assertEqual(scripts, ('./js/ui.js', './js/navigation.js'))
        for src in scripts:
            self.assertIn(src.rsplit("/", 1)[1], pysaiyanweboo.js_modules())  # modules are written by write_js()/--site
        html = render_document(scripts=scripts)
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
                render_document(scripts=(value,))

    def test_local_module_paths_remain_supported(self):
        for base in ('.', './vendor/pswb', '../vendor/pswb', '/assets/PSWB', '/'):
            with self.subTest(base=base):
                scripts = shared_scripts(base)
                self.assertEqual(scripts, (base.rstrip('/') + '/js/ui.js',))
                self.assertIn('src="' + scripts[0] + '"', render_document(scripts=scripts))
        self.assertIn('src="./owned/custom.js"',
                      render_document(scripts=('./owned/custom.js',)))
        self.assertIn('src="./owned/a&amp;b.js"',
                      render_document(scripts=('./owned/a&b.js',)))

    def test_html_css_output_compatibility_without_scripts(self):
        self.assertEqual(
            render_document('A&B', title='Title', css='body{color:red}',
                            stylesheets=('https://example.test/main.css?v=1',)),
            '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'{pysaiyanweboo.generator_meta()}'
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
                render_document(css=css)
        for href in (
            'javascript:alert(1)',
            '//example.test/a.css',
            'http://example.test/a.css',
            'https://user:password@example.test/a.css',
        ):
            with self.subTest(href=href), self.assertRaises(ValueError):
                render_document(stylesheets=(href,))
            with self.subTest(script=href), self.assertRaises(ValueError):
                render_document(scripts=(href,))
        with self.assertRaises(ValueError):
            render_document(theme='unknown')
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
                'from pysaiyanweboo import render_document; print(render_document("one-liner", title="Demo"), end="")',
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
                document = pysaiyanweboo.page_document({
                    'schema': 'pswb-page/1', 'title': 'Test',
                    'blocks': [{'type': 'heading', 'level': level,
                                'text': '<日本語 & "title">'}],
                })
                expected = f'<h{level}{classes}>&lt;日本語 &amp; &quot;title&quot;&gt;</h{level}>'
                self.assertIn(expected, document)

    def test_invalid_heading_levels_still_fail(self):
        for level in (0, 7, True, '1'):
            with self.subTest(level=level), self.assertRaises(ValueError):
                pysaiyanweboo.page_document({'schema': 'pswb-page/1', 'title': 'Test',
                                      'blocks': [{'type': 'heading', 'level': level, 'text': 'x'}]})

    def test_the_way_back_from_a_repository_is_the_portfolio_then_github(self):
        """🏠🐙 OWNER/REPO gives the owner's portfolio and the repository, one data-ui-back nav, links as a links block."""
        nav = pysaiyanweboo.back_nav_html("myon-bioinformatics/BlueProbe")
        self.assertEqual(nav, '<nav class="ui-back" aria-label="関連リンク" data-ui-back><p class="ui-links">'
                              '<a href="https://myon-bioinformatics.github.io/">🏠 ポートフォリオ</a> · '
                              '<a href="https://github.com/myon-bioinformatics/BlueProbe">🐙 GitHub リポジトリ</a></p></nav>')
        for bad in ("BlueProbe", "a/b/c", "../x", "a/..", "a b/c", "/x", "", ["x"], [{"href": "javascript:alert(1)"}]):
            with self.subTest(back=bad), self.assertRaises(ValueError):
                pysaiyanweboo.back_nav_html(bad)

    def test_add_back_nav_gives_any_built_page_the_same_way_back_once(self):
        built = '<!doctype html><html><body><main class="x"><h1>A</h1></main></body></html>'
        once = pysaiyanweboo.add_back_nav(built, [{"label": "← Tools & Demos", "href": "../../index.html#tools"}],
                                          test_id="portfolio-back")
        self.assertIn('<main class="x"><nav class="ui-back" aria-label="関連リンク" data-ui-back data-testid="portfolio-back">'
                      '<p class="ui-links"><a href="../../index.html#tools">← Tools &amp; Demos</a></p></nav><h1>', once)
        self.assertEqual(pysaiyanweboo.add_back_nav(once, "o/r"), once)                       # idempotent
        self.assertIn('<body><nav class="ui-back"', pysaiyanweboo.add_back_nav('<html><body><p>x</p></body></html>', "o/r"))
        with self.assertRaises(ValueError):
            pysaiyanweboo.add_back_nav('<p>no body</p>', "o/r")

    def test_add_part_puts_a_component_into_a_built_page_once(self):
        """🧩 add_part: the HTML at the top or the foot of <body>, the sheet in <head>, the module last; twice adds it once."""
        part = {"html": '<div class="ui-x" data-x>X</div>', "css": "@layer components{.ui-x{color:var(--ui-fg)}}", "js": "console.log(1)"}
        shared = pysaiyanweboo.render_document(trusted_html="<main><h1>A</h1></main>", title="A", css=pysaiyanweboo.bundled_css())
        top, foot = pysaiyanweboo.add_part(shared, part, at="top"), pysaiyanweboo.add_part(shared, part)
        self.assertRegex(top, r'<body[^>]*><div class="ui-x" data-x>X</div>')
        self.assertIn('</main><div class="ui-x" data-x>X</div><script type="module">console.log(1)</script></body>', foot.replace("\n", ""))
        self.assertLess(top.index('<style>@layer components{.ui-x{'), top.index("</head>"))
        self.assertEqual(top.count('<script type="module">console.log(1)</script>'), 1)
        self.assertEqual(pysaiyanweboo.add_part(top, part, at="top"), top)
        self.assertEqual(pysaiyanweboo.add_part(top.replace(">X<", ">Y<"), part), top.replace(">X<", ">Y<"))   # its first tag: still there
        self.assertNotIn(".ui-x{--ui-bg:", pysaiyanweboo.add_part(shared, part, scope=".ui-x"))                # the page has the tokens
        for bad, kw in (("<p>no head</p>", {}), (shared, {"at": "side"})):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                pysaiyanweboo.add_part(bad, part, **kw)

    def test_parts_put_each_shared_sheet_on_a_page_once(self):
        """🧹 #558 #559: parts that each list shared.css / sheet.css put every shared rule on the page once, in the first part's <style>."""
        page = pysaiyanweboo.render_document(trusted_html="<main><h1>A</h1></main>", title="A", css=pysaiyanweboo.core_css("modern"))
        confirm = {"id": "c", "title": "T", "message": "M", "open_label": "Go"}
        for name, args, kw in (("sheet", ("<p>x</p>",), {"id": "s", "title": "T"}), ("confirm", (), confirm), ("toast", (), {})):
            page = pysaiyanweboo.add_part(page, pysaiyanweboo.component_parts(name, *args, **kw))
        page = pysaiyanweboo.add_back_nav(page, "o/r", chrome=True)
        for rule in (".ui-visually-hidden{", ".ui-sheet-close{", ".ui-sheet::backdrop{", "body:has(.ui-sheet:modal)", "):focus-visible{"):
            self.assertEqual(page.count(rule), 1, rule)
        both = pysaiyanweboo.page_fragment_css('<div class="ui-revision"></div><div data-ui-tool-screen="history"></div>')
        for name in ("shared.css", "revision.css"):
            self.assertEqual(both.count(pysaiyanweboo.css_source(name).strip()), 1, name)
        self.assertEqual(pysaiyanweboo.component_parts("confirm", **confirm)["css"].count(".ui-visually-hidden{"), 1)

    def test_add_part_does_not_count_inert_or_conditional_css_as_held(self):
        css = ui.css_source("shared.css")
        part = {"html": '<div class="ui-x">X</div>', "css": css}
        for inert in (f"<!--<style>{css}</style>-->", f'<script type="text/plain">{css}</script>',
                      f"<template><style>{css}</style></template>", f"<noscript><style>{css}</style></noscript>",
                      f'<style media="print">{css}</style>'):
            with self.subTest(inert=inert):
                page = '<html><head>' + inert + '</head><body></body></html>'
                self.assertIn(f"{inert}<style>{css}</style></head>", ui.add_part(page, part))

    def test_add_part_scoped_css_survives_a_layered_copy_in_the_foreign_head(self):
        css = ui.css_source("shared.css")
        part = {"html": '<div class="ui-tool">X</div>', "css": css}
        page = ('<html><head><meta http-equiv="Content-Security-Policy" content="style-src &apos;self&apos;">'
                f'<style>{css}</style><style>.ui-tool h3{{margin:0}}</style></head><body></body></html>')
        built = ui.add_part(page, part, scope=".ui-tool")
        blocks = re.findall(r"<style>(.*?)</style>", built, re.S)
        self.assertEqual(len(blocks), 3)
        self.assertTrue(blocks[-1].startswith(".ui-tool{--ui-bg:"))
        self.assertTrue(blocks[-1].endswith(ui._unlayer(css)))
        self.assertIn(ui.module_csp_hash(blocks[-1]), built)

    def test_add_part_brings_its_colours_and_hashes_to_another_repositorys_strict_page(self):
        """🎨 A page with its own sheet gets the tokens under the part's root and plain (unlayered) rules; 🔒 a CSP that lists its
        scripts and styles gets the two hashes, and one that allows inline code is left as it is."""
        part = {"html": '<div class="ui-x">X</div>', "css": "@layer components{.ui-x{color:var(--ui-fg)}@media(min-width:960px){.ui-x{gap:8px}}}", "js": "console.log(1)"}
        strict = ("<!doctype html><html><head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'self'; "
                  "style-src 'self'\"><style>label{font-size:0}</style><title>t</title></head><body><main></main></body></html>")
        built = pysaiyanweboo.add_part(strict, part, scope=".ui-x")
        sheet = re.findall(r"<style>(.*?)</style>", built)[-1]
        tokens = re.search(r":root\s*\{([^}]*)\}", pysaiyanweboo.css_source("tokens.css"))[1]
        self.assertEqual(sheet, ".ui-x{" + tokens + "}.ui-x{color:var(--ui-fg)}@media(min-width:960px){.ui-x{gap:8px}}")
        self.assertIn(f"script-src 'self' {pysaiyanweboo.module_csp_hash('console.log(1)')}; style-src 'self' {pysaiyanweboo.module_csp_hash(sheet)}\"", built)
        loose = strict.replace("script-src 'self'; style-src 'self'", "script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'")
        self.assertNotIn("sha256-", pysaiyanweboo.add_part(loose, part, scope=".ui-x"))
        self.assertEqual(pysaiyanweboo._unlayer("a{x:1}@layer b.c{d{y:2}@media(x){e{z:3}}}f{w:4}"), "a{x:1}d{y:2}@media(x){e{z:3}}f{w:4}")

    def test_front_page_keeps_the_way_back_behind_the_door(self):
        """🚪 A front page's way back is first in the door menu: the view under the bar stays one screen."""
        ROOM = [{"id": "one", "emoji": "1️⃣", "title": "One", "html": "<p id=\"one\">1</p>"}]
        page = pysaiyanweboo.front_html("<p>view</p>", ROOM, title="T", back="o/r")
        main, menu = page.split("</main>", 1)
        self.assertNotIn("data-ui-back", main)
        self.assertIn('id="rooms"><nav class="ui-room-bar" aria-label="Rooms">', menu)
        self.assertLess(menu.index("data-ui-back"), menu.index('<header class="stub-header">'))
        self.assertNotIn("data-ui-back", pysaiyanweboo.front_html("<p>view</p>", ROOM, title="T"))
        self.assertEqual(pysaiyanweboo.example_pages()["ui.html"].count("data-ui-back"), 1)

    def test_site_chrome_gives_a_built_page_the_header_side_and_foot_once(self):
        """🧰 add_site_chrome (and add_back_nav(chrome=True), --page --repository): the board says what the page is and where the links
        lead, 🫧 follows it, 🏠 is the first link and each other link its emoji; the foot is 📦 its size, with no 🚪 to list the header's links again."""
        ui = pysaiyanweboo
        links = [{"label": "🏠 ポートフォリオ", "href": "https://myon-bioinformatics.github.io/"}, {"label": "🐙 GitHub リポジトリ", "href": "https://github.com/myon-bioinformatics/xprobe"}]
        spec = {"schema": "pswb-page/1", "title": "xprobe ガイド", "description": "単一ファイルのテスト支援。まずは 1 行で。", "blocks": [{"type": "heading", "text": "使い方"}]}
        plain = ui.page_document(spec)
        page = ui.add_back_nav(plain, "myon-bioinformatics/xprobe", chrome=True)
        self.assertEqual(page, ui.add_back_nav(plain, links, chrome=True))
        self.assertEqual(page, ui.add_back_nav(page, links, chrome=True))
        self.assertIn('data-ui-back data-testid="guide-back"', ui.add_back_nav(plain, links, chrome=True, test_id="guide-back"))
        self.assertNotIn('<nav class="ui-back"', page)
        for link in links:
            self.assertEqual(len(re.findall(r'<a\b[^>]* href="' + re.escape(link["href"]) + r'"', page)), 1)
        self.assertEqual(ui.add_site_chrome(page, links), page)                                        # a page that has them keeps them
        self.assertEqual(ui.add_back_nav(plain, "myon-bioinformatics/xprobe"), ui.add_back_nav(plain, links))   # without chrome: as it was
        self.assertNotIn("ui-chrome", ui.add_back_nav(plain, links))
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
        self.assertRegex(body, r'<a href="https://myon-bioinformatics.github.io/#tools" data-texts="[^"]+">🧰 ツール</a>')
        self.assertRegex(body, r'<a href="https://myon-bioinformatics.github.io/#projects" data-texts="[^"]+">🗂️ プロジェクト</a>')   # 🏠 the top, then what else helps
        tools = body[body.index('<nav class="ui-world-tools"'):body.index('<div class="ui-world-side">')]
        self.assertEqual(re.findall(r'<summary[^>]*>([^<]+)</summary>', tools), ["🔗", "⭐", "⚙️", "🏠"])          # 🔗 ⭐ ⚙️ 🏠 on every guide
        self.assertNotIn('data-menu="door"', body)                                                    # 🚪 only where the page points outside
        self.assertRegex(body, r'href="https://github.com/myon-bioinformatics/xprobe"[^>]*>🐙')
        self.assertNotIn('id="door"', body)                                                           # 🏠 🐙 are the header's: no 🚪 repeats them
        self.assertNotIn("bindDoor", body)                                                            # nor door.js, with nothing to bind
        self.assertRegex(body, rf'📦 {len(page.encode("utf-8")) / 1024:.0f} KB')
        bare = ui.add_site_chrome("<!doctype html><html><head><title>T &amp; U</title></head><body><main><p>x</p></main></body></html>", links[:1], title="DOCS")
        said = [json.loads(html.unescape(t)) for t in re.findall(r'<span class="ui-board-item"><span data-texts="([^"]*)">', bare)]
        self.assertEqual([t["ja"] for t in said], ["T & U：このページの案内。", "🏠 で戻れます。"])            # 📟 nothing of its own to say: a line any page can,
        self.assertEqual([t["en"] for t in said], ["T & U: a guide to this page.", "🏠 takes you back home."])   # in every language
        self.assertEqual({len(t) for t in said}, {len(ui.CHROME_LANGS)})
        self.assertIn('<html><head>', bare)                                                            # a page with no Japanese of its own keeps its <html>,
        self.assertIn('data-ui-chrome lang="en">', bare)                                               # and the chrome starts in English
        self.assertIn('<strong>DOCS</strong>', bare)
        csp = "<!doctype html><html><head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'sha256-x'; style-src 'sha256-y'\"><title>T</title></head><body><main></main></body></html>"
        policy = re.search(r'Content-Security-Policy" content="([^"]*)"', ui.add_site_chrome(csp, links))[1]
        self.assertGreater(policy.count("'sha256-"), 4)                                                # the parts' hashes join the page's, nothing wider
        self.assertNotIn("unsafe-inline", policy)
        for bad in ([], [{"label": "x"}], "o/r", [{"label": "🏠 a", "href": "./"}] * 9):
            with self.subTest(bad=str(bad)[:20]), self.assertRaisesRegex(ValueError, "links lists 1 to 8"):
                ui.add_site_chrome(plain, bad)

    def test_the_side_door_lists_where_the_page_points_outside(self):
        """🚪 in the side: the papers and OSS a page cites, read from the page itself (``page_doors``), between 📤 and ❓; the portfolio's
        own pages and the header's 🔗 rows are not doors, and a page that cites nothing has no 🚪 (the script shows every menu it finds)."""
        spec = {"schema": "pswb-page/1", "title": "参考", "blocks": [{"type": "links", "items": [
            {"label": "📄 論文", "href": "https://doi.org/10.1000/xyz"}, {"label": "🧮 Temml", "href": "https://temml.org/"},
            {"label": "🏠 Aoi", "href": "https://myon-bioinformatics.github.io/Aoi/"},
            {"label": "🐙 GitHub", "href": "https://github.com/myon-bioinformatics/xprobe"}]}]}
        built = ui.add_back_nav(ui.page_document(spec), "myon-bioinformatics/xprobe", chrome=True)
        side = built[built.index('<div class="ui-world-side">'):]
        door = re.search(r'data-menu="door"><summary aria-label="出典・参考リンク"[^>]*>🚪</summary><div class="ui-world-panel">(.*?)</div></details>', side)
        self.assertEqual(re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1]), [("https://doi.org/10.1000/xyz", "📄 論文"), ("https://temml.org/", "🧮 Temml")])
        self.assertLess(side.index('data-menu="clip"'), side.index('data-menu="door"'))
        self.assertLess(side.index('data-menu="door"'), side.index('data-menu="help"'))
        plain = ui.add_back_nav(ui.page_document({"schema": "pswb-page/1", "title": "T", "blocks": [{"type": "text", "text": "x"}]}), "myon-bioinformatics/xprobe", chrome=True)
        self.assertNotIn('data-menu="door"', plain)
        oss = [{"label": "📜 temml (MIT)", "href": "https://www.npmjs.com/package/temml/v/0.14.0"},          # 📜 a site's OSS (MAKIMONO's oss())
               {"label": "📜 again", "href": "https://temml.org/"}]                                       # a door the page has keeps its own name
        site = ui.add_site_chrome(ui.page_document(spec), [{"label": "🏠 Aoi", "href": "https://myon-bioinformatics.github.io/Aoi/"}], site={"doors": oss})
        door = re.search(r'data-menu="door">.*?<div class="ui-world-panel">(.*?)</div></details>', site[site.index('<div class="ui-world-side">'):])
        self.assertEqual(re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1]), [
            ("https://doi.org/10.1000/xyz", "📄 論文"), ("https://temml.org/", "🧮 Temml"), ("https://github.com/myon-bioinformatics/xprobe", "🐙 GitHub"),
            ("https://www.npmjs.com/package/temml/v/0.14.0", "📜 temml (MIT)")])
        only = ui.add_site_chrome(ui.page_document({"schema": "pswb-page/1", "title": "T", "blocks": [{"type": "text", "text": "x"}]}),
                                  [{"label": "🏠 Aoi", "href": "/"}], site={"doors": oss[:1]})
        self.assertIn('href="https://www.npmjs.com/package/temml/v/0.14.0">📜 temml (MIT)</a>', only)        # a page that cites nothing still shows its OSS
        with self.assertRaises(ValueError):
            ui.add_site_chrome(ui.page_document(spec), [{"label": "🏠 Aoi", "href": "/"}], site={"doors": [{"label": "x", "key": "y"}]})
        rows = ui.chrome_html({"home": "/", "doors": [{"label": "📄 a", "href": "https://doi.org/1"}]})
        self.assertIn('<a class="ui-world-home" href="/"', rows)                                         # one place: 🏠 is a link, as it was
        self.assertIn('data-menu="door"', rows)
        for bad in ({"doors": [{"label": "x", "key": "y"}]}, {"home": [{"label": "x", "key": "y"}]}, {"home": []}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ui.chrome_html(bad)

    def test_the_side_door_fits_discovered_labels_including_emoji(self):
        home = [{"label": "🏠 Home", "href": "/"}]
        for prefix, emoji in (("", "🔗"), ("🛰️ ", "🛰️")):
            for length in (37, 38, 39, 40, 41, 72):
                with self.subTest(prefix=prefix, length=length):
                    label = prefix + "x" * length
                    href = "https://github.com/example/project/actions/runs/123"
                    plain = ('<!doctype html><html><head><title>T</title></head><body><main>'
                             f'<a href="{href}">{label}</a></main></body></html>')
                    built = ui.add_site_chrome(plain, home)
                    door = re.search(r'data-menu="door">.*?<div class="ui-world-panel">(.*?)</div></details>', built)
                    self.assertIsNotNone(door)
                    self.assertEqual(re.findall(r'<a href="([^"]*)">([^<]*)</a>', door[1]),
                                     [(href, (emoji + " " + "x" * length)[:40])])
                    self.assertIn(f'<a href="{href}">{label}</a></main>', built)
        with self.assertRaisesRegex(ValueError, "label must be 1..40 characters"):
            ui.add_site_chrome('<html><head><title>T</title></head><body><main></main></body></html>',
                               home, site={"doors": [{"label": "x" * 41, "href": "https://example.org/"}]})

    def test_the_side_door_keeps_the_sites_oss_on_a_page_with_many_citations(self):
        citations = [{"label": f"Reference {i}", "href": f"https://example.org/ref/{i}"} for i in range(40)]
        oss = [{"label": "📜 Library (MIT)", "href": citations[-1]["href"]},
               {"label": "📜 Math (MIT)", "href": "https://example.org/math"}]
        spec = {"schema": "pswb-page/1", "title": "Catalog", "blocks": [{"type": "links", "items": citations}]}
        page = ui.add_site_chrome(ui.page_document(spec), [{"label": "🏠 Home", "href": "/"}],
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
                + ui.chrome_rows_script({"settings": [{"label": "🧾 表示", "key": "mode", "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]}]}) + "</body></html>")
        site = {"home": False, "tools": {"🔗": {"label": "リンク", "label_en": "Links", "links": [{"label": "🐙 GitHub", "href": "https://github.com/x"}]}},
                "items": [{"text": "🧰 道具"}], "words": words, "door": [{"emoji": "🏠", "label": "Tools", "href": "./#tools"}, {"emoji": "🗺️", "label": "地図", "href": "./tools/#maps"}],
                "foot": [{"emoji": "🐦", "label": "X", "href": "https://twitter.com/x"}]}
        studio = "<body>" + ui.chrome_rows_script({"screen": [{"label": "📋 シェルフ", "key": "shelf"}]}) + "</body>"
        built = ui.add_site_chrome(page, [], title="MYON", site=site, views={"studio": studio})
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
        here = ui.add_site_chrome(page, [], title="MYON", site={**site, "here": "./tools/#maps"})         # 📍 a site of several pages, on each of them
        self.assertIn('<option value="./tools/#maps" selected disabled>🗺️ 地図 (current)</option>', here[here.index('<footer class="ui-door-foot">'):])
        with self.assertRaisesRegex(ValueError, "current must be the href of one of the pages"):
            ui.add_site_chrome(page, [], site={**site, "here": "./elsewhere.html"})
        with self.assertRaisesRegex(ValueError, "site has"):
            ui.add_site_chrome(page, [{"label": "🏠 Home", "href": "./"}], site={"here": "./"})          # here names one of ``door``'s
        self.assertIn('<html lang="ja">', built)
        self.assertEqual(ui.board_sentences("一つ目。二つ目！ Third one. markdown.py は切らない。五つ目。"), [{"text": "一つ目。"}, {"text": "二つ目！"}, {"text": "Third one."}])
        self.assertEqual(ui.board_sentences("x" * 200)[0]["text"], "x" * 119 + "…")
        sheet = page.replace("<title>T</title>", '<title>T</title><link rel="stylesheet" href="vendor/css/bundle.css">')
        self.assertNotIn('body[data-ui-theme="green"]', ui.add_site_chrome(sheet, [], site=site))        # 🎨 the bundle it links has them
        self.assertIn('body[data-ui-theme="green"]', built)
        with self.assertRaisesRegex(ValueError, "site has"):
            ui.add_site_chrome(page, [], site={"board": {}})
        with self.assertRaisesRegex(ValueError, "links lists 1 to 8"):
            ui.add_site_chrome(page, [], site={"home": False})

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
        self.assertEqual(sorted(marks), sorted(pysaiyanweboo._CSS))
        themes = [m for m in marks if m.startswith("themes/")]
        self.assertEqual(marks[-len(themes):], themes)
        self.assertEqual(themes, sorted(themes))
        self.assertTrue(css.startswith("@layer base,components,theme;\n"))
        self.assertLess(css.index("@layer base,components,theme;"), css.index("@layer base{"))
        for name in pysaiyanweboo._CSS:
            self.assertIn(pysaiyanweboo.css_source(name).strip("\n"), css)
        self.assertEqual(css, bundled_css())
        with self.assertRaises(ValueError):
            pysaiyanweboo.css_source("nope.css")

    def test_single_file_page_works_for_every_theme_without_links(self):
        css = bundled_css()
        for theme in ("modern", "github-like", "green"):
            html = render_document("hello", theme=theme, css=css)
            self.assertIn(f'data-ui-theme="{theme}"', html)
            self.assertNotIn('rel="stylesheet"', html)
            self.assertIn(f'body[data-ui-theme="{theme}"]', css)

    def test_candidate_themes_live_in_tokens_and_any_hue_makes_a_theme(self):
        tokens = pysaiyanweboo.css_source("tokens.css")
        for name in pysaiyanweboo.CANDIDATE_THEMES:
            self.assertIn(f'body[data-ui-theme="{name}"]', tokens)
            # A candidate may still ship a glyph sheet (terminal does); its palette never moves out of tokens.css.
            if f"themes/{name}.css" in pysaiyanweboo._CSS:
                self.assertNotIn("--ui-bg:", pysaiyanweboo.css_source(f"themes/{name}.css"))
        self.assertEqual(pysaiyanweboo.CANDIDATE_THEMES, ("green", "red", "blue", "purple", "terminal"))
        # The button's real label is sufficient; do not add unmeasurable pseudo text.
        selector = 'body[data-ui-theme="terminal"] .ui-button::before'
        self.assertNotIn(selector, pysaiyanweboo.css_source("themes/terminal.css"))
        self.assertNotIn(selector, (ROOT / "ui.html").read_text(encoding="utf-8"))
        for hand in ("green", "purple"):                     # Ironmate's green and flutter_navigation_basic's purple, measured by hand
            self.assertEqual(pysaiyanweboo.check_theme(pysaiyanweboo.theme_palettes()[hand]), [], hand)
        for hue in (0.0, 0.08, 0.33, 0.6, 0.83):
            for dark in (False, True):
                theme = pysaiyanweboo.theme_palette(hue, dark=dark)
                for text, minimum in (("fg", 7), ("muted", 4.5), ("accent", 4.5), ("danger", 4.5)):
                    for ground in ("bg", "panel"):
                        self.assertGreaterEqual(pysaiyanweboo.contrast_ratio(theme[f"--ui-{text}"], theme[f"--ui-{ground}"]), minimum, (hue, dark, text))
        self.assertEqual(pysaiyanweboo.theme_palette(0.3), pysaiyanweboo.theme_palette(0.3))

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
            theme = pysaiyanweboo.random_theme(seed)
            self.assertEqual(theme, pysaiyanweboo.random_theme(seed))
            for text, minimum in (("fg", 7), ("muted", 4.5), ("accent", 4.5), ("danger", 4.5)):
                for ground in ("bg", "panel"):
                    ratio = pysaiyanweboo.contrast_ratio(theme[f"--ui-{text}"], theme[f"--ui-{ground}"])
                    self.assertGreaterEqual(ratio, minimum, f"seed {seed}: {text} on {ground} {ratio:.2f}")
            seen.add(theme["--ui-bg"])
        self.assertGreater(len(seen), 150)

    def test_html_import_files_are_portable_or_reuse_shared_assets(self):
        standalone = ui.html_import_files()
        self.assertEqual(set(standalone), {"index.html", "extract.mjs", "js/ui.js", "js/navigation.js"})
        for module in ("ui.js", "navigation.js"):
            self.assertEqual(standalone["js/" + module], ui.js_source(module).encode())
            self.assertIn(f'"./js/{module}"'.encode(), standalone["extract.mjs"])
        shared = ui.html_import_files(shared_base="../shared/", docs_href="contract.html")
        self.assertEqual(set(shared), {"index.html", "extract.mjs"})
        self.assertIn(b'href="contract.html"', shared["index.html"])
        self.assertEqual(re.findall(rb'<link rel="stylesheet" href="([^"]+)"', shared["index.html"]),
                         [b"../shared/css/core.css"])
        self.assertIn(b'src="./extract.mjs"', shared["index.html"])
        self.assertIn(b'"../shared/js/navigation.js"', shared["extract.mjs"])
        self.assertIn(b"connect-src 'none'", shared["index.html"])
        with self.assertRaises(ValueError):
            ui.html_import_files(shared_base="https://example.org")

    def test_front_avatar_is_opt_in_and_uses_the_shared_component(self):
        main, rooms = args_for("front")[0]
        parts = ui.component_parts("gaze-avatar", label='まばたき "A"')
        plain = ui.front_document(main, rooms, title="Demo")
        self.assertNotIn(parts["js"], plain)
        self.assertNotIn('class="ui-gaze"', plain)
        self.assertIn("&quot;A&quot;", parts["html"])
        page = ui.front_document(main, rooms, title="Demo", gaze_label='まばたき "A"', tools="<i>tool</i>")
        for fragment in (parts["html"] + "<i>tool</i>", parts["css"], ui.module_script(parts["js"])):
            self.assertEqual(page.count(fragment), 1)
        done = pswb_cli("--component", "gaze-avatar", "--set", "label=まばたき", timeout=120)
        self.assertEqual((done.returncode, done.stdout), (0, ui.component_document("gaze-avatar", label="まばたき")), done.stderr)

    def test_front_page_is_what_the_generator_writes(self):
        page = (ROOT / "ui.html").read_text(encoding="utf-8")
        self.assertEqual(page, pysaiyanweboo.example_pages()["ui.html"])
        for fragment in (pysaiyanweboo.theme_wall(range(12)), pysaiyanweboo.theme_switch_html(), pysaiyanweboo.front_css()):
            self.assertIn(fragment, page)

    def test_title_balances_its_lines_and_still_breaks_long_tokens(self):
        """A heading wraps into even lines (no lone trailing kana at 390px); ``overflow-wrap:anywhere`` stays for a long Latin token."""
        for css in (pysaiyanweboo.css_source("base.css"), (ROOT / "ui.html").read_text(encoding="utf-8"),
                    (ROOT / "workbench/style.css").read_text(encoding="utf-8")):
            self.assertEqual(css.count(".ui-title,.ui-card{overflow-wrap:anywhere}"), 1)
            self.assertEqual(css.count(".ui-title{text-wrap:balance}"), 1)

    def test_front_page_is_assembled_from_the_librarys_own_builders(self):
        """Nothing in ui.html is written for the page alone: every part is a public builder's output (or an EXAMPLES spec through one)."""
        page = (ROOT / "ui.html").read_text(encoding="utf-8")
        for fragment in (pysaiyanweboo._example_cards("./examples/"), pysaiyanweboo.curl_panel_html(), pysaiyanweboo.theme_switch_html(), pysaiyanweboo.seed_dial_html(), pysaiyanweboo.seed_roll_html(), pysaiyanweboo.front_css(),
                         pysaiyanweboo.module_script(pysaiyanweboo.js_source("theme.js") + "bindSeed();\n"), pysaiyanweboo.module_script(pysaiyanweboo.js_source("curl.js"))):
            self.assertIn(fragment, page)
        self.assertEqual(page.count('class="ui-front"'), 1)
        self.assertEqual(page.count('class="ui-room"'), 5)                                                       # the menu and four rooms
        self.assertIn('<a href="./">🧩 機能一覧</a>', page)                                                           # 🧩 the usage guide is the Pages' index.html
        for gone in ('class="ui-world', 'class="stub-shell', "bindStub", "bindWorlds"):                         # 🌍🤖 moved to the portfolio
            self.assertNotIn(gone, page)

    def test_theme_wall_and_cli(self):
        wall = pysaiyanweboo.theme_wall(range(12))
        self.assertEqual(wall.count('class="ui-wall-cell"'), 12)
        self.assertIn("--ui-radius:", wall)
        self.assertEqual(json.loads(pswb_cli("--example", "door", cwd=ROOT, timeout=60).stdout), pysaiyanweboo.example_data("door"))
        self.assertEqual(pswb_cli("--example", "nope", cwd=ROOT, timeout=60).returncode, 2)
        self.assertEqual(pswb_cli("--theme-wall", "3", cwd=ROOT, timeout=60).stdout, pysaiyanweboo.theme_wall_document(3))
        self.assertEqual(pswb_cli("--world", "-", cwd=ROOT, timeout=60).returncode, 2)          # 🌍 moved to the portfolio: scripts/world.py page -

    def test_site_writes_pages_browser_modules_and_example_data_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as out:
            done = pswb_cli("--site", out, cwd=ROOT, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            pages = pysaiyanweboo.example_pages()
            modules = {f"js/{name}": source for name, source in pysaiyanweboo.js_modules().items()}
            data = {f"examples/{name}.json": json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
                    for name, spec in pysaiyanweboo.EXAMPLES.items()}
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
        lat, lon = w.parse_coordinate("35.681236", "139.767125")
        self.assertEqual((w.coordinate_text(lat, lon), w.dms_text(lat, lon)), ("35.681236, 139.767125", "35° 40′ 52.45″ N, 139° 46′ 01.65″ E"))
        self.assertIn("S", w.dms_text(*w.parse_coordinate("-33.8688", "-70.6693")))
        self.assertIn("W", w.dms_text(*w.parse_coordinate("-33.8688", "-70.6693")))
        w.parse_coordinate("90", "180"); w.parse_coordinate("-90", "-180")
        self.assertEqual(w.to_dms(179.999999999996, is_latitude=False), "180° 00′ 00.00″ E")                  # the rounding carry
        for bad in (("90.1", "0"), ("0", "180.1"), ("north", "east"), ("NaN", "0"), ("0", "Infinity"), ("", "0"), ("1e999", "0"), ("0x10", "0"), ("1_0", "0"), ("٣", "0")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                w.parse_coordinate(*bad)
        self.assertEqual(w.parse_coordinate("３５．５", "－１３９"), (35.5, -139.0))                           # full-width digits, point and minus
        self.assertEqual(w.parse_coordinate(" +1e1 ", ".5"), (10.0, 0.5))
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
                self.assertEqual(w.try_parse_maps_url(text), expected)
        built = w.maps_urls(*TOKYO)                                                                                          # what the tool builds, it can read back
        area = w.tolerance_area(*TOKYO, 100)
        texts = w.area_texts(area)
        for url in (built["google"], built["apple"], texts["google_area_url"], texts["apple_area_url"]):
            self.assertEqual(w.try_parse_maps_url(url), TOKYO, url)
        self.assertIn("query=35.681236%2C139.767125", built["google"])
        self.assertIn("ll=35.681236%2C139.767125", built["apple"])
        self.assertIn("center=35.681236%2C139.767125&zoom=16", built["osm_preview"])

    def test_tolerance_areas_zoom_and_tiles_as_the_dart_tests_say(self):
        w = pysaiyanweboo
        area = w.tolerance_area(*TOKYO, 100)
        self.assertTrue(area["south"] < TOKYO[0] < area["north"] and area["west"] < TOKYO[1] < area["east"] and not area["wraps"])
        self.assertAlmostEqual(area["north"] - TOKYO[0], 0.000899, delta=0.00001)
        self.assertGreater(area["east"] - TOKYO[1], area["north"] - TOKYO[0])
        t = w.area_texts(area)
        self.assertIn("radius_m: 100", t["center_radius"])
        self.assertIn('"wraps_antimeridian": false', t["json"])
        self.assertEqual(t["google_area_url"], "https://www.google.com/maps/@35.681236,139.767125,16z")
        self.assertTrue(t["apple_area_url"].startswith("https://maps.apple.com/?ll=35.681236%2C139.767125&q=Tolerance+area&spn="))
        self.assertEqual(w.area_texts(w.tolerance_area(*TOKYO, 350))["google_circle"], "new google.maps.Circle({\n  center: {\n    lat: 35.681236,\n    lng: 139.767125\n  },\n  radius: 350\n});")
        self.assertEqual(w.area_texts(w.tolerance_area(*TOKYO, 350))["mapkit_circle"], "MKCircle(\n  center: CLLocationCoordinate2D(\n    latitude: 35.681236,\n    longitude: 139.767125\n  ),\n  radius: 350\n)")
        self.assertIn("south: " + w.fixed(area["south"], 6), t["google_rectangle"])
        self.assertIn("latitudeDelta: " + w.fixed(abs(area["north"] - area["south"]), 6), t["mapkit_region"])
        self.assertEqual(w.area_texts(w.tolerance_area(*TOKYO, 12.5))["center_radius"].splitlines()[1], "radius_m: 12.50")
        near_date_line = w.tolerance_area(0, 179.999, 1000)
        self.assertTrue(near_date_line["wraps"] and not near_date_line["apple_span"] and near_date_line["west"] < 180 and near_date_line["east"] < 0)
        self.assertNotIn("spn=", w.area_texts(near_date_line)["apple_area_url"])
        pole = w.tolerance_area(89.9999, 20, 1000)
        self.assertEqual((pole["north"], pole["west"], pole["east"], pole["wraps"], pole["full_longitude"], pole["apple_span"], pole["lon_span"]), (90, -180, 180, False, True, False, 360))
        self.assertEqual((w.zoom_for_radius(1000, 89.9999), w.zoom_for_radius(100, 85), w.zoom_for_radius(100, 80)), (3, 13, 14))
        self.assertGreater(w.zoom_for_radius(100, 0), w.zoom_for_radius(100, 80))
        self.assertTrue(w.area_texts(w.tolerance_area(80, 0, 100))["google_area_url"].endswith(",14z"))
        for case in AREA_CASES:                                                                                               # the shared golden vectors
            with self.subTest(case["coordinateAreaCaseId"]):
                a = w.tolerance_area(case["latitude"], case["longitude"], case["radius_m"])
                self.assertEqual((w.zoom_for_radius(case["radius_m"], case["latitude"]), a["wraps"], a["full_longitude"], a["apple_span"]),
                                 (case["expected_zoom"], case["expect_antimeridian"], case["expect_full_longitude"], case["expect_apple_spn"]))
                self.assertEqual("spn=" in w.area_texts(a)["apple_area_url"], case["expect_apple_spn"])
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                w.tolerance_area(*TOKYO, bad)
        self.assertEqual(w.zoom_for_radius(0), 16)
        tile = w.xyz_tile(*TOKYO, 16)
        self.assertEqual((tile["zoom"], tile["x"], tile["y"], tile["path"]), (16, 58211, 25806, "16/58211/25806"))
        north = w.xyz_tile(90, 0, 2)
        self.assertTrue(0 <= north["x"] <= 3 and north["y"] == 0)
        for zoom in (-1, 23, 1.5, True):
            with self.subTest(zoom=zoom), self.assertRaises(ValueError):
                w.xyz_tile(*TOKYO, zoom)
        self.assertEqual((w.xyz_tile(0, 0, 0)["path"], w.xyz_tile(-90, 180, 3)["path"]), ("0/0/0", "3/7/7"))                # both edges stay inside the grid

    def test_fixed_rounds_like_javascript_and_dart(self):
        w = pysaiyanweboo
        self.assertEqual([w.fixed(v, n) for v, n in ((0.0078125, 6), (2.5, 0), (0.125, 2), (-0.125, 2), (1.005, 2), (-1e-9, 6), (-0.0, 2), (35.681236, 6), (0.5, 0), (179.999999999996, 2))],
                         ["0.007813", "3", "0.13", "-0.13", "1.00", "-0.000000", "0.00", "35.681236", "1", "180.00"])      # ties go away from zero; 1.005 is really 1.00499999...

    def test_the_fuzz_corpus_is_varied_and_reproducible(self):
        texts = coordinate_fuzz_urls()
        self.assertEqual(texts, coordinate_fuzz_urls())
        found = [pysaiyanweboo.try_parse_maps_url(t) for t in texts]
        self.assertGreater(sum(f is not None for f in found), 300)
        self.assertGreater(sum(f is None for f in found), 100)


class CompositionTests(unittest.TestCase):
    """The studio's rules. Expected values are the ones in flutter_navigation_basic's Dart tests (chord_theory, metronome_timing, note_sequence)."""

    def test_chord_theory_as_the_dart_tests_say(self):
        w = pysaiyanweboo
        self.assertEqual(w.convert_progression("C", "I V vi IV", minor=False), ["C", "G", "Am", "F"])
        key = w.transpose_key("C", 2)
        self.assertEqual((key, w.convert_progression(key, "I V vi IV", minor=False)), ("D", ["D", "A", "Bm", "G"]))
        self.assertEqual(w.transpose_key("C", -1), "B")
        self.assertEqual([w.fifth_neighbor("C", clockwise=False), w.fifth_neighbor("C", clockwise=True), w.fifth_neighbor("D♭", clockwise=False),
                          w.fifth_neighbor("D♭", clockwise=True)], ["F", "G", "G♭", "A♭"])
        self.assertEqual(w.scale("F♯", minor=False), ["F♯", "G♯", "A♯", "B", "C♯", "D♯", "E♯"])           # one letter per degree: E♯, not F
        self.assertEqual(w.convert_progression("C", "I6 IV6 Imaj7 V7 ii7 viiø7 IVsus2 IVadd9 Vaug", minor=False),
                         ["C6", "F6", "Cmaj7", "G7", "Dm7", "Bm7♭5", "Fsus2", "Fadd9", "Gaug"])
        self.assertEqual(w.convert_progression("C", "ii6 vi6", minor=False), ["Dm6", "Am6"])
        self.assertEqual([w.apply_modifier(r, m) for r, m in (("C", "6"), ("C", "m6"), ("B", "m7♭5"), ("C", "sus2"), ("C", "sus4"), ("F", "add9"),
                                                              ("F", "add11"), ("D", "dim"), ("E", "aug"), ("G", "7"))],
                         ["C6", "Cm6", "Bm7♭5", "Csus2", "Csus4", "Fadd9", "Fadd11", "Ddim", "Eaug", "G7"])
        self.assertEqual([w.chord_with_inversion("C", "maj7", i) for i in range(4)], ["Cmaj7", "Cmaj7/E", "Cmaj7/G", "Cmaj7/B"])
        self.assertEqual(w.chord_with_inversion("C", "6", 3), "C6/A")
        self.assertEqual((w.normalized_inversion("triad", 3), w.chord_with_inversion("C", "triad", 3), w.chord_with_inversion("C", "sus4", 3)), (1, "C/E", "Csus4/F"))
        self.assertEqual([w.diatonic_chord("C", d, minor=False) for d in range(1, 8)], ["C", "Dm", "Em", "F", "G", "Am", "Bdim"])

    def test_every_key_and_chord_is_spelled_consistently_and_bad_input_is_refused(self):
        w = pysaiyanweboo
        for key in w.SELECTABLE_KEYS:
            for minor in (False, True):
                notes = w.scale(key, minor=minor)
                self.assertEqual((notes[0], [n[0] for n in notes]), (key, [("CDEFGAB" * 2)[("CDEFGAB".index(key[0]) + i)] for i in range(7)]), (key, minor))
                steps = (0, 2, 3, 5, 7, 8, 10) if minor else (0, 2, 4, 5, 7, 9, 11)
                self.assertEqual([w.pitch_class(n) for n in notes], [(w.pitch_class(key) + st) % 12 for st in steps])
                for neighbor in (w.fifth_neighbor(key, clockwise=True), w.fifth_neighbor(key, clockwise=False)):
                    self.assertIn(neighbor, w.SELECTABLE_KEYS)                                         # the circle never leaves the key list
                for modifier in w.CHORD_MODIFIERS:
                    for root in notes:
                        for inversion in range(4):
                            chord = w.chord_with_inversion(root, modifier, inversion)
                            self.assertTrue(chord.startswith(w.apply_modifier(root, modifier)))
        for bad in ("H", "c", "C#", "", "C♯♭x", None, 5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                w.pitch_class(bad)
        for call in (lambda: w.diatonic_chord("C", 0, minor=False), lambda: w.diatonic_chord("C", 8, minor=False), lambda: w.apply_modifier("C", "9"),
                     lambda: w.chord_tones("C", "nope"), lambda: w.normalized_inversion("triad", 4), lambda: w.normalized_inversion("triad", -1), lambda: w.scale("H", minor=False)):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(w.convert_progression("C", "I – V | vi, IV", minor=False), ["C", "G", "Am", "F"])
        self.assertEqual(w.convert_progression("C", "x I y", minor=False), ["x", "C", "y"])                  # not a numeral: kept as written
        self.assertEqual(w.convert_progression("A", "i iv v i", minor=True), ["Am", "Dm", "Em", "Am"])
        self.assertEqual(w.convert_progression("C", "", minor=False), [])

    def test_metronome_and_tap_tempo_as_the_dart_tests_say(self):
        w = pysaiyanweboo
        self.assertEqual((w.beat_micros(120), w.bar_micros(120, 4), w.subdivision_micros(120, 2)), (500_000, 2_000_000, 250_000))
        self.assertEqual(w.metronome_position(750_000, 120, 4, 2), (1, 1, 0.0))                              # position comes from elapsed time
        self.assertEqual(w.metronome_position(2_250_000, 120, 4, 2)[:2], (0, 1))                             # and wraps at the end of the bar
        self.assertEqual(w.metronome_position(-5, 120, 4, 2), (0, 0, 0.0))
        self.assertEqual((w.beat_micros(1), w.beat_micros(30), w.beat_micros(9999), w.beat_micros(300)), (2_000_000, 2_000_000, 200_000, 200_000))
        for bad in ((lambda: w.subdivision_micros(120, 0)), (lambda: w.bar_micros(120, 0)), (lambda: w.metronome_position(0, 120, 0, 2))):
            with self.assertRaises(ValueError):
                bad()
        taps, bpms = [], []
        for ms in (0, 500, 1000, 1500):
            taps, bpm = w.tap_tempo(taps, ms * 1000)
            bpms.append(bpm)
        self.assertEqual(bpms, [None, 120, 120, 120])
        taps, _ = w.tap_tempo([], 0)
        taps, bpm = w.tap_tempo(taps, 500_000)
        taps, bpm2 = w.tap_tempo(taps, 3_000_000)                                                            # more than two seconds: start again
        self.assertEqual((bpm, bpm2, len(taps)), (120, None, 1))
        self.assertEqual(w.tap_tempo([0], 100_000)[1], 300)                                                  # clamped to the supported range
        self.assertEqual(w.tap_tempo([0], 1_900_000)[1], 32)
        self.assertEqual(w.tap_tempo([5], 5)[1], None)                                                       # no time passed
        taps = []
        for ms in range(0, 3000, 400):                                                                       # only the last five intervals count
            taps, bpm = w.tap_tempo(taps, ms * 1000)
        self.assertEqual((len(taps), bpm), (6, 150))
        self.assertEqual([w.duration_label(m) for m in (500_000, 2_000_000, 1_125_000, 999_999, 1_000_000, 0)],
                         ["500 ms", "2.00 s", "1.13 s", "1000 ms", "1.00 s", "0 ms"])

    def test_note_sequences_as_the_dart_tests_say(self):
        w = pysaiyanweboo
        self.assertEqual(w.parse_notes("C3 d3 F#3 Gb3"), ["C3", "D3", "F♯3", "G♭3"])
        self.assertEqual(w.note_bars(w.parse_notes("C3 D3 C3 D3 G3 A3 G3 C4"), 4, 4, 8), [["C3", "D3", "C3", "D3", "G3", "A3", "G3", "C4"]])
        self.assertEqual(w.note_bars(w.parse_notes("C3 D3 E3 F3 G3 A3 B3 C4"), 4, 4, 4), [["C3", "D3", "E3", "F3"], ["G3", "A3", "B3", "C4"]])
        self.assertEqual((w.notes_per_bar(6, 8, 8), w.notes_per_bar(6, 8, 4), w.notes_per_bar(3, 4, 8)), (6, 3, 6))
        self.assertEqual(w.parse_notes("C3,D3,\tE-1\n"), ["C3", "D3", "E-1"])
        self.assertEqual((w.parse_notes(""), w.note_bars([], 4, 4, 8)), ([], []))
        for bad in ("C3 nope D3", "C", "C33", "H3", "C3#", "c♯♭3", "٣"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                w.parse_notes(bad)
        for args in ((4, 4, 16), (5, 8, 4), (4, 4, 2), (0, 4, 4)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                w.notes_per_bar(*args)

    def test_the_seeded_song_seed(self):
        w = pysaiyanweboo
        seeds = [w.song_seed(n) for n in range(2000)]
        self.assertEqual(w.song_seed(5), w.song_seed(5))
        self.assertTrue(all(80 <= x["bpm"] <= 160 and x["tonic"] in w.SEED_KEYS and x["time"] in w.SEED_TIMES and x["progression"] in w.SEED_PROGRESSIONS[x["mode"]] for x in seeds))
        for field, options in (("tonic", w.SEED_KEYS), ("mode", w.SEED_MODES), ("time", w.SEED_TIMES)):
            self.assertEqual({x[field] for x in seeds}, set(options))
        self.assertEqual({x["bpm"] for x in seeds}, set(range(80, 161)))
        self.assertTrue(all(w.song_seed(n, avoid=w.song_seed(n)) != w.song_seed(n) for n in range(300)))          # asked to differ, it does
        self.assertEqual(w.song_seed_text({"tonic": "E♭", "mode": "Minor", "bpm": 100, "time": "6/8", "progression": "i – iv – v – i"}),
                         "Key: E♭ Minor · BPM: 100 · Time: 6/8 · Progression: i – iv – v – i")
        self.assertEqual(w.song_seed(1), {"tonic": "B♭", "mode": "Minor", "bpm": 122, "time": "6/8", "progression": "i – iv – v – i"})   # frozen: the page must agree


DOOR = pysaiyanweboo.example_data("door")


class ChatTests(unittest.TestCase):
    """💬 chat_html() and chat_react(): the markup chat.js binds, escaped and checked, and the reaction rule chat.js's chatReact repeats."""

    def test_reactions_toggle_set_and_keep_first_use_order(self):
        react = pysaiyanweboo.chat_react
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
            after = pysaiyanweboo.chat_react(state, emoji, who, on)
            cases.append([state, emoji, who, on, after])
            state = after if rng.random() < 0.9 else {}
        script = ('import {chatReact} from "./js/chat.js";const cases=JSON.parse(process.argv[2]);'
                  'console.log(JSON.stringify(cases.map(([s,e,w,o])=>chatReact(s,e,w,o))))')
        got = json.loads(node_js(script, json.dumps(cases, ensure_ascii=False)).stdout)
        self.assertEqual(got, [c[4] for c in cases])

    def test_share_links_are_encoded_like_javascript(self):
        link = pysaiyanweboo.chat_link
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
        self.assertIn(' data-chat-share>', pysaiyanweboo.chat_html(share=True))
        self.assertNotIn('data-chat-share', pysaiyanweboo.chat_html())

    def test_markup_is_escaped_checked_and_a_component(self):
        html = pysaiyanweboo.chat_html(chat_id="talk", placeholder='<b>"x"</b>', chips=("/help", ("🎨 <ascii>", '/ascii "HI"')),
                                       ready=False, status="<⏳>")
        for hook in ('data-ui-chat', 'data-chat-log', 'role="log"', 'data-chat-form', 'data-chat-input', 'data-chat-send disabled>⏳',
                     'data-chat-status>&lt;⏳&gt;', 'placeholder="&lt;b&gt;&quot;x&quot;&lt;/b&gt;"', 'data-chat-say="/ascii &quot;HI&quot;">🎨 &lt;ascii&gt;',
                     'id="talk-input"', 'data-chat-reactions="[&quot;👍&quot;'):
            self.assertIn(hook, html)
        self.assertIn("data-chat-send>➤", pysaiyanweboo.chat_html())
        for bad in ({"chat_id": "1x"}, {"chat_id": "a b"}, {"chips": ("",)}, {"chips": (("a",),)}, {"chips": ((1, "x"),)},
                    {"reactions": ()}, {"reactions": ("👍", "👍")}, {"reactions": ("",)}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pysaiyanweboo.chat_html(**bad)
        self.assertEqual(pysaiyanweboo.components()["chat"], {"html": "chat_html", "css": ["chat.css", "busy.css"], "js": ["async-task.js", "chat.js"],
                                                              "mount": "", "classic": False})   # busy.css: the gauge; async-task.js: 🐍 the shared room
        page = pysaiyanweboo.component_document("chat", chips=("/help",))
        self.assertIn("globalThis.pswbChat", page)
        self.assertIn(".ui-chat-reaction[aria-pressed=true]", page)
        self.assertIn("chat.js", pysaiyanweboo.js_modules())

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
        md = pysaiyanweboo.chat_markdown(self.MESSAGES, title="talk")
        self.assertEqual(md, "# 💬 talk\n\n### you · 2026-12-10T00:15:00.123Z\n\n```\n/onto ギター\n2行目 <b>\n```\n\n### bot · 2026-12-10T00:15:01.000Z\n\n```\n\n```\n\n"
                             "### bot · 1900-01-01T00:00:00.000Z\n\n```\n# 見出し\n\n| a |\n```\n")
        self.assertEqual(pysaiyanweboo.chat_markdown([]), "# 💬 chat\n")
        self.assertEqual(pysaiyanweboo.chat_message({**self.MESSAGES[0], "extra": 1}), self.MESSAGES[0])   # only who, text and at are kept
        for bad in self.BAD_MESSAGES:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pysaiyanweboo.chat_message(bad)
        for bad in ({"messages": "x"}, {"messages": [], "title": ""}, {"messages": [], "title": "a\nb"}, {"messages": [], "title": 1}, {"messages": [None]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pysaiyanweboo.chat_markdown(bad.pop("messages"), **bad)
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
        md = pysaiyanweboo.chat_markdown(self.TRICKY, title="talk")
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
        kept, plain = pysaiyanweboo.chat_html(chat_id="talk", keep=True), pysaiyanweboo.chat_html(chat_id="talk")
        self.assertIn(' data-chat-keep>', kept)
        self.assertIn('</form><p class="ui-chat-chips" data-chat-io hidden><button class="ui-button" type="button" data-chat-export="json">↓ JSON</button>'
                      '<button class="ui-button" type="button" data-chat-export="md">↓ Markdown</button>'
                      '<button class="ui-button" type="button" data-chat-forget>🗑️</button></p><p class="ui-muted" role="status"', kept)
        self.assertNotIn("data-chat-keep", plain)
        self.assertNotIn("data-chat-io", plain)
        self.assertEqual(kept.replace(' data-chat-keep', '').replace(kept[kept.index('<p class="ui-chat-chips" data-chat-io'):kept.index('<p class="ui-muted"')], ''), plain)
        for bad in (1, None, "yes"):
            with self.subTest(keep=bad), self.assertRaises(ValueError):
                pysaiyanweboo.chat_html(keep=bad)
        js = pysaiyanweboo.js_source("chat.js")
        for helper in ("keeper", "downloadText"):
            self.assertEqual(js.count(f"function {helper}("), 1)
        self.assertIn(pysaiyanweboo._js_take("records.js", "downloadText"), js)
        self.assertIn(pysaiyanweboo._js_take("ui.js", "keeper"), js)
        self.assertIn('keeper("ui-chat:"+box.id)', js)
        self.assertIn('keeper(key)', pysaiyanweboo.js_source("journal.js"))
        for still in ("transition", "animation", "@keyframes"):
            self.assertNotIn(still, js)


class DoorTests(unittest.TestCase):
    """Page emoji, the go/return notation, the seeded draw and the pull-down."""

    def test_the_example_is_valid_and_validation_is_idempotent(self):
        door = pysaiyanweboo.door_validate(DOOR)
        self.assertEqual(pysaiyanweboo.door_validate(door), door)
        self.assertEqual(len({pysaiyanweboo.emoji_key(p["emoji"]) for p in door["pages"]}), len(door["pages"]))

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
                pysaiyanweboo.door_validate(bad)
        for href in ("javascript:alert(1)", "//evil.example/x", "ftp://x/y", "http:///x", "a b", "a\\b", "data:text/html,x", "", "x" * 513, "mailto:a@b", "\x00"):
            with self.subTest(href=href), self.assertRaises(ValueError):
                pysaiyanweboo.door_validate({"schema": pysaiyanweboo.DOOR_SCHEMA, "pages": [page("🏠", href)], "k": 0})
        for href in ("./a.html", "../a.html#x", "/abs/path", "#/hub", "a/b?c=d", "https://example.com/a", "http://x"):
            pysaiyanweboo.door_validate({"schema": pysaiyanweboo.DOOR_SCHEMA, "pages": [page("🏠", href)], "k": 0})

    def test_emoji_transitions_as_the_flutter_doc_writes_them(self):
        # The identities the Flutter doc's examples use (docs/testing/page-identities.md), as a door registry.
        flutter_pages = [{"emoji": e, "label": l, "href": h} for e, l, h in (("🏠", "Home", "#/"), ("🗺️", "Hub", "#/hub"), ("🥐", "Irony", "#/examples/irony-generator"),
                                                                         ("🌍", "Screen1", "#/screen1"), ("🕶️", "Screen2", "#/screen2"))]
        path = lambda text: pysaiyanweboo.emoji_path(text, flutter_pages)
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
        self.assertEqual(pysaiyanweboo.door_draw(1, 10, 3), [6, 1, 0])                                     # frozen: the page must give the same
        self.assertEqual(pysaiyanweboo.door_draw(20261103, 6, 3), [1, 3, 5])
        for seed in (0, 1, 2**32 - 1, 12345):
            for count, k in ((1, 1), (5, 0), (5, 5), (64, 3), (193, 3)):
                draw = pysaiyanweboo.door_draw(seed, count, k)
                self.assertEqual((len(draw), len(set(draw)), all(0 <= i < count for i in draw)), (k, k, True))
                self.assertEqual(draw, pysaiyanweboo.door_draw(seed, count, k))
        self.assertEqual(sorted(pysaiyanweboo.door_draw(7, 9, 9)), list(range(9)))                         # k = count is a shuffle
        for bad in ((1, 3, 4), (1, 3, -1)):
            with self.assertRaises(ValueError):
                pysaiyanweboo.door_draw(*bad)
        counts = [0] * 12
        for seed in range(3000):
            for i in pysaiyanweboo.door_draw(seed, 12, 3):
                counts[i] += 1
        self.assertTrue(all(abs(c - 750) < 120 for c in counts), counts)                            # no index is favored (3000 draws x 3 of 12)
        first = [next(g) for g in [pysaiyanweboo.mulberry32(s) for s in range(1000)]]
        self.assertTrue(all(0 <= x < 1 for x in first) and len(set(first)) == 1000)

    def test_the_pulldown_order_marking_and_markup(self):
        options = pysaiyanweboo.door_options(DOOR)
        self.assertEqual(options[0]["href"], "../index.html")                                       # Home first
        self.assertEqual([o["drawn"] for o in options[1:4]], [True] * 3)
        self.assertEqual(sum(o["drawn"] for o in options), 3)
        self.assertEqual([o["href"] for o in options[4:]], [p["href"] for p in pysaiyanweboo.door_validate(DOOR)["pages"] if p["group"] == "stable"][1:])
        self.assertEqual([o["current"] for o in options].count(True), 1)
        self.assertNotEqual([o["href"] for o in pysaiyanweboo.door_options(DOOR, 1)[1:4]], [o["href"] for o in options[1:4]])
        html = pysaiyanweboo.door_html({**DOOR, "pages": [{**p, "label": "<b>" + p["label"]} for p in DOOR["pages"]]})
        self.assertNotIn("<b>", html)
        self.assertEqual(html.count("selected disabled"), 1)
        self.assertIn("(current)", html)
        self.assertEqual(pysaiyanweboo.component_document("door", DOOR).count("<script"), 1)
        self.assertNotIn("<link", pysaiyanweboo.component_document("door", DOOR))

    def test_the_door_as_a_pages_foot_carries_its_links_and_size(self):
        """🚪 door_html(foot=True): the compact row as the page's foot, its links (another site's opens apart) and 📦 the page's size."""
        x = [{"emoji": "🐦", "label": "X (Twitter) @me", "href": "https://twitter.com/me"}, {"emoji": "📜", "label": "README", "href": "../README.md"}]
        foot = pysaiyanweboo.door_html(DOOR, foot=True, links=x, size=True)
        self.assertEqual(foot, '<footer class="ui-door-foot">' + pysaiyanweboo.door_html(DOOR, compact=True) + '<p class="ui-door-extras">'
                         '<a href="https://twitter.com/me" title="X (Twitter) @me" aria-label="X (Twitter) @me" target="_blank" rel="noopener noreferrer">🐦</a>'
                         '<a href="../README.md" title="README" aria-label="README">📜</a>'
                         '<span class="ui-door-size" data-page-size title="HTML" data-t="size">📦</span></p></footer>')
        self.assertEqual(pysaiyanweboo.door_html(DOOR, foot=True), '<footer class="ui-door-foot">' + pysaiyanweboo.door_html(DOOR, compact=True) + '</footer>')
        # 🐦 a link may be a card instead: its icon a button that opens a popover with a message (in its languages) and links
        me = {"emoji": "🐦", "label": "About", "text": {"ja": "<こんにちは>", "en": "Hello"}, "links": [{"label": "🐙 GitHub", "href": "https://github.com/me"}]}
        card = pysaiyanweboo.door_html(None, foot=True, links=[me, x[1]], size=True)
        self.assertEqual(card, '<footer class="ui-door-foot"><p class="ui-door-extras">'
                         '<button type="button" class="ui-door-card-open" popovertarget="ui-door-card-0" title="About" aria-label="About">🐦</button>'
                         '<a href="../README.md" title="README" aria-label="README">📜</a>'
                         '<span class="ui-door-size" data-page-size title="HTML" data-t="size">📦</span></p>'
                         '<div class="ui-door-card" id="ui-door-card-0" popover aria-label="About">'
                         '<p dir="auto" data-texts="{&quot;ja&quot;:&quot;&lt;こんにちは&gt;&quot;,&quot;en&quot;:&quot;Hello&quot;}">&lt;こんにちは&gt;</p>'
                         '<ul><li><a href="https://github.com/me" title="🐙 GitHub" aria-label="🐙 GitHub" target="_blank" rel="noopener noreferrer">🐙 GitHub</a></li></ul></div></footer>')
        self.assertIn('<p dir="auto">plain</p>', pysaiyanweboo.door_html(None, foot=True, links=[{**me, "text": "plain"}]))
        said = lambda texts, **lang: re.search(r'<p dir="auto"[^>]*>([^<]*)</p>', pysaiyanweboo.door_html(None, foot=True, links=[{**me, "text": texts}], **lang))[1]
        self.assertEqual(said(me["text"], lang="en"), "Hello")                          # 🌐 first shown in the page's language (#627)
        self.assertEqual(said({"en": "Hello", "ja": "やあ"}), "やあ")                   # no lang: Japanese, as before
        self.assertEqual(said({"ja": "やあ", "en": "Hello"}, lang="fr"), "Hello")       # a language it lacks: English, then Japanese
        self.assertEqual(said({"ja": "やあ"}, lang="fr"), "やあ")
        self.assertEqual(said({"ko": "안녕"}, lang="fr"), "안녕")                       # else its first
        for bad in ({**me, "links": []}, {**me, "links": [{"label": "x", "href": "javascript:alert(1)"}]}, {**me, "text": {}}, {**me, "href": "../"}):
            with self.subTest(card=bad), self.assertRaises(ValueError):
                pysaiyanweboo.door_html(None, foot=True, links=[bad])
        page = pysaiyanweboo.render_document(trusted_html="<main></main>" + foot, title="t")
        stamped = pysaiyanweboo.stamp_page_size(page)
        size = int(re.search(r'data-page-size title="HTML" data-t="size">📦 (\d+) KB</span>', stamped)[1])
        self.assertEqual(size, round(len(page.encode("utf-8")) / 1024))
        self.assertEqual(pysaiyanweboo.stamp_page_size(stamped).count("📦 "), 1)                                    # rewrites the number
        for bad in ({"links": x}, {"size": True}, {"foot": True, "links": [{"emoji": "x", "label": "x", "href": "javascript:alert(1)"}]},
                    {"foot": True, "links": [{"emoji": "x", "label": "x", "href": "//evil.test/"}]}, {"foot": True, "links": x * 5}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pysaiyanweboo.door_html(DOOR, **bad)
        css = pysaiyanweboo.css_source("door.css")
        self.assertIn("body:has(>.ui-door-foot){min-height:100dvh}.ui-door-foot{position:sticky;top:calc(100dvh - 56px - 1px);bottom:0;z-index:32;", css)   # a short page too
        self.assertEqual([int(px) % 8 for px in re.findall(r"(\d+)px", css[css.index(".ui-door-foot{"):]) if px != "1"], [0] * 12)
        self.assertNotIn(".ui-door-size{display:none}", css)
        door = pysaiyanweboo.js_source("door.js")                           # 📱 and there a heading that leads a name is its emoji; the row it showed stays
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
        doors = pysaiyanweboo.page_doors(page)
        self.assertEqual(doors, [
            {"emoji": "🐦", "label": "X", "href": "https://x.example/me"},
            {"emoji": "🚀", "label": "Aoi", "href": "https://github.com/me/aoi", "path": ["🚀 Projects"]},          # the heading's own link
            {"emoji": "🌐", "label": "Pages", "href": "https://me.example/aoi/", "path": ["🚀 Projects", "Aoi"]},
            {"emoji": "🪐", "label": "仮想エリア", "href": "./tools/#worlds", "path": ["🧰 Tools"]},                # 開く →: the card itself
            {"emoji": "🗼", "label": "パラレル東京", "href": "./tools/#tokyo", "path": ["🧰 Tools", "🪐 仮想エリア"]},
            {"emoji": "🎞", "label": "GIF工房", "href": "./tools/#gif", "path": ["🧰 Tools"]},
            {"emoji": "🎞", "label": "words only", "href": "./plain.html", "path": ["🧰 Tools", "🎞 GIF工房"]},      # its heading's emoji
            {"emoji": "🧰", "label": "me.example/list", "href": "https://me.example/list/", "path": ["🧰 Tools"]}])  # the card ended: its <h3> no longer holds
        spec = {"schema": pysaiyanweboo.DOOR_SCHEMA, "k": 0, "pages": [{"emoji": "🏠", "label": "Home", "href": "./"}, *doors]}
        row = pysaiyanweboo.door_html(spec, compact=True)                   # 🎞 twice: pages under headings may share an emoji
        self.assertIn('<option value="./">🏠 Home</option><option value="https://x.example/me">🐦 X</option><optgroup label="🚀 Projects">'
                      '<option value="https://github.com/me/aoi">🚀 Aoi</option><option value="https://me.example/aoi/">Aoi › 🌐 Pages</option></optgroup>'
                      '<optgroup label="🧰 Tools"><option value="./tools/#worlds">🪐 仮想エリア</option>'
                      '<option value="./tools/#tokyo">🪐 仮想エリア › 🗼 パラレル東京</option>', row)
        self.assertIn('<option value="./plain.html">🎞 GIF工房 › 🎞 words only</option><option value="https://me.example/list/">🧰 me.example/list</option></optgroup></select></div>', row)
        self.assertEqual(pysaiyanweboo.emoji_path("🏠 → 🎞", pysaiyanweboo.door_validate(spec)["pages"]), ["./", "./tools/#gif"])   # the first that has it
        for bad in ([{"emoji": "🅰️", "label": "A", "href": "./a"}, {"emoji": "🅰️", "label": "B", "href": "./b"}],              # no path: one emoji each
                    [{"emoji": "🅰️", "label": "A", "href": "./a", "path": ["1", "2", "3"]}], [{"emoji": "🅰️", "label": "A", "href": "./a", "path": [""]}],
                    [{"emoji": "🅰️", "label": "A", "href": "./a", "path": ["H"]}, {"emoji": "🅱️", "label": "B", "href": "./a", "path": ["H"]}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pysaiyanweboo.door_validate({"schema": pysaiyanweboo.DOOR_SCHEMA, "k": 0, "pages": [{"emoji": "🏠", "label": "Home", "href": "./"}, *bad]})
        self.assertIn('document.createElement("optgroup")', pysaiyanweboo.js_source("door.js"))                 # the page draws the same groups

    def test_the_compact_door_is_the_pulldown_alone(self):
        """🚪 door_html(compact=True): one row for a header or a footer. The same data and options as the panel, none of its words."""
        panel, row = pysaiyanweboo.door_html(DOOR), pysaiyanweboo.door_html(DOOR, compact=True)
        self.assertEqual(panel, pysaiyanweboo.door_html(DOOR, compact=False))
        self.assertTrue(row.startswith('<div class="ui-door ui-door-compact" id="door" data-ui-door data-door-draws="0" data-door="'))
        self.assertTrue(row.endswith("</option></select></div>"))
        data, options = re.compile(r'data-door="([^"]*)"'), re.compile(r'<select class="ui-input" id="door-select" data-door-select>(.*?)</select>')
        self.assertEqual(data.search(row)[1], data.search(panel)[1])
        self.assertEqual(options.search(row)[1], options.search(panel)[1])
        self.assertEqual(row.count("selected disabled"), 1)
        self.assertIn('<label for="door-select" title="Door-to-Door" data-t="door"><span aria-hidden="true">🚪</span><span class="ui-visually-hidden">Door-to-Door</span></label>', row)
        for panel_only in ("<h2", "<h3", "<p", "data-door-draw>", "data-door-status", "data-door-notation", "data-door-path", "ui-panel"):
            self.assertIn(panel_only, panel)
            self.assertNotIn(panel_only, row)
        css, js = pysaiyanweboo.css_source("door.css"), pysaiyanweboo.js_source("door.js")
        self.assertIn(".ui-door-compact{display:flex;align-items:center;gap:8px;box-sizing:border-box;min-height:56px;padding:8px}", css)
        self.assertIn(".ui-visually-hidden{position:absolute;width:1px;height:1px;", pysaiyanweboo.css_source("shared.css"))   # read, not drawn
        self.assertEqual(pysaiyanweboo.COMPONENTS["door"]["css"], ("shared.css", "door.css"))   # 🙈 the shared sheet comes with the door
        self.assertEqual([int(px) % 8 for px in re.findall(r"(\d+)px", css[css.index(".ui-door-compact{"):css.index(".ui-door-foot{")]) if px != "1"], [0, 0, 0, 0, 0])
        self.assertIn('addEventListener("pageshow",fill)', js)                                                   # the way back shows the current page again
        self.assertIn('$("[data-door-draw]")?.addEventListener', js)                                             # the panel's parts are optional


BASE64_CASES = json.loads((Path(__file__).resolve().parent / "fixtures" / "base64_bridge_cases.json").read_text(encoding="utf-8"))
PNG_B64 = BASE64_CASES["cases"][0]["text"]                                                       # a real 2x1 PNG, raw Base64


def shelf_fuzz_texts(count: int = 1200, seed: int = 20261103) -> list[str]:
    """Seeded pasted texts: Markdown-ish lines, URLs, image text with wrapping, odd whitespace, bad padding, wrong labels, case tricks."""
    rng = random.Random(seed)
    spaces = [" ", " ", "\t", "\n", "\r\n", "\r", "\u00a0", "\u3000", "\x85", "\ufeff", "\x1f", "\u2028"]
    words = ["# Title", "## sub", "- item", "* item", "+ item", "> quote", "1. one", "2) two", "```py", "```", "plain words", "**bold**", "~~gone~~", "`code`",
             "[link](http://x.test/a)", "[bad](", "see https://example.com/a?b=c", "https://example.com/a?b=c", "HTTPS://X.TEST/", "http://", "https://a b",
             "\u017fttps://x", "ftp://x/y", "data:image/png;base64," + PNG_B64, "DATA:IMAGE/PNG;BASE64," + PNG_B64, PNG_B64, PNG_B64[:40], "data:text/plain,hi", "####### seven",
             "\u212a", "    indented", "  # two spaces", "#nospace", "-x", "日本語のメモ", "😀", "<b>x</b>", '"quoted"', "a" * 90, "A" * 88]
    out = []
    for _ in range(count):
        parts = [rng.choice(words) for _ in range(rng.randint(1, 6))]
        text = "".join(part + rng.choice(spaces) for part in parts)
        roll = rng.random()
        if roll < 0.12:
            text = " " * rng.randint(1, 3) + text
        elif roll < 0.2:
            text = text.replace("=", "", 1)
        elif roll < 0.25:
            text = text.replace("+", "-").replace("/", "_")
        elif roll < 0.3:
            text = PNG_B64[: rng.randint(1, len(PNG_B64))]
        elif roll < 0.35:
            text = "data:image/" + rng.choice(["png", "jpeg", "jpg", "webp", "gif", "x", ""]) + rng.choice([";base64,", ",", ";charset=utf-8;base64,", ";a=\"b\";base64,"]) + PNG_B64
        out.append(text)
    return out


class ShelfTests(unittest.TestCase):
    """The clipboard shelf's rules: Ironmate's Base64 cases are the golden file for the image reading."""

    def test_ironmate_base64_cases(self):
        self.assertEqual(len(BASE64_CASES["cases"]), 19)
        limit = BASE64_CASES["limits"]["maxInputBytes"]
        self.assertEqual((limit, pysaiyanweboo.shelf_max_chars(limit)), (pysaiyanweboo.SHELF_MAX_IMAGE_BYTES, BASE64_CASES["limits"]["maxBase64Chars"]))
        for case in BASE64_CASES["cases"]:
            with self.subTest(case["id"]):
                got = pysaiyanweboo.decode_image_text(case["text"], limit)
                self.assertEqual(got["ok"], case["expect"] == "ok")
                self.assertEqual(got["format"] if got["ok"] else got["category"], case["result"])

    def test_image_limits_and_text_that_only_looks_like_an_image(self):
        png = pysaiyanweboo.decode_image_text(PNG_B64)
        self.assertEqual((png["format"], png["mime"]), ("png", "image/png"))
        self.assertEqual(png["bytes"], len(base64.b64decode(PNG_B64)))
        self.assertEqual(pysaiyanweboo.decode_image_text(PNG_B64, png["bytes"] - 1), {"ok": False, "category": "too_large"})   # the byte limit is exact
        self.assertTrue(pysaiyanweboo.decode_image_text(PNG_B64, png["bytes"])["ok"])
        self.assertEqual(pysaiyanweboo.decode_image_text("A" * 100, 10), {"ok": False, "category": "too_large"})
        jpeg = base64.b64encode(b"\xff\xd8\xff\xe0" + bytes(20)).decode()
        webp = base64.b64encode(b"RIFF\x00\x00\x00\x00WEBPVP8 " + bytes(8)).decode()
        self.assertEqual([pysaiyanweboo.decode_image_text(x)["format"] for x in (jpeg, webp, "data:image/jpg;base64," + jpeg)], ["jpeg", "webp", "jpeg"])
        self.assertEqual(pysaiyanweboo.decode_image_text("data:image/png;base64," + jpeg), {"ok": False, "category": "mismatch"})
        self.assertEqual(pysaiyanweboo.decode_image_text("data:;base64," + png["data"])["ok"], True)           # no declared type: the bytes decide
        self.assertTrue(pysaiyanweboo.looks_like_image(PNG_B64) and pysaiyanweboo.looks_like_image("data:image/x"))
        self.assertFalse(pysaiyanweboo.looks_like_image("hello world, this is just a sentence that is long enough to look suspicious at first glance!"))
        self.assertFalse(pysaiyanweboo.looks_like_image("A" * 79))
        self.assertEqual(pysaiyanweboo.decode_image_text("\u017fttps"), {"ok": False, "category": "bad_base64"})

    def test_classify_markdown_prompt_and_bundle(self):
        classify = pysaiyanweboo.shelf_classify
        self.assertEqual([classify(t) for t in ("https://example.com/a?b=c", "  HTTP://X.TEST/  ", "https://a b", "http://", "ftp://x/y", "plain", "")],
                         ["url", "url", "text", "text", "text", "text", "text"])
        self.assertEqual([classify(t) for t in ("# T", "  ## T", "    # four spaces", "- a", "> q", "```py", "x\n* y", "[a](b)", "#nospace", "-x", "a [b](c) d")],
                         ["markdown", "markdown", "text", "markdown", "markdown", "markdown", "markdown", "markdown", "text", "text", "markdown"])
        self.assertEqual(pysaiyanweboo.markdown_plain("# T\n> q\n- i\n1. n\n```py\nc `x` **b** ~~s~~ [l](u)\n```"), "T\nq\ni\nn\n\nc x b s l (u)")
        self.assertEqual(pysaiyanweboo.build_prompt({}), "# System Prompt Draft")
        self.assertEqual(pysaiyanweboo.build_prompt({"goal": " G ", "raw": "r", "must": "  "}, {"mime": "image/png", "bytes": 5}),
                         "# System Prompt Draft\n\n## Goal\nG\n\n## Raw source\nr\n\n## Visual reference\nAn image reference is attached in the workbench "
                         "(image/png, 5 bytes).\nUse its layout/content as visual context when the receiving system supports image input.")
        self.assertEqual(pysaiyanweboo.shelf_bundle([{"kind": "text", "text": "a"}, {"kind": "image", "mime": "image/png", "data": "QQ=="}, {"kind": "url", "text": "https://x/"}]),
                         "# Context Bundle\n\n## 1. Text\na\n\n## 2. Image\ndata:image/png;base64,QQ==\n\n## 3. URL\nhttps://x/")

    def test_the_fuzz_corpus_is_varied_and_reproducible(self):
        texts = shelf_fuzz_texts()
        self.assertEqual(texts, shelf_fuzz_texts())
        kinds = {pysaiyanweboo.shelf_classify(t) for t in texts}
        outcomes = {r["format"] if r["ok"] else r["category"] for r in map(pysaiyanweboo.decode_image_text, texts)}
        self.assertEqual(kinds, {"text", "url", "markdown"})
        self.assertGreaterEqual(len(outcomes), 6, outcomes)
        self.assertGreater(sum(map(pysaiyanweboo.looks_like_image, texts)), 100)

    def test_the_page_is_one_file_with_the_filters_in_css(self):
        css = pysaiyanweboo.css_source("shelf.css")
        for kind in pysaiyanweboo.SHELF_KINDS:
            self.assertIn(f'#shelf-kind-{kind}:checked) .ui-shelf-item:not([data-kind="{kind}"]){{display:none}}', css)
        page = pysaiyanweboo.component_document("shelf")
        self.assertEqual(page.count("<script"), 1)
        for needle in ("data-shelf-add", "shelf-sort-manual", "data-shelf-prompt"):
            self.assertIn(needle, page)
        self.assertNotIn("<link", page)


SHOWCASE = pysaiyanweboo.example_data("showcase")


class ShowcaseTests(unittest.TestCase):
    """The app shell: data in, page out; sections switch with radios, so the rules are CSS the generator writes."""

    def test_example_is_valid_and_validation_is_idempotent(self):
        show = pysaiyanweboo.showcase_validate(SHOWCASE)
        self.assertEqual(pysaiyanweboo.showcase_validate(show), show)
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
                pysaiyanweboo.showcase_validate(bad)

    def test_everything_is_escaped_and_every_icon_and_radio_resolves(self):
        hostile = {**SHOWCASE, "title": "<i>t</i>", "emoji": "<b>", "sections": [
            {"id": "a", "label": "<b>A</b>", "icon": "star", "heading": "<script>1</script>", "lead": "<img src=x>", "tags": ["<u>"],
             "cards": [{"icon": "info", "title": "<s>", "body": "<em>b</em>"}], "table": {"columns": ["<x-col>"], "rows": [["<x-cell>"]]}},
            {"id": "b", "label": "B", "icon": "data", "heading": "H"}]}
        html = pysaiyanweboo.showcase_html(hostile)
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
        css = pysaiyanweboo.showcase_css(SHOWCASE)
        for sec in SHOWCASE["sections"]:
            self.assertIn(f'#showcase:has(#showcase-sec-{sec["id"]}:checked) .ui-shell-section:not([data-section="{sec["id"]}"]){{display:none}}', css)
            self.assertIn(f'label[for="showcase-sec-{sec["id"]}"]', css)
        page = pysaiyanweboo.showcase_document(SHOWCASE)
        self.assertEqual(page.count("<script"), 1)                                             # one inline module: ui.js and the two calls
        self.assertIn("bindTheme();bindToggles();", page)
        self.assertNotIn("<link", page)
        for flags, expect in (({"favorite": False, "themes": False}, False), ({}, True)):
            html = pysaiyanweboo.showcase_html({**SHOWCASE, **flags})
            self.assertEqual(("data-ui-toggle" in html, "data-ui-theme-switch" in html), (expect, expect))


CURL_CASES = json.loads((Path(__file__).resolve().parent / "fixtures" / "curl_request_cases.json").read_text(encoding="utf-8"))["cases"]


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
    """The curl import is read by Python and by the page the same way; the golden file is flutter_navigation_basic's own (47 cases)."""

    def test_golden_cases_from_the_flutter_editor(self):
        self.assertEqual(len(CURL_CASES), 47)
        for case in CURL_CASES:
            with self.subTest(case["id"]):
                self.assertEqual(pysaiyanweboo.parse_curl(case["input"]), case["expected"])

    def test_limits_and_errors_never_echo_the_input(self):
        secret = "SECRETXYZ-0123456789"
        fail = lambda text: pysaiyanweboo.parse_curl(text)["errors"]
        edge = "curl http://x/" + "a" * (pysaiyanweboo.CURL_MAX_BYTES - len("curl http://x/"))
        self.assertTrue(pysaiyanweboo.parse_curl(edge)["ok"])                                       # exactly 64 KiB is fine,
        self.assertEqual(fail(edge + "a"), ["httpDraft.curl.error.inputTooLarge"])             # one byte more is not
        self.assertEqual(fail("curl http://x/" + "\u3042" * pysaiyanweboo.CURL_MAX_BYTES), ["httpDraft.curl.error.inputTooLarge"])   # bytes, not characters
        many = lambda n: "curl " + " ".join(f"-s" for _ in range(n - 1))
        self.assertTrue(pysaiyanweboo.parse_curl(many(pysaiyanweboo.CURL_MAX_TOKENS) + " http://x")["errors"] == ["httpDraft.curl.error.tooManyTokens"])
        self.assertEqual(fail("curl http://x/\x00"), ["httpDraft.curl.error.nul"])
        self.assertEqual(fail("curl http://x/\ud800"), ["httpDraft.curl.error.encoding"])
        self.assertEqual(fail(5), ["httpDraft.curl.error.inputType"])
        for text in (f"curl http://x/ | sh {secret}", f"curl -H 'Authorization: Bearer {secret}' $(x)", f"curl -d '{secret}", f"wget {secret}",
                     f"curl -X {secret} http://x", f"curl --{secret} http://x", f"curl http://x/ extra-{secret}", f"curl -d @{secret} http://x"):
            with self.subTest(text[:30]):
                self.assertNotIn(secret, json.dumps(pysaiyanweboo.parse_curl(text)))

    def test_masking_hides_marked_credentials_and_nothing_else(self):
        result = pysaiyanweboo.parse_curl("curl -u me:pw -H 'X-Api-Key: k1' -H 'Cookie: s=2' -H 'Accept: json' -H 'Note: ***' -d 'token=t&a=1' http://x/")
        shown = pysaiyanweboo.mask_curl(result)
        self.assertEqual({h["name"]: h["value"] for h in shown["draft"]["headers"]},
                         {"Authorization": "***", "X-Api-Key": "***", "Cookie": "***", "Accept": "json", "Note": "***"})
        self.assertEqual({f["name"]: (f["value"], f["sensitive"]) for f in shown["draft"]["formFields"]}, {"token": ("t", False), "a": ("1", False)})
        self.assertEqual(result["draft"]["headers"][0]["value"][:6], "Basic ")                      # the original is untouched
        self.assertNotIn("bWU6cHc=", json.dumps(shown))
        self.assertEqual(pysaiyanweboo.mask_curl(pysaiyanweboo.parse_curl("nope"))["draft"], None)
        for name, sensitive in {"Authorization": True, "x-API-KEY": True, "client_secret": True, "My-Key": True, "X_Token": True,
                                "Accept": False, "Keyboard": False, "Content-Type": False, "\uff21uthorization": True}.items():
            self.assertEqual(pysaiyanweboo._curl_sensitive(name), sensitive, name)

    def test_the_fuzz_corpus_is_varied_and_reproducible(self):
        inputs = curl_fuzz_inputs()
        self.assertEqual(inputs, curl_fuzz_inputs())
        results = [pysaiyanweboo.parse_curl(text) for text in inputs]
        self.assertGreater(sum(r["ok"] for r in results), 400)                                   # plenty of successful parses ...
        self.assertGreater(len({e for r in results for e in r["errors"]}), 8)                    # ... and many different failures
        self.assertGreater(len({r["draft"]["bodyMode"] for r in results if r["ok"]}), 3)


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
            pysaiyanweboo.theme_wall_document(-1)
        with patch("sys.stdin.read", side_effect=AssertionError("unexpected stdin read")), patch("sys.stderr", new=io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                pysaiyanweboo.main(["--theme-wall", "-1"])
            self.assertEqual(error.exception.code, 2)


PHOTO_FIXTURE = json.loads((Path(__file__).resolve().parent / "fixtures" / "photo_import_cases.json").read_text(encoding="utf-8"))
PHOTO_CASES = {case["id"]: case for case in PHOTO_FIXTURE["cases"]}


def photo_file(case_id):
    data = PHOTO_CASES[case_id]["data"]
    return base64.b64decode(data) if data else b""


def photo_pillow_engine(data):
    """An engine to decode with: Pillow, fully (so a truncated file fails), as ``(width, height)`` or ``None``."""
    import io
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            return image.size
    except Exception:
        return None


class PhotoSniffTests(unittest.TestCase):
    """Format hints, with flutter_navigation_basic's Dart sniff tests and Pillow as the oracle."""

    def test_the_fixtures_are_the_bytes_that_were_copied(self):
        import hashlib
        for case in PHOTO_FIXTURE["cases"]:
            if case["data"]:
                with self.subTest(case["id"]):
                    self.assertEqual(hashlib.sha256(photo_file(case["id"])).hexdigest(), case["sha256"])
                    self.assertEqual(len(photo_file(case["id"])), case["bytes"])
        self.assertEqual(PHOTO_FIXTURE["limits"], {"maxInputBytes": pysaiyanweboo.PHOTO_MAX_BYTES, "maxPixels": pysaiyanweboo.PHOTO_MAX_PIXELS, "maxDocumentLongEdge": pysaiyanweboo.PHOTO_MAX_EDGE})
        self.assertEqual(tuple(PHOTO_FIXTURE["outcomeVocabulary"]), pysaiyanweboo.PHOTO_OUTCOMES)

    def test_the_dart_sniff_tests(self):
        w = pysaiyanweboo
        kinds = {"png_opaque_2x2": None, "png_opaque_64x32": "png", "png_alpha_64x32": "png", "png_markers_64x32": "png", "jpeg_baseline_markers_64x32": "jpeg",
                 "webp_lossy_64x32": "webp", "webp_lossless_64x32": "webp", "webp_alpha_8x4": "webp", "gif_still_1x1": "gif", "avif_ftyp_only": "avif",
                 "heic_synthetic_markers_64x32": "heic", "empty": "empty", "png_truncated": "png", "png_claim_10000x10000": "png"}
        for case_id, kind in kinds.items():
            if kind:
                with self.subTest(case_id):
                    self.assertEqual(w.photo_sniff(photo_file(case_id))["kind"], kind)
        for brand in ("heic", "heif", "mif1", "msf1", "heix"):
            info = w.photo_sniff(photo_file(f"heic_ftyp_{brand}"))
            self.assertEqual((info["kind"], info["brand"], info["label"]), ("heic", brand, "HEIC"))
        self.assertEqual(w.photo_sniff(photo_file("avif_ftyp_only"))["brand"], "avif")
        self.assertEqual(w.photo_sniff(b"")["label"], "empty")
        self.assertEqual(w.photo_sniff(bytes([1, 2, 3, 4]))["kind"], "unknown")
        self.assertEqual([w.photo_sniff(photo_file(i))["label"] for i in ("png_markers_64x32", "jpeg_baseline_markers_64x32", "webp_lossy_64x32", "gif_still_1x1")],
                         ["PNG", "JPEG", "WebP", "GIF"])
        self.assertTrue(w.photo_sniff(photo_file("jpeg_progressive_markers_64x32"))["progressive"])
        self.assertFalse(w.photo_sniff(photo_file("jpeg_baseline_markers_64x32"))["progressive"])
        for orientation in range(1, 9):
            with self.subTest(orientation=orientation):
                info = w.photo_sniff(photo_file(f"jpeg_exif_orientation_{orientation}_markers_64x32"))
                self.assertEqual((info["kind"], info["orientation"]), ("jpeg", orientation))
        self.assertIsNone(w.photo_sniff(photo_file("jpeg_baseline_markers_64x32"))["orientation"])
        for tail in (b"\x00" * 3, b"\x89PNG", b"RIFF\0\0\0\0WEB", b"GIF8", b"GIF87a", b"\xff\xd8"):
            self.assertIn(w.photo_sniff(tail)["kind"], ("gif", "unknown", "png", "jpeg", "webp"))

    def test_marker_scanning_like_the_dart_tests(self):
        base = photo_file("jpeg_exif_orientation_6_markers_64x32")
        xmp = "http://ns.adobe.com/xap/1.0/\u0000<x/>".encode("latin-1")
        length = len(xmp) + 2
        with_xmp = base[:2] + bytes([0xFF, 0xE1, length >> 8, length & 0xFF]) + xmp + base[2:]
        self.assertEqual(pysaiyanweboo.photo_sniff(with_xmp)["orientation"], 6)                    # an XMP APP1 before the EXIF one
        self.assertEqual(pysaiyanweboo.photo_sniff(base[:2] + b"\xff\xff" + base[2:])["orientation"], 6)   # fill bytes before a marker
        self.assertEqual(pysaiyanweboo.photo_sniff(base[:2] + b"\xff\xff" + base[2:])["kind"], "jpeg")

    @staticmethod
    def jpeg_with(marker, width=640, height=480):
        sof = bytes([0xFF, marker, 0, 17, 8, height >> 8, height & 255, width >> 8, width & 255, 3, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1])
        return b"\xff\xd8" + b"\xff\xe0\x00\x04\x00\x00" + sof + b"\xff\xd9"

    def test_every_start_of_frame_marker(self):
        for marker in range(0xC0, 0xD0):
            data = self.jpeg_with(marker)
            with self.subTest(marker=hex(marker)):
                self.assertEqual(pysaiyanweboo.photo_sniff(data)["progressive"], marker in (0xC2, 0xC6, 0xCA, 0xCE))        # Huffman or arithmetic progressive; the rest scan on
                self.assertEqual(pysaiyanweboo.photo_header_size(data), (640, 480) if marker not in (0xC4, 0xC8, 0xCC) else None)   # DHT, JPG and DAC are not frames
        self.assertEqual(pysaiyanweboo.photo_header_size(self.jpeg_with(0xC0, 65535, 65535)), (65535, 65535))

    def test_progressive_and_orientation_agree_with_pillow(self):
        import io
        from PIL import Image
        for case in PHOTO_FIXTURE["cases"]:
            if case["format"] != "jpeg":
                continue
            with self.subTest(case["id"]):
                data = photo_file(case["id"])
                with Image.open(io.BytesIO(data)) as image:
                    self.assertEqual(pysaiyanweboo.photo_sniff(data)["progressive"], bool(image.info.get("progressive")))
                    self.assertEqual(pysaiyanweboo.photo_sniff(data)["orientation"], image.getexif().get(0x0112))

    def test_orientation_is_neutralised_in_two_bytes_only(self):
        for orientation in range(1, 9):
            data = photo_file(f"jpeg_exif_orientation_{orientation}_markers_64x32")
            neutral = pysaiyanweboo.photo_neutralize_orientation(data)
            with self.subTest(orientation=orientation):
                self.assertEqual(len(neutral), len(data))
                self.assertEqual(pysaiyanweboo.photo_sniff(neutral)["orientation"], 1)
                self.assertLessEqual(sum(a != b for a, b in zip(data, neutral)), 1 if orientation > 1 else 0)
                self.assertEqual(pysaiyanweboo.photo_neutralize_orientation(neutral), neutral)
        for case_id in ("png_markers_64x32", "jpeg_baseline_markers_64x32", "empty", "heic_ftyp_heic"):
            self.assertEqual(pysaiyanweboo.photo_neutralize_orientation(photo_file(case_id)), photo_file(case_id))
        big = bytearray(photo_file("jpeg_exif_orientation_6_markers_64x32"))                  # big-endian TIFF: the value is 00 06
        self.assertEqual(pysaiyanweboo.photo_sniff(bytes(big))["orientation_big_endian"] in (True, False), True)

    def test_damaged_files_never_raise(self):
        rng = random.Random(5)
        for case in PHOTO_FIXTURE["cases"]:
            data = photo_file(case["id"]) if case["data"] else b""
            variants = [data[:n] for n in range(0, len(data) + 1, max(1, len(data) // 60))]
            for _ in range(40):
                mutated = bytearray(data)
                for _ in range(rng.randint(1, 4)):
                    if mutated:
                        mutated[rng.randrange(len(mutated))] = rng.randrange(256)
                variants.append(bytes(mutated))
            for variant in variants:
                info = pysaiyanweboo.photo_sniff(variant)
                self.assertIn(info["kind"], pysaiyanweboo.PHOTO_LABELS)
                self.assertIn(info["orientation"], (None, 1, 2, 3, 4, 5, 6, 7, 8))
                size = pysaiyanweboo.photo_header_size(variant)
                self.assertTrue(size is None or (len(size) == 2 and all(isinstance(v, int) and v >= 0 for v in size)), (case["id"], size))
                self.assertEqual(len(pysaiyanweboo.photo_neutralize_orientation(variant)), len(variant))
                pysaiyanweboo.photo_decide(variant, photo_pillow_engine)


class PhotoImportTests(unittest.TestCase):
    """Header sizes, the pixel budget, the order of checks and the stored size."""

    def test_header_sizes_equal_pillows_for_every_fixture(self):
        import io
        from PIL import Image
        for case in PHOTO_FIXTURE["cases"]:
            if not case["data"] or case["format"] in ("heic", "avif", "empty") or case["id"] in ("png_claim_10000x10000", "png_truncated"):
                continue
            with self.subTest(case["id"]):
                with Image.open(io.BytesIO(photo_file(case["id"]))) as image:
                    self.assertEqual(pysaiyanweboo.photo_header_size(photo_file(case["id"])), image.size)
        self.assertEqual(pysaiyanweboo.photo_header_size(photo_file("png_claim_10000x10000")), (10000, 10000))
        self.assertEqual(pysaiyanweboo.photo_header_size(photo_file("png_truncated")), (64, 32))      # cut after the sizes: the header alone cannot tell it is damaged
        for case_id in ("heic_ftyp_heic", "heic_synthetic_markers_64x32", "avif_ftyp_only", "empty"):
            self.assertIsNone(pysaiyanweboo.photo_header_size(photo_file(case_id)))

    def test_pictures_made_by_pillow_in_every_format_agree(self):
        import io
        from PIL import Image
        rng = random.Random(11)
        sizes = [(1, 1), (1, 2), (2, 1), (16383, 1), (1, 16383), (255, 256), (257, 255), (640, 480)] + [(rng.randint(1, 300), rng.randint(1, 300)) for _ in range(30)]
        for width, height in sizes:
            rgb = Image.frombytes("RGB", (width, height), bytes(rng.randrange(256) for _ in range(3 * width * height)) if width * height <= 4096 else bytes(3 * width * height))
            rgba = rgb.convert("RGBA")
            rgba.putalpha(Image.frombytes("L", (width, height), bytes(rng.randrange(256) for _ in range(width * height)) if width * height <= 4096 else bytes(width * height)))
            made = {"png": (rgb, "PNG", {}), "png-rgba": (rgba, "PNG", {}), "gif": (rgb.convert("P"), "GIF", {}), "jpeg": (rgb, "JPEG", {"quality": 70}),
                    "jpeg-progressive": (rgb, "JPEG", {"progressive": True}), "webp-lossy": (rgb, "WEBP", {"quality": 60}),
                    "webp-lossless": (rgb, "WEBP", {"lossless": True}), "webp-alpha-lossy": (rgba, "WEBP", {"quality": 60}),
                    "webp-alpha-lossless": (rgba, "WEBP", {"lossless": True}), "webp-exif": (rgb, "WEBP", {"exif": b"Exif\x00\x00MM\x00*\x00\x00\x00\x08\x00\x00\x00\x00\x00\x00"})}
            for name, (image, fmt, options) in made.items():
                if fmt == "WEBP" and max(width, height) > 16383:
                    continue
                buffer = io.BytesIO()
                image.save(buffer, fmt, **options)
                with self.subTest(size=(width, height), format=name):
                    self.assertEqual(pysaiyanweboo.photo_header_size(buffer.getvalue()), (width, height))
                    self.assertEqual(pysaiyanweboo.photo_sniff(buffer.getvalue())["kind"], {"png": "png", "png-rgba": "png", "gif": "gif", "jpeg": "jpeg", "jpeg-progressive": "jpeg"}.get(name, "webp"))
        built = pysaiyanweboo.photo_png(3, 2, bytes(range(24)))
        with Image.open(io.BytesIO(built)) as image:
            image.load()
            self.assertEqual((image.size, image.mode, list(image.tobytes())), ((3, 2), "RGBA", list(range(24))))
        self.assertEqual(pysaiyanweboo.photo_header_size(pysaiyanweboo.photo_png(40001, 1)), (40001, 1))
        with self.assertRaises(ValueError):
            pysaiyanweboo.photo_png(2, 2, b"short")

    def test_a_png_must_reach_iend(self):
        import io
        from PIL import Image
        for case in PHOTO_FIXTURE["cases"]:
            if case["format"] == "png" and case["data"]:
                with self.subTest(case["id"]):
                    self.assertEqual(pysaiyanweboo.photo_png_complete(photo_file(case["id"])), case["id"] != "png_truncated")
        whole = io.BytesIO()
        Image.new("RGB", (9, 7), (1, 2, 3)).save(whole, "PNG")
        data = whole.getvalue()
        self.assertTrue(pysaiyanweboo.photo_png_complete(data))
        self.assertTrue(pysaiyanweboo.photo_png_complete(data + b"trailing bytes"))                  # what follows IEND is not the picture's business
        for n in range(len(data)):
            self.assertFalse(pysaiyanweboo.photo_png_complete(data[:n]), n)                          # every cut-off copy is refused
        self.assertFalse(pysaiyanweboo.photo_png_complete(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x00IEND" + b"\x00" * 4))   # IEND before IHDR
        self.assertFalse(pysaiyanweboo.photo_png_complete(data[:8] + b"\xff\xff\xff\xff" + data[12:]))          # a length larger than the file
        cut = pysaiyanweboo.photo_decide(data[:-5], lambda d: (9, 7))                                  # whatever the engine would say
        self.assertEqual((cut["outcome"], cut["message"]), ("rejected:undecodable", "That image format could not be decoded."))
        self.assertTrue(pysaiyanweboo.photo_decide(data, lambda d: (9, 7))["ok"])

    def test_the_png_probe_is_a_2x2_picture_and_probes_are_what_they_claim(self):
        import io
        from PIL import Image
        probes = {p["id"]: p for p in pysaiyanweboo.photo_probes()}
        self.assertEqual(list(probes), ["png", "jpeg", "jpeg_exif_orientation_6", "webp_lossy", "webp_lossless", "webp_alpha", "gif", "avif", "heic"])
        png = base64.b64decode(probes["png"]["data"])
        with Image.open(io.BytesIO(png)) as image:
            image.load()
            self.assertEqual((image.size, list(image.convert("RGBA").tobytes())), ((2, 2), [255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 0, 128]))
        self.assertEqual(pysaiyanweboo.photo_header_size(png), (2, 2))
        for probe in probes.values():
            data = base64.b64decode(probe["data"])
            self.assertEqual("image/" + pysaiyanweboo.photo_sniff(data)["kind"], probe["mime"])
            if probe["id"] != "heic":
                with Image.open(io.BytesIO(data)) as image:
                    image.load()
        self.assertEqual(pysaiyanweboo.photo_sniff(base64.b64decode(probes["jpeg_exif_orientation_6"]["data"]))["orientation"], 6)
        self.assertEqual(pysaiyanweboo.photo_sniff(base64.b64decode(probes["heic"]["data"]))["brand"] in pysaiyanweboo.PHOTO_HEIC_BRANDS, True)

    def test_the_decision_order_reproduces_what_flutter_measured(self):
        for case in PHOTO_FIXTURE["cases"]:
            expected = case["flutter_test_ci"]
            if expected in (None, "not_verified"):
                continue
            with self.subTest(case["id"]):
                result = pysaiyanweboo.photo_decide(photo_file(case["id"]), photo_pillow_engine)
                self.assertEqual(result["outcome"], expected)
                self.assertIn(result["outcome"], pysaiyanweboo.PHOTO_OUTCOMES)
                self.assertEqual(result["ok"], expected == "supported")
        ok = pysaiyanweboo.photo_decide(photo_file("png_markers_64x32"), photo_pillow_engine)
        self.assertEqual((ok["format"], ok["width"], ok["height"], ok["document"], ok["message"], ok["meta"]), ("PNG", 64, 32, (43, 21), "Image loaded", "PNG · 64 × 32"))

    def test_bytes_declared_type_and_pixel_edges(self):
        w = pysaiyanweboo
        self.assertEqual([w.photo_reject_bytes(n) for n in (0, 1, w.PHOTO_MAX_BYTES, w.PHOTO_MAX_BYTES + 1)], ["empty", None, None, "tooLargeBytes"])
        self.assertEqual(w.photo_decide(bytes(w.PHOTO_MAX_BYTES + 1))["outcome"], "rejected:tooLargeBytes")                      # the runtime case in cases.json
        self.assertEqual([w.photo_reject_size(*s) for s in ((8000, 5000), (8000, 5001), (10000, 10000), (1, 0), (0, 5), (-1, 5), (40_000_000, 1), (1, 40_000_001))],
                         [None, "tooManyPixels", "tooManyPixels", "undecodable", "undecodable", "undecodable", None, "tooManyPixels"])
        png = photo_file("png_markers_64x32")
        self.assertTrue(w.photo_decide(png, photo_pillow_engine, "image/png")["ok"])
        self.assertTrue(w.photo_decide(png, photo_pillow_engine, "")["ok"])
        self.assertTrue(w.photo_decide(png, photo_pillow_engine, "image/x-unknown")["ok"])
        for declared in ("application/octet-stream", "text/plain", "video/mp4"):
            refused = w.photo_decide(png, photo_pillow_engine, declared)
            self.assertEqual((refused["outcome"], refused["reason"], refused["message"]), ("rejected:undecodable", "unsupportedFormat", "That image format could not be decoded."))
        self.assertEqual(w.photo_decide(b"", None, "application/pdf")["reason"], "unsupportedFormat")                           # the declared type is looked at first, as in Flutter
        self.assertEqual(w.photo_decide(w.photo_png(10000, 10000), lambda d: (_ for _ in ()).throw(AssertionError("decoded before the pixel budget")))["outcome"], "rejected:tooManyPixels")
        self.assertEqual(w.photo_decide(png, lambda d: (9000, 9000))["outcome"], "rejected:tooManyPixels")                      # an engine size over budget, as for HEIC
        self.assertEqual(w.photo_decide(png, lambda d: (0, 0))["outcome"], "rejected:undecodable")
        self.assertEqual(w.photo_decide(bytes([7, 7, 7]), lambda d: (4, 4), "image/avif")["format"], "AVIF")                     # no magic bytes: the declared type names it
        self.assertEqual(w.photo_decide(bytes([7, 7, 7]), lambda d: (4, 4))["format"], "IMAGE")
        self.assertEqual(w.photo_decide(photo_file("heic_ftyp_heic"))["message"], w.PHOTO_MESSAGES["heicUnsupported"])
        self.assertEqual(sorted(w.PHOTO_MESSAGES), sorted(set(w.PHOTO_MESSAGES)))
        for rejection in ("empty", "tooLargeBytes", "tooManyPixels", "undecodable", "heicConversionFailed"):
            failure = w.photo_failure(rejection)
            self.assertIn(failure["reason"], w.PHOTO_MESSAGES)
            self.assertIn(failure["outcome"], w.PHOTO_OUTCOMES)

    def test_document_size_golden_values_and_exact_arithmetic(self):
        from fractions import Fraction
        w = pysaiyanweboo
        self.assertEqual([w.photo_document_size(*s) for s in ((64, 32), (1, 1), (2, 2), (3, 3), (1080, 1920), (1920, 1080), (8000, 6000), (6000, 8000), (24576, 3), (4096, 4096), (40000000, 1))],
                         [(43, 21), (1, 1), (1, 1), (2, 2), (720, 1280), (1280, 720), (4096, 3072), (3072, 4096), (4096, 1), (2731, 2731), (4096, 1)])

        def exact(width, height):                                                         # the same rules in exact rational arithmetic
            half_up = lambda x: math.floor(x + Fraction(1, 2))
            tw, th = (min(max(half_up(Fraction(2, 3) * v), 1), v) for v in (width, height))
            long_edge = max(tw, th)
            if long_edge > 4096:
                fit = Fraction(4096, long_edge)
                tw, th = (min(max(half_up(v * fit), 1), s) for v, s in ((tw, width), (th, height)))
            return tw, th
        rng = random.Random(3)
        sizes = [(a, b) for a in (1, 2, 3, 4, 5, 63, 64, 1000, 4095, 4096, 4097, 6143, 6144, 6145, 7000) for b in (1, 2, 3, 7, 64, 1000, 4096, 6144, 9000)]
        sizes += [(rng.randint(1, 12000), rng.randint(1, 12000)) for _ in range(3000)]
        for size in sizes:
            self.assertEqual(w.photo_document_size(*size), exact(*size), size)
            tw, th = w.photo_document_size(*size)
            self.assertTrue(1 <= tw <= size[0] and 1 <= th <= size[1] and max(tw, th) <= 4096, size)


class PhotoOrientationTests(unittest.TestCase):
    """EXIF Orientation 1-8: the table, the turn the page applies, and Pillow's own transposes as the oracle."""

    def test_the_operation_table_from_the_dart_tests(self):
        w = pysaiyanweboo
        self.assertEqual([w.photo_orientation_op(o) for o in (0, 1, 9, -1, True, None, 2.0)], [None] * 7)
        self.assertEqual([tuple(w.photo_orientation_op(o).values()) for o in range(2, 9)],
                         [("flipX", 0, True, False), ("rotate", 180, False, False), ("flipY", 0, False, True), ("transpose", 90, True, False),
                          ("rotate", 90, False, False), ("transverse", -90, True, False), ("rotate", -90, False, False)])
        self.assertEqual([w.photo_oriented_size(64, 32, o) for o in range(1, 9)], [(64, 32)] * 4 + [(32, 64)] * 4)

    def test_the_matrix_turns_a_picture_like_pillows_transposes(self):
        from PIL import Image
        methods = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
                   6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE, 8: Image.Transpose.ROTATE_90}
        for width, height in ((5, 3), (1, 1), (2, 7), (64, 32)):
            image = Image.new("RGB", (width, height))
            image.putdata([(x * 3 % 256, y * 5 % 256, (x + y * width) % 256) for y in range(height) for x in range(width)])
            for orientation in range(1, 9):
                expected = image if orientation == 1 else image.transpose(methods[orientation])
                a, b, c, d, e, f = pysaiyanweboo.photo_orientation_matrix(orientation, width, height)
                self.assertEqual(expected.size, pysaiyanweboo.photo_oriented_size(width, height, orientation))
                for y in range(height):
                    for x in range(width):
                        tx, ty = math.floor(a * (x + .5) + c * (y + .5) + e), math.floor(b * (x + .5) + d * (y + .5) + f)
                        self.assertEqual(expected.getpixel((tx, ty)), image.getpixel((x, y)), (width, height, orientation, x, y))
        self.assertEqual(pysaiyanweboo.photo_orientation_matrix(0, 4, 4), (1, 0, 0, 1, 0, 0))
        self.assertEqual(pysaiyanweboo.photo_orientation_matrix(99, 4, 4), (1, 0, 0, 1, 0, 0))

    def test_neutralised_files_turned_by_the_matrix_equal_pillows_exif_transpose(self):
        import io
        from PIL import Image, ImageOps
        for orientation in range(1, 9):
            data = photo_file(f"jpeg_exif_orientation_{orientation}_markers_64x32")
            with Image.open(io.BytesIO(data)) as original:
                expected = ImageOps.exif_transpose(original).convert("RGB")
            with Image.open(io.BytesIO(pysaiyanweboo.photo_neutralize_orientation(data))) as stored:
                stored = stored.convert("RGB")
            width, height = stored.size
            a, b, c, d, e, f = pysaiyanweboo.photo_orientation_matrix(orientation, width, height)
            upright = Image.new("RGB", pysaiyanweboo.photo_oriented_size(width, height, orientation))
            for y in range(height):
                for x in range(width):
                    upright.putpixel((math.floor(a * (x + .5) + c * (y + .5) + e), math.floor(b * (x + .5) + d * (y + .5) + f)), stored.getpixel((x, y)))
            with self.subTest(orientation=orientation):
                self.assertEqual(upright.size, expected.size)
                self.assertEqual(upright.tobytes(), expected.tobytes())


class PhotoGeometryTests(unittest.TestCase):
    """Rectangles, shapes and hit targets: the Dart tests' numbers, and the identities that hold for every box."""

    def test_the_dart_rectangle_tests(self):
        w, R = pysaiyanweboo, pysaiyanweboo.photo_rect
        self.assertEqual(w.photo_rect_sanitized(w.PHOTO_INITIAL_RECT), R(0.2, 0.2, 0.8, 0.8))
        tiny = w.photo_rect_sanitized(R(0.1, 0.1, 0.12, 0.11))
        self.assertGreaterEqual(tiny["right"] - tiny["left"], 0.04 - 1e-12)
        self.assertGreaterEqual(tiny["bottom"] - tiny["top"], 0.04 - 1e-12)
        moved = w.photo_rect_translated(w.PHOTO_INITIAL_RECT, 0.9, -0.5)
        self.assertTrue(moved["left"] >= 0 and moved["top"] >= 0 and moved["right"] <= 1 and moved["bottom"] <= 1)
        resized = w.photo_rect_resized(w.PHOTO_INITIAL_RECT, "bottomRight", -0.1, -0.1)
        for key, value in (("right", 0.7), ("bottom", 0.7), ("left", 0.2), ("top", 0.2)):
            self.assertAlmostEqual(resized[key], value, places=9)
        self.assertEqual(w.photo_rect_from_diagonal(.5, .5, .8, .9), R(.5, .5, .8, .9))
        self.assertEqual(w.photo_rect_from_diagonal(.5, .5, .2, .1), R(.2, .1, .5, .5))
        self.assertEqual(w.photo_rect_from_diagonal(.5, .5, .7, .2), R(.5, .2, .7, .5))
        self.assertEqual(w.photo_rect_from_diagonal(.5, .5, .1, .75), R(.1, .5, .5, .75))
        self.assertEqual(w.photo_rect_from_diagonal(-1, 2, 3, -4), R(0, 0, 1, 1))
        self.assertEqual(w.photo_rect_text(R(0.2, 0.2, 0.8, 0.8)), "left: 0.2000\ntop: 0.2000\nright: 0.8000\nbottom: 0.8000")
        self.assertEqual(w.photo_rect_csv(R(1 / 3, 0.00005, 0.99995, 1)), "0.3333, 0.0001, 1.0000, 1.0000")
        with self.assertRaises(ValueError):
            w.photo_rect_resized(w.PHOTO_INITIAL_RECT, "middle", 0, 0)

    def test_the_dart_geometry_table(self):
        w, R = pysaiyanweboo, pysaiyanweboo.photo_rect
        cases = [(R(0.2, 0.2, 0.8, 0.8), [(0.5, 0.2), (0.8, 0.5), (0.5, 0.8), (0.2, 0.5)], (0.5, 0.5, 0.3), [(0.5, 0.2), (0.8, 0.8), (0.2, 0.8)], [(0.65, 0.5), (0.5, 0.8), (0.35, 0.5)], (0.5, 0.5)),
                 (R(0.1, 0.25, 0.9, 0.55), [(0.5, 0.25), (0.9, 0.4), (0.5, 0.55), (0.1, 0.4)], (0.5, 0.4, 0.15), [(0.5, 0.25), (0.9, 0.55), (0.1, 0.55)], [(0.7, 0.4), (0.5, 0.55), (0.3, 0.4)], None)]
        pairs = lambda points: [(p["x"], p["y"]) for p in points]
        for box, rect_mids, circle, vertices, tri_mids, crossing in cases:
            for got, want in zip(pairs(w.photo_rect_edge_midpoints(box)) + pairs(w.photo_triangle(box)) + pairs(w.photo_triangle_midpoints(box)), rect_mids + vertices + tri_mids):
                self.assertAlmostEqual(got[0], want[0], places=9)
                self.assertAlmostEqual(got[1], want[1], places=9)
            c = w.photo_circle(box)
            for got, want in zip((c["cx"], c["cy"], c["radius"]), circle):
                self.assertAlmostEqual(got, want, places=9)
            hit = w.photo_segment_intersection(box["left"], box["top"], box["right"], box["bottom"], box["left"], box["bottom"], box["right"], box["top"])
            if crossing:
                self.assertAlmostEqual(hit["x"], crossing[0], places=9)
                self.assertAlmostEqual(hit["y"], crossing[1], places=9)
        hit = w.photo_segment_intersection(0, 0, 1, 1, 0, 1, 1, 0)
        self.assertEqual((hit["x"], hit["y"]), (0.5, 0.5))
        self.assertIsNone(w.photo_segment_intersection(0, 0, 1, 0, 0, 1, 1, 1))              # parallel
        self.assertIsNone(w.photo_segment_intersection(0, 0, 1, 1, 2, 0, 3, 0))              # misses
        box = R(0.2, 0.2, 0.8, 0.8)
        self.assertIn("radius:", w.photo_describe(box, "circle"))
        self.assertIn("apex:", w.photo_describe(box, "triangle"))
        self.assertEqual(w.photo_describe(box, "rectangle").splitlines()[0:2], ["shape: rectangle", "left: 0.2000"])
        self.assertEqual(w.photo_describe(box, "circle"), "shape: circle\ncx: 0.5000\ncy: 0.5000\nradius: 0.3000")
        with self.assertRaises(ValueError):
            w.photo_describe(box, "star")
        self.assertFalse(w.photo_shape_contains(box, "circle", 0.21, 0.21))
        self.assertTrue(w.photo_shape_contains(box, "circle", 0.5, 0.5))
        self.assertFalse(w.photo_shape_contains(box, "triangle", 0.21, 0.21))
        self.assertTrue(w.photo_shape_contains(box, "triangle", 0.5, 0.5))
        self.assertTrue(w.photo_shape_contains(box, "triangle", 0.33, 0.5, slop=0.05))      # the stroke grab: 0.018 outside the left edge
        self.assertFalse(w.photo_shape_contains(box, "triangle", 0.2, 0.5, slop=0.05))      # 0.134 outside it
        self.assertTrue(w.photo_shape_contains(box, "rectangle", 0.19, 0.5, slop=0.02))

    def test_hit_targets_and_the_export_numbers(self):
        w, R = pysaiyanweboo, pysaiyanweboo.photo_rect
        box = R(0.25, 0.25, 0.75, 0.75)                                                    # 400 x 400 canvas: the frame spans 100..300
        grabbed = {(100, 100): "topLeft", (301, 99): "topRight", (95, 305): "bottomLeft", (310, 300): "bottomRight", (100, 200): "left", (300, 200): "right", (200, 100): "top",
                   (200, 300): "bottom", (200, 200): "move", (110, 110): "topLeft", (104, 200): "left", (150, 150): "move", (50, 50): None, (200, 340): None}
        for point, handle in grabbed.items():
            self.assertEqual(w.photo_hit_handle(box, 400, 400, *point), handle, point)
        tiny = R(0.5, 0.5, 0.54, 0.54)                                                     # 16 x 16: every point is within 18 of some corner; corners are tried in order
        self.assertEqual(w.photo_hit_handle(tiny, 400, 400, 208, 208), "topLeft")
        self.assertEqual(w.photo_hit_handle(tiny, 400, 400, 215, 215), "topRight")
        self.assertEqual(w.photo_hit_handle(R(0.5, 0.5, 0.58, 0.58), 400, 400, 230, 230), "bottomRight")
        frames = [{"id": "bottom", "rect": R(0.2, 0.2, 0.8, 0.8), "shape": "rectangle"}, {"id": "top", "rect": R(0.15, 0.15, 0.45, 0.45), "shape": "rectangle"}]
        self.assertEqual(w.photo_hit_frame(frames, 400, 300, 88, 66)["id"], "top")
        self.assertEqual(w.photo_hit_frame(frames, 400, 300, 300, 200)["id"], "bottom")
        self.assertIsNone(w.photo_hit_frame(frames, 400, 300, 10, 10))
        self.assertIsNone(w.photo_hit_frame(frames, 0, 300, 10, 10))
        stamps = [{"id": "a", "x": 0.5, "y": 0.5, "scale": 1}, {"id": "b", "x": 0.5, "y": 0.5, "scale": 3}]
        self.assertEqual(w.photo_hit_stamp(stamps, 400, 300, 210, 150)["id"], "b")           # both are hit: topmost wins
        self.assertEqual(w.photo_hit_stamp(stamps[:1], 400, 300, 200 + 18, 150)["id"], "a")  # at least 18 pixels
        self.assertIsNone(w.photo_hit_stamp(stamps[:1], 400, 300, 200 + 18.5, 150))
        self.assertEqual(w.photo_hit_stamp(stamps[1:], 400, 300, 200 + 44, 150)["id"], "b")  # 300 * 0.05 * 3 = 45
        self.assertEqual([w.photo_export_size(*s) for s in ((760, 280), (400.25, 300.2), (0.1, 0.1), (3000, 100), (1, 1))], [(1520, 560), (801, 600), (1, 1), (4096, 200), (2, 2)])
        self.assertEqual(w.photo_contain_rect(100, 50, 400, 400), (0, 100, 400, 200))
        self.assertEqual(w.photo_contain_rect(50, 100, 400, 400), (100, 0, 200, 400))
        self.assertEqual(w.photo_contain_rect(200, 100, 400, 200), (0, 0, 400, 200))
        self.assertEqual([w.photo_stamp_px(400, 300, s) for s in (1, 0.1, 0.4, 3, 9)], [30.0, 12.0, 12.0, 90.0, 90.0])


class PhotoStudioTests(unittest.TestCase):
    """Undo history and the editing state machine, with the Dart history and canvas tests as the oracle."""

    @staticmethod
    def state(**changes):
        return {"image": None, "frames": [], "selected_frame": None, "draft_color": "#7e57c2", "draft_shape": None, "stamps": [], "selected_stamp": None, "stamp_scale": 1, **changes}

    def test_the_dart_history_tests(self):
        h = pysaiyanweboo.PhotoHistory()
        before = self.state(frames=[{"id": "frame-a", "rect": pysaiyanweboo.PHOTO_INITIAL_RECT, "shape": "rectangle", "color": "#7e57c2"}])
        after = {**before, "frames": [{**before["frames"][0], "rect": pysaiyanweboo.photo_rect(.1, .1, .9, .9)}], "selected_frame": "frame-a"}
        h.begin_gesture(before)
        self.assertTrue(h.end_gesture(after))
        self.assertEqual((h.depth, h.can_undo), (1, True))
        self.assertEqual(h.undo(after), before)
        self.assertEqual((h.depth, h.can_redo), (0, True))
        state = self.state(draft_color="#e53935")
        h = pysaiyanweboo.PhotoHistory()
        h.begin_gesture(state)
        self.assertFalse(h.end_gesture(state))
        self.assertFalse(h.record_change(state, state))
        self.assertEqual((h.depth, h.can_undo), (0, False))
        base, h, current = self.state(), pysaiyanweboo.PhotoHistory(), None
        for i in range(25):
            self.assertTrue(h.record_change({**base, "stamp_scale": 1.0 + i * 0.01}, {**base, "stamp_scale": 1.0 + (i + 1) * 0.01}))
            current = {**base, "stamp_scale": 1.0 + (i + 1) * 0.01}
        self.assertEqual(h.depth, 20)                                                      # capped at 20 entries
        first = h.undo(current)
        self.assertAlmostEqual(first["stamp_scale"], 1.24, places=9)
        oldest, cursor = None, first
        while h.can_undo:
            oldest = cursor = h.undo(cursor)
        self.assertAlmostEqual(oldest["stamp_scale"], 1.05, places=9)
        self.assertEqual(h.depth, 0)
        h = pysaiyanweboo.PhotoHistory()
        for i in range(20):
            h.record_change({**base, "stamp_scale": 1.0 + i * 0.01}, {**base, "stamp_scale": 1.0 + (i + 1) * 0.01})
        same = {**base, "stamp_scale": 9}
        self.assertFalse(h.record_change(same, same))
        h.begin_gesture(same)
        self.assertFalse(h.end_gesture(same))
        self.assertEqual(h.depth, 20)
        a, b, c = (self.state(draft_shape=s) for s in (None, "circle", "triangle"))        # multi undo, redo, and a new edit clears redo
        h = pysaiyanweboo.PhotoHistory()
        self.assertTrue(h.record_change(a, b) and h.record_change(b, c))
        self.assertEqual((h.undo(c)["draft_shape"], h.undo(b)["draft_shape"], h.undo(a)), ("circle", None, None))
        h = pysaiyanweboo.PhotoHistory()
        h.record_change(a, b), h.record_change(b, c)
        self.assertEqual(h.undo(c), b)
        self.assertTrue(h.can_redo)
        self.assertEqual(h.redo(b), c)
        self.assertFalse(h.can_redo)
        self.assertEqual(h.undo(c), b)
        d = self.state(draft_shape="rectangle")
        self.assertTrue(h.record_change(b, d))
        self.assertEqual((h.can_redo, h.redo(d)), (False, None))
        stale = self.state(frames=[{"id": "x"}])
        h = pysaiyanweboo.PhotoHistory()
        h.begin_gesture(stale)
        h.undo(stale)                                                                      # undo and redo drop an open gesture
        self.assertFalse(h.end_gesture(self.state()))
        h.clear()
        self.assertEqual((h.depth, h.can_undo, h.can_redo), (0, False, False))

    def test_dragging_makes_a_frame_from_the_origin_in_every_direction(self):
        w = pysaiyanweboo
        s = w.PhotoStudio(400, 300)
        s.set_shape("rectangle")
        s.pointer_down(1, 20, 15)
        s.pointer_move(1, 180, 165)
        s.pointer_up(1)
        (frame,) = s.state["frames"]
        self.assertEqual((frame["id"], frame["shape"], frame["color"], s.state["selected_frame"]), ("frame-1", "rectangle", "#7e57c2", "frame-1"))
        self.assertAlmostEqual(frame["rect"]["left"], 0.05, places=9)
        self.assertAlmostEqual(frame["rect"]["top"], 0.05, places=9)
        self.assertAlmostEqual(frame["rect"]["right"], 0.45, places=9)
        self.assertAlmostEqual(frame["rect"]["bottom"], 0.55, places=9)
        s = w.PhotoStudio(400, 300)                                                         # up and left from the centre, with another frame away in a corner
        s.state = self.state(draft_shape="rectangle", frames=[{"id": "away", "rect": w.photo_rect(.8, .8, .95, .95), "shape": "rectangle", "color": "#7e57c2"}])
        s.pointer_down(1, 200, 150)
        s.pointer_move(1, 80, 60)
        s.pointer_up(1)
        created = s.state["frames"][-1]["rect"]
        self.assertEqual(len(s.state["frames"]), 2)
        self.assertAlmostEqual(created["right"], 0.5, places=9)
        self.assertAlmostEqual(created["bottom"], 0.5, places=9)
        self.assertLess(created["left"], 0.35)
        self.assertLess(created["top"], 0.35)
        s = w.PhotoStudio(400, 300)                                                         # no tool: an empty drag creates nothing
        s.pointer_down(1, 40, 30)
        s.pointer_move(1, 160, 120)
        s.pointer_up(1)
        self.assertEqual((s.state["frames"], s.history.depth), ([], 0))
        s = w.PhotoStudio(400, 300)
        s.set_shape("circle")
        for start, end in (((20, 15), (120, 90)), ((220, 165), (360, 270))):
            s.pointer_down(1, *start)
            s.pointer_move(1, *end)
            s.pointer_up(1)
        self.assertEqual([f["shape"] for f in s.state["frames"]], ["circle", "circle"])
        self.assertEqual(s.state["selected_frame"], s.state["frames"][-1]["id"])
        s.pointer_down(1, 100, 75)                                                         # a click does not move: a small drag below 4 pixels is a tap
        s.pointer_move(1, 102, 76)
        s.pointer_up(1)
        self.assertEqual(s.state["selected_frame"], s.state["frames"][0]["id"])

    def test_moving_resizing_and_overlaps(self):
        w, R = pysaiyanweboo, pysaiyanweboo.photo_rect
        s = w.PhotoStudio(400, 300)
        s.state = self.state(frames=[{"id": "f1", "rect": R(.2, .2, .8, .8), "shape": "rectangle", "color": "#7e57c2"}], selected_frame="f1")
        s.pointer_down(1, 200, 150)
        s.pointer_move(1, 248, 174)
        s.pointer_up(1)
        moved = s.state["frames"][0]["rect"]
        self.assertAlmostEqual(moved["left"], 0.2 + 0.12, places=9)
        self.assertAlmostEqual(moved["top"], 0.2 + 0.08, places=9)
        self.assertEqual(s.history.depth, 1)
        self.assertTrue(s.undo())
        self.assertEqual(s.state["frames"][0]["rect"], R(.2, .2, .8, .8))
        s.pointer_down(1, 320, 240)                                                        # the bottom-right corner of the frame
        s.pointer_move(1, 280, 210)
        s.pointer_up(1)
        grown = s.state["frames"][0]["rect"]
        self.assertAlmostEqual(grown["right"], 0.8 - 40 / 400, places=9)
        self.assertAlmostEqual(grown["bottom"], 0.8 - 30 / 300, places=9)
        s = w.PhotoStudio(400, 300)                                                         # a buried selected frame's handle does not steal the gesture
        s.state = self.state(frames=[{"id": "bottom", "rect": R(.2, .2, .8, .8), "shape": "rectangle", "color": "#7e57c2"},
                                     {"id": "top", "rect": R(.15, .15, .45, .45), "shape": "rectangle", "color": "#7e57c2"}], selected_frame="bottom")
        s.pointer_down(1, 88, 66)
        s.pointer_move(1, 112, 84)
        s.pointer_move(1, 136, 102)
        s.pointer_up(1)
        by_id = {f["id"]: f for f in s.state["frames"]}
        self.assertEqual((s.state["selected_frame"], by_id["bottom"]["rect"]), ("top", R(.2, .2, .8, .8)))
        self.assertGreater(by_id["top"]["rect"]["left"], 0.15)
        self.assertGreater(by_id["top"]["rect"]["top"], 0.15)
        s = w.PhotoStudio(400, 300)                                                         # a circle's empty corner defers to the rectangle under it
        s.state = self.state(frames=[{"id": "bottom", "rect": R(.1, .1, .9, .9), "shape": "rectangle", "color": "#7e57c2"},
                                     {"id": "topCircle", "rect": R(.2, .2, .8, .8), "shape": "circle", "color": "#7e57c2"}], selected_frame="topCircle")
        s.pointer_down(1, 88, 66)
        s.pointer_move(1, 128, 96)
        s.pointer_up(1)
        by_id = {f["id"]: f for f in s.state["frames"]}
        self.assertEqual(s.state["selected_frame"], "bottom")
        self.assertGreater(by_id["bottom"]["rect"]["left"], 0.1)
        self.assertEqual(by_id["topCircle"]["rect"], R(.2, .2, .8, .8))

    def test_stamps_taps_spray_and_one_undo_step_per_gesture(self):
        from unittest import mock
        w = pysaiyanweboo
        s = w.PhotoStudio(400, 400)
        s.arm_stamp("⭐")
        for point in ((80, 120), (320, 280)):
            s.pointer_down(1, *point)
            s.pointer_up(1)
        self.assertEqual([x["emoji"] for x in s.state["stamps"]], ["⭐", "⭐"])
        self.assertEqual((s.state["stamps"][0]["x"], s.state["stamps"][0]["y"], s.pending_emoji), (0.2, 0.3, "⭐"))
        self.assertEqual((s.state["selected_stamp"], s.history.depth), ("stamp-2", 2))
        s = w.PhotoStudio(400, 400)                                                         # the spray places a stamp again only 28 pixels on
        s.arm_stamp("🔥")
        s.pointer_down(1, 100, 100)
        s.pointer_move(1, 120, 100)
        s.pointer_move(1, 127.9, 100)
        self.assertEqual(len(s.state["stamps"]), 1)
        s.pointer_move(1, 128, 100)
        self.assertEqual(len(s.state["stamps"]), 2)
        s.pointer_up(1)
        s = w.PhotoStudio(400, 400)                                                         # a press that moves less than 4 pixels is still a tap
        s.arm_stamp("🔥")
        s.pointer_down(1, 100, 100)
        s.pointer_move(1, 103.9, 100)
        s.pointer_up(1)
        self.assertEqual((len(s.state["stamps"]), s.state["stamps"][0]["x"]), (1, 0.25))
        s = w.PhotoStudio(400, 400)
        s.arm_stamp("🔥")
        s.pointer_down(1, 100, 100)
        s.pointer_move(1, 104, 100)
        s.pointer_up(1)
        self.assertEqual(len(s.state["stamps"]), 1)                                         # a drag of 4 or more starts at the press point and sprays from there
        self.assertEqual(s.state["stamps"][0]["x"], 0.25)
        s = w.PhotoStudio(400, 400)
        s.arm_stamp("🔥")
        with mock.patch.object(s.history, "begin_gesture", wraps=s.history.begin_gesture) as begun, mock.patch.object(s.history, "end_gesture", wraps=s.history.end_gesture) as ended:
            s.pointer_down(1, 40, 200)
            for x in (140, 260, 360):
                s.pointer_move(1, x, 200)
            s.pointer_up(1)
        self.assertGreaterEqual(len(s.state["stamps"]), 4)
        self.assertEqual({x["emoji"] for x in s.state["stamps"]}, {"🔥"})
        self.assertEqual((begun.call_count, ended.call_count, s.history.depth), (1, 1, 1))     # one transaction, one undo step
        gaps = [s.state["stamps"][i + 1]["x"] * 400 - s.state["stamps"][i]["x"] * 400 for i in range(len(s.state["stamps"]) - 1)]
        self.assertTrue(all(g >= 28 - 1e-9 for g in gaps), gaps)
        self.assertTrue(s.undo())
        self.assertEqual(s.state["stamps"], [])
        self.assertTrue(s.redo())
        self.assertEqual(len(s.state["stamps"]), len(gaps) + 1)
        s = w.PhotoStudio(400, 400)                                                         # cancelling commits what was placed, like lifting the pointer
        s.arm_stamp("⭐")
        s.pointer_down(7, 40, 40)
        s.pointer_move(7, 140, 40)
        s.pointer_cancel(7)
        self.assertEqual((len(s.state["stamps"]) >= 2, s.history.depth, s.history.can_undo), (True, 1, True))
        s.pointer_down(7, 300, 300)                                                         # the next tap is its own step
        s.pointer_up(7)
        self.assertEqual(s.history.depth, 2)

    def test_dragging_a_stamp_scale_selection_and_editing_actions(self):
        w, R = pysaiyanweboo, pysaiyanweboo.photo_rect
        s = w.PhotoStudio(400, 400)
        s.arm_stamp("⭐")
        s.pointer_down(1, 200, 200)
        s.pointer_up(1)
        s.arm_stamp("⭐")                                                                   # arming the armed one disarms it
        self.assertIsNone(s.pending_emoji)
        depth = s.history.depth
        s.set_stamp_scale(2)
        self.assertEqual((s.state["stamps"][0]["scale"], s.state["stamp_scale"], s.history.depth), (2, 2, depth))      # the slider is not an undo step
        s.set_stamp_scale(99)
        self.assertEqual(s.state["stamps"][0]["scale"], 3)
        s.pointer_down(2, 200, 200)                                                         # drag the stamp
        s.pointer_move(2, 300, 100)
        s.pointer_up(2)
        self.assertEqual((s.state["stamps"][0]["x"], s.state["stamps"][0]["y"]), (0.75, 0.25))
        s.pointer_down(2, 300, 100)                                                         # outside the canvas is clamped
        s.pointer_move(2, 900, -50)
        s.pointer_up(2)
        self.assertEqual((s.state["stamps"][0]["x"], s.state["stamps"][0]["y"]), (1.0, 0.0))
        s.set_shape("triangle")
        s.arm_stamp("🍀")
        self.assertIsNone(s.state["draft_shape"])                                           # arming drops the frame tool
        s.set_shape("triangle")
        self.assertIsNone(s.pending_emoji)                                                  # choosing a tool drops the stamp
        with self.assertRaises(ValueError):
            s.set_shape("star")
        s.pointer_down(1, 20, 20)
        s.pointer_move(1, 120, 120)
        s.pointer_up(1)
        frame_id = s.state["selected_frame"]
        s.set_color("#e53935")
        self.assertEqual(([f["color"] for f in s.state["frames"] if f["id"] == frame_id], s.state["draft_color"]), (["#e53935"], "#e53935"))
        depth = s.history.depth
        s.set_color("#e53935")
        self.assertEqual(s.history.depth, depth)                                            # nothing changed: no step
        s.nudge(0.01, 0.02)
        s.reset_selected_frame()
        self.assertEqual(s.state["frames"][0]["rect"], R(.2, .2, .8, .8))
        s.delete_selected_frame()
        self.assertEqual((s.state["frames"], s.state["selected_frame"]), ([], None))
        s.delete_selected_frame()
        s.set_image(7)
        self.assertEqual(s.state["image"], 7)
        while s.undo():
            pass
        self.assertEqual((s.state["frames"], s.state["image"], s.history.can_redo), ([], None, True))
        s.set_shape("circle")
        s.undo()
        s.arm_stamp("⭐")
        s.set_shape("circle")
        s.undo()
        self.assertIsNone(s.pending_emoji if s.state["draft_shape"] else None)

    def test_any_pointer_sequence_keeps_the_state_sound(self):
        w = pysaiyanweboo
        rng = random.Random(21)
        for run in range(60):
            s = w.PhotoStudio(rng.choice([400, 320, 760]), rng.choice([300, 280, 500]))
            ids = set()
            for _ in range(80):
                action = rng.choice(["down", "move", "move", "up", "cancel", "shape", "arm", "color", "undo", "redo", "nudge", "delete", "reset", "scale"])
                p = rng.choice([1, 2])
                x, y = rng.uniform(-30, s.width + 30), rng.uniform(-30, s.height + 30)
                if action == "down": s.pointer_down(p, x, y)
                elif action == "move": s.pointer_move(p, x, y)
                elif action == "up": s.pointer_up(p)
                elif action == "cancel": s.pointer_cancel(p)
                elif action == "shape": s.set_shape(rng.choice([None, "rectangle", "circle", "triangle"]))
                elif action == "arm": s.arm_stamp(rng.choice(["⭐", "🔥", " ", ""]))
                elif action == "color": s.set_color(rng.choice([c for _, c in w.PHOTO_COLORS]))
                elif action == "undo": s.undo()
                elif action == "redo": s.redo()
                elif action == "nudge": s.nudge(rng.uniform(-.2, .2), rng.uniform(-.2, .2))
                elif action == "delete": s.delete_selected_frame()
                elif action == "reset": s.reset_selected_frame()
                else: s.set_stamp_scale(rng.uniform(0, 5))
                state = s.state
                for frame in state["frames"]:
                    r = frame["rect"]
                    self.assertTrue(0 <= r["left"] <= r["right"] <= 1 and 0 <= r["top"] <= r["bottom"] <= 1, (run, r))
                    ids.add(frame["id"])
                self.assertEqual(len({f["id"] for f in state["frames"]}), len(state["frames"]))
                self.assertEqual(len({x["id"] for x in state["stamps"]}), len(state["stamps"]))
                self.assertTrue(state["selected_frame"] is None or any(f["id"] == state["selected_frame"] for f in state["frames"]))
                for stamp in state["stamps"]:
                    self.assertTrue(0 <= stamp["x"] <= 1 and 0 <= stamp["y"] <= 1 and 0.4 <= stamp["scale"] <= 3 or stamp["scale"] == 1)
                self.assertLessEqual(s.history.depth, 20)


class BtkAdapterTests(unittest.TestCase):
    """BrowserTestKit's platform adapters, written from Python: valid by its contract, one per page that has state to observe."""

    def test_adapters_meet_the_contract_and_name_real_pages(self):
        w = pysaiyanweboo
        pages = w.example_pages()
        self.assertEqual(sorted(w.BTK_ADAPTERS), ["pswb-clipboard-shelf", "pswb-coordinates", "pswb-current-item", "pswb-door", "pswb-image-stamp", "pswb-image-studio", "pswb-irony", "pswb-mcp-lab", "pswb-mcp-send", "pswb-native-patterns", "pswb-pattern-run", "pswb-patterns", "pswb-photo-studio", "pswb-playground", "pswb-screens", "pswb-showcase", "pswb-test-report"])
        for adapter_id in w.BTK_ADAPTERS:
            config = w.btk_adapter(adapter_id)
            with self.subTest(adapter_id):
                self.assertEqual(len(config["elements"]), len(set(config["elements"])))
                self.assertEqual(config["id"], adapter_id)
                self.assertIn("examples/" + w.BTK_ADAPTERS[adapter_id]["page"], pages)
                self.assertEqual(config["url"], w.btk_adapter_url(w.BTK_ADAPTERS[adapter_id]))
                self.assertTrue(config["url"].startswith("http://127.0.0.1:8000/examples/" + w.BTK_ADAPTERS[adapter_id]["page"]))
        self.assertEqual(w.btk_adapter("pswb-door", "http://localhost:9/x.html")["url"], "http://localhost:9/x.html")
        self.assertEqual(w.btk_adapter("pswb-irony")["url"], "http://127.0.0.1:8000/examples/playground.html#irony-title")
        self.assertEqual(w.btk_adapter("pswb-door")["url"], "http://127.0.0.1:8000/examples/door.html")
        self.assertIsNot(w.btk_adapter("pswb-door")["elements"], w.BTK_ADAPTERS["pswb-door"]["elements"])      # a copy: callers cannot change the table
        with self.assertRaises(ValueError):
            w.btk_adapter("flutter-home")

    def test_the_command_line_prints_them(self):
        listed = pswb_cli("--btk-adapter", "list", cwd=ROOT, timeout=30)
        self.assertEqual((listed.returncode, listed.stdout.split()), (0, sorted(pysaiyanweboo.BTK_ADAPTERS)))
        one = pswb_cli("--btk-adapter", "pswb-photo-studio", "--url", "http://127.0.0.1:9/p.html", cwd=ROOT, timeout=30)
        self.assertEqual((one.returncode, json.loads(one.stdout)), (0, pysaiyanweboo.btk_adapter("pswb-photo-studio", "http://127.0.0.1:9/p.html")))
        bad = pswb_cli("--btk-adapter", "nope", cwd=ROOT, timeout=30)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("unknown adapter", bad.stderr)


def clip_png(width, height, rgba):
    pixels = bytes(rgba[i % len(rgba)] for i in range(width * 4)) * height
    return pysaiyanweboo.photo_png(width, height, pixels)


CLIP_PIXELS = [255, 0, 0, 255, 0, 255, 0, 128, 0, 0, 0, 0]
CLIP_IMAGE = base64.b64encode(clip_png(3, 1, CLIP_PIXELS)).decode()
CLIP_GREEN = base64.b64encode(clip_png(1, 1, [0, 255, 0, 255])).decode()
CLIP_URI = "data:image/png;base64," + CLIP_IMAGE


def clip_resolve(value):
    """Replace the ``@pad:N`` markers scenarios carry (a 32 MiB payload is not shipped around as text) with the real Base64."""
    if isinstance(value, str):
        return re.sub(r"@pad:(\d+)", lambda m: clip_padded(int(m.group(1))), value)
    if isinstance(value, list):
        return [clip_resolve(v) for v in value]
    if isinstance(value, dict):
        return {k: clip_resolve(v) for k, v in value.items()}
    return value


def clip_padded(size):
    """Base64 of the 3 x 1 PNG followed by zeros up to ``size`` bytes (a file at, and just over, the 32 MiB ceiling)."""
    data = bytearray(size)
    png = base64.b64decode(CLIP_IMAGE)
    data[:len(png)] = png
    return base64.b64encode(bytes(data)).decode()


class ClipBlob:
    def __init__(self, data, size=None):
        self.data, self.size = data, len(data) if size is None else size
        self.read_calls = 0

    def read(self):
        self.read_calls += 1
        return self.data


class ClipItem:
    def __init__(self, formats, calls):
        self.formats, self.types, self.calls, self.blobs = formats, [f["type"] for f in formats], calls, []

    def get_type(self, kind):
        self.calls["getType"] += 1
        fmt = next(f for f in self.formats if f["type"] == kind)
        if fmt.get("error"):
            raise pysaiyanweboo.ClipboardFailure(fmt["error"])
        blob = ClipBlob(base64.b64decode(fmt.get("base64", "")), 32 * 1024 * 1024 + 1 if fmt.get("oversized") else None)
        self.blobs.append(blob)
        return blob


class ClipDouble:
    """The browser's clipboard as Ironmate's tests double it: optional readText and read, with injected failures and call counts."""

    def __init__(self, config):
        self.calls = {"read": 0, "readText": 0, "getType": 0}
        self.config = config
        if not config.get("noText"):
            self.read_text = self._read_text
        if not config.get("noRead"):
            self.read = self._read
        self.items = []

    def _read_text(self):
        self.calls["readText"] += 1
        if self.config.get("textError"):
            raise pysaiyanweboo.ClipboardFailure(self.config["textError"])
        return self.config.get("text", "")

    def _read(self):
        self.calls["read"] += 1
        if self.config.get("readError"):
            raise pysaiyanweboo.ClipboardFailure(self.config["readError"])
        self.items = [ClipItem(item["formats"], self.calls) for item in self.config.get("items", [])]
        return self.items


def clip_binary(base64_text=CLIP_IMAGE, kind="image/png", **more):
    return {"formats": [{"type": kind, "base64": base64_text, **more}]}


def clip_importer(data, mime):
    """Ironmate's importImageBytes in miniature: the bytes must be the declared type, decode, and stay within 4 megapixels."""
    from io import BytesIO
    from PIL import Image
    if pysaiyanweboo._sniff_image_mime(data) != mime:
        raise ValueError("MIME mismatch")
    with Image.open(BytesIO(data)) as image:
        image.load()
        if image.width * image.height > 4 * 1024 * 1024:
            raise ValueError("over 4 MP")
    return True


def clip_scenarios():
    """Ironmate's tests/studio_clipboard.cjs scenarios: (name, config, expected error code or None)."""
    big, over = "@pad:33554432", "@pad:33554433"
    return [
        ("ordinary-text-and-PNG", {"text": "これは普通のメモです", "items": [clip_binary()]}, None),
        ("base64-of-nonimage-and-PNG", {"text": base64.b64encode(b"ordinary text").decode(), "items": [clip_binary()]}, None),
        ("image-Base64-wins-over-binary", {"text": CLIP_URI, "items": [clip_binary(CLIP_GREEN)]}, None),
        ("raw-image-Base64", {"text": CLIP_IMAGE, "noRead": True}, None),
        ("BOM-case-parameters-and-wrapping", {"text": "\ufeff DATA:IMAGE/PNG;charset=utf-8;BASE64,\n" + CLIP_IMAGE + "\n"}, None),
        ("invalid-image-data-URI-does-not-import-stale-PNG", {"text": "data:image/png;base64,!!!", "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("invalid-image-URI-header", {"text": "data:image/png,abc", "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("MIME-mismatch-text", {"text": CLIP_URI.replace("image/png", "image/jpeg"), "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("unsupported-image-URI", {"text": "data:image/gif;base64,R0lGODlh", "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("recognized-raw-image-with-invalid-padding", {"text": CLIP_IMAGE + "=", "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("undecodable-image-text", {"text": "data:image/png;base64," + base64.b64encode(bytes.fromhex("89504e470d0a1a0a000000000000")).decode(), "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("text-denied-image-readable", {"textError": "NotAllowedError", "items": [clip_binary()]}, None),
        ("text-failed-image-readable", {"textError": "UnknownError", "items": [clip_binary()]}, None),
        ("text-unsupported-image-readable", {"textError": "NotSupportedError", "items": [clip_binary()]}, None),
        ("binary-only-API", {"noText": True, "items": [clip_binary()]}, None),
        ("both-APIs-denied", {"textError": "NotAllowedError", "readError": "NotAllowedError"}, "clipboard-denied"),
        ("normal-text-image-denied", {"text": "memo", "readError": "NotAllowedError"}, "clipboard-denied"),
        ("security-error", {"noText": True, "readError": "SecurityError"}, "clipboard-denied"),
        ("API-absent", {"absent": True}, "clipboard-unsupported"),
        ("read-methods-absent", {"noText": True, "noRead": True}, "clipboard-unsupported"),
        ("API-NotSupportedError", {"noText": True, "readError": "NotSupportedError"}, "clipboard-unsupported"),
        ("API-other-failure", {"noText": True, "readError": "UnknownError"}, "clipboard-read-failed"),
        ("item-read-other-failure-means-a-bad-image", {"noText": True, "items": [{"formats": [{"type": "image/png", "error": "UnknownError"}]}]}, "clipboard-invalid-image"),
        ("item-read-not-supported", {"noText": True, "items": [{"formats": [{"type": "image/png", "error": "NotSupportedError"}]}]}, "clipboard-unsupported"),
        ("item-read-denied-wins-over-invalid", {"noText": True, "items": [{"formats": [{"type": "image/png", "error": "NotAllowedError"}, {"type": "image/jpeg", "base64": CLIP_IMAGE}]}]}, "clipboard-denied"),
        ("gif-item-is-no-image", {"items": [{"formats": [{"type": "image/gif", "base64": CLIP_IMAGE}]}]}, "clipboard-no-image"),
        ("text-only-no-image", {"text": "memo", "noRead": True}, "clipboard-no-image"),
        ("empty-clipboard", {}, "clipboard-no-image"),
        ("nonimage-items", {"items": [{"formats": [{"type": "text/html"}]}]}, "clipboard-no-image"),
        ("later-item-after-getType-denial", {"items": [{"formats": [{"type": "image/png", "error": "NotAllowedError"}]}, clip_binary()]}, None),
        ("later-format-after-corrupt-image", {"items": [{"formats": [{"type": "image/jpeg", "base64": CLIP_IMAGE}, {"type": "image/png", "base64": CLIP_IMAGE}]}]}, None),
        ("binary-MIME-mismatch", {"items": [clip_binary(CLIP_IMAGE, "image/jpeg")]}, "clipboard-invalid-image"),
        ("binary-over-32MiB-before-read", {"items": [{"formats": [{"type": "image/png", "base64": CLIP_IMAGE, "oversized": True}]}]}, "clipboard-invalid-image"),
        ("binary-exactly-32MiB", {"items": [clip_binary(big)]}, None),
        ("raw-Base64-exactly-32MiB", {"text": big}, None),
        ("raw-Base64-over-32MiB", {"text": over, "items": [clip_binary()]}, "clipboard-invalid-image"),
        ("URI-Base64-over-32MiB", {"text": "data:image/png;base64," + over}, "clipboard-invalid-image"),
        ("4MP-boundary-accepted", {"items": [clip_binary(base64.b64encode(clip_png(2048, 2048, [1, 2, 3, 255])).decode())]}, None),
        ("over-4MP-rejected", {"items": [clip_binary(base64.b64encode(clip_png(2049, 2048, [1, 2, 3, 255])).decode())]}, "clipboard-invalid-image"),
    ]


class ClipboardTests(unittest.TestCase):
    """The temporary clipboard, the clipboard read order and error codes, the shelf budget, and handing a PNG back as Base64."""

    def test_the_temporary_clipboard_like_the_dart_tests(self):
        w = pysaiyanweboo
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
        for key in ("save", "noText", "saved", "tooLarge", "readFailed", "copied", "copyFailed", "empty", "copy", "title", "subtitle"):
            self.assertTrue(w.SESSION_CLIP_MESSAGES[key])

    def test_ironmates_clipboard_scenarios(self):
        for name, config, code in clip_scenarios():
            config = clip_resolve(config)
            with self.subTest(name):
                clip = None if config.get("absent") else ClipDouble(config)
                result = pysaiyanweboo.clipboard_pick(clip, clip_importer)
                if code:
                    self.assertEqual((result["ok"], result["code"]), (False, code), result)
                    self.assertIn(code, pysaiyanweboo.CLIPBOARD_MESSAGES)
                else:
                    self.assertTrue(result["ok"], result)
                    self.assertIn(result["source"], ("text", "item"))
        for name, reads, read_texts, source in (("ordinary-text-and-PNG", 1, 1, "item"), ("image-Base64-wins-over-binary", 0, 1, "text"), ("invalid-image-data-URI-does-not-import-stale-PNG", 0, 1, None),
                                               ("empty-clipboard", 1, 1, None)):
            config = next(c for n, c, _ in clip_scenarios() if n == name)
            clip = ClipDouble(clip_resolve(config))
            result = pysaiyanweboo.clipboard_pick(clip, clip_importer)
            self.assertEqual((clip.calls["read"], clip.calls["readText"], result.get("source")), (reads, read_texts, source), name)
        clip = ClipDouble(clip_resolve(next(c for n, c, _ in clip_scenarios() if n == "binary-over-32MiB-before-read")))
        pysaiyanweboo.clipboard_pick(clip, clip_importer)
        self.assertEqual([blob.read_calls for item in clip.items for blob in item.blobs], [0])        # an oversized item is asked for but never read
        green = pysaiyanweboo.clipboard_pick(ClipDouble({"text": CLIP_URI, "items": [clip_binary(CLIP_GREEN)]}), lambda d, m: len(d))
        self.assertEqual((green["source"], green["mime"], green["size"]), ("text", "image/png", len(base64.b64decode(CLIP_IMAGE))))

    def test_a_smaller_limit_refuses_unread(self):
        w = pysaiyanweboo
        small = len(base64.b64decode(CLIP_IMAGE))
        self.assertTrue(w.clipboard_pick(ClipDouble({"text": CLIP_URI}), lambda d, m: 1, max_bytes=small)["ok"])
        self.assertEqual(w.clipboard_pick(ClipDouble({"text": CLIP_URI}), lambda d, m: 1, max_bytes=small - 1)["category"], "too_large")
        clip = ClipDouble({"items": [clip_binary()]})
        self.assertEqual(w.clipboard_pick(clip, lambda d, m: 1, max_bytes=small - 1), {"ok": False, "code": "clipboard-invalid-image", "category": "too_large"})
        self.assertEqual([blob.read_calls for blob in clip.items[0].blobs], [0])                        # the blob was looked at (its size) but never read
        self.assertTrue(w.clipboard_pick(ClipDouble({"items": [clip_binary()]}), lambda d, m: 1, max_bytes=small)["ok"])
        self.assertEqual(w.clipboard_pick(ClipDouble({"text": "memo"}), lambda d, m: 1, "shelf", 0)["source"], "plain")

    def test_the_shelf_keeps_text_and_reports_why_when_image_text_is_refused(self):
        w = pysaiyanweboo
        pick = lambda config: w.clipboard_pick(ClipDouble(config), clip_importer, mode="shelf")
        self.assertEqual(pick({"text": "  a memo \n"}), {"ok": True, "source": "plain", "text": "a memo", "refused": None})
        self.assertEqual(pick({"text": "data:image/png;base64,!!!", "items": [clip_binary()]}), {"ok": True, "source": "plain", "text": "data:image/png;base64,!!!", "refused": "bad_base64"})
        self.assertEqual(pick({"text": CLIP_URI})["source"], "text")
        self.assertEqual(pick({"text": "memo", "items": [clip_binary()]})["source"], "item")                  # an image beats the text beside it
        self.assertEqual(pick({"textError": "NotAllowedError", "items": [clip_binary()]})["source"], "item")
        self.assertEqual(pick({"text": "memo", "readError": "NotAllowedError"})["source"], "plain")            # text still lands when the image read is refused
        self.assertEqual(pick({"text": "memo", "items": [clip_binary(CLIP_IMAGE, "image/jpeg")]})["code"], "clipboard-invalid-image")   # but a broken image is an error, not a note
        self.assertEqual(pick({"textError": "NotAllowedError", "readError": "NotAllowedError"})["code"], "clipboard-denied")
        self.assertEqual(pick({})["code"], "clipboard-no-image")
        self.assertEqual(pick({"noText": True, "noRead": True})["code"], "clipboard-unsupported")

    def test_the_shelf_budget_like_ironmates(self):
        w = pysaiyanweboo
        self.assertEqual((w.SHELF_MAX_ITEMS, w.SHELF_MAX_TOTAL_BYTES), (20, 32 * 1024 * 1024))
        self.assertEqual([w.shelf_room(19, 0, 1), w.shelf_room(20, 0, 1), w.shelf_room(0, w.SHELF_MAX_TOTAL_BYTES - 5, 5), w.shelf_room(0, w.SHELF_MAX_TOTAL_BYTES - 5, 6),
                          w.shelf_room(0, 0, w.SHELF_MAX_TOTAL_BYTES), w.shelf_room(0, 0, w.SHELF_MAX_TOTAL_BYTES + 1)], [None, "full", None, "budget", None, "budget"])
        self.assertEqual([w.shelf_text_size(t) for t in ("", "a", "é", "あ", "😀", "\ud800", "aé あ😀")], [0, 1, 2, 3, 4, 3, 1 + 2 + 1 + 3 + 4])

    def test_a_png_goes_back_out_as_base64_and_in_again(self):
        import io
        from PIL import Image
        w = pysaiyanweboo
        rng = random.Random(2)
        for width, height in ((1, 1), (3, 2), (17, 5), (64, 64)):
            buffer = io.BytesIO()
            Image.frombytes("RGB", (width, height), bytes(rng.randrange(256) for _ in range(3 * width * height))).save(buffer, "PNG")
            png = buffer.getvalue()
            for as_uri in (True, False):
                text = w.png_base64_text(png, as_uri)
                with self.subTest(size=(width, height), uri=as_uri):
                    self.assertEqual(text.startswith("data:image/png;base64,"), as_uri)
                    back = w.decode_image_text(text)
                    self.assertTrue(back["ok"])
                    self.assertEqual((base64.b64decode(back["data"]), back["mime"]), (png, "image/png"))
                    self.assertEqual(text.split(",")[-1], base64.b64encode(png).decode())                 # standard Base64, no URL-safe form, no padding change
                    self.assertTrue(w.clipboard_text_image(text)["ok"])
        with self.assertRaises(ValueError):
            w.png_base64_text(b"GIF89a")
        with self.assertRaises(ValueError):
            w.png_base64_text(b"\x89PNG\r\n\x1a\n" + bytes(w.SHELF_MAX_IMAGE_BYTES))
        self.assertTrue(w.png_base64_text(b"\x89PNG\r\n\x1a\n" + bytes(w.SHELF_MAX_IMAGE_BYTES - 8)))


class PlaygroundTests(unittest.TestCase):
    """The Counter Playground, the hold-to-repeat button and the Irony generator. The Dart tests of flutter_navigation_basic (counter_playground_controller_test,
    counter_battle_effect_test, counter_battle_effect_ui_test, hold_repeating_button_test, irony_generator_interaction_test) are the golden values."""

    def run_actions(self, *steps):
        state = pysaiyanweboo.counter_state()
        for step in steps:
            state = pysaiyanweboo.counter_apply(state, *step)
        return state

    def test_the_controller_dart_tests(self):
        state = pysaiyanweboo.counter_state()
        self.assertEqual((state["counter"], state["step"], state["history"]), (0, 1, [0]))
        self.assertTrue(pysaiyanweboo.counter_effect(0)["idle"])
        up = self.run_actions(("increment",))
        self.assertEqual((up["counter"], up["burst"]), (1, 1))
        self.assertEqual((pysaiyanweboo.counter_effect(1)["heal"], pysaiyanweboo.counter_effect(1)["amount"]), (False, 1))
        down = self.run_actions(("decrement",))
        self.assertEqual((down["counter"], pysaiyanweboo.counter_effect(-1)["heal"], pysaiyanweboo.counter_effect(-1)["amount"]), (-1, True, 1))
        ten = self.run_actions(*[("increment",)] * 10)
        self.assertEqual((ten["counter"], pysaiyanweboo.counter_effect(10)["amount"]), (10, 10))
        cleared = self.run_actions(("change", 5), ("reset",))
        self.assertEqual(cleared["counter"], 0)
        self.assertTrue(pysaiyanweboo.counter_effect(cleared["counter"])["idle"])

    def test_the_ends_clamp_and_do_not_bump_the_burst(self):
        top = self.run_actions(("change", pysaiyanweboo.COUNTER_MAX))
        self.assertEqual(top["counter"], 100)
        self.assertEqual(pysaiyanweboo.counter_apply(top, "increment"), top)
        self.assertEqual(pysaiyanweboo.counter_apply(top, "change", 7), top)
        bottom = self.run_actions(("change", pysaiyanweboo.COUNTER_MIN))
        self.assertEqual(bottom["counter"], -100)
        self.assertEqual(pysaiyanweboo.counter_apply(bottom, "decrement"), bottom)
        step10 = self.run_actions(("step", 10), *[("increment",)] * 9)
        self.assertEqual((step10["counter"], step10["burst"]), (90, 9))
        over = pysaiyanweboo.counter_apply(step10, "change", 50)
        self.assertEqual((over["counter"], over["burst"], over["history"][:2]), (100, 10, [100, 90]))

    def test_step_history_undo_and_restore_follow_the_controller(self):
        state = self.run_actions(("step", 5), ("increment",))
        self.assertEqual((state["counter"], state["history"]), (5, [5, 0]))
        state = pysaiyanweboo.counter_apply(state, "decrement")
        self.assertEqual((state["counter"], state["history"]), (0, [0, 5, 0]))
        state = pysaiyanweboo.counter_apply(state, "undo")
        self.assertEqual((state["counter"], state["history"]), (5, [5, 0]))
        state = pysaiyanweboo.counter_apply(state, "restore", 2)
        self.assertEqual((state["counter"], state["history"]), (2, [2, 5, 0]))
        state = pysaiyanweboo.counter_apply(state, "reset")
        self.assertEqual((state["counter"], state["history"]), (0, [0, 2, 5, 0]))

    def test_undo_records_nothing_and_bumps_the_burst_but_only_when_there_is_something_to_undo(self):
        first = pysaiyanweboo.counter_state()
        self.assertEqual(pysaiyanweboo.counter_apply(first, "undo"), first)
        moved = pysaiyanweboo.counter_apply(first, "change", 3)
        back = pysaiyanweboo.counter_apply(moved, "undo")
        self.assertEqual(back, {"counter": 0, "step": 1, "burst": 2, "history": [0]})
        self.assertEqual(pysaiyanweboo.counter_apply(first, "reset"), first)
        self.assertEqual(pysaiyanweboo.counter_apply(moved, "restore", 3), moved)
        self.assertEqual(pysaiyanweboo.counter_apply(moved, "restore", 300)["counter"], 100)

    def test_the_history_keeps_the_eight_newest_values(self):
        state = pysaiyanweboo.counter_state()
        for n in range(1, 13):
            state = pysaiyanweboo.counter_apply(state, "change", 1)
            self.assertEqual(len(state["history"]), min(n + 1, pysaiyanweboo.COUNTER_HISTORY))
        self.assertEqual(state["history"], [12, 11, 10, 9, 8, 7, 6, 5])
        for _ in range(7):
            state = pysaiyanweboo.counter_apply(state, "undo")
        self.assertEqual((state["counter"], state["history"]), (5, [5]))
        self.assertEqual(pysaiyanweboo.counter_apply(state, "undo"), state)

    def test_only_steps_one_five_and_ten_are_accepted(self):
        state = pysaiyanweboo.counter_state()
        for value in (2, 0, -5, 11, True, 5.0, "5", None):
            self.assertEqual(pysaiyanweboo.counter_apply(state, "step", value), state, value)
        self.assertEqual(pysaiyanweboo.counter_apply(state, "step", 1), state)
        self.assertEqual([pysaiyanweboo.counter_apply(state, "step", s)["step"] for s in pysaiyanweboo.COUNTER_STEPS], [1, 5, 10])
        self.assertEqual(pysaiyanweboo.counter_apply(pysaiyanweboo.counter_apply(state, "step", 10), "step", 10)["burst"], 0)

    def test_bad_input_is_an_error_not_a_guess(self):
        state = pysaiyanweboo.counter_state()
        for bad in (("nope",), ("change", "3"), ("change", 1.5), ("change", True), ("restore",), ("restore", None)):
            with self.assertRaises(ValueError, msg=bad):
                pysaiyanweboo.counter_apply(state, *bad)
        for broken in ({**state, "history": []}, {**state, "history": [1]}, {**state, "history": [0, "x"]}, {**state, "counter": True}, {**state, "step": 1.0}):
            with self.assertRaises(ValueError, msg=broken):
                pysaiyanweboo.counter_apply(broken, "increment")
        self.assertEqual(state, pysaiyanweboo.counter_state(), "the input is never changed")

    def test_the_battle_effect_dart_tests(self):
        self.assertEqual(pysaiyanweboo.counter_effect(0), {"counter": 0, "amount": 0, "heal": False, "idle": True, "orbs": []})
        damage = pysaiyanweboo.counter_effect(3)
        self.assertEqual((damage["heal"], damage["amount"], damage["orbs"]), (False, 3, ["🔥", "💧", "🌳"]))
        heal = pysaiyanweboo.counter_effect(-2)
        self.assertEqual((heal["heal"], heal["amount"], heal["orbs"]), (True, 2, ["❤️", "💚"]))
        big = pysaiyanweboo.counter_effect(20)
        self.assertEqual((big["amount"], len(big["orbs"])), (20, pysaiyanweboo.COUNTER_MAX_ORBS))
        self.assertEqual(pysaiyanweboo.counter_effect(7)["orbs"], ["🔥", "💧", "🌳", "💡", "🔮", "🔥"])
        self.assertEqual(pysaiyanweboo.counter_effect(-7)["orbs"], ["❤️", "💚", "✨", "❤️", "💚", "✨"])
        self.assertEqual([pysaiyanweboo.counter_label(n) for n in (1, -1, 0, 20, -100)], ["💥 Damage 1", "💚 Heal 1", "Orbs ready…", "💥 Damage 20", "💚 Heal 100"])

    def test_the_status_ladder_is_first_match_wins(self):
        ladder = {100: "max", 99: "high", 50: "high", 49: "too_much", 10: "too_much", 9: "neutral", 1: "neutral", 0: "neutral", -1: "neutral", -9: "neutral",
                  -10: "reverse", -49: "reverse", -50: "low", -99: "low", -100: "min"}
        self.assertEqual({n: pysaiyanweboo.counter_status_key(n) for n in ladder}, ladder)
        self.assertEqual(set(ladder.values()), set(pysaiyanweboo.COUNTER_STATUS))
        self.assertEqual(pysaiyanweboo.COUNTER_STATUS["too_much"], "Too much 😈")

    def test_holding_fires_after_350_ms_and_then_every_70_ms(self):
        self.assertEqual([pysaiyanweboo.hold_repeat_count(ms) for ms in (0, 100, 349, 349.9, 350, 419, 419.9, 420, 489, 490, 700, 1050)], [0, 0, 0, 0, 1, 1, 1, 2, 2, 3, 6, 11])
        self.assertGreaterEqual(pysaiyanweboo.hold_repeat_count(350), 1)
        self.assertGreaterEqual(pysaiyanweboo.hold_repeat_count(350 + 70 + 70), 3)
        self.assertEqual([pysaiyanweboo.hold_repeat_count(5000, buttons=b) for b in (1, 2, 4, 0)], [pysaiyanweboo.hold_repeat_count(5000), 0, 0, 0])
        self.assertEqual([pysaiyanweboo.hold_swallows_click(ms) for ms in (0, 349, 350, 5000)], [False, False, True, True])
        self.assertFalse(pysaiyanweboo.hold_swallows_click(5000, buttons=2))

    def test_the_ironies_are_the_darts_twenty(self):
        self.assertEqual(len(pysaiyanweboo.IRONIES), 20)
        self.assertEqual(len({text for text, _ in pysaiyanweboo.IRONIES}), 20)
        self.assertEqual(list(dict.fromkeys(tone for _, tone in pysaiyanweboo.IRONIES)), ["Tech", "Work", "Daily", "Human"])
        self.assertEqual([sum(tone == name for _, tone in pysaiyanweboo.IRONIES) for name in ("Tech", "Work", "Daily", "Human")], [5, 5, 5, 5])
        self.assertEqual(pysaiyanweboo.IRONIES[4][0], "The cloud is just someone else’s computer with better branding.")
        source = Path("/home/claude/myon-bioinformatics/flutter_navigation_basic/lib/data/ironies.dart")
        if source.is_file():
            dart = re.findall(r"IronyEntry\(text: '((?:[^'\\]|\\.)*)', tone: '(\w+)'\)", source.read_text(encoding="utf-8"))
            self.assertEqual(tuple(dart), pysaiyanweboo.IRONIES)

    def test_the_next_irony_is_never_the_one_on_screen_and_every_other_one_can_come(self):
        for count in (2, 3, 20):
            for current in range(count):
                seen = {pysaiyanweboo.irony_next(count, current, (k + 0.5) / (count - 1)) for k in range(count - 1)}
                self.assertEqual(seen, set(range(count)) - {current}, (count, current))
        self.assertIsNone(pysaiyanweboo.irony_next(1, 0, 0.5))
        self.assertIsNone(pysaiyanweboo.irony_next(0, None, 0.5))
        self.assertIn(pysaiyanweboo.irony_next(5, None, 0.999999), range(5))
        self.assertEqual([pysaiyanweboo.irony_first(20, u) for u in (0, 0.049999, 0.05, 0.999999)], [0, 0, 1, 19])
        for bad in (-0.1, 1.0, 2):
            with self.assertRaises(ValueError):
                pysaiyanweboo.irony_next(5, 0, bad)
            with self.assertRaises(ValueError):
                pysaiyanweboo.irony_first(5, bad)
        with self.assertRaises(ValueError):
            pysaiyanweboo.irony_first(0, 0.5)
        for seed in (7, 11, 13, 17, 0, 4294967295):
            run = pysaiyanweboo.irony_sequence(seed, 2000)
            self.assertTrue(all(a != b for a, b in zip(run, run[1:])), seed)
            self.assertEqual(run, pysaiyanweboo.irony_sequence(seed, 2000))
            self.assertGreaterEqual(len(set(run)), 19, "a long run reaches (almost) all of them")

    # The Dart widget tests pump an 800x600 surface; the body under the app bar is 800x544, the card (max width 520) is centred and the handle sits at the top of it.
    ARENA = (800, 544)
    CARD = (140.0, 172.0, 660.0, 372.0)
    HANDLE = (376.0, 180.0, 424.0, 212.0)

    @staticmethod
    def shifted(rect, dx, dy):
        return (rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy)

    def drop(self, dx, dy):
        return pysaiyanweboo.irony_drop(self.ARENA, self.shifted(self.CARD, dx, dy), self.shifted(self.HANDLE, dx, dy))

    def test_a_small_drag_keeps_the_message(self):
        self.assertEqual(self.drop(48, 32), {"action": "none", "dx": 0.0, "dy": 0.0})

    def test_moving_the_card_fully_outside_spawns_the_next_message(self):
        self.assertEqual(self.drop(1600, 0)["action"], "spawn")
        self.assertEqual(self.drop(0, 600)["action"], "spawn")
        self.assertEqual(self.drop(-900, 0)["action"], "spawn")
        # touching along an edge is not overlapping; one pixel of overlap is
        self.assertEqual(self.drop(800 - 140.0, 0)["action"], "spawn")
        self.assertEqual(self.drop(800 - 140.0 - 1, 0)["action"], "snap")

    def test_partial_exit_snaps_the_handle_back_inside_eight_pixels(self):
        for dy in (0 - self.HANDLE[3] - 12, 0 - self.HANDLE[3] + 4, -300.0, -175.0):
            handle = self.shifted(self.HANDLE, 0, dy)
            card = self.shifted(self.CARD, 0, dy)
            self.assertGreater(card[3], 0, "precondition: the card body stays partly visible")
            result = pysaiyanweboo.irony_drop(self.ARENA, card, handle)
            self.assertEqual(result["action"], "snap", dy)
            moved = self.shifted(handle, result["dx"], result["dy"])
            self.assertTrue(pysaiyanweboo.rect_inside(moved, pysaiyanweboo.rect_deflate((0, 0, *self.ARENA), 8)), (dy, moved))
            self.assertAlmostEqual(moved[1], 8.0)

    def test_a_handle_exactly_on_the_safe_inset_stays_where_it_is(self):
        self.assertEqual(pysaiyanweboo.irony_drop(self.ARENA, (0, 0, 100, 100), (8, 8, 56, 40))["action"], "none")
        self.assertEqual(pysaiyanweboo.irony_drop(self.ARENA, (0, 0, 100, 100), (7.5, 8, 55.5, 40))["action"], "snap")
        self.assertEqual(pysaiyanweboo.irony_drop(self.ARENA, (0, 0, 100, 100), (8, 8, 56, 40))["action"], "none")

    def test_missing_measurements_end_the_drag_quietly(self):
        none = {"action": "none", "dx": 0.0, "dy": 0.0}
        self.assertEqual(pysaiyanweboo.irony_drop(self.ARENA, None, self.HANDLE), none)
        self.assertEqual(pysaiyanweboo.irony_drop(self.ARENA, None, None), none)
        self.assertEqual(pysaiyanweboo.irony_drop(self.ARENA, self.CARD, None), none)

    def test_a_handle_as_large_as_the_arena_is_centred(self):
        result = pysaiyanweboo.irony_drop((100, 100), (0, 0, 120, 120), (-10, -10, 110, 110))
        self.assertEqual(result["action"], "snap")
        self.assertEqual((result["dx"], result["dy"]), (0.0, 0.0))
        shifted = pysaiyanweboo.irony_drop((100, 100), (-20, -20, 100, 100), (-30, -30, 90, 90))
        self.assertEqual((shifted["dx"], shifted["dy"]), (20.0, 20.0))

    def test_rect_rules(self):
        self.assertTrue(pysaiyanweboo.rect_overlaps((0, 0, 10, 10), (9, 9, 20, 20)))
        self.assertFalse(pysaiyanweboo.rect_overlaps((0, 0, 10, 10), (10, 0, 20, 10)))
        self.assertFalse(pysaiyanweboo.rect_overlaps((0, 0, 10, 10), (0, 10, 10, 20)))
        self.assertTrue(pysaiyanweboo.rect_inside((1, 1, 9, 9), (0, 0, 10, 10)))
        self.assertTrue(pysaiyanweboo.rect_inside((0, 0, 10, 10), (0, 0, 10, 10)))
        self.assertFalse(pysaiyanweboo.rect_inside((0, 0, 10.5, 10), (0, 0, 10, 10)))
        self.assertEqual(pysaiyanweboo.rect_deflate((0, 0, 100, 50), 8), (8.0, 8.0, 92.0, 42.0))
        self.assertEqual(pysaiyanweboo.rect_clamp_inside((-20, 5, 30, 25), (0, 0, 100, 100), 8), (8.0, 8.0, 58.0, 28.0))
        for bad in ((1, 2, 3), (1, 2, 3, float("nan")), (1, 2, 3, True), "abcd", None):
            with self.assertRaises(ValueError, msg=bad):
                pysaiyanweboo.rect_overlaps(bad, (0, 0, 1, 1))
        with self.assertRaises(ValueError):
            pysaiyanweboo.irony_drop((float("inf"), 10), self.CARD, self.HANDLE)

    def test_a_seeded_fuzz_always_ends_with_the_handle_reachable_or_the_card_gone(self):
        rng = random.Random(20261103)
        for _ in range(5000):
            width, height = rng.randint(120, 1000), rng.randint(120, 1000)
            card = (rng.uniform(-600, 1200), rng.uniform(-600, 1200))
            cw, ch, hw, hh = rng.uniform(40, 520), rng.uniform(40, 300), rng.uniform(16, 64), rng.uniform(16, 48)
            card_rect = (card[0], card[1], card[0] + cw, card[1] + ch)
            handle = (card[0] + rng.uniform(0, max(cw - hw, 0)), card[1] + rng.uniform(0, max(ch - hh, 0)))
            handle_rect = (handle[0], handle[1], handle[0] + hw, handle[1] + hh)
            result = pysaiyanweboo.irony_drop((width, height), card_rect, handle_rect)
            if not pysaiyanweboo.rect_overlaps(card_rect, (0, 0, width, height)):
                self.assertEqual(result["action"], "spawn")
                continue
            moved = self.shifted(handle_rect, result["dx"], result["dy"])
            self.assertIn(result["action"], ("none", "snap"))
            # the card moves by (clamped centre - centre), as in the Dart page, so it can land a rounding error (1e-13) off the exact inset: allow that
            if hw <= width - 16 and hh <= height - 16:
                self.assertTrue(pysaiyanweboo.rect_inside(moved, pysaiyanweboo.rect_deflate((0, 0, width, height), 8 - 1e-9)), (result, moved, width, height))

    def test_the_page_is_semantic_and_self_contained(self):
        html = pysaiyanweboo.component_document("playground")
        for needle in ('data-ui-play', 'data-counter-increment', 'data-counter-decrement', 'data-counter-reset', 'data-counter-undo', 'data-counter-history', 'data-irony-arena',
                       'data-irony-handle', 'aria-label="Drag to move message"', 'data-irony-next', 'aria-live="polite"', 'name="counter-step"'):
            self.assertIn(needle, html)
        self.assertEqual(html.count('<script'), 1)
        self.assertNotIn('http://', html.split('<style', 1)[0])
        self.assertIn("examples/playground.html", pysaiyanweboo.example_pages())
        self.assertIn("./playground.html", pysaiyanweboo.example_pages()["examples/index.html"])
        self.assertEqual(json.loads(re.search(r'data-play="([^"]*)"', html).group(1).replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#x27;", "'"))["status"], pysaiyanweboo.COUNTER_STATUS)


def ndjson(events):
    return "\n".join(json.dumps(e) for e in events)


class ReportTests(unittest.TestCase):
    """Test reports: the Python tests of flutter_navigation_basic's outcomes, flutter_machine_junit, validate_runner_junit, junit_history, multi_test_runner,
    node_test_runner and expected_child_failure are the golden values (ported case by case)."""

    SHA = "a" * 40

    def parse(self, xml):
        return ET.fromstring(xml)

    # --- outcomes (python/tests/test_outcomes.py)
    def test_a_known_skip_is_xfailed_and_a_plain_skip_is_skipped(self):
        events = [
            {"type": "testStart", "test": {"id": 1, "name": "loading suite", "metadata": {"skip": False, "skipReason": None}}},
            {"type": "testDone", "testID": 1, "result": "success", "skipped": False, "hidden": True},
            {"type": "testStart", "test": {"id": 2, "name": "works", "metadata": {"skip": False, "skipReason": None}}},
            {"type": "testDone", "testID": 2, "result": "success", "skipped": False, "hidden": False},
            {"type": "testStart", "test": {"id": 3, "name": "known gap", "metadata": {"skip": True, "skipReason": "known: pattern catalogue not on latest-stable"}}},
            {"type": "testDone", "testID": 3, "result": "success", "skipped": True, "hidden": False},
            {"type": "testStart", "test": {"id": 4, "name": "plain skip", "metadata": {"skip": True, "skipReason": "not in this env"}}},
            {"type": "testDone", "testID": 4, "result": "success", "skipped": True, "hidden": False},
            {"type": "testStart", "test": {"id": 5, "name": "x", "metadata": {"skip": True, "skipReason": "XFAIL: upper case counts too"}}},
            {"type": "testDone", "testID": 5, "result": "success", "skipped": True},
        ]
        counts = pysaiyanweboo.flutter_outcomes(ndjson(events))
        self.assertEqual((counts["passed"], counts["xfailed"], counts["skipped"], counts["failed"]), (1, 2, 1, 0))
        self.assertIn("xfailed=2", pysaiyanweboo.counts_line(counts))

    def test_bad_lines_count_as_errors_and_garbage_alone_is_not_ok(self):
        lines = [json.dumps({"type": "testStart", "test": {"id": 1, "name": "works"}}), json.dumps({"type": "testDone", "testID": 1, "result": "success"}), "{not-json", "42", ""]
        counts = pysaiyanweboo.flutter_outcomes("\n".join(lines))
        self.assertEqual((counts["passed"], counts["error"]), (1, 2))
        self.assertFalse(pysaiyanweboo.counts_summary(counts, source="flutter-json")["ok"])
        garbage = pysaiyanweboo.flutter_outcomes("truncated...\n{broken")
        self.assertEqual(garbage, {"passed": 0, "failed": 0, "skipped": 0, "xfailed": 0, "xpassed": 0, "error": 2})
        self.assertFalse(pysaiyanweboo.counts_summary(garbage, source="flutter-json")["ok"])
        self.assertEqual(pysaiyanweboo.flutter_outcomes('{"a": NaN}\n{"type": "testStart", "test": [1]}')["error"], 2, "JSON constants and a non-object test are errors")

    def test_the_receipt_round_trips(self):
        payload = pysaiyanweboo.counts_summary({"passed": 1, "failed": 0, "skipped": 2, "xfailed": 1, "xpassed": 0, "error": 0}, source="pytest")
        loaded = json.loads(json.dumps(payload))
        self.assertEqual((loaded["ok"], loaded["counts"]["xfailed"], loaded["total"]), (True, 1, 4))

    def test_nothing_passed_is_not_green_and_a_failed_load_is_an_error(self):
        self.assertFalse(pysaiyanweboo.counts_summary({}, source="x")["ok"])
        self.assertFalse(pysaiyanweboo.counts_summary({"skipped": 5}, source="x")["ok"])
        self.assertTrue(pysaiyanweboo.counts_summary({"passed": 1, "skipped": 5}, source="x")["ok"])
        broken = ndjson([*flutter_case(1, 0, "loading test/broken_test.dart", result="error", hidden=False), {"type": "done", "success": False}])
        self.assertEqual(pysaiyanweboo.flutter_outcomes(broken)["error"], 1)
        shown = ndjson([*flutter_case(1, 0, "loading test/ok_test.dart"), *flutter_case(2, 0, "real"), {"type": "done", "success": True}])
        self.assertEqual(pysaiyanweboo.flutter_outcomes(shown)["passed"], 1, "a successful, visible loading pseudo-test is not a test")
        ids = ndjson([{"type": "testStart", "test": {"id": True, "name": "a", "metadata": {"skipReason": "known: x"}}}, {"type": "testDone", "testID": True, "result": "success", "skipped": True}])
        self.assertEqual(pysaiyanweboo.flutter_outcomes(ids)["skipped"], 1, "a boolean is never a test ID, so the start's skip reason is not linked to the completion")

    # --- Flutter machine events to JUnit (python/tests/test_flutter_machine_junit.py)
    def convert(self, events):
        return pysaiyanweboo.flutter_machine_junit(ndjson(events))

    def test_per_case_failure_is_preserved(self):
        events = [{"type": "testStart", "test": {"id": 1, "name": "passes"}}, {"type": "testDone", "testID": 1, "result": "success"},
                  {"type": "testStart", "test": {"id": 2, "name": "fails"}}, {"type": "error", "testID": 2, "error": "expected true"},
                  {"type": "testDone", "testID": 2, "result": "failure"}, {"type": "done", "success": False}]
        done = self.convert(events)
        self.assertEqual(done["tests"], 2)
        cases = self.parse(done["xml"]).findall("testcase")
        self.assertEqual([c.get("name") for c in cases], ["passes", "fails"])
        self.assertIsNotNone(cases[1].find("failure"))
        self.assertEqual(cases[1].find("failure").text, "expected true")

    def test_skip_hidden_and_suite_identity_follow_the_protocol(self):
        suite = lambda sid, path: {"type": "suite", "suite": {"id": sid, "path": path}}
        events = [suite(0, "test/a_test.dart"), suite(1, "test/b_test.dart"), *flutter_case(1, 0, "loading test/a_test.dart", hidden=True), *flutter_case(2, 0, "same name"),
                  *flutter_case(3, 1, "same name"), {"type": "testStart", "test": {"id": 4, "suiteID": 1, "name": "skip me", "metadata": {"skipReason": "known: gap"}}},
                  {"type": "testDone", "testID": 4, "result": "success", "skipped": True}, {"type": "done", "success": True}]
        cases = self.parse(self.convert(events)["xml"]).findall("testcase")
        self.assertEqual([(c.get("classname"), c.get("name")) for c in cases], [("test/a_test.dart", "same name"), ("test/b_test.dart", "same name"), ("test/b_test.dart", "skip me")])
        self.assertEqual(cases[2].find("skipped").get("message"), "known: gap")
        self.assertTrue(all(c.find("skipped") is None for c in cases[:2]))

    def test_a_failed_load_stays_visible(self):
        events = [{"type": "suite", "suite": {"id": 0, "path": "test/broken_test.dart"}}, {"type": "testStart", "test": {"id": 1, "suiteID": 0, "name": "loading test/broken_test.dart"}},
                  {"type": "error", "testID": 1, "error": "Compilation failed"}, {"type": "testDone", "testID": 1, "result": "error", "hidden": False}, {"type": "done", "success": False}]
        cases = self.parse(self.convert(events)["xml"]).findall("testcase")
        self.assertEqual(len(cases), 1)
        self.assertIn("Compilation failed", cases[0].find("error").text)

    def test_incomplete_or_inconsistent_events_are_rejected(self):
        done = {"type": "done", "success": True}
        bad = {
            "only hidden": [*flutter_case(1, 0, "loading x", hidden=True), done],
            "no done": [{"type": "testStart", "test": {"id": 1, "name": "x"}}, {"type": "testDone", "testID": 1, "result": "success"}],
            "never completed": [{"type": "testStart", "test": {"id": 1, "name": "x"}}, done],
            "bad result": [*flutter_case(1, 0, "x", result="weird"), done],
            "duplicate id": [*flutter_case(1, 0, "x"), {"type": "testStart", "test": {"id": 1, "name": "y"}}, done],
            "missing id": [{"type": "testStart", "test": {"name": "x"}}, done],
            "boolean id": [{"type": "testStart", "test": {"id": True, "name": "x"}}, done],
            "nameless": [*flutter_case(1, 0, ""), done],
            "orphan error": [{"type": "error", "testID": 9, "error": "e"}, *flutter_case(1, 0, "x"), done],
            "orphan completion": [{"type": "testDone", "testID": 9, "result": "success"}, *flutter_case(1, 0, "x"), done],
            "repeated completion": [*flutter_case(1, 0, "x"), {"type": "testDone", "testID": 1, "result": "success"}, done],
        }
        for name, events in bad.items():
            with self.assertRaises(ValueError, msg=name):
                self.convert(events)
        for text in ("{broken", "42", "[]", '{"a": NaN}'):
            with self.assertRaises(ValueError, msg=text):
                pysaiyanweboo.flutter_machine_junit(text)

    def test_the_converted_xml_is_exact_and_always_parses(self):
        events = [{"type": "suite", "suite": {"id": 0, "path": 'test/<a>&"b".dart'}}, *flutter_case(1, 0, 'x < y & "z"\ttab'), {"type": "testStart", "test": {"id": 2, "suiteID": 0, "name": "bad"}},
                  {"type": "error", "testID": 2, "error": "boom \x1b[31mred\x1b[0m < & >", "stackTrace": "line1\nline2"}, {"type": "testDone", "testID": 2, "result": "failure"},
                  {"type": "testStart", "test": {"id": 3, "suiteID": 0, "name": "gap", "metadata": {"skipReason": 'xfail: "q"'}}},
                  {"type": "testDone", "testID": 3, "result": "success", "skipped": True}, {"type": "testStart", "test": {"id": 4, "suiteID": 0, "name": "empty failure"}},
                  {"type": "testDone", "testID": 4, "result": "error"}, {"type": "done", "success": False}]
        xml = self.convert(events)["xml"]
        self.assertEqual(xml, '<?xml version="1.0" encoding="UTF-8"?>\n<testsuite name="flutter" tests="4">\n'   # 🏷 written by Ironmate's structure_to_xml
                              '  <testcase name=\'x &lt; y &amp; "z"&#9;tab\' classname=\'test/&lt;a&gt;&amp;"b".dart\'></testcase>\n'
                              '  <testcase name="bad" classname=\'test/&lt;a&gt;&amp;"b".dart\'><failure message="Flutter test failure">boom \ufffd[31mred\ufffd[0m &lt; &amp; &gt;\nline1\nline2</failure></testcase>\n'
                              '  <testcase name="gap" classname=\'test/&lt;a&gt;&amp;"b".dart\'><skipped message=\'xfail: "q"\'></skipped></testcase>\n'
                              '  <testcase name="empty failure" classname=\'test/&lt;a&gt;&amp;"b".dart\'><error message="Flutter test error"></error></testcase>\n</testsuite>\n')
        root = self.parse(xml)
        self.assertEqual(root.findall("testcase")[0].get("name"), 'x < y & "z"\ttab')
        report = pysaiyanweboo.junit_report(xml)
        self.assertEqual((report["counts"]["passed"], report["counts"]["failed"], report["counts"]["xfailed"], report["counts"]["error"]), (1, 1, 1, 1))

    def test_a_realistic_stream_gives_the_same_counts_as_junit(self):
        events = [{"type": "suite", "suite": {"id": 0, "path": "test/a_test.dart"}}, *flutter_case(1, 0, "loading test/a_test.dart", hidden=True), *flutter_case(2, 0, "ok"),
                  *flutter_case(3, 0, "bad", result="failure"), *flutter_case(4, 0, "boom", result="error"),
                  {"type": "testStart", "test": {"id": 5, "suiteID": 0, "name": "gap", "metadata": {"skipReason": "known: x"}}}, {"type": "testDone", "testID": 5, "result": "success", "skipped": True},
                  {"type": "testStart", "test": {"id": 6, "suiteID": 0, "name": "skip", "metadata": {"skipReason": "later"}}}, {"type": "testDone", "testID": 6, "result": "success", "skipped": True},
                  {"type": "done", "success": False}]
        text = ndjson(events)
        self.assertEqual(pysaiyanweboo.flutter_outcomes(text), pysaiyanweboo.junit_report(pysaiyanweboo.flutter_machine_junit(text)["xml"])["counts"])
        self.assertEqual(pysaiyanweboo.flutter_outcomes(text), {"passed": 1, "failed": 1, "skipped": 1, "xfailed": 1, "xpassed": 0, "error": 1})

    # --- JUnit validation and report (python/tests/test_validate_runner_junit.py, test_multi_test_runner.py, test_node_test_runner.py)
    def test_native_junit_cases_are_counted(self):
        xml = '<testsuite tests="3"><testcase name="pass"/><testcase name="fail"><failure message="oops"/></testcase><testcase name="skip"><skipped/></testcase></testsuite>'
        self.assertEqual(pysaiyanweboo.junit_inspect(xml), {"tests": 3, "failures": 1, "errors": 0, "skipped": 1})

    def test_nested_suites_are_searched_at_any_depth(self):
        xml = '<testsuite name="root"><testsuite name="group"><testcase name="inner"/></testsuite><testcase name="top"/></testsuite>'
        self.assertEqual(pysaiyanweboo.junit_inspect(xml)["tests"], 2)
        self.assertEqual(pysaiyanweboo.junit_inspect('<testsuites><testsuite><testsuite><testcase name="deep"/></testsuite></testsuite></testsuites>')["tests"], 1)

    def test_invalid_reports_fail_closed(self):
        for xml in ("<testsuite/>", "<testsuite><testcase/></testsuite>", "<testsuite><testcase name='x'></testsuite>", "<not-junit><testcase name='x'/></not-junit>", "", "   ", "<broken",
                    '<testsuite xmlns="urn:x"><testcase name="a"/></testsuite>', '<!DOCTYPE testsuite [<!ENTITY a "b">]><testsuite><testcase name="&a;"/></testsuite>',
                    '<!doctype x><testsuite><testcase name="a"/></testsuite>', '<testsuite><testcase name=""/></testsuite>', "<testsuites/>"):
            with self.assertRaises(ValueError, msg=xml):
                pysaiyanweboo.junit_cases(xml)
        with self.assertRaises(ValueError):
            pysaiyanweboo.junit_cases("<testsuite>" + '<testcase name="a"/>' * 60000 + "</testsuite>")
        with self.assertRaises(ValueError):
            pysaiyanweboo.junit_cases(None)
        self.assertEqual(len(pysaiyanweboo.junit_cases("﻿" + '<testsuite><testcase name="a"/></testsuite>')), 1)
        self.assertEqual(len(pysaiyanweboo.junit_cases('<?xml version="1.0" encoding="UTF-8"?>\n<testsuite><testcase name="a"/></testsuite>')), 1)

    def test_a_report_counts_outcomes_and_keeps_messages_out(self):
        xml = ('<testsuites><testsuite><testcase classname="c" name="ok"/><testcase classname="c" name="bad"><failure message="SECRET_TOKEN">trace</failure></testcase>'
               '<testcase classname="c" name="boom"><error>text only</error></testcase><testcase name="gap"><skipped message="Known: later"/></testcase>'
               '<testcase name="xf"><skipped type="pytest.xfail" message="reason"/></testcase><testcase name="skip"><skipped/></testcase></testsuite></testsuites>')
        report = pysaiyanweboo.junit_report(xml)
        self.assertEqual(report["counts"], {"passed": 1, "failed": 1, "skipped": 1, "xfailed": 2, "xpassed": 0, "error": 1})
        self.assertEqual((report["total"], report["ok"], report["schema"]), (6, False, "junit-report/1"))
        self.assertEqual([(f["name"], f["kind"]) for f in report["failures"]], [("bad", "failure"), ("boom", "error")])
        self.assertEqual(report["failures"][0]["message_sha256"], hashlib.sha256(b"SECRET_TOKEN").hexdigest())
        self.assertEqual(report["failures"][1]["message_sha256"], hashlib.sha256(b"text only").hexdigest())
        self.assertNotIn("SECRET_TOKEN", json.dumps(report))
        shown = pysaiyanweboo.junit_report(xml, messages=True)
        self.assertEqual([f["message"] for f in shown["failures"]], ["SECRET_TOKEN", "text only"])

    def test_the_node_report_golden(self):
        xml = '<testsuites><testcase name="ok"/><testcase name="bad"><failure message="boom">stack</failure></testcase><testcase name="skip"><skipped/></testcase></testsuites>'
        report = pysaiyanweboo.junit_report(xml, messages=True)
        self.assertEqual((report["counts"]["passed"], report["counts"]["failed"], report["counts"]["skipped"], report["total"]), (1, 1, 1, 3))
        self.assertEqual([(f["name"], f["message"]) for f in report["failures"]], [("bad", "boom")])
        self.assertEqual([c["name"] for c in pysaiyanweboo.junit_cases(xml)], ["ok", "bad", "skip"])

    def test_a_message_longer_than_the_limit_is_cut_by_characters_not_bytes(self):
        xml = f'<testsuite><testcase classname="{"é" * 300}" name="{"😀" * 300}"><failure message="{"x" * 3000}"/></testcase></testsuite>'
        failure = pysaiyanweboo.junit_report(xml, messages=True)["failures"][0]
        self.assertEqual((len(failure["class"]), len(failure["name"]), len(failure["message"])), (200, 200, 2000))
        self.assertEqual(failure["name"], "😀" * 200)

    def test_text_after_a_comment_or_cdata_is_the_message(self):
        xml = '<testsuite><testcase name="a"><failure>one<!-- c -->two<![CDATA[ <three> ]]><b/>ignored</failure></testcase></testsuite>'
        self.assertEqual(pysaiyanweboo.junit_cases(xml)[0]["message"], "onetwo <three>")

    # --- failure history (python/tests/test_junit_history.py)
    def sample(self, test="test_one", kind="failure", report="run-specific"):
        return {"category": "test_failure", "context": {"repository": "myon-bioinformatics/flutter_navigation_basic", "report_id": report, "commit_sha": None},
                "value": {"class": "test_oracle", "test": test, "kind": kind}}

    def test_the_fingerprint_ignores_run_specific_context(self):
        a = pysaiyanweboo.junit_history_load(json.dumps(self.sample(report="first")) + "\n")
        b = pysaiyanweboo.junit_history_load(json.dumps(self.sample(report="second")) + "\n")
        self.assertEqual(a[0]["fingerprint"], b[0]["fingerprint"])
        self.assertTrue(a[0]["fingerprint"].startswith("junit-basic-v1:"))
        token = json.dumps({"class": "test_oracle", "kind": "failure", "repository": "myon-bioinformatics/flutter_navigation_basic", "test": "test_one"}, separators=(",", ":"))
        self.assertEqual(a[0]["fingerprint"], "junit-basic-v1:" + hashlib.sha256(token.encode()).hexdigest())

    def test_new_recurring_and_resolved_with_counts(self):
        rows = lambda name, count: pysaiyanweboo.junit_history_load([self.sample(name)] * count)
        report = pysaiyanweboo.junit_history(rows("same", 2) + rows("new", 1), rows("old", 1) + rows("same", 1), commit_sha=self.SHA, run_id="42", previous_commit_sha="b" * 40, previous_run_id="41")
        self.assertEqual(report["summary"], {"new": 1, "recurring": 1, "resolved": 1})
        recurring = next(x for x in report["findings"] if x["status"] == "recurring")
        self.assertEqual((recurring["previous_count"], recurring["current_count"]), (1, 2))
        self.assertEqual([f["fingerprint"] for f in report["findings"]], sorted(f["fingerprint"] for f in report["findings"]))
        self.assertEqual((report["schema"], report["fingerprint_scope"]), ("junit-history/1", "repository+class+test+kind (not root cause)"))

    def test_an_error_and_a_failure_have_distinct_fingerprints(self):
        found = pysaiyanweboo.junit_history_load([self.sample(kind=k) for k in ("failure", "error")])
        self.assertEqual(len({x["fingerprint"] for x in found}), 2)

    def test_bad_history_input_is_an_error(self):
        for kwargs in ({"commit_sha": "invalid", "run_id": "42"}, {"commit_sha": self.SHA, "run_id": "4x"}, {"commit_sha": self.SHA, "run_id": "42", "previous_commit_sha": "zz"},
                       {"commit_sha": self.SHA, "run_id": "42", "previous_run_id": "-1"}, {"commit_sha": self.SHA + "\n", "run_id": "42"}):
            with self.assertRaises(ValueError, msg=kwargs):
                pysaiyanweboo.junit_history([], [], **kwargs)
        for records in ([{"category": "test_failure", "context": {}, "value": {}}], [{"category": "test_failure", "context": [], "value": {}}],
                        [{"category": "test_failure", "context": {"repository": "a/b"}, "value": {"class": "", "test": "t", "kind": "failure"}}], '{"category": "test_failure"}\n{broken'):
            with self.assertRaises(ValueError, msg=records):
                pysaiyanweboo.junit_history_load(records)
        self.assertEqual(pysaiyanweboo.junit_history_load([{"category": "other"}, 5, None]), [])

    def test_identities_come_straight_from_a_report_without_parameters_or_messages(self):
        xml = ('<testsuite><testcase classname="tests.test_a[py3]" name="test_x[1-2]"><failure message="m1"/></testcase><testcase classname="tests.test_a" name="test_x[3-4]"><error message="m2"/></testcase>'
               '<testcase name="solo"><failure/></testcase><testcase name="fine"/></testsuite>')
        got = pysaiyanweboo.junit_failure_records(xml, "o/n")
        self.assertEqual([r["value"] for r in got["records"]], [{"class": "tests.test_a", "test": "test_x", "kind": "failure"}, {"class": "tests.test_a", "test": "test_x", "kind": "error"},
                                                                   {"class": "(none)", "test": "solo", "kind": "failure"}])
        self.assertFalse(got["truncated"])
        self.assertNotIn("m1", json.dumps(got))
        many = '<testsuite>' + "".join(f'<testcase name="t{i}"><failure/></testcase>' for i in range(7)) + "</testsuite>"
        self.assertEqual((len(pysaiyanweboo.junit_failure_records(many, "o/n", max_cases=5)["records"]), pysaiyanweboo.junit_failure_records(many, "o/n", max_cases=5)["truncated"]), (5, True))
        self.assertFalse(pysaiyanweboo.junit_failure_records(many, "o/n", max_cases=7)["truncated"])
        for repo in ("", "no-slash", "a/b/c", "a/ b", None):
            with self.assertRaises(ValueError, msg=repo):
                pysaiyanweboo.junit_failure_records(xml, repo)

    def test_two_reports_diff_into_new_recurring_and_resolved(self):
        suite = lambda *names: "<testsuite>" + "".join(f'<testcase classname="c" name="{n}"><failure/></testcase>' for n in names) + '<testcase name="fine"/></testsuite>'
        diff = pysaiyanweboo.junit_diff(suite("same", "new", "same[2]"), suite("same", "gone"))
        self.assertEqual(diff["summary"], {"new": 1, "recurring": 1, "resolved": 1})
        recurring = next(f for f in diff["findings"] if f["status"] == "recurring")
        self.assertEqual((recurring["current_count"], recurring["previous_count"]), (2, 1), "a parameterized failure shares its identity")
        self.assertEqual(diff["schema"], "junit-diff/1")

    # --- ledger and attempt records (multi_test_runner)
    def test_the_failure_ledger_accumulates_without_raw_text_and_rejects_corruption(self):
        failure = {"kind": "failure", "message_sha256": "a" * 64}
        attempts = [{"failures": [failure]}]
        once = pysaiyanweboo.failure_ledger_update(None, "node", attempts)
        twice = pysaiyanweboo.failure_ledger_update(once, "node", attempts)
        self.assertEqual((once["schema"], next(iter(once["patterns"].values()))["occurrences"], next(iter(twice["patterns"].values()))["occurrences"]), ("failure-patterns/1", 1, 2))
        self.assertEqual(next(iter(once["patterns"].values()))["occurrences"], 1, "the input ledger is not changed")
        for broken in ({"schema": "x", "patterns": {}}, {"schema": "failure-patterns/1", "patterns": []}, [], "text"):
            with self.assertRaises(ValueError, msg=broken):
                pysaiyanweboo.failure_ledger_update(broken, "node", attempts)
        many = [{"failures": [{"kind": "failure", "message_sha256": f"{i:064x}"} for i in range(501)]}]
        with self.assertRaises(ValueError):
            pysaiyanweboo.failure_ledger_update(None, "node", many)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "patterns.json"
            pysaiyanweboo.failure_ledger_file(path, "node", attempts)
            pysaiyanweboo.failure_ledger_file(path, "node", attempts)
            self.assertEqual(next(iter(json.loads(path.read_text())["patterns"].values()))["occurrences"], 2)
            path.write_text("{broken")
            with self.assertRaises(ValueError):
                pysaiyanweboo.failure_ledger_file(path, "node", attempts)
            self.assertEqual(path.read_text(), "{broken")

    def test_attempt_records_say_when_a_retry_recovered(self):
        first, second = {"exit_code": 1}, {"exit_code": 0}
        self.assertEqual({k: pysaiyanweboo.attempt_history("deno", ["a.ts"], [first, second])[k] for k in ("initial_failed", "flaky_recovered")}, {"initial_failed": True, "flaky_recovered": True})
        self.assertFalse(pysaiyanweboo.attempt_history("deno", ["a.ts"], [first, first])["flaky_recovered"])
        self.assertFalse(pysaiyanweboo.attempt_history("deno", ["a.ts"], [second])["initial_failed"])
        self.assertFalse(pysaiyanweboo.attempt_history("deno", ["a.ts"], [first])["flaky_recovered"])

    # --- allowlisted runners (python/tests/test_multi_test_runner.py, test_node_test_runner.py)
    def test_runner_commands_are_allowlisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "e2e").mkdir()
            for file in ("e2e/test.spec.ts", "test.ts", "test_pw.py"):
                (root / file).write_text("test")
            report = root / "report.xml"
            deno, cwd, env = pysaiyanweboo.runner_command("deno", root=root, files=["test.ts"], report=report)
            self.assertEqual((deno[:3], cwd, env), (["deno", "test", "--junit-path"], root.resolve(), {}))
            node, cwd, env = pysaiyanweboo.runner_command("playwright-node", root=root, files=["e2e/test.spec.ts"], report=report)
            self.assertEqual((node[:4], cwd, env["PLAYWRIGHT_JUNIT_OUTPUT_FILE"]), (["npx", "--no-install", "playwright", "test"], root.resolve() / "e2e", str(report.resolve())))
            self.assertEqual(node[-1], "test.spec.ts")
            py, _, _ = pysaiyanweboo.runner_command("playwright-python", root=root, files=["test_pw.py"], report=report)
            self.assertEqual(py[:3], [sys.executable, "-m", "pytest"])
            for files in ([], ["../escape.py"], ["not-found.ts"]):
                with self.assertRaises(ValueError, msg=files):
                    pysaiyanweboo.runner_command("deno", root=root, files=files, report=report)
            (root.parent / "outside.spec.ts").write_text("test")
            for runner, files in (("playwright-node", ["test.ts"]), ("make", ["test.ts"]), ("deno", ["../outside.spec.ts"])):
                with self.assertRaises(ValueError, msg=runner):
                    pysaiyanweboo.runner_command(runner, root=root, files=files, report=report)
            (root.parent / "outside.spec.ts").unlink()

    def suite(self, tmp, invoke, **kwargs):
        (tmp / "test_pw.py").write_text("test")
        return pysaiyanweboo.run_test_suite("playwright-python", root=tmp, files=["test_pw.py"], report=kwargs.pop("report", tmp / "r.xml"), history=kwargs.pop("history", tmp / "history.json"),
                                     invoke=invoke, **kwargs)

    def test_a_retry_keeps_the_first_failure_and_hashes_the_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            calls = []
            def invoke(cmd, **kwargs):
                calls.append(cmd)
                output = Path(next(a.split("=", 1)[1] for a in cmd if a.startswith("--junitxml=")))
                if len(calls) == 1:
                    output.write_text('<testsuites><testsuite><testcase name="bad"><failure message="SECRET_TOKEN"/></testcase></testsuite></testsuites>')
                    return mock.Mock(returncode=1)
                output.write_text('<testsuites><testsuite><testcase name="ok"/></testsuite></testsuites>')
                return mock.Mock(returncode=0)
            self.assertEqual(self.suite(tmp, invoke, retry_failed=True), 1)
            data = json.loads((tmp / "history.json").read_text())
            self.assertEqual((len(calls), len(data["attempts"]), data["initial_failed"], data["flaky_recovered"]), (2, 2, True, True))
            self.assertNotIn("SECRET_TOKEN", (tmp / "history.json").read_text())
            self.assertEqual(data["attempts"][0]["failures"][0]["message_sha256"], hashlib.sha256(b"SECRET_TOKEN").hexdigest())

    def test_missing_or_all_skipped_junit_fails_closed(self):
        for xml in (None, '<testsuites><testsuite><testcase name="skip"><skipped/></testcase></testsuite></testsuites>'):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                def invoke(cmd, **kwargs):
                    if xml:
                        (tmp / "r.xml").write_text(xml)
                    return mock.Mock(returncode=0)
                self.assertEqual(self.suite(tmp, invoke), 1, xml)

    def test_the_first_success_removes_a_previous_retry_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            retry = tmp / "r.retry.xml"
            retry.write_text('<testsuites><testcase name="old-retry"/></testsuites>')
            def invoke(cmd, **kwargs):
                (tmp / "r.xml").write_text('<testsuites><testcase name="ok"/></testsuites>')
                return mock.Mock(returncode=0)
            self.assertEqual(self.suite(tmp, invoke, retry_failed=True), 0)
            self.assertFalse(retry.exists())
            self.assertEqual(len(json.loads((tmp / "history.json").read_text())["attempts"]), 1)

    def test_a_stale_report_never_stands_in_and_a_missing_runner_is_127(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "r.xml").write_text('<testsuites><testcase name="stale"/></testsuites>')
            def missing(cmd, **kwargs):
                raise FileNotFoundError()
            self.assertEqual(self.suite(tmp, missing), 127)
            self.assertFalse((tmp / "r.xml").exists())
            def slow(cmd, **kwargs):
                raise subprocess.TimeoutExpired(cmd, 1)
            self.assertEqual(self.suite(tmp, slow), 124)
            with self.assertRaises(ValueError):
                self.suite(tmp, missing, timeout=0)

    def test_a_corrupt_ledger_does_not_mask_a_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            ledger = tmp / "ledger.json"
            ledger.write_text("{broken")
            def invoke(cmd, **kwargs):
                (tmp / "r.xml").write_text('<testsuites><testcase name="bad"><failure message="expected"/></testcase></testsuites>')
                return mock.Mock(returncode=1)
            with mock.patch("sys.stderr") as err:
                self.assertEqual(self.suite(tmp, invoke, ledger=ledger), 1)
            self.assertEqual(ledger.read_text(), "{broken")
            self.assertIn("⚠️ failure ledger update skipped", "".join(c.args[0] for c in err.write.call_args_list))

    @unittest.skipUnless(fleet.node(minimum=0), "Node unavailable")   # minimum=0: any Node, as before (node_test_run needs `node --test`, not Node 26)
    def test_real_node_success_failure_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            js = tmp / "checks.test.mjs"
            js.write_text("import test from 'node:test';\ntest('passes', () => {});\ntest('fails', () => {throw new Error('sentinel failure')});\n")
            report, receipt = tmp / "node.xml", tmp / "summary.json"
            with mock.patch("sys.stdout"):
                self.assertEqual(pysaiyanweboo.node_test_run(root=tmp, files=[js.name], report=report, receipt=receipt), 1)
                data = json.loads(receipt.read_text())
                self.assertEqual((data["failed"], data["passed"]), (1, 1))
                self.assertIn("sentinel failure", data["failures"][0]["message"])
                self.assertEqual(pysaiyanweboo.node_test_run(root=tmp, files=[js.name], report=report, receipt=receipt, name_pattern="^passes$"), 0)
                self.assertEqual(json.loads(receipt.read_text())["failed"], 0)
                receipt.write_text('{"ok":true}')
                self.assertNotEqual(pysaiyanweboo.node_test_run(root=tmp, files=[js.name], report=report, receipt=receipt, name_pattern="^never-matches$"), 0)
                self.assertFalse(receipt.exists())
                for style in (js.name, "./" + js.name, str(js)):
                    self.assertNotEqual(pysaiyanweboo.node_test_run(root=tmp, files=[style], report=report, name_pattern="^never-matches$"), 0, style)

    def test_node_runner_fails_closed_without_node_or_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report, receipt = tmp / "node.xml", tmp / "summary.json"
            report.write_text('<testsuites><testcase name="stale"/></testsuites>')
            receipt.write_text('{"ok":true}')
            with mock.patch("sys.stderr"):
                self.assertEqual(pysaiyanweboo.node_test_run(root=tmp, files=["x.test.mjs"], report=report, receipt=receipt, node="__node_does_not_exist__"), 127)
                self.assertEqual((report.exists(), receipt.exists()), (False, False))
                self.assertEqual(pysaiyanweboo.node_test_run(root=tmp, files=[], report=report), 2)

    # --- a child that is meant to fail (python/tests/test_expected_child_failure.py)
    def child(self, expect, code, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "evidence"
            status, receipt = pysaiyanweboo.expected_child_failure([sys.executable, "-c", code], expect_exit=expect, output_dir=out, **kwargs)
            return status, receipt, {n: (out / n).read_bytes() for n in ("stdout.bin", "stderr.bin")}, json.loads((out / "receipt.json").read_text())

    def test_an_expected_failure_is_recorded_without_failing_the_outer_test(self):
        status, receipt, streams, saved = self.child([7], "import sys; print('intentional stdout'); print('intentional stderr', file=sys.stderr); raise SystemExit(7)")
        self.assertEqual((status, receipt["schema"], receipt["exit_code"], receipt["expected_exit_codes"], receipt["matched_expectation"], receipt["argument_count"]),
                         (0, "expected-child-failure/1", 7, [7], True, 2))
        self.assertEqual((streams["stdout.bin"], streams["stderr.bin"]), (b"intentional stdout\n", b"intentional stderr\n"))
        self.assertEqual(saved, receipt)

    def test_an_unexpected_result_fails_the_outer_contract(self):
        status, receipt, _, _ = self.child([7], "raise SystemExit(3)")
        self.assertEqual((status, receipt["exit_code"], receipt["matched_expectation"]), (1, 3, False))

    def test_zero_cannot_be_an_expected_failure(self):
        for expect in ([0], [], [7, 0]):
            with self.assertRaises(ValueError, msg=expect):
                pysaiyanweboo.expected_child_failure([sys.executable, "-c", "pass"], expect_exit=expect, output_dir=Path(tempfile.gettempdir()) / "unused-evidence")
        with self.assertRaises(ValueError):
            pysaiyanweboo.expected_child_failure([sys.executable], expect_exit=[7], output_dir=Path(tempfile.gettempdir()) / "unused-evidence", timeout=0)
        with self.assertRaises(ValueError):
            pysaiyanweboo.expected_child_failure([], expect_exit=[7], output_dir=Path(tempfile.gettempdir()) / "unused-evidence")

    def test_a_timeout_is_bounded_and_recorded(self):
        status, receipt, _, _ = self.child([7], "import time; time.sleep(5)", timeout=0.2)
        self.assertEqual((status, receipt["timed_out"], receipt["exit_code"], receipt["matched_expectation"]), (1, True, None, False))
        self.assertGreater(receipt["stream_limit_bytes"], 0)

    def test_large_output_is_truncated_and_marked(self):
        status, receipt, streams, _ = self.child([7], "import sys; sys.stdout.write('x' * (2 * 1024 * 1024)); raise SystemExit(7)")
        self.assertEqual((status, receipt["stdout_truncated"], receipt["stderr_truncated"], len(streams["stdout.bin"])), (0, True, False, receipt["stream_limit_bytes"]))

    # --- what the page shows
    def test_the_page_reads_only_junit_xml(self):
        junit = '<testsuite><testcase name="a"/><testcase classname="c" name="b"><failure message="m"/></testcase></testsuite>'
        read = pysaiyanweboo.report_read(junit)
        self.assertEqual(read, pysaiyanweboo.junit_report(junit) | {"line": "passed=1 failed=1 skipped=0 xfailed=0 xpassed=0 error=0 total=2 ok=false"})
        self.assertIn("diff", pysaiyanweboo.report_read(junit, junit))
        self.assertNotIn("diff", pysaiyanweboo.report_read(junit, "   "))
        stream = ndjson([*flutter_case(1, 0, "ok"), {"type": "done", "success": True}])
        for text in ("", "plain words", "[1]", "{}", stream):
            with self.assertRaises(ValueError, msg=text):
                pysaiyanweboo.report_read(text)
        with self.assertRaises(ValueError):
            pysaiyanweboo.report_read(junit, stream)
        html = pysaiyanweboo.report_html()
        self.assertIn('accept=".xml,application/xml,text/xml"', html)
        self.assertNotIn("data-report-convert", html)
        self.assertNotIn("Flutter", html)

    def test_the_command_line_reads_reports_and_converts_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            good, bad, older = tmp / "good.xml", tmp / "bad.xml", tmp / "older.xml"
            good.write_text('<testsuite><testcase name="a"/></testsuite>')
            bad.write_text('<testsuite><testcase name="a"/><testcase name="b"><failure message="m"/></testcase></testsuite>')
            older.write_text('<testsuite><testcase name="a"/><testcase name="gone"><failure/></testcase></testsuite>')
            ok = pswb_cli("--junit", good, timeout=60)
            self.assertEqual((ok.returncode, json.loads(ok.stdout)["ok"]), (0, True))
            failing = pswb_cli("--junit", bad, "--previous", older, timeout=60)
            self.assertEqual(failing.returncode, 1)
            self.assertEqual(json.loads(failing.stdout)["diff"]["summary"], {"new": 1, "recurring": 0, "resolved": 1})
            both = pswb_cli("--junit", good, bad, timeout=60)
            self.assertEqual((both.returncode, len(both.stdout.strip().splitlines())), (1, 2))
            invalid = pswb_cli("--junit", tmp / "missing.xml", timeout=60)
            self.assertEqual(invalid.returncode, 2)
            self.assertNotIn(str(tmp), invalid.stderr.replace("missing.xml", ""))
            events = tmp / "events.jsonl"
            events.write_text(ndjson([*flutter_case(1, 0, "ok"), {"type": "done", "success": True}]))
            counts = pswb_cli("--flutter-events", events, "--to", tmp / "out.xml", timeout=60)
            self.assertEqual(counts.returncode, 0, counts.stderr)
            self.assertIn("passed=1", counts.stdout)
            self.assertEqual(pysaiyanweboo.junit_inspect((tmp / "out.xml").read_text())["tests"], 1)
            events.write_text("{broken")
            self.assertEqual(pswb_cli("--flutter-events", events, timeout=60).returncode, 1)
            self.assertEqual(pswb_cli("--flutter-events", events, "--to", tmp / "never.xml", timeout=60).returncode, 2)
            self.assertFalse((tmp / "never.xml").exists())
            expected = pswb_cli("--expect-exit", "7", "--output-dir", tmp / "evidence", "--", sys.executable, "-c", "raise SystemExit(7)", timeout=60)
            self.assertEqual(expected.returncode, 0, expected.stderr)
            self.assertEqual(json.loads((tmp / "evidence" / "receipt.json").read_text())["matched_expectation"], True)
            self.assertEqual(pswb_cli("--expect-exit", "0", "--output-dir", tmp / "e2", "--", sys.executable, "-c", "pass", timeout=60).returncode, 2)


class McpTests(unittest.TestCase):
    """The MCP foundation: test/shared/mcp/mcp_foundation_test.dart and mcp_integration_test.dart of flutter_navigation_basic are the golden values (ported case by case);
    RFC 7636 Appendix B is the PKCE oracle."""

    LEGACY, CURRENT = "2025-03-26", "2026-07-28"
    META = "io.modelcontextprotocol/protocolVersion"

    def routes(self, **kwargs):
        return pysaiyanweboo.McpRoutes(pysaiyanweboo.McpFoundation(), **kwargs)

    def post(self, routes, body, headers=None, method="POST", path="/mcp"):
        return routes.handle(method, path, headers or {}, json.dumps(body) if not isinstance(body, str) and body is not None else body)

    def modern_meta(self, version=None):
        return {self.META: version or self.CURRENT, "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"}, "io.modelcontextprotocol/clientCapabilities": {}}

    def modern_headers(self, method, name=None, version=None):
        out = {"mcp-protocol-version": version or self.CURRENT, "mcp-method": method}
        if name is not None:
            out["mcp-name"] = name
        return out

    # --- JSON-RPC
    def test_a_request_is_parsed_or_refused(self):
        ok = pysaiyanweboo.rpc_request_parse({"jsonrpc": "2.0", "id": 1, "method": "ping"})
        self.assertEqual((ok["method"], pysaiyanweboo.rpc_is_notification(ok)), ("ping", False))
        self.assertTrue(pysaiyanweboo.rpc_is_notification(pysaiyanweboo.rpc_request_parse('{"jsonrpc":"2.0","method":"x"}')))
        self.assertTrue(pysaiyanweboo.rpc_is_notification(pysaiyanweboo.rpc_request_parse('{"jsonrpc":"2.0","id":null,"method":"x"}')))
        for bad in ({"jsonrpc": "1.0", "method": "ping"}, {"jsonrpc": "2.0"}, {"jsonrpc": "2.0", "method": ""}, {"jsonrpc": "2.0", "method": 5}, "[1]", "{broken", "NaN", '{"jsonrpc":"2.0","method":"a","x":NaN}', None, 42, []):
            self.assertIsNone(pysaiyanweboo.rpc_request_parse(bad), bad)
        self.assertEqual(pysaiyanweboo.rpc_request("ping"), {"jsonrpc": "2.0", "method": "ping"})
        self.assertEqual(list(pysaiyanweboo.rpc_request("a", id=1, params={})), ["jsonrpc", "id", "method", "params"])

    def test_a_response_must_have_exactly_one_of_result_and_error(self):
        parse = pysaiyanweboo.rpc_response_parse
        for bad in ({"jsonrpc": "1.0", "id": 1, "result": {"ok": True}}, {"jsonrpc": "2.0", "id": 1, "result": {}, "error": {"code": -1, "message": "x"}}, {"jsonrpc": "2.0", "id": 1},
                    {"jsonrpc": "2.0", "id": 1, "error": {"code": "-32603", "message": "x"}}, {"jsonrpc": "2.0", "id": 1, "error": {"code": -32603, "message": 42}},
                    {"jsonrpc": "2.0", "id": 1, "error": {"message": "x"}}, {"jsonrpc": "2.0", "id": 1, "error": {"code": -32603}}, {"jsonrpc": "2.0", "id": 1, "error": "text"},
                    {"jsonrpc": "2.0", "id": 1, "error": {"code": True, "message": "x"}}, [], None):
            with self.assertRaises(ValueError, msg=bad):
                parse(bad)
        with self.assertRaises(ValueError):
            parse({"jsonrpc": "2.0", "id": 2, "result": {"ok": True}}, 1)
        self.assertEqual(parse({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}, 1)["result"], {"ok": True})
        self.assertEqual(parse({"jsonrpc": "2.0", "id": 2, "result": 1})["id"], 2, "no expected id: nothing to compare")
        valid = parse({"jsonrpc": "2.0", "id": 1, "error": {"code": -32603, "message": "boom", "data": {"k": 1}}})
        self.assertEqual((valid["error"]["code"], valid["error"]["message"], valid["error"]["data"]), (-32603, "boom", {"k": 1}))

    # --- PKCE and OAuth metadata
    def test_pkce_matches_rfc_7636_appendix_b(self):
        self.assertEqual(pysaiyanweboo.pkce_challenge_s256("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"), "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")
        pair = pysaiyanweboo.pkce_pair(pysaiyanweboo.mulberry32(42).__next__, 64)
        self.assertEqual((len(pair["codeVerifier"]), pair["codeChallengeMethod"], pair["codeChallenge"]), (64, "S256", pysaiyanweboo.pkce_challenge_s256(pair["codeVerifier"])))
        self.assertTrue(re.fullmatch(r"[A-Za-z0-9._~-]{64}", pair["codeVerifier"]))
        self.assertEqual(len(pysaiyanweboo.pkce_pair(None, 43)["codeVerifier"]), 43)
        self.assertEqual(len(pysaiyanweboo.pkce_pair(None, 128)["codeVerifier"]), 128)
        for length in (42, 129, 0):
            with self.assertRaises(ValueError):
                pysaiyanweboo.pkce_pair(None, length)

    AS_DOC = {"issuer": "https://auth.example.test/", "authorization_endpoint": "https://auth.example.test/authorize", "token_endpoint": "https://auth.example.test/token", "response_types_supported": ["code"]}

    def test_oauth_metadata_never_invents_what_a_server_left_out(self):
        full = pysaiyanweboo.oauth_server_metadata({**self.AS_DOC, "code_challenge_methods_supported": ["S256"], "scopes_supported": ["mcp"]})
        self.assertTrue(full["supportsPkceS256"])
        omitted = pysaiyanweboo.oauth_server_metadata(self.AS_DOC)
        self.assertEqual((omitted["code_challenge_methods_supported"], omitted["supportsPkceS256"], omitted["token_endpoint_auth_methods_supported"], omitted["grant_types_supported"]),
                         ([], False, ["client_secret_basic"], ["authorization_code", "implicit"]))
        empty = pysaiyanweboo.oauth_server_metadata({**self.AS_DOC, "code_challenge_methods_supported": [], "token_endpoint_auth_methods_supported": ["none"]})
        self.assertEqual((empty["supportsPkceS256"], empty["token_endpoint_auth_methods_supported"]), (False, ["none"]))
        self.assertTrue(pysaiyanweboo.oauth_server_metadata({**self.AS_DOC, "code_challenge_methods_supported": ["s256"]})["supportsPkceS256"])
        prm = pysaiyanweboo.oauth_resource_metadata({"resource": "https://mcp.example.test/", "authorization_servers": ["https://auth.example.test/"], "scopes_supported": ["mcp"]})
        self.assertEqual((len(prm["authorization_servers"]), prm["bearer_methods_supported"]), (1, ["header"]))

    def test_oauth_metadata_rejects_the_wrong_types(self):
        without = {k: v for k, v in self.AS_DOC.items() if k != "response_types_supported"}
        for bad in (without, {**self.AS_DOC, "response_types_supported": []}, {**self.AS_DOC, "response_types_supported": "code"}, {**self.AS_DOC, "response_types_supported": ["code", 1]},
                    {**self.AS_DOC, "registration_endpoint": 123}, {**self.AS_DOC, "registration_endpoint": ""}, {**self.AS_DOC, "issuer": ""}, {**self.AS_DOC, "token_endpoint": None},
                    {**self.AS_DOC, "scopes_supported": None}, {**self.AS_DOC, "code_challenge_methods_supported": "S256"}, [], "x"):
            with self.assertRaises(ValueError, msg=bad):
                pysaiyanweboo.oauth_server_metadata(bad)
        resource = {"resource": "https://mcp.example.test/", "authorization_servers": ["https://auth.example.test/"]}
        for bad in ({**resource, "authorization_servers": ["https://auth.example.test/", 1]}, {**resource, "authorization_servers": [""]}, {**resource, "authorization_servers": []},
                    {**resource, "resource_name": 9}, {**resource, "resource": ""}, {**resource, "bearer_methods_supported": "header"}, {"authorization_servers": ["a"]}, []):
            with self.assertRaises(ValueError, msg=bad):
                pysaiyanweboo.oauth_resource_metadata(bad)
        self.assertEqual(pysaiyanweboo.oauth_resource_metadata({**resource, "scopes_supported": None, "bearer_methods_supported": None})["bearer_methods_supported"], ["header"])
        self.assertEqual(str(self.fail_message(pysaiyanweboo.oauth_server_metadata, {**without, "issuer": ""})), "missing OAuth metadata field: response_types_supported", "Dart checks the arrays before the issuer")

    @staticmethod
    def fail_message(fn, *args):
        try:
            fn(*args)
        except ValueError as error:
            return error
        raise AssertionError("no error")

    # --- Bearer audience
    def jwt(self, aud, exp):
        return pysaiyanweboo.demo_bearer_token(aud, exp).rsplit(".", 1)[0] + ".sig"

    def test_bearer_audience_missing_expired_wrong_and_ok(self):
        now = 1789387200       # 2026-09-14 12:00 UTC, the Dart tests' clock
        inspect = lambda header, aud="https://mcp.example.test": pysaiyanweboo.bearer_inspect(header, aud, now)["status"]
        self.assertEqual(inspect(None), "missing")
        self.assertEqual(inspect(""), "missing")
        self.assertEqual(inspect("Bearer " + self.jwt("https://mcp.example.test", 1)), "expired")
        self.assertEqual(inspect("Bearer " + self.jwt("https://other.test", 9999999999)), "wrong_audience")
        self.assertEqual(inspect("Bearer " + self.jwt("https://mcp.example.test", 9999999999)), "ok")
        self.assertEqual(inspect("Bearer " + self.jwt(["https://a.test", "https://mcp.example.test"], 9999999999)), "ok")
        self.assertEqual(inspect("Bearer " + self.jwt(["https://a.test", "https://b.test"], 9999999999)), "wrong_audience")
        self.assertEqual(inspect("Bearer " + self.jwt(["https://a.test", 42], 9999999999)), "malformed")
        self.assertEqual(inspect("Bearer " + self.jwt([], 9999999999)), "malformed")
        self.assertEqual(inspect("Bearer " + self.jwt([""], 9999999999)), "malformed")
        self.assertEqual(inspect("Bearer " + self.jwt(7, 9999999999)), "malformed")
        self.assertEqual(inspect("Bearer " + self.jwt("https://other.test", 1)), "expired", "expiry is reported before the audience")
        self.assertEqual(inspect("Bearer " + self.jwt("https://mcp.example.test", now)), "expired", "an expiry that is not after now is expired")
        self.assertEqual(inspect("Bearer " + self.jwt("https://mcp.example.test", now + 1)), "ok")
        self.assertEqual(pysaiyanweboo.bearer_inspect("Bearer " + self.jwt("a", 9999999999), "a", now), {"status": "ok", "audience": "a", "expires_at": 9999999999})
        for bad in ("not-a-jwt", "Bearer not-a-jwt", "Bearer", "Basic abc.def.ghi", "Bearer a b", " Bearer x.y.z", "Bearer x.%%%.z", "Bearer x.W10.z", "Bearer x.bm90LWpzb24.z"):
            self.assertEqual(inspect(bad), "malformed", bad)
        self.assertEqual(inspect("Bearer x.e30=.z"), "wrong_audience", "a payload with no aud has no audience to match")
        self.assertEqual(inspect("bearer " + self.jwt("https://mcp.example.test", 9999999999)), "ok", "the scheme is case-insensitive")
        self.assertEqual(inspect("Bearer\t" + self.jwt("https://mcp.example.test", 9999999999)), "ok")
        no_exp = pysaiyanweboo.demo_bearer_token("a", 1).split(".")
        no_exp[1] = pysaiyanweboo._b64url_nopad(b'{"aud":"a"}')
        self.assertEqual(pysaiyanweboo.bearer_inspect("Bearer " + ".".join(no_exp), "a", now)["status"], "ok", "no exp: no expiry")

    # --- Foundation handler
    def test_the_modern_flow_discover_list_call(self):
        handler = pysaiyanweboo.McpFoundation()
        meta = {"_meta": self.modern_meta()}
        discover = handler.handle_rpc(pysaiyanweboo.rpc_request("server/discover", id=1, params=meta))
        self.assertEqual((discover["result"]["resultType"], discover["result"]["protocolVersions"]), ("complete", [self.CURRENT]))
        listed = handler.handle_rpc(pysaiyanweboo.rpc_request("tools/list", id=2, params=meta))
        self.assertTrue(listed["result"]["tools"])
        self.assertEqual((listed["result"]["ttlMs"], listed["result"]["cacheScope"]), (60000, "private"))
        called = handler.handle_rpc(pysaiyanweboo.rpc_request("tools/call", id=3, params={"name": "echo", "arguments": {"text": "hi"}, **meta}))
        self.assertEqual(called["result"]["content"][0]["text"], "hi")
        self.assertEqual(called["result"]["isError"], False)
        self.assertEqual(handler.handle_rpc(pysaiyanweboo.rpc_request("initialize", id=4, params=meta))["error"]["code"], pysaiyanweboo.RPC_METHOD_NOT_FOUND)

    def test_requests_need_the_current_meta(self):
        handler = pysaiyanweboo.McpFoundation()
        bare = handler.handle_rpc(pysaiyanweboo.rpc_request("tools/list", id=1))
        self.assertEqual((bare["error"]["code"], bare["error"]["data"]), (pysaiyanweboo.RPC_UNSUPPORTED_VERSION, {"supported": [self.CURRENT], "requested": None}))
        old = handler.handle_rpc(pysaiyanweboo.rpc_request("tools/list", id=1, params={"_meta": self.modern_meta(self.LEGACY)}))
        self.assertEqual((old["error"]["code"], old["error"]["data"]["requested"]), (pysaiyanweboo.RPC_UNSUPPORTED_VERSION, self.LEGACY))
        meta = {"_meta": self.modern_meta()}
        for request in (pysaiyanweboo.rpc_request("resources/list", id=2, params=meta), pysaiyanweboo.rpc_request("prompts/get", id=3, params={"name": "greet", **meta}),
                        pysaiyanweboo.rpc_request("ping", id=4, params=meta), pysaiyanweboo.rpc_request("resources/read", id=5, params={"uri": "demo://readme", **meta})):
            self.assertNotIn("error", handler.handle_rpc(request), request)
        self.assertEqual(handler.handle_rpc(pysaiyanweboo.rpc_request("ping", id=4, params=meta))["result"], {"resultType": "complete"})
        self.assertEqual(handler.handle_rpc(pysaiyanweboo.rpc_request("notifications/initialized", params=meta))["result"], None)
        for bad in (pysaiyanweboo.rpc_request("tools/call", id=6, params={"name": "nope", **meta}), pysaiyanweboo.rpc_request("tools/call", id=6, params={"name": "echo", "arguments": {"text": 5}, **meta}),
                    pysaiyanweboo.rpc_request("tools/call", id=6, params={"name": "echo", **meta}), pysaiyanweboo.rpc_request("resources/read", id=6, params={"uri": "x", **meta}),
                    pysaiyanweboo.rpc_request("prompts/get", id=6, params={"name": "x", **meta})):
            self.assertEqual(handler.handle_rpc(bad)["error"]["code"], pysaiyanweboo.RPC_INVALID_PARAMS, bad)

    def test_default_session_ids_are_high_entropy_and_do_not_repeat(self):
        ids = [pysaiyanweboo.mcp_session_id() for _ in range(20)]
        self.assertEqual(len(set(ids)), 20)
        for item in ids:
            self.assertTrue(re.fullmatch(r"[A-Za-z0-9_-]{24}", item), item)
        seeded = pysaiyanweboo.mulberry32(5)
        self.assertEqual(pysaiyanweboo.mcp_session_id(seeded.__next__), pysaiyanweboo.mcp_session_id(pysaiyanweboo.mulberry32(5).__next__))
        self.assertEqual(len(pysaiyanweboo.mcp_session_id(seeded.__next__, 5)), 7)

    # --- HTTP routes: Origin, auth, discovery

    def test_origin_allowed_rejected_and_absent(self):
        routes = self.routes()
        discover = {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": self.modern_meta()}}
        headers = self.modern_headers("server/discover")
        self.assertEqual(self.post(routes, discover, {**headers, "origin": "http://127.0.0.1:8787"})["status"], 200)
        self.assertEqual(self.post(routes, discover, {**headers, "origin": "http://localhost:8787"})["status"], 200)
        rejected = self.post(routes, {**discover, "id": 3}, {**headers, "origin": "https://evil.example"})
        self.assertEqual((rejected["status"], rejected["body"]), (403, {"error": "origin_forbidden", "origin": "https://evil.example"}))
        note = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {"_meta": self.modern_meta()}}
        self.assertEqual(self.post(routes, note, self.modern_headers("notifications/initialized"))["status"], 202)
        self.assertEqual(self.post(routes, note, {**self.modern_headers("notifications/initialized"), "ORIGIN": "https://evil.example"})["status"], 403, "header names ignore case")

    def test_bearer_invalid_expired_or_for_another_audience_is_401_or_403(self):
        routes = self.routes(expected_audience="http://127.0.0.1:8787/mcp", clock=lambda: 1789387200)
        note = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {"_meta": self.modern_meta()}}
        headers = self.modern_headers("notifications/initialized")
        token = lambda aud, exp: "Bearer " + pysaiyanweboo.demo_bearer_token(aud, exp)
        expired = self.post(routes, note, {**headers, "authorization": token("http://127.0.0.1:8787/mcp", 1577836800)})
        self.assertEqual((expired["status"], expired["body"]["error"], expired["body"]["reason"]), (401, "unauthorized", {"reason": "expired"}))
        wrong = self.post(routes, note, {**headers, "authorization": token("http://evil.example/mcp", 4070908800)})
        self.assertEqual((wrong["status"], wrong["body"]["error"], wrong["body"]["reason"]), (403, "forbidden", {"reason": "wrong_audience"}))
        self.assertEqual(self.post(routes, note, {**headers, "authorization": "Bearer garbage"})["status"], 401)
        ok = self.post(routes, note, {**headers, "authorization": token("http://127.0.0.1:8787/mcp", 4070908800)})
        self.assertEqual(ok["status"], 202)
        self.assertEqual(self.post(routes, note, headers)["status"], 202, "no Authorization header: no gate")

    def test_discovery_follows_the_listen_port(self):
        routes = pysaiyanweboo.McpRoutes.for_port(9999)
        self.assertEqual((routes.issuer, routes.resource, routes.expected_audience), ("http://127.0.0.1:9999", "http://127.0.0.1:9999/mcp", "http://127.0.0.1:9999/mcp"))
        self.assertTrue(pysaiyanweboo.mcp_origin_allows(routes.allowed_origins, "http://127.0.0.1:9999"))
        self.assertFalse(pysaiyanweboo.mcp_origin_allows(routes.allowed_origins, "http://127.0.0.1:8787"))
        self.assertTrue(pysaiyanweboo.mcp_origin_allows(routes.allowed_origins, None) and pysaiyanweboo.mcp_origin_allows(routes.allowed_origins, ""))
        server = routes.handle("GET", "/.well-known/oauth-authorization-server", {}, None)
        self.assertEqual((server["status"], server["body"]["issuer"], server["body"]["authorization_endpoint"], server["body"]["token_endpoint"]),
                         (200, "http://127.0.0.1:9999", "http://127.0.0.1:9999/oauth/authorize", "http://127.0.0.1:9999/oauth/token"))
        self.assertEqual(server["body"]["code_challenge_methods_supported"], ["S256"])
        self.assertNotIn("supportsPkceS256", server["body"])
        for path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp", "/.well-known/oauth-protected-resource/"):
            resource = routes.handle("GET", path, {}, None)
            self.assertEqual((resource["body"]["resource"], resource["body"]["authorization_servers"]), ("http://127.0.0.1:9999/mcp", ["http://127.0.0.1:9999"]), path)
        matrix = routes.handle("GET", "/mcp/support-matrix", {}, None)["body"]
        self.assertEqual((matrix["specificationVersion"], matrix["currentOfficialVersion"], matrix["flutterWebInAppOAuthGuaranteed"],
                          matrix["currentOfficialEra"], matrix["implementsCurrentOfficial"]), (self.CURRENT, self.CURRENT, False, True, True))
        self.assertIsNone(routes.handle("GET", "/nope", {}, None))
        not_post = routes.handle("GET", "/mcp", {}, None)
        self.assertEqual((not_post["status"], not_post["body"], not_post["headers"]), (405, {"error": "method_not_allowed"}, {"allow": "POST"}))
        self.assertEqual(routes.handle("get", "/mcp/", {}, None)["status"], 405)

    def test_a_body_that_is_not_json_rpc_is_a_parse_error(self):
        routes = self.routes()
        for body in ("{broken", "[]", '{"jsonrpc":"1.0","method":"x"}', None, ""):
            out = routes.handle("POST", "/mcp", {}, body)
            self.assertEqual((out["status"], out["body"]["error"]["code"], out["body"]["id"]), (400, pysaiyanweboo.RPC_PARSE_ERROR, None), body)

    # --- the current-official era
    def test_server_discover_and_modern_calls_need_no_session(self):
        routes = self.routes()
        discover = self.post(routes, {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": self.modern_meta()}}, self.modern_headers("server/discover"))
        self.assertEqual((discover["status"], discover["body"]["result"]["resultType"], discover["headers"]["mcp-protocol-version"]), (200, "complete", self.CURRENT))
        self.assertEqual(discover["body"]["result"]["protocolVersions"], [self.CURRENT])
        self.assertNotIn("mcp-session-id", discover["headers"])
        listed = self.post(routes, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": self.modern_meta()}}, self.modern_headers("tools/list"))
        result = listed["body"]["result"]
        self.assertEqual((listed["status"], result["resultType"], result["ttlMs"], result["cacheScope"]), (200, "complete", 60000, "private"))
        called = self.post(routes, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "via-http"}, "_meta": self.modern_meta()}},
                           self.modern_headers("tools/call", "echo"))
        self.assertEqual((called["status"], called["body"]["result"]["resultType"], called["body"]["result"]["content"][0]["text"]), (200, "complete", "via-http"))
        self.assertNotIn("ttlMs", called["body"]["result"])

    def test_modern_resources_and_prompts_have_the_modern_shape(self):
        routes = self.routes()
        def modern(method, rid, params=None, name=None):
            return self.post(routes, {"jsonrpc": "2.0", "id": rid, "method": method, "params": {**(params or {}), "_meta": self.modern_meta()}}, self.modern_headers(method, name))["body"]["result"]
        for method in ("resources/list", "prompts/list"):
            result = modern(method, 71)
            self.assertEqual((result["resultType"], result["ttlMs"], result["cacheScope"]), ("complete", 60000, "private"), method)
        self.assertEqual(modern("resources/list", 71)["resources"][0]["uri"], "demo://readme")
        self.assertEqual(modern("resources/read", 72, {"uri": "demo://readme"}, "demo://readme")["resultType"], "complete")
        self.assertEqual(modern("prompts/get", 74, {"name": "greet"}, "greet")["resultType"], "complete")
        ping = self.post(routes, {"jsonrpc": "2.0", "id": 9, "method": "ping", "params": {"_meta": self.modern_meta()}}, self.modern_headers("ping"))
        self.assertEqual((ping["status"], ping["body"]["result"]), (200, {"resultType": "complete"}))
        shaped = pysaiyanweboo.McpFoundation()._modern({"id": 1, "method": "x", "params": {"_meta": {self.META: self.CURRENT}}}, lambda: pysaiyanweboo.rpc_result(1, 5))
        self.assertEqual(shaped["result"], {"resultType": "complete", "value": 5})

    def test_an_unknown_method_is_404(self):
        routes = self.routes()
        modern = self.post(routes, {"jsonrpc": "2.0", "id": 75, "method": "totally/unknown", "params": {"_meta": self.modern_meta()}}, self.modern_headers("totally/unknown"))
        self.assertEqual((modern["status"], modern["body"]["error"]["code"], modern["headers"]["mcp-protocol-version"]), (404, pysaiyanweboo.RPC_METHOD_NOT_FOUND, self.CURRENT))
        init = self.post(routes, {"jsonrpc": "2.0", "id": 84, "method": "initialize", "params": {"_meta": self.modern_meta()}}, self.modern_headers("initialize"))
        self.assertEqual((init["status"], init["body"]["error"]["code"]), (404, pysaiyanweboo.RPC_METHOD_NOT_FOUND), "initialize went away with the legacy era")

    def modern_failure(self, headers, body, expect_status=400):
        out = self.post(self.routes(), body, headers)
        self.assertEqual(out["status"], expect_status, body)
        self.assertEqual(out["headers"], {"mcp-protocol-version": self.CURRENT})
        return out["body"]["error"]

    def test_modern_envelope_failures_are_400_with_the_right_code_and_message(self):
        discover = lambda meta, rid=70: {"jsonrpc": "2.0", "id": rid, "method": "server/discover", "params": {"_meta": meta}}
        headers = self.modern_headers("server/discover")
        meta = self.modern_meta()
        self.assertIn("clientInfo", self.modern_failure(headers, discover({self.META: self.CURRENT}))["message"])
        self.assertIn("clientInfo", self.modern_failure(headers, discover({**meta, "io.modelcontextprotocol/clientInfo": "nope"}))["message"])
        self.assertIn("clientInfo.name", self.modern_failure(headers, discover({**meta, "io.modelcontextprotocol/clientInfo": {"name": "", "version": "0"}}))["message"])
        self.assertIn("clientInfo.version", self.modern_failure(headers, discover({**meta, "io.modelcontextprotocol/clientInfo": {"name": "x"}}))["message"])
        self.assertIn("clientCapabilities", self.modern_failure(headers, discover({**meta, "io.modelcontextprotocol/clientCapabilities": "nope"}))["message"])
        self.assertIn("clientCapabilities", self.modern_failure(headers, discover({self.META: self.CURRENT, "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"}}))["message"])
        missing_method = self.modern_failure({"mcp-protocol-version": self.CURRENT}, discover(meta, 4))
        self.assertEqual((missing_method["code"], missing_method["message"]), (pysaiyanweboo.RPC_HEADER_MISMATCH, "Mcp-Method header is required"))
        unsupported = self.modern_failure(self.modern_headers("server/discover", version="2099-01-01"), discover(self.modern_meta("2099-01-01"), 5))
        self.assertEqual((unsupported["code"], unsupported["data"]), (pysaiyanweboo.RPC_UNSUPPORTED_VERSION, {"supported": [self.CURRENT], "requested": "2099-01-01"}))
        mismatch = self.modern_failure(headers, discover(self.modern_meta(self.LEGACY), 81))
        self.assertEqual((mismatch["code"], mismatch["message"], mismatch["data"]), (pysaiyanweboo.RPC_HEADER_MISMATCH, "MCP-Protocol-Version does not match body _meta", {"header": self.CURRENT, "meta": self.LEGACY}))
        method_mismatch = self.modern_failure(self.modern_headers("tools/list"), discover(meta, 80))
        self.assertEqual((method_mismatch["code"], method_mismatch["data"]), (pysaiyanweboo.RPC_HEADER_MISMATCH, {"header": "tools/list", "method": "server/discover"}))
        self.assertIn("Mcp-Method", method_mismatch["message"])
        call = lambda: {"jsonrpc": "2.0", "id": 82, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "x"}, "_meta": meta}}
        self.assertIn("Mcp-Name", self.modern_failure(self.modern_headers("tools/call"), call())["message"])
        wrong_name = self.modern_failure(self.modern_headers("tools/call", "other"), call())
        self.assertEqual((wrong_name["message"], wrong_name["data"]), ("Mcp-Name does not match body params", {"header": "other", "decoded": "other", "expected": "echo"}))
        malformed = self.modern_failure(self.modern_headers("tools/call", "=?base64?!!!?="), call())
        self.assertIn("malformed", malformed["message"])

    def test_header_only_and_meta_only_modern_markers(self):
        header_only = self.modern_failure({"mcp-protocol-version": self.CURRENT, "mcp-method": "totally/unknown"}, {"jsonrpc": "2.0", "id": 10, "method": "totally/unknown"})
        self.assertEqual(header_only["code"], pysaiyanweboo.RPC_HEADER_MISMATCH)
        meta_only = self.modern_failure({"mcp-method": "totally/unknown"}, {"jsonrpc": "2.0", "id": 15, "method": "totally/unknown", "params": {"_meta": self.modern_meta()}})
        self.assertIn("MCP-Protocol-Version", meta_only["message"])
        legacy_versions = self.modern_failure({"mcp-protocol-version": self.LEGACY, "mcp-method": "x"}, {"jsonrpc": "2.0", "id": 16, "method": "x", "params": {"_meta": self.modern_meta(self.LEGACY)}})
        self.assertEqual(legacy_versions["code"], pysaiyanweboo.RPC_UNSUPPORTED_VERSION)
        no_meta = self.modern_failure({"mcp-protocol-version": self.CURRENT}, {"jsonrpc": "2.0", "id": 17, "method": "x", "params": []})
        self.assertEqual(no_meta["message"], "params._meta is required")
        no_version = self.modern_failure({"mcp-protocol-version": self.CURRENT}, {"jsonrpc": "2.0", "id": 18, "method": "x", "params": {"_meta": {}}})
        self.assertEqual(no_version["message"], "params._meta protocolVersion is required")

    def test_header_names_travel_as_a_base64_sentinel_when_they_must(self):
        unicode_name, spaced, sentinel = "エコー", " leading ", "=?base64?YQ==?="
        for value in (unicode_name, spaced, sentinel, "trailing ", "tab\t", "x" + chr(127), "=?foo?="):
            self.assertTrue(pysaiyanweboo.mcp_header_needs_encoding(value), repr(value))
        for value in ("echo", "demo://readme", "a b", "", "=?", "?=", "=?x"):
            self.assertFalse(pysaiyanweboo.mcp_header_needs_encoding(value), repr(value))
        encoded = pysaiyanweboo.mcp_header_encode(unicode_name)
        self.assertTrue(encoded.startswith("=?base64?"))
        self.assertEqual(pysaiyanweboo.mcp_header_decode(encoded), unicode_name)
        self.assertEqual(pysaiyanweboo.mcp_header_decode(spaced), spaced)
        self.assertEqual(pysaiyanweboo.mcp_header_decode(pysaiyanweboo.mcp_header_encode(spaced)), spaced)
        self.assertEqual(pysaiyanweboo.mcp_header_decode(pysaiyanweboo.mcp_header_encode(sentinel)), sentinel)
        self.assertIsNone(pysaiyanweboo.mcp_header_decode("=?base64?!!!?="))
        self.assertIsNone(pysaiyanweboo.mcp_header_decode("=?notbase64?YQ==?="))
        self.assertIsNone(pysaiyanweboo.mcp_header_decode("=?base64?YQ?="), "padding is required")
        self.assertIsNone(pysaiyanweboo.mcp_header_decode("=?base64?Y=Q=?="))
        self.assertIsNone(pysaiyanweboo.mcp_header_decode("=?base64?/w==?="), "bytes that are not UTF-8")
        self.assertEqual(pysaiyanweboo.mcp_header_decode("=?base64?YQ==?="), "a")
        self.assertEqual((pysaiyanweboo.mcp_header_encode("echo"), pysaiyanweboo.mcp_header_decode("echo")), ("echo", "echo"))
        self.assertEqual(pysaiyanweboo.mcp_header_decode("=?base64?" + base64.b64encode("﻿x".encode()).decode() + "?="), "﻿x", "a BOM is kept")
        routes = self.routes()
        called = self.post(routes, {"jsonrpc": "2.0", "id": 76, "method": "tools/call", "params": {"name": unicode_name, "arguments": {"text": "hi"}, "_meta": self.modern_meta()}},
                           {**self.modern_headers("tools/call"), "mcp-name": encoded})
        self.assertNotEqual(called["status"], 400)
        self.assertNotEqual(called["body"].get("error", {}).get("code"), pysaiyanweboo.RPC_HEADER_MISMATCH)
        headers = pysaiyanweboo.mcp_streamable_headers(protocol_version=self.CURRENT, method="tools/call", name=unicode_name)
        self.assertEqual(headers["mcp-name"], encoded)
        self.assertEqual(list(headers), ["content-type", "accept", "mcp-protocol-version", "mcp-method", "mcp-name"])
        plain = pysaiyanweboo.mcp_streamable_headers(accept_event_stream=False)
        self.assertEqual(plain, {"content-type": "application/json", "accept": "application/json", "mcp-protocol-version": self.CURRENT})
        self.assertEqual(pysaiyanweboo.mcp_streamable_headers()["accept"], "application/json, text/event-stream")

    # --- the client (mcp_integration_test.dart)
    def test_the_echo_demo_over_the_handler_and_over_the_routes(self):
        for make in (lambda: pysaiyanweboo.mcp_foundation_transport(pysaiyanweboo.McpFoundation()), lambda: pysaiyanweboo.mcp_in_process(self.routes())):
            demo = pysaiyanweboo.McpClient(make()).run_echo_demo("ping")
            self.assertEqual((demo["ok"], len(demo["log"])), (True, 3))
            self.assertEqual(demo["last_response"]["result"]["content"][0]["text"], "ping")
            self.assertEqual(demo["last_response"]["result"]["resultType"], "complete")
        client = pysaiyanweboo.McpClient(pysaiyanweboo.mcp_in_process(self.routes()))
        client.run_echo_demo()
        self.assertEqual((client.ping()["result"], client.list_resources()["result"]["resources"][0]["name"], client.list_prompts()["result"]["prompts"][0]["name"]), ({"resultType": "complete"}, "README", "greet"))

    def test_the_demo_stops_at_the_first_error(self):
        def respond(headers, request):
            if request["method"] == "tools/list":
                return {"status_code": 500, "headers": {}, "body": {"error": "unexpected"}}
            return {"status_code": 200, "headers": {}, "body": pysaiyanweboo.rpc_result(request["id"], {"resultType": "complete", "protocolVersions": [self.CURRENT], "capabilities": {}, "serverInfo": {}})}
        result = pysaiyanweboo.McpClient(self.transport(respond)).run_echo_demo("nope")
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["log"]), 2)

    def transport(self, responder):
        return lambda headers, body: responder(headers, pysaiyanweboo.rpc_request_parse(body))

    def test_a_failed_request_is_a_failure_with_the_right_code(self):
        failing = self.transport(lambda headers, request: {"status_code": 401, "headers": {}, "body": pysaiyanweboo.rpc_result(request["id"], {"protocolVersion": self.CURRENT})})
        init = pysaiyanweboo.McpClient(failing).list_tools()
        self.assertEqual(init["error"]["code"], pysaiyanweboo.RPC_UNAUTHORIZED)
        lying = self.transport(lambda headers, request: {"status_code": 500, "headers": {}, "body": pysaiyanweboo.rpc_result(request["id"], {"protocolVersion": self.CURRENT})})
        init = pysaiyanweboo.McpClient(lying).list_tools()
        self.assertEqual((init["error"]["code"], init["error"]["message"]), (pysaiyanweboo.RPC_INTERNAL_ERROR, "HTTP 500 with result-shaped body"))
        forbidden = pysaiyanweboo.McpClient(self.transport(lambda headers, request: {"status_code": 403, "headers": {}, "body": {"error": "forbidden"}}))
        self.assertEqual(forbidden.list_tools()["error"]["code"], pysaiyanweboo.RPC_FORBIDDEN)
        plain = pysaiyanweboo.McpClient(self.transport(lambda headers, request: {"status_code": 502, "headers": {}, "body": {"error": {"nested": 1}}}))
        self.assertEqual(plain.list_tools()["error"]["message"], '{"nested":1}')
        self.assertEqual(pysaiyanweboo.McpClient(self.transport(lambda headers, request: {"status_code": 200, "headers": {}, "body": "text"})).list_tools()["error"]["message"], "unexpected transport body")

    def test_a_malformed_json_rpc_error_becomes_a_failure_not_a_crash(self):
        for body in ({"jsonrpc": "2.0", "id": 1, "error": {"code": "-32603", "message": "x"}}, {"jsonrpc": "2.0", "id": 1, "error": {"code": -32603, "message": 42}},
                     {"jsonrpc": "2.0", "id": 1, "error": {"message": "x"}}, {"jsonrpc": "2.0", "id": 1, "error": {"code": -32603}}, {"jsonrpc": "2.0", "id": 99, "result": {}},
                     {"jsonrpc": "2.0", "id": 1}, {"jsonrpc": "1.0", "id": 1, "result": {}}):
            client = pysaiyanweboo.McpClient(self.transport(lambda headers, request, body=body: {"status_code": 200, "headers": {}, "body": body}))
            init = client.list_tools()
            self.assertIn("invalid JSON-RPC response", init["error"]["message"], body)

    def test_notification_status_parity(self):
        modern = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {"_meta": self.modern_meta()}}
        headers = pysaiyanweboo.mcp_streamable_headers(protocol_version=self.CURRENT, method="notifications/initialized")
        post = lambda transport: transport(headers, json.dumps(modern))
        unauthorized = post(pysaiyanweboo.mcp_foundation_transport(pysaiyanweboo.McpFoundation(), {"status": "unauthorized", "reason": "expired"}))
        self.assertEqual((unauthorized["status_code"], unauthorized["body"]["error"], unauthorized["body"]["message"], unauthorized["body"]["reason"]), (401, "unauthorized", "unauthorized", {"reason": "expired"}))
        forbidden = post(pysaiyanweboo.mcp_foundation_transport(pysaiyanweboo.McpFoundation(), {"status": "forbidden", "reason": "wrong_audience"}))
        self.assertEqual((forbidden["status_code"], forbidden["body"]["error"]), (403, "forbidden"))
        accepted = post(pysaiyanweboo.mcp_foundation_transport(pysaiyanweboo.McpFoundation()))
        self.assertEqual((accepted["status_code"], accepted["body"]), (202, None))
        call = {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "echo", "arguments": {}, "_meta": self.modern_meta()}}
        rejected = pysaiyanweboo.mcp_foundation_transport(pysaiyanweboo.McpFoundation())(pysaiyanweboo.mcp_streamable_headers(protocol_version=self.CURRENT, method="tools/call", name="echo"), json.dumps(call))
        self.assertEqual((rejected["status_code"], rejected["body"]["error"], rejected["body"]["code"]), (400, "notification_rejected", pysaiyanweboo.RPC_INVALID_PARAMS))

    def test_the_foundation_transport_ignores_origin_and_authorization(self):
        transport = pysaiyanweboo.mcp_foundation_transport(pysaiyanweboo.McpFoundation())
        discover = {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": self.modern_meta()}}
        headers = self.modern_headers("server/discover")
        origin = transport({**headers, "origin": "https://evil.example"}, json.dumps(discover))
        self.assertEqual(origin["status_code"], 200, "the in-process transport ignores Origin")
        unknown = transport(self.modern_headers("totally/unknown"), json.dumps({"jsonrpc": "2.0", "id": 1, "method": "totally/unknown", "params": {"_meta": self.modern_meta()}}))
        self.assertEqual((unknown["status_code"], unknown["body"]["error"]["code"]), (404, pysaiyanweboo.RPC_METHOD_NOT_FOUND))
        parse = transport({}, "{broken")
        self.assertEqual((parse["status_code"], parse["body"]["error"]["code"]), (400, pysaiyanweboo.RPC_PARSE_ERROR))

    def test_the_lab_exchange_wraps_the_routes(self):
        routes = self.routes()
        sent = pysaiyanweboo.mcp_exchange(routes, {"headers": self.modern_headers("server/discover"), "body": {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": self.modern_meta()}}})
        self.assertEqual((sent["status"], sent["headers"]), (200, {"mcp-protocol-version": self.CURRENT}))
        self.assertEqual(pysaiyanweboo.mcp_exchange(routes, {"method": "GET", "path": "/nope"})["status"], 404)
        self.assertEqual(pysaiyanweboo.mcp_exchange(routes, {"method": "GET", "path": "/mcp"})["status"], 405)
        for bad in ({"headers": []}, {"headers": {"a": 1}}):
            with self.assertRaises(ValueError):
                pysaiyanweboo.mcp_exchange(routes, bad)

    def test_the_page_is_self_contained_and_in_the_index(self):
        html = pysaiyanweboo.component_document("mcp")
        for needle in ("data-ui-mcp", "data-mcp-send", "data-mcp-template=\"toolsCall\"", "data-mcp-demo", "data-mcp-codec-in", "data-mcp-verifier", "data-mcp-auth", "data-mcp-meta", "aria-live=\"polite\""):
            self.assertIn(needle, html)
        self.assertEqual(html.count("<script"), 1)
        self.assertIn("examples/mcp-lab.html", pysaiyanweboo.example_pages())
        self.assertIn("./mcp-lab.html", pysaiyanweboo.example_pages()["examples/index.html"])
        self.assertIn("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM", html)


def typed(value):
    """JSON text that keeps 1, 1.0 and true apart (== does not) and ignores object key order."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


class PatternTests(unittest.TestCase):
    """The 792-pattern references. The golden values are the original flutter_navigation_basic oracles' own outputs (recorded, never produced by this code)."""

    go = staticmethod(pysaiyanweboo.pattern_run)

    def refused(self, family, request, message=None):
        with self.assertRaises(ValueError) as caught:
            self.go(family, request)
        if message is not None:
            self.assertEqual(str(caught.exception), message)

    def test_every_asset_the_dart_app_shows_is_reproduced_exactly(self):
        pattern_assets = json.loads((Path(__file__).resolve().parent / "fixtures" / "pattern_assets.json").read_text(encoding="utf-8"))
        assets = pattern_assets["assets"]
        self.assertEqual(len(assets), 34)
        self.assertEqual({a["family"] for a in assets}, {"collection", "order", "select", "structure", "text", "window"})
        for asset in assets:
            with self.subTest(asset["asset"]):
                self.assertEqual(typed(self.go(asset["family"], asset["request"])), typed(asset["expected"]))

    def test_the_recorded_original_outputs_are_reproduced_exactly(self):
        pattern_golden = json.loads((Path(__file__).resolve().parent / "fixtures" / "pattern_golden.json").read_text(encoding="utf-8"))
        cases = pattern_golden["cases"]
        self.assertGreaterEqual(len(cases), 800)
        seen: dict[str, set[str]] = {}
        for index, case in enumerate(cases):
            kind = "ok" if "ok" in case else "error"
            seen.setdefault(case["family"], set()).add(kind)
            with self.subTest(index=index, family=case["family"]):
                if kind == "ok":
                    self.assertEqual(typed(self.go(case["family"], case["request"])), typed(case["ok"]))
                else:
                    self.refused(case["family"], case["request"], case["error"])
        self.assertEqual(set(seen), set(pysaiyanweboo.PATTERN_RUNNERS) - {"native", "screen", "contract"}, "those three have their own golden files: assets/screens.json, app_text.json, numbered_routes.toml and contract_golden.json")
        for family in set(seen) - {"text", "structure"}:      # the two example-only families have nothing to refuse except an unknown mode
            self.assertEqual(seen[family], {"ok", "error"}, family)

    # --- query -----------------------------------------------------------------------------------------------------------------------------------
    def test_sorting_is_stable_in_both_directions(self):
        items = [{"k": 1, "i": 0}, {"k": 0, "i": 1}, {"k": 1, "i": 2}]
        order = lambda extra: [row["i"] for row in self.go("query", {"operation": "stable_sort", "items": items, "key": "k", **extra})]
        self.assertEqual(order({}), [1, 0, 2])
        self.assertEqual(order({"descending": True}), [0, 2, 1])
        self.assertEqual([r["i"] for r in self.go("query", {"operation": "custom_sort", "items": items, "key": "k", "comparator": "descending"})], [0, 2, 1])
        self.refused("query", {"operation": "stable_sort", "items": [{"k": 1}, {"k": "a"}], "key": "k"}, "mixed sort key types")
        self.refused("query", {"operation": "stable_sort", "items": [{"k": True}], "key": "k"}, "unsupported sort key")
        self.refused("query", {"operation": "custom_sort", "items": items, "key": "k", "comparator": "lambda"}, "unsupported comparator")
        self.refused("query", {"operation": "stable_sort", "items": items, "key": "k", "descending": 1}, "descending must be boolean")

    def test_grouping_keeps_one_true_and_one_point_zero_apart(self):
        groups = self.go("query", {"operation": "group_by", "key": "g", "items": [{"g": 1}, {"g": 1.0}, {"g": True}, {"g": 1}, {"g": None}]})
        self.assertEqual([typed(g["value"]) for g in groups], ["1", "1.0", "true", "null"])
        self.assertEqual([len(g["items"]) for g in groups], [2, 1, 1, 1])
        self.refused("query", {"operation": "group_by", "key": "g", "items": [{"g": [1]}]}, "group key must be scalar")

    def test_filters_and_the_geographic_radius(self):
        rows = [{"c": "a", "t": ["x"], "v": 1}, {"c": "b", "t": ["y", "z"], "v": 5}, {"c": "a", "t": [], "v": 9}]
        self.assertEqual([r["v"] for r in self.go("query", {"operation": "facet", "items": rows, "key": "c", "selected": ["a"]})], [1, 9])
        self.assertEqual([r["v"] for r in self.go("query", {"operation": "tag", "items": rows, "key": "t", "selected": ["z", "x"]})], [1, 5])
        self.assertEqual([r["v"] for r in self.go("query", {"operation": "range", "items": rows, "key": "v", "minimum": 5, "maximum": 9})], [5, 9])
        places = [{"name": "Yokohama", "latitude": 35.4437, "longitude": 139.6380}, {"name": "Osaka", "latitude": 34.6937, "longitude": 135.5023}]
        near = lambda radius: [p["name"] for p in self.go("query", {"operation": "geo", "items": places, "latitude": 35.6762, "longitude": 139.6503, "radius_km": radius})]
        self.assertEqual(near(30), ["Yokohama"])
        self.assertEqual(near(20), [])
        self.assertEqual(near(500), ["Yokohama", "Osaka"])
        self.refused("query", {"operation": "geo", "items": [], "latitude": 91, "longitude": 0, "radius_km": 1}, "invalid geographic search")
        self.refused("query", {"operation": "drop", "items": []}, "unsupported operation")

    # --- search ----------------------------------------------------------------------------------------------------------------------------------
    def test_search_helpers(self):
        search = lambda **request: self.go("search", request)
        self.assertEqual(search(operation="tokenize", text="Ｃａｆé, naïve!"), ["café", "naïve"])
        self.assertEqual(search(operation="stem", text="Running walked cats files go"), ["runn", "walk", "cat", "fil", "go"])
        self.assertEqual(search(operation="history", events=["a", "b", "A", "c"]), ["c", "A", "b"])
        self.assertEqual(search(operation="history", events=["a", "b", "c"], limit=2), ["c", "b"])
        self.assertEqual(search(operation="fuzzy", query="cat", values=["cats", "car", "dog", "cat"], max_distance=1), ["cat", "cats", "car"])
        self.assertEqual(search(operation="autocomplete", query="ＡＰ", values=["Apple", "apricot", "banana"], limit=1), ["Apple"])
        self.assertEqual(search(operation="autocomplete", query="", values=["Apple"]), [])
        self.assertEqual(search(operation="highlight", query="NAIVE", text="a naive test"), {"matched": True, "text": "a naive test"})
        self.refused("search", {"operation": "history", "events": [], "limit": 0}, "invalid history limit")
        self.refused("search", {"operation": "regex"}, "unsupported search operation")

    # --- page ------------------------------------------------------------------------------------------------------------------------------------
    def test_pages_by_offset_and_by_cursor_recover_the_dataset(self):
        items = list(range(7))
        self.assertEqual(self.go("page", {"operation": "offset", "items": items, "limit": 3, "offset": 6}), {"items": [6], "has_more": False, "next_offset": None})
        self.assertEqual(self.go("page", {"operation": "offset", "items": items, "limit": 3}), {"items": [0, 1, 2], "has_more": True, "next_offset": 3})
        for mode in ("cursor", "infinite"):
            got, cursor = [], None
            for _ in range(10):
                request = {"operation": mode, "items": items, "limit": 3}
                if cursor is not None:
                    request["cursor"] = cursor
                page = self.go("page", request)
                got.extend(page["items"])
                cursor = page["next_cursor"]
                if cursor is None:
                    break
            self.assertEqual(got, items, mode)

    def test_a_cursor_is_bound_to_the_exact_dataset(self):
        first = self.go("page", {"operation": "cursor", "items": [1, 2, 3], "limit": 1})
        cursor = first["next_cursor"]
        self.refused("page", {"operation": "cursor", "items": [1, 2, 4], "limit": 1, "cursor": cursor}, "cursor does not match dataset")
        self.refused("page", {"operation": "cursor", "items": [1, 2, 3], "limit": 1, "cursor": cursor[:-2]}, "invalid cursor")
        self.refused("page", {"operation": "cursor", "items": [1, 2, 3], "limit": 1, "cursor": ""}, "invalid cursor")
        self.refused("page", {"operation": "cursor", "items": [1], "limit": 1, "offset": 0}, "cursor mode does not accept offset")
        self.refused("page", {"operation": "offset", "items": [1], "limit": 1, "cursor": cursor}, "offset mode does not accept cursor")
        self.refused("page", {"operation": "offset", "items": [1], "limit": 1, "offset": 2}, "page position beyond dataset")
        self.refused("page", {"operation": "offset", "items": [1], "limit": 1001}, "limit too large")
        self.refused("page", {"operation": "offset", "items": [1], "limit": True}, "limit must be an integer >= 1")

    # --- score -----------------------------------------------------------------------------------------------------------------------------------
    def test_tfidf_and_minheap(self):
        first, second = self.go("score", {"operation": "tfidf", "documents": ["a b", "a c"]})
        self.assertAlmostEqual(first["a"], 0.5)
        self.assertAlmostEqual(first["b"], 0.5 * (math.log(3 / 2) + 1))
        self.assertEqual(sorted(second), ["a", "c"])
        self.assertEqual(self.go("score", {"operation": "tfidf", "documents": [""]}), [{}])
        self.assertEqual(self.go("score", {"operation": "minheap", "values": [5, 1, 3, 1], "pops": 2}), {"popped": [1, 1], "remaining_sorted": [3, 5]})
        values = [3, 1, 2]
        self.go("score", {"operation": "minheap", "values": values, "pops": 3})
        self.assertEqual(values, [3, 1, 2], "the request is never changed")
        self.refused("score", {"operation": "minheap", "values": [1], "pops": 2}, "invalid pop count")
        self.refused("score", {"operation": "minheap", "values": [True]}, "heap values must be finite numbers")

    # --- reduce ----------------------------------------------------------------------------------------------------------------------------------
    def test_reducing_actions_into_a_history(self):
        actions = [{"type": "increment", "value": 5}, {"type": "decrement", "value": 3}, {"type": "set", "value": 100}, {"type": "reset"}]
        self.assertEqual(self.go("reduce", {"mode": "redux", "initial": 10, "actions": actions}), {"schema": "state-reducer/1", "mode": "redux", "state": 10, "history": [10, 15, 12, 100, 10]})
        for bad, message in (({"type": "multiply", "value": 2}, "action requires known type"), ({"type": "set", "value": True}, "action value must be integer"),
                             ({"type": "reset", "value": 1}, "action fields do not match type"), ({"type": "increment", "value": 10 ** 9 + 1}, "action value out of bounds")):
            self.refused("reduce", {"mode": "event_state", "initial": 0, "actions": [bad]}, message)
        self.refused("reduce", {"mode": "event_state", "initial": 10 ** 9, "actions": [{"type": "increment", "value": 1}]}, "result out of bounds")
        self.refused("reduce", {"mode": "getx", "initial": 0, "actions": []}, "unsupported mode")

    # --- convert ---------------------------------------------------------------------------------------------------------------------------------
    def test_conversions(self):
        convert = lambda **request: self.go("convert", request)["value"]
        self.assertEqual(convert(operation="normalize", value="  Ａｂｃ ", case="lower"), "abc")
        self.assertEqual(convert(operation="normalize", value="e" + chr(0x301), form="NFC"), "é")
        self.assertEqual((convert(operation="coerce", target="int", value="+12"), convert(operation="coerce", target="float", value="1e3")), (12, 1000.0))
        self.assertEqual([convert(operation="coerce", target="bool", value=v) for v in ("true", "0", True, 1, 0)], [True, False, True, True, False])
        self.refused("convert", {"operation": "coerce", "target": "bool", "value": 1.0}, "invalid boolean")
        self.refused("convert", {"operation": "coerce", "target": "int", "value": "1_0"}, "invalid integer")
        self.refused("convert", {"operation": "coerce", "target": "int", "value": "9" * 5000}, "invalid integer")
        self.refused("convert", {"operation": "coerce", "target": "float", "value": "1e999"}, "non-finite float")
        self.refused("convert", {"operation": "coerce", "target": "float", "value": "nan"}, "invalid float")
        self.assertEqual((convert(operation="date", value="20240229", source="compact", target="iso"), convert(operation="date", value="2024-02-29", target="compact")), ("2024-02-29", "20240229"))
        self.refused("convert", {"operation": "date", "value": "2023-02-29"}, "invalid iso date")
        self.refused("convert", {"operation": "date", "value": "2024-W01-1"}, "invalid iso date")
        self.assertEqual((convert(operation="unit", value=1, **{"from": "km", "to": "m"}), convert(operation="unit", value=500, **{"from": "g", "to": "kg"})), (1000.0, 0.5))
        self.refused("convert", {"operation": "unit", "value": 1, "from": "kg", "to": "m"}, "incompatible units")
        self.refused("convert", {"operation": "unit", "value": 1e-320, "from": "cm", "to": "km"}, "unit conversion underflow")
        self.refused("convert", {"operation": "unit", "value": 10 ** 400, "from": "m", "to": "m"}, "unit value must be finite number")
        self.assertEqual(convert(operation="encoding", mode="utf8_to_base64", value="héllo"), "aMOpbGxv")
        self.assertEqual(convert(operation="encoding", mode="base64_to_utf8", value="aMOpbGxv"), "héllo")
        self.refused("convert", {"operation": "encoding", "mode": "base64_to_utf8", "value": "aMOpbGx"}, "invalid base64 utf8")
        self.refused("convert", {"operation": "encoding", "mode": "utf8_to_base64", "value": chr(0xD800)}, "invalid utf8 input")
        self.assertEqual((convert(operation="mask", value="1234567890"), convert(operation="mask", value="abc"), convert(operation="mask", value="日本語テスト", keep_last=2)), ("******7890", "***", "****スト"))
        self.refused("convert", {"operation": "mask", "value": "x", "keep_last": 33}, "invalid keep_last")

    # --- validate --------------------------------------------------------------------------------------------------------------------------------
    def test_validation_rules(self):
        valid = lambda operation, value, **options: self.go("validate", {"operation": operation, "value": value, **({"options": options} if options else {})})["valid"]
        self.assertEqual([valid("required", v) for v in (None, "", "  ", "x", 0, False)], [False, False, False, True, True, True])
        self.assertEqual([valid("email", v) for v in ("a@b.co", "a@b", "a b@c.de", 5)], [True, False, False, False])
        self.assertEqual([valid("password", v) for v in ("abcdefgh1234", "abcdefghijkl", "short1a")], [True, False, False])
        self.assertEqual([valid("phone", v) for v in ("+8190123456", "0901234567", "123")], [True, True, False])
        self.assertEqual([valid("url", v) for v in ("https://a.b/c", "ftp://a.b", "https://u:p@a.b", "https://a.b:0", "https://a b")], [True, False, False, False, False])
        self.assertEqual([valid("date", v) for v in ("2024-02-29", "2023-02-29", "2024-2-9")], [True, False, False])
        self.assertEqual([valid("range", v, minimum=1, maximum=5) for v in (1, 5, 6, True, "3")], [True, True, False, False, False])
        self.assertEqual([valid("regex", v, pattern="hex_color") for v in ("#ABCDEF", "#abcdeg", "ABCDEF")], [True, False, False])
        self.refused("validate", {"operation": "regex", "value": "x", "options": {"pattern": "(a+)+$"}}, "unknown named regex")
        self.refused("validate", {"operation": "range", "value": 1, "options": {"minimum": 3, "maximum": 1}}, "invalid numeric range")
        form = self.go("validate", {"operation": "form", "fields": [{"name": "mail", "rule": "email", "value": "a@b.co"}, {"name": "tel", "rule": "phone", "value": "12"}]})
        self.assertEqual(form, {"valid": False, "fields": [{"name": "mail", "valid": True}, {"name": "tel", "valid": False}]})
        self.refused("validate", {"operation": "form", "fields": []}, "form requires fields")

    # --- workflow --------------------------------------------------------------------------------------------------------------------------------
    def test_workflow_operations(self):
        flow = lambda **request: self.go("workflow", request)["result"]
        self.assertEqual(flow(operation="swap", values=[1, 2, 3], a=0, b=2), [3, 2, 1])
        self.assertEqual((flow(operation="move_top", values=[1, 2, 3], index=2), flow(operation="move_bottom", values=[1, 2, 3], index=0)), ([3, 1, 2], [2, 3, 1]))
        self.assertEqual(flow(operation="insert_sorted", values=[1, 3, 5], value=4), [1, 3, 4, 5])
        self.refused("workflow", {"operation": "insert_sorted", "values": [3, 1], "value": 2}, "input not sorted")
        undo = flow(operation="undo_redo", values=[1], commands=[{"type": "append", "value": 2}, {"type": "append", "value": 3}, {"type": "undo"}, {"type": "undo"}, {"type": "redo"}])
        self.assertEqual((undo["values"], undo["cursor"], undo["history"]), ([1, 2], 1, [[1], [1, 2], [1, 2, 3]]))
        branch = flow(operation="command", values=[], commands=[{"type": "append", "value": 1}, {"type": "undo"}, {"type": "append", "value": 9}])
        self.assertEqual((branch["history"], branch["cursor"]), ([[], [9]], 1), "a new command discards the redo branch")
        self.refused("workflow", {"operation": "memento", "values": [], "commands": [{"type": "undo"}]}, "cannot undo")
        self.refused("workflow", {"operation": "memento", "values": [], "commands": [{"type": "redo"}]}, "cannot redo")
        self.assertEqual(flow(operation="batch", values=[1, 2, 3, 4, 5], batch_size=2), [[1, 2], [3, 4], [5]])
        self.assertEqual(flow(operation="scheduler", values=[1], schedule=[0, 500]), [{"at_ms": 0, "values": [1]}, {"at_ms": 500, "values": [1]}])
        commands = [{"type": "append", "value": 2}, {"type": "append", "value": 3}]
        self.assertEqual(flow(operation="transaction", values=[1], commands=commands), {"committed": True, "values": [1, 2, 3], "applied": [0, 1], "rolled_back": False})
        self.assertEqual(flow(operation="saga", values=[1], commands=commands, fail_at=1), {"committed": False, "values": [1], "applied": [0], "rolled_back": True})
        events = [{"type": "append", "value": "x"}]
        self.assertEqual(flow(operation="pubsub", values=[], events=events, subscribers=2), {"subscribers": [events, events], "state": ["x"]})
        self.assertEqual(flow(operation="cqrs", values=[1], events=events), {"write_state": [1, "x"], "read_projection": [1, "x"]})
        self.assertEqual(flow(operation="checkpoint", values=[1, 2, 3], checkpoint=1), {"processed": [1], "remaining": [2, 3], "checkpoint": 1})
        self.refused("workflow", {"operation": "swap", "values": [1], "a": 0, "b": 1}, "index out of range")
        self.refused("workflow", {"operation": "drop", "values": []}, "unknown operation")

    # --- transform and select --------------------------------------------------------------------------------------------------------------------
    def test_transformations_keep_json_types_apart(self):
        make = lambda **request: self.go("transform", request)["values"]
        self.assertEqual(make(operation="constraint", values=[1, 1.0, True, "1"], condition={"operator": "equals", "value": 1}), [True, False, False, False])
        self.assertEqual(make(operation="partition", values=[1, 5, 3], condition={"operator": "greater_than", "value": 2}), {"matched": [5, 3], "unmatched": [1]})
        schema = {"type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}, "tags": {"type": "array", "items": {"type": "string"}}}, "additional_properties": False}
        self.assertEqual(make(operation="schema_validation", schema=schema, values=[{"id": 1}, {"id": 1.0}, {"id": 2, "tags": ["a", 1]}, {"id": 3, "x": 1}, {}]), [True, False, False, False, False])
        self.assertEqual(make(operation="pipeline", values=[" A ", "b"], steps=[{"operation": "strip"}, {"operation": "lower"}]), ["a", "b"])
        self.assertEqual(make(operation="pipeline", values=[1, 2], steps=[{"operation": "add", "value": 1}, {"operation": "multiply", "value": 2}]), [4, 6])
        self.assertEqual(make(operation="map_reduce", key="k", reducer="sum", values=[{"k": "a", "value": 1}, {"k": "b", "value": 2}, {"k": "a", "value": 3}]), [{"key": "a", "value": 4}, {"key": "b", "value": 2}])
        self.assertEqual(make(operation="flatten", values=[1, [2, [3, []]]]), [1, 2, 3])
        self.assertEqual(make(operation="zip", values=[1, 2, 3], other=["a", "b"]), [[1, "a"], [2, "b"]])
        self.refused("transform", {"operation": "zip", "values": [1], "other": [], "strict": True}, "strict zip lengths differ")
        self.refused("transform", {"operation": "flatten", "values": self._nested(101)}, "nested arrays exceed 100 levels")
        self.assertEqual(make(operation="flatten", values=self._nested(99)), [])
        self.refused("transform", {"operation": "constraint", "values": [], "condition": {"operator": "greater_than", "value": "a"}}, "ordered comparisons require numbers")

    @staticmethod
    def _nested(depth):
        value = []
        for _ in range(depth):
            value = [value]
        return [value]

    def test_selection_filters_distinct_values_and_reports_duplicates(self):
        pick = lambda **request: self.go("select", request)["values"]
        self.assertEqual(pick(values=[1, 2, 1], equals=1), [1, 1])
        rows = [{"name": "A", "profile": {"tags": ["blue"]}}, {"name": "B", "profile": {"tags": ["red"]}}, {"name": "C", "profile": {"tags": ["blue", "red"]}}]
        condition = lambda path, equals: {"path": path, "equals": equals}
        self.assertEqual([r["name"] for r in pick(values=rows, conditions=[condition(["profile", "tags", 0], "blue")])], ["A", "C"])
        self.assertEqual([r["name"] for r in pick(values=rows, match="any", conditions=[condition(["name"], "B"), condition(["profile", "tags", 1], "red")])], ["B", "C"])
        self.assertEqual([r["name"] for r in pick(values=rows, match="all", conditions=[condition(["name"], "C"), condition(["profile", "tags", 1], "red")])], ["C"])
        self.assertEqual(typed(pick(operation="distinct", values=[{"a": 1, "b": 2}, {"b": 2, "a": 1}, 1, 1.0, True, [1], [1], None, None])), typed([{"a": 1, "b": 2}, 1, 1.0, True, [1], None]))
        self.assertEqual(pick(operation="deduplicate_report", values=["a", "b", "a", "a"]), [{"input_count": 4, "unique_count": 2, "duplicate_count": 2, "has_duplicates": True}])
        self.refused("select", {"values": [], "conditions": []}, "conditions must be a non-empty list")
        self.refused("select", {"values": [], "conditions": [{"path": ["a", -1], "equals": 1}]}, "path must contain literal keys or non-negative integer indices")
        self.refused("select", {"values": [], "equals": 1, "conditions": [{"equals": 1}]}, "use equals or conditions, not both")
        self.refused("select", {"values": [], "operation": "sort"}, "operation must be filter, distinct or deduplicate_report")

    # --- order, text, window, collection, structure ----------------------------------------------------------------------------------------------
    def test_ordering_examples_and_custom_values(self):
        order = lambda mode, values=None: self.go("order", {"mode": mode, **({} if values is None else {"values": values})})["values"]
        self.assertEqual(order("basic"), [1, 2, 3, 5, 9])
        self.assertEqual(order("reverse", [1, 3, 2]), [3, 2, 1])
        self.assertEqual(order("sorted-set"), [1, 2, 3, 5])
        self.assertEqual(order("top-n", [7, 1, 9, 3, 8, 2]), [9, 8, 7])
        self.assertEqual([r["name"] for r in order("priority")], ["critical", "urgent", "normal", "later"])
        self.assertEqual([r["name"] for r in order("multi")], ["A3", "A1", "B2", "B1"])
        self.refused("order", {"mode": "basic", "values": [1, True]}, "basic ordering requires numbers")
        self.refused("order", {"mode": "shuffle"}, "unsupported ordering mode")

    def test_text_search_is_an_and_over_an_inverted_index(self):
        docs = pysaiyanweboo.PATTERN_TEXT_DOCUMENTS
        self.assertEqual(pysaiyanweboo.pattern_text_search(docs, "portable search"), ["doc-2"])
        self.assertEqual(pysaiyanweboo.pattern_text_search(docs, "the PORTABLE"), ["doc-1", "doc-2"])
        self.assertEqual(pysaiyanweboo.pattern_text_search(docs, "and the"), [])
        self.assertEqual(pysaiyanweboo.pattern_inverted_index(docs)["search"], ["doc-2", "doc-3"])
        self.assertEqual(pysaiyanweboo.pattern_tokens("Ａ b_c 12"), ["b", "c", "12"], "ASCII alphanumerics only")
        with self.assertRaises(TypeError):
            pysaiyanweboo.pattern_tokens(5)
        with self.assertRaises(ValueError):
            pysaiyanweboo.pattern_inverted_index([{"id": "", "text": "x"}])
        self.refused("text", {"mode": "fuzzy"}, "unsupported text-processing mode")

    def test_windows_clamp_and_keyset_follows_the_last_item(self):
        window = lambda mode, *commands: self.go("window", {"mode": mode, "commands": list(commands)})
        self.assertEqual((window("load-more")["values"], window("load-more", "next")["state"]["offset"]), (["item-01", "item-02", "item-03", "item-04"], 4))
        self.assertEqual(window("load-more", "next", "next", "next", "next")["state"]["offset"], 8, "the last window ends at the end")
        self.assertEqual(window("keyset", "next")["state"]["cursor"], "item-04")
        self.assertEqual(window("keyset", "next", "reset")["state"]["cursor"], "item-04", "reset moves back to the start but leaves the cursor as it was")
        self.assertEqual(window("page-size", "page-size-3")["state"]["limit"], 3)
        self.assertEqual(window("offset-limit", "offset-6")["values"], ["item-07", "item-08", "item-09", "item-10"])
        self.assertEqual(window("load-more", "refresh", "refresh")["state"]["revision"], 2)
        self.assertEqual((window("window", "next")["page"], window("window")["pages"]), (2, 3))
        self.refused("window", {"mode": "scroll"}, "unsupported mode")
        self.refused("window", {"mode": "window", "commands": ["jump"]}, "unsupported command")
        self.refused("window", {"mode": "window", "commands": "next"}, "commands must be strings")
        state = pysaiyanweboo.pattern_window_initial("window")
        self.assertEqual(pysaiyanweboo.pattern_window_step(state, "next")["offset"], 4)
        self.assertEqual(state["offset"], 0, "a step never changes the state it is given")
        self.refused("window", {"mode": "window", "commands": ["x"] * 1001}, "commands must be strings")

    def test_collection_commands(self):
        run = lambda mode, *commands: self.go("collection", {"mode": mode, "commands": [list(c) for c in commands]})
        self.assertEqual([v["selected"] for v in run("selectable", ("select", "b"), ("select", "c"), ("select", "b"))["values"]], [False, False, True, False])
        self.assertEqual(run("swipe-delete", ("select", "a"), ("delete", "a"))["state"], {"mode": "swipe-delete", "items": ["b", "c", "d"], "selected": []})
        self.assertEqual(run("reorderable", ("move-first", "d"))["state"]["items"], ["d", "a", "b", "c"])
        self.refused("collection", {"mode": "checklist", "commands": [["toggle", "z"]]}, "unknown item")
        self.refused("collection", {"mode": "checklist", "commands": [["sort"]]}, "unsupported collection command")
        self.refused("collection", {"mode": "dragging"}, "unsupported collection mode")

    def test_structure_examples(self):
        self.assertEqual([(s["header"], [i["id"] for i in s["items"]]) for s in self.go("structure", {"mode": "grouped"})["values"]], [("A", ["a1", "a2"]), ("B", ["b1", "b2"])])
        self.assertEqual([(n["id"], n["depth"]) for n in self.go("structure", {"mode": "tree"})["values"]], [("root", 0), ("left", 1), ("right", 1), ("leaf", 2)])
        self.refused("structure", {"mode": "ring"}, "unsupported mode")

    # --- the runner, the parser and the command line ---------------------------------------------------------------------------------------------
    def test_the_runner_names_unknown_families_and_wraps_crashes(self):
        with self.assertRaises(ValueError) as unknown:
            self.go("regex", {})
        self.assertIn("one of collection, concurrency, contract, convert, event_loop, future, interaction, native, order", str(unknown.exception))
        with self.assertRaises(ValueError) as caught:
            self.go("transform", {"operation": ["unhashable"], "values": []})
        self.assertTrue(str(caught.exception).startswith("invalid transform request:"))
        self.refused("order", [])
        self.refused("window", None)

    def test_the_remaining_refusals(self):
        self.assertEqual(self.go("convert", {"operation": "normalize", "value": "straße", "case": "upper"}), {"value": "STRASSE"})
        self.refused("convert", {"operation": "normalize", "value": "x", "case": "title"}, "unsupported case mode")
        self.refused("convert", {"operation": "coerce", "target": "float", "value": 10 ** 400}, "invalid float")
        self.refused("convert", {"operation": "date", "value": "20231301", "source": "compact"}, "invalid compact date")
        self.refused("convert", {"operation": "unit", "value": 1e308, "from": "km", "to": "m"}, "unit conversion overflow")
        self.assertFalse(self.go("validate", {"operation": "url", "value": "https://[::1"})["valid"], "urlsplit itself refuses an unclosed IPv6 host")
        with self.assertRaises(TypeError):
            pysaiyanweboo.pattern_without_stop_words(["a", 1])
        with self.assertRaises(TypeError):
            pysaiyanweboo.pattern_window_step([], "next")
        self.assertEqual(pysaiyanweboo.pattern_owner(199), "undecided")
        with mock.patch.dict(pysaiyanweboo.PATTERN_TITLES, {"api": "OnlyOne"}), self.assertRaises(ValueError):
            pysaiyanweboo.pattern_catalogue()

    def test_edges_of_every_limit_and_type_check(self):
        # inclusive bounds
        self.assertEqual(self.go("query", {"operation": "range", "items": [{"v": 3}, {"v": 4}], "key": "v", "minimum": 3, "maximum": 3}), [{"v": 3}])
        near = lambda lat, lon, row: self.go("query", {"operation": "geo", "items": [row], "latitude": lat, "longitude": lon, "radius_km": 0})
        self.assertEqual(near(90, 180, {"latitude": 90, "longitude": 180}), [{"latitude": 90, "longitude": 180}])
        self.assertEqual(near(-90, -180, {"latitude": -90, "longitude": -180}), [{"latitude": -90, "longitude": -180}])
        for lat, lon in ((90.5, 0), (-90.5, 0), (0, 180.5), (0, -180.5)):
            self.refused("query", {"operation": "geo", "items": [], "latitude": lat, "longitude": lon, "radius_km": 1}, "invalid geographic search")
            self.refused("query", {"operation": "geo", "items": [{"latitude": lat, "longitude": lon}], "latitude": 0, "longitude": 0, "radius_km": 1}, "invalid point coordinates")
        for key in ("", 5, None):
            self.refused("query", {"operation": "group_by", "items": [], "key": key}, "group key required")
        self.assertEqual(self.go("search", {"operation": "history", "events": ["a", "b"], "limit": 1}), ["b"])
        self.assertEqual(self.go("search", {"operation": "fuzzy", "query": "cat", "values": ["cat", "cap"], "max_distance": 0}), ["cat"])
        self.refused("search", {"operation": "fuzzy", "query": "cat", "values": [], "max_distance": True}, "invalid edit distance")
        self.refused("search", {"operation": "fuzzy", "query": "cat", "values": [], "max_distance": 11}, "invalid edit distance")
        self.assertEqual((pysaiyanweboo._pat_distance("", "abc"), pysaiyanweboo._pat_distance("kitten", "sitting"), pysaiyanweboo._pat_distance("abc", "")), (3, 3, 3))
        # case folding, not lower-casing; a stem only touches plain ASCII words
        self.assertEqual(self.go("search", {"operation": "tokenize", "text": "STRASSE Straße"}), ["strasse", "strasse"])
        self.assertEqual(self.go("search", {"operation": "stem", "text": "cafés 123s"}), ["cafés", "123s"])
        self.assertEqual(self.go("convert", {"operation": "normalize", "value": "Straße", "case": "lower"}), {"value": "strasse"})
        first, = self.go("score", {"operation": "tfidf", "documents": ["Straße STRASSE"]})
        self.assertEqual(first, {"strasse": 2 / 2 * (math.log(2 / 2) + 1)})
        # a cursor is read strictly and does not depend on the order of an object's keys
        cursor = self.go("page", {"operation": "cursor", "items": [{"a": 1, "b": 2}, {"x": 0}], "limit": 1})["next_cursor"]
        self.assertEqual(self.go("page", {"operation": "cursor", "items": [{"b": 2, "a": 1}, {"x": 0}], "limit": 1, "cursor": cursor})["items"], [{"x": 0}])
        for junk in (cursor[:3] + "!" + cursor[3:], cursor[:3] + "\n" + cursor[3:], cursor + "===="):
            self.refused("page", {"operation": "cursor", "items": [{"a": 1, "b": 2}, {"x": 0}], "limit": 1, "cursor": junk}, "invalid cursor")
        # convert
        self.refused("convert", {"operation": "coerce", "target": "bool", "value": 0.0}, "invalid boolean")
        self.refused("convert", {"operation": "coerce", "target": "bool", "value": 2}, "invalid boolean")
        self.assertEqual(self.go("convert", {"operation": "unit", "value": 0, "from": "km", "to": "m"}), {"value": 0.0})
        self.refused("convert", {"operation": "encoding", "mode": "base64_to_utf8", "value": "aMOp!bGxv"}, "invalid base64 utf8")
        self.assertEqual([self.go("convert", {"operation": "mask", "value": "abcd", "keep_last": k})["value"] for k in (0, 1, 32)], ["****", "***d", "****"])
        self.refused("convert", {"operation": "mask", "value": "abcd", "keep_last": -1}, "invalid keep_last")
        # validate
        url = lambda n: "https://a.bc/" + "x" * (n - len("https://a.bc/"))
        self.assertEqual([self.go("validate", {"operation": "url", "value": url(n)})["valid"] for n in (2048, 2049)], [True, False])
        self.assertEqual([self.go("validate", {"operation": "regex", "value": "1" * n, "options": {"pattern": "digits"}})["valid"] for n in (4096, 4097)], [True, False])
        # workflow
        self.refused("workflow", {"operation": "swap", "values": [1, 2], "a": True, "b": 0}, "index out of range")
        self.refused("workflow", {"operation": "swap", "values": [1, 2], "a": 0.5, "b": 0}, "index out of range")
        append = {"type": "append", "value": 1}
        self.assertEqual(len(self.go("workflow", {"operation": "undo_redo", "values": [], "commands": [append] * 1000})["result"]["values"]), 1000)
        self.refused("workflow", {"operation": "undo_redo", "values": [], "commands": [append] * 1001}, "commands must be array <=1000")
        self.refused("workflow", {"operation": "transaction", "values": [], "commands": [append] * 1001}, "commands must be array <=1000")
        self.assertEqual(len(self.go("workflow", {"operation": "batch", "values": list(range(1000)), "batch_size": 1000})["result"]), 1)
        self.refused("workflow", {"operation": "batch", "values": [1], "batch_size": 1001}, "invalid batch size")
        self.refused("workflow", {"operation": "batch", "values": [1], "batch_size": True}, "invalid batch size")
        self.refused("workflow", {"operation": "batch", "values": [1], "batch_size": 0}, "invalid batch size")
        self.refused("workflow", {"operation": "scheduler", "values": [], "schedule": [True]}, "invalid schedule")
        self.refused("workflow", {"operation": "scheduler", "values": [], "schedule": [60001]}, "invalid schedule")
        self.assertEqual(len(self.go("workflow", {"operation": "scheduler", "values": [], "schedule": [60000] * 1000})["result"]), 1000)
        self.refused("workflow", {"operation": "scheduler", "values": [], "schedule": [0] * 1001}, "invalid schedule")
        self.refused("workflow", {"operation": "saga", "values": [], "commands": [{"type": "append", "value": 1}], "fail_at": 1}, "invalid fail_at")
        event = {"type": "append", "value": 1}
        self.assertEqual(len(self.go("workflow", {"operation": "queue", "values": [], "events": [event] * 1000})["result"]["state"]), 1000)
        self.refused("workflow", {"operation": "queue", "values": [], "events": [event] * 1001}, "events must be array <=1000")
        self.refused("workflow", {"operation": "queue", "values": [0], "events": [event] * 1000}, "result too large")
        self.refused("workflow", {"operation": "swap", "values": list(range(1001)), "a": 0, "b": 1}, "values must be array <=1000")
        self.assertEqual(self.go("workflow", {"operation": "checkpoint", "values": [1, 2], "checkpoint": 0})["result"], {"processed": [], "remaining": [1, 2], "checkpoint": 0})
        # transform
        none = {"type": "null"}
        self.assertEqual(self.go("transform", {"operation": "schema_validation", "schema": none, "values": [None, 0, False, ""]})["values"], [True, False, False, False])
        self.assertEqual(self.go("transform", {"operation": "constraint", "condition": {"operator": "type", "type": "null"}, "values": [None, 0]})["values"], [True, False])
        loose = {"type": "object", "properties": {"a": {"type": "integer"}}}
        self.assertEqual(self.go("transform", {"operation": "schema_validation", "schema": loose, "values": [{"a": 1, "b": 2}, {"a": "x"}]})["values"], [True, False])
        less = lambda operator, values: self.go("transform", {"operation": "constraint", "condition": {"operator": operator, "value": 2}, "values": values})["values"]
        self.assertEqual((less("less_than", [1, 2, 3]), less("greater_than", [1, 2, 3])), ([True, False, False], [False, False, True]))
        self.assertEqual(self.go("transform", {"operation": "constraint", "condition": {"operator": "equals", "value": {"a": 1, "b": 2}}, "values": [{"b": 2, "a": 1}]})["values"], [True])
        with self.assertRaises(ValueError):
            self.go("transform", {"operation": "constraint", "condition": {"operator": "equals", "value": 1}, "values": [float("nan")]})
        with self.assertRaises(ValueError):
            self.go("select", {"operation": "distinct", "values": [float("nan")]})
        # windows and collections
        window = lambda **state: pysaiyanweboo.pattern_window_step({"mode": "window", "offset": 0, "limit": 4, "total": 12, **state}, "next")
        self.assertEqual(window(limit=1)["offset"], 1)
        for bad in ({"limit": 0}, {"offset": -1}, {"total": -1}, {"offset": True}, {"limit": 0.5}, {"total": "12"}):
            with self.assertRaises(ValueError, msg=bad):
                window(**bad)
        step = lambda command, **state: pysaiyanweboo.pattern_window_step({"mode": "window", "offset": 0, "limit": 4, "total": 12, **state}, command)["offset"]
        self.assertEqual((step("page-size-3", total=3), step("page-size-3", total=2), step("offset-6", total=4), step("offset-6", total=3)), (0, 0, 0, 0))
        self.assertEqual(pysaiyanweboo.pattern_window_render({"mode": "window", "offset": 0, "limit": 4, "total": 0}), {"schema": "collection-window/1", "mode": "window", "state": {"mode": "window", "offset": 0, "limit": 4, "total": 0}, "page": 0, "pages": 0, "values": []})
        self.assertEqual(pysaiyanweboo.pattern_window_render({"mode": "window", "offset": 8, "limit": 4, "total": 10})["pages"], 3)
        for state in ([], None, {"mode": "dragging", "items": [], "selected": []}, {"mode": "checklist", "items": "ab", "selected": []}, {"mode": "checklist", "items": ["a"], "selected": "a"},
                      {"mode": "checklist", "items": ["a", "a"], "selected": []}, {"mode": "checklist", "items": ["a", 1], "selected": []}, {"mode": "checklist", "items": ["a"], "selected": ["z"]}):
            with self.assertRaises(ValueError, msg=state):
                pysaiyanweboo.pattern_collection_step(state, "toggle", "a")
        self.assertEqual(len(self.go("window", {"mode": "window", "commands": ["next"] * 1000})["values"]), 4)
        self.refused("window", {"mode": "window", "commands": ["next"] * 1001}, "commands must be strings")
        self.refused("window", {"mode": "window", "commands": ["next", 5]}, "commands must be strings")
        self.assertEqual(self.go("collection", {"mode": "checklist", "commands": [["toggle"]] * 1000})["state"]["selected"], [])
        self.refused("collection", {"mode": "checklist", "commands": [["toggle"]] * 1001}, "commands must be [command] or [command, item]")
        for commands in ("toggle", [["toggle", "a", "b"]], [[]], [["toggle", 5]], [5]):
            self.refused("collection", {"mode": "checklist", "commands": commands}, "commands must be [command] or [command, item]")
        # more edges: result limits, the e-mail length, and the shape of a window's page counts
        self.assertEqual(len(self.go("search", {"operation": "autocomplete", "query": "a", "values": ["a"] * 1001, "limit": 1000})), 1000)
        self.refused("search", {"operation": "autocomplete", "query": "a", "values": [], "limit": 1001}, "invalid result limit")
        mail = lambda n: "a" * (n - len("@b.co")) + "@b.co"
        self.assertEqual([self.go("validate", {"operation": "email", "value": mail(n)})["valid"] for n in (254, 255)], [True, False])
        self.assertEqual(step("next", total=4), 0)
        self.assertEqual(step("next", total=0), 0)
        render = lambda **state: pysaiyanweboo.pattern_window_render({"mode": "window", "offset": 0, "limit": 4, "total": 12, **state})
        self.assertEqual([(render(offset=o, total=t)["page"], render(offset=o, total=t)["pages"]) for o, t in ((0, 8), (4, 8), (8, 12), (4, 12), (0, 1), (0, 4), (0, 5))],
                         [(1, 2), (2, 2), (3, 3), (2, 3), (1, 1), (1, 1), (1, 2)])
        with self.assertRaises(ValueError):
            self.go("transform", {"operation": "constraint", "condition": {"operator": "equals", "value": float("nan")}, "values": [1]})
        with self.assertRaises(ValueError):
            self.go("page", {"operation": "cursor", "items": [float("nan")], "limit": 1})
        self.assertEqual(pysaiyanweboo.PATTERN_ORDER_EXAMPLES["top-n"], [7, 1, 9, 3, 8, 2])
        self.assertEqual(pysaiyanweboo.PATTERN_ORDER_EXAMPLES["basic"], [9, 2, 5, 1, 3])
        self.assertEqual(pysaiyanweboo.PATTERN_ORDER_EXAMPLES["sorted-set"], [5, 2, 5, 1, 3, 2])
        self.assertEqual((pysaiyanweboo._pat_distance("ab", "a"), pysaiyanweboo._pat_distance("a", "ab"), pysaiyanweboo._pat_distance("flaw", "lawn"), pysaiyanweboo._pat_distance("", "")), (1, 1, 2, 0))
        self.assertEqual(len(self.go("reduce", {"mode": "redux", "initial": 0, "actions": [{"type": "reset"}] * 1000})["history"]), 1001)
        self.refused("reduce", {"mode": "redux", "initial": 0, "actions": [{"type": "reset"}] * 1001}, "actions must be array of at most 1000")
        self.assertEqual([self.go("convert", {"operation": "mask", "value": "abcd", "keep_last": k})["value"] for k in (3, 4, 5)], ["*bcd", "****", "****"])
        self.assertEqual(self.go("convert", {"operation": "mask", "value": "abcd"}), {"value": "****"})
        with self.assertRaises(ValueError) as caught:
            self.go("transform", {"operation": "schema_validation", "schema": {"type": ["string"]}, "values": []})
        self.assertEqual(str(caught.exception), "invalid JSON type")
        self.refused("transform", {"operation": "schema_validation", "schema": {"type": "string", "items": {"type": "string"}}, "values": ["ab"]}, "items requires array type")
        self.assertEqual(self.go("transform", {"operation": "constraint", "condition": {"operator": "equals", "value": {"b": 2, "a": 1}}, "values": [{"a": 1, "b": 2}]})["values"], [True])
        # select
        self.refused("select", {"values": [], "conditions": [{"path": [True], "equals": 1}]}, "path must contain literal keys or non-negative integer indices")
        self.assertEqual(self.go("select", {"values": [[7]], "conditions": [{"path": [0], "equals": 7}]})["values"], [[7]])
        self.assertEqual(self.go("select", {"values": [[7], [8]], "conditions": [{"path": [1], "equals": 8}]})["values"], [])

    def test_the_javascript_references_answer_as_their_node_tests_expect(self):
        # javascript/tests/future_patterns.test.mjs
        future = lambda mode, **extra: self.go("future", {"mode": mode, **extra})["value"]
        self.assertEqual(future("basic", task={"value": "ok"}), "ok")
        self.assertEqual(future("chain", task={"value": 2}, steps=[{"op": "multiply", "by": 3}, {"op": "add", "by": 1}]), 7)
        self.assertEqual(future("chain", task={"value": "ab"}, steps=[{"op": "uppercase"}]), "AB")
        self.assertEqual(future("error", task={"value": None, "reject": "broken"}, fallback="safe"), {"caught": "broken", "fallback": "safe"})
        self.assertEqual(future("error", task={"value": 1, "reject": "x"}, fallback=None)["fallback"], None)
        self.assertEqual(future("error", task={"value": 5}, fallback="unused"), 5)
        self.assertEqual(future("wait", tasks=[{"value": "slow", "delay_ms": 25}, {"value": "fast"}]), ["slow", "fast"])
        self.assertEqual(future("any", tasks=[{"value": "slow", "delay_ms": 30}, {"value": "fast"}]), "fast")
        self.refused("future", {"mode": "any", "tasks": [{"value": "late", "delay_ms": 30}, {"value": None, "reject": "first"}]}, "first")
        self.refused("future", {"mode": "wait", "tasks": [{"value": 1, "reject": "b", "delay_ms": 9}, {"value": 2, "reject": "a", "delay_ms": 3}, {"value": 3}]}, "a")
        self.assertEqual(future("any", tasks=[{"value": "one", "delay_ms": 1}, {"value": "zero"}]), "one", "a timer of 0 ms waits 1 ms, so the earlier created wins a tie")
        self.refused("future", {"mode": "timeout", "task": {"value": 1, "delay_ms": 30}, "timeout_ms": 5}, "timeout")
        self.assertEqual(future("timeout", task={"value": 1}, timeout_ms=100), 1)
        self.assertEqual(future("timeout", task={"value": 1, "delay_ms": 5}, timeout_ms=5), 1, "a tie goes to the task")
        self.refused("future", {"mode": "timeout", "task": {"value": 1, "reject": "late"}, "timeout_ms": 5}, "late")
        for request, message in (({"mode": "basic", "task": {"value": 1}, "other": 2}, "unknown field other"), ({"mode": "chain", "task": {"value": 1}, "steps": [{"op": "uppercase"}]}, "string input required"),
                                 ({"mode": "chain", "task": {"value": 1}, "steps": [{"op": "add"}]}, "numeric by required"), ({"mode": "wait", "tasks": []}, "tasks must contain 1..32 tasks"),
                                 ({"mode": "any", "tasks": [{"value": 1, "delay_ms": -1}]}, "delay_ms must be an integer 0..1000"), ({"mode": "timeout", "task": {"value": 1}, "timeout_ms": 0}, "timeout_ms must be 1..1000"),
                                 ({"mode": "error", "task": {"value": 1}}, "fallback required"), ({"mode": "basic", "task": {"delay_ms": 1}}, "missing field value"),
                                 ({"mode": "basic", "task": {"value": 1, "reject": ""}}, "reject must be a nonempty string"), ({"mode": "basic", "task": {"value": 1}, "9": 1, "a": 1}, "unknown field 9"),
                                 ({"mode": "nope"}, "unsupported mode"), ([], "request must be an object")):
            self.refused("future", request, message)
        self.assertEqual(future("basic", task={"value": 1, "delay_ms": 4.0}), 1, "JavaScript reads 4.0 as the integer 4")
        # javascript/tests/stream_patterns.test.mjs
        e = lambda *pairs: [{"at_ms": at, "value": value} for at, value in pairs]
        stream = lambda mode, **extra: self.go("stream", {"mode": mode, **extra})
        self.assertEqual(stream("basic", events=e((0, 1), (1, 2)))["events"], e((0, 1), (1, 2)))
        self.assertEqual(stream("controller", commands=[{"op": "add", "value": 1}, {"op": "close"}])["events"], e((0, 1)))
        self.assertEqual(stream("broadcast", events=e((0, 1)), subscribers=2)["subscribers"], [e((0, 1)), e((0, 1))])
        self.assertEqual(stream("transform", events=e((0, [1, 2])), steps=[{"op": "expand"}, {"op": "map_add", "value": 1}, {"op": "where_equals", "value": 3}])["events"], e((0, 3)))
        self.assertEqual(stream("merge", streams=[e((0, "a"), (2, "b")), e((1, "x"), (2, "y"))])["events"],
                         [{"at_ms": 0, "value": "a", "source": 0}, {"at_ms": 1, "value": "x", "source": 1}, {"at_ms": 2, "value": "b", "source": 0}, {"at_ms": 2, "value": "y", "source": 1}])
        self.assertEqual(stream("debounce", events=e((0, "a"), (5, "b"), (11, "c"), (20, "d")), duration_ms=6)["events"], e((11, "c"), (20, "d")))
        self.assertEqual(stream("throttle", events=e((0, 1), (4, 2), (5, 3)), duration_ms=5)["events"], e((0, 1), (5, 3)))
        self.assertEqual(stream("buffer", events=e((0, 1), (1, 2), (2, 3)), size=2)["events"], e((1, [1, 2]), (2, [3])))
        self.assertEqual(stream("window", events=e((0, 1), (1, 2), (2, 3)), size=2)["events"], e((1, [1, 2]), (2, [2, 3])))
        self.assertEqual(stream("window", events=e((0, 1), (1, 2), (2, 3), (3, 4)), size=3, step=1)["events"], e((2, [1, 2, 3]), (3, [2, 3, 4])))
        self.assertEqual(stream("transform", events=e((0, {"a": 1, "b": 2})), steps=[{"op": "where_equals", "value": {"b": 2, "a": 1}}])["events"], [], "the JSON text is compared, so key order matters")
        self.assertEqual(stream("transform", events=e((0, 1)), steps=[{"op": "where_equals"}])["events"], [])
        for request, message in (({"mode": "basic", "events": e((2, 1), (1, 2))}, "sorted event time"), ({"mode": "controller", "commands": [{"op": "close"}, {"op": "add", "value": 1}]}, "invalid add"),
                                 ({"mode": "controller", "commands": [{"op": "add", "value": 1}]}, "close required"), ({"mode": "controller", "commands": [{"op": "close"}, {"op": "close"}]}, "closed twice"),
                                 ({"mode": "buffer", "events": [], "size": 0}, "size"), ({"mode": "debounce", "events": [], "duration_ms": 0}, "duration"),
                                 ({"mode": "basic", "events": [{"at_ms": 1}]}, "event shape"), ({"mode": "merge", "streams": []}, "streams"), ({"mode": "transform", "events": [], "steps": []}, "steps"),
                                 ({"mode": "transform", "events": e((0, 1)), "steps": [{"op": "expand"}]}, "expand array"), ({"mode": "transform", "events": e((0, 1)), "steps": [{"op": "map_add", "value": "x"}]}, "map_add numbers"),
                                 ({"mode": "broadcast", "events": [], "subscribers": 17}, "subscribers"), ({"mode": "x"}, "mode")):
            self.refused("stream", request, message)
        self.assertEqual(stream("basic", events=e((-1, 1)))["events"], e((-1, 1)), "the first event may be at -1: the original starts its order check there")
        # javascript/tests/concurrency_patterns.test.mjs
        task = lambda value, delay_ms=0: {"value": value, "delay_ms": delay_ms}
        conc = lambda mode, **extra: self.go("concurrency", {"mode": mode, **extra})["result"]
        self.assertEqual(conc("work_queue", tasks=[task("a", 9), task("b"), task("c")]), {"values": ["a", "b", "c"], "max_active": 1})
        self.assertEqual(conc("semaphore", concurrency=2, tasks=[task(1, 12), task(2, 12), task(3)]), {"values": [1, 2, 3], "max_active": 2})
        self.assertEqual(conc("semaphore", concurrency=5, tasks=[task(1)]), {"values": [1], "max_active": 1})
        self.assertEqual(conc("semaphore", concurrency=5, tasks=[]), {"values": [], "max_active": 0})
        self.assertEqual(conc("mutex", increments=[3, -1, 4]), {"value": 6, "history": [3, 2, 6]})
        self.assertEqual(conc("cancelable", task=task("a"), cancel=True), {"status": "cancelled"})
        self.assertEqual(conc("cancelable", task=task("a"), cancel=False), {"status": "completed", "value": "a"})
        self.assertEqual(conc("parallel_map", concurrency=2, tasks=[task("slow", 12), task("fast"), task("last")]), {"values": ["slow", "fast", "last"], "max_active": 2})
        self.assertEqual(conc("progress", tasks=[task(1), task(2)])["progress"], [{"completed": 1, "total": 2}, {"completed": 2, "total": 2}])
        for request, message in (({"mode": "semaphore", "tasks": [task(1)], "concurrency": 0}, "concurrency 1..32"), ({"mode": "work_queue", "tasks": [task(1, -1)]}, "delay_ms must be 0..50"),
                                 ({"mode": "cancelable", "task": task(1), "cancel": "true"}, "cancel flag required"), ({"mode": "mutex", "increments": [1.5]}, "increments"),
                                 ({"mode": "parallel_map", "tasks": [], "concurrency": 33}, "concurrency 1..32"), ({"mode": "mutex", "increments": [2 ** 53 - 1, 1]}, "overflow"),
                                 ({"mode": "mutex", "increments": [], "tasks": []}, "unknown request keys"), ({"mode": "work_queue", "tasks": [{"delay_ms": 1}]}, "task keys"),
                                 ({"mode": "work_queue", "tasks": [5]}, "task object required"), ({"mode": "work_queue", "tasks": [task(1)] * 33}, "tasks must be an array (max 32)"),
                                 ({"mode": "nope"}, "unsupported mode"), ([], "request object")):
            self.refused("concurrency", request, message)
        # javascript/tests/event_loop_patterns.test.mjs
        loop = lambda mode, **extra: self.go("event_loop", {"mode": mode, **extra})["result"]
        self.assertEqual(loop("reactive", values=[1, 2, 3], steps=[{"op": "map_add", "value": 1}, {"op": "where_equals", "value": 3}]), [3])
        self.assertEqual([step["phase"] for step in loop("event_loop", values=["x"])], ["sync", "microtask", "timer"])
        self.assertEqual(loop("microtask", values=[]), ["sync", "microtask", "promise", "timer"])
        self.assertEqual(loop("suspend_resume", values=[1, 2, 3], pause_after=1), {"values": [1, 2, 3], "trace": ["paused", "resumed"]})
        self.assertEqual(loop("suspend_resume", values=[1, 2, 3], pause_after=3)["trace"], ["paused", "resumed"])
        self.assertEqual(loop("async_generator", values=[1, "b", None]), [1, "b", None])
        for request, message in (({"mode": "reactive", "values": [1], "steps": []}, "steps"), ({"mode": "reactive", "values": [1], "steps": [{"op": "map_add", "value": "bad"}]}, "numbers required"),
                                 ({"mode": "suspend_resume", "values": [1], "pause_after": 2}, "pause_after"), ({"mode": "microtask", "values": [], "extra": 1}, "unknown field"),
                                 ({"mode": "reactive", "values": [1]}, "missing field"), ({"mode": "x", "values": 5}, "values must be array <=1000"), ({"mode": "x", "values": []}, "unsupported mode"),
                                 ({"mode": "reactive", "values": [1], "steps": [{"op": "x", "value": 1}]}, "unsupported reactive step"), ([], "object required")):
            self.refused("event_loop", request, message)
        # javascript/tests/interaction_patterns.test.mjs: virtualWindow
        window = lambda **params: self.go("interaction", {"operation": "virtual_window", **params})["result"]
        self.assertEqual(window(count=100, itemHeight=20, scrollTop=200, viewportHeight=100, overscan=1), {"start": 9, "end": 16, "topPadding": 180, "bottomPadding": 1680})
        self.assertEqual(window(count=0, itemHeight=20, scrollTop=0, viewportHeight=100), {"start": 0, "end": 0, "topPadding": 0, "bottomPadding": 0})
        self.assertEqual(window(count=10, itemHeight=20, scrollTop=0, viewportHeight=40), {"start": 0, "end": 4, "topPadding": 0, "bottomPadding": 120})
        self.refused("interaction", {"operation": "virtual_window", "count": 10, "itemHeight": 0, "scrollTop": 0, "viewportHeight": 100}, "invalid viewport configuration")
        self.refused("interaction", {"operation": "virtual_window", "count": 10.5, "itemHeight": 1, "scrollTop": 0, "viewportHeight": 100}, "invalid viewport configuration")
        self.refused("interaction", {"operation": "virtual_window", "count": -1, "itemHeight": 1, "scrollTop": 0, "viewportHeight": 100}, "invalid viewport number")
        self.refused("interaction", {"operation": "virtual_window", "count": 1, "itemHeight": 1, "scrollTop": 0}, "invalid viewport number")
        self.refused("interaction", {"operation": "virtual_window", "count": 1, "itemHeight": 1, "scrollTop": 0, "viewportHeight": 1, "overscan": None}, "invalid viewport number")
        self.refused("interaction", {"operation": "nope"}, "unsupported operation")

    def test_the_debounce_follows_the_node_test_with_fake_timers(self):
        callbacks, seen, ids = {}, [], [0]

        def set_timeout(fn, ms):
            ids[0] += 1
            callbacks[ids[0]] = fn
            return ids[0]
        trigger = pysaiyanweboo.PatternDebouncer(seen.append, 20, set_timeout, lambda key: callbacks.pop(key, None))
        trigger("first")
        trigger("last")
        self.assertEqual(len(callbacks), 1)
        key, callback = next(iter(callbacks.items()))
        del callbacks[key]
        callback()
        self.assertEqual(seen, ["last"])
        trigger("cancelled")
        trigger.cancel()
        self.assertEqual(len(callbacks), 0)
        for args in ((None, 1), (seen.append, -1), (seen.append, float("nan")), (seen.append, "5"), (seen.append, None)):
            with self.assertRaises(TypeError, msg=args):
                pysaiyanweboo.PatternDebouncer(args[0], args[1], set_timeout, lambda key: None)
        run = lambda calls, delay=20: self.go("interaction", {"operation": "debounce", "delay_ms": delay, "calls": calls})["result"]
        self.assertEqual(run([{"at_ms": 0, "value": "a"}, {"at_ms": 5, "value": "b"}, {"at_ms": 60, "value": "c"}]), [{"at_ms": 25, "value": "b"}, {"at_ms": 80, "value": "c"}])
        self.assertEqual(run([{"at_ms": 0, "value": "a"}, {"at_ms": 20, "value": "b"}]), [{"at_ms": 40, "value": "b"}], "a call at the moment the timer is due still replaces it")
        self.assertEqual(run([{"at_ms": 0, "value": "a"}, {"at_ms": 21, "value": "b"}]), [{"at_ms": 20, "value": "a"}, {"at_ms": 41, "value": "b"}])
        self.assertEqual(run([{"at_ms": 0, "value": "a"}, {"at_ms": 5, "cancel": True}]), [])
        self.assertEqual(run([{"at_ms": 0, "value": "a"}], delay=0), [{"at_ms": 0, "value": "a"}])
        for calls, message in (([{"at_ms": 5, "value": 1}, {"at_ms": 1, "value": 2}], "sorted call time"), ([{"at_ms": 1}], "call shape"), ([{"at_ms": 1, "cancel": False}], "call shape"),
                               ([{"at_ms": 1, "value": 1, "cancel": True}], "call shape"), (5, "calls must be array <=1000")):
            self.refused("interaction", {"operation": "debounce", "delay_ms": 5, "calls": calls}, message)
        self.refused("interaction", {"operation": "debounce", "delay_ms": 60001, "calls": []}, "delay_ms must be 0..60000")

    def test_strict_parsing(self):
        parse = pysaiyanweboo.pattern_parse
        self.assertEqual(typed(parse('{"a":[1,1.0,true,null]}')), '{"a": [1, 1.0, true, null]}')
        for text in ("NaN", "[Infinity]", '{"a":-Infinity}', "1e999", "[1e400]", "[" * 100000):
            with self.subTest(text=text[:12]), self.assertRaises(ValueError):
                parse(text)

    def test_the_command_line(self):
        done = pswb_cli("--pattern", "reduce", stdin=json.dumps({"mode": "redux", "initial": 1, "actions": [{"type": "increment", "value": 2}]}), timeout=60)
        self.assertEqual((done.returncode, json.loads(done.stdout)), (0, {"history": [1, 3], "mode": "redux", "schema": "state-reducer/1", "state": 3}))
        for stdin in (b'{"mode":"redux","initial":NaN,"actions":[]}', b"[1", b'{"mode":"x"}', "{\"a\":\"".encode() + b"\xff\"}", b" " * (pysaiyanweboo.PATTERN_MAX_INPUT + 1)):
            done = pswb_cli("--pattern", "reduce", stdin=stdin, timeout=60)   # bytes: one request is not valid UTF-8
            self.assertEqual((done.returncode, done.stdout), (2, ""), stdin[:20])
            self.assertTrue(done.stderr.startswith("⛔ invalid pattern request: "))
        self.assertEqual(pswb_cli("--pattern", "list", timeout=60).stdout.split(), sorted(pysaiyanweboo.PATTERN_RUNNERS))
        done = pswb_cli("--pattern", "nonsense", stdin="{}", timeout=60)
        self.assertEqual(done.returncode, 2)
        self.assertIn("unknown pattern family", done.stderr)
        rows = json.loads(pswb_cli("--pattern", "catalogue", timeout=60).stdout)
        self.assertEqual((len(rows), rows[0]["id"], rows[-1]["id"]), (792, "A001", "D198"))

    # --- the catalogue ---------------------------------------------------------------------------------------------------------------------------
    def test_the_catalogue_lists_all_792_patterns(self):
        rows = pysaiyanweboo.pattern_catalogue()
        self.assertEqual(len(rows), 792)
        self.assertEqual(len({r["id"] for r in rows}), 792)
        for key, letter, _ in pysaiyanweboo.PATTERN_CATEGORIES:
            own = [r for r in rows if r["category"] == key]
            self.assertEqual([r["number"] for r in own], list(range(1, 199)))
            self.assertTrue(all(r["id"] == f"{letter}{r['number']:03d}" for r in own))
        by_id = {r["id"]: r for r in rows}
        self.assertEqual((by_id["A001"]["title"], by_id["A001"]["theme"]), ("BasicPush", "基本ナビゲーション (Push/Pop/Replace)"))
        self.assertEqual(by_id["D003"]["title"], "FilterNested")
        self.assertEqual(by_id["D198"]["title"], "FullPipeline")
        self.assertTrue(all(r["title"].isascii() and r["title"].isalnum() and r["theme"] for r in rows))
        self.assertEqual({r["id"] for r in rows if "family" in r}, {r["id"] for r in rows if r["category"] == "data"})

    def test_themes_follow_the_ranges_of_patterns_md(self):
        for key, ranges in pysaiyanweboo.PATTERN_THEMES.items():
            self.assertEqual(ranges[0][0], 1, key)
            self.assertEqual(ranges[-1][1], 198, key)
            self.assertTrue(all(a[1] + 1 == b[0] for a, b in zip(ranges, ranges[1:])), key)
        theme = pysaiyanweboo.pattern_theme
        self.assertEqual((theme("data", 30), theme("data", 31), theme("data", 185), theme("data", 186)), ("フィルタリング・ソート・検索", "ページング・無限スクロール・仮想化", "並び替え・追加・入れ替え機能", "バッチ処理・トランザクション・イベント駆動"))
        self.assertEqual(theme("ui", 175), "プラットフォーム固有 (iOS/Android/Web/macOS)")
        with self.assertRaises(ValueError):
            theme("data", 199)

    def test_every_reference_function_belongs_to_the_patterns_that_the_original_assigned(self):
        families: dict[str, list[int]] = {}
        for number in range(1, 199):
            family = pysaiyanweboo.pattern_family(number)
            if family:
                families.setdefault(family, []).append(number)
        self.assertEqual(set(families) | {"screen", "contract"}, set(pysaiyanweboo.PATTERN_RUNNERS), "the screen family implements screens and the contract family checks them, not data-processing patterns")
        self.assertEqual(families["native"], sorted(pysaiyanweboo.PATTERN_NATIVE | pysaiyanweboo.PATTERN_GESTURES))
        self.assertEqual(families["select"], [1, 2, 3, 30, 86, 113])
        self.assertEqual(families["query"], [11, 12, 14, 15, 16, 17, 18])
        self.assertEqual(families["window"], [34, 36, 37, 38, 39, 40, 41, 42, 43, 44])
        self.assertEqual(families["workflow"], list(range(176, 183)) + list(range(185, 199)))
        self.assertEqual(families["validate"], list(range(91, 100)))
        self.assertEqual(families["reduce"], [164, 165])
        self.assertEqual((families["future"], families["concurrency"], families["event_loop"], families["interaction"]), (list(range(121, 127)), list(range(138, 144)), list(range(146, 151)), [4, 35]))
        self.assertEqual(families["stream"], list(range(127, 136)) + [144, 145])
        owner = pysaiyanweboo.pattern_owner
        self.assertEqual([owner(n) for n in (4, 35, 121, 135, 138, 150)], ["javascript"] * 6)
        self.assertEqual([owner(n) for n in (136, 137, 151, 163, 166, 170, 171, 184)], ["flutter_native"] * 8)
        self.assertEqual([owner(n) for n in (50, 60, 61, 90, 91, 112)], ["python_assets / flutter_layout", "python_assets / flutter_layout", "python_cache / runtime_specific", "python_cache / runtime_specific", "python", "python_validation / flutter_form"])
        self.assertEqual((owner(8), owner(113), owner(35)), ("python", "python", "javascript"), "the first row that contains a number decides (35 is JavaScript, not a window)")
        self.assertEqual(pysaiyanweboo.pattern_family(35), "interaction")

    def test_finding_patterns(self):
        rows = pysaiyanweboo.pattern_catalogue()
        ids = lambda **kw: [r["id"] for r in pysaiyanweboo.pattern_find(rows, **kw)]
        self.assertEqual(ids(query="filternested"), ["D003"])
        self.assertEqual(ids(query="ＦＩＬＴＥＲ ｎｅｓｔｅｄ"), ["D003"], "NFKC and case folded")
        self.assertEqual(ids(query="d003"), ["D003"])
        self.assertEqual(ids(query="", category="api")[:2], ["B001", "B002"])
        self.assertEqual(len(ids(category="data", family="select")), 6)
        self.assertEqual(len(ids()), 792)
        self.assertEqual(ids(query="no such pattern"), [])
        self.assertIn("D030", ids(query="フィルタリング"))
        self.assertEqual(len(ids(query="フィルタリング")), 30)

    # --- the patterns page -----------------------------------------------------------------------------------------------------------------------
    def test_every_family_has_an_example_and_the_page_runs_nineteen_of_them(self):
        examples = pysaiyanweboo.pattern_examples()
        self.assertEqual(sorted(examples), sorted(pysaiyanweboo.PATTERN_RUNNERS))
        self.assertEqual(set(pysaiyanweboo.PATTERN_RUNNERS) - set(pysaiyanweboo.PATTERN_TWINS), {"search", "convert", "validate", "contract"})
        self.assertEqual(len(pysaiyanweboo.PATTERN_TWINS), 19)
        for family, example in examples.items():
            with self.subTest(family):
                self.assertEqual(typed(example["result"]), typed(self.go(family, pysaiyanweboo.PATTERN_EXAMPLES[family])))
                json.dumps(example, allow_nan=False)
        for family in pysaiyanweboo.PATTERN_TWINS:
            self.assertNotIn("1.0", json.dumps(pysaiyanweboo.PATTERN_EXAMPLES[family]), "a page reads 1.0 as 1")

    def test_the_page_is_one_self_contained_document(self):
        page = pysaiyanweboo.component_document("patterns")
        self.assertEqual(page.count('<script type="module">'), 1)
        self.assertEqual(page.count('id="patterns"'), 1)
        self.assertNotRegex(page, r"https?://(?!github\.com/myon-bioinformatics/flutter_navigation_basic/blob/[0-9a-f]{40}/\")", "the only address in the page is the pinned source of the screen family's links answer, as data")
        for hook in ("data-patterns-query", "data-patterns-category", "data-patterns-family", "data-patterns-count", "data-patterns-more", "data-patterns-list", "data-patterns-run-family",
                     "data-patterns-request", "data-patterns-run", "data-patterns-example", "data-patterns-status", "data-patterns-result", 'id="patterns-run-title"'):
            self.assertEqual(page.count(hook) if hook.startswith("id=") else len(re.findall(r"(?<= )%s(?=[ >])" % re.escape(hook), page)), 1, hook)
        self.assertEqual(len(re.findall(r'<option value="(?:%s)"' % "|".join(pysaiyanweboo.PATTERN_RUNNERS), page)), 2 * len(pysaiyanweboo.PATTERN_RUNNERS))
        self.assertIn('<option value="query" selected>', page)
        self.assertEqual(len(re.findall(r'<option value="(?:navigation|api|ui|data)">', page)), 4)
        self.assertIn("globalThis.pswbPatterns=api", page)
        self.assertIn(".ui-patterns", pysaiyanweboo.bundled_css())
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", pysaiyanweboo._CSS["patterns.css"])), "pixel sizes are multiples of 8")
        self.assertIn("examples/patterns.html", pysaiyanweboo.example_pages())
        self.assertIn('href="./patterns.html"', pysaiyanweboo.example_pages()["examples/index.html"])

    def test_the_js_constants_are_the_python_values(self):
        source = pysaiyanweboo._JS["patterns.js"]
        want = {"PATTERN_CATEGORIES": pysaiyanweboo.PATTERN_CATEGORIES, "PATTERN_THEMES": pysaiyanweboo.PATTERN_THEMES, "PATTERN_TITLES": pysaiyanweboo.PATTERN_TITLES,
                "PATTERN_PRODUCERS": [[list(n), r, f] for n, r, f in pysaiyanweboo.PATTERN_PRODUCERS], "PATTERN_NATIVE": sorted(pysaiyanweboo.PATTERN_NATIVE),
                "PATTERN_GESTURES": sorted(pysaiyanweboo.PATTERN_GESTURES), "PATTERN_FAMILIES": sorted(pysaiyanweboo.PATTERN_RUNNERS), "PATTERN_TWINS": list(pysaiyanweboo.PATTERN_TWINS),
                "PATTERN_EXAMPLES": pysaiyanweboo.pattern_examples()}
        for name, value in want.items():
            found = re.search(r"^export const %s=(.*);$" % name, source, re.M)
            self.assertIsNotNone(found, name)
            self.assertEqual(typed(json.loads(found.group(1))), typed(json.loads(json.dumps(value))), name)
        self.assertNotIn("</script", source.lower())
        self.assertNotIn('"""', source)

    @staticmethod
    def _pixel_grids(seed: int = 20261127, count: int = 40, side: int = 12) -> list[dict]:
        rng = random.Random(seed)
        grids = []
        for _ in range(count):
            width, height, colors = rng.randint(1, side), rng.randint(1, side), rng.randint(1, 6)
            grid = {"schema": pysaiyanweboo.PIXEL_GRID_SCHEMA, "width": width, "height": height,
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
        grid = {"schema": ui.PIXEL_GRID_SCHEMA, "width": 2, "height": 2, "colors": ["#00000000", "#ff0000ff", "#00FF0080"], "pixels": [[0, 1], [2, 1]],
                "palette": "C01", "effect": None, "mask": "has space", "note": "free text"}
        checked = ui.pixel_grid_validate({**grid, "width": 2.0})
        self.assertEqual(checked, grid); self.assertIsNot(checked["pixels"], grid["pixels"]); self.assertIs(type(checked["width"]), int)
        self.assertEqual(ui.pixel_grid_svg(grid, 3), '<svg xmlns="http://www.w3.org/2000/svg" width="6" height="6" viewBox="0 0 2 2" shape-rendering="crispEdges">'
                         '<rect x="1" y="0" width="1" height="1" fill="#ff0000" fill-opacity="1"/><rect x="0" y="1" width="1" height="1" fill="#00FF00" fill-opacity="0.5019607843137255"/>'
                         '<rect x="1" y="1" width="1" height="1" fill="#ff0000" fill-opacity="1"/></svg>')
        self.assertEqual(ui.pixel_grid_header(grid), {"schema": ui.PIXEL_GRID_SCHEMA, "width": 2, "height": 2, "colors": grid["colors"], "palette": "C01", "effect": None})
        wide = ui.pixel_grid_resize(grid, 4, 2)                              # a whole-number enlargement loses nothing
        self.assertEqual((wide["pixels"], wide["resampling"], list(wide)[-1]), ([[0, 0, 1, 1], [2, 2, 1, 1]], "nearest", "resampling"))
        self.assertEqual(ui.pixel_grid_resize(wide, 2, 2)["pixels"], grid["pixels"])
        self.assertEqual(ui.pixel_grid_resize(grid, 1, 1)["pixels"], [[1]])   # the old cell under the new cell's centre
        png = ui.pixel_grid_png(grid, 3)
        self.assertEqual(png, ui.pixel_grid_png(grid, 3))                     # the same grid and scale: the same bytes
        text = b"ironmate\x00" + json.dumps(ui.pixel_grid_header(grid), separators=(",", ":")).encode("ascii")
        self.assertEqual(png[33:45 + len(text)], struct.pack(">I", len(text)) + b"tEXt" + text + struct.pack(">I", zlib.crc32(b"tEXt" + text)))
        decoded = ui.studio_png_decode(png)
        self.assertEqual(decoded[:2], (6, 6))
        self.assertEqual(bytes(decoded[2][:12]), bytes(12)); self.assertEqual(bytes(decoded[2][12:16]), b"\xff\x00\x00\xff")
        self.assertEqual(bytes(decoded[2][6 * 4 * 3:6 * 4 * 3 + 4]), b"\x00\xff\x00\x80")
        self.assertEqual([ui.base64_length(n) for n in (0, 1, 2, 3, 4, 300)], [0, 4, 4, 4, 8, 400])
        self.assertEqual([ui.base64_length(n) for n in (1, 2, 3, 4, 300)], [len(base64.b64encode(bytes(n))) for n in (1, 2, 3, 4, 300)])
        self.assertEqual(ui.base64_length(3, True), 4 + len("data:image/png;base64,"))
        for bad, message in (({**grid, "schema": "x"}, "グリッド"), ({**grid, "width": 257}, "グリッド"), ({**grid, "height": 0}, "グリッド"), ({**grid, "width": True}, "グリッド"),
                             (None, "グリッド"), ([grid], "グリッド"), ({**grid, "colors": []}, "色表"), ({**grid, "colors": ["#ff0000"]}, "色表"),
                             ({**grid, "colors": ["#ff0000ff\n"]}, "色表"), ({**grid, "colors": "#ff0000ff"}, "色表"), ({**grid, "pixels": [[0, 1]]}, "色番号"),
                             ({**grid, "pixels": [[0, 1], [2, 3]]}, "色番号"), ({**grid, "pixels": [[0, 1], [2, 1.5]]}, "色番号"), ({**grid, "pixels": [[0, 1], [2]]}, "色番号")):
            with self.subTest(bad=repr(bad)[:70]), self.assertRaisesRegex(pysaiyanweboo.StudioError, message):
                ui.pixel_grid_validate(bad)
        for call, message in ((lambda: ui.pixel_grid_resize(grid, 0, 2), "幅・高さ"), (lambda: ui.pixel_grid_resize(grid, 2, 257), "幅・高さ"), (lambda: ui.pixel_grid_resize(grid, 2.5, 2), "幅・高さ"),
                              (lambda: ui.pixel_grid_svg(grid, 17), "倍率は1〜16"), (lambda: ui.pixel_grid_svg(grid, 0), "倍率は1〜16"), (lambda: ui.pixel_grid_png(grid, 65), "倍率は1〜64"),
                              (lambda: ui.base64_length(-1), "ファイルサイズ"), (lambda: ui.base64_length(1.5), "ファイルサイズ"), (lambda: ui.base64_length(2 ** 53), "ファイルサイズ")):
            with self.assertRaisesRegex(pysaiyanweboo.StudioError, message):
                call()
        for g in self._pixel_grids():                                         # every random grid: the header never carries pixels, free text or a bad token
            header = ui.pixel_grid_header(g)
            self.assertLessEqual(set(header), {"schema", "width", "height", "colors", "mask", "palette", "effect", "resampling"})
            self.assertNotIn("bad token!", header.values())
            self.assertEqual(ui.pixel_grid_resize(ui.pixel_grid_resize(g, g["width"] * 3, g["height"] * 2), g["width"], g["height"])["pixels"], g["pixels"])

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_pixel_grid_js_gives_what_python_gives(self):
        """js/pixel-grid.js against pixel_grid_* on 16 random grids: the checked copy, resizes, SVG, the PNG's header chunk; Base64 length; refusals.
        (Small grids: the cases travel to Node as one argument, which the system caps at 128 KiB.)"""
        ui, rng, cases = pysaiyanweboo, random.Random(7), []
        for g in self._pixel_grids(count=16, side=6):
            w, h, scale = rng.randint(1, 9), rng.randint(1, 9), rng.randint(1, 16)
            png = ui.pixel_grid_png(g, 1)
            end = 41 + struct.unpack(">I", png[33:37])[0] + 4
            cases.append({"grid": g, "valid": ui.pixel_grid_validate(g), "w": w, "h": h, "resized": ui.pixel_grid_resize(g, w, h), "scale": scale, "svg": ui.pixel_grid_svg(g, scale),
                          "header": ui.pixel_grid_header(g), "chunk": png[33:end].hex()})
        sizes = [0, 1, 2, 3, 4, 2 ** 31, (2 ** 53 - 1) // 2, *(rng.randrange(10 ** rng.randint(1, 12)) for _ in range(40))]
        lengths = [[n, ui.base64_length(n), ui.base64_length(n, True)] for n in sizes]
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
  assert.equal(pixelGridSvg(c.grid, c.scale), c.svg);
  assert.equal(JSON.stringify(pixelGridHeader(c.grid)), JSON.stringify(c.header));
  assert.equal(hex(pngChunk("tEXt", new TextEncoder().encode("ironmate\\0" + JSON.stringify(pixelGridHeader(c.grid))))), c.chunk);
}
for (const [n, plain, uri] of lengths) { assert.equal(base64Length(n), plain); assert.equal(base64Length(n, true), uri); }
for (const value of bad) assert.throws(() => pixelGridValidate(value), Error);
for (const call of [() => pixelGridResize(cases[0].grid, 0, 1), () => pixelGridResize(cases[0].grid, 1, 2.5), () => pixelGridSvg(cases[0].grid, 17), () => base64Length(-1), () => base64Length(2 ** 53)]) assert.throws(call, Error);
assert.equal(crc32(new TextEncoder().encode("123456789")), 0xcbf43926);
"""
        payload = json.dumps([cases, lengths, bad, ui.PIXEL_GRID_SCHEMA])
        self.assertLess(len(payload.encode("utf-8")), 96 * 1024)
        node_js(script, payload)

    def test_studio_ingress_validates_images_and_shelf(self):
        """📥 studio_ingress_sniff, studio_ingress_decode, studio_ingress_parse_shelf (transferred from Ironmate's studio_ingress.py)."""
        ui = pysaiyanweboo
        png = ui.pixel_grid_png({"schema": ui.PIXEL_GRID_SCHEMA, "width": 1, "height": 1, "colors": ["#ff0000ff"], "pixels": [[0]]}, 1)
        jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 8
        webp = b"RIFF\x10\x00\x00\x00WEBP" + b"\x00" * 8
        self.assertEqual(ui.studio_ingress_sniff(png), "image/png")
        self.assertEqual(ui.studio_ingress_sniff(jpg), "image/jpeg")
        self.assertEqual(ui.studio_ingress_sniff(webp), "image/webp")
        self.assertIsNone(ui.studio_ingress_sniff(b"GIF89a"))

        png_b64 = base64.b64encode(png).decode("ascii")
        self.assertEqual(ui.studio_ingress_decode(f"\ufeffdata:image/png;base64,{png_b64}"), ("image/png", png))
        self.assertEqual(ui.studio_ingress_decode(png_b64), ("image/png", png))
        jpg_b64 = base64.b64encode(jpg).decode("ascii")
        self.assertEqual(ui.studio_ingress_decode(f"data:image/jpg;base64,{jpg_b64}"), ("image/jpeg", jpg))

        for bad_text in (f"data:image/jpeg;base64,{png_b64}", "data:image/svg+xml;base64,PHN2Zz4=", "data:plain", png_b64.rstrip("=")):
            with self.assertRaises(ValueError):
                ui.studio_ingress_decode(bad_text)
        with self.assertRaises(ValueError):
            ui.studio_ingress_decode(png_b64, max_bytes=len(png) - 1)

        shelf = ui.studio_ingress_parse_shelf([
            {"type": "image", "data": f"data:image/png;base64,{png_b64}", "label": "Dot"},
            "メモ: テスト",
            "   ",
        ])
        self.assertEqual([(item["type"], item["label"], item["mime"]) for item in shelf],
                         [("image", "Dot", "image/png"), ("text", "Item 2", None)])
        with self.assertRaises(ValueError):
            ui.studio_ingress_parse_shelf(["x"] * 21)
        with self.assertRaises(ValueError):
            ui.studio_ingress_parse_shelf([{"mime": "image/jpeg", "data": png_b64}])

    def test_procedural_pixel_grid_photo_grid_and_size_estimator(self):
        """🎨 Procedural pixel_grid_*, photo_grid_convert, and image_size_inspect / image_size_estimate (transferred from Ironmate)."""
        ui = pysaiyanweboo
        for mask in ui.PIXEL_GRID_MASKS:
            art = ui.pixel_grid_render(mask=mask, palette="C02", effect="shadow", size=16)
            checked = ui.pixel_grid_validate(art)
            self.assertEqual(checked["mask"], mask)
            self.assertEqual(ui.pixel_grid_filename(checked), f"{mask}_C02_shadow_16.png")
            self.assertEqual(len(ui.pixel_grid_emoji(checked).splitlines()), 16)
        with self.assertRaises(ValueError):
            ui.pixel_grid_render(mask="cloud", size=8)
        with self.assertRaises(ValueError):
            ui.pixel_grid_render(mask="unknown", size=16)

        cloud_png = ui.pixel_grid_png(ui.pixel_grid_render("cloud", "C01", "outline", 16), 2)
        converted = ui.photo_grid_convert(cloud_png, size=16, fit="contain", colors=4)
        self.assertEqual(ui.pixel_grid_validate(converted)["quantize"], "median_cut")
        self.assertLessEqual(len(converted["colors"]), 5)
        b64_uri = "data:image/png;base64," + base64.b64encode(cloud_png).decode("ascii")
        fixed = ui.photo_grid_convert(b64_uri, size=8, fit="crop", palette="C03")
        self.assertEqual(fixed["quantize"], "fixed")
        self.assertEqual(fixed["palette"], "C03")

        self.assertEqual(ui.base64_bytes_for_chars(ui.base64_length(100)), 102)
        self.assertEqual(ui.base64_bytes_for_chars(135), 99)
        self.assertEqual(ui.base64_bytes_for_chars(ui.base64_length(102, True), True), 102)
        signals, pixels = ui.image_size_inspect(cloud_png)
        self.assertEqual((signals["format"], signals["width"], signals["height"]), ("png", 32, 32))
        self.assertEqual(signals["cell_scale"], 2)
        self.assertIsNotNone(pixels)

        est = ui.image_size_estimate(cloud_png, limit_bytes=len(cloud_png), verify=True)
        self.assertEqual(est["confidence"], "verified")
        self.assertTrue(est["achievable"])
        self.assertIsNotNone(est["recommended"])
        dim_est = ui.image_size_estimate(width=64, height=64, nbytes=10_000, limit_chars=4_000, data_uri=True)
        self.assertEqual(dim_est["confidence"], "low")
        self.assertTrue(dim_est["data_uri"])

    def test_image_candidate_selection_and_pareto_diagnostics(self):
        """📊 image_diagnostic_row, image_pareto_indices, image_select_quality, image_rank_relations (transferred from Ironmate)."""
        ui = pysaiyanweboo
        px = lambda *pixels: b"".join(bytes(p) for p in pixels)
        red, white = (255, 0, 0, 255), (255, 255, 255, 255)
        ref = (2, 2, px(red, white, white, white))
        shifted = (2, 2, px(white, red, white, white))
        blank = (2, 2, px(white, white, white, white))

        rows = [
            ui.image_diagnostic_row(ref, ref, 0),
            ui.image_diagnostic_row(ref, shifted, 1),
            ui.image_diagnostic_row(ref, blank, 2),
        ]
        self.assertEqual(rows[0]["balance_score"], 100.0)
        self.assertEqual(rows[0]["missing_foreground"], 0)
        self.assertEqual(rows[1]["aligned_iou"], 1.0)
        self.assertEqual(rows[2]["missing_foreground"], 1)

        pareto = ui.image_pareto_indices(rows)
        self.assertEqual(pareto["indices"], [0])

        selected = ui.image_select_quality(rows, "balance_score", max_missing_foreground=0)
        self.assertEqual(selected["selected_index"], 0)
        self.assertEqual([e["index"] for e in selected["excluded"]], [1, 2])

        relations = ui.image_rank_relations(rows, left="iou")
        self.assertEqual(relations["balance_score"]["pairs"], 3)
        with self.assertRaises(ValueError):
            ui.image_select_quality(rows, "unknown_metric")

    def test_two_images_are_compared_in_numbers_one_can_work_out_by_hand(self):
        """🔍 image_error, image_blend, image_foreground, image_edge_energy, image_translate, mask_overlap, image_compare (Ironmate's image_compare and studio_image_quality)."""
        ui = pysaiyanweboo
        px = lambda *pixels: b"".join(bytes(p) for p in pixels)
        red, clear, white, black = (255, 0, 0, 255), (0, 0, 0, 0), (255, 255, 255, 255), (0, 0, 0, 255)
        a = (2, 2, px(red, clear, clear, clear))                              # one red pixel, top left
        b = (2, 2, px(clear, red, clear, clear))                              # the same pixel, one to the right
        self.assertEqual(ui.image_error(a, a), {"rgb_mae": 0.0, "rgb_rmse": 0.0, "alpha_mae": 0.0, "exact_rgba_pixels": 4, "pixels": 4})
        error = ui.image_error(a, b)                                          # on white: 2 pixels differ, in green and blue, by 255 each
        self.assertEqual((error["rgb_mae"], error["alpha_mae"], error["exact_rgba_pixels"]), (4 * 255 / 12, 2 * 255 / 4, 2))
        self.assertAlmostEqual(error["rgb_rmse"], math.sqrt(4 * 255 * 255 / 12))
        self.assertEqual(ui.image_error((1, 1, px((0, 0, 0, 128))), (1, 1, px(black)), (0, 0, 0))["rgb_mae"], 0.0)   # on black, half-clear black is black
        self.assertEqual(ui.image_blend(a, b, 0), a); self.assertEqual(ui.image_blend(a, b, 10), b)
        half = ui.image_blend((1, 1, px(red)), (1, 1, px((0, 0, 255, 255))), 5)
        self.assertEqual(half, (1, 1, px((128, 0, 128, 255))))
        self.assertEqual(ui.image_blend((1, 1, px(red)), (1, 1, px(clear)), 5), (1, 1, px((255, 0, 0, 128))))   # a clear pixel has no colour to mix in
        self.assertEqual(ui.image_foreground((3, 1, px(red, white, (250, 250, 250, 255)))), {0})
        self.assertEqual(ui.image_foreground((2, 1, px((0, 0, 0, 32), (0, 0, 0, 33)))), {1})                 # 32 away from white is not enough, 33 is
        self.assertEqual(ui.image_edge_energy((2, 2, px(white, black, white, white))), [765, 765, 0, 0])      # right neighbour, then the one below
        moved = ui.image_translate(a, 1, 0)
        self.assertEqual((moved["image"], moved["clipped_nonfill"]), (b, 0))
        self.assertEqual(ui.image_translate(moved["image"], -1, 0)["image"], a)                               # nothing clipped: back exactly
        self.assertEqual(ui.image_translate(b, 1, 0)["clipped_nonfill"], 1)
        self.assertEqual(ui.image_translate(a, 0, 5, white)["image"], (2, 2, px(white) * 4))
        self.assertEqual(ui.mask_overlap(2, 2, {0}, {0}), {"IoU": 1.0, "Dice": 1.0, "Energy_Dice": None, "Symmetric_Near_Field": 1.0})
        self.assertEqual(ui.mask_overlap(2, 2, set(), set())["IoU"], 1.0)
        miss = ui.mask_overlap(2, 2, {0}, {1})                                # no overlap, but the two pixels touch by an edge: a half each way
        self.assertEqual((miss["IoU"], miss["Dice"], miss["Symmetric_Near_Field"]), (0.0, 0.0, 0.5))
        self.assertEqual(ui.mask_overlap(2, 2, {0}, {3})["Symmetric_Near_Field"], 0.0)                         # diagonal: not touching
        self.assertEqual(ui.mask_overlap(2, 2, {0, 1}, {1, 3}, [5, 1, 0, 2])["Energy_Dice"], 2 * 1 / (6 + 3))
        same = ui.image_compare(a, a)
        self.assertEqual((same["IoU"], same["RGBA_L1_Similarity"], same["Aligned_IoU"], same["Alignment_L1_Pixels"]), (1.0, 1.0, 1.0, 0))
        shifted = ui.image_compare(a, b)                                      # the shape is whole, one pixel to the right: said apart, not hidden
        self.assertEqual((shifted["IoU"], shifted["Aligned_IoU"], shifted["Alignment_dx"], shifted["Alignment_dy"], shifted["Alignment_L1_Pixels"]), (0.0, 1.0, -1, 0, 1))
        self.assertEqual(shifted["RGBA_L1_Similarity"], 1 - (4 * 255) / (16 * 255))
        self.assertEqual(ui.image_compare(a, b, radius=0)["Aligned_IoU"], 0.0)
        decoded = ui.studio_png_decode(ui.pixel_grid_png({"schema": ui.PIXEL_GRID_SCHEMA, "width": 2, "height": 2, "colors": ["#00000000", "#ff0000ff"], "pixels": [[1, 0], [0, 0]]}))
        self.assertEqual(ui.image_compare(decoded, a)["RGBA_L1_Similarity"], 1.0)                             # a decoded PNG is an image
        for call, message in ((lambda: ui.image_error(a, (1, 1, px(red))), "same size"), (lambda: ui.image_error((2, 2, b"x"), a), "an image is"),
                              (lambda: ui.image_error((0, 2, b""), a), "an image is"), (lambda: ui.image_error(a, a, (0, 0, 256)), "background"),
                              (lambda: ui.image_blend(a, b, 11), "blend needs"), (lambda: ui.image_blend(a, b, 1, 1), "blend needs"),
                              (lambda: ui.image_translate(a, 0.5, 0), "integer translation"), (lambda: ui.image_translate(a, 1, 0, (0, 0, 0)), "fill"),
                              (lambda: ui.mask_overlap(2, 2, {4}, set()), "outside grid"), (lambda: ui.mask_overlap(2, 2, {0}, {0}, [1, 2]), "energy"),
                              (lambda: ui.mask_overlap(0, 2, set(), set()), "a grid has"), (lambda: ui.image_compare(a, b, radius=17), "radius"),
                              (lambda: ui.image_compare(a, b, threshold=256), "threshold")):
            with self.assertRaisesRegex(ValueError, message):
                call()
        rng = random.Random(11)                                               # random images: what must hold whatever the pixels are
        for _ in range(20):
            w, h = rng.randint(1, 6), rng.randint(1, 6)
            x, y = ((w, h, bytes(rng.choice((0, 255, rng.randrange(256))) for _ in range(w * h * 4))) for _ in range(2))
            result, back = ui.image_compare(x, y, radius=1), ui.image_compare(y, x, radius=1)
            self.assertTrue(0 <= result["IoU"] <= result["Aligned_IoU"] <= 1 and 0 <= result["RGBA_L1_Similarity"] <= 1 and 0 <= result["Symmetric_Near_Field"] <= 1)
            self.assertEqual((result["IoU"], result["Dice"], result["RGBA_L1_Similarity"]), (back["IoU"], back["Dice"], back["RGBA_L1_Similarity"]))
            self.assertEqual(ui.image_error(x, x)["exact_rgba_pixels"], w * h)
            self.assertLessEqual(ui.image_error(x, y)["rgb_mae"], ui.image_error(x, y)["rgb_rmse"] + 1e-9)

    def test_many_images_with_a_status_each_become_one_page_and_a_summary(self):
        """🗂️ image_thumbnail, image_digest_validate, image_digest_html, image_digest_markdown, image_digest (Ironmate's image_digest)."""
        ui = pysaiyanweboo
        red, blue = bytes((255, 0, 0, 255)), bytes((0, 0, 255, 255))
        thumb = ui.image_thumbnail((4, 2, red * 2 + blue * 2 + red * 2 + blue * 2), 2, 3)   # 4 x 2 at width 2 is 2 x 1: the rest is white
        self.assertEqual(thumb, (2, 3, red + blue + b"\xff" * 16))
        self.assertEqual(ui.image_thumbnail((2, 2, red + blue + blue + red), 1, 1), (1, 1, bytes((128, 0, 128, 255))))   # the mean of what it covers
        self.assertEqual(ui.image_thumbnail((1, 4, red * 4), 2, 2)[2], red * 4)                                   # taller than the tile: cut
        spec = {"schema": ui.IMAGE_DIGEST_SCHEMA, "title": "Screens <1>", "rows": ["home", "list|2"], "cols": ["phone", "desktop"],
                "meta": {"build": "abc", "link": "https://example.com/run?a=1&b=2"},
                "cells": [{"row": "home", "col": "phone", "image": "shots/a.png", "status": "pass"},
                          {"row": "home", "col": "desktop", "image": "shots/b.png", "status": "fail", "notes": ["320px:overlap", "<b>", "3", "4", "5", "6", "7"]},
                          {"row": "list|2", "col": "phone"}]}
        data = ui.image_digest_validate(spec)
        self.assertEqual([c["status"] for c in data["cells"]], ["pass", "fail", "unknown"]); self.assertEqual(len(data["cells"][1]["notes"]), 6)
        images = {"shots/a.png": ui.studio_png_encode(2, 2, red * 4), "shots/b.png": (3, 1, blue * 3)}             # PNG bytes, or an image already decoded
        page, summary, info = ui.image_digest(spec, images)
        self.assertEqual(info, {"schema": "ironmate-image-digest/1", "tile": [64, 128], "bytes": len(page.encode("utf-8")), "fits": True, "rows": 2, "cols": 2,
                                "passed": 1, "statuses": {"fail": 1, "pass": 1, "unknown": 1}})
        self.assertTrue(page.startswith("<!doctype html>") and "<title>Screens &lt;1&gt;</title>" in page and "<script" not in page and "http://" not in page)
        self.assertEqual(page.count('<img src="data:image/png;base64,'), 2); self.assertEqual(page.count('width="64" height="128"'), 2)
        self.assertIn('<td class="s-fail">', page); self.assertIn('<td class="missing">not run</td>', page); self.assertIn("320px:overlap<br>&lt;b&gt;", page)
        self.assertIn('<a href="https://example.com/run?a=1&amp;b=2">link</a>', page); self.assertIn("Thumbnails 64x128 px · build abc", page)
        png = base64.b64decode(re.search(r'base64,([A-Za-z0-9+/=]+)"', page)[1])
        self.assertEqual(ui.studio_png_decode(png)[:2], (64, 128))
        self.assertEqual(summary.splitlines(), ["<!-- ironmate-image-digest -->", "### Screens <1>", "", "1/4 passed; build abc. [Link](https://example.com/run?a=1&b=2)", "",
                                                "| Row | Passed | Needs a look |", "| --- | --- | --- |", "| home | 1/2 | desktop (320px:overlap, &lt;b&gt;) |",
                                                "| list&#124;2 | 0/2 | phone (unknown); desktop (not run) |"])
        self.assertEqual(ui.image_digest_markdown(data, marker="<!-- mine -->").splitlines()[0], "<!-- mine -->")
        noisy = {name: (200, 400, random.Random(i).randbytes(200 * 400 * 4)) for i, name in enumerate(images)}     # noise does not compress: the tiles must shrink
        small_page, _, small = ui.image_digest(spec, noisy, max_bytes=20_000)
        self.assertEqual((small["tile"], small["fits"]), ([32, 64], True)); self.assertLessEqual(len(small_page.encode("utf-8")), 20_000)
        self.assertEqual(ui.image_digest(spec, noisy, max_bytes=20_000, tile=(16, 32))[2]["tile"], [16, 32])
        for bad, message in (({**spec, "schema": "x"}, "expected schema"), ({**spec, "rows": ["a", "a"]}, "rows must be"), ({**spec, "cols": []}, "cols must be"),
                             ({**spec, "cells": [{"row": "nope", "col": "phone"}]}, "listed row"), ({**spec, "cells": [spec["cells"][0]] * 2}, "two cells"),
                             ({**spec, "cells": [{"row": "home", "col": "phone", "status": "Pass"}]}, "status must be"),
                             ({**spec, "cells": [{"row": "home", "col": "phone", "image": "../x.png"}]}, "relative path"),
                             ({**spec, "cells": [{"row": "home", "col": "phone", "image": "/etc/x.png"}]}, "relative path"),
                             ({**spec, "cells": [{"row": "home", "col": "phone", "notes": ["x" * 201]}]}, "notes must be"),
                             ({**spec, "meta": {"link": "http://example.com"}}, "https URL"), ({**spec, "title": "a\nb"}, "title must be")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                ui.image_digest_validate(bad)
        for call, message in ((lambda: ui.image_digest(spec, {}), "no such image"), (lambda: ui.image_digest(spec, images, max_bytes=100), "max_bytes"),
                              (lambda: ui.image_digest(spec, images, tile=(8, 8)), "tile must be"), (lambda: ui.image_thumbnail((2, 2, b"x"), 2, 2), "an image is"),
                              (lambda: ui.image_thumbnail((1, 1, red), 0, 2), "thumbnail is")):
            with self.assertRaisesRegex(ValueError, message):
                call()

    def test_a_small_safe_part_of_svg_is_drawn_to_pixels_and_the_rest_is_refused(self):
        """🖨️ svg_rasterize (Ironmate's svg_raster): rectangles by exact area, round shapes by 4 x 4 samples, nothing outside the part."""
        ui = pysaiyanweboo
        svg = lambda body, box="0 0 4 2", more="": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}"{more}>{body}</svg>'
        px = lambda image, x, y: tuple(image[2][(y * image[0] + x) * 4:(y * image[0] + x) * 4 + 4])
        image = ui.svg_rasterize(svg('<rect x="1" y="1" width="2" height="1" fill="#f00"/>'))
        self.assertEqual(image[:2], (4, 2))
        self.assertEqual([px(image, x, 1) for x in range(4)], [(0, 0, 0, 0), (255, 0, 0, 255), (255, 0, 0, 255), (0, 0, 0, 0)])
        self.assertEqual(image[2][:16], bytes(16))                                               # nothing drawn: clear, not white
        half = ui.svg_rasterize(svg('<rect x="0.5" y="0" width="1" height="2" fill="#0f0"/>'))  # half of pixel 0 and half of pixel 1
        self.assertEqual((px(half, 0, 0), px(half, 1, 0)), ((0, 255, 0, 128), (0, 255, 0, 128)))
        self.assertEqual(px(ui.svg_rasterize(svg('<rect width="4" height="2"/>')), 0, 0), (0, 0, 0, 255))   # no fill is black, as in SVG
        over = ui.svg_rasterize(svg('<rect width="4" height="2" fill="#fff"/><rect width="4" height="2" fill="#000" fill-opacity="0.5"/>'))
        self.assertEqual(px(over, 0, 0), (128, 128, 128, 255))                                   # later shapes lie over earlier ones
        group = ui.svg_rasterize(svg('<g transform="translate(2,1)" fill="#00f"><rect width="1" height="1"/></g><title>t</title>'))
        self.assertEqual((px(group, 2, 1), px(group, 1, 1)), ((0, 0, 255, 255), (0, 0, 0, 0)))  # a group moves and lends its fill
        wide = ui.svg_rasterize(svg('<rect width="2" height="2" fill="#abc"/>'), 8)             # twice the size: the shape keeps its half
        self.assertEqual((wide[:2], px(wide, 3, 3), px(wide, 4, 3)), ((8, 4), (170, 187, 204, 255), (0, 0, 0, 0)))
        disc = ui.svg_rasterize(svg('<circle cx="4" cy="4" r="4" fill="#f00"/>', "0 0 8 8"))
        self.assertEqual((px(disc, 4, 4), px(disc, 0, 0)[3] < 64, px(disc, 3, 0)[3] > 128), ((255, 0, 0, 255), True, True))
        self.assertEqual(disc, ui.svg_rasterize(svg('<ellipse cx="4" cy="4" rx="4" ry="4" fill="#f00"/>', "0 0 8 8")))
        corner = ui.svg_rasterize(svg('<polygon points="0,0 4,0 0,4" fill="#f00"/>', "0 0 4 4"))
        self.assertEqual((px(corner, 0, 0), px(corner, 3, 3)), ((255, 0, 0, 255), (0, 0, 0, 0)))
        grid = {"schema": ui.PIXEL_GRID_SCHEMA, "width": 3, "height": 2, "colors": ["#00000000", "#ff0000ff", "#00ff0080"], "pixels": [[0, 1, 2], [2, 1, 0]]}
        self.assertEqual(ui.svg_rasterize(ui.pixel_grid_svg(grid)), ui.studio_png_decode(ui.pixel_grid_png(grid)))   # the grid's own SVG comes back as its pixels
        for body, word in (('<path d="M0 0"/>', "path"), ('<rect width="1" height="1" stroke="#000"/>', "stroke"), ('<text>a</text>', "text"),
                           ('<rect width="1" height="1" style="fill:red"/>', "CSS"), ('<rect width="1" height="1" fill="red"/>', "fill"),
                           ('<rect width="1" height="1" rx="1"/>', "rounded"), ('<script/>', "script"), ('<image href="x.png"/>', "image"),
                           ('<g transform="rotate(3)"/>', "translate"), ('<rect width="-1" height="1"/>', "negative"), ('<polygon points="0,0 1,1"/>', "3")):
            with self.assertRaisesRegex(ui.SvgError, word, msg=body):
                ui.svg_rasterize(svg(body))
        for text, word in (('<!DOCTYPE svg>' + svg(""), "DOCTYPE"), ("<svg", "XML"), ('<html/>', "root"), ('<svg xmlns="http://www.w3.org/2000/svg"/>', "viewBox"),
                           (svg("", "0 0 0 2"), "positive"), (svg("", "0 0 4"), "4 numbers")):
            with self.assertRaisesRegex(ui.SvgError, word, msg=text):
                ui.svg_rasterize(text)
        with self.assertRaisesRegex(ui.SvgError, "bytes"):
            ui.svg_rasterize(svg(""), max_bytes=16)
        with self.assertRaisesRegex(ui.SvgError, "pixels"):
            ui.svg_rasterize(svg(""), 64, max_pixels=1024)
        self.assertTrue(issubclass(ui.SvgError, ValueError))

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
        page = ui.slide_template(1280, 720, "Title <>&", "本文\nSecond line")
        self.assertEqual([(l["id"], l["x"], l["y"], l["w"], l["h"], l["fontSize"], l["bold"], l["wrap"]) for l in page["layers"]],
                         [("title", 96, 720 * 0.08, 1088, 720 * 0.16, 1280 * 0.045, True, True), ("body", 96, 216, 1088, 720 * 0.55, 1280 * 0.027, False, True)])   # 7.5 % in, 85 % wide
        deck = {"schema": ui.SLIDE_DECK_SCHEMA, "slides": [page]}
        checked = ui.slide_deck_validate(deck)
        self.assertEqual((checked["title"], list(checked)), ("Ironmate", ["schema", "title", "slides"]))   # a deck without a title gets one
        plain = {**page, "layers": [{k: v for k, v in page["layers"][0].items() if k != "wrap"}]}
        self.assertIs(ui.slide_deck_validate({**deck, "slides": [plain]})["slides"][0]["layers"][0]["wrap"], True)   # a text box wraps unless it says otherwise
        self.assertEqual(ui.slide_deck_parse(ui.slide_deck_text(deck)), checked)                           # the saved file opens as the same deck
        two, at = ui.slide_deck_edit(deck, "add")                                                          # a blank page of the same size after this one
        self.assertEqual((at, [len(scene["layers"]) for scene in two["slides"]], two["slides"][1]["width"], two["slides"][1]["background"]), (1, [2, 0], 1280, "#FFFFFF"))
        three, at = ui.slide_deck_edit(two, "duplicate", 0)
        self.assertEqual((at, [len(scene["layers"]) for scene in three["slides"]]), (1, [2, 2, 0]))
        self.assertEqual([len(x["layers"]) for x in ui.slide_deck_edit(three, "down", 1)[0]["slides"]], [2, 0, 2]); self.assertEqual(ui.slide_deck_edit(three, "down", 1)[1], 2)
        self.assertEqual(ui.slide_deck_edit(three, "up", 2), ({**three, "slides": [three["slides"][0], three["slides"][2], three["slides"][1]]}, 1))
        self.assertEqual(ui.slide_deck_edit(three, "up", 0), (three, 0)); self.assertEqual(ui.slide_deck_edit(three, "down", 2), (three, 2))   # the ends do not wrap
        self.assertEqual(ui.slide_deck_edit(three, "delete", 2)[1], 1); self.assertEqual(ui.slide_deck_edit(checked, "delete", 0), (checked, 0))  # the last page stays
        self.assertEqual(len(deck["slides"]), 1)                                                           # the deck handed in is never changed
        shape = lambda kind, **more: {"id": kind, "kind": kind, "x": 128, "y": 64, "w": 256, "h": 128, "rotation": 90, "opacity": 0.5, "fill": "#ff8800", "stroke": "#000000", "strokeWidth": 2, **more}
        picture = ui.studio_image_layer("data:image/png;base64," + base64.b64encode(ui.studio_png_encode(1, 1, bytes(4))).decode(), 1, 1, "pic", name="Photo")
        self.assertEqual([ui.slide_layer_native(l) for l in (shape("rect"), shape("arrow"), shape("arrow", headStyle="beginner"), page["layers"][0], {**page["layers"][0], "mono": True}, picture)],
                         [True, True, False, True, False, False])
        scene = {**page, "layers": [page["layers"][0], page["layers"][1], shape("rect"), shape("arrow"), picture, {**picture, "id": "pic2"}]}
        png = ui.studio_png_encode(1, 1, bytes(4))
        made = ui.slide_deck_pptx({"schema": ui.SLIDE_DECK_SCHEMA, "title": "A$$B $& <1>", "slides": [scene, {**page, "layers": [picture]}]}, self._slide_shell(), lambda layer, scene: png)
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
        slanted = ui.slide_deck_pptx({**deck, "slides": [{**page, "layers": [{**page["layers"][1], "italic": True}]}]}, self._slide_shell())["data"]
        self.assertIn(b'b="0" i="1">', slanted)
        rect = slide.findall("p:cSld/p:spTree/p:sp", ns)[2].find("p:spPr", ns)                             # 1 px is 7143.75 EMU: 128 px is 914400, a tenth of the slide
        self.assertEqual((rect.find("a:xfrm", ns).get("rot"), rect.find("a:xfrm/a:off", ns).attrib, rect.find("a:xfrm/a:ext", ns).attrib),
                         ("5400000", {"x": "914400", "y": "457200"}, {"cx": "1828800", "cy": "914400"}))
        self.assertEqual((rect.find("a:solidFill/a:srgbClr", ns).get("val"), rect.find("a:solidFill/a:srgbClr/a:alpha", ns).get("val"), rect.find("a:ln", ns).get("w")), ("FF8800", "50000", "14288"))
        group = slide.find(".//p:grpSp", ns)
        self.assertEqual(([sp.find("p:nvSpPr/p:cNvPr", ns).get("name") for sp in group.findall("p:sp", ns)], len(group.findall(".//a:custGeom//a:lnTo", ns))), (["Arrow shaft", "Arrow head"], 2))
        self.assertEqual(ui.slide_deck_pptx(deck, self._slide_shell())["native"], 2)                       # nothing to draw: no picture maker needed
        twenty = {**deck, "slides": [page] * 20}
        for call, message in ((lambda: ui.slide_deck_validate({**deck, "slides": []}), "1〜20枚"), (lambda: ui.slide_deck_validate({**deck, "slides": [page] * 21}), "1〜20枚"),
                              (lambda: ui.slide_deck_validate({**deck, "schema": "x"}), "1〜20枚"), (lambda: ui.slide_deck_validate(None), "1〜20枚"),
                              (lambda: ui.slide_deck_validate({**deck, "slides": [page, ui.slide_template(800, 600)]}), "同じ幅・高さ"),
                              (lambda: ui.slide_deck_validate({**deck, "title": "x" * 201}), "200文字"), (lambda: ui.slide_deck_parse(b"{}"), "32MiB"),
                              (lambda: ui.slide_deck_edit(twenty, "add"), "最大20枚"), (lambda: ui.slide_deck_edit(twenty, "duplicate"), "最大20枚"),
                              (lambda: ui.slide_deck_edit(deck, "shuffle"), "操作"), (lambda: ui.slide_deck_edit(deck, "add", 1), "位置"), (lambda: ui.slide_deck_edit(deck, "add", True), "位置"),
                              (lambda: ui.slide_deck_pptx({**deck, "slides": [scene]}, self._slide_shell()), "画像化"),
                              (lambda: ui.slide_deck_pptx({**deck, "slides": [scene]}, self._slide_shell(), lambda layer, scene: b"GIF89a.."), "PNG"),
                              (lambda: ui.slide_deck_pptx({**deck, "title": "bad\x01"}, self._slide_shell()), "制御文字"),
                              (lambda: ui.slide_deck_pptx({**deck, "slides": [{**ui.slide_template(4096, 64), "layers": [{**page["layers"][0], "fontSize": 4}]}]}, self._slide_shell()), "文字サイズ"),
                              (lambda: ui.slide_deck_pptx(deck, {}), "空パッケージ"), (lambda: ui.zip_stored({"a": 1}), "ZIP")):
            with self.assertRaisesRegex(ui.StudioError, message):
                call()

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_slide_deck_module_writes_what_python_writes(self):
        """js/slide-deck.js on js/imagestudio.js against slide_deck_* on 12 random decks: the saved text, the PPTX byte for byte, every page operation, the refusals."""
        ui, rng = pysaiyanweboo, random.Random(20261127)
        num = lambda a, b: rng.choice([rng.randint(int(a), int(b)), round(rng.uniform(a, b), rng.randint(0, 6))])
        color = lambda: rng.choice(["#000000", "#ff8800", "#18A7A1"])
        png = ui.studio_png_encode(1, 1, bytes(4))

        def layer(i: int) -> dict:
            kind = rng.choice(["text", "text", "rect", "ellipse", "triangle", "arrow", "image"])
            made = {"id": f"l{i}", "kind": kind, "x": num(-50, 1280), "y": num(-50, 720), "w": num(8, 1280), "h": num(8, 720), "rotation": num(-360, 360), "opacity": num(0, 1)}
            if kind == "text":
                made.update(text=rng.choice(["Title <>&", "本文\nSecond line", "long " * 30, "日本語の長い文章をここに書いて折り返しを確かめます。", "", "😀👨‍👩‍👧"]), fill=color(),
                            fontSize=num(16, 200), font=rng.choice(["sans", "mono"]), mono=rng.random() < .15, bold=rng.random() < .5, **({"wrap": rng.random() < .6} if rng.random() < .7 else {}),
                            **({"italic": rng.random() < .7} if rng.random() < .5 else {}))
            elif kind == "image":
                made = {**ui.studio_image_layer("data:image/png;base64," + base64.b64encode(png).decode(), 1, 1, f"l{i}"), "rotation": num(-360, 360), "opacity": num(0, 1)}
            else:
                made.update(fill=rng.choice([color(), "none"]), stroke=color(), strokeWidth=rng.choice([0, num(0, 64)]),
                            **({"headStyle": rng.choice(["triangle", "beginner"]), "headSize": num(4, 120), "headPlacement": rng.choice(["tip", "middle"])} if kind == "arrow" and rng.random() < .6 else {}))
            return made

        decks = [{"schema": ui.SLIDE_DECK_SCHEMA, "title": rng.choice(["My deck", "資料 <1> & $& $$"]),
                  "slides": [{"schema": ui.STUDIO_SCHEMA, "width": 1280, "height": 720, "background": rng.choice(["#FFFFFF", "none"]), "layers": [layer(i) for i in range(rng.randint(0, 4))]}
                             for _ in range(rng.randint(1, 3))]} for _ in range(12)]
        bad = [{"schema": "x"}, {**decks[0], "slides": []}, {**decks[0], "title": "x" * 201}, {**decks[0], "title": "bad\x01"}, {**decks[0], "slides": [decks[0]["slides"][0], ui.slide_template(800, 600)]}]
        steps = [(rng.randrange(12), rng.choice(["add", "duplicate", "delete", "up", "down", "shuffle"]), rng.choice([0, 0, 1, 2, -1, 1.5])) for _ in range(40)]

        def attempt(call) -> object:
            try:
                return call()
            except ui.StudioError as error:
                return {"error": str(error)}

        def written(deck: dict) -> object:
            made = ui.slide_deck_pptx(deck, self._slide_shell(), lambda layer, scene: png)
            return {"text": ui.slide_deck_text(deck), "sha": hashlib.sha256(made["data"]).hexdigest(), "native": made["native"], "images": made["images"]}

        expected = {"decks": [attempt(lambda: written(deck)) for deck in decks + bad],
                    "steps": [attempt(lambda: (lambda deck, at: {"text": ui.js_json(deck), "at": at})(*ui.slide_deck_edit(decks[i], action, at))) for i, action, at in steps],
                    "templates": [ui.js_json(ui.slide_template(*size)) for size in ((), (800, 600, "T", "B"), (1920, 1080, "題 <&>", "本文\n2"))]}
        payload = json.dumps({"decks": decks + bad, "steps": steps, "shell": self._slide_shell(), "png": base64.b64encode(png).decode()})
        self.assertLess(len(payload), 96 * 1024)                                                         # one command-line argument
        done = node_js("""
import { createHash } from "node:crypto";
import { slideDeck } from "./js/slide-deck.js";
globalThis.document={ querySelector:()=>null };
const core=await import("./js/imagestudio.js");
delete globalThis.document;
const input=JSON.parse(process.argv[2]), D=slideDeck(core, input.shell), png=Uint8Array.from(atob(input.png), c=>c.charCodeAt(0));
const attempt=async call=>{ try { return await call(); } catch(error) { return { error:error.message }; } };
const out={ decks:[], steps:[], templates:[[],[800,600,"T","B"],[1920,1080,"題 <&>","本文\\n2"]].map(size=>JSON.stringify(D.template(...size))) };
for(const deck of input.decks) out.decks.push(await attempt(async()=>{ const made=await D.exportPptx(deck, ()=>png);
  return { text:D.deckText(deck), sha:createHash("sha256").update(made.data).digest("hex"), native:made.native, images:made.images }; }));
for(const [i, action, at] of input.steps) out.steps.push(await attempt(()=>{ const made=D.edit(input.decks[i], action, at); return { text:JSON.stringify(made.deck), at:made.active }; }));
console.log(JSON.stringify(out));
""", payload)
        self.assertEqual(json.loads(done.stdout), expected)
        self.assertTrue(any("sha" in deck for deck in expected["decks"]) and any("error" in step for step in expected["steps"]))

    def test_studio_pages_sheet_waits_for_its_page_and_draws_with_the_theme_only(self):
        """🏭 studio-pages.css (Ironmate's studio pages): every selector waits for a ``data-page`` (nothing happens on another
        page), and every colour is a theme token but the picture's own (transparency checker, the white slide and its shadow)."""
        css = pysaiyanweboo.css_source("studio-pages.css")
        self.assertIn(css.strip("\n"), pysaiyanweboo.bundled_css())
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

    def test_the_platform_adapters_check_the_page(self):
        for name, fragment in (("pswb-patterns", None), ("pswb-pattern-run", "patterns-run-title")):
            adapter = pysaiyanweboo.btk_adapter(name)
            self.assertEqual(adapter["url"], "http://127.0.0.1:8000/examples/patterns.html" + ("" if fragment is None else "#" + fragment))
            self.assertNotEqual(adapter["click"]["before"], adapter["click"]["after"])
            self.assertTrue(all(selector.startswith("#patterns") for selector in adapter["elements"]))
        self.assertEqual((pysaiyanweboo.BTK_ADAPTERS["pswb-patterns"]["click"]["before"], pysaiyanweboo.BTK_ADAPTERS["pswb-patterns"]["click"]["after"]), ("48", "96"))

    # --- invariants on random input --------------------------------------------------------------------------------------------------------------
    def test_random_invariants(self):
        rng = random.Random(792)
        for _ in range(300):
            items = [{"k": rng.randint(0, 4), "i": i} for i in range(rng.randint(0, 12))]
            descending = rng.random() < 0.5
            result = self.go("query", {"operation": "stable_sort", "items": items, "key": "k", "descending": descending})
            self.assertEqual(sorted(r["i"] for r in result), list(range(len(items))), "a permutation")
            for a, b in zip(result, result[1:]):
                self.assertTrue(a["k"] > b["k"] or (a["k"] == b["k"] and a["i"] < b["i"]) if descending else a["k"] < b["k"] or (a["k"] == b["k"] and a["i"] < b["i"]))
            data = list(range(rng.randint(0, 20)))
            limit = rng.randint(1, 6)
            got, offset = [], 0
            while True:
                page = self.go("page", {"operation": "offset", "items": data, "limit": limit, "offset": offset})
                got += page["items"]
                if page["next_offset"] is None:
                    break
                offset = page["next_offset"]
            self.assertEqual(got, data)
            values = [rng.choice([1, 2, 3, "a", None, [1], 1.5]) for _ in range(rng.randint(0, 8))]
            unique = self.go("select", {"operation": "distinct", "values": values})["values"]
            report = self.go("select", {"operation": "deduplicate_report", "values": values})["values"][0]
            self.assertEqual((report["input_count"], report["unique_count"]), (len(values), len(unique)))
            self.assertEqual(typed(self.go("select", {"operation": "distinct", "values": unique})["values"]), typed(unique), "distinct is idempotent")


STUDIO_GOLDEN = json.loads((Path(__file__).resolve().parent / "fixtures" / "studio_golden.json").read_text(encoding="utf-8"))


def studio_norm(value):
    """JavaScript cannot tell 1 from 1.0, so integral floats compare as integers."""
    if isinstance(value, float):
        return int(value) if math.isfinite(value) and value.is_integer() else value
    if isinstance(value, (list, tuple)):
        return [studio_norm(v) for v in value]
    if isinstance(value, dict):
        return {k: studio_norm(v) for k, v in value.items()}
    return value


def studio_canon(value):
    return json.dumps(studio_norm(value), sort_keys=True, ensure_ascii=False)


def studio_call(fn, arg):
    """The Python reference for each function recorded from Ironmate's studio/core.js."""
    if fn == "jsnum":
        return pysaiyanweboo.js_number(arg)
    if fn == "jsjson":
        return pysaiyanweboo.js_json(arg)
    if fn == "heatColor":
        return pysaiyanweboo.studio_heat_color(*arg)
    if fn == "matrix":
        return pysaiyanweboo.studio_matrix(arg)
    if fn == "validate":
        return pysaiyanweboo.studio_validate(arg)
    if fn == "mosaic":
        return list(pysaiyanweboo.studio_mosaic_rgba(bytes(arg[0]), *arg[1:]))
    if fn == "arrow":
        return pysaiyanweboo.studio_arrow_geometry(*arg)
    if fn == "outputSize":
        return pysaiyanweboo.studio_output_size(*arg)
    if fn == "pngPayload":
        return pysaiyanweboo.studio_png_payload(bytes(arg))
    if fn == "textLayout":
        return pysaiyanweboo.studio_text_layout(arg)
    if fn == "layerSVG":
        return pysaiyanweboo.studio_layer_svg(arg)
    if fn == "svg":
        return pysaiyanweboo.studio_svg(arg[0], None, arg[1])
    if fn == "words":
        return pysaiyanweboo.studio_words(arg)
    if fn == "graphemes":
        return pysaiyanweboo.studio_graphemes(arg)
    if fn == "sincos":
        return [pysaiyanweboo.studio_sin(arg), pysaiyanweboo.studio_cos(arg)]
    if fn in ("demo", "stampDemo"):
        scene = pysaiyanweboo.studio_demo_scene() if fn == "demo" else pysaiyanweboo.studio_stamp_demo_scene()
        for i, layer in enumerate(scene["layers"]):
            layer["id"] = f"L{i}"
        return scene
    if fn == "history":
        history = None
        states = []
        for op, scene in arg:
            if op == "new":
                history = pysaiyanweboo.StudioHistory(scene)
            elif op == "commit":
                history.commit(scene)
            elif op == "undo":
                history.undo()
            else:
                history.redo()
            states.append([history.index, len(history.items)])
        return {"states": states, "items": history.items, "workspace": pysaiyanweboo.studio_workspace_text(history)}
    raise AssertionError(fn)


class ImageStudioTests(unittest.TestCase):
    """Recorded Ironmate scene outputs; the fixture source records intentional PSWB font-policy changes."""

    def heatmap(self, source):
        # Exercise the editor's existing placement API, not a second scene importer.
        scene = ui.studio_blank()
        scene["layers"].append(ui.studio_matrix_layer(source, "heatmap"))
        return scene

    def blank(self, **patch):
        return {"schema": pysaiyanweboo.STUDIO_SCHEMA, "width": 64, "height": 64, "background": "none", "layers": [], **patch}

    def history(self):
        history = pysaiyanweboo.StudioHistory(self.blank())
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
            scene.write_text(pysaiyanweboo.js_json(self.blank()), encoding="utf-8")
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
                self.assertEqual(done.stdout, pysaiyanweboo.studio_render(self.blank()) + "\n")
                self.assertFalse(marker.exists(), "CLI must skip site customization")

    # --- the originals' own outputs -------------------------------------------------------------------------------------------------------------
    def test_every_recorded_core_js_output_is_reproduced_exactly(self):
        counts = {}
        for case in STUDIO_GOLDEN["cases"]:
            fn, arg = case["fn"], case["arg"]
            counts[fn] = counts.get(fn, 0) + 1
            with self.subTest(fn=fn, n=counts[fn]):
                if "error" in case:
                    with self.assertRaises(pysaiyanweboo.StudioError) as caught:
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
        self.assertEqual(pysaiyanweboo.studio_validate(scene), scene, "a scene made from a matrix is already valid")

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
        self.assertNotIn("palette", ui.studio_validate(old)["layers"][0])
        self.assertEqual(re.findall(r'fill="([^"]+)"><title>', ui.studio_svg(old)),
                         ["#440154", "#21918C", "none", "#FDE725"])

    def test_bad_heatmap_palettes_are_rejected(self):
        for palette in (None, "#112233", [], ["#112233"], ["#112233"] * 257,
                        ["#112233", "none"], ["#112233", "#445566\n"], ["#112233", 0]):
            with self.subTest(palette=repr(palette)[:60]):
                scene = self.heatmap([[0]])
                scene["layers"][0]["palette"] = palette
                with self.assertRaisesRegex(ui.StudioError, "配色"):
                    ui.studio_validate(scene)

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
        node_js(script, json.dumps(scene), json.dumps(ui.studio_svg(scene)))

    def test_unsafe_or_empty_matrices_are_refused(self):
        for source in ([[True]], [[float("inf")]], [[2 ** 53]], [[1e100]], [[2 ** 1024]], [[1], [1, 2]], [], {"data": []}):
            with self.subTest(source=repr(source)[:30]), self.assertRaises(pysaiyanweboo.StudioError):
                self.heatmap(source)

    def test_transparent_rgb_does_not_pollute_a_block_average(self):
        # one opaque red pixel and one fully transparent blue pixel average to half-transparent red, not purple
        got = pysaiyanweboo.studio_mosaic_rgba(bytes([255, 0, 0, 255, 0, 0, 255, 0]), 2, 1, 2, 256)
        self.assertEqual(list(got), [255, 0, 0, 128] * 2)

    def test_svg_escapes_text_and_keeps_gaps_visible(self):
        scene = self.heatmap([[1, None, 2]])
        scene["layers"].append({"id": "text", "kind": "text", "name": "custom", "x": 10, "y": 20, "w": 500, "h": 100, "opacity": 0.5, "rotation": 30, "fontSize": 40, "fill": "#112233", "text": "<script>alert(1)</script> & 🌱\n次へ"})
        svg = pysaiyanweboo.studio_svg(scene)
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)
        self.assertIn("欠測", svg)
        self.assertIn("🌱", svg)

    def test_history_saves_a_copy_undoes_and_branches(self):
        scene = self.heatmap([[1, None, 2]])
        history = pysaiyanweboo.StudioHistory(scene)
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
        history = pysaiyanweboo.StudioHistory(self.blank())
        for i in range(60):
            scene = history.current
            scene["width"] = 64 + i + 1
            history.commit(scene)
        self.assertEqual((len(history.items), history.index, history.items[0]["width"], history.items[-1]["width"]), (40, 39, 64 + 21 + 0, 64 + 60))

    def test_untrusted_scenes_with_outside_images_or_bad_geometry_are_refused(self):
        scene = self.heatmap([[1]])
        nan = pysaiyanweboo.studio_clone(scene)
        nan["layers"][0]["rotation"] = float("nan")
        outside = pysaiyanweboo.studio_clone(scene)
        outside["layers"][0] = {**outside["layers"][0], "kind": "image", "src": "https://example.com/a.png", "cell": 1, "levels": 256}
        twin = pysaiyanweboo.studio_clone(scene)
        twin["layers"].append(pysaiyanweboo.studio_clone(twin["layers"][0]))
        for bad in (nan, outside, twin):
            with self.assertRaises(pysaiyanweboo.StudioError):
                pysaiyanweboo.studio_svg(bad)

    # --- Ironmate's tests/studio_workspace.test.cjs ---------------------------------------------------------------------------------------------
    def test_workspace_restores_index_redo_branch_unicode_and_is_detached(self):
        history = self.history()
        history.items[1]["source"] = {"note": "🌱日本語"}
        text = pysaiyanweboo.studio_workspace_text(history)
        restored = pysaiyanweboo.studio_workspace_history(text)
        self.assertEqual(restored.index, 0)
        self.assertEqual(restored.current, history.current)
        self.assertEqual(restored.redo(), history.items[1])
        restored.items[1]["source"]["note"] = "changed"
        self.assertEqual(history.items[1]["source"]["note"], "🌱日本語")
        self.assertIn("🌱日本語", text, "Unicode is written as it is")

    def test_workspace_validates_index_schema_count_and_every_scene(self):
        record = json.loads(pysaiyanweboo.studio_workspace_text(self.history()))
        for patch in ({"schema": "wrong"}, {"index": -1}, {"index": 2}, {"index": 0.5}, {"items": []}, {"items": [self.blank()] * 41}, {"items": [self.blank(), self.blank(width=-1)]}, {"items": "x"}, {"index": True}):
            with self.subTest(patch=str(patch)[:40]), self.assertRaises(pysaiyanweboo.StudioError):
                pysaiyanweboo.studio_workspace_history(json.dumps({**record, **patch}))
        history = pysaiyanweboo.StudioHistory(self.blank())
        history.index = 1
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_workspace_text(history)
        for bad in (None, 5, b"{}", "", "[]", "{", "null"):
            with self.subTest(bad=repr(bad)), self.assertRaises((pysaiyanweboo.StudioError, ValueError)):
                pysaiyanweboo.studio_workspace_history(bad)

    def test_workspace_limit_is_32_mib_of_utf8_inclusive(self):
        text = pysaiyanweboo.studio_workspace_text(self.history())
        limit = pysaiyanweboo.STUDIO_WORKSPACE_MAX_BYTES
        exact = text + " " * (limit - len(text.encode("utf-8")))
        self.assertEqual(len(exact.encode("utf-8")), limit)
        self.assertEqual(pysaiyanweboo.studio_workspace_history(exact).current, self.blank())
        with self.assertRaisesRegex(pysaiyanweboo.StudioError, "32MiB"):
            pysaiyanweboo.studio_workspace_history(exact + " ")
        # below 32M characters yet above 32 MiB as UTF-8
        large = json.loads(text)
        large["items"][0]["source"] = "🌱" * 8_388_608
        multibyte = json.dumps(large, ensure_ascii=False)
        self.assertLess(len(multibyte), limit)
        self.assertGreater(len(multibyte.encode("utf-8")), limit)
        with self.assertRaisesRegex(pysaiyanweboo.StudioError, "32MiB"):
            pysaiyanweboo.studio_workspace_history(multibyte)

    def test_writer_refuses_repeated_images_over_budget_and_accepts_a_trimmed_history(self):
        scene = self.blank()
        scene["layers"].append({"id": "img", "kind": "image", "x": 0, "y": 0, "w": 64, "h": 64, "rotation": 0, "opacity": 1, "src": "data:image/png;base64," + "A" * 8_000_000, "cell": 1, "levels": 256})
        history = pysaiyanweboo.StudioHistory(scene)
        history.items = [scene] * 5
        history.index = 2
        with self.assertRaisesRegex(pysaiyanweboo.StudioError, "32MiB"):
            pysaiyanweboo.studio_workspace_text(history)
        self.assertEqual(len(history.items), 5, "a refused save does not touch the history")
        trimmed = pysaiyanweboo.StudioHistory(history.current)
        self.assertEqual(pysaiyanweboo.studio_workspace_history(pysaiyanweboo.studio_workspace_text(trimmed)).current, history.current)

    # --- the scene and its parts ---------------------------------------------------------------------------------------------------------------
    def test_refusal_messages_are_the_originals_japanese_text(self):
        cases = [(self.blank(schema="x"), "シーンの形式・サイズが不正です（最大100レイヤー、4MP）"), (self.blank(width=0), "シーンの形式・サイズが不正です（最大100レイヤー、4MP）")]
        for scene, message in cases:
            with self.assertRaises(pysaiyanweboo.StudioError) as caught:
                pysaiyanweboo.studio_validate(scene)
            self.assertEqual(str(caught.exception), message)
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_validate(self.blank(layers=[pysaiyanweboo.studio_base_layer("rect", "a")] * 101))
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_validate(self.blank(width=4096, height=4096))
        self.assertEqual(pysaiyanweboo.studio_validate(self.blank(width=2048, height=2048))["width"], 2048)

    def test_a_click_places_every_tool_where_it_was_pressed(self):
        for tool in ("rect", "ellipse", "triangle", "text", "stamp", "arrow", "clock"):
            layer = pysaiyanweboo.studio_place(tool, "a", 123.5, 45, text="x")
            self.assertEqual((layer["x"], layer["y"]), (123.5, 45), tool)
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_place("star", "a", 0, 0)

    def test_the_two_demo_scenes_are_valid_and_drawn(self):
        for scene in (pysaiyanweboo.studio_demo_scene(), pysaiyanweboo.studio_stamp_demo_scene(), pysaiyanweboo.studio_blank()):
            self.assertEqual(pysaiyanweboo.studio_validate(scene), scene)
            svg = pysaiyanweboo.studio_svg(scene)
            self.assertTrue(svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))
            ET.fromstring(svg)
        kinds = {layer["kind"] for layer in pysaiyanweboo.studio_demo_scene()["layers"]} | {layer["kind"] for layer in pysaiyanweboo.studio_stamp_demo_scene()["layers"]}
        self.assertGreaterEqual(len(kinds), 4)

    def test_every_layer_kind_is_drawn_as_well_formed_svg(self):
        scene = self.blank(width=400, height=300, background="#FFFFFF")
        scene["layers"] = [pysaiyanweboo.studio_place(tool, tool, 40 + 8 * i, 40 + 8 * i) for i, tool in enumerate(("rect", "ellipse", "triangle", "arrow", "clock"))]
        scene["layers"].append(pysaiyanweboo.studio_text_layer("Hello, 世界 🌱", "t", 20, 200))
        scene["layers"].append(pysaiyanweboo.studio_matrix_layer([[1, 2], [3, None]], "h", 400, 300))
        document = ET.fromstring(pysaiyanweboo.studio_svg(scene))
        self.assertEqual(document.get("width"), "400")
        ids = [g.get("data-layer") for g in document.iter("{http://www.w3.org/2000/svg}g") if g.get("data-layer")]
        self.assertEqual(ids, ["rect", "ellipse", "triangle", "arrow", "clock", "t", "h"])

    def test_scale_and_output_size(self):
        self.assertEqual(pysaiyanweboo.studio_output_size(self.blank(width=333, height=720), 2), {"width": 666, "height": 1440})
        for scale in (0.2, 9, "x", 0):
            with self.assertRaises(pysaiyanweboo.StudioError):
                pysaiyanweboo.studio_output_size(self.blank(), scale)
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_output_size(self.blank(width=4096, height=4096), 8)
        svg = pysaiyanweboo.studio_svg(self.blank(width=100, height=64), None, 4)
        self.assertIn('width="400" height="256" viewBox="0 0 100 64"', svg)

    def test_text_wraps_by_words_and_by_characters_for_long_words(self):
        layer = {**pysaiyanweboo.studio_text_layer("a very long line of ordinary words that should wrap into several lines", "t", 0, 0, wrap=True), "w": 120, "fontSize": 16}
        paragraphs = pysaiyanweboo.studio_text_layout(layer)
        self.assertEqual(len(paragraphs), 1)
        lines = paragraphs[0]
        self.assertGreater(len(lines), 2)
        self.assertEqual("".join(lines).replace(" ", ""), layer["text"].replace(" ", ""))
        self.assertTrue(all(pysaiyanweboo.studio_measure(line, layer) <= layer["w"] for line in lines))
        glued = pysaiyanweboo.studio_text_layout({**layer, "text": "x" * 40, "w": 100})[0]
        self.assertTrue(all(pysaiyanweboo.studio_measure(line, layer) <= 100 for line in glued) and "".join(glued) == "x" * 40)
        self.assertEqual(pysaiyanweboo.studio_words("Hello, world! can't stop 3.14"), ["Hello", ",", " ", "world", "!", " ", "can't", " ", "stop", " ", "3.14"])
        self.assertEqual(pysaiyanweboo.studio_graphemes("é🇯🇵👨‍👩‍👧x"), ["é", "🇯🇵", "👨‍👩‍👧", "x"])

    def test_a_line_may_be_exactly_as_wide_as_the_box(self):
        measure = lambda text: len(text) * 10
        layer = {**pysaiyanweboo.studio_text_layer("abcd efgh ij", "t", 0, 0, wrap=True), "fontSize": 10}
        for width, want in ((40, ["abcd", "efgh", "ij"]), (39, ["abc", "d", "efg", "h", "ij"]), (50, ["abcd", "efgh", "ij"]), (90, ["abcd efgh", "ij"]), (89, ["abcd", "efgh ij"]), (110, ["abcd efgh", "ij"]),
                           (120, ["abcd efgh ij"]), (119, ["abcd efgh", "ij"])):
            self.assertEqual(pysaiyanweboo.studio_text_layout({**layer, "w": width}, measure), [want], width)
        # a word longer than the box is cut between characters, and a character exactly filling the box stays
        self.assertEqual(pysaiyanweboo.studio_text_layout({**layer, "text": "abcdefghij", "w": 30}, measure), [["abc", "def", "ghi", "j"]])
        self.assertEqual(pysaiyanweboo.studio_text_layout({**layer, "text": "abcdefghij", "w": 25}, measure), [["ab", "cd", "ef", "gh", "ij"]])
        self.assertEqual(pysaiyanweboo.studio_text_layout({**layer, "text": "ab", "w": 5}, measure), [["a", "b"]], "a glyph wider than the box is never squeezed")

    def test_the_workspace_writer_stops_at_exactly_32_mib(self):
        limit = pysaiyanweboo.STUDIO_WORKSPACE_MAX_BYTES
        scene = self.blank(source="")
        empty = len(pysaiyanweboo.studio_workspace_text(pysaiyanweboo.StudioHistory(scene)).encode("utf-8"))
        fits = pysaiyanweboo.StudioHistory(self.blank(source="x" * (limit - empty)))
        self.assertEqual(len(pysaiyanweboo.studio_workspace_text(fits).encode("utf-8")), limit)
        over = pysaiyanweboo.StudioHistory(self.blank(source="x" * (limit - empty + 1)))
        with self.assertRaisesRegex(pysaiyanweboo.StudioError, "32MiB"):
            pysaiyanweboo.studio_workspace_text(over)

    def test_clock_hands_use_the_fdlibm_sin_and_cos_of_node(self):
        # Node 22's Math.sin and Math.cos; glibc gives -0.5984721441039565 for sin(-2.5), one bit away, and other engines and versions differ in the last bit too
        for x, sin, cos in ((0.5, 0.479425538604203, 0.8775825618903728), (1, 0.8414709848078965, 0.5403023058681398), (-2.5, -0.5984721441039564, -0.8011436155469337),
                            (7.9, 0.998941341839772, -0.04600212563953695), (0.5235987755982988, 0.49999999999999994, 0.8660254037844387),
                            (1.0471975511965976, 0.8660254037844386, 0.5000000000000001), (5.497787143782139, -0.707106781186547, 0.707106781186548),
                            (0.1, 0.09983341664682815, 0.9950041652780257), (2.356194490192345, 0.7071067811865476, -0.7071067811865475)):
            self.assertEqual((pysaiyanweboo.studio_sin(x), pysaiyanweboo.studio_cos(x)), (sin, cos), x)
        for x in (0, math.pi / 2, math.pi, -math.pi, 2 * math.pi, 6.9):
            self.assertAlmostEqual(pysaiyanweboo.studio_sin(x), math.sin(x), places=12)
            self.assertAlmostEqual(pysaiyanweboo.studio_cos(x), math.cos(x), places=12)
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_sin(12345.6789)

    def test_studio_json_is_read_the_way_json_parse_reads_it(self):
        self.assertEqual(pysaiyanweboo.studio_parse("[9007199254740993, 9007199254740995, 1e2, -0, 1.5]"), [9007199254740992, 9007199254740996.0, 100.0, 0, 1.5])
        self.assertEqual(pysaiyanweboo.js_number(pysaiyanweboo.studio_parse("9007199254740995")), "9007199254740996")
        for text in ("1" + "0" * 400, "1e999", "NaN", "Infinity", "-Infinity", "[" * 100000):
            with self.subTest(text=text[:12]), self.assertRaises(ValueError):
                pysaiyanweboo.studio_parse(text)
        with self.assertRaises(pysaiyanweboo.StudioError):
            self.heatmap([[2 ** 1024]])
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.json"
            big.write_text('[[1' + '0' * 400 + ']]', encoding="utf-8")
            self.assertEqual(pswb_cli("--studio-render", big, cwd=ROOT, timeout=60).returncode, 2)

    def test_javascript_number_and_json_text(self):
        self.assertEqual([pysaiyanweboo.js_number(x) for x in (1.0, 0.1 + 0.2, 1e21, 1e-7, 123456789.123456789, -0.0, 100, 2 ** 53)], ["1", "0.30000000000000004", "1e+21", "1e-7", "123456789.12345679", "0", "100", "9007199254740992"])
        self.assertEqual(pysaiyanweboo.js_json({"b": 1, "2": 2, "1": 3, "a": [1.0, None, True, "é\n\""]}), '{"1":3,"2":2,"b":1,"a":[1,null,true,"é\\n\\""]}')
        self.assertEqual(pysaiyanweboo.js_json({"a": [1, {"b": 2}], "c": []}, 2), '{\n  "a": [\n    1,\n    {\n      "b": 2\n    }\n  ],\n  "c": []\n}')

    # --- images --------------------------------------------------------------------------------------------------------------------------------
    def test_png_codec_round_trips_and_refuses_what_it_cannot_read(self):
        rng = random.Random(7)
        rgba = bytes(rng.randrange(256) for _ in range(5 * 3 * 4))
        data = pysaiyanweboo.studio_png_encode(5, 3, rgba)
        self.assertEqual(pysaiyanweboo.studio_png_decode(data), (5, 3, rgba))
        self.assertEqual(pysaiyanweboo.studio_png_payload(data)["mimeType"], "image/png")
        broken = bytearray(data)
        broken[-20] ^= 1
        for bad in (b"GIF89a", bytes(broken), data[:30], b"\x89PNG\r\n\x1a\n"):
            with self.subTest(bad=bad[:12]), self.assertRaises(pysaiyanweboo.StudioError):
                pysaiyanweboo.studio_png_decode(bad)
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_png_encode(2, 2, b"\0" * 5)

    def test_png_filters_and_colour_types_that_browsers_write_are_read(self):
        def png(width, height, color, rows, palette=b"", trns=b""):
            chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
            out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0))
            out += (chunk(b"PLTE", palette) if palette else b"") + (chunk(b"tRNS", trns) if trns else b"")
            return out + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")
        # RGB, grey, grey+alpha and palette, each with the filter a browser might choose
        self.assertEqual(pysaiyanweboo.studio_png_decode(png(2, 1, 2, [b"\x00" + bytes([1, 2, 3, 4, 5, 6])]))[2], bytes([1, 2, 3, 255, 4, 5, 6, 255]))
        self.assertEqual(pysaiyanweboo.studio_png_decode(png(2, 1, 0, [b"\x00" + bytes([9, 200])]))[2], bytes([9, 9, 9, 255, 200, 200, 200, 255]))
        self.assertEqual(pysaiyanweboo.studio_png_decode(png(1, 1, 4, [b"\x00" + bytes([7, 128])]))[2], bytes([7, 7, 7, 128]))
        self.assertEqual(pysaiyanweboo.studio_png_decode(png(2, 1, 3, [b"\x00" + bytes([1, 0])], palette=bytes([10, 20, 30, 40, 50, 60]), trns=bytes([255, 100])))[2], bytes([40, 50, 60, 100, 10, 20, 30, 255]))
        sub = pysaiyanweboo.studio_png_decode(png(3, 1, 0, [b"\x01" + bytes([10, 5, 5])]))[2]
        self.assertEqual(sub, bytes([10, 10, 10, 255, 15, 15, 15, 255, 20, 20, 20, 255]))
        up = pysaiyanweboo.studio_png_decode(png(2, 2, 0, [b"\x00" + bytes([10, 20]), b"\x02" + bytes([1, 2])]))[2]
        self.assertEqual(up[8:], bytes([11, 11, 11, 255, 22, 22, 22, 255]))
        average = pysaiyanweboo.studio_png_decode(png(2, 2, 0, [b"\x00" + bytes([10, 20]), b"\x03" + bytes([4, 4])]))[2]
        self.assertEqual(average[8:], bytes([9, 9, 9, 255, 18, 18, 18, 255]))
        paeth = pysaiyanweboo.studio_png_decode(png(2, 2, 0, [b"\x00" + bytes([10, 20]), b"\x04" + bytes([1, 1])]))[2]
        self.assertEqual(paeth[8:], bytes([11, 11, 11, 255, 21, 21, 21, 255]))
        with self.assertRaises(pysaiyanweboo.StudioError):
            pysaiyanweboo.studio_png_decode(png(1, 1, 0, [b"\x09" + bytes([0])]))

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
                    got_width, got_height, rgba = pysaiyanweboo.studio_png_decode(data)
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
            self.assertEqual(pysaiyanweboo.studio_png_decode(data)[2], image.convert("RGBA").tobytes())

    def test_a_png_the_studio_cannot_use_is_refused_with_its_reason(self):
        zeros = lambda w, h, c=4: [b"\x00" + bytes(w * c)] * h
        ok = self.png_file(2, 2, 6, zeros(2, 2))
        self.assertEqual(pysaiyanweboo.studio_png_decode(ok)[:2], (2, 2))
        unsupported = "8ビット・非インターレースの4MP以下のPNGに対応しています"
        broken = "PNGが壊れています"
        cases = [(self.png_file(2, 2, 6, zeros(2, 2), depth=16), unsupported), (self.png_file(2, 2, 6, zeros(2, 2), interlace=1), unsupported), (self.png_file(2, 2, 1, zeros(2, 2)), unsupported),
                 (self.png_file(2, 2, 5, zeros(2, 2)), unsupported), (self.png_file(2048, 2049, 6, zeros(1, 1)), unsupported), (self.png_file(0, 2, 6, []), unsupported),
                 (self.png_file(2, 2, 6, zeros(2, 2), crc_ok=False), broken), (self.png_file(2, 2, 6, zeros(2, 2), idat=False), broken), (self.png_file(2, 2, 6, zeros(2, 3)), broken),
                 (self.png_file(2, 2, 6, zeros(2, 1)), broken), (self.png_file(2, 2, 6, [b"\x09" + bytes(8)] * 2), broken), (ok[:-3], broken), (ok[:20], broken), (b"\x89PNG\r\n\x1a\n", broken),
                 (b"GIF89a" + bytes(40), "PNGではありません")]
        for data, message in cases:
            with self.assertRaises(pysaiyanweboo.StudioError) as caught:
                pysaiyanweboo.studio_png_decode(data)
            self.assertEqual(str(caught.exception), message)
        self.assertEqual(pysaiyanweboo.studio_png_decode(self.png_file(2048, 2048, 0, [b"\x00" + bytes(2048)] * 2048))[:2], (2048, 2048), "4 MP exactly is fine")
        self.assertEqual(pysaiyanweboo.studio_png_decode(self.png_file(2, 2, 6, zeros(2, 2), iend=False))[:2], (2, 2), "a file that stops after its image data is still read")
        trailing = ok + b"junk"
        self.assertEqual(pysaiyanweboo.studio_png_decode(trailing)[:2], (2, 2))

    def test_every_limit_is_exact(self):
        def refused(call, message=None):
            with self.assertRaises(pysaiyanweboo.StudioError) as caught:
                call()
            if message:
                self.assertEqual(str(caught.exception), message)
        # the PNG hand-off: 32 MiB exactly, one byte over, the signature, eight bytes at least
        signature = bytes([137, 80, 78, 71, 13, 10, 26, 10])
        limit = 32 * 1024 * 1024
        self.assertEqual(pysaiyanweboo.studio_png_payload(signature + bytes(limit - 8))["bytes"], limit)
        refused(lambda: pysaiyanweboo.studio_png_payload(signature + bytes(limit - 7)), "32MiB以下のPNGが必要です")
        self.assertEqual(pysaiyanweboo.studio_png_payload(signature)["bytes"], 8)
        refused(lambda: pysaiyanweboo.studio_png_payload(signature[:7]))
        refused(lambda: pysaiyanweboo.studio_png_payload(b"x" * 20))
        # numbers in a matrix: 2**53 - 1 is the largest safe whole number
        self.assertEqual(pysaiyanweboo.studio_matrix([[2 ** 53 - 1, -(2 ** 53 - 1)]])["high"], 2 ** 53 - 1)
        for bad in (2 ** 53, -(2 ** 53), float(2 ** 53), 2.0 ** 60, 2 ** 54):
            refused(lambda: pysaiyanweboo.studio_matrix([[bad]]))
        refused(lambda: pysaiyanweboo.studio_matrix({"z": [[1]], "zmin": 2 ** 53}), "色の範囲には有限の安全な数値を指定してください")
        self.assertEqual(pysaiyanweboo.studio_matrix([[None, None]])["low"], 0)
        self.assertEqual(pysaiyanweboo.studio_matrix([[None, None]])["high"], 1)
        # sizes of a scene: 64 to 4096 a side, 4 MP, 100 layers, ids of 100 UTF-16 units
        for width, height, ok in ((64, 64, True), (63, 64, False), (64, 63, False), (4096, 1024, True), (4096, 1025, False), (4097, 64, False), (2048, 2048, True), (2049, 2048, False)):
            scene = self.blank(width=width, height=height)
            if ok:
                self.assertEqual(pysaiyanweboo.studio_validate(scene)["width"], width)
            else:
                refused(lambda: pysaiyanweboo.studio_validate(scene), "シーンの形式・サイズが不正です（最大100レイヤー、4MP）")
        layer = lambda i: pysaiyanweboo.studio_base_layer("rect", f"r{i}") | {"fill": "none", "stroke": "none", "strokeWidth": 0}
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[layer(i) for i in range(100)]))["layers"]), 100)
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[layer(i) for i in range(101)])))
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[layer(0) | {"id": "x" * 100}]))["layers"]), 1)
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[layer(0) | {"id": "x" * 101}])), "レイヤーのIDまたは種類が不正です")
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[layer(0) | {"id": "😀" * 50}]))["layers"]), 1, "100 UTF-16 units")
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[layer(0) | {"id": "😀" * 51}])))
        for field, low, high in (("x", -8192, 8192), ("y", -8192, 8192), ("w", 1, 8192), ("h", 1, 8192), ("rotation", -360, 360), ("opacity", 0, 1), ("strokeWidth", 0, 64)):
            for value, ok in ((low, True), (high, True), (low - 1, False), (high + 1, False)):
                call = lambda: pysaiyanweboo.studio_validate(self.blank(layers=[layer(0) | {field: value}]))
                self.assertEqual(call()["layers"][0][field], value) if ok else refused(call)
        # text: 2000 UTF-16 units, 4 to 512 px
        text = pysaiyanweboo.studio_text_layer("a", "t", 0, 0)
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[text | {"text": "a" * 2000}]))["layers"]), 1)
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[text | {"text": "a" * 2001}])), "テキストが不正です")
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[text | {"text": "😀" * 1000}]))["layers"]), 1)
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[text | {"text": "😀" * 1001}])))
        for size, ok in ((4, True), (512, True), (3.9, False), (512.1, False)):
            call = lambda: pysaiyanweboo.studio_validate(self.blank(layers=[text | {"fontSize": size}]))
            self.assertEqual(call()["layers"][0]["fontSize"], size) if ok else refused(call, "テキストが不正です")
        # images: a PNG data URI of at most 12,000,000 characters, 20,000,000 in all; a mosaic cell 1..512 and 2..256 levels
        image = lambda n, i=0: pysaiyanweboo.studio_image_layer("data:image/png;base64," + "A" * (n - 22), 1, 1, f"i{i}") | {"w": 1, "h": 1}
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[image(12000000)]))["layers"]), 1)
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[image(12000001)])), "画像は埋め込みPNGが必要です")
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[image(10000000, 0), image(10000000, 1)]))["layers"]), 2)
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[image(10000000, 0), image(10000001, 1)])), "シーンの画像合計は20MB以下にしてください")
        self.assertEqual(len(pysaiyanweboo.studio_validate(self.blank(layers=[image(100, 0), image(100, 1)]))["layers"]), 2, "the total starts from zero")
        for field, low, high in (("cell", 1, 512), ("levels", 2, 256)):
            for value, ok in ((low, True), (high, True), (low - 1, False), (high + 1, False), (low + 0.5, False)):
                call = lambda: pysaiyanweboo.studio_validate(self.blank(layers=[image(100) | {field: value}]))
                self.assertEqual(call()["layers"][0][field], value) if ok else refused(call, "モザイク設定が不正です")
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[image(100) | {"cell": 0, "levels": 256}])))
        refused(lambda: pysaiyanweboo.studio_validate(self.blank(layers=[image(100) | {"cell": 1, "levels": 1}])))
        # a workspace holds 1 to 40 states
        for count, ok in ((1, True), (40, True), (41, False), (0, False)):
            record = json.dumps({"schema": pysaiyanweboo.STUDIO_WORKSPACE_SCHEMA, "items": [self.blank()] * count, "index": 0})
            self.assertEqual(len(pysaiyanweboo.studio_workspace_history(record).items), count) if ok else refused(lambda: pysaiyanweboo.studio_workspace_history(record), "作業履歴の形式が不正です")
        history = pysaiyanweboo.StudioHistory(self.blank())
        history.items = [self.blank()] * 40
        self.assertEqual(len(json.loads(pysaiyanweboo.studio_workspace_text(history))["items"]), 40)
        history.items = [self.blank()] * 41
        refused(lambda: pysaiyanweboo.studio_workspace_text(history), "作業履歴の形式が不正です")
        # the mosaic's own checks
        for args in ((b"\0" * 4, 1, 1, 0), (b"\0" * 4, 1, 1, 513), (b"\0" * 4, 1, 1, 1, 1), (b"\0" * 4, 1, 1, 1, 257), (b"\0" * 4, 0, 1, 1), (b"\0" * 4, 1, 0, 1), (b"\0" * 3, 1, 1, 1), (b"\0" * 4, 1.5, 1, 1)):
            refused(lambda: pysaiyanweboo.studio_mosaic_rgba(*args), "モザイク入力が不正です")
        self.assertEqual(len(pysaiyanweboo.studio_mosaic_rgba(b"\0" * 4, 1, 1, 512, 2)), 4)
        self.assertEqual(len(pysaiyanweboo.studio_mosaic_rgba(b"\0" * 4 * 4, 2, 2, 1, 256)), 16)

    def test_defaults_text_boxes_and_json_text(self):
        arrow = pysaiyanweboo.studio_place("arrow", "a", 1, 2)
        self.assertEqual((arrow["headStyle"], arrow["headPlacement"], arrow["fill"], arrow["stroke"], arrow["headSize"], arrow["strokeWidth"]), ("beginner", "tip", pysaiyanweboo.STUDIO_FILL, pysaiyanweboo.STUDIO_STROKE, 28, 4))
        clock = pysaiyanweboo.studio_place("clock", "c", 1, 2)
        self.assertEqual((clock["hour"], clock["minute"], clock["name"], clock["w"], clock["h"]), (10, 10, "時計 10:10", 160, 160))
        text = pysaiyanweboo.studio_place("text", "t", 1, 2)
        self.assertEqual((text["mono"], text["wrap"], text["font"], text["text"]), (True, False, "sans", ""))
        rect = pysaiyanweboo.studio_place("rect", "r", 1, 2)
        self.assertEqual((rect["fill"], rect["w"], rect["h"], rect["outline"] if "outline" in rect else None), (pysaiyanweboo.STUDIO_FILL, 180, 120, None))
        # a text stamp is as wide as its longest line (48 px a character, 120 to 700) and as high as its lines (62.4 px each, 70 at least)
        for value, w, h in (("", 120, 70), ("ab", 120, 70), ("abc", 144, 70), ("a" * 14, 672, 70), ("a" * 15, 700, 70), ("a\nbcde", 192, 2 * 48 * 1.3), ("ab\nc\nd", 120, 3 * 48 * 1.3), ("😀😀😀", 144, 70)):
            layer = pysaiyanweboo.studio_text_layer(value, "t", 0, 0)
            self.assertEqual((layer["w"], layer["h"]), (w, h), value)
        self.assertEqual(pysaiyanweboo.studio_text_layer("123456789012345", "t", 0, 0)["name"], "文字 / 123456789012")
        self.assertEqual(pysaiyanweboo.studio_text_layer("😀" * 14, "t", 0, 0)["name"], "文字 / " + "😀" * 12, "a name takes twelve characters, not twelve UTF-16 units")
        self.assertEqual(pysaiyanweboo.js_json({"é": "日本", "k": "\u2028"}), '{"é":"日本","k":"\u2028"}'.replace("\\u2028", "\u2028"))
        self.assertEqual(pysaiyanweboo.js_json({"b": 1, "a": {"2": 1, "1": 2, "x": 3}}), '{"b":1,"a":{"1":2,"2":1,"x":3}}')
        self.assertEqual(pysaiyanweboo.js_json([float("nan"), float("inf")]), "[null,null]")

    def test_an_image_layer_is_mosaicked_from_its_embedded_original(self):
        rgba = bytes([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255])
        src = "data:image/png;base64," + base64.b64encode(pysaiyanweboo.studio_png_encode(2, 2, rgba)).decode("ascii")
        scene = self.blank(width=64, height=64, layers=[pysaiyanweboo.studio_image_layer(src, 2, 2, "img", 64)])
        plain = pysaiyanweboo.studio_render(scene)
        self.assertIn(src, plain, "a layer that keeps every pixel passes its image through")
        scene["layers"][0]["cell"] = 2
        mosaic = pysaiyanweboo.studio_render(scene)
        self.assertNotIn(src, mosaic)
        one = re.search(r"data:image/png;base64,([A-Za-z0-9+/=]+)", mosaic).group(1)
        width, height, pixels = pysaiyanweboo.studio_png_decode(base64.b64decode(one))
        self.assertEqual((width, height), (2, 2))
        self.assertEqual(pixels, bytes(pysaiyanweboo.studio_mosaic_rgba(rgba, 2, 2, 2, 256)))
        self.assertEqual(len(set(pixels[i:i + 4] for i in range(0, 16, 4))), 1)

    # --- the command line ----------------------------------------------------------------------------------------------------------------------
    def test_cli_renders_svg_json_and_base64(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            scene = tmp / "scene.json"
            scene.write_text(pysaiyanweboo.js_json(pysaiyanweboo.studio_demo_scene(), 2), encoding="utf-8")
            done = pswb_cli("--studio-render", scene, cwd=ROOT, timeout=60)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertEqual(done.stdout, pysaiyanweboo.studio_render(pysaiyanweboo.studio_demo_scene()) + "\n")
            done = pswb_cli("--studio-render", scene, "--scale", "2", cwd=ROOT, timeout=60)
            self.assertIn('width="2560" height="1440"', done.stdout)
            done = pswb_cli("--studio-render", scene, "--format", "json", cwd=ROOT, timeout=60)
            self.assertEqual(json.loads(done.stdout), pysaiyanweboo.studio_validate(pysaiyanweboo.studio_demo_scene()))
            result = tmp / "scene-out.json"
            done = pswb_cli("--studio-render", scene, "--format", "json", "-o", result, cwd=ROOT, timeout=60)
            self.assertEqual((done.returncode, done.stdout), (0, ""))
            self.assertEqual(json.loads(result.read_text(encoding="utf-8")), ui.studio_validate(ui.studio_demo_scene()))
            old = result.read_bytes()
            done = pswb_cli("--studio-render", scene, "-o", result, cwd=ROOT, timeout=60)
            self.assertEqual(done.returncode, 2)
            self.assertIn("--force", done.stderr)
            self.assertEqual(result.read_bytes(), old, "an existing file is never replaced without --force")
            self.assertEqual(pswb_cli("--studio-render", scene, "-o", result, "--force", cwd=ROOT, timeout=60).returncode, 0)
            self.assertEqual(result.read_text(encoding="utf-8"), ui.studio_render(ui.studio_demo_scene()))
            png = tmp / "a.png"
            png.write_bytes(pysaiyanweboo.studio_png_encode(1, 1, bytes([1, 2, 3, 4])))
            done = pswb_cli("--studio-base64", png, cwd=ROOT, timeout=60)
            self.assertEqual(base64.b64decode(done.stdout.strip()), png.read_bytes())
            done = pswb_cli("--studio-base64", png, "--data-uri", cwd=ROOT, timeout=60)
            self.assertTrue(done.stdout.startswith("data:image/png;base64,"))

    def test_retired_heatmap_converter_is_not_exported(self):
        self.assertFalse(hasattr(ui, "studio_heatmap_scene"))
        self.assertNotIn("heatmapScene", ui._JS["imagestudio.js"])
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
        page = pysaiyanweboo.component_document("imagestudio")
        self.assertEqual(page.count('<script type="module">'), 1)
        self.assertEqual(page.count('id="imagestudio"'), 1)
        self.assertNotRegex(page, r"https?://(?!www\.w3\.org/2000/svg)")
        html = pysaiyanweboo.imagestudio_html()
        names = re.findall(r'data-is="([a-z0-9]+)"', html)
        self.assertEqual(len(names), len(set(names)), "every control has its own name")
        source = pysaiyanweboo._JS["imagestudio.js"]
        used = set(re.findall(r"\bel\.([a-z0-9]+)\b", source)) | set(re.findall(r'"([a-z]+)"', " ".join(re.findall(r"for\((?:const|let) \w+ of ?\[([^\]]*)\]\)el\[", source))))
        self.assertEqual(used - set(names), set(), "the script uses only controls the page has")
        self.assertEqual(set(names) - used, set(), "every control is used by the script")
        self.assertEqual(len(re.findall(r'name="is-tool"', html)), len(pysaiyanweboo.STUDIO_TOOLS))
        self.assertEqual(len(re.findall(r"data-stamp=", html)), len(pysaiyanweboo.STUDIO_EMOJI) + len(pysaiyanweboo.STUDIO_KAOMOJI))
        self.assertIn("globalThis.pswbImageStudio=api", page)
        self.assertIn(".ui-imagestudio", pysaiyanweboo.bundled_css())
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", pysaiyanweboo._CSS["imagestudio.css"])), "pixel sizes are multiples of 8")
        self.assertIn("examples/image-studio.html", pysaiyanweboo.example_pages())
        self.assertIn('href="./image-studio.html"', pysaiyanweboo.example_pages()["examples/index.html"])
        self.assertNotIn("</script", source.lower())
        self.assertNotIn('"""', source)

    def test_the_js_constants_are_the_python_values(self):
        source = pysaiyanweboo._JS["imagestudio.js"]
        want = {"SCHEMA": pysaiyanweboo.STUDIO_SCHEMA, "WORKSPACE_SCHEMA": pysaiyanweboo.STUDIO_WORKSPACE_SCHEMA, "WORKSPACE_MAX_BYTES": pysaiyanweboo.STUDIO_WORKSPACE_MAX_BYTES, "PALETTE": list(pysaiyanweboo.STUDIO_PALETTE),
                "FILL": pysaiyanweboo.STUDIO_FILL, "STROKE": pysaiyanweboo.STUDIO_STROKE, "BACKGROUND": pysaiyanweboo.STUDIO_BACKGROUND, "WSPACE": pysaiyanweboo._STU_WSPACE, "MIDLETTER": pysaiyanweboo._STU_MIDLETTER,
                "MIDNUM": pysaiyanweboo._STU_MIDNUM, "MIDNUMLET": pysaiyanweboo._STU_MIDNUMLET, "NEWLINE": pysaiyanweboo._STU_NEWLINE, "KATAKANA": [list(r) for r in pysaiyanweboo._STU_KATAKANA],
                "HAN_HIRAGANA": [list(r) for r in pysaiyanweboo._STU_HAN_HIRAGANA], "PICTOGRAPHIC": [list(r) for r in pysaiyanweboo._STU_PICTOGRAPHIC], "WORD_OVERRIDES": [[k, [list(r) for r in rs]] for k, rs in pysaiyanweboo._STU_WORD_OVERRIDES],
                "GRAPHEME_OVERRIDES": [[k, [list(r) for r in rs]] for k, rs in pysaiyanweboo._STU_GRAPHEME_OVERRIDES]}
        text = pysaiyanweboo._studio_js_constants()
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
            adapter = pysaiyanweboo.btk_adapter(name)
            self.assertEqual(adapter["url"], "http://127.0.0.1:8000/examples/image-studio.html" + ("" if fragment is None else "#" + fragment))
            self.assertNotEqual(adapter["click"]["before"], adapter["click"]["after"])
            self.assertTrue(all("imagestudio" in selector or selector.startswith("#is-") for selector in adapter["elements"]))
            self.assertFalse(any(selector.startswith("select") or "[data-is=\"scale\"]" in selector for selector in adapter["elements"]), "a select is covered through its label")
        self.assertEqual(len(pysaiyanweboo.studio_demo_scene()["layers"]), int(pysaiyanweboo.BTK_ADAPTERS["pswb-image-studio"]["click"]["before"]))

    def test_random_scenes_survive_validation_and_a_workspace_round_trip(self):
        rng = random.Random(2026)
        kinds = ("rect", "ellipse", "triangle", "arrow", "clock")
        for _ in range(60):
            scene = self.blank(width=rng.randint(64, 900), height=rng.randint(64, 700), background=rng.choice(["none", "#FFFFFF", "#18A7A1"]))
            for i in range(rng.randint(0, 6)):
                scene["layers"].append(pysaiyanweboo.studio_place(rng.choice(kinds), f"L{i}", rng.randint(-50, 900), rng.randint(-50, 700), outline=rng.random() < 0.5))
            history = pysaiyanweboo.StudioHistory(scene)
            checked = history.current
            edit = pysaiyanweboo.studio_clone(checked)
            edit["layers"].append(pysaiyanweboo.studio_text_layer(rng.choice(["a", "日本語", "x y z", "🌱"]), "text", rng.randint(0, 100), rng.randint(0, 100)))
            history.commit(edit)
            restored = pysaiyanweboo.studio_workspace_history(pysaiyanweboo.studio_workspace_text(history))
            self.assertEqual((restored.index, restored.items), (history.index, history.items))
            ET.fromstring(pysaiyanweboo.studio_svg(restored.current))


SCREENS_ASSET = json.loads((Path(__file__).resolve().parent / "fixtures" / "screens_asset.json").read_text(encoding="utf-8"))["screens"]
SCREEN_TEXT_GOLDEN = json.loads((Path(__file__).resolve().parent / "fixtures" / "screen_text_golden.json").read_text(encoding="utf-8"))
NUMBERED_ROUTES = __import__("tomllib").loads((Path(__file__).resolve().parent / "fixtures" / "numbered_routes.toml").read_text(encoding="utf-8"))
CONTRACT_GOLDEN = json.loads((Path(__file__).resolve().parent / "fixtures" / "contract_golden.json").read_text(encoding="utf-8"))


class ScreensTests(unittest.TestCase):
    """The 198 numbered screens, the Hub and the display catalogue. The golden values are the original's own files (assets/screens.json, assets/display/app_text.json and
    ci/numbered_routes.toml, copied byte for byte); the expected texts of the cases below are the ones its Dart tests assert."""

    go = staticmethod(pysaiyanweboo.pattern_run)

    def refused(self, request, message=None):
        with self.assertRaises(ValueError) as caught:
            self.go("screen", request)
        if message is not None:
            self.assertEqual(str(caught.exception), message)

    def test_the_catalogue_is_the_original_asset(self):
        rows = pysaiyanweboo.screens_catalogue()
        self.assertEqual((len(rows), len(SCREENS_ASSET)), (198, 198))
        self.assertEqual(sum(1 for row in rows if "detail" in row), 22)
        for number, (got, want) in enumerate(zip(rows, SCREENS_ASSET), 1):
            self.assertEqual(got, want, number)
            if number not in (19, 20, 91):      # these three were edited by hand in the original: their keys are in another order there
                self.assertEqual(list(got), list(want), f"key order of screen {number}")
            self.assertEqual(got["screenDataId"], number)
            if "detail" in want:
                self.assertEqual(sorted(got["detail"]), sorted(want["detail"]))

    def test_the_display_catalogue_is_the_original_text(self):
        self.assertEqual(list(pysaiyanweboo.SCREEN_TEXT), list(SCREEN_TEXT_GOLDEN["locales"]))
        self.assertEqual(len(pysaiyanweboo.SCREEN_TEXT), 11)
        for locale, texts in SCREEN_TEXT_GOLDEN["locales"].items():
            self.assertEqual(list(texts), list(pysaiyanweboo.SCREEN_TEXT_KEYS), locale)
            for key, want in texts.items():
                self.assertEqual(pysaiyanweboo.screen_text(locale, key), want, (locale, key))

    def test_locales_fall_back_the_way_the_display_catalogue_does(self):
        text = pysaiyanweboo.screen_text
        self.assertEqual(text("jpn", "generic.backToHub"), "ハブに戻る")
        for raw, want in (("ja", "jpn"), ("JA", "jpn"), (" jpn ", "jpn"), ("\u3000ara\u3000", "ara"), ("in", "ind"), ("id", "ind"), ("zh", "zho"), ("zz", "eng"), ("", "eng"), (None, "eng"), (5, "eng"),
                          ("ja-JP", "eng"), ("ＪＰＮ", "eng"), ("\u200bjpn", "eng"), ("\ufeffjpn", "jpn"), ("\u0085eng\u0085", "eng")):
            self.assertEqual(pysaiyanweboo.screen_locale(raw), want, raw)
        self.assertEqual(text("jpn", "no.such.key"), "no.such.key", "a key that is not in the catalogue is its own text")
        self.assertEqual(text("jpn", "no.such.key", (("x", 1),)), "no.such.key")
        template = text("eng", "patternTemplate.listItem")
        self.assertIn("{title}", template)
        self.assertIn("{n}", template)
        self.assertEqual(text("eng", "patternTemplate.listItem", (("title", "T"), ("n", 3))), template.replace("{title}", "T").replace("{n}", "3"))
        self.assertEqual(text("eng", "patternTemplate.listItem", (("title", "{n}"), ("n", 3))), template.replace("{title}", "{n}").replace("{n}", "3"), "the arguments are replaced one after the other")
        self.assertEqual(text("eng", "patternTemplate.listItem", (("title", None), ("n", 3))), template.replace("{title}", "").replace("{n}", "3"), "null reads as nothing")

    def test_the_route_table_is_the_originals(self):
        routes = NUMBERED_ROUTES["routes"]
        self.assertEqual(len(routes), 198)
        for number in range(1, 199):
            route = pysaiyanweboo.screen_route(number)
            self.assertEqual(route["widget"], routes[f"{number:03d}"], number)
            self.assertEqual(route["kind"] == "generic", route["widget"] == NUMBERED_ROUTES["generic_widget"])
        self.assertEqual(sorted({r["kind"] for r in map(pysaiyanweboo.screen_route, range(1, 199))}), ["conversion", "dedicated", "generic", "interactive", "parallel", "validation"])
        for number in (0, 199, -1, True, 1.5, "1", None):
            with self.assertRaises(ValueError, msg=repr(number)):
                pysaiyanweboo.screen_route(number)

    def test_198_screens_are_distributed_across_11_templates_in_blocks_of_18(self):
        counts: dict[str, int] = {}
        for number in range(1, 199):
            counts[pysaiyanweboo.screen_template(number)] = counts.get(pysaiyanweboo.screen_template(number), 0) + 1
            self.assertEqual(pysaiyanweboo.screen_template(number), pysaiyanweboo.SCREEN_TEMPLATES[(number - 1) // 18])
        self.assertEqual(counts, {name: 18 for name in pysaiyanweboo.SCREEN_TEMPLATES})
        self.assertEqual(len(counts), 11)
        for name in pysaiyanweboo.SCREEN_TEMPLATES:
            self.assertEqual(pysaiyanweboo.screen_template(1, name), name)
        for bad in ("nope", "LIST", "Grid"):
            self.assertEqual(pysaiyanweboo.screen_template(100, bad), "list", "an unknown template name falls back to a list")
        self.assertEqual({pysaiyanweboo.screen_template(100, None), pysaiyanweboo.screen_template(100, ""), pysaiyanweboo.screen_template(100)}, {"bottomNavigation"}, "no override means the block")

    def test_a_screen_without_a_detail_shows_translated_back_text_and_the_four_pattern_chips(self):
        view = pysaiyanweboo.screen_view(3, "jpn")
        self.assertEqual(view["back"], "ハブに戻る")
        self.assertEqual([chip["text"] for chip in view["chips"]], ["ナビゲーション: BasicReplace", "API: HttpPut", "テーマ: " + view["chips"][2]["text"].split(": ", 1)[1], "データ: " + view["chips"][3]["text"].split(": ", 1)[1]])
        self.assertEqual(view["chips"][0]["avatar"], "ナ")
        eng = pysaiyanweboo.screen_view(3, "eng")
        self.assertEqual(eng["chips"][0]["text"], "Navigation: BasicReplace")
        self.assertEqual((eng["lang"], eng["dir"], view["lang"]), ("en", "ltr", "ja"))
        self.assertEqual(pysaiyanweboo.screen_view(3, "ara")["dir"], "rtl")
        self.assertEqual([pysaiyanweboo.screen_view(3, code)["dir"] for code in pysaiyanweboo.SCREEN_LOCALES].count("rtl"), 1)
        self.assertIsNone(view["tabs"])

    def test_a_screen_with_a_detail_has_translated_tabs_and_use_case_headers(self):
        view = pysaiyanweboo.screen_view(37, "jpn")
        self.assertEqual([tab["label"] for tab in view["tabs"]], [pysaiyanweboo.screen_text("jpn", "generic.tabUseCase"), pysaiyanweboo.screen_text("jpn", "generic.tabUiSample")])
        self.assertEqual([section["heading"] for section in view["useCase"]["sections"]], [pysaiyanweboo.screen_text("jpn", f"generic.section{name}") for name in ("Purpose", "When", "Points", "Pitfall", "Snippet")])
        self.assertEqual(view["chips"], [])
        self.assertEqual(len(view["useCase"]["chips"]), 4)
        detail = SCREENS_ASSET[36]["detail"]
        self.assertEqual([s.get("text") or s.get("points") or s.get("code") for s in view["useCase"]["sections"]], [detail["purpose"], detail["when"], detail["points"], detail["pitfall"], detail["snippet"]])
        self.assertEqual(view["tab"], "usecase")
        shown = pysaiyanweboo.screen_view(37, "eng", pysaiyanweboo.screen_step(37, None, {"type": "tab", "tab": "ui"}))
        self.assertEqual((shown["tab"], shown["body"]["template"]), ("ui", "form"))

    def test_the_hub_lists_198_and_searches_like_the_catalogue_search(self):
        hub = pysaiyanweboo.screen_hub("eng")
        self.assertEqual((hub["count"], len(hub["items"]), hub["mode"], hub["empty"]), ("198 / 198", 198, "grid", None))
        self.assertEqual(hub["title"], pysaiyanweboo.screen_text("eng", "hub.title"))
        self.assertEqual(hub["tooltips"], {"api": pysaiyanweboo.screen_text("eng", "mockApi.title"), "mcp": pysaiyanweboo.screen_text("eng", "mcp.title"), "list": pysaiyanweboo.screen_text("eng", "hub.listViewTooltip"),
                                           "grid": pysaiyanweboo.screen_text("eng", "hub.gridViewTooltip")})
        self.assertEqual(pysaiyanweboo.screen_hub("jpn", "", "list")["tooltips"]["list"], "リスト表示")
        found = pysaiyanweboo.screen_hub("eng", "Transformed Result List")
        self.assertEqual(([item["id"] for item in found["items"]], found["count"]), ([5], "1 / 198"))
        nothing = pysaiyanweboo.screen_hub("jpn", "このような画面はありません")
        self.assertEqual((nothing["items"], nothing["count"], nothing["empty"]), ([], "0 / 198", pysaiyanweboo.screen_text("jpn", "hub.empty")))
        self.assertEqual([item["id"] for item in pysaiyanweboo.screen_hub("eng", "  SCREEN7  ")["items"]], [7, *range(70, 80)], "trimmed, case-insensitive, and the order of the source")
        self.assertEqual([item["id"] for item in pysaiyanweboo.screen_hub("eng", "\u3000screen198\u3000")["items"]], [198])
        self.assertEqual(len(pysaiyanweboo.screen_hub("eng", "navigation")["items"]), len(pysaiyanweboo.screen_search(pysaiyanweboo.screens_catalogue(), "NAVIGATION")))
        for bad in ("flat", "", None):
            with self.assertRaises(ValueError):
                pysaiyanweboo.screen_hub("eng", "", bad)
        with self.assertRaises(ValueError):
            pysaiyanweboo.screen_hub("eng", "x" * 10001)
        self.assertEqual(pysaiyanweboo.screen_hub("eng", "x" * 10000)["count"], "0 / 198")

    def test_screen_6_is_the_catalogue_search_and_keeps_its_state(self):
        view = pysaiyanweboo.screen_view(6, "eng")
        self.assertEqual((view["body"]["template"], view["body"]["count"], view["body"]["clear"]), ("catalog", "198 / 198", None))
        state = pysaiyanweboo.screen_step(6, None, {"type": "input", "value": "Transformed Result List"})
        searched = pysaiyanweboo.screen_view(6, "eng", state)["body"]
        self.assertEqual(([item["id"] for item in searched["items"]], searched["count"], searched["clear"]), ([5], "1 / 198", pysaiyanweboo.screen_text("eng", "clipboardWorkbench.clear")))
        self.assertEqual(searched["items"][0]["heading"], "Screen 5 · " + SCREENS_ASSET[4]["useCaseJa"])
        japanese = pysaiyanweboo.screen_step(6, state, {"type": "input", "value": "存在しない検索語"})
        empty = pysaiyanweboo.screen_view(6, "jpn", japanese)["body"]
        self.assertEqual((empty["items"], empty["count"], empty["empty"]), ([], "0 / 198", pysaiyanweboo.screen_text("jpn", "hub.empty")))
        cleared = pysaiyanweboo.screen_step(6, japanese, {"type": "clear"})
        self.assertEqual((cleared["query"], pysaiyanweboo.screen_view(6, "jpn", cleared)["body"]["count"]), ("", "198 / 198"))
        self.assertEqual(pysaiyanweboo.screen_view(6, "eng")["tabs"], None, "screen 6 never shows the detail tabs")

    def test_each_template_shows_what_the_original_template_shows(self):
        pick = {name: 1 + 18 * i for i, name in enumerate(pysaiyanweboo.SCREEN_TEMPLATES)}
        pick["list"] = 2
        bodies = {name: pysaiyanweboo.screen_view(number, "eng")["body"] for name, number in pick.items()}
        self.assertEqual(len(bodies["list"]["items"]), 6)
        self.assertEqual(bodies["list"]["items"][2], {"avatar": "3", "title": pysaiyanweboo.screen_text("eng", "patternTemplate.listItem", (("title", SCREENS_ASSET[1]["title"]), ("n", 3))), "subtitle": SCREENS_ASSET[1]["description"]})
        self.assertEqual((bodies["detail"]["heading"], bodies["detail"]["description"]), (SCREENS_ASSET[18]["title"], SCREENS_ASSET[18]["description"]))
        self.assertEqual(bodies["detail"]["screenId"], pysaiyanweboo.screen_text("eng", "patternTemplate.screenIdLabel", (("screenDataId", 19),)))
        self.assertEqual((bodies["form"]["value"], bodies["form"]["snackbar"]), ("", None))
        self.assertEqual(bodies["search"]["result"]["title"], pysaiyanweboo.screen_text("eng", "patternTemplate.typeToFilter"))
        self.assertEqual((len(bodies["tabs"]["tabs"]), bodies["tabs"]["selected"], bodies["tabs"]["panels"][1]), (3, 0, {"icon": "code"}))
        self.assertEqual(bodies["bottomNavigation"]["destination"], pysaiyanweboo.screen_text("eng", "patternTemplate.destination", (("n", 1), ("title", SCREENS_ASSET[90]["title"]))))
        self.assertEqual(len(bodies["drawer"]["items"]), 3)
        self.assertEqual((bodies["dialog"]["dialog"], len(bodies["grid"]["cards"]), bodies["grid"]["cards"][7]), (None, 8, SCREENS_ASSET[144]["title"] + "\n#8"))
        self.assertEqual((bodies["asyncState"]["loading"], bodies["settings"]["enabled"]), (False, True))

    def test_the_templates_react_to_their_own_events(self):
        step, view = pysaiyanweboo.screen_step, pysaiyanweboo.screen_view
        state = step(38, None, {"type": "input", "value": "hello"})
        state = step(38, state, {"type": "submit"})
        self.assertEqual(view(38, "eng", state)["body"]["snackbar"], pysaiyanweboo.screen_text("eng", "patternTemplate.submitted", (("value", "hello"),)))
        state = step(38, state, {"type": "input", "value": "edited"})
        self.assertEqual(view(38, "eng", state)["body"]["snackbar"], pysaiyanweboo.screen_text("eng", "patternTemplate.submitted", (("value", "hello"),)), "a submitted value stays until the next submit")
        state = step(56, None, {"type": "input", "value": "abc"})
        self.assertEqual(view(56, "eng", state)["body"]["result"]["title"], pysaiyanweboo.screen_text("eng", "patternTemplate.resultFor", (("query", "abc"),)))
        state = step(74, None, {"type": "select", "index": 2})
        self.assertEqual((view(74, "eng", state)["body"]["selected"], view(74, "eng", state)["body"]["panels"][2]), (2, {"text": SCREENS_ASSET[73]["description"]}))
        state = step(92, None, {"type": "select", "index": 1})
        self.assertIn("2", view(92, "eng", state)["body"]["destination"])
        state = step(130, None, {"type": "open"})
        self.assertEqual(view(130, "eng", state)["body"]["dialog"]["content"], SCREENS_ASSET[129]["description"])
        self.assertIsNone(view(130, "eng", step(130, state, {"type": "close"}))["body"]["dialog"])
        state = step(184, None, {"type": "toggle", "value": False})
        self.assertFalse(view(184, "eng", state)["body"]["enabled"])

    def test_the_async_template_ends_500_milliseconds_after_it_starts(self):
        step = pysaiyanweboo.screen_step
        state = step(164, None, {"type": "start"})
        self.assertEqual((state["loading"], state["elapsed"]), (True, 0))
        state = step(164, state, {"type": "tick", "ms": 499})
        self.assertEqual((state["loading"], state["elapsed"]), (True, 499))
        again = step(164, state, {"type": "start"})
        self.assertEqual((again["loading"], again["elapsed"]), (True, 499), "starting while loading changes nothing")
        state = step(164, state, {"type": "tick", "ms": 1})
        self.assertEqual((state["loading"], state["elapsed"]), (False, 0))
        self.assertEqual(step(164, state, {"type": "tick", "ms": 60000}), state, "a tick with nothing loading changes nothing")

    def test_events_a_template_does_not_have_are_refused(self):
        for number, event, message in ((1, {"type": "submit"}, "submit is not available on screen 1"), (38, {"type": "select", "index": 0}, "select is not available on screen 38"),
                                       (3, {"type": "tab", "tab": "ui"}, "tab is not available on screen 3"), (1, {"type": "clear"}, "clear is not available on screen 1"),
                                       (6, {"type": "submit"}, "submit is not available on screen 6"), (6, {"type": "select", "index": 0}, "select is not available on screen 6"),
                                       (38, {"type": "zoom"}, "unknown event: 'zoom'"), (38, {"type": "input", "value": 5}, "value must be text of at most 10000 characters"),
                                       (38, {"type": "input", "value": "x" * 10001}, "value must be text of at most 10000 characters"), (74, {"type": "select", "index": 3}, "index must be 0..2"),
                                       (74, {"type": "select", "index": True}, "index must be 0..2"), (164, {"type": "tick", "ms": 60001}, "ms must be 0..60000"), (184, {"type": "toggle", "value": 1}, "value must be true or false"),
                                       (37, {"type": "tab", "tab": "x"}, "tab must be usecase or ui"), (38, {"type": "submit", "extra": 1}, "unknown event keys"), (38, "submit", "event must be an object with a type"),
                                       (38, {"type": 5}, "event must be an object with a type")):
            with self.subTest(number=number, event=event):
                with self.assertRaises(ValueError) as caught:
                    pysaiyanweboo.screen_step(number, None, event)
                self.assertEqual(str(caught.exception), message)
        self.assertEqual(pysaiyanweboo.screen_step(38, None, {"type": "input", "value": "x" * 10000})["value"], "x" * 10000)
        for state in ({"tab": "x"}, {"unknown": 1}, {"index": 3}, {"elapsed": 501}, {"loading": 1}, {"submitted": 5}, "state", []):
            with self.subTest(state=state), self.assertRaises(ValueError):
                pysaiyanweboo.screen_view(38, "eng", state)

    def test_every_screen_opens_in_every_language(self):
        for number in range(1, 199):
            route = pysaiyanweboo.screen_route(number)
            for locale in pysaiyanweboo.SCREEN_LOCALES:
                if route["kind"] == "generic":
                    view = pysaiyanweboo.screen_view(number, locale)
                    self.assertEqual((view["screen"], view["locale"], view["dir"]), (number, locale, "rtl" if locale == "ara" else "ltr"))
                    self.assertTrue(view["title"] and view["headline"] and view["subline"])
                elif route["kind"] in ("validation", "conversion"):
                    self.assertEqual(pysaiyanweboo.screen_links_view(number, locale)["screen"], number)

    def test_the_source_link_screens_name_their_pattern_and_pin_the_audited_commit(self):
        view = pysaiyanweboo.screen_links_view(91)
        self.assertEqual((view["title"], view["family"], view["page"], view["widget"]), ("Pattern 091: ValidationBasic", "validate", "patterns.html", "ValidationPatternLinks"))
        self.assertEqual([link["label"] for link in view["links"]], ["Python実装", "Pythonテスト", "ローカル入力画面", "利用方法・制約"])
        self.assertTrue(all(link["url"] == pysaiyanweboo.SCREEN_SOURCE_BASE + link["path"] for link in view["links"]))
        self.assertRegex(pysaiyanweboo.SCREEN_SOURCE_BASE, r"^https://github\.com/myon-bioinformatics/flutter_navigation_basic/blob/[0-9a-f]{40}/$")
        self.assertEqual(pysaiyanweboo.screen_links_view(110)["title"], "Pattern 110: DataMasking")
        self.assertEqual(pysaiyanweboo.screen_links_view(103)["family"], "convert")
        self.assertEqual([pysaiyanweboo.screen_links_view(n)["title"].split(": ")[1] for n in range(91, 100)], list(pysaiyanweboo.SCREEN_VALIDATION_NAMES))
        for number in (1, 5, 106, 136, 171):
            with self.assertRaises(ValueError):
                pysaiyanweboo.screen_links_view(number)

    def test_the_family_takes_requests_the_way_the_other_families_do(self):
        result = self.go("screen", {"operation": "view", "screen": 38, "locale": "jpn", "events": [{"type": "input", "value": "x"}, {"type": "submit"}]})
        self.assertEqual((result["schema"], result["operation"], result["state"]["submitted"], result["result"]["locale"]), ("screens/1", "view", "x", "jpn"))
        self.assertEqual(self.go("screen", {"operation": "search", "query": "Transformed Result List"})["result"], [5])
        self.assertEqual(self.go("screen", {"operation": "route", "screen": 171.0})["result"]["widget"], "InteractivePatternExample")
        self.assertEqual(self.go("screen", {"operation": "text", "key": "hub.empty", "locale": "ja"})["result"], pysaiyanweboo.screen_text("jpn", "hub.empty"))
        self.assertEqual(self.go("screen", {"operation": "text", "key": "patternTemplate.listItem", "arguments": [["title", "T"], ["n", 2.0]]})["result"],
                         pysaiyanweboo.screen_text("eng", "patternTemplate.listItem", (("title", "T"), ("n", 2))))
        self.assertEqual(self.go("screen", {"operation": "text", "key": "x", "arguments": [["a", 2 ** 53]]})["result"], "x")
        for request, message in (([], "request object"), ({}, "operation must be view, hub, search, text, route or links"), ({"operation": []}, "operation must be view, hub, search, text, route or links"),
                                 ({"operation": "view"}, "screen must be an integer 1..198"), ({"operation": "view", "screen": 0}, "screen must be an integer 1..198"),
                                 ({"operation": "view", "screen": True}, "screen must be an integer 1..198"), ({"operation": "hub", "screen": 1}, "unknown request keys"),
                                 ({"operation": "view", "screen": 1, "events": "x"}, "events must be an array of at most 1000"), ({"operation": "view", "screen": 1, "events": [{}] * 1001}, "events must be an array of at most 1000"),
                                 ({"operation": "search", "query": 5}, "query must be text of at most 10000 characters"), ({"operation": "text", "key": 5}, "key must be text"),
                                 ({"operation": "text", "key": "x", "arguments": [["a", 2 ** 53 + 2]]}, "arguments must be [name, value] pairs"),
                                 ({"operation": "text", "key": "x", "arguments": [["a", True]]}, "arguments must be [name, value] pairs"), ({"operation": "text", "key": "x", "arguments": [["a", 0.5]]}, "arguments must be [name, value] pairs"),
                                 ({"operation": "links", "screen": 1}, "screen 1 is not a source-links screen")):
            with self.subTest(request=request):
                self.refused(request, message)
        self.assertEqual(self.go("screen", pysaiyanweboo.pattern_parse('{"operation": "route", "screen": 5.0}'))["result"]["widget"], "Screen5Page")


class NativeTests(unittest.TestCase):
    """The native examples (patterns 136-137, 151-175, 183-184). The expected texts and transitions are the ones the original's widget tests assert."""

    go = staticmethod(pysaiyanweboo.pattern_run)

    def run_actions(self, number, actions):
        return self.go("native", {"pattern": number, "actions": actions})

    def refused(self, request, message):
        with self.assertRaises(ValueError) as caught:
            self.go("native", request)
        self.assertEqual(str(caught.exception), message)

    def test_the_catalogue_names_the_27_native_patterns(self):
        self.assertEqual(len(pysaiyanweboo.NATIVE_NUMBERS), 27)
        self.assertEqual(set(pysaiyanweboo.NATIVE_NUMBERS), set(pysaiyanweboo.PATTERN_NATIVE) | set(pysaiyanweboo.PATTERN_GESTURES))
        self.assertEqual({pysaiyanweboo.pattern_family(n) for n in pysaiyanweboo.NATIVE_NUMBERS}, {"native"})
        self.assertEqual({pysaiyanweboo.pattern_owner(n) for n in pysaiyanweboo.NATIVE_NUMBERS}, {"flutter_native"})
        self.assertEqual([n for n in range(1, 199) if pysaiyanweboo.pattern_family(n) == "native"], list(pysaiyanweboo.NATIVE_NUMBERS))

    def test_the_six_getx_patterns_run_without_a_fake_getx_and_count_up_and_reset(self):
        titles = {151: "GetxState", 152: "GetxObservable", 153: "GetxController", 154: "GetxBinding", 155: "GetxWorker", 156: "GetxService"}
        for number, name in titles.items():
            with self.subTest(number):
                first = self.run_actions(number, [])
                self.assertEqual(first["view"]["title"], f"Pattern {number}: {name}")
                self.assertIn("カウント: 0", first["view"]["lines"])
                self.assertTrue(any("GetXを使用しないFlutter標準" in line for line in first["view"]["lines"]))
                self.assertEqual([button["label"] for button in first["view"]["buttons"]], ["加算", "リセット"], "no 実行 button")
                self.assertIn("カウント: 1", self.run_actions(number, ["increment"])["view"]["lines"])
                self.assertIn("カウント: 0", self.run_actions(number, ["increment", "reset"])["view"]["lines"])

    def test_notifiers_count_up_and_reset(self):
        for number, name in ((158, "ChangeNotifier"), (159, "ValueNotifier"), (162, "StateNotifier"), (163, "Bloc"), (166, "MVC"), (167, "MVVM"), (168, "MVP"), (169, "CleanArch")):
            with self.subTest(number):
                view = self.run_actions(number, [])["view"]
                self.assertTrue(any(name in line for line in [view["title"], *view["lines"]]), name)
                self.assertIn("カウント: 0", view["lines"])
                self.assertIn("カウント: 1", self.run_actions(number, ["increment"])["view"]["lines"])
                self.assertIn("カウント: 0", self.run_actions(number, ["increment", "reset"])["view"]["lines"])

    def test_a_value_notifier_does_not_notify_for_a_value_it_already_has_and_the_others_do(self):
        notified = lambda number, actions: self.run_actions(number, actions)["state"]["notifications"]
        for number in (159, 162, 167):
            self.assertEqual(notified(number, ["reset"]), 0, number)
            self.assertEqual(notified(number, ["increment", "reset", "reset"]), 2, number)
        for number in (158, 163, 166, 168, 169):
            self.assertEqual(notified(number, ["reset"]), 1, number)
            self.assertEqual(notified(number, ["increment", "reset", "reset"]), 3, number)

    def test_two_values_stay_independent_and_a_model_rebuilds_only_the_changed_side(self):
        for number in (157, 160, 161, 170):
            with self.subTest(number):
                view = self.run_actions(number, [])["view"]
                self.assertIn("left: 0", view["lines"])
                self.assertIn("right: 0", view["lines"])
                self.assertEqual([button["label"] for button in view["buttons"]], ["左を加算", "右を加算"])
                one = self.run_actions(number, ["left"])
                self.assertEqual((one["state"]["left"], one["state"]["right"]), (1, 0))
                both = self.run_actions(number, ["left", "right"])
                self.assertEqual((both["state"]["left"], both["state"]["right"]), (1, 1))
        for number in (157, 160):
            self.assertEqual(self.run_actions(number, ["left"])["state"]["rebuilds"], {"left": 1, "right": 1}, "a scope rebuilds every dependent")
        for number in (161, 170):
            self.assertEqual(self.run_actions(number, ["left", "left", "right"])["state"]["rebuilds"], {"left": 2, "right": 1}, "a model rebuilds only the aspect that changed")

    def test_the_sum_of_squares_of_pattern_136_and_137(self):
        for number, worker, fallback in ((136, "Web Worker（別スレッドで実行）", "同期フォールバック（Worker並列実行なし）"), (137, "compute（Web Worker）", "compute（同期フォールバック・別スレッド保証なし）")):
            answer = self.go("native", {"pattern": number})
            self.assertEqual((answer["state"]["result"], answer["state"]["status"], answer["view"]["title"]), (55, f"{worker}: 55", f"Pattern {number}"))
            self.assertEqual(self.go("native", {"pattern": number, "engine": "fallback"})["state"]["status"], f"{fallback}: 55")
        self.assertEqual(self.go("native", {"pattern": 136, "values": []})["state"]["result"], 0)
        self.assertEqual(self.go("native", {"pattern": 136, "values": [-3, 4]})["state"]["result"], 25)
        self.assertEqual(self.go("native", {"pattern": 136, "values": [94906265]})["state"]["result"], 94906265 ** 2)
        self.assertEqual(self.go("native", {"pattern": 136, "values": [2.0, 3]})["state"]["result"], 13, "an integral number written 2.0 reads as 2")
        self.refused({"pattern": 136, "values": [94906266]}, "the sum of squares must not exceed 2**53")
        self.refused({"pattern": 136, "values": [0.5]}, "values must be an array of at most 4096 integers")
        self.refused({"pattern": 136, "values": [1] * 4097}, "values must be an array of at most 4096 integers")
        self.refused({"pattern": 136, "engine": "gpu"}, "engine must be worker or fallback")
        self.refused({"pattern": 136, "actions": []}, "unknown request keys")

    def test_a_list_reorders_the_way_flutter_reports_the_new_index(self):
        reorder = lambda old, new: self.run_actions(171, [{"type": "reorder", "old": old, "new": new}])["state"]["items"]
        self.assertEqual(reorder(0, 3), ["B", "C", "A"], "dragged past the end")
        self.assertEqual(reorder(0, 1), ["A", "B", "C"], "dropped on its own place")
        self.assertEqual(reorder(0, 0), ["A", "B", "C"])
        self.assertEqual(reorder(0, 2), ["B", "A", "C"])
        self.assertEqual(reorder(2, 0), ["C", "A", "B"])
        self.assertEqual(reorder(1, 3), ["A", "C", "B"])
        self.assertEqual(reorder(2, 3), ["A", "B", "C"])
        for number in (172, 184):
            self.assertEqual(self.run_actions(number, [{"type": "reorder", "old": 0, "new": 3}])["view"]["lines"][-1], "順序: B, C, A")
        self.refused({"pattern": 171, "actions": [{"type": "reorder", "old": 3, "new": 0}]}, "old must be 0..n-1 and new 0..n")
        self.refused({"pattern": 171, "actions": [{"type": "reorder", "old": 0, "new": 4}]}, "old must be 0..n-1 and new 0..n")
        self.refused({"pattern": 171, "actions": [{"type": "swap", "a": "A", "b": "B"}]}, "swap is not available in pattern 171")

    def test_pattern_173_keeps_each_item_through_consecutive_swaps(self):
        swap = lambda a, b: {"type": "swap", "a": a, "b": b}
        self.assertEqual(self.run_actions(173, [swap("A", "B")])["state"]["items"], ["B", "A", "C"])
        self.assertEqual(self.run_actions(173, [swap("A", "B"), swap("A", "C")])["state"]["items"], ["B", "C", "A"], "the second swap follows the item, not the old slot")
        self.assertEqual(self.run_actions(173, [swap("A", "A")])["state"]["items"], ["A", "B", "C"])
        self.assertEqual(self.run_actions(173, [swap("A", "Z")])["state"]["items"], ["A", "B", "C"])
        self.assertEqual(self.run_actions(173, [swap("A", "B"), swap("B", "A")])["state"]["items"], ["A", "B", "C"])
        self.assertIn("順序: B, A, C", self.run_actions(173, [swap("A", "B")])["view"]["lines"])

    def test_pattern_174_inserts_new_items_at_the_top_and_175_removes_the_first(self):
        self.assertEqual(self.run_actions(174, [{"type": "insert"}])["view"]["lines"][-1], "順序: N1, A, B, C")
        self.assertEqual(self.run_actions(174, [{"type": "insert"}, {"type": "insert"}])["state"]["items"], ["N2", "N1", "A", "B", "C"])
        self.assertEqual(self.run_actions(175, [{"type": "remove"}])["view"]["lines"][-1], "順序: B, C")
        gone = self.run_actions(175, [{"type": "remove"}] * 4)
        self.assertEqual((gone["state"]["items"], gone["view"]["buttons"][0]["enabled"]), ([], False), "removing from an empty list does nothing")
        self.assertEqual(self.run_actions(174, [])["view"]["buttons"], [{"label": "挿入", "action": "insert", "enabled": True}])

    def test_pattern_183_selects_and_deletes_the_selection(self):
        select = lambda item, value=True: {"type": "select", "item": item, "value": value}
        state = self.run_actions(183, [select("A")])
        self.assertIn("選択数: 1", state["view"]["lines"])
        self.assertEqual(state["view"]["buttons"], [{"label": "選択項目を削除", "action": "delete_selected", "enabled": True}])
        self.assertEqual(self.run_actions(183, [select("A"), {"type": "delete_selected"}])["view"]["lines"][1], "順序: B, C")
        self.assertEqual(self.run_actions(183, [select("A"), select("A")])["state"]["selected"], ["A"], "selecting twice selects once")
        self.assertEqual(self.run_actions(183, [select("A"), select("A", False)])["state"]["selected"], [])
        self.assertEqual(self.run_actions(183, [select("A", False)])["view"]["buttons"][0]["enabled"], False)
        self.assertEqual(self.run_actions(183, [select("C"), select("A"), {"type": "delete_selected"}, {"type": "delete_selected"}])["state"], {"items": ["B"], "selected": [], "inserted": 0})
        self.refused({"pattern": 183, "actions": [select("Z")]}, "item must be in the list and value true or false")
        self.refused({"pattern": 183, "actions": [{"type": "select", "item": "A", "value": 1}]}, "item must be in the list and value true or false")

    def test_refusals_name_what_is_wrong(self):
        self.refused([], "request object")
        self.refused({}, "pattern must be one of " + ", ".join(map(str, pysaiyanweboo.NATIVE_NUMBERS)))
        self.refused({"pattern": 164}, "pattern must be one of " + ", ".join(map(str, pysaiyanweboo.NATIVE_NUMBERS)))
        self.refused({"pattern": 171, "x": 1}, "unknown request keys")
        self.refused({"pattern": 171, "actions": "x"}, "actions must be an array of at most 1000")
        self.refused({"pattern": 171, "actions": [{"type": "insert"}] * 1001}, "actions must be an array of at most 1000")
        self.refused({"pattern": 159, "actions": ["left"]}, "action must be increment or reset")
        self.refused({"pattern": 170, "actions": ["increment"]}, "action must be left or right")
        self.refused({"pattern": 174, "actions": ["insert"]}, "action must be an object with a type")
        self.refused({"pattern": 174, "actions": [{"type": "insert", "x": 1}]}, "unknown action keys")
        self.assertEqual(len(self.run_actions(174, [{"type": "insert"}] * 1000)["state"]["items"]), 1003)
        self.assertEqual(self.run_actions(159, ["increment"] * 1000)["state"]["count"], 1000)


class ContractTests(unittest.TestCase):
    """``--pattern contract``: the verdicts of flutter_navigation_basic's own checks (metadata_contracts, header_contracts, gesture_paint), recorded by tools/contract_golden.py on seeded
    mutations of the screens asset, the screen texts, a header snapshot and synthetic screenshots, and the rules this port adds."""

    go = staticmethod(pysaiyanweboo.pattern_run)

    @staticmethod
    def apply(document, operations):
        document = json.loads(json.dumps(document))
        for operation in operations:
            if "drop" in operation:
                del document[operation["drop"]]
            elif "append_copy" in operation:
                document.append(json.loads(json.dumps(document[operation["append_copy"]])))
            elif "swap" in operation:
                i, j = operation["swap"]
                document[i], document[j] = document[j], document[i]
            else:
                target = document
                for step in operation["path"][:-1]:
                    target = target[step]
                if operation.get("delete"):
                    del target[operation["path"][-1]]
                else:
                    target[operation["path"][-1]] = json.loads(json.dumps(operation["set"]))
        return document

    @staticmethod
    def digest(document):
        return hashlib.sha256(json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

    def accepted(self, request):
        """What the original calls "valid": the family answers ok. A request it refuses (ValueError) is not valid either."""
        try:
            return self.go("contract", request)["ok"]
        except ValueError:
            return False

    def test_the_golden_names_its_source_and_has_every_kind_of_verdict(self):
        self.assertEqual(CONTRACT_GOLDEN["schema"], "pswb-contract-golden/1")
        self.assertRegex(CONTRACT_GOLDEN["source"]["commit"], r"^[0-9a-f]{40}$")
        for name in ("screens", "locales"):
            self.assertEqual({case["valid"] for case in CONTRACT_GOLDEN[name]}, {True, False}, name)
            self.assertGreaterEqual(len(CONTRACT_GOLDEN[name]), 250, name)
        self.assertEqual({case["valid"] for case in CONTRACT_GOLDEN["layout"]["cases"]}, {True, False})
        outcomes = {("error" if "error" in case["expected"] else "match" if case["expected"]["ok"] else "mismatch") for case in CONTRACT_GOLDEN["swap"]}
        self.assertEqual(outcomes, {"error", "match", "mismatch"})

    def test_the_screens_asset_is_the_catalogue_the_original_accepts(self):
        result = self.go("contract", {"operation": "screens", "screens": SCREENS_ASSET})
        self.assertEqual(result, {"operation": "screens", "ok": True, "failures": [], "truncated": 0, "count": 198})

    def test_screens_say_what_the_original_says_on_mutated_assets(self):
        for number, case in enumerate(CONTRACT_GOLDEN["screens"]):
            rows = self.apply(SCREENS_ASSET, case["mutation"])
            self.assertEqual(self.digest(rows), case["sha256"], number)
            with self.subTest(number=number, mutation=case["mutation"]):
                self.assertEqual(self.accepted({"operation": "screens", "screens": rows}), case["valid"])
        for case in CONTRACT_GOLDEN["screens"][::9]:
            text = json.dumps({"operation": "screens", "screens": self.apply(SCREENS_ASSET, case["mutation"])})
            try:
                answer = pysaiyanweboo.pattern_run("contract", pysaiyanweboo.pattern_parse(text))["ok"]
            except ValueError:
                answer = False
            self.assertEqual(answer, case["valid"], "the same through JSON text, as --pattern reads it")

    def test_locales_say_what_the_original_says_on_mutated_tables(self):
        base = {code: {**table, **{"common.x": "x", "home.x": "x", "coordinate.x": "x", "photoStudio.x": "x", "nowTimeline.x": "x", "urlParameters.case": "x {urlParamCaseId}"}}
                for code, table in SCREEN_TEXT_GOLDEN["locales"].items()}
        for number, case in enumerate(CONTRACT_GOLDEN["locales"]):
            table = self.apply(base, case["mutation"])
            self.assertEqual(self.digest(table), case["sha256"], number)
            with self.subTest(number=number, mutation=case["mutation"]):
                self.assertEqual(self.accepted({"operation": "locales", "locales": table}), case["valid"])

    @staticmethod
    def layout_request(snapshot):
        """The header snapshot of header_contracts as a generic layout request: the four header boxes sit inside the width and on one row, the secondary row below them."""
        header = ["shared-header-title", "shared-header-home", "shared-header-favorite", "shared-header-menu"]
        request = {"operation": "layout", "viewport": {"width": snapshot["viewport"]["width"], "height": 844}, "boxes": snapshot["boxes"], "within": header, "aligned": header}
        if snapshot["requiresSecondary"]:
            request["stacked"] = [{"name": "shared-header-secondary", "below": header, "min_height": 40}]
        return request

    def test_layout_says_what_the_original_says_on_mutated_snapshots(self):
        base = CONTRACT_GOLDEN["layout"]["snapshot"]
        for number, case in enumerate(CONTRACT_GOLDEN["layout"]["cases"]):
            snapshot = self.apply(base, case["mutation"])
            self.assertEqual(self.digest(snapshot), case["sha256"], number)
            try:
                request = self.layout_request(snapshot)
            except (KeyError, TypeError):
                self.assertFalse(case["valid"], (number, "a snapshot without its boxes or viewport is refused by the original too"))
                continue
            with self.subTest(number=number, mutation=case["mutation"]):
                self.assertEqual(self.accepted(request), case["valid"])

    def test_swap_says_what_the_original_says_on_synthetic_screenshots(self):
        modes = set()
        for number, case in enumerate(CONTRACT_GOLDEN["swap"]):
            request = {"operation": "swap", "before": case["before"], "after": case["after"], "geometry": case["geometry"]}
            expected = case["expected"]
            with self.subTest(number=number, mode=case["mode"]):
                if "error" in expected:
                    with self.assertRaises(ValueError) as caught:
                        self.go("contract", request)
                    if expected["error"]:
                        self.assertEqual(str(caught.exception), expected["error"])
                    continue
                result = self.go("contract", request)
                self.assertEqual((result["ok"], result["pixel_crops"], result["comparisons"]), (expected["ok"], expected["pixel_crops"], expected["comparisons"]))
                self.assertEqual(result["failures"], [] if expected["ok"] else [f"slot {i} does not show the other card" for i, c in enumerate(expected["comparisons"]) if c["differs"]])
                modes.add(case["mode"])
        self.assertTrue({"swap", "pixel", "alpha", "stale", "other"} <= modes)

    def test_rounding_of_card_edges_is_pythons_banker_rounding_as_in_the_original(self):
        # 2.5 + 8 = 10.5 rounds to 10 and 3.5 + 8 = 11.5 to 12: golden cases with half-pixel slots exist and pass above; here the crops themselves
        halves = [case for case in CONTRACT_GOLDEN["swap"] if "error" not in case["expected"] and any(slot["x"] % 1 == 0.5 for slot in case["geometry"]["slots"])]
        self.assertGreaterEqual(len(halves), 3)
        for case in halves:
            for slot, crop in zip(case["geometry"]["slots"], case["expected"]["pixel_crops"]):
                scale = case["geometry"]["device_scale_factor"]
                self.assertEqual(crop[0], round((slot["x"] + 8) * scale))

    # --- the rules this port adds or states plainly
    def test_failures_are_all_listed_and_capped_with_a_count_of_the_rest(self):
        rows = json.loads(json.dumps(SCREENS_ASSET))
        for row in rows[:60]:
            row["name"] = ""
        result = self.go("contract", {"operation": "screens", "screens": rows})
        self.assertEqual((result["ok"], len(result["failures"]), result["truncated"]), (False, 50, 10))
        self.assertEqual(result["failures"][0], "screen 1: name must be a non-empty string")
        self.assertEqual(self.go("contract", {"operation": "screens", "screens": rows[:2], "count": 2})["failures"], ["screen 1: name must be a non-empty string", "screen 2: name must be a non-empty string"])

    def test_a_smaller_catalogue_can_be_checked_with_count(self):
        good = self.go("contract", {"operation": "screens", "screens": SCREENS_ASSET[:20], "count": 20})
        self.assertEqual((good["ok"], good["count"]), (True, 20))
        wrong = self.go("contract", {"operation": "screens", "screens": SCREENS_ASSET[:20]})
        self.assertEqual(wrong["failures"][0], "expected 198 screens, found 20")
        for count in (0, 199, -1, 1.5, "2", True, None):
            with self.assertRaises(ValueError, msg=repr(count)):
                self.go("contract", {"operation": "screens", "screens": [], "count": count})

    def test_the_domain_name_and_emoji_are_checked_as_well(self):
        rows = json.loads(json.dumps(SCREENS_ASSET))
        rows[0]["domainJa"], rows[1]["domainEmoji"], rows[2]["emoji"] = "違う", "🙂", ""
        failures = self.go("contract", {"operation": "screens", "screens": rows})["failures"]
        self.assertIn("screen 1: domainJa is not 外部連携", failures)
        self.assertIn("screen 2: domainEmoji is not 🔐", failures)
        self.assertIn("screen 3: emoji must be a non-empty string", failures)

    def test_a_variation_selector_does_not_make_an_emoji_new(self):
        rows = json.loads(json.dumps(SCREENS_ASSET))
        rows[1]["emoji"] = rows[0]["emoji"].replace("️", "") + "️"
        self.assertIn("screen 2: duplicate emoji", self.go("contract", {"operation": "screens", "screens": rows})["failures"])
        rows[1]["emoji"] = rows[0]["emoji"].replace("️", "")
        self.assertIn("screen 2: duplicate emoji", self.go("contract", {"operation": "screens", "screens": rows})["failures"])

    def test_locale_placeholders_must_equal_englishs_for_every_key(self):
        locales = json.loads(json.dumps(SCREEN_TEXT_GOLDEN["locales"]))
        self.assertTrue(self.go("contract", {"operation": "locales", "locales": locales})["ok"])
        self.assertIn("{query}", locales["eng"]["patternTemplate.resultFor"])
        locales["fra"]["patternTemplate.resultFor"] = "Résultat"
        locales["deu"]["patternTemplate.submitted"] = locales["deu"]["patternTemplate.submitted"] + " {extra}"
        failures = self.go("contract", {"operation": "locales", "locales": locales})["failures"]
        self.assertEqual(failures, ["deu: patternTemplate.submitted has other placeholders than eng", "fra: patternTemplate.resultFor has other placeholders than eng"])

    def test_locale_failures_name_the_language_and_the_key(self):
        locales = json.loads(json.dumps(SCREEN_TEXT_GOLDEN["locales"]))
        del locales["swa"]
        locales["xx"] = {}
        locales["jpn"]["hub.title"] = "  "
        del locales["rus"]["hub.empty"]
        failures = self.go("contract", {"operation": "locales", "locales": locales})["failures"]
        self.assertEqual(failures[0], "locales: missing swa; unexpected 'xx'")
        self.assertIn("jpn: blank value for hub.title", failures)
        self.assertIn("rus: different keys; missing hub.empty", failures)
        self.assertTrue(any(line.startswith("xx: different keys; missing " + sorted(locales["eng"])[0]) for line in failures), failures)

    def test_layout_names_the_box_and_the_rule_and_keeps_the_originals_tolerances(self):
        header = ["title", "home", "menu"]
        base = {"operation": "layout", "viewport": {"width": 100, "height": 200}, "within": header, "aligned": header,
                "boxes": {"title": {"x": 0, "y": 0, "width": 40, "height": 40}, "home": {"x": 40, "y": 0, "width": 30, "height": 40}, "menu": {"x": 70, "y": 0, "width": 30, "height": 40},
                          "row": {"x": 0, "y": 40, "width": 100, "height": 40}},
                "stacked": [{"name": "row", "below": header}]}
        self.assertTrue(self.go("contract", base)["ok"])

        def with_box(name, **change):
            request = json.loads(json.dumps(base))
            request["boxes"][name].update(change)
            if name != "row":
                request["stacked"] = []                                    # the row below is judged on its own below
            return self.go("contract", request)["failures"]
        self.assertEqual(with_box("menu", x=71), [])                       # one pixel of slack at the right edge
        self.assertEqual(with_box("menu", x=72), ["menu: horizontal overflow"])
        self.assertEqual(with_box("title", x=-1), [])
        self.assertEqual(with_box("title", x=-1.5), ["title: horizontal overflow"])
        self.assertEqual(with_box("home", y=2), [])                        # centres two pixels apart
        self.assertEqual(with_box("home", y=2.5), ["home: outside common row"])
        self.assertEqual(with_box("home", width=0), ["home: empty bounds"])
        self.assertEqual(with_box("row", y=39), [])                        # one pixel into the row above
        self.assertEqual(with_box("row", y=38.5), ["row: overlaps the row above"])
        self.assertEqual(with_box("row", height=39), ["row: row too small"])
        self.assertEqual(with_box("row", y=0, height=10), ["row: overlaps the row above", "row: row too small"])

    def test_requests_that_are_not_measurements_are_refused_not_failed(self):
        bad = [None, [], "layout", {"operation": "nothing"}, {"operation": ["layout"]}, {"operation": "layout"}, {"operation": "layout", "viewport": {"width": 0, "height": 1}, "boxes": {}},
               {"operation": "layout", "viewport": {"width": 1, "height": 1}, "boxes": {"a": {"x": 0, "y": 0, "width": float("nan"), "height": 1}}, "within": ["a"]},
               {"operation": "layout", "viewport": {"width": 1, "height": 1}, "boxes": {"a": {"x": 0, "y": 0, "width": True, "height": 1}}, "within": ["a"]},
               {"operation": "layout", "viewport": {"width": 1, "height": 1}, "boxes": {}, "within": ["missing"]},
               {"operation": "layout", "viewport": {"width": 1, "height": 1}, "boxes": {}, "extra": 1},
               {"operation": "layout", "viewport": {"width": 1, "height": 1}, "boxes": {}, "stacked": [{"name": "missing"}]},
               {"operation": "locales"}, {"operation": "locales", "locales": []}, {"operation": "screens"}, {"operation": "screens", "screens": {}}, {"operation": "screens", "screens": [], "extra": 1},
               {"operation": "swap"}, {"operation": "swap", "before": 1, "after": "", "geometry": {}}, {"operation": "swap", "before": "AAAA", "after": "AAAA", "geometry": {}}]
        for request in bad:
            with self.subTest(request=request), self.assertRaises(ValueError):
                self.go("contract", request)
        with self.assertRaises(ValueError):
            self.go("contract", {"operation": "screens", "screens": [{}] * (pysaiyanweboo.CONTRACT_MAX_ROWS + 1)})
        with self.assertRaises(ValueError):
            self.go("contract", {"operation": "layout", "viewport": {"width": 1, "height": 1}, "boxes": {str(i): {"x": 0, "y": 0, "width": 1, "height": 1} for i in range(pysaiyanweboo.CONTRACT_MAX_BOXES + 1)}})

    def test_the_row_and_box_caps_are_exactly_400_and_200(self):
        row = {}
        self.assertEqual(self.go("contract", {"operation": "screens", "screens": [row] * 400, "count": 198})["count"], 400)
        with self.assertRaises(ValueError):
            self.go("contract", {"operation": "screens", "screens": [row] * 401})
        box = {"x": 0, "y": 0, "width": 1, "height": 1}
        ok = {"operation": "layout", "viewport": {"width": 10, "height": 10}, "boxes": {str(i): box for i in range(200)}}
        self.assertTrue(self.go("contract", ok)["ok"])
        with self.assertRaises(ValueError):
            self.go("contract", {**ok, "boxes": {str(i): box for i in range(201)}})
        with self.assertRaises(ValueError):
            self.go("contract", {**ok, "within": [str(i % 200) for i in range(201)]})

    def test_a_small_bad_catalogue_gets_exactly_the_failures_it_deserves(self):
        rows = json.loads(json.dumps(SCREENS_ASSET[:3]))
        rows[1]["screenDataId"] = 1                      # a second screen 1
        rows[2]["screenDataId"] = 4                      # and a screen 4 in a catalogue of three
        failures = self.go("contract", {"operation": "screens", "screens": rows, "count": 3})["failures"]
        self.assertEqual(failures[0], "screen 1: duplicate id")
        self.assertIn("screen 4: id is outside 1..3", failures)
        self.assertEqual(failures[-1], "ids are not 1..3: missing [2, 3]")
        rows = json.loads(json.dumps(SCREENS_ASSET[:2]))
        rows[0]["screenDataId"] = 1.0
        rows[1]["screenDataId"] = "2"
        self.assertEqual(self.go("contract", {"operation": "screens", "screens": rows, "count": 2})["failures"][:2], ["row 0: screenDataId must be an integer", "row 1: screenDataId must be an integer"])
        rows = json.loads(json.dumps(SCREENS_ASSET[:2]))
        rows[0]["useCaseKey"] = "integrationx"           # starts with the domain, but not with "integration."
        rows[1]["useCaseKey"] = "auth"
        self.assertEqual(self.go("contract", {"operation": "screens", "screens": rows, "count": 2})["failures"],
                         ["screen 1: useCaseKey does not start with integration.", "screen 2: useCaseKey does not start with auth."])

    def test_an_empty_english_table_has_its_own_message(self):
        locales = {code: {} for code in pysaiyanweboo.SCREEN_BCP47}
        self.assertEqual(self.go("contract", {"operation": "locales", "locales": locales})["failures"], ["eng must be an object with at least one key"])

    def test_a_row_starts_below_the_lowest_edge_of_the_rows_above_and_min_height_is_not_negative(self):
        request = {"operation": "layout", "viewport": {"width": 100, "height": 100}, "boxes": {"a": {"x": 0, "y": 0, "width": 10, "height": 20}, "b": {"x": 10, "y": 0, "width": 10, "height": 40},
                                                                                       "c": {"x": 0, "y": 30, "width": 100, "height": 40}}, "stacked": [{"name": "c", "below": ["a", "b"]}]}
        self.assertEqual(self.go("contract", request)["failures"], ["c: overlaps the row above"])      # b reaches 40, not a's 20
        request["boxes"]["c"]["y"] = 39
        self.assertTrue(self.go("contract", request)["ok"])
        for minimum in (-1, -0.5, float("nan"), "40", True):
            with self.assertRaises(ValueError, msg=repr(minimum)):
                self.go("contract", {**request, "stacked": [{"name": "c", "below": ["a"], "min_height": minimum}]})
        self.assertTrue(self.go("contract", {**request, "stacked": [{"name": "c", "below": ["a"], "min_height": 0}]})["ok"])

    def test_the_edges_of_the_card_crops_and_the_card_size_are_exact(self):
        width, height = 60, 40
        gray = bytes((250, 250, 250, 255)) * (width * height)

        def card(raster, left, color):
            for y in range(8, 32):
                raster[(y * width + left) * 4:(y * width + left + 12) * 4] = bytes(color) * 12
        before, after = bytearray(gray), bytearray(gray)
        card(before, 8, (10, 20, 30, 255)); card(before, 40, (200, 100, 50, 255)); card(after, 8, (200, 100, 50, 255)); card(after, 40, (10, 20, 30, 255))
        png = lambda raster: base64.b64encode(pysaiyanweboo.photo_png(width, height, bytes(raster))).decode()

        def swap(first, second):
            return {"operation": "swap", "before": png(before), "after": png(after), "geometry": {"device_scale_factor": 1, "viewport": {"width": width, "height": height}, "slots": [first, second]}}
        first = {"x": 0, "y": 0, "width": 28, "height": 40}                    # interior (8, 8)-(20, 32)
        second = {"x": 32, "y": 0, "width": 28, "height": 40}                  # interior (40, 8)-(52, 32): its right edge is 8 short of the PNG's
        self.assertTrue(self.go("contract", swap(first, second))["ok"])
        right = {"x": 32, "y": 0, "width": 36, "height": 40}                   # interior to x = 60, the PNG's last column: allowed
        self.assertEqual(self.go("contract", swap({**first, "width": 36}, right))["pixel_crops"][1], [40, 8, 60, 32])
        with self.assertRaisesRegex(ValueError, "card crop is outside the PNG"):
            self.go("contract", swap({**first, "width": 37}, {**right, "width": 37}))   # one column past
        with self.assertRaisesRegex(ValueError, "card crop is outside the PNG"):
            self.go("contract", swap({**first, "height": 49}, {**second, "height": 49}))  # one row past the bottom
        with self.assertRaisesRegex(ValueError, "card crop is outside the PNG"):
            self.go("contract", swap({**first, "x": -8.6}, second))                       # the crop would start at x = 0 - 1 (rounds to -1)
        with self.assertRaisesRegex(ValueError, "card interior is too small"):
            self.go("contract", swap({**first, "width": 16}, second))
        with self.assertRaisesRegex(ValueError, "card interior is too small"):
            self.go("contract", swap({**first, "height": 16}, second))
        with self.assertRaisesRegex(ValueError, "card crop is empty"):
            self.go("contract", swap({**first, "width": 16.4}, {**second, "width": 16.4}))   # wider than 16, yet both edges round to the same pixel

    def test_swap_accepts_a_data_uri_and_refuses_what_is_not_a_png(self):
        case = next(case for case in CONTRACT_GOLDEN["swap"] if case["expected"].get("ok"))
        uri = lambda data: "data:image/png;base64," + data
        request = {"operation": "swap", "before": uri(case["before"]), "after": uri(case["after"]), "geometry": case["geometry"]}
        self.assertTrue(self.go("contract", request)["ok"])
        with self.assertRaisesRegex(ValueError, "before must be a PNG"):
            self.go("contract", {**request, "before": base64.b64encode(b"\xff\xd8\xff" + b"0" * 20).decode()})
        interlaced = bytearray(base64.b64decode(case["before"]))
        interlaced[28] = 1
        with self.assertRaises(ValueError):
            self.go("contract", {**request, "before": base64.b64encode(bytes(interlaced)).decode()})
        for scale in (0, True, -1, None, "1"):
            with self.assertRaisesRegex(ValueError, "device scale", msg=repr(scale)):
                self.go("contract", {**request, "geometry": {**case["geometry"], "device_scale_factor": scale}})

    def test_the_family_is_python_only_and_its_example_passes(self):
        self.assertNotIn("contract", pysaiyanweboo.PATTERN_TWINS)
        self.assertIn("contract", pysaiyanweboo.PATTERN_RUNNERS)
        self.assertEqual(pysaiyanweboo.pattern_examples()["contract"]["result"], {"operation": "layout", "ok": True, "failures": [], "truncated": 0})

    def test_requests_are_not_changed_and_answers_are_plain_json(self):
        request = {"operation": "screens", "screens": json.loads(json.dumps(SCREENS_ASSET[:3])), "count": 3}
        before = json.dumps(request, sort_keys=True)
        answer = self.go("contract", request)
        self.assertEqual(json.dumps(request, sort_keys=True), before)
        self.assertEqual(json.loads(json.dumps(answer, allow_nan=False)), answer)

    def test_the_command_line_runs_it_on_stdin(self):
        request = json.dumps(pysaiyanweboo.PATTERN_EXAMPLES["contract"])
        done = pswb_cli("--pattern", "contract", python_options=(), stdin=request, timeout=60)
        self.assertEqual((done.returncode, json.loads(done.stdout)), (0, {"failures": [], "ok": True, "operation": "layout", "truncated": 0}))
        done = pswb_cli("--pattern", "contract", python_options=(), stdin='{"operation":"layout"}', timeout=60)
        self.assertEqual(done.returncode, 2)
        self.assertIn("⛔ invalid pattern request: viewport needs a positive width and height", done.stderr)


class PatternBridgeTests(unittest.TestCase):
    """``--pattern-serve``: the references over loopback HTTP. The checks of python/test_validation_http.py (Host, Origin, no wildcard CORS, media type, size, timeout) hold for every family."""

    def setUp(self):
        import http.client
        import threading
        self.http = http.client
        self.started = []

        def start(allow=()):
            server = pysaiyanweboo.pattern_bridge(0, allow)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.started.append((server, thread))
            return server
        self.start = start
        self.server = start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        for server, thread in self.started:
            server.shutdown()
            server.server_close()
            thread.join(5)

    def ask(self, method, path, body=None, headers=None, port=None, host=True):
        connection = self.http.HTTPConnection("127.0.0.1", port or self.port, timeout=15)
        merged = {"Host": f"127.0.0.1:{port or self.port}", **(headers or {})} if host else dict(headers or {})
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for name, value in merged.items():
            connection.putheader(name, value)
        if body is not None and "Content-Length" not in merged:
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders(body)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, {name.lower(): value for name, value in response.getheaders()}, data

    def post(self, family, body, **headers):
        payload = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        return self.ask("POST", pysaiyanweboo.PATTERN_BRIDGE_PREFIX + family, payload, {"Content-Type": "application/json", **headers})

    def test_it_binds_loopback_only_and_serves_the_patterns_page_with_its_marker(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        for path in ("/", "/patterns.html", "/?x=1"):
            status, headers, body = self.ask("GET", path)
            self.assertEqual((status, headers["content-type"]), (200, "text/html; charset=utf-8"), path)
            self.assertEqual(body.decode("utf-8"), pysaiyanweboo.component_document("patterns", bridge="/pattern/"))
        self.assertIn('data-patterns-bridge="/pattern/"', body.decode("utf-8"))
        self.assertNotIn("data-patterns-bridge", pysaiyanweboo.component_document("patterns"), "a page that is not served by the bridge has no way to reach it")
        self.assertEqual((headers["cache-control"], headers["x-content-type-options"], headers["referrer-policy"], headers["x-frame-options"]), ("no-store", "nosniff", "no-referrer", "DENY"))

    def test_the_marker_is_only_the_bridges_own_prefix(self):
        for bad in ("/pattern", "//evil.example/", "http://evil.example/pattern/", "", " "):
            with self.assertRaises(ValueError, msg=repr(bad)):
                pysaiyanweboo.patterns_html(bad)

    def test_every_family_answers_what_the_command_line_prints(self):
        for family in sorted(pysaiyanweboo.PATTERN_RUNNERS):
            request = pysaiyanweboo.PATTERN_EXAMPLES[family]
            status, headers, body = self.post(family, request)
            expected = json.dumps(pysaiyanweboo.pattern_run(family, request), ensure_ascii=False, sort_keys=True, allow_nan=False)
            self.assertEqual((status, body.decode("utf-8"), headers["content-type"], headers["cache-control"]), (200, expected, "application/json; charset=utf-8", "no-store"), family)

    def test_the_text_of_a_refusal_is_the_command_lines(self):
        cases = [("contract", {"operation": "layout"}), ("validate", {"operation": "nope"}), ("search", []), ("score", {"operation": "tfidf"}), ("query", None)]
        for family, request in cases:
            with self.assertRaises(ValueError) as caught:
                pysaiyanweboo.pattern_run(family, request)
            status, headers, body = self.post(family, request)
            self.assertEqual((status, json.loads(body)), (400, {"error": str(caught.exception)}), family)

    def test_not_json_is_400_and_nan_is_refused_as_on_the_command_line(self):
        for body in (b"", b"{", b"\xff\xfe", b"NaN", b'{"a": Infinity}', b"1e999", b"[" * 60000):
            status, _, data = self.post("search", body)
            self.assertEqual(status, 400, body[:20])
            self.assertIn("error", json.loads(data))

    def test_what_is_not_found_and_what_is_not_allowed(self):
        self.assertEqual(self.post("nothing", {})[0:1], (404,))
        self.assertEqual(json.loads(self.post("nothing", {})[2]), {"error": "unknown pattern family"})
        self.assertEqual(self.ask("POST", "/elsewhere", b"{}", {"Content-Type": "application/json"})[0], 404)
        self.assertEqual(self.ask("POST", "/pattern", b"{}", {"Content-Type": "application/json"})[0], 404)
        self.assertEqual(self.ask("GET", "/nothing")[0], 404)
        status, headers, data = self.ask("GET", "/pattern/")
        self.assertEqual((status, json.loads(data)), (200, {"families": sorted(pysaiyanweboo.PATTERN_RUNNERS), "browser": sorted(pysaiyanweboo.PATTERN_TWINS), "max_body": 65536}))
        for method in ("PUT", "PATCH", "DELETE", "HEAD"):
            status, headers, data = self.ask(method, "/pattern/search", b"{}" if method != "HEAD" else None)
            self.assertEqual((status, headers["allow"]), (405, "GET, POST, OPTIONS"), method)
            self.assertEqual(data, b"" if method == "HEAD" else json.dumps({"error": "method not allowed"}).encode(), method)

    def test_a_path_is_exact_apart_from_its_query(self):
        body = json.dumps(pysaiyanweboo.PATTERN_EXAMPLES["search"]).encode()
        headers = {"Content-Type": "application/json"}
        self.assertEqual(self.ask("POST", "/pattern/search?x=1", body, headers)[0], 200, "a query string is not part of the family")
        for path in ("/pattern/search/", "/pattern/Search", "/pattern/search%20", "/pattern//search", "/pattern/search/x", "/pattern/"):
            status, _, data = self.ask("POST", path, body, headers)
            self.assertEqual((status, json.loads(data)["error"] in ("not found", "unknown pattern family")), (404, True), path)
        for path, status in (("/pattern", 404), ("/pattern?x=1", 404), ("/patterns", 404), ("/patterns.html", 200), ("/patterns.html?x=1", 200), ("/pattern/", 200), ("/pattern/?x=1", 200), ("/pattern/search", 404)):
            self.assertEqual(self.ask("GET", path)[0], status, path)

    def test_the_family_list_answers_an_allowed_origin_and_only_it(self):
        server = self.start(["https://pages.example"])
        port = server.server_address[1]
        status, headers, data = self.ask("GET", "/pattern/", headers={"Origin": "https://pages.example"}, port=port)
        self.assertEqual((status, headers["access-control-allow-origin"], headers["vary"], json.loads(data)["families"]), (200, "https://pages.example", "Origin", sorted(pysaiyanweboo.PATTERN_RUNNERS)))
        self.assertEqual(self.ask("GET", "/pattern/", headers={"Origin": "https://other.example"}, port=port)[0], 403)
        status, headers, _ = self.ask("GET", "/pattern/", port=port)
        self.assertEqual((status, "access-control-allow-origin" in headers), (200, False))

    def test_the_media_type_and_the_length_are_checked_before_the_body_is_read(self):
        ok = json.dumps(pysaiyanweboo.PATTERN_EXAMPLES["search"]).encode()
        for headers in ({}, {"Content-Type": "text/plain"}, {"Content-Type": "application/x-www-form-urlencoded"}, {"Content-Type": "application/jsonp"}, {"Content-Type": "text/json"}):
            self.assertEqual(self.ask("POST", "/pattern/search", ok, headers)[0], 415, headers)
        for headers in ({"Content-Type": "application/json"}, {"Content-Type": "application/json; charset=utf-8"}, {"Content-Type": "Application/JSON"}):
            self.assertEqual(self.ask("POST", "/pattern/search", ok, headers)[0], 200, headers)
        no_length = self.ask("POST", "/pattern/search", None, {"Content-Type": "application/json"})
        self.assertEqual((no_length[0], json.loads(no_length[2])), (411, {"error": "a Content-Length is required"}))
        chunked = self.ask("POST", "/pattern/search", None, {"Content-Type": "application/json", "Transfer-Encoding": "chunked", "Content-Length": "2"})
        self.assertEqual(chunked[0], 411)
        for bad in ("abc", "-1", "0", "1e3", "+5", " ", "\xb2", "1\xb2", "9" * 30):
            self.assertEqual(self.ask("POST", "/pattern/search", b"{}", {"Content-Type": "application/json", "Content-Length": bad})[0], 400, bad)
        zero = self.ask("POST", "/pattern/search", None, {"Content-Type": "application/json", "Content-Length": "0"})
        self.assertEqual((zero[0], json.loads(zero[2])), (400, {"error": "invalid Content-Length"}), "an empty body is told apart from a body that is not JSON")
        over = self.ask("POST", "/pattern/search", None, {"Content-Type": "application/json", "Content-Length": "65537"})
        self.assertEqual((over[0], json.loads(over[2])), (413, {"error": "request is larger than 65536 bytes"}), "refused before any of the body is read")

    def test_a_body_of_exactly_the_cap_is_run_and_one_more_byte_is_not(self):
        request = json.dumps(pysaiyanweboo.PATTERN_EXAMPLES["search"]).encode()
        padded = request + b" " * (65536 - len(request))
        self.assertEqual(len(padded), 65536)
        self.assertEqual(self.post("search", padded)[0], 200)
        self.assertEqual(self.post("search", padded + b" ")[0], 413)

    def test_a_body_that_never_arrives_is_answered_408_and_one_that_stops_early_400(self):
        import socket
        with mock.patch.object(pysaiyanweboo._PatternBridgeHandler, "timeout", 1):
            for sent, status in ((b"", 408), (b"{", 408)):
                with socket.create_connection(("127.0.0.1", self.port), timeout=10) as sock:
                    sock.sendall(f"POST /pattern/search HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nContent-Type: application/json\r\nContent-Length: 50\r\n\r\n".encode() + sent)
                    answer = b""
                    while chunk := sock.recv(4096):
                        answer += chunk
                self.assertTrue(answer.startswith(f"HTTP/1.0 {status} ".encode()) or answer.startswith(f"HTTP/1.1 {status} ".encode()), answer[:40])
            with socket.create_connection(("127.0.0.1", self.port), timeout=10) as sock:
                sock.sendall(f"POST /pattern/search HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nContent-Type: application/json\r\nContent-Length: 50\r\n\r\n{{".encode())
                sock.shutdown(socket.SHUT_WR)
                answer = b""
                while chunk := sock.recv(4096):
                    answer += chunk
            self.assertIn(b" 400 ", answer.split(b"\r\n", 1)[0])
            self.assertEqual(json.loads(answer.split(b"\r\n\r\n", 1)[1]), {"error": "the request body ended early"}, "a body that stops early is not run as the JSON it happens to be")
        self.assertEqual((pysaiyanweboo._PatternBridgeHandler.timeout, pysaiyanweboo.PATTERN_BRIDGE_TIMEOUT), (10, 10), "the real wait for a body is bounded")

    def test_the_host_must_name_the_bound_loopback_address_and_port(self):
        port = self.port
        for host in (f"127.0.0.1:{port}", f"localhost:{port}"):
            self.assertEqual(self.ask("GET", "/pattern/", headers={"Host": host})[0], 200, host)
        for host in ("evil.example", f"evil.example:{port}", f"127.0.0.1:{port + 1}", "127.0.0.1", "localhost", f"LOCALHOST:{port}", f"[::1]:{port}", f"127.0.0.1:{port}.evil.example", ""):
            for method, path in (("GET", "/"), ("GET", "/pattern/"), ("OPTIONS", "/pattern/search"), ("PUT", "/pattern/search")):
                status, _, data = self.ask(method, path, headers={"Host": host})
                self.assertEqual((status, json.loads(data)), (403, {"error": "origin not allowed"}), (host, method, path))
            self.assertEqual(self.post("search", pysaiyanweboo.PATTERN_EXAMPLES["search"], Host=host)[0], 403, host)
        self.assertEqual(self.ask("GET", "/", host=False)[0], 403, "no Host at all")

    def test_a_foreign_origin_is_refused_everywhere_and_the_own_origin_is_echoed_never_a_wildcard(self):
        port = self.port
        request = pysaiyanweboo.PATTERN_EXAMPLES["search"]
        for origin in ("http://evil.example", "https://127.0.0.1:" + str(port), f"http://127.0.0.1:{port + 1}", f"http://localhost:{port + 1}", "null", "*", "http://127.0.0.1", ""):
            self.assertEqual(self.post("search", request, Origin=origin)[0], 403, origin)
            self.assertEqual(self.ask("OPTIONS", "/pattern/search", headers={"Origin": origin})[0], 403, origin)
            self.assertEqual(self.ask("GET", "/", headers={"Origin": origin})[0], 403, origin)
        for origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            status, headers, _ = self.post("search", request, Origin=origin)
            self.assertEqual((status, headers["access-control-allow-origin"], headers["vary"]), (200, origin, "Origin"))
        status, headers, _ = self.post("search", request)
        self.assertNotIn("access-control-allow-origin", headers, "no Origin, no CORS answer")
        for _method, _path in (("POST", "/pattern/search"), ("OPTIONS", "/pattern/search")):
            self.assertNotEqual(headers.get("access-control-allow-origin"), "*")

    def test_the_preflight_names_what_is_allowed_for_an_allowed_origin_only(self):
        origin = f"http://localhost:{self.port}"
        status, headers, data = self.ask("OPTIONS", "/pattern/search", headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
        self.assertEqual((status, data, headers["access-control-allow-origin"], headers["access-control-allow-methods"], headers["access-control-allow-headers"], headers["cache-control"]),
                         (204, b"", origin, "GET, POST, OPTIONS", "Content-Type", "no-store"))
        self.assertNotIn("access-control-allow-private-network", headers)
        status, headers, _ = self.ask("OPTIONS", "/pattern/search", headers={"Origin": origin, "Access-Control-Request-Private-Network": "true"})
        self.assertEqual(headers["access-control-allow-private-network"], "true")
        status, headers, _ = self.ask("OPTIONS", "/pattern/search", headers={"Access-Control-Request-Private-Network": "true"})
        self.assertEqual((status, "access-control-allow-private-network" in headers, "access-control-allow-origin" in headers), (204, False, False))

    def test_extra_origins_are_exactly_the_ones_asked_for(self):
        server = self.start(["http://localhost:8080", "https://pages.example", "HTTP://Example.COM:3000"])
        port = server.server_address[1]
        for origin in ("http://localhost:8080", "https://pages.example", "http://example.com:3000"):
            status, headers, _ = self.ask("POST", "/pattern/search", json.dumps(pysaiyanweboo.PATTERN_EXAMPLES["search"]).encode(), {"Content-Type": "application/json", "Origin": origin}, port=port)
            self.assertEqual((status, headers["access-control-allow-origin"]), (200, origin))
            status, headers, _ = self.ask("OPTIONS", "/pattern/search", headers={"Origin": origin, "Access-Control-Request-Private-Network": "true"}, port=port)
            self.assertEqual((status, headers["access-control-allow-private-network"]), (204, "true"))
        for origin in ("http://localhost:8081", "http://pages.example", "https://pages.example:443", "https://sub.pages.example", "http://example.com"):
            self.assertEqual(self.ask("POST", "/pattern/search", b"{}", {"Content-Type": "application/json", "Origin": origin}, port=port)[0], 403, origin)
        self.assertEqual(self.post("search", pysaiyanweboo.PATTERN_EXAMPLES["search"], Origin="http://localhost:8080")[0], 403, "the first bridge was not told about it")

    def test_an_origin_for_allow_origin_is_scheme_host_and_port_only(self):
        self.assertEqual([pysaiyanweboo.bridge_origin(value) for value in ("http://localhost:8080", "https://a.example", "http://127.0.0.1", "HTTP://A.EXAMPLE:80", "http://[::1]:9")],
                         ["http://localhost:8080", "https://a.example", "http://127.0.0.1", "http://a.example:80", "http://[::1]:9"])
        for bad in ("*", "http://*", "*.example", "http://a.*", "http://a/b", "http://a/", "http://a?x=1", "http://a#x", "http://a?", "http://a#", "ftp://a", "file:///x", "http://u@a", "http://u:p@a", "http://a b", " http://a",
                    "", "localhost:8080", "//a", "http://", "http://a:99999", "http://a:x", None, 5, ["http://a"], b"http://a"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pysaiyanweboo.bridge_origin(bad)

    def test_the_port_is_checked_and_a_used_port_is_an_error(self):
        for bad in (-1, 65536, True, "80", 1.5, None):
            with self.subTest(port=bad), self.assertRaises(ValueError):
                pysaiyanweboo.pattern_bridge(bad)
        with self.assertRaises(OSError):
            pysaiyanweboo.pattern_bridge(self.port)
        with self.assertRaises(ValueError):
            pysaiyanweboo.pattern_bridge(0, ["*"])

    def test_a_failure_inside_a_reference_is_500_without_its_text_and_a_long_refusal_is_cut(self):
        with mock.patch.object(pysaiyanweboo, "pattern_run", side_effect=RuntimeError("secret path /etc/passwd")):
            status, _, data = self.post("search", {})
        self.assertEqual((status, json.loads(data)), (500, {"error": "internal error"}))
        with mock.patch.object(pysaiyanweboo, "pattern_run", side_effect=ValueError("x" * 5000)):
            status, _, data = self.post("search", {})
        self.assertEqual((status, len(json.loads(data)["error"])), (400, 1000))
        with mock.patch.object(pysaiyanweboo, "pattern_run", return_value={"v": float("nan")}):
            self.assertEqual(self.post("search", {})[0], 400, "a value JSON cannot hold is refused, not sent as NaN")

    def test_many_requests_at_once_each_get_their_own_answer(self):
        import concurrent.futures
        families = sorted(pysaiyanweboo.PATTERN_RUNNERS)

        def one(index):
            family = families[index % len(families)]
            status, _, body = self.post(family, pysaiyanweboo.PATTERN_EXAMPLES[family])
            return family, status, json.loads(body)
        with concurrent.futures.ThreadPoolExecutor(12) as pool:
            results = list(pool.map(one, range(96)))
        for family, status, answer in results:
            self.assertEqual((status, answer), (200, pysaiyanweboo.pattern_run(family, pysaiyanweboo.PATTERN_EXAMPLES[family])), family)

    def test_nothing_is_logged(self):
        import io
        from contextlib import redirect_stderr
        stream = io.StringIO()
        with redirect_stderr(stream):
            self.post("search", pysaiyanweboo.PATTERN_EXAMPLES["search"])
            self.ask("GET", "/nothing")
        self.assertEqual(stream.getvalue(), "")

    def command(self, *arguments):
        return subprocess.Popen([sys.executable, str(ROOT / "pysaiyanweboo.py"), *arguments], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def test_the_command_serves_and_stops(self):
        process = self.command("--pattern-serve", "--port", "0", "--allow-origin", "http://localhost:8080")
        try:
            line = process.stdout.readline()
            match = re.fullmatch(r"listening http://127\.0\.0\.1:(\d+)/\n", line)
            self.assertIsNotNone(match, line)
            port = int(match.group(1))
            status, _, body = self.ask("GET", "/", port=port)
            self.assertEqual((status, body.decode("utf-8")), (200, pysaiyanweboo.component_document("patterns", bridge="/pattern/")))
            status, headers, _ = self.ask("OPTIONS", "/pattern/search", headers={"Origin": "http://localhost:8080"}, port=port)
            self.assertEqual((status, headers["access-control-allow-origin"]), (204, "http://localhost:8080"))
        finally:
            process.terminate()
            process.wait(10)

    def test_the_command_refuses_what_it_cannot_serve(self):
        for arguments, message in ((("--pattern-serve", "--port", "70000"), "port must be an integer from 0 to 65535"), (("--pattern-serve", "--port", "0", "--allow-origin", "*"), "not an origin"),
                                    (("--pattern-serve", "--port", str(self.port)), "cannot bind 127.0.0.1:"), (("--port", "9"), "--port and --allow-origin go with --pattern-serve"),
                                    (("--allow-origin", "http://a.example"), "--port and --allow-origin go with --pattern-serve")):
            process = self.command(*arguments)
            out, err = process.communicate(timeout=30)
            self.assertEqual((process.returncode, out), (2, ""), arguments)
            self.assertIn(message, err, arguments)


# ═══ 📜 static contract ═══════════════════════════════════════════════════════════════════════════════════

sys.path.insert(0, str(ROOT))
import pysaiyanweboo  # noqa: E402

CONTRACT = ROOT / "contract" / "v1"
PAGES = pysaiyanweboo.example_pages()  # the example pages are built in memory; there are no examples/*.html files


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
        css = pysaiyanweboo.bundled_css()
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
            self.assertIn(f"themes/{theme}.css", pysaiyanweboo._CSS, f"missing declared theme: {theme}")
            text = pysaiyanweboo.css_source(f"themes/{theme}.css")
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
        self.assertEqual(sorted(PAGES), ["contract/v1/example.html", "examples/clipboard-shelf.html", "examples/composition-studio.html", "examples/coordinates.html", "examples/current-item.html", "examples/door.html", "examples/github-like.html",
                                         "examples/image-studio.html", "examples/index.html", "examples/mcp-lab.html", "examples/parts.html", "examples/patterns.html", "examples/photo-studio.html", "examples/play-studio.html", "examples/playground.html", "examples/screens.html", "examples/showcase.html", "examples/test-report.html", "examples/timeline.html", "ui.html"])
        self.assertEqual((ROOT / "ui.html").read_text(encoding="utf-8"), PAGES["ui.html"], "run: python -S pysaiyanweboo.py --site DIR; copy DIR/ui.html")
        for name, text in PAGES.items():
            self.assertNotIn('rel="stylesheet"', text, name)
            self.assertIn(pysaiyanweboo.bundled_css(), text, name)
            self.assertNotIn("<script src", text, name)

    def test_composition_keeps_its_direct_url_without_a_gallery_card(self):
        path = "examples/composition-studio.html"
        self.assertEqual(PAGES[path], pysaiyanweboo.component_document("studio"))
        self.assertIn("Metronome", PAGES[path])
        for gallery in ("ui.html", "examples/index.html"):
            hrefs = [node.attributes["href"] for node in blueprobe.HtmlTree(PAGES[gallery]).css("a[href]")]
            self.assertNotIn("composition-studio.html", hrefs)
            self.assertNotIn("examples/composition-studio.html", hrefs)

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
        css = pysaiyanweboo.css_source("stub.css")
        for class_name in ("stub-shell", "stub-header", "stub-toolbar", "stub-workspace", "stub-result", "stub-evidence", "stub-history", "stub-actions"):
            self.assertIn("." + class_name, css)

    def test_domain_protocols_not_in_generic_js(self):
        text = pysaiyanweboo.EMBEDDED_UI_JS.lower()
        for term in ("tools/list", "tools/call", "json-rpc", "authorization:"):
            self.assertNotIn(term, text)


def test_pages_root_is_one_self_contained_page_with_the_examples_inside():
    root = (ROOT / "ui.html").read_text(encoding="utf-8")
    assert 'rel="stylesheet"' not in root and "<script src" not in root and 'src="./js/' not in root
    for anchor in ("#parts", "#curl", "#demos"):                                    # the rooms, linked from the 🚪 menu
        assert f'href="{anchor}"' in root and f'id="{anchor[1:]}"' in root, anchor
    for main in ("try", "wall"):                                                     # 🎛️🎲 the main view
        assert f'id="{main}"' in root, main


def test_output_surface_uses_neutral_high_contrast_palette():
    css = pysaiyanweboo.css_source("components.css")
    assert ".ui-output" in css
    assert "background:#d8dee4" in css
    assert "color:#161b22" in css
    assert "pre.ui-output code{background:transparent}" in css


# --- Definition audit: CSS classes and custom properties may not pile up unnoticed. ---

def _css_sources():
    return sorted(pysaiyanweboo._CSS)


def _css_text(name):
    return re.sub(r"/\*.*?\*/", "", pysaiyanweboo.css_source(name), flags=re.S)


def test_every_css_class_is_referenced_by_markup_scripts_or_generators():
    # Declaration blocks are dropped first so values such as 1.5rem are not read as classes.
    defined = set()
    for path in _css_sources():
        defined |= set(re.findall(r"\.([A-Za-z_][A-Za-z0-9_-]*)", re.sub(r"\{[^{}]*\}", "{}", _css_text(path))))
    # Classes the Python generators emit (tools/capture_matrix.py, tools/layout_presets.py) count as used.
    used_in = [*ROOT.glob("*.html"), ROOT / "pysaiyanweboo.py", *(ROOT / "tools").glob("*.py")]
    corpus = "\n".join(path.read_text(encoding="utf-8") for path in used_in) + "\n".join(PAGES.values()) + "\n".join(pysaiyanweboo.js_modules().values())
    unused = sorted(name for name in defined
                    if not re.search(rf"(?<![A-Za-z0-9_-]){re.escape(name)}(?![A-Za-z0-9_-])", corpus))
    assert not unused, f"CSS classes nothing refers to: {unused}"


def test_css_variables_are_defined_or_generated():
    css = {name: _css_text(name) for name in _css_sources()}
    defined = {name for text in css.values() for name in re.findall(r"(--ui-[a-z0-9-]+)\s*:", text)}
    used = {name for text in css.values() for name in re.findall(r"var\((--ui-[a-z0-9-]+)", text)}
    # Layout presets set the matrix ones, dial.js sets the dial angle, and gantt_html emits the validated inclusive day count.
    generated = {"--ui-matrix-col", "--ui-matrix-gap", "--ui-matrix-pad", "--ui-dial-angle", "--ui-gantt-days"}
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
    assert {"modern", "github-like", *pysaiyanweboo.CANDIDATE_THEMES} <= set(blocks)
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
    written = pysaiyanweboo.write_site(tmp_path)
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
    write_site = pysaiyanweboo.write_site
    first = 'docs/brand/icon.png' if first_exists else 'missing-local-asset.png'

    def write_with_repeated_reference(target):
        written = write_site(target)
        page = Path(target) / 'ui.html'
        extra = f'<{tag} {attribute}="{first}" {attribute}="docs/brand/favicon.png">'
        if tag == 'a':
            extra += '</a>'
        page.write_text(page.read_text() + extra)
        return written

    monkeypatch.setattr(pysaiyanweboo, 'write_site', write_with_repeated_reference)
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
        self.assertEqual(EMBEDDED_UI_JS, pysaiyanweboo.js_source("ui.js"))
        self.assertFalse((Path(__file__).resolve().parents[1] / "js").exists(), "browser modules are Python data; --site writes them")

    def test_opt_in_and_one_file(self):
        self.assertNotIn('<script', render_document("hello"))
        html = render_document("hello", embedded_modules=("ui.js",))
        self.assertIn('<script type="module">', html)
        self.assertIn("export function setText", html)
        self.assertEqual(html.count('<script type="module">'), 1)

    def test_asset_response(self):
        body, mime = module_asset()
        self.assertEqual(body, EMBEDDED_UI_JS.encode("utf-8"))
        self.assertEqual(mime, "text/javascript; charset=utf-8")

    def test_data_mode(self):
        html = render_document(embedded_modules=("ui.js",), module_mode="data")
        encoded = re.search(r'data:text/javascript;base64,([^"]+)', html).group(1)
        self.assertEqual(base64.b64decode(encoded).decode(), EMBEDDED_UI_JS)

    def test_reject_end_tag_and_duplicates(self):
        for source in ("</script>", "</ScRiPt >", "</script/"):
            with self.assertRaises(ValueError):
                module_script(source)
        with self.assertRaises(ValueError):
            render_document(embedded_modules=("ui.js", "ui.js"))
        with self.assertRaises(ValueError):
            render_document(embedded_modules=("unknown",))

    def test_csp(self):
        html = render_document(embedded_modules=("ui.js",), module_nonce="abc123")
        self.assertIn('nonce="abc123"', html)
        self.assertEqual(module_csp_hash(EMBEDDED_UI_JS), "'sha256-" + base64.b64encode(hashlib.sha256(EMBEDDED_UI_JS.encode()).digest()).decode() + "'")
        with self.assertRaises(ValueError):
            module_script("ok", nonce='" onclick="bad')
        with self.assertRaises(ValueError):
            render_document(embedded_modules=("ui.js",), module_mode="data", module_nonce="abc")


# ═══ 🔤 font ══════════════════════════════════════════════════════════════════════════════════════════════
# Typography is shared: --ui-font (Meiryo first) for text and --ui-font-mono for code.

def read(*parts):
    return pysaiyanweboo.css_source("/".join(parts))


def token(name):
    return re.search(rf"--{name}:([^;}}]+)", read("tokens.css")).group(1)


class FontTests(unittest.TestCase):
    def test_token_matches_the_python_constant_and_puts_meiryo_first(self):
        self.assertEqual(token("ui-font").replace(" ", ""), pysaiyanweboo.UI_FONT.replace(" ", ""))
        self.assertTrue(pysaiyanweboo.UI_FONT.startswith("Meiryo"))
        self.assertEqual(pysaiyanweboo._PPTX_DEFAULT_FONT, pysaiyanweboo.UI_FONT.split(",")[0])
        # 🔤 Browser modules that cannot read the CSS token write the stack out; every copy is UI_FONT itself.
        # (The studio text and heatmap label stacks are pinned by tests/fixtures/studio_golden.json instead.)
        source = Path(pysaiyanweboo.__file__).read_text(encoding="utf-8")
        for copy in ('const FONT = "%s"', "font:1.15rem %s}"):
            self.assertIn(copy % pysaiyanweboo.UI_FONT, source)

    def test_base_follows_the_tokens_and_no_stylesheet_hardcodes_a_face(self):
        base = read("base.css")
        self.assertIn("font:var(--ui-text)/1.6 var(--ui-font)", base)  # size is a layout token too
        # !important: it must also win over an adapted page's own `pre, code { font-family: inherit }`
        self.assertIn("pre,code,kbd,samp{font-family:var(--ui-font-mono)!important}", base)
        for name, text in pysaiyanweboo._CSS.items():
            self.assertNotIn("system-ui", text, name)
            if name.startswith("themes/"):
                self.assertNotIn("font-family", text, f"{name}: themes follow the tokens")

# ═══ 🧩 components ════════════════════════════════════════════════════════════════════════════════════════
# COMPONENTS: one name gives a component's HTML, stylesheet and module from Python, here and in a repository that vendors pysaiyanweboo.py.


def args_for(name):
    source_spec = {"id": "t", "label": "Name", "name": "[a-z]+", "url": "https://example.test/{name}", "title": "T", "tables": [{"headers": ["a"], "rows": [[{"key": "a"}]]}]}
    room = {"id": "notes", "emoji": "📝", "title": "Notes", "html": '<div id="notes"><p>notes</p></div>'}
    return {"dial": (("level",), {"maximum": 11, "label": "Level"}), "door": ((ui.example_data("door"),), {}), "source": ((source_spec,), {}), "showcase": ((ui.example_data("showcase"),), {}),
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


@pytest.mark.parametrize("name", sorted(ui.COMPONENTS))
def test_every_component_gives_html_css_and_a_module_that_mounts(name):
    args, kwargs = args_for(name)
    parts = ui.component_parts(name, *args, **kwargs)
    assert set(parts) == {"html", "css", "js"} and parts["html"].startswith("<") and (parts["js"] or not ui.COMPONENTS[name]["js"])
    for sheet in ui.COMPONENTS[name]["css"]:
        assert (ui.css_source(sheet) if sheet.endswith(".css") else ui._COMPONENT_CSS[sheet](*args)) in parts["css"]
    page = ui.component_document(name, *args, document_title=f"{name} demo", **kwargs)
    own = ui.COMPONENTS[name].get("title")
    shown = re.sub(rf"(<h[12][^>]*>){re.escape(html.escape(own))}(</h[12]>)", rf"\g<1>{name} demo\g<2>", parts["html"], count=1) if own else parts["html"]
    assert page.startswith("<!doctype html>") and shown in page and parts["js"] in page and f"<title>{name} demo</title>" in page   # 🏷 one name
    assert ("<script>" + parts["js"] + "</script>" in page) == bool(ui.COMPONENTS[name].get("classic"))      # a classic script, or a module
    assert ui.bundled_css().split("\n")[0] in page                                              # the shared tokens, base and components come first
    mount = ui.COMPONENTS[name].get("mount")
    if not ui.COMPONENTS[name]["js"]:
        assert "<script" not in page                                                               # a component without a module ships none
    elif mount:
        assert parts["js"].rstrip().endswith(mount)
    elif name == "current-item":
        assert 'aria-current="step"' in parts["html"]
        assert "export function setCurrentItem(" in parts["js"]
    else:                                                                                           # the module binds itself when a page loads it
        assert any(sign in parts["js"] for sign in ('if(typeof document!=="undefined")', "DOMContentLoaded", "if(rootNode)mount(rootNode)", "addEventListener("))


def test_a_notice_band_has_a_label_text_and_an_optional_link():
    """📣 notice_html (#269 投稿3-19): a region named by its label, escaped text, a link only with a safe href; warn and pinned are attributes."""
    assert ui.notice_html("Maintenance <tonight>") == (
        '<section class="ui-notice" role="region" aria-label="Notice"><strong class="ui-notice-label">Notice</strong>'
        '<span class="ui-notice-text">Maintenance &lt;tonight&gt;</span></section>')
    assert ui.notice_html("t", label='お知らせ "1"', tone="warn", href="news/?a=1&b=2", link_label="<詳細>", pinned=True, id="n1") == (
        '<section class="ui-notice" role="region" aria-label="お知らせ &quot;1&quot;" id="n1" data-ui-tone="warn" data-ui-pinned>'
        '<strong class="ui-notice-label">お知らせ &quot;1&quot;</strong><span class="ui-notice-text">t</span>'
        '<a class="ui-notice-link" href="news/?a=1&amp;b=2">&lt;詳細&gt;</a></section>')
    assert ui.notice_html("t", link_label="").endswith('<span class="ui-notice-text">t</span></section>')   # no link, no name needed
    parts = ui.component_parts("notice", "x")
    assert parts["css"] == ui.css_source("notice.css") and parts["js"] == ""
    assert not re.search(r"animation|marquee|transition|@keyframes", parts["css"])                        # it never moves


@pytest.mark.parametrize("kwargs,word", [
    ({"tone": "alert"}, "tone"), ({"href": "javascript:alert(1)"}, "href"), ({"id": "1"}, "element id"), ({"label": ""}, "label is nonempty"),
    ({"label": " \t"}, "label is nonempty"), ({"label": None}, "label is nonempty"), ({"href": "news/", "link_label": ""}, "nonempty link_label"),
    ({"href": "news/", "link_label": "  "}, "nonempty link_label"), ({"href": "news/", "link_label": None}, "nonempty link_label"),
    ({"pinned": 1}, "pinned"), ({"pinned": 0}, "pinned"), ({"pinned": "yes"}, "pinned"), ({"pinned": None}, "pinned"),
])
def test_a_notice_band_refuses(kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.notice_html("t", **kwargs)


@pytest.mark.parametrize("text", ["", " ", "\n\t", None, 3])
def test_a_notice_band_refuses_an_empty_text(text):
    with pytest.raises(ValueError, match="notice text is nonempty"):
        ui.notice_html(text)


CHROME = {"board": {"title": "TOOLS", "items": [{"text": "🎞 GIF工房"}, {"text": "🚌 次の便", "at": "09:30"}]}, "home": "../../index.html#tools",
          "places": [{"label": "🧾 出力のしかた", "href": "#export"}],
          "tools": {"🗼": {"label": "パラレル都市", "label_en": "Parallel cities", "links": [{"label": "🗼 パラレル東京", "href": "../maps/tokyo.html"}]},
                    "🧭": {"label": "統合運用", "slot": "side", "href": "https://myon-bioinformatics.github.io/myon-bioinformatics/"}}}


def test_rows_delete_and_reorder_with_buttons_and_say_which_row():
    """🗂️ rows_html (#269 09, 20): one 🗑️ and ⬆️ ⬇️ per row, buttons only (no swipe, drag or hover), text escaped, keys kept, the ends disabled."""
    html = ui.rows_html(["Alpha", ("k-2", "Beta <b>"), "Gamma"], label="Layers <x>", id="layers")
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
    only_delete = ui.rows_html(["A"], label="L", reorder=False)
    assert 'data-ui-row-act="delete"' in only_delete and "⬆️" not in only_delete and "⬇️" not in only_delete and " disabled" not in only_delete
    only_move = ui.rows_html(["A", "B"], label="L", delete=False, words={"up": "上へ", "down": "下へ", "moved": "移動"})
    assert "🗑️" not in only_move and 'aria-label="上へ: B" title="上へ">⬆️' in only_move and 'data-moved="移動" data-deleted="Deleted"' in only_move
    assert ui.rows_html([], label="L").count("<li") == 0 and ui.rows_html(("A",), label="L").count("<li") == 1
    one = ui.rows_html(["A"], label="L")
    assert 'data-ui-row-act="up" aria-label="Move up: A" title="Move up" disabled' in one and 'aria-label="Move down: A" title="Move down" disabled' in one
    parts = ui.component_parts("rows", ["A", "B"], label="L")
    assert parts["css"] == ui.css_source("shared.css") + ui.css_source("rows.css") and parts["js"] == ui.js_source("rows.js") and "if(typeof document!==\"undefined\")bindRows();" in parts["js"]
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
        ui.rows_html(*(args if isinstance(args, tuple) else (args,)), **kwargs)


ROWS_STEPS = [(["a", "b", "c"], action, index) for action in ("up", "down", "delete") for index in range(3)] + [(["a"], "up", 0), (["a"], "down", 0), (["a"], "delete", 0)]


def test_rows_step_moves_one_place_and_deletes_one_row():
    """rows_step: the reference rows.js's rowsStep follows; the ends do not move and anything else is refused."""
    assert [ui.rows_step(order, action, index) for order, action, index in ROWS_STEPS] == [
        ["a", "b", "c"], ["b", "a", "c"], ["a", "c", "b"], ["b", "a", "c"], ["a", "c", "b"], ["a", "b", "c"], ["b", "c"], ["a", "c"], ["a", "b"], ["a"], ["a"], []]
    assert ui.rows_step(("x", "y"), "down", 0) == ["y", "x"]
    for order, action, index in ((["a"], "up", 1), (["a"], "up", -1), ([], "delete", 0), ("ab", "up", 0), (["a"], "up", True), (["a"], "left", 0)):
        with pytest.raises(ValueError):
            ui.rows_step(order, action, index)


@pytest.mark.skipif(not node26(), reason="Node 26+ is required")
def test_rows_js_steps_like_python():
    """rows.js's rowsStep gives rows_step's answers, and refuses what it refuses."""
    got = json.loads(node_js('import {rowsStep} from "./js/rows.js";const cases=' + json.dumps(ROWS_STEPS) + ';'
                             'const bad=[[["a"],"up",1],[["a"],"up",-1],[[],"delete",0],["ab","up",0],[["a"],"up",1.5],[["a"],"left",0]];'
                             'const refused=bad.map(([o,a,i])=>{try{rowsStep(o,a,i);return false}catch(e){return e instanceof RangeError}});'
                             'console.log(JSON.stringify({steps:cases.map(([o,a,i])=>rowsStep(o,a,i)),refused}));').stdout)
    assert got["steps"] == [ui.rows_step(*case) for case in ROWS_STEPS] and got["refused"] == [True] * 6


def test_a_highlight_marks_each_phrase_with_the_themes_marker():
    """🖍️ highlight_html (#269 投稿3-12): every occurrence of each phrase in a <mark>, the longest first, no overlaps; the text is escaped."""
    assert ui.highlight_html("Save <now> and save again; Save it", ["Save", "save again"]) == (
        '<mark class="ui-highlight">Save</mark> &lt;now&gt; and <mark class="ui-highlight">save again</mark>; <mark class="ui-highlight">Save</mark> it')
    assert ui.highlight_html("abcab", ("ab", "abc")) == '<mark class="ui-highlight">abc</mark><mark class="ui-highlight">ab</mark>'   # longest first
    assert ui.highlight_html("a.b a+b", ["a.b"]) == '<mark class="ui-highlight">a.b</mark> a+b'                                     # phrases are literal
    assert ui.highlight_html("Deadline <b>", tone="warn") == '<mark class="ui-highlight" data-ui-tone="warn">Deadline &lt;b&gt;</mark>'
    assert ui.highlight_html("none here", ["x", "x"]) == "none here"
    parts = ui.component_parts("highlight", "Key", ["Key"])
    assert parts == {"html": '<mark class="ui-highlight">Key</mark>', "css": ui.css_source("highlight.css"), "js": ""}
    assert "box-decoration-break:clone" in parts["css"] and "forced-colors:active" in parts["css"] and "animation" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    ((None,), {}, "a nonempty string"), (("",), {}, "a nonempty string"), ((" \n",), {}, "a nonempty string"), (("", ["a"]), {}, "a nonempty string"), (("t", "phrase"), {}, "list of non-empty"), (("t", [""]), {}, "list of non-empty"), (("t", [1]), {}, "list of non-empty"),
    (("t", {"a"}), {}, "list of non-empty"), (("t",), {"tone": "red"}, "tone"),
    (("t",), {"shape": "box"}, "shape"), (("t",), {"shape": None}, "shape"),
])
def test_a_highlight_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.highlight_html(*args, **kwargs)


def test_still_annotations_are_in_the_flow_with_hidden_strokes_and_readable_words():
    """✍️ #269 注釈: the circle is highlight_html(shape="circle"); leader, brackets and arrow draw aria-hidden, untappable strokes, and
    their words are plain escaped text. Nothing moves and nothing is laid over the page."""
    assert ui.highlight_html("a key b", ["key"], shape="circle") == 'a <mark class="ui-highlight" data-ui-shape="circle">key</mark> b'
    assert ui.highlight_html("k", tone="warn", shape="circle") == '<mark class="ui-highlight" data-ui-tone="warn" data-ui-shape="circle">k</mark>'
    assert ui.highlight_html("k", shape="marker") == ui.highlight_html("k")
    assert ui.leader_html("<b>x</b>", "a <note>") == (
        '<span class="ui-leader" data-ui-leader-side="right"><span class="ui-leader-part"><b>x</b></span>'
        '<span class="ui-leader-line" aria-hidden="true"></span><span class="ui-leader-note" role="note">a &lt;note&gt;</span></span>')
    assert [ui.leader_html("x", "n", side=side).split('"')[3] for side in ui.ANNOTATION_SIDES] == ["right", "left", "above", "below"]
    assert ui.leader_html("x", "n", id="memo").startswith('<span class="ui-leader" data-ui-leader-side="right" id="memo">')
    assert ui.brackets_html("<b>x</b>") == '<span class="ui-brackets"><b>x</b></span>'
    assert ui.brackets_html("x", label='a "q"', block=True, id="frame") == '<div class="ui-brackets" role="group" aria-label="a &quot;q&quot;" id="frame">x</div>'
    right = ui.arrow_html()
    assert right == ('<span class="ui-arrow" data-ui-arrow="right" aria-hidden="true"><svg class="ui-arrow-svg" viewBox="0 0 24 24" aria-hidden="true" '
                     'focusable="false"><g transform="rotate(0 12 12)"><path d="M3 12H19M13 6L19 12L13 18"/></g></svg></span>')
    up = ui.arrow_html("up", label="ここ <b>", id="go")
    assert 'rotate(270 12 12)' in up and up.startswith('<span class="ui-arrow" data-ui-arrow="up" id="go">') and up.endswith('<span class="ui-arrow-label">ここ &lt;b&gt;</span></span>')
    assert [ui.arrow_html(d).count(f"rotate({turn} ") for d, turn in ui.ARROW_DIRECTIONS.items()] == [1, 1, 1, 1]
    css = ui.css_source("annotate.css")
    for still in ("transition", "animation", ":hover", "@keyframes", "position:absolute", "position:fixed"):
        assert still not in css and still not in ui.css_source("highlight.css")
    assert css.count("pointer-events:none") == 2 and css.count("linear-gradient(") == 8 and "forced-colors:active" in css
    for name, args in (("leader", ("x", "n")), ("brackets", ("x",)), ("arrow", ())):
        assert ui.component_parts(name, *args) == {"html": getattr(ui, f"{name}_html")(*args), "css": css, "js": ""}


@pytest.mark.parametrize("call,word", [
    (lambda: ui.leader_html("", "n"), "part is trusted"), (lambda: ui.leader_html(None, "n"), "part is trusted"),
    (lambda: ui.leader_html("x", " "), "note is some"), (lambda: ui.leader_html("x", 1), "note is some"),
    (lambda: ui.leader_html("x", "n", side="top"), "side is one of"), (lambda: ui.leader_html("x", "n", id="a b"), "id"),
    (lambda: ui.brackets_html(""), "bracketed content"), (lambda: ui.brackets_html(3), "bracketed content"),
    (lambda: ui.brackets_html("x", label=" "), "bracket label"), (lambda: ui.brackets_html("x", label=1), "bracket label"),
    (lambda: ui.brackets_html("x", block=1), "block is True"), (lambda: ui.brackets_html("x", id="a b"), "id"),
    (lambda: ui.arrow_html("north"), "direction is one of"), (lambda: ui.arrow_html(label=""), "label is some"),
    (lambda: ui.arrow_html(label=2), "label is some"), (lambda: ui.arrow_html(id="a b"), "id"),
])
def test_still_annotations_refuse(call, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        call()


def test_tabs_need_no_script_and_the_page_block_uses_them():
    """🗂️ tabs_html: radio inputs and labels, the first shown; the page spec's tabs block is the same markup."""
    html = ui.tabs_html([("About", "<p>a</p>"), ("Skills <b>", "<p>b</p>")], id="profile")
    assert html == ('<div class="ui-tabs" data-ui-tabs><input type="radio" class="ui-tab-input" name="ui-tabs-profile" id="ui-tabs-profile-0" checked>'
                    '<label class="ui-tab" for="ui-tabs-profile-0">About</label><input type="radio" class="ui-tab-input" name="ui-tabs-profile" id="ui-tabs-profile-1">'
                    '<label class="ui-tab" for="ui-tabs-profile-1">Skills &lt;b&gt;</label><div class="ui-tab-panel"><p>a</p></div><div class="ui-tab-panel"><p>b</p></div></div>')
    block = ui._page_block({"type": "tabs", "id": "profile", "tabs": [{"label": "About", "blocks": [{"type": "text", "text": "a"}]},
                                                                      {"label": "Skills <b>", "blocks": [{"type": "text", "text": "b"}]}]}, depth=0)
    assert block == html
    css = ui.component_parts("tabs", [("A", ""), ("B", "")], id="t")["css"]
    assert ".ui-tabs>.ui-tab-input:nth-of-type(2):checked~.ui-tab-panel:nth-of-type(2){display:block}" in css == ui.tabs_css()
    assert (".ui-tab-input{position:absolute;inline-size:1px;block-size:1px;margin:0;"
            "overflow:hidden;clip-path:inset(50%);opacity:0;pointer-events:none}") in css
    for bad, kw in (([("A", "")], {"id": "t"}), ([("A", "")] * 9, {"id": "t"}), ([("A", ""), ("B", "")], {"id": "T x"}), ([("", ""), ("B", "")], {"id": "t"})):
        with pytest.raises(ValueError):
            ui.tabs_html(bad, **kw)


CAROUSEL_SLIDES = [{"src": "a.svg", "alt": "Red <1>", "caption": "First & red"}, {"src": "https://example.test/b.png", "alt": "Green"}, {"src": "c.svg", "alt": "Blue"}]


def test_the_carousel_shows_one_slide_with_arrows_dots_and_its_place():
    """🎠 carousel_html (#269 12): one slide shown, ⬅️ ➡️ (off at the ends unless wrap), a dot per slide with aria-current, n/N; text escaped."""
    html = ui.carousel_html(CAROUSEL_SLIDES, label="Photos <x>", id="photos")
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
    last = ui.carousel_html(CAROUSEL_SLIDES, label="P", index=2, words={"prev": "前へ", "slide": "写真", "slides": "写真一覧"})
    assert 'aria-label="前へ" title="前へ">⬅️' in last and 'data-ui-carousel-go="next" aria-label="Next slide" title="Next slide" disabled>➡️' in last
    assert 'aria-label="写真 3" title="写真 3" aria-current="true">●' in last and last.count("○") == 2 and "3/3</output>" in last and 'aria-label="写真一覧"' in last
    wrapped = ui.carousel_html(CAROUSEL_SLIDES, label="P", wrap=True)
    assert " disabled" not in wrapped and "data-ui-carousel data-ui-carousel-wrap>" in wrapped
    single = ui.carousel_html(CAROUSEL_SLIDES[:1], label="P", wrap=True)
    assert single.count(" disabled") == 2 and "1/1</output>" in single                  # one slide: nowhere to go, even with wrap
    parts = ui.component_parts("carousel", CAROUSEL_SLIDES, label="P")
    assert parts["css"] == ui.css_source("shared.css") + ui.css_source("carousel.css") and parts["js"] == ui.js_source("carousel.js") and parts["js"].rstrip().endswith('if(typeof document!=="undefined")bindCarousel();')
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
        ui.carousel_html(slides, **{"label": "P", **kwargs})


def test_the_carousel_shelf_is_a_row_of_game_consoles_each_a_link():
    """🎮 carousel_html(shelf=True): every console shown side by side (✚ pad, screen, ●● keys, name, line), a link each; no script."""
    html = ui.carousel_html([{"title": "SSIS <1>", "href": "https://example.test/ssis/", "text": "科学計算", "emoji": "🧪"},
                             {"title": "Tools", "href": "./tools/", "src": "media/a.gif"}, {"title": "Bare", "href": "#bare"}],
                            label="Repos", shelf=True, id="repos")
    assert html.startswith('<section class="ui-carousel ui-shelf" aria-label="Repos" id="repos"><ul class="ui-shelf-row"><li><a class="ui-console" '
                           'href="https://example.test/ssis/"><span class="ui-console-pad" aria-hidden="true">✚</span>'
                           '<span class="ui-console-screen">🧪</span> <span class="ui-console-keys" aria-hidden="true">●●</span>'
                           '<strong class="ui-console-name">SSIS &lt;1&gt;</strong></a><small class="ui-console-text">科学計算</small></li>')
    assert '<img src="media/a.gif" alt="" width="144" height="96" loading="lazy" decoding="async">' in html   # 📐 sized before it loads and '>🎮</span>' in html and html.endswith("</ul></section>")
    assert "data-ui-carousel" not in html and "<button" not in html
    assert [(d["emoji"], d["label"], d["href"]) for d in ui.page_doors(html)] == [            # 🚪 said as its emoji and name: ✚ ●● are hidden
        ("🧪", "SSIS <1>", "https://example.test/ssis/"), ("🔗", "Tools", "./tools/"), ("🎮", "Bare", "#bare")][:2]
    css = ui.css_source("carousel.css")
    assert "scroll-snap-type:x mandatory" in css and "grid-template-columns:32px 160px 32px" in css and ":hover" not in css
    for bad in ([{"title": "A"}], [{"href": "#a"}], [{"title": "A", "href": "#a", "alt": "x"}], [{"title": "A", "href": "javascript:x"}]):
        with pytest.raises(ValueError):
            ui.carousel_html(bad, label="P", shelf=True)


CAROUSEL_STEPS = [(index, count, action, wrap) for count in (0, 1, 3) for index in range(max(1, count)) for wrap in (False, True)
                  for action in ("first", "prev", "next", "last", 0, 2, -1, 9)]


@pytest.mark.skipif(not node26(), reason="Node 26+ is required")
def test_the_carousel_steps_like_the_pager():
    """carousel.js's carouselIndex gives pager_index's answers (the reference), and refuses an unknown step as it does."""
    got = json.loads(node_js('import {carouselIndex} from "./js/carousel.js";const cases=' + json.dumps(CAROUSEL_STEPS) + ';'
                             'let refused=false;try{carouselIndex(0,3,"up")}catch(e){refused=e instanceof RangeError}'
                             'console.log(JSON.stringify({steps:cases.map(([i,c,a,w])=>carouselIndex(i,c,a,w)),plain:carouselIndex(2,3,"next"),refused}));').stdout)
    assert got["steps"] == [ui.pager_index(i, c, a, wrap=w) for i, c, a, w in CAROUSEL_STEPS] and got["plain"] == 2 and got["refused"]
    with pytest.raises(ValueError):
        ui.pager_index(0, 3, "up")


def test_a_bubble_is_a_frame_with_one_slot_for_any_content():
    """💬 bubble_html (#269 投稿3-15): escaped text or trusted HTML (a card, an image ...) in one ``data-ui-slot``; the speaker is escaped."""
    assert ui.bubble_html("Hi <you>") == (
        '<div class="ui-bubble" role="note" data-ui-side="end"><div class="ui-bubble-slot" data-ui-slot>Hi &lt;you&gt;</div></div>')
    card = ui.card("Inside", title="Card")
    assert ui.bubble_html(trusted_html=card, speaker='Ren "R" <3', side="start", id="say") == (
        '<div class="ui-bubble" role="note" data-ui-side="start" id="say" aria-label="Ren &quot;R&quot; &lt;3">'
        f'<p class="ui-bubble-who">Ren &quot;R&quot; &lt;3</p><div class="ui-bubble-slot" data-ui-slot>{card}</div></div>')
    assert ui.bubble_html(trusted_html="").endswith("data-ui-slot></div></div>")
    parts = ui.component_parts("bubble", "x")
    assert parts["css"] == ui.css_source("bubble.css") and parts["js"] == "" and "animation" not in parts["css"] and "transition" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    (("t",), {"trusted_html": "<b>t</b>"}, "not both"), (("t",), {"side": "left"}, "side"), (("t",), {"id": "1x"}, "element id"),
    (("t",), {"speaker": ""}, "speaker is nonempty"), (("t",), {"speaker": " \t"}, "speaker is nonempty"), (("t",), {"speaker": 3}, "speaker is nonempty"),
])
def test_a_bubble_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.bubble_html(*args, **kwargs)


def test_the_chrome_is_a_header_and_a_side_for_a_page_that_is_not_a_world():
    """🧰 chrome_html: 📟 the board (HH:MM:SS), the page's own emoji, ⭐ ⚙️ 🏠 in the header; 🗒️ (this page's own), its side emoji, ⋯ in the side."""
    html = ui.chrome_html(CHROME)
    assert html.startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="ja"><div class="ui-board"')
    assert "<header" not in html and "<footer" not in html and ' style="' not in html            # the page's own header; no style attribute for a strict CSP
    assert '<span class="ui-board-clock" data-clock>--:--:--</span>' in html and html.count('<span class="ui-board-min" data-at="09:30"></span>') == 2
    head, side = html.split('<div class="ui-world-side">')
    assert head.index(">🗼<") < head.index(">⭐<") < head.index(">⚙️<") < head.index(">🏠<") and "🗒️" not in head   # 🏠 last: 🔗 ⭐ ⚙️ 🏠
    assert 'data-menu="share"' not in html and all(f'data-menu="{kind}"' not in head for kind in ("open", "save", "clip"))
    assert side.index(">🗒️<") < side.index(">🧭<") < side.index(">📂<") < side.index(">💾<") < side.index(">📋<") < side.index(">⋯<")   # 📤 is inside ⋯
    assert side.index('data-save-rows') < side.index('data-menu="clip"') < side.index('data-clip-held') < side.index('data-menu="more"') < side.index('data-share-quote')
    assert '<a class="ui-world-tool" href="https://myon-bioinformatics.github.io/myon-bioinformatics/"' in side
    assert '<li><a href="../maps/tokyo.html">🗼 パラレル東京</a></li>' in head
    assert '<li><a href="#export"><span class="ui-world-arrow" aria-hidden="true"></span>🧾 出力のしかた</a><button type="button" class="ui-world-star"' in side
    for waits in ('data-menu="favorites" hidden', 'data-menu="save" hidden', 'data-menu="clip" hidden', 'data-menu="settings" hidden', 'data-menu="more" hidden'):
        assert waits in html
    assert 'data-pause="⏯️" data-resume="▶️"' in html and html.count('<option value="') - html.count("<option value=\"\"") - len(ui.gaze_avatar_parts()) == len(ui.CHROME_LANGS) + len(ui.THEMES) + len(ui.CANDIDATE_THEMES) == 18   # no spell controls without explicit registration (🫧's parts are ⚙️'s own)
    assert '<select data-ui-theme-switch aria-label="配色" title="配色" data-t="theme"><option value="">このページの色</option><option value="modern">⬛ modern</option>' in html
    assert re.findall(r'data-scroll="(top|bottom)"[^>]*>([^<]+)</button>', side) == [("top", "🔝"), ("bottom", "🔚")]
    assert re.search(r'data-scroll-region hidden[^>]*data-t="scroll-region">↔️</button>', side)
    more = side[side.index('data-menu="more"'):]                                   # ⋯ this screen: 📌 🖨️ ⛶ 📲, then the address, a quote and X
    assert re.findall(r'<button type="button" data-(pin-page|print|fullscreen|share-native)\b[^>]*>([^<]+)</button>', more) == [
        ("pin-page", "📌"), ("print", "🖨️"), ("fullscreen", "⛶"), ("share-native", "📲")]
    assert "data-fullscreen hidden" in more and "data-share-native hidden" in more
    assert more.index("data-share-link") < more.index("data-share-quote") < more.index("data-share-x") < more.index("data-share-said")
    assert side.count("data-scroll=") == 2 and 'data-labels="{&quot;ja&quot;:&quot;パラレル都市&quot;,&quot;en&quot;:&quot;Parallel cities&quot;}"' in head
    bare = ui.chrome_html()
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
])
def test_the_chrome_refuses(spec, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.chrome_validate(spec)


def test_the_bottom_sheet_is_a_button_and_a_modal_dialog_that_closes_without_a_script():
    """🪟 sheet_html (#269 15): a button with aria-haspopup/aria-controls, a <dialog> named by its heading, ✖️ in a method=dialog form."""
    html = ui.sheet_html('<p>Share <b>now</b></p>', id="share", title="Share <it>", open_label="📤 Share", close_label="閉じる")
    assert html == ('<button type="button" class="ui-button ui-sheet-open" data-ui-sheet-open="share" aria-haspopup="dialog" aria-controls="share">📤 Share</button>'
                    '<dialog class="ui-sheet" id="share" aria-labelledby="share-title" data-ui-sheet><div class="ui-sheet-head">'
                    '<h2 class="ui-sheet-title" id="share-title">Share &lt;it&gt;</h2><form method="dialog">'
                    '<button type="submit" class="ui-sheet-close" value="close" aria-label="閉じる" title="閉じる">✖️</button></form></div>'
                    '<div class="ui-sheet-body"><p>Share <b>now</b></p></div></dialog>')
    plain = ui.sheet_html("", id="s", title="T")
    assert ">Open</button>" in plain and 'aria-label="Close" title="Close">✖️' in plain and '<div class="ui-sheet-body"></div>' in plain
    parts = ui.component_parts("sheet", "<p>x</p>", id="s", title="T")
    assert parts["css"] == ui.css_source("shared.css") + ui.css_source("sheet.css") and parts["js"] == ui.js_source("sheet.js") and parts["js"].rstrip().endswith("bindSheets();\n}")
    assert "inset:auto 0 0 0" in parts["css"] and "min-width:44px;min-height:44px" in parts["css"] and ":hover" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    ((None,), {}, "trusted HTML"), (("",), {"title": " "}, "title is"), (("",), {"title": 1}, "title is"),
    (("",), {"open_label": ""}, "open_label is"), (("",), {"close_label": None}, "close_label is"), (("",), {"id": "1x"}, "element id"),
])
def test_the_bottom_sheet_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.sheet_html(*args, **{"id": "s", "title": "T", **kwargs})

def test_one_look_for_hidden_words_the_focus_ring_and_a_tools_headings():
    """🎨 Looks several components share are written once, in shared.css: text that is read but not drawn (.ui-visually-hidden), the
    keyboard focus ring, and the sub-headings of a tool panel (.ui-tool). A component whose markup stands on them lists shared.css first,
    so component_parts() still gives a page without the bundle everything it needs; a sheet keeps only a ring that differs on purpose."""
    import inspect
    shared = ui.css_source("shared.css")
    assert ".ui-visually-hidden{position:absolute;width:1px;height:1px;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}" in shared
    assert ":focus-visible{outline:2px solid var(--ui-accent);outline-offset:2px}" in shared and ".ui-tool h3{margin:24px 0 8px}" in shared
    assert ui.bundled_css().count(shared) == 1 and shared not in ui.core_css()          # 📦 once in the bundle; the small core stays small
    for name, text in ui._CSS.items():
        if name == "shared.css":
            continue
        rules = re.findall(r"([^{}@]+)\{([^{}]*)\}", re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}", "", text))   # what always applies
        for selector, body in rules:
            assert not (selector.strip().endswith(":focus-visible") and body in ("outline:2px solid var(--ui-accent);outline-offset:2px",
                                                                               "outline:2px solid var(--ui-accent)")), (name, selector)
            assert not selector.strip().endswith(" h3") or body != "margin:24px 0 8px", (name, selector)
    for name, part in ui.COMPONENTS.items():
        builder = inspect.getsource(getattr(ui, part["html"]))
        if "ui-visually-hidden" in builder or "ui-tool " in builder:
            assert part["css"][:1] == ("shared.css",), name


def test_one_name_for_each_page_from_one_definition():
    """🏷 A page's names come from one definition: every component page that carries a heading has a COMPONENTS title, its <title>
    holds it and its heading is it (name_overlay, emoji and marks aside), and a host's document_title renames both at once. A page named three ways — the 🧰 card 🎨 ブラウザ道具, the tab
    ブラウザツール and the heading 画像ツール — is caught twice; a site's prefix in the <title> is fine."""
    for name, part in ui.COMPONENTS.items():
        try:
            page = ui.component_document(name)
        except (TypeError, ValueError):                                      # a part that needs its data is no page of its own
            continue
        if re.search(r"<h[12]\b", page):
            assert part.get("title") and ui.name_overlay(part["title"], page) == [], name
            assert ui.name_overlay("🧪 別の名前", ui.component_document(name, document_title="🧪 別の名前")) == [], name   # a host names it once
    three = "<title>Ironmate — ブラウザツール</title><main><h1>画像ツール</h1></main>"
    assert ui.name_overlay("🎨 ブラウザ道具", three) == ["🏷 <title>「Ironmate — ブラウザツール」≠「🎨 ブラウザ道具」",
                                                         "🏷 見出し「画像ツール」≠「🎨 ブラウザ道具」"]
    assert ui.name_overlay("ブラウザツール", three.replace("画像ツール", "🧰 ブラウザ・ツール")) == []
    assert ui.name_overlay("x", "<h2>x</h2>") == ["🏷 <title>「」≠「x」"]
    assert ui.name_overlay("x", "<title>x</title><section class=\"ui-panel ui-tool\"><h2>y</h2><h2>z</h2></section>") == ["🏷 見出し「y」≠「x」"]
    assert ui.name_overlay("x", "<title>x</title><dialog><h2>help</h2></dialog>") == []           # a section's heading is not the page's


def test_the_guide_model_places_every_guide_the_same_way():
    """🧱 guide_model: the guide's own icon, title, description and badges, the tabs in the guide's order (🧩 · 🔬 · 🎞, then the rest;
    labels only; 🧩 there even when the spec has none) with 🧩's sections 📥 取得 · ▶️ 実行 then the spec's own (titles only), what stands
    below them, and nothing that stood above them but the badges; guide_site sorts the tabs and 🧩's blocks the same way."""
    tab = lambda label: {"label": label, "blocks": [{"type": "text", "text": f"{label} の中身"}]}
    spec = {"schema": ui.PAGE_SCHEMA, "title": "W 利用ガイド", "description": "説明。", "blocks": [
        {"type": "text", "text": "上に置いた段落"}, {"type": "badges", "items": ["🐍 3.12+"]},
        {"type": "tabs", "id": "guide", "tabs": [tab("▶️ はじめに"), tab("🎞 GIF デモ"), tab("🔬 検証ガイド"), tab("📚 機能全一覧")]},
        {"type": "section", "title": "🔗 リンク", "blocks": [{"type": "links", "items": [{"label": "📖 README", "href": "https://example.com/"}]}]}]}
    model = ui.guide_model(spec, "example/w")
    labels = re.findall(r'<label class="ui-tab"[^>]*>([^<]+)</label>', model)
    assert labels == ["📚 機能全一覧", "🔬 検証ガイド", "🎞 GIF デモ", "▶️ はじめに"] and "の中身" not in model and "上に置いた段落" not in model
    main = model[model.index('<main class="ui-page">'):]
    assert main.index('class="ui-title"') < main.index("ui-muted") < main.index("ui-badges") < main.index("ui-tabs") < main.index("🔗 リンク")
    assert "data-ui-back" in model and '<html lang="ja"' in model and "data-ui-back" not in ui.guide_model(spec)
    assert sorted(spec["blocks"][2]["tabs"], key=ui._guide_rank) == [spec["blocks"][2]["tabs"][i] for i in (3, 2, 1, 0)]
    heads = lambda page: re.findall(r'<section class="ui-panel"><h2>([^<]+)</h2>', page[:page.index("🔗 リンク")])
    assert heads(model) == ["📥 取得", "▶️ 実行"]                                  # 🧩 opens with them even when the spec lacks them
    part = lambda title: {"type": "section", "title": title, "blocks": [{"type": "text", "text": f"{title} の中身"}]}
    own = [{"type": "image", "src": "a.png", "alt": "図"}, part("🐍 Python から呼ぶ"), part("▶️ 実行"), part("🧭 ほか")]
    spec["blocks"][2]["tabs"] = [{"label": "🧩 機能一覧", "blocks": own}, tab("🎞 GIF デモ")]
    assert heads(ui.guide_model(spec)) == ["📥 取得", "▶️ 実行", "🐍 Python から呼ぶ", "🧭 ほか"]
    assert sorted(own, key=ui._guide_rank) == [own[i] for i in (2, 0, 1, 3)]          # guide_site: ▶️ first, the rest in their order
    spec["blocks"][2]["tabs"] = [tab("🚀 使い方"), tab("🎞 GIF デモ")]
    assert re.findall(r'<label class="ui-tab"[^>]*>([^<]+)</label>', ui.guide_model(spec)) == ["🧩 機能一覧", "🎞 GIF デモ", "🚀 使い方"]
    plain = {"schema": ui.PAGE_SCHEMA, "title": "W", "blocks": [{"type": "text", "text": "本文"}, {"type": "badges", "items": ["🐍"]}]}
    assert re.search(r"ui-badges.*本文", ui.guide_model(plain), re.S)                 # no guide tabs: its blocks stay, the badges first
    with pytest.raises(ValueError, match="pswb-page/1"):
        ui.guide_model({"schema": "x", "blocks": []})


def test_a_guide_speaks_what_it_says_of_itself_not_its_tables():
    """🌐 The chrome speaks the language of the page's name and description (what the board reads), not of a table of English
    docstrings in its 機能全一覧, so a Japanese guide stays Japanese however large its English reference grows."""
    rows = [[f"🔧 thing_{i}()", "Return the thing with a rather long English explanation of what it does."] for i in range(40)]
    spec = {"schema": ui.PAGE_SCHEMA, "title": "W 利用ガイド", "description": "道具の使い方。", "blocks": [
        {"type": "table", "headers": ["name", "doc"], "rows": rows}]}
    assert '<html lang="ja"' in ui.add_back_nav(ui.page_document(spec), "example/w", chrome=True)
    english = {**spec, "title": "W guide", "description": "How to use it."}
    assert '<html lang="en"' in ui.add_back_nav(ui.page_document(english), "example/w", chrome=True)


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
    assert ui._overlay_compare(model, same)[0] == [] and not any(bad for _, bad in ui._overlay_compare(model, same)[1])
    below = {**model, "slots": [*model["slots"][:3], {**model["slots"][3], "box": [176, 4000, 928, 640, False]}, model["slots"][4]]}
    said, marks = ui._overlay_compare(model, below)
    assert said == [] and marks[3] == [[176, 4000, 928, 640, False], False]       # below the open tab: drawn where the 実物 has it
    off = frame(slot("header", "", (0, 0, 1280, 48)), slot("badges", "#🐍", (176, 120, 928, 32)), slot("heading", "W 利用ガイド", (176, 169, 928, 48)),
                slot("tab", "🧩 Features", (176, 280, 115, 40)), slot("section.ui-panel", "🔗 リンク", (185, 900, 928, 96)),
                slot("foot", "📌 W", (0, 752, 1280, 48)), lang="en", title="W")
    said, marks = ui._overlay_compare(model, off)
    assert said == ["🌐 言語 型 ja · 実物 en",
                    "🧱 並び 型 header › heading › tab › section.ui-panel › foot · 実物 header › badges › heading › tab › section.ui-panel › foot",
                    "📐 heading W 利用ガイド 型 [176, 160, 928, 48] · 実物 [176, 169, 928, 48]",
                    "🏷 tab 型「🧩 機能一覧」· 実物「🧩 Features」",
                    "📐 section.ui-panel 🔗 リンク 型 [176, 400, 928, 96] · 実物 [185, 900, 928, 96]",
                    "🏷 <title>「W」≠「W 利用ガイド」"]
    assert [bad for _, bad in marks] == [False, True, True, True, False, True]     # the 型's five, then the 実物's own badges
    assert ui._overlay_compare(model, frame(*model["slots"][:4]))[1][4] == [model["slots"][4]["box"], True]   # a part the 実物 lacks


def test_the_overlay_needs_a_folder_and_reports_or_stops(tmp_path):
    """🧪 --overlay with --page and --site: it needs --output-dir; report says where the 型 and the guide part and exits 0, strict exits 1."""
    spec = tmp_path / "guide.page.json"
    spec.write_text(json.dumps({"schema": ui.PAGE_SCHEMA, "title": "W", "blocks": []}), encoding="utf-8")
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
        with mock.patch.object(ui, "guide_site", lay(found)), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            assert ui.main([*argv, mode]) == code
        assert ("🌐 言語 型 ja · 実物 en" in err.getvalue()) == bool(found)
    gone = mock.patch.object(ui, "page_overlay", side_effect=ModuleNotFoundError("No module named 'playwright'"))
    with gone:                                                                # ⚠️ not laid at all is a finding: strict stops on it
        written = ui.guide_site(spec, tmp_path / "site", root=tmp_path, features=["-"], overlay=tmp_path / "none")
    assert written[-1] == tmp_path / "none/overlay.md" and (tmp_path / "site/index.html").is_file()
    assert "- ⚠️ 重ねられない: ModuleNotFoundError: No module named 'playwright'\n" in written[-1].read_text(encoding="utf-8")


@pytest.mark.parametrize("nested, override, cli", [(True, False, False), (False, True, False), (True, False, True)])
def test_the_guide_overlay_keeps_the_published_root_and_entry(tmp_path, nested, override, cli):
    """guide_dir/--guide-dir keep the public root, and the model imports the same hosted runbook modules as the actual guide."""
    spec = tmp_path / "guide.page.json"
    spec.write_text(json.dumps({"schema": ui.PAGE_SCHEMA, "title": "W", "blocks": [
        {"type": "runbook", "id": "check", "books": [{"label": "Python", "runbook": {"key": "check", "steps": [
            {"id": "version", "title": "Version", "command": "python --version"}]}}]}]}), encoding="utf-8")
    public = tmp_path / "public root"
    site = public if nested else public / "nested guide"
    (tmp_path / "evidence").mkdir()
    with mock.patch.object(ui, "page_overlay", return_value=[]) as overlay:
        if cli:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                assert ui.main(["--page", str(spec), "--site", str(site), "--guide-dir", "nested guide", "--features", "-",
                                "--hosted-modules", "--overlay", "strict", "--output-dir", str(tmp_path / "evidence")]) == 0
        else:
            ui.guide_site(spec, site, root=tmp_path, features=["-"], dir="nested guide" if nested else "", hosted_modules=True,
                          overlay=tmp_path / "evidence", **({"overlay_root": public} if override else {}))
    assert overlay.call_args.args[1] == public / "nested guide" / "index.html"
    assert overlay.call_args.kwargs["site_root"] == public
    assert overlay.call_args.kwargs["pictures"] == tmp_path / "evidence"
    assert overlay.call_args.args[1].is_file()
    for html in (overlay.call_args.args[0], overlay.call_args.args[1].read_text(encoding="utf-8")):
        assert 'import {bindCopy} from "./vendor/pswb/js/ui.js";' in html
        assert 'import {mount} from "./vendor/pswb/js/records.js";' in html
        assert ui.js_source("records.js") not in html
    for name in ("ui.js", "records.js"):
        assert (public / "nested guide" / "vendor/pswb/js" / name).is_file()


def test_the_overlay_rejects_an_ambiguous_or_outside_asset_root_before_launching(tmp_path):
    """Invalid roots are caller errors even without the optional browser packages; never serve a sibling document as the site."""
    root = tmp_path / "site"
    root.mkdir()
    outside = tmp_path / "outside.html"
    outside.write_text("<html></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="site_root requires actual to be a Path"):
        ui.page_overlay("<html></html>", "<html></html>", site_root=root)
    with pytest.raises(ValueError, match="actual must be inside site_root"):
        ui.page_overlay("<html></html>", outside, site_root=root)


def test_guide_model_output_keeps_effective_features_tabs_and_runbook_without_a_browser(tmp_path, monkeypatch):
    """The saved model and published spec share the effective guide while the authored source stays unchanged."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/ci.yml").write_text("name: CI\n", encoding="utf-8")
    module = tmp_path / "widget.py"
    module.write_text('def greet():\n    """Say hello."""\n', encoding="utf-8")
    spec = {"schema": ui.PAGE_SCHEMA, "title": "Widget 利用ガイド", "blocks": [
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
    with mock.patch.object(ui, "page_overlay", side_effect=AssertionError("generation must not open a browser")), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        assert ui.main(argv) == 0
    saved = model.read_text(encoding="utf-8")
    assert all(word in saved for word in ("widget.py", "🔬 検証ガイド", "🎞 GIF デモ", "📥 取得", "▶️ 実行", "once"))
    assert 'import {mount} from "./vendor/pswb/js/records.js";' in saved
    assert (tmp_path / "runs.txt").read_text() == "x"
    built = public / "nested guide"
    published = json.loads((built / "guide.page.json").read_text(encoding="utf-8"))
    assert source.read_text(encoding="utf-8") == original
    assert saved == ui.guide_model(published, "example/widget", module_base="./vendor/pswb")
    assert saved != ui.guide_model(spec, "example/widget", module_base="./vendor/pswb")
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

    with mock.patch.object(ui, "guide_site", side_effect=AssertionError("must not rebuild")), \
            mock.patch.object(ui, "guide_model", side_effect=AssertionError("must not reset the model")), \
            mock.patch.object(ui, "run_steps", side_effect=AssertionError("must not rerun runbook")), \
            mock.patch.object(ui, "page_overlay", side_effect=compare) as overlay, \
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
    with mock.patch.object(ui, "page_overlay", side_effect=ModuleNotFoundError("No module named 'playwright'")), \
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
    with mock.patch.object(ui, "page_overlay", side_effect=AssertionError("invalid request must not launch a browser")), \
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
        ui.guide_site(source, site, features=["-"], model_output=site / "index.html",
                      **({"overlay_root": tmp_path / "wrong-public-root"} if wrong_root else {}))
    assert not site.exists()


def test_one_way_to_copy_and_one_way_to_ask():
    """🔗 Every module that copies text carries ui.js's own copyText (its fallback for plain http and old WebViews), and nothing else
    writes text to the clipboard; nothing asks with the browser's confirm(), alert() or prompt(): a task asks with confirm.js's
    askConfirm (the shared sheet), carried by the modules that ask. One source each (_js_take), right after a module's first comment."""
    copy, ask = ui._js_take("ui.js", "copyText"), ui._js_take("confirm.js", "askConfirm")
    assert copy.startswith("async function copyText(") and ask.startswith("function askConfirm(") and ask.endswith("\n}\n")
    for name, source in ui._JS.items():
        writes = source.count("navigator.clipboard.writeText(")
        assert writes == (1 if "async function copyText(" in source else 0), name
        assert not re.search(r"(?<![\w.$])(?:window\.)?(?:confirm|alert|prompt)\(", source), name
    for name in ("chat.js", "coordinates.js", "formatlab.js", "report.js", "shelf.js", "photo.js", "imagestudio.js"):
        assert copy in ui._JS[name] and ui._JS[name].startswith("/*"), name
    assert {name for name, source in ui._JS.items() if "function askConfirm(" in source} == {"confirm.js", "formatlab.js", "imagestudio.js"}
    with pytest.raises(KeyError):
        ui._js_take("ui.js", "noSuchThing")
    written = (ROOT / "pysaiyanweboo.py").read_text(encoding="utf-8")      # 🔗 the lines several modules share (_JS_LINES): written once,
    for part, lines in ui._JS_LINES.items():                                # carried by every module that uses them, right after its comment
        carriers = {name for name, source in ui._JS.items() if lines in source}
        assert written.count(lines) == 1 and len(carriers) >= 2, (part, carriers)
        top = len(copy) + len(ask) + sum(map(len, ui._JS_LINES.values()))   # nothing of the module's own comes before them
        assert all(ui._JS[name].index(lines) <= ui._JS[name].index("*/") + 3 + top for name in carriers), part
    assert ui._JS_LINES["pyStrip"].startswith("export const pyStrip=")
    assert sum(source.count('new RegExp("^["+SPACE+"]+|["+SPACE+"]+$","g")') for source in ui._JS_LINES.values()) == 1   # one Python strip


def test_one_way_to_keep_in_this_browser(tmp_path):
    """💾 ui.js's keeper is the one door to this browser's storage: every module that keeps something (🎨 💻⇄📱 🌱 📝 📓 📍 🧪 💬, the
    shell's cache that a world and the chrome share, ⚙️ 📜) carries its lines once, and no other line names localStorage. Off,
    throwing or full storage keeps nothing and throws nothing; null lets a value go ("" is a value: a cleared draft stays cleared)."""
    take = ui._js_take("ui.js", "keeper")
    assert take.startswith("function keeper(key){")
    keeps = {name for name, source in ui._JS.items() if "function keeper(" in source}
    assert keeps == {"ui.js", "theme.js", "records.js", "journal.js", "coordinates.js", "formatlab.js", "chrome.js", "chat.js"}
    for name, source in ui._JS.items():
        assert source.count("localStorage") == source.count("function keeper("), name
        assert name == "ui.js" or name not in keeps or take in source, name
    assert ui.shell_js().count("function keeper(") == 1 and "localStorage" not in ui.shell_js().replace(take, "")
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
    take = ui._js_take("ui.js", "once")
    assert take.startswith("function once(kind,el){")
    holds = {name for name, source in ui._JS.items() if "function once(" in source}
    assert holds == {"ui.js", "records.js", "journal.js", "carousel.js", "rows.js", "sheet.js", "confirm.js", "coachmark.js", "compare.js", "controls.js", "scroll.js",
                     "switch.js", "file-capacity.js", "chrome.js"}
    for name, source in ui._JS.items():
        assert source.count("new WeakSet()") == source.count("function once("), name
        assert source.count("Symbol.for(") == source.count("function once("), name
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
    take = ui._js_take("ui.js", "keeper")
    joined = ui._js_join([ui.js_source("ui.js"), ui.js_source("records.js")])
    records = ui.js_source("records.js").replace(take, "", 1).replace(ui._js_take("ui.js", "once"), "", 1)      # 💾 keeper and 🔗 once: ui.js's
    assert joined.count("function keeper(") == joined.count("function once(") == 1 and joined == ui.js_source("ui.js") + records
    assert ui._js_join(["function a(){}\n", "function a(){}\nfunction b(){}\n"]) == "function a(){}\nfunction b(){}\n"
    assert ui._js_join(["function a(){}\n", "function a(){ }\n"]) == "function a(){}\nfunction a(){ }\n"   # not the same lines: kept (and Node says so)
    if not node26():
        return
    for name, part in ui.COMPONENTS.items():
        if len(part["js"]) > 1:
            module = tmp_path / f"{name}.mjs"
            module.write_text(ui._js_join([ui.js_source(n) for n in part["js"]]), encoding="utf-8")
            done = subprocess.run([node26(), "--check", str(module)], capture_output=True, text=True, timeout=60)
            assert done.returncode == 0, (name, done.stderr[-400:])


def test_one_way_to_say_narrow():
    """📐 Every part changes its layout at one of three widths: 📱 600px (a phone), 💻 960px (a tablet), 🖥 1200px (a desktop), all
    multiples of 8. A rule for the narrow side reads (max-width:N) and one for the wide side its other half, not all and (max-width:N),
    so the two never meet or miss at a pixel; a script asks matchMedia the same words."""
    written = (ROOT / "pysaiyanweboo.py").read_text(encoding="utf-8")
    widths = re.findall(r"(?:@media|matchMedia\(['\"])[^{'\"]*?\((?:max|min)-width:[^)]*\)[^{'\"]*", written)
    assert len(widths) >= 20
    for query in widths:
        assert "min-width" not in query, query
        assert {int(n) for n in re.findall(r"max-width:(\d+)px\)", query)} <= {600, 960, 1200} and not re.search(r"max-width:[\d.]+(?:rem|em)", query), query
    css = ui.bundled_css()
    assert "@media(max-width:600px){.ui-page{padding:.75rem}" in css and "@media not all and (max-width:960px){.ui-rail{display:flex}" in css

def test_confirm_is_a_button_and_a_sheet_with_confirm_and_cancel():
    """✅ confirm_html (#269 投稿 2-06): a button opens sheet_html; confirm and cancel are method=dialog buttons (no swipe); text is escaped."""
    html = ui.confirm_html(id="wipe", title="削除しますか <x>", message="元に戻せません <b>", open_label="削除 <y>",
                           confirm_label="削除する", cancel_label="やめる")
    assert html.startswith('<div class="ui-confirm" data-ui-confirm="wipe">') and html.endswith("</div>")
    inner = ui.sheet_html(
        '<p class="ui-confirm-message">元に戻せません &lt;b&gt;</p>'
        '<form method="dialog" class="ui-confirm-actions">'
        '<button type="submit" class="ui-button" value="confirm" data-ui-confirm-act="ok">削除する</button>'
        '<button type="submit" class="ui-button" value="cancel" data-ui-confirm-act="cancel">やめる</button></form>',
        id="wipe", title="削除しますか <x>", open_label="削除 <y>", close_label="やめる")
    assert html == f'<div class="ui-confirm" data-ui-confirm="wipe">{inner}</div>'
    assert "swipe" not in html.lower()
    plain = ui.confirm_html(id="c", title="T", message="M", open_label="Go")
    assert 'value="confirm" data-ui-confirm-act="ok">確定</button>' in plain
    assert 'value="cancel" data-ui-confirm-act="cancel">やめる</button>' in plain
    base = {"id": "c", "title": "T", "message": "M", "open_label": "Go"}
    for kwargs in ({"title": " "}, {"message": ""}, {"open_label": "\t"}, {"confirm_label": ""}, {"cancel_label": " "}, {"id": "a b"},
                   {"title": 1}, {"message": None}):
        with pytest.raises(ValueError):
            ui.confirm_html(**{**base, **kwargs})
    parts = ui.component_parts("confirm", id="c", title="T", message="M", open_label="Go")
    assert parts["css"] == ui.css_source("shared.css") + ui.css_source("sheet.css") + ui.css_source("confirm.css")
    assert parts["js"] == ui.js_source("sheet.js") + ui.js_source("confirm.js").replace(ui._js_take("ui.js", "once"), "", 1)   # once: sheet.js's
    sheet, module = ui.css_source("confirm.css"), ui.js_source("confirm.js")
    assert sheet in ui.bundled_css() and "#" not in sheet and "animation" not in sheet and "transition" not in sheet and ":hover" not in sheet
    assert "min-width:44px;min-height:44px" in sheet
    assert "export function bindConfirm(" in module and "ui-confirm" in module and 'returnValue==="confirm"' in module
    assert 'once("confirm",box)' in module and "WeakSet" not in module.replace(ui._js_take("ui.js", "once"), "")   # 🔗 ui.js's once, no guard of its own
    assert module.rstrip().endswith("bindConfirm();")
    assert "innerHTML" not in module
    assert ui.COMPONENTS["confirm"] == {"html": "confirm_html", "css": ("shared.css", "sheet.css", "confirm.css"), "js": ("sheet.js", "confirm.js")}


def test_coachmark_lights_one_target_with_the_sheet_and_the_pager():
    """🔦 coachmark_html (はじめての案内): the card is the bottom sheet's markup (_sheet_dialog), n/m is pager_html's dots, the ring and
    the dim are one box with no pointer; OK on the last step, 次へ (and an optional skip) before it; dim=False is a static 💡 hotspot that
    opens only when pressed. Text is escaped; nothing transitions, animates or needs a hover."""
    html = ui.coachmark_html("#save <x>", "保存 <b>", id="c1", title="保存 <t>", step=2, steps=3, skip_label="スキップ <s>")
    pager = ui.pager_html(3, variant="dots", index=1, label="保存 <t>", id="c1-steps",
                          words={"first": "最初", "prev": "前へ", "next": "次へ", "last": "最後", "page": "ステップ"})
    body = ('<p class="ui-coach-text">保存 &lt;b&gt;</p>' + pager + '<form method="dialog" class="ui-coach-actions">'
            '<button type="submit" class="ui-button" value="skip">スキップ &lt;s&gt;</button>'
            '<button type="submit" class="ui-button ui-coach-go" value="next" autofocus>次へ</button></form>')
    assert html == ('<div class="ui-coach" data-ui-coach data-ui-coach-target="#save &lt;x&gt;" data-ui-coach-step="2" data-ui-coach-steps="3" '
                    'data-ui-coach-dim="on" data-ui-coach-open><div class="ui-coach-ring" data-ui-coach-ring hidden></div>'
                    + ui._sheet_dialog(body, "c1", "保存 &lt;t&gt;", 'aria-label="閉じる" title="閉じる"') + "</div>")
    last = ui.coachmark_html("#a", "T", id="c", title="T", step=3, steps=3, skip_label="スキップ", ok_label="わかった")
    assert 'value="ok" autofocus>わかった</button>' in last and 'value="skip"' not in last and "3/3" in last
    one = ui.coachmark_html("#a", "T", id="c", title="T")
    assert "data-ui-pager" not in one and 'value="ok" autofocus>OK</button>' in one and "data-ui-coach-open" in one and "data-ui-coach-spot" not in one
    assert "data-ui-coach-open" not in ui.coachmark_html("#a", "T", id="c", title="T", open=False)
    spot = ui.coachmark_html("#a", "T", id="c", title="ヒント", dim=False)
    assert ('<button type="button" class="ui-coach-spot" data-ui-coach-spot aria-haspopup="dialog" aria-controls="c" aria-label="ヒント" '
            'title="ヒント" hidden>💡</button>') in spot and 'data-ui-coach-dim="off"' in spot and "data-ui-coach-open" not in spot
    base = {"target": "#a", "text": "T", "id": "c", "title": "T"}
    for kwargs in ({"target": " "}, {"text": ""}, {"title": None}, {"ok_label": ""}, {"next_label": 1}, {"close_label": "\t"},
                   {"skip_label": " "}, {"skip_label": 1}, {"step": 0}, {"step": 2}, {"steps": 1.0}, {"step": True}, {"dim": 1},
                   {"open": "yes"}, {"dim": False, "open": True}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.coachmark_html(**{**base, **kwargs})
    steps = [{"target": "#a", "title": "A", "text": "a"}, {"target": "#b", "title": "B", "text": "b"}]
    tour = ui.tour_html(steps, id="intro")
    assert tour == ('<div class="ui-tour" id="intro" data-ui-tour data-ui-tour-open>'
                    + ui.coachmark_html("#a", "a", id="intro-1", title="A", step=1, steps=2, open=False, skip_label="スキップ")
                    + ui.coachmark_html("#b", "b", id="intro-2", title="B", step=2, steps=2, open=False, skip_label="スキップ") + "</div>")
    assert "data-ui-tour-open" not in ui.tour_html(tuple(steps), id="intro", open=False)
    assert 'value="skip"' not in ui.tour_html(steps, id="intro", skip_label=None)
    for bad in ([], "abc", {"target": "#a"}, None, [{"target": "#a", "title": "A"}], [["#a", "A", "a"]]):
        with pytest.raises(ValueError):
            ui.tour_html(bad, id="intro")
    for kwargs in ({"open": 1}, {"id": "1x"}):
        with pytest.raises(ValueError):
            ui.tour_html(steps, **{"id": "intro", **kwargs})
    sheet, module = ui.css_source("coachmark.css"), ui.js_source("coachmark.js")
    assert sheet in ui.bundled_css() and "pointer-events:none" in sheet and "min-width:44px;min-height:44px" in sheet
    for word in ("transition", "animation", "opacity", "transform", ":hover", "@keyframes"):
        assert word not in sheet and word not in module, word
    assert 'once("coachmark",box)' in module and 'once("tour",tour)' in module and "WeakSet" not in module.replace(ui._js_take("ui.js", "once"), "")
    assert "try{el=document.querySelector(box.dataset.uiCoachTarget)}catch{return null}" in module   # a refused selector stops only its own coachmark
    assert "r.width>0&&r.height>0" in module and "export function coachSpotAt(r)" in module and module.count("document.querySelector(box.dataset.uiCoachTarget)") == 1
    assert ".show()" in module and "showModal" not in module and 'behavior:"instant"' in module and "innerHTML" not in module
    assert module.rstrip().endswith("bindCoachmarks();bindTours();\n}")
    for name in ("coachmark", "tour"):
        assert ui.COMPONENTS[name] == {"html": f"{name}_html", "css": ("shared.css", "sheet.css", "pager.css", "coachmark.css"), "js": ("coachmark.js",)}


def test_opt_in_chrome_help_reuses_sheet_and_tour_openers():
    steps = [{"target": "#save", "title": "保存", "text": "保存する"}]
    hint = ui.tour_html(steps, id="hint", open=False, chrome_help=True)
    assert 'data-ui-tour-start="hint"' in hint
    assert 'aria-controls="hint" data-chrome-help="hint"' in hint
    assert 'data-ui-tour-open' not in hint
    assert '💡 ヒント' in hint
    inline = ui.tour_html(steps, id="inline", open=False, open_label="案内")
    assert 'data-ui-tour-start="inline"' in inline and "data-chrome-help" not in inline
    manual = ui.sheet_html(ui.page_fragment([{"type": "image", "src": "manual.gif", "alt": "操作手順"}]),
                           id="manual", title="操作手順", open_label="📖 マニュアル", chrome_help=True)
    assert 'data-ui-sheet-open="manual"' in manual and 'data-chrome-help="manual"' in manual
    assert '<img src="manual.gif" alt="操作手順">' in manual
    assert "data-chrome-help" not in ui.sheet_html("", id="plain", title="Plain")
    for kwargs in ({"chrome_help": True}, {"open": False, "chrome_help": 1},
                   {"open": False, "open_label": ""}):
        with pytest.raises(ValueError):
            ui.tour_html(steps, id="bad", **kwargs)
    with pytest.raises(ValueError):
        ui.sheet_html("", id="bad", title="Bad", chrome_help=1)
    chrome = ui.chrome_html()                                                  # ❓ manuals and 💡 hints: side menus of their own, hidden until a view has one
    side = chrome[chrome.index('<div class="ui-world-side">'):]
    assert side.index('data-menu="help"') < side.index('data-menu="hint"') < side.index('data-menu="more"')
    assert '<details class="ui-world-menu" name="tools-chrome-menus" data-menu="help" hidden><summary aria-label="使い方" title="使い方" data-t="help">❓</summary>' in side
    assert '<details class="ui-world-menu" name="tools-chrome-menus" data-menu="hint" hidden><summary aria-label="ヒント" title="ヒント" data-t="hint">💡</summary>' in side
    for emoji in ("❓", "💡"):
        with pytest.raises(ValueError):
            ui.chrome_html({"tools": {emoji: {"href": "#x"}}})


def test_compare_slider_is_two_images_and_a_native_range():
    """🔀 compare_slider_html: the after image, the before image over it cut at value percent, a still line and two tags, and a native range
    (0 to 100, step 1) named by the label with both shares in aria-valuetext. Image sources are checked as carousel_html's are (_door_href);
    text is escaped; 50 needs no style attribute. No transition, animation or hover."""
    before, after = {"src": "b.png", "alt": "前 <b>"}, {"src": "https://example.test/a.png?x=1&y=2", "alt": "後"}
    html = ui.compare_slider_html(before, after, label="比較 <i>", value=30, words={"before": "加工前", "after": "加工後"}, id="cmp")
    assert html == ('<figure class="ui-compare" role="group" aria-label="比較 &lt;i&gt;" data-ui-compare style="--ui-compare:30" id="cmp">'
                    '<div class="ui-compare-frame"><img class="ui-compare-after" src="https://example.test/a.png?x=1&amp;y=2" alt="後">'
                    '<img class="ui-compare-before" src="b.png" alt="前 &lt;b&gt;"><span class="ui-compare-line" aria-hidden="true"></span>'
                    '<span class="ui-compare-tag" data-ui-compare-side="before" aria-hidden="true">加工前</span>'
                    '<span class="ui-compare-tag" data-ui-compare-side="after" aria-hidden="true">加工後</span></div>'
                    '<input class="ui-compare-range" type="range" min="0" max="100" step="1" value="30" aria-label="比較 &lt;i&gt;" '
                    'aria-valuetext="加工前 30% · 加工後 70%" data-ui-compare-range data-ui-compare-before="加工前" data-ui-compare-after="加工後"></figure>')
    plain = ui.compare_slider_html(before, after, label="x")
    assert "style=" not in plain and 'value="50"' in plain and 'aria-valuetext="Before 50% · After 50%"' in plain and " id=" not in plain
    assert 'value="0"' in ui.compare_slider_html(before, after, label="x", value=0) and "After 0%" in ui.compare_slider_html(before, after, label="x", value=100)
    for kwargs in ({"label": " "}, {"label": None}, {"value": 101}, {"value": -1}, {"value": 50.0}, {"value": True}, {"words": {"before": ""}},
                   {"words": {"left": "L"}}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.compare_slider_html(before, after, **{"label": "x", **kwargs})
    for bad in (None, {"src": "a.png"}, {"src": "a.png", "alt": 1}, {"src": "javascript:alert(1)", "alt": "x"}, {"src": "//evil.test/a.png", "alt": "x"},
                {"src": "a.png", "alt": "x", "caption": "c"}):
        with pytest.raises(ValueError):
            ui.compare_slider_html(bad, after, label="x")
        with pytest.raises(ValueError):
            ui.compare_slider_html(before, bad, label="x")
    sheet, module = ui.css_source("compare.css"), ui.js_source("compare.js")
    assert sheet in ui.bundled_css() and "clip-path:inset(0 calc(100% - var(--ui-compare) * 1%) 0 0)" in sheet and ".ui-compare{--ui-compare:50;" in sheet and "min-height:44px" in sheet
    for word in ("transition", "animation", ":hover", "@keyframes", "wave"):
        assert word not in sheet and word not in module, word
    assert 'once("compare",box)' in module and "WeakSet" not in module.replace(ui._js_take("ui.js", "once"), "") and "innerHTML" not in module
    assert "export function setCompare(" in module and "ui-compare" in module and module.rstrip().endswith("bindCompare();")
    assert ui.COMPONENTS["compare-slider"] == {"html": "compare_slider_html", "css": ("compare.css",), "js": ("compare.js",)}


def test_the_capture_overlay_shows_live_step_time_detection_progress_seed_and_a_grid():
    """🎬 capture_overlay_html (#269): ● LIVE, "Step n/m · m:ss.t", the detection state, 🙈 Hide (Alt+H), progress n/m, 🎲 seed, 2x2 images."""
    bar = ('<div class="ui-capture-bar"><span class="ui-capture-live" data-ui-capture-live{live}>● LIVE</span>'
           '<span class="ui-capture-status" role="status">Step <b data-ui-capture-step>{step}</b> · <b data-ui-capture-elapsed>{clock}</b></span>'
           '<span class="ui-capture-detect" data-ui-capture-detect data-state="{state}">{shown}</span>'
           '<button type="button" class="ui-button ui-capture-hide" data-ui-capture-hide aria-keyshortcuts="Alt+H">🙈 Hide</button></div>')
    assert ui.capture_overlay_html(seed=False) == (
        '<aside class="ui-capture" id="capture" aria-label="Capture" data-ui-capture>'
        + bar.format(live="", step="0/1", clock="0:00.0", state="waiting", shown="⏳ 待機中")
        + ui.progress_html("Progress", id="capture-progress", value=0, maximum=1) + "</aside>")
    html = ui.capture_overlay_html(id="cap", step=2, steps=5, elapsed_ms=65432, detection="found", live=False, maximum=7, label='録画 "1"',
                                   images=[("a.png", "Phone <1>"), ("data:image/png;base64,iVBO=", "PC")])
    assert html == (
        '<aside class="ui-capture" id="cap" aria-label="録画 &quot;1&quot;" data-ui-capture>'
        + bar.format(live=" hidden", step="2/5", clock="1:05.4", state="found", shown="🎯 要素を検出")
        + ui.progress_html("Progress", id="cap-progress", value=2, maximum=5) + ui.seed_dial_html(maximum=7)
        + '<div class="ui-capture-grid"><figure class="ui-capture-cell"><img src="a.png" alt="Phone &lt;1&gt;"><figcaption>Phone &lt;1&gt;</figcaption></figure>'
        '<figure class="ui-capture-cell"><img src="data:image/png;base64,iVBO=" alt="PC"><figcaption>PC</figcaption></figure></div></aside>')
    assert ui.seed_dial_html() in ui.capture_overlay_html()
    assert "ui-tag" not in ui.capture_overlay_html()                     # ● LIVE is its own badge: no theme's tag glyphs ("#", "[ ]")
    four = ui.capture_overlay_html(step=1, images=[[f"{n}.png", str(n)] for n in range(4)], detection="missing")
    assert four.count('<figure class="ui-capture-cell">') == 4 and 'data-state="missing">⚠️ 未検出<' in four and ">1/1<" in four
    assert ui.CAPTURE_DETECTION == {"waiting": "⏳ 待機中", "found": "🎯 要素を検出", "missing": "⚠️ 未検出"}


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
        ui.capture_overlay_html(**kwargs)


@pytest.mark.parametrize("kwargs", [{"steps": 0}, {"step": 2}, {"step": 3, "steps": 2}, {"step": -1, "steps": 0}])
def test_the_capture_overlay_names_a_step_out_of_range(kwargs):
    with pytest.raises(ValueError, match=re.escape("a capture step is an integer from 0 to steps (steps >= 1)")):
        ui.capture_overlay_html(**kwargs)


def test_capture_time_is_minutes_seconds_and_tenths_in_python_and_javascript():
    """⏱ capture_elapsed and capture.js's captureElapsed write m:ss.t alike (tenths cut, not rounded) and refuse what is not a whole ms count."""
    cases = [0, 99, 100, 999, 1000, 59999, 60000, 65432, 600000, 3599999, 3600000]
    want = ["0:00.0", "0:00.0", "0:00.1", "0:00.9", "0:01.0", "0:59.9", "1:00.0", "1:05.4", "10:00.0", "59:59.9", "60:00.0"]
    assert [ui.capture_elapsed(ms) for ms in cases] == want
    for bad in (-1, 1.0, True, "5", None):
        with pytest.raises(ValueError):
            ui.capture_elapsed(bad)
    if not node26():
        pytest.skip("Node 26+ not available")
    script = ("import {captureElapsed, CAPTURE_DETECTION} from './js/capture.js';const cases=JSON.parse(process.argv[2]);"
              "const refused=[-1,1.5,'5',null,true].map(v=>{try{captureElapsed(v);return false}catch{return true}});"
              "console.log(JSON.stringify({clock:cases.map(captureElapsed),refused,states:CAPTURE_DETECTION}))")
    got = json.loads(node_js(script, json.dumps(cases)).stdout)
    assert got == {"clock": want, "refused": [True] * 5, "states": ui.CAPTURE_DETECTION}


def test_the_capture_overlay_is_a_component_and_a_page():
    """🎬 COMPONENTS["capture-overlay"]: busy.css (the progress bar) and capture.css, theme.js (bindSeed) and capture.js, both bound on load."""
    assert ui.COMPONENTS["capture-overlay"] == {"html": "capture_overlay_html", "css": ("busy.css", "capture.css"),
                                                "js": ("theme.js", "capture.js"), "mount": "bindSeed(); bindCapture();"}
    parts = ui.component_parts("capture-overlay", step=1, steps=3)
    assert parts == {"html": ui.capture_overlay_html(step=1, steps=3), "css": ui.css_source("busy.css") + ui.css_source("capture.css"),
                     "js": ui.js_source("theme.js") + ui.js_source("capture.js") + "\nbindSeed(); bindCapture();\n"}
    page = ui.capture_overlay_document("<h1>Demo <b>page</b></h1>", title="Shoot", step=1, steps=3)
    assert page == ui.render_document(trusted_html='<main class="ui-page"><h1>Demo <b>page</b></h1></main>' + parts["html"]
                                      + ui.module_script(parts["js"]), title="Shoot", css=ui.bundled_css() + parts["css"])
    assert "<title>Capture</title>" in ui.capture_overlay_document() and '<body data-ui-theme="red">' in ui.capture_overlay_document(theme="red")
    with pytest.raises(ValueError):
        ui.capture_overlay_document(None)
    sheet, module = ui.css_source("capture.css"), ui.js_source("capture.js")
    assert not re.search(r"animation|transition|@keyframes|:hover|marquee", sheet + module)               # it never moves; no hover-only path
    assert "min-height:44px;min-width:44px" in sheet and "@media not all and (max-width:600px)" in sheet
    assert "innerHTML" not in module and "export function bindCapture(" in module


def test_a_conclusion_box_has_a_title_and_a_body():
    """📌 conclusion_html (#269 投稿3-16): a bold title line and an escaped paragraph or trusted HTML, a note named by its title."""
    assert ui.conclusion_html("Ship <it>.") == (
        '<div class="ui-conclusion" role="note" aria-label="Conclusion"><p class="ui-conclusion-title"><strong>Conclusion</strong></p>'
        '<p>Ship &lt;it&gt;.</p></div>')
    assert ui.conclusion_html(trusted_html="<ul><li>a</li></ul>", title='まとめ "1" <b>', tone="warn") == (
        '<div class="ui-conclusion" role="note" aria-label="まとめ &quot;1&quot; &lt;b&gt;" data-ui-tone="warn">'
        '<p class="ui-conclusion-title"><strong>まとめ &quot;1&quot; &lt;b&gt;</strong></p><ul><li>a</li></ul></div>')
    parts = ui.component_parts("conclusion", "x")
    assert parts["css"] == ui.css_source("conclusion.css") and parts["js"] == "" and "animation" not in parts["css"]


@pytest.mark.parametrize("args,kwargs,word", [
    (("t",), {"trusted_html": "<b>t</b>"}, "not both"), (("t",), {"tone": "info"}, "tone"), ((), {}, "needs text"), (("",), {"trusted_html": ""}, "needs text"),
    (("t",), {"title": ""}, "title is nonempty"), (("t",), {"title": "  "}, "title is nonempty"), (("t",), {"title": None}, "title is nonempty"),
])
def test_a_conclusion_box_refuses(args, kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.conclusion_html(*args, **kwargs)


def test_a_chat_that_python_answers_carries_its_room_and_the_header_brings_it_only_then():
    """🐍 ``python``: the room's spec on the chat box (checked; {"url"} setup arguments, the defaults reply and hover filled in), ➤ waiting
    for Python whatever ``ready`` says, and the shared room (async-task.js) with the part — inline, or imported from ``module_base``."""
    room = {"runtime": "https://cdn.test/pyodide/", "sources": "bot.json", "module": "bot.main", "setup": ["configure", {"url": "index.json"}, 3]}
    box = ui.chat_html(python=room, ready=True, status="💤 🐍")
    spec = lambda markup: json.loads(html.unescape(re.search(r'data-chat-python="([^"]*)"', markup)[1]))
    assert spec(box) == {**room, "reply": "reply", "warm": "hover"} and 'data-chat-send disabled>⏳</button>' in box
    assert spec(ui.chat_html(python={**room, "reply": None, "warm": "now"}))["reply"] is None
    for bad in ({**room, "runtime": "https://cdn.test/pyodide"}, {**room, "module": "a-b"}, {**room, "setup": []}, {**room, "setup": ["1x"]},
                {**room, "setup": ["f", {"url": ""}]}, {**room, "setup": ["f", {"href": "x"}]}, {**room, "reply": "a b"}, {**room, "warm": "later"},
                {**room, "pyodide": "x"}, {"runtime": "x/", "sources": "s"}, [room]):
        with pytest.raises((ValueError, TypeError)):
            ui.chat_html(python=bad)
    assert "data-chat-python" not in ui.chat_html() and 'data-chat-send>➤</button>' in ui.chat_html()
    part = ui.component_parts("chat", python=room)
    assert part["js"].startswith(ui.js_source("async-task.js")) and "export function pythonRoom" in part["js"] and "pythonAnswers(chat," in part["js"]
    hosted = ui.component_parts("chat", python=room, module_base="./vendor/pswb")
    assert hosted["js"].startswith('import {pythonRoom} from "./vendor/pswb/js/async-task.js";\n') and "export function workerClient" not in hosted["js"]
    tool = lambda **chat: {"tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": chat}}}
    answered = ui.component_parts("chrome", tool(python=room))                           # 💬 the header's chat: the room only when Python answers
    assert "data-chat-python" in answered["html"] and answered["js"].startswith(ui.js_source("async-task.js"))
    assert ui.component_parts("chrome", tool(python=room), module_base="../v")["js"].startswith('import {pythonRoom} from "../v/js/async-task.js";\n')
    plain = ui.component_parts("chrome", tool())
    assert "data-chat-python" not in plain["html"] and "export function pythonRoom" not in plain["js"] and plain["js"].startswith(ui.js_source("chat.js"))
    with pytest.raises(ValueError):
        ui.chrome_html(tool(python={**room, "warm": "later"}))


def test_a_chat_among_the_chromes_emoji_brings_the_chats_sheet_and_script():
    """💬 a tool of kind ``chat``: its panel holds the shared sheet (sheet_html's dialog: the tool's emoji and name as its heading, ✖️) with
    chat_html in it (named after the chrome); the parts bring the chat's and the sheet's styles and scripts then, and only then."""
    spec = {"id": "site", "tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": {
        "placeholder": "やり方を聞く", "chips": ["/help", ["❓ 使い方", "このページの使い方は？"]], "ready": False, "status": "⏳"}}}}
    parts = ui.component_parts("chrome", spec)
    side = parts["html"].split('<div class="ui-world-side">', 1)[1]
    assert '<details class="ui-world-menu" name="site-chrome-menus" data-menu="chat"><summary aria-label="チャット"' in side
    assert ('<div class="ui-world-panel"><dialog class="ui-sheet" id="site-chat-sheet" aria-labelledby="site-chat-sheet-title" data-ui-sheet><div class="ui-sheet-head">'
            '<h2 class="ui-sheet-title" id="site-chat-sheet-title">💬 <span data-texts="{&quot;ja&quot;:&quot;チャット&quot;,&quot;en&quot;:&quot;Chat&quot;}">チャット</span></h2>'
            '<form method="dialog"><button type="submit" class="ui-sheet-close" value="close" data-chat-shut aria-label="閉じる" title="閉じる" data-t="close">✖️</button></form></div>'
            '<div class="ui-sheet-body"><section class="ui-chat" id="site-chat" data-ui-chat') in side
    assert ui.sheet_html("<p>x</p>", id="s", title="T").endswith(side[side.index("<dialog"):side.index("<h2")].replace("site-chat-sheet", "s") +
                                                                 '<h2 class="ui-sheet-title" id="s-title">T</h2><form method="dialog"><button type="submit" class="ui-sheet-close" value="close" '
                                                                 'aria-label="Close" title="Close">✖️</button></form></div><div class="ui-sheet-body"><p>x</p></div></dialog>')   # one dialog, two users
    assert '<h2 class="ui-sheet-title" id="tools-chat-sheet-title">🗨 Talk</h2>' in ui.chrome_html({"tools": {"🗨": {"label": "Talk", "chat": {}}}})   # one name: just said
    assert 'placeholder="やり方を聞く"' in side and 'data-chat-say="このページの使い方は？">❓ 使い方</button>' in side
    assert 'data-chat-send disabled>⏳</button>' in side and '<p class="ui-muted" role="status" data-chat-status>⏳</p>' in side
    assert ui.css_source("chat.css") + ui.css_source("busy.css") + ui.css_source("shared.css") + ui.css_source("sheet.css") in parts["css"] and "globalThis.pswbChat=" in parts["js"]
    assert ui._js_join([ui.js_source("chat.js") + "\n", ui.js_source("sheet.js") + "\n", ui.js_source("chrome.js")]) in parts["js"] and parts["js"].rstrip().endswith("bindChrome();")
    assert parts["js"].count("function keeper(") == 1                  # 💾 chat.js and chrome.js both keep: ui.js's keeper is said once
    assert parts["js"].count("async function copyText(") == 1
    plain = ui.component_parts("chrome", {"tools": {"🗼": {"body": "x"}}})
    assert ".ui-chat-log" not in plain["css"].replace("[data-menu=chat] .ui-chat-log", "") and "pswbChat" not in plain["js"]
    assert ".ui-sheet{" not in plain["css"] and "bindSheets" not in plain["js"]
    # 📱 a modal sheet on a phone, shown beside the page from 960px: the scroll lock and the Tab trap are a modal sheet's only
    assert "wide.matches?sheet.show():sheet.showModal()" in parts["js"] and 'if(event.key!=="Tab"||!dialog.matches(":modal"))return' in parts["js"]
    assert "body:has(.ui-sheet:modal){overflow:hidden}" in parts["css"] and ".ui-chrome [data-menu=chat] .ui-world-panel{display:contents}" in parts["css"]
    assert ui.chrome_validate({"tools": {"💬": {"chat": {}}}})["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": []}
    # ⏳ the chat's emoji wears the status line's first sign, and status(text, part) puts a gauge under the line
    assert "summary[data-mark]:not([data-mark=''])::after{content:attr(data-mark)" in parts["css"] and ".ui-progress-bar{" in parts["css"] and ".ui-chat-progress" not in parts["css"]   # (the shared progress bar)
    assert "talk.firstElementChild.dataset.mark=" in parts["js"] and 'chat.status=(text,part)=>' in parts["js"]
    assert 'className:"ui-progress-bar"' in parts["js"] and ui.component_parts("chat")["css"] == ui.css_source("chat.css") + ui.css_source("busy.css")


def test_the_chromes_chat_takes_keep_and_keeps_under_the_chrome_id_and_chat():
    """💾 a tool of kind ``chat`` with ``keep``: the chat in the shared sheet is chat_html(keep=True), its box id ``<chrome id>-chat``, so chat.js keeps
    the conversation under ui-chat:<chrome id>-chat (keeper); without keep (or keep false) the chat is as before."""
    chat = lambda **more: {"tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": more}}}
    for spec_id, box in ((None, "tools-chat"), ("tools", "tools-chat"), ("site", "site-chat")):
        spec = chat(keep=True)
        if spec_id:
            spec["id"] = spec_id
        checked = ui.chrome_validate(spec)
        assert checked["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": [], "keep": True}
        html = ui.component_parts("chrome", spec)["html"]
        assert ui.chat_html(chat_id=box, placeholder="💬", keep=True) in html and ui.chat_html(chat_id=box, placeholder="💬") not in html   # the placeholder is the emoji
        assert f'<section class="ui-chat" id="{box}" data-ui-chat ' in html and 'data-chat-keep' in html and html.count('data-chat-export=') == 2
    assert ui.chrome_validate(chat(keep=False))["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": []}
    assert ui.chrome_validate(chat())["tools"]["💬"]["chat"] == {"placeholder": "💬", "ready": True, "chips": []}
    assert "data-chat-keep" not in ui.component_parts("chrome", chat(keep=False))["html"]
    assert 'keeper("ui-chat:"+box.id)' in ui.js_source("chat.js")
    assert ui.chat_html(chat_id="tools-chat", placeholder="💬", keep=True) in ui.chrome_html(chat(keep=True))


def test_header_chat_id_is_independent_of_the_shared_chrome():
    # The same header identity keeps language/favorites site-wide. The chat has its own identity.
    for chat_id in ("front-chat", "workbench-chat"):
        spec = {"tools": {"💬": {"chat": {"chat_id": chat_id, "keep": True}}}}
        checked = ui.chrome_validate(spec)
        assert checked["tools"]["💬"]["chat"]["chat_id"] == chat_id
        assert ui.chrome_validate(checked) == checked
        markup = ui.chrome_html(spec)
        assert 'id="tools-chrome" data-ui-chrome' in markup
        assert ui.chat_html(chat_id=chat_id, placeholder="💬", keep=True) in markup
        assert f'id="{chat_id}-sheet" aria-labelledby="{chat_id}-sheet-title"' in markup
        assert 'id="tools-chat"' not in markup
    assert set(ui.chrome_validate({"tools": {"🗺": {"body": "a"}, "🧪": {"body": "b"}}})["tools"]) == {"🗺", "🧪"}


def test_the_chrome_takes_actions_and_rows_for_settings_and_this_screen():
    """💾 one emoji, the choices in its panel: a row is a link or an action the page answers; ⚙️ and ⋯ take the page's rows too."""
    spec = {"id": "studio", "tools": {"💾": {"label": "保存", "label_en": "Save", "links": [{"label": "🖼 PNG <1x>", "key": "png"}, {"label": "📦 JSON", "key": "json"}, {"label": "Docs", "href": "./docs/"}]}},
            "settings": [{"label": "📱 スマホ版", "href": "./phone/"}], "screen": [{"label": "📋 シェルフ", "key": "shelf"}]}
    checked = ui.chrome_validate(spec)
    assert checked["tools"]["💾"]["links"] == [{"label": "🖼 PNG <1x>", "key": "png"}, {"label": "📦 JSON", "key": "json"}, {"label": "Docs", "href": "./docs/"}]
    assert (checked["settings"], checked["screen"]) == ([{"label": "📱 スマホ版", "href": "./phone/"}], [{"label": "📋 シェルフ", "key": "shelf"}])
    html = ui.chrome_html(spec)
    shown = re.sub(r"<template\b.*?</template>", "", html, flags=re.S)        # 💻 ⇄ 📱 waits in a template for a view that has the switch
    assert re.findall(r'<button type="button" data-chrome-action="([a-z]+)">([^<]*)</button>', shown) == [("png", "🖼 PNG &lt;1x&gt;"), ("json", "📦 JSON"), ("shelf", "📋 シェルフ")]
    module = ui.js_source("chrome.js")                                    # 🔘 an action row is a <button>, never a link to "#" dressed as one
    assert 'role="button"' not in html and "'role','button'" not in module and "href='#'" not in module
    assert not re.search(r'href="#"[^>]*role="button"', ui.chrome_html({"id": "every", "page_formats": ["markdown", "html", "json"], **spec}))
    assert not re.search(r'href="#"[^>]*role="button"', (ROOT / "ui.html").read_text(encoding="utf-8"))
    settings = html[html.index("⚙️"):html.index("🗒️")]                     # the page's rows follow the chrome's own in ⚙️, and ⬆️ ⬇️ in ⋯
    assert settings.index("data-lang") < settings.index('<a href="./phone/">📱 スマホ版</a>')
    more = html[html.index("⋯"):]
    assert more.index('data-scroll="bottom"') < more.index('data-chrome-action="shelf"')
    plain = ui.chrome_validate({})
    assert (plain["settings"], plain["screen"]) == ([], []) and "data-chrome-action" not in re.sub(r"<template\b.*?</template>", "", ui.chrome_html({}), flags=re.S)
    module = ui.js_source("chrome.js")                                     # the page hears the key; the chrome does nothing else with it
    assert "send(act,{key:act.dataset.chromeAction})" in module and "new win.CustomEvent('ui-chrome-action',{bubbles:true,detail})" in module


def test_the_face_can_speak_through_any_element_by_id():
    """💬 gaze_avatar_html(speaks=, lines=) (#269 idea A): the face names the element it talks through (aria-controls) and carries its lines
    as JSON; without speaks the button is unchanged. The module finds the slot by the generic [data-ui-slot], never by a bubble class."""
    plain = ui.gaze_avatar_html()
    assert plain.startswith('<button type="button" class="ui-gaze" aria-label="Blink"><span')
    talking = ui.gaze_avatar_html(label="Ren", speaks="say", lines=['Hi "you" <b>', "こんにちは"])
    assert talking.startswith('<button type="button" class="ui-gaze" aria-label="Ren" aria-controls="say" data-ui-gaze-speaks="say"'
                              ' data-ui-gaze-lines="[&quot;Hi \\&quot;you\\&quot; &lt;b&gt;&quot;, &quot;こんにちは&quot;]"><span')
    assert talking.endswith(plain[plain.index("><span") + 1:])
    assert ui.gaze_avatar_html(speaks="say").count('data-ui-gaze-lines="[]"') == 1          # page code may still make it say things
    js = ui.js_source("gaze-avatar.js")
    assert "[data-ui-slot]" in js and "ui-bubble" not in js and "ui-gaze-say" in js


@pytest.mark.parametrize("kwargs,word", [
    ({"label": " "}, "nonempty text"), ({"lines": ["a"]}, "need speaks"), ({"speaks": "s", "lines": "ab"}, "list of nonempty"), ({"speaks": "s", "lines": [" "]}, "list of nonempty"),
    ({"speaks": "s", "lines": [1]}, "list of nonempty"), ({"speaks": "1s"}, "element id"),
])
def test_the_speaking_face_refuses(kwargs, word):
    with pytest.raises(ValueError, match=re.escape(word)):
        ui.gaze_avatar_html(**kwargs)


def test_the_chrome_hands_toon_to_a_host_and_keeps_json_without_one():
    """📜 🧾 JSON becomes 📜 TOON only when a host claims the ui-toon event (its Pyodide room runs Ironmate's dump_toon / parse_toon);
    PySaiyanWeBoo carries no TOON grammar of its own, and an unclaimed ask keeps the JSON save and load."""
    script = ui.component_parts("chrome", {})["js"]
    assert "new CustomEvent('ui-toon',{cancelable:true,detail:{op,input,resolve,reject}})" in script
    assert "out('toon',await toonAsk('dump',made),'text/plain;charset=utf-8')}catch{out('json'" in script
    assert "await toonAsk('parse',text)" in script and "n.data.replace('🧾 JSON','📜 TOON')" in script


def test_the_chrome_saves_this_page_from_every_header():
    """💾 is the chrome's own on every page: 📝 Markdown, 🌐 HTML and 🧾 JSON, then the page's formats. A site with a spell takes the
    JSON back in 📂, the menu beside it."""
    menu = lambda html: re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="save" hidden>.*?</details>', html, re.S)[0]
    opens = lambda html: re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="open" hidden>.*?</details>', html, re.S)[0]
    formats = lambda html: re.findall(r'data-save="([a-z]+)">([^<]+)<', menu(html))
    plain = menu(ui.chrome_html({}))
    assert formats(plain) == [("markdown", "📝 Markdown"), ("html", "🌐 HTML"), ("json", "🧾 JSON")]
    assert "data-save-load" not in ui.chrome_html({}) and plain.count("💾") == 1 and 'data-t="save"' in plain   # no state to take back
    assert '<output data-save-said aria-live="polite"></output>' in plain
    kept = ui.chrome_html({"spell": {"scope": "demo", "keys": ["a"]}})
    assert 'type="file" accept=".json,.toon,application/json" data-save-load hidden' in opens(kept) and 'data-t="save-load"' in opens(kept)
    assert "data-save-load" not in menu(kept) and "📂" not in menu(kept)                 # 💾 is what goes out, and only that
    # the page's formats follow; one named as the chrome's stands in for it (and its 📂); a 💾 of links among tools is the same rows
    spec = {"spell": {"scope": "demo", "keys": ["a"]}, "save": [{"label": "🎼 MIDI", "key": "midi"}],
            "tools": {"💾": {"label": "保存", "label_en": "Save", "links": [{"label": "📦 JSON <own>", "key": "json"}]}}}
    own = ui.chrome_html(spec)
    assert formats(own) == [("markdown", "📝 Markdown"), ("html", "🌐 HTML")] and "data-save-load" not in own
    assert re.findall(r'data-chrome-action="([a-z]+)">([^<]*)<', menu(own)) == [("midi", "🎼 MIDI"), ("json", "📦 JSON &lt;own&gt;")]
    assert own.count("💾") == 1 and 'data-menu="tool"' not in own                      # one 💾, not two
    assert ".ui-world-rows li[hidden]{display:none}" in ui.component_parts("chrome", {})["css"]   # the chrome's row a page's own key stands in for is gone, not only marked
    other = ui.chrome_html({"tools": {"💾": {"label": "記録", "label_en": "Log", "body": "a page may mean something else by it"}}})
    assert other.count("💾") == 2 and 'data-menu="tool"' in other                       # not a list of formats: it stays the page's
    # a view of a screen brings its formats while it shows, and a framed page's own 💾 becomes that view's rows
    views = ui.chrome_html({"views": {"studio": {"save": [{"label": "🖼 PNG", "key": "png"}]}}})
    assert '<div data-chrome-slot="save"><ul class="ui-world-rows"><li><button type="button" data-chrome-action="png">🖼 PNG</button></li></ul></div>' in views
    framed = ui.render_document(trusted_html="<main></main>" + ui.chrome_rows_script(
        {"tools": {"💾": {"label": "保存", "label_en": "Save", "links": [{"label": "📽 PPTX", "key": "pptx"}]}}}), title="s")
    hosted = ui.chrome_hosting({}, views={"studio": framed})
    assert hosted["views"]["studio"]["save"] == [{"label": "📽 PPTX", "key": "pptx"}] and "tools" not in hosted["views"]["studio"]
    page_own = ui.chrome_hosting({"save": [{"label": "A", "key": "a"}]}, framed)        # the page itself: its 💾 stays among tools, and joins
    assert page_own["save"] == [{"label": "A", "key": "a"}] and re.findall(r'data-chrome-action="([a-z]+)"', menu(ui.chrome_html(page_own))) == ["a", "pptx"]
    for bad in ({"save": [{"label": "x"}]}, {"save": "midi"}, {"views": {"v": {"save": [{"key": "k"}]}}}):
        with pytest.raises(ValueError):
            ui.chrome_validate(bad)
    js = ui.js_source("chrome.js")                                         # made in the page and sent nowhere
    assert "export function pageMarkdown(root)" in js and "schema:'pswb-page-save/1'" in js and "URL.createObjectURL(new Blob([text],{type}))" in js


def test_a_pages_copies_move_into_the_clip_menu():
    """📋 Copies go out too: 📋, beside 💾, holds them with what the page copied or had typed into it (🕘, newest first, by
    session_clip_save's rules) and 🧹. A text field, a link or a button marked ``data-chrome-copy`` gives its row there; ``copyText``
    says what it copied. 📤 is no button of its own: ⋯ shares, so the side is 🗒️ 📂 💾 📋 ⋯."""
    plain = ui.chrome_html({})
    side = plain[plain.index('<div class="ui-world-side">'):]
    clip = re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="clip" hidden>.*?</details>', side, re.S)[0]
    assert 'data-menu="share"' not in plain and "data-clip-held" not in side[:side.index('data-menu="clip"')]
    assert all(len(ui._CHROME_WORDS[w]) == len(ui.CHROME_LANGS) for w in ("clip", "pin", "print", "fullscreen", "share-native", "share-link"))
    assert side.index('data-menu="save"') < side.index('data-menu="clip"') < side.index('data-menu="more"') and "data-share-quote" not in clip
    assert '<ol class="ui-world-rows" data-clip-held></ol>' in clip and 'data-clip-clear hidden' in clip and '<output data-clip-said aria-live="polite"></output>' in clip
    assert len(ui._CHROME_WORDS["clip-clear"]) == len(ui.CHROME_LANGS)
    js = ui.js_source("chrome.js")
    assert js.startswith(ui.shell_js()) and ui._js_take("shelf.js", "sessionClipSave") in js
    assert f"SESSION_CLIP_MAX_ENTRIES={ui.SESSION_CLIP_MAX_ENTRIES},SESSION_CLIP_MAX_CHARS={ui.SESSION_CLIP_MAX_CHARS};" in js
    assert "COPIES='textarea[data-chrome-copy],pre[data-chrome-copy],a[data-chrome-copy],button[data-chrome-copy]'" in js
    assert "keeper('pswb-clip')" in js                                                                # 🕘 kept through a reload
    assert "doc.addEventListener('pswb-copied',keep)" in js and "clipMenu.hidden" not in js and "clipping" not in js   # 💾 stays put, like ⋯
    assert "saving.hidden=!hasRows(saving)&&!potential('[data-chrome-io]')" in js                       # a copy no longer keeps 💾 up
    assert 'document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))' in ui._js_take("ui.js", "copyText")
    marked = lambda html: re.findall(r'<(a|button|textarea|pre)\b[^>]*data-chrome-copy="([^"]+)"', html)
    assert marked(ui.formatlab_html()) == [("button", "Ｍ↓ Base64")]
    assert [label for _, label in marked(ui.photo_html())][:4] == ["▭ Rectangle", "▭ CSV", "🖼 Base64 (data URL)", "🖼 Base64"]


def test_a_pages_own_way_in_and_out_moves_into_the_header():
    """📂 is what a page takes in, beside 💾 (what goes out). A page marks its own controls ``data-chrome-io="label"``: a file input is
    listed in 📂, any other control in 💾, and the chrome works the page's control, so the page's script does not change. The
    components that take or save files say so: 🎞 the GIF maker, 📄 the HTML import, 🧾 the test report."""
    opens = lambda html: re.search(r'<details class="ui-world-menu" name="[^"]+" data-menu="open" hidden>.*?</details>', html, re.S)[0]
    plain = ui.chrome_html({})
    assert "<input" not in opens(plain) and 'data-t="open"' in opens(plain) and '<output data-open-said aria-live="polite"></output>' in opens(plain)
    assert plain.index('data-menu="open"') < plain.index('data-menu="save"') and plain.count("📂") == 1      # 📂 then 💾, one of each
    assert len(ui._CHROME_WORDS["open"]) == len(ui.CHROME_LANGS) == 11
    with pytest.raises(ValueError):
        ui.chrome_validate({"open": [{"label": "invalid"}]})               # open actions require a key or link
    js = ui.js_source("chrome.js")
    assert "root.querySelectorAll('[data-chrome-io],button[data-chrome-share]:not([data-chrome-copy]),'+COPIES)" in js
    assert "src.files=given.files" in js and "src.click()" in js and "a.dataset.chromeShareAction=" in js
    assert ui._js_take("ui.js", "copyText") in js
    assert "opening.hidden=!hasRows(opening)" in js and "input[type=file],.ui-world-lang select" in js
    marked = lambda html: re.findall(r'<(input|a|button)\b[^>]*data-chrome-io="([^"]+)"', html)
    assert marked(ui.gif_maker_html()) == [("input", "🖼 画像"), ("input", "👆 ポインタ画像"), ("a", "🎞 GIF")]
    assert marked(ui.html_import_files()["index.html"].decode("utf-8")) == [("input", "📄 HTML"), ("button", "🧾 結果 JSON")]
    assert marked(ui.report_html()) == [("input", "🧾 テスト結果")]
    # the shared parts that take or save files say so too: a records board, the Python lab and the format lab
    assert marked(ui.records_io(export_label="記録を JSON で保存", import_label="記録を読み込む")) == [("button", "記録を JSON で保存"), ("input", "記録を読み込む")]
    assert marked(ui.formatlab_html()) == [("button", "🗂 作業 JSON"), ("input", "🗂 作業 JSON"), ("button", "🌐 HTML（原本入り）"), ("button", "📝 原稿（slides.md）"),
                                           ("input", "⏱ 計測結果（benchmark.json）"), ("input", "🌐 HTML から原本"), ("input", "🖼 全ページ PNG")]
    lab = ui.pylab_html(**{**PYLAB, "text_label": "📜 TTL（定義）", "accept": ".ttl"})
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
    blocks = ui.markdown_blocks(markdown)
    assert [b["kind"] for b in blocks] == ["quote", "heading", "text", "item", "item", "item", "item", "item", "table", "code", "rule", "heading", "text", "heading",
                                           "table", "text", "rule", "text", "code"]
    assert blocks[0]["text"] == "https://example.test/p · 2026-12-09T02:30:00.123Z" and blocks[1] == {"kind": "heading", "level": 1, "text": "巻物 & Scroll"}
    assert blocks[2]["text"] == "A bold word, aˋb and a link (http://x/docs/x.html).\nNext line *kept*." and blocks[15]["text"] == "絵 [図]"
    assert blocks[4] == {"kind": "item", "depth": 1, "mark": "•", "text": "inner"} and blocks[5]["text"] == "[x] done" and blocks[7]["mark"] == "2."
    assert blocks[8]["rows"] == [["名前", "値"], ["a|b", "1"], ["c", ""], *([text, "-2.50"] for text in numbers)]
    assert blocks[9] == {"kind": "code", "lang": "python", "text": 'def f():\n\n    return "```"'} and blocks[18]["text"] == "く愉悒 眼遅技\n軌枢孩 績嚔惣"
    assert ui.markdown_blocks("") == [] and ui.markdown_blocks("a\r\nb") == [{"kind": "text", "text": "a\nb"}]
    assert ui.markdown_blocks("```\nopen to the end") == [{"kind": "code", "lang": "", "text": "open to the end"}]
    with pytest.raises(ValueError):
        ui.markdown_blocks(None)
    assert node_value('import {markdownBlocks} from "./js/chrome.js";', "data.map(markdownBlocks)", [markdown, "", "a\r\nb", "```\nopen to the end"]) == [
        blocks, [], [{"kind": "text", "text": "a\nb"}], [{"kind": "code", "lang": "", "text": "open to the end"}]]
    js = ui.js_source("chrome.js")
    assert "shownNow().then(shown=>" in js and "view===requested&&act.isConnected" in js
    assert "send(act,{key,...shown})" in js and "blocks:markdownBlocks(markdown)" in js
    assert not any(mark in js for mark in ("w:document", "p:spTree", "[Content_Types]", "worksheet"))


def test_a_settings_row_can_be_a_choice_beside_the_language_and_the_colors():
    """🧾 a row with options is a pull-down in ⚙️, drawn as 🌐 and 🎨 are (its emoji, the words said by the pull-down); picking one sends
    the key and the value, and the page sets what is in effect."""
    notation = {"label": "🧾 Notation", "key": "mode", "options": [{"label": "Modern", "value": "modern"}, {"label": "JSON <raw>", "value": "json"}]}
    spec = {"settings": [{"label": "📱 スマホ版", "href": "./phone/"}, notation]}
    assert ui.chrome_validate(spec)["settings"][1] == notation
    settings = ui.chrome_html(spec)
    settings = settings[settings.index("⚙️"):settings.index("🗒️")]
    choice = '<label class="ui-world-lang">🧾 <select data-chrome-choice="mode" aria-label="Notation" title="Notation"><option value="modern">Modern</option><option value="json">JSON &lt;raw&gt;</option></select></label>'
    assert choice in settings and settings.index("data-ui-theme-switch") < settings.index(choice) < settings.index('<a href="./phone/">')
    assert 'aria-label="表示" title="表示"' in ui.chrome_html({"settings": [{**notation, "label": "表示"}]})   # no emoji: the words show
    for bad in ([{"label": "A", "value": "a"}], [{"label": "A", "value": "a"}] * 2, [{"label": "A", "value": "A b"}, {"label": "B", "value": "b"}], "ab"):
        with pytest.raises(ValueError, match="options are"):
            ui.chrome_validate({"settings": [{**notation, "options": bad}]})
    # A long catalogue (Portfolio notes beside the handbook) still fits one pull-down; 25 does not.
    many = [{"label": f"N{i}", "value": f"n{i}"} for i in range(24)]
    assert len(ui.chrome_validate({"settings": [{**notation, "options": many}]})["settings"][0]["options"]) == 24
    with pytest.raises(ValueError, match="options are"):
        ui.chrome_validate({"settings": [{**notation, "options": many + [{"label": "N24", "value": "n24"}]}]})
    module = ui.js_source("chrome.js")
    assert "send(c,{key:c.dataset.chromeChoice,value:c.value})" in module


def test_settings_ends_with_the_restore_spell_in_eleven_languages():
    """📜 ⚙️ ends with 復活の呪文 (after the page's own rows): the box, 漢 ア あ, 📜 and 🔮, each said in the catalogue's eleven
    languages; no control is offered until a site registers its scope and keys."""
    assert "data-spell-config" not in ui.chrome_html()
    spell = {"scope": "world-test", "keys": ["ui-world:village", "ui-chrome:tools-chrome"]}
    for bad in ({"scope": "", "keys": ["a"]}, {"scope": "a", "keys": []}, {"scope": "a", "keys": ["a", "a"]}, {"scope": "a", "keys": [0]}):
        with pytest.raises(ValueError, match="spell requires"):
            ui.chrome_validate({"spell": bad})
    html = ui.chrome_html({"settings": [{"label": "📱 スマホ版", "href": "./phone/"}], "spell": spell})
    assert 'data-spell-config="{&quot;scope&quot;:&quot;world-test&quot;,' in html
    settings = html[html.index("⚙️"):html.index("🗒️")]
    assert settings.index('<a href="./phone/">') < settings.index('class="ui-chrome-spell"') and settings.count("data-spell=") == 2
    assert '<option value="64">ひらがな</option><option value="kana">ひらがな＋カタカナ</option><option value="128">ひらがな＋カタカナ＋英字</option><option value="4096">all（＋漢字）</option>' in settings
    assert all(len(ui._CHROME_WORDS[k]) == len(ui.CHROME_LANGS) for k in ("spell", "spell-write", "spell-cast", "spell-kinds", "spell-wrong", "spell-failed", "spell-partial"))
    module, records = ui.js_source("chrome.js"), ui.js_source("records.js")
    for name in ("saveText", "saveState", "spellText", "spellBytes"):
        assert module.count(f"function {name}(") == 1 and f"export function {name}(" in records
    lines = records[records.index("const KANA="):records.index("function layoutBits")].replace("export function ", "function ")
    assert lines in module and "localStorage.length" not in module and "ui-spell" not in module   # 📜 a spell it cannot read goes nowhere


def test_artifact_spell_is_declared_once_and_is_not_a_site_setting():
    site = {"scope": "settings", "keys": ["theme"]}
    world = {"scope": "adventure", "keys": ["hero", "world"]}
    music = {"scope": "song", "keys": ["draft"]}
    page = ui.chrome_rows_script({"page_formats": [], "artifact_spell": world})
    spec = ui.chrome_hosting({"page_formats": [], "spell": site}, views={
        "world": page, "other-world": page, "music": ui.chrome_rows_script({"artifact_spell": music})})
    checked = ui.chrome_validate(spec)
    assert checked["views"]["world"]["artifact_spell"] == world
    assert checked["views"]["other-world"]["artifact_spell"] == world  # explicit shared hero/state owner
    html = ui.chrome_html(spec)
    assert html.count('data-artifact-spell>') == 6  # write and cast, each of the three declared views
    assert html.count('data-spell-config=') == 7   # site settings remain distinct
    assert html.count('data-spell="write"') == html.count('data-spell="cast"') == 4
    root = ui.chrome_html(ui.chrome_hosting({}, page))
    assert root.count('data-artifact-spell-root') == 2 and root.count('data-spell-config=') == 2
    assert 'data-page-formats=""' in root
    for bad in ({"scope": "settings", "keys": ["theme"]},
                {"scope": "separate", "keys": ["theme"]},
                {"scope": "adventure", "keys": ["draft"]},
                {"scope": "separate", "keys": ["world"]},
                {"scope": "", "keys": ["draft"]},
                {"scope": "duplicate", "keys": ["draft", "draft"]}):
        with pytest.raises(ValueError, match="spell"):
            ui.chrome_validate({"spell": site, "artifact_spell": world,
                                "views": {"bad": {"artifact_spell": bad}}})


def test_a_spell_restores_only_registered_keys_and_a_page_reads_only_its_schema():
    """🧹 No old name on the way in: a spell spec is exactly {scope, keys} (no aliases from former keys), and a page spec is only
    pswb-page/1 (the web-ui page schema is not read). No one keeps anything under the old names (no players yet)."""
    spell = {"scope": "world-test", "keys": ["theme", "pins"]}
    assert ui.chrome_validate({"spell": spell})["spell"] == spell
    with pytest.raises(ValueError):
        ui.chrome_validate({"spell": {**spell, "aliases": {"former-theme": "theme"}}})
    for schema in ("web-ui-page/1", "pswb-page/2"):
        with pytest.raises(ValueError, match="expected schema pswb-page/1"):
            ui.page_document({"schema": schema, "title": "利用ガイド", "blocks": [{"type": "text", "text": "移行中"}]})
    assert "aliases" not in ui.js_source("chrome.js")


def test_a_page_declares_its_rows_once_and_every_host_places_them():
    """🧰 chrome_rows_script / chrome_rows_of: what a page asks a host's header for (Ironmate's studios: 📋 the shelf, 💻 ⇄ 📱);
    chrome_hosting joins the page's own rows in and gives each view of a screen its rows, drawn as templates the script swaps in."""
    shelf = {"screen": [{"label": "📋 シェルフ", "key": "shelf"}, {"label": "💻 To textual ⇄ 📱 To iconic", "key": "labels"}], "replaces": "#studio-head,#labels-switch"}
    notation = {"settings": [{"label": "🧾 表示", "key": "mode", "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]}],
                "words": {"表示": ["Display", "Affichage", "Visualización", "Exibição", "العرض", "显示", "Вид", "Tampilan", "Anzeige", "Mwonekano"]}}
    framed = "<html><head></head><body>" + ui.chrome_rows_script(shelf) + "<main>studio</main></body></html>"
    page = "<main>front</main>" + ui.chrome_rows_script(notation)
    assert ui.chrome_rows_of(framed)["replaces"] == "#studio-head,#labels-switch" and ui.chrome_rows_of("<main></main>") == {}
    spec = ui.chrome_hosting({"id": "tools", "words": {"GIF工房": ["GIF studio"] * 10}}, page, {"image-studio": framed, "gif": "<main>gif</main>"})
    assert spec["settings"] == notation["settings"] and set(spec["words"]) == {"GIF工房", "表示"} and set(spec["views"]) == {"image-studio"}
    html = ui.chrome_html(spec)
    assert '<template data-chrome-view="image-studio" data-replaces="#studio-head,#labels-switch"><div data-chrome-slot="settings"></div><div data-chrome-slot="more"><ul class="ui-world-rows">' in html
    assert html.index('data-chrome-choice="mode"') < html.index("<template")                  # the page's own row is there from the start
    assert html.count('data-chrome-action="shelf"') == 1 and html.index('data-chrome-action="shelf"') > html.index("<template")
    assert ui.chrome_html({"replaces": "#own-menu"}).startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome lang="ja" data-replaces="#own-menu">')
    for bad, match in (({"views": {"Big": {}}}, "views maps"), ({"views": {"a": {"tools": {}}}}, "view a has"), ({"replaces": "studio"}, "replaces lists"),
                       ({"views": {"a": {"screen": [{"label": "x", "key": "Bad Key"}]}}}, "a key is")):
        with pytest.raises(ValueError, match=match):
            ui.chrome_validate(bad)
    with pytest.raises(ValueError, match="ui-chrome-rows has"):
        ui.chrome_rows_script({"rows": []})
    module = ui.js_source("chrome.js")
    assert "document.addEventListener('ui-chrome-view',e=>host(e.detail?.name,e.detail?.root))" in module and "hide(document,el.dataset.replaces);host(null,document)" in module
    auto = '<template data-chrome-auto="[data-ui-labels-switch]"><div data-chrome-slot="more"><ul class="ui-world-rows"><li><button type="button" data-chrome-action="labels">'
    assert auto in ui.chrome_html({}) and auto in html                            # 💻 ⇄ 📱 needs no declaration: the view holds the switch
    assert "if(k&&auto.includes(t)&&el.querySelector('[data-chrome-hosted] [data-chrome-action=\"'+k+'\"]'))continue" in module   # a declared 💻 wins


def test_views_join_or_frame_each_document_and_one_owner_holds_each_id():
    """🧰 views_html: 🏠 lists the views in order; a joined view brings its <head>'s own parts and its <body> as a template, links rebased
    to the page (a link to itself: its #name), the shared sheet left to the page; a framed app (one with its own CSP, unless told) runs
    whole in a srcdoc frame whose files load from the root, whose #links stay in it and whose links to the page's views open them
    there. One owner per id."""
    from html import unescape
    views = ui._JS["views.js"]                                # 🖼 only the view's own frame makes it a framed app: a joined view may hold a frame
    assert views.count("(framed)") == 4 and "framed='iframe.ui-view-frame'" in views and "('iframe')" not in views
    assert "v.hidden=v.inert=off" in views and "s.disabled=off" in views          # 💤 a view not shown is hidden, inert and unstyled
    assert "v.replaceChildren(parked.get(v))" in views and "d.close()" in views and "m.pause()" in views   # 🖼 its frame unloads; its dialogs close, its media pause
    gif = ('<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>🎞 GIF工房</title><style>' + ui.bundled_css() + '.g{}</style>'
           '<link rel="icon" href="x.png"></head><body class="ui-elements"><main id="gif-main"><a href="./">↺</a><a href="./?w=8">8</a>'
           '<img src="../media/a.gif"></main><script type="module" src="./gif.js"></script></body></html>')
    nested_policy = '<meta http-equiv="Content-Security-Policy" content="default-src none">'
    head_script = '<script type="module">const nested = `' + nested_policy + '`;</script>'
    app = ('<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="script-src \'self\'"><title>App</title>'
           + head_script + '</head><body>'
           '<a href="#part">part</a><section id="part">p</section><a href="../#gif">🎞</a><a href="https://me.example/tools/#gif">abs</a>'
           '<a href="https://other.example/">↗</a><a href="./other.html">file</a><script src="app.js"></script></body></html>')
    page = ui.views_html([{"source": "tools/#gif", "document": gif, "about": "画像を並べて GIF に。端末の中で。"},
                          {"source": "tools/app/index.html", "document": app, "title": "🖼️ 工房"}],   # 🔒 its own CSP: framed
                         site="https://me.example/", home={"title": "🧰 Tools", "heading": "🧰 Tools", "about": "ひとつの画面。"}, reserved=("door",))
    told = ui.views_html([{"source": "tools/app/index.html", "document": app, "framed": False}, {"source": "tools/#gif", "document": gif, "framed": True}])
    assert "<iframe" in told[told.index('<section id="gif"'):] and "<iframe" not in told[told.index('<section id="app"'):told.index('<section id="gif"')]
    assert page.startswith('<section id="home" data-ui-view data-title="🧰 Tools" data-about="[&quot;ひとつの画面。&quot;]">')
    assert '<ul class="ui-view-index"><li><a href="#gif">🎞 GIF工房</a></li><li><a href="#app">🖼️ 工房</a></li></ul>' in page
    joined = page[page.index('<section id="gif"'):page.index('<section id="app"')]
    assert joined.startswith('<section id="gif" class="ui-elements" data-ui-view data-title="🎞 GIF工房" data-about="[&quot;画像を並べて GIF に。&quot;, &quot;端末の中で。&quot;]" hidden><template><style>.g{}</style>')
    assert ui.bundled_css() not in joined and "<title>" not in joined and 'rel="icon"' not in joined and "<meta" not in joined
    assert '<a href="#gif">↺</a><a href="./?w=8">8</a><img src="./../media/a.gif">' in joined and '<script type="module" src="./gif.js">' in joined
    framed = unescape(page[page.index('srcdoc="') + 8:page.index('"></iframe>')])
    assert '<section id="app" data-ui-view data-title="🖼️ 工房" data-routes="part" hidden><template><iframe class="ui-view-frame" title="🖼️ 工房"' in page
    assert head_script in framed
    assert framed.index('<base href="./app/">') < framed.index("Content-Security-Policy")         # before its own CSP, which governs what follows
    assert '<a href="#part">' in framed and '<a target="_top" href="/tools/#gif">🎞</a><a target="_top" href="/tools/#gif">abs</a>' in framed
    assert '<a target="_top" href="https://other.example/">' in framed and '<a target="_top" href="/tools/app/other.html">' in framed
    assert '<script src="/tools/app/app.js"></script>' in framed
    with pytest.raises(ValueError, match="the b view shares ids"):
        ui.views_html([{"source": "tools/#a", "document": '<p id="x"></p>'}, {"source": "tools/#b", "document": '<p id="x"></p>'}])
    with pytest.raises(ValueError, match="shares ids"):
        ui.views_html([{"source": "tools/#a", "document": '<p id="door"></p>'}], reserved=("door",))
    other = ui.views_html([{"source": "tools/b/index.html", "document": '<p id="x"></p>', "repository": "me/b"}, {"source": "tools/#a", "document": '<p id="x"></p>'}])
    assert "⏸ この道具は id がほかとぶつかる" in other and "https://github.com/me/b" in other    # another repository's (listed first): ⏸, not a broken page
    missing = ui.views_html([{"source": "tools/c/index.html", "document": None, "repository": "me/c", "title": "🧪 道具"}])
    assert "⏸ この道具は、このビルドでは作っていない。" in missing and "https://github.com/me/c" in missing   # ⏸ a tool this build did not make
    assert ui.name_overlay("🧪 道具", "<title>🧪 道具</title>" + missing[missing.index('<section id="c"'):]) == []   # 🏷 under its one name
    with pytest.raises(ValueError, match="no document"):
        ui.views_html([{"source": "tools/#a", "document": ""}])
    with pytest.raises(ValueError, match="distinct lowercase names"):
        ui.views_html([{"source": "tools/#a", "document": ""}, {"source": "tools/#a", "document": ""}])
    assert ui.view_name("tools/a/b/index.html") == "a-b" and ui.view_name("guide/x.html", at="guide/index.html") == "x"
    parts = ui.component_parts("views", [{"source": "tools/#a", "document": "<p>a</p>"}])
    assert ".ui-view-frame{" in parts["css"] and "export function bindViews()" in parts["js"]
    assert parts["js"].rstrip().endswith('if(typeof document==="object"&&document.querySelector("[data-ui-view]"))bindViews();')   # 🔁 binds on load
    assert "document.dispatchEvent(new CustomEvent('ui-chrome-view'" in parts["js"] and "'ui-view-frame'" in parts["js"]


def test_a_shared_sheet_or_module_is_said_once_on_a_page_and_in_its_views():
    """🧹 #689: a stylesheet source or a browser module that two parts (or two views) bring is emitted once where the page shares it.
    A view keeps only what is its own; a sheet in a view binds when it first opens (sheet.js serves the whole page)."""
    from pswlib.sfx import effect_html
    sheet_js = ui.js_source("sheet.js")
    front = (ROOT / "ui.html").read_text(encoding="utf-8")                   # 🎛️ the bundle: each source once, one rule per door select
    assert all(front.count(text.strip()) == 1 for text in pysaiyanweboo._CSS.values() if text.strip()) and front.count(".ui-door-foot select{") == 1
    # 🎨 render_document: tabs_css() joined with a fragment that carries it too
    page = ui.render_document(css=ui.tabs_css() + ui.page_fragment_css('<div data-ui-tabs></div><dl class="ui-kv">') + ".x{}")
    assert page.count(".ui-tab-panel{display:none}") == 1 and page.count(".ui-kv{") == 1 and ".x{}" in page
    # 🪟 add_part: a manual's sheet and the header's chat, in either order: sheet.js once; the chrome keeps the helper it calls (once)
    host = ui.render_document(css=ui.bundled_css(), trusted_html="<main></main>")
    manual = ui.component_parts("sheet", "<p>x</p>", id="m", title="M")
    chat = ui.component_parts("chrome", {"tools": {"🗨": {"label": "Talk", "chat": {}}}})
    for first, second in ((manual, chat), (chat, manual)):
        both = ui.add_part(ui.add_part(host, first), second)
        modules = re.findall(r'<script type="module">(.*?)</script>', both, re.S)
        assert both.count("const FOCUSABLE=") == 1 and both.count("export function bindSheets(") == 1 and both.count("PSWB sheet") == 1
        assert all(m.count("function once(") == 1 for m in modules if "once(" in m.replace("function once(", ""))   # 🔗 each caller declares it
    once = ui.add_part(host, manual)
    assert ui.add_part(once, {"js": manual["js"]}) == once                                       # 📦 the same module again: nothing added
    inert = ui.add_part(host, {"html": f'<template><script type="module">{sheet_js}</script></template>'})
    assert ui.add_part(inert, manual).count(sheet_js) == 2                                       # 💤 a <template>'s copy is its own
    # 🧰 views: each view's shared sources, sheet.js and repeated modules leave its <template>; what it shares with others comes once
    def tool(key, cards=()):
        page = ui.page_document({"schema": "pswb-page/1", "title": key, "blocks": [{"type": "kv", "rows": [["k", "v"]]}]})
        page = page.replace("</main>", "".join(effect_html(e, id=f"{key}-{e}", module_base="./pswb", wav=f"{e}.wav") for e in cards) + "</main>")
        return ui.add_part(page, ui.component_parts("sheet", "<p>x</p>", id=f"{key}-manual", title="?"))
    views = [{"source": "tools/#a", "document": tool("a", ("clink", "tone", "glass"))}, {"source": "tools/#b", "document": tool("b")}]
    parts = ui.component_parts("views", views)
    templates = re.findall(r"<template>(.*?)</template>", parts["html"], re.S)
    assert len(templates) == 2 and all('data-ui-sheet>' in t and '<dl class="ui-kv">' in t for t in templates)   # each keeps its own markup
    for t in templates:
        assert sheet_js not in t and ".ui-kv{" not in t and "@layer base,components,theme" not in t and ".ui-sheet{" not in t
    assert templates[0].count("import {Sfx") == 1 and templates[0].count("data-sfx-effect=") == 3               # 💥 three cards, one module
    assert parts["css"].count(".ui-kv{") == 1 and parts["js"].count("const FOCUSABLE=") == 1 and "export function bindViews()" in parts["js"]
    plain = ui.component_parts("views", [{"source": "tools/#c", "document": "<p>c</p>"}])
    assert "FOCUSABLE" not in plain["js"] and ".ui-kv{" not in plain["css"]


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
    result = ui.views_html([{"source": "tools/#preview-host", "document": page}])
    assert 'class="ui-view-frame"' not in result
    assert 'data-title="Host"' in result
    assert head_script in result and body_script in result
    assert '<meta charset="utf-8">' not in result and '<title>Host</title>' not in result
    assert 'href="host.png"' not in result


def test_every_word_the_chrome_brings_is_in_eleven_languages():
    """🌐 The catalogue: every word in all eleven languages (a format keeps its {0} in each), every key a part writes is in it, a
    catalogue word in a link's label is found (formats are not), and the languages a page, a board item or a door page can carry."""
    ui = pysaiyanweboo
    codes = [code for code, _ in ui.CHROME_LANGS]
    assert all(len(row) == len(codes) == 11 and all(w.strip() for w in row) for row in ui._CHROME_WORDS.values())
    for key in ("in", "about"):
        assert all("{0}" in w for w in ui._CHROME_WORDS[key]), key
    spec = {"schema": "pswb-page/1", "title": "ガイド", "description": "説明。", "blocks": [{"type": "heading", "text": "見出し"}]}
    page = ui.add_back_nav(ui.page_document(spec), "myon-bioinformatics/xprobe", chrome=True)
    stand_in = ui.add_site_chrome("<!doctype html><html><head><title>T</title></head><body><main></main></body></html>", [{"label": "🏠 ポートフォリオ", "href": "https://x.test/"}])
    keys = set(re.findall(r'data-t="(\w+)"', page + stand_in))
    assert keys >= {"home", "settings", "language", "theme", "blink", "links", "size"} and keys <= set(ui._CHROME_WORDS) and "data-tx" not in page
    module = ui.js_source("chrome.js")
    catalogue = json.loads(re.search(r"CHROME_TEXT=(\{.*?\});", module)[1])
    assert not set(ui._CHROME_WORDS) & set(ui._PAGE_WORDS) and set(catalogue) == (set(ui._CHROME_WORDS) | set(ui._PAGE_WORDS)) - {"about", "about2"}
    assert all(len(row) == 11 and all(w.strip() for w in row) for row in ui._PAGE_WORDS.values())          # the body's words: eleven languages too
    for key, row in ui._PAGE_WORDS.items():                                                       # a format keeps its {0} {1} in each language
        assert {frozenset(re.findall(r"\{\d\}", w)) for w in row} == {frozenset(re.findall(r"\{\d\}", row[0]))}, key
    assert ui.STEP_STATUSES[0] == ("todo", "調査中") and ui.STEP_LABELS["filter"] == ui.STEP_LABELS["status"] == "状態" and ui.STEP_LABELS["record"] == "再現記録"
    carried = lambda built: set(json.loads(re.search(r"CHROME_TEXT=(\{.*?\});", built.split("bindChrome")[0].rsplit("const CHROME_LANGS=", 1)[1])[1]))
    assert carried(page) == set(ui._CHROME_WORDS) - {"about", "about2"}                            # a page carries only the body's words it holds:
    steps = {"type": "runbook", "books": [{"label": "b", "runbook": {"key": "k/b", "steps": [{"id": "a", "title": "t", "command": "c", "run": True}]}}]}
    with_book = ui.add_back_nav(ui.page_document({**spec, "blocks": [steps]}), "myon-bioinformatics/xprobe", chrome=True)
    assert {"record", "state-todo", "copy", "loaded", "run"} <= carried(with_book) - set(ui._CHROME_WORDS) and "feat-name" not in carried(with_book)
    # 🧰🌍 shell_js: the script a world and the chrome share; a world's words join the catalogue, a page given holds only its body words
    shell = ui.shell_js({"pet": ["なでる"] + ["Pet"] * 10}, page="")
    assert module.startswith(ui.shell_js()) and set(json.loads(re.search(r"CHROME_TEXT=(\{.*?\});", shell)[1])) == set(ui._CHROME_WORDS) - {"about", "about2"} | {"pet"}
    assert all(f"export {kind} {name}" in shell for kind, name in (("function", "addWords"), ("const", "sayIn"), ("function", "sayAround"), ("function", "bindBoard")))
    assert "bindChrome" not in shell and "bindTheme" not in shell
    with pytest.raises(ValueError, match="words maps a key"):
        ui.shell_js({"pet": ["なでる", "Pet"]})
    assert (ui.chrome_word("home"), ui.chrome_word("home", "fr"), ui.chrome_word("in", "en", 5), ui.chrome_word("record", "de")) == ("ホーム", "Accueil", "in 5 min", "Ihr Protokoll")
    assert ui.page_language(page) == "ja" and ui.page_language("<html><body><main><p>Pick a template and send.</p><pre>日本語</pre></main></body></html>") == "en"
    assert ui.chrome_validate({"lang": "ar"})["lang"] == "ar" and '<option value="ar" lang="ar" selected>' in ui.chrome_html({"lang": "ar"})
    assert ui.chrome_validate({"board": {"items": [{"text": "🏠 家", "labels": {"en": "🏠 Home"}}]}})["board"]["items"][0]["labels"] == {"en": "🏠 Home"}
    door = {"schema": ui.DOOR_SCHEMA, "pages": [{"emoji": "🏠", "label": "家", "href": "./", "labels": {"en": "Home", "fr": "Maison"}}], "k": 0}
    assert ui.door_validate(door)["pages"][0]["labels"] == {"en": "Home", "fr": "Maison"}
    for bad, word in (({"lang": "xx"}, "lang is one of"), ({"board": {"items": [{"text": "a", "labels": {"ja": "a"}}]}}, "labels maps"),
                      ({"board": {"items": [{"text": "a", "labels": {"en": ""}}]}}, "labels must be")):
        with pytest.raises(ValueError, match=re.escape(word)):
            ui.chrome_validate(bad)
    with pytest.raises(ValueError, match="labels maps"):
        ui.door_validate({**door, "pages": [{**door["pages"][0], "labels": {"xx": "?"}}]})
    words = {"GIF工房": ["GIF studio", "Atelier GIF", "Taller GIF", "Oficina GIF", "استوديو GIF", "GIF 工坊", "Студия GIF", "Studio GIF", "GIF-Werkstatt", "Studio ya GIF"]}
    assert ui.chrome_validate({"words": words})["words"] == words and 'data-words="{&quot;GIF工房&quot;:[&quot;GIF studio&quot;' in ui.chrome_html({"words": words})
    for bad in ({"GIF工房": ["one"]}, {"": words["GIF工房"]}, {f"w{i}": words["GIF工房"] for i in range(65)}, ["GIF工房"]):
        with pytest.raises(ValueError):
            ui.chrome_validate({"words": bad})
    plain = ui.add_part(ui.render_document(trusted_html="<main><p>x</p></main>", title="t"), ui.component_parts("chrome"), at="top")
    assert carried(plain) == set(ui._CHROME_WORDS) - {"about", "about2"}                            # add_part keeps a page's body words only


COORD_SPEC = {"id": "map", "point": {"lat": 35.68134, "lon": 139.7665, "label": "東京駅"}, "radius": 100, "pins": "site-map-pins/1", "share": True,
              "places": [{"id": "tokyo-station", "label": "東京駅 <丸の内>", "lat": 35.68134, "lon": 139.7665, "href": "#cities-spot-station"},
                         {"id": "tokyo-tower", "label": "東京タワー", "lat": 35.658581, "lon": 139.745433}],
              "words": {"title": "📍 地点", "pin": "📌 ピン留め", "r0": "地点のみ", "valid": "有効です。", "radius": "半径: {n} m"}}


def test_the_coordinate_tool_takes_places_pins_and_share_from_a_spec():
    """📍 coordinates_html(spec): both forms use the same workspace; a spec adds the list of places, 📌 pins, open / copy / share and
    the words of another language, each only when asked for. Everything is escaped and the fields' ids follow ``id``."""
    plain = ui.coordinates_html()
    assert plain.startswith('<section class="ui-panel ui-coord" id="coord" data-ui-coord><h2>Coordinates</h2>') and plain.endswith("<dl data-out></dl></div></div></section>")
    assert plain == ui.component_parts("coordinates")["html"] == ui.coordinates_html(None)
    for word in ("data-words", "data-places", "data-pins", "data-link", "data-name", "data-open", "data-share", "<details", 'value="0"'):
        assert word not in plain, word
    assert plain.count('type="radio"') == 6 and 'value="100" checked' in plain and 'value="35.681236"' in plain
    full = ui.coordinates_html(COORD_SPEC)
    assert full.startswith('<section class="ui-panel ui-coord" id="map" data-ui-coord data-words=') and '<h2>📍 地点</h2>' in full
    assert ' translate="no"' in full[:full.index(">")] and "translate" not in plain            # 🌐 its own words stay its own (a chrome would read 地点 as "places")
    assert 'data-pins="site-map-pins/1" data-link>' in full and '<option value="tokyo-station">東京駅 &lt;丸の内&gt;</option>' in full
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
        only = ui.coordinates_html(spec)
        assert part in only and sum(word in only for word in ("data-place>", "data-pins-list", "data-share-text")) == 1, part
    assert "data-name" not in ui.coordinates_html({"places": COORD_SPEC["places"]}) and "data-link" not in ui.coordinates_html({"words": {"title": "T"}})
    assert ui.coordinates_validate(None)["point"] == {"lat": 35.681236, "lon": 139.767125, "label": ""} and "pins" not in ui.coordinates_validate({})
    assert "bindCoordinates" in ui.component_document("coordinates", COORD_SPEC) and 'id="map-share"' in ui.component_document("coordinates", COORD_SPEC)
    for bad in ([], {"extra": 1}, {"id": "Map"}, {"words": {"a": ""}}, {"words": {"a": "x" * 121}}, {"radius": 50}, {"radius": True}, {"share": 1}, {"pins": "My Pins"},
                {"point": {"lat": 91, "lon": 0}}, {"point": {"lat": "35", "lon": 139}}, {"point": {"lat": 35, "lon": 139, "zoom": 1}}, {"places": {}},
                {"places": [{"id": "a", "label": "", "lat": 0, "lon": 0}]}, {"places": [{"id": "a", "label": "A", "lat": 0, "lon": 181}]},
                {"places": [{"id": "a", "label": "A", "lat": 0, "lon": 0, "href": "javascript:alert(1)"}]}, {"places": [{"id": "a", "label": "A", "lat": True, "lon": 0}]},
                {"places": [{"id": "a", "label": "A", "lat": 0, "lon": 0}] * 2}, {"places": [{"id": f"p{i}", "label": "A", "lat": 0, "lon": 0} for i in range(201)]}):
        with pytest.raises(ValueError):
            ui.coordinates_validate(bad)


def test_node26_the_coordinate_tools_pins_links_and_distances():
    """📍 coordinates.js: the distance between two points equals Python's haversine, a pin is checked before it is kept, and the link to a
    point carries it in the address (and another #fragment for a place of the same page)."""
    node26()
    points = [(35.681236, 139.767125, 35.658581, 139.745433), (0.0, 0.0, 0.0, 180.0), (89.9, 10.0, -89.9, -170.0), (51.5007, -0.1246, 48.8584, 2.2945), (35.0, 139.0, 35.0, 139.0)]

    def haversine(a, b, c, d):
        h = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
        return 2 * ui.EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, h))))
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


def test_the_chrome_sheet_is_plain_and_its_module_asks_the_network_for_nothing():
    css, js = ui.css_source("chrome.css"), ui.js_source("chrome.js")
    assert "@layer" not in css and ".ui-chrome .ui-world-side{" in css and "@keyframes ui-board-scroll{" in css
    track = re.search(r":where\(\.ui-chrome\) \.ui-board-track\{([^}]*)\}", css)[1]         # 🌫 the ticker's ends fade, never a hard cut (#627)
    assert "overflow:hidden" in track and "padding-inline:16px" in track and "mask-image:linear-gradient(90deg,transparent,#000 16px," in track
    reduced = css[css.index("@media(prefers-reduced-motion:reduce){:where(.ui-chrome)"):]   # ⏸️ standing still, it scrolls sideways instead
    assert ":where(.ui-chrome) .ui-board-track{overflow-x:auto}}" in reduced
    assert ".ui-chrome[data-motion-paused] .ui-board-track{overflow-x:auto}" in css
    selectors = [part for head in re.findall(r"(?:^|(?<=[{}]))([^{}@]+)(?=\{)", css) if head not in ("from", "to")
                 for part in re.sub(r"\((?:[^()]|\([^()]*\))*\)", "()", head.replace(":where(.ui-chrome)", "§")).split(",")]   # commas inside :has(…) stay
    assert selectors and all(s.startswith(("§", ".ui-chrome")) for s in selectors), [s for s in selectors if not s.startswith(("§", ".ui-chrome"))]
    assert ":where(.ui-chrome).ui-world-head{" in css                         # the root is .ui-chrome.ui-world-head: no space there
    for map_only in (".ui-floor", ".ui-spot", ".ui-player", ".ui-sheet{", ".ui-world-view", ".ui-world-dpad", ".ui-prop"):
        assert map_only not in css, map_only
    for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "sessionStorage", "indexedDB", "cookie", "import("):
        assert word not in js, word
    assert sorted(set(re.findall(r"save\(\{(\w+)", js))) == ["fav", "lang"] and "'ui-chrome:'+el.id" in js      # ⭐ and 🌐,
    # 💾 keeper: itself, the shell, 🎨, 📜 restore and write, then 💾's state (the same registered keys) and 📂 its way back
    assert re.findall(r"keeper\((\w+)\)", js) == ["key", "slot", "key", "key", "k", "k", "key"] and 'key="pswb-theme"' in js
    assert js.startswith('const CHROME_LANGS=["ja","en",') and "export function bindChrome" in js
    page = ui.add_part(ui.render_document(trusted_html="<main><h1>t</h1></main>", title="t", css=ui.bundled_css()),
                       ui.component_parts("chrome", CHROME), at="top", scope=".ui-chrome")
    assert re.search(r'<body[^>]*><div class="ui-chrome ui-world-head"', page) and page.rstrip().endswith("bindChrome();\n</script></body></html>")


def test_board_clock_projects_one_observed_instant():
    cases = [[0, 0, "00:00:00"], [86399, 540, "08:59:59"],
             [1800000000.7, -210, "04:30:00"], [86399.75, 345, "05:44:59"]]
    assert [ui.board_clock(n, o)["clock"] for n, o, _ in cases] == [c[2] for c in cases]
    for n, o in [(True, 0), (float("nan"), 0), (float("inf"), 0), (-1, 0), (0, 841), (0, True), (0, .5)]:
        with pytest.raises(ValueError):
            ui.board_clock(n, o)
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
    """The board's clock in seconds, explicit menu dismissal, 🗒️ this page and its sections, ⭐ of another page kept (unsafe entries dropped), ⋯ ⬇️, ⏯️."""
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
assert.deepEqual(bindChrome(),[el]);  // bound once
console.log('ok');
"""
    cases = [[0, 0, "00:00:00"], [86399, 540, "08:59:59"], [1800000000.7, -210, "04:30:00"], [59, 0, "00:00:59"]]
    assert node_js(f"const data={json.dumps(cases)};\n" + harness.replace("import assert", "\nimport assert", 1)).stdout.strip() == "ok"


def test_scroll_regions_are_marked_in_python_and_enhanced_by_one_module():
    row = ui.scroll_html("<button>a</button><button>b</button>", label='Views "top"', id="views")
    assert row == '<div class="ui-shell-scroll" data-ui-scroll="row" data-scroll-label="Views &quot;top&quot;" id="views"><button>a</button><button>b</button></div>'
    assert 'data-ui-scroll="table"' in ui.scroll_html("<table></table>", label="Records", kind="table")
    for bad in ({"kind": "grid"}, {"label": " "}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.scroll_html("<p></p>", **{"label": "x", **bad})
    module, sheet = ui.js_source("scroll.js"), ui.css_source("scroll.css")
    assert "export function bindScroll" in module and module.rstrip().endswith('if(typeof document!=="undefined")bindScroll();')
    assert "fetch(" not in module and "localStorage" not in module                       # nothing sent, nothing stored
    for name in ("ui-scroll-row", "ui-scroll-table", "ui-scroll-arrow", "ui-scroll-bar", "ui-scroll-top", "ui-scroll-left", "ui-scroll-over"):
        assert name in module and "." + name in sheet                                     # every class the module sets has a rule
    assert "#" not in sheet.replace("#{", "")                                             # colours are tokens only
    assert sheet in ui.bundled_css()


def test_toast_region_keeps_its_live_lines_and_the_module_shows_and_closes():
    """🍞 toast_html (#269 07): a polite status line and an alert line that are always there, an empty list, and the close words for toast.js."""
    assert ui.toast_html() == (
        '<section class="ui-toasts" data-ui-toasts aria-label="通知" data-ui-toast-close="閉じる"><p class="ui-visually-hidden" role="status" aria-live="polite" data-ui-toast-polite></p>'
        '<p class="ui-visually-hidden" role="alert" data-ui-toast-alert></p><ol class="ui-toast-list" data-ui-toast-list></ol></section>')
    assert ui.toast_html(label='"N"', close="<x>", id="news").startswith(
        '<section class="ui-toasts" data-ui-toasts aria-label="&quot;N&quot;" data-ui-toast-close="&lt;x&gt;" id="news">')
    for kwargs in ({"label": ""}, {"close": " "}, {"label": 1}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.toast_html(**kwargs)
    sheet, module = ui.css_source("toast.css"), ui.js_source("toast.js")
    assert sheet in ui.bundled_css() and "#" not in sheet and "animation" not in sheet and "transition" not in sheet   # tokens only, nothing moves
    assert "min-width:44px;min-height:44px" in sheet and "pointer-events:none" in sheet
    assert "export function showToast(" in module and "export function toastTimeout(" in module and 'addEventListener("ui-toast"' in module
    assert "MIN_MS=6000,PER_CHARACTER_MS=80,MAX_MS=20000" in module and "textContent" in module and "innerHTML" not in module   # text, never markup
    assert ui.COMPONENTS["toast"] == {"html": "toast_html", "css": ("shared.css", "toast.css"), "js": ("toast.js",)}


def test_the_dial_is_a_registered_component():
    assert ui.css_source("dial.css") == "@layer components{" + ui.DIAL_CSS + "}" and ui.css_source("dial.css") in ui.bundled_css()
    assert ui.js_source("dial.js").rstrip().endswith('if(typeof document!=="undefined")bindDial();')
    parts = ui.component_parts("dial", "zoom", minimum=0.1, maximum=4, step=0.05, value=1)
    assert parts["html"] == ui.dial_html("zoom", minimum=0.1, maximum=4, step=0.05, value=1)


def test_the_stage_keeps_its_ratio_and_pins_with_css_alone():
    """🖼️ stage_html: a ratio and a label, pinned by default; STAGE_CSS fills svg/img/canvas/video and leaves the rest as overlays. No module."""
    assert ui.stage_html("<svg></svg>", label='Slide "1"', ratio=(4, 3), id="s") == (
        '<div class="ui-stage" role="region" aria-label="Slide &quot;1&quot;" data-ui-stage="pinned" style="--ui-stage-w:4;--ui-stage-h:3" id="s"><svg></svg></div>')
    assert ui.stage_html("<p></p>", label="Photo", pin=False) == '<div class="ui-stage" role="region" aria-label="Photo" data-ui-stage="free"><p></p></div>'  # 16:9: no style attribute
    for bad in ({"ratio": (16, 0)}, {"ratio": (16.0, 9)}, {"label": " "}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.stage_html("<p></p>", **{"label": "x", **bad})
    sheet = ui.css_source("stage.css")
    assert sheet == "@layer components{" + ui.STAGE_CSS + "}" and sheet in ui.bundled_css() and ui.COMPONENTS["stage"]["js"] == ()
    assert "position:sticky" in sheet and "aspect-ratio:var(--ui-stage-w)/var(--ui-stage-h)" in sheet and "#" not in sheet   # colours are tokens only


def test_skeleton_keeps_the_outline_of_what_is_coming():
    """🦴 skeleton_html (#269 06): an aria-busy box that says its label, aria-hidden bars of text height, an optional 16:9 block; CSS only."""
    assert ui.skeleton_html() == (
        '<div class="ui-skeleton" aria-busy="true"><span class="ui-visually-hidden">読み込み中…</span>'
        + '<span class="ui-skeleton-line" aria-hidden="true"></span>' * 3 + '</div>')
    card = ui.skeleton_html(lines=1, media=True, label="<b>写真</b>", id="photo")
    assert card == ('<div class="ui-skeleton" aria-busy="true" id="photo"><span class="ui-visually-hidden">&lt;b&gt;写真&lt;/b&gt;</span>'
                    '<span class="ui-skeleton-media" aria-hidden="true"></span><span class="ui-skeleton-line" aria-hidden="true"></span></div>')
    assert ui.skeleton_html(lines=20).count("ui-skeleton-line") == 20
    for kwargs in ({"lines": 0}, {"lines": 21}, {"lines": True}, {"lines": 2.0}, {"media": 1}, {"label": " "}, {"label": None}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.skeleton_html(**kwargs)
    sheet = ui.css_source("skeleton.css")
    assert sheet in ui.bundled_css() and "#" not in sheet and "animation" not in sheet and "aspect-ratio:16/9" in sheet   # tokens only, nothing moves
    assert ui.COMPONENTS["skeleton"] == {"html": "skeleton_html", "css": ("shared.css", "skeleton.css"), "js": ()}


def test_the_status_line_is_a_live_region_that_keeps_its_height():
    """📣 status_html: one line of news (what the page just did, or what went wrong), text never markup; CSS only, no module."""
    assert ui.status_html() == '<p class="ui-status" role="status" aria-live="polite" data-ui-status-line></p>'
    assert ui.status_html("ピン留めしました。", id="map-status") == (
        '<p class="ui-status" role="status" aria-live="polite" data-ui-status-line id="map-status">ピン留めしました。</p>')
    assert ui.status_html("<b>bad</b>", tone="error") == (
        '<p class="ui-status" role="alert" data-ui-status-line data-ui-tone="error">&lt;b&gt;bad&lt;/b&gt;</p>')
    for kwargs in ({"tone": "warn"}, {"id": "a b"}):
        with pytest.raises(ValueError):
            ui.status_html("x", **kwargs)
    with pytest.raises(ValueError):
        ui.status_html(1)
    sheet = ui.css_source("status.css")
    assert sheet == "@layer components{" + ui.STATUS_CSS + "}" and sheet in ui.bundled_css() and ui.COMPONENTS["status"]["js"] == ()
    assert "min-height:1.5em" in sheet and "var(--ui-danger)" in sheet and "#" not in sheet   # colours are tokens only


def test_busy_indicator_is_a_status_line_beside_an_aria_busy_region():
    """⏳ busy_html (#269 04): the status line stands outside the aria-busy region, so its words are read; off says the done text; a still mark."""
    assert ui.busy_html() == (
        '<div class="ui-busy" data-ui-busy="on" data-ui-busy-label="読み込み中…" data-ui-busy-done=""><p class="ui-busy-status" role="status" aria-live="polite">'
        '<span class="ui-busy-mark" aria-hidden="true">⏳</span><span data-ui-busy-text>読み込み中…</span></p>'
        '<div class="ui-busy-body" aria-busy="true" data-ui-busy-body></div></div>')
    off = ui.busy_html("<b>保存中</b>", trusted_html="<ul><li>a</li></ul>", busy=False, done="保存しました", id="save")
    assert off == (
        '<div class="ui-busy" data-ui-busy="off" data-ui-busy-label="&lt;b&gt;保存中&lt;/b&gt;" data-ui-busy-done="保存しました" id="save">'
        '<p class="ui-busy-status" role="status" aria-live="polite"><span class="ui-busy-mark" aria-hidden="true" hidden>⏳</span>'
        '<span data-ui-busy-text>保存しました</span></p><div class="ui-busy-body" aria-busy="false" data-ui-busy-body><ul><li>a</li></ul></div></div>')
    for args, kwargs in (((" ",), {}), ((1,), {}), ((), {"done": None}), ((), {"trusted_html": 1}), ((), {"busy": 1}), ((), {"id": "a b"})):
        with pytest.raises(ValueError):
            ui.busy_html(*args, **kwargs)
    sheet, module = ui.css_source("busy.css"), ui.js_source("busy.js")
    assert sheet in ui.bundled_css() and "#" not in sheet and "animation:none" in sheet and "@keyframes" not in sheet   # tokens only, nothing moves
    assert "export function setBusy(" in module and 'addEventListener("ui-busy"' in module
    assert ui.COMPONENTS["busy"] == {"html": "busy_html", "css": ("busy.css",), "js": ("busy.js",)}


def test_progress_bar_is_a_labelled_native_progress_written_as_given():
    """📊 progress_html (#269 05): value / maximum as given (never rounded), indeterminate without a value, and the checks on both numbers."""
    assert ui.progress_html("コピー", id="copy", value=3, maximum=10) == (
        '<div class="ui-progress" data-ui-progress><label for="copy">コピー</label><progress class="ui-progress-bar" id="copy" max="10" value="3">3 / 10</progress>'
        '<output class="ui-progress-text" for="copy" aria-hidden="true">3 / 10</output></div>')
    assert 'max="1" value="0.30000000000000004">0.30000000000000004 / 1<' in ui.progress_html("x", id="x", value=0.1 + 0.2)   # not rounded
    assert 'value="0">0 / 1<' in ui.progress_html("x", id="x", value=0)
    assert ui.progress_html("<i>待ち</i>", id="wait") == (
        '<div class="ui-progress" data-ui-progress><label for="wait">&lt;i&gt;待ち&lt;/i&gt;</label><progress class="ui-progress-bar" id="wait" max="1"></progress>'
        '<output class="ui-progress-text" for="wait" aria-hidden="true"></output></div>')                       # indeterminate: no value
    for args, kwargs in ((("",), {"id": "x"}), ((1,), {"id": "x"}), (("x",), {"id": "a b"}), (("x",), {"id": "x", "value": True}),
                         (("x",), {"id": "x", "value": float("nan")}), (("x",), {"id": "x", "maximum": float("inf")}), (("x",), {"id": "x", "maximum": 0}),
                         (("x",), {"id": "x", "value": -1}), (("x",), {"id": "x", "value": 2, "maximum": 1}), (("x",), {"id": "x", "value": "1"})):
        with pytest.raises(ValueError):
            ui.progress_html(*args, **kwargs)
    assert "export function setProgress(" in ui.js_source("busy.js") and ".ui-progress-bar:indeterminate{" in ui.css_source("busy.css")
    assert ui.COMPONENTS["progress"] == {"html": "progress_html", "css": ("busy.css",), "js": ("busy.js",)}


def test_progress_ring_is_the_same_numbers_drawn_as_a_circle():
    """⭕ progress_html(..., shape="ring") (#269 投稿 2-04): the native progress stays for the accessibility tree; a still SVG circle
    uses the same value / maximum as given (pathLength is the maximum, never a rounded percentage); indeterminate is a still dashed ring with the word from the indeterminate argument (default 不定)."""
    assert ui.progress_html("コピー", id="copy", value=3, maximum=10, shape="bar") == ui.progress_html("コピー", id="copy", value=3, maximum=10)
    html = ui.progress_html("書き出し", id="export", value=3, maximum=10, shape="ring")
    assert html == (
        '<div class="ui-progress" data-ui-progress data-ui-progress-shape="ring" data-ui-progress-indeterminate="不定"><label for="export">書き出し</label>'
        '<div class="ui-progress-ring-face"><progress class="ui-progress-bar" id="export" max="10" value="3">3 / 10</progress>'
        '<svg class="ui-progress-ring-svg" viewBox="0 0 36 36" aria-hidden="true" focusable="false">'
        '<circle class="ui-progress-ring-track" cx="18" cy="18" r="14"/>'
        '<circle class="ui-progress-ring-value" cx="18" cy="18" r="14" pathLength="10" stroke-dasharray="3 10" '
        'transform="rotate(-90 18 18)"/></svg></div>'
        '<output class="ui-progress-text" for="export" aria-hidden="true">3 / 10</output></div>')
    float_ring = ui.progress_html("x", id="x", value=0.1 + 0.2, shape="ring")
    assert 'pathLength="1" stroke-dasharray="0.30000000000000004 1"' in float_ring          # not rounded
    assert 'value="0.30000000000000004">0.30000000000000004 / 1<' in float_ring
    waiting = ui.progress_html("<i>待ち</i>", id="wait", shape="ring")
    assert waiting.startswith('<div class="ui-progress" data-ui-progress data-ui-progress-shape="ring" data-ui-progress-indeterminate="不定"><label for="wait">&lt;i&gt;待ち&lt;/i&gt;</label>')
    assert 'pathLength="24" stroke-dasharray="1 1"' in waiting
    assert ">不定</output>" in waiting
    assert "value=" not in waiting.split("<progress", 1)[1].split(">", 1)[0]
    english = ui.progress_html("Export", id="exp", shape="ring", indeterminate="Waiting")
    assert 'data-ui-progress-indeterminate="Waiting"' in english
    assert ">Waiting</output>" in english
    hostile = ui.progress_html("x", id="y", shape="ring", indeterminate='hold "on" <b>')
    assert 'data-ui-progress-indeterminate="hold &quot;on&quot; &lt;b&gt;"' in hostile
    assert ">hold &quot;on&quot; &lt;b&gt;</output>" in hostile
    for kwargs in ({"shape": "circle"}, {"shape": ""}, {"shape": None}, {"shape": "BAR"}):
        with pytest.raises(ValueError, match="shape"):
            ui.progress_html("x", id="x", **kwargs)
    for kwargs in ({"indeterminate": ""}, {"indeterminate": " "}, {"indeterminate": 1}, {"indeterminate": None}):
        with pytest.raises(ValueError, match="indeterminate"):
            ui.progress_html("x", id="x", shape="ring", **kwargs)
    sheet, module = ui.css_source("busy.css"), ui.js_source("busy.js")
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
    assert ui.PROGRESS_SHAPES == ("bar", "ring", "ticks", "tank", "waffle")
    bar = '<progress class="ui-progress-bar" id="t" max="10" value="7">7 / 10</progress>'
    ticks = ui.progress_html("手順 <b>", id="t", value=7, maximum=10, shape="ticks")
    assert ticks == ('<div class="ui-progress" data-ui-progress data-ui-progress-shape="ticks" data-ui-progress-indeterminate="不定">'
                     '<label for="t">手順 &lt;b&gt;</label><div class="ui-progress-face">' + bar
                     + '<span class="ui-progress-dots" data-ui-progress-dots aria-hidden="true">' + '<i class="ui-progress-dot" data-on></i>' * 7
                     + '<i class="ui-progress-dot"></i>' * 3 + '</span></div><output class="ui-progress-text" for="t" aria-hidden="true">7 / 10</output></div>')
    waiting = ui.progress_html("x", id="w", maximum=4, shape="ticks", indeterminate="待機 <i>")
    assert waiting.count('<i class="ui-progress-dot"></i>') == 4 and "data-on" not in waiting and ">待機 &lt;i&gt;</output>" in waiting
    assert ui.progress_html("x", id="z", value=0, maximum=3, shape="ticks").count("data-on") == 0
    tank = ui.progress_html("水位", id="k", value=0.1 + 0.2, maximum=1, shape="tank")
    assert ('<svg class="ui-progress-tank" viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
            '<g transform="matrix(1 0 0 -1 0 1)"><rect class="ui-progress-tank-fill" data-ui-progress-tank x="0" y="0" width="1" '
            'height="0.30000000000000004"/></g></svg>') in tank and ">0.30000000000000004 / 1</output>" in tank
    assert 'height="0"/>' in ui.progress_html("x", id="k", maximum=2.5, shape="tank") and 'viewBox="0 0 1 2.5"' in ui.progress_html("x", id="k", maximum=2.5, shape="tank")
    waffle = ui.waffle_html("達成", id="d", value=72)
    assert waffle == ui.progress_html("達成", id="d", value=72, maximum=100, shape="waffle")
    assert waffle.count("data-on") == 72 and waffle.count('class="ui-progress-dot"') == 100 and ">72 / 100</output>" in waffle
    assert 'data-ui-progress-shape="waffle"' in waffle and "不定" in ui.waffle_html("x", id="d") and ui.waffle_html("x", id="d", value=3, maximum=8).count("<i class=") == 8
    for shape in ("ticks", "waffle"):
        for kwargs in ({"maximum": 101}, {"maximum": 2.0}, {"value": 1.5, "maximum": 3}, {"value": True, "maximum": 3}):
            with pytest.raises(ValueError):
                ui.progress_html("x", id="x", shape=shape, **kwargs)
    for kwargs in ({"maximum": 0}, {"value": 101}, {"id": "a b"}, {"indeterminate": ""}):
        with pytest.raises(ValueError):
            ui.waffle_html("x", **{"id": "x", **kwargs})
    sheet, module = ui.css_source("busy.css"), ui.js_source("busy.js")
    for word in ("transition", "@keyframes", ":hover", "wave"):
        assert word not in sheet and word not in module, word
    assert "animation" not in sheet.replace("animation:none", "")
    assert ".ui-progress-dot[data-on]{background:var(--ui-accent)" in sheet and "grid-template-columns:repeat(10,14px)" in sheet
    assert ".ui-progress-dot{forced-color-adjust:none;border-color:CanvasText;background:Canvas}" in sheet
    assert "function paintDots(" in module and "function paintTank(" in module and "function paint(box){paintRing(box);paintDots(box);paintTank(box)}" in module
    assert ui.COMPONENTS["waffle"] == {"html": "waffle_html", "css": ("busy.css",), "js": ("busy.js",)}


def test_pager_index_is_one_rule_for_every_variant():
    """🧭 pager_index: first/prev/next/last or a page number, kept within the pages; wrap turns the ends around."""
    cases = [((0, 5, "prev"), 0), ((0, 5, "next"), 1), ((4, 5, "next"), 4), ((2, 5, "first"), 0), ((2, 5, "last"), 4), ((2, 5, 9), 4), ((2, 5, -3), 0),
             ((0, 1, "next"), 0), ((9, 5, "prev"), 4)]
    assert [ui.pager_index(*args) for args, _ in cases] == [want for _, want in cases]
    assert (ui.pager_index(0, 5, "prev", wrap=True), ui.pager_index(4, 5, "next", wrap=True), ui.pager_index(0, 1, "next", wrap=True)) == (4, 0, 0)
    with pytest.raises(ValueError, match="unknown pager action: up"):
        ui.pager_index(0, 5, "up")


def test_every_pager_variant_is_in_the_markup_and_css_shows_one():
    """The same markup for every variant (so data-ui-pager switches it with no reload); emoji faces, words for screen readers."""
    assert ui.pager_variants() == ("dpad", "ends", "arrows", "dots", "slider", "dial")
    words = {"first": "最初", "prev": "前へ", "next": "次へ", "last": "最後", "page": "ページ <1>"}
    pages = {v: ui.pager_html(4, variant=v, index=1, words=words, label="スライド", id="p") for v in ui.pager_variants()}
    strip = lambda html: re.sub(r'data-ui-pager="[a-z]+"', "", html)
    assert len({strip(html) for html in pages.values()}) == 1                           # only the variant word differs
    html = pages["dpad"]
    assert html.startswith('<div class="ui-pager" role="group" aria-label="スライド" data-ui-pager="dpad" data-ui-pager-index="1" data-ui-pager-count="4" id="p">')
    faces = re.findall(r'data-ui-pager-part="(\w+)"[^>]*data-ui-pager-go="(\w+)"[^>]*>([^<]+)</button>', html)
    assert faces == [("up", "first", "⬆️"), ("first", "first", "⏮️"), ("prev", "prev", "⬅️"), ("next", "next", "➡️"), ("last", "last", "⏭️"), ("down", "last", "⬇️")]
    assert 'aria-label="前へ" title="前へ">⬅️' in html and "ページ &lt;1&gt; 2" in html and "<1>" not in html
    assert html.count("data-ui-pager-to=") == 4 and 'data-ui-pager-to="1" aria-label="ページ &lt;1&gt; 2" title="ページ &lt;1&gt; 2" aria-current="page">●' in html
    assert '<output data-ui-pager-part="page" data-ui-pager-in="arrows ends dpad dots slider dial" aria-live="polite">2/4</output>' in html
    assert ui.dial_html("page", minimum=1, maximum=4, value=2, label="ページ <1>") in html                 # the dial variant is the dial component
    first = ui.pager_html(3)
    assert re.findall(r'data-ui-pager-go="(\w+)"[^>]*?( disabled)?>', first) == [("first", " disabled"), ("first", " disabled"), ("prev", " disabled"), ("next", ""), ("last", ""), ("last", "")]
    assert "disabled" not in re.search(r'data-ui-pager-go="prev".*?>', ui.pager_html(3, wrap=True)).group(0)       # wrap: ⬅️ on page 1 goes to the last
    assert ui.pager_html(1).count(" disabled") == 8 and 'max="2"' in ui.pager_html(1)                     # one page: every control rests
    assert " data-ui-pager-wrap data-ui-pager-keys" in ui.pager_html(2, wrap=True, keys=True)
    for bad in ({"count": 0}, {"index": 3}, {"variant": "joystick"}, {"label": ""}, {"words": {"back": "x"}}, {"words": {"page": " "}}, {"id": "1"}):
        with pytest.raises(ValueError):
            ui.pager_html(**{"count": 3, **bad})
    sheet, module = ui.css_source("pager.css"), ui.js_source("pager.js")
    assert sheet == "@layer components{" + ui.PAGER_CSS + "}" and sheet in ui.bundled_css() and "#" not in sheet
    for variant in ui.pager_variants():
        assert f".ui-pager[data-ui-pager={variant}]>:not([data-ui-pager-in~={variant}])" in sheet       # each variant hides what it does not show
    assert all(f"export function {name}" in module for name in ("pagerIndex", "pagerSet", "bindPager"))
    assert module.rstrip().endswith('if(typeof document!=="undefined")bindPager();') and "fetch(" not in module and "localStorage" not in module
    parts = ui.component_parts("pager", 4, variant="dots")
    assert parts["js"] == ui.js_source("dial.js") + ui.js_source("pager.js") and ui.css_source("dial.css") in parts["css"]


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_pager_js_takes_the_same_steps_as_python():
    rng = random.Random(20261119)
    cases = [(rng.randrange(-2, 12), rng.randrange(1, 9), rng.choice(["first", "prev", "next", "last", rng.randrange(-3, 12)]), rng.random() < 0.5) for _ in range(256)]
    done = node_js('import {pagerIndex} from "./js/pager.js";console.log(JSON.stringify(JSON.parse(process.argv[2]).map(([i,c,a,w])=>pagerIndex(i,c,a,w))))',
                   json.dumps(cases))
    assert json.loads(done.stdout) == [ui.pager_index(i, c, a, wrap=w) for i, c, a, w in cases]


def test_an_unknown_component_names_the_known_ones():
    with pytest.raises(ValueError, match="unknown component: nope; one of ") as caught:
        ui.component_parts("nope")
    names = str(caught.value).split("one of ", 1)[1].split(", ")
    assert names == list(ui.COMPONENTS)


def test_the_cli_prints_a_component_for_node_and_the_shell():
    """python -S pysaiyanweboo.py --component NAME: the same calls by name, with --spec FILE|- and --set KEY=VALUE (JSON values, else text)."""
    done = pswb_cli("--component", "list", timeout=120)
    assert done.returncode == 0, done.stderr
    listing = done.json()
    assert listing == ui.components() and listing["dial"] == {"html": "dial_html", "css": ["dial.css"], "js": ["dial.js"], "mount": "", "classic": False}
    done = pswb_cli("--component", "dial", "--set", "name=volume", "--set", "maximum=11", "--set", "label=Volume", "--part", "json", timeout=120)
    assert done.returncode == 0, done.stderr
    assert done.json() == ui.component_parts("dial", name="volume", maximum=11, label="Volume")
    done = pswb_cli("--component", "dial", "--set", "name=volume", "--part", "html", timeout=120)
    assert (done.returncode, done.stdout) == (0, ui.dial_html("volume")), done.stderr
    done = pswb_cli("--component", "showcase", "--spec", "-", "--part", "css", stdin=json.dumps(ui.example_data("showcase")), timeout=120)
    assert (done.returncode, done.stdout) == (0, ui.component_parts("showcase", ui.example_data("showcase"))["css"]), done.stderr
    done = pswb_cli("--component", "door", "--spec", "-", stdin=json.dumps(ui.example_data("door")), timeout=120)
    assert (done.returncode, done.stdout) == (0, ui.component_document("door", ui.example_data("door"))), done.stderr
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
    html = ui.table_html({"columns": ["", "<b>env</b>", "bytes"], "caption": "x < y", "row_headers": True, "missing": "not run", "rows": [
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
            ui.table_html(bad)


def test_the_showcase_section_tables_are_the_same_table():
    """The showcase's section tables are table_html() too: one table builder (table()), one stylesheet (.ui-table)."""
    sections = [{"id": "t", "label": "T", "icon": "info", "heading": "H", "table": {"columns": ["a", "b"], "rows": [["1 < 2", "&"]]}},
                {"id": "u", "label": "U", "icon": "info", "heading": "U"}]
    html = ui.showcase_html({"schema": ui.SHOWCASE_SCHEMA, "id": "demo", "title": "Demo", "sections": sections})
    assert ('<div class="ui-shell-scroll"><table class="ui-table"><thead><tr><th scope="col">a</th><th scope="col">b</th></tr></thead>'
            "<tbody><tr><td>1 &lt; 2</td><td>&amp;</td></tr></tbody></table></div>") in html
    # main's table() renders every existing call as before; the report options are keyword-only additions
    assert ui.table(("a", "b"), [("x", None), ("y", 2)]) == ('<table class="ui-table"><thead><tr><th scope="col">a</th><th scope="col">b</th></tr></thead>'
                                                          "<tbody><tr><td>x</td><td></td></tr><tr><td>y</td><td>2</td></tr></tbody></table>")
    assert '<th scope="row">x</th><td data-missing>—</td>' in ui.table(("a", "b"), [("x", None)], row_headers=True, missing="—")


def test_the_table_from_the_shell_and_node():
    spec = {"columns": ["page", "ok"], "rows": [["index", None]]}
    done = pswb_cli("--component", "table", "--spec", "-", "--part", "html", stdin=json.dumps(spec))
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ui.table_html(spec)


# ═══ 🎛️ controls ═════════════════════════════════════════════════════════════════════════════════════════

class FileCapacityTests(unittest.TestCase):
    @staticmethod
    def spec():
        return {"schema": ui.PAGE_SCHEMA, "title": "容量", "blocks": [
            {"type": "section", "title": "Base64", "blocks": [
                {"type": "file-capacity", "id": "capacity", "label": "任意のファイルを選ぶ"},
                {"type": "file-capacity", "id": "second", "label": "比較するファイル"}]}]}

    def test_file_capacity_uses_native_labeled_input_and_text_output(self):
        fragment = ui.file_capacity_html(id="capacity", label='<script>&"')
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
                ui.file_capacity_html(**kwargs)
        block = {"type": "file-capacity", "id": "capacity"}
        with self.assertRaisesRegex(ValueError, "requires a page host"):
            ui.page_fragment([block])
        with self.assertRaisesRegex(ValueError, "unknown field"):
            ui.page_document({**self.spec(), "blocks": [{**block, "html": "<input>"}]})

    def test_file_capacity_components_and_page_host_share_canonical_module(self):
        part = ui.component_parts("file-capacity", id="capacity")
        self.assertIn(ui.js_source("pixel-grid.js"), part["js"])
        self.assertIn(ui._js_take("ui.js", "once"), part["js"])
        self.assertIn(ui.css_source("file-capacity.css"), part["css"])
        page = ui.page_document(self.spec())
        self.assertEqual(page.count('export function base64Length('), 1)
        self.assertEqual(page.count('export function bindFileCapacity('), 1)
        self.assertEqual(page.count("bindFileCapacity(document, base64Length);"), 1)
        self.assertEqual(len(blueprobe.HtmlTree(page).css('input[type="file"]')), 2)
        hosted = ui.page_document(self.spec(), module_base="./vendor/pswb")
        self.assertIn('import {base64Length} from "./vendor/pswb/js/pixel-grid.js";', hosted)
        self.assertNotIn("export function base64Length(", hosted)
        for base in ("https://bad.test/ui", "//bad.test/ui", "./ui?revision=1", "./ui#x", ""):
            with self.subTest(base=base), self.assertRaises(ValueError):
                ui.page_document(self.spec(), module_base=base)
        # The binder reads metadata and delegates the calculation; no content API.
        source = ui.js_source("file-capacity.js")
        for forbidden in ("FileReader", ".arrayBuffer(", ".text(", ".stream(", "fetch(",
                          "innerHTML", "Math.ceil", "function base64Length("):
            self.assertNotIn(forbidden, source)

    def test_hosted_guide_publishes_the_same_imported_provider_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "guide.json"
            spec.write_text(json.dumps(self.spec(), ensure_ascii=False), encoding="utf-8")
            written = ui.guide_site(spec, root / "site", root=root, features=["-"], hosted_modules=True)
            module = root / "site/vendor/pswb/js/pixel-grid.js"
            self.assertIn(module, written)
            self.assertEqual(module.read_bytes(), ui.js_source("pixel-grid.js").encode("utf-8"))
            page = (root / "site/index.html").read_text(encoding="utf-8")
            self.assertIn('from "./vendor/pswb/js/pixel-grid.js"', page)
            self.assertNotIn("export function base64Length(", page)
            self.assertEqual(json.loads((root / "site/guide.page.json").read_text()), self.spec())

    @unittest.skipUnless(node26(), "Node 26+ is required")
    def test_file_capacity_binding_uses_only_metadata_and_binds_each_input_once(self):
        sizes = (0, 1, 2, 3, 4, 300, 2 ** 31, (2 ** 53 - 1) // 2)
        cases = [[n, ui.base64_length(n), ui.base64_length(n, True)] for n in sizes]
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
        source = ui.button(hostile) + ui.select(((hostile, hostile),), id='choice', label=hostile)
        source += ui.input_field(id='text', label=hostile, value=hostile)
        source += ui.textarea(id='body', label=hostile, value='</textarea>' + hostile)
        source += ui.checkbox(hostile, id='flag') + ui.details(hostile, hostile)
        tree = blueprobe.HtmlTree(source)
        self.assertFalse(tree.css('script'))
        self.assertEqual([node.attributes['value'] for node in tree.css('option')], [hostile])
        self.assertEqual([node.attributes['value'] for node in tree.css('input[type="text"]')], [hostile])
        labels = [node.attributes['for'] for node in tree.css('label')]
        self.assertEqual(labels, ['choice', 'text', 'body', 'flag'])
        self.assertIn('type="button"', source)

    def test_invalid_configurations_fail(self):
        for operation in (
            lambda: ui.button('x', type='onclick'), lambda: ui.input_field(id='x', label='x', type='file'),
            lambda: ui.select((('a', 'a'), ('a', 'b')), id='x', label='x'),
            lambda: ui.select((('a', 'a'),), id='x', label='x', selected='b'),
            lambda: ui.textarea(id='x', label='x', rows=0), lambda: ui.checkbox('x', id='x" onclick="x'),
        ):
            with self.assertRaises(ValueError): operation()

    def test_input_field_error_is_on_the_field_and_described_by_the_message(self):
        """⚠️ input_field(..., error=) (#269 投稿 2-12): aria-invalid and a message next to the field, linked with aria-describedby; no shake."""
        self.assertEqual(ui.input_field(id="query", label="検索"), (
            '<label for="query">検索</label> <input class="ui-input" id="query" name="query" type="text" value="">'))
        html = ui.input_field(id="mail", label="メール <x>", value="ng", type="email", error="形式が違います <b>")
        self.assertEqual(html, (
            '<div class="ui-field"><label for="mail">メール &lt;x&gt;</label> '
            '<input class="ui-input" id="mail" name="mail" type="email" value="ng" aria-invalid="true" aria-describedby="mail-error">'
            '<p class="ui-field-error" id="mail-error">形式が違います &lt;b&gt;</p></div>'))
        self.assertNotIn("aria-invalid", ui.input_field(id="x", label="x", required=True))
        self.assertIn(" required>", ui.input_field(id="x", label="x", required=True))
        self.assertIn(' required aria-invalid="true"', ui.input_field(id="x", label="x", required=True, error="必須です"))
        for kwargs in ({"error": ""}, {"error": " "}, {"error": 1}, {"error": True}):
            with self.assertRaises(ValueError):
                ui.input_field(id="x", label="x", **kwargs)
        sheet, module = ui.css_source("input.css"), ui.js_source("input.js")
        self.assertIn(sheet, ui.bundled_css())
        self.assertNotIn("#", sheet)
        self.assertNotIn("animation", sheet)
        self.assertNotIn("transition", sheet)
        self.assertIn("ui-field-error", sheet)
        self.assertIn("export function setInputError(", module)
        self.assertIn("textContent", module)
        self.assertNotIn("innerHTML", module)
        self.assertIn('addEventListener("ui-input-error"', module)
        self.assertEqual(ui.COMPONENTS["input"], {"html": "input_field", "css": ("input.css",), "js": ("input.js",)})


    def test_switch_is_a_native_checkbox_with_the_switch_role(self):
        """🔘 switch_html (#269 02): role="switch" on a native checkbox (its checked state is the aria-checked), on/off words beside it, Enter from switch.js."""
        self.assertEqual(ui.switch_html('通知', id='notify'), (
            '<label class="ui-switch" for="notify"><input class="ui-switch-input" type="checkbox" role="switch" id="notify" name="notify">'
            '<span>通知</span><span class="ui-switch-state" aria-hidden="true" data-on="オン" data-off="オフ"></span></label>'))
        hostile = '"><script>x</script>'
        source = ui.switch_html(hostile, id='dark', checked=True, disabled=True, on=hostile, off='Off')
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
                ui.switch_html('x', **kwargs)
        with self.assertRaises(ValueError):
            ui.switch_html('', id='x')
        sheet, module = ui.css_source('switch.css'), ui.js_source('switch.js')
        self.assertIn(sheet, ui.bundled_css())
        self.assertNotIn('#', sheet)                                                 # colours are tokens only
        self.assertIn('min-height:44px', sheet)                                      # a finger's target
        self.assertIn('content:attr(data-on)', sheet)
        self.assertIn('export function bindSwitchKeys(', module)
        self.assertIn('if(typeof document!=="undefined")bindSwitchKeys();', module)
        self.assertEqual(ui.COMPONENTS['switch'], {'html': 'switch_html', 'css': ('shared.css', 'switch.css'), 'js': ('switch.js',)})

    def test_section_data_is_inert_and_duplicate_labels_have_distinct_values(self):
        body = '</script><script>danger()</script>&\u2028'
        source = ui.section_browser((('同名', body), ('同名', 'second')), full_text=body)
        tree = blueprobe.HtmlTree(source)
        self.assertEqual(len(tree.css('script')), 1)
        payload = source.split('data-ui-section-data>', 1)[1].split('</script>', 1)[0]
        self.assertNotIn('<', payload)
        data = json.loads(payload)
        self.assertEqual(data['fullText'], body)
        self.assertEqual([item['value'] for item in data['items']], ['0', '1'])
        self.assertEqual(data['items'][0]['body'], body)
        self.assertIn(' disabled', source)
        self.assertIn('controls.js', ui.shared_scripts('.', names=('controls.js',))[0])

    def test_stdlib_only_one_liner(self):
        code = 'from pysaiyanweboo import *; print(render_document(trusted_html=section_browser((("概要", "本文"),), full_text="全文"), scripts=shared_scripts(".", names=("controls.js",))))'
        run = subprocess.run([sys.executable, '-S', '-c', code], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('aria-live="polite"', run.stdout)
        self.assertIn('type="module" src="./js/controls.js"', run.stdout)

    def test_explicit_markdown_renderer_output_is_composable(self):
        self.assertIn('<table>', ui.details('Table', trusted_html='<table><tr><td>value</td></tr></table>'))
        self.assertNotIn('<table>', ui.details('Table', '<table>'))

    def test_badge_and_card_helpers(self):
        hostile = '\"><script>alert(1)</script>&'
        badge_html = ui.badge(hostile)
        self.assertEqual(badge_html, '<span class="ui-tag">&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</span>')

        card_html = ui.card(hostile, title=hostile)
        self.assertIn('<article class="ui-card"><h2>&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</h2>', card_html)
        self.assertIn('&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;</article>', card_html)

        trusted_card = ui.card(title='Card Title', trusted_html='<p>Trusted content</p>')
        self.assertEqual(trusted_card, '<article class="ui-card"><h2>Card Title</h2><p>Trusted content</p></article>')
        self.assertEqual(ui.card("x", title="T", heading_level=3), '<article class="ui-card"><h3>T</h3>x</article>')
        for bad in (0, 7, True, "2"):
            with self.assertRaises(ValueError):
                ui.card("x", title="T", heading_level=bad)
        with self.assertRaises(ValueError):
            ui.card("text", trusted_html="<p>t</p>")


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

// Route table: shared cases with pysaiyanweboo.route_table (tests/fixtures/route_table_cases.json).
const cases=require(REPO+'/tests/fixtures/route_table_cases.json');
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
    assert 'navigation.js ok' in node_js(navigation_js).stdout
def test_source_link_is_escaped_and_explicit():
    html=ui.source_link('source-url',label='<script>bad</script>')
    assert 'data-ui-source-for="source-url"' in html
    assert 'target="_blank"' in html and 'noopener noreferrer' in html and 'no-referrer' in html
    assert ' hidden>' in html and ' href=' not in html
    assert '&lt;script&gt;bad&lt;/script&gt;' in html
    with pytest.raises(ValueError):ui.source_link('bad" onclick="bad')
def test_view_tabs_escape_labels_and_reject_ambiguous_views():
    html=ui.view_tabs((('queue','Queue'),('wiki','<Wiki>')))
    assert html.startswith('<nav aria-label="Views"><a class="ui-button" href="#queue" data-ui-nav="queue">')
    assert 'data-ui-nav="wiki"' in html and '&lt;Wiki&gt;' in html and 'data-ui-default-view' not in html
    with pytest.raises(ValueError):ui.view_tabs((('home','A'),('home','B')))
    with pytest.raises(ValueError):ui.view_tabs(())
    with pytest.raises(TypeError):ui.view_tabs((('home','A'),),default_view='home')   # 🗑️ the first section (or #home) is the default
    assert ui.shared_scripts('.',names=('views.js',))==('./js/views.js',)
def test_navigation_module_remains_opt_in():
    assert 'navigation.js' not in ui.render_document('A')
    assert ui.shared_scripts('.',names=('navigation.js',))==('./js/navigation.js',)
def test_adopt_static_export_preserves_data_and_script_bodies():
    source='<html><head><link rel="stylesheet" href="legacy.css?v=1"><style>pre, code { font-family: monospace; }</style></head><body><main class="old-page"><button id="go">Go</button><pre>{"snapshot":"old"}</pre><script>const s="<button>unchanged</button>pre, code { font-family: original; }";</script></main></body></html>'
    adapted=ui.adopt_document(source,class_aliases={'old-page':'ui-page'},remove_stylesheets=('legacy.css',))
    assert 'legacy.css' not in adapted and 'class="ui-page"' in adapted
    assert '<button id="go" class="ui-button">Go</button>' in adapted
    assert '{"snapshot":"old"}' in adapted
    assert '<script>const s="<button>unchanged</button>pre, code { font-family: original; }";</script>' in adapted
    assert 'font-family: inherit;' in adapted
    assert adapted==ui.adopt_document(adapted)


ROUTE_CASES = __import__('json').loads((ROOT / 'tests/fixtures/route_table_cases.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case', ROUTE_CASES['valid'], ids=lambda c: c['name'])
def test_route_table_valid_cases_match_navigation_js(case):
    rows = ui.route_table(case['registry'])
    lookup = {row['identity']: row['route'] for row in rows}
    routes = {row['route'] for row in rows}
    for key, expected in case['lookups'].items():
        found = lookup.get(key.replace('\ufe0f', ''), key if key in routes else None)
        assert found == expected, key


@pytest.mark.parametrize('case', ROUTE_CASES['invalid'], ids=lambda c: c['name'])
def test_route_table_invalid_cases_match_navigation_js(case):
    with pytest.raises(ValueError):
        ui.route_table(case['registry'])


def test_route_links_escape_and_carry_the_table():
    html = ui.route_links([{'route': '/', 'key': 'home', 'label': '</script><b>x'}, {'route': '/map', 'key': 'map'}])
    assert '</script><b>' not in html.split('<script', 1)[1].split('</script>', 1)[0]
    assert '\\u003c/script>' in html and 'href="#/"' in html and 'data-ui-go="map"' in html
    assert 'data-ui-routing="hash"' in html and '&lt;/script&gt;&lt;b&gt;x' in html
    assert 'href="/map"' in ui.route_links({'/map': 'map'}, routing='path')
    with pytest.raises(ValueError):
        ui.route_links({'/map': 'map'}, routing='query')


# ═══ 📐 layout presets ════════════════════════════════════════════════════════════════════════════════════
# layout_presets: switchable presets as data, CSS and radio controls; sweep results become candidates.

sys.path.insert(0, str(ROOT / "tools"))
import layout_presets as lp  # noqa: E402

import pysaiyanweboo  # noqa: E402

SPEC = pysaiyanweboo.example_data("layout-presets")


def test_presets_are_valid_and_css_switches_on_the_checked_radio():
    data = lp.validate(SPEC)
    assert data["default"] == "grid8" and [p["id"] for p in data["presets"]] == ["grid8", "compact", "device", "wide"]
    css = lp.css(SPEC)
    assert css.startswith(":root{--ui-matrix-col:160px;--ui-matrix-gap:8px;--ui-matrix-pad:8px}\n")
    assert 'body:has(input[name="ui-layout"][value="device"]:checked){--ui-matrix-col:195px' in css
    html = lp.controls_html(SPEC)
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
        lp.validate({**SPEC, **change})


def test_candidates_allow_several_passing_presets_and_label_without_disabling():
    data = lp.validate(SPEC)
    rows = [{"preset": "grid8", "width": 320, "ok": True, "failed": []},
            {"preset": "compact", "width": 320, "ok": True, "failed": []},
            {"preset": "wide", "width": 320, "ok": False, "failed": ["horizontal_overflow"]},
            {"preset": "wide", "width": 1280, "ok": True, "failed": []}]
    result = lp.candidates(data, rows)
    assert result["by_width"] == {"320": ["grid8", "compact"], "1280": ["wide"]}
    assert result["every_width_has_a_candidate"] and result["presets"]["device"] == {"passed": [], "failed": []}
    html = lp.controls_html(SPEC, result)
    assert "ok at 1280px; check at 320px" in html and 'value="wide"> Wide' in html and "disabled" not in html
    assert lp.candidates(data, rows[2:3])["every_width_has_a_candidate"] is False
    with pytest.raises(ValueError, match="candidates"):
        lp.controls_html(SPEC, {"schema": "x"})


def test_cli_css_and_html(capsys, tmp_path):
    spec_file = tmp_path / "layout-presets.json"
    spec_file.write_text(json.dumps(SPEC), encoding="utf-8")
    assert lp.main(["css", str(spec_file)]) == 0
    assert capsys.readouterr().out == lp.css(SPEC)
    assert lp.main(["html", str(spec_file)]) == 0
    assert capsys.readouterr().out == lp.controls_html(SPEC) + "\n"
    with pytest.raises(ValueError, match="widths"):
        lp.sweep("file:///x", SPEC, [100], items="li")


def test_front_page_demo_matches_the_presets():
    page = (ROOT / "ui.html").read_text(encoding="utf-8")
    assert lp.css(SPEC) in page
    data = lp.validate(SPEC)
    assert re.findall(r'name="ui-layout" value="([a-z0-9-]+)"', page) == [p["id"] for p in data["presets"]]
    layout = page.split("<legend>Layout</legend>")[1].split("</fieldset>")[0]
    assert layout.count('type="radio" name="ui-layout"') == len(data["presets"]) and "disabled" not in layout
    assert page.count('name="ui-theme"') == 2 + len(pysaiyanweboo.CANDIDATE_THEMES) and 'class="ui-matrix-tiles"' in page


def test_page_layouts_drive_the_core_and_live_in_pswb():
    import pysaiyanweboo
    spec = pysaiyanweboo.EXAMPLES["page-layouts"]
    data = pysaiyanweboo.validate_layout_presets(spec)
    assert data["default"] == "comfortable" and [p["id"] for p in data["presets"]] == ["comfortable", "compact", "wide", "device"]
    for preset in data["presets"]:
        assert set(preset["vars"]) == {"--ui-text", "--ui-space", "--ui-max"}
        assert all(int(v[:-2]) % 8 == 0 for k, v in preset["vars"].items() if k == "--ui-space")  # 8 px grid
    core = pysaiyanweboo.core_css()
    assert "font:var(--ui-text)/1.6" in core and ".ui-page{max-width:var(--ui-max);margin:auto;padding:var(--ui-space)}" in core
    assert "padding:var(--ui-space);margin:var(--ui-space) 0" in core
    css = pysaiyanweboo.layout_presets_css(spec)
    assert css.startswith(":root{--ui-text:16px;--ui-space:16px;--ui-max:960px}") and 'body:has(input[name="ui-layout"][value="device"]:checked){--ui-text:15px' in css
    assert pysaiyanweboo.layout_switch_html(spec).count('name="ui-layout"') == 4
    assert lp.css is pysaiyanweboo.layout_presets_css and lp.validate is pysaiyanweboo.validate_layout_presets  # the tool delegates
    assert pysaiyanweboo.bundle_css(layouts=spec).count(':root{--ui-text:16px') == 1


# ═══ 🗂️ catalog ══════════════════════════════════════════════════════════════════════════════════════════
# Consumer data stays data: catalog generation needs only the standard library.

class CatalogTests(unittest.TestCase):
    def spec(self):
        return ui.example_data('catalog-report')

    def test_both_examples_are_deterministic_and_do_not_mutate(self):
        for name in ('catalog-report', 'catalog-projects'):
            with self.subTest(name=name):
                spec = ui.example_data(name)
                before = copy.deepcopy(spec)
                page = ui.catalog_document(spec)
                self.assertEqual(page, ui.catalog_document(spec))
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
        page = ui.catalog_document(spec)
        self.assertNotIn(hostile, page)
        self.assertIn('&lt;script&gt;', page)
        tree = blueprobe.HtmlTree(page)
        self.assertFalse(any(tree.css(tag) for tag in ('script', 'img')))

    def test_ids_are_unique_prefixed_and_match_navigation(self):
        spec = self.spec()
        spec['items'][0]['id'] = 'top'
        tree = blueprobe.HtmlTree(ui.catalog_document(spec))
        ids = [node.attributes['id'] for node in tree.css('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn('catalog-item-top', ids)
        for node in tree.css('a'):
            attrs = node.attributes
            if attrs['href'].startswith('#'):
                self.assertIn(attrs['href'][1:], ids)
        spec['items'][1]['id'] = 'top'
        with self.assertRaises(ValueError):
            ui.catalog_document(spec)

    def test_bad_ids(self):
        for identity in ('', 'two words', '日本語', 'x" onclick="bad', '1bad', 'x' * 129, None, 1):
            with self.subTest(identity=identity):
                spec = self.spec()
                spec['items'][0]['id'] = identity
                with self.assertRaises(ValueError):
                    ui.catalog_document(spec)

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
                    ui.catalog_document(spec)

    def test_relative_links_remain_relative_at_each_pages_subpath(self):
        spec = self.spec()
        expected = ['?q=foo:bar', './evidence/result.json?view=1#ok', '../guide.html', '#catalog-item-timing',
                    'https://example.com/reference?q=1&lang=ja']
        spec['items'][0]['links'] = [{'label': str(i), 'href': target} for i, target in enumerate(expected)]
        hrefs = [node.attributes['href'] for node in blueprobe.HtmlTree(ui.catalog_document(spec)).css('a')]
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
                    ui.catalog_document(spec)

    def test_empty_catalog_and_all_themes(self):
        spec = {'schema': 'pswb-catalog/1', 'title': 'Empty', 'items': []}
        for theme in ui.THEMES + ui.CANDIDATE_THEMES:
            self.assertIn(f'data-ui-theme="{theme}"', ui.catalog_document(spec, theme=theme))
        with self.assertRaises(ValueError):
            ui.catalog_document(spec, theme='unknown')

    def test_catalog_cli_utf8_under_legacy_encoding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'spec.json'
            for name in ('catalog-report', 'catalog-projects'):
                spec = ui.example_data(name)
                path.write_text(json.dumps(spec), encoding='utf-8')
                result = subprocess.run([sys.executable, '-S', ui.__file__, '--catalog', str(path)],
                                        env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
                                        capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.decode('utf-8'), ui.catalog_document(spec))
                example = subprocess.run([sys.executable, '-S', ui.__file__, '--example', name],
                                         env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
                                         capture_output=True, timeout=10)
                self.assertEqual(example.returncode, 0, example.stderr)
                self.assertEqual(json.loads(example.stdout.decode('utf-8')), spec)

    def test_isolated_single_file_and_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'pysaiyanweboo.py').write_bytes(Path(ui.__file__).read_bytes())
            (root / 'input.json').write_text(json.dumps(self.spec(), ensure_ascii=False), encoding='utf-8')
            done = cli_args.run_cli(root / 'pysaiyanweboo.py', '--catalog', root / 'input.json', python_options=('-I', '-S'), timeout=10)
            self.assertEqual(done.returncode, 0, done.stderr)
            # The copy outside the checkout cannot know its commit; only the generator meta differs.
            self.assertEqual(ui.GENERATOR_META.sub('', done.stdout), ui.GENERATOR_META.sub('', ui.catalog_document(self.spec())))
            (root / 'input.json').write_text('{"invalid": true}', encoding='utf-8')
            bad = cli_args.run_cli(root / 'pysaiyanweboo.py', '--catalog', root / 'input.json', python_options=('-I', '-S'), timeout=10)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, '')


class ComponentStateSampleTests(unittest.TestCase):
    """🧩 Component state samples: empty, error, a very long title (Japanese too) and a 320px frame, per component, for catalog_document and the front page."""
    PAIRS = [(c, s) for c in ('card', 'field', 'list') for s in ('empty', 'error', 'long-title', 'narrow')]

    def test_the_list_names_every_component_and_state_once(self):
        listed = ui.state_samples()
        self.assertEqual([(e['component'], e['state']) for e in listed], self.PAIRS)
        self.assertEqual((ui.STATE_COMPONENTS, ui.STATE_NAMES), (('card', 'field', 'list'), ('empty', 'error', 'long-title', 'narrow')))
        self.assertEqual(len(listed), len(self.PAIRS), 'covered + unreachable + uncovered = total: 12 + 0 + 0')
        for entry in listed:
            identity = f"state-{entry['component']}-{entry['state']}"
            self.assertEqual(entry, {'id': identity, 'selector': '#' + identity, 'component': entry['component'], 'state': entry['state'],
                                     'width': 320 if entry['state'] == 'narrow' else None})
        self.assertEqual(ui.STATE_NARROW_WIDTH, 320)

    def test_each_sample_is_found_by_its_id_and_data_attributes(self):
        for component, state in self.PAIRS:
            with self.subTest(component=component, state=state):
                tree = blueprobe.HtmlTree(ui.state_sample_html(component, state))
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
                html = ui.state_sample_html(component, state)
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
        for component in ui.STATE_COMPONENTS:
            html = ui.state_sample_html(component, 'empty')
            self.assertIn('Add the first item', html)
            self.assertIn('class="ui-muted"', html)
            self.assertNotIn('role="alert"', html)

    def test_error_is_announced_and_offers_a_retry_or_ties_the_message_to_the_input(self):
        for component in ('card', 'list'):
            html = ui.state_sample_html(component, 'error')
            self.assertEqual(html.count('role="alert"'), 1)
            self.assertIn('Try again', html)
        tree = blueprobe.HtmlTree(ui.state_sample_html('field', 'error'))
        inputs = [node.attributes for node in tree.css('input')]
        self.assertEqual((inputs[0]['aria-invalid'], inputs[0]['aria-describedby']), ('true', 'state-field-error-input-error'))
        self.assertIn('state-field-error-input-error', [node.attributes['id'] for node in tree.css('[id]')])
        self.assertEqual(ui.state_sample_html('field', 'error').count('Enter a name before saving.'), 1)
        self.assertIn('Try again', ui.state_sample_html('field', 'error'))

    def test_a_very_long_title_is_japanese_and_has_a_token_with_no_break(self):
        for component in ui.STATE_COMPONENTS:
            html = ui.state_sample_html(component, 'long-title')
            self.assertIn(ui._STATE_LONG_TITLE, html)
            self.assertRegex(html, r'[ぁ-ん]')
            self.assertRegex(html, r'[A-Za-z_]{60}')
        self.assertLessEqual(len(ui._STATE_LONG_TITLE), 200)

    def test_normal_titles_stay_short(self):
        for component, title in (('card', 'Inbox'), ('field', 'Display name'), ('list', 'Reading list')):
            for state in ('empty', 'error', 'narrow'):
                self.assertIn(title, ui.state_sample_html(component, state))
                self.assertNotIn(ui._STATE_LONG_TITLE, ui.state_sample_html(component, state))

    def test_heading_level_follows_the_page_outline(self):
        self.assertIn('<h3>Inbox</h3>', ui.state_sample_html('card', 'empty'))
        self.assertIn('<h5>Inbox</h5>', ui.state_sample_html('card', 'empty', heading_level=5))
        self.assertIn('<h5>Reading list</h5>', ui.state_sample_html('list', 'empty', heading_level=5))

    def test_unknown_samples_fail_closed(self):
        for component, state in (('table', 'empty'), ('card', 'loading'), ('', ''), (None, 'empty'), ('card', None), (['card'], 'empty'), ('card', {})):
            with self.subTest(component=component, state=state):
                with self.assertRaises(ValueError):
                    ui.state_sample_html(component, state)

    def test_the_section_indexes_every_sample(self):
        html = ui.state_samples_html()
        tree = blueprobe.HtmlTree(html)
        ids = [node.attributes['id'] for node in tree.css('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([node.attributes['id'] for node in tree.css('[data-ui-component]')], [e['id'] for e in ui.state_samples()])
        links = [node.attributes for node in tree.css('a[data-ui-sample]')]
        self.assertEqual([a['data-ui-sample'] for a in links], [e['id'] for e in ui.state_samples()])
        for link in links:
            self.assertEqual(link['href'], '#' + link['data-ui-sample'])
            self.assertIn(link['data-ui-sample'], ids)
        self.assertEqual(html.count('data-ui-state-index'), 1)
        self.assertEqual(html.count('data-ui-state-samples'), 1)
        self.assertEqual(html.count('<h3>Component states</h3>'), 1)
        self.assertEqual(html.count('<h4>'), 8)
        self.assertEqual(ui.state_samples_html(heading_level=2).count('<h2>Component states</h2>'), 1)
        self.assertIn('<h3>Inbox</h3>', ui.state_samples_html(heading_level=2))
        self.assertFalse(any(tree.css(tag) for tag in ('script', 'img', 'iframe', 'link')))

    def test_the_front_page_cards_carry_the_samples(self):
        cards = ui._example_cards('./examples/')
        self.assertTrue(cards.endswith(ui.state_samples_html()))
        self.assertEqual(cards.count('data-ui-component='), 12)
        page = (ROOT / 'ui.html').read_text(encoding='utf-8')
        self.assertIn(ui.state_samples_html(), page)
        self.assertEqual(page.count('data-ui-state-samples'), 1)
        self.assertIn(ui.css_source('states.css'), page)
        ids = re.findall(r' id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)), 'one DOM id per element on the front page')

    def test_the_catalog_names_each_sample_and_renders_it(self):
        spec = ui.state_catalog()
        before = copy.deepcopy(spec)
        self.assertEqual(ui.example_data('catalog-states'), spec)
        self.assertEqual([(i['component'], i['state']) for i in spec['items']], self.PAIRS)
        self.assertEqual([i['id'] for i in spec['items']], [e['id'] for e in ui.state_samples()])
        page = ui.catalog_document(spec)
        self.assertEqual(spec, before)
        self.assertEqual(page, ui.catalog_document(spec))
        tree = blueprobe.HtmlTree(page)
        ids = [node.attributes['id'] for node in tree.css('[id]')]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in ui.state_samples():
            self.assertIn(entry['id'], ids)
            self.assertIn('catalog-item-' + entry['id'], ids)
            self.assertEqual(page.count(ui.state_sample_html(entry['component'], entry['state'])), 1)
        self.assertEqual(len(tree.css('h1')), 1)
        self.assertFalse(any(tree.css(tag) for tag in ('script', 'link', 'img', 'iframe', 'base')))
        self.assertEqual(page.count(ui.css_source('states.css')), 1)
        for node in tree.css('a'):
            attrs = node.attributes
            if attrs['href'].startswith('#'):
                self.assertIn(attrs['href'][1:], ids)

    def test_a_catalog_without_samples_is_unchanged(self):
        for name in ('catalog-report', 'catalog-projects'):
            self.assertNotIn('ui-state', ui.catalog_document(ui.example_data(name)))

    def test_a_catalog_may_mix_samples_with_plain_items(self):
        spec = ui.example_data('catalog-report')
        spec['items'].append({'id': 'one', 'title': 'One sample', 'component': 'card', 'state': 'empty'})
        page = ui.catalog_document(spec)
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
                    ui.catalog_document({**base, 'items': items})

    def test_the_cli_prints_and_renders_the_states(self):
        shown = pswb_cli('--example', 'catalog-states', timeout=60)
        self.assertEqual((shown.returncode, json.loads(shown.stdout)), (0, ui.state_catalog()))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'states.json'
            path.write_text(shown.stdout, encoding='utf-8')
            done = pswb_cli('--catalog', str(path), timeout=60)
        self.assertEqual((done.returncode, done.stdout), (0, ui.catalog_document(ui.state_catalog())))

    GOLDEN = json.loads((ROOT / 'tests/fixtures/state_samples.json').read_text(encoding='utf-8'))

    @staticmethod
    def main_of(page):
        return re.search(r'<main.*</main>', page, re.S).group(0)

    def test_the_markup_and_wording_of_every_sample_is_pinned(self):
        """The 12 samples, their section and the catalog are reviewed output (tests/fixtures/state_samples.json), so a changed word, class or attribute is a visible diff."""
        for entry in ui.state_samples():
            self.assertEqual(ui.state_sample_html(entry['component'], entry['state']), self.GOLDEN['samples'][entry['id']], entry['id'])
        self.assertEqual(set(self.GOLDEN['samples']), {e['id'] for e in ui.state_samples()})
        self.assertEqual(ui.state_samples_html(), self.GOLDEN['section'])
        self.assertEqual(ui.state_catalog(), self.GOLDEN['catalog'])
        self.assertEqual(ui.css_source('states.css'), self.GOLDEN['css'])
        self.assertEqual(self.main_of(ui.catalog_document(ui.state_catalog())), self.GOLDEN['catalog_main'])
        self.assertEqual(self.main_of(ui.catalog_document(ui.example_data('catalog-report'))), self.GOLDEN['catalog_report_main'], 'a catalog without samples is as it was')

    def test_a_catalog_without_samples_carries_no_sample_sheet_or_residue(self):
        page = ui.catalog_document(ui.example_data('catalog-report'))
        style = re.search(r'<style>(.*?)</style>', page, re.S).group(1)
        self.assertTrue(style.endswith('.ui-catalog section{scroll-margin-top:1rem}'))
        self.assertNotIn(ui.css_source('states.css'), page)
        with_samples = re.search(r'<style>(.*?)</style>', ui.catalog_document(ui.state_catalog()), re.S).group(1)
        self.assertTrue(with_samples.endswith(ui.css_source('states.css')))

    def test_text_from_the_tables_is_escaped(self):
        hostile = '<b>&"x'
        with mock.patch.dict(ui._STATE_NOTES['card'], {'empty': hostile, 'error': hostile}), \
                mock.patch.dict(ui._STATE_NOTES['field'], {'empty': hostile, 'error': hostile, 'narrow': hostile}), \
                mock.patch.dict(ui._STATE_NOTES['list'], {'empty': hostile, 'error': hostile}), \
                mock.patch.dict(ui._STATE_TITLES, {'card': hostile, 'field': hostile, 'list': hostile}), \
                mock.patch.object(ui, '_STATE_LIST_LINKS', (hostile,)):
            for component, state in (('card', 'empty'), ('card', 'error'), ('field', 'empty'), ('field', 'error'), ('field', 'narrow'),
                                     ('list', 'empty'), ('list', 'error'), ('list', 'narrow')):
                html = ui.state_sample_html(component, state)
                self.assertNotIn('<b>', html, (component, state))
                self.assertIn('&lt;b&gt;&amp;', html, (component, state))

    def test_the_sample_fields_name_their_error(self):
        item = {'id': 'a', 'title': 'a', 'component': 'card'}
        for items, message in (([item], '^component and state go together$'), ([{**item, 'state': 'empty'}, {**item, 'id': 'b', 'state': 'empty'}], '^duplicate state sample$'),
                               ([{**item, 'extra': 1}], '^invalid item fields$')):
            with self.assertRaisesRegex(ValueError, message):
                ui.catalog_document({'schema': 'pswb-catalog/1', 'title': 'T', 'items': items})
        with self.assertRaisesRegex(ValueError, "^unknown state sample: 'table' 'empty'$"):
            ui.state_sample_html('table', 'empty')
        page = ui.catalog_document({'schema': 'pswb-catalog/1', 'title': 'T', 'items': [{**item, 'title': 'tt', 'summary': 'S', 'state': 'empty'}]})
        self.assertIn('<h2>tt</h2><p>S</p><div class="ui-state-sample"', page, 'no category, no badge')

    def test_the_cards_are_the_grid_then_the_samples(self):
        cards = ui._example_cards('./examples/')
        self.assertTrue(cards[:-len(ui.state_samples_html())].endswith('</article></section>'))

    def test_the_sheet_lifts_every_control_to_44px_and_keeps_the_narrow_frame_at_320px(self):
        css = ui.css_source('states.css')
        for rule in ('.ui-state-narrow{width:320px}', 'min-height:44px', '.ui-state-index a,.ui-state-list a,.ui-catalog a{display:inline-flex;align-items:center;min-height:44px}',
                     '.ui-state-frame{max-width:100%'):
            self.assertIn(rule, css)
        self.assertTrue(css.startswith('@layer components{'))


# ═══ 🔎 collection filter ═════════════════════════════════════════════════════════════════════════════════

FILTER_CASES = json.loads((ROOT / "tests/fixtures/collection_filter_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", FILTER_CASES["cases"], ids=lambda c: c["name"])
def test_python_filter_and_cli(case):
    request = copy.deepcopy(case["request"])
    assert filter_request(request) == case["expected"]
    assert request == case["request"]
    result = pswb_cli("--collection", stdin=json.dumps(request, ensure_ascii=False))
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert json.loads(result.stdout) == case["expected"]
    assert result.stdout.endswith("\n")


@pytest.mark.parametrize("payload", FILTER_CASES["invalid"])
def test_invalid_request_fails_closed(payload):
    result = pswb_cli("--collection", stdin=json.dumps(payload))
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith("error: ")


def test_malformed_json_fails_without_partial_output():
    for data in ("{", '{"items": [], "query": NaN}', '{"items": []} trailing'):
        result = pswb_cli("--collection", stdin=data)
        assert result.returncode == 2
        assert result.stdout == ""


@pytest.mark.skipif(not node26(), reason="Node 26+ is optional in Python-only environments")
def test_node_reaches_the_same_tool_through_the_shared_launcher():
    # No Node twin: Node runs pysaiyanweboo.py --collection via vendor/py_launch.cjs, so both routes share one implementation.
    env = {**os.environ, "PYTHON": sys.executable}
    run = lambda request: cli_args.run_node(ROOT / "vendor/py_launch.cjs", "--", ROOT / "pysaiyanweboo.py", "--collection", env=env, stdin=request, timeout=60)
    for case in FILTER_CASES["cases"]:
        result = run(json.dumps(case["request"], ensure_ascii=False))
        assert result.returncode == 0, (case["name"], result.stderr)
        assert json.loads(result.stdout) == case["expected"]
    for request in FILTER_CASES["invalid"]:
        result = run(json.dumps(request))
        assert result.returncode == 2
        assert result.stdout == ""

    for malformed in ("{", '{"items": [], "query": NaN}', '{"items": []} trailing'):
        result = run(malformed)
        assert result.returncode == 2
        assert result.stdout == ""
        assert result.stderr.startswith("error: ")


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
# Python (``pysaiyanweboo.source_*``) is the reference; ``source.js`` must agree: ``tests/fixtures/source/cases.json`` is run by both.

FIX = ROOT / "tests" / "fixtures" / "source"

SOURCE_CASES = json.loads((FIX / "cases.json").read_text(encoding="utf-8"))
POKEMON = json.loads((FIX / "pokeapi.spec.json").read_text(encoding="utf-8"))
DITTO = (FIX / "ditto.json").read_text(encoding="utf-8")
DITTO_MD = (FIX / "ditto.md").read_text(encoding="utf-8")


def _minimal(**over):
    spec = {"id": "t", "label": "Name", "name": "[a-z]+", "url": "https://example.test/{name}", "title": "T",
            "tables": [{"headers": ["a"], "rows": [[{"key": "a"}]]}]}
    spec.update(over)
    return spec


@pytest.mark.parametrize("case", SOURCE_CASES["extract"], ids=lambda c: c["name"])
def test_extract_cases_match_source_js(case):
    if "markdown" in case:
        assert ui.source_markdown(ui.source_extract(case["spec"], case["source"])) == case["markdown"]
    else:
        with pytest.raises(ValueError) as caught:
            ui.source_extract(case["spec"], case["source"])
        assert str(caught.value) == case["error"]


def test_name_and_url_cases_match_source_js():
    names = SOURCE_CASES["names"]
    for text, want in names["valid"]:
        assert ui.source_name(names["spec"], text) == want
    for text in names["invalid"]:
        assert ui.source_name(names["spec"], text) == ""
    for text, want in names["urls"]:
        assert ui.source_url(names["spec"], text) == want


def test_pokemon_spec_reproduces_the_lab_markdown_byte_for_byte():
    # tests/fixtures/source/ditto.md is what MAKIMONO's adapters/pokeapi.py writes for the same JSON.
    extract = ui.source_extract(POKEMON, DITTO)
    assert ui.source_markdown(extract) == DITTO_MD
    assert ui.source_markdown(ui.source_extract(POKEMON, json.loads(DITTO))) == DITTO_MD
    assert extract["title"] == "ditto (#132)" and [t["headers"] for t in extract["tables"]][0] == ["type", "height m", "weight kg"]
    assert ui.source_url(POKEMON, " Ditto ") == "https://pokeapi.co/api/v2/pokemon/ditto"
    assert ui.source_url(POKEMON, "../x") == "" and ui.source_url(POKEMON, "") == ""


def test_extract_limits_and_messages():
    with pytest.raises(ValueError, match="exceeds"):
        ui.source_extract(POKEMON, " " * (ui.SOURCE_LIMIT + 1))
    small = dict(POKEMON, limit=10)
    with pytest.raises(ValueError, match="exceeds 10 bytes"):
        ui.source_extract(small, DITTO)
    with pytest.raises(ValueError, match="source is not JSON"):
        ui.source_extract(POKEMON, "{")
    with pytest.raises(ValueError, match="not a PokéAPI pokemon response"):
        ui.source_extract(POKEMON, '{"name":"x","id":1}')
    # With no custom error text the generic one is used; deep nesting never escapes as another exception type.
    with pytest.raises(ValueError, match="not the expected response"):
        ui.source_extract(_minimal(), "{}")
    with pytest.raises(ValueError):  # a pathologically deep document is refused, never a RecursionError
        ui.source_extract(_minimal(), "[" * 100000 + "]" * 100000)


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
    (lambda s: s.update(limit=ui.SOURCE_LIMIT + 1), "limit range"),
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
        ui.source_spec(spec)
    with pytest.raises(ValueError):
        ui.source_panel_html(spec)


def test_spec_validation_accepts_the_shipped_specs_and_non_objects_fail():
    assert ui.source_spec(POKEMON) is POKEMON and ui.source_spec(_minimal())
    for bad in (None, [], "x", 3):
        with pytest.raises(ValueError):
            ui.source_spec(bad)


def test_panel_html_carries_the_spec_and_escapes_text():
    spec = _minimal(label='<b>"Name"</b>', heading="<script>x</script>", note="a & b", placeholder='"><img src=x>')
    page = ui.source_panel_html(spec, heading_level=3)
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
    assert "<h2>" in ui.source_panel_html(spec, heading_level=9)
    assert "<h2>" in ui.source_panel_html(spec, heading_level="3")
    assert "example.test" not in re.sub(r'data-source-spec="[^"]*"', "", page)


def test_panel_html_for_pokemon_has_stable_ids():
    page = ui.source_panel_html(POKEMON)
    assert 'id="source-pokemon"' in page and 'for="pokemon-name"' in page and 'id="pokemon-text"' in page
    assert ">Pokémon<" in page and "Pokémon name or number" in page


def test_css_and_js_are_python_data_and_ship_with_the_bundle():
    css = ui.bundled_css()
    assert ".ui-source-row" in css and ".ui-source-error" in css and "var(--ui-danger)" in css
    assert ui._CSS["source.css"].startswith("@layer components{")
    assert "source.js" in ui.js_modules() and "pswbSource" in ui.js_modules()["source.js"]
    # No module ships a network address of its own: the spec names it.
    assert "https://" not in ui.js_modules()["source.js"]


def test_source_module_is_opt_in_and_written_by_site_export(tmp_path):
    assert "source.js" not in ui.render_document("A") and "data-ui-source" not in ui.render_document("A")
    assert ui.js_source("source.js") is ui.js_modules()["source.js"]
    assert "js/source.js" in "".join(ui.write_js(tmp_path)).replace("\\", "/")
    assert (tmp_path / "js" / "source.js").read_text(encoding="utf-8") == ui.js_modules()["source.js"]


def test_markdown_never_breaks_the_table_shape():
    out = ui.source_markdown({"title": "a\nb", "tables": [{"headers": ["x|y"], "rows": [["1|2\n3"], ["\r"]]}]})
    assert out == "# a b\n\n| x\\|y |\n| --- |\n| 1\\|2 3 |\n|   |\n"
    for line in out.splitlines()[2:]:
        assert line.startswith("| ") and line.endswith(" |")


def test_spec_is_not_mutated():
    before = copy.deepcopy(POKEMON)
    ui.source_extract(POKEMON, DITTO)
    ui.source_panel_html(POKEMON)
    ui.source_url(POKEMON, "ditto")
    assert POKEMON == before


@pytest.mark.skipif(not node26(), reason="run_node requires Node 26+")
def test_node_source_contract():
    # source.js in Node: the same cases (tests/fixtures/source/cases.json), loadSource with a fake fetch and bindSource on a fake panel.
    source_js = r"""const assert=require('node:assert/strict');
const fs=require('fs'),path=require('path');
const ui=require('./js/source.js');
const read=n=>fs.readFileSync(path.join(REPO,'tests','fixtures','source',n),'utf8');
const cases=JSON.parse(read('cases.json'));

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
const pokemon=JSON.parse(read('pokeapi.spec.json')),ditto=read('ditto.json');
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
    assert "source.js ok" in node_js(source_js).stdout


# ═══ 🎲 theme seed ════════════════════════════════════════════════════════════════════════════════════════
# The seed dial: theme.js gives the tokens of pysaiyanweboo.random_theme, seed for seed (Node), and the dial's HTML.
#
# Browser behaviour (dial, 🎲, ✖️, tap on a wall cell, named themes taking over) is in tests/integration/pages_browser.py.


def node_tokens(seeds):
    """randomTheme(seed) for every seed, run by Node on the module exactly as the page embeds it."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "theme.mjs").write_text(ui.js_source("theme.js"), encoding="utf-8")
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
        expected = ui.random_theme(seed)
        assert tokens == expected, seed
        assert list(tokens) == list(expected), seed               # the same order too: the page writes them out as Python does


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_a_seed_that_is_not_a_safe_integer_is_refused():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "theme.mjs").write_text(ui.js_source("theme.js"), encoding="utf-8")
        (root / "run.mjs").write_text("import{randomTheme}from'./theme.mjs';const bad=[];for(const s of [1.5,NaN,Infinity,2**53,'3',null])"
                                      "{try{randomTheme(s);bad.push(String(s))}catch(e){if(!(e instanceof RangeError))bad.push(String(s))}}"
                                      "process.stdout.write(JSON.stringify(bad))", encoding="utf-8")
        done = subprocess.run([node26(), str(root / "run.mjs")], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == []


def test_theme_js_is_a_module_and_the_page_is_not_given_anything_to_run_by_it():
    assert "theme.js" in ui.js_modules()
    source = ui.js_source("theme.js")
    for name in ("randomTheme", "applySeed", "clearSeed", "bindSeed"):
        assert f"export function {name}" in source
    for banned in ("fetch(", "XMLHttpRequest", "WebSocket", "eval(", "innerHTML", "sessionStorage", "document.cookie"):
        assert banned not in source
    assert "</script" not in source.lower()


def test_the_dial_html_is_one_fieldset_with_the_hooks_bindSeed_looks_for():
    html = ui.seed_dial_html()
    for hook in ("data-ui-seed ", "data-ui-seed-out", "data-ui-seed-roll", "data-ui-seed-off", 'type="range"', 'max="99"'):
        assert hook in html
    assert html.startswith("<fieldset") and html.endswith("</fieldset>") and html.count("<fieldset") == 1
    assert 'max="12"' in ui.seed_dial_html(maximum=12)
    for bad in (0, -1, 2**31, 1.5, "9", True, None):
        with pytest.raises(ValueError):
            ui.seed_dial_html(maximum=bad)


def test_front_html_is_one_main_view_a_menu_and_one_room_per_entry():
    rooms = [{"id": "alpha", "emoji": "🅰️", "title": "Alpha <b>", "text": "First & best", "link": "Go", "html": '<p id="alpha">a</p>'},
             {"id": "beta", "emoji": "🅱️", "title": "Beta", "html": '<section><h2 id="beta">b</h2></section>'}]
    page = ui.front_html("<p>MAIN</p>", rooms, title="Hub & <Co>", lead="Lead <i>", tags=("v1",), icon="./i.png", tools=ui.seed_roll_html())
    assert page.count('<main class="ui-front">') == 1 and page.index("<p>MAIN</p>") < page.index('class="ui-room"')
    assert page.count('class="ui-room"') == 3                                                                         # the menu and two rooms
    assert '<section class="ui-room" id="rooms">' in page
    assert 'href="#alpha">Go →</a>' in page and 'href="#beta">Open →</a>' in page                                    # the link defaults to Open
    assert "Hub &amp; &lt;Co&gt;" in page and "Alpha &lt;b&gt;" in page and "First &amp; best" in page and "Lead &lt;i&gt;" in page
    assert "<b>" not in page and "<i>" not in page
    assert page.count('href="#rooms"') == 3 and page.count('href="#"') == 3                                          # 🚪 on the bar and in each room, ✖️ in each room and the menu
    assert '<img src="./i.png" width="32" height="32" alt="Hub &amp; &lt;Co&gt; icon">' in page and "data-ui-seed-roll" in page
    assert ":is(:target,:has(:target))" in ui.front_css() and "visibility:hidden" in ui.front_css()                   # rooms open by CSS alone
    assert ui.front_html("", rooms, title="x") == ui.front_html("", rooms, title="x") and "<img" not in ui.front_html("", rooms, title="x")


def test_front_html_refuses_rooms_it_cannot_open():
    ok = {"id": "a", "emoji": "A", "title": "A", "html": '<p id="a"></p>'}
    for bad in ([], [ok, ok], [{**ok, "id": "rooms"}], [{**ok, "id": "A B"}], [{**ok, "html": "<p></p>"}], [{**ok, "extra": 1}], [{"id": "a", "emoji": "A", "title": "A"}],
                [dict(ok, title="")], "nope", None, [ok] * 25):
        with pytest.raises(ValueError):
            ui.front_html("", bad, title="t")
    for kwargs in ({"icon": "javascript:alert(1)"}, {"icon": "//evil.example/x.png"}, {"tags": ["x"] * 7}, {"tags": "v1"}):
        with pytest.raises(ValueError):
            ui.front_html("", [ok], title="t", **kwargs)


def test_front_document_is_one_file_with_the_bundle_the_rules_and_the_icons():
    room = {"id": "a", "emoji": "A", "title": "A", "html": '<p id="a"></p>'}
    page = ui.front_document("<p>M</p>", [room], title="T", css=".x{}", scripts=ui.module_script("1;"), document_title="Tab", favicon="./f.png", icon="./i.png")
    assert "<title>Tab</title>" in page and '<link rel="icon" type="image/png" href="./f.png">' in page and '<link rel="apple-touch-icon" href="./i.png">' in page
    assert ui.front_css() in page and ".x{}" in page and 'rel="stylesheet"' not in page and "<script type=\"module\">1;</script>" in page


def test_render_document_icons_are_optional_png_links_that_stay_local_or_https():
    assert "rel=\"icon\"" not in ui.render_document("x") and "apple-touch-icon" not in ui.render_document("x")
    page = ui.render_document("x", favicon="https://example.test/f.png", touch_icon="./i.png")
    assert '<link rel="icon" type="image/png" href="https://example.test/f.png">' in page and '<link rel="apple-touch-icon" href="./i.png">' in page
    for bad in ("javascript:alert(1)", "data:image/png;base64,AAAA", "//evil.example/x.png", "./i.png?x=1", "", "https://u:p@example.test/x.png"):
        with pytest.raises(ValueError):
            ui.render_document("x", favicon=bad)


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
    html = ui.toolbar_html(_TOOLBAR, id="tools", candidates_id="cands", inside={"file": "<input type=file hidden>"},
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
    assert ui.COMPONENTS["toolbar"] == {"html": "toolbar_html", "css": ("toolbar.css",), "js": ("ui.js",), "spec": "toolbar_validate"}
    # 📥 a candidate with accept gets the toolbar's own hidden chooser (one per act, at the end); its button runs nothing until a file
    imports = [("file", [{"act": "import", "face": "📥", "word": "インポート", "words": "インポート", "close": True, "candidates": [
        {"face": "画像", "act": "image", "words": "画像", "accept": "image/png,image/jpeg"},
        {"face": "カメラ", "act": "camera", "words": "カメラ", "accept": "image/png", "capture": "environment"},
        {"face": "JSON", "act": "open", "words": "JSON", "accept": ".json,application/json"}, {"face": "シェルフ", "act": "shelf"}]}])]
    files = ui.toolbar_html(imports)
    assert re.findall(r'<input type="file" hidden data-ui-file="([a-z]+)" accept="([^"]+)"( capture="environment")? aria-label="[^"]+" />', files) == [
        ("image", "image/png,image/jpeg", ""), ("camera", "image/png", ' capture="environment"'), ("open", ".json,application/json", "")]
    assert files.endswith(' />' + "</div>") and 'data-acts="image camera open shelf"' in files and ui.toolbar_validate(ui.toolbar_validate(imports))
    css = ui.css_source("toolbar.css")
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
            ui.toolbar_validate(groups)
    with pytest.raises(ValueError, match="name no group"):
        ui.toolbar_html(_TOOLBAR, after={"nope": ""})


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
    button = ui.labels_switch_html()
    assert 'data-ui-labels-switch data-ui-word="📱 To iconic" aria-pressed="false"' in button and button.endswith(">💻</button>")
    assert 'aria-label="💻 To textual ⇄ 📱 To iconic"' in button
    assert ' id="labels-switch" data-ui-labels-switch' in ui.labels_switch_html(id="labels-switch") and " id=" not in button
    assert "&lt;b&gt;" in ui.labels_switch_html(word="<b>") and ui.COMPONENTS["labels-switch"] == {
        "html": "labels_switch_html", "css": (), "js": ("ui.js",), "mount": "bindLabels();"}
    js = ui.js_source("ui.js")
    line = next(l for l in js.splitlines() if l.startswith("export function bindLabels("))
    for part in ('dataset.uiLabels=v==="words"?"words":"emoji"', 'const[read,write]=keeper(key);show(read()||body.dataset.uiLabels)', 'const flip=()=>write(show(',
                 '"ui-chrome-action"', 'e.detail.key==="labels"', '"aria-pressed"'):
        assert part in line, part
    assert line.count("write(") == 1 and line.index("write(") > line.index("const flip")   # only a flip is remembered, not the default
    core = ui.core_css()
    for rule in ("body[data-ui-labels=words] [data-ui-word]{font-size:0}", "[data-ui-word]::after{content:attr(data-ui-word);font-size:14px}",
                 "[data-ui-group]~[data-ui-group]{border-top:1px dashed var(--ui-border);padding-top:8px}"):
        assert rule in core and core.index(rule) > core.rindex("@layer components{"), rule   # after the layer: a component's size loses


def test_the_curl_panel_and_theme_switch_are_builders_with_the_hooks_their_modules_bind():
    panel = ui.curl_panel_html()
    assert panel.count("data-ui-curl") == 1 and "data-curl-input" in panel and "data-curl-run" in panel and "data-curl-output" in panel
    assert "<h3>" in ui.curl_panel_html(heading_level=3) and "&lt;x&gt;" in ui.curl_panel_html("curl http://x/?a=<x>")
    for bad in ("x" * 2001, None, 5):
        with pytest.raises(ValueError):
            ui.curl_panel_html(bad)
    switch = ui.theme_switch_html()
    assert switch.count('name="ui-theme"') == 2 + len(ui.CANDIDATE_THEMES) and switch.count(" checked>") == 1 and 'value="modern" checked' in switch
    # One dropdown instead of seven radios; with page_option the first choice is "the page's own theme" and nothing is preselected.
    select = ui.theme_switch_html(control="select", legend="Color <b>")
    assert select.startswith('<label class="ui-layout-switch">Color &lt;b&gt; <select data-ui-theme-switch>') and select.endswith("</select></label>")
    assert select.count("<option") == 2 + len(ui.CANDIDATE_THEMES) and select.count(" selected>") == 1 and '<option value="modern" selected>' in select
    assert '<option value="terminal">⬛ terminal</option>' in select and '<option value="purple">⬜ purple</option>' in select   # dark / light grounds
    own = ui.theme_switch_html(control="select", page_option="Mode & more")
    assert '<select data-ui-theme-switch><option value="">Mode &amp; more</option><option value="modern">' in own and " selected" not in own
    for bad in ({"control": "tabs"}, {"page_option": "Mode"}):
        with pytest.raises(ValueError):
            ui.theme_switch_html(**bad)
    assert "export function pageTheme(name)" in ui.js_source("ui.js") and "uiThemeChosen" in ui.js_source("ui.js")


def test_dial_html_is_a_range_the_dial_draws_and_validates_its_numbers():
    """dial_html(): a rotary dial (DIAL_CSS, bindDial from dial.js) over a plain range input that keeps the value, keys, form and aria-label."""
    html = ui.dial_html("zoom", minimum=0.1, maximum=4, step=0.05, value=1, label="Zoom", attrs='data-t="zoom"')
    assert html == '<span class="ui-dial" data-ui-dial><input type="range" name="zoom" min="0.1" max="4" step="0.05" value="1" aria-label="Zoom" data-t="zoom"></span>'
    assert ".ui-dial::after{" in ui.DIAL_CSS and "rotate(var(--ui-dial-angle,-135deg))" in ui.DIAL_CSS
    assert ui.js_source("dial.js") == ui.DIAL_JS and "export function bindDial" in ui.DIAL_JS
    for bad in ({"name": "a b"}, {"minimum": 5, "maximum": 5}, {"step": 0}, {"value": 200}):
        with pytest.raises(ValueError):
            ui.dial_html(**{"name": "ok", **bad})


@pytest.mark.skipif(not node26(), reason="Node 26+ not available")
def test_dial_angle_and_value_round_trip_in_node(tmp_path):
    """dialAngle maps a value onto -135..135 degrees; dialValue maps an angle back, snapped to the step and clamped."""
    (tmp_path / "dial.mjs").write_text(ui.js_source("dial.js"), encoding="utf-8")
    (tmp_path / "run.mjs").write_text(
        'import {dialAngle, dialValue} from "./dial.mjs";\n'
        "console.log(JSON.stringify([dialAngle(0, 0, 100), dialAngle(50, 0, 100), dialAngle(100, 0, 100), dialAngle(7, 7, 7), dialAngle(500, 0, 100),"
        " dialValue(-135, 0, 100, 1), dialValue(0, 0, 100, 1), dialValue(135, 0, 100, 1), dialValue(200, 0, 100, 1), dialValue(0, 0.1, 4, 0.05), dialValue(1, 0, 1, 0.3)]));\n",
        encoding="utf-8")
    done = subprocess.run([node26(), str(tmp_path / "run.mjs")], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(done.stdout) == [-135, 0, 135, -135, 135, 0, 50, 100, 100, 2.05, 0.6]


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
const doc = new Node(); doc.children = [table, input, count, notes];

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
        html = ui.table(("Repo", self.hostile), [("Aoi", self.hostile)], id="t", caption=self.hostile, row_ids=("Aoi#1",))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn('<table class="ui-table" id="t">', html)
        self.assertIn('data-ui-row="Aoi#1"', html)
        self.assertIn('<th scope="col">Repo</th>', html)

    def test_records_table_trusted_cells_and_shape_checks(self):
        html = ui.table(("CI",), [(ui.badge("失敗"),)], id="t", trusted_html=True)
        self.assertIn('<td><span class="ui-tag">失敗</span></td>', html)
        with self.assertRaises(ValueError):
            ui.table(("A", "B"), [("only one",)], id="t")
        with self.assertRaises(ValueError):
            ui.table(("A",), [("x",)], id="t", row_ids=())
        with self.assertRaises(ValueError):
            ui.table(("A",), [], id="bad id")

    def test_stat_tiles_render_text_values(self):
        html = ui.stat_tiles((("PR", 12), ("CI失敗", 2, self.hostile)))
        self.assertEqual(html.count('class="ui-card ui-stat"'), 2)
        self.assertIn('<b class="ui-stat-value">12</b>', html)
        self.assertIn("&lt;script&gt;", html)
        with self.assertRaises(ValueError):
            ui.stat_tiles((("too", "many", "parts", "here"),))

    def test_filter_and_drafts_declare_records_js_hooks(self):
        inputs = blueprobe.HtmlTree(ui.filter_input("t", id="q", count_id="n")).css("input")
        self.assertEqual(len(inputs), 1)
        attrs = inputs[0].attributes
        self.assertEqual(attrs["data-ui-filter"], "#t")
        self.assertEqual(attrs["data-ui-filter-count"], "#n")
        self.assertEqual(attrs["type"], "search")
        areas = blueprobe.HtmlTree(ui.draft_textarea(key="Aoi#1:notes", id="n1", label="メモ")).css("textarea")
        self.assertEqual(len(areas), 1)
        area = areas[0].attributes
        self.assertEqual(area["data-ui-draft"], "Aoi#1:notes")
        selects = blueprobe.HtmlTree(ui.draft_select((("todo", "未着手"), ("done", "完了")), key="Aoi#1:state", id="s1", label="状態", selected="done")).css("select")
        self.assertEqual(len(selects), 1)
        sel = selects[0].attributes
        self.assertEqual(sel["data-ui-draft"], "Aoi#1:state")
        with self.assertRaises(ValueError):
            ui.draft_textarea(key="bad key with spaces", id="n2", label="x")
        with self.assertRaises(ValueError):
            ui.filter_input("bad id", id="q")

    def test_records_io_and_board_markup(self):
        html = ui.records_board(ui.records_io(filename="audit.json"), id="board")
        self.assertIn('<section class="ui-records" id="board" data-ui-records>', html)
        self.assertIn('data-ui-export="audit.json"', html)
        self.assertIn('accept="application/json" data-ui-import data-chrome-io="↑ JSON" hidden', html)
        with self.assertRaises(ValueError):
            ui.records_io(filename="../x.json")

    def test_records_module_is_shared_opt_in_and_valid(self):
        self.assertIn("records.js", ui.SHARED_SCRIPT_NAMES)
        self.assertIn("records.js", ui.js_modules())
        self.assertEqual(ui.shared_scripts(".", names=("records.js",)), ("./js/records.js",))
        self.assertNotIn("records.js", ui.render_document("A"))
        source = ui.js_source("records.js")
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
        kana = re.search(r'const KANA="([^"]+)"', ui.js_source("records.js"))[1][:64]             # a spell of 64 draws from the first 64
        self.assertEqual((len(kana), len(set(kana))), (64, 64))
        self.assertFalse(set(kana) & set("をんぁぃぅぇぉっゃゅょ"))                     # none a typist confuses with its neighbour
        layout = [("version", 4), ("level", 7), ("gold", 16), ("hp", 10), ("mp", 10), ("items", 24), ("flags", 25)]   # 96 bits: 12 bytes
        state = {"version": 1, "level": 12, "gold": 3456, "hp": 87, "mp": 30, "items": 45, "flags": 126991}
        packed = ui.bits_pack(layout, state)
        spell = ui.spell_text(packed)
        self.assertEqual((len(packed), spell), (12, "ういむつむ ふあうぐえごあ あかるいび\nあび"))   # 19 kana in lines of 5 7 5
        self.assertEqual(ui.bits_unpack(layout, ui.spell_bytes(spell)), state)
        self.assertEqual(ui.spell_bytes("  ウイムツム　ふあうぐえごあ\r\nあかるいび あび\n"), packed)          # katakana and any spacing
        self.assertEqual((ui.spell_text(b""), ui.spell_bytes("ぼぼび")), ("ぼぼび", b""))
        self.assertEqual(ui.bits_pack([("a", 1), ("b", 3)], {"a": True}), b"\x80")                # a missing value is 0, a flag is 1
        letters = spell.replace(" ", "").replace("\n", "")
        wrong = [letters[:i] + other + letters[i + 1:] for i in range(len(letters)) for other in kana if other != letters[i]]   # every one-kana slip
        wrong += [letters[:i] + letters[i + 1] + letters[i] + letters[i + 2:] for i in range(len(letters) - 1) if letters[i] != letters[i + 1]]
        wrong += [letters[:-1], letters + "あ", "", "abc", "ゔ" + letters[1:], "を" + letters[1:]]
        for text in wrong:
            with self.assertRaisesRegex(ValueError, "^じゅもんが ちがいます$"):
                ui.spell_bytes(text)
        values = [None, 0, -1.5, "", "🍠 やくそう \"x\"", [], {}, {"schema": "world-save/1", "level": 12, "bag": ["🍠", "やくそう"], "flags": {"a": True}}]
        for value in values:
            self.assertEqual(ui.save_state(ui.save_text(value)), value)
        line = ui.save_text(values[-1])
        self.assertRegex(line, r"^[A-Za-z0-9_-]+$")
        self.assertEqual(ui.save_state("  " + line[:9] + "\n" + line[9:] + " "), values[-1])
        for text in (line[:-2], line[:5] + ("A" if line[5] != "A" else "B") + line[6:], "", "!!", line[1:]):
            with self.assertRaisesRegex(ValueError, "cut or changed"):
                ui.save_state(text)
        for bad, error in ((lambda: ui.bits_pack(layout, {"level": 128}), "level does not fit 7 bits"), (lambda: ui.bits_pack(layout, {"lv": 1}), "no field lv"),
                           (lambda: ui.bits_pack([("a", 0)], {}), "a layout is"), (lambda: ui.bits_pack([("a", 1), ("a", 2)], {}), "names each field once"),
                           (lambda: ui.bits_unpack(layout, packed + b"\0"), "not this layout's"), (lambda: ui.bits_unpack([("a", 3)], b"\x01"), "not this layout's"),
                           (lambda: ui.save_text(float("nan")), "")):
            with self.assertRaisesRegex(ValueError, error):
                bad()
        cases = []                                                                # 🎲 random layouts, values and bytes through both languages
        for _ in range(120):
            fields = [(f"f{i}", rng.randint(1, 32)) for i in range(rng.randint(1, 9))]
            numbers = {name: rng.randrange(1 << width) for name, width in fields if rng.random() < .85}
            data = ui.bits_pack(fields, numbers)
            extra = rng.randbytes(rng.randint(0, 40))
            cases.append({"layout": fields, "values": numbers, "bytes": list(data), "spell": ui.spell_text(data), "extra": list(extra),
                          "extraSpell": ui.spell_text(extra), "save": ui.save_text({"n": numbers, "t": "じゅもん🍠" * rng.randint(0, 3)})})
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
            self.assertEqual((js["state"], js["save"]), (ui.save_state(case["save"]), case["save"]))            # the same line from both

    def test_a_spell_draws_from_four_character_sets(self):
        """📜 Four alphabets: hiragana, kana, kana and A–Z, and the 128 alphabet plus JIS kanji.
        Python and records.js write the same spell and read each other's, a spell of 128 with one character off or two neighbours
        swapped is never read, and a long JSON saved as kanji is a fraction of its base64url line."""
        rng = random.Random(20261127)
        kana = re.search(r'const KANA="([^"]+)"', ui.js_source("records.js"))[1]
        full = ui._spell_kinds(4096)
        kana_only = ui._spell_kinds("kana")
        self.assertEqual(len(set(kana_only)), 128)
        self.assertTrue(all("ぁ" <= c <= "ゖ" or "ァ" <= c <= "ヶ" for c in kana_only))
        self.assertEqual(kana_only[:102], kana[:102])
        self.assertEqual((len(kana), len(set(full)), ui._spell_kinds(64), ui._spell_kinds(128)), (128, 4096, kana[:64], kana))
        self.assertEqual(kana[:64], "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわがぎぐげござじずぜぞだぢづでどばびぶべぼ")   # 64: as it was
        self.assertTrue(kana[64:66] == "をん" and all("ァ" <= c <= "ヶ" or "A" <= c <= "Z" for c in kana[66:]) and not set(kana) & set("ウカキセヘモヤリヲン"))   # no katakana a hiragana looks like
        self.assertEqual(full[:128], kana)
        kanji = full[128:]
        self.assertTrue(all("\u4e00" <= c <= "\u9fff" for c in kanji))
        self.assertEqual((kanji[:8], kanji[-1]), ("亜唖娃阿哀愛挨姶", "昊"))  # JIS X 0208 order: level 1, then level 2
        self.assertTrue(all(len(c.encode("utf-16-le")) == 2 and unicodedata.normalize("NFKC", c) == c for c in full))   # one unit each, and pasting keeps them
        with self.assertRaisesRegex(ValueError, "kinds is 64, kana, 128 or 4096"):
            ui.spell_text(b"", 256)
        layout = [("version", 4), ("level", 7), ("gold", 16), ("hp", 10), ("mp", 10), ("items", 24), ("flags", 25)]
        state = {"version": 1, "level": 12, "gold": 3456, "hp": 87, "mp": 30, "items": 45, "flags": 126991}
        packed = ui.bits_pack(layout, state)
        spells = {kinds: ui.spell_text(packed, kinds) for kinds in (64, 128, 4096)}
        self.assertEqual(spells, {64: "ういむつむ ふあうぐえごあ あかるいび\nあび", 128: "けヨだあに ヨSああぬをみ あびちのを", 4096: "越碍わ擢あ ホみた唖搭"})   # 19, 17, 10
        spells["kana"] = ui.spell_text(packed, "kana")
        self.assertEqual(len(re.sub(r"\s", "", spells["kana"])), 17)
        self.assertLessEqual(set(spells["kana"]) - {" ", "\n"}, set(kana_only))
        for kinds, spell in spells.items():
            self.assertEqual(ui.bits_unpack(layout, ui.spell_bytes(spell, kinds)), state)
        self.assertEqual([ui.spell_bytes(ui.spell_text(b"", kinds), kinds) for kinds in (64, 128, 4096, "kana")], [b""] * 4)
        letters, chars = spells[128].replace(" ", ""), kana
        wrong = [letters[:i] + other + letters[i + 1:] for i in range(len(letters)) for other in chars if other != letters[i]]   # every one-character slip
        wrong += [letters[:i] + letters[i + 1] + letters[i] + letters[i + 2:] for i in range(len(letters) - 1) if letters[i] != letters[i + 1]]
        for size in range(48):                                                    # … and a slip at each place, and each swap, of spells of every length
            other = ui.spell_text(rng.randbytes(size), 128).replace(" ", "").replace("\n", "")
            wrong += [other[:i] + rng.choice(chars.replace(other[i], "")) + other[i + 1:] for i in range(len(other))]
            wrong += [other[:i] + other[i + 1] + other[i] + other[i + 2:] for i in range(len(other) - 1) if other[i] != other[i + 1]]
        wrong += [letters[:-1], letters + "あ", "", "abc", "ウ" + letters[1:], "亜" + letters[1:], spells[64].replace(" ", "").replace("\n", "")]
        for text in wrong:
            with self.assertRaisesRegex(ValueError, "^じゅもんが ちがいます$"):
                ui.spell_bytes(text, 128)
        for text, kinds in ((spells[128], 64), (spells[4096], 128), (spells[4096][:-1], 4096)):   # read as the kinds it was written in
            with self.assertRaisesRegex(ValueError, "じゅもんが ちがいます"):
                ui.spell_bytes(text, kinds)
        values = [None, 0, -1.5, "", "🍠 やくそう \"x\"", [], {}, {"schema": "world-save/1", "level": 12, "bag": ["🍠", "やくそう"] * 40, "flags": {"a": True}}]
        for value in values:
            for kinds in (64, 128, 4096, "kana"):
                self.assertEqual(ui.save_state(ui.save_text(value, kinds), kinds), value)
        self.assertEqual(ui.spell_bytes(ui.save_text({"a": 1}, "kana"), "kana"), b'\2{"a":1}')
        self.assertEqual(ui.spell_bytes(ui.save_text(values[-1], "kana"), "kana")[0], 3)
        for mode, tag in ((128, 2), ("kana", 0)):
            with self.assertRaisesRegex(ValueError, "cut or changed"):
                ui.save_state(ui.spell_text(bytes([tag]) + b'{"a":1}', mode), mode)
        line, kanji = ui.save_text(values[-1]), ui.save_text(values[-1], 4096)
        self.assertLess(len(re.sub(r"\s", "", kanji)), len(line) // 8)                            # 🈶 deflated, and 12 bits a character against 6
        self.assertEqual(ui.spell_bytes(ui.save_text({"a": 1}, 128), 128), b'\0{"a":1}')          # too short to deflate: kept as it is
        for text, kinds in ((kanji[:-1], 4096), (kanji, 128), (line, 4096), (ui.spell_text(b'\2{}', 128), 128), (ui.spell_text(b"\1not deflate", 128), 128), (ui.spell_text(b"", 4096), 4096)):
            with self.assertRaisesRegex(ValueError, "cut or changed"):
                ui.save_state(text, kinds)
        cases = []                                                                # 🎲 random bytes and states through both languages
        for index in range(60):
            kinds, data = (64, 128, 4096, "kana")[index % 4], rng.randbytes(rng.randint(0, 40))
            saved = {"n": [rng.randrange(1 << 40) for _ in range(rng.randint(0, 6))], "t": "じゅもん🍠" * rng.randint(0, 12)}
            cases.append({"kinds": kinds, "bytes": list(data), "spell": ui.spell_text(data, kinds), "state": saved, "save": ui.save_text(saved, kinds)})
        # A 4096-character-mode save produced before the kana mode was added.
        existing_save = "く愉娠眼窪 堝碩"
        self.assertEqual(ui.save_text({"a": 1}, 4096), existing_save)
        self.assertEqual(ui.save_state(existing_save, 4096), {"a": 1})
        cases.append({"kinds": 4096, "bytes": list(packed), "spell": spells[4096], "state": {"a": 1}, "save": existing_save})
        wrong = rng.sample(wrong[:-7], 300) + wrong[-7:]                          # Node takes a sample (an argument has a size)
        script = r"""import {saveText,saveState,spellText,spellBytes} from "./js/records.js";
const cases=JSON.parse(process.argv[2]),wrong=JSON.parse(process.argv[3]),out=[];
for(const c of cases)out.push({spell:spellText(c.bytes,c.kinds),bytes:[...spellBytes(c.spell,c.kinds)],state:await saveState(c.save,c.kinds),save:await saveText(c.state,c.kinds)});
const refused=wrong.filter(t=>{try{spellBytes(t,128);return false}catch(e){return e.message==="じゅもんが ちがいます"}}).length;
let cut=0;for(const [t,kinds] of [[cases[2].save.slice(0,-1),4096],[cases[2].save,128],[spellText([2,123,125],128),128],[spellText([1,9,9,9],128),128],[spellText([],4096),4096]])
 try{await saveState(t,kinds)}catch(e){cut+=/cut or changed/.test(e.message)}
let fit=0;for(const f of [()=>spellText([],256),()=>spellBytes("あ",32)])try{f()}catch(e){fit+=/kinds is 64, kana, 128 or 4096/.test(e.message)}
const line=saveText({a:1});
console.log(JSON.stringify({out,refused,cut,fit,sync:[typeof line,saveState(line)],promise:saveText({a:1},64) instanceof Promise}))"""
        got = json.loads(node_js(script, json.dumps(cases, ensure_ascii=False), json.dumps(wrong, ensure_ascii=False)).stdout)
        self.assertEqual((got["refused"], got["cut"], got["fit"], got["sync"], got["promise"]), (len(wrong), 5, 2, ["string", {"a": 1}], True))   # the line stays synchronous
        for case, js in zip(cases, got["out"]):
            self.assertEqual((js["spell"], js["bytes"], js["state"]), (case["spell"], case["bytes"], case["state"]))    # the same spell; JavaScript reads Python's
            self.assertEqual(ui.save_state(js["save"], case["kinds"]), case["state"])                                  # and Python JavaScript's

    def test_portable_save_refuses_numeric_rounding(self):
        import base64
        import binascii

        limit = 2**53 - 1
        good = {"numbers": [limit, -limit, 0.25], "exact_id": str(limit + 2)}
        self.assertEqual(ui.save_state(ui.save_text(good)), good)
        for number in (limit + 1, -limit - 1, float("inf")):
            with self.assertRaises(ValueError):
                ui.save_text({"nested": [number]})
        unsafe = b'{"nested":[9007199254740993]}'
        token = base64.urlsafe_b64encode(binascii.crc_hqx(unsafe, 0xFFFF).to_bytes(2, "big") + unsafe).decode().rstrip("=")
        with self.assertRaises(ValueError):
            ui.save_state(token)
        script = """import {saveText,saveState} from './js/records.js';
const [ok,bad]=process.argv.slice(2);
const failures=[()=>saveState(bad),()=>saveText({nested:[9007199254740992]}),()=>saveText([Infinity])];
const refused=failures.filter(f=>{try{f();return false}catch{return true}}).length;
console.log(JSON.stringify([saveState(ok),refused]));"""
        self.assertEqual(json.loads(node_js(script, ui.save_text(good), token).stdout), [good, 3])

    def test_records_css_uses_multiples_of_eight(self):
        css = ui._CSS["records.css"]
        self.assertTrue(all(int(px) % 8 == 0 for px in re.findall(r"(\d+)px", css)), "pixel sizes are multiples of 8")
        for cls in ("ui-table", "ui-stat", "ui-stats", "ui-records-bar", "ui-records-io"):
            self.assertIn("." + cls, css)


@pytest.mark.parametrize('component,tag', (('filter_input', 'input'), ('draft_textarea', 'textarea'), ('draft_select', 'select')))
def test_records_control_observation_rejects_extra_controls(monkeypatch, component, tag):
    render = getattr(ui, component)
    monkeypatch.setattr(ui, component, lambda *args, **kwargs: render(*args, **kwargs) + f'<{tag}></{tag}>')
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
        html = ui.steps_html(self.spec())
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
        html = ui.steps_html(self.spec(statuses=[["todo", "未移管"], ["pass", "移管済み"], ["block", "ブロッカー"]], labels={"record": "判断"}))
        self.assertIn(">未移管</span>", html)
        self.assertIn("<h4>判断</h4>", html)
        self.assertNotIn('value="hold"', html)
        bare = ui.steps_html(self.spec(record=False, toolbar=False))
        self.assertNotIn("data-ui-draft", bare)
        self.assertNotIn("ui-records-bar", bare)

    def test_five_states_are_shared_by_filter_and_record_and_old_tokens_still_work(self):
        html = ui.steps_html(self.spec())
        self.assertEqual([label for _, label in ui.STEP_STATUSES], ["調査中", "着手中", "完了", "保留", "ブロッカー"])
        self.assertEqual(html.count('<option value="doing">着手中</option>'), 3)
        for token in ("todo", "pass", "hold", "block"):
            self.assertIn(f'value="{token}"', html)
        reduced = ui.steps_html(self.spec(statuses=[["todo", "調査中"], ["doing", "着手中"], ["pass", "完了"]]))
        self.assertNotIn('value="hold"', reduced)

    def test_bad_runbooks_are_refused(self):
        good = self.spec()
        for bad in ({**good, "steps": []}, {**good, "steps": good["steps"] * 2}, {**good, "statuses": [["todo", "a"], ["done", "b"]]},
                    {**good, "statuses": [["todo", "a"]]}, {**good, "key": "<bad>"}, {**good, "source": "a b"}, {**good, "extra": 1},
                    {**good, "labels": {"nope": "x"}}, {**good, "steps": [{"id": "Bad", "title": "t", "command": "c"}]},
                    {**good, "steps": [{"id": "x", "title": "t", "command": ""}]}, {**good, "record": "yes"},
                    {**good, "steps": [{"id": "search", "title": "t", "command": "c"}]}):   # the toolbar's id
            with self.assertRaises(ValueError):
                ui.steps_html(bad)

    def test_notice_code_block_draft_input_and_status_filter(self):
        self.assertEqual(ui.notice("a < b", tone="block", title="止まる"), '<p class="ui-callout" data-tone="block"><b>止まる</b> a &lt; b</p>')
        # 🏷 one name, one look: the callout (records.css) and notice_html's band (notice.css) never style each other's class (#627)
        records, band = ui.css_source("records.css"), ui.css_source("notice.css")
        self.assertIn(".ui-callout[data-tone=block]{", records)
        self.assertNotRegex(records, r"\.ui-notice\b")
        self.assertNotIn("ui-callout", band)
        with self.assertRaises(ValueError):
            ui.notice("x", tone="red")
        block = ui.code_block("rm -rf <x>")
        self.assertIn('<pre class="ui-output">rm -rf &lt;x&gt;</pre>', block)
        self.assertIn('data-ui-copy aria-label="コピー" title="コピー" data-ui-copied="コピー済み"', block)
        self.assertIn('>📋</button>', block)
        self.assertIn('data-ui-draft="k:date"', ui.draft_input(key="k:date", id="d", label="日", type="date"))
        status = ui.status_filter("list", id="state")
        self.assertIn('<select data-ui-filter-status="#list" class="ui-input" id="state"', status)
        self.assertIn('<option value="">すべて</option><option value="todo">調査中</option>', status)
        self.assertIn('data-ui-records-source="v1.2"', ui.records_board("x", source="v1.2"))
        with self.assertRaises(ValueError):
            ui.records_board("x", source="<bad>")

    def test_a_showcase_section_holds_a_notice_stats_and_steps(self):
        spec = {"schema": ui.SHOWCASE_SCHEMA, "id": "guide", "title": "Guide", "sections": [
            {"id": "a", "label": "A", "icon": "info", "heading": "A", "notice": {"text": "注意", "tone": "warn"}, "stats": [["手順", 2]],
             "steps": {"key": "guide/a", "steps": [{"id": "s", "title": "S", "command": "true"}]}},
            {"id": "b", "label": "B", "icon": "info", "heading": "B", "steps": {"key": "guide/b", "steps": [{"id": "s", "title": "S", "command": "true"}]}}]}
        page = ui.showcase_document(spec)
        self.assertIn('<p class="ui-callout" data-tone="warn">注意</p>', page)
        self.assertIn('class="ui-card ui-stat"', page)
        self.assertEqual(page.count('class="ui-card ui-step"'), 2)
        self.assertIn("bindCopy();", page)
        self.assertIn("export function bindStatus", page)                               # records.js comes with the steps
        plain = ui.showcase_document({**spec, "sections": [{k: v for k, v in s.items() if k != "steps"} for s in spec["sections"]]})
        self.assertNotIn("export function bindStatus", plain)
        with self.assertRaises(ValueError):
            ui.showcase_validate({**spec, "sections": [spec["sections"][0], {**spec["sections"][1], "steps": spec["sections"][0]["steps"]}]})


class RunbookBlockTests(unittest.TestCase):
    """🔬 The runbook page block: olnm's 環境 / 実行方法 pulldown made common, with 🤖 steps run for real by run_steps."""

    def page(self, books=None, **block):
        books = books or [{"label": "🐍 python", "intro": "直接", "runbook": {"key": "g/py", "steps": [
                              {"id": "ver", "title": "版", "command": "echo 'v<1>'", "expect": "v", "run": True},
                              {"id": "bad", "title": "失敗", "command": "echo oops; exit 3", "run": True},
                              {"id": "net", "title": "ネット", "command": "curl https://example.com"}]}},
                          {"label": "⚡ uv", "runbook": {"key": "g/uv", "steps": [{"id": "uv", "title": "uv", "command": "uv --version"}]}}]
        return {"schema": ui.PAGE_SCHEMA, "title": "Guide", "blocks": [{"type": "tabs", "tabs": [
            {"label": "🧩 機能", "blocks": [{"type": "text", "text": "x"}]},
            {"label": "🔬 検証ガイド", "blocks": [{"type": "runbook", "id": "g", "books": books, **block}]}]}]}

    def test_a_pulldown_shows_one_book_and_the_page_carries_its_scripts(self):
        page = ui.page_document(self.page())
        self.assertIn('<select data-ui-choice="runbook-g" data-ui-draft="runbook-g:choice"', page)
        self.assertEqual(page.count('data-ui-choice-panel="runbook-g"'), 2)
        self.assertEqual(page.count('class="ui-card ui-step"'), 4)
        self.assertIn("🤖 CI で実行する手順", page)                                     # marked, not yet run
        for name in ("bindChoice", "bindStatus", "bindCopy"):
            self.assertIn(f"export function {name}", page)
        self.assertNotIn("export function bindChoice", ui.page_document({**self.page(), "blocks": [{"type": "text", "text": "x"}]}))
        single = ui.page_document(self.page(books=self.page()["blocks"][0]["tabs"][1]["blocks"][0]["books"][:1]))
        self.assertNotIn("<select data-ui-choice", single)                             # one book needs no pulldown

    def test_runbook_can_import_its_declared_dependencies(self):
        standalone = ui.page_document(self.page())
        for base, path in (("vendor/ui/", "./vendor/ui"), ("..", ".."), ("/", "")):
            with self.subTest(base=base):
                hosted = ui.page_document(self.page(), module_base=base)
                self.assertIn(
                    f'<script type="module">import {{bindCopy}} from "{path}/js/ui.js";\n'
                    f'import {{mount}} from "{path}/js/records.js";\nbindCopy();\nmount();\n</script>',
                    hosted,
                )
                self.assertNotIn(ui.js_source("records.js"), hosted)
                self.assertNotIn(ui.js_source("ui.js"), hosted)
                self.assertLess(len(hosted.encode()), len(standalone.encode()) - 28_000)
        for base in ("https://cdn.test", "//cdn.test", "./a b", "javascript:x"):
            with self.subTest(base=base), self.assertRaises(ValueError):
                ui.page_document(self.page(), module_base=base)

    def test_olnm_layout_a_side_column_with_an_env_pulldown_and_its_notes(self):
        spec = self.page(layout="side", notice="ブラウザからは実行しません。",
                         env={"options": [{"label": "Linux（bash）", "note": "bash で <実行>"}, {"label": "Windows", "note": "WSL で"}, {"label": "mac"}]})
        page = ui.page_document(spec)
        self.assertIn('<div class="ui-runbook" data-ui-choices data-layout="side"><aside class="ui-runbook-side"><div class="ui-card">', page)
        self.assertIn('<select data-ui-choice="runbook-g-env" data-ui-draft="runbook-g:env"', page)
        self.assertIn('<label for="runbook-g-env">環境</label>', page)
        self.assertIn('<p class="ui-muted" data-ui-choice-panel="runbook-g-env" data-ui-choice-value="0">bash で &lt;実行&gt;</p>', page)
        self.assertEqual(page.count('data-ui-choice-panel="runbook-g-env"'), 2)                 # an option without a note shows none
        self.assertIn('ブラウザからは実行しません。</p></div></aside><div class="ui-runbook-main">', page)
        self.assertIn("grid-template-columns:272px minmax(0,1fr)", page)
        stacked = ui.page_document(self.page(env={"label": "OS", "options": [{"label": "a"}, {"label": "b"}]}))
        self.assertIn('<div class="ui-runbook" data-ui-choices><div class="ui-records-bar">', stacked)
        self.assertIn('<label for="runbook-g-env">OS</label>', stacked)
        for bad in ({"layout": "grid"}, {"env": {"options": [{"label": "a"}]}}, {"env": {"options": [{"label": "a"}, {"name": "b"}]}},
                    {"env": ["a", "b"]}, {"notice": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ui.page_document(self.page(**bad))

    def test_run_steps_records_real_output_and_failures_without_raising(self):
        spec = self.page()
        ran = ui.run_steps(spec, cwd=".")
        self.assertNotIn("ran", json.dumps(spec))                                       # the input is not changed
        steps = ran["blocks"][0]["tabs"][1]["blocks"][0]["books"][0]["runbook"]["steps"]
        self.assertEqual((steps[0]["ran"]["exit"], steps[0]["ran"]["output"]), (0, "v<1>"))
        self.assertEqual((steps[1]["ran"]["exit"], steps[1]["ran"]["output"]), (3, "oops"))
        self.assertNotIn("ran", steps[2])                                               # not marked: never run (network)
        self.assertRegex(steps[0]["ran"]["at"], r"^\d{4}-\d{2}-\d{2}$")
        page = ui.page_document(ran)
        self.assertIn("✅ exit 0", page)
        self.assertIn("❌ exit 3", page)
        self.assertIn("<pre class=\"ui-output\">v&lt;1&gt;</pre>", page)
        slow = ui.run_steps({**spec, "blocks": [{"type": "runbook", "books": [{"label": "a", "runbook": {"key": "t", "steps": [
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
        ran = ui.run_steps(spec, log=log, timeout=10)
        results = ran["blocks"][0]["tabs"][1]["blocks"][0]["books"][0]["runbook"]["steps"]
        for step, (key, _, _, exit_code, matches) in zip(results, commands):
            with self.subTest(step=key):
                self.assertEqual(step["ran"]["exit"], exit_code)
                self.assertIs(step["ran"].get("stdout_matches"), matches)
        self.assertTrue(results[0]["ran"]["output"].startswith("…"))
        self.assertIn("❌ Shell · mismatch · exit 0 · stdout mismatch", log.getvalue())
        self.assertIn("❌ exit 0 · <span>指定文字列なし</span>", ui.page_document(ran))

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
            ui.guide_site(source, site, root=root, features=["-"])
            self.assertEqual((root / "count").read_text(), "x")
            self.assertEqual(json.loads(source.read_text(encoding="utf-8")), spec)
            effective = json.loads((site / "guide.page.json").read_text(encoding="utf-8"))
            self.assertEqual([tab["label"] for tab in effective["blocks"][0]["tabs"]],
                             ["🧩 機能一覧", "🔬 検証結果", "🎞 GIF デモ"])
            self.assertIn("🔬 検証結果", ui.guide_model(effective))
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
        html = ui.runbook_html(block)
        self.assertEqual(html.count('data-ran="missing"'), 2)
        self.assertEqual(html.count('data-ran="pass"'), 1)
        self.assertEqual(html.count('data-ran="fail"'), 1)
        for value in ("⏱ timeout", "&lt;script&gt;bad&lt;/script&gt;", "&lt;shell&gt;", "出力なし"):
            self.assertIn(value, html)
        for value in ("<script>", "data-ui-filter", "ui-records-bar", "data-ui-status-tag"):
            self.assertNotIn(value, html)
        book["steps"] = [step("manual", run=False)]
        local = ui.runbook_html(block)
        self.assertIn("echo test", local)
        self.assertNotIn("ui-results", local)
        self.assertNotIn("ui-reproduce", local)
        self.assertNotIn("data-ui-filter", local)
        self.assertIn("data-ui-filter", ui.steps_html(book))

    def test_bad_runbooks_are_refused(self):
        book = self.page()["blocks"][0]["tabs"][1]["blocks"][0]["books"][0]
        step = book["runbook"]["steps"][0]
        for bad in ({"books": []}, {"books": [book] * 9}, {"books": [book, book]}, {"books": [{"label": "", "runbook": book["runbook"]}]},
                    {"books": [book], "id": "Bad"}, {"books": [{**book, "extra": 1}]},
                    {"books": [{**book, "runbook": {**book["runbook"], "steps": [{**step, "run": "yes"}]}}]},
                    {"books": [{**book, "runbook": {**book["runbook"], "steps": [{**step, "expect_stdout_contains": ""}]}}]},
                    {"books": [{**book, "runbook": {**book["runbook"], "steps": [{**step, "ran": {"exit": "0"}}]}}]}):
            with self.subTest(bad=list(bad)), self.assertRaises(ValueError):
                ui.page_document({"schema": ui.PAGE_SCHEMA, "title": "G", "blocks": [{"type": "runbook", **bad}]})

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
        html = ui.page_heading(self.hostile, eyebrow="OPS " + self.hostile, lead=self.hostile, chips=[self.hostile, ("親", "../"), ("GitHub", "https://github.com/x")],
                               stamp={"label": "確認日", "value": "2026.11.11", "note": "README\n未実施"}, level=2, id="ops-title")
        self.assertNotIn("<script>alert", html)
        self.assertIn('<h2 id="ops-title">&quot;&gt;&lt;script&gt;', html)
        self.assertIn('<p class="ui-eyebrow">OPS &quot;', html)
        self.assertIn('<a href="../">親</a><a href="https://github.com/x">GitHub</a>', html)
        self.assertIn('<aside class="ui-stamp"><small>確認日</small><b>2026.11.11</b><small>README\n未実施</small></aside>', html)
        self.assertEqual(ui.page_heading("T"), '<header class="ui-heading"><div><h1>T</h1></div></header>')
        for bad in ({"chips": [("x", "javascript:alert(1)")]}, {"chips": [1]}, {"stamp": {"label": "x"}}, {"stamp": {"value": "v", "extra": "e"}}, {"level": 4}):
            with self.assertRaises(ValueError):
                ui.page_heading("T", **bad)

    def test_the_data_travels_in_the_page_and_cannot_close_its_tag(self):
        import json
        data = {"repo": "</script><script>alert(1)</script>", "note": "<!-- x", "n": 3}
        html = ui.download_json(data, id="audit-data", filename="audit-2026-11-12.json", label="↓ 監査データ")
        self.assertEqual(html.count("</script>"), 1)                                   # only the tag's own end
        self.assertNotIn("<!--", html)
        source = html[html.index(">") + 1:html.index("</script>")]
        self.assertEqual(json.loads(source), data)
        self.assertIn('data-ui-download="audit-2026-11-12.json" data-ui-download-source="#audit-data">↓ 監査データ</button>', html)
        for bad in ("audit.txt", "../a.json", "a b.json"):
            with self.assertRaises(ValueError):
                ui.download_json(data, id="d", filename=bad)

    def test_rows_carry_a_state_for_the_state_filter(self):
        rows = [("a", "失敗"), ("b", "成功"), ("c", "—")]
        html = ui.table(("repo", "CI"), rows, id="audit", row_statuses=("fail", "pass", None))
        self.assertIn('<tr data-status="fail"><td>a</td>', html)
        self.assertIn("<tr><td>c</td>", html)
        self.assertIn('<tr data-status="pass" class="ui-pass"><td>b</td>', ui.table(("repo", "CI"), rows, row_statuses=("fail", "pass", None), row_classes=(None, "ui-pass", None)))
        self.assertEqual(ui.table(("a",), [("x",)]), '<table class="ui-table"><thead><tr><th scope="col">a</th></tr></thead><tbody><tr><td>x</td></tr></tbody></table>')
        for bad in (("fail",), ("Fail", "pass", None), ("x y", None, None)):
            with self.assertRaises(ValueError):
                ui.table(("repo", "CI"), rows, id="audit", row_statuses=bad)
        state = ui.status_filter("audit", (("fail", "失敗"), ("pass", "成功")), id="ci", all_label="すべての CI")
        self.assertIn('data-ui-filter-status="#audit"', state)

    def test_a_showcase_section_has_an_eyebrow_links_and_a_stamp(self):
        spec = {"schema": ui.SHOWCASE_SCHEMA, "id": "ops", "title": "Ops", "sections": [
            {"id": "a", "label": "A", "icon": "info", "heading": "判断へ", "eyebrow": "GUIDE", "links": [["← 親", "../"]], "stamp": {"value": "2026.11.11"}},
            {"id": "b", "label": "B", "icon": "info", "heading": "B", "lead": "plain"}]}
        html = ui.showcase_html(spec)
        self.assertIn('<header class="ui-heading"><div><p class="ui-eyebrow">GUIDE</p><h2 id="ops-h-a">判断へ</h2>', html)
        self.assertIn('<h2 id="ops-h-b">B</h2><p class="ui-muted">plain</p>', html)        # a section without them renders as before
        with self.assertRaises(ValueError):
            ui.showcase_validate({**spec, "sections": [{**spec["sections"][0], "links": [["x", "javascript:x"]]}, spec["sections"][1]]})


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
        out = ui.add_features(self.spec, self.module(self.MODULE))
        cli, api = self.full_list(out)
        self.assertEqual(cli["title"], "⌨️ demo.py · 全 2 コマンド")
        self.assertEqual(cli["blocks"][0]["rows"], [["（共通）", "⚙️ --quiet"], ["up", "📣 shout ⚙️ text --style {a,b}"], ["plain", ""]])
        self.assertEqual(api["title"], "🐍 demo.py · 全 4 個（__all__）")
        self.assertEqual(api["blocks"][0]["rows"], [["🔧 shout()", "Return TEXT in capitals."], ["🧱 Box", "A box."], ["📦 LIMIT", ""], ["↪️ join", ""]])
        self.assertFalse((self.dir / "ran.txt").exists(), "nothing after parse_args runs")
        self.assertEqual(self.spec["blocks"][0]["tabs"][1]["blocks"], [{"type": "text", "text": "hand-written"}], "the given spec is not changed")
        self.assertIn("全 2 コマンド", ui.page_document(out))

    def test_without_all_public_functions_and_classes_are_listed(self):
        out = ui.add_features(self.spec, self.module('def run():\n    """Go."""\ndef _hidden():\n    pass\nVALUE = 1\n'))
        (api,) = self.full_list(out)
        self.assertEqual((api["title"], api["blocks"][0]["rows"]), ("🐍 demo.py · 全 1 個（_ 以外の公開名）", [["🔧 run()", "Go."]]))

    def test_a_cli_without_subcommands_lists_its_options(self):
        text = 'import argparse\np = argparse.ArgumentParser(prog="one")\np.add_argument("--n", type=int, help="count")\np.parse_args()\n'
        (cli,) = self.full_list(ui.add_features(self.spec, self.module(text)))
        self.assertEqual((cli["title"], cli["blocks"][0]["rows"]), ("⌨️ demo.py · 全 1 オプション", [["--n N", "count"]]))

    def test_a_cli_that_cannot_start_or_hangs_still_gets_its_python_list(self):
        for text, timeout in (('import not_installed_anywhere\ndef f():\n    """F."""\n', 30),
                              ('import time\ndef f():\n    """F."""\ntime.sleep(60)\n', 1)):
            with self.subTest(text=text.split("\n")[0]):
                titles = [s["title"] for s in self.full_list(ui.add_features(self.spec, self.module(text), timeout=timeout))]
                self.assertEqual(titles, ["🐍 demo.py · 全 1 個（_ 以外の公開名）"])

    def test_a_page_without_a_hand_written_list_or_without_tabs_still_gets_it(self):
        spec = {**self.spec, "blocks": [{"type": "tabs", "tabs": [{"label": "🎞 GIF デモ", "blocks": []}]}]}
        tabs = ui.add_features(spec, self.module(self.MODULE))["blocks"][0]["tabs"]
        self.assertEqual([t["label"] for t in tabs], ["🎞 GIF デモ", "🧩 機能一覧"])
        flat = ui.add_features({"schema": "pswb-page/1", "title": "t", "blocks": []}, self.module(self.MODULE))
        self.assertEqual([b["title"] for b in flat["blocks"]],
                         ["🧩 機能一覧 · ⌨️ demo.py · 全 2 コマンド", "🧩 機能一覧 · 🐍 demo.py · 全 4 個（__all__）"])
        with self.assertRaises(ValueError):
            ui.add_features({"title": "no blocks"}, self.module(self.MODULE))

    def test_a_hand_written_list_that_names_everything_needs_no_full_list(self):
        covered = json.loads(json.dumps(self.spec))
        covered["blocks"][0]["tabs"][1]["blocks"].append(
            {"type": "text", "text": "up · plain · shout() · Box · LIMIT · join"})
        self.assertEqual(ui.add_features(covered, self.module(self.MODULE)), covered)
        covered["blocks"][0]["tabs"][1]["blocks"][-1]["text"] = "up · shout() · Box · LIMIT · join"       # plain is missing
        tabs = ui.add_features(covered, self.module(self.MODULE))["blocks"][0]["tabs"]
        self.assertEqual((len(tabs), tabs[1]["blocks"][0]["title"]), (2, "⌨️ demo.py · 全 2 コマンド"))

    def test_a_second_run_replaces_the_full_list(self):
        once = ui.add_features(self.spec, self.module(self.MODULE))
        self.module(self.MODULE.replace('"LIMIT", ', ''))
        twice = ui.add_features(once, self.dir / "demo.py")
        self.assertEqual(len(self.full_list(twice)), 2)
        self.assertEqual(self.full_list(twice)[1]["title"], "🐍 demo.py · 全 3 個（__all__）")

    def test_several_files_each_keep_their_own_sections(self):
        other = self.module('def helper():\n    """Help."""\n', name="tools.py")
        both = ui.add_features(ui.add_features(self.spec, self.module(self.MODULE)), other)
        self.assertEqual([s["title"] for s in self.full_list(both)],
                         ["⌨️ demo.py · 全 2 コマンド", "🐍 demo.py · 全 4 個（__all__）", "🐍 tools.py · 全 1 個（_ 以外の公開名）"])
        self.module(self.MODULE.replace('"LIMIT", ', ''))
        again = ui.add_features(both, self.dir / "demo.py")              # 🔁 demo.py's sections are replaced in place, tools.py's stay
        self.assertEqual([s["title"] for s in self.full_list(again)],
                         ["⌨️ demo.py · 全 2 コマンド", "🐍 demo.py · 全 3 個（__all__）", "🐍 tools.py · 全 1 個（_ 以外の公開名）"])
        flat = {"schema": "pswb-page/1", "title": "t", "blocks": []}
        flat = ui.add_features(ui.add_features(ui.add_features(flat, self.dir / "demo.py"), other), self.dir / "demo.py")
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
            sections = ui._feature_config_sections([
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
            ui.guide_site(page, self.dir / "site", root=self.dir, features_config=config)
        built = (self.dir / "site/index.html").read_text(encoding="utf-8")
        heads = re.findall(r'<section class="ui-panel"><h2>([^<]+)</h2>', built)
        self.assertEqual(heads[:2], ["📥 取得", "▶️ 実行"])
        self.assertEqual([h for h in heads if h.startswith("⌨️")], ["⌨️ demo.py · 全 2 コマンド"])
        self.assertIn("📄 ほか", heads)
        twice = ui._put_features(ui._put_features(spec, [{"type": "section", "title": "⌨️ x", "blocks": []}], source_key="f.json"),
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


# 🗃️ formatlab: the text functions are Python's and formatlab.js agrees; the page is one component with its CLIs beside it.
def _formatlab_texts(seed: int, count: int) -> list[str]:
    """Random texts over the characters that matter: line ends, Markdown marks, escapes, a BOM, wide and combined characters, a lone surrogate."""
    rng = random.Random(seed)
    alphabet = ["a", "Z", "0", " ", "\t", "\n", "\r\n", "\r", "#", "# ", "## ", "- ", "* ", "```", "`", "**", "[", "]", "(", ")", "!", "<", ">", "&", '"', "'",
                "\\", "\x01", "\x7f", "﻿", " ", "あ", "漢", "😀", "é", "http://x.test/a b", "(./a.md)", "javascript:", "mailto:", "ſ", "K"]
    return ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40))) for _ in range(count)] + ["", "\n", "x\n", "\ud800", "a\ud800b\n"]


def test_formatlab_text_functions_agree_with_the_module():
    texts = _formatlab_texts(20261128, 300)
    pairs = [[a, b] for a, b in zip(texts, texts[1:] + texts[:1])] + [[t, t] for t in texts[:5]]
    names = ["a.md", "B.JSON", "x.yml", "noext", "a.b.ndjson", ".toml", "ü.ttl", "a.tar.gz"]
    bad = ["", "=", "QQ", "QQ=", "Q===", "QUJD\n", "QUJ*", "/w==", "gA==", "7aCA"]   # padding, the alphabet, bytes that are not UTF-8 (0xFF, a lone continuation, a surrogate)
    script = ('import {formatOf,textBase64,textFromBase64,lineDiff,markdownPreview} from "./js/formatlab.js";const d=JSON.parse(process.argv[2]);'
              'const decode=v=>{try{return [true,textFromBase64(v)]}catch(e){return [false,e.message]}};'
              'console.log(JSON.stringify({names:d.names.map(formatOf),b64:d.texts.map(textBase64),back:d.texts.map(t=>decode(textBase64(t))),bad:d.bad.map(decode),'
              'diff:d.pairs.map(([a,b])=>lineDiff(a,b)),md:d.texts.map(markdownPreview)}))')
    if not node26():
        pytest.skip("Node 26+ not available")
    got = json.loads(node_js(script, json.dumps({"names": names, "texts": texts, "pairs": pairs, "bad": bad}, allow_nan=False)).stdout)

    def decode(value):
        try:
            return [True, ui.text_from_base64(value)]
        except ValueError as error:
            return [False, str(error)]
    whole = lambda t: t.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    assert got["names"] == [ui.format_of(n) for n in names] == ["Markdown", "JSON", "YAML", "Text", "JSONL", "TOML", "Turtle", "Text"]
    assert got["b64"] == [ui.text_base64(t) for t in texts]
    assert got["back"] == [decode(ui.text_base64(t)) for t in texts] == [[True, whole(t)] for t in texts]   # a lone surrogate comes back as U+FFFD
    assert got["bad"] == [decode(b) for b in bad] and [ok for ok, _ in got["bad"]] == [True] + [False] * 9
    plain = [i for i, (a, b) in enumerate(pairs) if "\ud800" not in a + b]             # JSON.stringify writes a lone surrogate as \ud800, json.dumps as itself
    assert [got["diff"][i] for i in plain] == [ui.line_diff(*pairs[i]) for i in plain] and len(plain) > 300
    assert got["md"] == [ui.markdown_preview(t) for t in texts]


def test_formatlab_markdown_preview_escapes_and_keeps_unsafe_references_as_words():
    got = ui.markdown_preview('# T <b>\n\n- [ok](https://x.test/a?b=1&c=2)\n* ![img](./a.png) [bad](javascript:alert(1)) [mail](MAILTO:a@x.test)\n\n'
                              'a `<i>` **"b"** `\n\n```\n<raw> & `\n')
    assert got["body"] == ('<h1>T &lt;b&gt;</h1>\n<ul>\n<li><a href="https://x.test/a?b=1&amp;c=2">ok</a></li>\n<li><img src="./a.png" alt="img" /> bad) '
                           '<a href="MAILTO:a@x.test">mail</a></li>\n</ul>\n<p>a <code>&lt;i&gt;</code> <strong>"b"</strong> `</p>\n<pre><code>&lt;raw&gt; &amp; `\n</code></pre>\n')
    assert got["refs"] == [{"url": "https://x.test/a?b=1&c=2", "img": False}, {"url": "./a.png", "img": True}, {"url": "javascript:alert(1", "img": False}, {"url": "MAILTO:a@x.test", "img": False}]
    assert ui.markdown_preview("[x](vbscript:1) [y](./ok)")["body"] == '<p>x <a href="./ok">y</a></p>\n'
    assert ui.line_diff("a\nb\nc", "a\nB\nc") == '変更開始行 2\n- "b\\n"\n+ "B\\n"' and ui.line_diff("x", "x") == "差分なし"
    with pytest.raises(ValueError, match="Base64形式"):
        ui.text_from_base64("QQ")


def test_formatlab_upstream_markdown_contract():
    cases = json.loads((ROOT / "tests/fixtures/formatlab-markdown.json").read_text(encoding="utf-8"))
    for case in cases:
        expected = {key: case[key] for key in ("body", "refs")}
        assert ui.markdown_preview(case["source"]) == expected, case["name"]


def test_formatlab_browser_module_matches_upstream_contract():
    if not node26():
        pytest.skip("Node 26+ not available")
    cases = json.loads((ROOT / "tests/fixtures/formatlab-markdown.json").read_text(encoding="utf-8"))
    script = ('import {markdownPreview} from "./js/formatlab.js";'
              'console.log(JSON.stringify(JSON.parse(process.argv[2]).map(markdownPreview)))')
    results = json.loads(node_js(script, json.dumps([c["source"] for c in cases])).stdout)
    assert results == [{key: c[key] for key in ("body", "refs")} for c in cases]


def test_formatlab_slide_boundaries_match_the_published_markdown_contract():
    cases = json.loads((ROOT / "tests/fixtures/formatlab-slide-split.json").read_text(encoding="utf-8"))["cases"]
    script = ('import {markdownSlides} from "./js/formatlab.js";'
              'console.log(JSON.stringify(JSON.parse(process.argv[2]).map(markdownSlides)))')
    results = json.loads(node_js(script, json.dumps([case["input"] for case in cases])).stdout)
    for case, result in zip(cases, results, strict=True):
        assert result == case["expected"], case["id"]


def test_formatlab_is_one_component_with_its_clis_beside_it():
    files = {"inspect": "inspect_format.py", "bench": "pptx_bench.py", "verify": "verify.py", "bundle": "format-lab.zip"}
    parts = ui.component_parts("formatlab", files=files)
    page = ui.component_document("formatlab", files=files)
    assert parts["html"] in page and parts["js"] in page and "<title>🗃️ 形式変換・検証</title>" in page and ui.tabs_css() in parts["css"]
    for name in files.values():
        assert f'download href="{name}"' in parts["html"]
    assert not re.search(r'download href=', ui.formatlab_html())                                   # without files, no CLI links
    assert re.findall(r'<option>([^<]*)</option>', ui.formatlab_html())[:5] == list(ui.FORMATLAB_STATES)
    assert ' id="' not in parts["html"].replace('id="ui-tabs-format-lab-', "")                      # no ids of its own: it joins any page
    for bad in ({"inspect": "javascript:alert(1)"}, {"nope": "a.py"}, {"bench": "http://x.test/a.py"}):
        with pytest.raises(ValueError):
            ui.formatlab_html(files=bad)
    js = parts["js"]
    assert f"FORMATLAB_STATES={json.dumps(list(ui.FORMATLAB_STATES), ensure_ascii=False)}" in js and json.dumps(ui.FORMAT_NAMES, ensure_ascii=False) in js


PYLAB = {"sources": "../media/flow/python.json", "module": "flow_lab", "pyodide": "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/full/",
         "renderer": "../vendor/plotly.min.mjs"}


def test_pylab_is_one_component_its_config_says_what_to_run():
    """🐍 One desk for every Python lab: the config (data, ``<`` escaped) names the module, its sources and Pyodide; the buttons follow ``actions``."""
    presets = [{"label": "💧 水", "text": "<urn:x> </script> ."}, {"label": "🧠 概念", "text": "ex:a ex:b ex:c ."}]
    parts = ui.component_parts("pylab", presets=presets, accept=".ttl,text/turtle", **PYLAB)
    page = ui.component_document("pylab", presets=presets, accept=".ttl,text/turtle", **PYLAB)
    assert parts["html"] in page and parts["js"] in page and "<title>🐍 Python の実験台</title>" in page and parts["css"] == ui.css_source("pylab.css")
    assert "export function workerClient" in parts["js"] and "export function bindPylab" in parts["js"]
    assert "bindPylab(root, {pythonRoom, startTask});" in parts["js"] and "PYLAB_ROOM" not in parts["js"]   # 🐍 the shared room and cancellation
    assert "input.min = min" in parts["js"] and "input.max = max" in parts["js"] and "reportValidity()" in parts["js"]   # 🎚 a knob's range
    raw = re.search(r'<script type="application/json" data-pylab-config>(.*?)</script>', parts["html"], re.S).group(1)
    assert "</script> ." not in raw and json.loads(raw) == {**PYLAB, "renderer_options": {}, "presets": presets, "interval": 1000}
    assert 'aria-busy="true"' in parts["html"] and 'accept=".ttl,text/turtle"' in parts["html"] and ' id="' not in parts["html"]
    for action in ("run", "step", "reset", "pick", "stimulate", "dims", "load"):
        assert f"data-pylab-{action} disabled" in parts["html"].replace(' aria-pressed="false"', "")   # ⏳ until the module answered
    lean = ui.pylab_html(actions=("step", "reset"), **PYLAB)
    assert "data-pylab-step" in lean and "data-pylab-run" not in lean and "data-pylab-seed" not in lean and "data-pylab-preset" not in lean
    idle = ui.pylab_html(**{**PYLAB, "sources": ""})
    assert 'aria-busy="false"' in idle and "⏸" in idle and "<h2>🐍 Python の実験台</h2>" in idle
    assert "<h2" not in ui.pylab_html(title="", **PYLAB)                                     # the page around it names the lab
    for bad in ({"module": "flow-lab"}, {"pyodide": "http://x.test/py/"}, {"pyodide": "https://x.test/py"}, {"sources": "javascript:1"},
                {"actions": ("run", "run")}, {"actions": ("fly",)}, {"interval_ms": 50}, {"presets": [{"label": "", "text": "x"}]},
                {"presets": [{"label": "a"}]}, {"renderer": "javascript:1"}, {"renderer_options": []},
                {"renderer_options": {"invalid": float("nan")}}):
        with pytest.raises(ValueError):
            ui.pylab_html(**{**PYLAB, **bad})


def test_pylab_draws_its_displays_and_knobs_on_one_grid():
    """📊 🎛 pylab: the displays (one per item that says what it holds) and the knobs (one per coefficient) are one grid of equal cells."""
    html = ui.pylab_html(**PYLAB)
    assert '<div class="ui-pylab-grid" data-pylab-gauges aria-label="📊"></div><div class="ui-pylab-grid" data-pylab-knobs aria-label="🎛"></div>' in html
    css, js = ui.css_source("pylab.css"), ui.js_source("pylab.js")
    assert "grid-template-columns:repeat(auto-fill,minmax(144px,1fr))" in css and ".ui-pylab-grid:empty{display:none}" in css
    assert 'v.items.filter(row => row.length > 2)' in js and '"📊 " + label' in js


def test_pylab_can_import_its_worker_client():
    args = {"sources": "python.json", "module": "lab", "pyodide": "https://cdn.jsdelivr.net/pyodide/", "renderer": "./renderer.mjs"}
    inline = ui.component_parts("pylab", **args)
    hosted = ui.component_parts("pylab", module_base="./vendor/ui", **args)
    assert hosted["html"] == inline["html"]
    assert hosted["css"] == inline["css"]
    assert inline["js"].startswith(ui.js_source("async-task.js"))
    assert hosted["js"] == ('import {pythonRoom, startTask} from "./vendor/ui/js/async-task.js";\n'
                            + inline["js"][len(ui.js_source("async-task.js")):])
    assert ui.component_parts("coordinates", module_base="./vendor/ui") == ui.component_parts("coordinates")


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


def test_formatlab_workspace_and_pptx_stages_in_node():
    if not node26():
        pytest.skip("Node 26+ not available")
    deck = {"schema": "format-lab-pptx/2", "bytes": 10, "pptx_sha256": "a" * 64, "slides": [1, 2], "exit_code": 0, "elapsed_seconds": 1.5,
            "generation": {"status": "passed"}, "inspection": {"status": "passed"}, "rendering": {"status": "passed", "requested": True},
            "preview_pages": [{"file": "slide-1.png", "sha256": "b" * 64}, {"file": "slide-2.png", "sha256": "c" * 64}]}
    script = ('import {formatlabWorkspace,formatlabDocument,pptxStages,pptxSummary,inspectText} from "./js/formatlab.js";const deck=JSON.parse(process.argv[2]);'
              'const tryit=f=>{try{return f()}catch(e){return "! "+e.message}};const doc=formatlabDocument("a.md","é");'
              'const sha=Buffer.from("ok").toString("base64"),hash=require("node:crypto").createHash("sha256").update("ok").digest("hex");'
              'console.log(JSON.stringify({doc,read:tryit(()=>formatlabWorkspace(JSON.stringify({version:1,documents:[{...doc,state:"完了",evidence:{command:"x",bogus:"y"},checks:{"./a":{state:"保留",note:"n"},"./b":{state:"?",note:""}}}]}))),'
              'v2:tryit(()=>formatlabWorkspace(JSON.stringify({version:2,documents:[doc]}))),stages:pptxStages(deck),summary:pptxSummary(deck,pptxStages(deck)),'
              'short:pptxStages({...deck,preview_pages:deck.preview_pages.slice(0,1)}),bad:tryit(()=>pptxStages({...deck,schema:"x"})),'
              'jsonl:await inspectText(JSON.stringify({id:"a",b64:sha,sha256:hash})+"\\n"+JSON.stringify({id:"b",b64:sha,sha256:"0".repeat(64)})+"\\n","JSONL"),'
              'json:await inspectText("{}","JSON"),md:await inspectText("```\\nx","Markdown"),py:await inspectText("x","Python"),xml:await inspectText("<a/>","XML / JUnit")}))')
    got = json.loads(node_js(script, json.dumps(deck)).stdout)
    assert got["doc"] == {"name": "a.md", "source": "é", "base64": ui.text_base64("é"), "state": "調査中", "evidence": {}, "checks": {}}
    assert got["read"][0]["state"] == "完了" and got["read"][0]["evidence"] == {"command": "x"} and got["read"][0]["checks"] == {"./a": {"state": "保留", "note": "n"}}
    assert got["v2"] == "! version 1 のワークスペースJSONを指定してください"
    assert got["stages"] == {"generation": "passed", "inspection": "passed", "rendering": "passed"} and got["short"]["rendering"] == "page_count_mismatch"
    assert got["summary"] == "PPTX生成 成功 ／ 構造検査 成功 ／ 最終描画 成功 ／ 2 枚 ／ 10 B ／ 1.5 秒 ／ 終了コード 0" and got["bad"] == "! 計測形式が一致しません"
    assert got["jsonl"].startswith("JSON解析 2 件 ／ SHA-256 一致 1 件 ／ エラー 1 件\n2 行　SHA-256 不一致　b")
    assert (got["json"], got["md"]) == ("JSON 構文確認済み", "Markdown 簡易検査　フェンスの終わりを確認してください")
    assert got["py"].startswith("ブラウザでは構文未検証") and got["xml"] == "構文未検証　この環境では XML を読めません"


def test_facet_filters_name_their_target_key_and_values():
    select = ui.facet_filter("queue", "repo", ["Ironmate", ("PySaiyanWeBoo", "PSWB")], id="f-repo", label="📦")
    assert 'data-ui-filter-facet="#queue" data-ui-facet="repo"' in select and '<option value="PySaiyanWeBoo">PSWB</option>' in select
    toggle = ui.facet_toggle("queue", "now", id="f-now", label="🕰️", off="now")
    assert 'type="checkbox"' in toggle and 'value="" data-ui-facet-off="now"' in toggle
    assert ui.facet_value(["CI失敗", "競合"]) == "CI失敗|競合" and ui.facet_value(['"<x>']) == "&quot;&lt;x&gt;"
    for bad in (lambda: ui.facet_value(["a|b"]), lambda: ui.facet_filter("q", "Repo", [], id="x", label="x"), lambda: ui.facet_toggle("q", "", id="x", label="x", off="a")):
        with pytest.raises(ValueError):
            bad()


def test_table_rows_carry_facets_and_badges_their_status():
    html = ui.table(("a",), [("x",), ("y",)], row_statuses=("todo", None), row_facets=({"repo": ["Ironmate"], "risk": ["CI失敗", "競合"]}, {}))
    assert '<tr data-status="todo" data-facet-repo="Ironmate" data-facet-risk="CI失敗|競合"><td>x</td>' in html and "<tr><td>y</td>" in html
    assert 'data-facet-repo' in ui.table(("a",), [("x",)], id="t", row_facets=({"repo": ["r"]},))
    assert ui.badge("失敗", status="fail") == '<span class="ui-tag ui-fail">失敗</span>' and ui.badge("<b>") == '<span class="ui-tag">&lt;b&gt;</span>'
    for bad in (lambda: ui.table(("a",), [("x",)], row_facets=()), lambda: ui.table(("a",), [("x",)], row_facets=({"Bad": ["v"]},)),
                lambda: ui.badge("x", status="warn")):
        with pytest.raises(ValueError):
            bad()

def test_count_badge_puts_the_count_on_the_icon_and_says_how_many():
    """🔔 count_badge_html (#269 投稿 2-13): the count as given (never rounded or capped); the accessible name is the label plus the count."""
    assert ui.count_badge_html("🔔", 3, label="通知") == (
        '<span class="ui-count-badge"><span class="ui-count-badge-icon" aria-hidden="true">🔔</span>'
        '<span class="ui-visually-hidden">通知、3件</span>'
        '<span class="ui-count-badge-count" aria-hidden="true">3</span></span>')
    hostile = ui.count_badge_html("<b>", 0, label='"<x>"', id="news")
    assert hostile.startswith('<span class="ui-count-badge" id="news">')
    assert 'aria-hidden="true">&lt;b&gt;</span>' in hostile
    assert '<span class="ui-visually-hidden">&quot;&lt;x&gt;&quot;、0件</span>' in hostile
    assert '<span class="ui-count-badge-count" aria-hidden="true">0</span>' in hostile
    assert ui.count_badge_html("📬", 1000, label="メール").count(">1000<") == 1          # not capped at 99+
    assert ui.count_badge_html("🔔", 3, label="Alerts", name="{label}, {count}") == (
        '<span class="ui-count-badge"><span class="ui-count-badge-icon" aria-hidden="true">🔔</span>'
        '<span class="ui-visually-hidden">Alerts, 3</span>'
        '<span class="ui-count-badge-count" aria-hidden="true">3</span></span>')
    assert "<b>" not in ui.count_badge_html("🔔", 1, label="x", name="<b>{label}、{count}件</b>")
    for args, kwargs in ((("🔔", -1), {"label": "x"}), (("🔔", True), {"label": "x"}), (("🔔", 1.5), {"label": "x"}),
                         (("🔔", 0), {"label": ""}), ((" ", 0), {"label": "x"}), (("🔔", 0), {"label": "x", "id": "a b"}),
                         (("", 0), {"label": "x"}), (("🔔", 0), {"label": 1}),
                         (("🔔", 0), {"label": "x", "name": ""}), (("🔔", 0), {"label": "x", "name": "{label}"}),
                         (("🔔", 0), {"label": "x", "name": "{count}件"}), (("🔔", 0), {"label": "x", "name": 1})):
        with pytest.raises(ValueError):
            ui.count_badge_html(*args, **kwargs)
    sheet = ui.css_source("count-badge.css")
    assert sheet in ui.bundled_css() and "#" not in sheet.replace("#{", "") and "animation" not in sheet and "transition" not in sheet
    assert "clip-path:inset(50%)" in ui.css_source("shared.css") and "min-width:44px;min-height:44px" in sheet   # 🙈 the spoken name: the shared sheet hides it
    assert ui.COMPONENTS["count-badge"] == {"html": "count_badge_html", "css": ("shared.css", "count-badge.css"), "js": ()}

def test_revision_strikes_the_old_value_and_says_old_and_new():
    """✏️ revision_html (#269 投稿 3-17): a del and an ins, with visually hidden labels so a screen reader tells old from new."""
    assert ui.revision_html("100", "120") == (
        '<span class="ui-revision"><del><span class="ui-visually-hidden">旧: </span>100</del>'
        ' <ins><span class="ui-visually-hidden">新: </span>120</ins></span>')
    hostile = ui.revision_html("<b>10</b>", "20 &", old_label='"<old>"', new_label="<new>", id="price")
    assert hostile == (
        '<span class="ui-revision" id="price"><del><span class="ui-visually-hidden">&quot;&lt;old&gt;&quot;: </span>&lt;b&gt;10&lt;/b&gt;</del>'
        ' <ins><span class="ui-visually-hidden">&lt;new&gt;: </span>20 &amp;</ins></span>')
    assert ui.revision_html("", "1") == (
        '<span class="ui-revision"><del><span class="ui-visually-hidden">旧: </span></del>'
        ' <ins><span class="ui-visually-hidden">新: </span>1</ins></span>')
    with pytest.raises(ValueError):
        ui.revision_html(1, "2")
    with pytest.raises(ValueError):
        ui.revision_html("1", None)
    with pytest.raises(ValueError):
        ui.revision_html("1", "2", old_label="")
    with pytest.raises(ValueError):
        ui.revision_html("1", "2", new_label=" ")
    with pytest.raises(ValueError):
        ui.revision_html("1", "2", id="a b")
    sheet = ui.css_source("revision.css")
    assert sheet in ui.bundled_css() and "#" not in sheet.replace("#{", "") and "animation" not in sheet and "transition" not in sheet
    assert "line-through" in sheet and "clip-path:inset(50%)" in ui.css_source("shared.css")
    assert ui.COMPONENTS["revision"] == {"html": "revision_html", "css": ("shared.css", "revision.css"), "js": ()}


def test_tool_screen_patterns_compose_existing_parts_without_motion():
    """🖥 Twelve named internal-tool layouts from existing parts (no animation, no plotting engine)."""
    assert ui.tool_screen_patterns() == (
        "kanban", "gantt", "calendar", "timeline", "master-detail", "inline-table",
        "inbox", "wizard", "dashboard", "facets", "bulk", "history",
    )
    ex = ui.example_data("tool-screens")
    assert ex["schema"] == "pswb-tool-screens/1" and ex["patterns"] == list(ui.TOOL_SCREEN_PATTERNS)
    kanban = ui.kanban_html(ex["kanban"]["columns"])
    assert 'data-ui-tool-screen="kanban"' in kanban and 'data-status="doing"' in kanban and "A社LP" in kanban
    gantt = ui.gantt_html(ex["gantt"]["rows"], start=ex["gantt"]["start"], end=ex["gantt"]["end"], ticks=ex["gantt"]["ticks"])
    assert 'data-ui-tool-screen="gantt"' in gantt and "ui-gantt-bar" in gantt and "grid-column:" in gantt
    cal = ui.calendar_month_html(ex["calendar"]["year"], ex["calendar"]["month"], ex["calendar"]["events"])
    assert 'data-ui-tool-screen="calendar"' in cal and "datetime=\"2026-12-16\"" in cal
    timeline = ui.activity_timeline_html(ex["timeline"]["entries"])
    assert 'data-ui-tool-screen="timeline"' in timeline and "初稿を提出した" in timeline
    master = ui.master_detail_html(ex["master-detail"]["items"], id="mdDemo")
    assert 'data-ui-tool-screen="master-detail"' in master and ":has(#mdDemo-" in master and "data-ui-md-for=" in master
    inbox = ui.inbox_html(ex["inbox"]["items"])
    assert 'data-ui-inbox-act="approve"' in inbox and 'data-ui-inbox-act="reject"' in inbox
    wizard = ui.wizard_html(ex["wizard"]["steps"], id="wizDemo")
    assert 'data-ui-tool-screen="wizard"' in wizard and 'data-ui-wizard-step="1"' in wizard
    dash = ui.dashboard_html(ex["dashboard"]["stats"])
    assert 'data-ui-tool-screen="dashboard"' in dash and "ui-stat-value" in dash
    bulk = ui.bulk_html(ex["bulk"]["headers"], ex["bulk"]["rows"], id="bulkDemo")
    assert 'data-ui-tool-screen="bulk"' in bulk and "ui-bulk-check" in bulk and ":has(.ui-bulk-check:checked)" in ui.css_source("tool-screens.css")
    history = ui.history_html(ex["history"]["entries"])
    assert 'data-ui-tool-screen="history"' in history and "ui-revision" in history and "12/16" in history
    facets = ui.facet_checks("rows", "status", [("doing", "進行中", 2), ("todo", "未着手", 1)], id="fc", label="状態")
    assert 'data-ui-tool-screen="facets"' in facets and 'data-ui-facet="status"' in facets and "(2)" in facets
    inline = ui.inline_table_html(
        ["案件", "担当"],
        [["A社LP", {"draft": "a:owner", "label": "担当", "value": "tanaka",
                    "options": [("tanaka", "田中"), ("sato", "佐藤")]}]],
        id="itDemo",
    )
    assert 'data-ui-tool-screen="inline-table"' in inline and 'data-ui-draft="a:owner"' in inline
    assert ui.tool_screen_html("kanban", ex["kanban"]) == kanban
    frag = ui.page_fragment([{"type": "tool-screen", "pattern": "dashboard", "stats": [["進行中", 2]]}])
    assert 'data-ui-tool-screen="dashboard"' in frag
    assert ".ui-kanban" in ui.page_fragment_css(kanban)
    sheet = ui.css_source("tool-screens.css")
    assert sheet in ui.bundled_css() and "animation" not in sheet and "transition" not in sheet
    assert "filterItems" in ui.js_source("records.js") and "Array.isArray(v)" in ui.js_source("records.js")
    for bad in (
        lambda: ui.tool_screen_html("nope", {}),
        lambda: ui.kanban_html([]),
        lambda: ui.gantt_html([], start="2026-12-01", end="2026-12-02"),
        lambda: ui.gantt_html([{"id": "a", "title": "x", "start": "2026-11-01", "end": "2026-12-02"}],
                              start="2026-12-01", end="2026-12-31"),
        lambda: ui.calendar_month_html(2026, 13),
        lambda: ui.master_detail_html([], id="x"),
        lambda: ui.wizard_html([{"title": "only", "html": ""}], id="w"),
        lambda: ui.bulk_html(["a"], [{"id": "1", "cells": ["x", "y"]}], id="b"),
        lambda: ui.history_html([{"id": "1", "when": "x", "who": "y", "field": "z"}]),
        lambda: ui.facet_checks("t", "Bad", ["a"], id="f", label="x"),
    ):
        with pytest.raises(ValueError):
            bad()
    assert ui.COMPONENTS["kanban"]["html"] == "kanban_html"
    assert ui.COMPONENTS["tool-screen"]["html"] == "tool_screen_html"



def test_tool_screen_kanban_composition_has_no_document_global_status_ids():
    # Identical local status tokens are valid in independent boards. The
    # optional outer ID may be omitted; neither board owns a global status ID.
    for ids in ((None, None), ("firstBoard", "secondBoard")):
        fragments = [
            ui.kanban_html([{"id": "todo", "title": title, "items": []}], id=identity)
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
    html = ui.gantt_html([
        {"id": "first", "title": "初日", "start": "2026-12-01", "end": "2026-12-01"},
        {"id": "last", "title": "最終日", "start": "2026-12-31", "end": "2026-12-31"},
        {"id": "span", "title": "全期間", "start": "2026-12-01", "end": "2026-12-31"},
    ], start="2026-12-01", end="2026-12-31")
    assert '--ui-gantt-days:31' in html
    assert re.findall(r'grid-column:(\d+)/(\d+)', html) == [("1", "2"), ("31", "32"), ("1", "32")]
    assert "left:" not in html and "width:" not in html
    one = ui.gantt_html([{"id": "d", "title": "一日", "start": "2026-06-15", "end": "2026-06-15"}],
                        start="2026-06-15", end="2026-06-15")
    assert '--ui-gantt-days:1' in one and 'grid-column:1/2' in one
    # 160 days: the previous four-significant-digit percentages summed to 100.01%.
    long = ui.gantt_html([{"id": "edge", "title": "終端", "start": "2026-02-19", "end": "2026-06-09"}],
                         start="2026-01-01", end="2026-06-09")
    assert '--ui-gantt-days:160' in long and 'grid-column:50/161' in long
    leap = ui.gantt_html([{"id": "edge", "title": "閏年", "start": "2028-12-31", "end": "2028-12-31"}],
                         start="2028-01-01", end="2028-12-31")
    assert '--ui-gantt-days:366' in leap and 'grid-column:366/367' in leap
    sheet = ui.css_source("tool-screens.css")
    assert "repeat(var(--ui-gantt-days),minmax(0,1fr))" in sheet
    with pytest.raises(ValueError, match="inclusive"):
        ui.gantt_html([{"id": "x", "title": "x", "start": "2026-01-01", "end": "2027-01-02"}],
                      start="2026-01-01", end="2027-01-02")
    with pytest.raises(ValueError, match="on or after"):
        ui.gantt_html([{"id": "x", "title": "x", "start": "2026-12-02", "end": "2026-12-02"}],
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
    spec = ui.journal_spec(_journal_block())
    base = {"id": "a", "date": "2026-11-29T09:00", "type": "測定", "title": "x"}
    cases = [base, {**base, "id": "a b"}, {**base, "date": "2026-02-30T09:00"}, {**base, "date": "1899-12-31T09:00"}, {**base, "date": "2026-11-29T24:00"},
             {**base, "type": "その他"}, {**base, "title": "  "}, {**base, "state": "nope"}, {**base, "correct": "3", "judged": "4"},
             {**base, "exec": "完了", "correct": "5", "judged": "4"}, {**base, "exec": "完了", "correct": "3"}, {**base, "exec": "完了", "correct": "-1", "judged": "4"},
             {**base, "exec": "完了", "correct": 3, "judged": 9007199254740992}, {**base, "url": "javascript:alert(1)"}, {**base, "url": "https://exa mple.com"},
             {**base, "url": "https://github.com/x"}, {**base, "title": "😀" * 501}, {**base, "title": "😀" * 500}, {**base, "title": True}, {**base, "judged": 4.5}, [], None]

    def check(entry):
        try:
            return {"ok": ui.journal_entry(spec, entry)}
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
            ui.journal_spec(_journal_block(**bad))
    html = ui.journal_html(_journal_block(fields=_journal_block()["fields"] + [{"name": "evil", "label": '<b>"x"</b>', "kind": "choice", "options": ['<i>"o"</i>']}]))
    assert "<b>" not in html and "<i>" not in html and "&lt;b&gt;&quot;x&quot;&lt;/b&gt;" in html
    assert "seed \\u003c/script>" in html and html.count("</script>") == 1          # the page's own entries cannot close the data
    page = ui.page_document({"schema": "pswb-page/1", "title": "🧾", "blocks": [dict(_journal_block(), type="journal")]})
    assert "export function bindJournal" in page and ".ui-journal-form{" in page and 'data-ui-journal="lab"' in page
    assert "export function bindJournal" in ui.component_parts("journal", _journal_block())["js"]



def test_artifact_io_can_disable_page_snapshots_and_declare_native_rows():
    spell = {"scope": "demo", "keys": ["settings"]}
    native = {"label": "Base64", "key": "base64", "native": True}
    own = {"page_formats": [], "open": [{"label": "Clipboard", "key": "clipboard", "native": True}],
           "save": [native]}
    page = ui.chrome_rows_script(own)
    hosted = ui.chrome_hosting({"spell": spell}, page)
    assert hosted["page_formats"] == [] and hosted["save"] == [native]
    html = ui.chrome_html(hosted)
    assert 'data-page-formats=""' in html and "data-save-load" not in html
    assert not re.findall(r'data-save="[a-z]+"', html)
    assert 'data-chrome-action="base64" data-chrome-native' in html and 'data-chrome-action="clipboard" data-chrome-native' in html
    assert "data-spell-config" in html  # settings recovery is still separate
    spec = ui.chrome_hosting({"page_formats": [], "spell": spell}, views={"image": page, "document": ui.chrome_rows_script({"page_formats": ["markdown"]})})
    assert spec["views"]["image"]["page_formats"] == [] and spec["views"]["document"]["page_formats"] == ["markdown"]
    assert re.findall(r'data-save="([a-z]+)"', ui.chrome_html(spec)) == ["markdown"]
    for bad in (["exe"], ["json", "json"], "json", [False]):
        with pytest.raises(ValueError, match="page_formats"):
            ui.chrome_validate({"page_formats": bad})
    with pytest.raises(ValueError, match="native"):
        ui.chrome_validate({"save": [{"label": "bad", "key": "bad", "native": False}]})



def test_grouped_views_reuse_existing_hashes_and_tab_renderer():
    entries = [{"source": f"tools/#{name}", "document": f"<main>{name}</main>", "title": title}
               for name, title in (("document", "文書"), ("convert", "変換"), ("image", "画像"), ("gif", "GIF"), ("map", "地図"))]
    groups = [("document", "convert"), ("image", "gif")]
    part = ui.component_parts("views", entries, groups=groups,
                              home={"entry_titles": {"document": "文書 & 作成", "image": "画像工房"}})
    markup = part["html"]
    home = markup.split('class="ui-view-index">', 1)[1].split('</ul>', 1)[0]
    assert re.findall(r'<a href="#([^"]+)">([^<]+)</a>', home) == [
        ("document", "文書 &amp; 作成"), ("image", "画像工房"), ("map", "地図")]
    assert 'data-title="文書"' in markup and 'data-title="変換"' in markup
    default_home = ui.views_html(entries, groups=groups).split('class="ui-view-index">', 1)[1].split('</ul>', 1)[0]
    assert re.findall(r'<a href="#([^"]+)">', default_home) == ["document", "image", "map"]
    for bad in ({"convert": "子"}, {"missing": "無"}, {"map": " "}, {"map": None}, ["文書"]):
        with pytest.raises(ValueError, match="entry_titles"):
            ui.views_html(entries, groups=groups, home={"entry_titles": bad})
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
            ui.views_html(entries, groups=bad)
