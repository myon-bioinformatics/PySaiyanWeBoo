"""Generic part-color controls for objects whose edit data already splits named parts.

Consumers declare parts (id, label, DOM targets, default color, paint property).
A shared picker selects a part, recolors it, and resets one part or all parts.
This does not auto-segment flat images.

Pixel-grid color indices are the same idea at the data layer: each palette slot is
a named part of the grid object. The workbench editor uses #ink as the part selector
and mutates ``grid.colors[i]`` without changing pixel indices; see
``grid_slot_*`` helpers below. DOM wiring for canvas grids stays in the pixel editor.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pswlib.html import tag

ObjectPartPaint = Literal["fill", "stroke"]
_PAINT = frozenset({"fill", "stroke"})
_PART_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_TARGET_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,127}$")
_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")
_HEX8 = re.compile(r"^#[0-9a-fA-F]{8}$")
_SCOPE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def normalize_object_parts(parts: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    """Validate and normalize part definitions for DOM-bound objects."""
    if not parts:
        raise ValueError("parts must be a non-empty sequence")
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for raw in parts:
        if not isinstance(raw, Mapping):
            raise TypeError("each part must be a mapping")
        pid = raw.get("id")
        label = raw.get("label")
        targets = raw.get("targets", raw.get("nodes"))
        default = raw.get("default", raw.get("default_color"))
        paint = raw.get("paint", raw.get("attribute"))
        if not isinstance(pid, str) or not _PART_ID.match(pid) or pid in seen:
            raise ValueError(f"invalid or duplicate part id {pid!r}")
        seen.add(pid)
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"part {pid!r} needs a non-empty label")
        if not isinstance(targets, (list, tuple)) or not targets:
            raise TypeError(f"part {pid!r} needs a non-empty targets sequence")
        norm_targets = tuple(t for t in targets)
        for t in norm_targets:
            if not isinstance(t, str) or not _TARGET_ID.match(t):
                raise ValueError(f"invalid target id {t!r} on part {pid!r}")
        if not isinstance(default, str) or not _HEX6.match(default):
            raise ValueError(f"part {pid!r} default must be #RRGGBB, got {default!r}")
        if paint not in _PAINT:
            raise ValueError(f"part {pid!r} paint must be fill or stroke, got {paint!r}")
        out.append({
            "id": pid,
            "label": label.strip(),
            "targets": norm_targets,
            "default": default.lower(),
            "paint": paint,
        })
    return tuple(out)


def _validate_scope(scope: str) -> str:
    if not isinstance(scope, str) or not _SCOPE.match(scope):
        raise ValueError(f"scope must match {_SCOPE.pattern!r}, got {scope!r}")
    return scope


def object_part_color_controls_html(
    *,
    scope: str,
    parts: Sequence[Mapping[str, Any]],
    object_label: str = "オブジェクト",
    part_select_label: str = "パーツ",
    reset_part_label: str = "パーツをリセット",
    reset_all_label: str = "すべてリセット",
    control_class: str = "ctrl-btn",
    initial_color: str | None = None,
) -> str:
    """Shared 🎨 picker row: part select, color input, reset one, reset all."""
    sc = _validate_scope(scope)
    normalized = normalize_object_parts(parts)
    first_default = initial_color if initial_color is not None else normalized[0]["default"]
    if not isinstance(first_default, str) or not _HEX6.match(first_default):
        raise ValueError("initial_color must be #RRGGBB when provided")
    return tag(
        "div",
        tag(
            "label",
            part_select_label,
            tag(
                "select",
                *[tag("option", p["label"], attrs={"value": p["id"]}) for p in normalized],
                attrs={"id": f"{sc}-part"},
            ),
        ),
        tag("label", "🎨", tag("input", attrs={"type": "color", "id": f"{sc}-part-color", "value": first_default})),
        tag("button", reset_part_label, attrs={"type": "button", "id": f"{sc}-reset-part", "class": control_class}),
        tag("button", reset_all_label, attrs={"type": "button", "id": f"{sc}-reset-parts", "class": control_class}),
        attrs={
            "class": "object-part-colors",
            "role": "group",
            "aria-label": f"{object_label}のパーツ色",
            "data-object-part-scope": sc,
        },
    )


def object_part_color_controls_css(*, host_selector: str) -> str:
    """Layout styles for ``object_part_color_controls_html`` under a host selector."""
    if not isinstance(host_selector, str) or not host_selector.strip():
        raise ValueError("host_selector must be a non-empty CSS selector")
    h = host_selector.strip()
    return f"""
    {h} .object-part-colors {{ display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap; justify-content: center; align-items: center; }}
    {h} .object-part-colors label {{ display: inline-flex; gap: 6px; align-items: center; font-size: 13px; min-height: 44px; }}
    {h} .object-part-colors input[type="color"] {{ width: 44px; height: 44px; padding: 0; border: 1px solid var(--ui-border); border-radius: 8px; cursor: pointer; }}
    """


def object_part_colors_client_js() -> str:
    """Browser helper: bind DOM part picker to SVG (or HTML) targets by element id."""
    return r"""
