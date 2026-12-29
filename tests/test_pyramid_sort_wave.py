"""Source-level tests of the Python-assembled pyramid sort wave renderer.

The page replays FluidFullSpeedSimulation ``pyramid-sort-wave/v1`` checkpoints
(myon-bioinformatics/myon-bioinformatics#684); the traces below are a tiny
hand-written stand-in for ``pyramid_sort_wave_ffss.run_experiment()``.
"""

import copy
from html import unescape
from html.parser import HTMLParser
import json
import re
import unittest

import pytest

from pswlib.pyramid_sort_wave import ALGORITHMS, pyramid_sort_wave_html
from pswlib.shared import contrast_ratio
from pswlib.tetris_board import tetris_board_html
from pswlib.theme import auto_theme_tokens
from support import node26, node_js


def ffss_trace(algorithm, status, checkpoints, *, n=6, step_cap=None):
    return {"schema": "pyramid-sort-wave/v1", "algorithm": algorithm, "bar_count": n,
            "seed": 42, "status": status, "operations": checkpoints[-1][0],
            "step_cap": step_cap,
            "checkpoints": [{"op": op, "order": order} for op, order in checkpoints]}


TRACES = [
    ffss_trace("merge_sort", "sorted",
               [(0, [3, 1, 5, 0, 4, 2]), (7, [1, 3, 0, 5, 2, 4]), (15, [0, 1, 2, 3, 4, 5])]),
    ffss_trace("bogo_sort", "capped",
               [(0, [3, 1, 5, 0, 4, 2]), (4, [5, 2, 1, 0, 3, 4])], step_cap=4),
]


class Fragment(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
        self.scripts = []
        self._script = None

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))
        if tag == "script":
            self._script = dict(attrs)

    def handle_data(self, data):
        if self._script is not None:
            self.scripts.append((self._script, data))

    def handle_endtag(self, tag):
        if tag == "script":
            self._script = None


def parts(html):
    fragment = Fragment()
    fragment.feed(html)
    data, = (text for attrs, text in fragment.scripts if "data-psw-traces" in attrs)
    code, = (text for attrs, text in fragment.scripts if not attrs)
    return fragment, json.loads(data), code


