"""Interactive round-face sensory lab (5 senses + 6th sense) assembled in Python.

Composes a self-contained HTML/SVG/Canvas document for browser testing of
sight (cursor-tracking pupils), hearing (waveform + Web Audio oscillator),
touch (damped spring oscillation on pointer press), taste (voltammogram
comparison), smell (multi-peak odor spectrum), and sixth sense (proximity
perturbation ripples).

Stdlib-only; runs under ``python3 -S``.
"""

from __future__ import annotations

import json
import math
from typing import Any

from pswlib.html import tag, trusted_html

SENSES: tuple[dict[str, str], ...] = (
    {"id": "sight", "label": "視覚 Sight", "desc": "カーソル追従と空間走査波"},
    {"id": "hearing", "label": "聴覚 Hearing", "desc": "基音・倍音の波形と音声出力"},
    {"id": "touch", "label": "触覚 Touch", "desc": "押下によるばね減衰振動"},
    {"id": "taste", "label": "味覚 Taste", "desc": "電子舌ボルタモグラム比較"},
    {"id": "smell", "label": "嗅覚 Smell", "desc": "多成分の匂いスペクトル比較"},
    {"id": "sixth_sense", "label": "第六感 6th Sense", "desc": "近接距離に応じた気配・摂動波"},
)


def default_sense_waveforms() -> dict[str, dict[str, list[float]]]:
    """Return deterministic 32-sample reference and perturbed waves per sense."""
    n = 32
    sight_ref = [round(math.sin(2.0 * math.pi * i / n), 6) for i in range(n)]
    sight_obs = [round(math.sin(2.0 * math.pi * (i + 1) / n) * 0.92, 6) for i in range(n)]

    hearing_ref = [round(math.sin(2.0 * math.pi * 2 * i / n), 6) for i in range(n)]
    hearing_obs = [
        round(0.8 * math.sin(2.0 * math.pi * 2 * i / n) + 0.35 * math.sin(2.0 * math.pi * 5 * i / n), 6)
        for i in range(n)
    ]

    touch_ref = [0.0 for _ in range(n)]
    touch_obs = [round(math.exp(-0.12 * i) * math.cos(0.75 * i), 6) for i in range(n)]

    taste_ref = [round(math.exp(-((i - 10.0) ** 2) / 14.0) + 0.35 * math.exp(-((i - 22.0) ** 2) / 18.0), 6) for i in range(n)]
    taste_obs = [round(0.75 * math.exp(-((i - 12.0) ** 2) / 14.0) + 0.6 * math.exp(-((i - 22.0) ** 2) / 18.0), 6) for i in range(n)]

    smell_ref = [round(0.9 * math.exp(-((i - 7.0) ** 2) / 9.0) + 0.6 * math.exp(-((i - 19.0) ** 2) / 12.0), 6) for i in range(n)]
    smell_obs = [round(0.55 * math.exp(-((i - 7.0) ** 2) / 9.0) + 0.95 * math.exp(-((i - 21.0) ** 2) / 12.0), 6) for i in range(n)]

    sixth_ref = [round(0.08 * math.sin(2.0 * math.pi * 3 * i / n), 6) for i in range(n)]
    sixth_obs = [
        round(0.08 * math.sin(2.0 * math.pi * 3 * i / n) + (0.65 * math.exp(-((i - 16.0) ** 2) / 6.0)), 6)
        for i in range(n)
    ]

    return {
        "sight": {"reference": sight_ref, "observed": sight_obs},
        "hearing": {"reference": hearing_ref, "observed": hearing_obs},
        "touch": {"reference": touch_ref, "observed": touch_obs},
        "taste": {"reference": taste_ref, "observed": taste_obs},
        "smell": {"reference": smell_ref, "observed": smell_obs},
        "sixth_sense": {"reference": sixth_ref, "observed": sixth_obs},
    }


def _build_face_svg() -> str:
    return (
        '<svg id="sensory-face" viewBox="0 0 260 260" width="260" height="260" '
        'role="img" aria-label="Interactive round face">'
        '<circle id="sense-ripple-outer" cx="130" cy="130" r="118" fill="none" stroke="#f59e0b" '
        'stroke-width="2" stroke-dasharray="6 6" opacity="0"/>'
        '<circle id="sense-ripple-inner" cx="130" cy="130" r="102" fill="none" stroke="#ef4444" '
        'stroke-width="2.5" opacity="0"/>'
        '<g id="face-body" transform="translate(130 130) scale(1 1) translate(-130 -130)">'
        '<circle id="face-head" cx="130" cy="130" r="88" fill="#fde68a" stroke="#1f2937" stroke-width="4"/>'
        '<circle id="cheek-left" cx="84" cy="148" r="12" fill="#f87171" opacity="0.25"/>'
        '<circle id="cheek-right" cx="176" cy="148" r="12" fill="#f87171" opacity="0.25"/>'
        '<circle id="eye-left" cx="98" cy="112" r="16" fill="#ffffff" stroke="#1f2937" stroke-width="3"/>'
        '<circle id="eye-right" cx="162" cy="112" r="16" fill="#ffffff" stroke="#1f2937" stroke-width="3"/>'
        '<circle id="pupil-left" cx="98" cy="112" r="7" fill="#111827"/>'
        '<circle id="pupil-right" cx="162" cy="112" r="7" fill="#111827"/>'
        '<path id="face-mouth" d="M 98 164 Q 130 184 162 164" fill="none" stroke="#1f2937" '
        'stroke-width="4" stroke-linecap="round"/>'
        '</g>'
        '</svg>'
    )