function bindObjectPartColors(scope, parts) {
  const partSel = document.getElementById(`${scope}-part`);
  const partColor = document.getElementById(`${scope}-part-color`);
  const partById = id => parts.find(p => p.id === id);
  const colorInputFrom = (el, paint) => {
    const raw = el.getAttribute(paint) || '#000000';
    return raw.startsWith('#') ? raw.slice(0, 7) : '#000000';
  };
  const sync = () => {
    const spec = partById(partSel.value);
    partColor.value = colorInputFrom(document.getElementById(spec.targets[0]), spec.paint);
  };
  const paint = hex => {
    const spec = partById(partSel.value);
    for (const id of spec.targets) document.getElementById(id).setAttribute(spec.paint, hex);
  };
  const resetPart = () => {
    const spec = partById(partSel.value);
    for (const id of spec.targets) document.getElementById(id).setAttribute(spec.paint, spec.default);
    sync();
  };
  const resetAll = () => {
    for (const spec of parts) {
      for (const id of spec.targets) document.getElementById(id).setAttribute(spec.paint, spec.default);
    }
    sync();
  };
  partSel.addEventListener('change', sync);
  partColor.addEventListener('input', () => paint(partColor.value));
  document.getElementById(`${scope}-reset-part`).addEventListener('click', resetPart);
  document.getElementById(`${scope}-reset-parts`).addEventListener('click', resetAll);
  sync();
}
"""


def object_part_colors_parts_json(parts: Sequence[Mapping[str, Any]]) -> str:
    """JSON for embed in module scripts (XSS-safe for <)."""
    normalized = normalize_object_parts(parts)
    payload = [
        {**p, "targets": list(p["targets"])} for p in normalized
    ]
    return json.dumps(payload, ensure_ascii=True).replace("<", "\\u003c")


def object_part_colors_bind_call(*, scope: str, parts: Sequence[Mapping[str, Any]]) -> str:
    """JavaScript statement that binds controls for one scoped object."""
    sc = _validate_scope(scope)
    return f"bindObjectPartColors({json.dumps(sc)}, {object_part_colors_parts_json(parts)});"


# --- Pixel grid: palette slots as object parts (data layer; canvas UI in workbench) ---

def snapshot_grid_slot_colors(colors: Sequence[str]) -> list[str]:
    """Capture baseline slot colors when a grid is opened or generated."""
    return [normalize_grid_slot_color(c) for c in colors]


def normalize_grid_slot_color(value: str) -> str:
    if not isinstance(value, str) or not _HEX8.match(value):
        raise ValueError("grid slot color must be #RRGGBBAA")
    return value.lower()


def merge_grid_slot_color(hex6: str, existing: str) -> str:
    """Apply a #RRGGBB picker value while preserving the slot's alpha byte."""
    if not _HEX6.match(hex6):
        raise ValueError("hex6 must be #RRGGBB")
    base = normalize_grid_slot_color(existing)
    return f"{hex6.lower()}{base[7:]}"


def apply_grid_slot_color(colors: Sequence[str], index: int, hex6: str) -> list[str]:
    """Recolor one palette index without changing pixel indices."""
    slots = list(colors)
    if not isinstance(index, int) or index < 0 or index >= len(slots):
        raise IndexError("slot index out of range")
    out = slots[:]
    out[index] = merge_grid_slot_color(hex6, slots[index])
    return out


def reset_grid_slot(colors: Sequence[str], baseline: Sequence[str], index: int) -> list[str]:
    if len(colors) != len(baseline):
        raise ValueError("colors and baseline length mismatch")
    if not isinstance(index, int) or index < 0 or index >= len(colors):
        raise IndexError("slot index out of range")
    out = list(colors)
    out[index] = normalize_grid_slot_color(baseline[index])
    return out


def reset_all_grid_slots(baseline: Sequence[str]) -> list[str]:
    return snapshot_grid_slot_colors(baseline)


def grid_slot_part_labels(colors: Sequence[str]) -> tuple[dict[str, str], ...]:
    """Describe each palette index as a part (for tests and documentation)."""
    return tuple(
        {"id": str(i), "label": f"色番号 {i}", "default": normalize_grid_slot_color(c)}
        for i, c in enumerate(colors)
    )