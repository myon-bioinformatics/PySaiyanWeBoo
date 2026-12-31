"""Replay verified fixed-axis rotation samples using native Web Animations.

The host supplies the observations; no drag model, angular integrator, perpetual
motion simulator, or image upload service lives here.
"""
from __future__ import annotations

import json
import math

from pswlib.controls import operation_bar_html
from pswlib.object_part_colors import _validate_part_scope
from pswlib.shared import UI_FONT, _refuse_style_end, classic_script, script_json
from pswlib.theme import _attr_labels, _attr_text, _design_regions, _part_words, design_label_attrs  # 🎨 #710: themes and presets live in pswlib/theme.py

__all__ = ["rotor_replay_html"]

_MODELS = ("ball", "spinner", "custom")
_SHAPES = (*_MODELS, "golden")
_CASES = ("ideal", "near", "damped", "fast")
_FIELDS = ("time_s", "angle_rad", "omega_rad_s", "kinetic_energy_j",
           "energy_lost_j", "loss_power_w")
_WORDS = {
    "shape": "Object", "drag": "Drag", "play": "▶️ Play / Pause",
    "restart": "↩️ Reset", "scrub": "Recorded sample", "controls": "Controls",
    "ball": "Iron ball", "spinner": "Hand spinner", "custom": "Other (assumed inertia)",
    "golden": "Golden ratio artwork (same assumed inertia)",
    "golden_note": "Golden ratio changes the artwork only; it has the same inertia, initial speed and drag as Other. It does not remove drag.",
    "ideal": "Ideal zero drag", "near": "Near-zero drag", "damped": "Positive drag",
    "fast": "Strong positive drag", "image": "Local image (PNG / JPEG / WebP)",
    "appearance": "🎨 Custom appearance", "text": "Custom text or emoji", "invalid": "Image unavailable: use PNG, JPEG or WebP (up to 2 MiB, 16 MP).",
    "note": "Finite recorded observation; the readout updates at the selected, paused or final sample.",
    "unsupported": "Animation unavailable; select a recorded sample to view it.",
    "inertia": "Moment of inertia", "drag_b": "Drag coefficient", "time": "Observation time",
    "angle": "Signed angle", "omega": "Angular velocity", "energy": "Kinetic energy",
    "loss": "Energy dissipated", "power": "Drag power",
}


def _finite(x, *, positive=False, nonnegative=False):
    try:
        if type(x) not in (float, int) or not math.isfinite(x) or positive and x <= 0 or nonnegative and x < 0:
            raise ValueError("rotation record needs finite numbers in physical ranges")
    except OverflowError as exc:
        raise ValueError("rotation record needs representable finite numbers") from exc
    return x


def _replay(record):
    if not isinstance(record, dict) or record.get("schema") != "aoi-rotor-replay/1":
        raise ValueError("expected aoi-rotor-replay/1")
    models = record.get("models")
    if not isinstance(models, list) or len(models) != len(_MODELS):
        raise ValueError("expected the three recorded objects")
    result = {}
    for model in models:
        if not isinstance(model, dict) or not isinstance(model.get("assumptions"), dict):
            raise ValueError("expected model assumptions")
        name = model["assumptions"].get("id")
        if name not in _MODELS or name in result:
            raise ValueError("invalid or duplicate rotation object")
        inertia = _finite(model["assumptions"].get("inertia_kg_m2"), positive=True)
        cases = model.get("cases")
        if not isinstance(cases, list) or len(cases) != len(_CASES):
            raise ValueError("expected four recorded drag cases")
        result[name] = {}
        for case in cases:
            if not isinstance(case, dict) or case.get("id") not in _CASES or case["id"] in result[name]:
                raise ValueError("invalid or duplicate drag case")
            drag = _finite(case.get("drag_b"), nonnegative=True)
            if (case["id"] == "ideal") != (drag == 0) or inertia != case.get("inertia_kg_m2"):
                raise ValueError("drag and inertia must match recorded premises")
            duration = _finite(case.get("duration_s"), positive=True)
            if duration > 300:
                raise ValueError("rotation observation duration exceeds 300 seconds")
            initial = _finite(case.get("energy0_j"), nonnegative=True)
            observations = case.get("rows")
            if not isinstance(observations, list) or not 2 <= len(observations) <= 2048:
                raise ValueError("rotation observation needs 2..2048 samples")
            rows = []
            for row in observations:
                if not isinstance(row, dict):
                    raise ValueError("rotation sample must be a mapping")
                item = {key: _finite(row.get(key), nonnegative=key not in ("angle_rad", "omega_rad_s"))
                        for key in _FIELDS}
                if rows and item["time_s"] <= rows[-1]["time_s"]:
                    raise ValueError("rotation observations must increase in time")
                rows.append(item)
            if rows[0]["time_s"] != 0 or rows[0]["angle_rad"] != 0 or rows[-1]["time_s"] != duration:
                raise ValueError("rotation endpoints must match the recorded interval")
            result[name][case["id"]] = {"inertia_kg_m2": inertia, "drag_b": drag,
                                        "duration_s": duration, "energy0_j": initial, "rows": rows}
    return result


