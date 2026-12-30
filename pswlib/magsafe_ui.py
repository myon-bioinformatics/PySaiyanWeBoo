"""Interactive MagSafe display component for the simulation workshop.

Contains no magnetic potential, force, torque, or ODE integration logic.
Consumes caller-supplied snapshots (state, KPIs, and ``render.curve/1``
polylines) and provides a leak-free mount/unmount lifecycle registered via a
single output slot (``window.__pswbMagsafeRegistry`` or ``[data-ui-studio-output]``).
"""
from __future__ import annotations

import html
import math

from pswlib.shared import UI_FONT, _element_id, _refuse_style_end, classic_script, script_json


def _escape(text: str) -> str:
    return html.escape(text, quote=True)

__all__ = ["DEFAULT_PRESETS", "magsafe_ui_html"]

DEFAULT_PRESETS: tuple[dict[str, object], ...] = (
    {"id": "standard", "label": "標準", "strength": 1.0, "initial_angle_deg": 35.0, "damping": 0.45},
    {"id": "gentle", "label": "弱め・ゆるやか", "strength": 0.6, "initial_angle_deg": 60.0, "damping": 0.7},
    {"id": "strong", "label": "強め・素早い吸着", "strength": 1.6, "initial_angle_deg": 90.0, "damping": 0.3},
)

_STATES = ("outside", "capturing", "snapped", "error")
_STATE_LABELS = {
    "outside": "捕捉ゾーン外",
    "capturing": "引き込み中",
    "snapped": "吸着完了",
    "error": "エラー",
}

_STYLE = (
    ".pswb-magsafe{display:grid;gap:12px;max-width:680px;width:100%;box-sizing:border-box;"
    f"font-family:{UI_FONT};color:var(--ui-fg,#1f2328);background:var(--ui-panel,#fff);"
    "border:1px solid var(--ui-border,#d0d7de);border-radius:var(--ui-radius,10px);padding:12px;overflow-x:hidden}"
    ".pswb-magsafe-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px}"
    ".pswb-magsafe-title{margin:0;font-size:1rem;font-weight:600}"
    ".pswb-magsafe-pill{display:inline-flex;align-items:center;padding:2px 10px;border-radius:999px;"
    "font-size:.8rem;font-weight:600;border:1px solid var(--ui-border,#d0d7de);background:var(--ui-bg,#f6f8fa)}"
    ".pswb-magsafe-pill[data-state=snapped]{background:#dafbe1;border-color:#1a7f37;color:#116329}"
    ".pswb-magsafe-pill[data-state=capturing]{background:#ddf4ff;border-color:#0969da;color:#0550ae}"
    ".pswb-magsafe-pill[data-state=error]{background:#ffebe9;border-color:#cf222e;color:#82071e}"
    ".pswb-magsafe-error{margin:0;padding:8px 10px;border-radius:6px;background:#ffebe9;"
    "border:1px solid #cf222e;color:#82071e;font-size:.85rem}"
    ".pswb-magsafe-stage{position:relative;width:100%;aspect-ratio:1/1;max-height:360px;"
    "background:var(--ui-bg,#f6f8fa);border:1px solid var(--ui-border,#d0d7de);border-radius:8px;"
    "touch-action:none;user-select:none;-webkit-user-select:none;overflow:hidden;cursor:grab}"
    ".pswb-magsafe-stage:active{cursor:grabbing}"
    ".pswb-magsafe-stage svg{display:block;width:100%;height:100%;pointer-events:none}"
    ".pswb-magsafe-kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}"
    ".pswb-magsafe-kpi{padding:8px;border:1px solid var(--ui-border,#d0d7de);border-radius:6px;"
    "background:var(--ui-bg,#f6f8fa);min-width:0}"
    ".pswb-magsafe-kpi-label{display:block;font-size:.75rem;color:var(--ui-muted,#57606a)}"
    ".pswb-magsafe-kpi-value{display:block;font-size:.95rem;font-weight:600;font-variant-numeric:tabular-nums;"
    "overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
    ".pswb-magsafe-presets{display:flex;flex-wrap:wrap;gap:6px}"
    ".pswb-magsafe-btn{padding:6px 10px;font:inherit;font-size:.82rem;border-radius:6px;cursor:pointer;"
    "border:1px solid var(--ui-border,#d0d7de);background:var(--ui-bg,#f6f8fa);color:inherit}"
    ".pswb-magsafe-btn[aria-pressed=true]{border-color:var(--ui-accent,#0969da);font-weight:600}"
    ".pswb-magsafe-controls{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}"
    ".pswb-magsafe-field{display:grid;gap:4px;font-size:.82rem}"
    ".pswb-magsafe-field input[type=range]{width:100%;margin:0}"
    ".pswb-magsafe-sound{display:flex;align-items:center;gap:6px;font-size:.82rem}"
    "@media(max-width:440px){.pswb-magsafe-kpis{grid-template-columns:1fr 1fr 1fr;gap:6px}"
    ".pswb-magsafe-kpi{padding:6px}.pswb-magsafe-kpi-label{font-size:.7rem}"
    ".pswb-magsafe-kpi-value{font-size:.82rem}}"
    "@media(prefers-reduced-motion:reduce){.pswb-magsafe *{transition:none!important;animation:none!important}}"
)


