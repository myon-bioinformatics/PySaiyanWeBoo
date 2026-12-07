"""Real native MathML geometry in the existing Chromium platform lane."""
import os
from pathlib import Path
import sys
import unittest

from playwright.sync_api import sync_playwright
from btklib.platform_adapter import contains_box, layout_checkpoint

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
    return page.locator(selector).evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)")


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


class RenderMarketMathBrowserTests(unittest.TestCase):
    def test_native_math_geometry_and_mutations(self):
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
                                first_font = first.evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)")
                                self.assertGreaterEqual(first_font, 12)
                                self.assertTrue(contains_box(long.bounding_box(), first.bounding_box()))
                                if width == 320:
                                    self.assertGreater(state["extent"], state["width"])
                                    long.focus()
                                    self.assertTrue(long.evaluate("e => document.activeElement === e"))
                                    long.evaluate("e => { e.scrollLeft = e.scrollWidth; }")
                                    self.assertGreater(_scroll_state(long)["offset"], 0)
                                    self.assertTrue(contains_box(long.bounding_box(), last.bounding_box()))
                                    # A clipped but still programmatically scrollable box is
                                    # not equivalent to a usable local scrolling region.
                                    long.evaluate("e => { e.style.overflowX = 'hidden'; }")
                                    self.assertFalse(_scroll_contract(_scroll_state(long)))
                                    long.evaluate("e => { e.style.overflowX = ''; e.style.overflowX = 'auto'; e.scrollLeft = 0; }")
                                else:
                                    self.assertLessEqual(state["extent"], state["width"] + 1)
                                    self.assertTrue(contains_box(long.bounding_box(), last.bounding_box()))
                                # Negative font-size and actual overlap, not malformed XML.
                                first.evaluate("e => { e.style.fontSize = '4px'; }")
                                self.assertLess(first.evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)"), 9)
                                page.locator(frac[0]).scroll_into_view_if_needed()
                                page.locator(frac[1]).evaluate("""e => {
                                    const a=e.previousElementSibling.getBoundingClientRect();
                                    const b=e.getBoundingClientRect();
                                    e.style.transform = 'translate('+(a.x-b.x)+'px,'+(a.y-b.y)+'px)';
                                }""")
                                broken = layout_checkpoint(page, frac, duration_ms=100, targets=[])
                                self.assertIn("overlap:" + ":".join(frac), broken["failed"], broken)
                            finally:
                                page.close()
                    self.assertEqual(sizes[320], sizes[1280], theme)
            finally:
                browser.close()
