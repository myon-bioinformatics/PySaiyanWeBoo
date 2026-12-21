"""Compare the observable behavior of inline and hosted modules in Chromium."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import pysaiyanweboo as ui
from support import cli_args

# Resolve the repository's own orchestration by file, before a sibling checkout
# can introduce another scripts.ci_checks into the import search path.
ci_checks = cli_args.load_vendored("pysaiyanweboo_ci_checks", ROOT / "scripts/ci_checks.py")

btk_root = ROOT / ".browsertestkit-dom"
if btk_root.is_dir():
    sys.path.insert(0, str(btk_root))
try:
    from btk import serve_static
    from btklib.browser_parity import compare_pages
except ModuleNotFoundError as error:
    if error.name not in {"btk", "btklib", "btklib.browser_parity"}:
        raise
    raise RuntimeError("Check out BrowserTestKit at .browsertestkit-dom with btklib/browser_parity.py") from error


class HostedModulesBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browser = cls.enterClassContext(ui.launch_chromium(cls.enterClassContext(sync_playwright())))

        def check_contexts_released():
            if cls.browser.contexts:
                raise AssertionError("hosted modules left browser contexts open")

        cls.addClassCleanup(check_contexts_released)

    def test_scroll_focus_reveals_svg_cells_inside_borders_and_gutters(self):
        """Keyboard focus uses the client box in inline and hosted scroll.js."""
        from btklib.platform_adapter import contains_box

        output = ROOT / "build/gradio-dom/scroll-focus.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        evidence = {"verified": False, "deliveries": {}}
        font_layers = ({"font": "sans"}, {"font": "mono"}, {"font": "mono", "wrap": True})
        fonts = [ui.studio_text_font(layer) for layer in font_layers]
        # Missing preferred text fonts must not turn ordinary digits into emoji glyphs.
        fallback = fonts[0].replace("Meiryo", "missing-Meiryo").replace("Noto Sans", "missing-Noto-Sans")
        cells = "".join(
            f'<rect id="cell-{i}" tabindex="0" x="{71.25 + 197 * i}" y="12" width="197" height="48" fill="#21918c"/>'
            f'<text id="value-{i}" x="{169.75 + 197 * i}" y="42" text-anchor="middle" font-size="14" '
            f'font-family="{fallback}" fill="#000">1.2345678901234567e-200</text>'
            for i in range(7))
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="1486" height="100">{cells}</svg>'
        content = '<div id="frame">' + ui.scroll_html(svg, label="Values", kind="table", id="viewport") + '</div>'
        css = (ui.core_css() + ui.css_source("scroll.css") +
               '#frame{width:270px;margin:20px;transform-origin:top left}'
               '#viewport{border:1px solid var(--ui-border)}#viewport>svg{display:block}')
        try:
            with tempfile.TemporaryDirectory(prefix="pswb-scroll-") as directory:
                root = Path(directory)
                (root / "scroll.js").write_text(ui.js_source("scroll.js"), encoding="utf-8")
                studio = ui.js_source("imagestudio.js") + "\nwindow.scrollTestFont=textFont;"
                (root / "imagestudio.js").write_text(studio, encoding="utf-8")
                (root / "inline.html").write_text(ui.render_document(
                    trusted_html=content + ui.module_script(ui.js_source("scroll.js")) + ui.module_script(studio),
                    css=css), encoding="utf-8")
                (root / "hosted.html").write_text(ui.render_document(
                    trusted_html=content, css=css, scripts=("./scroll.js", "./imagestudio.js")), encoding="utf-8")
                with serve_static(root) as origin:
                    def exercise(page, url):
                        page.route("**/*", lambda route: route.continue_()
                                   if route.request.url.startswith(origin + "/") else route.abort())
                        page.goto(url)
                        expect(page.locator(".ui-scroll-top")).to_have_count(1)
                        page.wait_for_function("typeof window.scrollTestFont === 'function'")
                        self.assertEqual(page.evaluate("layers => layers.map(window.scrollTestFont)", font_layers), fonts)
                        receipts = evidence["deliveries"][url.rsplit("/", 1)[-1]] = []
                        viewport = page.locator("#viewport")
                        for width, gutter, scale, height, frame_width, sizing in (
                                (320, "stable", 1, 800, 270, "border-box"),
                                (320, "stable", 1, 100, 270, "border-box"),
                                (320, "auto", 1, 100, 270, "border-box"),
                                (320, "stable", .75, 100, 270, "border-box"),
                                (1280, "stable", 1.5, 100, 270, "border-box"),
                                (320, "stable", .75, 100, 270.49, "border-box"),
                                (1280, "stable", 1.5, 800, 270.49, "content-box")):
                            page.set_viewport_size({"width": width, "height": 720})
                            page.evaluate("""({gutter,scale,height,frame_width,sizing}) => {
                                document.querySelector('#viewport').style.scrollbarGutter=gutter;
                                document.querySelector('#viewport').style.boxSizing=sizing;
                                document.querySelector('#viewport').style.padding=sizing==='content-box'?'1.25px':'0';
                                document.querySelector('#frame').style.width=`${frame_width}px`;
                                document.querySelector('#frame').style.transform=`scale(${scale})`;
                                document.querySelector('#viewport>svg').setAttribute('height',height);
                            }""", {"gutter": gutter, "scale": scale, "height": height,
                                   "frame_width": frame_width, "sizing": sizing})
                            viewport.focus()
                            viewport.press("Home")
                            page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                            geometry = viewport.evaluate("""e => ({clientWidth:e.clientWidth,offsetWidth:e.offsetWidth,
                                clientHeight:e.clientHeight,scrollHeight:e.scrollHeight,overflowY:getComputedStyle(e).overflowY})""")
                            case = {"width": width, "gutter": gutter, "scale": scale, "svg_height": height,
                                    "frame_width": frame_width, "box_sizing": sizing,
                                    "viewport": geometry, "focus": []}
                            receipts.append(case)
                            self.assertEqual(geometry["scrollHeight"] > geometry["clientHeight"], height == 800, case)
                            self.assertEqual(geometry["overflowY"], "auto", case)
                            for key, index in ([('Tab', i) for i in range(7)] +
                                               [('Shift+Tab', i) for i in range(5, -1, -1)]):
                                page.keyboard.press(key)
                                page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                                observed = page.evaluate("""scale => {
                                    const viewport=document.querySelector('#viewport'), box=viewport.getBoundingClientRect();
                                    const cell=document.activeElement, value=document.querySelector('#value-'+cell.id.split('-')[1]);
                                    return {id:cell.id,left:viewport.scrollLeft,
                                        clip:{x:box.left+viewport.clientLeft*scale,y:box.top+viewport.clientTop*scale,
                                              width:viewport.clientWidth*scale,height:viewport.clientHeight*scale},
                                        cell:cell.getBoundingClientRect().toJSON(),value:value?.getBoundingClientRect().toJSON()};
                                }""", scale)
                                case["focus"].append(observed)
                                self.assertEqual(observed["id"], f"cell-{index}", case)
                                self.assertTrue(contains_box(observed["clip"], observed["cell"]), case)
                                self.assertTrue(contains_box(observed["clip"], observed["value"]), case)
                        return receipts
                    reference, candidate = compare_pages(origin + "/inline.html", origin + "/hosted.html", exercise, browser=self.browser)
                    for receipt in (reference, candidate):
                        self.assertEqual(receipt.page_errors, ())
                        self.assertTrue(all(url.startswith(origin + "/") for url in receipt.requests))
                    evidence["verified"] = True
        finally:
            output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_python_authored_mount_reuses_existing_modules_after_relocation(self):
        from pswlib import browser, html as h

        with tempfile.TemporaryDirectory(prefix="pswb-mount-") as directory:
            root = Path(directory)
            # Real PSWB browser modules, not a generated parallel JS runtime.
            for module in ("current-item.js", "records.js"):
                path = root / "assets" / module
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(ui.js_source(module), encoding="utf-8")
            for path, prefix in (("index.html", "./assets/"), ("deep/view/index.html", "../../assets/")):
                items = browser.mount_html("ol", h.tag("li", "一"), h.tag("li", "二"),
                                           id="steps", module=prefix + "current-item.js",
                                           entry="setCurrentItem", args=[1])
                choice = browser.mount_html("section",
                    h.tag("select", h.tag("option", "A", attrs={"value": "a"}),
                          h.tag("option", "B", attrs={"value": "b"}),
                          attrs={"data-ui-choice": "mode", "aria-label": "Mode"}),
                    *(h.tag("p", value, attrs={"data-ui-choice-panel": "mode",
                                              "data-ui-choice-value": key})
                      for key, value in (("a", "日本語"), ("b", "B & <C>"))),
                    id="choice", module=prefix + "records.js", entry="bindChoice")
                destination = root / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(ui.render_document(trusted_html=items + choice,
                                                          css=ui.core_css()), encoding="utf-8")
            with serve_static(root) as origin:
                def exercise(page, url):
                    page.context.route("**/*", lambda route: route.continue_()
                                       if route.request.url.startswith(origin + "/")
                                       else route.abort("blockedbyclient"))
                    receipts = []
                    for width in (320, 1280):
                        for theme in ("modern", "github-like"):
                            page.set_viewport_size({"width": width, "height": 720})
                            page.goto(url)
                            page.evaluate("(theme) => document.body.dataset.uiTheme = theme", theme)
                            expect(page.locator("#steps li").nth(1)).to_have_attribute("aria-current", "step")
                            expect(page.locator("#choice [data-ui-choice-value=b]")).to_be_hidden()
                            page.locator("#choice select").select_option("b")
                            expect(page.locator("#choice [data-ui-choice-value=a]")).to_be_hidden()
                            expect(page.locator("#choice [data-ui-choice-value=b]")).to_have_text("B & <C>")
                            expect(page.locator("#choice [data-ui-choice-value=b]")).to_be_visible()
                            receipts.append([width, theme, page.locator("#steps [aria-current]").inner_text(),
                                             page.locator("#choice [data-ui-choice-value=b]").inner_text()])
                    return receipts
                reference, candidate = compare_pages(origin + "/index.html",
                    origin + "/deep/view/index.html", exercise, browser=self.browser)
                for receipt in (reference, candidate):
                    self.assertEqual(receipt.page_errors, ())
                    self.assertTrue(all(url.startswith(origin + "/") for url in receipt.requests))

    def test_stage_svg_visibility_reuses_browser_receipts(self):
        """PSWB owns the stage boundary, not the caller's SVG renderer."""
        from unittest.mock import Mock
        from btklib.platform_adapter import evaluate_layout_checkpoint, layout_checkpoint
        from btklib.svg_text import evaluate_svg_text, observe_svg_text

        output = ROOT / "build/gradio-dom/stage-svg-visibility.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        evidence = {"cases": [], "verified": False}
        selectors = ["#label-first", "#label-second"]
        labels = ["移設耐性ABC123長い名前", "処理結果XYZ456日本語"]
        try:
            browser = self.browser
            for width in (320, 1280):
                for theme, fg, bg in (
                    ("modern", "#ffffff", "#18202b"),
                    ("github-like", "#111827", "#ffffff"),
                ):
                    with self.subTest(width=width, theme=theme):
                        case = {"width": width, "theme": theme}
                        evidence["cases"].append(case)
                        # Consumer-owned static test fixture, not another renderer.
                        svg = (
                            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 140" style="overflow:hidden">'
                            f'<rect id="paint" width="280" height="140" fill="{bg}"/>'
                            '<defs><clipPath id="narrow"><rect width="4" height="4"/></clipPath></defs>'
                            f'<g fill="{fg}" font-size="18" text-anchor="middle">'
                            f'<text id="label-first" x="140" y="45">{labels[0]}</text>'
                            f'<text id="label-second" x="140" y="100">{labels[1]}</text>'
                            '</g></svg>'
                        )
                        page = browser.new_page(viewport={"width": width, "height": 720})
                        try:
                            page.route("**/*", lambda route: route.abort())
                            page.set_content(ui.render_document(
                                trusted_html=ui.stage_html(svg, label="SVG labels", ratio=(2, 1), pin=False),
                                theme=theme, css=ui.core_css(theme) + ui.STAGE_CSS))
                            page.evaluate("document.fonts.ready")
                            text = page.locator(".ui-stage svg text")
                            def paint():
                                return observe_svg_text(text, background_selector="#paint",
                                    background_kind="svg_rect", minimum_css_px=12,
                                    minimum_contrast=4.5)
                            def layout(selected=selectors):
                                return layout_checkpoint(page, selected, targets=[], duration_ms=64)
                            paint, layout = Mock(wraps=paint), Mock(wraps=layout)
                            baseline = case["baseline"] = {"paint": paint(), "layout": layout()}
                            snapshot = json.dumps(baseline, sort_keys=True)
                            self.assertEqual(baseline["paint"]["status"], "pass", baseline)
                            self.assertEqual(baseline["paint"]["count"], len(labels))
                            self.assertEqual([item["label"] for item in baseline["paint"]["items"]], labels)
                            self.assertTrue(evaluate_layout_checkpoint(baseline["layout"])["ok"], baseline)
                            item = baseline["paint"]["items"][0]
                            case["strict_size"] = evaluate_svg_text(item,
                                minimum_css_px=item["font_css_px"] + 1, minimum_contrast=4.5)
                            self.assertEqual(case["strict_size"]["status"], "fail")
                            self.assertTrue(evaluate_layout_checkpoint(baseline["layout"], allow_overlap=True)["ok"])
                            self.assertEqual(json.dumps(baseline, sort_keys=True), snapshot)
                            self.assertEqual((paint.call_count, layout.call_count), (1, 1))
                            # Computed paint does not prove Japanese glyph coverage.
                            # Keep actual pixels for review with the same baseline.
                            image_name = f"stage-svg-{width}-{theme}.png"
                            page.screenshot(path=str(output.parent / image_name))
                            case["baseline_png"] = image_name

                            first, second = map(page.locator, selectors)
                            original = page.locator(".ui-stage svg").evaluate("e => e.outerHTML")
                            first.evaluate("e => e.setAttribute('font-size', '2')")
                            case["small"] = paint()
                            self.assertEqual(case["small"]["status"], "fail", case["small"])
                            first.evaluate("e => e.removeAttribute('font-size')")

                            # One independent paint fault; reuse the same BTK
                            # receipt to distinguish the strict and relaxed policies.
                            first.evaluate("(e, fill) => e.setAttribute('fill', fill)", bg)
                            contrast = case["contrast"] = paint()
                            self.assertEqual(contrast["status"], "fail", contrast)
                            self.assertEqual(contrast["count"], 2)
                            item, control = contrast["items"]
                            self.assertEqual(item["label"], labels[0])
                            self.assertEqual(item["failed"], ["contrast_ratio"], item)
                            self.assertEqual(control["status"], "pass", control)
                            snap = json.dumps(contrast, sort_keys=True)
                            calls = paint.call_count
                            relaxed = case["contrast_relaxed"] = evaluate_svg_text(
                                item, minimum_css_px=12, minimum_contrast=1)
                            self.assertEqual(relaxed["status"], "pass", relaxed)
                            self.assertEqual(json.dumps(contrast, sort_keys=True), snap)
                            self.assertEqual(paint.call_count, calls)
                            first.evaluate("e => e.removeAttribute('fill')")

                            second.evaluate("e => e.setAttribute('y', '45')")
                            overlap = case["overlap"] = layout()
                            snap = json.dumps(overlap, sort_keys=True)
                            self.assertFalse(evaluate_layout_checkpoint(overlap)["ok"], overlap)
                            relaxed = case["overlap_allowed"] = evaluate_layout_checkpoint(overlap, allow_overlap=True)
                            self.assertTrue(relaxed["ok"] and relaxed["accepted"], relaxed)
                            # Reuse the native overlap receipt: deleting both views
                            # must not be accepted even when overlap is permitted.
                            from itertools import combinations
                            auxiliary = ("occlusions", "shifts", "unmatched")
                            self.assertIn("duration_ms", overlap)
                            erased = case["auxiliary_removal_without_duration"] = []
                            for size in range(1, len(auxiliary) + 1):
                                for removed in combinations(auxiliary, size):
                                    omitted = (*removed, "duration_ms")
                                    self.assertTrue(all(key in overlap for key in omitted))
                                    altered = {k: v for k, v in overlap.items() if k not in omitted}
                                    altered["events"] = [
                                        {k: v for k, v in event.items() if k not in removed}
                                        for event in overlap["events"]
                                    ]
                                    for policy in (False, True, [tuple(selectors)]):
                                        with self.assertRaisesRegex(
                                            ValueError, f"inconsistent layout checkpoint {removed[0]} evidence"
                                        ):
                                            evaluate_layout_checkpoint(altered, allow_overlap=policy)
                                        erased.append({"fields": removed, "allow_overlap": policy})
                            self.assertEqual(len(erased), 21)
                            # Timing evidence is independent of overlap permission.
                            timing = case["sampling_window_mutations"] = []
                            for field in ("duration_ms", "elapsed_ms", "sampled_ms",
                                          "first_frame_ms", "max_frame_gap_ms", "zero_sampled_ms"):
                                if field == "zero_sampled_ms":
                                    altered = {**overlap, "sampled_ms": 0}
                                else:
                                    self.assertIn(field, overlap)
                                    altered = {k: v for k, v in overlap.items() if k != field}
                                for policy in (False, True, [tuple(selectors)]):
                                    with self.assertRaisesRegex(
                                        ValueError, "inconsistent layout checkpoint sampling window"
                                    ):
                                        evaluate_layout_checkpoint(altered, allow_overlap=policy)
                                    timing.append({"mutation": field, "allow_overlap": policy})
                            self.assertEqual(len(timing), 18)
                            self.assertEqual(json.dumps(overlap, sort_keys=True), snap)
                            self.assertEqual((paint.call_count, layout.call_count), (3, 2))
                            second.evaluate("e => e.setAttribute('y', '100')")

                            first.evaluate("e => e.setAttribute('clip-path', 'url(#narrow)')")
                            case["clip_path"] = paint()
                            self.assertNotEqual(case["clip_path"]["status"], "pass", case["clip_path"])
                            first.evaluate("e => e.removeAttribute('clip-path')")
                            first.evaluate("e => e.setAttribute('x', '-300')")
                            outside = case["outside"] = layout()
                            self.assertIn("outside:" + selectors[0], outside["failed"])
                            self.assertIn("clipped:" + selectors[0], outside["failed"])
                            self.assertFalse(evaluate_layout_checkpoint(outside, allow_overlap=True)["ok"], outside)
                            first.evaluate("e => e.setAttribute('x', '140')")
                            self.assertEqual(page.locator(".ui-stage svg").evaluate("e => e.outerHTML"), original)
                            case["restored"] = {"paint": paint(), "layout": layout()}
                            self.assertEqual(case["restored"]["paint"]["status"], "pass", case)
                            self.assertTrue(case["restored"]["layout"]["ok"], case)
                            self.assertEqual((paint.call_count, layout.call_count), (5, 4))
                            case["observation_calls"] = {"paint": paint.call_count,
                                                         "layout": layout.call_count}

                            if width == 320 and theme == "modern":
                                # One independent identifier-only mutation. The stage
                                # and rendered labels do not change; selectors are
                                # explicitly rebound, not recovered from observations.
                                renamed = ["#relocated-label-a", "#relocated-label-b"]
                                nodes = (first, second)
                                for node, selector in zip(nodes, renamed, strict=True):
                                    node.evaluate("(e, name) => e.id = name", selector[1:])
                                try:
                                    mutation = case["identifier_mutation"] = {
                                        "paint": paint(),
                                        "layout": layout(renamed),
                                        "stale": layout(),
                                    }
                                    self.assertEqual(mutation["paint"]["status"], "pass", mutation)
                                    self.assertEqual(
                                        [item["label"] for item in mutation["paint"]["items"]], labels)
                                    for before, after in zip(case["restored"]["paint"]["items"],
                                                             mutation["paint"]["items"], strict=True):
                                        for key in ("font_css_px", "contrast_ratio"):
                                            self.assertAlmostEqual(before[key], after[key], delta=.01)
                                    self.assertTrue(evaluate_layout_checkpoint(mutation["layout"])["ok"])
                                    self.assertEqual(mutation["stale"]["unmatched"],
                                        [{"selector": selector, "count": 0} for selector in selectors])
                                    self.assertFalse(evaluate_layout_checkpoint(mutation["stale"])["ok"])
                                    self.assertFalse(evaluate_layout_checkpoint(
                                        mutation["stale"], allow_overlap=True)["ok"])
                                finally:
                                    for selector, original_selector in zip(renamed, selectors, strict=True):
                                        page.locator(selector).evaluate(
                                            "(e, name) => e.id = name", original_selector[1:])
                                self.assertEqual(page.locator(".ui-stage svg").evaluate("e => e.outerHTML"),
                                                 original)
                                mutation["additional_observations"] = {
                                    "paint": paint.call_count - case["observation_calls"]["paint"],
                                    "layout": layout.call_count - case["observation_calls"]["layout"],
                                }
                                self.assertEqual(mutation["additional_observations"], {"paint": 1, "layout": 2})
                                mutation["restored"] = True
                        finally:
                            page.close()
            # unittest subTest failures are collected instead of propagating:
            # retain a case-level terminal witness before declaring success.
            evidence["verified"] = len(evidence["cases"]) == 4 and all(
                c.get("restored", {}).get("layout", {}).get("ok") and
                c.get("restored", {}).get("paint", {}).get("status") == "pass" and
                c.get("contrast", {}).get("status") == "fail" and
                c.get("contrast_relaxed", {}).get("status") == "pass" and
                len(c.get("auxiliary_removal_without_duration", [])) == 21 and
                len(c.get("sampling_window_mutations", [])) == 18 and
                c.get("observation_calls") == {"paint": 5, "layout": 4}
                and (c.get("identifier_mutation", {}).get("restored") is True
                     if c["width"] == 320 and c["theme"] == "modern" else True)
                for c in evidence["cases"])
        finally:
            output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                              encoding="utf-8")

    def test_canonical_axis_labels_survive_rich_markdown(self):
        """Use the real provider figure in the existing Markdown/HTML boundary."""
        from unittest.mock import Mock
        from btklib.platform_adapter import contains_box, evaluate_layout_checkpoint, layout_checkpoint
        from btklib.svg_text import evaluate_svg_text, observe_svg_text
        from pswlib import render_market

        identity = cli_args.load_vendored(
            "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
        source_pins = ci_checks.render_market_pins(identity)
        providers, pins = {}, {}
        for name in ("ascii_artist", "markdown"):
            pin, = [row for row in source_pins if row[0] == name]
            source = ROOT / "build/browser-sources" / name / pin[2]
            self.assertEqual(identity.git_blob_sha(source.read_bytes()), pin[3])
            providers[name] = cli_args.load_vendored(name, source)
            pins[name] = {"commit": pin[1], "blob": pin[3]}
        aa = providers["ascii_artist"]
        fragment = aa.figure_markdown(aa.make_figure("axis", schema="ascii-artist-axis/1",
            title="移設耐性ABC123・観測配置（模式例）", min=0, max=12,
            ticks=3,
            tick_labels=["開始", "中間保存ABC123確認", "完了予定XYZ456確認", "終了"],
            rows=[{"label": "試験工程ABC123", "segments": [{"from": 0, "to": 12}]}]))
        output = ROOT / "build/gradio-dom/axis-markdown-visibility.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        evidence = {"providers": pins, "input_kind": "illustrative", "cases": [], "verified": False}
        try:
            browser = self.browser
            for width in (320, 1280):
                for theme in ("modern", "github-like"):
                    with self.subTest(width=width, theme=theme):
                        case = {"width": width, "theme": theme}
                        evidence["cases"].append(case)
                        page = browser.new_page(viewport={"width": width, "height": 720})
                        try:
                            page.route("**/*", lambda route: route.abort())
                            page.set_content(render_market.render_document(
                                fragment, theme=theme, **providers))
                            page.evaluate("document.fonts.ready")
                            selector = "figure.ascii-artist-axis [data-axis-scroll] svg > text"
                            texts = page.locator(selector)
                            observe = Mock(wraps=observe_svg_text)
                            paint = case["paint"] = observe(texts, background_selector="body",
                                background_kind="css_ancestor", minimum_css_px=12, minimum_contrast=4.5)
                            self.assertEqual(paint["status"], "pass", paint)
                            self.assertGreater(paint["count"], 4)
                            snapshot = json.dumps(paint, sort_keys=True)
                            first = paint["items"][0]
                            case["strict_size"] = evaluate_svg_text(first,
                                minimum_css_px=first["font_css_px"] + 1, minimum_contrast=4.5)
                            self.assertEqual(case["strict_size"]["status"], "fail")
                            self.assertEqual(json.dumps(paint, sort_keys=True), snapshot)
                            self.assertEqual(observe.call_count, 1)
                            case["paint_observation_calls"] = observe.call_count
                            access = case["scroll_access"] = []
                            scroller = page.locator("[data-axis-scroll]")
                            expect(scroller).to_have_attribute("tabindex", "0")
                            for index in range(paint["count"]):
                                label = selector + f":nth-of-type({index + 1})"
                                page.locator(label).scroll_into_view_if_needed()
                                receipt = layout_checkpoint(page, [label], targets=[], duration_ms=64)
                                access.append(receipt)
                                self.assertTrue(evaluate_layout_checkpoint(receipt)["ok"], receipt)
                                self.assertTrue(all(contains_box(scroller.bounding_box(), box)
                                                    for box in receipt["final_boxes"]), receipt)
                            scroller.evaluate("e => e.scrollLeft = 0")
                            image_name = f"axis-markdown-{width}-{theme}.png"
                            page.screenshot(path=str(output.parent / image_name))
                            case["baseline_png"], case["verified"] = image_name, True
                        finally:
                            page.close()
            evidence["verified"] = len(evidence["cases"]) == 4 and all(
                case.get("verified") for case in evidence["cases"])
        finally:
            output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_the_same_view_interactions_match_with_inline_and_hosted_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_views(root / "inline", None)
            self._write_views(root / "hosted", "./vendor")
            with serve_static(root) as origin:
                inline = origin + "/inline/preview/tools/index.html#first"
                hosted = origin + "/hosted/preview/tools/index.html#first"
                self._compare_delivery(
                    inline, hosted,
                    lambda page, url: self._check_views(page, url, 2 if url == inline else 1),
                    "/vendor/js/", ["async-task.js", "records.js", "ui.js"],
                )

    def _write_views(self, root, module_base):
        lab = ui.component_parts("pylab", sources="", module="lab", pyodide="https://example.test/pyodide/",
                                 renderer="./renderer.mjs", module_base=module_base)
        views = []
        for name in ("first", "second"):
            runbook = {"type": "runbook", "id": name, "books": [
                {"label": "Steps", "runbook": {"key": name, "steps": [
                    {"id": "one", "title": "Step", "command": f"echo {name}"}]}}]}
            document = ui.page_document({"schema": ui.PAGE_SCHEMA, "title": name, "blocks": [runbook]},
                                        module_base=module_base)
            document = document.replace("</body>", lab["html"] + ui.module_script(lab["js"]) + "</body>", 1)
            views.append({"source": f"tools/index.html#{name}", "document": document})
        parts = ui.component_parts("views", views, at="tools/index.html")
        page = ui.render_document(trusted_html=parts["html"] + ui.module_script(parts["js"]), css=parts["css"])
        files = {
            "preview/tools/index.html": page,
            "preview/tools/vendor/js/ui.js": ui.js_source("ui.js"),
            "preview/tools/vendor/js/records.js": ui.js_source("records.js"),
            "preview/tools/vendor/js/async-task.js": ui.js_source("async-task.js"),
        }
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    def _check_views(self, p, url, expected_view_listeners):
        statuses = []
        p.add_init_script("""(() => {
            window.copies = [];
            window.viewListeners = 0;
            window.pagehideListeners = 0;
            window.statusEvents = 0;
            Object.defineProperty(navigator, "clipboard", {value: {writeText: async text => copies.push(text)}});
            document.addEventListener("ui-status", () => statusEvents++);
            window.copyBindings = new WeakMap();
            const listen = EventTarget.prototype.addEventListener;
            EventTarget.prototype.addEventListener = function(type, ...args) {
                if (this === document && type === "ui-chrome-view") viewListeners++;
                if (this === window && type === "pagehide") pagehideListeners++;
                if (type === "click" && this.matches?.("[data-ui-copy]"))
                    copyBindings.set(this, (copyBindings.get(this) ?? 0) + 1);
                return listen.call(this, type, ...args);
            };
        })();""")
        p.goto(url)
        for name, before, after in (("first", "todo", "doing"), ("second", "todo", "pass"), ("first", "doing", "pass")):
            p.evaluate("(name) => { location.hash = name; }", name)
            view = p.locator(f"#{name}")
            expect(view).to_be_visible()
            expect(view.locator("[data-ui-pylab]")).to_have_attribute("data-pylab-mounted", "")
            copy = view.locator("[data-ui-copy]")
            self.assertEqual(copy.evaluate("el => copyBindings.get(el)"), 1)
            field = view.locator("select[data-ui-status]")
            item = field.locator("xpath=ancestor::*[@data-ui-item][1]")
            expect(item).to_have_attribute("data-status", before)
            previous = p.evaluate("statusEvents")
            field.evaluate("(el, value) => { el.value = value; el.dispatchEvent(new Event('change')); }", after)
            expect(item).to_have_attribute("data-status", after)
            delta = p.evaluate("statusEvents") - previous
            self.assertEqual(delta, 1)
            statuses.append((name, item.get_attribute("data-status"), delta))
            copy.click()
        p.wait_for_function("copies.length >= 3")
        copies = p.evaluate("copies")
        self.assertEqual(copies, ["echo first", "echo second", "echo first"])
        self.assertEqual(p.evaluate("viewListeners"), expected_view_listeners)
        self.assertEqual(p.evaluate("pagehideListeners"), 2)
        return {"copies": copies, "statuses": statuses}

    def test_worker_delivery_relocation_and_stale_asset_reference(self):
        """A native module Worker uses the real shared client across explicit layouts."""
        import posixpath
        from urllib.parse import quote

        payload = {"value": "日本語🧬", "count": 42}
        expected = {"value": payload, "pending": 0, "closed": True}
        rejected = {"error": "asset HTTP 404", "pending": 0, "closed": True}
        # Domain fixtures, not a new generic mutation generator. Keep the protocol
        # and payload constant while changing the page and dependency placements.
        baseline = ("index.html", "js/async-task.js", "worker/job.mjs", "worker/value.json")
        layouts = {
            "baseline": baseline,
            "page": ("deep/views/index.html", *baseline[1:]),
            "worker": (baseline[0], baseline[1], "jobs/task.mjs", "jobs/value.json"),
            "asset": (*baseline[:3], "data/入力 data.json"),
            "combined": ("nested/views/lab.html", "modules/async-task.js",
                         "jobs/task.mjs", "data/入力 data.json"),
            "stale": ("nested/views/lab.html", "modules/async-task.js",
                      "jobs/task.mjs", "data/入力 data.json"),
        }
        with tempfile.TemporaryDirectory(prefix="pswb-worker-layout-") as directory:
            root = Path(directory)
            provider = ui.js_source("async-task.js")

            def relative(source, target):
                return "./" + posixpath.relpath(target, posixpath.dirname(source) or ".")

            for name, (page_name, module_name, worker_name, asset_name) in layouts.items():
                worker_ref = relative(page_name, worker_name)
                module_ref = relative(page_name, module_name)
                asset_ref = "./value.json" if name == "stale" else relative(worker_name, asset_name)
                script = f"""
import {{workerClient}} from {json.dumps(module_ref)};
const client = workerClient(new Worker(new URL({json.dumps(worker_ref)}, location.href),
                                       {{type: "module"}}), {{timeoutMs: 5000}});
let receipt;
try {{
  receipt = {{value: await client.request(["read"]).promise}};
}} catch (error) {{
  receipt = {{error: error.message}};
}}
receipt.pending = client.pending;
client.close();
receipt.closed = client.closed;
window.workerReceipt = receipt;
"""
                worker = f"""
self.onmessage = async ({{data: [id, command]}}) => {{
  if (command !== "read") {{ postMessage([id, "unexpected command"]); return; }}
  const response = await fetch(new URL({json.dumps(asset_ref)}, import.meta.url));
  if (!response.ok) {{ postMessage([id, "asset HTTP " + response.status]); return; }}
  postMessage([id, null, await response.json()]);
}};
"""
                files = {
                    page_name: "<!doctype html><meta charset=utf-8>" + ui.module_script(script),
                    module_name: provider,
                    worker_name: worker,
                    asset_name: json.dumps(payload, ensure_ascii=False),
                }
                for path, content in files.items():
                    destination = root / name / path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_text(content, encoding="utf-8")

            with serve_static(root) as origin:
                urls = {name: origin + "/" + name + "/" + quote(paths[0])
                        for name, paths in layouts.items()}

                def exercise(page, url):
                    page.context.route("**/*", lambda route: route.continue_()
                                       if route.request.url.startswith(origin + "/")
                                       else route.abort("blockedbyclient"))
                    page.goto(url, timeout=10_000)
                    page.wait_for_function("window.workerReceipt !== undefined", timeout=12_000)
                    observed = page.evaluate("window.workerReceipt")
                    # A timeout, module-load error or generic failure is not the
                    # intended stale-reference witness.
                    self.assertEqual(observed, rejected if url == urls["stale"] else expected)
                    return observed

                for name in ("page", "worker", "asset", "combined"):
                    with self.subTest(layout=name):
                        reference, candidate = compare_pages(urls["baseline"], urls[name], exercise, browser=self.browser)
                        self.assertEqual(reference.page_errors, ())
                        self.assertEqual(candidate.page_errors, ())
                        for observation in (reference, candidate):
                            self.assertTrue(all(url.startswith(origin + "/")
                                                for url in observation.requests))
                # The exact negative witness was checked inside the exercise;
                # only an observation difference from BTK is expected here.
                with self.assertRaisesRegex(AssertionError, "Page observations differ"):
                    compare_pages(urls["baseline"], urls["stale"], exercise, browser=self.browser)

    def test_guide_builds_match_after_results_copy_status_and_reload(self):
        spec = {"schema": ui.PAGE_SCHEMA, "title": "Guide", "blocks": [
            {"type": "runbook", "id": "sample", "books": [
                {"label": name, "runbook": {"key": f"guide/{name}", "steps": [
                    {"id": "one", "title": "Step", "command": f"echo {name}", "run": True}]}}
                for name in ("first", "second")]}]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "guide.json"
            source.write_text(json.dumps(spec), encoding="utf-8")
            for mode, hosted in (("inline", False), ("hosted", True)):
                ui.guide_site(source, root / mode, features=["-"], dir="preview", hosted_modules=hosted)
            self.assertLess((root / "hosted/preview/index.html").stat().st_size,
                            (root / "inline/preview/index.html").stat().st_size)
            with serve_static(root) as origin:
                # Both the initial navigation and the reload request the modules.
                self._compare_delivery(
                    origin + "/inline/preview/", origin + "/hosted/preview/",
                    self._check_guide, "/vendor/pswb/js/", ["records.js", "ui.js"] * 2,
                )

    def _compare_delivery(self, inline, hosted, exercise, module_path, expected_modules):
        reference, candidate = compare_pages(inline, hosted, exercise, browser=self.browser)
        self.assertEqual(reference.page_errors, ())
        self.assertEqual(candidate.page_errors, ())
        self.assertEqual([url for url in reference.requests if module_path in url], [])
        self.assertEqual(sorted(url.rsplit("/", 1)[-1] for url in candidate.requests if module_path in url),
                         sorted(expected_modules))

    def _check_guide(self, page, url):
        page.add_init_script("""window.copies = [];
            Object.defineProperty(navigator, 'clipboard', {value: {writeText: async text => copies.push(text)}});""")
        page.goto(url)
        outputs = page.locator(".ui-results .ui-output")
        expect(outputs).to_have_text(["first", "second"])
        expect(page.locator("[data-ui-filter], [data-ui-filter-status]")).to_have_count(0)
        page.locator(".ui-reproduce > summary").click()
        choice = page.locator("#runbook-sample-choice")
        choice.select_option("1")
        panel = page.locator('.ui-choice-panel[data-ui-choice-value="1"]')
        item = panel.locator("[data-ui-item]")
        expect(item).to_be_visible()
        panel.locator("[data-ui-copy]").click()
        page.wait_for_function("copies.length > 0")
        copies = page.evaluate("copies")
        self.assertEqual(copies, ["echo second"])
        item.locator("details > summary").click()
        field = panel.locator("select[data-ui-status]")
        field.select_option("pass")
        expect(item).to_have_attribute("data-status", "pass")
        page.reload()
        expect(outputs).to_have_text(["first", "second"])
        expect(choice).to_have_value("1")
        expect(field).to_have_value("pass")
        return copies, choice.input_value(), field.input_value()


class AssetObservationBrowserTests(unittest.TestCase):
    def test_declared_asset_status_is_independent_of_http_status(self):
        """BlueProbe static ID/asset identity and real BTK HTTP evidence are separate axes."""
        import hashlib
        btk = cli_args.load_vendored("btk", btk_root / "btk.py")
        self.assertEqual(Path(ci_checks.__file__).resolve(), ROOT / "scripts/ci_checks.py")
        identity = cli_args.load_vendored(
            "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
        pin, = [row for row in ci_checks.render_market_pins(identity) if row[0] == "BlueProbe"]
        source = ROOT / "build/browser-sources" / pin[0] / pin[2]
        self.assertEqual(identity.git_blob_sha(source.read_bytes()), pin[3])
        self.assertEqual(Path(btk.__file__).resolve(), (btk_root / "btk.py").resolve())
        bp = cli_args.load_vendored("blueprobe", source)
        receipt = {"schema": "pswb-static-browser-assets/1",
                   "provider": {"blueprobe_commit": pin[1], "blueprobe_blob": pin[3],
                                "btk_sha256": hashlib.sha256(Path(btk.__file__).read_bytes()).hexdigest()},
                   "cases": [], "verified": False}
        output = ROOT / "build/gradio-dom/asset-observation.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                # Explicit manifest intent is deliberately independent of file presence.
                page = ui.render_document(
                    title="Asset observation fixture", stylesheets=("declared-ok.css", "declared-missing.css",
                                                                    "undeclared-ok.css", "undeclared-missing.css",
                                                                    "variant.css?v=1", "variant.css?v=2", "variant.css"),
                    trusted_html=('<main><h1 id="asset-heading">Asset observation</h1>'
                                  '<button aria-describedby="asset-heading">Resolved</button>'
                                  '<button aria-controls="missing-panel">Missing target</button></main>'),
                )
                (root / "index.html").write_bytes(page.encode("utf-8"))
                (root / "declared-ok.css").write_text('@import "transitive.css";', encoding="utf-8")
                (root / "undeclared-ok.css").write_text("main { color: black; }", encoding="utf-8")
                (root / "transitive.css").write_text("h1 { color: blue; }", encoding="utf-8")
                (root / "variant.css").write_text("h1 { font-weight: bold; }", encoding="utf-8")
                with serve_static(root) as origin:
                    base = origin + "/"
                    inventory = [base + name for name in
                                 ("declared-ok.css", "declared-missing.css", "variant.css?v=1", "variant.css")]
                    resources = bp.observe_resources(page, base + "index.html", declared_urls=inventory)
                    static, references = resources["assets"], resources["references"]
                    receipt["static"] = static
                    receipt["static_references"] = references
                    receipt["manifest"] = inventory
                    self.assertEqual(static["source_sha256"], references["source_sha256"])
                    self.assertEqual(static["source_sha256"],
                                     hashlib.sha256((root / "index.html").read_bytes()).hexdigest())
                    self.assertTrue(references["complete"])
                    self.assertEqual(references["counts"], {"resolved": 1, "missing": 1})
                    self.assertEqual(
                        [(row["attribute"], row["target"], row["status"]) for row in references["records"]],
                        [("aria-describedby", "asset-heading", "resolved"),
                         ("aria-controls", "missing-panel", "missing")],
                    )
                    self.assertTrue(static["complete"])
                    self.assertEqual(static["references"], 7)
                    self.assertEqual(static["counts"], {"declared": 4, "not_declared": 3})
                    self.assertEqual(static["unreferenced_declared_count"], 0)
                    session = btk.observe_page(
                        url=base + "index.html", browser_name="chromium", profile="desktop",
                        headed=False, channel=None, include_hidden=False, include_storage_keys=False,
                        include_storage_fingerprints=False, role="", start=0, limit=50,
                    )
                    receipt["browser"] = session
                    self.assertTrue(session["ok"])
                    snapshot, = session["observations"]
                    network = snapshot["sections"]["network"]
                    self.assertEqual(network["source"], "playwright:page.response")
                    self.assertEqual(network["coverage"], "attach_limited")
                    network_index = btk.index_network_evidence(network)
                    observed = {row["url"]: row["status"] for row in static["records"]}
                    for filename, declaration, http_status in (
                        ("declared-ok.css", "declared", 200),
                        ("declared-missing.css", "declared", 404),
                        ("undeclared-ok.css", "not_declared", 200),
                        ("undeclared-missing.css", "not_declared", 404),
                    ):
                        url = base + filename
                        matches = network_index.get((url, False), [])
                        receipt["cases"].append({"url": url, "declaration": observed.get(url),
                                                  "http_observations": matches})
                        self.assertEqual(observed.get(url), declaration)
                        # BTK emits both response and requestfailed events. A
                        # failed stylesheet can have an HTTP 404 and a separate
                        # failure event with status=None. Retain both raw rows;
                        # a failure event alone is not an HTTP status witness.
                        responses = [row for row in matches if row["status"] is not None]
                        failures = [row for row in matches if row["status"] is None]
                        self.assertEqual([row["status"] for row in responses], [http_status])
                        self.assertTrue(all(isinstance(row.get("failure"), str)
                                            and row["failure"] for row in failures))
                        if http_status == 200:
                            self.assertEqual(failures, [])
                    # Query-bearing variants have distinct static identities but one
                    # redacted browser path. Keep the evidence group instead of
                    # fabricating a per-variant HTTP match.
                    variant = base + "variant.css"
                    self.assertEqual({url: observed[url] for url in
                                      (variant, variant + "?v=1", variant + "?v=2")},
                                     {variant: "declared", variant + "?v=1": "declared",
                                      variant + "?v=2": "not_declared"})
                    queryless_http = network_index.get((variant, False), [])
                    query_omitted_http = network_index.get((variant, True), [])
                    self.assertEqual([row["status"] for row in queryless_http], [200])
                    self.assertEqual([row["status"] for row in query_omitted_http], [200, 200])
                    self.assertNotIn((variant, None), network_index)
                    receipt["query_projection"] = {
                        "path": variant,
                        "static_variants": [{"url": url, "declaration": observed[url]}
                                            for url in (variant, variant + "?v=1", variant + "?v=2")],
                        "queryless_http": queryless_http,
                        "query_omitted_http_group": query_omitted_http,
                        "query_variant_http_identity": "unknown",
                    }
                    # A CSS import is requested by the browser, but intentionally outside
                    # the static explicit-attribute observation scope.
                    transitive = base + "transitive.css"
                    self.assertNotIn(transitive, observed)
                    self.assertEqual([row["status"] for row in network_index.get((transitive, False), [])], [200])
                    receipt["transitive_url"] = transitive
            receipt["verified"] = True
        finally:
            output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class SfxBrowserTests(unittest.TestCase):
    """PSWB Sfx (sfx.js + pswlib.sfx) in real Chromium, MAKIMONO #380."""

    # Test-only observer: counts contexts and the event being dispatched when each is constructed.
    # Playwright's evaluate runs with a user gesture, so userActivation alone cannot tell a real
    # click from a script one; window.event.isTrusted can.
    AUDIT = """(() => {
      const Native = window.AudioContext, audit = window.sfxAudit = {rows: [], clicks: []};
      window.sfxContexts = [];
      document.addEventListener('click', e => audit.clicks.push({t: performance.now(), trusted: e.isTrusted}), true);
      window.AudioContext = class extends Native {
        constructor(...args) {
          super(...args);
          const event = window.event;
          const row = {created: performance.now(), activation: navigator.userActivation.isActive,
                       event: event ? {type: event.type, trusted: event.isTrusted} : null, initial: this.state, running: this.state === 'running' ? performance.now() : null};
          audit.rows.push(row);
          window.sfxContexts.push(this);
          this.addEventListener('statechange', () => {
            if (this.state === 'running' && row.running === null) row.running = performance.now();
          });
        }
      };
    })();"""
    READ = """() => ({rows: sfxAudit.rows, clicks: sfxAudit.clicks,
        states: sfxContexts.map(c => c.state), clocks: sfxContexts.map(c => c.currentTime),
        status: document.querySelector('[data-sfx-status]').textContent,
        activated: navigator.userActivation.hasBeenActive})"""

    def test_sfx_user_gesture_lifecycle_cost_and_gif(self):
        """Play starts audio only from a trusted click; repeat Play keeps one context; Stop closes it; Play rebuilds.

        The cost receipt follows MAKIMONO's summoning-cost dimensions: bytes and startup are measured
        here, RAM is the page heap after GC plus the browser processes' RSS (BTK's pinned yourself),
        and joules are NagoyAction's CI estimate from the browser processes' CPU seconds. A value
        that cannot be observed stays null with its reason."""
        from btklib import evidence_gif
        from pswlib import sfx

        output = ROOT / "build/gradio-dom/sfx-lifecycle.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        evidence = {"schema": "pswb-sfx-browser/1", "issue": "myon-bioinformatics/MAKIMONO#380",
                    "scope": "PSWB effect_html('tone') page over loopback HTTP, headless Chromium, "
                             "one Play-hold-Stop cycle", "verified": False}
        yourself = cli_args.load_vendored("btk_vendor_yourself", btk_root / "vendor/yourself.py")
        hosted = os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        nagoya_pin, = [row for row in ci_checks.BROWSER_FIXTURE_PINS if row[0] == "NagoyAction"]
        nagoya_source = ROOT / "build/browser-sources" / nagoya_pin[0] / nagoya_pin[2]
        try:
            with tempfile.TemporaryDirectory(prefix="pswb-sfx-") as directory:
                root = Path(directory)
                module = ui.js_source("sfx.js").encode("utf-8")
                (root / "js").mkdir()
                (root / "js/sfx.js").write_bytes(module)
                (root / "sfx.html").write_text(ui.render_document(
                    trusted_html=sfx.effect_html("tone", id="sfx-live", module_base=".", title="🔊 Sfx"),
                    css=ui.core_css()), encoding="utf-8")
                evidence["module_bytes"] = len(module)

                def processes(cdp):
                    try:
                        rows = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                    except Exception as error:
                        return {"error": type(error).__name__}
                    return {row["id"]: {"type": row["type"], "cpu_s": row["cpuTime"],
                                        "rss": yourself.process_resident_rss(row["id"])} for row in rows}

                def heap(cdp):
                    cdp.send("HeapProfiler.collectGarbage")
                    usage = cdp.send("Runtime.getHeapUsage")
                    return usage["usedSize"] + usage.get("embedderHeapUsedSize", 0)

                def rss_total(snapshot):
                    rows = [row["rss"] for row in snapshot.values()] if "error" not in snapshot else []
                    if not rows or not all(row["measured"] for row in rows):
                        return None
                    return sum(row["resident_rss_bytes"] for row in rows)

                with serve_static(root) as origin, sync_playwright() as playwright:
                    browser = ui.launch_chromium(playwright)
                    try:
                        context = browser.new_context()
                        context.route("**/*", lambda route: route.continue_()
                                      if route.request.url.startswith(origin + "/") else route.abort())
                        context.add_init_script(self.AUDIT)
                        page = context.new_page()
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto(origin + "/sfx.html")
                        page.wait_for_function("() => typeof document.querySelector('[data-sfx-play]').onclick === 'function'")
                        play, stop = page.locator("[data-sfx-play]"), page.locator("[data-sfx-stop]")
                        before = page.evaluate(self.READ)
                        # 🔇 nothing is created before the user presses Play
                        self.assertEqual((before["rows"], before["status"]), ([], ""))

                        pcdp, bcdp = context.new_cdp_session(page), browser.new_browser_cdp_session()
                        idle = {"heap": heap(pcdp), "processes": processes(bcdp)}
                        play.click()                                   # 👆 trusted input: real transient activation
                        page.wait_for_function("() => sfxContexts.length === 1 && sfxContexts[0].state === 'running'"
                                               " && sfxContexts[0].currentTime > 0.05")
                        play.click()                                   # 🔁 duplicate gesture init
                        page.wait_for_function("() => sfxAudit.clicks.length === 2")
                        running = page.evaluate(self.READ)
                        self.assertEqual(len(running["rows"]), 1, running)
                        self.assertEqual(running["states"], ["running"])
                        self.assertEqual(running["status"], "running")
                        self.assertEqual(running["rows"][0]["event"], {"type": "click", "trusted": True})
                        self.assertTrue(running["rows"][0]["activation"])
                        self.assertEqual([c["trusted"] for c in running["clicks"]], [True, True])
                        live = {"heap": heap(pcdp), "processes": processes(bcdp)}

                        stop.click()                                   # ⏹ dispose closes and releases
                        expect(page.locator("[data-sfx-status]")).to_have_text("stopped")
                        stopped = page.evaluate(self.READ)
                        self.assertEqual(stopped["states"], ["closed"])
                        released = {"heap": heap(pcdp), "processes": processes(bcdp)}

                        cycles = []
                        for cycle in range(4):                         # ♻️ re-init after release, repeatedly
                            play.click()
                            page.wait_for_function("n => sfxContexts.length === n && sfxContexts[n - 1].state === 'running'",
                                                   arg=cycle + 2)
                            stop.click()
                            expect(page.locator("[data-sfx-status]")).to_have_text("stopped")
                            expect(play).to_be_enabled()
                            seen = page.evaluate(self.READ)
                            cycles.append(seen["states"])
                            self.assertEqual(seen["states"], ["closed"] * (cycle + 2), seen)
                            self.assertTrue(all(row["event"] == {"type": "click", "trusted": True}
                                                for row in seen["rows"]), seen)
                        self.assertEqual(errors, [])

                        # 🧪 negative control: a script click is not a trusted input event, and the audit sees it.
                        synthetic = context.new_page()
                        synthetic.goto(origin + "/sfx.html")
                        synthetic.wait_for_function("() => typeof document.querySelector('[data-sfx-play]').onclick === 'function'")
                        synthetic.evaluate("() => document.querySelector('[data-sfx-play]').click()")
                        unprompted = synthetic.evaluate(self.READ)
                        self.assertEqual([c["trusted"] for c in unprompted["clicks"]], [False])
                        self.assertEqual(len(unprompted["rows"]), 1)
                        self.assertEqual(unprompted["rows"][0]["event"], {"type": "click", "trusted": False})
                        synthetic.evaluate("() => document.querySelector('[data-sfx-stop]').click()")
                        expect(synthetic.locator("[data-sfx-status]")).to_have_text("stopped")

                        resource = page.evaluate("""() => performance.getEntriesByType('resource')
                            .filter(e => e.name.endsWith('/js/sfx.js'))
                            .map(e => ({duration: e.duration, decoded: e.decodedBodySize}))""")
                        self.assertEqual(len(resource), 1, resource)
                        self.assertEqual(resource[0]["decoded"], len(module))
                        first = running["rows"][0]
                        self.assertIsNotNone(first["running"], first)
                        startup = {"module_fetch_ms": resource[0]["duration"],
                                   "click_to_context_ms": first["created"] - running["clicks"][0]["t"],
                                   "context_to_running_ms": first["running"] - first["created"]}
                        self.assertTrue(all(value >= 0 for value in startup.values()), startup)
                        evidence.update(lifecycle={"before": before, "running": running, "stopped": stopped,
                                                   "cycles": cycles, "synthetic_click": unprompted},
                                        startup_ms=startup, browser=browser.version)
                        pcdp.detach()
                        bcdp.detach()
                    finally:
                        browser.close()

                ram = {"js_heap_after_gc_bytes": {"idle": idle["heap"], "running": live["heap"],
                                                  "stopped": released["heap"]},
                       "js_heap_running_delta_bytes": live["heap"] - idle["heap"],
                       "process_rss_total_bytes": {key: rss_total(value["processes"])
                                                   for key, value in (("idle", idle), ("running", live),
                                                                      ("stopped", released))},
                       "processes": {"idle": idle["processes"], "running": live["processes"],
                                     "stopped": released["processes"]}}
                totals = ram["process_rss_total_bytes"]
                ram["process_rss_running_delta_bytes"] = (None if None in (totals["idle"], totals["running"])
                                                          else totals["running"] - totals["idle"])
                evidence["ram"] = ram
                cpu = None
                if "error" not in idle["processes"] and "error" not in released["processes"]:
                    # A process started inside the scope (an audio utility) counts from zero; one that
                    # exited before the last read is lost, so this can only undercount the processes.
                    cpu = sum(row["cpu_s"] - idle["processes"].get(pid, {"cpu_s": 0})["cpu_s"]
                              for pid, row in released["processes"].items())
                evidence["cpu_seconds"] = cpu
                if not hosted:
                    evidence["energy"] = {"estimated_joules": None, "reason": "not a GitHub-hosted runner"}
                elif cpu is None:
                    evidence["energy"] = {"estimated_joules": None, "reason": "browser process CPU time unavailable"}
                else:
                    identity = cli_args.load_vendored(
                        "pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
                    self.assertEqual(identity.git_blob_sha(nagoya_source.read_bytes()), nagoya_pin[3])
                    nagoya = cli_args.load_vendored("nagoyaction", nagoya_source)
                    vcpus = yourself.resource_facts()["usable_cpus"]
                    evidence["energy"] = {
                        **nagoya.ci_energy_estimate("ubuntu-latest", cpu_seconds=cpu, measured_vcpus=vcpus),
                        "provider": {"repository": "myon-bioinformatics/NagoyAction",
                                     "commit": nagoya_pin[1], "blob": nagoya_pin[3]},
                        "scope": "CPU seconds of every Chromium process from idle to stopped, "
                                 "including harness polling: an upper-bound estimate, not a measurement"}
                evidence["unmeasured"] = {
                    "physical_joules": "no power meter on hosted runners; only the CPU-time estimate above",
                    "acquisition_ms": "the module is served from loopback; network acquisition is not observed",
                    "per_node_audio_memory": "RSS and heap are process and isolate totals, not per AudioNode"}

                # 🎞️ README GIF from the same page, recorded by BrowserTestKit's evidence_gif.
                plan = [{"label": "🔊 Sfx ▶ ⏹ ▶ ⏹", "url": "/sfx.html", "viewport": "480x320", "steps": [
                    {"click": "[data-sfx-play]"}, {"wait": 300}, {"frame": "[data-sfx-status]"},
                    {"click": "[data-sfx-stop]"}, {"wait": 300}, {"frame": "[data-sfx-status]"},
                    {"click": "[data-sfx-play]"}, {"wait": 300}, {"click": "[data-sfx-stop]"}]}]
                receipt = evidence_gif.record(ROOT / "build/gradio-dom/sfx-lifecycle.gif", evidence_gif.check_plan(plan),
                                              plan=plan, serve_dir=root, width=480, height=320, executable="bundled")
                self.assertEqual(receipt["summary"], {"pass": 1, "fail": 0}, receipt["shots"])
                self.assertGreater(receipt["bytes"], 0)
                evidence["gif"] = {"path": "sfx-lifecycle.gif", "bytes": receipt["bytes"], "frames": receipt["frames"]}
            evidence["verified"] = True
            # 🧾 the cost line also goes to the job log, readable without downloading the artifact
            print("sfx cost:", json.dumps({key: evidence[key] for key in ("module_bytes", "startup_ms", "cpu_seconds")}
                                          | {"js_heap_running_delta_bytes": ram["js_heap_running_delta_bytes"],
                                             "process_rss_bytes": ram["process_rss_total_bytes"],
                                             "estimated_joules": evidence["energy"]["estimated_joules"],
                                             "energy_basis": evidence["energy"].get("energy_time_basis")}),
                  file=sys.stderr)
        finally:
            output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