def render_sensory_face_page(
    *,
    title: str = "Sensory Face Lab (5 Senses + 6th Sense)",
    initial_sense: str = "sight",
    waveforms: dict[str, dict[str, list[float]]] | None = None,
) -> str:
    """Build a self-contained HTML page with the interactive round face and wave lab."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    sense_ids = {s["id"] for s in SENSES}
    if initial_sense not in sense_ids:
        raise ValueError(f"initial_sense must be one of {sorted(sense_ids)}")

    waves = default_sense_waveforms() if waveforms is None else waveforms
    for sid in sense_ids:
        if sid not in waves:
            raise ValueError(f"missing waveform pair for sense {sid!r}")
        pair = waves[sid]
        ref, obs = pair.get("reference"), pair.get("observed")
        if not isinstance(ref, list) or not isinstance(obs, list) or not ref or len(ref) != len(obs):
            raise ValueError(f"invalid waveform pair for sense {sid!r}")
        if any(type(v) not in (int, float) or not math.isfinite(float(v)) for v in ref + obs):
            raise ValueError(f"non-finite waveform value for sense {sid!r}")

    buttons = "".join(
        tag(
            "button",
            s["label"],
            attrs={
                "type": "button",
                "class": "sense-btn" + (" active" if s["id"] == initial_sense else ""),
                "data-sense-btn": s["id"],
            },
        )
        for s in SENSES
    )
    waves_json = json.dumps(waves, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    senses_json = json.dumps(list(SENSES), ensure_ascii=True).replace("<", "\\u003c")

    css = """
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; padding: 24px; background: #f8fafc; color: #0f172a; }
    .lab { max-width: 920px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 20px; box-shadow: 0 4px 16px rgba(15,23,42,0.06); }
    .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 18px; }
    .sense-btn { border: 1px solid #cbd5e1; background: #f1f5f9; color: #0f172a; border-radius: 999px; padding: 8px 14px; font-weight: 600; cursor: pointer; }
    .sense-btn.active { background: #0f172a; color: #fff; border-color: #0f172a; }
    .grid { display: grid; grid-template-columns: 280px 1fr; gap: 20px; align-items: start; }
    @media (max-width: 720px) { .grid { grid-template-columns: 1fr; } }
    .stage { display: flex; flex-direction: column; align-items: center; padding: 12px; border: 1px solid #e2e8f0; border-radius: 12px; background: #f8fafc; }
    #sensory-face { cursor: pointer; user-select: none; touch-action: none; }
    .controls { display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap; justify-content: center; }
    .ctrl-btn { border: 1px solid #94a3b8; background: #fff; border-radius: 8px; padding: 6px 10px; cursor: pointer; font-size: 13px; }
    canvas { width: 100%; height: 200px; border: 1px solid #cbd5e1; border-radius: 8px; background: #ffffff; display: block; }
    .metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px; }
    .metric { background: #f1f5f9; border-radius: 8px; padding: 8px 10px; font-size: 13px; }
    .metric strong { display: block; font-size: 15px; margin-top: 2px; }
    .status-bar { margin-top: 10px; font-size: 13px; color: #334155; }
    """

    script = f"""
    const WAVES = {waves_json};
    const SENSES = {senses_json};
    const root = document.getElementById('sensory-root');
    const face = document.getElementById('sensory-face');
    const faceBody = document.getElementById('face-body');
    const pupilL = document.getElementById('pupil-left');
    const pupilR = document.getElementById('pupil-right');
    const cheekL = document.getElementById('cheek-left');
    const cheekR = document.getElementById('cheek-right');
    const mouth = document.getElementById('face-mouth');
    const rippleOuter = document.getElementById('sense-ripple-outer');
    const rippleInner = document.getElementById('sense-ripple-inner');
    const canvas = document.getElementById('wave-canvas');
    const ctx = canvas.getContext('2d');
    const statusBar = document.getElementById('sense-status');

    let currentSense = {json.dumps(initial_sense)};
    let useObserved = true;
    let touchCount = 0;
    let springAmp = 0;
    let springPhase = 0;
    let animId = null;
    let audioCtx = null;
    let audioFreq = 440;

    function computeMetrics(ref, obs) {{
      let refE = 0, obsE = 0, diffE = 0, dot = 0, maxAbs = 0;
      let refPeakIdx = 0, obsPeakIdx = 0;
      for (let i = 0; i < ref.length; i++) {{
        const r = ref[i], o = obs[i], d = o - r;
        refE += r * r;
        obsE += o * o;
        diffE += d * d;
        dot += r * o;
        if (Math.abs(d) > maxAbs) maxAbs = Math.abs(d);
        if (Math.abs(r) > Math.abs(ref[refPeakIdx])) refPeakIdx = i;
        if (Math.abs(o) > Math.abs(obs[obsPeakIdx])) obsPeakIdx = i;
      }}
      const l2 = Math.sqrt(diffE);
      const rmse = Math.sqrt(diffE / ref.length);
      const denom = Math.sqrt(refE * obsE);
      const cos = denom === 0 ? 0 : dot / denom;
      return {{ l2, rmse, maxAbs, cos, peakShift: obsPeakIdx - refPeakIdx }};
    }}

    function drawWave(ref, obs) {{
      const w = canvas.width, h = canvas.height;
      ctx.clearRect(0, 0, w, h);
      ctx.strokeStyle = '#e2e8f0';
      ctx.beginPath();
      ctx.moveTo(0, h / 2);
      ctx.lineTo(w, h / 2);
      ctx.stroke();

      const plot = (arr, color) => {{
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        for (let i = 0; i < arr.length; i++) {{
          const x = (i / (arr.length - 1)) * (w - 24) + 12;
          const y = h / 2 - arr[i] * (h * 0.34);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }}
        ctx.stroke();
      }};
      plot(ref, '#64748b');
      plot(obs, '#ef4444');
    }}

    function updateExpression(metrics) {{
      if (currentSense === 'sixth_sense' && root.dataset.alert === 'true') {{
        mouth.setAttribute('d', 'M 108 172 Q 130 158 152 172');
      }} else if (currentSense === 'taste' && metrics.cos < 0.92) {{
        mouth.setAttribute('d', 'M 98 172 Q 114 160 130 170 Q 146 180 162 168');
      }} else {{
        mouth.setAttribute('d', 'M 98 164 Q 130 184 162 164');
      }}
    }}

    function renderSense() {{
      const pair = WAVES[currentSense];
      const obs = useObserved ? pair.observed : pair.reference;
      const m = computeMetrics(pair.reference, obs);
      drawWave(pair.reference, obs);
      document.getElementById('m-l2').textContent = m.l2.toFixed(4);
      document.getElementById('m-cos').textContent = m.cos.toFixed(4);
      document.getElementById('m-shift').textContent = String(m.peakShift);

      root.dataset.sense = currentSense;
      root.dataset.l2 = m.l2.toFixed(9);
      root.dataset.cos = m.cos.toFixed(9);
      root.dataset.peakShift = String(m.peakShift);
      root.dataset.mode = useObserved ? 'observed' : 'reference';

      const info = SENSES.find(s => s.id === currentSense);
      statusBar.textContent = info ? `${{info.label}}: ${{info.desc}}` : currentSense;
      document.querySelectorAll('[data-sense-btn]').forEach(btn => {{
        btn.classList.toggle('active', btn.dataset.senseBtn === currentSense);
      }});
      updateExpression(m);
    }}

    function stepSpring() {{
      if (springAmp < 0.004) {{
        faceBody.setAttribute('transform', 'translate(130 130) scale(1 1) translate(-130 -130)');
        cheekL.setAttribute('opacity', '0.25');
        cheekR.setAttribute('opacity', '0.25');
        animId = null;
        return;
      }}
      const sx = 1 + springAmp * Math.cos(springPhase);
      const sy = 1 - springAmp * Math.cos(springPhase);
      faceBody.setAttribute('transform', `translate(130 130) scale(${{sx.toFixed(4)}} ${{sy.toFixed(4)}}) translate(-130 -130)`);
      const blush = Math.min(0.85, 0.25 + springAmp * 4.0);
      cheekL.setAttribute('opacity', blush.toFixed(2));
      cheekR.setAttribute('opacity', blush.toFixed(2));
      springAmp *= 0.86;
      springPhase += 0.55;
      animId = requestAnimationFrame(stepSpring);
    }}

    document.addEventListener('pointermove', (ev) => {{
      const rect = face.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const dx = ev.clientX - cx;
      const dy = ev.clientY - cy;
      const dist = Math.hypot(dx, dy);
      const maxOffset = 7.0;
      const scale = dist > 0 ? Math.min(maxOffset, dist / 20) / dist : 0;
      const ox = dx * scale;
      const oy = dy * scale;
      pupilL.setAttribute('cx', (98 + ox).toFixed(2));
      pupilL.setAttribute('cy', (112 + oy).toFixed(2));
      pupilR.setAttribute('cx', (162 + ox).toFixed(2));
      pupilR.setAttribute('cy', (112 + oy).toFixed(2));

      const alertOn = dist < 110;
      root.dataset.alert = alertOn ? 'true' : 'false';
      root.dataset.cursorDist = dist.toFixed(2);
      const showRipple = (currentSense === 'sixth_sense' && alertOn) || dist < 70;
      rippleOuter.setAttribute('opacity', showRipple ? '0.85' : '0');
      rippleInner.setAttribute('opacity', showRipple ? '0.95' : '0');
      if (currentSense === 'sixth_sense') {{
        updateExpression(computeMetrics(WAVES[currentSense].reference, useObserved ? WAVES[currentSense].observed : WAVES[currentSense].reference));
      }}
    }});

    face.addEventListener('pointerdown', () => {{
      touchCount += 1;
      root.dataset.touchCount = String(touchCount);
      springAmp = 0.14;
      springPhase = 0;
      if (!animId) animId = requestAnimationFrame(stepSpring);
    }});

    document.querySelectorAll('[data-sense-btn]').forEach(btn => {{
      btn.addEventListener('click', () => {{
        currentSense = btn.dataset.senseBtn;
        renderSense();
      }});
    }});

    document.getElementById('toggle-wave-btn').addEventListener('click', () => {{
      useObserved = !useObserved;
      renderSense();
    }});

    document.getElementById('play-tone-btn').addEventListener('click', () => {{
      const freqs = {{ sight: 523.25, hearing: 440.0, touch: 329.63, taste: 392.0, smell: 493.88, sixth_sense: 659.25 }};
      audioFreq = freqs[currentSense] || 440.0;
      root.dataset.audioFreq = String(audioFreq);
      try {{
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (Ctx) {{
          if (!audioCtx) audioCtx = new Ctx();
          const osc = audioCtx.createOscillator();
          const gain = audioCtx.createGain();
          osc.type = 'sine';
          osc.frequency.value = audioFreq;
          gain.gain.setValueAtTime(0.08, audioCtx.currentTime);
          gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + 0.18);
          osc.connect(gain);
          gain.connect(audioCtx.destination);
          osc.start();
          osc.stop(audioCtx.currentTime + 0.18);
          root.dataset.audioState = 'played';
        }} else {{
          root.dataset.audioState = 'unavailable';
        }}
      }} catch (_err) {{
        root.dataset.audioState = 'blocked';
      }}
    }});

    root.dataset.touchCount = '0';
    root.dataset.alert = 'false';
    root.dataset.audioState = 'idle';
    renderSense();
    """

    body = tag(
        "div",
        tag("h1", title),
        tag("div", trusted_html(buttons), attrs={"class": "tabs"}),
        tag(
            "div",
            tag(
                "div",
                trusted_html(_build_face_svg()),
                tag(
                    "div",
                    tag("button", "基準 / 観測 切替", attrs={"type": "button", "id": "toggle-wave-btn", "class": "ctrl-btn"}),
                    tag("button", "音を鳴らす (Web Audio)", attrs={"type": "button", "id": "play-tone-btn", "class": "ctrl-btn"}),
                    attrs={"class": "controls"},
                ),
                tag("div", "", attrs={"id": "sense-status", "class": "status-bar"}),
                attrs={"class": "stage"},
            ),
            tag(
                "div",
                tag("canvas", "", attrs={"id": "wave-canvas", "width": "560", "height": "200"}),
                tag(
                    "div",
                    tag("div", "L2距離", tag("strong", "0.0000", attrs={"id": "m-l2"}), attrs={"class": "metric"}),
                    tag("div", "コサイン類似度", tag("strong", "1.0000", attrs={"id": "m-cos"}), attrs={"class": "metric"}),
                    tag("div", "ピークずれ", tag("strong", "0", attrs={"id": "m-shift"}), attrs={"class": "metric"}),
                    attrs={"class": "metrics"},
                ),
                attrs={"class": "wave-panel"},
            ),
            attrs={"class": "grid"},
        ),
        attrs={"id": "sensory-root", "class": "lab"},
    )

    return (
        "<!doctype html>\n"
        '<html lang="ja">\n<head>\n<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        '<link rel="icon" href="data:," />\n'
        f"{tag('title', title)}\n"
        f"<style>{css}</style>\n"
        "</head>\n<body>\n"
        f"{body}\n"
        f"<script>{script}</script>\n"
        "</body>\n</html>\n"
    )
