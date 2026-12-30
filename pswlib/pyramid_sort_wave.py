"""Standard sort checkpoint Canvas replay (the existing pyramid-sort-wave/v1 input).

Responsibility (RFP): FFSS supplies real sorting checkpoints and operation counts;
this one existing UI replays each with a neutral bar chart, never sorts, never
invents completion frames. The route/schema name stays so existing callers use
the same player.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from html import escape
import json
import re

from pswlib.object_part_colors import _validate_part_scope
from pswlib.shared import _attr_json, _refuse_style_end, script_json
from pswlib.theme import design_label_attrs, _attr_labels, _attr_text, _design_regions, _game_stage_css, _part_words  # 🎨 #710: themes and presets live in pswlib/theme.py

__all__ = [
    "ALGORITHMS",
    "DEFAULT_BARS",
    "pyramid_sort_wave_html",
]

DEFAULT_BARS = 280
# Display labels for FFSS's algorithm ids; an unknown id is shown as written.
ALGORITHMS = {
    "pancake_sort": "Pancake Sort",
    "tim_sort": "Tim Sort",
    "odd_even_sort": "Odd-Even Sort",
    "merge_sort": "Merge Sort",
    "patience_sort": "Patience Sort",
    "comb_sort": "Comb Sort",
    "pdq_sort": "PDQ Sort",
    "selection_sort": "Selection Sort",
    "bogo_sort": "Bogo Sort",
    "bubble_sort": "Bubble Sort",
    "insertion_sort": "Insertion Sort",
    "heap_sort": "Heap Sort",
    "quick_sort": "Quick Sort",
    "shell_sort": "Shell Sort",
    "counting_sort": "Counting Sort",
    "radix_sort": "Radix Sort",
    "cocktail_sort": "Cocktail Sort",
    "gnome_sort": "Gnome Sort",
}
_LIVE = ("ops", "status", "done", "capped")
_WORDS = {
    "play": "▶️ Play / Restart", "next": "⏭️ Next", "speed": "Speed",
    "algorithm": "Algorithm", "controls": "Controls", "ops": "{n} operations",
    "status": "{n} bars · checkpoint {frame}/{frames}",
    "empty": "{n} bars · no FFSS traces",
    "done": "Complete",
    "capped": "Capped cleanly at {n} — {name} never finished",
}

def _validate_bars(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 2:
        raise ValueError(f"bars must be an int >= 2, got {value!r}")
    return value


def _count(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be an int >= 0, got {value!r}")
    return value


def _replay(traces: Iterable[Mapping[str, object]], bars: int | None) -> tuple[int, list[dict[str, object]]]:
    """Check FFSS ``pyramid-sort-wave/v1`` records and keep what the replay draws."""
    replay = []
    for trace in traces:
        if not isinstance(trace, Mapping) or trace.get("schema") != "pyramid-sort-wave/v1":
            raise ValueError("traces must be FFSS pyramid-sort-wave/v1 mappings")
        n = _validate_bars(trace.get("bar_count"))
        bars = n if bars is None else bars
        if n != bars:
            raise ValueError(f"every trace must have bar_count {bars}, got {n}")
        status = trace.get("status")
        if status not in ("sorted", "capped"):
            raise ValueError(f"trace status must be 'sorted' or 'capped', got {status!r}")
        checkpoints = trace.get("checkpoints")
        if not isinstance(checkpoints, list) or not checkpoints:
            raise ValueError("every trace needs at least one checkpoint")
        frames, expected, previous = [], None, -1
        operations = _count(trace.get("operations"), "operations")
        for checkpoint in checkpoints:
            order = checkpoint.get("order") if isinstance(checkpoint, Mapping) else None
            if (not isinstance(order, list) or len(order) != n
                    or any(type(v) is not int or abs(v) > 2**53 - 1 for v in order)):
                raise ValueError("every checkpoint must hold the original number of safe integer values")
            values = sorted(order)
            if expected is None:
                expected = values
            elif values != expected:
                raise ValueError("every checkpoint must preserve the input multiset")
            op = _count(checkpoint.get("op"), "checkpoint op")
            if op < previous:
                raise ValueError("checkpoint operations must not go backwards")
            frames.append([op, order])
            previous = op
        if frames[0][0] != 0 or previous != operations:
            raise ValueError("replay must include the initial and final operation counts")
        if status == "sorted" and frames[-1][1] != expected:
            raise ValueError("a sorted trace must end in ascending order")
        name = str(trace.get("algorithm"))
        step_cap = trace.get("step_cap")
        if step_cap is not None:
            step_cap = _count(step_cap, "step_cap")
            if operations > step_cap:
                raise ValueError("operation count exceeds step cap")
        if status == "capped" and (step_cap is None or operations != step_cap or frames[-1][1] == expected):
            raise ValueError("a capped trace must stop unsorted at its cap")
        replay.append({
            "name": ALGORITHMS.get(name, name),
            "status": status,
            "operations": operations,
            "step_cap": step_cap,
            "checkpoints": frames,
        })
    return (DEFAULT_BARS if bars is None else bars), replay


def pyramid_sort_wave_html(
    *,
    title: str = "Sort replay",
    element_id: str = "pyramid-sort-wave",
    bars: int | None = None,
    traces: Iterable[Mapping[str, object]] = (),
    design: bool = False,
    show_title: bool = True,
    words: Mapping[str, str] | None = None,
) -> str:
    """Replay FFSS checkpoint records on a single neutral bar chart.

    The existing schema and route remain; no animation-only frames are made.
    Signed values and duplicates remain in their actual positions. Labels and
    the status's {n}/{name}/{frame}/{frames} are supplied by the host.
    """
    workspace, workspace_end, head_design, stage_design, control_design = _design_regions(design)
    eid = _validate_part_scope(element_id, "element_id")
    if not isinstance(show_title, bool):
        raise ValueError("show_title must be bool")
    labels = _part_words(words, _WORDS, "pyramid")
    if {slot for word in labels.values() for slot in re.findall(r"\{.*?\}", word)} - {"{n}", "{name}", "{frame}", "{frames}"}:
        raise ValueError("sort words fill only {n}, {name}, {frame} and {frames}")
    n, replay = _replay(traces, None if bars is None else _validate_bars(bars))
    safe_title = _attr_text(title)
    config_json = _attr_json({"bars": n}, ensure_ascii=True)
    replay_json = script_json(replay, ensure_ascii=True, separators=(",", ":"))
    options = "".join(
        f'<option value="{i}">{i + 1}. {escape(item["name"])}</option>'
        for i, item in enumerate(replay))
    disabled = "" if replay else " disabled"
    say = _attr_labels(labels)
    attrs = lambda key: design_label_attrs(labels[key]) if design else ""
    first = escape(replay[0]["name"]) if replay else safe_title
    heading = "h1" if show_title else "h2"
    live_json = script_json({key: labels[key] for key in _LIVE}, ensure_ascii=True, separators=(",", ":"))

    css = (
        _game_stage_css(eid, "psw", 440, "sub") +
        f"#{eid} .psw-step{{letter-spacing:.14em;color:var(--ui-muted);margin:0 0 4px}}"
        f"#{eid} .psw-ops{{margin:12px 0 4px}}"
        f"#{eid} .psw-sub{{color:var(--ui-muted);margin:0}}"
    )
    _refuse_style_end(css)
    script = _SCRIPT.replace("__ELEMENT_ID__", json.dumps(eid))

    return (
        f"<style>{css}</style>"
        f'<section id="{eid}" class="pyramid-sort-wave" '
        f'data-pyramid-config="{config_json}" aria-label="{safe_title}">'
        f'<script type="application/json" data-psw-traces>{replay_json}</script>'
        f'<script type="application/json" data-psw-words>{live_json}</script>'
        + workspace + f'<header class="psw-head"{head_design}>'
        f'<p class="psw-step" data-psw-step>{min(1, len(replay))} / {len(replay)}</p>'
        f'<{heading} class="psw-title" data-psw-title>{first}</{heading}>'
        "</header>"
        # 🎛️ the controls stand above the tall pyramid, so they show without scrolling
        f'<section class="psw-controls" aria-label="{say["controls"]}"{control_design}>'
        f'<select class="ui-input" data-psw-algo aria-label="{say["algorithm"]}"{disabled}>{options}</select>'
        f'<button type="button" class="ui-button" data-psw-play{disabled}{attrs("play")}>{say["play"]}</button>'
        f'<button type="button" class="ui-button" data-psw-next{disabled}{attrs("next")}>{say["next"]}</button>'
        f'<label class="psw-speed">{say["speed"]} '
        f'<input type="range" min="1" max="64" value="8" data-psw-speed{disabled}>'
        "</label></section>"
        f'<div class="psw-stage"{stage_design}>'
        f'<canvas data-psw-canvas width="420" height="240" role="img" aria-label="{safe_title}"></canvas>'
        f'<p class="psw-ops" data-psw-ops>{say["ops"].replace("{n}", "0")}</p>'
        f'<p class="psw-sub" data-psw-status>{say["status" if replay else "empty"].replace("{n}", str(n)).replace("{frame}", "1").replace("{frames}", str(len(replay[0]["checkpoints"])) if replay else "0")}</p>'
        "</div>" + workspace_end + "</section>"
        f"<script>{script}</script>"
    )


_SCRIPT = r"""
(() => {
  const root = document.getElementById(__ELEMENT_ID__);
  if (!root) return;
  const cfg = JSON.parse(root.dataset.pyramidConfig || "{}");
  const N = cfg.bars;
  // FFSS checkpoints embedded at build time: the page replays, it never sorts.
  const TRACES = JSON.parse(root.querySelector("[data-psw-traces]").textContent);
  const WORDS = JSON.parse(root.querySelector("[data-psw-words]").textContent);
  const say = (key, slots = {}) => WORDS[key].replace(/\{(\w+)\}/g, (all, slot) => slots[slot] ?? all);
  const cv = root.querySelector("[data-psw-canvas]");
  const ctx = cv.getContext("2d");
  const stepLabel = root.querySelector("[data-psw-step]");
  const algoTitle = root.querySelector("[data-psw-title]");
  const opsLabel = root.querySelector("[data-psw-ops]");
  const statusLabel = root.querySelector("[data-psw-status]");
  const algoSelect = root.querySelector("[data-psw-algo]");
  const playBtn = root.querySelector("[data-psw-play]");
  const nextBtn = root.querySelector("[data-psw-next]");
  const speedRange = root.querySelector("[data-psw-speed]");
  const ordered = Array.from({ length: N }, (_, i) => i);

  // Standard bars on the existing high-contrast canvas, with a zero axis for
  // signed traces. Values are not ranked or sorted by the browser.
  function draw(arr, before = arr) {
    const w = cv.width, h = cv.height, pad = 10;
    let low = 0, high = 0;
    for (const v of arr) { low = Math.min(low, v); high = Math.max(high, v); }
    const scale = (h - 2 * pad) / (high - low || 1);
    const y = v => pad + (high - v) * scale, zero = y(0), slot = (w - 2 * pad) / arr.length;
    ctx.fillStyle = "#06070c";
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "#89939e";
    ctx.fillRect(pad, zero, w - 2 * pad, 1);
    arr.forEach((v, i) => {
      const x = pad + (i + 0.1) * slot, bw = Math.max(0.6, slot * 0.8);
      ctx.fillStyle = v === before[i] ? "#c9d1d9" : "#ffffff";
      ctx.fillRect(x, Math.min(y(v), zero), bw, Math.max(1, Math.abs(y(v) - zero)));
    });
  }

  let rafId = 0, currentIdx = 0, trace = null, cursor = 0, lastPaint = null;

  function show(f) {
    const [op, order] = trace.checkpoints[f];
    opsLabel.textContent = say("ops", {n: op.toLocaleString()});
    statusLabel.textContent = say("status", {n: N, frame: f + 1, frames: trace.checkpoints.length});
    draw(order, f ? trace.checkpoints[f - 1][1] : order);
  }

  function finish() {
    opsLabel.textContent = say("ops", {n: trace.operations.toLocaleString()});
    statusLabel.textContent = trace.status === "capped" ? say("capped", {n: trace.step_cap, name: trace.name}) : say("done");
  }

  function startAlgo(idx) {
    cancelAnimationFrame(rafId);
    currentIdx = idx;
    algoSelect.value = String(idx);
    trace = TRACES[idx];
    stepLabel.textContent = `${idx + 1} / ${TRACES.length}`;
    algoTitle.textContent = trace.name;
    cursor = 0;
    lastPaint = null;
    show(cursor);
    if (trace.checkpoints.length === 1) finish();
    else rafId = requestAnimationFrame(tick);
  }

  // The existing browser animation timestamp sets pace, but every recorded
  // checkpoint is drawn once, even at high speed or a slow display refresh.
  function tick(now) {
    if (root.isConnected === false) return;
    if (lastPaint === null) lastPaint = now;
    if (now - lastPaint >= (1000 / 60) * 8 / Number(speedRange.value)) {
      lastPaint = now;
      show(++cursor);
      if (cursor >= trace.checkpoints.length - 1) { finish(); return; }
    }
    rafId = requestAnimationFrame(tick);
  }

  algoSelect.addEventListener("change", () => startAlgo(Number(algoSelect.value)));
  playBtn.addEventListener("click", () => startAlgo(currentIdx));
  nextBtn.addEventListener("click", () => startAlgo((currentIdx + 1) % TRACES.length));

  if (TRACES.length) startAlgo(0);
  else draw(ordered);
})();
"""
