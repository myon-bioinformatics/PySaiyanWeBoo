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

from pysaiyanweboo import UI_FONT, _refuse_style_end, _validate_part_scope, design_label_attrs   # 🪪 one id check and style guard (#602)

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
) -> str:
    """Return a self-contained HTML fragment replaying FFSS sort traces.

    ``traces`` are FluidFullSpeedSimulation ``pyramid-sort-wave/v1`` records
    (``dataclasses.asdict`` of ``pyramid_sort_wave_ffss.run_experiment()``);
    their checkpoints are embedded as JSON and replayed on the Canvas, one
    logical frame per step of the speed slider, then the white completion
    wave advances one bar per logical frame. ``bars`` defaults to the traces'
    ``bar_count`` (``DEFAULT_BARS`` without traces) and must match it. With no
    traces only the wave sweep over the ordered pyramid is offered. ``title``
    is rendered as text.
    ``design`` exposes only closed host layout regions and static labels;
    the existing rendering, event handling and data remain unchanged.
    """
    if type(design) is not bool:
        raise ValueError("design must be a boolean")
    eid = _validate_part_scope(element_id, "element_id")
    n, replay = _replay(traces, None if bars is None else _validate_bars(bars))
    safe_title = escape(str(title), quote=True)
    config_json = escape(
        json.dumps({"bars": n}, separators=(",", ":")), quote=True)
    # JSON in a <script> data block: "<" is escaped so no text can close it.
    replay_json = json.dumps(replay, separators=(",", ":")).replace("<", "\\u003c")
    options = "".join(
        f'<option value="{i}">{i + 1}. {escape(item["name"])}</option>'
        for i, item in enumerate(replay))
    disabled = "" if replay else " disabled"
    first = escape(replay[0]["name"]) if replay else "Wave Sweep"
    start = "shuffled start" if replay else "no FFSS traces, wave sweep only"

    css = (
        f"#{eid}{{--bg:#07080d;--panel:#10131d;--line:#23283b;--text:#eef1f8;"
        "--muted:#98a2b8;--accent:#6ce5ff;display:flex;flex-direction:column;"
        "align-items:center;padding:20px 14px 32px;box-sizing:border-box;"
        "background:radial-gradient(circle at 50% 25%,#121728 0%,var(--bg) 68%);"
        "color:var(--text);"
        f"font-family:{UI_FONT}}}"
        f"#{eid} *{{box-sizing:border-box}}"
        f"#{eid} .psw-head{{text-align:center;margin-bottom:12px}}"
        f"#{eid} .psw-step{{font-size:13px;letter-spacing:.14em;"
        "color:var(--muted);margin:0 0 4px}"
        f"#{eid} .psw-title{{font-size:clamp(22px,4vw,30px);margin:0;"
        "letter-spacing:.02em}"
        f"#{eid} .psw-stage{{width:min(100%,440px);background:var(--panel);"
        "border:1px solid var(--line);border-radius:16px;padding:16px 14px 12px;"
        "box-shadow:0 20px 50px rgba(0,0,0,.45)}"
        f"#{eid} canvas{{display:block;width:100%;height:auto;border-radius:10px;"
        "background:#06070c}"
        f"#{eid} .psw-ops{{text-align:center;margin:12px 0 4px;"
        "font-variant-numeric:tabular-nums;font-size:16px;color:var(--text)}"
        f"#{eid} .psw-sub{{text-align:center;font-size:12px;"
        "color:var(--muted);margin:0}"
        f"#{eid} .psw-controls{{width:min(100%,440px);display:flex;"
        "flex-wrap:wrap;gap:8px;margin-top:12px;justify-content:center}"
        f"#{eid} select,#{eid} button{{background:#141928;color:var(--text);"
        "border:1px solid #2b324b;border-radius:10px;padding:8px 12px;"
        "font-size:13px;cursor:pointer}"
        f"#{eid} button.psw-primary{{background:#183448;border-color:#2f7c9e;"
        "color:#dff9ff}"
        f"#{eid} select:hover,#{eid} button:hover{{border-color:var(--accent)}}"
        f"#{eid} .psw-speed{{display:flex;align-items:center;gap:6px;"
        "font-size:12px;color:var(--muted);padding:0 6px}"
    )
    if design:
        css += (f"#{eid} [data-ui-design-workspace]{{display:contents}}"
                f"#{eid} .psw-controls{{gap:var(--ui-game-control-gap,8px)}}"
                f"#{eid} .psw-controls button{{padding:var(--ui-game-control-padding,8px) 12px}}"
                f"#{eid} .psw-sub{{font-size:var(--ui-game-status-size,12px)}}")
    _refuse_style_end(css)
    # Optional host-controlled design regions: unchanged player and canvas nodes.
    workspace = '<div data-ui-design-workspace>' if design else ""
    workspace_end = "</div>" if design else ""
    head_design = ' data-ui-design-region="head" data-ui-design-live' if design else ""
    stage_design = ' data-ui-design-region="stage" data-ui-design-live' if design else ""
    control_design = ' data-ui-design-region="controls" data-ui-design-movable' if design else ""
    play_design = design_label_attrs("▶️ Play / Restart") if design else ""
    next_design = design_label_attrs("⏭️ Next") if design else ""
    wave_design = design_label_attrs("🌊 Wave Sweep") if design else ""

    script = _SCRIPT.replace("__ELEMENT_ID__", json.dumps(eid))

    return (
        f"<style>{css}</style>"
        f'<section id="{eid}" class="pyramid-sort-wave" '
        f'data-pyramid-config="{config_json}" aria-label="{safe_title}">'
        f'<script type="application/json" data-psw-traces>{replay_json}</script>'
        + workspace + f'<header class="psw-head"{head_design}>'
        f'<p class="psw-step" data-psw-step>{min(1, len(replay))} / {len(replay)}</p>'
        f'<h1 class="psw-title" data-psw-title>{first}</h1>'
        "</header>"
        f'<div class="psw-stage"{stage_design}>'
        '<canvas data-psw-canvas width="420" height="440"></canvas>'
        '<p class="psw-ops" data-psw-ops>0 operations</p>'
        f'<p class="psw-sub" data-psw-status>Shape: Pyramid · {n} bars · '
        f"{start}</p>"
        "</div>"
        f'<section class="psw-controls" aria-label="Controls"{control_design}>'
        f'<select data-psw-algo aria-label="Algorithm"{disabled}>{options}</select>'
        f'<button type="button" class="psw-primary" data-psw-play{disabled}{play_design}>'
        "Play / Restart</button>"
        f'<button type="button" data-psw-next{disabled}{next_design}>Next</button>'
        f'<button type="button" data-psw-wave{wave_design}>Wave Sweep</button>'
        '<label class="psw-speed">Speed '
        '<input type="range" min="1" max="64" value="8" data-psw-speed>'
        "</label></section>" + workspace_end + "</section>"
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
      opsLabel.textContent = `${op.toLocaleString()} operations`;
      draw(order);
    } else {
      draw(cps[cps.length - 1][1], f - cps.length);
    }
  }

  function finish() {
    const cps = trace.checkpoints;
    draw(cps[cps.length - 1][1]);
    // Fast playback can skip the last checkpoint; the record owns the final count.
    if (trace.operations !== undefined) opsLabel.textContent = `${trace.operations.toLocaleString()} operations`;
    if (trace.status === "capped") {
      statusLabel.textContent = `Capped cleanly at ${trace.step_cap} — ${trace.name} never finished`;
    } else {
      statusLabel.textContent = "Complete";
    }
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
    opsLabel.textContent = "0 operations";
    statusLabel.textContent = `Shape: Pyramid · ${N} bars · shuffled start`;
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
        statusLabel.textContent = "Sorted — running white wave sweep";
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
    statusLabel.textContent = "Completion wave sweep";
    play({ status: "sorted", checkpoints: [[0, ordered]], wave: N });
  });

  if (TRACES.length) startAlgo(0);
  else draw(ordered);
})();
"""
