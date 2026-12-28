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

from pswlib.shared import _PART_HEX6 as _HEX6
from pswlib.shared import _PART_HEX6, script_json
from pswlib.assets import asset_text
from html import escape

_HEX8 = re.compile(r"^#[0-9a-fA-F]{8}$")
__all__ = ["normalize_object_parts", "object_part_color_controls_html", "object_part_colors_parts_json",
           "object_part_color_controls_css", "object_part_colors_client_js", "object_part_colors_bind_call",
           "pixel_grid_parts", "pixel_grid_with_part_colors", "snapshot_grid_slot_colors", "normalize_grid_slot_color",
           "merge_grid_slot_color", "apply_grid_slot_color", "reset_grid_slot", "reset_all_grid_slots"]   # the picker is pysaiyanweboo's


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
    sc = _validate_part_scope(scope)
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
    if not isinstance(hex6, str) or not _HEX6.fullmatch(hex6):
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


# 🎨 #710: the picker and its checks, moved from pysaiyanweboo.py.
# 🎨 Part colors: an object whose edit data already splits named parts (an SVG's ids, 🫧's CSS properties, a pixel grid's palette
# slots) is recolored part by part on one picker, and put back to its defaults; only what differs from a default is kept. The
# consumers' data and the pixel-grid helpers are pswlib.object_part_colors; the picker is here, so the chrome's ⚙️ (🫧) has it.
_OBJECT_PART_PAINT = frozenset({"fill", "stroke"})

_OBJECT_PART_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")   # a palette slot's id is its number

_OBJECT_TARGET_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,127}$")

_OBJECT_PART_SCOPE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")

def normalize_object_parts(parts: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    """Validate and normalize part definitions. ``targets`` (element ids) and ``paint`` (``fill`` or ``stroke``) go together; a
    part with neither is painted by the consumer (the binder's ``paint``)."""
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
        if not isinstance(pid, str) or not _OBJECT_PART_ID.match(pid) or pid in seen:
            raise ValueError(f"invalid or duplicate part id {pid!r}")
        seen.add(pid)
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"part {pid!r} needs a non-empty label")
        if not targets and paint is None:   # painted by the consumer (binder's paint=): CSS properties, a palette slot
            norm_targets: tuple[str, ...] = ()
        else:
            if not isinstance(targets, (list, tuple)) or not targets:
                raise TypeError(f"part {pid!r} needs a non-empty targets sequence")
            norm_targets = tuple(t for t in targets)
            for t in norm_targets:
                if not isinstance(t, str) or not _OBJECT_TARGET_ID.match(t):
                    raise ValueError(f"invalid target id {t!r} on part {pid!r}")
            if paint not in _OBJECT_PART_PAINT:
                raise ValueError(f"part {pid!r} paint must be fill or stroke, got {paint!r}")
        if not isinstance(default, str) or not _PART_HEX6.match(default):
            raise ValueError(f"part {pid!r} default must be #RRGGBB, got {default!r}")
        out.append({
            "id": pid,
            "label": label.strip(),
            "targets": norm_targets,
            "default": default.lower(),
            "paint": paint,
        })
    return tuple(out)

def _validate_part_scope(scope: str, name: str = "scope") -> str:
    """🪪 The one check for a scope or an element id (a letter, then up to 63 letters, digits, _ or -), shared by the part
    picker, pswlib's element_appearance, object_part_colors, etch_sketch_ui, pyramid_sort_wave and tetris_board (#602)."""
    if not isinstance(scope, str) or not _OBJECT_PART_SCOPE.fullmatch(scope):
        raise ValueError(f"{name} must match {_OBJECT_PART_SCOPE.pattern!r}, got {scope!r}")
    return scope

def object_part_color_controls_html(
    *,
    scope: str,
    parts: Sequence[Mapping[str, Any]],
    object_label: str = "オブジェクト",
    part_select_label: str = "部位",
    reset_part_label: str = "🧽 既定に戻す",
    reset_all_label: str = "🧽 すべて既定に",
    control_class: str = "ctrl-btn",
    initial_color: str | None = None,
    label: str | None = None,
    compact: bool = False,
) -> str:
    """Shared 🎨 picker row (ids ``{scope}-part``, ``-part-color``, ``-reset-part``, ``-reset-parts``): part select, color input,
    put the part back to its default, put every part back. ``bindObjectPartColors`` (``OBJECT_PART_COLORS_JS``) binds it.
    ``label`` names the row (by default "{object_label}の{part_select_label}の色"); a chrome passes a catalogue word, so 🌐 says it.
    ``compact`` shows icons only (🧽 one part, 🧽🧽 every part; the words stay their names and tooltips), for a narrow menu."""
    sc = _validate_part_scope(scope)
    normalized = normalize_object_parts(parts)
    first = initial_color if initial_color is not None else normalized[0]["default"]
    if not isinstance(first, str) or not _PART_HEX6.match(first):
        raise ValueError("initial_color must be #RRGGBB when provided")
    e = lambda text: escape(text, quote=True)
    options = "".join(f'<option value="{e(p["id"])}">{e(p["label"])}</option>' for p in normalized)
    named = label if label is not None else f"{object_label}の{part_select_label}の色"
    def reset(kind, said, icon):
        shown = f'aria-label="{e(said)}" title="{e(said)}">{icon}' if compact else f'>{e(said)}'
        return f'<button type="button" id="{sc}-{kind}" class="{e(control_class)}" {shown}</button>'
    words = "" if compact else e(part_select_label)
    return (f'<div class="object-part-colors" role="group" aria-label="{e(named)}" data-object-part-scope="{sc}">'
            f'<label>{words}<select id="{sc}-part" aria-label="{e(part_select_label)}">{options}</select></label>'
            f'<label>🎨<input type="color" id="{sc}-part-color" value="{first}" aria-label="{e(part_select_label + "の色")}"></label>'
            + reset("reset-part", reset_part_label.removeprefix("🧽 ") if compact else reset_part_label, "🧽")
            + reset("reset-parts", reset_all_label.removeprefix("🧽 ") if compact else reset_all_label, "🧽🧽") + '</div>')

# Browser helper ``bindObjectPartColors(scope, parts, options)``: bind the picker row of ``scope`` to its parts.
#
# ``options`` (all optional): ``root`` (where the row is, default ``document``; a row not yet on the page works too), ``paint``
# (``(part, hex)``, ``hex`` null for the default; by default the part's ``targets`` get its ``paint`` attribute), ``saved``
# (``{id: "#rrggbb"}`` to start from) and ``onChange`` (called with the changed colors, a fresh ``{id: "#rrggbb"}`` holding only
# the parts that differ from their default). Returns ``{sync, changed, set, load}`` (``load(colors)`` starts over from other kept
# colors, as a restored file or spell brings them, without onChange).
OBJECT_PART_COLORS_JS = asset_text("object-part-colors-js.js")

def object_part_colors_parts_json(parts: Sequence[Mapping[str, Any]]) -> str:
    """JSON for embed in module scripts (XSS-safe for <)."""
    normalized = normalize_object_parts(parts)
    payload = [
        {**p, "targets": list(p["targets"])} for p in normalized
    ]
    return script_json(payload, ensure_ascii=True)