class PyramidSortWaveTests(unittest.TestCase):
    def test_opt_in_design_keeps_the_same_replay_and_player(self):
        default = pyramid_sort_wave_html(traces=TRACES)
        self.assertEqual(default, pyramid_sort_wave_html(traces=TRACES, design=False))
        self.assertNotIn("<div data-ui-design-workspace", default)
        plain, data, script = parts(default)
        designed, new_data, new_script = parts(pyramid_sort_wave_html(traces=TRACES, design=True))
        self.assertEqual((data, script), (new_data, new_script))
        regions = {attrs["data-ui-design-region"]: attrs for _, attrs in designed.elements
                   if "data-ui-design-region" in attrs}
        self.assertEqual(list(regions), ["head", "controls", "stage"])   # 🎛️ above the tall pyramid
        self.assertIn("data-ui-design-live", regions["stage"])
        self.assertIn("data-ui-design-movable", regions["controls"])
        self.assertEqual(next(attrs for tag, attrs in plain.elements if tag == "canvas"),
                         next(attrs for tag, attrs in designed.elements if tag == "canvas"))
        labels = [attrs for _, attrs in designed.elements if "data-ui-design-words" in attrs]
        self.assertEqual([attrs["data-ui-design-words"] for attrs in labels],
                         ["Play / Restart", "Next", "Wave Sweep"])
        with self.assertRaises(ValueError):
            pyramid_sort_wave_html(design="true")

    def test_host_words_and_heading_preserve_the_replay(self):
        words = {"play": "▶️ 再生 <&>", "next": "⏭️ 次へ", "wave": "🌊 波", "speed": "速さ", "algorithm": '並べ方 "欄"', "controls": "操作",
                 "ops": "{n} 回 </script>", "status": "{n} 本", "sorted": "並んだ", "sweep": "波", "done": "完了", "capped": "{n} 回で打ち切り（{name}）"}
        _, traces, code = parts(pyramid_sort_wave_html(traces=TRACES))
        for show_title in (False, True):
            page = pyramid_sort_wave_html(title="<題>", traces=TRACES, design=True, show_title=show_title, words=words)
            fragment, data, new_code = parts(page)
            self.assertEqual((data, new_code), (traces, code))
            self.assertIn('<h%d class="psw-title" data-psw-title>Merge Sort</h' % (2 - show_title), page)
            self.assertEqual(sum(tag == "h1" for tag, _ in fragment.elements), show_title)
            named = {next(k for k in attrs if k.startswith("data-psw-")): attrs for _, attrs in fragment.elements
                     if any(k.startswith("data-psw-") for k in attrs)}
            self.assertEqual(named["data-psw-algo"]["aria-label"], words["algorithm"])
            self.assertEqual(named["data-psw-play"]["data-ui-design-words"], "再生 <&>")
            for shown in ("▶️ 再生 &lt;&amp;&gt;</button>", 'aria-label="操作"', "速さ <input", ">0 回 &lt;/script&gt;</p>", ">6 本</p>"):
                self.assertIn(shown, page)
        for options in ({"show_title": 0}, {"words": []}, {"words": {"play": " "}}, {"words": {"other": "x"}}, {"words": {"ops": "{count} 回"}}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                pyramid_sort_wave_html(**options)

    def test_both_canvas_replays_take_the_page_s_colours_around_a_black_canvas(self):
        for page in (pyramid_sort_wave_html(traces=TRACES), tetris_board_html()):
            css = page[:page.index("</style>")]
            self.assertEqual(set(re.findall(r"#[0-9a-f]{6}\b", css)), {"#06070c"})
            self.assertEqual(page.count('<button type="button" class="ui-button"'), page.count("<button"))
        for scheme, tokens in auto_theme_tokens().items():
            for text in ("--ui-fg", "--ui-muted"):
                for ground in ("--ui-panel", "--ui-bg"):
                    self.assertGreaterEqual(contrast_ratio(tokens[text], tokens[ground]), 4.5, (scheme, text, ground))

    def test_rendered_config_and_controls(self):
        html = pyramid_sort_wave_html(element_id="pyramid-fixture", traces=TRACES)
        fragment, _, _ = parts(html)
        section, = (attrs for tag, attrs in fragment.elements
                    if attrs.get("class") == "pyramid-sort-wave")
        canvas, = (attrs for tag, attrs in fragment.elements if tag == "canvas")
        settings = json.loads(section["data-pyramid-config"])
        self.assertEqual(section["id"], "pyramid-fixture")
        self.assertEqual(settings, {"bars": 6})
        self.assertEqual((canvas["width"], canvas["height"]), ("420", "440"))
        for attr in ("data-psw-algo", "data-psw-play", "data-psw-next",
                     "data-psw-wave", "data-psw-speed"):
            self.assertEqual(
                sum(attr in attrs for _, attrs in fragment.elements), 1, attr)
        self.assertIn("6 bars", html)
        options = [attrs["value"] for tag, attrs in fragment.elements if tag == "option"]
        self.assertEqual(options, ["0", "1"])
        self.assertIn("1. Merge Sort</option><option", html)
        self.assertIn("2. Bogo Sort</option>", html)
        self.assertIn('<h1 class="psw-title" data-psw-title>Merge Sort</h1>', html)
        self.assertNotIn("disabled", html)
        self.assertEqual(len(ALGORITHMS), 9)

    def test_replay_embeds_the_given_checkpoints(self):
        _, replay, _ = parts(pyramid_sort_wave_html(traces=TRACES))
        self.assertEqual([item["name"] for item in replay], ["Merge Sort", "Bogo Sort"])
        for item, trace in zip(replay, TRACES):
            self.assertEqual(item["checkpoints"],
                             [[cp["op"], cp["order"]] for cp in trace["checkpoints"]])
            self.assertEqual((item["status"], item["operations"], item["step_cap"]),
                             (trace["status"], trace["operations"], trace["step_cap"]))
        # ascii_artist's frame order: a sorted trace gets bar_count wave frames, a capped one none.
        self.assertEqual([item["wave"] for item in replay], [6, 0])

    def test_no_sort_algorithm_code_in_emitted_js(self):
        _, _, code = parts(pyramid_sort_wave_html(traces=TRACES))
        for token in ("function*", "yield", "Steps", "mulberry32", "Math.random",
                      "shuffle(", "pivot", "flip", ".sort(", "Date", "performance.now"):
            self.assertNotIn(token, code)
        self.assertIn("[data-psw-traces]", code)

    def test_output_is_deterministic(self):
        first = pyramid_sort_wave_html(traces=TRACES)
        self.assertEqual(first, pyramid_sort_wave_html(traces=copy.deepcopy(TRACES)))
        self.assertEqual(first, pyramid_sort_wave_html(traces=iter(copy.deepcopy(TRACES))))
        self.assertNotEqual(first, pyramid_sort_wave_html(traces=TRACES[:1]))

    def test_without_traces_only_the_wave_is_offered(self):
        html = pyramid_sort_wave_html(bars=120)
        fragment, replay, _ = parts(html)
        self.assertEqual(replay, [])
        self.assertIn("120 bars · no FFSS traces, wave sweep only", html)
        disabled = {next(k for k in attrs if k.startswith("data-psw-")) for _, attrs in fragment.elements
                    if "disabled" in attrs}
        self.assertEqual(disabled, {"data-psw-algo", "data-psw-play", "data-psw-next"})
        self.assertIn('data-pyramid-config="{&quot;bars&quot;:280}"', pyramid_sort_wave_html())

    def test_title_and_names_remain_text(self):
        self.assertIn('aria-label="&lt;fixture&gt;"',
                      pyramid_sort_wave_html(title="<fixture>"))
        trace = copy.deepcopy(TRACES[0])
        trace["algorithm"] = "</script><b>x"
        html = pyramid_sort_wave_html(traces=[trace])
        self.assertNotIn("</script><b>", html)
        self.assertEqual(parts(html)[1][0]["name"], "</script><b>x")

    def test_invalid_input_is_rejected(self):
        def broken(**change):
            trace = copy.deepcopy(TRACES[0])
            trace.update(change)
            return [trace]

        for options in ({"element_id": ""}, {"element_id": "pyramid\n"}, {"bars": 1}, {"bars": True},
                        {"bars": 7, "traces": TRACES},
                        {"traces": [json.dumps(TRACES[0])]},
                        {"traces": broken(schema="pyramid-sort-wave/v0")},
                        {"traces": broken(status="done")},
                        {"traces": broken(checkpoints=[])},
                        {"traces": broken(checkpoints=[{"op": 0, "order": [0, 0, 1, 2, 3, 4]}])},
                        {"traces": broken(checkpoints=[{"op": -1, "order": [0, 1, 2, 3, 4, 5]}])},
                        {"traces": broken(checkpoints=[{"op": 3, "order": [1, 0, 2, 3, 4, 5]}])},
                        {"traces": TRACES + [ffss_trace("tim_sort", "sorted", [(0, [0, 1, 2])], n=3)]}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                pyramid_sort_wave_html(**options)


REPLAY_JS = r"""
const {config, traces, words, code, speed, press} = data;
const N = config.bars, W = 420, H = 440, barH = (H - 40) / N;
const paints = [];
let paint = null;
const ctx = {
  fillStyle: "",
  fillRect(x, y, w, h) {
    if (x === 0 && y === 0 && w === W && h === H) paints.push(paint = {order: [], wave: -1});
    else if (x === 0 && w === W && h === 32) paint.wave = Math.round((y + 16 - 20) / barH);
    else paint.order.push(Math.round(((w / (W - 44)) - 0.03) / 0.97 * (N - 1)));
  },
  createLinearGradient() { return {addColorStop() {}}; },
};
const node = (extra) => ({textContent: "", value: "", on: null,
  addEventListener(type, fn) { this.on = fn; }, ...extra});
const els = {
  "[data-psw-traces]": node({textContent: traces}),
  "[data-psw-words]": node({textContent: words}),
  "[data-psw-canvas]": node({width: W, height: H, getContext: () => ctx}),
  "[data-psw-speed]": node({value: String(speed)}),
};
for (const name of ["step", "title", "ops", "status", "algo", "play", "next", "wave"]) {
  els[`[data-psw-${name}]`] = node();
}
const root = {dataset: {pyramidConfig: JSON.stringify(config)}, querySelector: (s) => els[s]};
globalThis.document = {getElementById: () => root};
let queue = [];
globalThis.requestAnimationFrame = (fn) => { queue.push(fn); return queue.length; };
globalThis.cancelAnimationFrame = () => { queue = []; };
const run = () => { for (let guard = 0; queue.length && guard < 10000; guard++) queue.shift()(); };
new Function(code)();
run();
const runs = [{paints: paints.splice(0), status: els["[data-psw-status]"].textContent,
  operations: els["[data-psw-ops]"].textContent}];
for (const name of press) {
  els[`[data-psw-${name}]`].on();
  run();
  runs.push({paints: paints.splice(0), status: els["[data-psw-status]"].textContent,
  operations: els["[data-psw-ops]"].textContent});
}
"""


def replay_in_node(html, speed, press=()):
    fragment, _, code = parts(html)
    section, = (attrs for _, attrs in fragment.elements if attrs.get("class") == "pyramid-sort-wave")
    data_text = html[html.index("data-psw-traces>") + len("data-psw-traces>"):]
    data_text = data_text[:data_text.index("</script>")]
    words, = (text for attrs, text in fragment.scripts if "data-psw-words" in attrs)
    data = {"config": json.loads(unescape(section["data-pyramid-config"])), "traces": data_text, "words": words,
            "code": code, "speed": speed, "press": list(press)}
    return json.loads(node_js(f"const data={json.dumps(data)};\n{REPLAY_JS}\nconsole.log(JSON.stringify(runs));").stdout)


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_canvas_replays_checkpoints_then_one_wave_bar_per_logical_frame():
    html = pyramid_sort_wave_html(traces=TRACES)
    runs = replay_in_node(html, 8, press=("next", "wave"))
    sorted_run, capped_run, wave_run = runs
    orders = [cp["order"] for cp in TRACES[0]["checkpoints"]]
    expected = ([{"order": order, "wave": -1} for order in orders]
                + [{"order": orders[-1], "wave": i} for i in range(6)]
                + [{"order": orders[-1], "wave": -1}])
    assert sorted_run["paints"] == expected
    assert sorted_run["status"] == "Complete"
    assert capped_run["paints"] == [{"order": cp["order"], "wave": -1} for cp in TRACES[1]["checkpoints"]] + [
        {"order": TRACES[1]["checkpoints"][-1]["order"], "wave": -1}]
    assert capped_run["status"] == "Capped cleanly at 4 — Bogo Sort never finished"
    assert wave_run["paints"] == [{"order": list(range(6)), "wave": -1}] + [
        {"order": list(range(6)), "wave": i} for i in range(6)] + [{"order": list(range(6)), "wave": -1}]
    # Slower paints show the same logical frames, each once: frame-indexed, not timed.
    assert replay_in_node(html, 1)[0]["paints"] == expected
    assert [p["wave"] for p in replay_in_node(html, 16)[0]["paints"]] == [-1, -1, 1, 3, 5, -1]


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_fast_replay_shows_final_operation_count_even_if_checkpoints_are_skipped():
    html = pyramid_sort_wave_html(traces=TRACES)
    sorted_run, capped_run, wave_run = replay_in_node(html, 64, press=("next", "wave"))
    assert (sorted_run["status"], sorted_run["operations"]) == ("Complete", "15 operations")
    assert capped_run["status"] == "Capped cleanly at 4 — Bogo Sort never finished"
    assert capped_run["operations"] == "4 operations"
    assert wave_run["operations"] == "0 operations"
    said = replay_in_node(pyramid_sort_wave_html(traces=TRACES, words={
        "ops": "{n} 回", "done": "完了", "capped": "{n} 回で $& `打ち切り`（{name}）"}), 64, press=("next",))
    assert [(run["status"], run["operations"]) for run in said] == [("完了", "15 回"), ("4 回で $& `打ち切り`（Bogo Sort）", "4 回")]
