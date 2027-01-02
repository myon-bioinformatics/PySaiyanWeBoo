"""Real native MathML and SVG geometry in the existing Chromium platform lane."""
from contextlib import ExitStack
from itertools import combinations
import json
import os
from pathlib import Path
import sys
import unittest

from playwright.sync_api import expect, sync_playwright
from btklib.gif_recorder import launch_chromium
from btklib.platform_adapter import (contains_box, evaluate_layout_checkpoint,
                                     horizontal_scroll_checkpoint, layout_checkpoint, temporary_style)
from btklib.svg_text import evaluate_svg_text, observe_svg_text

import pysaiyanweboo as ui
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import theme as themelib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
import pswlib   # 🏷 a source checkout finds the held ironlib (vendor/ironlib) through pswlib
from ironlib import mathml as m
from pswlib import render_market as market
from scripts.pswb_support import cli_args


def setUpModule():
    # Run all cases on one Chromium. browser.new_page() creates a separate
    # context per case, and the existing finally blocks close those contexts.
    global browser
    stack = ExitStack()
    unittest.addModuleCleanup(stack.close)
    browser = stack.enter_context(launch_chromium(stack.enter_context(sync_playwright())))

    def check_contexts_released():
        if browser.contexts:
            raise AssertionError("RenderMarket left browser contexts open")

    unittest.addModuleCleanup(check_contexts_released)


def _staged(name, relative):
    """One pinned provider file from RENDER_MARKET_SOURCE_ROOT, loaded under its own module name."""
    return cli_args.load_vendored("render_market_browser_" + name,
                                  Path(os.environ["RENDER_MARKET_SOURCE_ROOT"]) / relative)


def _markdown():
    return _staged("markdown", "markdown/markdown.py")


def _dragowing():
    return _staged("dragowing", "DRAgoWing/dragowing.py")


def _toon():
    """Match the native word catalog's held codec against the independently staged pin."""
    staged = Path(os.environ["RENDER_MARKET_SOURCE_ROOT"]).resolve() / "toon-format/toon-python/src"
    from ironlib import json_structure as canonical_toon
    import toon_format
    held = Path(__file__).resolve().parents[2] / "vendor/toon_format/__init__.py"
    assert Path(toon_format.__file__).resolve() == held, toon_format.__file__
    assert canonical_toon._same_toon_source(toon_format, staged / "toon_format/__init__.py")
    return toon_format


def _box(page, selector):
    box = page.locator(selector).bounding_box()
    assert box is not None, selector
    return box


def _font(page, selector):
    return _font_px(page.locator(selector))


def _font_px(locator):
    return locator.evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)")


