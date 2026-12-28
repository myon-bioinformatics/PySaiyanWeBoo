"""Sensory face provider boundary and existing Chromium/BlueProbe/BTK lane."""
from __future__ import annotations

import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import pysaiyanweboo as ui
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib.sensory_face import (
    SENSORY_FACE_PART_SCOPE,
    SENSES,
    default_sense_waveforms,
    render_sensory_face_page,
)
from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py

ROOT = Path(__file__).resolve().parents[1]


class SensoryFaceTests(unittest.TestCase):
    def setUp(self):
        # Sentinels verify the delegation contract, not an alternate metric or
        # drawing engine. Real providers are exercised by the existing browser lane.
        self.compare = mock.Mock(return_value={"l2_distance": 2.5,
                                               "cosine_similarity": 0.0, "peak_shift": 0})
        self.series = mock.Mock(side_effect=lambda x, y, **kw: {
            "data": [{"x": list(x), "y": list(y), **kw}], "layout": {}})
        self.options = dict(compare_waveforms=self.compare, series_figure=self.series,
                            renderer="./plotly.js", module_base=".")

    def test_renders_all_six_senses_and_delegates_only_at_assembly(self):
        waves = default_sense_waveforms()
        waves["sight"] = {"reference": [0.0], "observed": [2.5]}
        html = render_sensory_face_page(waveforms=waves, **self.options)
        for sense in SENSES:
            self.assertIn(f'data-sense-btn="{sense["id"]}"', html)
        scope = SENSORY_FACE_PART_SCOPE
        for key in ("sensory-face", "pupil-left", "pupil-right", "sense-ripple-outer", "wave-chart",
                    f"{scope}-part", f"{scope}-part-color", f"{scope}-reset-part", f"{scope}-reset-parts"):
            self.assertIn(f'id="{key}"', html)
        for part in round_face.round_face_parts():
            self.assertIn(f'value="{part["id"]}"', html)
        self.assertIn('fill="#fde68a"', html)
        self.assertIn('fill="#f87171"', html)
        for part in round_face.round_face_parts():
            for node in part["targets"]:
                self.assertIn(f'id="{node}"', html)
        self.assertIn('type="module"', html)
        self.assertIn("./plotly.js", html)
        for removed in ("computeMetrics(", "drawWave(", "wave-canvas", "getContext('2d')"):
            self.assertNotIn(removed, html)
        # 🔊 one Web Audio implementation (#602): the tone is the shared sfx.js, never a context of its own
        self.assertIn('import {Sfx} from "./js/sfx.js";', html)
        self.assertIn("await sfx.ready()", html)
        self.assertIn("sfx.tone(", html)
        for own in ("AudioContext", "createOscillator", "createGain"):
            self.assertNotIn(own, html)
        self.assertEqual(self.compare.call_count, 12)
        self.assertEqual(self.series.call_count, 12)
        self.assertEqual(self.compare.call_args_list[:2],
                         [mock.call([0.0], [0.0]), mock.call([0.0], [2.5])])
        self.assertEqual(self.series.call_args_list[0].kwargs["mode"], "markers")
        self.assertEqual(self.series.call_args_list[1].kwargs["mode"], "markers")

    def test_title_is_escaped_and_invalid_inputs_rejected(self):
        html = render_sensory_face_page(title='<script>alert(1)</script>', **self.options)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        for bad in ({"title": "   "}, {"initial_sense": "telepathy"},
                    {"renderer": "https://example.invalid/plotly.mjs"},
                    {"module_base": "https://example.invalid/pswb"}, {"module_base": None}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_sensory_face_page(**{**self.options, **bad})
        for pair in ({"reference": [], "observed": []},
                     {"reference": [0], "observed": [0, 1]}):
            waves = default_sense_waveforms()
            waves["sight"] = pair
            with self.assertRaises(ValueError):
                render_sensory_face_page(waveforms=waves, **self.options)
        self.compare.side_effect = ValueError("canonical nonfinite input")
        waves = default_sense_waveforms()
        waves["sight"]["observed"][0] = math.nan
        with self.assertRaises(ValueError):
            render_sensory_face_page(waveforms=waves, **self.options)


@unittest.skipUnless(os.environ.get("PSWB_SENSORY_BROWSER") == "1",
                     "opt-in integration: stage real providers and Chromium first")
class SensoryFaceBrowserTests(unittest.TestCase):
    def test_canonical_providers_and_browser_matrix(self):
        import pysaiyanweboo as ui
        from btk import serve_static
        from btklib.platform_adapter import layout_checkpoint
        from playwright.sync_api import sync_playwright, expect

        sources = ROOT / "build/browser-sources"
        for name in ("SciSeqInfSuites", "DRAgoWing", "BlueProbe"):
            sys.path.insert(0, str(sources / name))
            self.addCleanup(sys.path.remove, str(sources / name))
        import ssislib.waveform_compare as ssis
        import dragowing
        import blueprobe
        for provider, path in ((ssis, "SciSeqInfSuites/ssislib/waveform_compare.py"),
                               (dragowing, "DRAgoWing/dragowing.py"),
                               (blueprobe, "BlueProbe/blueprobe.py")):
            self.assertEqual(Path(provider.__file__).resolve(), (sources / path).resolve())

        waves = default_sense_waveforms()
        waves["sight"] = {"reference": [0.0], "observed": [2.5]}
        waves["touch"] = {"reference": [0.0, 0.0], "observed": [0.0, 0.0]}
        waves["hearing"] = {"reference": [-10.0, 10.0], "observed": [10.0, -10.0]}
        waves["smell"] = {"reference": [-1.470588, 1.470588], "observed": [-1.470589, 1.470589]}
        self.assertEqual(ssis.compare_waveforms([0.0], [2.5])["l2_distance"], 2.5)
        self.assertEqual(ssis.compare_waveforms([0.0], [0.0])["cosine_similarity"], 0.0)
        self.assertEqual(ssis.compare_waveforms([0.0, 0.0], [0.0, 0.0])["peak_shift"], 0)
        self.assertAlmostEqual(ssis.compare_waveforms([-10, 10], [10, -10])["cosine_similarity"], -1.0)
        options = dict(compare_waveforms=ssis.compare_waveforms, series_figure=dragowing.series_figure,
                       renderer="./plotly.js", module_base=".", waveforms=waves)
        for invalid in (math.nan, math.inf, True):
            bad = default_sense_waveforms()
            bad["sight"]["observed"][0] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                render_sensory_face_page(**{**options, "waveforms": bad})

        labels = tuple({**sense, "label": sense["label"] + " — " + "長いラベル" * 8}
                       if sense["id"] == "sight" else sense for sense in SENSES)
        selectors = [f'[data-sense-btn="{sense["id"]}"]' for sense in SENSES]
        ids = ("sensory-root", "sensory-face", "wave-chart", "toggle-wave-btn",
               "play-tone-btn", "m-l2", "m-cos", "m-shift")
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
            site = Path(directory)
            shutil.copyfile(ROOT / "build/browser-modules/plotly.js", site / "plotly.js")
            (site / "js").mkdir()
            (site / "js/sfx.js").write_text(sourceslib.js_source("sfx.js"), encoding="utf-8")
            from btklib.gif_recorder import launch_chromium
            browser = launch_chromium(pw)
            try:
                with serve_static(site) as origin:
                    for theme in ("github-like", "terminal"):
                        with mock.patch("pswlib.sensory_face.SENSES", labels):
                            document = render_sensory_face_page(theme=theme, **options)
                        (site / "lab.html").write_text(document, encoding="utf-8")
                        tree = blueprobe.HtmlTree(document)
                        self.assertEqual(len(tree.css("[data-sense-btn]")), 6)
                        self.assertFalse(tree.css("canvas"))
                        static_ids = [node.attributes["id"] for node in tree.css("[id]")]
                        self.assertEqual(len(static_ids), len(set(static_ids)))
                        for key in ids:
                            self.assertEqual(len(tree.css("#" + key)), 1)
                        for width in (320, 1280):
                            with self.subTest(theme=theme, width=width):
                                page = browser.new_page(viewport={"width": width, "height": 900})
                                errors = []
                                page.on("pageerror", lambda error: errors.append(str(error)))
                                page.route("**/*", lambda route: route.continue_()
                                           if route.request.url.startswith(origin + "/") else route.abort())
                                try:
                                    page.goto(origin + "/lab.html")
                                    root = page.locator("#sensory-root")
                                    chart = page.locator("#wave-chart")
                                    for sense in SENSES:
                                        sid = sense["id"]
                                        page.locator(f'[data-sense-btn="{sid}"]').click()
                                        for mode in ("observed", "reference"):
                                            if root.get_attribute("data-mode") != mode:
                                                page.locator("#toggle-wave-btn").click()
                                            expect(root).to_have_attribute("data-rendered-sense", sid)
                                            expect(root).to_have_attribute("data-rendered-mode", mode)
                                            expect(chart).to_have_attribute("aria-busy", "false")
                                            self.assertIsNone(root.get_attribute("data-render-error"))
                                            pair = waves[sid]
                                            expected = ssis.compare_waveforms(pair["reference"], pair[mode])
                                            self.assertAlmostEqual(float(root.get_attribute("data-l2")),
                                                                   expected["l2_distance"], places=8)
                                            self.assertAlmostEqual(float(root.get_attribute("data-cos")),
                                                                   expected["cosine_similarity"], places=8)
                                            self.assertEqual(int(root.get_attribute("data-peak-shift")),
                                                             expected["peak_shift"])
                                            expect(page.locator("#m-l2")).to_have_text(f'{expected["l2_distance"]:.4f}')
                                            expect(page.locator("#m-cos")).to_have_text(f'{expected["cosine_similarity"]:.4f}')
                                            rendered = chart.evaluate("""e => ({
                                                ys: e.data.map(t => Array.from(t.y)),
                                                xs: e.data.map(t => Array.from(t.x)),
                                                range: e._fullLayout.yaxis.range,
                                                color: e._fullLayout.font.color,
                                                computedColor: getComputedStyle(e).color
                                            })""")
                                            values = [pair["reference"]]
                                            if mode == "observed":
                                                values.append(pair["observed"])
                                            self.assertEqual(rendered["ys"], values)
                                            self.assertEqual(rendered["xs"], [list(range(len(v))) for v in values])
                                            self.assertLessEqual(rendered["range"][0], min(map(min, values)))
                                            self.assertGreaterEqual(rendered["range"][1], max(map(max, values)))
                                            self.assertEqual(rendered["color"], rendered["computedColor"])
                                            if sid == "sight":
                                                self.assertGreater(chart.locator(".scatterlayer .point").count(), 0)
                                            live = blueprobe.HtmlTree(page.content())
                                            self.assertEqual(live.css_first("#sensory-root").attributes["data-mode"], mode)
                                            self.assertEqual(len(live.css('[data-sense-btn][aria-pressed="true"]')), 1)
                                            for key in ids:
                                                self.assertEqual(len(live.css("#" + key)), 1)
                                            page.locator(".wave-panel").scroll_into_view_if_needed()
                                            receipt = layout_checkpoint(page, ["#wave-chart", "#sensory-root .metrics"],
                                                                        targets=[], duration_ms=100)
                                            self.assertTrue(receipt["ok"], receipt)
                                    page.locator("#sensory-root .tabs").scroll_into_view_if_needed()
                                    receipt = layout_checkpoint(page, selectors, duration_ms=100)
                                    self.assertTrue(receipt["ok"], receipt)
                                    page.locator("#sensory-root .controls").scroll_into_view_if_needed()
                                    receipt = layout_checkpoint(page, ["#toggle-wave-btn", "#play-tone-btn"], duration_ms=100)
                                    self.assertTrue(receipt["ok"], receipt)
                                    page.locator("#play-tone-btn").click()      # 🔊 the shared sfx.js, inside the click
                                    expect(root).to_have_attribute("data-audio-state", "played")
                                    self.assertEqual(page.evaluate("typeof globalThis.Plotly"), "undefined")
                                    self.assertFalse(errors, errors)
                                finally:
                                    page.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()