"""Python-assembled Pyramid Sort Wave Canvas UI (no committed .html file).

Refs #551, myon-bioinformatics/myon-bioinformatics#684. The 280-bar rainbow
pyramid and the glowing white completion wave sweep are emitted from Python,
like :mod:`pswlib.etch_sketch_ui`, so ``ui.html`` stays the only committed
HTML page.

Responsibility (RFP): no sorting happens here. The caller passes the
``pyramid-sort-wave/v1`` trace records of FluidFullSpeedSimulation
(``pyramid_sort_wave_ffss.run_experiment``, as JSON-serialisable mappings);
they are embedded at build time and the Canvas only replays their checkpoints,
one logical frame at a time, followed by ``bar_count`` wave frames for a
sorted trace (ascii_artist's ``pyramid-sort-wave-frames/v1`` order). Without
traces only the completion wave over the ordered pyramid is offered.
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
}
_LIVE = ("ops", "status", "sorted", "sweep", "done", "capped")   # 🔤 the lines the replay writes
_WORDS = {
    "play": "▶️ Play / Restart", "next": "⏭️ Next", "wave": "🌊 Wave Sweep", "speed": "Speed",
    "algorithm": "Algorithm", "controls": "Controls", "ops": "{n} operations",
    "status": "Shape: Pyramid · {n} bars · shuffled start",
    "empty": "Shape: Pyramid · {n} bars · no FFSS traces, wave sweep only",
    "sorted": "Sorted — running white wave sweep", "sweep": "Completion wave sweep", "done": "Complete",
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
        frames = []
        for checkpoint in checkpoints:
            order = checkpoint.get("order") if isinstance(checkpoint, Mapping) else None
            if not isinstance(order, list) or sorted(order) != list(range(n)):
                raise ValueError(f"every checkpoint order must be a permutation of 0..{n - 1}")
            frames.append([_count(checkpoint.get("op"), "checkpoint op"), order])
        if status == "sorted" and frames[-1][1] != list(range(n)):
            raise ValueError("a sorted trace must end on the ordered pyramid")
        name = str(trace.get("algorithm"))
        step_cap = trace.get("step_cap")
        replay.append({
            "name": ALGORITHMS.get(name, name),
            "status": status,
            "operations": _count(trace.get("operations"), "operations"),
            "step_cap": None if step_cap is None else _count(step_cap, "step_cap"),
            "checkpoints": frames,
            "wave": n if status == "sorted" else 0,
        })
    return (DEFAULT_BARS if bars is None else bars), replay


def pyramid_sort_wave_html(
    *,
    title: str = "Pyramid Sort Wave",
    element_id: str = "pyramid-sort-wave",
    bars: int | None = None,
    traces: Iterable[Mapping[str, object]] = (),
    design: bool = False,
    show_title: bool = True,
    words: Mapping[str, str] | None = None,
) -> str:
    """Return a self-contained HTML fragment replaying FFSS sort traces.

    ``traces`` are FluidFullSpeedSimulation ``pyramid-sort-wave/v1`` records
    (``dataclasses.asdict`` of ``pyramid_sort_wave_ffss.run_experiment()``);
    their checkpoints are embedded as JSON and replayed on the Canvas, one
    logical frame per step of the speed slider, then the white completion
    wave advances one bar per logical frame. ``bars`` defaults to the traces'
    ``bar_count`` (``DEFAULT_BARS`` without traces) and must match it. With no
    traces only the wave sweep over the ordered pyramid is offered. ``title``
    is rendered as text. ``words`` overrides any label or status line of ``_WORDS``
    as plain text; ``{n}`` is the count and ``{name}`` the algorithm. With
    ``show_title=False`` the host has its own h1: the algorithm's name is an h2.
    ``design`` exposes only closed host layout regions and static labels;
    the existing rendering, event handling and data remain unchanged.
    """
    workspace, workspace_end, head_design, stage_design, control_design = _design_regions(design)
    eid = _validate_part_scope(element_id, "element_id")
    if not isinstance(show_title, bool):
        raise ValueError("show_title must be bool")
    labels = _part_words(words, _WORDS, "pyramid")
    if {slot for word in labels.values() for slot in re.findall(r"\{.*?\}", word)} - {"{n}", "{name}"}:
        raise ValueError("a pyramid word fills only {n} and {name}")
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
    first = escape(replay[0]["name"]) if replay else say["wave"]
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
        f'<button type="button" class="ui-button" data-psw-wave{attrs("wave")}>{say["wave"]}</button>'
        f'<label class="psw-speed">{say["speed"]} '
        '<input type="range" min="1" max="64" value="8" data-psw-speed>'
        "</label></section>"
        f'<div class="psw-stage"{stage_design}>'
        '<canvas data-psw-canvas width="420" height="440"></canvas>'
        f'<p class="psw-ops" data-psw-ops>{say["ops"].replace("{n}", "0")}</p>'
        f'<p class="psw-sub" data-psw-status>{say["status" if replay else "empty"].replace("{n}", str(n))}</p>'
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
  const waveBtn = root.querySelector("[data-psw-wave]");
  const speedRange = root.querySelector("[data-psw-speed]");
  const ordered = Array.from({ length: N }, (_, i) => i);

  function barColor(v) {
    const hue = (v / (N - 1)) * 285;
    return `hsl(${hue} 100% 54%)`;
  }

  function draw(arr, waveIdx = -1) {
    const w = cv.width;
    const h = cv.height;
    ctx.fillStyle = "#06070c";
    ctx.fillRect(0, 0, w, h);

    const padY = 20;
    const usableH = h - padY * 2;
    const barH = usableH / N;
    const maxBarW = w - 44;

    for (let row = 0; row < N; row++) {
      const v = arr[row];
      const frac = 0.03 + 0.97 * (v / (N - 1));
      const bw = maxBarW * frac;
      const x = (w - bw) / 2;
      const y = padY + row * barH;

      const inWave = waveIdx >= 0 && Math.abs(row - waveIdx) <= 4;
      if (inWave) {
        ctx.fillStyle = Math.abs(row - waveIdx) <= 1 ? "#ffffff" : "#bff7ff";
      } else {
        ctx.fillStyle = barColor(v);
      }
      ctx.fillRect(x, y, bw, Math.max(1.2, barH));
    }

    if (waveIdx >= 0 && waveIdx < N) {
      const y = padY + waveIdx * barH;
      const glow = ctx.createLinearGradient(0, y - 16, 0, y + 16);
      glow.addColorStop(0, "rgba(180,245,255,0)");
      glow.addColorStop(0.5, "rgba(255,255,255,0.55)");
      glow.addColorStop(1, "rgba(180,245,255,0)");
      ctx.fillStyle = glow;
      ctx.fillRect(0, y - 16, w, 32);
    }
  }

  let rafId = 0;
  let currentIdx = 0;
  let trace = null;   // the replayed record, or the wave-only one
  let cursor = 0;     // logical frame position (speed / 8 frames per paint)
  let shown = -1;

  // Logical frame f: checkpoints first, then trace.wave sweep frames.
  function show(f) {
    const cps = trace.checkpoints;
    if (f < cps.length) {
      const [op, order] = cps[f];
      opsLabel.textContent = say("ops", {n: op.toLocaleString()});
      draw(order);
    } else {
      draw(cps[cps.length - 1][1], f - cps.length);
    }
  }

  function finish() {
    const cps = trace.checkpoints;
    draw(cps[cps.length - 1][1]);
    // Fast playback can skip the last checkpoint; the record owns the final count.
    if (trace.operations !== undefined) opsLabel.textContent = say("ops", {n: trace.operations.toLocaleString()});
    statusLabel.textContent = trace.status === "capped" ? say("capped", {n: trace.step_cap, name: trace.name}) : say("done");
  }

  function play(next) {
    cancelAnimationFrame(rafId);
    trace = next;
    cursor = 0;
    shown = -1;
    rafId = requestAnimationFrame(tick);
  }

  function startAlgo(idx) {
    currentIdx = idx;
    algoSelect.value = String(idx);
    const meta = TRACES[idx];
    stepLabel.textContent = `${idx + 1} / ${TRACES.length}`;
    algoTitle.textContent = meta.name;
    opsLabel.textContent = say("ops", {n: 0});
    statusLabel.textContent = say("status", {n: N});
    play(meta);
  }

  function tick() {
    const total = trace.checkpoints.length + trace.wave;
    const f = Math.floor(cursor);
    if (f >= total) {
      finish();
      return;
    }
    if (f !== shown) {
      if (f === trace.checkpoints.length) {
        statusLabel.textContent = say("sorted");
      }
      show(f);
      shown = f;
    }
    cursor += Number(speedRange.value) / 8;
    rafId = requestAnimationFrame(tick);
  }

  algoSelect.addEventListener("change", () => startAlgo(Number(algoSelect.value)));
  playBtn.addEventListener("click", () => startAlgo(currentIdx));
  nextBtn.addEventListener("click", () => startAlgo((currentIdx + 1) % TRACES.length));
  waveBtn.addEventListener("click", () => {
    statusLabel.textContent = say("sweep");
    play({ status: "sorted", checkpoints: [[0, ordered]], wave: N });
  });

  if (TRACES.length) startAlgo(0);
  else draw(ordered);
})();
"""
