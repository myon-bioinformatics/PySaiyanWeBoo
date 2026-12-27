"""Image studio: scenes of shapes, text, emoji, photos, clocks, arrows and heatmaps, split out of pysaiyanweboo.py (#717, Phase 2 of #711).

The workshop shell ``studio_html``, the scene checks, SVG, history, workspace files, PNG payload and the
command line (``--studio-render``, ``--studio-base64``) live here. ``pysaiyanweboo`` does not re-export these names:
callers import them from ``pswlib.studio``. The shared helpers stay in pysaiyanweboo, which imports this module only
where it builds ``imagestudio.js`` or runs the studio command line, so it stays standalone.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import re
import struct
import sys
import unicodedata
from decimal import Decimal
from html import escape
from pathlib import Path
from typing import Any



def studio_html(*, title: str, intro: str, picker: str = "", toolbar: str = "", banner: str = "",
                output: str = "", details: str = "", details_summary: str = "技術詳細", id: str | None = None) -> str:
    """🧰 One workshop shell: the title and what works first, then the shared pull-down / control row, an error or fallback banner,
    one output slot (``data-ui-studio-output``, mounted by ``bindStudioOutput``), and technical notes folded under ``details``.
    ``title``, ``intro`` and ``details_summary`` are escaped text; ``picker``, ``toolbar``, ``banner``, ``output`` and ``details``
    are trusted markup from the existing builders (``select``, ``toolbar_html``, ``notice_html``, …)."""
    heading = _spec_text(title, "studio title", limit=200, required=True)
    lead = _spec_text(intro, "studio intro", limit=2000, required=True)
    summary = _spec_text(details_summary, "studio details summary", limit=200, required=True)
    ident = f' id="{_element_id(id)}"' if id else ""
    parts = [f"<h1>{escape(heading)}</h1>", f'<p class="ui-studio-lead">{escape(lead)}</p>']
    if picker:
        parts.append(picker)
    if toolbar:
        parts.append(toolbar if 'class="ui-studio-row"' in toolbar or "ui-studio-row" in toolbar else f'<div class="ui-studio-row">{toolbar}</div>')
    if banner:
        parts.append(banner)
    parts.append(f'<div class="ui-studio-output" data-ui-studio-output>{output}</div>')
    if details:
        parts.append(f'<details class="ui-studio-details"><summary>{escape(summary)}</summary>{details}</details>')
    return f'<section class="ui-studio"{ident}>' + "".join(parts) + "</section>"


# --- Image studio: layers of shapes, text, emoji, photos, clocks, arrows and heatmaps in one scene, its JSON, its SVG, its undo history --------------
# Absorbs Ironmate's image studio (studio/core.js, image_studio.py, studio_*.py; docs/image-studio.md). Python is the reference; ``studio.js`` must agree. The independent oracle is
# Ironmate's own core.js, run by Node: ``tests/fixtures/studio_golden.json`` holds its answers (scene validation and its refusal text, heat colors, matrices, mosaics, arrow geometry,
# output sizes, the whole SVG of seeded scenes, history and workspace JSON), and every function was also run against core.js on thousands of seeded scenes.
# Deliberate differences: (1) text is wrapped (``wrap: true``) at the segments of ``studio_words`` and ``studio_graphemes`` (Unicode word and grapheme rules for Latin, Hangul and
# similar scripts, each Han or Hiragana character apart, Katakana runs together) because Intl.Segmenter's Japanese dictionary is not portable; the ASCII and Latin results equal ICU's.
# (2) the clock's sin and cos are fdlibm's, computed with plain arithmetic (as Node does), so that no engine's libm decides the last digit of an SVG number.
# (3) a PNG for the CLI is made in the page; here only SVG, JSON and Base64 of PNG bytes are made without a browser. (4) ids of the example scenes are fixed words, not clock readings.
STUDIO_SCHEMA = "ironmate-image-studio/1"
STUDIO_WORKSPACE_SCHEMA = "ironmate-studio-workspace/1"
STUDIO_WORKSPACE_MAX_BYTES = 32 * 1024 * 1024
STUDIO_PALETTE = ("#440154", "#3B528B", "#21918C", "#5EC962", "#FDE725")
STUDIO_KINDS = ("rect", "ellipse", "triangle", "text", "image", "heatmap", "arrow", "clock")
# 🔤 A text layer's ``font`` and the SVG font-family it draws with: the names of Ironmate's TEXT_FONTS and its textFont, except that
# ``sans`` keeps ordinary text before Noto Color Emoji (PSWB 2026-12-07). ``mono`` adds 'MS Gothic' in front when the layer wraps.
STUDIO_FONTS = {"sans": "Meiryo, 'Noto Sans', sans-serif, 'Noto Color Emoji'", "mono": "ui-monospace, 'Noto Sans Mono', monospace",
                "sans-serif": "'Noto Sans JP', 'Noto Sans CJK JP', 'Hiragino Sans', sans-serif",
                "serif": "'Noto Serif JP', 'Noto Serif CJK JP', 'Hiragino Mincho ProN', 'MS Mincho', serif",
                "Times New Roman": "'Times New Roman', Times, 'Noto Serif CJK JP', 'Hiragino Mincho ProN', 'MS Mincho', serif"}
_STU_UNDEFINED = object()
_STU_COLOR = re.compile(r"#[0-9a-f]{6}|none", re.I)
_STU_PNG_URI = re.compile(r"data:image/png;base64,[A-Za-z0-9+/]+={0,2}")


def studio_parse(text: str) -> Any:
    """JSON the way ``JSON.parse`` reads it: every number is a double (so ``9007199254740993`` is ``9007199254740992``), whole numbers up to 2**53 are integers, and NaN, Infinity or a
    number beyond the double range is refused."""
    def whole(raw: str) -> Any:
        value = _json_finite_float(raw)
        return int(value) if abs(value) <= 2 ** 53 else value
    try:
        return json.loads(text, parse_constant=_json_nonfinite, parse_float=_json_finite_float, parse_int=whole)
    except RecursionError:
        raise ValueError("JSON nested too deeply") from None


class StudioError(ValueError):
    """A scene, matrix or request the studio refuses; the text is core.js's (Japanese)."""


def _stu_need(condition: Any, message: str) -> None:
    if not condition:
        raise StudioError(message)


def _stu_num(value: Any, low: float, high: float) -> bool:
    return _finite_number(value) and low <= value <= high


def _stu_color(value: Any) -> bool:
    return isinstance(value, str) and _STU_COLOR.fullmatch(value) is not None


def _stu_len(text: str) -> int:
    """String.length: UTF-16 units."""
    return len(text) + sum(1 for c in text if ord(c) > 0xFFFF)


def _stu_get(obj: Any, key: str) -> Any:
    return obj.get(key, _STU_UNDEFINED) if isinstance(obj, dict) else _STU_UNDEFINED


def _stu_defined(obj: Any, key: str) -> bool:
    return isinstance(obj, dict) and key in obj


def js_number(x: Any) -> str:
    """Number.prototype.toString for a number: whole numbers below 1e21 in full, the shortest digits otherwise, exponent form from 1e21 and below 1e-6."""
    if type(x) is bool:
        raise TypeError("not a number")
    if isinstance(x, int):
        if abs(x) < 2 ** 53:
            return str(x)
        x = float(x)
    if not math.isfinite(x):
        return "NaN" if x != x else ("Infinity" if x > 0 else "-Infinity")
    if x == 0:
        return "0"
    parts = Decimal(repr(abs(x))).as_tuple()
    all_digits = "".join(map(str, parts.digits))
    n = len(all_digits) + parts.exponent
    digits = all_digits.rstrip("0")
    k = len(digits)
    sign = "-" if x < 0 else ""
    if k <= n <= 21:
        return sign + digits + "0" * (n - k)
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + "0" * (-n) + digits
    e = n - 1
    return f"{sign}{digits[0]}{'.' + digits[1:] if k > 1 else ''}e{'+' if e >= 0 else '-'}{abs(e)}"


def js_string(value: Any) -> str:
    """String(value) for a JSON value."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return js_number(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ",".join("" if v is None else js_string(v) for v in value)
    return "[object Object]"


_JS_INDEX_RE = re.compile(r"(?:0|[1-9][0-9]*)")


def _js_int(value: Any) -> bool:
    """Number.isInteger for a JSON number."""
    return type(value) is int or (type(value) is float and math.isfinite(value) and value.is_integer())


def _js_keys_of(obj: dict[str, Any]) -> list[str]:
    """Object.keys order: array-index keys ascending first, then the rest as written."""
    indexes = sorted((k for k in obj if _JS_INDEX_RE.fullmatch(k) and int(k) < 2 ** 32 - 1), key=int)
    return indexes + [k for k in obj if k not in indexes]


def js_json(value: Any, indent: int | None = None, _level: int = 0) -> str:
    """JSON.stringify(value) or JSON.stringify(value, null, indent): key order kept, numbers as JavaScript writes them."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return "null"
        return js_number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    pad = "\n" + " " * (indent * (_level + 1)) if indent else ""
    end = "\n" + " " * (indent * _level) if indent else ""
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"
        return "[" + pad + ("," + pad).join(js_json(v, indent, _level + 1) for v in value) + end + "]"
    if not value:
        return "{}"
    colon = ": " if indent else ":"
    return "{" + pad + ("," + pad).join(json.dumps(k, ensure_ascii=False) + colon + js_json(value[k], indent, _level + 1) for k in _js_keys_of(value)) + end + "}"


def studio_clone(value: Any) -> Any:
    """JSON.parse(JSON.stringify(value)): a deep copy in which 1.0 has become 1."""
    return json.loads(js_json(value))


