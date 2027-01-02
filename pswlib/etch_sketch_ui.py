"""Python-assembled 2-dial Etch A Sketch UI component (no standalone .js/.css files)."""

from __future__ import annotations

import json
import math

from pswlib.object_part_colors import _validate_part_scope
from pswlib.shared import UI_FONT, _attr_json, _refuse_style_end
from pswlib.theme import design_label_attrs, _attr_labels, _attr_text, _design_regions  # 🎨 #710: themes and presets live in pswlib/theme.py

__all__ = [
    "DEFAULT_WIDTH",
    "DEFAULT_HEIGHT",
    "etch_sketch_html",
]

DEFAULT_WIDTH = 400
DEFAULT_HEIGHT = 300



def _validate_positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an int >= 1, got {value!r}")
    return value


def _validate_nonnegative_float(name: str, value: float) -> float:
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite and >= 0, got {value!r}")
    return val


def _validate_positive_float(name: str, value: float) -> float:
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0, got {value!r}")
    return val


def etch_sketch_html(
    *,
    title: str = "Virtual Etch A Sketch",
    element_id: str = "etch-sketch",
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    px_per_rad: float = 48.0,
    backlash_rad: float = 0.06,
    max_step_px: float = 1.5,
    shake_threshold: float = 13.0,
    shake_gain: float = 0.012,
    line_width: float = 2.2,
    font: str = UI_FONT,
    words: dict[str, str] | None = None,
    design: bool = False,
    show_title: bool = True,
) -> str:
    """Return a self-contained HTML fragment with inline CSS/JS for a 2-dial Etch A Sketch UI.

    All rendering, pointer/wheel/keyboard dial controls, aluminum-powder noise recoat,
    and optional DeviceMotionEvent shake permission handling are emitted from Python.
    🔤 ``font`` is the CSS font-family stack, the shared ``pswlib.shared.UI_FONT`` unless given. 🌐 ``words`` overrides any of the
    visible and spoken text: shake, sensor (buttons), dial_x, dial_y (dial faces), horizontal, vertical
    (the dials' aria-labels), and optional sensor_hint (the sensor button's tooltip);
    each is HTML-escaped. Defaults render exactly as before. ``show_title=False``
    lets a host supply the visible heading while retaining the component's accessible name.
    ``design`` exposes only closed host layout regions and static labels;
    the existing rendering, event handling and data remain unchanged.
    """
    workspace, workspace_end, head_design, stage_design, control_design = _design_regions(design, controls="live")
    eid = _validate_part_scope(element_id, "element_id")
    w = _validate_positive_int("width", width)
    h = _validate_positive_int("height", height)
    ppr = _validate_positive_float("px_per_rad", px_per_rad)
    bl = _validate_nonnegative_float("backlash_rad", backlash_rad)
    step_px = _validate_positive_float("max_step_px", max_step_px)
    s_thresh = _validate_nonnegative_float("shake_threshold", shake_threshold)
    s_gain = _validate_nonnegative_float("shake_gain", shake_gain)
    lw = _validate_positive_float("line_width", line_width)

    if not isinstance(show_title, bool):
        raise ValueError("show_title must be bool")
    safe_title = _attr_text(title)
    visible_title = f"<strong>{safe_title}</strong>" if show_title else ""
    section_label = "" if show_title else f' aria-label="{safe_title}"'
    head_justify = "space-between" if show_title else "flex-end"
    if not isinstance(font, str) or not font.strip() or any(c in "{};<>\\" or c < " " for c in font):
        raise ValueError(f"font must be a CSS font-family stack, got {font!r}")
    say = {"shake": "Shake", "sensor": "Sensor", "dial_x": "X", "dial_y": "Y",
           "horizontal": "Horizontal dial", "vertical": "Vertical dial", **(words or {})}
    if set(say) - {"shake", "sensor", "dial_x", "dial_y", "horizontal", "vertical", "sensor_hint"} or not all(
            isinstance(v, str) and v.strip() for v in say.values()):
        raise ValueError("etch words are shake, sensor, dial_x, dial_y, horizontal, vertical and optional sensor_hint, each some text")
    shake_design = design_label_attrs(say["shake"]) if design else ""
    sensor_design = design_label_attrs(say["sensor"]) if design else ""
    say = _attr_labels(say)
    sensor_title = f' title="{say["sensor_hint"]}"' if "sensor_hint" in say else ""
    config = {
        "width": w,
        "height": h,
        "pxPerRad": ppr,
        "backlashRad": bl,
        "maxStepPx": step_px,
        "shakeThreshold": s_thresh,
        "shakeGain": s_gain,
        "lineWidth": lw,
    }
    config_json = _attr_json(config, ensure_ascii=True)

    css = (
        f"#{eid}{{display:inline-flex;flex-direction:column;gap:.75rem;padding:1rem;"
        f"border-radius:14px;background:#b91c1c;color:#fef2f2;font-family:{font};"
        "max-width:100%;box-sizing:border-box}"
        f"#{eid} .es-head{{display:flex;justify-content:{head_justify};align-items:center;gap:.5rem}}"
        f"#{eid} .es-canvas{{display:block;max-width:100%;height:auto;border-radius:8px;"
        "background:#c4c4c8;border:2px solid #7f1d1d}"
        f"#{eid} .es-controls{{display:flex;justify-content:space-between;align-items:center;gap:1rem}}"
        f"#{eid} .es-dial{{width:64px;height:64px;border-radius:50%;border:2px solid #cbd5e1;"
        "background:#f8fafc;color:#0f172a;position:relative;cursor:grab;touch-action:none;"
        "display:flex;align-items:center;justify-content:center;font-size:.75rem;font-weight:700}"
        f"#{eid} .es-dial:focus-visible{{outline:3px solid currentColor;outline-offset:2px}}"
        f"#{eid} .es-dial::after{{content:'';position:absolute;top:6px;left:50%;width:4px;height:14px;"
        "margin-left:-2px;border-radius:2px;background:#0f172a;transform-origin:2px 26px;"
        "transform:rotate(var(--angle,0rad))}"
        f"#{eid} .es-btn{{padding:.45rem .8rem;border-radius:8px;border:1px solid #fecaca;"
        "background:#7f1d1d;color:#fef2f2;cursor:pointer;font-size:.8rem;font-weight:600}"
    )
    if design:
        css += (f"#{eid} [data-ui-design-workspace]{{display:contents}}"
                f"#{eid}{{gap:var(--ui-game-control-gap,.75rem)}}"
                f"#{eid} .es-btn{{padding:var(--ui-game-control-padding,.45rem) .8rem}}"
                f"#{eid} .es-dial{{font-size:var(--ui-game-status-size,.75rem)}}")
    _refuse_style_end(css)

    script = f"""(() => {{
  const root = document.getElementById({json.dumps(eid)});
  if (!root) return;
  const cfg = JSON.parse(root.dataset.etchConfig || '{{}}');
  const canvas = root.querySelector('.es-canvas');
  const ctx = canvas.getContext('2d');
  const dialX = root.querySelector('[data-axis="x"]');
  const dialY = root.querySelector('[data-axis="y"]');
  const shakeBtn = root.querySelector('.es-shake');
  const motionBtn = root.querySelector('.es-motion');

  const powder = document.createElement('canvas');
  powder.width = cfg.width;
  powder.height = cfg.height;
  const pctx = powder.getContext('2d');
  const img = pctx.createImageData(cfg.width, cfg.height);
  for (let i = 0; i < img.data.length; i += 4) {{
    const v = Math.max(0, Math.min(255, 196 + (Math.random() - 0.5) * 36));
    img.data[i] = v; img.data[i + 1] = v; img.data[i + 2] = Math.min(255, v + 4); img.data[i + 3] = 255;
  }}
  pctx.putImageData(img, 0, 0);
  ctx.drawImage(powder, 0, 0);

  let x = cfg.width / 2, y = cfg.height / 2;
  let angX = 0, angY = 0, dirX = 0, dirY = 0, slackX = 0, slackY = 0;
  let lastAcc = null;

  function consumeBacklash(delta, axis) {{
    if (!delta || cfg.backlashRad <= 0) return delta;
    const d = Math.sign(delta);
    let last = axis === 'x' ? dirX : dirY;
    let slack = axis === 'x' ? slackX : slackY;
    if (last !== 0 && d !== last) slack = cfg.backlashRad;
    last = d;
    let eff = delta;
    const mag = Math.abs(delta);
    if (slack > 0) {{
      if (mag <= slack) {{ slack -= mag; eff = 0; }}
      else {{ eff = d * (mag - slack); slack = 0; }}
    }}
    if (axis === 'x') {{ dirX = last; slackX = slack; }} else {{ dirY = last; slackY = slack; }}
    return eff;
  }}

  function move(dxRad, dyRad) {{
    angX += dxRad; angY += dyRad;
    dialX.style.setProperty('--angle', angX + 'rad');
    dialY.style.setProperty('--angle', angY + 'rad');
    const ex = consumeBacklash(dxRad, 'x');
    const ey = consumeBacklash(dyRad, 'y');
    const tx = Math.min(cfg.width, Math.max(0, x + ex * cfg.pxPerRad));
    const ty = Math.min(cfg.height, Math.max(0, y + ey * cfg.pxPerRad));
    const dist = Math.hypot(tx - x, ty - y);
    if (dist <= 0) return;
    const steps = Math.max(1, Math.ceil(dist / cfg.maxStepPx));
    ctx.save();
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.lineWidth = cfg.lineWidth; ctx.strokeStyle = 'rgba(38,38,42,0.92)';
    ctx.beginPath(); ctx.moveTo(x, y);
    for (let i = 1; i <= steps; i++) {{
      const t = i / steps;
      ctx.lineTo(x + (tx - x) * t, y + (ty - y) * t);
    }}
    ctx.stroke(); ctx.restore();
    x = tx; y = ty;
    dialX.setAttribute('aria-valuenow', String(Math.round(x)));
    dialY.setAttribute('aria-valuenow', String(Math.round(y)));
  }}

  function recoat(amount) {{
    const a = Math.max(0, Math.min(1, amount));
    if (a <= 0) return;
    ctx.save(); ctx.globalAlpha = a; ctx.drawImage(powder, 0, 0); ctx.restore();
  }}

  function bindDial(el, axis) {{
    let pointer = null, prevX = 0;
    el.addEventListener('pointerdown', (e) => {{
      if (pointer !== null || e.button !== 0) return;
      el.setPointerCapture(e.pointerId);
      pointer = e.pointerId; prevX = e.clientX;
      el.focus({{preventScroll: true}});
    }});
    el.addEventListener('pointermove', (e) => {{
      if (e.pointerId !== pointer) return;
      const d = (e.clientX - prevX) * 0.03; prevX = e.clientX;
      move(axis === 'x' ? d : 0, axis === 'y' ? d : 0);
    }});
    const stop = (e) => {{ if (e.pointerId === pointer) pointer = null; }};
    for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) el.addEventListener(event, stop);
    el.addEventListener('wheel', (e) => {{
      e.preventDefault();
      const d = Math.sign(e.deltaY) * 0.12;
      move(axis === 'x' ? d : 0, axis === 'y' ? d : 0);
    }}, {{ passive: false }});
  }}

  bindDial(dialX, 'x');
  bindDial(dialY, 'y');
  root.addEventListener('keydown', (e) => {{
    if (e.ctrlKey || e.metaKey || e.altKey || (e.target !== root && e.target !== dialX && e.target !== dialY)) return;
    const key = e.key.toLowerCase(), step = 0.12;
    const axis = e.target === dialX ? 'x' : e.target === dialY ? 'y' : null;
    let dx = 0, dy = 0;
    if (axis && (key === 'home' || key === 'end')) {{
      const position = axis === 'x' ? x : y, limit = axis === 'x' ? cfg.width : cfg.height;
      const distance = (key === 'home' ? 0 : limit) - position;
      const delta = distance / cfg.pxPerRad + Math.sign(distance) * cfg.backlashRad;
      if (axis === 'x') dx = delta; else dy = delta;
    }} else if (axis && ['arrowleft','arrowright','arrowup','arrowdown'].includes(key)) {{
      // A focused slider moves its own axis; the drawing surface keeps spatial keys.
      if (axis === 'x') dx = key === 'arrowleft' || key === 'arrowdown' ? -step : step;
      else dy = key === 'arrowleft' || key === 'arrowup' ? -step : step;
    }} else if (key === 'arrowleft' || key === 'a') dx = -step;
    else if (key === 'arrowright' || key === 'd') dx = step;
    else if (key === 'arrowup' || key === 'w') dy = -step;
    else if (key === 'arrowdown' || key === 's') dy = step;
    else return;
    e.preventDefault();
    move(dx, dy);
  }});
  shakeBtn.addEventListener('click', () => recoat(0.28));
  let motionEnabled = false, requestingMotion = false;
  function resetMotionSample() {{ lastAcc = null; }}
  function onDeviceMotion(ev) {{
    // The workshop stays mounted when a different tool is selected.
    if (document.hidden || !root.isConnected || root.closest('[hidden],[inert]')) {{
      resetMotionSample();
      return;
    }}
    const a = ev.accelerationIncludingGravity;
    if (!a) return;
    const cur = {{ x: a.x || 0, y: a.y || 0, z: a.z || 0 }};
    if (lastAcc) {{
      const delta = Math.abs(cur.x - lastAcc.x) + Math.abs(cur.y - lastAcc.y) + Math.abs(cur.z - lastAcc.z);
      if (delta > cfg.shakeThreshold) recoat(Math.min(0.35, (delta - cfg.shakeThreshold) * cfg.shakeGain));
    }}
    lastAcc = cur;
  }}
  motionBtn.addEventListener('click', async () => {{
    if (motionEnabled || requestingMotion || typeof DeviceMotionEvent === 'undefined') return;
    requestingMotion = true;
    try {{
      if (typeof DeviceMotionEvent.requestPermission === 'function') {{
        if (await DeviceMotionEvent.requestPermission() !== 'granted') return;
      }}
      window.addEventListener('devicemotion', onDeviceMotion);
      window.addEventListener('hashchange', resetMotionSample);
      document.addEventListener('visibilitychange', resetMotionSample);
      motionEnabled = true;
      motionBtn.setAttribute('aria-pressed', 'true');
      motionBtn.setAttribute('aria-disabled', 'true');
    }} catch {{
      // Denied or unavailable sensor access leaves the manual Shake usable.
    }} finally {{
      requestingMotion = false;
    }}
  }});
}})();"""

    return (
        f"<style>{css}</style>"
        f'<section id="{eid}" class="etch-sketch" tabindex="0" data-etch-config="{config_json}"{section_label}>'
        + workspace + f'<div class="es-head"{head_design}>{visible_title}'
        f'<div><button type="button" class="es-btn es-shake"{shake_design}>{say["shake"]}</button> '
        f'<button type="button" class="es-btn es-motion" aria-pressed="false"{sensor_title}{sensor_design}>{say["sensor"]}</button></div></div>'
        f'<canvas class="es-canvas" width="{w}" height="{h}" role="img" aria-label="{safe_title}"{stage_design}></canvas>'
        f'<div class="es-controls"{control_design}>'
        f'<div class="es-dial" data-axis="x" role="slider" tabindex="0" aria-label="{say["horizontal"]}" aria-valuemin="0" aria-valuemax="{w}" aria-valuenow="{(w + 1) // 2}">{say["dial_x"]}</div>'
        f'<div class="es-dial" data-axis="y" role="slider" tabindex="0" aria-label="{say["vertical"]}" aria-orientation="vertical" aria-valuemin="0" aria-valuemax="{h}" aria-valuenow="{(h + 1) // 2}">{say["dial_y"]}</div>'
        "</div>" + workspace_end + "</section>"
        f"<script>{script}</script>"
    )
