"""🎞️ Media: module mounting, pinned assets, PptxGenJS slides, gif.js, the PNG writer and visual baselines."""

import base64
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageSequence

import pysaiyanweboo
import pysaiyanweboo as ui
from pswlib.browser import mount_html
from pysaiyanweboo import classic_script, pptx_arrow_geometry, pptx_connector, pptx_presentation, remote_scripts, render_document
from support import node26, node_js, pswb_cli
from tools.check_visual_regression import compare, rgb_png

ROOT = Path(__file__).resolve().parents[1]


# ═══ 📦 browser module and remote script composition ═══════════════════════════════════════════════════


class BrowserScriptTests(unittest.TestCase):
    def test_remote_scripts_allowlist_is_explicit(self):
        self.assertEqual(remote_scripts("pptxgenjs"), (PPTX_URL,))
        with self.assertRaises(ValueError):
            remote_scripts()
        for name in ("missing.js", "plotly.js"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                remote_scripts(name)
        with self.assertRaises(ValueError):
            render_document(remote_scripts=("https://evil.test/library.js",))

    def test_rendering_does_not_acquire_the_module_or_remote_script(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('render must not fetch')):
            fragment = mount_html('div', id='chart', module='./assets/plotly.min.mjs',
                                  entry='renderFigure', args=[{'data': [{'type': 'bar', 'y': [1]}]}])
            document = render_document(trusted_html=fragment, remote_scripts=remote_scripts('pptxgenjs'))
        head, body = document.split('</head>', 1)
        self.assertIn(ui.remote_script_tag(PPTX_URL), head)
        self.assertIn('import * as provider from "./assets/plotly.min.mjs"', body)
        self.assertIn('provider["renderFigure"]', body)
        self.assertNotIn('window.Plotly', document)

    def test_classic_script_rejects_script_end_tag(self):
        with self.assertRaises(ValueError):
            classic_script("</script>")

    def test_cli_with_remote_scripts(self):
        run = pswb_cli("--trusted-html", "--with-remote-scripts", "pptxgenjs", stdin='<div id="slides"></div>', cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(PPTX_URL, run.stdout)
        self.assertIn(f'integrity="{PPTX_SRI}"', run.stdout)

    def test_module_document_without_optional_packages(self):
        code = (
            "from pswlib.browser import mount_html; from pysaiyanweboo import render_document; "
            "spec={'data':[{'type':'scatter','x':[1],'y':[2]}], 'layout':{'title':'</script>日本語'}}; "
            "print(render_document(trusted_html=mount_html('div', id='chart', "
            "module='./assets/plotly.min.mjs', entry='renderFigure', args=[spec], "
            "attrs={'class':'ui-panel'}, nonce='test-nonce')), end='')"
        )
        run = subprocess.run([sys.executable, "-S", "-c", code], text=True, capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        head, rest = run.stdout.split("</head>", 1)
        self.assertNotIn('<script', head)
        self.assertIn('class="ui-panel" id="chart"', rest)
        self.assertIn('<script type="module" nonce="test-nonce">', rest)
        self.assertIn('provider["renderFigure"]', rest)
        self.assertIn('&lt;/script&gt;', rest)
        self.assertNotIn('</script>日本語', rest)


class Response(io.BytesIO):
    status = 200


# ═══ 📌 pinned assets ═════════════════════════════════════════════════════════════════════════════════════
# Generic pinned-asset verification (SHA-256 hex or SRI) for pinned scripts.

RAW = b'console.log("pinned");\n'


class PinnedAssetTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('PSWB_PPTXGENJS_TEST_FILE'),
                         'npm pack pptxgenjs@4.0.1 bytes (package/dist/pptxgen.bundle.js) supplied explicitly')
    def test_actual_pptxgenjs_bundle_matches_pin(self):
        raw = Path(os.environ['PSWB_PPTXGENJS_TEST_FILE']).read_bytes()
        self.assertIs(ui.verify_remote_script('pptxgenjs', raw), raw)

    def test_sri_and_hex_pins_accept_exact_bytes(self):
        for algorithm in ('sha256', 'sha384', 'sha512'):
            pin = ui.sri(RAW, algorithm)
            self.assertTrue(pin.startswith(algorithm + '-'))
            self.assertIs(ui.verify_pinned_asset(RAW, pin), RAW)
        self.assertEqual(ui.sri(RAW), 'sha384-' + base64.b64encode(hashlib.sha384(RAW).digest()).decode())
        self.assertIs(ui.verify_pinned_asset(RAW, hashlib.sha256(RAW).hexdigest()), RAW)

    def test_mismatch_empty_size_and_type_fail_closed(self):
        with self.assertRaisesRegex(RuntimeError, r'^lib SHA-384 mismatch: '):
            ui.verify_pinned_asset(RAW + b' ', ui.sri(RAW), label='lib')
        with self.assertRaisesRegex(RuntimeError, r'SHA-256 mismatch: [0-9a-f]{64}$'):
            ui.verify_pinned_asset(RAW + b' ', hashlib.sha256(RAW).hexdigest())
        with self.assertRaisesRegex(RuntimeError, 'empty body'):
            ui.verify_pinned_asset(b'', ui.sri(RAW))
        with self.assertRaisesRegex(RuntimeError, '4 byte limit'):
            ui.verify_pinned_asset(RAW, ui.sri(RAW), max_bytes=4)
        with self.assertRaises(TypeError):
            ui.verify_pinned_asset(RAW.decode(), ui.sri(RAW))
        for pin in ('md5-abc', 'sha384-', 'sha256-' + base64.b64encode(b'short').decode(), 'A' * 64, None):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                ui.verify_pinned_asset(RAW, pin)
        for limit in (0, True, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                ui.verify_pinned_asset(RAW, ui.sri(RAW), max_bytes=limit)
        with self.assertRaises(TypeError):
            ui.sri('text')
        with self.assertRaises(ValueError):
            ui.sri(RAW, 'md5')

    def test_fetch_pinned_asset(self):
        pin = ui.sri(RAW)
        with patch('urllib.request.urlopen', return_value=Response(RAW)) as opener:
            self.assertEqual(ui.fetch_pinned_asset('https://cdn.example/lib.js', pin, timeout=5), RAW)
        self.assertEqual(opener.call_args.args[0].full_url, 'https://cdn.example/lib.js')
        self.assertEqual(opener.call_args.kwargs['timeout'], 5)
        with patch('urllib.request.urlopen', return_value=Response(b'other')):
            with self.assertRaisesRegex(RuntimeError, r'^https://cdn.example/lib.js SHA-384 mismatch'):
                ui.fetch_pinned_asset('https://cdn.example/lib.js', pin)
        for url, kwargs in (('http://cdn.example/lib.js', {}), ('https://cdn.example/lib.js', {'timeout': 0})):
            with self.subTest(url=url), self.assertRaises(ValueError):
                ui.fetch_pinned_asset(url, pin, **kwargs)
        with self.assertRaises(ValueError):
            ui.fetch_pinned_asset('https://cdn.example/lib.js', 'nope')

    def test_fetch_rejects_invalid_limits_before_network(self):
        for limit in (-2, -1, 0, True, 1.5, None):
            with self.subTest(limit=limit), patch('urllib.request.urlopen') as opener:
                with self.assertRaisesRegex(ValueError, 'positive integer'):
                    ui.fetch_pinned_asset('https://cdn.example/lib.js', ui.sri(RAW), max_bytes=limit)
                opener.assert_not_called()

    def test_remote_script_pins(self):
        url = ui.REMOTE_SCRIPT_NAMES['pptxgenjs']
        with patch.dict(ui.REMOTE_SCRIPT_INTEGRITY, {url: ui.sri(RAW)}):
            self.assertIs(ui.verify_remote_script('pptxgenjs', RAW), RAW)
            with self.assertRaisesRegex(RuntimeError, '^pptxgenjs SHA-384 mismatch'):
                ui.verify_remote_script('pptxgenjs', RAW + b'x')
        with self.assertRaises(ValueError):
            ui.verify_remote_script('left-pad', RAW)
        with self.assertRaisesRegex(ValueError, 'unknown remote script'):
            ui.verify_remote_script('plotly.js', RAW)
        for name, address in ui.REMOTE_SCRIPT_NAMES.items():
            with self.subTest(name=name):
                ui._parse_integrity(ui.REMOTE_SCRIPT_INTEGRITY[address])

    def test_cli_prints_sri_and_hex(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'lib.js'
        path.write_bytes(RAW)
        out = io.StringIO()
        with patch('sys.stdout', out):
            self.assertEqual(ui.main(['--sri', str(path)]), 0)
        self.assertEqual(out.getvalue(), f'{ui.sri(RAW)}\nsha256 {hashlib.sha256(RAW).hexdigest()}\n')
        with patch('sys.stderr', io.StringIO()), self.assertRaises(SystemExit):
            ui.main(['--sri', str(path) + '.missing'])


def test_shared_js_rounding_and_music_timing():
    import math

    assert ui._math_round(math.nextafter(0.5, 0.0)) == 0
    assert ui._math_round(0.5) == 1
    assert ui._math_round(-1.5) == -1
    assert ui.beat_micros(120) == 500_000
    assert ui.subdivision_micros(120, 3) == 166_667
    assert ui.duration_label(1_235_000) == "1.24 s"
    assert ui.duration_label(499_500) == "500 ms"
    assert ui.tap_tempo([0], 500_000)[1] == 120


# ═══ 🖼️ pptx presentation ════════════════════════════════════════════════════════════════════════════════
# PptxGenJS JSON slide specs and the line-plus-triangle arrow helper (stdlib only).

PPTX_URL = "https://cdn.jsdelivr.net/npm/pptxgenjs@4.0.1/dist/pptxgen.bundle.js"
PPTX_SRI = "sha384-qb0Xhi7LLYpvW1HCK6oMrmDLSY9sy7vwm6ZlV6KjtrlL9yg30+YN4neTwnmX+Kp8"


def _resolved(fragment: str, button_id: str = "download-pptx") -> dict:
    marker = f'<script type="application/json" id="{button_id}-spec">'
    start = fragment.index(marker) + len(marker)
    end = fragment.index("</script>", start)
    return json.loads(fragment[start:end])


class PptxPresentationTests(unittest.TestCase):
    def test_remote_script_pin_includes_sri(self):
        self.assertEqual(remote_scripts("pptxgenjs"), (PPTX_URL,))
        html = render_document(remote_scripts=remote_scripts("pptxgenjs"))
        head, body = html.split("</head>", 1)
        self.assertIn(f'src="{PPTX_URL}"', head)
        self.assertIn(f'integrity="{PPTX_SRI}"', head)
        self.assertIn('crossorigin="anonymous"', head)
        self.assertNotIn("pptxgen", body)
        with self.assertRaises(ValueError):
            remote_scripts("pptxgenjs", "missing.js")

    def test_side_by_side_edges_and_midpoint_head(self):
        source = {"x": 0.5, "y": 1.0, "w": 2.0, "h": 1.0}
        target = {"x": 4.0, "y": 1.0, "w": 2.0, "h": 1.0}
        geometry = pptx_arrow_geometry(source, target)
        self.assertEqual(geometry["mode"], "edge")
        self.assertEqual((geometry["x1"], geometry["y1"]), (2.5, 1.5))
        self.assertEqual((geometry["x2"], geometry["y2"]), (4.0, 1.5))
        self.assertEqual(geometry["midpoint"], {"x": 3.25, "y": 1.5})
        self.assertAlmostEqual(geometry["distance"], 1.5)
        self.assertEqual(geometry["rotate"], 90)
        reversed_geometry = pptx_arrow_geometry(target, source)
        self.assertEqual((reversed_geometry["x1"], reversed_geometry["x2"]), (4.0, 2.5))
        self.assertEqual(reversed_geometry["rotate"], 270)
        self.assertEqual(geometry["line"]["op"], "line")
        self.assertEqual(geometry["line"]["options"]["line"]["color"], "000000")
        self.assertEqual(geometry["head"]["options"]["fill"], {"type": "none"})
        self.assertEqual(geometry["head"]["options"]["line"]["color"], "000000")
        self.assertFalse(geometry["line"]["options"]["flipH"])
        head = geometry["head"]
        self.assertEqual(head["shape"], "triangle")
        self.assertAlmostEqual(head["options"]["x"] + head["options"]["w"] / 2, 3.25)
        self.assertAlmostEqual(head["options"]["y"] + head["options"]["h"] / 2, 1.5)
        encoded = json.dumps(geometry)
        for banned in ("endArrowType", "beginArrowType", "lineHead", "lineTail"):
            self.assertNotIn(banned, encoded)

    def test_vertical_and_diagonal_edges(self):
        above = {"x": 1.0, "y": 0.5, "w": 2.0, "h": 1.0}
        below = {"x": 1.0, "y": 3.5, "w": 2.0, "h": 1.0}
        vertical = pptx_arrow_geometry(above, below)
        self.assertEqual((vertical["x1"], vertical["y1"]), (2.0, 1.5))
        self.assertEqual((vertical["x2"], vertical["y2"]), (2.0, 3.5))
        self.assertEqual(vertical["rotate"], 180)
        self.assertEqual(vertical["midpoint"]["y"], 2.5)

        offset = pptx_arrow_geometry({"x": 0, "y": 0, "w": 2, "h": 1}, {"x": 3, "y": 3, "w": 2, "h": 1})
        self.assertEqual(offset["y1"], 1)
        self.assertEqual(offset["y2"], 3)
        self.assertEqual(offset["rotate"], 135)
        self.assertAlmostEqual(offset["midpoint"]["x"], (offset["x1"] + offset["x2"]) / 2)
        self.assertAlmostEqual(offset["midpoint"]["y"], (offset["y1"] + offset["y2"]) / 2)

        sideways = pptx_arrow_geometry({"x": 0, "y": 0, "w": 2, "h": 1}, {"x": 5, "y": 0.5, "w": 2, "h": 1})
        self.assertEqual(sideways["x1"], 2)
        self.assertEqual(sideways["x2"], 5)

    def test_edge_mode_rejects_overlap_touch_and_shared_center(self):
        left = {"x": 0, "y": 0, "w": 3, "h": 2}
        overlap = {"x": 2, "y": 0, "w": 3, "h": 2}
        with self.assertRaises(ValueError):
            pptx_arrow_geometry(left, overlap)
        touching = {"x": 3, "y": 0, "w": 2, "h": 2}
        with self.assertRaises(ValueError):
            pptx_arrow_geometry(left, touching)
        outer = {"x": 0, "y": 0, "w": 10, "h": 10}
        inner = {"x": 6, "y": 4, "w": 2, "h": 2}
        with self.assertRaises(ValueError):
            pptx_arrow_geometry(outer, inner, mode="edge")
        contained = pptx_arrow_geometry(outer, inner, mode="center")
        self.assertEqual(contained["mode"], "center")
        self.assertGreater(contained["distance"], 0)
        with self.assertRaises(ValueError):
            pptx_arrow_geometry({"x": 0, "y": 0, "w": 4, "h": 4}, {"x": 1, "y": 1, "w": 2, "h": 2}, mode="center")

    def test_center_mode_line_is_behind_objects(self):
        spec = {
            "fileName": "flow.pptx",
            "slides": [{
                "items": [
                    {"id": "a", "kind": "shape", "shape": "rect", "x": 0.5, "y": 1, "w": 2, "h": 1},
                    {"id": "b", "kind": "shape", "shape": "ellipse", "x": 4, "y": 1, "w": 2, "h": 1},
                    pptx_connector("a", "b", mode="center"),
                ],
            }],
        }
        fragment = pptx_presentation(spec)
        runtime = fragment.rsplit("<script>", 1)[1].split("</script>", 1)[0]
        self.assertIn("(slideSpec.items||[])", runtime)
        self.assertNotIn("slideSpec.back||", runtime)
        self.assertNotIn("slideSpec.front", runtime)
        slide = _resolved(fragment)["slides"][0]
        self.assertEqual(set(slide), {"items"})
        kinds = [item.get("shape") if item["op"] == "shape" else item["op"] for item in slide["items"]]
        self.assertEqual(kinds, ["line", "triangle", "rect", "ellipse"])
        self.assertEqual(slide["items"][0]["options"]["x"], 1.5)
        self.assertEqual(slide["items"][0]["options"]["w"], 3.5)
        self.assertEqual(slide["items"][1]["shape"], "triangle")
        self.assertEqual(slide["items"][1]["options"]["rotate"], 90)

    def test_center_connectors_lead_the_list_and_edge_connectors_stay_put(self):
        spec = {
            "slides": [{
                "items": [
                    {"id": "a", "kind": "shape", "shape": "rect", "x": 0.5, "y": 1, "w": 2, "h": 1},
                    pptx_connector("a", "b", mode="center", color="111111"),
                    {"id": "b", "kind": "shape", "shape": "ellipse", "x": 4, "y": 1, "w": 2, "h": 1},
                    pptx_connector("b", "c"),
                    {"id": "c", "kind": "shape", "shape": "rect", "x": 2, "y": 3.2, "w": 2, "h": 1},
                    pptx_connector("a", "c", mode="center", color="222222"),
                ],
            }],
        }
        slide = _resolved(pptx_presentation(spec))["slides"][0]
        kinds = [item.get("shape") if item["op"] == "shape" else item["op"] for item in slide["items"]]
        self.assertEqual(kinds, [
            "line", "triangle", "line", "triangle",
            "rect", "ellipse", "line", "triangle", "rect",
        ])
        self.assertEqual(slide["items"][0]["options"]["line"]["color"], "111111")
        self.assertEqual(slide["items"][1]["options"]["line"]["color"], "111111")
        self.assertEqual(slide["items"][2]["options"]["line"]["color"], "222222")
        self.assertEqual(slide["items"][3]["options"]["line"]["color"], "222222")
        self.assertEqual(slide["items"][4]["shape"], "rect")
        self.assertEqual(slide["items"][5]["shape"], "ellipse")
        self.assertEqual(slide["items"][6]["op"], "line")
        self.assertEqual(slide["items"][8]["shape"], "rect")
        with self.assertRaises(ValueError):
            pptx_presentation({"slides": [{"back": [], "items": [], "front": []}]})

    def test_edge_connector_expands_inside_the_spec(self):
        spec = {
            "slides": [{
                "background": {"color": "#eef2ff"},
                "items": [
                    {"id": "a", "kind": "text", "text": "A", "x": 0.5, "y": 1, "w": 2, "h": 1,
                     "options": {"align": "center", "shape": "roundRect"}},
                    {"id": "b", "kind": "text", "text": "B", "x": 4, "y": 1, "w": 2, "h": 1},
                    pptx_connector("a", "b"),
                    {"kind": "table", "rows": [["Step", "Note"], ["1", "Generic"]],
                     "x": 0.5, "y": 3, "w": 4, "h": 1.2,
                     "options": {"colW": [2, 2], "border": {"color": "CCCCCC", "pt": 0.5}}},
                    {"kind": "image", "data": "image/png;base64,aaaa", "x": 5, "y": 3, "w": 1, "h": 1},
                    {"kind": "line", "x": 0.5, "y": 4.5, "w": 3, "h": -1,
                     "options": {"line": {"color": "112233", "width": 1, "dashType": "dash"}}},
                ],
            }],
        }
        fragment = pptx_presentation(spec, label="Save deck")
        self.assertIn(">Save deck<", fragment)
        self.assertIn("writeFile", fragment)
        self.assertIn("PptxGenJS", fragment)
        self.assertNotIn("endArrowType", fragment)
        deck = _resolved(fragment)
        slide = deck["slides"][0]
        self.assertEqual(slide["background"]["color"], "EEF2FF")
        self.assertNotIn("back", slide)
        self.assertNotIn("front", slide)
        kinds = [item.get("shape") if item["op"] == "shape" else item["op"] for item in slide["items"]]
        self.assertEqual(kinds, ["text", "text", "line", "triangle", "table", "image", "line"])
        self.assertEqual(slide["items"][2]["options"]["x"], 2.5)
        self.assertEqual(slide["items"][4]["rows"][0][0]["text"], "Step")
        self.assertEqual(slide["items"][5]["options"]["data"], "image/png;base64,aaaa")
        diagonal = slide["items"][6]["options"]
        self.assertTrue(diagonal["flipH"])
        self.assertEqual(diagonal["line"]["dashType"], "dash")
        self.assertNotIn("auto", deck)
        self.assertTrue(_resolved(pptx_presentation({"slides": [{"items": []}]}, auto=True))["auto"])
        self.assertIn('nonce="nonce-1"', pptx_presentation({"slides": [{"items": []}]}, nonce="nonce-1"))

    def test_common_pptx_style_contract_preserves_item_specific_options(self):
        position = {"x": 0, "y": 0, "w": 2, "h": 1}
        common = {"fontSize": 18, "fontFace": "Meiryo", "bold": True, "color": "#123abc",
                  "align": "right", "fill": {"color": "#010203", "transparency": 12}}
        expected = {**common, "color": "123ABC", "fill": {"color": "010203", "transparency": 12.0}}
        line = {"color": "#445566", "width": 2}
        text = {"kind": "text", "text": "A", **position,
                "options": {**common, "italic": True, "valign": "middle", "margin": 0.25,
                            "shape": "roundRect", "line": line}}
        table = {"kind": "table", "rows": [[{"text": "B", "options": common}]], **position,
                 "options": {**common, "valign": "middle", "margin": 0.25, "colW": [2]}}
        shape = {"kind": "shape", "shape": "rect", **position,
                 "options": {"fill": common["fill"], "line": line, "rectRadius": 0.2, "rotate": -45}}
        items = _resolved(pptx_presentation({"slides": [{"items": [text, table, shape]}]}))["slides"][0]["items"]
        for opts in (items[0]["options"], items[1]["options"], items[1]["rows"][0][0]["options"]):
            self.assertEqual({key: opts[key] for key in expected}, expected)
        self.assertEqual(items[0]["options"]["shape"], "roundRect")
        self.assertEqual(items[1]["options"]["colW"], [2.0])
        self.assertEqual(items[2]["options"]["fill"], expected["fill"])
        self.assertEqual(items[0]["options"]["line"], items[2]["options"]["line"])
        self.assertEqual(items[2]["options"]["rotate"], -45)
        for bad in ({"fontSize": True}, {"align": "diagonal"}, {"fill": {"color": "invalid"}}):
            for item in ({**text, "options": bad}, {**table, "options": bad},
                         {**table, "rows": [[{"text": "B", "options": bad}]]}):
                with self.subTest(bad=bad, kind=item["kind"]), self.assertRaises(ValueError):
                    pptx_presentation({"slides": [{"items": [item]}]})
        # Shared validation does not permit table/cell/shape-only fields in unrelated items.
        for item in ({**text, "options": {"colW": 1}}, {**shape, "options": {"fontSize": 12}},
                     {**table, "rows": [[{"text": "B", "options": {"valign": "middle"}}]]}):
            with self.subTest(kind=item["kind"]), self.assertRaisesRegex(ValueError, "unknown"):
                pptx_presentation({"slides": [{"items": [item]}]})

    def test_rejects_invalid_specs_and_builtin_arrows(self):
        with self.assertRaises(ValueError):
            pptx_presentation([])
        with self.assertRaises(ValueError):
            pptx_presentation({"slides": []})
        with self.assertRaises(ValueError):
            pptx_presentation({"slides": [{"items": [{"kind": "text", "text": "A", "x": 0, "y": 0, "w": 1, "h": 1},
                                                     {"kind": "connector", "from": "missing", "to": "also"}]}]})
        with self.assertRaises(ValueError):
            pptx_connector("box", "box")
        with self.assertRaises(ValueError):
            pptx_presentation({"slides": [{"items": [
                {"id": "a", "kind": "shape", "shape": "rect", "x": 0, "y": 0, "w": 1, "h": 1},
                {"id": "a", "kind": "text", "text": "A", "x": 2, "y": 0, "w": 1, "h": 1},
            ]}]})
        with self.assertRaises(ValueError):
            pptx_presentation({"slides": [{"items": [
                {"kind": "line", "x": 0, "y": 0, "w": 1, "h": 0, "options": {"line": {"endArrowType": "triangle"}}},
            ]}]})
        with self.assertRaises(ValueError):
            pptx_presentation({"slides": [{"items": [
                {"kind": "image", "path": "http://example.test/a.png", "x": 0, "y": 0, "w": 1, "h": 1},
            ]}]})

    def test_slide_text_cannot_break_out_of_the_script(self):
        hostile = '</ScRiPt><script>alert(1)</script>&\u2028\u2029'
        fragment = pptx_presentation(
            {"author": hostile, "slides": [{"items": [
                {"kind": "text", "text": hostile, "x": 0.2, "y": 0.2, "w": 2, "h": 0.5},
            ]}]},
            label='<script>alert(1)</script>',
        )
        payload, after_json = fragment.split('id="download-pptx-spec">', 1)[1].split("</script>", 1)
        runtime = after_json.split("</script>", 1)[0]
        self.assertNotIn("<", payload)
        self.assertNotIn("\u2028", payload)
        self.assertNotIn("\u2029", payload)
        self.assertNotIn("alert(1)", runtime)
        self.assertIn("writeFile", runtime)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", fragment)
        resolved = _resolved(fragment)
        self.assertEqual(resolved["slides"][0]["items"][0]["text"], hostile)
        self.assertEqual(resolved["author"], hostile)

    def test_generated_objects_default_to_black_meiryo_and_no_fill(self):
        spec = {"slides": [{"items": [
            {"id": "a", "kind": "text", "text": "A", "x": 0.4, "y": 0.4, "w": 2, "h": 0.8},
            {"id": "b", "kind": "shape", "shape": "rect", "x": 3, "y": 0.4, "w": 2, "h": 0.8,
             "options": {"fill": {"color": "EEEEEE"}, "line": {"width": 2}}},
            {"kind": "text", "text": "Override", "x": 0.4, "y": 1.6, "w": 2, "h": 0.6,
             "options": {"color": "FF0000", "fontFace": "メイリオ", "fill": {"color": "AABBCC"}}},
            {"kind": "line", "x": 0.4, "y": 2.6, "w": 2, "h": 0},
            pptx_connector("a", "b", color="112233"),
            {"kind": "table", "rows": [["Name", {"text": "Value", "options": {"bold": True, "color": "0000FF"}}]],
             "x": 0.4, "y": 3.2, "w": 4, "h": 1},
        ]}]}
        slide = _resolved(pptx_presentation(spec))["slides"][0]
        text = slide["items"][0]["options"]
        self.assertEqual(text["color"], "000000")
        self.assertEqual(text["fontFace"], "Meiryo")
        self.assertEqual(text["fill"], {"type": "none"})
        self.assertEqual(text["line"]["color"], "000000")
        shape = slide["items"][1]["options"]
        self.assertEqual(shape["fill"], {"color": "EEEEEE"})
        self.assertEqual(shape["line"]["color"], "000000")
        self.assertEqual(shape["line"]["width"], 2)
        override = slide["items"][2]["options"]
        self.assertEqual(override["color"], "FF0000")
        self.assertEqual(override["fontFace"], "メイリオ")
        self.assertEqual(override["fill"], {"color": "AABBCC"})
        self.assertEqual(override["line"]["color"], "000000")
        self.assertEqual(slide["items"][3]["options"]["line"]["color"], "000000")
        connector_line = slide["items"][4]["options"]["line"]
        connector_head = slide["items"][5]["options"]
        self.assertEqual(connector_line["color"], "112233")
        self.assertEqual(connector_head["fill"], {"type": "none"})
        self.assertEqual(connector_head["line"]["color"], "112233")
        self.assertLess(
            next(index for index, item in enumerate(slide["items"]) if item["op"] == "line" and item["options"]["line"]["color"] == "112233"),
            next(index for index, item in enumerate(slide["items"]) if item["op"] == "table"),
        )
        table = slide["items"][6]
        self.assertEqual(table["options"]["fontFace"], "Meiryo")
        self.assertEqual(table["options"]["color"], "000000")
        self.assertEqual(table["options"]["fill"], {"type": "none"})
        self.assertEqual(table["options"]["border"], {"color": "000000", "pt": 1.25})
        self.assertEqual(table["rows"][0][0]["options"]["fontFace"], "Meiryo")
        self.assertEqual(table["rows"][0][0]["options"]["color"], "000000")
        self.assertEqual(table["rows"][0][1]["options"]["color"], "0000FF")
        self.assertTrue(table["rows"][0][1]["options"]["bold"])
        self.assertEqual(table["rows"][0][1]["options"]["fontFace"], "Meiryo")

    def test_python_source_does_not_assemble_office_xml(self):
        """No Office XML in pysaiyanweboo.py: 🐍 the studio's deck goes through Ironmate's ``page_ooxml.deck_pptx`` (vendored in pswlib/),
        and one part is set apart, 🏭 the page's copy of that writer in js/slide-deck.js, which must write the same bytes."""
        source = (ROOT / "pysaiyanweboo.py").read_text(encoding="utf-8")
        start = source.index('\n_JS["slide-deck.js"] = ')
        stop = source.index('"""\n', source.index('r"""', start))
        studio, source = source[start:stop], source[:start] + source[stop:]
        for marker in ("p:spTree", "a:xfrm", "[Content_Types]", "ppt/slides"):
            self.assertNotIn(marker, source)
            self.assertIn(marker, studio)                                        # the page's writer is where it says it is
        self.assertIn("page_ooxml.deck_pptx(", source)

    def test_cli_and_one_liner_without_extra_packages(self):
        fragment = pptx_presentation({"slides": [{"items": [
            {"kind": "text", "text": "Hello", "x": 0.5, "y": 0.5, "w": 3, "h": 0.5},
        ]}]})
        run = pswb_cli("--trusted-html", "--with-remote-scripts", "pptxgenjs", stdin=fragment, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(PPTX_SRI, run.stdout)
        self.assertIn("writeFile", run.stdout)
        code = (
            "from pysaiyanweboo import pptx_connector, pptx_presentation, render_document, remote_scripts; "
            "spec={'slides':[{'items':["
            "{'id':'a','kind':'shape','shape':'rect','x':0.5,'y':1,'w':2,'h':1},"
            "{'id':'b','kind':'shape','shape':'rect','x':4,'y':1,'w':2,'h':1},"
            "pptx_connector('a','b')"
            "]}]}; "
            "print(render_document(trusted_html=pptx_presentation(spec), "
            "remote_scripts=remote_scripts('pptxgenjs')), end='')"
        )
        run = subprocess.run([sys.executable, "-S", "-c", code], text=True, capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        head, rest = run.stdout.split("</head>", 1)
        self.assertIn("pptxgen.bundle.js", head)
        self.assertIn("triangle", rest)


# ═══ 🎞️ gif ══════════════════════════════════════════════════════════════════════════════════════════════
# gif.js: the encoder in Node, its GIFs read back in Python (the blocks walked here, the pixels decoded by Pillow); the recorder page Python builds for a browser driver.


def walk(data: bytes) -> dict:
    """The blocks of a GIF89a with one global table: the screen, loop and comment, and each frame's rectangle, delay (cs), disposal, transparency and LZW code size."""
    assert data[:6] == b"GIF89a"
    width, height, packed = struct.unpack_from("<HHB", data, 6)
    assert packed & 0x80, "global colour table"
    out, gce, p = {"W": width, "H": height, "loop": None, "comment": None, "frames": []}, None, 13 + (2 << (packed & 7)) * 3

    def blocks():
        nonlocal p
        parts = []
        while data[p]:
            parts.append(data[p + 1:p + 1 + data[p]])
            p += 1 + data[p]
        p += 1
        return parts

    while (b := data[p]) != 0x3B:
        p += 1
        if b == 0x21:
            label = data[p]
            p += 1
            parts = blocks()
            if label == 0xF9:
                gce = {"disposal": parts[0][0] >> 2 & 7, "transparent": bool(parts[0][0] & 1), "delay": parts[0][1] | parts[0][2] << 8}
            elif label == 0xFF and parts[0] == b"NETSCAPE2.0":
                out["loop"] = parts[1][1] | parts[1][2] << 8
            elif label == 0xFE:
                out["comment"] = b"".join(parts).decode("latin-1")
            continue
        assert b == 0x2C, "image descriptor"
        x, y, w, h, flags = struct.unpack_from("<HHHHB", data, p)
        assert flags & 0xC0 == 0 and w > 0 and h > 0 and x + w <= width and y + h <= height, "no local table, not interlaced, inside the screen"
        out["frames"].append({"rect": [x, y, w, h], "min": data[p + 9], **(gce or {"disposal": 0, "transparent": False, "delay": 0})})
        start = p + 9
        p += 10
        blocks()
        check_lzw(data[start:p], w * h)
        gce = None
    return out


def pictures(data: bytes) -> list[bytes]:
    """Every frame as Pillow composes it, as RGB bytes."""
    with Image.open(io.BytesIO(data)) as image:
        return [frame.convert("RGB").tobytes() for frame in ImageSequence.Iterator(image)]


def check_lzw(block: bytes, count: int) -> None:
    """Check framing, codes, EOI and pixel count; Pillow alone decodes the pixels.

    Pillow can stop after enough pixels even when EOI is missing. Track only
    dictionary entry lengths to preserve the old decoder's strict checks.
    """
    assert block and 2 <= block[0] <= 8, "LZW minimum code size"
    data, p = bytearray(), 1
    while True:
        assert p < len(block), "LZW sub-block terminator"
        n = block[p]
        p += 1
        if not n:
            break
        assert p + n <= len(block), "truncated LZW sub-block"
        data.extend(block[p:p + n])
        p += n
    assert p == len(block), "trailing LZW bytes"
    clear, bit, produced, previous = 1 << block[0], 0, 0, None
    lengths, size = [1] * clear + [0, 0], block[0] + 1
    while True:
        assert bit + size <= len(data) * 8, "LZW stream ended without EOI"
        code = sum(((data[(bit + i) // 8] >> ((bit + i) % 8)) & 1) << i for i in range(size))
        bit += size
        if code == clear:
            lengths, size, previous = [1] * clear + [0, 0], block[0] + 1, None
            continue
        if code == clear + 1:
            assert produced == count, "LZW pixel count"
            return
        assert code < len(lengths) or code == len(lengths) and previous is not None, "invalid LZW code"
        length = lengths[code] if code < len(lengths) else previous + 1
        produced += length
        assert produced <= count, "LZW pixel count"
        if previous is not None and len(lengths) < 4096:
            lengths.append(previous + 1)
        previous = length
        if len(lengths) == 1 << size and size < 12:
            size += 1


def lzw_indices(block: bytes, count: int) -> list[int]:
    """Pillow's reading of an LZW image block (code size byte, sub-blocks, terminator) put in a one-frame GIF with a 2**size, non-grey table."""
    check_lzw(block, count)
    size = block[0]
    width = next(d for d in range(min(count, 65535), 0, -1) if count % d == 0 and count // d <= 65535)
    table = bytes(v for i in range(1 << size) for v in (i & 255, 255 - (i & 255), 128))
    data = (b"GIF89a" + struct.pack("<HHBBB", width, count // width, 0x80 | ((1 << size).bit_length() - 2), 0, 0) + table
            + b"\x2c" + struct.pack("<HHHHB", 0, 0, width, count // width, 0) + block + b"\x3b")
    with Image.open(io.BytesIO(data)) as image:
        assert image.mode == "P"
        return list(image.tobytes())


def rgb(width: int, height: int, color) -> bytearray:
    return bytearray(bytes(color) * (width * height))


def paint(image: bytearray, width: int, xs: range, ys: range, color) -> bytearray:
    for y in ys:
        for x in xs:
            image[(y * width + x) * 3:(y * width + x) * 3 + 3] = bytes(color)
    return image


@pytest.fixture(scope="module")
def encoded():
    # Node only encodes: each case prints its GIF (base64) and the encoder's report; Python judges what came out.
    gif_js = r"""const G=require('./js/gif.js');
let seed=7;const rand=()=>((seed=(Math.imul(seed,1103515245)+12345)>>>0)>>>8)/16777216;
const b64=bytes=>Buffer.from(bytes).toString('base64'),gif=r=>({bytes:b64(r.bytes),report:r.report});
const solid=(w,h,c)=>{const a=new Uint8Array(w*h*4);for(let i=0;i<a.length;i+=4){a[i]=c[0];a[i+1]=c[1];a[i+2]=c[2];a[i+3]=255}return a};
const error=f=>{try{f();return null}catch(e){return e.message}};
const out={};
// LZW: noise (many clears), one long run (table fills with growing strings), the smallest code size, one pixel.
out.lzw=[['noise',8,Array.from({length:150000},()=>rand()*256|0)],['run',8,new Array(200000).fill(0)],['two-bit',2,Array.from({length:50000},()=>rand()*4|0)],['one',3,[5]]]
 .map(([name,min,values])=>({name,min,values:b64(Uint8Array.from(values)),block:b64(G.lzw(Uint8Array.from(values),min))}));
// Exact colours, a merged repeat, a delta frame with transparency, delays that keep the timeline.
{const W=40,H=30,a=solid(W,H,[236,240,244]);
 for(let y=0;y<10;y++)for(let x=0;x<20;x++){const p=(y*W+x)*4;a[p]=28;a[p+1]=92;a[p+2]=32}
 const c=a.slice();for(let y=12;y<17;y++)for(let x=25;x<30;x++){const p=(y*W+x)*4;c[p]=200;c[p+1]=20;c[p+2]=24}
 const e=new G.Encoder({width:W,height:H}),added=[e.add({data:a},1000),e.add({data:a.slice()},500)];
 e.add({data:c},33);e.add({data:a},33);e.add({data:c},1034);
 const r=e.encode({comment:'pysaiyanweboo gif.js test'});
 out.timeline={added,...gif(r),again:b64(e.encode({comment:'pysaiyanweboo gif.js test'}).bytes)===b64(r.bytes)}}
// More colours than a palette holds.
{const W=64,H=64,a=new Uint8Array(W*H*4);
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){const p=(y*W+x)*4;if(y<16){a[p]=250;a[p+1]=250;a[p+2]=250}else{a[p]=x*4;a[p+1]=y*4;a[p+2]=(x*y)&255}a[p+3]=255}
 const e=new G.Encoder({width:W,height:H});e.add({data:a},100);out.palette=gif(e.encode())}
// A byte budget: fewer colours first, then a burst loses inner frames.
{const W=48,H=48,e=new G.Encoder({width:W,height:H});e.add({data:solid(W,H,[255,255,255])},500);
 for(let k=0;k<9;k++){const f=new Uint8Array(W*H*4);for(let i=0;i<f.length;i+=4){f[i]=rand()*256;f[i+1]=rand()*256;f[i+2]=rand()*256;f[i+3]=255}e.add({data:f},100,{group:1})}
 const free=e.encode();out.budget={free:gif(free),tight:gif(e.encode({maxBytes:Math.round(free.report.bytes/4)})),impossible:e.encode({maxBytes:100}).report}}
// Distinct RGB values in one 6-bit bucket.
{const e=new G.Encoder({width:2,height:1}),a=Uint8Array.from([100,100,100,255,101,102,103,255]),b=Uint8Array.from([101,102,103,255,101,102,103,255]);
 const added=[e.add(a,100),e.add(b,200),e.add(b,300)];out.bucket={added,...gif(e.encode())}}
// 255 distinct colours take the exact path; the 256th the bounded quantizer.
out.colors=[255,256].map(count=>{const a=new Uint8Array(count*4);for(let i=0;i<count;i++)a.set([i,100,101,255],i*4);
 const e=new G.Encoder({width:count,height:1});e.add(a,100);return{count,...gif(e.encode()),reduced:e.encode({colors:2}).report}});
// Long holds, merged holds and the 1 cs remainder, even over budget.
out.holds=[655350,655360,700000,1310710].map(total=>{const e=new G.Encoder({width:1,height:1}),a=solid(1,1,[101,102,103]);e.add(a,total/2);e.add(a,total/2);return{total,...gif(e.encode({maxBytes:1}))}});
{const e=new G.Encoder({width:1,height:1});e.add(solid(1,1,[0,0,0]),Infinity);out.errors={infinite:error(()=>e.encode()),empty:error(()=>new G.Encoder({width:2,height:2}).encode())}}
out.base64=G.toBase64(G.fromBase64('R0lGODlh'));
console.log(JSON.stringify(out));"""
    node26() or pytest.skip("run_node requires Node 26+")
    return json.loads(node_js(gif_js).stdout)


def unpack(case):
    data = base64.b64decode(case["bytes"])
    return walk(data), pictures(data)


def test_lzw_blocks_decode_to_their_indices(encoded):
    for case in encoded["lzw"]:
        values, block = base64.b64decode(case["values"]), base64.b64decode(case["block"])
        assert block[0] == case["min"], case["name"]
        assert lzw_indices(block, len(values)) == list(values), case["name"]


@pytest.mark.parametrize(("block", "count", "message"), [
    (b"\x02\x01\x04\x00", 1, "without EOI"),
    (b"\x02\x02\x44", 1, "truncated LZW sub-block"),
    (b"\x02\x02\x44\x01", 1, "sub-block terminator"),
    (b"\x02\x02\x7c\x01\x00", 1, "invalid LZW code"),
    (b"\x02\x02\x44\x01\x00", 2, "pixel count"),
])
def test_corrupt_lzw_is_rejected(block, count, message):
    with pytest.raises(AssertionError, match=message):
        lzw_indices(block, count)


def test_exact_colours_merged_repeats_delta_frames_and_the_timeline(encoded):
    t = encoded["timeline"]
    g, frames = unpack(t)
    a = paint(rgb(40, 30, (236, 240, 244)), 40, range(20), range(10), (28, 92, 32))
    c = paint(bytearray(a), 40, range(25, 30), range(12, 17), (200, 20, 24))
    assert t["added"] == [True, False]                                    # looks the same: the first frame lasts longer
    assert (g["W"], g["H"], g["loop"], g["comment"]) == (40, 30, 0, "pysaiyanweboo gif.js test")
    assert [f["delay"] for f in g["frames"]] == [150, 3, 4, 103]          # rounded on the timeline: 1533 → 153, 1566 → 157
    assert sum(f["delay"] for f in g["frames"]) == round((1000 + 500 + 33 + 33 + 1034) / 10)
    assert frames == [bytes(a), bytes(c), bytes(a), bytes(c)]
    assert g["frames"][1]["rect"] == [25, 12, 5, 5]
    assert all(f["disposal"] == 1 for f in g["frames"]) and not g["frames"][0]["transparent"]
    assert (t["report"]["colors"], t["report"]["merged"], t["report"]["frames"]) == (3, 1, 4)
    assert g["frames"][0]["min"] == 2                                     # 3 colours + transparent slot: 2-bit codes
    assert t["again"]                                                     # same frames, same bytes


def test_more_colours_than_a_palette_holds(encoded):
    p = encoded["palette"]
    want = bytes(v for y in range(64) for x in range(64) for v in ((250, 250, 250) if y < 16 else (x * 4, y * 4, (x * y) & 255)))
    got = unpack(p)[1][0]
    assert p["report"]["colors"] <= 255 < p["report"]["buckets"]
    errors = [abs(u - v) for u, v in zip(got, want)]
    assert sum(errors) / len(errors) < 7.5 and max(errors) < 48          # Pillow 12 MEDIANCUT here: 7.5 / 52
    assert got[:3] == bytes((250, 250, 250))


def test_a_byte_budget_drops_colours_then_inner_frames(encoded):
    b = encoded["budget"]
    free, tight = b["free"]["report"], b["tight"]["report"]
    assert tight["colors"] < free["colors"] and tight["thin"] > 0 and tight["frames"] < free["frames"]
    assert tight["bytes"] < free["bytes"] and tight["attempts"] > 1
    assert sum(f["delay"] for f in unpack(b["tight"])[0]["frames"]) == 140   # dropped frames give their time to the kept ones
    assert len(unpack(b["free"])[1]) == 10
    impossible = b["impossible"]
    assert impossible["overBudget"] and impossible["colors"] == 16 and impossible["thin"] == 3


def test_distinct_values_in_one_bucket_survive_both_deltas(encoded):
    d = encoded["bucket"]
    g, frames = unpack(d)
    assert d["added"] == [True, True, False] and d["report"]["colors"] == 2
    assert frames == [bytes((100, 100, 100, 101, 102, 103)), bytes((101, 102, 103, 101, 102, 103))]
    assert [f["delay"] for f in g["frames"]] == [10, 50]
    assert [g["frames"][1]["rect"][0], g["frames"][1]["rect"][2]] == [0, 1]


def test_255_colours_are_exact_and_the_256th_is_quantized(encoded):
    for case in encoded["colors"]:
        if case["count"] == 255:
            assert unpack(case)[1][0] == bytes(v for i in range(255) for v in (i, 100, 101))
        assert case["report"]["colors"] <= 255 and case["reduced"]["colors"] <= 2


def test_long_and_merged_holds_keep_the_total_time(encoded):
    for case in encoded["holds"]:
        g, frames = unpack(case)
        assert case["report"]["overBudget"] and case["report"]["frames"] == len(g["frames"])
        assert sum(f["delay"] for f in g["frames"]) == case["total"] // 10
        assert all(2 <= f["delay"] <= 65535 for f in g["frames"]) and set(frames) == {bytes((101, 102, 103))}


def test_errors_and_base64(encoded):
    assert "duration must be finite" in encoded["errors"]["infinite"]
    assert "no frames" in encoded["errors"]["empty"]
    assert encoded["base64"] == "R0lGODlh"


def test_recorder_page_is_one_blank_self_contained_page():
    page = pysaiyanweboo.gif_recorder_document()
    assert page.startswith("<!doctype html>") and "<main></main>" in page and "root.UiGif = api" in page
    assert "<link" not in page and "src=" not in page and "https://" not in page      # nothing to fetch
    assert "gif.js" in pysaiyanweboo.js_modules() and pysaiyanweboo.js_source("gif.js").startswith("/* gif.js")
    source = pysaiyanweboo.js_source("gif.js")
    assert "MIN_DELAY_CS = 2" in source and "createImageBitmap" in source and "NETSCAPE2.0" in source


def test_gif_frame_order_plays_forward_backward_or_there_and_back_and_gif_js_agrees():
    """🔁 gif_frame_order (#269 idea B) and gif.js's frameOrder give the same indices; pingpong never shows an end twice in a row."""
    assert pysaiyanweboo.gif_frame_order(4) == [0, 1, 2, 3] and pysaiyanweboo.gif_frame_order(4, "reverse") == [3, 2, 1, 0]
    assert pysaiyanweboo.gif_frame_order(4, "pingpong") == [0, 1, 2, 3, 2, 1]
    assert [pysaiyanweboo.gif_frame_order(n, "pingpong") for n in (0, 1, 2, 3)] == [[], [0], [0, 1], [0, 1, 2, 1]]
    for bad in ((-1, "forward"), (2.0, "forward"), (True, "forward"), (2, "backward")):
        with pytest.raises(ValueError):
            pysaiyanweboo.gif_frame_order(*bad)
    cases = [[n, order] for n in range(6) for order in pysaiyanweboo.GIF_ORDERS]
    script = r"""const G=require('./js/gif.js');const cases=JSON.parse(process.argv[2]);
const error=f=>{try{f();return null}catch(e){return e.message}};
console.log(JSON.stringify({got:cases.map(([n,o])=>G.frameOrder(n,o)),plain:G.frameOrder(3),
 errors:[error(()=>G.frameOrder(-1)),error(()=>G.frameOrder(1.5)),error(()=>G.frameOrder(2,'backward'))],
 presets:Object.keys(G.POINTERS),callout:G.POINTERS.callout.asset('<a&"b>').svg,tip:G.POINTERS.callout.asset('<a&"b>').hotspot,wide:G.POINTERS.callout.asset('x'.repeat(50)).svg,empty:G.POINTERS.callout.asset().svg,
 finger:G.POINTERS.finger.asset(),arrow:G.POINTERS.arrow.asset().svg.slice(0,63)}))"""
    node26() or pytest.skip("run_node requires Node 26+")
    out = json.loads(node_js(script, json.dumps(cases)).stdout)
    assert out["got"] == [pysaiyanweboo.gif_frame_order(n, order) for n, order in cases] and out["plain"] == [0, 1, 2]
    assert out["errors"] == ["frameOrder needs a frame count", "frameOrder needs a frame count", "unknown frame order: backward"]
    assert out["presets"] == ["finger", "arrow", "callout"]                                  # presets are data of one overlay
    assert '>&lt;a&amp;&quot;b&gt;</text>' in out["callout"] and 'width="132"' in out["callout"]   # the words are escaped and size the box
    assert out["finger"] == {"text": "👆", "hotspot": [0.4, 0]} and out["arrow"] == '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" '
    assert out["tip"] == [2 / 132, 62 / 64]                                                  # the tail's tip, however wide the box
    assert 'width="744"' in out["wide"] and out["empty"].startswith('<svg xmlns="http://www.w3.org/2000/svg" width="64"')   # 40 characters at most


def test_gif_input_reader_checks_timeline_bounds_and_releases_native_frames():
    node26() or pytest.skip("run_node requires Node 26+")
    script = r"""const G=require('./js/gif.js'), assert=require('node:assert/strict');
const b=new Blob([Uint8Array.from([71,73,70,56,57,97,2,0,3,0,0,0,0])]);
let closed=0, framesClosed=0, visits=[];
class Decoder {
  static async isTypeSupported(type){assert.equal(type,'image/gif');return true}
  constructor(o){assert.equal(o.preferAnimation,true);this.completed=Promise.resolve();this.tracks={ready:Promise.resolve(),selectedTrack:{frameCount:3}}}
  async decode({frameIndex,completeFramesOnly}){assert.equal(completeFramesOnly,true);return {complete:true,image:{displayWidth:2,displayHeight:3,duration:[100000,250000,400000][frameIndex],close(){framesClosed++}}}}
  close(){closed++}
}
globalThis.ImageDecoder=Decoder;
assert.deepEqual(await G.readGifFrames(b,({index,durationMs})=>visits.push([index,durationMs])),{width:2,height:3,frameCount:3});
assert.deepEqual(visits,[[0,100],[1,250],[2,400]]);assert.equal(closed,1);assert.equal(framesClosed,3);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxFrames:2}),/frame or decoded pixel limit/);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxPixels:5}),/decoded pixel limit/);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxBytes:12}),/byte limit/);
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail(),{maxFrames:Infinity}),/invalid GIF input limits/);
await assert.rejects(()=>G.readGifFrames(new Blob(['GIF89a']),()=>assert.fail()),/invalid GIF header/);
await assert.rejects(()=>G.readGifFrames(b,()=>{throw Error('visitor failed')}),/visitor failed/);
assert.equal(closed,3);assert.equal(framesClosed,4);
globalThis.ImageDecoder=undefined;
await assert.rejects(()=>G.readGifFrames(b,()=>assert.fail()),/not supported/);
"""
    node_js(script)


def test_gif_maker_is_markup_gif_js_binds_and_its_options_are_checked():
    html = pysaiyanweboo.gif_maker_html(id="k", sizes=("320x240", "480x360"), delays=(400, 600), filename="a.gif")
    assert 'class="ui-grid" data-ui-gif-workspace' in html
    assert html.index("data-ui-gif-controls") < html.index('data-ui-gif="files"') < html.index("data-ui-gif-result")
    assert html.index("data-ui-gif-result") < html.index('data-ui-gif="make"') < html.index('data-ui-gif="preview"')
    for role in ("files", "size", "delay", "names", "smear", "order", "pointer", "pointer-x", "pointer-y", "pointer-label", "pointer-file", "make", "save", "status", "preview"):
        assert f'id="k-{role}" data-ui-gif="{role}"' in html
    assert 'id="gif-smear" data-ui-gif="smear" type="checkbox" checked' in pysaiyanweboo.gif_maker_html(smear=True)
    assert '<option value="forward" selected>▶ 順再生</option><option value="reverse">◀ 逆再生</option><option value="pingpong">🔁 往復</option>' in html
    assert '<option value="none" selected>なし</option><option value="finger">👆 指</option>' in html and 'data-ui-gif-pointer-empty="🖼' in html
    assert '<option value="pingpong" selected>' in pysaiyanweboo.gif_maker_html(order="pingpong")
    assert '<option value="480x360" selected>480×360</option>' in html and 'download="a.gif"' in html
    assert "<script" not in html                                                        # the page brings gif.js once
    page = pysaiyanweboo.gif_maker_document(title="🎞 T")
    assert "function bindMaker" in page and page.count("<div class=\"ui-gif-maker\" data-ui-gif-maker") == 1 and "<h1 class=\"ui-title\">🎞 T</h1>" in page
    for bad in ({"size": "100x100"}, {"sizes": ("4x4x4",), "size": "4x4x4"}, {"delay": 5}, {"delays": (5,), "delay": 5}, {"order": "backward"}, {"smear": "yes"}):
        with pytest.raises(ValueError):
            pysaiyanweboo.gif_maker_html(**bad)


def test_gif_js_smear_rgba_blends_shifted_frames_in_node(tmp_path):
    js_dir = tmp_path / "js"
    js_dir.mkdir()
    (js_dir / "gif.js").write_text(pysaiyanweboo.js_source("gif.js"), encoding="utf-8")
    script = (
        "const G=require('./js/gif.js');"
        "const w=8,h=2,a=new Uint8ClampedArray(w*h*4),b=new Uint8ClampedArray(w*h*4);"
        "a[0]=200;a[3]=255;b[7*4]=200;b[7*4+3]=255;"
        "const s=G.smearRgba(a,b,w,h);"
        "if(!(s instanceof Uint8ClampedArray)||s.length!==a.length)throw new Error('bad len');"
        "if(s[3*4]<=0||s[4*4]<=0)throw new Error('missing smear trail');"
        "console.log('ok');"
    )
    out = subprocess.run(["node", "-e", script], cwd=tmp_path, check=True, capture_output=True, text=True)
    assert out.stdout.strip() == "ok"


def test_gif_maker_smear_preserves_encoded_timeline(tmp_path):
    js_dir = tmp_path / "js"
    js_dir.mkdir()
    (js_dir / "gif.js").write_text(pysaiyanweboo.js_source("gif.js"), encoding="utf-8")
    script = r"""
const G = require('./js/gif.js');
const width = 8, height = 1;
const solid = Uint8ClampedArray.from({length: width * 4}, (_, i) => i % 4 === 3 ? 255 : 0);
const left = solid.slice(), right = solid.slice();
left[0] = right[28] = 200;
const encode = (images, smeared, ms=600, order='forward') => Buffer.from(G.encodeMakerFrames(
  images.map(data => ({data: {data}, delay: ms})), {width, height, order, delay: 600, smeared}
).bytes).toString('base64');
console.log(JSON.stringify({
  flat: [encode([solid, solid], false), encode([solid, solid], true)],
  stationary: [encode([left, left], false), encode([left, left.slice()], true)],
  movement: [encode([left, right], false), encode([left, right], true)],
  short: [encode([left, right], false, 25), encode([left, right], true, 25)],
  reverse: [encode([left, right], false, 600, 'reverse'), encode([left, right], true, 600, 'reverse')],
  pingpong: encode([left, right, solid], true, 600, 'pingpong'),
}));
"""
    result = subprocess.run(["node", "-e", script], cwd=tmp_path, check=True, capture_output=True, text=True)
    cases = json.loads(result.stdout)

    def delays(data):
        return [f["delay"] for f in walk(base64.b64decode(data))["frames"]]

    for unchanged in ("flat", "stationary", "short"):
        plain, smear = cases[unchanged]
        assert plain == smear
    assert delays(cases["flat"][1]) == delays(cases["stationary"][1]) == [120]
    for moving in ("movement", "reverse"):
        plain, smear = cases[moving]
        assert delays(plain) == [60, 60]
        assert delays(smear) == [52, 8, 60]  # next original still begins at 60 cs
        original = pictures(base64.b64decode(plain))
        rendered = pictures(base64.b64decode(smear))
        assert [rendered[0], rendered[-1]] == original
    assert delays(cases["pingpong"]) == [52, 8, 52, 8, 52, 8, 60]


def test_home_label_names_the_shortcut_and_replaces_icons_once():
    page = '<head><title>A very long title</title><meta name="application-name" content="old"><link rel="icon" href="a.ico"></head>'
    once = pysaiyanweboo.home_label(page, "🎞 GIF", icon="../f.png", touch_icon="../t.png")
    assert pysaiyanweboo.home_label(once, "🎞 GIF", icon="../f.png", touch_icon="../t.png") == once     # idempotent
    assert once.count("application-name") == 1 and "old" not in once and "a.ico" not in once
    assert '</title><meta name="apple-mobile-web-app-title" content="🎞 GIF">' in once
    assert '<link rel="apple-touch-icon" type="image/png" href="../t.png">' in once
    with pytest.raises(ValueError):
        pysaiyanweboo.home_label("<p>no head</p>", "x")


# ═══ 🖼️ png writer ═══════════════════════════════════════════════════════════════════════════════════════
# Independent decode checks for the stdlib PNG fixture writer.

@pytest.mark.parametrize("size,color,rectangles", [
    ((1, 1), (0, 0, 0), []),
    ((64, 48), (200, 80, 40), []),
    ((64, 48), (13, 17, 23), [((8, 8, 24, 24), (255, 0, 0))]),
    ((40, 40), (0, 0, 255), [((0, 20, 20, 40), (255, 0, 0))]),
    ((5, 3), (1, 2, 3), [((0, 0, 5, 3), (255, 255, 255)), ((1, 1, 4, 3), (4, 5, 6))]),
])
def test_png_pixels_match_independent_pillow_decode(size, color, rectangles):
    image = Image.open(io.BytesIO(rgb_png(*size, color, rectangles=rectangles)))
    image.load()
    assert image.format == "PNG" and image.mode == "RGB" and image.size == size
    for y in range(size[1]):
        for x in range(size[0]):
            expected = color
            for (left, top, right, bottom), fill in rectangles:
                if left <= x < right and top <= y < bottom:
                    expected = fill
            assert image.getpixel((x, y)) == expected


def test_png_writer_works_without_site_packages():
    result = subprocess.run([sys.executable, "-S", "-c",
        "import sys; from tools.check_visual_regression import rgb_png; "
        "sys.stdout.buffer.write(rgb_png(64, 48, (200, 80, 40)))"],
        cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True)
    image = Image.open(io.BytesIO(result.stdout))
    image.load()
    assert image.size == (64, 48) and image.getpixel((63, 47)) == (200, 80, 40)


@pytest.mark.parametrize("args,kwargs", [
    ((0, 1, (0, 0, 0)), {}), ((True, 1, (0, 0, 0)), {}),
    ((4097, 1, (0, 0, 0)), {}), ((1, 1, (256, 0, 0)), {}),
    ((1, 1, (True, 0, 0)), {}), ((1, 1, (0, 0)), {}),
    ((2, 2, (0, 0, 0)), {"rectangles": [((-1, 0, 1, 1), (0, 0, 0))]}),
    ((2, 2, (0, 0, 0)), {"rectangles": [((0, 0, 3, 1), (0, 0, 0))]}),
    ((2, 2, (0, 0, 0)), {"rectangles": [((0, 0, 1), (0, 0, 0))]}),
])
def test_png_writer_rejects_invalid_input(args, kwargs):
    with pytest.raises(ValueError):
        rgb_png(*args, **kwargs)


# ═══ 👀 visual regression ═════════════════════════════════════════════════════════════════════════════════

def _png(width=1, height=1):
    # The checker validates the PNG signature and IHDR width/height bytes only.
    return (
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\x0dIHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
    )


class VisualRegressionTest(unittest.TestCase):
    def test_missing_candidate_directory_is_setup_error(self):
        with tempfile.TemporaryDirectory() as root:
            missing = Path(root) / "missing"
            self.assertEqual(compare(missing, Path(root) / "baseline", False), 2)

    def test_no_matching_candidates_is_setup_error(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            (root_path / "other.png").write_bytes(_png())
            self.assertEqual(compare(root_path, root_path / "baseline", False), 2)

    def test_candidate_mode_allows_missing_baseline(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            (root_path / "pswb-contract.png").write_bytes(_png())
            self.assertEqual(compare(root_path, root_path / "baseline", False), 0)

    def test_enforcement_mode_rejects_missing_baseline(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            (root_path / "pswb-contract.png").write_bytes(_png())
            self.assertEqual(compare(root_path, root_path / "baseline", True), 1)

    def test_comparison_reads_each_png_once(self):
        with tempfile.TemporaryDirectory() as root:
            candidate = Path(root) / "pswb-contract.png"
            baseline = Path(root) / "baseline"
            baseline.mkdir()
            original = rgb_png(2, 3, (4, 5, 6))
            candidate.write_bytes(original)
            reference = baseline / candidate.name
            reference.write_bytes(original)
            with patch.object(Path, "read_bytes", autospec=True, side_effect=Path.read_bytes) as read:
                with patch("sys.stdout", new_callable=io.StringIO) as output:
                    self.assertEqual(compare(candidate.parent, baseline, True), 0)
            self.assertEqual([call.args[0] for call in read.call_args_list], [candidate, reference])
            row, = json.loads(output.getvalue())
            self.assertEqual(row["candidate_size"], [2, 3])
            self.assertEqual(row["baseline_sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(row["status"], "match")

    def test_pattern_can_limit_enforcement_scope(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            baseline = root_path / "baseline"
            baseline.mkdir()
            contract = root_path / "pswb-contract-v1.png"
            gallery = root_path / "pswb-gallery.png"
            contract.write_bytes(_png(2, 3))
            gallery.write_bytes(_png(4, 5))
            (baseline / contract.name).write_bytes(contract.read_bytes())

            self.assertEqual(
                compare(
                    root_path,
                    baseline,
                    True,
                    pattern="pswb-contract-*.png",
                ),
                0,
            )


if __name__ == "__main__":
    unittest.main()


# ═══ 🏷️ output names for recordings (were tested through the world's demo recorder, which moved to the portfolio) ═══
import argparse  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402

JST_RUN = datetime(2026, 11, 8, 20, 34, 12, tzinfo=timezone(timedelta(hours=9)))


def test_output_names_live_in_pysaiyanweboo_for_every_recorder(tmp_path):
    """The naming rules are pysaiyanweboo's, for every recorder: .png stills too, and git-commit of a chosen checkout."""
    import pysaiyanweboo
    assert pysaiyanweboo.gif_targets(tmp_path, ["top"], prefix="p-", suffix="-dark", ext=".png") == {"top": tmp_path / "p-top-dark.png"}
    assert pysaiyanweboo.gif_targets_from(f"{tmp_path} --suffix=-x --git-commit", ["top"], revision="abc1234", ext=".png") == {
        "top": tmp_path / "top-x-abc1234.png"}
    for bad in ("png", ".PNG", "", ".toolongext"):
        with pytest.raises(ValueError):
            pysaiyanweboo.gif_targets(tmp_path, ["top"], ext=bad)
    with pytest.raises(ValueError, match="needs a git checkout"):
        pysaiyanweboo.gif_targets(tmp_path, ["top"], run_details=["git-commit"], root=tmp_path, force=True)


def test_recorders_name_files_with_a_prefix_a_suffix_and_run_details_in_order(tmp_path):
    """gif_targets(): <prefix><stem><suffix>[-<run detail>...].gif, the details left to right in the order given; one timestamp and commit per batch."""
    plain = pysaiyanweboo.gif_targets(tmp_path / "new", ["school-pick", "school-keys"])
    assert plain == {"school-pick": tmp_path / "new/school-pick.gif", "school-keys": tmp_path / "new/school-keys.gif"} and (tmp_path / "new").is_dir()
    assert pysaiyanweboo.gif_targets(tmp_path, ["school-pick"], prefix="ci-", suffix="-chrome") == {"school-pick": tmp_path / "ci-school-pick-chrome.gif"}
    both = pysaiyanweboo.gif_targets(tmp_path, ["school-pick", "school-keys"], prefix="ci-", suffix="-chrome", run_details=["timestamp", "git-commit"],
                                  now=JST_RUN, revision="288cbed")
    assert both == {"school-pick": tmp_path / "ci-school-pick-chrome-20261108T113412Z-288cbed.gif",
                    "school-keys": tmp_path / "ci-school-keys-chrome-20261108T113412Z-288cbed.gif"}
    swapped = pysaiyanweboo.gif_targets(tmp_path, ["school-pick"], suffix="-chrome", run_details=["git-commit", "timestamp"], now=JST_RUN, revision="288cbed")
    assert swapped["school-pick"].name == "school-pick-chrome-288cbed-20261108T113412Z.gif"          # the order given is the order in the name
    assert pysaiyanweboo.run_timestamp(JST_RUN) == "20261108T113412Z"                        # 20:34:12 in Tokyo is 11:34:12 UTC
    assert pysaiyanweboo.run_timestamp(JST_RUN) < pysaiyanweboo.run_timestamp(JST_RUN + timedelta(seconds=1))   # names sort in recording order
    with pytest.raises(ValueError, match="time zone"):
        pysaiyanweboo.run_timestamp(datetime(2026, 11, 8, 20, 34, 12))
    (tmp_path / "school-pick-20261108T113412Z.gif").write_bytes(b"GIF89a")
    with pytest.raises(FileExistsError, match="--timestamp"):                               # the same second twice is still refused
        pysaiyanweboo.gif_targets(tmp_path, ["school-pick"], run_details=["timestamp"], now=JST_RUN)
    assert pysaiyanweboo.gif_targets(tmp_path, ["school-pick"], run_details=["timestamp"], now=JST_RUN, force=True)["school-pick"].name == "school-pick-20261108T113412Z.gif"
    for bad in ({"prefix": "a/b"}, {"suffix": "a b"}):
        with pytest.raises(argparse.ArgumentTypeError):
            pysaiyanweboo.gif_targets(tmp_path, ["x"], **bad)
    with pytest.raises(ValueError, match="distinct"):
        pysaiyanweboo.gif_targets(tmp_path, ["x", "x"])
    for bad in (["timestamp", "timestamp"], ["commit"]):
        with pytest.raises(ValueError, match="run_details"):
            pysaiyanweboo.gif_targets(tmp_path, ["x"], run_details=bad)


def test_recorders_read_the_commit_from_git(tmp_path):
    """source_commit(): `git rev-parse --short=7 HEAD`, plus -dirty when a tracked file changed; outside a checkout --git-commit says so."""
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)
    git("init", "-q")
    (tmp_path / "page.txt").write_text("one\n", encoding="utf-8")
    git("add", "page.txt")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "one")
    head = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    assert pysaiyanweboo.checkout_commit(tmp_path) == head and len(head) == 7
    (tmp_path / "untracked.txt").write_text("x", encoding="utf-8")
    assert pysaiyanweboo.checkout_commit(tmp_path) == head                                     # untracked files do not count
    (tmp_path / "page.txt").write_text("two\n", encoding="utf-8")
    assert pysaiyanweboo.checkout_commit(tmp_path) == head + "-dirty"
    with pytest.raises(ValueError, match="--git-commit needs a git checkout"):
        pysaiyanweboo.checkout_commit(tmp_path / "missing")


def test_recorder_setting_string_is_parsed_by_the_same_argparse_rules(tmp_path):
    """PSWB_GIFS="DIR --prefix P --suffix=-S --timestamp --git-commit" goes through add_gif_arguments too: same checks, same order, errors raised, no abbreviations."""
    target = pysaiyanweboo.gif_targets_from(f"{tmp_path} --prefix ci- --suffix=-chromium --timestamp --git-commit", ["component-table"],
                                          now=JST_RUN, revision="288cbed")["component-table"]
    assert target == tmp_path / "ci-component-table-chromium-20261108T113412Z-288cbed.gif"
    swapped = pysaiyanweboo.gif_targets_from(f"{tmp_path} --git-commit --suffix=-chromium --timestamp --git-commit --prefix ci-", ["component-table"],
                                           now=JST_RUN, revision="288cbed")["component-table"]
    assert swapped.name == "ci-component-table-chromium-288cbed-20261108T113412Z.gif"       # prefix leftmost and suffix after the base name
                                                                                             # wherever they are given; details in order, a repeat adds nothing
    assert pysaiyanweboo.gif_targets_from(f"'{tmp_path / 'a dir'}'", ["component-table"])["component-table"] == tmp_path / "a dir/component-table.gif"
    for spec, message in ((f"{tmp_path} --time", "unrecognized"), (f"{tmp_path} --timestamp=yes", "ignored explicit argument"),
                          (f"{tmp_path} --prefix a/b", "letters"), (f"{tmp_path} --suffix -chrome", "expected one argument"),
                          ("", "required: out"), (f"{tmp_path} --number", "unrecognized"), (f"{tmp_path} --commit", "unrecognized"),
                          (f"{tmp_path} --git", "unrecognized")):                     # the old name and an abbreviation are both refused
        with pytest.raises(argparse.ArgumentError, match=message):
            pysaiyanweboo.gif_targets_from(spec, ["x"])


# ═══ 🎞 GifCamera and encode_gif (were tools/record_demo.py's Camera and encode) ═══
import io  # noqa: E402
import time  # noqa: E402


def _gif_png(color, mark=None, size=(64, 48)):
    from tools.check_visual_regression import rgb_png
    if isinstance(color, str):
        color = {"black": (0, 0, 0), "white": (255, 255, 255)}[color]
    rectangles = [((8, 8, 24, 24), mark)] if mark else []
    return rgb_png(*size, color, rectangles=rectangles)


def test_gif_keeps_real_timing_and_decodes_to_the_same_pictures():
    pytest.importorskip("PIL")
    from PIL import Image, ImageChops
    shots = [(10.0, _gif_png((13, 17, 23))), (10.003, _gif_png((13, 17, 23), (255, 0, 0))), (10.5, _gif_png((13, 17, 23), (0, 255, 0))), (11.0, _gif_png((0, 0, 255)))]
    gif = pysaiyanweboo.encode_gif(shots, tail_ms=700)
    image = Image.open(io.BytesIO(gif))
    assert gif[:6] == b"GIF89a" and image.n_frames == 4 and image.info["loop"] == 0
    delays = []
    for index in range(image.n_frames):
        image.seek(index)
        delays.append(image.info["duration"])
    assert delays == [20, 500, 500, 700]                       # 3 ms is lifted to 20 ms; real gaps round to 10 ms; the tail is the last frame
    for index, (_, png) in enumerate(shots):                   # delta frames still show exactly what was on screen
        image.seek(index)
        assert ImageChops.difference(image.convert("RGB"), Image.open(io.BytesIO(png)).convert("RGB")).getbbox() is None


def test_gif_plays_the_shots_backwards_or_there_and_back_with_their_own_gaps():
    """🔁 encode_gif(order=) (#269 idea B): reverse and pingpong reorder the shots; each gap keeps its real length; the tail holds the last
    shot (pingpong: the turnaround) or, reversed, the first shot (the last one shown)."""
    pytest.importorskip("PIL")
    from PIL import Image
    colours = [(200, 0, 0), (0, 200, 0), (0, 0, 200), (200, 200, 0)]
    shots = [(t, _gif_png(c)) for t, c in zip((0.0, 0.1, 0.4, 1.0), colours)]

    def played(order):
        image = Image.open(io.BytesIO(pysaiyanweboo.encode_gif(shots, tail_ms=900, order=order)))
        seen = []
        for index in range(image.n_frames):
            image.seek(index)
            seen.append((colours.index(image.convert("RGB").getpixel((1, 1))), image.info["duration"]))
        return seen
    assert played("forward") == [(0, 100), (1, 300), (2, 600), (3, 900)]
    assert played("reverse") == [(3, 600), (2, 300), (1, 100), (0, 900)]
    assert played("pingpong") == [(0, 100), (1, 300), (2, 600), (3, 900), (2, 300), (1, 100)]   # the turnaround holds; back to 0 at the real gap
    one = Image.open(io.BytesIO(pysaiyanweboo.encode_gif(shots[:1], tail_ms=900, order="pingpong")))
    assert one.n_frames == 1 and one.info["duration"] == 900
    with pytest.raises(ValueError):
        pysaiyanweboo.encode_gif(shots, order="sideways")


def test_gif_merges_still_frames_and_can_shrink():
    pytest.importorskip("PIL")
    from PIL import Image
    shots = [(0.0, _gif_png("black")), (0.1, _gif_png("black")), (0.2, _gif_png("black")), (0.3, _gif_png("white"))]
    image = Image.open(io.BytesIO(pysaiyanweboo.encode_gif(shots, width=32)))
    assert image.size == (32, 24) and image.n_frames == 2


@pytest.mark.parametrize("order", ["forward", "reverse", "pingpong"])
def test_gif_reuses_identical_png_preparation_without_changing_the_timeline(order):
    # The bytearray input exercises the uncached, independently decoded path as the output oracle.
    a, b, c = (_gif_png(color) for color in ((200, 0, 0), (0, 200, 0), (0, 0, 200)))
    shots = [(0.0, a), (0.1, a), (0.2, b), (0.4, c), (0.7, a)]
    expected = pysaiyanweboo.encode_gif([(t, bytearray(png)) for t, png in shots], width=32, order=order)
    with patch.object(Image, "open", wraps=Image.open) as opened:
        actual = pysaiyanweboo.encode_gif(shots, width=32, order=order)
    assert opened.call_count == 3
    assert actual == expected


def test_a_still_picture_zooms_in_and_back_out_for_each_anchor():
    """🎞 zoom_shots (Ironmate's png_zoom_gif): the whole picture, in toward each anchor, back out the same way, with the stops held."""
    pytest.importorskip("PIL")
    from PIL import Image
    from tools.check_visual_regression import rgb_png
    png = rgb_png(40, 40, (0, 0, 255), rectangles=[((0, 20, 20, 40), (255, 0, 0)), ((20, 0, 40, 20), (0, 255, 0))])   # red bottom left, green top right
    shots = pysaiyanweboo.zoom_shots(png, anchors=["↙️", (1, 0)], factor=2, steps=4)
    assert len(shots) == 1 + 2 * 4 * 2                          # the whole picture, then four in and four out for each anchor
    frames = [Image.open(io.BytesIO(shot)).convert("RGB") for _, shot in shots]
    assert frames[0].tobytes() == frames[8].tobytes() == frames[16].tobytes() == Image.open(io.BytesIO(png)).convert("RGB").tobytes()
    assert frames[4].getpixel((20, 20)) == (255, 0, 0) and frames[12].getpixel((20, 20)) == (0, 255, 0)   # each peak is filled by its corner
    assert [frames[i].tobytes() for i in (1, 2, 3)] == [frames[i].tobytes() for i in (7, 6, 5)]            # out is in, backwards
    gaps = [round((b - a) * 1000) for (a, _), (b, _) in zip(shots, shots[1:])]
    assert gaps == [460, 60, 60, 60, 460, 60, 60, 60] * 2      # the whole picture and each peak stay 400 ms longer
    image = Image.open(io.BytesIO(pysaiyanweboo.encode_gif(shots, tail_ms=460)))
    assert image.n_frames == 17 and image.size == (40, 40)
    clear = pysaiyanweboo.studio_png_encode(2, 2, bytes(16))    # a clear picture lies on the background: a GIF keeps no partial alpha
    assert Image.open(io.BytesIO(pysaiyanweboo.zoom_shots(clear, steps=2, background=(1, 2, 3))[0][1])).convert("RGB").getpixel((0, 0)) == (1, 2, 3)
    for bad in ({"factor": 1}, {"factor": True}, {"factor": 65}, {"steps": 1}, {"steps": 2.0}, {"anchors": []}, {"anchors": ["nowhere"]},
                {"anchors": [(0, 2)]}, {"anchors": "center"}, {"background": (0, 0)}, {"frame_ms": 5}, {"hold_ms": -1}):
        with pytest.raises(ValueError):
            pysaiyanweboo.zoom_shots(png, **bad)
    with pytest.raises(ValueError, match="32000000"):
        pysaiyanweboo.zoom_shots(rgb_png(800, 800, (0, 0, 0)), steps=120)


def test_gif_zoom_goes_in_toward_the_anchor_and_stays_on_the_real_clock():
    pytest.importorskip("PIL")
    from PIL import Image

    class Page:                                                 # a screenshot of a red corner (bottom left) on blue
        def screenshot(self, type):
            from tools.check_visual_regression import rgb_png
            return rgb_png(40, 40, (0, 0, 255), rectangles=[((0, 20, 20, 40), (255, 0, 0))])

    camera = pysaiyanweboo.GifCamera(Page())
    camera.zoom(anchor=(0, 1), factor=2, steps=4, hold_ms=300)
    assert len(camera.shots) == 4                               # three steps in, then the peak
    times = [t for t, _ in camera.shots]
    assert times == sorted(times) and round((times[-1] - times[-2]) * 1000) == 60 and round((times[1] - times[0]) * 1000) == 60
    frames = [Image.open(io.BytesIO(png)).convert("RGB") for _, png in camera.shots]
    assert frames[3].getpixel((20, 20)) == (255, 0, 0)          # at the peak the bottom-left corner fills the picture
    assert time.monotonic() >= times[-1] + 0.3      # the real clock was let catch up (the peak is held 300 ms)
    for anchor in ("↙️", "↙", "bottom-left", (0, 1)):          # an arrow emoji, an anchor name or a fraction: the same corner
        camera = pysaiyanweboo.GifCamera(Page())
        camera.zoom(anchor=anchor, factor=2, steps=2, hold_ms=20)
        assert Image.open(io.BytesIO(camera.shots[-1][1])).convert("RGB").getpixel((20, 20)) == (255, 0, 0), anchor
    with pytest.raises(ValueError):
        pysaiyanweboo.GifCamera(Page()).zoom(anchor="x")


def test_pixel_grid_rgba_reuses_exact_palette_bytes_for_preview_and_png():
    grid = {"schema": ui.PIXEL_GRID_SCHEMA, "width": 2, "height": 2,
            "colors": ["#AABBCC00", "#12345680", "#010203FF"], "pixels": [[0, 1], [2, 0]]}
    pixels = bytes.fromhex("AABBCC0012345680010203FFAABBCC00")
    assert ui.pixel_grid_rgba(grid) == pixels
    expected = b"".join((b"".join(bytes.fromhex(grid["colors"][i][1:]) * 2 for i in row)) * 2
                        for row in grid["pixels"])
    assert ui.pixel_grid_rgba(grid, 2) == expected
    assert ui.pixel_grid_rgba(grid, 2, scanlines=True) == b"".join(
        b"\x00" + expected[i:i+16] for i in range(0, len(expected), 16))
    assert ui.studio_png_decode(ui.pixel_grid_png(grid, 2)) == (4, 4, expected)
    assert grid["pixels"] == [[0, 1], [2, 0]]
    for scale in (0, 65, True, 1.5):
        with pytest.raises(ValueError):
            ui.pixel_grid_rgba(grid, scale)
    with pytest.raises(ValueError):
        ui.pixel_grid_rgba(grid, scanlines=1)
    node26() or pytest.skip("run_node requires Node 26+")
    script = r"""const P=require('./js/pixel-grid.js'),g=JSON.parse(process.argv[2]);
const error=f=>{try{f();return false}catch(e){return true}};
console.log(JSON.stringify({plain:Array.from(P.pixelGridRGBA(g)),scaled:Array.from(P.pixelGridRGBA(g,2)),
 scan:Array.from(P.pixelGridRGBA(g,2,true)),bad:[error(()=>P.pixelGridRGBA(g,17)),error(()=>P.pixelGridRGBA(g,1,1))]}))"""
    out = json.loads(node_js(script, json.dumps(grid)).stdout)
    assert bytes(out["plain"]) == pixels
    assert bytes(out["scaled"]) == expected
    assert bytes(out["scan"]) == ui.pixel_grid_rgba(grid, 2, scanlines=True)
    assert out["bad"] == [True, True]


def test_page_spells_keep_the_browser_alphabet_and_space_policy():
    from pswlib import cacherecycle as cache

    raw = bytes(range(256))
    for kind in (64, 128, 4096, "kana"):
        chars = ui._spell_kinds(kind) if kind == "kana" else kind
        with patch.object(cache, "spell", wraps=cache.spell) as write, patch.object(cache, "unspell", wraps=cache.unspell) as read:
            text = ui.spell_text(raw, kind)
            assert ui.spell_bytes("　 " + text, kind) == raw
            assert write.call_count == read.call_count == 1
        assert cache.spell(raw, chars) == text
        assert cache.unspell(text, chars) == raw
        with pytest.raises(ValueError, match="じゅもん"):
            ui.spell_bytes("\u00a0" + text, kind)
    with pytest.raises(ValueError, match="kinds"):
        ui.spell_text(raw, "abcd")


def test_image_digest_uses_shared_codecs_and_btk_sampling():
    from pswlib import cacherecycle as cache, rgba

    pixels = bytes((255, 0, 0, 0, 0, 0, 255, 255)) * 2
    source = (2, 2, pixels)
    expected = cache.png_encode(*source)
    photo = cache.png_encode(*source, compression=-1)
    with patch.object(cache, "png_encode", wraps=cache.png_encode) as encode:
        png = ui.studio_png_encode(*source)
        assert png == expected
        assert ui.photo_png(*source) == photo
        assert encode.call_count == 2
    with patch.object(cache, "png_decode", wraps=cache.png_decode) as decode:
        assert ui.studio_png_decode(png) == source
        decode.assert_called_once_with(png, max_pixels=4_194_304)
    with patch.object(cache, "resize_pixels", wraps=cache.resize_pixels) as resize:
        assert ui.studio_png_decode(ui.home_screen_icon(png, 1)) == (1, 1, bytes([255]) * 4)
        resize.assert_called_once_with(*source, 1, opaque=True, nearest=True)
    with patch.object(rgba, "tile", wraps=rgba.tile) as tile, patch.object(rgba, "metrics", wraps=rgba.metrics) as metrics:
        thumbnail = ui.image_thumbnail(source, 1, 2)
        assert thumbnail == (1, 2, bytes((128, 0, 128, 128)) + bytes([255]) * 4)
        assert ui.image_error(thumbnail, thumbnail)["exact_rgba_pixels"] == 2
        assert tile.call_count == metrics.call_count == 1
    with pytest.raises(ValueError):
        ui.image_thumbnail((2, 2, pixels[:-1]), 1, 1)
    with pytest.raises(ValueError):
        ui.image_error(source, (1, 4, pixels))

@pytest.mark.parametrize("bg", [(0, 0, 0), (255, 255, 255), (17, 42, 93)])
def test_rgba_metrics_distinguishes_invisible_color_from_identical_bytes(bg):
    from pswlib.rgba import metrics

    reference = (2, 1, bytearray((11, 22, 33, 0, 9, 8, 7, 255)))
    candidate = (2, 1, bytes((44, 55, 66, 0, 9, 8, 7, 255)))
    original = bytes(reference[2])
    assert metrics(reference, candidate, bg) == {
        'rgb_mae': 0.0, 'rgb_rmse': 0.0, 'alpha_mae': 0.0,
        'exact_rgba_pixels': 1, 'pixels': 2,
    }
    assert metrics(reference, reference, bg)['exact_rgba_pixels'] == 2
    assert bytes(reference[2]) == original


def test_rgba_metrics_does_not_skip_a_change_on_only_one_alpha():
    from pswlib.rgba import metrics

    a = (1, 1, bytes((255, 0, 0, 0)))
    b = (1, 1, bytes((255, 0, 0, 255)))
    out = metrics(a, b, (0, 0, 0))
    assert out['rgb_mae'] == 85.0
    assert out['alpha_mae'] == 255.0
    assert out['exact_rgba_pixels'] == 0