def studio_escape(value: Any) -> str:
    return js_string(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")


# fdlibm's sin and cos with plain arithmetic, for |x| up to 8 (the angles of a clock are below 2 pi): V8 computes these the same way, libm in other engines may differ in the last digit.
_STU_SIN = (-1.66666666666666324348e-01, 8.33333333332248946124e-03, -1.98412698298579493134e-04, 2.75573137070700676789e-06, -2.50507602534068634195e-08, 1.58969099521155010221e-10)
_STU_COS = (4.16666666666666019037e-02, -1.38888888888741095749e-03, 2.48015872894767294178e-05, -2.75573143513906633035e-07, 2.08757232129817482790e-09, -1.13596475577881948265e-11)
_STU_PIO2 = (6.36619772367581382433e-01, 1.57079632673412561417e+00, 6.07710050650619224932e-11, 6.07710050630396597660e-11, 2.02226624879595063154e-21, 2.02226624871116645580e-21,
             8.47842766036889956997e-32)
_STU_NPIO2_HW = (0x3FF921FB, 0x400921FB, 0x4012D97C, 0x401921FB, 0x401F6A7A, 0x4022D97C, 0x4025FDBB, 0x402921FB)


def _stu_high(x: float) -> int:
    return struct.unpack(">I", struct.pack(">d", x)[:4])[0]


def _stu_ksin(x: float, y: float, iy: int) -> float:
    z = x * x
    v = z * x
    s = _STU_SIN
    r = s[1] + z * (s[2] + z * (s[3] + z * (s[4] + z * s[5])))
    return x + v * (s[0] + z * r) if iy == 0 else x - ((z * (0.5 * y - v * r) - y) - v * s[0])


def _stu_kcos(x: float, y: float) -> float:
    ix = _stu_high(x) & 0x7fffffff
    if ix < 0x3e400000 and int(x) == 0:
        return 1.0
    c = _STU_COS
    z = x * x
    r = z * (c[0] + z * (c[1] + z * (c[2] + z * (c[3] + z * (c[4] + z * c[5])))))
    if ix < 0x3FD33333:
        return 1.0 - (0.5 * z - (z * r - x * y))
    qx = 0.28125 if ix > 0x3fe90000 else struct.unpack(">d", struct.pack(">II", ix - 0x00200000, 0))[0]
    return (1.0 - qx) - ((0.5 * z - qx) - (z * r - x * y))


def _stu_reduce(x: float) -> tuple[int, float, float]:
    """x = n * pi/2 + (y0 + y1), as fdlibm's __ieee754_rem_pio2 reduces it for |x| from pi/4 up to 8."""
    hx = _stu_high(x)
    ix = hx & 0x7fffffff
    inv, p1, p1t, p2, p2t, p3, p3t = _STU_PIO2
    if ix < 0x4002d97c:
        if hx < 0x80000000:
            z = x - p1
            if ix != 0x3ff921fb:
                y0 = z - p1t
                return 1, y0, (z - y0) - p1t
            z -= p2
            y0 = z - p2t
            return 1, y0, (z - y0) - p2t
        z = x + p1
        if ix != 0x3ff921fb:
            y0 = z + p1t
            return -1, y0, (z - y0) + p1t
        z += p2
        y0 = z + p2t
        return -1, y0, (z - y0) + p2t
    _stu_need(abs(x) <= 8, "角度が大きすぎます")
    t = abs(x)
    n = int(t * inv + 0.5)
    fn = float(n)
    r = t - fn * p1
    w = fn * p1t
    y0 = r - w
    if not (n < 32 and ix != _STU_NPIO2_HW[n - 1]):
        j = ix >> 20
        i = j - ((_stu_high(y0) >> 20) & 0x7ff)
        if i > 16:
            t = r
            w = fn * p2
            r = t - w
            w = fn * p2t - ((t - r) - w)
            y0 = r - w
            i = j - ((_stu_high(y0) >> 20) & 0x7ff)
            if i > 49:
                t = r
                w = fn * p3
                r = t - w
                w = fn * p3t - ((t - r) - w)
                y0 = r - w
    y1 = (r - y0) - w
    return (-n, -y0, -y1) if hx >= 0x80000000 else (n, y0, y1)


def studio_sin(x: float) -> float:
    if _stu_high(x) & 0x7fffffff <= 0x3fe921fb:
        return _stu_ksin(x, 0.0, 0)
    n, y0, y1 = _stu_reduce(x)
    k = n & 3
    return _stu_ksin(y0, y1, 1) if k == 0 else _stu_kcos(y0, y1) if k == 1 else -_stu_ksin(y0, y1, 1) if k == 2 else -_stu_kcos(y0, y1)


def studio_cos(x: float) -> float:
    if _stu_high(x) & 0x7fffffff <= 0x3fe921fb:
        return _stu_kcos(x, 0.0)
    n, y0, y1 = _stu_reduce(x)
    k = n & 3
    return _stu_kcos(y0, y1) if k == 0 else -_stu_ksin(y0, y1, 1) if k == 1 else -_stu_kcos(y0, y1) if k == 2 else _stu_ksin(y0, y1, 1)


def studio_heat_color(value: Any, low: Any, high: Any, levels: Any = 0, palette: Any = _STU_UNDEFINED) -> str:
    """Map a value to evenly spaced RGB stops, defaulting to the original violet-to-yellow scale."""
    if palette is _STU_UNDEFINED:
        palette = STUDIO_PALETTE
    else:
        _stu_need(isinstance(palette, list) and 2 <= len(palette) <= 256 and all(
            isinstance(stop, str) and _PART_HEX6.fullmatch(stop) for stop in palette
        ), "配色には2〜256個の #RRGGBB が必要です")
    if value is None:
        return "none"
    _stu_need(_finite_number(value) and _finite_number(low) and _finite_number(high) and low <= high and _js_int(levels) and (levels == 0 or 2 <= levels <= 256), "色の範囲または段階数が不正です")
    levels = int(levels)
    t = 0.5 if high == low else max(0, min(1, (value - low) / (high - low)))
    if levels:
        t = _math_round(t * (levels - 1)) / (levels - 1)
    p = t * (len(palette) - 1)
    i = min(len(palette) - 2, math.floor(p))
    a, b = (bytes.fromhex(c[1:]) for c in palette[i:i + 2])
    return "#" + "".join(f"{_math_round(x + (y - x) * (p - i)):02X}" for x, y in zip(a, b))


def studio_matrix(source: Any) -> dict[str, Any]:
    """A numeric matrix, or the one heatmap trace of a Plotly figure, as the data of a heatmap layer (row zero on top; null is missing)."""
    if isinstance(source, list):
        trace: Any = {"z": source}
    elif isinstance(source, dict) and isinstance(source.get("data"), list):
        traces = [t for t in source["data"] if isinstance(t, dict) and t.get("type") == "heatmap"]
        _stu_need(len(traces) == 1, "heatmapトレースは1つにしてください")
        trace = traces[0]
    else:
        trace = source
    z = trace.get("z") if isinstance(trace, dict) else None
    cols = len(z[0]) if isinstance(z, list) and z and isinstance(z[0], list) else 0
    _stu_need(isinstance(z, list) and cols and len(z) * cols <= 4096 and all(isinstance(r, list) and len(r) == cols for r in z), "1〜4096セルの長方形の数値行列が必要です")
    values = [v for row in z for v in row if v is not None]
    def safe(v: Any) -> bool:
        if type(v) is int:
            return abs(v) <= 2 ** 53 - 1
        return type(v) is float and math.isfinite(v) and not (v.is_integer() and abs(v) > 2 ** 53 - 1)
    _stu_need(all(safe(v) for v in values), "有限の数値またはnullを指定してください（巨大な整数は非対応）")
    low = trace.get("zmin")
    high = trace.get("zmax")
    low = (min(values) if values else 0) if low is None else low
    high = (max(values) if values else 1) if high is None else high
    _stu_need(safe(low) and safe(high), "色の範囲には有限の安全な数値を指定してください")
    studio_heat_color(low, low, high)
    xlabels = trace.get("x")
    ylabels = trace.get("y")
    xlabels = list(range(cols)) if xlabels is None else xlabels
    ylabels = list(range(len(z))) if ylabels is None else ylabels
    _stu_need(isinstance(xlabels, list) and isinstance(ylabels, list) and len(xlabels) == cols and len(ylabels) == len(z), "軸ラベルの数が一致しません")
    return {"z": studio_clone(z), "xlabels": studio_clone(xlabels), "ylabels": studio_clone(ylabels), "low": low, "high": high, "levels": 0, "labels": True}


def studio_arrow_geometry(w: Any, h: Any, head: Any = 28, placement: Any = "tip") -> dict[str, Any]:
    """The shaft and the three corners of a triangular head; the head is no larger than the box and sits at the tip or in the middle."""
    _stu_need(_stu_num(w, 1, 8192) and _stu_num(h, 1, 8192) and _stu_num(head, 1, 512) and placement in ("tip", "middle"), "矢印の寸法が不正です")
    size = min(head, w, h)
    cx = w / 2 if placement == "middle" else w - size / 2
    return {"line": [0, h / 2, w, h / 2], "points": [[cx + size / 2, h / 2], [cx - size / 2, h / 2 + size / 2], [cx - size / 2, h / 2 - size / 2]]}


def studio_output_size(scene: Any, scale: Any = 1) -> dict[str, int]:
    """Pixels of an export at ``scale`` (0.25 to 8): at most 8192 px a side and 16 MP."""
    _stu_need(_stu_num(scale, 0.25, 8), "出力倍率は0.25〜8です")
    width, height = _math_round(scene["width"] * scale), _math_round(scene["height"] * scale)
    _stu_need(width <= 8192 and height <= 8192 and width * height <= 16777216, "出力は各辺8192px・合計16MP以下にしてください")
    return {"width": width, "height": height}


def studio_png_payload(data: Any) -> dict[str, Any]:
    """The Base64 forms of PNG bytes for hand-off (standard alphabet, padded, no line breaks): plain and as a data URI."""
    raw = bytes(data)
    _stu_need(8 <= len(raw) <= 32 * 1024 * 1024 and raw[:8] == bytes([137, 80, 78, 71, 13, 10, 26, 10]), "32MiB以下のPNGが必要です")
    text = base64.b64encode(raw).decode("ascii")
    return {"base64": text, "dataUri": "data:image/png;base64," + text, "mimeType": "image/png", "bytes": len(raw)}


def studio_validate(scene: Any) -> dict[str, Any]:
    """The scene if it is well formed (at most 100 layers and 4 MP), as a copy; otherwise a StudioError with core.js's text."""
    width, height = _stu_get(scene, "width"), _stu_get(scene, "height")
    _stu_need(isinstance(scene, dict) and scene.get("schema") == STUDIO_SCHEMA and _js_int(width) and _js_int(height) and _stu_num(width, 64, 4096) and _stu_num(height, 64, 4096)
              and width * height <= 4194304 and _stu_color(scene.get("background")) and isinstance(scene.get("layers"), list) and len(scene["layers"]) <= 100,
              "シーンの形式・サイズが不正です（最大100レイヤー、4MP）")
    ids: set[str] = set()
    image_bytes = 0
    for layer in scene["layers"]:
        _stu_need(isinstance(layer, dict) and isinstance(layer.get("id"), str) and _stu_len(layer["id"]) <= 100 and layer["id"] not in ids and layer.get("kind") in STUDIO_KINDS,
                  "レイヤーのIDまたは種類が不正です")
        ids.add(layer["id"])
        kind = layer["kind"]
        for field in ("x", "y"):
            _stu_need(_stu_num(_stu_get(layer, field), -8192, 8192), "位置が不正です")
        for field in ("w", "h"):
            _stu_need(_stu_num(_stu_get(layer, field), 1, 8192), "サイズが不正です")
        _stu_need(_stu_num(_stu_get(layer, "rotation"), -360, 360) and _stu_num(_stu_get(layer, "opacity"), 0, 1), "角度または不透明度が不正です")
        _stu_need(not _stu_defined(layer, "mono") or type(layer["mono"]) is bool, "単色設定が不正です")
        _stu_need(not layer.get("mono") or _stu_color(layer.get("fill")), "単色の色が不正です")
        if kind == "text":
            _stu_need(not _stu_defined(layer, "wrap") or type(layer["wrap"]) is bool, "折り返しの指定が不正です")
            _stu_need(not _stu_defined(layer, "bold") or type(layer["bold"]) is bool, "太字の指定が不正です")
            _stu_need(not _stu_defined(layer, "italic") or type(layer["italic"]) is bool, "斜体の指定が不正です")
            _stu_need(not _stu_defined(layer, "font") or isinstance(layer["font"], str) and layer["font"] in STUDIO_FONTS, "フォント設定が不正です")
            _stu_need(isinstance(layer.get("text"), str) and _stu_len(layer["text"]) <= 2000 and _stu_num(layer.get("fontSize"), 4, 512) and _stu_color(layer.get("fill")), "テキストが不正です")
        elif kind == "image":
            src = layer.get("src")
            _stu_need(isinstance(src, str) and _stu_len(src) <= 12000000 and _STU_PNG_URI.fullmatch(src) is not None, "画像は埋め込みPNGが必要です")
            image_bytes += len(src)
            _stu_need(image_bytes <= 20000000, "シーンの画像合計は20MB以下にしてください")
            _stu_need(_js_int(layer.get("cell")) and _stu_num(layer.get("cell"), 1, 512) and _js_int(layer.get("levels")) and _stu_num(layer.get("levels"), 2, 256), "モザイク設定が不正です")
            _stu_need(not _stu_defined(layer, "sampling") or layer["sampling"] in ("pixelated", "smooth"), "補間方式が不正です")
            studio_image_effects(layer)
        elif kind == "heatmap":
            studio_matrix({"z": layer.get("z"), "x": layer.get("xlabels"), "y": layer.get("ylabels"), "zmin": layer.get("low"), "zmax": layer.get("high")})
            studio_heat_color(layer.get("low", _STU_UNDEFINED), layer.get("low", _STU_UNDEFINED), layer.get("high", _STU_UNDEFINED), layer.get("levels", 0), layer.get("palette", _STU_UNDEFINED))
        else:
            _stu_need(_stu_color(layer.get("fill")) and _stu_color(layer.get("stroke")) and _stu_num(layer.get("strokeWidth"), 0, 64), "図形の色または線幅が不正です")
        if kind == "arrow":
            head = layer["headSize"] if "headSize" in layer else 28
            placement = layer["headPlacement"] if "headPlacement" in layer else "tip"
            studio_arrow_geometry(layer["w"], layer["h"], head, placement)
            _stu_need(not _stu_defined(layer, "headStyle") or layer["headStyle"] in ("triangle", "beginner"), "矢羽根の形が不正です")
        if kind == "clock":
            _stu_need(_js_int(layer.get("hour")) and _stu_num(layer.get("hour"), 0, 23) and _js_int(layer.get("minute")) and _stu_num(layer.get("minute"), 0, 59), "時計の時刻が不正です")
    return studio_clone(scene)


def studio_image_effects(layer: Any) -> dict[str, Any]:
    """✂️ 🌫️ An image layer's crop and blur, checked: ``{"crop": {x, y, w, h} or None, "blur": number}``. ``crop`` is the part of the ORIGINAL the box shows, as fractions of it
    (0 ≤ x, y; 0 < w, h; x + w ≤ 1 and y + h ≤ 1, with 1e-9 of slack for sums such as 0.07 + 0.93; absent or the whole picture: None); ``blur`` is a Gaussian blur's standard deviation
    in scene pixels, 0 to 64 (absent or 0: none). Neither changes ``src``. The order is crop → mosaic → blur: the mosaic's blocks are counted from the crop's corner and average only what
    the crop keeps (``studio_image_source``), and the blur softens that result inside the layer's box (``studio_image_svg``)."""
    crop, blur = _stu_get(layer, "crop"), _stu_get(layer, "blur")
    if crop is not _STU_UNDEFINED:
        _stu_need(isinstance(crop, dict) and all(_stu_num(_stu_get(crop, key), 0, 1) for key in "xywh") and crop["w"] > 0 and crop["h"] > 0
                  and crop["x"] + crop["w"] <= 1 + 1e-9 and crop["y"] + crop["h"] <= 1 + 1e-9, "切り抜きの指定が不正です")
        if crop["x"] == 0 and crop["y"] == 0 and crop["w"] == 1 and crop["h"] == 1:
            crop = _STU_UNDEFINED
    _stu_need(blur is _STU_UNDEFINED or _stu_num(blur, 0, 64), "ぼかしの指定が不正です")
    return {"crop": None if crop is _STU_UNDEFINED else crop, "blur": 0 if blur is _STU_UNDEFINED else blur}


def studio_image_svg(layer: dict[str, Any], href: str, layer_id: str) -> str:
    """An image layer's picture in its box, in standard SVG only: a crop is a nested ``<svg viewBox>`` over the original drawn 1 × 1 (no pixels are rewritten), a blur is
    ``feGaussianBlur`` (sRGB, its region 3 σ beyond the box) clipped to the box so it never reaches a neighbour. ``href`` is already escaped; ``layer_id`` names the clip and the filter."""
    n = js_number
    effects = studio_image_effects(layer)
    crop, blur, w, h = effects["crop"], effects["blur"], layer["w"], layer["h"]
    rendering = "auto" if layer.get("sampling") == "smooth" else "pixelated"
    if crop:
        body = (f'<svg width="{n(w)}" height="{n(h)}" viewBox="{n(crop["x"])} {n(crop["y"])} {n(crop["w"])} {n(crop["h"])}" preserveAspectRatio="none">'
                f'<image href="{href}" width="1" height="1" preserveAspectRatio="none" image-rendering="{rendering}"/></svg>')
    else:
        body = f'<image href="{href}" width="{n(w)}" height="{n(h)}" preserveAspectRatio="none" image-rendering="{rendering}"/>'
    if blur:
        body = (f'<defs><clipPath id="box-{layer_id}"><rect width="{n(w)}" height="{n(h)}"/></clipPath>'
                f'<filter id="blur-{layer_id}" filterUnits="userSpaceOnUse" x="{n(-3 * blur)}" y="{n(-3 * blur)}" width="{n(w + 6 * blur)}" height="{n(h + 6 * blur)}" '
                f'color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="{n(blur)}"/></filter></defs>'
                f'<g clip-path="url(#box-{layer_id})"><g filter="url(#blur-{layer_id})">{body}</g></g>')
    return body


def studio_crop_rect(layer: Any, width: int, height: int) -> tuple[int, int, int, int]:
    """The crop in whole pixels of a ``width`` × ``height`` original, ``(x, y, w, h)``: every pixel the crop touches, at least one. A mosaic is computed inside this rectangle."""
    crop = studio_image_effects(layer)["crop"]
    if not crop:
        return 0, 0, width, height
    x, y = min(width - 1, math.floor(crop["x"] * width)), min(height - 1, math.floor(crop["y"] * height))
    return (x, y, max(1, min(width, math.ceil((crop["x"] + crop["w"]) * width)) - x), max(1, min(height, math.ceil((crop["y"] + crop["h"]) * height)) - y))


def studio_crop_layer(layer: dict[str, Any], crop: Any, cos: Any = None, sin: Any = None) -> dict[str, Any]:
    """✂️ The layer after its crop becomes ``crop`` (None: the whole picture again), as a copy. The picture does not move or change size: the box takes the size and the place of the
    new part (also when the layer is turned), so the proportions are kept and a crop never stretches. A whole-picture crop is stored as no ``crop`` at all."""
    whole = {"x": 0, "y": 0, "w": 1, "h": 1}
    old = studio_image_effects(layer)["crop"] or whole
    following = {**layer, "crop": whole if crop is None else crop}
    now = studio_image_effects(following)["crop"]
    if now is None:
        del following["crop"]
        now = whole
    clamp = lambda value, low, high: max(low, min(high, value))
    fw, fh = layer["w"] / old["w"], layer["h"] / old["h"]
    w, h = clamp(fw * now["w"], 1, 8192), clamp(fh * now["h"], 1, 8192)
    a = layer["rotation"] * math.pi / 180
    c, s = (cos or studio_cos)(a), (sin or studio_sin)(a)
    dx, dy = (now["x"] - old["x"]) * fw + (w - layer["w"]) / 2, (now["y"] - old["y"]) * fh + (h - layer["h"]) / 2
    following.update(x=clamp(layer["x"] + layer["w"] / 2 + c * dx - s * dy - w / 2, -8192, 8192), y=clamp(layer["y"] + layer["h"] / 2 + s * dx + c * dy - h / 2, -8192, 8192), w=w, h=h)
    return following


def studio_mosaic_rgba(data: Any, width: Any, height: Any, cell: Any, levels: Any = 256) -> bytes:
    """Area means of the original's RGBA blocks (``cell`` pixels square, the partial blocks at the right and bottom kept): RGB weighted by alpha so hidden colors of transparent pixels do
    not tint opaque ones, then each channel cut into ``levels`` steps. Run it on the ORIGINAL each time: a mosaic of a mosaic does not give the detail back."""
    raw = bytes(data) if not isinstance(data, (bytes, bytearray)) else data
    _stu_need(_js_int(width) and _js_int(height) and width >= 1 and height >= 1 and width * height <= 4194304 and len(raw) == width * height * 4
              and _js_int(cell) and 1 <= cell <= 512 and _js_int(levels) and 2 <= levels <= 256, "モザイク入力が不正です")
    width, height, cell, levels = int(width), int(height), int(cell), int(levels)
    out = bytearray(len(raw))
    steps = levels - 1
    for y in range(0, height, cell):
        end_y = min(height, y + cell)
        for x in range(0, width, cell):
            end_x = min(width, x + cell)
            sums, alpha = [0, 0, 0], 0
            for j in range(y, end_y):
                base = (j * width + x) * 4
                for i in range(end_x - x):
                    n = base + i * 4
                    a = raw[n + 3]
                    alpha += a
                    sums[0] += raw[n] * a
                    sums[1] += raw[n + 1] * a
                    sums[2] += raw[n + 2] * a
            count = (end_x - x) * (end_y - y)
            rgba = [_math_round(_math_round((_math_round(s / alpha) if alpha else 0) / 255 * steps) / steps * 255) for s in sums] + [_math_round(alpha / count)]
            pixel = bytes(rgba)
            for j in range(y, end_y):
                base = (j * width + x) * 4
                out[base:base + (end_x - x) * 4] = pixel * (end_x - x)
    return bytes(out)


# Wrapping text: the segments of a line. Unicode word and grapheme rules (UAX #29) for Latin, Hangul and similar scripts; each Han or Hiragana character stands alone and Katakana
# runs together, where Intl.Segmenter("ja") uses a dictionary. The ASCII and Latin results are ICU's (checked against Node on random strings).
_STU_WSPACE = "             　"
_STU_MIDLETTER = ":··՟״‧︓﹕："
_STU_MIDNUM = ",;;։،؍߸⁄︐︔﹐﹔，；"
_STU_MIDNUMLET = ".‘’․﹒＇．'"
_STU_NEWLINE = "\n\r\x0b\x0c\x85\u2028\u2029"
_STU_KATAKANA = ((0x30A1, 0x30FA), (0x30FC, 0x30FF), (0x31F0, 0x31FF), (0x32D0, 0x32FE), (0x3300, 0x3357), (0xFF66, 0xFF9D))
_STU_HAN_HIRAGANA = ((0x2E80, 0x2FDF), (0x3005, 0x3007), (0x3021, 0x3029), (0x3038, 0x303B), (0x3041, 0x3096), (0x309D, 0x309F), (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF),
                     (0x1B001, 0x1B11F), (0x20000, 0x2FA1F))
# Extended_Pictographic as ICU 78 (Unicode 17) draws it, read from Intl.Segmenter: a cluster goes on after an emoji and a joiner exactly for these code points (reserved ones included)
_STU_PICTOGRAPHIC = ((0xA9, 0xA9), (0xAE, 0xAE), (0x203C, 0x203C), (0x2049, 0x2049), (0x2122, 0x2122), (0x2139, 0x2139), (0x2194, 0x2199), (0x21A9, 0x21AA),
                     (0x231A, 0x231B), (0x2328, 0x2328), (0x23CF, 0x23CF), (0x23E9, 0x23F3), (0x23F8, 0x23FA), (0x24C2, 0x24C2), (0x25AA, 0x25AB), (0x25B6, 0x25B6),
                     (0x25C0, 0x25C0), (0x25FB, 0x25FE), (0x2600, 0x2604), (0x260E, 0x260E), (0x2611, 0x2611), (0x2614, 0x2615), (0x2618, 0x2618), (0x261D, 0x261D),
                     (0x2620, 0x2620), (0x2622, 0x2623), (0x2626, 0x2626), (0x262A, 0x262A), (0x262E, 0x262F), (0x2638, 0x263A), (0x2640, 0x2640), (0x2642, 0x2642),
                     (0x2648, 0x2653), (0x265F, 0x2660), (0x2663, 0x2663), (0x2665, 0x2666), (0x2668, 0x2668), (0x267B, 0x267B), (0x267E, 0x267F), (0x2692, 0x2697),
                     (0x2699, 0x2699), (0x269B, 0x269C), (0x26A0, 0x26A1), (0x26A7, 0x26A7), (0x26AA, 0x26AB), (0x26B0, 0x26B1), (0x26BD, 0x26BE), (0x26C4, 0x26C5),
                     (0x26C8, 0x26C8), (0x26CE, 0x26CF), (0x26D1, 0x26D1), (0x26D3, 0x26D4), (0x26E9, 0x26EA), (0x26F0, 0x26F5), (0x26F7, 0x26FA), (0x26FD, 0x26FD),
                     (0x2702, 0x2702), (0x2705, 0x2705), (0x2708, 0x270D), (0x270F, 0x270F), (0x2712, 0x2712), (0x2714, 0x2714), (0x2716, 0x2716), (0x271D, 0x271D),
                     (0x2721, 0x2721), (0x2728, 0x2728), (0x2733, 0x2734), (0x2744, 0x2744), (0x2747, 0x2747), (0x274C, 0x274C), (0x274E, 0x274E), (0x2753, 0x2755),
                     (0x2757, 0x2757), (0x2763, 0x2764), (0x2795, 0x2797), (0x27A1, 0x27A1), (0x27B0, 0x27B0), (0x27BF, 0x27BF), (0x2934, 0x2935), (0x2B05, 0x2B07),
                     (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55), (0x3030, 0x3030), (0x303D, 0x303D), (0x3297, 0x3297), (0x3299, 0x3299), (0x1F004, 0x1F004),
                     (0x1F02C, 0x1F02F), (0x1F094, 0x1F09F), (0x1F0AF, 0x1F0B0), (0x1F0C0, 0x1F0C0), (0x1F0CF, 0x1F0D0), (0x1F0F6, 0x1F0FF), (0x1F170, 0x1F171), (0x1F17E, 0x1F17F),
                     (0x1F18E, 0x1F18E), (0x1F191, 0x1F19A), (0x1F1AE, 0x1F1E5), (0x1F201, 0x1F20F), (0x1F21A, 0x1F21A), (0x1F22F, 0x1F22F), (0x1F232, 0x1F23A), (0x1F23C, 0x1F23F),
                     (0x1F249, 0x1F25F), (0x1F266, 0x1F321), (0x1F324, 0x1F393), (0x1F396, 0x1F397), (0x1F399, 0x1F39B), (0x1F39E, 0x1F3F0), (0x1F3F3, 0x1F3F5), (0x1F3F7, 0x1F3FA),
                     (0x1F400, 0x1F4FD), (0x1F4FF, 0x1F53D), (0x1F549, 0x1F54E), (0x1F550, 0x1F567), (0x1F56F, 0x1F570), (0x1F573, 0x1F57A), (0x1F587, 0x1F587), (0x1F58A, 0x1F58D),
                     (0x1F590, 0x1F590), (0x1F595, 0x1F596), (0x1F5A4, 0x1F5A5), (0x1F5A8, 0x1F5A8), (0x1F5B1, 0x1F5B2), (0x1F5BC, 0x1F5BC), (0x1F5C2, 0x1F5C4), (0x1F5D1, 0x1F5D3),
                     (0x1F5DC, 0x1F5DE), (0x1F5E1, 0x1F5E1), (0x1F5E3, 0x1F5E3), (0x1F5E8, 0x1F5E8), (0x1F5EF, 0x1F5EF), (0x1F5F3, 0x1F5F3), (0x1F5FA, 0x1F64F), (0x1F680, 0x1F6C5),
                     (0x1F6CB, 0x1F6D2), (0x1F6D5, 0x1F6E5), (0x1F6E9, 0x1F6E9), (0x1F6EB, 0x1F6F0), (0x1F6F3, 0x1F6FF), (0x1F7DA, 0x1F7FF), (0x1F80C, 0x1F80F), (0x1F848, 0x1F84F),
                     (0x1F85A, 0x1F85F), (0x1F888, 0x1F88F), (0x1F8AE, 0x1F8AF), (0x1F8BC, 0x1F8BF), (0x1F8C2, 0x1F8CF), (0x1F8D9, 0x1F8FF), (0x1F90C, 0x1F93A), (0x1F93C, 0x1F945),
                     (0x1F947, 0x1F9FF), (0x1FA58, 0x1FA5F), (0x1FA6E, 0x1FAFF), (0x1FC00, 0x1FFFD))


def _stu_in(cp: int, ranges: Any) -> bool:
    return any(low <= cp <= high for low, high in ranges)


# Where ICU 78 (Unicode 17, Intl.Segmenter in Node 22) puts a code point in another word class than the general rules below: read off its behaviour, one probe string per code point
_STU_WORD_OVERRIDES: tuple[tuple[str, Any], ...] = (
    ("AHLetter", ((0xB8, 0xB8), (0x2C2, 0x2C5), (0x2D2, 0x2D7), (0x2DE, 0x2DF), (0x2E5, 0x2EB), (0x2ED, 0x2ED), (0x2EF, 0x2FF),
      (0x55A, 0x55C), (0x55E, 0x55E), (0x58A, 0x58A), (0x5F3, 0x5F3), (0x600, 0x605), (0x66B, 0x66B), (0x6DD, 0x6DD),
      (0x70F, 0x70F), (0x890, 0x891), (0x8E2, 0x8E2), (0x109E, 0x109F), (0x19DA, 0x19DA), (0x19DE, 0x19DF), (0x1AA0, 0x1AA6),
      (0x1AA8, 0x1AAD), (0x24B6, 0x24E9), (0xA708, 0xA716), (0xA720, 0xA721), (0xA789, 0xA78A), (0xAA77, 0xAA79), (0xAADE, 0xAADF),
      (0xAB5B, 0xAB5B), (0x110BD, 0x110BD), (0x110CD, 0x110CD), (0x1173A, 0x1173B), (0x1173F, 0x1173F), (0x1F130, 0x1F149), (0x1F150, 0x1F169),
      (0x1F170, 0x1F189),)),
    ("Other", ((0xFE10, 0xFE10), (0xFE14, 0xFE14), (0x1AFF0, 0x1AFF3), (0x1AFF5, 0x1AFFB), (0x1AFFD, 0x1AFFE),)),
    ("Katakana", ((0x3031, 0x3035),)),
    ("MidNum", ((0x66C, 0x66C),)),
    ("Extend", ((0xFF9E, 0xFF9F),)),
)


def _stu_word_class(ch: str) -> str:
    cp = ord(ch)
    if ch in _STU_NEWLINE:
        return "NL"
    if cp == 0x200D:
        return "ZWJ"
    for kind, ranges in _STU_WORD_OVERRIDES:
        if _stu_in(cp, ranges):
            return kind
    category = unicodedata.category(ch)
    if category in ("Mn", "Me", "Mc") or (category == "Cf" and cp != 0x200B) or 0x1F3FB <= cp <= 0x1F3FF:
        return "Extend"
    if ch in _STU_WSPACE:
        return "Space"
    if 0x1F1E6 <= cp <= 0x1F1FF:
        return "RI"
    if _stu_in(cp, _STU_KATAKANA):
        return "Katakana"
    if _stu_in(cp, _STU_HAN_HIRAGANA):
        return "Other"
    if 0xAC00 <= cp <= 0xD7A3:
        return "Hangul"
    if cp == 0x22:
        return "DQ"
    if category == "Lo" and (0x5D0 <= cp <= 0x5EA or 0x5EF <= cp <= 0x5F2 or 0xFB1D <= cp <= 0xFB4F):
        return "HL"
    if category in ("Lu", "Ll", "Lt", "Lm", "Lo", "Nl"):
        return "AHLetter"
    if category == "Nd":
        return "Numeric"
    if category == "Pc" or cp == 0x202F:
        return "ExtendNumLet"
    if ch in _STU_MIDLETTER:
        return "MidLetter"
    if ch in _STU_MIDNUM:
        return "MidNum"
    if ch in _STU_MIDNUMLET:
        return "MidNumLetQ"
    return "Other"


def studio_words(text: str) -> list[str]:
    """Word and space segments of one line of text, in order (they join back to the line)."""
    clusters: list[list[Any]] = []
    for ch in text:
        kind = _stu_word_class(ch)
        if ch == "\n" and clusters and clusters[-1][0] == "\r":
            clusters[-1][0] += ch
            continue
        if kind in ("Extend", "ZWJ") and clusters and clusters[-1][1] != "NL":
            clusters[-1][0] += ch
            clusters[-1][2] = kind == "ZWJ"
        else:
            clusters.append([ch, "Other" if kind in ("Extend", "ZWJ") else kind, kind == "ZWJ"])
    segments: list[str] = []
    current = ""
    letter = ("AHLetter", "HL")
    for i, (chunk, b, _) in enumerate(clusters):
        if i == 0:
            current = chunk
            continue
        a = clusters[i - 1][1]
        before = clusters[i - 2][1] if i >= 2 else None
        after = clusters[i + 1][1] if i + 1 < len(clusters) else None
        glue = False
        if a == "NL" or b == "NL":
            glue = False
        elif clusters[i - 1][2] and _stu_in(ord(chunk[0]), _STU_PICTOGRAPHIC):
            glue = True
        elif a == "Space" and b == "Space" and len(clusters[i - 1][0]) == 1:
            glue = True
        elif a in letter and b in letter:
            glue = True
        elif a in letter and b in ("MidLetter", "MidNumLetQ") and after in letter:
            glue = True
        elif before in letter and a in ("MidLetter", "MidNumLetQ") and b in letter:
            glue = True
        elif a == "HL" and b == "MidNumLetQ" and chunk[0] == "'":
            glue = True
        elif a == "HL" and b == "DQ" and after == "HL":
            glue = True
        elif before == "HL" and a == "DQ" and b == "HL":
            glue = True
        elif a == "Numeric" and b == "Numeric":
            glue = True
        elif (a in letter and b == "Numeric") or (a == "Numeric" and b in letter):
            glue = True
        elif a == "Numeric" and b in ("MidNum", "MidNumLetQ") and after == "Numeric":
            glue = True
        elif before == "Numeric" and a in ("MidNum", "MidNumLetQ") and b == "Numeric":
            glue = True
        elif a == "Katakana" and b == "Katakana":
            glue = True
        elif a == "Hangul" and b == "Hangul" and len(clusters[i - 1][0]) == 1:
            glue = True
        elif a in (*letter, "Numeric", "Katakana", "ExtendNumLet") and b == "ExtendNumLet":
            glue = True
        elif a == "ExtendNumLet" and b in (*letter, "Numeric", "Katakana"):
            glue = True
        elif a == "RI" and b == "RI":
            run, j = 0, i - 1
            while j >= 0 and clusters[j][1] == "RI":
                run += 1
                j -= 1
            glue = run % 2 == 1
        if glue:
            current += chunk
        else:
            segments.append(current)
            current = chunk
    if clusters:
        segments.append(current)
    return segments


def _stu_hangul(cp: int) -> str:
    if 0x1100 <= cp <= 0x115F or 0xA960 <= cp <= 0xA97C:
        return "L"
    if 0x1160 <= cp <= 0x11A7 or 0xD7B0 <= cp <= 0xD7C6:
        return "V"
    if 0x11A8 <= cp <= 0x11FF or 0xD7CB <= cp <= 0xD7FB:
        return "T"
    if 0xAC00 <= cp <= 0xD7A3:
        return "LV" if (cp - 0xAC00) % 28 == 0 else "LVT"
    return ""


# The same for grapheme clusters: Mc marks that do not extend, Prepend characters (they join to what follows), halfwidth voiced marks
_STU_GRAPHEME_OVERRIDES: tuple[tuple[str, Any], ...] = (
    ("Extend", ((0xE33, 0xE33), (0xEB3, 0xEB3), (0xFF9E, 0xFF9F),)),
    ("Prepend", ((0x600, 0x605), (0x6DD, 0x6DD), (0x70F, 0x70F), (0x890, 0x891), (0x8E2, 0x8E2), (0xD4E, 0xD4E), (0x110BD, 0x110BD),
      (0x110CD, 0x110CD), (0x111C2, 0x111C3), (0x1193F, 0x1193F), (0x11941, 0x11941), (0x11A84, 0x11A89), (0x11D46, 0x11D46), (0x11F02, 0x11F02),)),
    ("Other", ((0x102B, 0x102C), (0x1038, 0x1038), (0x1062, 0x1064), (0x1067, 0x106D), (0x1083, 0x1083), (0x1087, 0x108C), (0x108F, 0x108F),
      (0x109A, 0x109C), (0x1A61, 0x1A61), (0x1A63, 0x1A64), (0xAA7B, 0xAA7B), (0xAA7D, 0xAA7D), (0x11720, 0x11721),)),
)


def _stu_grapheme_kind(ch: str) -> str:
    """Extend (joins to what comes before), SpacingMark (the same), Prepend (joins to what follows) or Other."""
    cp = ord(ch)
    for kind, ranges in _STU_GRAPHEME_OVERRIDES:
        if _stu_in(cp, ranges):
            return kind
    category = unicodedata.category(ch)
    if category in ("Mn", "Me", "Mc") or cp in (0x200C, 0x200D) or 0x1F3FB <= cp <= 0x1F3FF or 0xE0020 <= cp <= 0xE007F:
        return "Extend"
    return "Other"


def _stu_control(ch: str, kind: str | None = None) -> bool:
    """A Control character for grapheme clusters: Cc, line and paragraph separators, and format characters that are not joiners, tags or Prepend; nothing joins to it or after it."""
    category = unicodedata.category(ch)
    return category in ("Cc", "Zl", "Zp") or (category == "Cf" and (kind or _stu_grapheme_kind(ch)) == "Other")


def studio_graphemes(text: str) -> list[str]:
    """User-perceived characters of ``text``: a letter with its combining marks, a Hangul syllable, an emoji with its modifiers, joiners and tag characters, a flag (a pair of regional
    indicators), CR LF."""
    out: list[str] = []
    ri_run = 0
    for ch in text:
        cp = ord(ch)
        if ch == "\n" and out and out[-1] == "\r":
            out[-1] += ch
            ri_run = 0
            continue
        kind = _stu_grapheme_kind(ch)
        if out and not _stu_control(ch, kind) and not _stu_control(out[-1][-1]):
            last = out[-1]
            last_cp = ord(last[-1])
            joined = kind in ("Extend", "SpacingMark") or _stu_grapheme_kind(last[-1]) == "Prepend"
            if not joined and last_cp == 0x200D and _stu_in(cp, _STU_PICTOGRAPHIC) and _stu_in(ord(last[0]), _STU_PICTOGRAPHIC):
                joined = True
            if not joined and 0x1F1E6 <= cp <= 0x1F1FF and ri_run % 2 == 1:
                joined = True
            if not joined:
                a, b = _stu_hangul(last_cp), _stu_hangul(cp)
                joined = bool(a and b) and ((a == "L" and b in ("L", "V", "LV", "LVT")) or (a in ("LV", "V") and b in ("V", "T")) or (a in ("LVT", "T") and b == "T"))
            if joined:
                out[-1] = last + ch
                ri_run = ri_run + 1 if 0x1F1E6 <= cp <= 0x1F1FF else 0
                continue
        out.append(ch)
        ri_run = ri_run + 1 if 0x1F1E6 <= cp <= 0x1F1FF else 0
    return out


def studio_text_font(layer: dict[str, Any]) -> str:
    font = layer.get("font", "sans")
    return ("'MS Gothic', " if font == "mono" and layer.get("wrap") else "") + STUDIO_FONTS[font]


def studio_measure(text: str, layer: dict[str, Any]) -> float:
    """A text's width without a browser: 0.65 em for printable ASCII, 1 em for anything else (what core.js assumes when it has no canvas)."""
    total = 0
    for ch in text:
        total = total + (0.65 if " " <= ch <= "~" else 1)
    return total * layer["fontSize"]


def studio_text_layout(layer: dict[str, Any], measure: Any = None) -> list[list[str]]:
    """The lines of a text layer, one list per paragraph. Without ``wrap`` a paragraph is one line; with it, words fill a line up to the layer's width, a long word is cut between
    characters, and spaces at a break are dropped."""
    measure = measure or (lambda text: studio_measure(text, layer))
    paragraphs = layer["text"].replace("\r\n", "\n").replace("\r", "\n").split("\n")
    result: list[list[str]] = []
    for paragraph in paragraphs:
        if not layer.get("wrap") or not paragraph:
            result.append([paragraph])
            continue
        lines: list[str] = []
        line = ""

        def flush() -> None:
            nonlocal line
            lines.append(line.rstrip(" \t"))
            line = ""
        for token in studio_words(paragraph):
            blank = token.strip(" \t") == "" and token != ""
            if not line and lines and blank:
                continue
            if measure(line + token) <= layer["w"]:
                line += token
                continue
            if line:
                flush()
            if lines and blank:
                continue
            if measure(token) <= layer["w"]:
                line = token
                continue
            for glyph in studio_graphemes(token):
                if line and measure(line + glyph) > layer["w"]:
                    flush()
                line += glyph
        if line or not lines:
            lines.append(line)
        result.append(lines)
    return result


def _stu_truthy(value: Any) -> bool:
    """JavaScript truthiness of a JSON value (an empty list or object is true)."""
    return not (value is None or value is False or value == 0 and not isinstance(value, (list, dict)) or value == "")


def _stu_layer_id(layer_id: str) -> str:
    return "-".join(f"{ord(c):x}" for c in layer_id)


def _studio_arrow_svg(layer: dict[str, Any], w: float, h: float) -> str:
    n = js_number
    g = studio_arrow_geometry(w, h, layer.get("headSize", 28), layer.get("headPlacement", "tip"))
    line = g["line"]
    body = f'<line x1="{n(line[0])}" y1="{n(line[1])}" x2="{n(line[2])}" y2="{n(line[3])}" stroke="{layer["stroke"]}" stroke-width="{n(layer["strokeWidth"])}"/>'
    if layer.get("headStyle") == "beginner":
        size = min(layer.get("headSize", 28), w, h)
        x, y = g["points"][0][0] - size, h / 2 - size / 2
        mask = "head-" + _stu_layer_id(layer["id"])
        return body + (f'<svg x="{n(x)}" y="{n(y)}" width="{n(size)}" height="{n(size)}" viewBox="0 0 100 100"><defs><mask id="{mask}" mask-type="alpha" maskUnits="userSpaceOnUse" x="0" y="0" '
                       'width="100" height="100"><text x="50" y="50" text-anchor="middle" dominant-baseline="central" font-family="\'Noto Color Emoji\', \'Segoe UI Emoji\', \'Apple Color Emoji\', sans-serif" '
                       f'font-size="90" transform="rotate(-90 50 50)">🔰</text></mask></defs><rect width="100" height="100" fill="#000000" mask="url(#{mask})"/></svg>')
    return body + f'<polygon points="{" ".join(",".join(n(c) for c in p) for p in g["points"])}" fill="{layer["stroke"]}"/>'


def _studio_clock_svg(layer: dict[str, Any], w: float, h: float) -> str:
    n = js_number
    cx, cy = w / 2, h / 2
    r = max(0.1, min(w, h) / 2 - layer["strokeWidth"])
    ink = layer["stroke"]

    def point(angle: float, k: float) -> list[float]:
        return [cx + studio_sin(angle) * r * k, cy - studio_cos(angle) * r * k]

    def line_of(p: list[float], q: list[float], width: float) -> str:
        return f'<line x1="{n(p[0])}" y1="{n(p[1])}" x2="{n(q[0])}" y2="{n(q[1])}" stroke="{ink}" stroke-width="{n(width)}"/>'

    body = f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{layer["fill"]}" stroke="{ink}" stroke-width="{n(layer["strokeWidth"])}"/>'
    for i in range(12):
        body += line_of(point(i * math.pi / 6, 0.85), point(i * math.pi / 6, 0.96), layer["strokeWidth"])
    return body + (line_of([cx, cy], point(((layer["hour"] % 12) + layer["minute"] / 60) * math.pi / 6, 0.52), layer["strokeWidth"] * 1.5)
                   + line_of([cx, cy], point(layer["minute"] * math.pi / 30, 0.76), layer["strokeWidth"]))


def _studio_heatmap_svg(layer: dict[str, Any], w: float, h: float) -> str:
    """🌡️ The cells, their values (``labels``), the axis labels and the range line. A heatmap without ``xlabels`` or ``ylabels`` (absent or null)
    draws no label on that axis, and a cell's title names only the labels there are (``y / x: value``, ``y: value``, ``x: value`` or ``value``)."""
    n = js_number
    xlabels, ylabels = layer.get("xlabels"), layer.get("ylabels")
    left, top, right, bottom = 90, 28, 24, 56
    cw = max(1, w - left - right) / len(layer["z"][0])
    ch = max(1, h - top - bottom) / len(layer["z"])
    parts = []
    for y, row in enumerate(layer["z"]):
        for x, v in enumerate(row):
            where = [js_string(labels[i]) for labels, i in ((ylabels, y), (xlabels, x)) if labels is not None]
            title = (" / ".join(where) + ": " if where else "") + ("欠測" if v is None else js_string(v))
            parts.append(f'<rect x="{n(left + x * cw)}" y="{n(top + y * ch)}" width="{n(cw)}" height="{n(ch)}" fill="{studio_heat_color(v, layer["low"], layer["high"], layer.get("levels", 0), layer.get("palette", _STU_UNDEFINED))}">'
                         f'<title>{studio_escape(title)}</title></rect>')
            if _stu_truthy(layer.get("labels")) and cw >= 35 and ch >= 24 and v is not None:
                parts.append(f'<text x="{n(left + (x + 0.5) * cw)}" y="{n(top + (y + 0.5) * ch)}" text-anchor="middle" dominant-baseline="central" font-family="Meiryo,sans-serif" font-size="12" '
                             f'fill="#111827" stroke="#FFFFFF" stroke-width="2" paint-order="stroke">{studio_escape(v)}</text>')
        if ylabels is not None:
            parts.append(f'<text x="{n(left - 10)}" y="{n(top + (y + 0.5) * ch)}" text-anchor="end" dominant-baseline="central" font-family="Meiryo,sans-serif" font-size="12">'
                         f'{studio_escape(ylabels[y])}</text>')
    for x in range(len(layer["z"][0]) if xlabels is not None else 0):
        parts.append(f'<text x="{n(left + (x + 0.5) * cw)}" y="{n(h - bottom + 20)}" text-anchor="middle" font-family="Meiryo,sans-serif" font-size="12">{studio_escape(xlabels[x])}</text>')
    steps = f'{n(layer["levels"])}段階' if layer.get("levels") else "連続色"
    parts.append(f'<text x="{n(left)}" y="{n(h - 5)}" font-family="Meiryo,sans-serif" font-size="12">{studio_escape(layer["low"])} → {studio_escape(layer["high"])} ・ {steps} ・ 欠測は透明</text>')
    return "".join(parts)


def studio_layer_svg(layer: dict[str, Any], image_source: Any = None) -> str:
    """One layer as SVG: a group at the layer's place, angle and opacity."""
    n = js_number
    body = ""
    kind, w, h = layer["kind"], layer["w"], layer["h"]
    if kind in ("rect", "ellipse", "triangle"):
        attrs = f'fill="{layer["fill"]}" stroke="{layer["stroke"]}" stroke-width="{n(layer["strokeWidth"])}"'
        if kind == "rect":
            body = f'<rect width="{n(w)}" height="{n(h)}" {attrs}/>'
        elif kind == "ellipse":
            body = f'<ellipse cx="{n(w / 2)}" cy="{n(h / 2)}" rx="{n(w / 2)}" ry="{n(h / 2)}" {attrs}/>'
        else:
            body = f'<polygon points="{n(w / 2)},0 {n(w)},{n(h)} 0,{n(h)}" {attrs}/>'
    elif kind == "text":
        lines = [line for paragraph in studio_text_layout(layer) for line in paragraph]
        body = (f'<text xml:space="preserve" fill="{layer["fill"]}" font-family="{studio_text_font(layer)}" font-size="{n(layer["fontSize"])}" font-weight="{"700" if layer.get("bold") else "400"}"{' font-style="italic"' if layer.get("italic") else ""} '
                'dominant-baseline="text-before-edge">'
                + "".join(f'<tspan x="0" y="{n(i * layer["fontSize"] * 1.3)}">{studio_escape(line)}</tspan>' for i, line in enumerate(lines)) + "</text>")
    elif kind == "image":
        source = image_source(layer) if image_source else layer["src"]
        body = studio_image_svg(layer, studio_escape(source), _stu_layer_id(layer["id"]))
    elif kind == "arrow":
        body = _studio_arrow_svg(layer, w, h)
    elif kind == "clock":
        body = _studio_clock_svg(layer, w, h)
    elif kind == "heatmap":
        body = _studio_heatmap_svg(layer, w, h)
    if layer.get("mono") and kind in ("text", "image"):
        mask = "ink-" + _stu_layer_id(layer["id"])
        body = (f'<defs><mask id="{mask}" mask-type="alpha" maskUnits="userSpaceOnUse" x="0" y="0" width="{n(w)}" height="{n(h)}">{body}</mask></defs>'
                f'<rect width="{n(w)}" height="{n(h)}" fill="{layer["fill"]}" mask="url(#{mask})"/>')
    return (f'<g data-layer="{studio_escape(layer["id"])}" transform="translate({n(layer["x"])} {n(layer["y"])}) rotate({n(layer["rotation"])} {n(w / 2)} {n(h / 2)})" '
            f'opacity="{n(layer["opacity"])}">{body}</g>')


def studio_svg(scene: Any, image_source: Any = None, scale: Any = 1) -> str:
    """The whole scene as one SVG, drawn at ``scale`` times its size; every output (SVG, PNG, Base64) comes from this one function."""
    studio_validate(scene)
    size = studio_output_size(scene, scale)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size["width"]}" height="{size["height"]}" viewBox="0 0 {js_number(scene["width"])} {js_number(scene["height"])}">'
            f'<rect width="{js_number(scene["width"])}" height="{js_number(scene["height"])}" fill="{scene["background"]}"/>'
            + "".join(studio_layer_svg(layer, image_source) for layer in scene["layers"]) + "</svg>")


