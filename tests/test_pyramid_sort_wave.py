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
                         ["Play / Restart", "Next"])
        with self.assertRaises(ValueError):
            pyramid_sort_wave_html(design="true")

    def test_host_words_and_heading_preserve_the_replay(self):
        words = {"play": "▶️ 再生 <&>", "next": "⏭️ 次へ", "speed": "速さ", "algorithm": '並べ方 "欄"', "controls": "操作",
                 "ops": "{n} 回 </script>", "status": "{n} 本", "done": "完了", "capped": "{n} 回で打ち切り（{name}）"}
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
        self.assertEqual((canvas["width"], canvas["height"]), ("420", "240"))
        for attr in ("data-psw-algo", "data-psw-play", "data-psw-next",
                     "data-psw-speed"):
            self.assertEqual(
                sum(attr in attrs for _, attrs in fragment.elements), 1, attr)
        self.assertIn("6 bars", html)
        options = [attrs["value"] for tag, attrs in fragment.elements if tag == "option"]
        self.assertEqual(options, ["0", "1"])
        self.assertIn("1. Merge Sort</option><option", html)
        self.assertIn("2. Bogo Sort</option>", html)
        self.assertIn('<h1 class="psw-title" data-psw-title>Merge Sort</h1>', html)
        self.assertNotIn("disabled", html)
        self.assertEqual(len(ALGORITHMS), 18)
        self.assertNotIn("data-psw-wave", html)
        self.assertNotIn("createLinearGradient", html)
        self.assertNotIn("hsl(", html)

    def test_replay_embeds_the_given_checkpoints(self):
        _, replay, _ = parts(pyramid_sort_wave_html(traces=TRACES))
        self.assertEqual([item["name"] for item in replay], ["Merge Sort", "Bogo Sort"])
        for item, trace in zip(replay, TRACES):
            self.assertEqual(item["checkpoints"],
                             [[cp["op"], cp["order"]] for cp in trace["checkpoints"]])
            self.assertEqual((item["status"], item["operations"], item["step_cap"]),
                             (trace["status"], trace["operations"], trace["step_cap"]))
        self.assertTrue(all("wave" not in item for item in replay))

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

    def test_without_traces_no_animation_only_control_is_offered(self):
        html = pyramid_sort_wave_html(bars=120)
        fragment, replay, _ = parts(html)
        self.assertEqual(replay, [])
        self.assertIn("120 bars · no FFSS traces", html)
        disabled = {next(k for k in attrs if k.startswith("data-psw-")) for _, attrs in fragment.elements
                    if "disabled" in attrs}
        self.assertEqual(disabled, {"data-psw-algo", "data-psw-play", "data-psw-next", "data-psw-speed"})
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


REPLAY_SETUP_JS = r"""
const {config, traces, words, code, speed, press, refresh} = data;
const N = config.bars, W = 420, H = 240, pad = 10;
const paints = [];
let paint = null, zero = 0, scale = 0;
const records = JSON.parse(traces);
const ctx = {
  fillStyle: "",
  fillRect(x, y, w, h) {
    if (x === 0 && y === 0 && w === W && h === H) paints.push(paint = {order: [], colors: []});
    else if (x === pad && w === W - 2 * pad && h === 1) {
      zero = y;
      const first = records[Number(els["[data-psw-algo]"].value || "0")].checkpoints[0][1];
      scale = (H - 2 * pad) / (Math.max(0,...first) - Math.min(0,...first) || 1);
    } else {
      paint.order.push(h === 1 && y === zero ? 0 : Math.round((y < zero ? h : -h) / scale));
      paint.colors.push(ctx.fillStyle);
    }
  },
};
const node = (extra) => ({textContent: "", value: "", on: null,
  addEventListener(type, fn) { this.on = fn; }, ...extra});
const els = {
  "[data-psw-traces]": node({textContent: traces}),
  "[data-psw-words]": node({textContent: words}),
  "[data-psw-canvas]": node({width: W, height: H, getContext: () => ctx}),
  "[data-psw-speed]": node({value: String(speed)}),
};
for (const name of ["step", "title", "ops", "status", "algo", "play", "next"]) {
  els[`[data-psw-${name}]`] = node();
}
const root = {dataset: {pyramidConfig: JSON.stringify(config)}, querySelector: (s) => els[s]};
globalThis.document = {getElementById: () => root};
let queue = [], now = 0;
globalThis.requestAnimationFrame = (fn) => { queue.push(fn); return queue.length; };
globalThis.cancelAnimationFrame = () => { queue = []; };
const run = () => { for (let guard = 0; queue.length && guard < 10000; guard++) queue.shift()(now += 1000 / refresh); };
"""