# Static objects; only the native CSS transform moves. No bitmap or 3D engine.
_BALL = ('<svg data-rotor-ball viewBox="0 0 160 160" aria-hidden="true">'
         '<circle cx="80" cy="80" r="69" fill="#8795a1" stroke="#455563" stroke-width="4"/>'
         '<path d="M29 56C61 37 116 48 138 100" fill="none" stroke="#edf5ff" stroke-width="14"/>'
         '<circle cx="80" cy="80" r="6" fill="#455563"/></svg>')
_SPINNER = ('<svg data-rotor-spinner viewBox="0 0 160 160" aria-hidden="true" hidden>'
            '<g fill="#386b9b" stroke="#254463" stroke-width="4"><circle cx="80" cy="38" r="29"/>'
            '<circle cx="44" cy="102" r="29"/><circle cx="116" cy="102" r="29"/>'
            '<path d="M80 36 44 102 116 102Z"/></g>'
            '<g fill="#dce9f1" stroke="#254463" stroke-width="5"><circle cx="80" cy="38" r="15"/>'
            '<circle cx="44" cy="102" r="15"/><circle cx="116" cy="102" r="15"/>'
            '<circle cx="80" cy="80" r="20"/></g><path d="M80 60V80" stroke="#e68b34" stroke-width="5"/></svg>')

_GOLDEN = ('<svg data-rotor-golden viewBox="0 0 160 160" aria-hidden="true" hidden>'
           '<rect x="20" y="42.91796" width="120" height="74.16408" rx="2" fill="#f5ce69" stroke="#805719" stroke-width="3"/>'
           '<path d="M94.164 42.918v74.164M94.164 71.246H140M122.492 42.918v28.328" stroke="#805719" stroke-width="2"/>'
           '<circle cx="80" cy="80" r="4" fill="#805719"/></svg>')