class StudioHistory:
    """Up to 40 states of a scene and where you are in them; a new edit drops the states you had undone, an edit that changes nothing is not recorded."""

    def __init__(self, scene: Any) -> None:
        self.items = [studio_validate(scene)]
        self.index = 0

    @property
    def current(self) -> dict[str, Any]:
        return studio_clone(self.items[self.index])

    def commit(self, scene: Any) -> None:
        following = studio_validate(scene)
        if js_json(following) == js_json(self.items[self.index]):
            return
        self.items = self.items[:self.index + 1] + [following]
        if len(self.items) > 40:
            self.items.pop(0)
        self.index = len(self.items) - 1

    def undo(self) -> dict[str, Any]:
        self.index = max(0, self.index - 1)
        return self.current

    def redo(self) -> dict[str, Any]:
        self.index = min(len(self.items) - 1, self.index + 1)
        return self.current


def _studio_workspace_size(text: str) -> int:
    size = len(text.encode("utf-8", "replace"))
    _stu_need(size <= STUDIO_WORKSPACE_MAX_BYTES, "作業履歴は32MiB以下にしてください。履歴を整理して再保存できます")
    return size


def studio_workspace_text(history: StudioHistory) -> str:
    """The whole history (every state with its images) and the position in it as one JSON text of at most 32 MiB."""
    _stu_need(len(history.items) >= 1 and len(history.items) <= 40 and isinstance(history.index, int) and 0 <= history.index < len(history.items), "作業履歴の形式が不正です")
    head = '{"schema":' + js_json(STUDIO_WORKSPACE_SCHEMA) + ',"items":['
    tail = "],\"index\":" + js_number(history.index) + "}"
    total = _studio_workspace_size(head) + _studio_workspace_size(tail)
    parts = [head]
    for i, item in enumerate(history.items):
        part = ("," if i else "") + js_json(studio_validate(item))
        total += _studio_workspace_size(part)
        _stu_need(total <= STUDIO_WORKSPACE_MAX_BYTES, "作業履歴は32MiB以下にしてください。履歴を整理して再保存できます")
        parts.append(part)
    parts.append(tail)
    return "".join(parts)


