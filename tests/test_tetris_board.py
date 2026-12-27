"""Source-level tests of the Tetris-style board replay.

The page draws FluidFullSpeedSimulation ``tetris-board/v1`` frames
(``tetris_board_ffss.record_playback``). The trace below is a tiny stand-in.
"""

import copy
import json
import unittest

import pytest

from pswlib.tetris_board import tetris_board_html
from support import node26, node_js
from test_pyramid_sort_wave import Fragment


def frame(board, active, *, colour, piece, phase, occupied, lines):
    return {
        "board": board,
        "active": active,
        "colour": colour,
        "piece": piece,
        "phase": phase,
        "occupied": occupied,
        "lines": lines,
        "t_lock_s": 0.4 if phase == "lock" else None,
    }


EMPTY = [[0, 0, 0, 0] for _ in range(4)]
LOCKED = [[0, 0, 0, 0], [0, 0, 0, 0], [1, 1, 0, 0], [1, 1, 0, 0]]
TRACE = {
    "schema": "tetris-board/v1",
    "width": 4,
    "height": 4,
    "cells_placed": 4,
    "cells_removed": 0,
    "lines_cleared": 0,
    "occupied": 4,
    "conservation_ok": True,
    "frames": [
        frame(EMPTY, [[0, 0], [0, 1], [1, 0], [1, 1]], colour=1, piece="O", phase="spawn", occupied=0, lines=0),
        frame(EMPTY, [[1, 0], [1, 1], [2, 0], [2, 1]], colour=1, piece="O", phase="fall", occupied=0, lines=0),
        frame(LOCKED, [], colour=0, piece="O", phase="lock", occupied=4, lines=0),
    ],
}


def parts(html):
    fragment = Fragment()
    fragment.feed(html)
    data, = (text for attrs, text in fragment.scripts if "data-tb-trace" in attrs)
    code, = (text for attrs, text in fragment.scripts if not attrs)
    return fragment, json.loads(data), code