def rotor_replay_html(*, record: dict, title: str = "Rotation studio", element_id: str = "rotor-replay",
                      words: dict[str, str] | None = None, design: bool = False,
                      show_title: bool = True) -> str:
    """Render verified record with local object art and sample navigation.

    Native Web Animations interpolates supplied signed angles. No simulation,
    network reads, timer loop, auto-play, or image transfer occurs here.
    """
    eid = _validate_part_scope(element_id, "element_id")
    data = _replay(record)
    if type(show_title) is not bool:
        raise ValueError("show_title must be bool")
    labels = _part_words(words, _WORDS, "rotation")
    say = _attr_labels(labels)
    workspace, end, head, stage, controls = _design_regions(design, controls="live")
    attrs = lambda key: design_label_attrs(labels[key]) if design else ""
    options = lambda keys: "".join(f'<option value="{key}">{say[key]}</option>' for key in keys)
    css = (
        f"#{eid}{{font-family:{UI_FONT};display:grid;gap:12px;max-width:100%;min-width:0}}"
        f"#{eid} [hidden]{{display:none!important}}"
        f"#{eid} [data-ui-design-workspace]{{display:contents}}"
        f"#{eid} header:empty,#{eid} [data-rotor-status]:empty{{display:none}}"
        f"#{eid} .rotor-stage{{display:grid;place-items:center;min-width:0;gap:10px;padding:12px;"
        "border:1px solid var(--ui-border,#8888);border-radius:12px}"
        f"#{eid} .rotor-circle{{width:min(100%,220px);aspect-ratio:1;display:grid;place-items:center;"
        "overflow:hidden;border-radius:50%;background:var(--ui-panel,#8881)}"
        f"#{eid} [data-rotor-art]{{display:grid;place-items:center;width:70%;aspect-ratio:1;"
        "transform-origin:50% 50%;font-size:clamp(24px,8vw,52px);text-align:center;overflow-wrap:anywhere}"
        f"#{eid} svg,#{eid} img{{display:block;width:100%;height:100%;object-fit:contain}}"
        f"#{eid} .rotor-controls{{display:flex;flex-wrap:wrap;gap:var(--ui-game-control-gap,8px);align-items:end;min-width:0}}"
        f"#{eid} .rotor-controls button{{padding:var(--ui-game-control-padding,.45rem) .8rem}}"
        f"#{eid} .rotor-controls .ui-operation-bar:not(:popover-open){{display:flex;flex-wrap:wrap;gap:var(--ui-game-control-gap,8px)}}"
        f"#{eid} .rotor-controls details{{flex:1 1 100%;min-width:0}}"
        f"#{eid} .rotor-controls details>div{{display:flex;gap:8px;flex-wrap:wrap;padding-block:8px}}"
        f"#{eid} .rotor-stage p{{margin:0}}"
        f"#{eid} label{{display:grid;gap:4px;min-width:0;max-width:100%}}"
        f"#{eid} :is(input,select,button):not(.ui-operation-bar:popover-open *){{min-height:44px;max-width:100%;min-width:0}}"
        f"#{eid} dl{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,116px),1fr));"
        "gap:8px;width:100%;margin:0;min-width:0}"
        f"#{eid} dt{{font-size:.9em}}#{eid} dd{{margin:0;font-size:var(--ui-game-status-size,1rem);font-variant-numeric:tabular-nums;overflow-wrap:anywhere}}"
        f"#{eid} [data-rotor-step]{{width:min(100%,420px)}}"
        f"@media(max-width:520px){{#{eid} .rotor-controls{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}}"
        f"#{eid} .rotor-controls>label,#{eid} .rotor-controls>details,#{eid} .rotor-controls>.ui-operation-bar{{grid-column:1/-1}}"
        f"#{eid} .rotor-controls .ui-operation-bar:not(:popover-open){{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}}"
        f"#{eid} .rotor-controls button,#{eid} .rotor-controls select{{width:100%}}"
        f"#{eid} .rotor-controls .ui-operation-bar:popover-open button{{width:auto}}"
        f"#{eid} .rotor-circle{{width:min(100%,170px)}}}}"
    )
    from pswlib.sources import _js_take, css_source
    css = css_source("operation-bar.css") + css
    _refuse_style_end(css)
    safe_title = _attr_text(title)
    payload = script_json({"data": data, "words": labels}, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    rows = (("inertia", "kg m²"), ("drag_b", "kg m²/s"), ("time", "s"), ("angle", "rad"),
            ("omega", "rad/s"), ("energy", "J"), ("loss", "J"), ("power", "W"))
    readings = "".join(f'<div><dt>{say[key]} ({unit})</dt><dd data-rotor-value="{key}"></dd></div>'
                       for key, unit in rows)
    control_html = (
        f'<div class="rotor-controls" aria-label="{say["controls"]}"{controls}>'
        f'<label>{say["shape"]}<select class="ui-input" data-rotor-shape>{options(_SHAPES)}</select></label>'
        f'<label>{say["drag"]}<select class="ui-input" data-rotor-drag>{options(_CASES)}</select></label>'
        + operation_bar_html(
            f'<button type="button" class="ui-button" data-rotor-play aria-pressed="false" {attrs("play")}>{say["play"]}</button>'
            f'<button type="button" class="ui-button" data-rotor-restart {attrs("restart")}>{say["restart"]}</button>',
            label=labels["controls"])
        + f'<details data-rotor-appearance><summary>{say["appearance"]}</summary><div>'
        f'<label>{say["text"]}<input class="ui-input" data-rotor-custom type="text" maxlength="32" value="★"></label>'
        f'<label>{say["image"]}<input data-rotor-file type="file" accept="image/png,image/jpeg,image/webp"></label>'
        "</div></details></div>")
    stage_html = (
        f'<div class="rotor-stage"{stage}><div class="rotor-circle"><div data-rotor-art>'
        + _BALL + _SPINNER + _GOLDEN + '<span data-rotor-text hidden>★</span><img data-rotor-image alt="" hidden>'
        '</div></div>'
        f'<label>{say["scrub"]}<input type="range" data-rotor-step min="0" max="0" value="0"></label>'
        f'<p data-rotor-golden-note hidden>{say["golden_note"]}</p><dl>{readings}</dl><p>{say["note"]}</p><p role="status" data-rotor-status></p></div>')
    return (
        f'<style>{css}</style><section id="{eid}" aria-label="{safe_title}">'
        f'<script type="application/json" data-rotor-record>{payload}</script>'
        + workspace + f'<header{head}>' + (f'<strong>{safe_title}</strong>' if show_title else "") + "</header>"
        + control_html + stage_html + end + "</section>"
        + classic_script(_SCRIPT.replace("__OPERATION_BAR__", _js_take("ui.js", "once") + _js_take("ui.js", "bindOperationBar")).replace("__ELEMENT_ID__", json.dumps(eid)))
    )


_SCRIPT = r"""
(() => {
  __OPERATION_BAR__
  const root = document.getElementById(__ELEMENT_ID__);
  if (!root) return;
  const $ = key => root.querySelector("[data-rotor-" + key + "]");
  const {data, words} = JSON.parse($("record").textContent);
  const art = $("art"), shape = $("shape"), drag = $("drag");
  const slider = $("step"), play = $("play"), restart = $("restart");
  const floatControls = bindOperationBar(play.closest?.("[data-ui-operation-bar]"));
  const custom = $("custom"), file = $("file"), image = $("image"), status = $("status");
  let animation = null, record, imageUrl = "", imageRevision = 0;
  const showText = () => {
    // SVG has no HTMLElement.hidden property; set the actual attribute.
    $("ball").toggleAttribute("hidden", shape.value !== "ball");
    $("spinner").toggleAttribute("hidden", shape.value !== "spinner");
    $("golden").toggleAttribute("hidden", shape.value !== "golden");
    $("golden-note").hidden = shape.value !== "golden";
    $("text").hidden = shape.value !== "custom" || Boolean(imageUrl);
    image.hidden = shape.value !== "custom" || !imageUrl;
    $("text").textContent = custom.value || "★";
  };
  const value = (key, number) => {
    root.querySelector('[data-rotor-value="' + key + '"]').textContent = Number(number.toPrecision(7)).toString();
  };
  const read = index => {
    slider.value = String(index);
    const row = record.rows[index];
    for (const [key, number] of Object.entries({inertia:record.inertia_kg_m2, drag_b:record.drag_b,
      time:row.time_s, angle:row.angle_rad, omega:row.omega_rad_s, energy:row.kinetic_energy_j,
      loss:row.energy_lost_j, power:row.loss_power_w})) value(key, number);
    root.dataset.rotorSample = String(index);
    art.style.transform = "rotate(" + row.angle_rad + "rad)";
  };
  const showPlaying = playing => { play.setAttribute("aria-pressed", String(playing)); floatControls(playing); };
  const timeIndex = ms => {
    let index = 0;
    for (const [i, row] of record.rows.entries()) {
      if (row.time_s * 1000 <= ms + 1e-6) index = i; else break;
    }
    return index;
  };
  const stop = () => {
    if (animation) {
      animation.pause();
      const index = timeIndex(Number(animation.currentTime) || 0);
      animation.currentTime = record.rows[index].time_s * 1000;
      read(index);
    }
    showPlaying(false);
  };
  const select = () => {
    animation?.cancel();
    animation = null;
    record = data[shape.value === "golden" ? "custom" : shape.value][drag.value];
    slider.max = String(record.rows.length - 1);
    showText(); read(0); showPlaying(false); status.textContent = "";
    if (typeof art.animate !== "function") {
      play.disabled = true; status.textContent = words.unsupported; return;
    }
    // The provider supplies all angular keyframes; the native clock replays
    // the finite observation only. Never infer new physical values in JS.
    try {
      animation = art.animate(record.rows.map(row => ({
        offset: row.time_s / record.duration_s, transform: "rotate(" + row.angle_rad + "rad)"
      })), {duration: record.duration_s * 1000, fill:"both", easing:"linear", iterations:1});
      animation.pause(); animation.currentTime = 0; play.disabled = false;
      const active = animation;
      animation.onfinish = () => {
        if (active === animation) { read(record.rows.length - 1); showPlaying(false); }
      };
    } catch {
      animation?.cancel(); animation = null; play.disabled = true; status.textContent = words.unsupported;
    }
  };
  shape.addEventListener("change", () => { imageRevision++; select(); });
  drag.addEventListener("change", select);
  slider.addEventListener("input", () => {
    animation?.pause(); showPlaying(false);
    const index = Number(slider.value);
    if (animation) animation.currentTime = record.rows[index].time_s * 1000;
    read(index);
  });
  play.addEventListener("click", () => {
    if (!animation) return;
    if (animation.playState === "running") { stop(); return; }
    if (animation.playState === "finished" || Number(animation.currentTime) >= record.duration_s * 1000) {
      animation.currentTime = 0; read(0);
    }
    animation.play(); showPlaying(true);
  });
  restart.addEventListener("click", select);
  custom.addEventListener("input", () => {
    imageRevision++;
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = ""; image.removeAttribute("src"); file.value = ""; status.textContent = "";
    if (shape.value !== "custom") { shape.value = "custom"; select(); } else showText();
  });
  file.addEventListener("change", async () => {
    const picked = file.files?.[0], revision = ++imageRevision;
    if (!picked) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(picked.type) || picked.size > 2 * 1024 * 1024) {
      status.textContent = words.invalid; return;
    }
    const url = URL.createObjectURL(picked);
    const probe = new Image(); probe.src = url;
    try {
      await probe.decode();
      if (!probe.naturalWidth || !probe.naturalHeight ||
          probe.naturalWidth * probe.naturalHeight > 16000000) throw Error();
      if (revision !== imageRevision) { URL.revokeObjectURL(url); return; }
    } catch {
      URL.revokeObjectURL(url); if (revision === imageRevision) status.textContent = words.invalid; return;
    }
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = url; image.src = url; shape.value = "custom"; select();
  });
  document.addEventListener("ui-view-loading", stop);
  // Warm joined views can switch directly to ready, parking the old DOM.
  // Only pause a departing player; keep its local appearance and sample.
  document.addEventListener("ui-chrome-view", () => {
    if (animation?.playState === "running" &&
        (!root.isConnected || root.closest("[data-ui-view]")?.hidden)) stop();
  });
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  window.addEventListener("pagehide", event => {
    stop(); if (!event.persisted && imageUrl) URL.revokeObjectURL(imageUrl);
  });
  select();
})();
"""