def studio_workspace_history(text: Any) -> StudioHistory:
    """The history written by ``studio_workspace_text``; every state is validated, and any damage refuses the whole file."""
    _stu_need(isinstance(text, str), "作業履歴の形式が不正です")
    _studio_workspace_size(text)
    record = studio_parse(text)
    _stu_need(isinstance(record, dict) and record.get("schema") == STUDIO_WORKSPACE_SCHEMA and isinstance(record.get("items"), list) and 1 <= len(record["items"]) <= 40
              and _js_int(record.get("index")) and 0 <= record["index"] < len(record["items"]), "作業履歴の形式が不正です")
    states = [studio_validate(item) for item in record["items"]]
    history = StudioHistory(states[0])
    history.items = states
    history.index = int(record["index"])
    return history


STUDIO_FILL, STUDIO_STROKE, STUDIO_BACKGROUND = "#18a7a1", "#183c42", "#F8F7F2"


def studio_blank() -> dict[str, Any]:
    """An empty 1280 x 720 px scene."""
    return {"schema": STUDIO_SCHEMA, "width": 1280, "height": 720, "background": STUDIO_BACKGROUND, "layers": []}


def studio_base_layer(kind: str, layer_id: str, x: Any = 80, y: Any = 80, w: Any = 180, h: Any = 120) -> dict[str, Any]:
    return {"id": layer_id, "kind": kind, "name": kind, "x": x, "y": y, "w": w, "h": h, "rotation": 0, "opacity": 1}


