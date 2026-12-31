"""Python-assembled MagSafe interactive UI component (no standalone .js/.css files).

Pure presentation layer for ``/tools/#simulation`` (#846):
- Owns pointer drag/capture, parameter sliders, presets, KPI/state readout,
  ``prefers-reduced-motion`` suppression, idle/offscreen ``rAF`` stop,
  error fallback banner, optional Web Audio snap click, and single-registry
  ``mount`` / ``unmount`` lifecycle (``window.PSWMagSafe``).
- Owns ZERO physics, potential equations, or time-integration solvers: callers
  supply precomputed radial lookup samples (from ``Aoi``) and ``render.curve/1``
  geometry (from ``DRAgoWing``), or rely on the static default lookup table.
"""

from __future__ import annotations

import json
import math
from typing import Any, Mapping, Sequence

from pswlib.object_part_colors import _validate_part_scope
from pswlib.shared import UI_FONT, _attr_json, _refuse_style_end
from pswlib.theme import _attr_text, _design_regions

__all__ = [
    "DEFAULT_CAPTURE_RADIUS_MM",
    "DEFAULT_OUTER_RADIUS_MM",
    "DEFAULT_INNER_RADIUS_MM",
    "DEFAULT_SNAP_RADIUS_EPS_MM",
    "DEFAULT_SNAP_ANGLE_EPS_DEG",
    "DEFAULT_SAMPLES",
    "magsafe_ui_html",
    "magsafe_pose_html",
]

DEFAULT_CAPTURE_RADIUS_MM = 18.0
DEFAULT_OUTER_RADIUS_MM = 27.5
DEFAULT_INNER_RADIUS_MM = 22.5
DEFAULT_SNAP_RADIUS_EPS_MM = 0.5
DEFAULT_SNAP_ANGLE_EPS_DEG = 1.5

# Precomputed dimensionless radial envelope lookup (r_mm, w_radial, w_align)
# corresponding to a Gaussian capture envelope of scale 8.1 mm.
# Callers integrating Aoi directly may pass updated samples via ``samples=``.
DEFAULT_SAMPLES: tuple[tuple[float, float, float], ...] = (
    (0.0, 1.0, 1.0),
    (2.0, 0.96998, 0.96998),
    (4.0, 0.88524, 0.88524),
    (6.0, 0.76007, 0.76007),
    (8.1, 0.60653, 0.60653),
    (10.0, 0.46669, 0.46669),
    (12.0, 0.33374, 0.33374),
    (14.0, 0.22456, 0.22456),
    (16.0, 0.14223, 0.14223),
    (18.0, 0.08469, 0.08469),
    (21.0, 0.03468, 0.03468),
    (24.0, 0.01242, 0.01242),
    (28.0, 0.00255, 0.00255),
    (36.0, 0.00005, 0.00005),
    (42.0, 0.0, 0.0),
)

_DEFAULT_WORDS: dict[str, str] = {
    "aria_label": "MagSafe 磁気スナップ・整列ステージ",
    "drag_hint": "リングをドラッグして捕捉ゾーン内外へ移動できます",
    "state_outside": "捕捉外 (outside)",
    "state_capturing": "捕捉中 (capturing)",
    "state_snapped": "吸着完了 (snapped)",
    "kpi_offset": "中心ズレ",
    "kpi_angle": "角度ズレ",
    "kpi_energy": "結合 U",
    "param_strength": "磁力強度",
    "param_angle": "初期角度",
    "param_damping": "減衰係数",
    "preset_near": "近傍スナップ",
    "preset_outside": "捕捉外",
    "preset_snapped": "整列済み",
    "sound_label": "吸着音",
    "error_prefix": "表示エラー",
}


def _positive_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number > 0, got {value!r}")
    out = float(value)
    if not math.isfinite(out) or out <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0, got {value!r}")
    return out


def _non_negative_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")
    out = float(value)
    if not math.isfinite(out) or out < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0, got {value!r}")
    return out


def _validate_samples(samples: Sequence[Sequence[float]]) -> list[list[float]]:
    if isinstance(samples, (str, bytes)) or not isinstance(samples, Sequence) or len(samples) < 2:
        raise ValueError("samples must be a sequence of at least 2 (r_mm, w_radial, w_align) rows")
    parsed: list[list[float]] = []
    prev_r = -1.0
    for idx, row in enumerate(samples):
        if isinstance(row, (str, bytes)) or not isinstance(row, Sequence) or len(row) != 3:
            raise ValueError(f"samples[{idx}] must have exactly 3 numbers: (r_mm, w_radial, w_align)")
        r = _non_negative_float(row[0], f"samples[{idx}][0]")
        if r <= prev_r:
            raise ValueError("samples r_mm values must be strictly increasing")
        wr = float(row[1])
        wa = float(row[2])
        if any(isinstance(v, bool) for v in row) or not math.isfinite(wr) or not math.isfinite(wa):
            raise ValueError(f"samples[{idx}] values must be finite numbers")
        prev_r = r
        parsed.append([round(r, 4), round(wr, 5), round(wa, 5)])
    return parsed