class TetrisBoardTests(unittest.TestCase):
    def test_shared_json_helpers_keep_legacy_and_compact_canvas_contracts(self):
        from html import escape
        from pysaiyanweboo import _attr_json, script_json

        value = {"name": "日本語 </script> & \"'", "number": 1}
        for ensure_ascii in (False, True):
            for separators in (None, (",", ":")):
                expected = json.dumps(value, ensure_ascii=ensure_ascii, separators=separators)
                self.assertEqual(
                    script_json(value, ensure_ascii=ensure_ascii, separators=separators),
                    expected.replace("<", "\\u003c"),
                )
                self.assertEqual(
                    _attr_json(value, ensure_ascii=ensure_ascii, compact=separators is not None),
                    escape(expected, quote=True),
                )
        with self.assertRaises(ValueError):
            script_json(float("nan"), allow_nan=False)

    def test_opt_in_design_keeps_the_same_board_record_and_player(self):
        default = tetris_board_html(trace=TRACE)
        self.assertEqual(default, tetris_board_html(trace=TRACE, design=False))
        self.assertNotIn("data-ui-design-workspace", default)
        plain, data, script = parts(default)
        designed, new_data, new_script = parts(tetris_board_html(trace=TRACE, design=True))
        self.assertEqual((data, script), (new_data, new_script))
        regions = {attrs["data-ui-design-region"]: attrs for _, attrs in designed.elements
                   if "data-ui-design-region" in attrs}
        self.assertEqual(list(regions), ["head", "stage", "controls"])
        self.assertIn("data-ui-design-live", regions["stage"])
        self.assertIn("data-ui-design-movable", regions["controls"])
        self.assertEqual(next(attrs for tag, attrs in plain.elements if tag == "canvas"),
                         next(attrs for tag, attrs in designed.elements if tag == "canvas"))
        self.assertEqual([attrs["data-ui-design-words"] for _, attrs in designed.elements
                          if "data-ui-design-words" in attrs], ["Play / Pause", "Restart"])
        with self.assertRaises(ValueError):
            tetris_board_html(design="true")


    def test_host_words_and_heading_preserve_replay(self):
        title = '盤面 <title> & "名前"'
        words = {"play": "▶️ 再生 <&>", "restart": "↩️ 再開", "speed": "速度", "controls": '操作 "欄"'}
        for design in (False, True):
            baseline = tetris_board_html(title=title, trace=TRACE, design=design)
            self.assertEqual(baseline, tetris_board_html(title=title, trace=TRACE, design=design,
                                                        show_title=True, words={}))
            _, expected_data, expected_code = parts(baseline)
            for show_title in (False, True):
                with self.subTest(design=design, show_title=show_title):
                    page = tetris_board_html(title=title, trace=TRACE, design=design,
                                             show_title=show_title, words=words)
                    fragment, data, code = parts(page)
                    self.assertEqual((data, code), (expected_data, expected_code))
                    self.assertEqual(any(tag == "h1" for tag, _ in fragment.elements), show_title)
                    section, = (attrs for _, attrs in fragment.elements if attrs.get("class") == "tetris-board")
                    controls, = (attrs for _, attrs in fragment.elements if attrs.get("class") == "tb-controls")
                    self.assertEqual(section["aria-label"], title)
                    self.assertEqual(controls["aria-label"], words["controls"])
                    self.assertIn("▶️ 再生 &lt;&amp;&gt;</button>", page)
                    self.assertIn("↩️ 再開</button>", page)
                    self.assertIn("速度 <input", page)
                    self.assertEqual(".tb-head:empty{display:none}" in page, not show_title)
                    if design:
                        play, = (attrs for _, attrs in fragment.elements if "data-tb-play" in attrs)
                        self.assertEqual(play["data-ui-design-words"], "再生 <&>")
        for options in ({"show_title": 0}, {"show_title": "false"}, {"words": []},
                        {"words": {"play": ""}}, {"words": {"speed": 2}}, {"words": {"other": "x"}}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                tetris_board_html(**options)

    def test_rendered_controls_and_embedded_frames(self):
        html = tetris_board_html(element_id="tetris-fixture", trace=TRACE)
        fragment, replay, code = parts(html)
        section, = (attrs for tag, attrs in fragment.elements if attrs.get("class") == "tetris-board")
        canvas, = (attrs for tag, attrs in fragment.elements if tag == "canvas")
        self.assertEqual(section["id"], "tetris-fixture")
        self.assertEqual((canvas["width"], canvas["height"]), ("64", "64"))
        for attr in ("data-tb-play", "data-tb-restart", "data-tb-speed"):
            self.assertEqual(sum(attr in attrs for _, attrs in fragment.elements), 1, attr)
        self.assertEqual(replay["frames"][1]["active"], TRACE["frames"][1]["active"])
        self.assertIn("[data-tb-trace]", code)
        for token in ("rotate", "lock_row", "clear_full", "Math.random", "SHAPES"):
            self.assertNotIn(token, code)

    def test_title_stays_text_and_bad_traces_are_rejected(self):
        self.assertIn('aria-label="&lt;fixture&gt;"', tetris_board_html(title="<fixture>", trace=TRACE))
        bad = copy.deepcopy(TRACE)
        bad["schema"] = "tetris-board/v0"
        with self.assertRaises(ValueError):
            tetris_board_html(trace=bad)
        bad = copy.deepcopy(TRACE)
        bad["conservation_ok"] = False
        with self.assertRaises(ValueError):
            tetris_board_html(trace=bad)
        bad = copy.deepcopy(TRACE)
        bad["frames"][0]["active"] = [[9, 0]]
        with self.assertRaises(ValueError):
            tetris_board_html(trace=bad)
        html = tetris_board_html()
        self.assertIn("disabled", html)
        self.assertIn("data-tb-trace>null<", html)

    def test_output_is_deterministic(self):
        first = tetris_board_html(trace=TRACE)
        self.assertEqual(first, tetris_board_html(trace=copy.deepcopy(TRACE)))
        self.assertNotEqual(first, tetris_board_html(trace={**TRACE, "lines_cleared": 1}))


REPLAY_JS = r"""
const {trace, code, ticks} = data;
const paints = [];
const ctx = {
  fillStyle: "",
  fillRect(x, y, w, h) {
    if (x === 0 && y === 0) paints.push({cells: []});
    else paints[paints.length - 1].cells.push([Math.round(y / 16), Math.round(x / 16)]);
  },
};
const node = (extra) => ({textContent: "", value: "8", on: null,
  addEventListener(type, fn) { this.on = fn; }, ...extra});
const els = {
  "[data-tb-trace]": node({textContent: trace}),
  "[data-tb-canvas]": node({width: 64, height: 64, getContext: () => ctx}),
  "[data-tb-read]": node(),
  "[data-tb-play]": node(),
  "[data-tb-restart]": node(),
  "[data-tb-speed]": node({value: "8"}),
};
const root = {querySelector: (s) => els[s]};
globalThis.document = {getElementById: () => root};
globalThis.window = {matchMedia: () => ({matches: false})};
let queue = [];
globalThis.requestAnimationFrame = (fn) => { queue.push(fn); return queue.length; };
globalThis.cancelAnimationFrame = () => { queue = []; };
new Function(code)();
const reads = [els["[data-tb-read]"].textContent];
for (let i = 0; i < ticks && queue.length; i++) queue.shift()();
console.log(JSON.stringify({reads, last: els["[data-tb-read]"].textContent, paints: paints.length}));
"""


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_replay_draws_each_frame_then_loops_to_the_start():
    html = tetris_board_html(trace=TRACE)
    _, _, code = parts(html)
    data = {"trace": json.dumps(json.loads(parts(html)[1] and "null") or TRACE), "code": code, "ticks": 4}
    # The embedded JSON is what the page reads; pass the same text the fragment holds.
    fragment_trace = html[html.index("data-tb-trace>") + len("data-tb-trace>"):]
    fragment_trace = fragment_trace[:fragment_trace.index("</script>")]
    data["trace"] = fragment_trace
    # speed 8 advances one recorded frame per paint. 3 frames, then the loop shows the first again.
    run = json.loads(node_js(f"const data={json.dumps(data)};\n{REPLAY_JS}\n").stdout)
    assert run["reads"][0].startswith("O · 出現")
    assert run["last"].startswith("O · 出現")
    assert run["paints"] >= 4


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_replay_renders_japanese_labels_for_all_phases():
    all_phases = copy.deepcopy(TRACE)
    all_phases["frames"].append(
        frame(EMPTY, [], colour=0, piece="O", phase="clear", occupied=0, lines=1)
    )
    html = tetris_board_html(trace=all_phases)
    _, _, code = parts(html)
    fragment_trace = html[html.index("data-tb-trace>") + len("data-tb-trace>"):]
    fragment_trace = fragment_trace[:fragment_trace.index("</script>")]
    js = REPLAY_JS.replace(
        "const reads = [els[\"[data-tb-read]\"].textContent];\nfor (let i = 0; i < ticks && queue.length; i++) queue.shift()();",
        "const reads = [els[\"[data-tb-read]\"].textContent];\n"
        "for (let i = 0; i < ticks && queue.length; i++) { queue.shift()(); reads.push(els[\"[data-tb-read]\"].textContent); }",
    )
    data = {"trace": fragment_trace, "code": code, "ticks": 4}
    run = json.loads(node_js(f"const data={json.dumps(data)};\n{js}\n").stdout)
    assert any(r.startswith("O · 出現") for r in run["reads"])
    assert any(r.startswith("O · 落下") for r in run["reads"])
    assert any(r.startswith("O · 固定") for r in run["reads"])
    assert any(r.startswith("O · 消去") for r in run["reads"])
