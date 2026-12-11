"""Real native MathML and SVG geometry in the existing Chromium platform lane."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright
from btklib.platform_adapter import contains_box, evaluate_layout_checkpoint, layout_checkpoint
from btklib.svg_text import evaluate_svg_text, observe_svg_text

import pysaiyanweboo as ui
from pswlib import mathml as m
from pswlib import render_market as market
from scripts.pswb_support import cli_args


def _markdown():
    path = Path(os.environ["RENDER_MARKET_SOURCE_ROOT"]) / "markdown/markdown.py"
    return cli_args.load_vendored("render_market_browser_markdown", path)


def _box(page, selector):
    box = page.locator(selector).bounding_box()
    assert box is not None, selector
    return box


def _font(page, selector):
    return _font_px(page.locator(selector))


@contextmanager
def _mutate_style(locator, properties):
    """Restore the exact inline style even when an assertion fails."""
    original = locator.get_attribute("style")
    locator.evaluate("(e, props) => { for (const [k,v] of Object.entries(props)) e.style.setProperty(k,v); }",
                     properties)
    try:
        yield
    finally:
        locator.evaluate("(e, style) => { if (style === null) e.removeAttribute('style'); else e.setAttribute('style', style); }",
                         original)


def _font_px(locator):
    return locator.evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)")


def _scroll_state(locator):
    return locator.evaluate("""e => ({
        width:e.clientWidth, extent:e.scrollWidth, offset:e.scrollLeft,
        overflow:getComputedStyle(e).overflowX,
        documentWidth:document.documentElement.scrollWidth,
        viewport:document.documentElement.clientWidth
    })""")


def _scroll_contract(state):
    return (state["overflow"] in ("auto", "scroll")
            and state["documentWidth"] <= state["viewport"] + 1)


class RenderMarketMarkdownBrowserTests(unittest.TestCase):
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
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                for theme in ui.PARTS_THEMES:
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
                                state = _scroll_state(pre)
                                self.assertTrue(_scroll_contract(state), state)
                                if width == 320:
                                    self.assertGreater(state["extent"], state["width"])
                                    pre.evaluate("e => { e.scrollLeft = e.scrollWidth; }")
                                    self.assertGreater(_scroll_state(pre)["offset"], 0)
                                table = page.locator("main table")
                                self.assertEqual(table.count(), 1)
                                self.assertEqual(table.locator("td").last.inner_text(), name)
                                self.assertTrue(contains_box(_box(page, "main"), _box(page, "main table")))
                            finally:
                                page.close()
            finally:
                browser.close()


class RenderMarketMathBrowserTests(unittest.TestCase):

    def test_native_grid_svg_label_geometry_and_mutations(self):
        """Observe the actual staged ascii_artist Markdown projection, not handcrafted SVG."""
        evidence = Path("build/platform/svg-grid-evidence.json")
        evidence.unlink(missing_ok=True)
        staged = Path(os.environ["RENDER_MARKET_SOURCE_ROOT"])
        aa = cli_args.load_vendored("render_market_browser_ascii_artist",
                                    staged / "ascii_artist/ascii_artist.py")
        md = _markdown()
        labels = [f"観測データABC{i:03}" for i in range(12)]
        spec = aa.make_figure("grid", title="観測履歴", matrix=[[0] * len(labels)],
                              column_labels=labels)
        source = aa.figure_markdown(spec)
        selectors = [f"main svg text[data-grid-column-label='{i}']"
                     for i in range(len(labels))]
        thresholds = {"minimum_css_px": 12, "minimum_contrast": 4.5}
        cases = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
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
                                state = _scroll_state(scroll)
                                self.assertTrue(_scroll_contract(state), state)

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
                                viewport = {"x": 0, "y": 0, **page.viewport_size}
                                wrapper = scroll.bounding_box()
                                self.assertTrue(contains_box(wrapper, baseline["items"][0]["box"]))
                                reachability = []
                                hidden_scroll = None
                                if width == 320:
                                    self.assertGreater(state["extent"], state["width"])
                                    # Distinct scroll positions are real interactions, not
                                    # additional timed layout checkpoints. The local wrapper
                                    # and the viewport must both contain each observed label.
                                    for index, label in enumerate(labels):
                                        target = text.nth(index)
                                        target.scroll_into_view_if_needed(timeout=5000)
                                        receipt = {"label": label, "box": target.bounding_box(),
                                                   "wrapper": scroll.bounding_box(),
                                                   "scroll": _scroll_state(scroll)}
                                        self.assertTrue(_scroll_contract(receipt["scroll"]), receipt)
                                        self.assertTrue(contains_box(receipt["wrapper"], receipt["box"]), receipt)
                                        self.assertTrue(contains_box(viewport, receipt["box"]), receipt)
                                        reachability.append(receipt)
                                    self.assertGreater(reachability[-1]["scroll"]["offset"], 0)
                                    # Hidden overflow may still scroll programmatically, so
                                    # geometry alone is insufficient for the user contract.
                                    before_hidden = _scroll_state(scroll)
                                    with _mutate_style(scroll, {"overflow-x": "hidden"}):
                                        hidden = _scroll_state(scroll)
                                        self.assertFalse(_scroll_contract(hidden), hidden)
                                        self.assertEqual(hidden["overflow"], "hidden")
                                    after_hidden = _scroll_state(scroll)
                                    self.assertEqual(before_hidden, after_hidden)
                                    hidden_scroll = {"before": before_hidden, "mutated": hidden,
                                                     "restored": after_hidden}
                                    scroll.evaluate("e => { e.scrollLeft = 0; }")
                                    self.assertEqual(_scroll_state(scroll)["offset"], 0)
                                    self.assertTrue(contains_box(scroll.bounding_box(), first.bounding_box()))
                                else:
                                    self.assertLessEqual(state["extent"], state["width"] + 1)
                                    # The existing baseline already observed all label boxes.
                                    for row in baseline["items"]:
                                        receipt = {"label": row["label"], "box": row["box"],
                                                   "wrapper": wrapper, "scroll": state}
                                        self.assertTrue(contains_box(wrapper, row["box"]), receipt)
                                        self.assertTrue(contains_box(viewport, row["box"]), receipt)
                                        reachability.append(receipt)
                                self.assertEqual([row["label"] for row in reachability], labels)

                                # BTK observes every pair in one checkpoint, including pairs
                                # outside the local scroll viewport. Only viewport displacement
                                # is expected on mobile; overlap/clipping is never waived.
                                def clean_layout(receipt):
                                    verdict = evaluate_layout_checkpoint(receipt)
                                    self.assertTrue(verdict["complete"], receipt)
                                    self.assertEqual(receipt["selectors"], selectors)
                                    self.assertFalse(receipt["overlaps"], receipt)
                                    self.assertFalse(receipt["unmatched"], receipt)
                                    allowed = {"outside:" + s for s in selectors} if width == 320 else set()
                                    self.assertLessEqual(set(verdict["failed"]), allowed, receipt)
                                    svg_box = svg.bounding_box()
                                    for endpoint in ("boxes", "final_boxes"):
                                        self.assertEqual([box["selector"] for box in receipt[endpoint]], selectors)
                                        self.assertTrue(all(contains_box(svg_box, box)
                                                            for box in receipt[endpoint]), receipt)
                                    return verdict

                                layout = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
                                layout_verdict = clean_layout(layout)
                                if width == 320:
                                    self.assertIn("outside:" + selectors[-1], layout_verdict["failed"])
                                with _mutate_style(first, {"font-size": ".1px"}):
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
                                with _mutate_style(scroll, {"max-height": "1px", "overflow-y": "hidden"}):
                                    clipped = {"wrapper": scroll.bounding_box(), "label": first.bounding_box()}
                                    self.assertFalse(contains_box(clipped["wrapper"], clipped["label"]), clipped)
                                restored = read()
                                self.assertEqual(restored["status"], "pass", restored)
                                self.assertEqual([row["label"] for row in restored["items"]], labels)
                                self.assertTrue(contains_box(scroll.bounding_box(), first.bounding_box()))
                                restored_layout = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
                                clean_layout(restored_layout)
                                cases.append({"theme": theme, "width": width, "scroll": state,
                                              "baseline": baseline, "tiny": tiny, "layout": layout,
                                              "overlap": overlap, "clipped": clipped,
                                              "reachability": reachability, "hidden_scroll": hidden_scroll,
                                              "restored": restored, "restored_layout": restored_layout})
                            finally:
                                page.close()
            finally:
                browser.close()
        self.assertEqual(len(cases), 4)
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_native_math_geometry_and_mutations(self):
        evidence = Path('build/platform/mathml-evidence.json')
        evidence.unlink(missing_ok=True)
        cases = []
        md = _markdown()
        staged = Path(os.environ["RENDER_MARKET_SOURCE_ROOT"])
        sys.path.insert(0, str(staged / "toon-format/toon-python/src"))
        import toon_format

        self.assertEqual(Path(toon_format.__file__).resolve(),
                         staged.resolve() / "toon-format/toon-python/src/toon_format/__init__.py")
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
        source = "\n\n".join(md.code_block(toon_format.dumps(
            {"renderer": "math", "value": spec}), "toon") for spec in specs)
        native_source = "\n\n".join(md.code_block(formula, "mathml") for formula in formulas)
        frac = ["main mfrac > :nth-child(1)", "main mfrac > :nth-child(2)"]
        sub = ["main msub > :nth-child(1)", "main msub > :nth-child(2)"]
        cells = [f"main mtr:nth-child({r}) > mtd:nth-child({c})"
                 for r in (1, 2) for c in (1, 2)]
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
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
                                self.assertEqual(blocks.count(), 4)
                                self.assertEqual(page.locator("main math").evaluate_all(
                                    "(nodes) => nodes.map(n => n.namespaceURI)"),
                                    ["http://www.w3.org/1998/Math/MathML"] * 4)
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
                                state = _scroll_state(long)
                                self.assertTrue(_scroll_contract(state), state)
                                self.assertEqual(long.get_attribute("tabindex"), "0")
                                first = long.locator("mi").first
                                last = long.locator("mi").last
                                first_font = _font_px(first)
                                last_font = _font_px(last)
                                self.assertGreaterEqual(first_font, 12)
                                self.assertGreaterEqual(last_font, 12)
                                hidden_scroll = None
                                self.assertTrue(contains_box(long.bounding_box(), first.bounding_box()))
                                if width == 320:
                                    self.assertGreater(state["extent"], state["width"])
                                    long.focus()
                                    self.assertTrue(long.evaluate("e => document.activeElement === e"))
                                    long.evaluate("e => { e.scrollLeft = e.scrollWidth; }")
                                    scrolled = _scroll_state(long)
                                    self.assertGreater(scrolled["offset"], 0)
                                    self.assertTrue(contains_box(long.bounding_box(), last.bounding_box()))
                                    # A clipped but still programmatically scrollable box is
                                    # not equivalent to a usable local scrolling region.
                                    with _mutate_style(long, {"overflow-x": "hidden"}):
                                        hidden = _scroll_state(long)
                                        self.assertFalse(_scroll_contract(hidden))
                                        self.assertEqual(hidden["overflow"], "hidden")
                                        self.assertLessEqual(hidden["documentWidth"], hidden["viewport"] + 1)
                                    scroll_restored = _scroll_state(long)
                                    self.assertTrue(_scroll_contract(scroll_restored))
                                    self.assertEqual(scroll_restored, scrolled)
                                    hidden_scroll = {"scrolled": scrolled, "mutated": hidden,
                                                     "restored": scroll_restored}
                                    long.evaluate("e => { e.scrollLeft = 0; }")
                                    self.assertTrue(contains_box(long.bounding_box(), first.bounding_box()))
                                else:
                                    self.assertLessEqual(state["extent"], state["width"] + 1)
                                    self.assertTrue(contains_box(long.bounding_box(), last.bounding_box()))
                                # Negative font-size and actual overlap, not malformed XML.
                                with _mutate_style(first, {"font-size": "4px"}):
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
                                with _mutate_style(fraction, {"max-height": "1px", "overflow-y": "hidden"}):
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
                                with _mutate_style(page.locator(frac[1]), {"transform": transform}):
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
            finally:
                browser.close()
        self.assertEqual([(case['theme'], case['width']) for case in cases],
                         [(theme, width) for theme in ('github-like', 'terminal')
                          for width in (320, 1280)])
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + '\n',
                            encoding='utf-8')