REPLAY_JS = REPLAY_SETUP_JS + r"""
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


def replay_data(html, speed, press=(), refresh=60):
    fragment, _, code = parts(html)
    section, = (attrs for _, attrs in fragment.elements if attrs.get("class") == "pyramid-sort-wave")
    data_text = html[html.index("data-psw-traces>") + len("data-psw-traces>"):]
    data_text = data_text[:data_text.index("</script>")]
    words, = (text for attrs, text in fragment.scripts if "data-psw-words" in attrs)
    data = {"config": json.loads(unescape(section["data-pyramid-config"])), "traces": data_text, "words": words,
            "code": code, "speed": speed, "press": list(press), "refresh": refresh}
    return data


def replay_in_node(html, speed, press=(), refresh=60):
    data = replay_data(html, speed, press, refresh)
    return json.loads(node_js(f"const data={json.dumps(data)};\n{REPLAY_JS}\nconsole.log(JSON.stringify(runs));").stdout)


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_canvas_replays_each_real_checkpoint_even_at_high_speed():
    html = pyramid_sort_wave_html(traces=TRACES)
    for refresh in (60, 120):
        for speed in (1, 8, 16, 64):
            sorted_run, capped_run, restart = replay_in_node(html, speed, press=("next", "play"), refresh=refresh)
            assert [p["order"] for p in sorted_run["paints"]] == [cp["order"] for cp in TRACES[0]["checkpoints"]]
            assert [p["order"] for p in capped_run["paints"]] == [cp["order"] for cp in TRACES[1]["checkpoints"]]
            assert restart == capped_run
            assert (sorted_run["status"], sorted_run["operations"]) == ("Complete", "15 operations")
            assert (capped_run["status"], capped_run["operations"]) == ("Capped cleanly at 4 — Bogo Sort never finished", "4 operations")
            assert {c for frame in sorted_run["paints"] for c in frame["colors"]} <= {"#c9d1d9", "#ffffff"}
    said = replay_in_node(pyramid_sort_wave_html(traces=TRACES, words={
        "ops": "{n} 回", "done": "完了", "capped": "{n} 回で $& `打ち切り`（{name}）"}), 64, press=("next",))
    assert [(run["status"], run["operations"]) for run in said] == [("完了", "15 回"), ("4 回で $& `打ち切り`（Bogo Sort）", "4 回")]


SIGNED = ffss_trace("radix_sort", "sorted", [(0, [-2, 2, 0, -2, 1]), (4, [0, -2, 1, -2, 2]), (10, [-2, -2, 0, 1, 2])], n=5)


def test_signed_duplicate_replay_validates_the_real_multiset():
    _, data, _ = parts(pyramid_sort_wave_html(traces=[SIGNED]))
    assert data[0]["checkpoints"] == [[c["op"], c["order"]] for c in SIGNED["checkpoints"]]
    for broken in ({"op": 4, "order": [-2, 2, 0, 0, 1]}, {"op": 11, "order": SIGNED["checkpoints"][1]["order"]}):
        malformed = copy.deepcopy(SIGNED)
        malformed["checkpoints"][1] = broken
        with pytest.raises(ValueError):
            pyramid_sort_wave_html(traces=[malformed])


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_canvas_replays_signed_duplicate_values_not_their_ranks():
    runs = replay_in_node(pyramid_sort_wave_html(traces=[SIGNED]), 16)
    assert [p["order"] for p in runs[0]["paints"]] == [cp["order"] for cp in SIGNED["checkpoints"]]


CHECKPOINT_ERROR = "every checkpoint must hold the original number of safe integer values"
SPAN_ERROR = "replay must include the initial and final operation counts"
CAPPED_ERROR = "a capped trace must stop unsorted at its cap"


def sample_trace(status, checkpoints, *, n=3, step_cap=None):
    return ffss_trace("merge_sort", status, checkpoints, n=n, step_cap=step_cap)


@pytest.mark.parametrize("trace,message", [
    pytest.param(sample_trace("sorted", [(0, [1, 2, 3, 4])]), CHECKPOINT_ERROR, id="single-checkpoint-too-long"),
    pytest.param(sample_trace("sorted", [(0, [1, 2])]), CHECKPOINT_ERROR, id="single-checkpoint-too-short"),
    pytest.param(sample_trace("sorted", [(0, [1, 2, 3]), (2, [1, 2, 3, 4])]), CHECKPOINT_ERROR, id="later-checkpoint-too-long"),
    pytest.param(sample_trace("sorted", [(0, [False, True, 2])]), CHECKPOINT_ERROR, id="boolean-values"),
    pytest.param(sample_trace("sorted", [(0, [0, 1, 2]), (2, [0, True, 2])]), CHECKPOINT_ERROR, id="later-boolean-value"),
    pytest.param(sample_trace("sorted", [(0, [0, 1.0, 2])]), CHECKPOINT_ERROR, id="float-value"),
    pytest.param(sample_trace("sorted", [(0, (0, 1, 2))]), CHECKPOINT_ERROR, id="tuple-order"),
    pytest.param(sample_trace("sorted", [(0, [0, 1, 2**53])]), CHECKPOINT_ERROR, id="above-safe-integer"),
    pytest.param(sample_trace("sorted", [(0, [-(2**53), 0, 1])]), CHECKPOINT_ERROR, id="below-safe-integer"),
    pytest.param({**TRACES[0], "checkpoints": [None]}, CHECKPOINT_ERROR, id="checkpoint-not-a-mapping"),
    pytest.param({**TRACES[0], "checkpoints": [{"op": 0}]}, CHECKPOINT_ERROR, id="checkpoint-without-order"),
    pytest.param(sample_trace("sorted", [(1, [1, 2, 3])]), SPAN_ERROR, id="single-checkpoint-starts-after-zero"),
    pytest.param(sample_trace("sorted", [(1, [2, 1, 3]), (3, [1, 2, 3])]), SPAN_ERROR, id="first-checkpoint-starts-after-zero"),
    pytest.param({**sample_trace("sorted", [(0, [1, 2, 3])]), "operations": 2}, SPAN_ERROR, id="final-count-mismatch"),
    pytest.param(sample_trace("sorted", [(0, [3, 2, 1]), (3, [2, 3, 1]), (2, [1, 2, 3])]),
                 "checkpoint operations must not go backwards", id="operations-go-backwards"),
    pytest.param(sample_trace("sorted", [(0, [3, 1, 2]), (3, [1, 3, 2])]),
                 "a sorted trace must end in ascending order", id="sorted-ends-unsorted"),
    pytest.param(sample_trace("sorted", [(0, [3, 1, 2])]),
                 "a sorted trace must end in ascending order", id="single-sorted-is-unsorted"),
    pytest.param(sample_trace("sorted", [(0, [3, 1, 2]), (5, [1, 2, 3])], step_cap=4),
                 "operation count exceeds step cap", id="operations-exceed-cap"),
    pytest.param(sample_trace("capped", [(0, [3, 1, 2]), (3, [1, 3, 2])], step_cap=4),
                 CAPPED_ERROR, id="capped-before-cap"),
    pytest.param(sample_trace("capped", [(0, [3, 1, 2]), (4, [1, 2, 3])], step_cap=4),
                 CAPPED_ERROR, id="capped-ends-sorted"),
    pytest.param(sample_trace("capped", [(0, [3, 1, 2]), (4, [1, 3, 2])]),
                 CAPPED_ERROR, id="capped-without-cap"),
])
def test_invalid_replay_records_are_rejected_for_the_violated_rule(trace, message):
    with pytest.raises(ValueError, match="^" + re.escape(message) + "$"):
        pyramid_sort_wave_html(traces=[trace])


@pytest.mark.parametrize("trace", [
    pytest.param(sample_trace("sorted", [(0, [2**53 - 1, 0, -(2**53 - 1)]),
                                         (1, [-(2**53 - 1), 0, 2**53 - 1])]), id="safe-integer-boundaries"),
    pytest.param(sample_trace("sorted", [(0, [1, 2, 3]), (0, [1, 2, 3]),
                                         (3, [1, 2, 3]), (3, [1, 2, 3])], step_cap=3), id="repeated-operation-counts"),
    pytest.param(sample_trace("sorted", [(0, [1, 2, 3])], step_cap=0), id="already-sorted-at-zero"),
    pytest.param(sample_trace("sorted", [(0, [2, 1, 3]), (3, [1, 2, 3])], step_cap=4), id="sorted-before-cap"),
    pytest.param(sample_trace("capped", [(0, [3, 1, 2]), (4, [1, 3, 2])], step_cap=4), id="capped-unsorted-at-cap"),
])
def test_valid_replay_boundaries_are_embedded_unchanged(trace):
    _, data, _ = parts(pyramid_sort_wave_html(traces=[trace]))
    assert data[0]["checkpoints"] == [[c["op"], c["order"]] for c in trace["checkpoints"]]
    assert (data[0]["status"], data[0]["operations"], data[0]["step_cap"]) == (
        trace["status"], trace["operations"], trace["step_cap"])


ALGORITHM_NAMES = [
    ("pancake_sort", "Pancake Sort"), ("tim_sort", "Tim Sort"),
    ("odd_even_sort", "Odd-Even Sort"), ("merge_sort", "Merge Sort"),
    ("patience_sort", "Patience Sort"), ("comb_sort", "Comb Sort"),
    ("pdq_sort", "PDQ Sort"), ("selection_sort", "Selection Sort"),
    ("bogo_sort", "Bogo Sort"), ("bubble_sort", "Bubble Sort"),
    ("insertion_sort", "Insertion Sort"), ("heap_sort", "Heap Sort"),
    ("quick_sort", "Quick Sort"), ("shell_sort", "Shell Sort"),
    ("counting_sort", "Counting Sort"), ("radix_sort", "Radix Sort"),
    ("cocktail_sort", "Cocktail Sort"), ("gnome_sort", "Gnome Sort"),
]


def algorithm_traces():
    return [ffss_trace(algorithm, "sorted", [(0, [1, 2, 3])], n=3)
            for algorithm, _ in ALGORITHM_NAMES]


def test_all_eighteen_algorithms_show_their_display_names():
    html = pyramid_sort_wave_html(traces=algorithm_traces())
    assert [item["name"] for item in parts(html)[1]] == [name for _, name in ALGORITHM_NAMES]
    assert re.findall(r'<option value="(\d+)">(.*?)</option>', html) == [
        (str(i), f"{i + 1}. {name}") for i, (_, name) in enumerate(ALGORITHM_NAMES)]


# Reuse the replay DOM, recording actual canvas rectangles at explicit timestamps.
CANVAS_JS = REPLAY_SETUP_JS + r"""
const frames = [];
const recordRect = ctx.fillRect.bind(ctx);
ctx.fillRect = (x, y, w, h) => {
  if (x === 0 && y === 0 && w === W && h === H) frames.push({rects: []});
  else frames[frames.length - 1].rects.push({color: ctx.fillStyle, x, y, w, h});
  recordRect(x, y, w, h);
};
const snapshot = () => ({
  frameCount: frames.length,
  title: els["[data-psw-title]"].textContent,
  selected: els["[data-psw-algo]"].value,
  step: els["[data-psw-step]"].textContent,
  status: els["[data-psw-status]"].textContent,
  pending: queue.length,
});
root.isConnected = true;
new Function(code)();
const states = [snapshot()];
for (const action of data.actions) {
  if ("time" in action) {
    const callbacks = queue;
    queue = [];
    for (const callback of callbacks) callback(action.time);
  } else if ("speed" in action) {
    els["[data-psw-speed]"].value = String(action.speed);
  } else if ("select" in action) {
    els["[data-psw-algo]"].value = String(action.select);
    els["[data-psw-algo]"].on();
  } else if (action.press === "disconnect") {
    root.isConnected = false;
  } else {
    els["[data-psw-" + action.press + "]"].on();
  }
  states.push(snapshot());
}
console.log(JSON.stringify({frames, states}));
"""


def canvas_in_node(traces, actions=(), speed=8):
    data = replay_data(pyramid_sort_wave_html(traces=traces), speed)
    data["actions"] = list(actions)
    return json.loads(node_js(f"const data={json.dumps(data)};\n{CANVAS_JS}").stdout)


def ticks(*times):
    return [{"time": time} for time in times]


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_canvas_highlights_only_positions_changed_from_the_previous_checkpoint():
    orders = [
        [4, 2, 1, 3],
        [2, 4, 1, 3],
        [4, 2, 1, 3],   # Returning to the initial order still changes two positions.
        [4, 2, 1, 3],
        [1, 2, 3, 4],
    ]
    trace = ffss_trace("merge_sort", "sorted", [(i, order) for i, order in enumerate(orders)], n=4)
    steps = [1000 + i * 100 for i in range(20)]
    result = canvas_in_node([trace], ticks(*steps) + [{"press": "play"}] + ticks(*steps), speed=64)
    gray, white = "#c9d1d9", "#ffffff"
    expected = [
        [gray, gray, gray, gray],
        [white, white, gray, gray],
        [white, white, gray, gray],
        [gray, gray, gray, gray],
        [white, gray, white, white],
    ]
    assert [[rect["color"] for rect in frame["rects"][1:]] for frame in result["frames"]] == expected * 2


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
@pytest.mark.parametrize("initial,final,axis,heights", [
    pytest.param([4, 2, 8, 0], [0, 2, 4, 8], 230,
                 [(120, 110), (175, 55), (10, 220), (230, 1)], id="positive"),
    pytest.param([4, 2, 8, 6], [2, 4, 6, 8], 230,
                 [(120, 110), (175, 55), (10, 220), (65, 165)], id="strictly-positive"),
    pytest.param([-2, -8, -4, 0], [-8, -4, -2, 0], 10,
                 [(10, 55), (10, 220), (10, 110), (10, 1)], id="negative"),
    pytest.param([-2, 6, 0, 3], [-2, 0, 3, 6], 175,
                 [(175, 55), (10, 165), (175, 1), (92.5, 82.5)], id="mixed"),
    pytest.param([0, 0, 0, 0], [0, 0, 0, 0], 10,
                 [(10, 1)] * 4, id="zero"),
])
def test_canvas_draws_bars_from_the_zero_axis(initial, final, axis, heights):
    checkpoints = [(0, initial)] if initial == final else [(0, initial), (1, final)]
    trace = ffss_trace("merge_sort", "sorted", checkpoints, n=4)
    result = canvas_in_node([trace], ticks(1000, 2000))
    first = result["frames"][0]["rects"]
    assert (first[0]["color"], first[0]["x"], first[0]["w"], first[0]["h"]) == ("#89939e", 10, 400, 1)
    assert first[0]["y"] == pytest.approx(axis)
    assert [(rect["y"], rect["h"]) for rect in first[1:]] == [pytest.approx(pair) for pair in heights]
    last = result["frames"][-1]["rects"]
    assert last[0]["y"] == pytest.approx(axis)
    by_value = dict(zip(initial, heights))
    assert [(rect["y"], rect["h"]) for rect in last[1:]] == [pytest.approx(by_value[v]) for v in final]


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_next_cycles_through_all_algorithms_and_returns_to_the_first():
    traces = algorithm_traces()
    result = canvas_in_node(traces, [{"press": "next"}] * (len(traces) * 2))
    expected = [i % len(ALGORITHM_NAMES) for i in range(len(result["states"]))]
    assert len(expected) == 37
    for state, i in zip(result["states"], expected):
        assert (state["title"], state["selected"], state["step"], state["status"], state["pending"]) == (
            ALGORITHM_NAMES[i][1], str(i), f"{i + 1} / 18", "Complete", 0)
    single = canvas_in_node(traces[:1], [{"press": "next"}, {"press": "next"}])
    assert [(s["title"], s["selected"], s["step"]) for s in single["states"]] == [("Pancake Sort", "0", "1 / 1")] * 3


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
@pytest.mark.parametrize("speed,interval", [(1, 8000 / 60), (8, 1000 / 60), (16, 500 / 60), (64, 125 / 60)])
def test_playback_draws_one_checkpoint_per_speed_dependent_interval(speed, interval):
    trace = sample_trace("sorted", [(0, [3, 2, 1]), (1, [2, 3, 1]), (2, [2, 1, 3]), (3, [1, 2, 3])])
    start = 1000
    last = start
    actions = ticks(start)
    for _ in range(3):
        # A small margin avoids floating-point rounding at the exact boundary.
        actions += ticks(last + interval - 0.5, last + interval + 0.001)
        last += interval + 0.001
    actions += ticks(last + 1000) + [{"press": "play"}] + ticks(10000)
    result = canvas_in_node([trace], actions, speed=speed)
    states = result["states"]
    assert [s["frameCount"] for s in states[:8]] == [1, 1, 1, 2, 2, 3, 3, 4]
    assert [s["status"] for s in states[:8]] == [
        "3 bars · checkpoint 1/4", "3 bars · checkpoint 1/4", "3 bars · checkpoint 1/4",
        "3 bars · checkpoint 2/4", "3 bars · checkpoint 2/4",
        "3 bars · checkpoint 3/4", "3 bars · checkpoint 3/4", "Complete"]
    assert [s["pending"] for s in states[:8]] == [1, 1, 1, 1, 1, 1, 1, 0]
    assert (states[8]["frameCount"], states[8]["pending"]) == (4, 0)
    assert [(s["frameCount"], s["status"], s["pending"]) for s in states[9:]] == [
        (5, "3 bars · checkpoint 1/4", 1), (5, "3 bars · checkpoint 1/4", 1)]


@pytest.mark.skipif(not node26(), reason="the replay check needs Node 26+")
def test_switching_and_disconnecting_stop_previous_animation_frames():
    single = sample_trace("sorted", [(0, [1, 2, 3])])
    capped = sample_trace("capped", [(0, [3, 2, 1]), (4, [2, 3, 1])], step_cap=4)
    result = canvas_in_node([sample_trace("sorted", [(0, [3, 2, 1]), (1, [1, 2, 3])]), single, capped], [
        {"time": 1000},
        {"speed": 64},
        {"time": 1000 + 125 / 60},
        {"select": 1},
        {"time": 2000},
        {"select": 2},
        {"time": 3000},
        {"time": 3000 + 125 / 60},
        {"select": 0},
        {"press": "disconnect"},
        {"time": 4000},
    ])
    states = result["states"]
    assert [s["frameCount"] for s in states] == [1, 1, 1, 2, 3, 3, 4, 4, 5, 6, 6, 6]
    assert states[4]["status"] == states[5]["status"] == "Complete"
    assert states[8]["status"] == "Capped cleanly at 4 — Merge Sort never finished"
    assert [states[i]["pending"] for i in (4, 5, 8, 9, 11)] == [0, 0, 0, 1, 0]

def test_initial_static_html_status_starts_at_the_first_checkpoint():
    html = pyramid_sort_wave_html(traces=TRACES)
    assert re.findall(r'<p class="psw-sub" data-psw-status>(.*?)</p>', html) == ["6 bars · checkpoint 1/3"]