def _finite(value: object, name: str, *, min_value: float | None = None, max_value: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    if min_value is not None and result < min_value:
        raise ValueError(f"{name} must be >= {min_value}")
    if max_value is not None and result > max_value:
        raise ValueError(f"{name} must be <= {max_value}")
    return 0.0 if result == 0.0 else result


def _validate_presets(presets: list[dict[str, object]] | tuple[dict[str, object], ...] | None) -> list[dict[str, object]]:
    items = DEFAULT_PRESETS if presets is None else presets
    if not isinstance(items, (list, tuple)) or not items:
        raise ValueError("presets must be a non-empty sequence")
    seen: set[str] = set()
    normalized: list[dict[str, object]] = []
    for index, preset in enumerate(items):
        if not isinstance(preset, dict):
            raise ValueError(f"presets[{index}] must be a mapping")
        pid = str(preset.get("id", "")).strip()
        label = str(preset.get("label", "")).strip()
        if not pid or pid in seen:
            raise ValueError(f"presets[{index}].id must be non-empty and unique")
        if not label:
            raise ValueError(f"presets[{index}].label must be non-empty")
        seen.add(pid)
        normalized.append({
            "id": pid,
            "label": label,
            "strength": _finite(preset.get("strength"), f"presets[{index}].strength", min_value=0.1, max_value=3.0),
            "initial_angle_deg": _finite(preset.get("initial_angle_deg"), f"presets[{index}].initial_angle_deg", min_value=-180.0, max_value=180.0),
            "damping": _finite(preset.get("damping"), f"presets[{index}].damping", min_value=0.05, max_value=2.0),
        })
    return normalized


def _validate_snapshot(snapshot: dict[str, object] | None) -> dict[str, object]:
    if snapshot is None:
        return {
            "state": "outside",
            "offset_mm": 0.0,
            "angle_deg": 0.0,
            "potential": 0.0,
            "curves": [],
        }
    if not isinstance(snapshot, dict):
        raise ValueError("initial_snapshot must be a mapping")
    state = snapshot.get("state", "outside")
    if state not in _STATES:
        raise ValueError(f"unsupported state: {state!r}")
    curves = snapshot.get("curves", [])
    if not isinstance(curves, list):
        raise ValueError("initial_snapshot.curves must be a list")
    return {
        "state": state,
        "offset_mm": _finite(snapshot.get("offset_mm", 0.0), "offset_mm", min_value=0.0),
        "angle_deg": _finite(snapshot.get("angle_deg", 0.0), "angle_deg"),
        "potential": _finite(snapshot.get("potential", 0.0), "potential"),
        "curves": curves,
    }


def magsafe_ui_html(
    *,
    id: str = "magsafe-sim",
    title: str = "MagSafe 磁気スナップ・整列",
    presets: list[dict[str, object]] | tuple[dict[str, object], ...] | None = None,
    initial_snapshot: dict[str, object] | None = None,
    viewbox_mm: float = 55.0,
    sound_default: bool = False,
    nonce: str | None = None,
) -> str:
    """Render the MagSafe interactive UI widget with mount/unmount lifecycle.

    The component owns presentation and pointer/keyboard input only. Callers
    supply physics snapshots and ``render.curve/1`` polylines via
    ``window.__pswbMagsafeRegistry.get(id).update(snapshot)`` (or by listening
    to ``magsafe-input`` / ``magsafe-params`` / ``magsafe-reset`` events).
    """
    key = _element_id(id)
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be non-empty text")
    half = _finite(viewbox_mm, "viewbox_mm", min_value=10.0, max_value=200.0)
    if not isinstance(sound_default, bool):
        raise ValueError("sound_default must be bool")
    preset_list = _validate_presets(presets)
    snap = _validate_snapshot(initial_snapshot)
    first = preset_list[0]

    config = {
        "id": key,
        "viewbox_mm": half,
        "presets": preset_list,
        "initial_snapshot": snap,
        "state_labels": _STATE_LABELS,
        "sound_default": sound_default,
    }
    preset_buttons = "".join(
        f'<button type="button" class="pswb-magsafe-btn" data-magsafe-preset="{_escape(str(p["id"]))}"'
        f' aria-pressed="{"true" if idx == 0 else "false"}">{_escape(str(p["label"]))}</button>'
        for idx, p in enumerate(preset_list)
    )
    sound_checked = " checked" if sound_default else ""
    style = _refuse_style_end(_STYLE)
    svg_vb = f"{-half:g} {-half:g} {half * 2:g} {half * 2:g}"
    state_name = str(snap["state"])

    return (
        f'<style>{style}</style>'
        f'<section id="{key}" class="pswb-magsafe" data-magsafe-ui data-magsafe-id="{key}" '
        f'aria-label="{_escape(title.strip())}">'
        '<div class="pswb-magsafe-head">'
        f'<h3 class="pswb-magsafe-title">{_escape(title.strip())}</h3>'
        f'<span class="pswb-magsafe-pill" data-magsafe-state data-state="{_escape(state_name)}" '
        f'role="status" aria-live="polite">{_escape(_STATE_LABELS[state_name])}</span>'
        '</div>'
        '<p class="pswb-magsafe-error" data-magsafe-error role="alert" hidden></p>'
        '<div class="pswb-magsafe-stage" data-magsafe-stage tabindex="0" '
        'role="application" aria-label="MagSafe リング操作エリア（ドラッグまたは矢印キー）">'
        f'<svg data-magsafe-svg viewBox="{svg_vb}" preserveAspectRatio="xMidYMid meet" aria-hidden="true">'
        '<g data-magsafe-layer="contours"></g>'
        '<g data-magsafe-layer="rings"></g>'
        '<g data-magsafe-layer="trajectory"></g>'
        '<g data-magsafe-layer="vectors"></g>'
        '<g data-magsafe-layer="ripple"></g>'
        '</svg>'
        '</div>'
        '<div class="pswb-magsafe-kpis">'
        '<div class="pswb-magsafe-kpi"><span class="pswb-magsafe-kpi-label">中心ズレ (mm)</span>'
        f'<span class="pswb-magsafe-kpi-value" data-magsafe-kpi="offset_mm">{snap["offset_mm"]:.2f}</span></div>'
        '<div class="pswb-magsafe-kpi"><span class="pswb-magsafe-kpi-label">角度ズレ (°)</span>'
        f'<span class="pswb-magsafe-kpi-value" data-magsafe-kpi="angle_deg">{snap["angle_deg"]:.1f}</span></div>'
        '<div class="pswb-magsafe-kpi"><span class="pswb-magsafe-kpi-label">結合ポテンシャル U</span>'
        f'<span class="pswb-magsafe-kpi-value" data-magsafe-kpi="potential">{snap["potential"]:.3f}</span></div>'
        '</div>'
        f'<div class="pswb-magsafe-presets" role="group" aria-label="プリセット">{preset_buttons}'
        '<button type="button" class="pswb-magsafe-btn" data-magsafe-reset>リセット</button></div>'
        '<div class="pswb-magsafe-controls">'
        '<label class="pswb-magsafe-field"><span>磁力強度 <output data-magsafe-out="strength">'
        f'{first["strength"]:.2f}</output></span>'
        '<input type="range" data-magsafe-param="strength" min="0.1" max="3.0" step="0.1" '
        f'value="{first["strength"]}" /></label>'
        '<label class="pswb-magsafe-field"><span>初期角度 (°) <output data-magsafe-out="initial_angle_deg">'
        f'{first["initial_angle_deg"]:.0f}</output></span>'
        '<input type="range" data-magsafe-param="initial_angle_deg" min="-180" max="180" step="5" '
        f'value="{first["initial_angle_deg"]}" /></label>'
        '<label class="pswb-magsafe-field"><span>減衰係数 <output data-magsafe-out="damping">'
        f'{first["damping"]:.2f}</output></span>'
        '<input type="range" data-magsafe-param="damping" min="0.05" max="2.0" step="0.05" '
        f'value="{first["damping"]}" /></label>'
        '</div>'
        f'<label class="pswb-magsafe-sound"><input type="checkbox" data-magsafe-sound{sound_checked} />'
        '<span>吸着音（操作時のみ再生）</span></label>'
        f'<script type="application/json" data-magsafe-config>{script_json(config)}</script>'
        f'{classic_script(_SCRIPT, nonce=nonce)}'
        '</section>'
    )


_SCRIPT = r"""
(() => {
  const SVG_NS = "http://www.w3.org/2000/svg";
  const STATE_ORDER = new Set(["outside", "capturing", "snapped", "error"]);
  const LAYER_BY_ROLE = {
    contour: "contours",
    contours: "contours",
    magnet_ring: "rings",
    capture_ring: "rings",
    alignment_bar: "rings",
    trajectory: "trajectory",
    snap_trajectory: "trajectory",
    force_vector: "vectors",
    rotation_arc: "vectors",
    ripple: "ripple",
    snap_ripple: "ripple",
  };
  const STROKE_BY_ROLE = {
    contour: "#8c959f",
    contours: "#8c959f",
    capture_ring: "#0969da",
    magnet_ring: "#1f2328",
    alignment_bar: "#1f2328",
    trajectory: "#0969da",
    snap_trajectory: "#0969da",
    force_vector: "#cf222e",
    rotation_arc: "#8250df",
    ripple: "#1a7f37",
    snap_ripple: "#1a7f37",
  };

  function getRegistry() {
    if (!window.__pswbMagsafeRegistry) window.__pswbMagsafeRegistry = new Map();
    return window.__pswbMagsafeRegistry;
  }

  function formatNumber(val, digits) {
    return (typeof val === "number" && Number.isFinite(val)) ? val.toFixed(digits) : "—";
  }

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function renderCurves(svg, curves) {
    if (!svg) return;
    const layers = {};
    for (const name of ["contours", "rings", "trajectory", "vectors", "ripple"]) {
      const el = svg.querySelector(`[data-magsafe-layer="${name}"]`);
      clearNode(el);
      layers[name] = el;
    }
    if (!Array.isArray(curves)) return;
    for (const curve of curves) {
      if (!curve || curve.schema !== "render.curve/1") continue;
      const pts = Array.isArray(curve.points) ? curve.points : [];
      if (pts.length < 2) continue;
      const role = String(curve.role || curve.id || "trajectory");
      const layer = layers[LAYER_BY_ROLE[role] || "trajectory"];
      if (!layer) continue;
      const line = document.createElementNS(SVG_NS, "polyline");
      line.setAttribute("fill", "none");
      line.setAttribute("stroke", STROKE_BY_ROLE[role] || "#0969da");
      line.setAttribute("stroke-width", role === "magnet_ring" || role === "alignment_bar" ? "1.8" : "1.1");
      if (role === "capture_ring" || role === "contour" || role === "contours") {
        line.setAttribute("stroke-dasharray", "3 2");
      }
      line.setAttribute("data-curve-id", String(curve.id || role));
      line.setAttribute(
        "points",
        pts.filter(p => Array.isArray(p) && p.length >= 2 && Number.isFinite(p[0]) && Number.isFinite(p[1]))
           .map(p => `${p[0]},${p[1]}`).join(" ")
      );
      if (line.getAttribute("points")) layer.appendChild(line);
    }
  }

  function mountMagsafeUI(root, options = {}) {
    const configEl = root.querySelector("[data-magsafe-config]");
    let config;
    try {
      config = options.config || JSON.parse(configEl ? configEl.textContent : "{}");
    } catch (err) {
      throw new Error("invalid MagSafe UI configuration");
    }
    const id = config.id || root.getAttribute("data-magsafe-id") || "magsafe-sim";
    const registry = getRegistry();
    const prev = registry.get(id);
    if (prev && typeof prev.unmount === "function") prev.unmount();

    const ac = new AbortController();
    const signal = ac.signal;
    const stage = root.querySelector("[data-magsafe-stage]");
    const svg = root.querySelector("[data-magsafe-svg]");
    const pill = root.querySelector("[data-magsafe-state]");
    const errorEl = root.querySelector("[data-magsafe-error]");
    const soundEl = root.querySelector("[data-magsafe-sound]");
    const labels = config.state_labels || {
      outside: "捕捉ゾーン外", capturing: "引き込み中", snapped: "吸着完了", error: "エラー"
    };
    const kpiEls = {
      offset_mm: root.querySelector('[data-magsafe-kpi="offset_mm"]'),
      angle_deg: root.querySelector('[data-magsafe-kpi="angle_deg"]'),
      potential: root.querySelector('[data-magsafe-kpi="potential"]'),
    };
    const paramInputs = {
      strength: root.querySelector('[data-magsafe-param="strength"]'),
      initial_angle_deg: root.querySelector('[data-magsafe-param="initial_angle_deg"]'),
      damping: root.querySelector('[data-magsafe-param="damping"]'),
    };
    const paramOuts = {
      strength: root.querySelector('[data-magsafe-out="strength"]'),
      initial_angle_deg: root.querySelector('[data-magsafe-out="initial_angle_deg"]'),
      damping: root.querySelector('[data-magsafe-out="damping"]'),
    };

    const mql = typeof window.matchMedia === "function"
      ? window.matchMedia("(prefers-reduced-motion: reduce)")
      : null;

    let mounted = true;
    let visible = true;
    let rafId = 0;
    let activePointerId = null;
    let soundEnabled = Boolean(soundEl ? soundEl.checked : config.sound_default);
    let reducedMotion = Boolean(mql && mql.matches);
    let lastState = "outside";
    let pendingSnapshot = null;
    let params = {
      strength: Number(paramInputs.strength?.value ?? 1.0),
      initial_angle_deg: Number(paramInputs.initial_angle_deg?.value ?? 0.0),
      damping: Number(paramInputs.damping?.value ?? 0.45),
    };
    let cursor = { x_mm: 0, y_mm: 0 };

    function stopRaf() {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
    }

    function dispatch(name, detail) {
      root.dispatchEvent(new CustomEvent(name, { bubbles: true, detail }));
    }

    function setError(message) {
      if (!mounted) return;
      stopRaf();
      const text = message ? String(message) : "";
      if (errorEl) {
        errorEl.textContent = text;
        errorEl.hidden = !text;
      }
      if (pill && text) {
        pill.dataset.state = "error";
        pill.textContent = labels.error || "エラー";
        lastState = "error";
      }
    }

    function applySnapshot(snapshot) {
      if (!mounted || !snapshot || typeof snapshot !== "object") return;
      const nextState = STATE_ORDER.has(snapshot.state) ? snapshot.state : "outside";
      const transitionedToSnap = lastState !== "snapped" && nextState === "snapped";
      lastState = nextState;

      if (errorEl && nextState !== "error") {
        errorEl.hidden = true;
        errorEl.textContent = "";
      }
      if (pill) {
        pill.dataset.state = nextState;
        pill.textContent = labels[nextState] || nextState;
      }
      if (kpiEls.offset_mm) kpiEls.offset_mm.textContent = formatNumber(snapshot.offset_mm, 2);
      if (kpiEls.angle_deg) kpiEls.angle_deg.textContent = formatNumber(snapshot.angle_deg, 1);
      if (kpiEls.potential) kpiEls.potential.textContent = formatNumber(snapshot.potential, 3);
      renderCurves(svg, snapshot.curves);

      if (transitionedToSnap && soundEnabled && typeof options.onSnapSound === "function") {
        try { options.onSnapSound(); } catch (err) { setError(err?.message || "吸着音の再生に失敗しました"); }
      }
      if (nextState === "snapped" || nextState === "outside" || nextState === "error") {
        stopRaf();
      }
    }

    function scheduleTick() {
      if (!mounted || !visible || reducedMotion || rafId) return;
      if (lastState !== "capturing" && !pendingSnapshot) return;
      rafId = requestAnimationFrame(() => {
        rafId = 0;
        if (!mounted || !visible) return;
        try {
          if (pendingSnapshot) {
            const snap = pendingSnapshot;
            pendingSnapshot = null;
            applySnapshot(snap);
          }
          if (typeof options.onFrame === "function" && lastState === "capturing" && !reducedMotion) {
            options.onFrame(getState());
            scheduleTick();
          }
        } catch (err) {
          setError(err?.message || "描画更新中にエラーが発生しました");
        }
      });
    }

    function update(snapshot) {
      if (!mounted) return;
      try {
        if (reducedMotion || !visible || !snapshot || snapshot.state !== "capturing") {
          stopRaf();
          pendingSnapshot = null;
          applySnapshot(snapshot);
        } else {
          pendingSnapshot = snapshot;
          scheduleTick();
        }
      } catch (err) {
        setError(err?.message || "表示データの更新に失敗しました");
      }
    }

    function setSoundEnabled(next) {
      soundEnabled = Boolean(next);
      if (soundEl) soundEl.checked = soundEnabled;
    }

    function getState() {
      return { id, state: lastState, params: { ...params }, cursor: { ...cursor }, soundEnabled, reducedMotion, visible, mounted };
    }

    function pointerToMm(event) {
      const rect = stage.getBoundingClientRect();
      const half = Number(config.viewbox_mm) || 55;
      if (!rect.width || !rect.height) return { x_mm: 0, y_mm: 0 };
      const nx = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      const ny = ((event.clientY - rect.top) / rect.height) * 2 - 1;
      return { x_mm: nx * half, y_mm: ny * half };
    }

    if (stage) {
      stage.addEventListener("pointerdown", e => {
        activePointerId = e.pointerId;
        if (typeof stage.setPointerCapture === "function") {
          try { stage.setPointerCapture(e.pointerId); } catch {}
        }
        cursor = pointerToMm(e);
        dispatch("magsafe-input", { phase: "start", ...cursor, params: { ...params } });
      }, { signal });
      stage.addEventListener("pointermove", e => {
        if (activePointerId !== e.pointerId) return;
        cursor = pointerToMm(e);
        dispatch("magsafe-input", { phase: "move", ...cursor, params: { ...params } });
      }, { signal });
      const endPointer = e => {
        if (activePointerId !== e.pointerId) return;
        if (typeof stage.releasePointerCapture === "function") {
          try { stage.releasePointerCapture(e.pointerId); } catch {}
        }
        activePointerId = null;
        cursor = pointerToMm(e);
        dispatch("magsafe-input", { phase: "end", ...cursor, params: { ...params } });
      };
      stage.addEventListener("pointerup", endPointer, { signal });
      stage.addEventListener("pointercancel", endPointer, { signal });
      stage.addEventListener("keydown", e => {
        const step = e.shiftKey ? 5 : 1;
        if (e.key === "ArrowLeft") cursor.x_mm -= step;
        else if (e.key === "ArrowRight") cursor.x_mm += step;
        else if (e.key === "ArrowUp") cursor.y_mm -= step;
        else if (e.key === "ArrowDown") cursor.y_mm += step;
        else return;
        e.preventDefault();
        dispatch("magsafe-input", { phase: "key", ...cursor, params: { ...params } });
      }, { signal });
    }

    for (const [name, input] of Object.entries(paramInputs)) {
      if (!input) continue;
      input.addEventListener("input", () => {
        const val = Number(input.value);
        if (!Number.isFinite(val)) return;
        params[name] = val;
        if (paramOuts[name]) paramOuts[name].textContent = name === "initial_angle_deg" ? val.toFixed(0) : val.toFixed(2);
        dispatch("magsafe-params", { ...params });
      }, { signal });
    }

    for (const btn of root.querySelectorAll("[data-magsafe-preset]")) {
      btn.addEventListener("click", () => {
        const pid = btn.getAttribute("data-magsafe-preset");
        const preset = (config.presets || []).find(p => p.id === pid);
        if (!preset) return;
        for (const other of root.querySelectorAll("[data-magsafe-preset]")) {
          other.setAttribute("aria-pressed", other === btn ? "true" : "false");
        }
        for (const name of ["strength", "initial_angle_deg", "damping"]) {
          const val = Number(preset[name]);
          if (!Number.isFinite(val)) continue;
          params[name] = val;
          if (paramInputs[name]) paramInputs[name].value = String(val);
          if (paramOuts[name]) paramOuts[name].textContent = name === "initial_angle_deg" ? val.toFixed(0) : val.toFixed(2);
        }
        dispatch("magsafe-params", { ...params, preset: pid });
      }, { signal });
    }

    const resetBtn = root.querySelector("[data-magsafe-reset]");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        stopRaf();
        cursor = { x_mm: 0, y_mm: 0 };
        dispatch("magsafe-reset", { ...params });
      }, { signal });
    }

    if (soundEl) {
      soundEl.addEventListener("change", () => {
        soundEnabled = Boolean(soundEl.checked);
        dispatch("magsafe-sound", { enabled: soundEnabled });
      }, { signal });
    }

    const onMotionChange = e => {
      reducedMotion = Boolean(e.matches);
      if (reducedMotion) {
        stopRaf();
        if (pendingSnapshot) {
          const snap = pendingSnapshot;
          pendingSnapshot = null;
          applySnapshot(snap);
        }
      }
    };
    if (mql) {
      if (typeof mql.addEventListener === "function") mql.addEventListener("change", onMotionChange, { signal });
    }

    const io = typeof IntersectionObserver === "function"
      ? new IntersectionObserver(entries => {
          for (const entry of entries) {
            if (entry.target !== root) continue;
            visible = Boolean(entry.isIntersecting);
            if (!visible) stopRaf();
            else scheduleTick();
          }
        })
      : null;
    if (io) io.observe(root);

    document.addEventListener("visibilitychange", () => {
      visible = !document.hidden;
      if (!visible) stopRaf();
      else scheduleTick();
    }, { signal });

    function unmount() {
      if (!mounted) return;
      mounted = false;
      stopRaf();
      pendingSnapshot = null;
      ac.abort();
      if (io) io.disconnect();
      if (registry.get(id) === api) registry.delete(id);
    }

    document.addEventListener("ui-view-loading", unmount, { signal });
    window.addEventListener("pagehide", unmount, { signal });

    const api = { id, update, setError, setSoundEnabled, getState, unmount };
    registry.set(id, api);
    applySnapshot(config.initial_snapshot);
    return api;
  }

  window.pswbMountMagsafeUI = mountMagsafeUI;
  for (const el of document.querySelectorAll("[data-magsafe-ui]")) {
    mountMagsafeUI(el);
  }
})();
"""
