"""Interactive round-face sensory lab (5 senses + 6th sense) assembled in Python.

Composes HTML/SVG and canonical series figures for browser testing of
sight (cursor-tracking pupils), hearing (waveform + a tone from the shared ``sfx.js``),
touch (damped spring oscillation on pointer press), taste (voltammogram
comparison), smell (multi-peak odor spectrum), and sixth sense (proximity
perturbation ripples).

Stdlib-only host: the caller supplies the scientific and figure providers and
serves the verified local MAKIMONO Plotly ES module and PSWB's ``js/sfx.js``
(the one Web Audio implementation, #602). The face effects are UI
animations, not physical sensor or spring measurements.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable

import pysaiyanweboo as ui
from pswlib import theme as themelib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import round_face   # 🙂 #711 Phase 3: the round face lives in pswlib/round_face.py
from ironlib.html_structure import tag, trusted_html
from pswlib.object_part_colors import (
    object_part_color_controls_css,
    object_part_color_controls_html,
    object_part_colors_bind_call,
    object_part_colors_client_js,
)

SENSORY_FACE_PART_SCOPE = "sensory-face"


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
    """The shared round face (``pswlib.round_face.round_face_shapes``) drawn large, with its ids, inside the lab's two ripples."""
    return (
        '<svg id="sensory-face" viewBox="0 0 260 260" width="260" height="260" '
        'role="img" aria-label="Interactive round face">'
        '<circle id="sense-ripple-outer" cx="130" cy="130" r="118" fill="none" stroke="#f59e0b" '
        'stroke-width="2" stroke-dasharray="6 6" opacity="0"/>'
        '<circle id="sense-ripple-inner" cx="130" cy="130" r="102" fill="none" stroke="#ef4444" '
        'stroke-width="2.5" opacity="0"/>'
        f'<g id="face-body" transform="translate(130 130) scale(1 1) translate(-130 -130)">{round_face.round_face_shapes(ids=True)}</g>'
        '</svg>'
    )