def studio_text_layer(text: str, layer_id: str, x: Any, y: Any, fill: str = STUDIO_FILL, font: str = "sans", mono: bool = True, wrap: bool = False) -> dict[str, Any]:
    """A text stamp sized to its text (48 px, at most 700 px wide), as the studio places it."""
    size = 48
    lines = text.split("\n")
    layer = studio_base_layer("text", layer_id, x, y, min(700, max(120, max(len(s) for s in lines) * size)), max(70, len(lines) * size * 1.3))
    layer.update({"name": "文字 / " + text[:12], "text": text, "fill": fill, "fontSize": size, "font": font, "mono": mono, "wrap": wrap})
    return layer


def studio_place(tool: str, layer_id: str, x: Any, y: Any, *, fill: str = STUDIO_FILL, stroke: str = STUDIO_STROKE, outline: bool = False, text: str = "", font: str = "sans",
                 arrow_style: str = "beginner", arrow_placement: str = "tip", clock_time: str = "10:10", mono: bool = True, wrap: bool = False) -> dict[str, Any]:
    """The layer a click puts on the canvas for a tool: ``rect``, ``ellipse``, ``triangle``, ``text`` (or ``stamp``), ``arrow`` or ``clock``."""
    if tool in ("text", "stamp"):
        return studio_text_layer(text, layer_id, x, y, fill, font, mono, wrap)
    if tool == "arrow":
        layer = studio_base_layer("arrow", layer_id, x, y, 200, 80)
        layer.update({"name": "直線＋矢羽根", "fill": fill, "stroke": stroke, "strokeWidth": 4, "headSize": 28, "headPlacement": arrow_placement, "headStyle": arrow_style})
        return layer
    if tool == "clock":
        hour, minute = (int(part) for part in clock_time.split(":"))
        layer = studio_base_layer("clock", layer_id, x, y, 160, 160)
        layer.update({"name": "時計 " + clock_time, "hour": hour, "minute": minute, "fill": fill, "stroke": stroke, "strokeWidth": 3})
        return layer
    if tool not in ("rect", "ellipse", "triangle"):
        raise StudioError("道具が不正です")
    layer = studio_base_layer(tool, layer_id, x, y)
    layer.update({"name": {"rect": "四角", "ellipse": "丸", "triangle": "三角"}[tool], "fill": "none" if outline else fill, "stroke": stroke, "strokeWidth": 3})
    return layer


