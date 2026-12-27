"""Ordered element appearance for tracks, layers, and similar split objects.

Each element has ``id``, optional ``label``, and one ``appearance`` record
(``color``, ``font``, ``size``, and the switches ``bold`` / ``italic``). Omitted fields inherit: an element's own
fields, else its parent's (🌐 the whole song or plan), else the defaults. ``bold`` / ``italic`` have no default: left
unset everywhere, the consumer's usual weight and an upright face stay. An original
(a TOON document) keeps only what someone set (``explicit_appearance``); what
is shown is ``resolve_appearance``. The browser twin is ``element-appearance.js``
(``pysaiyanweboo.js_source``). Voice, timing, and other domain fields stay
outside this module.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from ironlib.html_structure import tag, trusted_html

# 🐍 This module runs in Pyodide rooms beside ironlib.html_structure only (the Portfolio's 🎵 音楽工房 and 📝 Better than Word bundles), never
# with the 2 MB pysaiyanweboo.py, so it keeps its own copy of pysaiyanweboo's _PART_HEX6 / _validate_part_scope (#602's one check):
# the same patterns and messages, held equal by tests/test_element_appearance.py.
_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")
_SCOPE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def _validate_scope(scope: str, name: str = "scope") -> str:
    if not isinstance(scope, str) or not _SCOPE.fullmatch(scope):
        raise ValueError(f"{name} must match {_SCOPE.pattern!r}, got {scope!r}")
    return scope

DEFAULT_APPEARANCE: dict[str, Any] = {
    "color": "#000000",
    "font": "Meiryo",
    "size": 16.0,
}


TRACK_COLORS = (
    "#2563eb", "#16a34a", "#ea580c", "#9333ea", "#0891b2", "#ca8a04",
    "#db2777", "#4f46e5", "#059669", "#dc2626", "#7c3aed", "#0d9488",
    "#c026d3", "#65a30d", "#e11d48", "#0284c7",
)   # 🎨 a track's default colour by its place (the palette element-appearance.js is handed)
_FONT_NAME = re.compile(r"^[\w ,.\-]+$")


def default_appearance(index: int = 0, *, size: int = 14) -> dict[str, Any]:
    """The defaults an element in a row of tracks falls back to: the palette colour of its place, Meiryo, ``size`` px."""
    return {"color": TRACK_COLORS[index % len(TRACK_COLORS)], "font": DEFAULT_APPEARANCE["font"], "size": size}


def explicit_appearance(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    """The fields an original sets, checked: ``{}`` for none. A bad or unknown field is refused, not replaced; size is a
    whole number of px from 8 to 96."""
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValueError("appearance must be a mapping")
    fields = (*DEFAULT_APPEARANCE, "bold", "italic")
    unknown = set(raw) - set(fields)
    if unknown:
        raise ValueError(f"appearance takes {', '.join(fields)} (not {', '.join(sorted(unknown))})")
    out: dict[str, Any] = {}
    if "color" in raw:
        if not isinstance(raw["color"], str) or not _HEX6.fullmatch(raw["color"]):
            raise ValueError("appearance.color must be #RRGGBB")
        out["color"] = raw["color"].lower()
    if "font" in raw:
        if not isinstance(raw["font"], str) or not _FONT_NAME.fullmatch(raw["font"].strip()):
            raise ValueError("appearance.font must be a font name")
        out["font"] = raw["font"].strip()
    if "size" in raw:
        if type(raw["size"]) is not int or not 8 <= raw["size"] <= 96:
            raise ValueError("appearance.size must be an integer from 8 to 96 px")
        out["size"] = raw["size"]
    for switch in ("bold", "italic"):   # 𝐁 𝐼 true or false, kept only when set (false undoes a parent's true)
        if switch in raw:
            if type(raw[switch]) is not bool:
                raise ValueError(f"appearance.{switch} must be true or false")
            out[switch] = raw[switch]
    return out


def resolve_appearance(own: Mapping[str, Any] | None = None, parent: Mapping[str, Any] | None = None,
                       base: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """What an element shows: its own fields, else the parent's (🌐), else ``base`` (``default_appearance``, by default
    the first track's)."""
    return {**(default_appearance() if base is None else dict(base)), **explicit_appearance(parent), **explicit_appearance(own)}


