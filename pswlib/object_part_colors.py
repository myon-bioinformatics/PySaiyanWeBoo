"""Generic 🎨 part colors for objects whose edit data already splits named parts.

Consumers declare parts (id, label, default color and, for DOM objects, the
targets and the attribute to paint). One shared picker selects a part, recolors
it, and puts one part or all parts back to their defaults. Only the parts that
differ from their default are kept (``changed``: ``{id: "#rrggbb"}``), the way
a TOON appearance keeps only what was set. This does not auto-segment flat images.

Three consumers use the same picker: the sensory round face (SVG ids), the
header's 🫧 round face (``round_face_parts``, the same parts as the sensory face: CSS custom properties) and a pixel
grid (``pixel_grid_parts``: each palette slot is a part, named by the grid's own
``parts`` list). A consumer that is not painted through DOM attributes passes
``paint`` to the binder; one that keeps the changed colors passes ``saved`` and
``onChange``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from pysaiyanweboo import (
    OBJECT_PART_COLORS_JS,
    normalize_object_parts,
    object_part_color_controls_html,
    object_part_colors_parts_json,
)

_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")
_HEX8 = re.compile(r"^#[0-9a-fA-F]{8}$")
_SCOPE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
__all__ = ["normalize_object_parts", "object_part_color_controls_html", "object_part_colors_parts_json",
           "object_part_color_controls_css", "object_part_colors_client_js", "object_part_colors_bind_call",
           "pixel_grid_parts", "pixel_grid_with_part_colors", "snapshot_grid_slot_colors", "normalize_grid_slot_color",
           "merge_grid_slot_color", "apply_grid_slot_color", "reset_grid_slot", "reset_all_grid_slots"]   # the picker is pysaiyanweboo's


def _validate_scope(scope: str) -> str:
    if not isinstance(scope, str) or not _SCOPE.match(scope):
        raise ValueError(f"scope must match {_SCOPE.pattern!r}, got {scope!r}")
    return scope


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
    """The browser helper ``bindObjectPartColors`` (``pysaiyanweboo.OBJECT_PART_COLORS_JS``) for a page script of its own."""
    return OBJECT_PART_COLORS_JS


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


def pixel_grid_parts(grid: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    """🎨 The parts of an ``ironmate-pixel-grid/1`` grid: one a palette slot that shows (alpha above 0), named by the grid's own
    ``parts`` (a list beside ``colors``, one name a slot; a slot with no name is called by its number), its default the slot's
    color. Painted by the consumer (no DOM targets): recoloring a part changes ``colors[i]`` and never a pixel."""
    colors = grid.get("colors") if isinstance(grid, Mapping) else None
    if not isinstance(colors, (list, tuple)) or not colors:
        raise ValueError("a pixel grid needs its colors")
    names = grid.get("parts", ())
    if names and (not isinstance(names, (list, tuple)) or len(names) != len(colors)
                  or not all(n is None or isinstance(n, str) for n in names)):
        raise ValueError("a pixel grid's parts name each color slot (a list as long as colors)")
    out = []
    for index, color in enumerate(colors):
        color = normalize_grid_slot_color(color)
        if color.endswith("00"):
            continue
        name = names[index].strip() if names and isinstance(names[index], str) and names[index].strip() else f"色 {index}"
        out.append({"id": str(index), "label": name, "default": color[:7]})
    return normalize_object_parts(out)


def pixel_grid_with_part_colors(grid: Mapping[str, Any], changed: Mapping[str, str]) -> dict[str, Any]:
    """The grid with the changed parts' colors (``{slot: "#rrggbb"}``, as the picker keeps them) in its palette, each slot's
    alpha kept and marked ``resampling: "edited"``; with nothing changed, the grid as it is."""
    parts = {p["id"]: p for p in pixel_grid_parts(grid)}
    out = json.loads(json.dumps(grid))
    if not changed:
        return out
    for key, hex6 in changed.items():
        if key not in parts:
            raise ValueError(f"{key!r} is not a part of this grid")
        out["colors"] = apply_grid_slot_color(out["colors"], int(key), hex6)
    out["resampling"] = "edited"
    return out