# platform_tests selects this class explicitly in the existing Chromium lanes.
class RenderMarketMathBrowserTests(unittest.TestCase):
    def test_native_markdown_blocks_keep_document_within_viewport(self):
        md = _markdown()
        command = "python -S " + "record_" * 16 + " --jsonl records.jsonl"
        name = "external_electron_packet_count_" * 4
        source = "\n\n".join((
            "# Recorded observations",
            "Recorded field: `" + name + "`",
            md.code_block(command, "sh"),
            "| Condition | Recorded field |\n| --- | --- |\n| porous | `" + name + "` |",
        ))
        for theme in themelib.PARTS_THEMES:
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        page.set_content(market.render_document(source, markdown=md, theme=theme))
                        page.evaluate("document.fonts.ready")
                        self.assertEqual(page.locator("body").get_attribute("data-ui-theme"), theme)
                        # Use BTK's established root-overflow/visible-heading
                        # contract, rather than a second page-width algorithm.
                        receipt = layout_checkpoint(page, ["main h1"], duration_ms=100, targets=[])
                        self.assertTrue(receipt["ok"], receipt)
                        pre = page.locator("main pre")
                        self.assertEqual(pre.count(), 1)
                        self.assertEqual(pre.inner_text().rstrip("\n"), command)
                        state = horizontal_scroll_checkpoint(pre, require_scroll=width == 320)
                        self.assertTrue(state["ok"], state)
                        self.assertTrue(state["restored"], state)
                        table = page.locator("main table")
                        self.assertEqual(table.count(), 1)
                        self.assertEqual(table.locator("td").last.inner_text(), name)
                        region = page.locator('main [data-ui-scroll="table"]')
                        self.assertTrue(contains_box(_box(page, "main"), region.bounding_box()))
                        state = horizontal_scroll_checkpoint(region, require_scroll=width == 320)
                        self.assertTrue(state["ok"], state)
                        self.assertTrue(state["restored"], state)
                    finally:
                        page.close()

    def test_native_table_columns_scroll_inside_markdown_cards(self):
        md = _markdown()
        values = ("n * R_gas * T / p", "101325 Pa", "24.4654 L/mol", "0.0489308 m³")
        table = ("| 記号 | 量 | 式 | 数値 | 差 | SI |\n|---|---|---|---|---|---|\n"
                 "| p | 圧力 | `" + values[0] + "` | " + " | ".join(values[1:]) + " |")
        source = md.cards([table, "次のカード"], "数値")
        for width in (320, 390, 1280):
            for theme in ("github-like", "terminal"):
                with self.subTest(width=width, theme=theme):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        document = market.render_document(source, markdown=md, theme=theme, units={"Pa", "L/mol", "m³"}.__contains__)
                        page.set_content(document.replace("</head>", f"<style>{md.cards_stylesheet()}</style></head>", 1))
                        page.evaluate("document.fonts.ready")
                        row = page.locator(".markdown-cards")
                        region = page.locator('.markdown-card [data-ui-scroll="table"]')
                        # The outer document is stationary; the card row intentionally scrolls.
                        # BTK's stationary layout probe rejects any scrollWidth > clientWidth,
                        # so use its dedicated reachability contract for the local scroller.
                        receipt = layout_checkpoint(page, ["main.ui-page"], duration_ms=100, targets=[])
                        self.assertTrue(receipt["ok"], receipt)
                        self.assertTrue(contains_box(_box(page, "main.ui-page"), row.bounding_box()))
                        cards = [":scope > .markdown-card:first-child", ":scope > .markdown-card:last-child"]
                        row_state = horizontal_scroll_checkpoint(row, require_scroll=True, selectors=cards)
                        self.assertTrue(row_state["ok"] and row_state["restored"], row_state)
                        self.assertEqual([target["selector"] for target in row_state["targets"]], cards)
                        with temporary_style(row, {"overflow-x": "hidden"}):
                            hidden = horizontal_scroll_checkpoint(row, require_scroll=True, selectors=cards)
                            self.assertFalse(hidden["ok"], hidden)
                            self.assertIn("not_local_scroller", hidden["failed"], hidden)
                        restored = horizontal_scroll_checkpoint(row, require_scroll=True, selectors=cards)
                        self.assertTrue(restored["ok"] and restored["restored"], restored)
                        self.assertTrue(contains_box(_box(page, ".markdown-card:first-child"), region.bounding_box()))
                        self.assertEqual(region.locator("td").all_inner_texts(), ["p", "圧力", *values])
                        # All glyphs of a numeric/compound-unit cell or formula fit on one line.
                        for cell in region.locator("td").all()[2:]:
                            self.assertTrue(cell.evaluate("""e => {
                                let r = document.createRange(); r.selectNodeContents(e);
                                const rects = [...r.getClientRects()].filter(b => b.width > 0);
                                return rects.length > 0 && Math.max(...rects.map(b => b.top)) - Math.min(...rects.map(b => b.top)) < parseFloat(getComputedStyle(e).lineHeight) / 2;
                            }"""))
                        state = horizontal_scroll_checkpoint(region, require_scroll=width < 400)
                        self.assertTrue(state["ok"] and state["restored"], state)
                        region.evaluate("e => e.scrollLeft = e.scrollWidth - e.clientWidth")
                        self.assertTrue(contains_box(region.bounding_box(), region.locator("td").last.bounding_box()))
                        row.evaluate("e => e.scrollLeft = e.scrollWidth - e.clientWidth")
                        expect(page.get_by_text("次のカード")).to_be_in_viewport()
                        page.emulate_media(media="print")
                        self.assertEqual(region.locator("table").evaluate("e => getComputedStyle(e).tableLayout"), "fixed")
                        self.assertEqual(region.evaluate("e => getComputedStyle(e).overflowX"), "visible")
                    finally:
                        page.close()

    def test_all_nav_sections_preserve_deep_scroll_geometry(self):
        """Whole-document mode must allow cold jumps into long, previously closed sections."""
        nav = pagelib.page_fragment([{"type": "nav", "look": "sticky sections",
                                     "items": [{"label": str(i), "href": f"#section-{i}"} for i in range(3)]}])
        sections = "".join(f'<h2 id="section-{i}">Section {i}</h2>'
                           '<div style="height:8000px">Long content</div>'
                           f'<p id="end-{i}">Destination {i}</p>' for i in range(3))
        fragment = market.nav_sections(nav + sections)
        for width in (320, 1280):
            for theme in ("terminal", "github-like"):
                with self.subTest(width=width, theme=theme):
                    page = browser.new_page(viewport={"width": width, "height": 848})
                    try:
                        page.set_content(pagelib.render_document(
                            trusted_html='<main class="ui-page">' + fragment + '</main>',
                            title="Sections", theme=theme,
                            css=themelib.core_css(theme) + pagelib.page_fragment_css(fragment)))
                        page.locator(".ui-nav-every").check()
                        target = page.locator("#end-2")
                        # A native scroll to a descendant, without first forcing
                        # the intermediary sections to render or warming geometry.
                        target.scroll_into_view_if_needed()
                        expect(target).to_be_in_viewport()
                        page.evaluate("scrollTo(0,0)")
                        target.scroll_into_view_if_needed()
                        expect(target).to_be_in_viewport()
                        # Offline/print view still lays out the full document.
                        page.emulate_media(media="print")
                        target.scroll_into_view_if_needed()
                        expect(target).to_be_in_viewport()
                    finally:
                        page.close()

    def test_gallery_stepper_keeps_horizontal_overflow_local(self):
        """#802: a completed step in every card must not widen the document."""
        cards = [{"title": f"カード {index} Mixed label",
                  "blocks": [{"type": "stepper", "current": 2,
                              "steps": ["受付", "確認"]}]}
                 for index in range(1, 17)]
        fragment = pagelib.page_fence_html(json.dumps(
            [{"type": "gallery", "label": "見本", "items": cards}], ensure_ascii=False))
        css = themelib.core_css("auto") + pagelib.page_fragment_css(fragment)
        selectors = [f":scope > ul > li:nth-child({index})"
                     for index in range(1, len(cards) + 1)]
        for width in (320, 1280):
            for scheme in ("light", "dark"):
                with self.subTest(width=width, scheme=scheme):
                    receipts = {}
                    # Load each phase from scratch: changing position after
                    # layout can retain the previous overflow cache.
                    for phase, extra in (("baseline", ""),
                                         ("removed_position", "\n.ui-gallery{position:static!important}"),
                                         ("restored", "")):
                        page = browser.new_page(viewport={"width": width, "height": 900},
                                                color_scheme=scheme)
                        try:
                            page.set_content(pagelib.render_document(
                                trusted_html='<main class="ui-page">' + fragment + '</main>',
                                title="Gallery", theme="auto", css=css + extra))
                            page.evaluate("document.fonts.ready")
                            row = page.get_by_role("region", name="見本")
                            self.assertEqual(row.locator(".ui-stepper .ui-visually-hidden").count(),
                                             len(cards))
                            self.assertEqual(row.locator(".ui-stepper [aria-current=step]").count(),
                                             len(cards))
                            receipts[phase] = horizontal_scroll_checkpoint(
                                row, require_scroll=True, selectors=selectors)
                        finally:
                            page.close()
                    for phase in ("baseline", "restored"):
                        state = receipts[phase]
                        self.assertTrue(state["ok"], state)
                        self.assertTrue(state["restored"], state)
                        self.assertEqual([target["selector"] for target in state["targets"]], selectors)
                    broken = receipts["removed_position"]
                    self.assertFalse(broken["ok"], broken)
                    self.assertIn("horizontal_overflow", broken["failed"], broken)
                    self.assertEqual(receipts["baseline"], receipts["restored"])

    def test_static_caption_overlays_use_native_css_and_btk(self):
        md = _markdown()
        toon_format = _toon()
        image_url = "https://example.test/frame.svg"
        image = "![背景](" + image_url + ")"
        cases = (
            {"text": "白文字に黒縁", "image": image, "outline": "thick"},
            {"image": image, "surface": "translucent", "position": "top", "align": "start",
             "runs": [{"text": "残り "}, {"text": "5分", "tone": "yellow", "size": "large"}]},
            {"text": "全幅の帯", "image": image, "surface": "band", "align": "end"},
            {"text": "縦長\n日本語の長いテロップを折り返す" * 8,
             "image": image, "ratio": "9:16", "surface": "white"},
            {"text": "章の始まり", "surface": "blue", "position": "center"},
        )
        evidence = Path("build/platform/caption-layout-evidence.json")
        evidence.unlink(missing_ok=True)
        receipts = []
        frame, caption, picture = "main .ui-caption", "main .ui-caption > figcaption", "main .ui-caption > img"
        for theme in ("github-like", "modern"):
            for width in (320, 1280):
                page = browser.new_page(viewport={"width": width, "height": 1000})
                try:
                    # A deterministic light/dark frame, not the posted photo.
                    page.route(image_url, lambda route: route.fulfill(
                        content_type="image/svg+xml",
                        body='<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360">'
                             '<rect width="640" height="360" fill="white"/>'
                             '<rect x="320" width="320" height="360" fill="black"/></svg>'))
                    for index, spec in enumerate(cases):
                        with self.subTest(theme=theme, width=width, index=index):
                            source = md.code_block(toon_format.dumps({"caption": spec}), "toon")
                            page.set_content(market.render_document(
                                source, markdown=md, toon=toon_format, theme=theme))
                            page.evaluate("document.fonts.ready")
                            label = page.locator(caption)
                            expected = spec.get("text") if "text" in spec else "".join(
                                run["text"] for run in spec["runs"])
                            self.assertEqual(label.text_content(), expected)
                            self.assertEqual(page.locator("main script").count(), 0)
                            self.assertTrue(contains_box(_box(page, frame), _box(page, caption)))
                            selectors = [caption]
                            allowed = []
                            if "image" in spec:
                                page.locator(picture).evaluate("e => e.decode()")
                                selectors.append(picture)
                                allowed.append((caption, picture))
                            observed = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                            evaluated = evaluate_layout_checkpoint(observed, allow_overlap=allowed)
                            self.assertTrue(evaluated["ok"], evaluated)
                            if allowed:
                                self.assertFalse(observed["ok"], observed)
                            if spec.get("outline") == "thick":
                                self.assertGreater(label.locator("span").evaluate(
                                    "e => parseFloat(getComputedStyle(e).webkitTextStrokeWidth)"), 0)
                            if spec.get("surface") == "translucent":
                                self.assertEqual(label.evaluate("e => getComputedStyle(e).backgroundColor"),
                                                 "rgba(0, 0, 0, 0.75)")
                                runs = label.locator("span")
                                self.assertEqual(runs.nth(1).evaluate("e => getComputedStyle(e).color"),
                                                 "rgb(255, 230, 109)")
                                self.assertGreater(_font_px(runs.nth(1)), _font_px(runs.nth(0)))
                            if spec.get("surface") == "band":
                                self.assertAlmostEqual(_box(page, frame)["width"],
                                                       _box(page, caption)["width"], delta=1)
                            if spec.get("surface") == "white":
                                self.assertEqual(label.evaluate("e => getComputedStyle(e).backgroundColor"),
                                                 "rgb(255, 255, 255)")
                            # CSS is static: there is no animation, transition or scripted player.
                            self.assertEqual(label.evaluate("e => getComputedStyle(e).animationName"), "none")
                            with temporary_style(label, {"transform": "translateX(100vw)"}):
                                broken = layout_checkpoint(page, selectors, targets=[], duration_ms=64)
                                self.assertFalse(evaluate_layout_checkpoint(
                                    broken, allow_overlap=allowed)["ok"], broken)
                                self.assertIn("outside:" + caption, broken["failed"])
                            receipts.append({"theme": theme, "width": width, "case": index,
                                             "layout": observed, "evaluation": evaluated,
                                             "negative": broken})
                finally:
                    page.close()
        self.assertEqual(len(receipts), 20)
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_trajectory_smear_gif_preserves_native_frames_through_markdown(self):
        """Observe the pinned DRAgoWing GIF through both existing fence paths."""
        import base64
        import hashlib
        evidence = Path("build/platform/trajectory-gif-evidence.json")
        evidence.unlink(missing_ok=True)
        receipts = []
        dw = _dragowing()
        md = _markdown()
        toon_format = _toon()
        args = dict(series=[{"name": "軌跡", "x": [0, 1, 2, 2, 2],
                             "y": [0, 1, 0, 0, 0], "color": "#38bdf8"}],
                    title="折れ曲がりと停止", width=160, height=120,
                    frames=2, delay_cs=8, smear=True)
        expected = dw.figure_gif(dw.gif_series_figure(**args))
        sources = (
            ("json", dw.figure_markdown("gif-series", **args)),
            ("toon", md.code_block(toon_format.dumps({"gif-series": args}), "toon")),
        )
        # Route a fixture-only HTTPS origin so Chromium's native decoder is
        # available without a network server, custom player or GIF decoder.
        origin = "https://trajectory-gif.invalid/"
        selector = "main figure.dragowing-figure img"
        for theme in ("github-like", "terminal"):
            for width in (320, 1280):
                page = browser.new_page(viewport={"width": width, "height": 900})
                try:
                    for kind, source in sources:
                        with self.subTest(theme=theme, width=width, kind=kind):
                            document = market.render_document(
                                source, markdown=md, dragowing=dw, toon=toon_format, theme=theme)
                            page.route(origin, lambda route: route.fulfill(
                                content_type="text/html; charset=utf-8", body=document))
                            try:
                                page.goto(origin)
                            finally:
                                page.unroute(origin)
                            image = page.locator(selector)
                            self.assertEqual(image.count(), 1)
                            self.assertIn(args["title"], image.get_attribute("alt"))
                            self.assertEqual(page.locator("main script").count(), 0)
                            image.evaluate("e => e.decode()")
                            self.assertEqual(image.evaluate("e => [e.naturalWidth,e.naturalHeight]"),
                                             [160, 120])
                            mime, encoded = image.get_attribute("src").split(",", 1)
                            self.assertEqual(mime, "data:image/gif;base64")
                            self.assertEqual(base64.b64decode(encoded, validate=True), expected)
                            receipt = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
                            self.assertTrue(receipt["ok"], receipt)
                            # Native decoder observes exact frame durations (microseconds)
                            # and two known on/off-path pixels, not a wall-clock sleep.
                            observed = image.evaluate("""async e => {
                                      const data = Uint8Array.from(atob(e.src.split(',')[1]), c => c.charCodeAt(0));
                                      const decoder = new ImageDecoder({data, type:'image/gif'});
                                      try {
                                        await decoder.tracks.ready;
                                        const result = [];
                                        const canvas = document.createElement('canvas');
                                        canvas.width = e.naturalWidth;
                                        canvas.height = e.naturalHeight;
                                        const ctx = canvas.getContext('2d', {willReadFrequently:true});
                                        for (let i=0; i<decoder.tracks.selectedTrack.frameCount; i++) {
                                          const {image} = await decoder.decode({frameIndex:i});
                                          try {
                                            ctx.drawImage(image, 0, 0);
                                            result.push({duration:image.duration,
                                              trail:Array.from(ctx.getImageData(48,60,1,1).data),
                                              off:Array.from(ctx.getImageData(48,103,1,1).data)});
                                          } finally { image.close(); }
                                        }
                                        return result;
                                      } finally { decoder.close(); }
                                    }""")
                            self.assertEqual(observed, [
                                {"duration": 80000, "trail": [148, 163, 184, 255],
                                 "off": [15, 23, 42, 255]},
                                {"duration": 80000, "trail": [56, 189, 248, 255],
                                 "off": [15, 23, 42, 255]},
                            ])
                            with temporary_style(image, {"opacity": "0"}):
                                hidden = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
                                self.assertFalse(hidden["ok"], hidden)
                                self.assertIn("invisible:" + selector, hidden["failed"])
                            restored = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
                            self.assertTrue(restored["ok"], restored)
                            receipts.append({"kind": kind, "theme": theme, "width": width,
                                             "bytes": len(expected),
                                             "sha256": hashlib.sha256(expected).hexdigest(),
                                             "frames": observed, "layout": receipt,
                                             "negative": hidden, "restored": restored})
                finally:
                    page.close()
        self.assertEqual(len(receipts), 8)
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_real_link_chain_gif_frames_and_native_readings(self):
        import base64
        import hashlib
        ff = _staged("link_chain", "FluidFullSpeedSimulation/fluidlib/link_chain.py")
        dw = _dragowing()
        md = _markdown()
        toon_format = _toon()
        case = toon_format.loads((Path(__file__).resolve().parents[1] / "fixtures/link_chain.toon").read_text(encoding="utf-8"), strict=True)
        frames = ff.simulate_link_chain(**case)["frames"]
        args = dict(frames=frames, title="連結物体 🐍", width=160, height=120, delay_cs=11, color="#38bdf8",
                    axes={axis: {"type": "continuous", "unit": "cm", "label": label}
                          for axis, label in (("x", "横 & 奥"), ("y", "高さ"))})
        raw = dw.figure_gif(dw.gif_chain_figure(**args))
        sources = (dw.figure_markdown("gif-chain", **args),
                   md.code_block(toon_format.dumps({"gif-chain": args}), "toon"))
        # Independent screen-space oracle: a single scale fits the full
        # physical bounding rectangle into the established 20px margin.
        points = [pt for frame in frames for pt in frame["nodes"]]
        xs, ys = zip(*points)
        scale = min(120 / (max(xs)-min(xs)), 80 / (max(ys)-min(ys)))
        cx, cy = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
        probes = [[[round(80+(x-cx)*scale), round(60-(y-cy)*scale)]
                   for x,y in frame["nodes"]] for frame in frames]
        origin = "https://link-chain-gif.invalid/"
        selector = "main figure.dragowing-figure img"
        evidence = Path("build/platform/link-chain-gif-evidence.json")
        evidence.unlink(missing_ok=True)
        receipts = []
        for theme, width, (transport, source) in (
            (theme, width, item) for theme in ("github-like", "terminal")
            for width in (320, 1280) for item in zip(("json", "toon"), sources)
        ):
            with self.subTest(theme=theme, width=width, transport=transport):
                page = browser.new_page(viewport={"width":width, "height":900})
                try:
                    document = market.render_document(source, markdown=md, dragowing=dw,
                                                      toon=toon_format, theme=theme)
                    page.route(origin, lambda route: route.fulfill(
                        content_type="text/html; charset=utf-8", body=document))
                    page.goto(origin)
                    image = page.locator(selector)
                    image.evaluate("e => e.decode()")
                    self.assertEqual(image.evaluate("e => [e.naturalWidth,e.naturalHeight]"), [160,120])
                    self.assertEqual(base64.b64decode(image.get_attribute("src").split(",",1)[1],
                                                     validate=True), raw)
                    receipt = layout_checkpoint(page, [selector], targets=[], duration_ms=100)
                    self.assertTrue(receipt["ok"], receipt)
                    observed = image.evaluate("""async (e, probes) => {
                              const data = Uint8Array.from(atob(e.src.split(',')[1]), c => c.charCodeAt(0));
                              const decoder = new ImageDecoder({data, type:'image/gif'});
                              try {
                                await decoder.tracks.ready;
                                const canvas = document.createElement('canvas');
                                canvas.width = e.naturalWidth; canvas.height = e.naturalHeight;
                                const ctx = canvas.getContext('2d', {willReadFrequently:true});
                                const out = [];
                                for (let i=0;i<decoder.tracks.selectedTrack.frameCount;i++) {
                                  const {image} = await decoder.decode({frameIndex:i});
                                  try {
                                    ctx.drawImage(image,0,0);
                                    out.push({duration:image.duration, pixels:probes[i].map(([x,y]) =>
                                      Array.from(ctx.getImageData(x,y,1,1).data))});
                                  } finally { image.close(); }
                                }
                                return out;
                              } finally { decoder.close(); }
                            }""", probes)
                    self.assertEqual(observed, [
                        {"duration":110000, "pixels":[[255,255,255,255],
                            *([[56,189,248,255]]*(len(frame["nodes"])-1))]} for frame in frames])
                    self.assertEqual(sum(f["duration"] for f in observed), 660000)
                    read = page.locator("main .dw-read")
                    page.locator("main details summary").click()
                    self.assertEqual(read.locator("li b").all_text_contents(),
                                     [f"step {f['step']} · {i*110} ms" for i,f in enumerate(frames)])
                    self.assertEqual(read.locator("li span").all_text_contents(),
                                     [f"#{n}　{x}, {y}" for f in frames
                                      for n,(x,y) in enumerate(f["nodes"])])
                    caption = page.locator("main figcaption").inner_text()
                    self.assertIn("横 & 奥 (cm)", caption)
                    self.assertIn("高さ (cm)", caption)
                    scroll = horizontal_scroll_checkpoint(read, require_scroll=True)
                    self.assertTrue(scroll["ok"], scroll)
                    with temporary_style(read, {"opacity":"0"}):
                        hidden = horizontal_scroll_checkpoint(read, require_scroll=True)
                        self.assertFalse(hidden["ok"], hidden)
                        self.assertIn("invisible", hidden["failed"])
                    self.assertTrue(horizontal_scroll_checkpoint(read, require_scroll=True)["ok"])
                    receipts.append({"transport":transport, "theme":theme, "width":width,
                                     "sha256":hashlib.sha256(raw).hexdigest(), "frames":observed,
                                     "layout":receipt, "scroll":scroll, "negative":hidden})
                finally:
                    page.close()
        self.assertEqual(len(receipts), 8)
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_figure_spacing_keeps_native_geometry_and_scroll(self):
        """The host default and authored overrides reach the actual native drawing."""
        md, dw, toon = _markdown(), _dragowing(), _toon()
        args = dict(x=[0, 1, 2], y=[10, 20, 30], title="観測", x_title="時間（秒）", y_title="測定値")
        source = "\n\n".join(md.code_block(toon.dumps({"series": {**args, **({"spacing": mode} if mode else {})}}), "toon")
                                  for mode in (None, "normal", "wide"))
        for theme in ("github-like", "terminal"):
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        page.set_content(market.render_document(source, markdown=md, dragowing=dw, toon=toon,
                                                                figure_spacing="narrow", theme=theme))
                        page.evaluate("document.fonts.ready")
                        figures = page.locator("main figure.dragowing-figure")
                        self.assertEqual(figures.count(), 3)
                        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                        for n, (mode, margin) in enumerate(zip(("narrow", "normal", "wide"), (4, 16, 24))):
                            figure = figures.nth(n)
                            figure.scroll_into_view_if_needed()
                            self.assertEqual(figure.get_attribute("data-figure-spacing"), mode)
                            self.assertEqual(figure.get_attribute("data-figure-spacing-explicit"), None if n == 0 else "true")
                            self.assertEqual(figure.evaluate("e=>parseFloat(getComputedStyle(e).marginTop)"), margin)
                            svg = figure.locator("svg")
                            geometry = svg.evaluate("e=>[e.getBoundingClientRect().width,e.viewBox.baseVal.width]")
                            self.assertAlmostEqual(*geometry, delta=1)
                            labels = svg.locator("text")
                            evidence = observe_svg_text(labels, background_selector="body",
                                                        minimum_css_px=12, minimum_contrast=4.5)
                            self.assertEqual(evidence["status"], "pass", evidence)
                            self.assertTrue({"時間（秒）", "測定値"} <= set(labels.all_text_contents()))
                            self.assertTrue(all(contains_box(svg.bounding_box(), item["box"]) for item in evidence["items"]), evidence)
                            scroll = horizontal_scroll_checkpoint(figure, require_scroll=width == 320)
                            self.assertTrue(scroll["ok"] and scroll["restored"], scroll)
                    finally:
                        page.close()

    def test_figure_fit_and_native_size_share_one_drawing(self):
        md, dw, toon = _markdown(), _dragowing(), _toon()
        graph = dict(nodes=["始点", "終点"], edges=[["始点", "終点"]],
                     positions={"始点": [0, 0], "終点": [2, 0]}, directed=True,
                     width=480, height=360, font_size=18, title="移動", spacing="wide")
        bar = dict(labels=["基準", "変更後"], values=[416, 369],
                   orientation="h", value_suffix=" 秒", title="観測")
        series = dict(x=[0, 1, 2], y=[10, 20, 30], title="時系列", x_title="時間（秒）", y_title="測定値")
        source = "\n\n".join(md.code_block(toon.dumps({kind: args}), "toon")
                              for kind, args in (("bar", bar), ("graph", graph), ("series", series)))
        for theme in ("github-like", "terminal"):
            native = market.render_document(source, markdown=md, dragowing=dw, toon=toon, figure_spacing="narrow", theme=theme)
            fitted = market.render_document(source, markdown=md, dragowing=dw, toon=toon, figure_spacing="narrow",
                                             figure_display="fit", theme=theme)
            import re
            self.assertEqual(re.findall(r'<svg\b.*?</svg>', native, re.S), re.findall(r'<svg\b.*?</svg>', fitted, re.S))
            for width in (320, 390, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        # The unchanged native rendering is the reference for every label.
                        # BTK cannot measure contrast for existing complex SVG
                        # compositing (e.g. a value label painted with a filter).
                        # Keep that limitation observable, not a silent pass.
                        def label_receipt(svg):
                            evidence = observe_svg_text(svg.locator("text"), background_selector="body",
                                                        minimum_css_px=12, minimum_contrast=4.5)
                            self.assertIn(evidence["status"], ("pass", "unsupported"), evidence)
                            self.assertTrue(any(item["status"] == "pass" for item in evidence["items"]), evidence)
                            box = svg.bounding_box()
                            items = []
                            for item in evidence["items"]:
                                self.assertTrue(item["visible"], item)
                                self.assertGreaterEqual(item["font_css_px"], 12, item)
                                self.assertTrue(contains_box(box, item["box"], tolerance=1), item)
                                if item["status"] == "unsupported":
                                    self.assertEqual(item["unsupported"], ["complex_compositing"], item)
                                    self.assertIsNone(item["contrast_ratio"], item)
                                else:
                                    self.assertEqual(item["status"], "pass", item)
                                    self.assertGreaterEqual(item["contrast_ratio"], 4.5, item)
                                items.append({key: item[key] for key in (
                                    "label", "font_css_px", "fill", "contrast_ratio", "unsupported", "status",
                                )})
                            return items, [(item["box"]["x"] - box["x"], item["box"]["y"] - box["y"],
                                            item["box"]["width"], item["box"]["height"])
                                           for item in evidence["items"]]

                        page.set_content(native)
                        page.evaluate("document.fonts.ready")
                        baseline_figures = page.locator("main figure.dragowing-figure")
                        self.assertEqual(baseline_figures.count(), 3)
                        baseline = []
                        for index in range(2):
                            figure = baseline_figures.nth(index)
                            figure.scroll_into_view_if_needed()
                            baseline.append(label_receipt(figure.locator(":scope > svg")))

                        page.set_content(fitted)
                        page.evaluate("document.fonts.ready")
                        figures = page.locator("main figure.dragowing-figure")
                        self.assertEqual(figures.count(), 3)
                        self.assertEqual(page.locator('figure[data-figure-display=fit]').count(), 3)
                        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                        for n, expected_labels in enumerate(({"基準", "変更後"}, {"始点", "終点"})):
                            figure = figures.nth(n)
                            figure.scroll_into_view_if_needed()
                            svg = figure.locator(":scope > svg")
                            control = figure.get_by_role("checkbox", name="原寸 / Full size")
                            self.assertEqual(svg.count(), 1)
                            self.assertFalse(control.is_checked())
                            labels = svg.locator("text")
                            self.assertTrue(expected_labels <= set(labels.all_text_contents()), labels.all_text_contents())
                            geometry = lambda: svg.evaluate("e=>[e.getBoundingClientRect().width,e.viewBox.baseVal.width]")
                            fit_width, intrinsic = geometry()
                            self.assertTrue(contains_box(figure.bounding_box(), svg.bounding_box(), tolerance=1))
                            self.assertAlmostEqual(fit_width, min(intrinsic, figure.evaluate("e=>e.clientWidth")), delta=1)
                            self.assertTrue(horizontal_scroll_checkpoint(figure, require_scroll=False)["ok"])
                            self.assertTrue(figure.evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
                            control.check()
                            self.assertAlmostEqual(*geometry(), delta=1)
                            require_scroll = intrinsic > figure.evaluate("e=>e.clientWidth") + 1
                            state = horizontal_scroll_checkpoint(figure, require_scroll=require_scroll)
                            self.assertTrue(state["ok"] and state["restored"], state)
                            labels_after, boxes_after = label_receipt(svg)
                            labels_before, boxes_before = baseline[n]
                            self.assertEqual(labels_after, labels_before)
                            self.assertEqual(len(boxes_after), len(boxes_before))
                            for observed, original in zip(boxes_after, boxes_before):
                                for current, prior in zip(observed, original):
                                    self.assertAlmostEqual(current, prior, delta=1)
                            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                            control.focus()
                            control.press("Space")
                            self.assertFalse(control.is_checked())
                            self.assertAlmostEqual(geometry()[0], fit_width, delta=1)
                            page.emulate_media(media="print")
                            self.assertFalse(control.is_visible())
                            self.assertEqual(svg.evaluate("e=>getComputedStyle(e).maxWidth"), "none")
                            page.emulate_media(media="screen")
                        # The interactive scrub figure shares the choice: fit
                        # by default with its read strip kept, native width
                        # (and its local scroll) when 原寸 is checked.
                        scrub = figures.nth(2)
                        scrub.scroll_into_view_if_needed()
                        self.assertEqual(scrub.locator(".dw-read").count(), 1)
                        svg = scrub.locator(".dw-plot svg")
                        control = scrub.get_by_role("checkbox", name="原寸 / Full size")
                        self.assertFalse(control.is_checked())
                        fit_width, intrinsic = svg.evaluate(
                            "e=>[e.getBoundingClientRect().width,e.viewBox.baseVal.width]")
                        self.assertAlmostEqual(fit_width, min(intrinsic, scrub.evaluate("e=>e.clientWidth")), delta=1)
                        self.assertTrue(scrub.evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
                        control.check()
                        self.assertAlmostEqual(*svg.evaluate(
                            "e=>[e.getBoundingClientRect().width,e.viewBox.baseVal.width]"), delta=1)
                        self.assertTrue(horizontal_scroll_checkpoint(
                            scrub, require_scroll=intrinsic > scrub.evaluate("e=>e.clientWidth") + 1)["ok"])
                        control.uncheck()
                        self.assertAlmostEqual(svg.evaluate("e=>e.getBoundingClientRect().width"), fit_width, delta=1)
                    finally:
                        page.close()

    def test_live_static_figure_styles_are_ready_before_first_drawing(self):
        """A scriptless live preview must not require a pre-existing static figure to load the fit styles."""
        md, dw, toon = _markdown(), _dragowing(), _toon()
        source = md.code_block(toon.dumps({"bar": {"labels": ["基準", "変更後"], "values": [416, 369],
                                                    "title": "初めての図", "orientation": "h",
                                                    "value_suffix": " 秒"}}), "toon")
        renderers = market.fence_renderers(markdown=md, dragowing=dw, toon=toon,
                                           figure_spacing="narrow", figure_display="fit")
        fragment = md.markdown_to_html(source, fence_renderers=renderers, **market.prose_options())
        for width in (320, 390, 1280):
            for theme in ("github-like", "terminal"):
                with self.subTest(width=width, theme=theme):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        page.set_content(pagelib.render_document(
                            title="Live", theme=theme,
                            trusted_html='<main class="ui-page"><p>最初の本文</p></main>',
                            css=themelib.core_css(theme) + market.fragment_css("", figure_display="fit")))
                        self.assertEqual(page.locator("figure.dragowing-figure").count(), 0)
                        page.locator("main").evaluate("(node, markup) => {node.innerHTML=markup}", fragment)
                        page.evaluate("document.fonts.ready")
                        figure = page.locator("figure.dragowing-figure")
                        self.assertEqual(figure.count(), 1)
                        control = figure.get_by_role("checkbox", name="原寸 / Full size")
                        svg = figure.locator(":scope > svg")
                        self.assertEqual(svg.count(), 1)
                        raw = svg.evaluate("e=>e.outerHTML")
                        def geometry():
                            return svg.evaluate("""e => ({
                                width: e.getBoundingClientRect().width, intrinsic: e.viewBox.baseVal.width,
                                labels: [...e.querySelectorAll('text')].map(t => {
                                    const m=t.getScreenCTM();
                                    return {label:t.textContent, px:parseFloat(getComputedStyle(t).fontSize)*Math.hypot(m.a,m.b)};
                                })
                            })""")
                        fit = geometry()
                        self.assertFalse(control.is_checked())
                        self.assertAlmostEqual(fit["width"], min(fit["intrinsic"], figure.evaluate("e=>e.clientWidth")), delta=1)
                        self.assertTrue(figure.evaluate("e=>e.scrollWidth<=e.clientWidth+1"))
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                        control.check()
                        native = geometry()
                        self.assertAlmostEqual(native["width"], native["intrinsic"], delta=1)
                        self.assertEqual(svg.evaluate("e=>e.outerHTML"), raw)
                        self.assertGreaterEqual(min(item["px"] for item in native["labels"]), 12)
                        self.assertEqual([item["label"] for item in fit["labels"]],
                                         [item["label"] for item in native["labels"]])
                        for compact, detail in zip(fit["labels"], native["labels"]):
                            self.assertAlmostEqual(compact["px"], detail["px"] * fit["width"] / native["width"], delta=.25)
                        state = horizontal_scroll_checkpoint(figure, require_scroll=fit["width"] < native["width"] - 1)
                        self.assertTrue(state["ok"] and state["restored"], state)
                        control.focus()
                        control.press("Space")
                        self.assertFalse(control.is_checked())
                        self.assertAlmostEqual(geometry()["width"], fit["width"], delta=1)
                        page.emulate_media(media="print")
                        self.assertFalse(control.is_visible())
                        self.assertEqual(svg.evaluate("e=>getComputedStyle(e).maxWidth"), "none")
                        print("first-chart geometry:", json.dumps({
                            "viewport": width, "theme": theme, "fit_width": fit["width"], "native_width": native["width"],
                            "fit_min_label_px": min(item["px"] for item in fit["labels"]),
                            "native_min_label_px": min(item["px"] for item in native["labels"]),
                        }, ensure_ascii=False))
                    finally:
                        page.close()

    def test_comparison_card_native_chart_and_metrics(self):
        """Keep the existing static chart and stats inside a responsive card."""
        dw = _dragowing()
        md = _markdown()
        chart = dw.figure_markdown("bar", labels=["基準", "変更後"], values=[416, 369],
                                   orientation="h", value_suffix=" 秒")
        stats = md.code_block(json.dumps([{"type": "stats", "items": [
            ["観測時間差", "−47 秒"], ["観測短縮率", "11.3%"]]}], ensure_ascii=False), "pswb-blocks")
        for theme in ("github-like", "terminal"):
            document = market.render_document("固定表示例（新規実測ではない）",
                markdown=md, dragowing=dw, theme=theme,
                cards=[("Python 3.15・JUnit", chart + "\n\n" + stats)])
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        page.set_content(document)
                        page.evaluate("document.fonts.ready")
                        card = "main > .ui-grid > article.ui-card"
                        figure = page.locator(card + " figure.dragowing-figure")
                        self.assertEqual(figure.count(), 1)
                        image = figure.locator("svg")
                        def svg_present():
                            return image.evaluate("""e => e instanceof SVGSVGElement &&
                                e.getAttribute("role") === "img" && !!e.getAttribute("aria-label") &&
                                e.viewBox.baseVal.width > 0 && e.viewBox.baseVal.height > 0 &&
                                e.querySelector("text") !== null""")

                        self.assertTrue(svg_present())
                        self.assertEqual(page.locator(card + " .ui-stat-value").all_text_contents(),
                                         ["−47 秒", "11.3%"])
                        figure_selector = card + " figure.dragowing-figure"
                        values = [card + f" .ui-stats > .ui-stat:nth-child({i}) .ui-stat-value"
                                  for i in (1, 2)]
                        # The figure is an intentional local scrollport at 320px.
                        # A timed layout checkpoint rejects its scroll extent as clipped;
                        # use BTK's scrollport contract instead, without waiving failures.
                        selectors = [card + " h2", *values]

                        def observe_text():
                            return layout_checkpoint(page, selectors, targets=[], duration_ms=100)

                        def observe_chart():
                            return horizontal_scroll_checkpoint(figure, require_scroll=width == 320)

                        receipt = observe_text()
                        self.assertTrue(receipt["ok"], receipt)
                        self.assertTrue(contains_box(_box(page, card), figure.bounding_box()))
                        self.assertTrue(contains_box(
                            {"x": 0, "y": 0, "width": width, "height": 900},
                            figure.bounding_box()))
                        scroll = observe_chart()
                        self.assertTrue(scroll["ok"], scroll)
                        self.assertTrue(scroll["restored"], scroll)
                        # A rendered SVG can be invisible; inspect the actual
                        # scrollport with the same BTK ancestor-aware check.
                        with temporary_style(figure, {"opacity": "0"}):
                            self.assertTrue(svg_present())
                            broken = observe_chart()
                            self.assertFalse(broken["ok"], broken)
                            self.assertIn("invisible", broken["failed"])
                        restored = observe_chart()
                        self.assertTrue(restored["ok"], restored)
                        # The scrollport can remain healthy while only its SVG
                        # disappears. Observe that target independently. At 320px,
                        # a wide SVG may legitimately be outside horizontally;
                        # this is a visibility proposition, not a full layout pass.
                        image_selector = figure_selector + " svg"

                        def observe_image():
                            state = layout_checkpoint(page, [image_selector],
                                                      targets=[], duration_ms=100)
                            self.assertTrue(state["complete"], state)
                            self.assertGreater(state["frames"], 0)
                            self.assertEqual(state["selectors"], [image_selector])
                            self.assertEqual(state["unmatched"], [])
                            self.assertEqual(len(state["final_boxes"]), 1)
                            return state

                        def assert_image_visible(state):
                            self.assertNotIn("invisible:" + image_selector, state["failed"])
                            if width == 1280:
                                self.assertTrue(state["ok"], state)
                            else:
                                self.assertFalse(set(state["failed"]) -
                                                 {"outside:" + image_selector}, state)
                                # Only horizontal displacement is legitimate here.
                                for box in (state["boxes"] + state["final_boxes"]):
                                    self.assertTrue(contains_box(
                                        {"x": box["x"], "width": box["width"],
                                         "y": 0, "height": 900}, box), state)

                        assert_image_visible(observe_image())
                        with temporary_style(image, {"opacity": "0"}):
                            self.assertTrue(svg_present())
                            healthy_scrollport = observe_chart()
                            self.assertTrue(healthy_scrollport["ok"], healthy_scrollport)
                            hidden_image = observe_image()
                            self.assertFalse(hidden_image["ok"], hidden_image)
                            self.assertIn("invisible:" + image_selector, hidden_image["failed"])
                        assert_image_visible(observe_image())
                        if width == 320:
                            with temporary_style(figure, {"overflow-x": "hidden"}):
                                broken = observe_chart()
                                self.assertFalse(broken["ok"], broken)
                                self.assertIn("not_local_scroller", broken["failed"])
                            restored = observe_chart()
                            self.assertTrue(restored["ok"], restored)
                        with temporary_style(page.locator(card + " .ui-stats"), {"opacity": "0"}):
                            self.assertEqual(page.locator(card + " .ui-stat-value").all_text_contents(),
                                             ["−47 秒", "11.3%"])
                            broken = observe_text()
                            self.assertFalse(broken["ok"], broken)
                            for selector in values:
                                self.assertIn("invisible:" + selector, broken["failed"])
                        restored = observe_text()
                        self.assertTrue(restored["ok"], restored)
                    finally:
                        page.close()

    def test_native_grid_svg_label_geometry_and_mutations(self):
        """Observe the actual staged ascii_artist Markdown projection, not handcrafted SVG."""
        evidence = Path("build/platform/svg-grid-evidence.json")
        evidence.unlink(missing_ok=True)
        aa = _staged("ascii_artist", "ascii_artist/ascii_artist.py")
        md = _markdown()
        labels = [f"観測データABC{i:03}" for i in range(12)]
        spec = aa.make_figure("grid", title="観測履歴", matrix=[[0] * len(labels)],
                              column_labels=labels)
        source = aa.figure_markdown(spec)
        group_labels = [("観測データABC0123456789" * 2)[:31] + str(i) for i in range(2)]
        grouped_source = aa.figure_markdown(aa.make_figure(
            "grid", title="折り返し観測", matrix=[[0, 0]],
            cell_style="blocks", column_labels=group_labels))
        selectors = [f"main svg text[data-grid-column-label='{i}']"
                     for i in range(len(labels))]
        thresholds = {"minimum_css_px": 12, "minimum_contrast": 4.5}
        cases = []
        for theme in ("github-like", "terminal"):
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        page.set_content(market.render_document(source, markdown=md,
                                                                 ascii_artist=aa, theme=theme))
                        page.evaluate("document.fonts.ready")
                        scroll = page.locator("main [data-grid-scroll]")
                        svg = scroll.locator("svg")
                        text = svg.locator("text[data-grid-column-label]")
                        self.assertEqual(scroll.count(), 1)
                        self.assertEqual(text.count(), len(labels))
                        self.assertEqual(page.locator("body").get_attribute("data-ui-theme"), theme)
                        def read():
                            return observe_svg_text(text, background_selector="body", **thresholds)

                        baseline = read()
                        self.assertEqual(baseline["status"], "pass", baseline)
                        self.assertEqual([row["label"] for row in baseline["items"]], labels)
                        svg_box = svg.bounding_box()
                        self.assertTrue(all(contains_box(svg_box, row["box"])
                                            for row in baseline["items"]), baseline)
                        # A different threshold uses the same receipt, not another observation.
                        for row in baseline["items"]:
                            self.assertEqual(evaluate_svg_text(row, **thresholds)["status"], "pass")
                            strict = evaluate_svg_text(row, minimum_css_px=30, minimum_contrast=4.5)
                            self.assertEqual(strict["status"], "fail", strict)
                        first, last = text.first, text.last
                        # One canonical scroll observation covers every label and
                        # restores the original offset without scrolling page ancestors.
                        # The same policy handles a fitting desktop and a narrow scroller.
                        def observe_layout():
                            receipt = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
                            reach = horizontal_scroll_checkpoint(
                                scroll, require_scroll=width == 320, selectors=selectors)
                            within = {"svg": svg.bounding_box()}
                            verdict = evaluate_layout_checkpoint(
                                receipt, within=within, local_scroll=reach)
                            return receipt, reach, verdict, within

                        layout, state, layout_verdict, within = observe_layout()
                        self.assertTrue(state["ok"], state)
                        self.assertEqual(state["moved"], width == 320, state)
                        self.assertTrue(layout_verdict["ok"], layout_verdict)
                        self.assertEqual(layout["selectors"], selectors)
                        self.assertEqual([row["selector"] for row in state["targets"]], selectors)
                        if width == 320:
                            self.assertIn("outside:" + selectors[-1], layout_verdict["accepted"])
                        # Mutate only a detached copy of the real scroll receipt.
                        # Both policies must reject inconsistent evidence without observing again.
                        snapshot = json.dumps([layout, state], sort_keys=True)
                        wrapper = state["targets"][0]["wrapper"]
                        bounds = {**state["bounds"], "right": wrapper["x"] + wrapper["width"] - 1}
                        self.assertLess(bounds["left"], bounds["right"])
                        for policy in (False, True):
                            self.assertTrue(evaluate_layout_checkpoint(
                                layout, allow_overlap=policy, within=within, local_scroll=state)["ok"])
                            with self.assertRaisesRegex(ValueError, "inconsistent successful local scroll receipt"):
                                evaluate_layout_checkpoint(
                                    layout, allow_overlap=policy, within=within,
                                    local_scroll={**state, "bounds": bounds})
                        same_frame_mutations = []
                        if width == 320:
                            # Keep the accepted target and all other receipts intact.
                            event = next(e for e in layout["events"]
                                         if e["reason"] == "outside:" + selectors[-1])
                            self.assertEqual([box["selector"] for box in event["boxes"]], selectors)
                            for name, boxes in (
                                ("missing_unrelated", event["boxes"][1:]),
                                ("reordered", list(reversed(event["boxes"]))),
                            ):
                                altered = {**layout, "events": [
                                    {**e, "boxes": boxes} if e is event else e
                                    for e in layout["events"]]}
                                for policy in (False, True):
                                    # The canonical BTK receipt demands matching stationary
                                    # geometry across every frame before accepting local scroll.
                                    # Missing/reordered boxes now return a failed verdict rather
                                    # than reaching the passing-layout validation exception.
                                    rejected = evaluate_layout_checkpoint(
                                        altered, allow_overlap=policy, within=within,
                                        local_scroll=state)
                                    self.assertFalse(rejected["ok"], rejected)
                                    self.assertIn("local_scroll_unverified", rejected["failed"])
                                    outside = "outside:" + selectors[-1]
                                    self.assertIn(outside, rejected["failed"])
                                    self.assertNotIn(outside, rejected["accepted"])
                                    same_frame_mutations.append({"mutation": name, "allow_overlap": policy})
                            self.assertEqual(len(same_frame_mutations), 4)
                        auxiliary_mutations = []
                        if width == 320:
                            # Reuse the native outside event and keep the original receipt.
                            for field in ("occlusions", "shifts", "unmatched"):
                                self.assertIn(field, layout)
                                self.assertIn(field, event)
                                without_global = {k: v for k, v in layout.items() if k != field}
                                without_event = {**layout, "events": [
                                    {k: v for k, v in e.items() if k != field} if e is event else e
                                    for e in layout["events"]]}
                                for policy in (False, True):
                                    for scope, altered in (("global", without_global),
                                                           ("event", without_event)):
                                        with self.assertRaisesRegex(
                                            ValueError, f"inconsistent layout checkpoint {field} evidence"
                                        ):
                                            evaluate_layout_checkpoint(
                                                altered, allow_overlap=policy, within=within,
                                                local_scroll=state)
                                        auxiliary_mutations.append(
                                            {"field": field, "scope": scope, "allow_overlap": policy})
                            self.assertEqual(len(auxiliary_mutations), 12)
                        combined_auxiliary_removal = []
                        if width == 320:
                            fields = ("occlusions", "shifts", "unmatched")
                            # Remove the same nonempty subset from both views.
                            # The native receipt must still reject missing projections.
                            for size in range(1, len(fields) + 1):
                                for removed in combinations(fields, size):
                                    altered = {k: v for k, v in layout.items() if k not in removed}
                                    altered["events"] = [
                                        {k: v for k, v in e.items() if k not in removed}
                                        for e in layout["events"]]
                                    for policy in (False, True):
                                        with self.assertRaisesRegex(
                                            ValueError, f"inconsistent layout checkpoint {removed[0]} evidence"
                                        ):
                                            evaluate_layout_checkpoint(
                                                altered, allow_overlap=policy, within=within,
                                                local_scroll=state)
                                        combined_auxiliary_removal.append(
                                            {"fields": removed, "allow_overlap": policy})
                            self.assertEqual(len(combined_auxiliary_removal), 14)
                        self.assertEqual(json.dumps([layout, state], sort_keys=True), snapshot)
                        hidden_scroll = None
                        if width == 320:
                            with temporary_style(scroll, {"overflow-x": "hidden"}):
                                hidden_scroll = horizontal_scroll_checkpoint(
                                    scroll, require_scroll=True, selectors=selectors)
                                self.assertFalse(hidden_scroll["ok"], hidden_scroll)
                                self.assertIn("not_local_scroller", hidden_scroll["failed"])
                        with temporary_style(first, {"font-size": ".1px"}):
                            tiny = read()
                            self.assertEqual(tiny["status"], "fail", tiny)
                            self.assertIn("font_css_px", tiny["items"][0]["failed"])
                        # Inject an overlap at the far end: the previous mobile
                        # first-pair-only observation could not detect this defect.
                        # Preserve label text and restore exact geometry afterwards.
                        penultimate = text.nth(len(labels) - 2)
                        attrs = {key: penultimate.get_attribute(key) for key in ("x", "y", "transform")}
                        saved = {key: last.get_attribute(key) for key in attrs}
                        def geometry(values):
                            last.evaluate("""(e, attrs) => {
                                        for (const [key, value] of Object.entries(attrs))
                                            if (value === null) e.removeAttribute(key);
                                            else e.setAttribute(key, value);
                                    }""", values)
                        try:
                            geometry(attrs)
                            overlap = layout_checkpoint(page, selectors,
                                                        duration_ms=100, targets=[])
                            verdict = evaluate_layout_checkpoint(overlap)
                            self.assertTrue(verdict["complete"], overlap)
                            self.assertFalse(verdict["ok"], overlap)
                            self.assertIn("overlap:" + ":".join(selectors[-2:]),
                                          verdict["failed"], overlap)
                            self.assertIn(selectors[-2:],
                                          [w["selectors"] for w in overlap["overlaps"]], overlap)
                        finally:
                            geometry(saved)
                        with temporary_style(scroll, {"max-height": "1px", "overflow-y": "hidden"}):
                            clipped = horizontal_scroll_checkpoint(
                                scroll, selectors=selectors)
                            self.assertFalse(clipped["ok"], clipped)
                            self.assertIn("outside_local:" + selectors[0], clipped["failed"])
                            self.assertIn("vertical_clipping", clipped["failed"])
                            self.assertGreater(clipped["vertical_extent"], clipped["height"])
                        restored = read()
                        self.assertEqual(restored["status"], "pass", restored)
                        self.assertEqual([row["label"] for row in restored["items"]], labels)
                        restored_layout, restored_scroll, restored_verdict, _ = observe_layout()
                        self.assertTrue(restored_verdict["ok"], restored_verdict)
                        self.assertEqual(restored_scroll["offset"], state["offset"])
                        # A distinct native block-grid fixture exercises wrapped tspan
                        # groups without losing the existing rotated-label coverage.
                        # Its one real observation is shared by both fault predicates.
                        page.set_content(market.render_document(grouped_source, markdown=md,
                                                                 ascii_artist=aa, theme=theme))
                        page.evaluate("document.fonts.ready")
                        groups = page.locator("main svg text[data-grid-column-label]")
                        group_receipt = observe_svg_text(groups, background_selector="body", **thresholds)
                        self.assertEqual(group_receipt["status"], "pass", group_receipt)
                        self.assertEqual([row["label"] for row in group_receipt["items"]], group_labels)
                        self.assertTrue(all(len(row["lines"]) > 1 for row in group_receipt["items"]),
                                        group_receipt)
                        group = group_receipt["items"][0]
                        original_group = json.dumps(group_receipt, sort_keys=True)
                        missing = dict(group)
                        del missing["background"]
                        group_faults = {}
                        for name, altered in (("missing", missing),
                                              ("translucent", dict(group, background="rgba(0, 0, 0, 0.5)"))):
                            verdict = evaluate_svg_text(altered, **thresholds)
                            group_faults[name] = verdict
                            self.assertEqual(verdict["status"], "unsupported", verdict)
                            self.assertIn("opaque_srgb_background_required", verdict["unsupported"], verdict)
                            self.assertEqual(len(verdict["lines"]), len(group["lines"]))
                            self.assertTrue(all(line["status"] == "pass" for line in verdict["lines"]), verdict)
                        self.assertEqual(json.dumps(group_receipt, sort_keys=True), original_group)
                        cases.append({"theme": theme, "width": width, "scroll": state,
                                      "group_receipt": group_receipt, "group_background_faults": group_faults,
                                      "baseline": baseline, "tiny": tiny, "layout": layout,
                                      "layout_verdict": layout_verdict,
                                      "invalid_scroll_bounds": {"bounds": bounds, "rejected_policies": [False, True]},
                                      "same_frame_mutations": same_frame_mutations,
                                      "auxiliary_mutations": auxiliary_mutations,
                                      "combined_auxiliary_removal": combined_auxiliary_removal,
                                      "overlap": overlap, "clipped": clipped,
                                      "hidden_scroll": hidden_scroll, "restored": restored,
                                      "restored_layout": restored_layout,
                                      "restored_scroll": restored_scroll,
                                      "restored_verdict": restored_verdict})
                    finally:
                        page.close()
        self.assertEqual(len(cases), 4)
        evidence.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_native_math_geometry_and_mutations(self):
        evidence = Path('build/platform/mathml-evidence.json')
        evidence.unlink(missing_ok=True)
        cases = []
        md = _markdown()
        toon_format = _toon()
        formulas = (
            m.math(m.mfrac("x", 2)),
            m.math(m.msub("x", 1)),
            m.math(m.mrow(m.mo("("), m.matrix([[1, 2], [3, 4]]), m.mo(")"))),
            m.math(m.mrow(*(part for _ in range(32) for part in ("x", m.mo("+"))), "z")),
        )
        specs = (
            {"frac": ["x", 2]}, {"sub": ["x", 1]},
            {"row": [{"op": "("}, {"matrix": [[1, 2], [3, 4]]}, {"op": ")"}]},
            {"row": [*(part for _ in range(32) for part in ("x", {"op": "+"})), "z"]},
        )
        self.assertEqual(tuple(m.formula(spec) for spec in specs), formulas)
        beer = '"A" = ε*"c"*"mol/L"*"l"*"cm"'
        source = "\n\n".join([*(md.code_block(toon_format.dumps(
            {"math": spec}), "toon") for spec in specs), md.code_block(beer, "toon")])
        native_source = "\n\n".join([*(md.code_block(formula, "mathml") for formula in formulas),
                                     md.code_block(m.formula_line(beer), "mathml")])
        frac = ["main mfrac > :nth-child(1)", "main mfrac > :nth-child(2)"]
        sub = ["main msub > :nth-child(1)", "main msub > :nth-child(2)"]
        cells = [f"main mtr:nth-child({r}) > mtd:nth-child({c})"
                 for r in (1, 2) for c in (1, 2)]
        for theme in ("github-like", "terminal"):
            sizes = {}
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        document = market.render_document(source, markdown=md,
                                                          toon=toon_format, theme=theme)
                        self.assertEqual(document, market.render_document(
                            native_source, markdown=md, theme=theme))
                        page.set_content(document)
                        page.evaluate("document.fonts.ready")
                        blocks = page.locator("main .ui-math-scroll")
                        self.assertEqual(blocks.count(), 5)
                        self.assertEqual(page.locator("main math").evaluate_all(
                            "(nodes) => nodes.map(n => n.namespaceURI)"),
                            ["http://www.w3.org/1998/Math/MathML"] * 5)
                        # overflow-x:auto also makes a vertical scrollport. The
                        # block must already hold the formula's vertical extent.
                        vertical = blocks.evaluate_all("""nodes => nodes.map(e => ({
                            client: e.clientHeight, scroll: e.scrollHeight,
                            text: e.textContent.replace(/\\s+/g, "").slice(0, 40)
                        }))""")
                        for row in vertical:
                            self.assertLessEqual(row["scroll"], row["client"], row)
                        self.assertEqual([page.locator(s).text_content() for s in cells],
                                         ["1", "2", "3", "4"])
                        # Only leaf/cell boxes: expected parent-child containment is
                        # not mistaken for an overlap. Geometry, not six-point hits.
                        receipt = layout_checkpoint(page, frac + sub + cells,
                                                    duration_ms=100, targets=[])
                        self.assertTrue(receipt["ok"], receipt)
                        a, b = (_box(page, s) for s in frac)
                        self.assertLess(a["y"] + a["height"], b["y"])
                        a, b = (_box(page, s) for s in sub)
                        self.assertGreaterEqual(b["x"], a["x"] + a["width"] - .5)
                        self.assertGreater(b["y"], a["y"])
                        boxes = [_box(page, s) for s in cells]
                        for i, j in ((0, 1), (2, 3)):
                            self.assertGreaterEqual(boxes[j]["x"], boxes[i]["x"] + boxes[i]["width"] - .5)
                            self.assertAlmostEqual(boxes[i]["y"], boxes[j]["y"], delta=.5)
                        for i, j in ((0, 2), (1, 3)):
                            self.assertGreaterEqual(boxes[j]["y"], boxes[i]["y"] + boxes[i]["height"] - .5)
                            self.assertAlmostEqual(boxes[i]["x"], boxes[j]["x"], delta=.5)
                        for i, selectors in enumerate((frac, sub, cells)):
                            outer = blocks.nth(i).bounding_box()
                            for selector in selectors:
                                self.assertTrue(contains_box(outer, _box(page, selector)), selector)
                        fonts = [_font(page, s) for s in frac + sub + cells]
                        self.assertGreaterEqual(min(fonts), 9)
                        self.assertGreaterEqual(_font(page, sub[0]), 12)
                        sizes[width] = fonts

                        long = blocks.nth(3)
                        long.scroll_into_view_if_needed()
                        self.assertEqual(long.get_attribute("tabindex"), "0")
                        terms = long.locator("mi")
                        self.assertEqual(terms.all_text_contents(), ["x"] * 32 + ["z"])
                        term_selectors = [f"math > mrow > mi:nth-of-type({i})"
                                          for i in range(1, 34)]
                        first, last = terms.first, terms.last
                        first_font, last_font = _font_px(first), _font_px(last)
                        self.assertGreaterEqual(first_font, 12)
                        self.assertGreaterEqual(last_font, 12)
                        if width == 320:
                            long.focus()
                            self.assertTrue(long.evaluate("e => document.activeElement === e"))
                        state = horizontal_scroll_checkpoint(
                            long, require_scroll=width == 320, selectors=term_selectors)
                        self.assertTrue(state["ok"], state)
                        self.assertTrue(state["restored"], state)
                        self.assertEqual(state["offset"], 0, state)
                        self.assertEqual(state["moved"], width == 320, state)
                        self.assertTrue(contains_box(state["targets"][0]["wrapper"],
                                                     state["targets"][0]["initial_box"]), state)
                        hidden_scroll = None
                        if width == 320:
                            # Hidden overflow is not a usable scroll region even
                            # when programmatic scrolling might otherwise move it.
                            with temporary_style(long, {"overflow-x": "hidden"}):
                                hidden = horizontal_scroll_checkpoint(
                                    long, require_scroll=True, selectors=term_selectors)
                                self.assertFalse(hidden["ok"], hidden)
                                self.assertIn("not_local_scroller", hidden["failed"])
                                self.assertEqual(hidden["overflow"], "hidden")
                                self.assertLessEqual(hidden["documentWidth"], hidden["viewport"] + 1)
                            scroll_restored = horizontal_scroll_checkpoint(
                                long, require_scroll=True, selectors=term_selectors)
                            self.assertTrue(scroll_restored["ok"], scroll_restored)
                            self.assertEqual(scroll_restored, state)
                            hidden_scroll = {"baseline": state, "mutated": hidden,
                                             "restored": scroll_restored}
                        # Negative font-size and actual overlap, not malformed XML.
                        with temporary_style(first, {"font-size": "4px"}):
                            tiny_font = _font_px(first)
                            self.assertLess(tiny_font, 12)
                        restored_font = _font_px(first)
                        self.assertGreaterEqual(restored_font, 12)
                        self.assertEqual(restored_font, first_font)

                        # Compare the real leaf boxes against the local wrapper,
                        # not just the document viewport or the math root.
                        fraction = blocks.nth(0)
                        fraction.scroll_into_view_if_needed()
                        clip_before = {"wrapper": fraction.bounding_box(),
                                       "leaves": [_box(page, s) for s in frac]}
                        self.assertTrue(all(contains_box(clip_before["wrapper"], box)
                                            for box in clip_before["leaves"]))
                        with temporary_style(fraction, {"max-height": "1px", "overflow-y": "hidden"}):
                            clip_extent = fraction.evaluate("""e => ({
                                        height: e.clientHeight, extent: e.scrollHeight,
                                        overflow: getComputedStyle(e).overflowY
                                    })""")
                            self.assertGreater(clip_extent["extent"], clip_extent["height"])
                            self.assertEqual(clip_extent["overflow"], "hidden")
                            clip_outer = fraction.bounding_box()
                            clip_leaves = [_box(page, s) for s in frac]
                            self.assertFalse(all(contains_box(clip_outer, box) for box in clip_leaves))
                        clip_after = {"wrapper": fraction.bounding_box(),
                                      "leaves": [_box(page, s) for s in frac]}
                        self.assertTrue(all(contains_box(clip_after["wrapper"], box)
                                            for box in clip_after["leaves"]))
                        # Compare relative geometry: a legitimate page scroll must
                        # not be mistaken for failed restoration of the fraction.
                        for dimension in ("width", "height"):
                            self.assertAlmostEqual(clip_before["wrapper"][dimension],
                                                   clip_after["wrapper"][dimension], delta=.5)
                        for before, after in zip(clip_before["leaves"], clip_after["leaves"], strict=True):
                            for dimension in ("width", "height"):
                                self.assertAlmostEqual(before[dimension], after[dimension], delta=.5)
                            for axis in ("x", "y"):
                                self.assertAlmostEqual(before[axis] - clip_before["wrapper"][axis],
                                                       after[axis] - clip_after["wrapper"][axis], delta=.5)

                        baseline = layout_checkpoint(page, frac, duration_ms=100, targets=[])
                        self.assertTrue(baseline["ok"], baseline)
                        a, b = (_box(page, s) for s in frac)
                        transform = f"translate({a['x']-b['x']}px,{a['y']-b['y']}px)"
                        with temporary_style(page.locator(frac[1]), {"transform": transform}):
                            broken = layout_checkpoint(page, frac, duration_ms=100, targets=[])
                            self.assertIn("overlap:" + ":".join(frac), broken["failed"], broken)
                        # Reevaluate the same measured receipts; do not sample the page again.
                        original = json.dumps((baseline, broken), sort_keys=True)
                        self.assertTrue(evaluate_layout_checkpoint(baseline)["ok"])
                        self.assertFalse(evaluate_layout_checkpoint(broken)["ok"])
                        missing = dict(baseline, final_boxes=baseline["final_boxes"][:-1])
                        with self.assertRaises(ValueError):
                            evaluate_layout_checkpoint(missing, allow_overlap=True)
                        inconsistent = dict(broken, overlaps=[])
                        with self.assertRaises(ValueError):
                            evaluate_layout_checkpoint(inconsistent, allow_overlap=True)
                        zero_width = json.loads(json.dumps(broken))
                        for event in zero_width["events"]:
                            for witness in event["overlaps"]:
                                witness["width"] = 0
                        zero_width["overlaps"] = [
                            witness for event in zero_width["events"] for witness in event["overlaps"]
                        ]
                        self.assertTrue(zero_width["overlaps"], broken)
                        relaxed_invalid = evaluate_layout_checkpoint(zero_width, allow_overlap=True)
                        self.assertFalse(relaxed_invalid["ok"], relaxed_invalid)
                        self.assertIn("overlap:" + ":".join(frac), relaxed_invalid["failed"])
                        self.assertEqual(json.dumps((baseline, broken), sort_keys=True), original)
                        restored = layout_checkpoint(page, frac, duration_ms=100, targets=[],
                                                     reference=baseline["boxes"])
                        self.assertTrue(restored["ok"], restored)
                        cases.append({
                            "theme": theme, "width": width,
                            "font_css_px": fonts, "scroll": state,
                            "long_formula_font_css_px": {"first": first_font, "last": last_font,
                                                         "mutated": tiny_font, "restored": restored_font},
                            "hidden_scroll": hidden_scroll,
                            "vertical_clipping": {
                                "baseline": clip_before,
                                "mutated": {"scroll": clip_extent, "wrapper": clip_outer,
                                            "leaves": clip_leaves},
                                "restored": clip_after,
                            },
                            "layout": receipt, "fraction_baseline": baseline,
                            "fraction_overlap": broken, "fraction_restored": restored,
                            "receipt_mutations": {
                                "missing_final_box": "rejected",
                                "inconsistent_overlap_list": "rejected",
                                "zero_width_overlap": relaxed_invalid,
                            },
                            "detected": ["tiny-font", "vertical-clipping", "fraction-overlap"]
                            + (["hidden-horizontal-scroll"] if width == 320 else []),
                        })
                    finally:
                        page.close()
            self.assertEqual(sizes[320], sizes[1280], theme)
        self.assertEqual([(case['theme'], case['width']) for case in cases],
                         [(theme, width) for theme in ('github-like', 'terminal')
                          for width in (320, 1280)])
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + '\n',
                            encoding='utf-8')

    def test_montage_places_owner_figures_on_one_grid_and_packets_stay_on_scaled_edges(self):
        """🗂 Several blocks on one native CSS grid: shrunken DRAgoWing images keep their scroll-strip packets on the nodes."""
        md = _markdown()
        toon_format = _toon()
        import re
        dw = _dragowing()
        graph = dict(nodes=["a", "sw", "b"], edges=[["a", "sw"], ["sw", "b"]],
                     positions={"a": [0, 0], "sw": [2, 0], "b": [4, 0]}, directed=True, title="ARP")
        steps = [{"from": "a", "to": "sw", "text": "誰？"}, {"from": "sw", "to": "b", "text": "届ける"}]
        svg = dw.figure_svg(dw.graph_figure(**graph)).decode()
        svg_width = float(re.search(r'<svg[^>]* width="([^"]+)"', svg).group(1))
        centers = [(float(x), float(y)) for x, y in re.findall(r'<circle cx="([^"]+)" cy="([^"]+)"', svg)[:3]]
        montage = {"title": "ネットワークの動き", "columns": 3, "items": [
            {"tag": "L2", "graph": {**graph, "steps": steps},
             "caption": {"runs": [{"text": "問い合わせは "}, {"text": "全員へ", "tone": "yellow"}]}},
            {"tag": "L3", "graph": {**graph, "title": "DHCP"}},
            {"math": {"frac": ["x", 2]}},
        ]}
        source = md.code_block(toon_format.dumps({"montage": montage}), "toon")
        evidence = Path("build/platform/montage-evidence.json")
        evidence.unlink(missing_ok=True)
        evidence.parent.mkdir(parents=True, exist_ok=True)
        cases = []
        for theme in themelib.PARTS_THEMES:
            for width, columns in ((1280, 3), (320, 1)):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    try:
                        page.set_content(market.render_document(source, markdown=md, toon=toon_format,
                                                                dragowing=dw, theme=theme))
                        page.evaluate("document.fonts.ready")
                        self.assertEqual(page.locator("body").get_attribute("data-ui-theme"), theme)
                        seen = page.evaluate("""() => {
                                  const cards = [...document.querySelectorAll('.ui-montage-grid > .ui-card')];
                                  const img = cards[0].querySelector('.dragowing-figure svg[role=img][aria-label]').getBoundingClientRect();
                                  return {tops: cards.map(c => Math.round(c.getBoundingClientRect().top)),
                                          lefts: cards.map(c => Math.round(c.getBoundingClientRect().left)),
                                          card: cards[0].getBoundingClientRect().width, img: img.width,
                                          tags: [...document.querySelectorAll('.ui-montage .ui-tag')].map(t => t.textContent),
                                          page: document.documentElement.scrollWidth, view: innerWidth}}""")
                        self.assertEqual(seen["tags"], ["L2", "L3"])
                        self.assertLessEqual(seen["page"], seen["view"] + 1, seen)
                        self.assertGreater(seen["img"], 0, seen)
                        self.assertLessEqual(seen["img"], seen["card"] + .5, seen)
                        row = sum(top == seen["tops"][0] for top in seen["tops"])
                        self.assertEqual(row, columns, seen)
                        if columns == 1:
                            self.assertEqual(len(set(seen["lefts"])), 1, seen)
                        scale = seen["img"] / svg_width
                        packet_selector = ".ui-montage .dw-packet"
                        plot_selector = ".ui-montage-grid > .ui-card:first-child .dw-plot"
                        packet = page.locator(packet_selector)
                        plot = page.locator(plot_selector)
                        self.assertEqual(packet.count(), 1)
                        receipts = []

                        def faults(node, label):
                            """Use BTK for geometry/visibility; retain the graph's node and opacity contract."""
                            receipt = layout_checkpoint(
                                page, [plot_selector, packet_selector], targets=[], duration_ms=64)
                            verdict = evaluate_layout_checkpoint(
                                receipt, allow_overlap=[(plot_selector, packet_selector)])
                            bad = list(verdict["failed"])
                            opacity = None
                            if verdict["ok"]:
                                cx, cy = centers[node]
                                for plot_box, box in (receipt["boxes"], receipt["final_boxes"]):
                                    if not contains_box(plot_box, box, tolerance=1):
                                        if "outside plot" not in bad:
                                            bad.append("outside plot")
                                    if (abs(box["x"] + box["width"] / 2 - plot_box["x"] - cx * scale) > 1.5
                                            or abs(box["y"] + box["height"] / 2 - plot_box["y"] - cy * scale) > 1.5):
                                        if "off node" not in bad:
                                            bad.append("off node")
                                # Full opacity at a selected node is a graph-specific requirement,
                                # beyond the canonical generic visibility (nonzero opacity) check.
                                opacity = packet.evaluate("(e) => +getComputedStyle(e).opacity")
                                if not opacity > .99:
                                    bad.append("opacity")
                            receipts.append(dict(label=label, node=node, layout=receipt,
                                                 verdict=verdict, opacity=opacity, faults=bad))
                            return bad

                        for step, node in ((1, 1), (2, 2)):
                            page.evaluate("n => { const s = document.querySelector('.ui-montage .dw-read');"
                                          " s.scrollLeft = n * s.clientWidth }", step)
                            page.wait_for_timeout(200)
                            self.assertEqual(faults(node, f"step-{step}"), [], (theme, width, step))
                        # A packet can remain on its node while an ancestor makes it invisible.
                        for label, locator, properties in (
                                ("hidden-packet", packet, {"visibility": "hidden"}),
                                ("collapsed-packet", packet, {"transform": "scale(0)"}),
                                ("transparent-plot", plot, {"opacity": "0"})):
                            with temporary_style(locator, properties):
                                self.assertIn("invisible:" + packet_selector, faults(2, label))
                            self.assertEqual(faults(2, label + "-restored"), [])
                        cases.append(dict(seen, theme=theme, width=width, scale=scale,
                                          packet_checks=receipts))
                        page.screenshot(path=str(evidence.with_name(f"montage-{theme}-{width}.png")),
                                        full_page=True)
                    finally:
                        page.close()
        evidence.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


    def test_round_face_header_preference_is_local_and_validated(self):
        from pswlib.chrome import add_site_chrome
        from pswlib.round_face import round_face_editor_html, round_face_kaomoji
        from ironlib.json_structure import dump_toon, parse_toon

        scope, origin = "test-face", "http://face.test"
        slot = "pswb-header-face:" + scope
        site = {"home": "/home", "favicon": "/favicon.svg", "face_preference": scope}

        def convert(op, value):
            try:
                return {"value": dump_toon(value) if op == "dump" else parse_toon(value)}
            except ValueError as exc:
                return {"error": str(exc)}

        for width in (320, 390, 1280):
            for theme in ("github-like", "terminal"):
                with self.subTest(width=width, theme=theme):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    errors, unexpected = [], []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    try:
                        page.expose_function("convertFaceToon", convert)
                        page.add_init_script("""try{localStorage.setItem('pswb-face', '{"head":"#7c3aed"}');localStorage.setItem('pswb-face-style','solid')}catch{}
                        document.addEventListener('ui-toon', event => {
                          event.preventDefault();
                          const {op,input,resolve,reject}=event.detail;
                          const convert = () => window.convertFaceToon(op,input).then(result =>
                            'error' in result ? reject(Error(result.error)) : resolve(result.value),reject);
                          if (window.deferFaceParse && op === 'parse') window.releaseFaceParse = convert;
                          else convert();
                        })""")
                        shell = (f'<html lang="ja"><head><meta charset="utf-8"><title>丸顔編集工房</title><meta name="description" content="丸顔編集工房の説明です。"><link rel="icon" href="/favicon.svg"></head><body data-ui-theme="{theme}">'
                                 + round_face_editor_html(preference_scope=scope) + '</body></html>')
                        html = add_site_chrome(shell, [{"label":"🏠 ホーム", "href":"/home"}], site=site)

                        def reply(route):
                            if route.request.url in (origin + "/", origin + "/home"):
                                route.fulfill(content_type="text/html; charset=utf-8", body=html)
                            elif route.request.url == origin + "/favicon.svg":
                                route.fulfill(content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>')
                            else:
                                unexpected.append(route.request.url)
                                route.abort()

                        page.route("**/*", reply)
                        page.goto(origin + "/")
                        home = page.locator("a.ui-world-home")
                        icon = home.locator("img.ui-world-favicon")
                        face = home.locator("svg[data-header-face]")
                        expect(page.locator('.ui-chrome .ui-gaze, .ui-chrome [data-chrome-face], .ui-chrome [data-chrome-face-style]')).to_have_count(0)
                        self.assertFalse(page.evaluate("document.documentElement.hasAttribute('data-ui-face-style')"))
                        expect(home).to_have_count(1)
                        self.assertTrue(home.evaluate("e=>e.parentElement.classList.contains('ui-chrome')"))
                        self.assertTrue(home.evaluate("e=>e.getBoundingClientRect().left < e.parentElement.querySelector('.ui-world-tools').getBoundingClientRect().left"))
                        expect(home).to_have_attribute("href", "/home")
                        expect(home).to_have_attribute("aria-label", "ホーム")
                        expect(icon).to_be_visible()
                        expect(face).to_be_hidden()
                        self.assertEqual(round(icon.bounding_box()["width"]), 32)
                        toon, copy = page.locator("[data-face-toon]"), page.locator("[data-face-copy]")
                        notice = page.locator("[data-face-error]")
                        label = page.locator('[data-face-edit="label"]')
                        label.fill("非公開ラベル")
                        expect(copy).to_be_enabled()
                        expect(face).to_be_hidden()
                        style = page.locator('[data-face-edit="style"]')
                        preview = page.locator("[data-face-preview] svg")
                        style.select_option("solid")
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(face.locator(".ui-face-shine")).to_be_visible()
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        self.assertEqual(page.evaluate("(slot)=>JSON.parse(localStorage.getItem(slot))", slot),
                                         {"blocks": [{"type": "face", "style": "solid"}]})
                        # Context changes what is visible, never the scoped appearance or its home link.
                        glyph = home.locator('[data-header-glyph]')
                        def context(value, sent_scope=scope):
                            page.evaluate("([scope,glyph])=>document.dispatchEvent(new CustomEvent('ui-header-face-context',{detail:{scope,glyph}}))", [sent_scope,value])
                        for symbol in ("🧊", "📍", "🎵", "⚛️"):
                            context(symbol)
                            expect(glyph).to_have_text(symbol)
                            expect(glyph).to_be_visible()
                            expect(face).to_be_hidden()
                            expect(icon).to_be_hidden()
                            expect(home).to_have_attribute("href", "/home")
                            self.assertEqual(page.evaluate("(slot)=>JSON.parse(localStorage.getItem(slot))", slot), {"blocks":[{"type":"face","style":"solid"}]})
                        context("<script>")
                        context("🧩", "other-scope")
                        expect(glyph).to_have_text("⚛️")
                        context(None)
                        expect(glyph).to_be_hidden()
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        self.assertNotEqual(face.locator(".ui-face-head").evaluate("n=>getComputedStyle(n).fill"),
                                            face.locator(".ui-face-light > :first-child").evaluate("n=>getComputedStyle(n).fill"))
                        self.assertEqual((round(face.bounding_box()["width"]), round(face.bounding_box()["height"])), (40, 40))
                        page.reload()
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(style).to_have_value("solid")
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        page.locator("[data-face-preference-reset]").click()
                        expect(icon).to_be_visible()
                        expect(face).to_be_hidden()
                        self.assertIsNone(page.evaluate("(slot)=>localStorage.getItem(slot)", slot))
                        self.assertEqual(page.evaluate("localStorage.getItem('pswb-face')"), '{"head":"#7c3aed"}')
                        self.assertEqual(page.evaluate("localStorage.getItem('pswb-face-style')"), 'solid')
                        # Explicit TOON re-entry of the same exact appearance after reset must republish.
                        snippet = ("blocks[1]{type,expression,eyes,mouth,cheeks,shape,style}:\n"
                                   "  face,sleepy,x,wavy,round,square,solid")
                        chosen = {"type": "face", "expression": "sleepy", "eyes": "x", "mouth": "wavy",
                                  "cheeks": "round", "shape": "square", "style": "solid"}
                        toon.fill(snippet)
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        self.assertEqual(page.evaluate("(slot)=>JSON.parse(localStorage.getItem(slot))", slot),
                                         {"blocks": [chosen]})
                        page.reload()
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(page.locator('[data-face-edit="shape"]')).to_have_value("square")
                        expect(copy).to_be_enabled()
                        page.locator("[data-face-preference-reset]").click()
                        expect(icon).to_be_visible()
                        # No header reappearance from unchanged controls or manuscript-only changes.
                        size = page.locator('[data-face-edit="size"]')
                        label.fill("private manuscript")
                        expect(copy).to_be_enabled()
                        size.fill("128")
                        expect(copy).to_be_enabled()
                        expect(face).to_be_hidden()
                        toon.fill(dump_toon({"blocks": [{**chosen, "label": "other private manuscript", "size": 128}]}))
                        expect(copy).to_be_enabled()
                        expect(face).to_be_hidden()
                        self.assertIsNone(page.evaluate("(slot)=>localStorage.getItem(slot)", slot))
                        label.fill("")
                        expect(copy).to_be_enabled()
                        size.fill("")
                        expect(copy).to_be_enabled()
                        expect(face).to_be_hidden()
                        # Reset while parsing must still win over the outstanding input.
                        page.evaluate("window.deferFaceParse = true")
                        toon.fill(snippet)
                        page.wait_for_function("typeof window.releaseFaceParse === 'function'")
                        page.locator("[data-face-preference-reset]").click()
                        page.evaluate("window.deferFaceParse = false; window.releaseFaceParse()")
                        expect(copy).to_be_enabled()
                        expect(face).to_be_hidden()
                        self.assertIsNone(page.evaluate("(slot)=>localStorage.getItem(slot)", slot))
                        # Genuine repaste (input event), not an unchanged-control event.
                        toon.fill("")
                        expect(notice).to_contain_text("TOONを読めません")
                        toon.fill(snippet)
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(copy).to_be_enabled()
                        expect(icon).to_be_hidden()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        self.assertEqual(page.evaluate("(slot)=>JSON.parse(localStorage.getItem(slot))", slot),
                                         {"blocks": [chosen]})
                        page.evaluate("window.facePublishes = 0; document.addEventListener('ui-header-face', () => window.facePublishes++)")
                        toon.dispatch_event("input")
                        expect(copy).to_be_enabled()
                        self.assertEqual(page.evaluate("window.facePublishes"), 0)
                        toon.fill("not_a_face: true")
                        expect(notice).to_contain_text("TOONを読めません")
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        home.click()
                        expect(page).to_have_url(origin + "/home")
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(copy).to_be_enabled()
                        self.assertEqual(parse_toon(toon.input_value()), {"blocks": [chosen]})
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        # Even a different appearance completed after reset cannot be published by a later label edit.
                        page.evaluate("window.deferFaceParse = true; window.releaseFaceParse = undefined")
                        toon.fill(snippet.replace("sleepy", "happy"))
                        page.wait_for_function("typeof window.releaseFaceParse === 'function'")
                        page.locator("[data-face-preference-reset]").click()
                        page.evaluate("window.deferFaceParse = false; window.releaseFaceParse()")
                        expect(copy).to_be_enabled()
                        expect(page.locator('[data-face-edit="expression"]')).to_have_value("happy")
                        expect(icon).to_be_visible()
                        label.fill("only manuscript")
                        expect(copy).to_be_enabled()
                        expect(face).to_be_hidden()
                        self.assertIsNone(page.evaluate("(slot)=>localStorage.getItem(slot)", slot))
                        expected = {"type": "face", "expression": "wink", "shape": "blob",
                                    "wear": ["glasses"], "colors": {"head": "#1565c0"}}
                        toon.fill(dump_toon({"blocks": [{**expected, "label": "非公開ラベル", "size": 128}]}))
                        expect(face.locator('[fill="#1565c0"]')).to_be_visible()
                        expect(icon).to_be_hidden()
                        expect(copy).to_be_enabled()
                        self.assertEqual(round(face.bounding_box()["width"]), 40)
                        self.assertEqual(round(face.bounding_box()["height"]), 40)
                        self.assertEqual(face.inner_html(), page.locator("[data-face-preview] svg").inner_html())
                        self.assertEqual(page.evaluate("(slot) => JSON.parse(localStorage.getItem(slot))", slot),
                                         {"blocks": [expected]})
                        color = page.locator('[data-face-color="head"]')
                        color.fill("#aabbcc")
                        expect(face.locator('[fill="#aabbcc"]')).to_be_visible()
                        color.fill("#1565c0")
                        expect(face.locator('[fill="#1565c0"]')).to_be_visible()
                        expect(copy).to_be_enabled()
                        before = face.inner_html()
                        style.select_option("solid")
                        expect(face.locator(".ui-face-shadow")).to_be_visible()
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        self.assertEqual(parse_toon(toon.input_value())["blocks"][0]["style"], "solid")
                        self.assertEqual(page.evaluate("(slot)=>JSON.parse(localStorage.getItem(slot))", slot),
                                         {"blocks": [{**expected, "style": "solid"}]})
                        style.select_option("flat")
                        expect(face.locator(".ui-face-shadow")).to_have_count(0)
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), before)
                        style.select_option("kaomoji")  # Existing Python canonical shape restriction.
                        expect(notice).to_contain_text("kaomoji")
                        expect(copy).to_be_disabled()
                        self.assertEqual(face.inner_html(), before)
                        self.assertEqual(page.evaluate("(slot)=>JSON.parse(localStorage.getItem(slot))", slot),
                                         {"blocks": [expected]})
                        page.locator('[data-face-edit="shape"]').select_option("round")
                        glyphs = face.locator(".ui-face-kaomoji")
                        expect(glyphs).to_have_text(round_face_kaomoji(expression="wink", wear=["glasses"]))
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        self.assertEqual((round(face.bounding_box()["width"]), round(face.bounding_box()["height"])), (40, 40))
                        page.reload()
                        expect(glyphs).to_have_text(round_face_kaomoji(expression="wink", wear=["glasses"]))
                        expect(style).to_have_value("kaomoji")
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), preview.inner_html())
                        # A kaomoji cannot paint cheeks in the static face model either.
                        kaomoji_before = face.inner_html()
                        page.locator('[data-face-color="cheeks"]').fill("#abcdef")
                        expect(notice).to_contain_text("kaomoji")
                        expect(copy).to_be_disabled()
                        self.assertEqual(face.inner_html(), kaomoji_before)
                        toon.fill(dump_toon({"blocks": [{**expected, "label": "非公開ラベル", "size": 128}]}))
                        expect(face.locator('[fill="#1565c0"]')).to_be_visible()
                        expect(copy).to_be_enabled()
                        self.assertEqual(face.inner_html(), before)
                        toon.fill(dump_toon({"blocks": [{"type": "face", "colors": {"head": '"><script>'}}]}))
                        expect(notice).to_contain_text("TOONを読めません")
                        self.assertEqual(face.inner_html(), before)
                        # The same validator protects direct events and stored JSON, not just the editor.
                        for value in ({"type": "face", "wear": ["unknown"]},
                                      {"type": "face", "label": "private"},
                                      {"type": "face", "colors": {"head": "red"}}):
                            page.evaluate("""([scope,block])=>document.dispatchEvent(new CustomEvent('ui-header-face',
                              {detail:{scope,data:{blocks:[block]}}}))""", [scope, value])
                            self.assertEqual(face.inner_html(), before)
                        page.evaluate("""() => document.dispatchEvent(new CustomEvent('ui-header-face',
                          {detail:{scope:'other-scope',data:null}}))""")
                        self.assertEqual(face.inner_html(), before)
                        page.reload()
                        expect(face.locator('[fill="#1565c0"]')).to_be_visible()
                        expect(label).to_have_value("")
                        expect(page.locator('[data-face-color="head"]')).to_have_value("#1565c0")
                        expect(copy).to_be_enabled()
                        self.assertEqual(parse_toon(toon.input_value()), {"blocks": [expected]})
                        home.click()
                        expect(page).to_have_url(origin + "/home")
                        expect(face.locator('[fill="#1565c0"]')).to_be_visible()
                        page.locator("[data-face-preference-reset]").click()
                        expect(icon).to_be_visible()
                        expect(face).to_be_hidden()
                        self.assertIsNone(page.evaluate("(slot)=>localStorage.getItem(slot)", slot))
                        page.evaluate("(slot)=>localStorage.setItem(slot, '{bad')", slot)
                        page.reload()
                        expect(icon).to_be_visible()
                        expect(face).to_be_hidden()
                        page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
                        page.reload()
                        expect(icon).to_be_visible()
                        page.locator('[data-face-color="head"]').fill("#aabbcc")
                        expect(face.locator('[fill="#aabbcc"]')).to_be_visible()
                        page.locator("[data-face-preference-reset]").click()
                        expect(icon).to_be_visible()
                        expect(face).to_be_hidden()
                        self.assertEqual((errors, unexpected), ([], []))
                    finally:
                        page.close()

    def test_round_face_editor_uses_strict_toon_host(self):
        from pswlib.round_face import round_face_editor_html, round_face_parts, round_face_toon
        from ironlib.json_structure import dump_toon, parse_toon

        # Exercise the actual DOM listeners using the existing BTK browser.
        # The test host claims the same event as Portfolio and calls the real
        # pinned Ironmate codec, without a second parser or a network request.
        def convert(op, value):
            try:
                return {"value": dump_toon(value) if op == "dump" else parse_toon(value)}
            except ValueError as exc:
                return {"error": str(exc)}

        good = dump_toon({"blocks": [{"type": "face", "label": "true", "wear": ["glasses"]}]})
        bad = (
            "blocks[1]:\n  - type: face\n    wear[2]: glasses\n",
            "blocks[1]:\n  - type: face\n    label: a\n    label: b\n",
            "type: face\n",
            dump_toon({"blocks": [{"type": "face", "wear": ["unknown"]}]}),
        )
        for width in (320, 1280):
            for theme in ("light", "dark"):
                with self.subTest(width=width, theme=theme):
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    try:
                        page.set_content(f'<body data-ui-theme="{theme}">{round_face_editor_html()}</body>')
                        toon = page.locator("[data-face-toon]")
                        label = page.locator('[data-face-edit="label"]')
                        copy = page.locator("[data-face-copy]")
                        notice = page.locator("[data-face-error]")
                        # No host is an explicit failure, not successful parsing.
                        toon.fill(good)
                        expect(notice).to_contain_text("TOON host unavailable")
                        expect(copy).to_be_disabled()
                        expect(label).to_have_value("")
                        page.expose_function("convertFaceToon", convert)
                        page.evaluate("""() => {
                          document.addEventListener('ui-toon', event => {
                            event.preventDefault();
                            const {op, input, resolve, reject} = event.detail;
                            window.convertFaceToon(op, input).then(result =>
                              'error' in result ? reject(Error(result.error)) : resolve(result.value), reject);
                          });
                        }""")
                        toon.fill(" ")
                        toon.fill(good)
                        expect(label).to_have_value("true")
                        expect(copy).to_be_enabled()
                        expect(page.locator('[data-face-wear="glasses"]')).to_be_checked()
                        preview = page.locator("[data-face-preview] svg").inner_html()
                        for text in bad:
                            toon.fill(text)
                            expect(notice).to_contain_text("TOONを読めません")
                            expect(copy).to_be_disabled()
                            expect(label).to_have_value("true")
                            expect(page.locator('[data-face-wear="glasses"]')).to_be_checked()
                            self.assertEqual(page.locator("[data-face-preview] svg").inner_html(), preview)
                        toon.fill(good)
                        expect(copy).to_be_enabled()
                        expect(notice).to_have_text("")
                        label.fill('引用 "A", B: C')
                        expect(copy).to_be_enabled()
                        self.assertEqual(parse_toon(toon.input_value())["blocks"][0]["label"], '引用 "A", B: C')
                        # Checkbox order and normalized color inputs must not rewrite an
                        # accepted TOON record when only the label is edited.
                        defaults = {part["id"]: part["default"] for part in round_face_parts()}
                        # Use actual editor checkbox IDs in reverse DOM order.
                        # The Python drawing also accepts placement suffixes, but this
                        # editor currently cannot represent them.
                        ordered = {"type": "face", "expression": "wink", "size": 128,
                                   "wear": ["hat", "glasses"],
                                   "colors": {"head": defaults["head"], "eyes": "#ABCDEF"}}
                        toon.fill(dump_toon({"blocks": [ordered]}))
                        expect(label).to_have_value("")
                        expect(copy).to_be_enabled()
                        before = page.locator("[data-face-preview] svg").inner_html()
                        label.fill("順序と色")
                        expect(copy).to_be_enabled()
                        self.assertEqual(parse_toon(toon.input_value())["blocks"][0],
                                         {**ordered, "label": "順序と色"})
                        # Compare actual editor bytes with the Python writer, not only parsed equality.
                        self.assertEqual(toon.input_value(), round_face_toon(
                            expression="wink", size=128, label="順序と色",
                            wear=ordered["wear"], colors=ordered["colors"]))
                        self.assertEqual(page.locator("[data-face-preview] svg").inner_html(), before)
                        # A valid Python drawing with an unrepresentable placement must
                        # be refused, not silently mapped to the editor's right-side hat.
                        toon.fill(dump_toon({"blocks": [{**ordered, "wear": ["hat-left", "glasses"]}]}))
                        expect(notice).to_contain_text("TOONを読めません: wear")
                        expect(copy).to_be_disabled()
                        expect(label).to_have_value("順序と色")
                        expect(page.locator('[data-face-wear="hat"]')).to_be_checked()
                        self.assertEqual(page.locator("[data-face-preview] svg").inner_html(), before)
                        toon.fill(dump_toon({"blocks": [{**ordered, "label": "順序と色"}]}))
                        expect(copy).to_be_enabled()
                        expect(notice).to_have_text("")
                        self.assertFalse(errors, errors)
                    finally:
                        page.close()

    def test_round_face_accepted_appearance_uses_common_history_without_private_fields(self):
        from pswlib.chrome import add_site_chrome
        from pswlib.round_face import round_face_editor_html, round_face_parts
        from ironlib.json_structure import dump_toon, parse_toon

        scope, origin = "test-face-history", "http://face-history.test"
        slot = "pswb-header-face:" + scope
        site = {"home": "/home", "favicon": "/favicon.svg", "face_preference": scope}

        def convert(op, value):
            try:
                return {"value": dump_toon(value) if op == "dump" else parse_toon(value)}
            except ValueError as exc:
                return {"error": str(exc)}

        init = """window.headerAppearances=[];window.faceCopies=[];
          try{localStorage.setItem('pswb-clip',JSON.stringify(['legacy fixture']))}catch{}
          Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>faceCopies.push(text)}});
          document.addEventListener('ui-header-face',e=>headerAppearances.push(e.detail.data));
          document.addEventListener('ui-toon',event=>{
            event.preventDefault();const {op,input,resolve,reject}=event.detail;
            const convert=()=>window.convertFaceToon(op,input).then(r=>'error' in r?reject(Error(r.error)):resolve(r.value),reject);
            if(window.deferOneDump&&op==='dump'){window.deferOneDump=false;window.releaseDump=convert;}else convert();
          });"""
        for width in (320, 390, 1280):
            for theme in ("github-like", "terminal"):
                with self.subTest(width=width, theme=theme):
                    page = browser.new_page(viewport={"width":width,"height":900},has_touch=width<=390)
                    errors, unexpected = [], []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    try:
                        page.expose_function("convertFaceToon",convert)
                        page.add_init_script(init)
                        shell = (f'<html lang="ja"><head><meta charset="utf-8"><title>顔</title><meta name="description" content="顔"><link rel="icon" href="/favicon.svg"></head>'
                                 f'<body data-ui-theme="{theme}"><main><section id="face-view" data-ui-view>'
                                 + round_face_editor_html(preference_scope=scope,appearance_history=True)
                                 + '</section><section id="other" data-ui-view hidden>other</section></main>'
                                   '<script>window.showFace=n=>{document.dispatchEvent(new CustomEvent("ui-view-loading",{detail:{name:n}}));'
                                   'for(const el of document.querySelectorAll("main>section"))el.hidden=el.id!==n;'
                                   'document.dispatchEvent(new CustomEvent("ui-chrome-view",{detail:{name:n,root:document.getElementById(n)}}));};</script></body></html>')
                        html=add_site_chrome(shell,[{"label":"Home","href":"/home"}],site=site)
                        def reply(route):
                            if route.request.url==origin+"/":
                                route.fulfill(content_type="text/html; charset=utf-8",body=html)
                            elif route.request.url==origin+"/favicon.svg":
                                route.fulfill(content_type="image/svg+xml",body='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>')
                            else:
                                unexpected.append(route.request.url);route.abort()
                        page.route("**/*",reply);page.goto(origin+"/")
                        page.wait_for_selector(".ui-chrome[data-js]")
                        page.evaluate("showFace('face-view')")
                        menu=page.locator('[data-menu="more"]')
                        control=lambda action:menu.locator(f'[data-chrome-history-act="{action}"]')
                        native=lambda action:page.locator(f'[data-face-history] [data-chrome-history="{action}"]')
                        field=lambda key:page.locator(f'[data-face-edit="{key}"]')
                        toon,copy=page.locator("[data-face-toon]"),page.locator("[data-face-copy]")
                        def show_menu():
                            if not menu.evaluate("e=>e.open"):menu.locator("summary").click()
                        def action(key):
                            show_menu();expect(control(key)).to_be_enabled()
                            control(key).click()
                        def record():
                            expect(copy).to_be_enabled()
                            return parse_toon(toon.input_value())["blocks"][0]
                        def change(key,value):
                            field(key).select_option(value);expect(copy).to_be_enabled()
                        expect(native("undo")).to_be_hidden()
                        show_menu();expect(control("undo")).to_be_disabled()
                        change("expression","wink")
                        action("hold")
                        change("style","solid");change("shape","blob")
                        field("label").fill("private fixture only");expect(copy).to_be_enabled()
                        field("size").fill("128");d=record()
                        self.assertEqual((d["expression"],d["style"],d["shape"],d["label"],d["size"]),
                                         ("wink","solid","blob","private fixture only",128))
                        action("undo-2")
                        b=record();self.assertEqual(b,{"type":"face","expression":"wink","size":128,"label":"private fixture only"})
                        action("redo-2");self.assertEqual(record(),d)
                        action("restore");self.assertEqual(record(),b)
                        action("undo");self.assertEqual(record(),d)
                        action("redo");self.assertEqual(record(),b)
                        color=next(part["default"] for part in round_face_parts() if part["id"]=="head")
                        ordered={**b,"wear":["hat","glasses"],"colors":{"head":color,"eyes":"#ABCDEF"}}
                        toon.fill(dump_toon({"blocks":[ordered]}));self.assertEqual(record(),ordered)
                        change("expression","happy");action("undo");self.assertEqual(record(),ordered)
                        toon.fill("type: face")
                        expect(copy).to_be_disabled();show_menu();expect(control("undo")).to_be_disabled()
                        toon.fill(dump_toon({"blocks":[ordered]}));self.assertEqual(record(),ordered)
                        change("expression","smile")
                        page.evaluate("window.deferOneDump=true")
                        action("undo");expect(copy).to_be_disabled()
                        page.wait_for_function("typeof window.releaseDump==='function'")
                        change("expression","wink");fresh=record()
                        page.evaluate("releaseDump()");page.wait_for_function("document.querySelector('[data-face-copy]').disabled===false")
                        self.assertEqual(record(),fresh)
                        page.evaluate("window.deferOneDump=true;window.releaseDump=null")
                        action("undo");page.wait_for_function("typeof window.releaseDump==='function'")
                        page.evaluate("showFace('other');releaseDump();showFace('face-view')")
                        expect(copy).to_be_enabled();self.assertEqual(record(),fresh)
                        show_menu();expect(control("undo")).to_be_disabled();expect(control("restore")).to_be_disabled()
                        change("expression","smile");action("hold")
                        page.locator("#face-view").evaluate("e=>e.setAttribute('data-chrome-private','')")
                        expect(control("hold")).to_be_disabled();expect(control("restore")).to_be_disabled()
                        page.locator("#face-view").evaluate("e=>e.removeAttribute('data-chrome-private')")
                        expect(control("hold")).to_be_enabled();expect(control("undo")).to_be_disabled();expect(control("restore")).to_be_disabled()
                        saved=page.evaluate("key=>JSON.parse(localStorage.getItem(key))",slot)
                        self.assertIsNotNone(saved)
                        self.assertTrue(all("label" not in d["blocks"][0] and "size" not in d["blocks"][0]
                                            for d in page.evaluate("headerAppearances") if d))
                        self.assertNotIn("private fixture only",page.evaluate("JSON.stringify(localStorage)"))
                        self.assertEqual(page.evaluate("JSON.parse(localStorage.getItem('pswb-clip'))"),["legacy fixture"])
                        self.assertEqual(page.evaluate("faceCopies"),[])
                        page.locator("[data-face-copy]").click()
                        self.assertEqual(page.evaluate("faceCopies"),[toon.input_value()])
                        self.assertEqual(page.evaluate("JSON.parse(localStorage.getItem('pswb-clip'))"),["legacy fixture"])
                        self.assertFalse(errors or unexpected,(errors,unexpected))
                    finally:
                        page.close()

    def test_two_layouts_touch_keyboard_and_spell_round_trip(self):
        evidence = Path("build/platform/interactive-preview-evidence.json")
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.unlink(missing_ok=True)
        cases = []
        md = _markdown()
        toon_format = _toon()
        dragowing = _dragowing()
        spec = toon_format.loads((Path(__file__).resolve().parents[1] /
                                  "fixtures/interactive_preview.toon").read_text(encoding="utf-8"), strict=True)
        source = "\n\n".join(md.code_block(toon_format.dumps(
            {"preview": dict(spec, layout=layout)}), "toon") for layout in ("handheld", "standard"))
        for theme in themelib.THEMES:
            for width in (320, 1280):
                with self.subTest(theme=theme, width=width):
                    page = browser.new_page(viewport={"width": width, "height": 900},
                                            has_touch=width == 320)
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    try:
                        page.set_content(market.render_document(source, markdown=md, theme=theme,
                                             dragowing=dragowing, toon=toon_format))
                        first, second = (page.locator(".ui-preview").nth(i) for i in range(2))

                        def current(root):
                            return root.locator("[data-frame]:visible").get_attribute("data-frame")

                        def press(locator):
                            locator.tap() if width == 320 else locator.click()

                        press(first.locator(".ui-preview-pad [data-action=next]"))
                        self.assertEqual(current(first), "2")
                        self.assertEqual(current(second), "1")
                        first.locator(".ui-preview-pad [data-action=next]").focus()
                        page.keyboard.press("ArrowLeft")
                        self.assertEqual(current(first), "1")
                        first.locator("input[type=range]").focus()
                        page.keyboard.press("Home")
                        self.assertEqual(current(first), "0")
                        first.locator("[data-choice]").select_option("2")
                        self.assertEqual(current(first), "2")
                        first.locator("[data-seed]").fill("3")
                        first.locator("[data-seed]").press("Tab")
                        self.assertEqual(current(first), "0")
                        press(first.locator("[data-export]"))
                        page.wait_for_function("document.querySelector('[data-spell-status]').textContent==='保存済み'")
                        spell = first.locator("[data-spell]").input_value()
                        second.locator("[data-spell]").fill(spell)
                        press(second.locator("[data-import]"))
                        page.wait_for_function("document.querySelectorAll('[data-spell-status]')[1].textContent==='復元済み'")
                        self.assertEqual(current(second), "0")
                        self.assertEqual(second.locator("[data-seed]").input_value(), "3")
                        self.assertEqual(partslib.save_state(spell, 64)["frame"], 0)
                        second.locator("[data-spell]").fill("壊れた")
                        press(second.locator("[data-import]"))
                        page.wait_for_function("document.querySelectorAll('[data-spell-status]')[1].textContent==='復活の呪文が違います'")
                        self.assertEqual(current(second), "0")
                        # The two independent panels are vertically stacked, not required
                        # to fit in one viewport. Check document-width containment and
                        # panel order, then observe each visible screen at its own scroll.
                        geometry = page.evaluate("""() => ({
                                    viewport: document.documentElement.clientWidth,
                                    scrollWidth: document.documentElement.scrollWidth,
                                    panels: [...document.querySelectorAll('.ui-preview')].map(el => {
                                        const r = el.getBoundingClientRect();
                                        return {left:r.left, right:r.right, top:r.top, bottom:r.bottom,
                                                width:r.width, height:r.height};
                                    })
                                })""")
                        self.assertLessEqual(geometry["scrollWidth"], geometry["viewport"] + 1)
                        a, b = geometry["panels"]
                        self.assertLessEqual(a["bottom"], b["top"] + 1)
                        for box in (a, b):
                            self.assertGreater(box["width"], 0)
                            self.assertGreater(box["height"], 0)
                            self.assertGreaterEqual(box["left"], -1)
                            self.assertLessEqual(box["right"], geometry["viewport"] + 1)
                        receipt = {"geometry": geometry, "screens": []}
                        for selector in ("#market-preview-1", "#market-preview-2"):
                            screen = selector + " .ui-preview-screen"
                            # Center the screen, rather than accepting a partially visible
                            # element at a fractional viewport boundary (Chromium may
                            # consider 0.65 px clipped to be fully visible).
                            page.locator(screen).evaluate("el => el.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'})")
                            observed = layout_checkpoint(page, [screen], duration_ms=100, targets=[])
                            self.assertTrue(observed["ok"], observed)
                            receipt["screens"].append(observed)
                        receipt["ok"] = True
                        self.assertFalse(errors, errors)
                        cases.append(dict(theme=theme, width=width, touch=width == 320,
                                          layouts=["handheld", "standard"], layout=receipt,
                                          independent=True, keyboard=True, slider=True,
                                          choice=True, seed=True, restored=True,
                                          corrupt_rejected=True, page_errors=errors))
                        page.screenshot(path=str(evidence.with_name(
                            f"interactive-preview-{theme}-{width}.png")), full_page=True)
                    finally:
                        page.close()
        evidence.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