def studio_matrix_layer(source: Any, layer_id: str, scene_width: Any = 1280, scene_height: Any = 720) -> dict[str, Any]:
    """A heatmap layer for a numeric matrix or a Plotly heatmap figure; the figure itself stays in ``source``."""
    layer = studio_base_layer("heatmap", layer_id, 80, 100, min(1050, scene_width - 100), min(480, scene_height - 120))
    layer.update({"name": "ヒートマップ", **studio_matrix(source), "source": studio_clone(source)})
    return layer


def studio_image_layer(src: str, pixel_width: int, pixel_height: int, layer_id: str, scene_width: Any = 1280, name: str = "取り込み画像") -> dict[str, Any]:
    """A photo layer for an embedded PNG: 65% of the scene wide at most 700 px, keeping the photo's proportions, kept exactly (no mosaic) until told otherwise."""
    w = min(700, scene_width * 0.65)
    layer = studio_base_layer("image", layer_id, 80, 90, w, w * pixel_height / pixel_width)
    layer.update({"name": name, "src": src, "cell": 1, "levels": 256, "sampling": "pixelated", "mono": False})
    return layer


def studio_demo_scene() -> dict[str, Any]:
    """The example of stamps and a heatmap (the numbers are invented for the picture)."""
    scene = studio_blank()
    text = lambda layer_id, name, value, x, y, w, h, size, fill: {**studio_base_layer("text", layer_id, x, y, w, h), "name": name, "text": value, "fill": fill, "fontSize": size}
    scene["layers"] = [
        text("title", "タイトル", "小さな部品から、大きな表現へ。", 64, 40, 900, 60, 38, "#163B3B"),
        text("subtitle", "サブタイトル", "STAMP / COLOR / MATRIX     —     Ironmate Image Studio", 68, 105, 900, 40, 17, "#56766D"),
        {**studio_base_layer("rect", "card", 68, 178, 1144, 430), "name": "白いカード", "fill": "#FFFFFF", "stroke": "#D6DFD2", "strokeWidth": 1},
        {**studio_base_layer("heatmap", "matrix", 90, 220, 680, 350), "name": "色の行列",
         **studio_matrix({"z": [[2, 3, 4, 6, 8, 9, 10], [1, 3, 5, 7, 9, None, 12], [2, 4, 6, 8, 10, 12, 14], [0, 2, 5, 8, 11, 14, 16]], "x": ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"], "y": ["A", "B", "C", "D"]})},
        {**studio_base_layer("triangle", "triangle", 890, 264, 170, 150), "name": "三角のスタンプ", "fill": "none", "stroke": "#EFBE4C", "strokeWidth": 7},
        text("emoji", "絵文字スタンプ", "🌱", 910, 294, 140, 90, 70, "#163B3B"),
        text("custom", "カスタム文字", "色を置く。\nかたちが生まれる。", 840, 445, 320, 100, 25, "#163B3B"),
        text("footer", "フッター", "01  COMPOSE                         02  EXPLORE COLOR                         03  EXPORT", 70, 646, 1100, 35, 14, "#71887C"),
    ]
    return scene


def studio_stamp_demo_scene() -> dict[str, Any]:
    """The example of a clock, an arrow with a head in the middle, a face and emoji, all kept as shapes and text."""
    scene = studio_blank()
    mono = lambda layer_id, value, x, y, w, h, size, fill: {**studio_base_layer("text", layer_id, x, y, w, h), "id": layer_id, "name": value, "text": value, "fontSize": size, "fill": fill, "mono": True}
    scene["layers"] = [
        mono("title", "STAMP LAB / 色を変えて、重ねる。", 60, 45, 1160, 70, 38, "#163B3B"),
        {**studio_base_layer("rect", "card", 60, 150, 1160, 420), "name": "カード", "fill": "#FFFFFF", "stroke": "#D6DFD2", "strokeWidth": 1},
        {**studio_base_layer("clock", "clock", 100, 210, 230, 230), "name": "10:10の時計", "hour": 10, "minute": 10, "fill": "#F8F7F2", "stroke": "#087D79", "strokeWidth": 4},
        {**studio_base_layer("arrow", "arrow", 390, 260, 230, 80), "name": "直線＋中央の矢羽根", "headSize": 40, "headPlacement": "middle", "headStyle": "beginner", "fill": "#EFBE4C", "stroke": "#D59C22",
         "strokeWidth": 6},
        mono("face", "(・∀・)", 710, 225, 450, 105, 68, "#D05B78"),
        mono("emoji", "🌱", 750, 365, 160, 130, 100, "#087D79"),
        mono("emoji2", "❤️", 990, 365, 180, 130, 100, "#D05B78"),
        mono("footer", "CLOCK     →     LINE + TRIANGLE     →     TEXT / EMOJI / KAOMOJI", 65, 635, 1150, 50, 18, "#56766D"),
    ]
    return scene


def studio_png_decode(data: bytes) -> tuple[int, int, bytes]:
    """Width, height and RGBA bytes of a PNG: 8 bits a sample, not interlaced (what a browser writes and what the studio embeds); anything else is refused."""
    from pswlib.cacherecycle import UnsupportedPNG, png_decode

    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise StudioError("PNGではありません")
    from pswlib.image_tools import IMAGE_MAX_PIXELS   # 🔍 the comparison's limit, one number for both

    try:
        return png_decode(data, max_pixels=IMAGE_MAX_PIXELS)
    except UnsupportedPNG as exc:
        raise StudioError("8ビット・非インターレースの4MP以下のPNGに対応しています") from exc
    except ValueError as exc:
        raise StudioError("PNGが壊れています") from exc


def studio_png_encode(width: int, height: int, rgba: bytes) -> bytes:
    """RGBA bytes as a PNG (8 bits, no interlace, no filter)."""
    from pswlib.cacherecycle import png_encode

    try:
        return png_encode(width, height, rgba)
    except ValueError as exc:
        raise StudioError("PNGの大きさが合いません") from exc


def studio_image_source(scene: dict[str, Any]) -> Any:
    """For ``studio_svg``: each image layer's PNG after its own mosaic (cell and levels), made from the embedded original; layers that keep every pixel pass their image through.
    ✂️ A cropped layer's mosaic is made inside the crop's pixels (``studio_crop_rect``): its blocks start at the crop's corner and the rest of the original is left as it is, unseen."""
    cache: dict[tuple[Any, ...], str] = {}

    def source(layer: dict[str, Any]) -> str:
        if layer["cell"] == 1 and layer["levels"] == 256:
            return layer["src"]
        key: tuple[Any, ...] = (layer["src"], layer["cell"], layer["levels"], js_json(studio_image_effects(layer)["crop"]))
        if key not in cache:
            width, height, rgba = studio_png_decode(base64.b64decode(layer["src"].split(",", 1)[1]))
            x, y, w, h = studio_crop_rect(layer, width, height)
            part = studio_mosaic_rgba(b"".join(rgba[(j * width + x) * 4:(j * width + x + w) * 4] for j in range(y, y + h)), w, h, layer["cell"], layer["levels"])
            out = bytearray(rgba)
            for j in range(h):
                out[((y + j) * width + x) * 4:((y + j) * width + x + w) * 4] = part[j * w * 4:(j + 1) * w * 4]
            cache[key] = "data:image/png;base64," + base64.b64encode(studio_png_encode(width, height, bytes(out))).decode("ascii")
        return cache[key]
    return source


def studio_render(scene: Any, scale: Any = 1) -> str:
    """The SVG of a scene as the CLI makes it: validated, images mosaicked as their layers ask."""
    checked = studio_validate(scene)
    return studio_svg(checked, studio_image_source(checked), scale)


def _studio_write(path: Path | None, text: str, force: bool) -> None:
    if path is None:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return
    if path.exists() and not force:
        raise StudioError("出力ファイルが既にあります。置き換えるには --force を付けてください")
    path.write_text(text, encoding="utf-8")


def _studio_main(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    """Render/check an editable scene or encode PNG bytes for hand-off. Exit 2 on a bad input."""
    try:
        if args.studio_render:
            text = args.studio_render.read_text(encoding="utf-8")
            _stu_need(len(text.encode("utf-8")) <= 20_000_000, "JSONは20MB以下にしてください")
            scene = studio_parse(text)
            out = js_json(studio_validate(scene), 2) if args.format == "json" else studio_render(scene, args.scale)
            _studio_write(args.output, out, args.force)
        else:
            payload = studio_png_payload(args.studio_base64.read_bytes())
            _studio_write(args.output, payload["dataUri"] if args.data_uri else payload["base64"], args.force)
    except (StudioError, ValueError, OSError, UnicodeError, ArithmeticError) as error:
        _say("⛔", f"invalid studio input: {error}")
        return 2
    return 0


# --- Image studio page: the Ironmate editor, in the page (memory only) ---------------------------------------------------------------------
# The scene, its checks, the SVG and the history are the functions above; ``imagestudio.js`` is their twin (Ironmate's own studio/core.js has the same behaviour) with the editor on top:
# tools, layers, an inspector, PNG/SVG/Base64/JSON export and the workspace history. Nothing is sent or saved by the page itself.

STUDIO_EMOJI = ("❤️", "😊", "🌱", "📊", "✨", "📌", "🔰")
STUDIO_KAOMOJI = ("(・∀・)", "(｡•̀ᴗ-)✧", "٩(๑❛ᴗ❛๑)۶")
STUDIO_TOOLS = (("select", "↖ Select"), ("rect", "▭ Rectangle"), ("ellipse", "◯ Ellipse"), ("triangle", "△ Triangle"), ("text", "T Text"), ("stamp", "✦ Stamp"), ("arrow", "→ Arrow"), ("clock", "◷ Clock"))


def imagestudio_html() -> str:
    """The image studio as semantic HTML: a canvas, tools, style, layers, an inspector, ways to add images and matrices, canvas size, export and the history. ``data-is`` names every control for the script."""
    number = lambda name, label, **attrs: (f'<label>{label}<input class="ui-input" type="number" data-is="{name}" disabled'
                                           + "".join(f' {k}="{v}"' for k, v in attrs.items()) + "></label>")
    button = lambda name, label, disabled=False: f'<button class="ui-button" type="button" data-is="{name}"{" disabled" if disabled else ""}>{label}</button>'
    tools = "".join(f'<label><input type="radio" name="is-tool" value="{value}"{" checked" if value == "select" else ""}> {escape(label)}</label>' for value, label in STUDIO_TOOLS)
    stamps = "".join(f'<button class="ui-button" type="button" data-stamp="{escape(s, quote=True)}">{escape(s)}</button>' for s in (*STUDIO_EMOJI, *STUDIO_KAOMOJI))
    return ('<section class="ui-panel ui-tool ui-imagestudio" id="imagestudio" data-ui-imagestudio><h2>Image studio</h2>'
            '<p class="ui-muted">Layer shapes, text, photos and heatmaps. The scene stays in this page.</p>'
            '<p class="ui-is-status" role="status" aria-live="polite" data-is="status">Starting.</p>'
            '<div class="ui-is-board" data-is="board" tabindex="0" role="group" aria-label="Canvas: press to place or select, drag to move, arrow keys nudge"></div>'
            f'<div class="ui-is-bar">{button("undo", "Undo", True)}{button("redo", "Redo", True)}{button("blank", "New canvas")}<output data-is="size">1280 × 720 px</output></div>'
            '<h3 id="is-tools-title">Tools</h3>'
            f'<fieldset class="ui-is-bar"><legend>Press the canvas to place</legend>{tools}</fieldset>'
            f'<div class="ui-is-layers">{stamps}</div><p class="ui-muted" data-is="stampnote">Pick a stamp, then press the canvas.</p>'
            '<label>Text or custom stamp<textarea class="ui-input" data-is="text" rows="2" spellcheck="false">Hello</textarea></label>'
            '<div class="ui-is-bar"><label>Fill <input type="color" data-is="fill" value="#18a7a1"></label><label>Line <input type="color" data-is="stroke" value="#183c42"></label>'
            '<label><input type="checkbox" data-is="outline"> Outline only</label><label>Clock time <input class="ui-input" type="time" data-is="clock" value="10:10"></label></div>'
            '<h3>Layers</h3><div class="ui-is-layers" data-is="layers"></div>'
            f'<div class="ui-is-bar">{button("duplicate", "Duplicate", True)}{button("delete", "Delete", True)}{button("front", "Forward", True)}{button("back", "Backward", True)}'
            f'{button("custom", "Use as stamp", True)}</div>'
            '<h3 data-is="selection">Select a layer</h3><div class="ui-is-grid">'
            + number("x", "X px") + number("y", "Y px") + number("w", "Width px", min="1") + number("h", "Height px", min="1")
            + number("rotation", "Rotation °", min="-360", max="360") + number("opacity", "Opacity", min="0", max="1", step="0.05") + number("fontsize", "Font size px", min="4", max="512") + '</div>'
            '<div class="ui-is-bar"><label>Font <select class="ui-input" data-is="fontfamily" disabled><option value="sans">Standard</option><option value="mono">Monospace (ASCII art)</option>'
            '<option value="sans-serif">Gothic (Noto Sans JP)</option><option value="serif">Mincho (Noto Serif JP)</option><option value="Times New Roman">Times New Roman</option></select></label>'
            '<label><input type="checkbox" data-is="mono" disabled> Draw text and images in one colour</label>'
            '<label>Arrow head <select class="ui-input" data-is="arrowstyle" disabled><option value="beginner">🔰 in black</option><option value="triangle">Triangle</option></select></label>'
            '<label>Head place <select class="ui-input" data-is="arrowplacement" disabled><option value="tip">Tip</option><option value="middle">Middle</option></select></label>'
            '<label>Image scaling <select class="ui-input" data-is="sampling" disabled><option value="pixelated">Keep the dots</option><option value="smooth">Smooth</option></select></label></div>'
            '<div class="ui-is-grid"><label>Mosaic cell <output data-is="cellout">1 px</output><input type="range" data-is="cell" min="1" max="128" value="1" disabled></label>'
            '<label>Colour levels <output data-is="levelsout">256</output><input type="range" data-is="levels" min="2" max="256" value="256" disabled></label>'
            '<label>🌫️ Blur <output data-is="blurout">0 px</output><input type="range" data-is="blur" min="0" max="64" value="0" disabled></label></div>'
            '<div class="ui-is-grid">' + number("cropx", "✂️ Left %", min="0", max="99", step="any") + number("cropy", "✂️ Top %", min="0", max="99", step="any")
            + number("cropw", "✂️ Width %", min="1", max="100", step="any") + number("croph", "✂️ Height %", min="1", max="100", step="any") + '</div>'
            f'<div class="ui-is-bar">{button("cropreset", "↩️ Whole picture", True)}</div>'
            f'<div class="ui-is-bar"><label><input type="checkbox" data-is="labels" checked disabled> Number labels</label>{button("continuous", "Heatmap in continuous colour", True)}{button("apply", "Apply text and colours", True)}</div>'
            '<p class="ui-muted">Images are recomputed from the kept original; a mosaic never invents lost detail. ✂️ Crop, then mosaic, then 🌫️ blur: the box takes the cropped part, the picture keeps its size.</p>'
            '<h3>Add</h3><div class="ui-is-bar"><label>Photo or image <input class="ui-is-file" type="file" accept="image/png,image/jpeg,image/webp" data-is="file"></label>'
            f'{button("paste", "Paste an image")}</div>'
            '<label>PNG, JPEG or WebP as Base64 or a data URI<textarea class="ui-input" data-is="b64in" rows="2" spellcheck="false"></textarea></label>'
            f'<div class="ui-is-bar">{button("b64import", "Add the Base64 image")}</div>'
            '<label>Numbers (rows, or a Plotly heatmap)<textarea class="ui-input" data-is="matrix" rows="2" spellcheck="false">[[0,1,2,3],[3,2,1,0],[1,null,2,3]]</textarea></label>'
            f'<div class="ui-is-bar">{button("heatmap", "Add a heatmap")}<label>Matrix file <input class="ui-is-file" type="file" accept=".json,application/json" data-is="matrixfile"></label></div>'
            '<h3>Canvas</h3><div class="ui-is-bar">' + button("demo", "Example: stamps and a heatmap") + button("stampdemo", "Example: clock, arrow, face") + '</div>'
            '<div class="ui-is-bar"><label>Background <input type="color" data-is="background" value="#f8f7f2"></label><label><input type="checkbox" data-is="transparent"> Transparent</label>'
            '<label>Width px <input class="ui-input" type="number" data-is="width" min="64" max="4096" value="1280"></label><label>Height px <input class="ui-input" type="number" data-is="height" min="64" max="4096" value="720"></label>'
            f'{button("resize", "Apply size")}</div>'
            '<h3 id="is-export-title">Export</h3><div class="ui-is-bar"><label>Scale <select class="ui-input" data-is="scale"><option value="1">1×</option><option value="2">2×</option><option value="4">4×</option><option value="8">8×</option></select></label>'
            f'{button("svg", "Save SVG")}{button("png", "Save PNG")}{button("base64", "PNG as Base64")}</div>'
            '<details data-is="b64panel"><summary>Base64 for hand-off</summary><p class="ui-muted">The PNG as standard Base64. The image and the scene are not sent anywhere.</p>'
            '<label>Form <select class="ui-input" data-is="b64mode"><option value="dataUri">PNG data URI</option><option value="base64">Base64 only</option></select></label>'
            '<textarea class="ui-input" data-is="b64text" rows="6" readonly aria-label="Base64 image"></textarea><p class="ui-muted" role="status" data-is="b64status"></p>'
            f'<div class="ui-is-bar">{button("b64copy", "Copy")}{button("b64save", "Save as text")}</div></details>'
            '<h3>Scene and history</h3><div class="ui-is-bar">' + button("jsonsave", "Save the scene as JSON")
            + '<label>Open a scene <input class="ui-is-file" type="file" accept=".json,application/json" data-is="jsonopen"></label></div>'
            '<div class="ui-is-bar">' + button("wssave", "Save the history") + '<label>Open a history <input class="ui-is-file" type="file" accept=".json,application/json" data-is="wsopen"></label></div>'
            '<details><summary>History (up to 40 states)</summary><ol class="ui-is-history" data-is="history" aria-label="History"></ol>' + button("trim", "Keep only the current state")
            + '<p class="ui-muted">A history file can hold your images. Check it before you share it.</p></details></section>')


def _studio_js_constants() -> str:
    """The constants ``imagestudio.js`` shares with the Python above, written from them so the two cannot drift."""
    return (f"export const SCHEMA={json.dumps(STUDIO_SCHEMA)},WORKSPACE_SCHEMA={json.dumps(STUDIO_WORKSPACE_SCHEMA)},WORKSPACE_MAX_BYTES={STUDIO_WORKSPACE_MAX_BYTES},PALETTE={json.dumps(list(STUDIO_PALETTE))},FONTS={json.dumps(STUDIO_FONTS)};\n"
            f"export const FILL={json.dumps(STUDIO_FILL)},STROKE={json.dumps(STUDIO_STROKE)},BACKGROUND={json.dumps(STUDIO_BACKGROUND)};\n"
            f"const WSPACE={json.dumps(_STU_WSPACE)},MIDLETTER={json.dumps(_STU_MIDLETTER)},MIDNUM={json.dumps(_STU_MIDNUM)},MIDNUMLET={json.dumps(_STU_MIDNUMLET)},NEWLINE={json.dumps(_STU_NEWLINE)};\n"
            f"const KATAKANA={json.dumps(_STU_KATAKANA)},HAN_HIRAGANA={json.dumps(_STU_HAN_HIRAGANA)},PICTOGRAPHIC={json.dumps(_STU_PICTOGRAPHIC)};\n"
            f"const WORD_OVERRIDES={json.dumps(_STU_WORD_OVERRIDES)},GRAPHEME_OVERRIDES={json.dumps(_STU_GRAPHEME_OVERRIDES)};\n")


# ⬇️ The shared helpers, imported after the definitions above: importing this module first then finishes it before
# pysaiyanweboo (which imports it back for imagestudio.js) asks for its names.
from pysaiyanweboo import (
    _PART_HEX6,
    _element_id,
    _finite_number,
    _json_finite_float,
    _json_nonfinite,
    _math_round,
    _say,
    _spec_text,
)