def _validate_curves(curves: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if curves is None:
        return None
    if not isinstance(curves, Mapping) or curves.get("schema") != "render.curve/1":
        raise ValueError("curves must be a render.curve/1 mapping or None")
    items = curves.get("curves")
    if not isinstance(items, list):
        raise ValueError("curves['curves'] must be a list")
    return json.loads(json.dumps(dict(curves)))


def _merge_words(words: Mapping[str, str] | None) -> dict[str, str]:
    merged = dict(_DEFAULT_WORDS)
    if words is None:
        return merged
    if not isinstance(words, Mapping):
        raise ValueError("words must be a mapping or None")
    for key, val in words.items():
        if key not in merged:
            raise ValueError(f"unknown word key: {key!r}")
        if not isinstance(val, str):
            raise ValueError(f"words[{key!r}] must be str")
        merged[key] = val
    return merged


def _fixed_ring(out_r, in_r, bar_half_w, bar_y):
    return (
        f'<circle class="ms-ring-outer" data-ring cx="0" cy="0" r="{out_r:.2f}" fill="none" stroke="#64748b" stroke-width="0.6" stroke-dasharray="1.5 1.5"/>'
        f'<circle class="ms-ring-inner" data-ring cx="0" cy="0" r="{in_r:.2f}" fill="none" stroke="#64748b" stroke-width="0.5"/>'
        f'<rect class="ms-align-target" data-hollow x="{-bar_half_w:.2f}" y="{bar_y:.2f}" width="{bar_half_w * 2:.2f}" height="10" rx="2" fill="none" stroke="#64748b" stroke-width="0.6"/>'
    )


def _moving_ring(out_r, in_r, bar_half_w, bar_y):
    return (
        f'<g data-magsafe-movable>'
        f'<circle class="ms-magnet-outer" data-ring cx="0" cy="0" r="{out_r:.2f}" fill="none" stroke="#0f172a" stroke-width="1.2"/>'
        f'<circle class="ms-magnet-inner" data-ring cx="0" cy="0" r="{in_r:.2f}" fill="none" stroke="#334155" stroke-width="1.0"/>'
        f'<rect class="ms-align-bar" data-hollow x="{-bar_half_w:.2f}" y="{bar_y:.2f}" width="{bar_half_w * 2:.2f}" height="10" rx="2" fill="none" stroke="#0f172a" stroke-width="1.0"/>'
        f'<line class="ms-center-mark" x1="-2.5" y1="0" x2="2.5" y2="0" fill="none" stroke="#0f172a" stroke-width="0.6"/>'
        f'<line class="ms-center-mark" x1="0" y1="-2.5" x2="0" y2="2.5" fill="none" stroke="#0f172a" stroke-width="0.6"/>'
        f"</g>"
    )


def magsafe_pose_html(*, label: str, offset_mm: float, angle_deg: float, offset_limit_mm: float) -> str:
    """The existing ring geometry as a controlled signed-axis input projection.

    The caller owns the actual model and updates the movable group. No calculation,
    capture threshold, second state store or timer is created by this fragment.
    Native numeric inputs remain the accessible keyboard alternative.
    """
    try:
        valid = all(not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
                    for v in (offset_mm, angle_deg, offset_limit_mm))
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError("pose must be finite")
    if offset_limit_mm <= 0 or abs(offset_mm) > offset_limit_mm:
        raise ValueError("pose is outside the signed-axis input window")
    out_r, in_r = DEFAULT_OUTER_RADIUS_MM, DEFAULT_INNER_RADIUS_MM
    half, bar = round((out_r - in_r) * .5, 2), round(in_r + 3, 2)
    moving = _moving_ring(out_r, in_r, half, bar).replace(
        '<g data-magsafe-movable>', f'<g data-magsafe-movable transform="translate({offset_mm:g} 0) rotate({-angle_deg:g})">', 1)
    half_x, half_y = offset_limit_mm + out_r + 7, out_r + 16
    if not math.isfinite(2*half_x):
        raise ValueError("pose window is too large")
    return (
        f'<svg data-magsafe-pose viewBox="{-half_x:g} {-half_y:g} {2*half_x:g} {2*half_y:g}" role="img" aria-label="{_attr_text(label)}" '
        'style="display:block;width:100%;max-width:420px;height:auto;touch-action:none;cursor:grab;background:#f8fafc;margin:auto">'
        f'{_fixed_ring(out_r, in_r, half, bar)}{moving}</svg>'
    )


def magsafe_ui_html(
    *,
    title: str = "MagSafe 磁気スナップ・整列",
    element_id: str = "magsafe-sim",
    capture_radius_mm: float = DEFAULT_CAPTURE_RADIUS_MM,
    outer_radius_mm: float = DEFAULT_OUTER_RADIUS_MM,
    inner_radius_mm: float = DEFAULT_INNER_RADIUS_MM,
    snap_radius_eps_mm: float = DEFAULT_SNAP_RADIUS_EPS_MM,
    snap_angle_eps_deg: float = DEFAULT_SNAP_ANGLE_EPS_DEG,
    initial_x_mm: float = 10.0,
    initial_y_mm: float = 4.0,
    initial_angle_deg: float = 35.0,
    initial_strength: float = 1.0,
    initial_damping: float = 0.7,
    samples: Sequence[Sequence[float]] = DEFAULT_SAMPLES,
    curves: Mapping[str, Any] | None = None,
    font: str = UI_FONT,
    words: Mapping[str, str] | None = None,
    design: bool = False,
    show_title: bool = True,
) -> str:
    """Return a self-contained HTML fragment with inline CSS/JS for a MagSafe simulation widget."""
    if not isinstance(design, bool):
        raise ValueError("design must be bool")
    if not isinstance(show_title, bool):
        raise ValueError("show_title must be bool")
    if not isinstance(font, str) or not font.strip() or any(c in "{};<>\\" or c < " " for c in font):
        raise ValueError(f"font must be a CSS font-family stack, got {font!r}")

    eid = _validate_part_scope(element_id, "element_id")
    cap_r = _positive_float(capture_radius_mm, "capture_radius_mm")
    out_r = _positive_float(outer_radius_mm, "outer_radius_mm")
    in_r = _positive_float(inner_radius_mm, "inner_radius_mm")
    if in_r >= out_r:
        raise ValueError("inner_radius_mm must be < outer_radius_mm")
    snap_r = _non_negative_float(snap_radius_eps_mm, "snap_radius_eps_mm")
    snap_a = _non_negative_float(snap_angle_eps_deg, "snap_angle_eps_deg")
    sample_rows = _validate_samples(samples)
    curve_payload = _validate_curves(curves)
    copy = _merge_words(words)

    for label, num in (
        ("initial_x_mm", initial_x_mm),
        ("initial_y_mm", initial_y_mm),
        ("initial_angle_deg", initial_angle_deg),
        ("initial_strength", initial_strength),
        ("initial_damping", initial_damping),
    ):
        if isinstance(num, bool) or not isinstance(num, (int, float)) or not math.isfinite(float(num)):
            raise ValueError(f"{label} must be a finite number, got {num!r}")

    workspace, workspace_end, head_design, stage_design, control_design = _design_regions(design, controls="live")
    safe_title = _attr_text(title)
    visible_title = f'<strong class="ms-title">{safe_title}</strong>' if show_title else ""
    section_aria = "" if show_title else f' aria-label="{safe_title}"'

    config: dict[str, Any] = {
        "id": eid,
        "captureRadiusMm": round(cap_r, 4),
        "outerRadiusMm": round(out_r, 4),
        "innerRadiusMm": round(in_r, 4),
        "snapRadiusEpsMm": round(snap_r, 4),
        "snapAngleEpsDeg": round(snap_a, 4),
        "initial": {
            "x_mm": round(float(initial_x_mm), 4),
            "y_mm": round(float(initial_y_mm), 4),
            "theta_deg": round(float(initial_angle_deg), 4),
            "strength": round(float(initial_strength), 4),
            "damping": round(float(initial_damping), 4),
        },
        "presets": {
            "near": {"x_mm": 10.0, "y_mm": 4.0, "theta_deg": 35.0},
            "outside": {"x_mm": 26.0, "y_mm": 8.0, "theta_deg": 60.0},
            "snapped": {"x_mm": 0.0, "y_mm": 0.0, "theta_deg": 0.0},
        },
        "samples": sample_rows,
        "words": {
            "outside": copy["state_outside"],
            "capturing": copy["state_capturing"],
            "snapped": copy["state_snapped"],
            "errorPrefix": copy["error_prefix"],
        },
    }
    if curve_payload is not None:
        config["curves"] = curve_payload

    config_attr = _attr_json(config)
    css = _refuse_style_end(
        f"#{eid}{{box-sizing:border-box;width:100%;max-width:680px;margin:0 auto;padding:12px;"
        f"border:1px solid #cbd5e1;border-radius:12px;background:#ffffff;color:#0f172a;"
        f"font-family:{font};line-height:1.4}}"
        f"#{eid} *, #{eid} *::before, #{eid} *::after{{box-sizing:border-box}}"
        f"#{eid} .ms-head{{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:8px}}"
        f"#{eid} .ms-title{{font-size:1rem;font-weight:700}}"
        f"#{eid} .ms-pill{{display:inline-flex;align-items:center;padding:3px 10px;border-radius:999px;"
        f"font-size:.82rem;font-weight:600;border:1px solid #94a3b8;background:#f1f5f9;color:#0f172a;white-space:nowrap}}"
        f"#{eid} .ms-pill[data-magsafe-state='snapped']{{background:#dcfce7;border-color:#16a34a;color:#14532d}}"
        f"#{eid} .ms-pill[data-magsafe-state='capturing']{{background:#dbeafe;border-color:#2563eb;color:#1e3a8a}}"
        f"#{eid} .ms-pill[data-magsafe-state='outside']{{background:#fef3c7;border-color:#d97706;color:#78350f}}"
        f"#{eid} .ms-error{{margin:0 0 8px;padding:8px 10px;border:1px solid #dc2626;border-radius:8px;"
        f"background:#fef2f2;color:#991b1b;font-size:.86rem}}"
        f"#{eid} .ms-stage{{position:relative;width:100%;max-width:420px;margin:0 auto 10px;aspect-ratio:1/1;"
        f"border:1px solid #cbd5e1;border-radius:12px;background:#f8fafc;overflow:hidden;"
        f"touch-action:none;user-select:none;-webkit-user-select:none;cursor:grab}}"
        f"#{eid} .ms-stage:active{{cursor:grabbing}}"
        f"#{eid} .ms-svg{{display:block;width:100%;height:100%;touch-action:none}}"
        f"#{eid} .ms-hint{{margin:0 0 10px;font-size:.82rem;color:#475569;text-align:center}}"
        f"#{eid} .ms-kpis{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:10px}}"
        f"#{eid} .ms-kpi{{padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;text-align:center;min-width:0}}"
        f"#{eid} .ms-kpi-label{{display:block;font-size:.74rem;color:#475569;margin-bottom:2px}}"
        f"#{eid} .ms-kpi-val{{display:block;font-size:.95rem;font-weight:700;font-variant-numeric:tabular-nums;color:#0f172a}}"
        f"#{eid} .ms-controls{{display:grid;gap:8px}}"
        f"#{eid} .ms-param{{display:grid;grid-template-columns:72px minmax(0,1fr) 52px;align-items:center;gap:8px;font-size:.85rem}}"
        f"#{eid} .ms-param input[type='range']{{width:100%;min-width:0;margin:0}}"
        f"#{eid} .ms-param output{{text-align:right;font-variant-numeric:tabular-nums;font-size:.82rem;color:#334155}}"
        f"#{eid} .ms-actions{{display:flex;flex-wrap:wrap;align-items:center;gap:6px}}"
        f"#{eid} .ms-btn{{padding:6px 10px;border:1px solid #94a3b8;border-radius:8px;background:#ffffff;color:#0f172a;"
        f"font:inherit;font-size:.82rem;cursor:pointer}}"
        f"#{eid} .ms-btn:hover{{background:#f1f5f9}}"
        f"#{eid} .ms-sound{{margin-left:auto;display:inline-flex;align-items:center;gap:4px;font-size:.82rem;color:#334155;cursor:pointer}}"
        f"@media (max-width:520px){{#{eid}{{padding:10px}}#{eid} .ms-kpis{{gap:6px}}"
        f"#{eid} .ms-kpi{{padding:6px 4px}}#{eid} .ms-kpi-val{{font-size:.88rem}}"
        f"#{eid} .ms-param{{grid-template-columns:64px minmax(0,1fr) 48px;gap:6px}}}}"
        f"@media (prefers-reduced-motion:reduce){{#{eid} .ms-ripple{{display:none}}#{eid} *{{transition:none!important;animation:none!important}}}}"
    )

    js = (
        "(function(){"
        "if(window.PSWMagSafe)return;"
        "const REG=new Map();"
        "const SVG_NS='http://www.w3.org/2000/svg';"
        "const wrapDeg=function(a){let d=((a+180)%360+360)%360-180;return d===-180?180:d;};"
        "const lookupPair=function(samples,r){"
        "if(!samples||!samples.length)return[0,0];"
        "if(r<=samples[0][0])return[samples[0][1],samples[0][2]];"
        "const last=samples[samples.length-1];"
        "if(r>=last[0])return[last[1],last[2]];"
        "for(let i=1;i<samples.length;i++){"
        "const a=samples[i-1],b=samples[i];"
        "if(r<=b[0]){const t=(r-a[0])/(b[0]-a[0]);"
        "return[a[1]+t*(b[1]-a[1]),a[2]+t*(b[2]-a[2])];}}"
        "return[0,0];};"
        "const fmt=function(v,d){const n=Math.abs(v)<1e-9?0:v;return n.toFixed(d);};"
        "const polyStr=function(pts){return pts.map(function(p){return p[0]+','+(-p[1]);}).join(' ');};"
        "const mount=function(root,options){"
        "if(!root)return null;"
        "const id=root.id||'magsafe';"
        "if(REG.has(id))unmount(root);"
        "const errBox=root.querySelector('[data-magsafe-error]');"
        "const showError=function(msg){if(errBox){errBox.textContent=msg;errBox.hidden=false;}};"
        "let cfg;"
        "try{cfg=JSON.parse(root.getAttribute('data-magsafe-config')||'{}');}"
        "catch(err){showError('設定の読み込みに失敗しました: '+(err&&err.message||String(err)));return null;}"
        "const stage=root.querySelector('[data-sim-stage]');"
        "const svg=root.querySelector('svg');"
        "const pill=root.querySelector('[data-magsafe-state]');"
        "const kpiOffset=root.querySelector('[data-magsafe-kpi=\"offset_mm\"]');"
        "const kpiAngle=root.querySelector('[data-magsafe-kpi=\"angle_deg\"]');"
        "const kpiEnergy=root.querySelector('[data-magsafe-kpi=\"potential_u\"]');"
        "const ringGroup=root.querySelector('[data-magsafe-movable]');"
        "const capCircle=root.querySelector('[data-magsafe-capture]');"
        "const trajEl=root.querySelector('[data-trajectory]');"
        "const vecEl=root.querySelector('[data-vector]');"
        "const arcEl=root.querySelector('[data-arc]');"
        "const rippleEl=root.querySelector('[data-ripple]');"
        "const soundToggle=root.querySelector('[data-magsafe-sound]');"
        "const inStrength=root.querySelector('[data-magsafe-param=\"strength\"]');"
        "const inAngle=root.querySelector('[data-magsafe-param=\"initial_angle\"]');"
        "const inDamping=root.querySelector('[data-magsafe-param=\"damping\"]');"
        "const outStrength=root.querySelector('[data-magsafe-out=\"strength\"]');"
        "const outAngle=root.querySelector('[data-magsafe-out=\"initial_angle\"]');"
        "const outDamping=root.querySelector('[data-magsafe-out=\"damping\"]');"
        "const words=cfg.words||{};"
        "const mq=window.matchMedia?window.matchMedia('(prefers-reduced-motion: reduce)'):null;"
        "const inst={"
        "id:id,root:root,listeners:[],rafId:0,observer:null,audioCtx:null,dragging:false,pointerId:null,"
        "visible:true,reduced:!!(mq&&mq.matches),rafFrames:0,rippleSuppressed:false,"
        "x:Number((cfg.initial&&cfg.initial.x_mm)||0),"
        "y:Number((cfg.initial&&cfg.initial.y_mm)||0),"
        "theta:wrapDeg(Number((cfg.initial&&cfg.initial.theta_deg)||0)),"
        "strength:Number((cfg.initial&&cfg.initial.strength)||1),"
        "damping:Number((cfg.initial&&cfg.initial.damping)||0.7),"
        "state:'outside',prevState:'outside',trail:[],ease:null,rippleProg:1"
        "};"
        "root.dataset.reducedMotion=inst.reduced?'true':'false';"
        "const addL=function(target,type,fn,opts){if(!target)return;target.addEventListener(type,fn,opts);"
        "inst.listeners.push([target,type,fn,opts]);};"
        "const stopRaf=function(){if(inst.rafId){cancelAnimationFrame(inst.rafId);inst.rafId=0;}};"
        "const playClick=function(){"
        "if(!soundToggle||!soundToggle.checked)return;"
        "try{if(typeof cfg.onSnapSound==='function'){cfg.onSnapSound();return;}"
        "if(typeof window.pswbMagsafeSnapSound==='function'){window.pswbMagsafeSnapSound(id);return;}"
        "root.dispatchEvent(new CustomEvent('magsafe-snap',{bubbles:true,detail:{id:id}}));"
        "}catch(_){}};"
        "const computeState=function(){"
        "const r=Math.hypot(inst.x,inst.y);"
        "const capR=Number(cfg.captureRadiusMm||18);"
        "const snapR=Number(cfg.snapRadiusEpsMm||0.5);"
        "const snapA=Number(cfg.snapAngleEpsDeg||1.5);"
        "const th=wrapDeg(inst.theta);"
        "if(r<=snapR&&Math.abs(th)<=snapA&&!inst.dragging&&!inst.ease)return'snapped';"
        "if(r<=capR)return'capturing';"
        "return'outside';};"
        "const render=function(){"
        "const r=Math.hypot(inst.x,inst.y);"
        "const th=wrapDeg(inst.theta);"
        "const pair=lookupPair(cfg.samples,r);"
        "const radScore=pair[0]*inst.strength;"
        "const alignScore=pair[1]*0.35*inst.strength*Math.cos(th*Math.PI/180);"
        "const uVal=-(radScore+alignScore);"
        "inst.state=computeState();"
        "if(inst.state==='snapped'&&inst.prevState!=='snapped')playClick();"
        "inst.prevState=inst.state;"
        "if(capCircle)capCircle.setAttribute('r',String(cfg.captureRadiusMm||18));"
        "if(ringGroup)ringGroup.setAttribute('transform','translate('+fmt(inst.x,2)+' '+fmt(-inst.y,2)+') rotate('+fmt(-th,2)+')');"
        "if(trajEl)trajEl.setAttribute('points',inst.trail.length>=2?polyStr(inst.trail):'');"
        "if(vecEl){if(inst.state==='capturing'&&r>0.4){"
        "const scale=Math.min(1.0,Math.max(0.35,pair[0]*inst.strength));"
        "const tx=inst.x*(1-scale*0.65),ty=inst.y*(1-scale*0.65);"
        "vecEl.setAttribute('d','M '+fmt(inst.x,2)+' '+fmt(-inst.y,2)+' L '+fmt(tx,2)+' '+fmt(-ty,2));"
        "}else{vecEl.setAttribute('d','');}}"
        "if(arcEl){if(inst.state!=='outside'&&Math.abs(th)>1.5){"
        "const rad=th*Math.PI/180,ar=12;"
        "const x0=inst.x+ar,y0=-inst.y,x1=inst.x+ar*Math.cos(rad),y1=-inst.y-ar*Math.sin(rad);"
        "const la=Math.abs(th)>180?1:0,sw=th>0?0:1;"
        "arcEl.setAttribute('d','M '+fmt(x0,2)+' '+fmt(y0,2)+' A '+ar+' '+ar+' 0 '+la+' '+sw+' '+fmt(x1,2)+' '+fmt(y1,2));"
        "}else{arcEl.setAttribute('d','');}}"
        "if(rippleEl){if(!inst.reduced&&inst.rippleProg<1){"
        "const rr=(cfg.outerRadiusMm||27.5)*(0.85+0.4*inst.rippleProg);"
        "rippleEl.setAttribute('r',fmt(rr,2));"
        "rippleEl.setAttribute('opacity',fmt(1-inst.rippleProg,2));"
        "}else{rippleEl.setAttribute('r','0');rippleEl.setAttribute('opacity','0');}}"
        "if(pill){pill.setAttribute('data-magsafe-state',inst.state);"
        "pill.textContent=words[inst.state]||inst.state;}"
        "if(kpiOffset)kpiOffset.textContent=fmt(r,2)+' mm';"
        "if(kpiAngle)kpiAngle.textContent=fmt(th,1)+' °';"
        "if(kpiEnergy)kpiEnergy.textContent=fmt(uVal,3);"
        "if(outStrength)outStrength.textContent=fmt(inst.strength,2);"
        "if(outAngle)outAngle.textContent=fmt(th,0)+'°';"
        "if(outDamping)outDamping.textContent=fmt(inst.damping,2);"
        "if(inStrength)inStrength.value=String(inst.strength);"
        "if(inDamping)inDamping.value=String(inst.damping);"
        "root.dataset.magsafeState=inst.state;"
        "root.dataset.rippleSuppressed=inst.rippleSuppressed?'true':'false';"
        "};"
        "const step=function(ts){"
        "inst.rafId=0;"
        "if(!inst.visible||document.hidden){return;}"
        "inst.rafFrames+=1;"
        "if(inst.ease){"
        "if(!inst.ease.t0)inst.ease.t0=ts;"
        "const p=Math.min(1,(ts-inst.ease.t0)/inst.ease.dur);"
        "const k=1-Math.pow(1-p,3);"
        "inst.x=inst.ease.x0*(1-k);inst.y=inst.ease.y0*(1-k);inst.theta=inst.ease.a0*(1-k);"
        "inst.trail.push([inst.x,inst.y]);if(inst.trail.length>40)inst.trail.shift();"
        "if(p>=1){inst.x=0;inst.y=0;inst.theta=0;inst.ease=null;inst.rippleProg=inst.reduced?1:0;inst.rippleSuppressed=inst.reduced;}"
        "}else if(!inst.reduced&&inst.rippleProg<1){"
        "inst.rippleProg=Math.min(1,inst.rippleProg+0.06);"
        "}"
        "render();"
        "if(inst.ease||(!inst.reduced&&inst.rippleProg<1)){inst.rafId=requestAnimationFrame(step);}"
        "};"
        "const startEase=function(){"
        "stopRaf();"
        "inst.rafFrames=0;"
        "if(inst.reduced){"
        "inst.x=0;inst.y=0;inst.theta=0;inst.ease=null;inst.rippleProg=1;inst.rippleSuppressed=true;"
        "inst.trail.push([0,0]);render();return;}"
        "inst.rippleSuppressed=false;"
        "const dur=Math.max(180,Math.min(600,Math.round(320*Math.max(0.5,inst.damping))));"
        "inst.ease={t0:0,dur:dur,x0:inst.x,y0:inst.y,a0:inst.theta};"
        "if(inst.visible&&!document.hidden){inst.rafId=requestAnimationFrame(step);}"
        "else{inst.x=0;inst.y=0;inst.theta=0;inst.ease=null;render();}"
        "};"
        "const toStageMm=function(ev){"
        "const rect=svg.getBoundingClientRect();"
        "const w=rect.width||1,h=rect.height||1;"
        "const x=((ev.clientX-rect.left)/w)*84-42;"
        "const y=42-((ev.clientY-rect.top)/h)*84;"
        "return[Math.max(-36,Math.min(36,x)),Math.max(-36,Math.min(36,y))];};"
        "const onRelease=function(){"
        "const r=Math.hypot(inst.x,inst.y);"
        "const capR=Number(cfg.captureRadiusMm||18);"
        "if(r<=capR){startEase();}else{stopRaf();inst.ease=null;render();}};"
        "addL(stage,'pointerdown',function(ev){"
        "stopRaf();inst.ease=null;inst.dragging=true;inst.pointerId=ev.pointerId;"
        "if(stage.setPointerCapture){try{stage.setPointerCapture(ev.pointerId);}catch(_){}}"
        "const pt=toStageMm(ev);inst.x=pt[0];inst.y=pt[1];inst.trail=[[inst.x,inst.y]];render();});"
        "addL(stage,'pointermove',function(ev){"
        "if(!inst.dragging)return;if(inst.pointerId!==null&&ev.pointerId!==inst.pointerId)return;"
        "const pt=toStageMm(ev);inst.x=pt[0];inst.y=pt[1];"
        "inst.trail.push([inst.x,inst.y]);if(inst.trail.length>40)inst.trail.shift();render();});"
        "const finishDrag=function(ev){"
        "if(!inst.dragging)return;inst.dragging=false;"
        "if(stage.releasePointerCapture&&ev&&ev.pointerId!==undefined){try{stage.releasePointerCapture(ev.pointerId);}catch(_){}}"
        "inst.pointerId=null;onRelease();};"
        "addL(stage,'pointerup',finishDrag);"
        "addL(stage,'pointercancel',finishDrag);"
        "addL(inStrength,'input',function(){inst.strength=Number(inStrength.value)||1;render();});"
        "addL(inAngle,'input',function(){inst.theta=wrapDeg(Number(inAngle.value)||0);render();});"
        "addL(inDamping,'input',function(){inst.damping=Number(inDamping.value)||0.7;render();});"
        "root.querySelectorAll('[data-magsafe-preset]').forEach(function(btn){"
        "addL(btn,'click',function(){"
        "const key=btn.getAttribute('data-magsafe-preset');"
        "const p=(cfg.presets||{})[key];if(!p)return;"
        "stopRaf();inst.ease=null;inst.x=Number(p.x_mm);inst.y=Number(p.y_mm);inst.theta=wrapDeg(Number(p.theta_deg));"
        "if(inAngle)inAngle.value=String(inst.theta);"
        "inst.trail=[[inst.x,inst.y]];"
        "if(key==='near'){startEase();}else{inst.rippleProg=1;render();}});});"
        "addL(document,'visibilitychange',function(){if(document.hidden)stopRaf();});"
        "if(mq&&mq.addEventListener){const onMq=function(e){inst.reduced=!!e.matches;root.dataset.reducedMotion=inst.reduced?'true':'false';"
        "if(inst.reduced&&inst.ease){stopRaf();inst.x=0;inst.y=0;inst.theta=0;inst.ease=null;inst.rippleProg=1;inst.rippleSuppressed=true;render();}};"
        "mq.addEventListener('change',onMq);"
        "inst.listeners.push([mq,'change',onMq,undefined]);}"
        "if(window.IntersectionObserver){inst.observer=new IntersectionObserver(function(entries){"
        "for(const entry of entries){inst.visible=entry.isIntersecting;if(!inst.visible)stopRaf();}});"
        "inst.observer.observe(root);}"
        "if(inAngle)inAngle.value=String(inst.theta);"
        "if(options&&options.autoSnap)startEase();else render();"
        "REG.set(id,inst);"
        "return inst;};"
        "const unmount=function(rootOrId){"
        "const id=typeof rootOrId==='string'?rootOrId:(rootOrId&&rootOrId.id);"
        "const inst=REG.get(id);if(!inst)return false;"
        "if(inst.rafId){cancelAnimationFrame(inst.rafId);inst.rafId=0;}"
        "for(const item of inst.listeners){try{item[0].removeEventListener(item[1],item[2],item[3]);}catch(_){}}"
        "inst.listeners.length=0;"
        "if(inst.observer){inst.observer.disconnect();inst.observer=null;}"
        "if(inst.audioCtx){try{inst.audioCtx.close();}catch(_){}inst.audioCtx=null;}"
        "REG.delete(id);return true;};"
        "window.PSWMagSafe={"
        "mount:mount,unmount:unmount,"
        "getState:function(id){const i=REG.get(id);if(!i)return null;"
        "return{id:i.id,state:i.state,x_mm:i.x,y_mm:i.y,r_mm:Math.hypot(i.x,i.y),delta_theta_deg:wrapDeg(i.theta),"
        "rafFrames:i.rafFrames,reducedMotion:i.reduced,rippleSuppressed:i.rippleSuppressed};},"
        "reset:function(id){const i=REG.get(id);if(!i)return null;return mount(i.root);},"
        "stats:function(){let raf=0,lis=0;REG.forEach(function(i){if(i.rafId)raf+=1;lis+=i.listeners.length;});"
        "return{mountedCount:REG.size,activeRafCount:raf,listenerCount:lis};}"
        "};"
        "const boot=function(){document.querySelectorAll('[data-magsafe-root]').forEach(function(el){mount(el);});};"
        "if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',boot,{once:true});}else{boot();}"
        "})();"
    )

    safe_hint = _attr_text(copy["drag_hint"])
    safe_aria = _attr_text(copy["aria_label"])
    safe_outside = _attr_text(copy["state_outside"])
    bar_half_w = round((out_r - in_r) * 0.5, 2)
    bar_y = round(in_r + 3.0, 2)

    html = (
        f'<section id="{eid}" class="ms-root" data-magsafe-root data-magsafe-config="{config_attr}"{section_aria}{workspace}>'
        f"<style>{css}</style>"
        f'<header class="ms-head"{head_design}>'
        f"{visible_title}"
        f'<span class="ms-pill" data-magsafe-state="outside" aria-live="polite">{safe_outside}</span>'
        f"</header>"
        f'<div class="ms-error" role="alert" data-magsafe-error hidden></div>'
        f'<div class="ms-stage magsafe-stage" data-sim-stage="magsafe" data-drag-target="magsafe"{stage_design}>'
        f'<svg class="ms-svg magsafe-stage-svg" viewBox="-42 -42 84 84" role="img" aria-label="{safe_aria}">'
        f'<circle class="ms-capture capture-zone" data-magsafe-capture data-ring cx="0" cy="0" r="{cap_r:.2f}" fill="none" stroke="#93c5fd" stroke-width="0.6" stroke-dasharray="2.2 1.8"/>'
        f'<circle class="ms-contour" data-contour cx="0" cy="0" r="{round(cap_r * 0.55, 2):.2f}" fill="none" stroke="#cbd5e1" stroke-width="0.45"/>'
        f"{_fixed_ring(out_r, in_r, bar_half_w, bar_y)}"
        f'<polyline class="ms-trajectory" data-trajectory fill="none" stroke="#0284c7" stroke-width="0.7" stroke-linecap="round" stroke-linejoin="round" points=""/>'
        f'<path class="ms-vector" data-vector fill="none" stroke="#e11d48" stroke-width="0.9" stroke-linecap="round" d=""/>'
        f'<path class="ms-arc" data-arc fill="none" stroke="#7c3aed" stroke-width="0.8" stroke-linecap="round" d=""/>'
        f'<circle class="ms-ripple" data-ripple cx="0" cy="0" r="0" fill="none" stroke="#16a34a" stroke-width="1.2" opacity="0"/>'
        f"{_moving_ring(out_r, in_r, bar_half_w, bar_y)}"
        f"</svg>"
        f"</div>"
        f'<p class="ms-hint">{safe_hint}</p>'
        f'<div class="ms-kpis">'
        f'<div class="ms-kpi"><span class="ms-kpi-label">{_attr_text(copy["kpi_offset"])}</span><span class="ms-kpi-val" data-magsafe-kpi="offset_mm">0.00 mm</span></div>'
        f'<div class="ms-kpi"><span class="ms-kpi-label">{_attr_text(copy["kpi_angle"])}</span><span class="ms-kpi-val" data-magsafe-kpi="angle_deg">0.0 °</span></div>'
        f'<div class="ms-kpi"><span class="ms-kpi-label">{_attr_text(copy["kpi_energy"])}</span><span class="ms-kpi-val" data-magsafe-kpi="potential_u">0.000</span></div>'
        f"</div>"
        f'<div class="ms-controls"{control_design}>'
        f'<label class="ms-param"><span>{_attr_text(copy["param_strength"])}</span>'
        f'<input type="range" min="0.5" max="2.0" step="0.05" value="{initial_strength:.2f}" data-magsafe-param="strength"/>'
        f'<output data-magsafe-out="strength">{initial_strength:.2f}</output></label>'
        f'<label class="ms-param"><span>{_attr_text(copy["param_angle"])}</span>'
        f'<input type="range" min="-180" max="180" step="1" value="{int(round(initial_angle_deg))}" data-magsafe-param="initial_angle"/>'
        f'<output data-magsafe-out="initial_angle">{int(round(initial_angle_deg))}°</output></label>'
        f'<label class="ms-param"><span>{_attr_text(copy["param_damping"])}</span>'
        f'<input type="range" min="0.2" max="1.5" step="0.05" value="{initial_damping:.2f}" data-magsafe-param="damping"/>'
        f'<output data-magsafe-out="damping">{initial_damping:.2f}</output></label>'
        f'<div class="ms-actions">'
        f'<button type="button" class="ms-btn" data-magsafe-preset="near">{_attr_text(copy["preset_near"])}</button>'
        f'<button type="button" class="ms-btn" data-magsafe-preset="outside">{_attr_text(copy["preset_outside"])}</button>'
        f'<button type="button" class="ms-btn" data-magsafe-preset="snapped">{_attr_text(copy["preset_snapped"])}</button>'
        f'<label class="ms-sound"><input type="checkbox" data-magsafe-sound/> {_attr_text(copy["sound_label"])}</label>'
        f"</div>"
        f"</div>"
        f"<script>{js}</script>"
        f"</section>{workspace_end}"
    )
    return html
