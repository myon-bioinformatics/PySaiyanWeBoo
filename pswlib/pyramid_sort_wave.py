"""Python-assembled Pyramid Sort Wave Canvas UI (no committed .html file).

Refs #551. The 280-bar rainbow pyramid sorting visualization and the glowing
white completion wave sweep are emitted from Python, like
:mod:`pswlib.etch_sketch_ui`, so ``ui.html`` stays the only committed HTML
page. Portfolio/Pages integration is a separate step.
"""

from __future__ import annotations

from html import escape
import json
import re

__all__ = [
    "ALGORITHMS",
    "DEFAULT_BARS",
    "pyramid_sort_wave_html",
]

DEFAULT_BARS = 280
ALGORITHMS = (
    "Pancake Sort",
    "Tim Sort",
    "Odd-Even Sort",
    "Merge Sort",
    "Patience Sort",
    "Comb Sort",
    "PDQ Sort",
    "Selection Sort",
    "Bogo Sort",
)

_STYLE_CLOSE_RE = re.compile(r"</\s*style", re.IGNORECASE)
_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def _validate_element_id(value: str) -> str:
    if not isinstance(value, str) or not _ID_RE.match(value):
        raise ValueError(f"element_id must match {_ID_RE.pattern!r}, got {value!r}")
    return value