def render_sensory_face_page(
    *,
    compare_waveforms: Callable[..., dict],
    series_figure: Callable[..., dict],
    renderer: str,
    module_base: str,
    theme: str = "github-like",
    title: str = "Sensory Face Lab (5 Senses + 6th Sense)",
    initial_sense: str = "sight",
    waveforms: dict[str, dict[str, list[float]]] | None = None,
) -> str:
    """Assemble the lab using SSIS compare_waveforms and DRAgoWing series_figure.

    No provider is installed, downloaded or imported by the host. Both switch
    states are calculated at document assembly, never by browser events.
    🔊 sounds through the shared ``sfx.js`` served from ``module_base`` (as
    ``pswlib.sfx.effect_html``): ``Sfx.ready()`` inside the click, then one ``tone``.
    """
    if not callable(compare_waveforms) or not callable(series_figure):
        raise TypeError("canonical waveform and series providers are required")
    if not isinstance(renderer, str):
        raise ValueError("renderer must be a local module path")
    sharedlib._require_local_script_path(renderer, label="renderer")
    if not renderer.startswith(("./", "../", "/")):
        renderer = "./" + renderer
    if not isinstance(module_base, str):
        raise ValueError("module_base must be a local module path")
    sfx_import = sharedlib._shared_module_import(module_base, "sfx.js", ("Sfx",))
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    sense_ids = {s["id"] for s in SENSES}
    if initial_sense not in sense_ids:
        raise ValueError(f"initial_sense must be one of {sorted(sense_ids)}")

    waves = default_sense_waveforms() if waveforms is None else waveforms
    states = {}
    for sid in (sense["id"] for sense in SENSES):
        if sid not in waves:
            raise ValueError(f"missing waveform pair for sense {sid!r}")
        pair = waves[sid]
        ref, obs = pair.get("reference"), pair.get("observed")
        if not isinstance(ref, list) or not isinstance(obs, list) or not ref or len(ref) != len(obs):
            raise ValueError(f"invalid waveform pair for sense {sid!r}")
        # SSIS owns the numeric validation and both comparisons. DRAgoWing
        # owns each trace; the host only places them on the same figure.
        baseline = compare_waveforms(ref, ref)
        comparison = compare_waveforms(ref, obs)
        x = list(range(len(ref)))
        mode = "markers" if len(ref) == 1 else "lines"
        reference = series_figure(x, ref, name="基準", x_title="サンプル",
                                  y_title="振幅", mode=mode)
        observed = series_figure(x, obs, name="観測", x_title="サンプル",
                                 y_title="振幅", mode=mode)
        states[sid] = {
            "reference": {"metrics": baseline, "figure": reference},
            "observed": {"metrics": comparison,
                         "figure": {**reference, "data": reference["data"] + observed["data"]}},
        }

    buttons = "".join(
        tag(
            "button",
            s["label"],
            attrs={
                "type": "button",
                "class": "sense-btn" + (" active" if s["id"] == initial_sense else ""),
                "data-sense-btn": s["id"],
                "aria-pressed": "true" if s["id"] == initial_sense else "false",
            },
        )
        for s in SENSES
    )
    states_json = sharedlib.script_json(states, ensure_ascii=True, allow_nan=False)
    renderer_json = sharedlib.script_json(renderer, ensure_ascii=True)
    senses_json = sharedlib.script_json(list(SENSES), ensure_ascii=True)
    face_parts = round_face.round_face_parts()

    css = """
    #sensory-root { box-sizing: border-box; max-width: 920px; margin: 0 auto; padding: clamp(8px, 2vw, 20px); color: var(--ui-fg); background: var(--ui-panel); border: 1px solid var(--ui-border); border-radius: 16px; overflow-wrap: anywhere; }
    #sensory-root .stage, #sensory-root .wave-panel, #sensory-root .metric, #sensory-root .sense-btn, #sensory-root .ctrl-btn { box-sizing: border-box; }
    #sensory-root .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 18px; }
    #sensory-root .sense-btn, #sensory-root .ctrl-btn { min-height: 44px; min-width: 44px; max-width: 100%; white-space: normal; border: 1px solid var(--ui-border); background: var(--ui-bg); color: var(--ui-fg); border-radius: 8px; padding: 8px; cursor: pointer; }
    #sensory-root .sense-btn[aria-pressed="true"] { outline: 2px solid var(--ui-accent); outline-offset: -2px; font-weight: bold; }
    #sensory-root .grid { display: grid; grid-template-columns: minmax(0, 280px) minmax(0, 1fr); gap: 16px; align-items: start; }
    @media (max-width: 720px) { #sensory-root .grid { grid-template-columns: minmax(0, 1fr); } }
    #sensory-root .stage { min-width: 0; display: flex; flex-direction: column; align-items: center; padding: 8px; border: 1px solid var(--ui-border); border-radius: 12px; background: var(--ui-bg); }
    #sensory-face { display: block; max-width: 100%; height: auto; cursor: pointer; user-select: none; touch-action: none; }
    #sensory-root .controls { display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap; justify-content: center; }
    """ + object_part_color_controls_css(host_selector="#sensory-root") + """
    #sensory-root .wave-panel { min-width: 0; }
    #wave-chart { width: 100%; min-width: 0; height: 260px; }
    #sensory-root .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 8rem), 1fr)); gap: 8px; margin-top: 12px; }
    #sensory-root .metric { min-width: 0; background: var(--ui-bg); border-radius: 8px; padding: 8px; font-size: 13px; }
    #sensory-root .metric strong { display: block; font-size: 15px; margin-top: 2px; }
    #sensory-root .status-bar { margin-top: 10px; font-size: 13px; color: var(--ui-fg); }
    """

    script = sfx_import + f"""
    import {{renderFigure}} from {renderer_json};
    const STATES = {states_json};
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
    const chart = document.getElementById('wave-chart');
    const statusBar = document.getElementById('sense-status');

    let currentSense = {json.dumps(initial_sense)};
    let useObserved = true;
    let touchCount = 0;
    let springAmp = 0;
    let springPhase = 0;
    let animId = null;
    let sfx = null;
    let audioFreq = 440;

    let renderQueue = Promise.resolve();
    let renderRevision = 0;
    const currentMode = () => useObserved ? 'observed' : 'reference';
    const currentState = () => STATES[currentSense][currentMode()];

    function updateExpression(metrics) {{
      if (currentSense === 'sixth_sense' && root.dataset.alert === 'true') {{
        mouth.setAttribute('d', 'M 108 172 Q 130 158 152 172');
      }} else if (currentSense === 'taste' && metrics.cosine_similarity < 0.92) {{
        mouth.setAttribute('d', 'M 98 172 Q 114 160 130 170 Q 146 180 162 168');
      }} else {{
        mouth.setAttribute('d', 'M 98 164 Q 130 184 162 164');
      }}
    }}

    function renderSense() {{
      const sense = currentSense, mode = currentMode();
      const state = currentState(), m = state.metrics;
      const revision = ++renderRevision;
      document.getElementById('m-l2').textContent = m.l2_distance.toFixed(4);
      document.getElementById('m-cos').textContent = m.cosine_similarity.toFixed(4);
      document.getElementById('m-shift').textContent = String(m.peak_shift);
      root.dataset.sense = sense;
      root.dataset.l2 = m.l2_distance.toFixed(9);
      root.dataset.cos = m.cosine_similarity.toFixed(9);
      root.dataset.peakShift = String(m.peak_shift);
      root.dataset.mode = mode;
      const info = SENSES.find(s => s.id === sense);
      statusBar.textContent = info.label + ': ' + info.desc;
      root.querySelectorAll('[data-sense-btn]').forEach(btn => {{
        const active = btn.dataset.senseBtn === sense;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', String(active));
      }});
      document.getElementById('toggle-wave-btn').setAttribute('aria-pressed', String(useObserved));
      updateExpression(m);

      // Serialize real renderer calls; a superseded mode cannot mark itself
      // ready after a newer request. Pointer events only read cached metrics.
      chart.setAttribute('aria-busy', 'true');
      delete root.dataset.renderError;
      renderQueue = renderQueue.then(async () => {{
        if (revision !== renderRevision) return;
        await renderFigure(chart, structuredClone(state.figure), {{
          inheritTheme: true,
          layout: {{autosize: true, margin: {{t: 18, l: 52, r: 16, b: 64}},
                    legend: {{orientation: 'h', y: 1.12}}, showlegend: mode === 'observed'}},
          config: {{responsive: true, displayModeBar: false, displaylogo: false}}
        }});
        if (revision === renderRevision) {{
          root.dataset.renderedSense = sense;
          root.dataset.renderedMode = mode;
        }}
      }}).catch(error => {{
        if (revision === renderRevision) root.dataset.renderError = String(error);
      }}).finally(() => {{
        if (revision === renderRevision) chart.setAttribute('aria-busy', 'false');
      }});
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
        updateExpression(currentState().metrics);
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

    document.getElementById('play-tone-btn').addEventListener('click', async () => {{
      const freqs = {{ sight: 523.25, hearing: 440.0, touch: 329.63, taste: 392.0, smell: 493.88, sixth_sense: 659.25 }};
      audioFreq = freqs[currentSense] || 440.0;
      root.dataset.audioFreq = String(audioFreq);
      try {{
        if (!sfx) {{ sfx = new Sfx(); sfx.setVolume(1); }}
        const live = await sfx.ready();
        if (!sfx.ctx) {{
          root.dataset.audioState = 'unavailable';
        }} else if (!live) {{
          root.dataset.audioState = 'blocked';
        }} else {{
          sfx.tone({{ f: audioFreq, type: 'sine', dur: 0.18, vol: 0.08, wet: 0 }});
          root.dataset.audioState = 'played';
        }}
      }} catch (_err) {{
        root.dataset.audioState = 'blocked';
      }}
    }});

    {object_part_colors_client_js()}
    {object_part_colors_bind_call(scope=SENSORY_FACE_PART_SCOPE, parts=face_parts)}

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
                    tag("button", "基準 / 観測 切替", attrs={"type": "button", "id": "toggle-wave-btn", "class": "ctrl-btn", "aria-pressed": "true"}),
                    tag("button", "音を鳴らす (Web Audio)", attrs={"type": "button", "id": "play-tone-btn", "class": "ctrl-btn"}),
                    attrs={"class": "controls"},
                ),
                trusted_html(object_part_color_controls_html(
                    scope=SENSORY_FACE_PART_SCOPE,
                    parts=face_parts,
                    object_label="感覚丸顔",
                )),
                tag("div", "", attrs={"id": "sense-status", "class": "status-bar"}),
                attrs={"class": "stage"},
            ),
            tag(
                "div",
                tag("div", attrs={"id": "wave-chart", "role": "region", "aria-label": "基準・観測波形", "aria-busy": "true"}),
                tag(
                    "div",
                    tag("div", "L2距離", tag("strong", "0.0000", attrs={"id": "m-l2"}), attrs={"class": "metric"}),
                    tag("div", "コサイン類似度", tag("strong", "1.0000", attrs={"id": "m-cos"}), attrs={"class": "metric"}),
                    tag("div", "ピークずれ（サンプル）", tag("strong", "0", attrs={"id": "m-shift"}), attrs={"class": "metric"}),
                    attrs={"class": "metrics"},
                ),
                attrs={"class": "wave-panel"},
            ),
            attrs={"class": "grid"},
        ),
        attrs={"id": "sensory-root", "class": "lab"},
    )

    return pagelib.render_document(title=title, theme=theme,
                              trusted_html=body + sharedlib.module_script(script),
                              css=themelib.core_css(theme) + css)