def normalize_appearance(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    """Merge one appearance record with defaults."""
    out = dict(DEFAULT_APPEARANCE)
    if raw is None:
        return out
    if not isinstance(raw, Mapping):
        raise TypeError("appearance must be a mapping")
    if "color" in raw:
        color = raw["color"]
        if not isinstance(color, str) or not _HEX6.fullmatch(color):
            raise ValueError("appearance.color must be #RRGGBB")
        out["color"] = color.lower()
    if "font" in raw:
        font = raw["font"]
        if not isinstance(font, str) or not font.strip():
            raise ValueError("appearance.font must be a non-empty string")
        out["font"] = font.strip()
    if "size" in raw:
        size = raw["size"]
        if isinstance(size, bool) or not isinstance(size, (int, float)):
            raise TypeError("appearance.size must be a number")
        val = float(size)
        if not math.isfinite(val) or val <= 0:
            raise ValueError("appearance.size must be finite and > 0")
        out["size"] = val
    out |= explicit_appearance({k: raw[k] for k in ("bold", "italic") if k in raw})   # 𝐁 𝐼 only when set
    return out


def normalize_element(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Validate one track/layer element."""
    if not isinstance(raw, Mapping):
        raise TypeError("element must be a mapping")
    eid = raw.get("id")
    _validate_scope(eid, "element.id")
    label = raw.get("label")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError("element.label must be a non-empty string when provided")
    appearance = normalize_appearance(raw.get("appearance"))
    return {
        "id": eid,
        **({"label": label.strip()} if isinstance(label, str) else {}),
        "appearance": appearance,
    }


def normalize_elements(elements: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    if not elements:
        raise ValueError("elements must be a non-empty sequence")
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for raw in elements:
        item = normalize_element(raw)
        if item["id"] in seen:
            raise ValueError(f"duplicate element id {item['id']!r}")
        seen.add(item["id"])
        out.append(item)
    return tuple(out)


def apply_appearance(element: Mapping[str, Any], patch: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy of ``element`` with appearance fields updated."""
    base = normalize_element(element)
    merged = {**base["appearance"], **{k: v for k, v in patch.items() if k in (*DEFAULT_APPEARANCE, "bold", "italic")}}
    base["appearance"] = normalize_appearance(merged)
    return base


def reset_element_appearance(
    element: Mapping[str, Any],
    baseline: Mapping[str, Any],
) -> dict[str, Any]:
    base = normalize_element(element)
    base["appearance"] = normalize_appearance(baseline.get("appearance", baseline))
    return base


def reset_all_element_appearances(
    elements: Sequence[Mapping[str, Any]],
    baseline: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    by_id = {normalize_element(b)["id"]: normalize_element(b)["appearance"] for b in baseline}
    return [reset_element_appearance(e, {"appearance": by_id[normalize_element(e)["id"]]})
            for e in elements]


def appearance_from_studio_layer(layer: Mapping[str, Any]) -> dict[str, Any]:
    """Extract appearance from an image-studio layer (fill / text font + size)."""
    if not isinstance(layer, Mapping):
        raise TypeError("layer must be a mapping")
    patch: dict[str, Any] = {}
    fill = layer.get("fill")
    if isinstance(fill, str) and fill.startswith("#"):
        patch["color"] = fill[:7].lower()
    if layer.get("kind") == "text":
        studio_font = layer.get("font", "sans")
        patch["font"] = "mono" if studio_font == "mono" else "Meiryo"
        if "fontSize" in layer:
            patch["size"] = layer["fontSize"]
    return normalize_appearance(patch if patch else None)


def apply_appearance_to_studio_layer(layer: dict[str, Any], appearance: Mapping[str, Any]) -> None:
    """Write appearance onto a mutable studio layer dict."""
    app = normalize_appearance(appearance)
    layer["fill"] = app["color"].upper()
    if layer.get("kind") == "text":
        layer["fontSize"] = app["size"]
        layer["font"] = "mono" if app["font"].lower() == "mono" else "sans"


def studio_inspector_html(
    *,
    scope: str,
    appearance_html: str = "",
    intermediate_html: str = "",
    label: str = "表示設定・中間データ",
) -> str:
    """A closed native disclosure for reviewed, already-rendered studio controls.

    The caller owns the record and the intermediate projections. This helper
    never parses input, serializes a format, or changes the current preview.
    """
    sc = _validate_scope(scope)
    if not isinstance(label, str) or not label.strip():
        raise ValueError("inspector label must be non-empty")
    if not appearance_html and not intermediate_html:
        raise ValueError("inspector must have controls")
    return tag(
        "details",
        tag("summary", "⋯ ", label),
        trusted_html(appearance_html),
        trusted_html(intermediate_html),
        attrs={"data-studio-inspector": sc},
    )


def element_appearance_controls_html(
    *,
    scope: str,
    object_label: str = "要素",
    linked_selection: bool = False,
    elements: Sequence[Mapping[str, Any]] | None = None,
    font_options: Sequence[tuple[str, str]] = (("Meiryo", "Meiryo"), ("mono", "等幅")),
    reset_all: bool = True,
) -> str:
    """Shared appearance row: color, font, size, reset one / all."""
    sc = _validate_scope(scope)
    children: list[str] = []
    if not linked_selection:
        if not elements:
            raise ValueError("elements required when linked_selection is false")
        normalized = normalize_elements(elements)
        children.append(tag(
            "label",
            object_label,
            tag(
                "select",
                *[tag("option", e.get("label", e["id"]), attrs={"value": e["id"]}) for e in normalized],
                attrs={"id": f"{sc}-element"},
            ),
        ))
    children.extend((
        tag("label", "色", tag("input", attrs={"type": "color", "id": f"{sc}-appearance-color", "value": DEFAULT_APPEARANCE["color"]})),
        tag(
            "label",
            "フォント",
            tag(
                "select",
                *[tag("option", label, attrs={"value": value}) for value, label in font_options],
                attrs={"id": f"{sc}-appearance-font"},
            ),
            attrs={"data-appearance-font-row": "true"},
        ),
        tag(
            "label",
            "サイズ px",
            tag("input", attrs={"type": "number", "id": f"{sc}-appearance-size", "min": "1", "max": "512", "step": "1",
                                "value": str(int(DEFAULT_APPEARANCE["size"]))}),
            attrs={"data-appearance-size-row": "true"},
        ),
        tag("button", "見た目をリセット", attrs={"type": "button", "id": f"{sc}-reset-appearance", "class": "ctrl-btn"}),
    ))
    if reset_all:
        children.append(tag("button", "すべてリセット", attrs={"type": "button", "id": f"{sc}-reset-appearances", "class": "ctrl-btn"}))
    return tag(
        "div",
        *children,
        attrs={
            "class": "object-element-appearance",
            "role": "group",
            "aria-label": f"{object_label}の見た目",
            "data-object-appearance-scope": sc,
        },
    )


def element_appearance_controls_css(*, host_selector: str) -> str:
    if not isinstance(host_selector, str) or not host_selector.strip():
        raise ValueError("host_selector must be a non-empty CSS selector")
    h = host_selector.strip()
    return f"""
    {h} .object-element-appearance {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 8px 0; }}
    {h} .object-element-appearance label {{ display: inline-flex; gap: 8px; align-items: center; font-size: 13px; min-height: 48px; }}
    {h} .object-element-appearance input[type="color"] {{ box-sizing: border-box; width: 48px; height: 48px; padding: 0; border: 1px solid var(--ui-border); border-radius: 8px; }}
    """


def element_appearance_client_js() -> str:
    return r"""
function bindObjectElementAppearance(scope, hooks) {
  const root = document.querySelector(`[data-object-appearance-scope="${scope}"]`);
  const elementSel = document.getElementById(`${scope}-element`);
  const colorEl = document.getElementById(`${scope}-appearance-color`);
  const fontEl = document.getElementById(`${scope}-appearance-font`);
  const sizeEl = document.getElementById(`${scope}-appearance-size`);
  const fontRow = fontEl?.closest("[data-appearance-font-row]");
  const sizeRow = sizeEl?.closest("[data-appearance-size-row]");
  const defaults = hooks.defaults || { color: "#000000", font: "Meiryo", size: 16 };
  const merge = (base, patch) => ({ ...defaults, ...base, ...patch });
  const selectedId = () => (hooks.selectedId ? hooks.selectedId() : elementSel?.value);
  const target = () => {
    const id = selectedId();
    return id && hooks.elementById ? hooks.elementById(id) : null;
  };
  const sync = () => {
    const el = target();
    if (root) root.hidden = hooks.hideWhenEmpty !== false && !el;
    if (!el) return;
    const app = merge({}, hooks.read(el));
    colorEl.value = app.color.slice(0, 7);
    if (fontRow) fontRow.hidden = !hooks.showFont(el);
    if (sizeRow) sizeRow.hidden = !hooks.showSize(el);
    if (fontEl && hooks.showFont(el)) fontEl.value = app.font;
    if (sizeEl && hooks.showSize(el)) sizeEl.value = app.size;
  };
  const applyPatch = patch => {
    const el = target();
    if (!el) return;
    hooks.apply(el, patch);
    sync();
  };
  const resetOne = () => {
    const el = target();
    if (!el || !hooks.resetOne) return;
    hooks.resetOne(el);
    sync();
  };
  const resetAll = () => {
    if (hooks.resetAll) hooks.resetAll();
    sync();
  };
  elementSel?.addEventListener("change", sync);
  colorEl.addEventListener(hooks.colorCommit ? "change" : "input", () => applyPatch({ color: colorEl.value }));
  fontEl?.addEventListener("change", () => applyPatch({ font: fontEl.value }));
  sizeEl?.addEventListener("change", () => applyPatch({ size: Number(sizeEl.value) }));
  document.getElementById(`${scope}-reset-appearance`)?.addEventListener("click", resetOne);
  document.getElementById(`${scope}-reset-appearances`)?.addEventListener("click", resetAll);
  hooks.onSync = sync;
  if (hooks.onReady) hooks.onReady(sync);
  sync();
}
"""


def element_appearance_defaults_json() -> str:
    return json.dumps(DEFAULT_APPEARANCE, ensure_ascii=True).replace("<", "\\u003c")


def studio_layer_appearance_hooks_js(*, scope: str) -> str:
    """Workbench image-studio layer hooks for ``bindObjectElementAppearance``."""
    sc = _validate_scope(scope)
    return f"""
let syncLayerAppearance = () => {{}};
const appearanceDefaults = {element_appearance_defaults_json()};
// Keyed by the current layer object, not IDs that can recur across slides and decks.
const layerAppearanceBaseline = new WeakMap();
function readStudioLayerAppearance(layer) {{
  const app = {{ ...appearanceDefaults }};
  if (layer.fill?.startsWith?.("#")) app.color = layer.fill.slice(0, 7).toLowerCase();
  if (layer.kind === "text") {{
    app.font = layer.font === "mono" ? "mono" : "Meiryo";
    app.size = layer.fontSize;
  }}
  return app;
}}
function applyStudioLayerAppearance(layer, patch) {{
  // Keep the picker fallback out of the document. Snapshot only fields actually changed.
  let baseline = layerAppearanceBaseline.get(layer);
  if (!baseline) layerAppearanceBaseline.set(layer, baseline = new Map());
  const set = (key, value) => {{
    if (layer[key] === value) return false;
    if (!baseline.has(key)) baseline.set(key, {{has: Object.hasOwn(layer, key), value: layer[key]}});
    layer[key] = value;
    return true;
  }};
  if (Object.hasOwn(patch, "color")) set("fill", patch.color.toUpperCase());
  if (layer.kind === "text") {{
    const font = Object.hasOwn(patch, "font") && set("font", patch.font === "mono" ? "mono" : "sans");
    const size = Object.hasOwn(patch, "size") && set("fontSize", patch.size);
    if (font || size) fit(layer);
  }}
}}
function resetStudioLayerAppearance(layer) {{
  const baseline = layerAppearanceBaseline.get(layer);
  if (!baseline) return;
  let reflow = false;
  for (const [key, {{has, value}}] of baseline) {{
    if (layer[key] === value && Object.hasOwn(layer, key) === has) continue;
    if (has) layer[key] = value;
    else delete layer[key];
    reflow ||= key === "font" || key === "fontSize";
  }}
  if (reflow) fit(layer);
}}
bindObjectElementAppearance({json.dumps(sc)}, {{
  defaults: appearanceDefaults,
  hideWhenEmpty: true,
  selectedId: () => picked()?.id,
  elementById: id => slide().layers.find(l => l.id === id),
  read: readStudioLayerAppearance,
  showFont: l => l.kind === "text",
  showSize: l => l.kind === "text",
  apply: (layer, patch) => run(() => change(() => applyStudioLayerAppearance(layer, patch))),
  resetOne: layer => run(() => change(() => resetStudioLayerAppearance(layer))),
  resetAll: () => run(() => change(() => slide().layers.forEach(resetStudioLayerAppearance))),
  onReady: fn => {{ syncLayerAppearance = fn; }},
}});
"""