def _validate_bars(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 2:
        raise ValueError(f"bars must be an int >= 2, got {value!r}")
    return value


def pyramid_sort_wave_html(
    *,
    title: str = "Pyramid Sort Wave",
    element_id: str = "pyramid-sort-wave",
    bars: int = DEFAULT_BARS,
) -> str:
    """Return a self-contained HTML fragment for the pyramid sort wave demo.

    Inline CSS/JS only: algorithm selector, Play/Restart, Next, Wave Sweep
    preview and a speed slider drive the Canvas rendering. ``title`` is
    rendered as text.
    """
    eid = _validate_element_id(element_id)
    n = _validate_bars(bars)
    safe_title = escape(str(title), quote=True)
    config_json = escape(
        json.dumps({"bars": n}, separators=(",", ":")), quote=True)

    css = (
        f"#{eid}{{--bg:#07080d;--panel:#10131d;--line:#23283b;--text:#eef1f8;"
        "--muted:#98a2b8;--accent:#6ce5ff;display:flex;flex-direction:column;"
        "align-items:center;padding:20px 14px 32px;box-sizing:border-box;"
        "background:radial-gradient(circle at 50% 25%,#121728 0%,var(--bg) 68%);"
        "color:var(--text);"
        'font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}'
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
    if _STYLE_CLOSE_RE.search(css):
        raise ValueError("Inline CSS must not contain </style>")

    script = _SCRIPT.replace("__ELEMENT_ID__", json.dumps(eid))

    return (
        f"<style>{css}</style>"
        f'<section id="{eid}" class="pyramid-sort-wave" '
        f'data-pyramid-config="{config_json}" aria-label="{safe_title}">'
        '<header class="psw-head">'
        f'<p class="psw-step" data-psw-step>1 / {len(ALGORITHMS)}</p>'
        f'<h1 class="psw-title" data-psw-title>{escape(ALGORITHMS[0])}</h1>'
        "</header>"
        '<main class="psw-stage">'
        '<canvas data-psw-canvas width="420" height="440"></canvas>'
        '<p class="psw-ops" data-psw-ops>0 operations</p>'
        f'<p class="psw-sub" data-psw-status>Shape: Pyramid · {n} bars · '
        "shuffled start</p>"
        "</main>"
        '<section class="psw-controls" aria-label="Controls">'
        '<select data-psw-algo aria-label="Algorithm"></select>'
        '<button type="button" class="psw-primary" data-psw-play>'
        "Play / Restart</button>"
        '<button type="button" data-psw-next>Next</button>'
        '<button type="button" data-psw-wave>Wave Sweep</button>'
        '<label class="psw-speed">Speed '
        '<input type="range" min="1" max="40" value="14" data-psw-speed>'
        "</label></section></section>"
        f"<script>{script}</script>"
    )


_SCRIPT = r"""
(() => {
  const root = document.getElementById(__ELEMENT_ID__);
  if (!root) return;
  const cfg = JSON.parse(root.dataset.pyramidConfig || "{}");
  const N = cfg.bars;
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

  const ALGOS = [
    { id: "pancake", name: "Pancake Sort", fn: pancakeSteps },
    { id: "tim", name: "Tim Sort", fn: timSteps },
    { id: "oddeven", name: "Odd-Even Sort", fn: oddEvenSteps },
    { id: "merge", name: "Merge Sort", fn: mergeSteps },
    { id: "patience", name: "Patience Sort", fn: patienceSteps },
    { id: "comb", name: "Comb Sort", fn: combSteps },
    { id: "pdq", name: "PDQ Sort", fn: pdqSteps },
    { id: "selection", name: "Selection Sort", fn: selectionSteps },
    { id: "bogo", name: "Bogo Sort", fn: bogoSteps }
  ];

  ALGOS.forEach((a, i) => {
    const opt = document.createElement("option");
    opt.value = i;
    opt.textContent = `${i + 1}. ${a.name}`;
    algoSelect.appendChild(opt);
  });

  function mulberry32(seed) {
    let t = seed >>> 0;
    return () => {
      t += 0x6D2B79F5;
      let r = Math.imul(t ^ (t >>> 15), 1 | t);
      r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
      return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
  }

  function makeShuffled(seed = 20261218) {
    const arr = Array.from({ length: N }, (_, i) => i);
    const rng = mulberry32(seed);
    for (let i = N - 1; i > 0; i--) {
      const j = Math.floor(rng() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  function barColor(v) {
    const hue = (v / (N - 1)) * 285;
    return `hsl(${hue} 100% 54%)`;
  }

  function draw(arr, waveIdx = -1, activeIdx = -1) {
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
      } else if (row === activeIdx) {
        ctx.fillStyle = "#ffffff";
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

  function* selectionSteps(arr) {
    let ops = 0;
    for (let i = 0; i < N; i++) {
      let min = i;
      for (let j = i + 1; j < N; j++) {
        ops++;
        if (arr[j] < arr[min]) min = j;
      }
      if (min !== i) {
        [arr[i], arr[min]] = [arr[min], arr[i]];
        ops++;
        yield { ops, active: i };
      }
    }
    return { ops, done: true };
  }

  function* pancakeSteps(arr) {
    let ops = 0;
    function flip(k) {
      let l = 0, r = k;
      while (l < r) {
        [arr[l], arr[r]] = [arr[r], arr[l]];
        l++; r--; ops++;
      }
    }
    for (let size = N; size > 1; size--) {
      let max = 0;
      for (let i = 1; i < size; i++) {
        ops++;
        if (arr[i] > arr[max]) max = i;
      }
      if (max !== size - 1) {
        if (max > 0) {
          flip(max);
          yield { ops, active: max };
        }
        flip(size - 1);
        yield { ops, active: size - 1 };
      }
    }
    return { ops, done: true };
  }

  function* oddEvenSteps(arr) {
    let ops = 0, sorted = false;
    while (!sorted) {
      sorted = true;
      for (const phase of [1, 0]) {
        for (let i = phase; i < N - 1; i += 2) {
          ops++;
          if (arr[i] > arr[i + 1]) {
            [arr[i], arr[i + 1]] = [arr[i + 1], arr[i]];
            ops++;
            sorted = false;
            if (ops % 3 === 0) yield { ops, active: i };
          }
        }
      }
      yield { ops, active: -1 };
    }
    return { ops, done: true };
  }

  function* combSteps(arr) {
    let ops = 0, gap = N, sorted = false;
    while (!sorted) {
      gap = Math.floor(gap / 1.3);
      if (gap <= 1) { gap = 1; sorted = true; }
      for (let i = 0; i + gap < N; i++) {
        ops++;
        if (arr[i] > arr[i + gap]) {
          [arr[i], arr[i + gap]] = [arr[i + gap], arr[i]];
          ops++;
          sorted = false;
          if (ops % 2 === 0) yield { ops, active: i };
        }
      }
    }
    return { ops, done: true };
  }

  function* mergeSteps(arr) {
    let ops = 0;
    function* ms(lo, hi) {
      if (hi - lo <= 1) return;
      const mid = (lo + hi) >> 1;
      yield* ms(lo, mid);
      yield* ms(mid, hi);
      const left = arr.slice(lo, mid);
      const right = arr.slice(mid, hi);
      let i = 0, j = 0, k = lo;
      while (i < left.length && j < right.length) {
        ops++;
        arr[k++] = left[i] <= right[j] ? left[i++] : right[j++];
        ops++;
        if (ops % 2 === 0) yield { ops, active: k - 1 };
      }
      while (i < left.length) { arr[k++] = left[i++]; ops++; }
      while (j < right.length) { arr[k++] = right[j++]; ops++; }
      yield { ops, active: mid };
    }
    yield* ms(0, N);
    return { ops, done: true };
  }

  function* timSteps(arr) {
    let ops = 0;
    const minRun = 32;
    for (let start = 0; start < N; start += minRun) {
      const end = Math.min(start + minRun, N);
      for (let i = start + 1; i < end; i++) {
        const key = arr[i];
        let j = i - 1;
        while (j >= start && (++ops, arr[j] > key)) {
          arr[j + 1] = arr[j];
          j--;
          ops++;
        }
        arr[j + 1] = key;
        if (i % 2 === 0) yield { ops, active: j + 1 };
      }
    }
    for (let size = minRun; size < N; size *= 2) {
      for (let left = 0; left < N; left += 2 * size) {
        const mid = Math.min(N, left + size);
        const right = Math.min(N, left + 2 * size);
        if (mid >= right) continue;
        const lPart = arr.slice(left, mid);
        const rPart = arr.slice(mid, right);
        let i = 0, j = 0, k = left;
        while (i < lPart.length && j < rPart.length) {
          ops++;
          arr[k++] = lPart[i] <= rPart[j] ? lPart[i++] : rPart[j++];
          ops++;
          if (ops % 2 === 0) yield { ops, active: k - 1 };
        }
        while (i < lPart.length) { arr[k++] = lPart[i++]; ops++; }
        while (j < rPart.length) { arr[k++] = rPart[j++]; ops++; }
        yield { ops, active: mid };
      }
    }
    return { ops, done: true };
  }

  function* patienceSteps(arr) {
    let ops = 0;
    const piles = [];
    for (let idx = 0; idx < N; idx++) {
      const x = arr[idx];
      let lo = 0, hi = piles.length;
      while (lo < hi) {
        const m = (lo + hi) >> 1;
        ops++;
        if (piles[m][piles[m].length - 1] < x) lo = m + 1;
        else hi = m;
      }
      if (lo === piles.length) piles.push([x]);
      else piles[lo].push(x);
      if (idx % 4 === 0) yield { ops, active: idx };
    }
    const out = [];
    while (out.length < N) {
      let bestP = -1, bestV = Infinity;
      for (let p = 0; p < piles.length; p++) {
        if (piles[p].length > 0) {
          const v = piles[p][piles[p].length - 1];
          ops++;
          if (v < bestV) { bestV = v; bestP = p; }
        }
      }
      piles[bestP].pop();
      out.push(bestV);
      arr[out.length - 1] = bestV;
      if (out.length % 2 === 0) yield { ops, active: out.length - 1 };
    }
    return { ops, done: true };
  }

  function* pdqSteps(arr) {
    let ops = 0;
    function* ins(lo, hi) {
      for (let i = lo + 1; i <= hi; i++) {
        const key = arr[i];
        let j = i - 1;
        while (j >= lo && (++ops, arr[j] > key)) {
          arr[j + 1] = arr[j];
          j--;
          ops++;
        }
        arr[j + 1] = key;
        yield { ops, active: j + 1 };
      }
    }
    function* qs(lo, hi) {
      while (lo < hi) {
        if (hi - lo < 24) {
          yield* ins(lo, hi);
          return;
        }
        const mid = (lo + hi) >> 1;
        if (arr[mid] < arr[lo]) [arr[lo], arr[mid]] = [arr[mid], arr[lo]];
        if (arr[hi] < arr[lo]) [arr[lo], arr[hi]] = [arr[hi], arr[lo]];
        if (arr[hi] < arr[mid]) [arr[mid], arr[hi]] = [arr[hi], arr[mid]];
        const pivot = arr[mid];
        let i = lo, j = hi;
        while (i <= j) {
          while (arr[i] < pivot) { i++; ops++; }
          while (arr[j] > pivot) { j--; ops++; }
          if (i <= j) {
            [arr[i], arr[j]] = [arr[j], arr[i]];
            ops++;
            if (ops % 2 === 0) yield { ops, active: i };
            i++; j--;
          }
        }
        if (j - lo < hi - i) { yield* qs(lo, j); lo = i; }
        else { yield* qs(i, hi); hi = j; }
      }
    }
    yield* qs(0, N - 1);
    return { ops, done: true };
  }

  function* bogoSteps(arr) {
    let ops = 0;
    const rng = mulberry32(99991);
    while (ops < 220) {
      for (let i = N - 1; i > 0; i--) {
        const j = Math.floor(rng() * (i + 1));
        [arr[i], arr[j]] = [arr[j], arr[i]];
      }
      ops++;
      yield { ops, active: -1 };
    }
    return { ops, done: false };
  }

  let rafId = 0;
  let arr = makeShuffled();
  let currentIdx = 0;
  let gen = null;
  let waveIdx = -1;
  let phase = "idle"; // sorting | wave | done

  function startAlgo(idx) {
    cancelAnimationFrame(rafId);
    currentIdx = idx;
    algoSelect.value = String(idx);
    const meta = ALGOS[idx];
    stepLabel.textContent = `${idx + 1} / ${ALGOS.length}`;
    algoTitle.textContent = meta.name;
    arr = makeShuffled();
    gen = meta.fn(arr);
    waveIdx = -1;
    phase = "sorting";
    opsLabel.textContent = "0 operations";
    statusLabel.textContent = meta.id === "bogo"
      ? "Bogo Sort (step-capped preview)"
      : `Shape: Pyramid · ${N} bars · shuffled start`;
    draw(arr);
    rafId = requestAnimationFrame(tick);
  }

  function startWaveOnly() {
    cancelAnimationFrame(rafId);
    waveIdx = 0;
    phase = "wave";
    statusLabel.textContent = "Completion wave sweep";
    rafId = requestAnimationFrame(tick);
  }

  function tick() {
    if (phase === "sorting") {
      const stepsPerFrame = Number(speedRange.value);
      let last = null;
      for (let s = 0; s < stepsPerFrame; s++) {
        const r = gen.next();
        if (r.done) {
          last = r.value;
          if (last.done) {
            opsLabel.textContent = `${last.ops.toLocaleString()} operations`;
            phase = "wave";
            waveIdx = 0;
            statusLabel.textContent = "Sorted — running white wave sweep";
          } else {
            opsLabel.textContent = `${last.ops.toLocaleString()} shuffles (still shuffling)`;
            phase = "done";
            statusLabel.textContent = "Capped cleanly — Bogo Sort never finished";
          }
          draw(arr, waveIdx, -1);
          if (phase === "wave") rafId = requestAnimationFrame(tick);
          return;
        }
        last = r.value;
      }
      if (last) {
        opsLabel.textContent = `${last.ops.toLocaleString()} operations`;
        draw(arr, -1, last.active);
      }
      rafId = requestAnimationFrame(tick);
    } else if (phase === "wave") {
      draw(arr, waveIdx, -1);
      waveIdx += 5;
      if (waveIdx >= N + 8) {
        draw(arr, -1, -1);
        phase = "done";
        statusLabel.textContent = "Complete";
        return;
      }
      rafId = requestAnimationFrame(tick);
    }
  }

  algoSelect.addEventListener("change", () => startAlgo(Number(algoSelect.value)));
  playBtn.addEventListener("click", () => startAlgo(currentIdx));
  nextBtn.addEventListener("click", () => startAlgo((currentIdx + 1) % ALGOS.length));
  waveBtn.addEventListener("click", () => {
    arr = Array.from({ length: N }, (_, i) => i);
    startWaveOnly();
  });

  startAlgo(0);
})();
"""
