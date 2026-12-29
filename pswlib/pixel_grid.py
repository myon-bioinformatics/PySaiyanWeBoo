"""Pixel grid (dot art): the grid of Ironmate's browser tools, the procedural generator and the photo-to-grid converter, split out of pysaiyanweboo.py (Phase 3 of #711).

``pixel_grid_*`` checks, resizes and describes a ``ironmate-pixel-grid/1`` grid, ``pixel_grid_render`` makes one from a mask,
palette and effect, ``photo_grid_convert`` turns an image into one, and ``base64_length`` / ``base64_bytes_for_chars`` count Base64
characters. ``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.pixel_grid``. The shared helpers stay in
pysaiyanweboo and the studio's in ``pswlib.studio``; ``pixel-grid.js`` keeps the schema as a placeholder until it is read, then
``pysaiyanweboo`` writes ``PIXEL_GRID_SCHEMA`` in, so importing pysaiyanweboo alone does not need this module.
"""
from __future__ import annotations

import base64
import binascii
import io
import math
import re
import struct
import zlib
from collections import Counter
from typing import Any


# 🟦 Pixel grid (dot art): what Ironmate's browser tools do with a grid (its IronmateTools: check, resize, the PNG's header; its SVG in Python is DRAgoWing's ``pixel_grid_svg``,
# Base64 length), with Python first. A grid is ``{"schema": "ironmate-pixel-grid/1", "width", "height", "colors": ["#RRGGBBAA", ...],
# "pixels": [[colour number, ...], ...]}`` plus whatever else it carries (``mask``, ``palette``, ``effect``, ``resampling``, and
# ``parts``: a name for each colour slot, the parts 🎨 recolors, ``pswlib.object_part_colors.pixel_grid_parts``); a side is
# 1 to 256 cells. The refusals are the page's text (Japanese), as ``StudioError``. ``js/pixel-grid.js`` is the same functions for a
# page (pixelGridValidate, pixelGridResize, pixelGridSvg, pixelGridHeader, base64Length, crc32, pngChunk) and gives the same values.
PIXEL_GRID_SCHEMA = "ironmate-pixel-grid/1"


def pixel_grid_validate(grid: Any) -> dict[str, Any]:
    """A checked deep copy of a pixel grid (other keys kept; ``4.0`` cells become ``4``)."""
    from pswlib.studio import _js_int, _stu_need, studio_clone   # 🖌️ #717: the studio lives in pswlib/studio.py
    g = studio_clone(grid) if isinstance(grid, dict) else None
    _stu_need(g is not None and g.get("schema") == PIXEL_GRID_SCHEMA and all(_js_int(g.get(k)) and 1 <= g[k] <= 256 for k in ("width", "height")),
              "グリッドは1〜256セル／辺です。")
    colors, pixels = g.get("colors"), g.get("pixels")
    _stu_need(isinstance(colors, list) and 1 <= len(colors) <= 65536 and all(isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{8}", c) for c in colors),
              "色表は#RRGGBBAAで指定してください。")
    _stu_need(isinstance(pixels, list) and len(pixels) == g["height"] and all(
        isinstance(row, list) and len(row) == g["width"] and all(_js_int(i) and 0 <= i < len(colors) for i in row) for row in pixels),
        "色番号または行列の寸法が不正です。")
    _stu_need("parts" not in g or (isinstance(g["parts"], list) and len(g["parts"]) == len(colors)
                                   and all(n is None or isinstance(n, str) and len(n) <= 64 for n in g["parts"])),
              "部位の名前（parts）は色表と同じ数だけ並べてください。")
    return g


def pixel_grid_resize(grid: Any, width: Any, height: Any) -> dict[str, Any]:
    """The grid at ``width`` x ``height`` cells by nearest neighbour (each new cell takes the old cell under its centre), marked
    ``resampling: "nearest"``. A whole-number enlargement loses nothing; a reduction does."""
    from pswlib.studio import _js_int, _stu_need   # 🖌️ #717: the studio lives in pswlib/studio.py
    g = pixel_grid_validate(grid)
    _stu_need(all(_js_int(n) and 1 <= n <= 256 for n in (width, height)), "幅・高さは1〜256の整数です。")
    width, height = int(width), int(height)
    rows = [g["pixels"][min(g["height"] - 1, math.floor((y + 0.5) * g["height"] / height))] for y in range(height)]
    columns = [min(g["width"] - 1, math.floor((x + 0.5) * g["width"] / width)) for x in range(width)]
    g.update(width=width, height=height, pixels=[[row[x] for x in columns] for row in rows], resampling="nearest")
    return g


def pixel_grid_header(grid: Any) -> dict[str, Any]:
    """What a PNG of the grid says about it (its ``tEXt`` chunk ``ironmate``): the schema, size and colour table, and of ``mask``,
    ``palette``, ``effect`` and ``resampling`` those that are ``None`` or a short token (letters, digits, ``_ . / -``; 1 to 64). Never
    the pixels, free text or a key that is not listed."""
    g = pixel_grid_validate(grid)
    return {k: g[k] for k in ("schema", "width", "height", "colors", "mask", "palette", "effect", "resampling")
            if k in g and (k in ("schema", "width", "height", "colors") or g[k] is None or (isinstance(g[k], str) and re.fullmatch(r"[A-Za-z0-9_./-]{1,64}", g[k])))}


def _pixel_grid_rgba(g, scale, scanlines):
    table = [bytes.fromhex(c[1:]) for c in g["colors"]]
    prefix = b"\x00" if scanlines else b""
    return b"".join((prefix + b"".join(table[i] * scale for i in row)) * scale
                    for row in g["pixels"])


def pixel_grid_rgba(grid: Any, scale: Any = 1, *, scanlines: bool = False) -> bytes:
    """Expand palette indices to exact RGBA bytes; optionally prefix each row with PNG filter 0.

    Preserve hidden RGB under alpha zero. This is a data transform, not a PNG
    encoder or a renderer. The browser API has the existing UI's 1..16 scale bound.
    """
    from pswlib.studio import _js_int, _stu_need   # 🖌️ #717: the studio lives in pswlib/studio.py
    g = pixel_grid_validate(grid)
    _stu_need(_js_int(scale) and 1 <= scale <= 64, "倍率は1〜64です。")
    if type(scanlines) is not bool:
        raise ValueError("scanlines must be boolean")
    return _pixel_grid_rgba(g, int(scale), scanlines)


def pixel_grid_png(grid: Any, scale: Any = 1) -> bytes:
    """The grid as a PNG, each cell ``scale`` (1 to 64) pixels a side: 8-bit RGBA, no filter, the header (``pixel_grid_header``) as a
    ``tEXt`` chunk after IHDR, the way the page writes it. The same grid and scale always give the same bytes."""
    from pswlib.studio import _js_int, _stu_need, js_json, studio_png_encode   # 🖌️ #717: the studio lives in pswlib/studio.py
    g = pixel_grid_validate(grid)
    _stu_need(_js_int(scale) and 1 <= scale <= 64, "倍率は1〜64です。")
    scale = int(scale)
    rgba = _pixel_grid_rgba(g, scale, False)
    png = studio_png_encode(g["width"] * scale, g["height"] * scale, rgba)
    text = b"tEXt" + b"ironmate\x00" + js_json(pixel_grid_header(g)).encode("ascii")
    return png[:33] + struct.pack(">I", len(text) - 4) + text + struct.pack(">I", zlib.crc32(text)) + png[33:]


def base64_length(size: Any, data_uri: bool = False) -> int:
    """The characters ``size`` bytes take as standard Base64 with padding; with ``data_uri``, the 22 of ``data:image/png;base64,`` too."""
    from pswlib.studio import _js_int, _stu_need   # 🖌️ #717: the studio lives in pswlib/studio.py
    _stu_need(_js_int(size) and 0 <= size <= (2 ** 53 - 1) / 2, "ファイルサイズが大きすぎます。")
    return 4 * ((int(size) + 2) // 3) + (22 if data_uri else 0)


def base64_bytes_for_chars(chars: int, data_uri: bool = False) -> int:
    """Largest byte count whose standard padded Base64 fits in ``chars`` characters (transferred from Ironmate's size_estimate.py)."""
    if type(chars) is not int or chars < 0:
        raise ValueError("chars must be a nonnegative integer")
    return max(0, (chars - (22 if data_uri else 0)) // 4 * 3)


# 🎨 Procedural pixel-grid generator (transferred from Ironmate's pixel_grid.py): 5 masks x 10 palettes x 4 effects.
PIXEL_GRID_SIZES = (8, 16, 32, 64, 128)
PIXEL_GRID_EFFECTS = ("normal", "shadow", "highlight", "outline")
PIXEL_GRID_MASKS = ("triangle", "diamond", "cloud", "circle", "rock")
PIXEL_GRID_MASK_BOUNDS = {
    "triangle": (5, 256), "diamond": (9, 256), "cloud": (16, 256), "circle": (6, 256), "rock": (7, 256),
}
PIXEL_GRID_PALETTE_BASE = {
    "C01": ("#5BBD3E", "#418A2D"), "C02": ("#63B3FF", "#3F75CC"), "C03": ("#FF6A00", "#CC3D00"),
    "C04": ("#A84DFF", "#7520B8"), "C05": ("#FFFFFF", "#CFD8E6"), "C06": ("#E0C072", "#B08D45"),
    "C07": ("#9EA4AB", "#6D737B"), "C08": ("#A8693A", "#744423"), "C09": ("#FFD23F", "#C99A17"),
    "C10": ("#FF86C0", "#C9568F"),
}
PIXEL_GRID_PALETTE_LABELS = {
    "C01": "grass", "C02": "water", "C03": "lava", "C04": "poison", "C05": "snow",
    "C06": "sand", "C07": "stone", "C08": "wood", "C09": "gold", "C10": "blossom",
}
_PIXEL_GRID_EMOJI_RGB = {
    "🟥": (221, 46, 68), "🟧": (244, 144, 12), "🟨": (253, 203, 88), "🟩": (120, 177, 89),
    "🟦": (85, 172, 238), "🟪": (170, 142, 214), "🟫": (193, 105, 79), "⬛": (49, 55, 61), "⬜": (230, 231, 232),
}


def _pg_rgb(value: str) -> tuple[int, int, int]:
    return (int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16))


def _pg_hex(rgb: tuple[int, int, int]) -> str:
    return "#%02X%02X%02XFF" % rgb


def pixel_grid_derive_palette(main: str, shadow: str) -> tuple[str, str, str, str, str]:
    """Index palette ``(transparent, main, shadow, highlight, outline)`` from ``#RRGGBB`` main/shadow."""
    m, s = _pg_rgb(main), _pg_rgb(shadow)
    highlight = tuple((2 * (3 * c + 510) + 5) // 10 for c in m)
    outline = tuple((c + 1) // 2 for c in s)
    return ("#00000000", _pg_hex(m), _pg_hex(s), _pg_hex(highlight), _pg_hex(outline))


PIXEL_GRID_PALETTES = {pid: pixel_grid_derive_palette(*pair) for pid, pair in PIXEL_GRID_PALETTE_BASE.items()}


def _pg_fill(size: int, inside: Any) -> list[list[int]]:
    return [[1 if inside(x + 0.5, y + 0.5) else 0 for x in range(size)] for y in range(size)]


def _pg_center(grid: list[list[int]]) -> list[list[int]]:
    size = len(grid)
    rows = [y for y in range(size) if any(grid[y])]
    if not rows:
        return grid
    shift = (size - (rows[-1] - rows[0] + 1)) // 2 - rows[0]
    out = [[0] * size for _ in range(size)]
    for y in rows:
        out[y + shift] = grid[y]
    return out


def _pg_triangle(size: int, variant: int) -> list[list[int]] | None:
    if variant:
        return None
    span = size - 2
    grid = [[0] * size for _ in range(size)]
    for y in range((span + 1) // 2):
        width = (1 if span % 2 else 2) + 2 * y
        left = (size - width) // 2
        grid[y][left:left + width] = [1] * width
    return _pg_center(grid)


def _pg_diamond(size: int, variant: int) -> list[list[int]] | None:
    if variant >= 10:
        return None
    c, r = size / 2, (size - 2) / 2 - 0.05 * variant
    return _pg_fill(size, lambda x, y: abs(x - c) + abs(y - c) <= r + 1e-9)


def _pg_circle(size: int, variant: int) -> list[list[int]] | None:
    if variant >= 10:
        return None
    c, r = size / 2, (size - 2) / 2 - 0.05 * variant
    return _pg_fill(size, lambda x, y: (x - c) ** 2 + (y - c) ** 2 <= r * r)


def _pg_rock(size: int, variant: int) -> list[list[int]] | None:
    if variant >= 10:
        return None
    c, a = size / 2, (size - 2) / 2 - 0.05 * variant
    b = 0.7 * a
    return _pg_center(_pg_fill(size, lambda x, y: abs(y - c) <= 0.75 * b
                               and (abs(x - c) / a) ** 2.6 + (abs(y - c) / b) ** 2.6 <= 1))


def _pg_cloud(size: int, variant: int) -> list[list[int]] | None:
    a, b, d = variant % 5, variant // 5 % 4, variant // 20
    width, c, bottom = size - 2 - 0.1 * a, size / 2, size - 1.0
    side_y, center_y = bottom - 0.16 * width - 0.15 * b, bottom - 0.27 * width
    r, big, off = 0.16 * width, 0.2 * width - 0.15 * d, 0.34 * width

    def inside(x: float, y: float) -> bool:
        if y > bottom:
            return False
        if any((x - cx) ** 2 + (y - side_y) ** 2 <= r * r for cx in (c - off, c + off)):
            return True
        return (x - c) ** 2 + (y - center_y) ** 2 <= big * big or (abs(x - c) <= off and y >= side_y)

    grid = _pg_fill(size, inside)
    for x in range(size):
        ys = [y for y in range(size) if grid[y][x]]
        for y in range(ys[0], ys[-1] + 1) if ys else ():
            grid[y][x] = 1
    return _pg_center(grid)


_PG_BUILDERS = {"triangle": _pg_triangle, "diamond": _pg_diamond, "cloud": _pg_cloud, "circle": _pg_circle, "rock": _pg_rock}


def _pg_runs(cells: Any) -> list[tuple[int, int]]:
    out, start = [], None
    for i, v in enumerate(list(cells) + [0]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i - 1))
            start = None
    return out


def _pg_pieces(values: list[int]) -> list[list[int]]:
    out, start, direction = [], 0, 0
    for i in range(1, len(values)):
        step = (values[i] > values[i - 1]) - (values[i] < values[i - 1])
        if step and direction and step != direction:
            j = i - 1
            while j > start and values[j - 1] == values[j]:
                j -= 1
            out.append(values[start:i])
            start = j
        if step:
            direction = step
    out.append(values[start:])
    return out


def _pg_clean_piece(values: list[int]) -> bool:
    steps = [abs(b - a) for a, b in zip(values, values[1:])]
    for i, s in enumerate(steps):
        if s >= 2 and ((i and not steps[i - 1]) or (i + 1 < len(steps) and not steps[i + 1])):
            return False
    tokens, i = [], 0
    while i < len(steps):
        if steps[i]:
            tokens.append(("jump", steps[i]))
            i += 1
            continue
        j = i
        while j < len(steps) and not steps[j]:
            j += 1
        tokens.append(("flat", j - i + 1))
        i = j
    inner = tokens[1:-1]
    for kind in ("jump", "flat"):
        seq = [n for k, n in inner if k == kind]
        if any(a > 2 * b or b > 2 * a for a, b in zip(seq, seq[1:])):
            return False
    return True


def _pg_profile_ok(values: list[int]) -> bool:
    return all(len(p) < 2 or _pg_clean_piece(p) for p in _pg_pieces(values))


def _pg_mask_shape_problem(
    name: str, grid: list[list[int]], cells: set[tuple[int, int]],
    rows: list[int], cols: list[int], tops: list[int], widths: list[int],
) -> str | None:
    w, h = len(cols), len(rows)
    corners = (grid[rows[0]][cols[0]], grid[rows[0]][cols[-1]], grid[rows[-1]][cols[0]], grid[rows[-1]][cols[-1]])
    ratio = len(cells) / (w * h)
    if name == "triangle" and not (widths[0] <= 2 and widths[-1] == w and h >= 2):
        return "not a triangle"
    if name == "diamond" and not (widths[0] <= 2 and max(widths) == w and ratio <= 0.65 and h >= 3):
        return "not a diamond"
    if name == "circle" and not (w == h and not any(corners) and 0.68 <= ratio <= 0.9):
        return "not round"
    if name == "rock" and not (w > h and not any(corners) and widths[-1] * 2 >= w and widths[0] * 5 >= w * 2):
        return "not a rock"
    if name == "cloud":
        valleys = sum(1 for i in range(1, len(tops) - 1) if tops[i] > tops[i - 1] and tops[i] >= tops[i + 1]
                      and min(tops[:i]) < tops[i] and min(tops[i + 1:]) < tops[i])
        peaks = [x for x in range(1, len(tops) - 1) if tops[x] < tops[x - 1] and tops[x] <= tops[x + 1]]
        narrow = any(tops[x + 1] > tops[x] for x in peaks) or (tops and tops[0] == min(tops))
        if valleys < 2 or widths[-1] * 2 < w or narrow:
            return "not a cloud"
    return None


def pixel_grid_mask_problem(name: str, grid: list[list[int]]) -> str | None:
    """Return None if ``grid`` passes the geometric quality rule for procedural mask ``name``."""
    size = len(grid)
    cells = {(y, x) for y in range(size) for x in range(size) if grid[y][x]}
    if not cells:
        return "empty"
    if any(grid[0]) or any(grid[-1]) or any(row[0] or row[-1] for row in grid):
        return "no transparent margin"
    first = min(cells)
    seen, stack = {first}, [first]
    while stack:
        y, x = stack.pop()
        for n in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if n in cells and n not in seen:
                seen.add(n)
                stack.append(n)
    if len(seen) != len(cells):
        return "not 4-connected"
    if any(row != row[::-1] for row in grid):
        return "not left-right symmetric"
    if name in ("circle", "diamond") and grid != grid[::-1]:
        return "not top-bottom symmetric"
    cols = [x for x in range(size) if any(grid[y][x] for y in range(size))]
    rows = [y for y in range(size) if any(grid[y])]
    tops, bottoms, lefts, widths = [], [], [], []
    for x in cols:
        runs = _pg_runs(grid[y][x] for y in range(size))
        if len(runs) != 1:
            return "column has a gap"
        tops.append(runs[0][0])
        bottoms.append(runs[0][1])
    for y in rows:
        runs = _pg_runs(grid[y])
        if name != "cloud" and len(runs) != 1:
            return "row has a gap"
        lefts.append(runs[0][0])
        widths.append(sum(b - a + 1 for a, b in runs))
    if name == "cloud" and len(lefts) > 1:
        drops = [a - b for a, b in zip(lefts, lefts[1:])]
        lefts = lefts[drops.index(max(drops)) + 1:]
    if not all(_pg_profile_ok(p) for p in (tops, bottoms, lefts)):
        return "jagged edge"
    return _pg_mask_shape_problem(name, grid, cells, rows, cols, tops, widths)


def pixel_grid_silhouette(name: str, size: int) -> list[list[int]]:
    """0/1 grid for procedural mask ``name`` at ``size``; raises ValueError outside clean bounds."""
    if name not in _PG_BUILDERS:
        raise ValueError("unknown mask")
    low, high = PIXEL_GRID_MASK_BOUNDS[name]
    if type(size) is not int or not low <= size <= high:
        raise ValueError(f"{name} needs an integer size from {low} to {high}")
    reason = "no variant"
    for variant in range(60):
        grid = _PG_BUILDERS[name](size, variant)
        if grid is None:
            break
        reason = pixel_grid_mask_problem(name, grid)
        if reason is None:
            return grid
    raise ValueError(f"{name} cannot be drawn cleanly at size {size}: {reason}")


def pixel_grid_render(mask: str = "cloud", palette: str = "C01", effect: str = "normal", size: int = 16) -> dict[str, Any]:
    """Square indexed ``ironmate-pixel-grid/1`` artifact from a procedural mask (index 0 = transparent)."""
    if palette not in PIXEL_GRID_PALETTES or effect not in PIXEL_GRID_EFFECTS:
        raise ValueError("unknown palette or effect")
    grid = [row[:] for row in pixel_grid_silhouette(mask, size)]
    occupied = [(y, x) for y in range(size) for x in range(size) if grid[y][x]]
    y0, y1 = min(y for y, _ in occupied), max(y for y, _ in occupied)
    band = max(1, (y1 - y0 + 1) // 3)
    for y, x in occupied:
        if effect == "shadow" and y > y1 - band:
            grid[y][x] = 2
        elif effect == "highlight" and y < y0 + band:
            grid[y][x] = 3
        elif effect == "outline" and any(not grid[yy][xx]
                                         for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))):
            grid[y][x] = 4
    return {"schema": PIXEL_GRID_SCHEMA, "mask": mask, "palette": palette,
            "effect": effect, "width": size, "height": size,
            "colors": list(PIXEL_GRID_PALETTES[palette]), "pixels": grid,
            "resampling": "procedural_mask"}


def pixel_grid_filename(artifact: dict[str, Any], ext: str = "png") -> str:
    """``{mask}_{palette}_{effect}_{width}.{ext}`` naming convention for procedural grids."""
    return f"{artifact['mask']}_{artifact['palette']}_{artifact['effect']}_{artifact['width']}.{ext}"


def pixel_grid_emoji(artifact: dict[str, Any]) -> str:
    """Approximate emoji preview of a pixel grid; JSON grid/RGBA remain authoritative."""
    def cell(value: str) -> str:
        if value[7:] == "00":
            return "⬜"
        rgb = _pg_rgb(value)
        return min(_PIXEL_GRID_EMOJI_RGB, key=lambda e: (sum((a - b) ** 2 for a, b in zip(rgb, _PIXEL_GRID_EMOJI_RGB[e])), e))
    cells = [cell(value) for value in artifact["colors"]]
    return "\n".join("".join(cells[index] for index in row) for row in artifact["pixels"])


# 📷 Photo / PNG -> indexed pixel grid (transferred from Ironmate's photo_grid.py).
PHOTO_GRID_FITS = ("crop", "contain")


def _pg_box_weights(start: float, length: float, cells: int, limit: int) -> list[list[tuple[int, float]]]:
    step = length / cells
    table = []
    for c in range(cells):
        a, b = start + c * step, start + (c + 1) * step
        items, i = [], int(a)
        while i < b and i < limit:
            w = min(b, i + 1) - max(a, i)
            if w > 1e-12:
                items.append((i, w))
            i += 1
        table.append(items)
    return table


def _pg_downscale(width: int, height: int, rows: list[bytes], size: int, fit: str) -> list[list[tuple[int, int, int, int] | None]]:
    if fit == "crop":
        side = min(width, height)
        xs = _pg_box_weights((width - side) / 2, side, size, width)
        ys = _pg_box_weights((height - side) / 2, side, size, height)
        left = top = 0
    else:
        scale = min(size / width, size / height)
        cw, ch = max(1, round(width * scale)), max(1, round(height * scale))
        left, top = (size - cw) // 2, (size - ch) // 2
        xs, ys = _pg_box_weights(0, width, cw, width), _pg_box_weights(0, height, ch, height)
    canvas: list[list[tuple[int, int, int, int] | None]] = [[None] * size for _ in range(size)]
    for cy, yitems in enumerate(ys):
        for cx, xitems in enumerate(xs):
            total = r = g = b = a = 0.0
            for sy, wy in yitems:
                row = rows[sy]
                for sx, wx in xitems:
                    w = wy * wx
                    o = sx * 4
                    alpha = row[o + 3] * w
                    r += row[o] * alpha
                    g += row[o + 1] * alpha
                    b += row[o + 2] * alpha
                    a += alpha
                    total += w
            rgb = (round(r / a), round(g / a), round(b / a)) if a else (0, 0, 0)
            canvas[top + cy][left + cx] = rgb + (round(a / total),)
    return canvas


def _pg_median_cut(colors: list[tuple[tuple[int, int, int], int]], count: int) -> list[tuple[int, int, int]]:
    boxes = [sorted(colors)]
    while len(boxes) < count:
        best = None
        for index, box in enumerate(boxes):
            if len(box) < 2:
                continue
            spans = [max(c[0][k] for c in box) - min(c[0][k] for c in box) for k in range(3)]
            span = max(spans)
            if span and (best is None or span > best[0]):
                best = (span, index, spans.index(span))
        if best is None:
            break
        _, index, channel = best
        box = sorted(boxes[index], key=lambda c: (c[0][channel], c[0]))
        half, acc, cut = sum(w for _, w in box) / 2, 0, 1
        for i, (_, w) in enumerate(box[:-1]):
            acc += w
            cut = i + 1
            if acc >= half:
                break
        boxes[index:index + 1] = [box[:cut], box[cut:]]
    result = []
    for box in boxes:
        weight = sum(w for _, w in box)
        result.append(tuple(round(sum(c[k] * w for c, w in box) / weight) for k in range(3)))
    return sorted(set(result))


# 📥 Strict, dependency-free PNG/JPEG/WebP clipboard-text ingress (transferred from Ironmate's studio_ingress.py).
# Pure validation only: OS picker/camera/clipboard permissions belong to adapters.
STUDIO_INGRESS_MAX_BYTES = 32 * 1024 * 1024
_INGRESS_DATA_URI = re.compile(r"^data:([a-z0-9.+-]+/[a-z0-9.+-]+)?(?:;[a-z0-9.+-]+=[a-z0-9.+-]+)*;base64,", re.I)
_INGRESS_B64 = re.compile(r"^[A-Za-z0-9+/]*={0,2}$")


def studio_ingress_sniff(data: bytes) -> str | None:
    """Identify PNG, JPEG, or WebP from leading magic bytes; return None otherwise."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def studio_ingress_decode(text: str, *, max_bytes: int = STUDIO_INGRESS_MAX_BYTES) -> tuple[str, bytes]:
    """Decode one strict standard padded Base64 image or data URI within ``max_bytes``."""
    if max_bytes < 1:
        raise ValueError("max_bytes must be positive")
    value = text.removeprefix("\ufeff").strip()
    match = _INGRESS_DATA_URI.match(value)
    declared = None
    if match:
        declared = (match.group(1) or "").lower() or None
        if declared == "image/jpg":
            declared = "image/jpeg"
        value = value[match.end():]
    elif value.lower().startswith("data:"):
        raise ValueError("invalid data URI")
    if declared and declared not in ("image/png", "image/jpeg", "image/webp"):
        raise ValueError("unsupported MIME")
    encoded = re.sub(r"\s+", "", value)
    if not encoded or len(encoded) > 4 * ((max_bytes + 2) // 3):
        raise ValueError("empty or oversized Base64")
    if len(encoded) % 4 or not _INGRESS_B64.fullmatch(encoded):
        raise ValueError("invalid standard padded Base64")
    size = len(encoded) // 4 * 3 - (len(encoded) - len(encoded.rstrip("=")))
    if size > max_bytes:
        raise ValueError("empty or oversized image")
    try:
        data = base64.b64decode(encoded, validate=True)
    except binascii.Error as exc:
        raise ValueError("invalid Base64 padding") from exc
    if not data or len(data) > max_bytes:
        raise ValueError("empty or oversized image")
    actual = studio_ingress_sniff(data)
    if not actual or (declared and declared != actual):
        raise ValueError("unsupported image or MIME mismatch")
    return actual, data


def _pg_decode_image_rows(data: bytes, max_pixels: int) -> tuple[int, int, list[bytes]]:
    from pswlib.studio import studio_png_decode   # 🖌️ #717: the studio lives in pswlib/studio.py
    mime = studio_ingress_sniff(data)
    if mime == "image/png":
        try:
            width, height, rgba = studio_png_decode(data)
            if width * height > max_pixels:
                raise ValueError(f"image has {width * height} pixels; limit is {max_pixels}")
            stride = width * 4
            return width, height, [rgba[y * stride:(y + 1) * stride] for y in range(height)]
        except ValueError:
            pass
    if mime in ("image/png", "image/jpeg", "image/webp"):
        try:
            from PIL import Image, ImageOps
        except ImportError as exc:
            raise ValueError("needs the optional Pillow package for JPEG/WebP or non-8-bit/interlaced PNG") from exc
        with Image.open(io.BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img).convert("RGBA")
            width, height = img.size
            if width * height > max_pixels:
                raise ValueError(f"image has {width * height} pixels; limit is {max_pixels}")
            rgba = img.tobytes()
            stride = width * 4
            return width, height, [rgba[y * stride:(y + 1) * stride] for y in range(height)]
    raise ValueError("unrecognized or unsupported image format (PNG with stdlib; JPEG/WebP with Pillow)")


def photo_grid_convert(
    source: bytes | str,
    size: int = 16,
    fit: str = "crop",
    colors: int = 8,
    palette: str | None = None,
    *,
    max_bytes: int = 32 * 1024 * 1024,
    max_pixels: int = 4_194_304,
) -> dict[str, Any]:
    """Image bytes, Base64, or data URI -> canonical ``ironmate-pixel-grid/1`` artifact (index 0 transparent)."""
    if type(size) is not int or size not in PIXEL_GRID_SIZES:
        raise ValueError("size must be 8, 16, 32, 64 or 128")
    if fit not in PHOTO_GRID_FITS:
        raise ValueError("fit must be crop or contain")
    if palette is not None and palette not in PIXEL_GRID_PALETTES:
        raise ValueError("unknown palette")
    if palette is None and (type(colors) is not int or not 1 <= colors <= 16):
        raise ValueError("colors must be an integer from 1 to 16")
    if isinstance(source, bytes) and studio_ingress_sniff(source) is not None:
        if len(source) > max_bytes:
            raise ValueError(f"input exceeds {max_bytes} bytes")
        data = source
    else:
        text = source.decode("ascii") if isinstance(source, bytes) else source
        _, data = studio_ingress_decode(text, max_bytes=max_bytes)
    width, height, rows = _pg_decode_image_rows(data, max_pixels)
    canvas = _pg_downscale(width, height, rows, size, fit)
    opaque = [cell[:3] for row in canvas for cell in row if cell and cell[3] >= 128]
    if palette:
        rgb = [_pg_rgb(value) for value in PIXEL_GRID_PALETTES[palette][1:]]
    else:
        counts = Counter(opaque)
        rgb = _pg_median_cut(list(counts.items()), colors) if counts else []
    nearest = lambda c: min(range(len(rgb)), key=lambda i: (sum((c[k] - rgb[i][k]) ** 2 for k in range(3)), i))
    pixels = [[0 if not cell or cell[3] < 128 else 1 + nearest(cell[:3]) for cell in row] for row in canvas]
    if not palette:
        used = sorted({v for row in pixels for v in row} - {0})
        remap = {old: new for new, old in enumerate(used, 1)}
        pixels = [[remap.get(v, 0) for v in row] for row in pixels]
        rgb = [rgb[old - 1] for old in used]
    table = ["#00000000"] + [_pg_hex(value) for value in rgb]
    return {"schema": PIXEL_GRID_SCHEMA, "source": {"width": width, "height": height},
            "fit": fit, "palette": palette, "quantize": "fixed" if palette else "median_cut",
            "width": size, "height": size, "colors": table, "pixels": pixels,
            "resampling": "area_average"}
