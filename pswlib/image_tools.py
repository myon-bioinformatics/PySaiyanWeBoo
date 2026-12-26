"""Image tools: the PNG/Base64 size estimator, strict image ingress, image comparison and the image digest,
split out of pysaiyanweboo.py (#717, Phase 2 of #711).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.image_tools``. The shared
helpers stay in pysaiyanweboo; the studio's PNG reader and writer are ``pswlib.studio``'s.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
import struct
import time
import zlib
from collections import Counter
from html import escape
from typing import Any, Sequence



# 📏 Downscale / size estimator for PNG and Base64 payloads (transferred from Ironmate's ironlib/size_estimate.py).
_SIZE_EST_PNG_OVERHEAD = 8 + 25 + 12 + 12
_SIZE_EST_ANALYZE_LIMIT = 2048 * 2048


def _se_png_signals(data: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {"format": "png"}
    pos, idat, other = 8, 0, 0
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR" and length == 13:
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            out.update(width=w, height=h, bit_depth=depth, color_type=color, interlaced=bool(interlace))
        elif kind == b"PLTE":
            out["palette_size"] = length // 3
        elif kind == b"tRNS":
            out["trns"] = True
        elif kind == b"tEXt" and body.startswith(b"ironmate\x00"):
            out["ironmate_meta"] = True
            out["ironmate_meta_bytes"] = 12 + length
        if kind == b"IDAT":
            idat += length
        else:
            other += 12 + length
        pos += 12 + length
        if kind == b"IEND":
            break
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(out.get("color_type"), 4)
    if "width" in out:
        raw = out["height"] * (1 + math.ceil(out["width"] * channels * out["bit_depth"] / 8))
        out.update(idat_bytes=idat, raw_bytes=raw, compression_ratio=round(idat / raw, 4) if raw else None,
                   chunk_overhead_bytes=other + 8)
    return out


def _se_jpeg_signals(data: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {"format": "jpeg"}
    i = 2
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        seg = data[i + 4:i + 2 + length]
        if marker == 0xE1 and seg.startswith(b"Exif\0\0"):
            out["exif_bytes"] = length
        elif marker == 0xDB and len(seg) >= 65 and seg[0] == 0 and "quality_estimate" not in out:
            avg = sum(seg[1:65]) / 64
            scale = avg / 57.6250 * 100
            out["quality_estimate"] = max(1, min(100, round(100 - scale / 2 if scale <= 100 else 5000 / scale)))
        elif marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w, n = struct.unpack(">HHB", seg[1:6])
            factors = [seg[7 + 3 * c] for c in range(n)]
            out.update(width=w, height=h, components=n, progressive=marker in (0xC2, 0xC6, 0xCA, 0xCE))
            if n == 3:
                out["subsampling"] = {0x11: "4:4:4", 0x21: "4:2:2", 0x22: "4:2:0", 0x12: "4:4:0"}.get(factors[0], hex(factors[0]))
        elif marker == 0xDA:
            break
        i += 2 + length
    return out


def _se_webp_signals(data: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {"format": "webp"}
    kind = data[12:16]
    if kind == b"VP8 " and len(data) >= 30:
        w, h = struct.unpack("<HH", data[26:30])
        out.update(width=w & 0x3FFF, height=h & 0x3FFF, lossless=False, alpha=False)
    elif kind == b"VP8L" and len(data) >= 25:
        b = int.from_bytes(data[21:25], "little")
        out.update(width=(b & 0x3FFF) + 1, height=((b >> 14) & 0x3FFF) + 1, lossless=True, alpha=bool(b >> 28 & 1))
    elif kind == b"VP8X" and len(data) >= 30:
        out.update(width=int.from_bytes(data[24:27], "little") + 1, height=int.from_bytes(data[27:30], "little") + 1,
                   alpha=bool(data[20] & 0x10), animated=bool(data[20] & 0x02))
    return out


def _se_runs_gcd(rows: list[bytes], width: int) -> int:
    g = 0
    for row in rows:
        run, prev = 0, None
        for i in range(0, width * 4, 4):
            px = row[i:i + 4]
            if px == prev:
                run += 1
            else:
                if run:
                    g = math.gcd(g, run)
                prev, run = px, 1
        if run:
            g = math.gcd(g, run)
    for x in range(width):
        run, prev = 0, None
        for row in rows:
            px = row[x * 4:x * 4 + 4]
            if px == prev:
                run += 1
            else:
                if run:
                    g = math.gcd(g, run)
                prev, run = px, 1
        if run:
            g = math.gcd(g, run)
    return g or 1


def image_size_inspect(source: bytes | str) -> tuple[dict[str, Any], tuple[int, int, list[bytes]] | None]:
    """Header and pixel signals for PNG, JPEG, or WebP bytes, Base64, or data URI."""
    text_len = None
    if isinstance(source, str) or studio_ingress_sniff(source) is None:
        text = source if isinstance(source, str) else source.decode("ascii", "replace")
        text_len = len("".join(text.split()))
        _, raw_bytes = studio_ingress_decode(text)
    else:
        raw_bytes = source
    mime = studio_ingress_sniff(raw_bytes)
    sig = {"image/png": _se_png_signals, "image/jpeg": _se_jpeg_signals, "image/webp": _se_webp_signals}.get(mime)
    if sig is None:
        raise ValueError("cannot inspect unknown input; use PNG, JPEG or WebP")
    out = sig(raw_bytes)
    out["bytes"] = len(raw_bytes)
    out["base64_chars"] = text_len if text_len is not None else base64_length(len(raw_bytes))
    try:
        w, h, rows = _pg_decode_image_rows(raw_bytes, 4_194_304)
    except ValueError as exc:
        out["pixels"] = f"not analysed: {exc}"
        return out, None
    out.update(width=w, height=h)
    if w * h > _SIZE_EST_ANALYZE_LIMIT:
        out["pixels"] = f"not analysed: over {_SIZE_EST_ANALYZE_LIMIT} pixels"
        return out, (w, h, rows)
    px = [row[i:i + 4] for row in rows for i in range(0, len(row), 4)]
    counts = Counter(px)
    alphas = {p[3] for p in counts}
    runs = sum(1 for row in rows for i in range(0, len(row), 4) if i == 0 or row[i:i + 4] != row[i - 4:i])
    entropy = -sum(c / len(px) * math.log2(c / len(px)) for c in counts.values())
    out.update(unique_colors=len(counts), alpha="none" if alphas == {255} else "binary" if alphas <= {0, 255} else "partial",
               mean_run=round(w * h / runs, 2), entropy_bits=round(entropy, 3), cell_scale=_se_runs_gcd(rows, w))
    return out, (w, h, rows)


_SIZE_EST_RATIO_STRS = (
    "1", "5/6", "4/5", "3/4", "2/3", "3/5", "1/2", "2/5", "1/3", "1/4",
    "1/5", "1/6", "1/8", "1/10", "1/12", "1/16", "1/24", "1/32", "1/64",
)


def _image_size_base_estimate(
    signals: dict[str, Any], pixels: Any, width: int, height: int,
    nbytes: int | None, raw_full: int, used: list[str],
) -> tuple[float, str]:
    fmt = signals.get("format")
    if pixels and width * height <= _SIZE_EST_ANALYZE_LIMIT:
        used.append("measured RGBA re-encode at full size")
        return len(zlib.compress(b"".join(b"\x00" + r for r in pixels[2]), 9)), "medium"
    if fmt == "png" and signals.get("idat_bytes"):
        factor = {6: 1.0, 2: 1.75, 4: 1.5, 0: 2.0, 3: 1.5}.get(signals.get("color_type"), 2.0)
        used.append(f"PNG IDAT size x{factor} for colour type {signals.get('color_type')}")
        return signals["idat_bytes"] * factor, "low"
    if nbytes and fmt in ("jpeg", "webp"):
        used.append("lossy source size x4 (photos usually grow when stored as PNG)")
        return min(raw_full, nbytes * 4), "low"
    if nbytes:
        used.append("input byte size only")
        return nbytes, "low"
    raise ValueError("need nbytes, chars or an image")


def _image_size_meta_cost(
    meta: bool, src_meta: int | None, uniq: int | None, fmt: str | None,
    width: int, height: int, w2: int, h2: int,
) -> tuple[int, int]:
    if not meta:
        return 0, 0
    if src_meta:
        return src_meta, src_meta

    def meta_bytes(ncolors: int) -> int:
        info = {"colors": ["#00000000"] * ncolors, "height": h2, "schema": PIXEL_GRID_SCHEMA,
                "width": w2, "restored": {"format": fmt or "jpeg", "scale": 1}}
        return 12 + len(b"ironmate\x00") + len(json.dumps(info, sort_keys=True, separators=(",", ":")))

    point = uniq if uniq else min(width * height, 16)
    upper = uniq if uniq else width * height
    return meta_bytes(point + 1), meta_bytes(upper + 1)


def _image_size_verify_option(pixels: Any, w2: int, h2: int, mp: int, meta: bool, data_uri: bool) -> dict[str, Any]:
    pw, ph, prows = pixels
    xs = [(2 * i + 1) * pw // (2 * w2) for i in range(w2)]
    rgba = b"".join(b"".join(prows[(2 * j + 1) * ph // (2 * h2)][4 * x:4 * x + 4] for x in xs) for j in range(h2))
    actual = len(studio_png_encode(w2, h2, rgba)) + (mp if meta else 0)
    return {"actual_bytes": actual, "actual_chars": base64_length(actual, data_uri), "meta": meta}


def image_size_estimate(
    source: bytes | str | None = None,
    *,
    width: int | None = None,
    height: int | None = None,
    nbytes: int | None = None,
    chars: int | None = None,
    limit_bytes: int | None = None,
    limit_chars: int | None = None,
    data_uri: bool = False,
    verify: bool = False,
    meta: bool = True,
) -> dict[str, Any]:
    """Recommend downscale ratios so output 8-bit RGBA PNG (or Base64) fits ``limit_bytes`` or ``limit_chars``."""
    from fractions import Fraction
    candidates = tuple(Fraction(f) for f in _SIZE_EST_RATIO_STRS)
    signals: dict[str, Any] = {}
    pixels = None
    used: list[str] = []
    if source is not None:
        signals, pixels = image_size_inspect(source)
        used.append(f"{signals['format']} header")
        if "unique_colors" in signals:
            used.append("pixel statistics")
        width, height = signals["width"], signals["height"]
        nbytes = signals["bytes"]
    if not width or not height:
        raise ValueError("need width and height (or an image)")
    if nbytes is None and chars is not None:
        nbytes = base64_bytes_for_chars(chars)
        used.append("bytes from Base64 length")
    if (limit_bytes is None) == (limit_chars is None):
        raise ValueError("give exactly one of limit_bytes or limit_chars")
    target = limit_bytes if limit_bytes is not None else base64_bytes_for_chars(limit_chars, data_uri)
    raw_full = height * (1 + 4 * width)

    fmt = signals.get("format")
    cell = signals.get("cell_scale", 1)
    base, conf = _image_size_base_estimate(signals, pixels, width, height, nbytes, raw_full, used)
    if cell > 1:
        used.append(f"cell scale {cell} (block-uniform pixel art)")

    src_meta = signals.get("ironmate_meta_bytes")
    uniq = signals.get("unique_colors")
    if meta:
        used.append("ironmate metadata chunk")

    def option(r: Fraction) -> dict[str, Any]:
        w2 = max(1, round(width * r))
        h2 = max(1, round(height * w2 / width))
        stored = h2 * (1 + 4 * w2)
        mp, mu = _image_size_meta_cost(meta, src_meta, uniq, fmt, width, height, w2, h2)
        upper = _SIZE_EST_PNG_OVERHEAD + mu + stored + 5 * math.ceil(stored / 65535) + 6
        point_body = base * (r * min(1.0, math.sqrt(cell * r)) if cell > 1 else r * r)
        point = _SIZE_EST_PNG_OVERHEAD + mp + int(min(point_body, upper - _SIZE_EST_PNG_OVERHEAD - mu))
        low = _SIZE_EST_PNG_OVERHEAD + mp + int((point - _SIZE_EST_PNG_OVERHEAD - mp) * 0.5)
        k = 1 / r
        is_lossless = bool(cell > 1 and k == int(k) and cell % int(k) == 0) or r == 1
        out = {"ratio": str(r), "width": w2, "height": h2, "est_bytes": point,
               "typical_low_bytes": low, "upper_bytes": upper,
               "est_chars": base64_length(point, data_uri), "nearest_lossless": is_lossless}
        if verify and pixels:
            out.update(_image_size_verify_option(pixels, w2, h2, mp, meta, data_uri))
        return out

    def fits(o: dict[str, Any]) -> bool:
        return o.get("actual_bytes", o["est_bytes"]) <= target

    options = [option(r) for r in candidates if max(1, round(width * r)) >= 1 and (r == 1 or round(width * r) >= 1)]
    rec = next((o for o in options if fits(o)), None)
    integer = next((o for o in options if Fraction(o["ratio"]).numerator == 1 and fits(o)), None)
    lossless_fit = next((o for o in options if o["nearest_lossless"] and fits(o)), None)
    if verify and pixels:
        conf = "verified"
    return {
        "meta": meta, "data_uri": data_uri,
        "target_bytes": target, "target_chars": base64_length(target, data_uri) if limit_chars is None else limit_chars,
        "input": dict(signals) or {"width": width, "height": height, "bytes": nbytes},
        "signals_used": used, "confidence": conf,
        "raw_rgba_upper_bytes": _SIZE_EST_PNG_OVERHEAD + raw_full + 5 * math.ceil(raw_full / 65535) + 6,
        "fits_now": bool(nbytes is not None and nbytes <= target),
        "achievable": rec is not None, "recommended": rec, "integer_option": integer,
        "lossless_option": lossless_fit, "smallest": options[-1], "options": options,
    }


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


def _studio_ingress_image_text(text: str) -> bool:
    if text.lower().startswith("data:"):
        return True
    prefix = ""
    for char in text:
        if not char.isspace():
            prefix += char
            if len(prefix) == 16:
                break
    if prefix.startswith(("iVBORw0KGg", "/9j/")):
        return True
    try:
        return studio_ingress_sniff(base64.b64decode(prefix, validate=True)) is not None
    except (ValueError, binascii.Error):
        return False


def _studio_ingress_text_size(text: str, remaining: int) -> int:
    if len(text) > remaining:
        raise ValueError("total shelf bytes exceed limit")
    size = 0
    for start in range(0, len(text), 4096):
        size += len(text[start:start + 4096].encode("utf-8"))
        if size > remaining:
            raise ValueError("total shelf bytes exceed limit")
    return size


def studio_ingress_parse_shelf(items: list[dict[str, Any] | str], *, max_bytes: int = STUDIO_INGRESS_MAX_BYTES) -> list[dict[str, Any]]:
    """Parse up to 20 mixed image/text shelf items enforcing a combined decoded byte budget."""
    if not isinstance(items, list):
        raise ValueError("shelf items must be a list")
    if len(items) > 20:
        raise ValueError("shelf item count exceeds limit (max 20)")
    if max_bytes < 1:
        raise ValueError("max_bytes must be positive")
    parsed: list[dict[str, Any]] = []
    total_bytes = 0
    for idx, item in enumerate(items):
        if isinstance(item, str):
            text = item.strip()
            label, declared = f"Item {idx + 1}", None
            explicit = False
        elif isinstance(item, dict):
            text = str(item.get("text") or item.get("data") or "").strip()
            label = str(item.get("label") or f"Item {idx + 1}")
            declared = item.get("mime")
            explicit = item.get("type") == "image" or declared is not None
        else:
            raise ValueError("shelf item must be string or dict")
        text = text.removeprefix("\ufeff").strip()
        if explicit or _studio_ingress_image_text(text):
            mime, data = studio_ingress_decode(text, max_bytes=max_bytes - total_bytes)
            if declared is not None:
                normalized = str(declared).lower()
                if normalized == "image/jpg":
                    normalized = "image/jpeg"
                if normalized != mime:
                    raise ValueError("unsupported image or MIME mismatch")
            total_bytes += len(data)
            kind = "image"
        else:
            if not text:
                continue
            total_bytes += _studio_ingress_text_size(text, max_bytes - total_bytes)
            mime, data, kind = None, None, "text"
        parsed.append({"type": kind, "data": data, "mime": mime, "text": text, "label": label})
    return parsed


# 🔍 Two images compared in numbers (Ironmate's image_compare and studio_image_quality, first written there). An image is
# ``(width, height, rgba)``: what ``studio_png_decode`` returns, at most 4,194,304 pixels. Nothing here judges how an image looks to a
# person: the numbers are channel errors, overlap of masks and the shift that overlaps best, each one explainable by hand.
IMAGE_MAX_PIXELS = 4_194_304


def _image(image: Any, other: Any = None) -> tuple[int, int, bytes]:
    """The image checked (and, with ``other``, of the same size)."""
    if (not isinstance(image, (tuple, list)) or len(image) != 3 or type(image[0]) is not int or type(image[1]) is not int or image[0] < 1 or image[1] < 1
            or image[0] * image[1] > IMAGE_MAX_PIXELS or not isinstance(image[2], (bytes, bytearray)) or len(image[2]) != image[0] * image[1] * 4):
        raise ValueError(f"an image is (width, height, RGBA bytes) of 1 to {IMAGE_MAX_PIXELS} pixels")
    if other is not None and tuple(_image(other)[:2]) != tuple(image[:2]):
        raise ValueError("the images must have the same size")
    return image[0], image[1], bytes(image[2])


def image_error(reference: Any, candidate: Any, background: Sequence[int] = (255, 255, 255)) -> dict[str, Any]:
    """How far ``candidate`` is from ``reference``, pixel for pixel: ``rgb_mae`` and ``rgb_rmse`` (0 to 255, of the colours once both lie
    on ``background``), ``alpha_mae``, ``exact_rgba_pixels`` and ``pixels``."""
    from pswlib.rgba import metrics

    return metrics(_image(reference, candidate), candidate, background)


def image_blend(left: Any, right: Any, numerator: int, denominator: int = 10) -> tuple[int, int, bytes]:
    """``left`` and ``right`` mixed ``numerator / denominator`` of the way to ``right`` (colours weighted by their alpha, rounded to
    bytes): only pixels that exist are interpolated, no detail is invented."""
    width, height, a = _image(left, right)
    b = bytes(right[2])
    if type(denominator) is not int or not 2 <= denominator <= 100 or type(numerator) is not int or not 0 <= numerator <= denominator:
        raise ValueError("blend needs integer 0 <= numerator <= denominator, denominator 2..100")
    if numerator in (0, denominator):
        return width, height, b if numerator else a
    out, k, n = bytearray(len(a)), numerator, denominator
    for i in range(0, len(a), 4):
        alpha = (n - k) * a[i + 3] + k * b[i + 3]
        out[i + 3] = (alpha + n // 2) // n
        for c in range(3):
            out[i + c] = ((n - k) * a[i + 3] * a[i + c] + k * b[i + 3] * b[i + c] + alpha // 2) // alpha if alpha else 0
    return width, height, bytes(out)


def image_foreground(image: Any) -> set[int]:
    """The pixels (their numbers, row by row) that stand out from white once the image lies on it: any channel more than 32 away.
    The threshold is fixed, never fitted to an image."""
    _, _, rgba = _image(image)
    return {i // 4 for i in range(0, len(rgba), 4) if max((255 - rgba[i + c]) * rgba[i + 3] / 255 for c in range(3)) > 32}


def image_edge_energy(image: Any) -> list[int]:
    """For each pixel, how much its colour (on white) differs from the pixel to its right and the one below: whole numbers, 0 where
    the picture is flat. Weights for ``mask_overlap`` taken from the reference alone."""
    width, height, rgba = _image(image)
    values = [tuple((rgba[i + c] * rgba[i + 3] + 255 * (255 - rgba[i + 3])) // 255 for c in range(3)) for i in range(0, len(rgba), 4)]
    return [sum(abs(a - b) for j in (i + 1 if i % width + 1 < width else i, i + width if i // width + 1 < height else i) for a, b in zip(values[i], values[j]))
            for i in range(width * height)]


def image_translate(image: Any, dx: int, dy: int, fill: Sequence[int] = (0, 0, 0, 0)) -> dict[str, Any]:
    """The image moved ``dx`` right and ``dy`` down: ``{"image", "dx", "dy", "clipped_nonfill"}``. What leaves the frame is lost
    (``clipped_nonfill`` counts the lost pixels that were not ``fill``) and what enters it is ``fill``; moving back by ``-dx, -dy``
    gives the original exactly when nothing was clipped."""
    width, height, rgba = _image(image)
    if any(type(v) is not int for v in (dx, dy)):
        raise ValueError("integer translation required")
    if len(fill) != 4 or any(type(v) is not int or not 0 <= v <= 255 for v in fill):
        raise ValueError("fill needs four integer bytes")
    fill, out, clipped = bytes(fill), bytearray(bytes(fill) * (width * height)), 0
    for y in range(height):
        for x in range(width):
            i, xx, yy = (y * width + x) * 4, x + dx, y + dy
            if 0 <= xx < width and 0 <= yy < height:
                out[(yy * width + xx) * 4:(yy * width + xx) * 4 + 4] = rgba[i:i + 4]
            elif rgba[i:i + 4] != fill:
                clipped += 1
    return {"image": (width, height, bytes(out)), "dx": dx, "dy": dy, "clipped_nonfill": clipped}


def mask_overlap(width: int, height: int, reference: Any, candidate: Any, energy: Any = None) -> dict[str, Any]:
    """How well two masks (sets of pixel numbers on a ``width`` x ``height`` grid) agree: ``IoU``, ``Dice``, ``Symmetric_Near_Field``
    (a pixel that misses but touches the other mask by an edge counts a half; both directions, averaged) and, with ``energy`` (a
    whole-number weight a pixel: ``image_edge_energy``), ``Energy_Dice``. Two empty masks agree fully (1.0)."""
    a, b = set(reference), set(candidate)
    if type(width) is not int or type(height) is not int or width < 1 or height < 1 or width * height > IMAGE_MAX_PIXELS:
        raise ValueError(f"a grid has 1 to {IMAGE_MAX_PIXELS} pixels")
    if any(type(i) is not int or not 0 <= i < width * height for group in (a, b) for i in group):
        raise ValueError("mask index outside grid")

    def near(inside: set[int], other: set[int]) -> float:
        if not other:
            return 1.0 if not inside else 0.0
        touching = sum(1 for i in other - inside if (i % width and i - 1 in inside) or (i % width + 1 < width and i + 1 in inside)
                       or (i >= width and i - width in inside) or (i // width + 1 < height and i + width in inside))
        return (len(inside & other) + touching / 2) / len(other)

    weighted = None
    if energy is not None:
        if len(energy) != width * height or any(type(v) is not int or v < 0 for v in energy):
            raise ValueError("energy must contain nonnegative integer weights")
        total = sum(energy[i] for i in a) + sum(energy[i] for i in b)
        weighted = (sum(energy[i] for i in a & b) << 1) / total if total else None
    return {"IoU": len(a & b) / len(a | b) if a | b else 1.0, "Dice": (len(a & b) << 1) / (len(a) + len(b)) if a or b else 1.0,
            "Energy_Dice": weighted, "Symmetric_Near_Field": (near(a, b) + near(b, a)) / 2}


def image_compare(reference: Any, candidate: Any, *, radius: int = 2, threshold: int = 0) -> dict[str, Any]:
    """``candidate`` against ``reference`` in numbers one can explain: the overlap of their shapes (``mask_overlap`` of the pixels whose
    alpha is above ``threshold``), ``RGBA_L1_Similarity`` (1 minus the mean channel difference, alpha included) and, apart from those,
    the shift within ``radius`` (0 to 16) pixels that overlaps best: ``Aligned_IoU``, ``Alignment_dx``, ``Alignment_dy`` and
    ``Alignment_L1_Pixels`` (the smaller shift wins a tie). The shift is reported, never used to hide a misplacement."""
    width, height, a_bytes = _image(reference, candidate)
    b_bytes = bytes(candidate[2])
    if type(radius) is not int or not 0 <= radius <= 16:
        raise ValueError("radius is an integer from 0 to 16")
    if type(threshold) is not int or not 0 <= threshold <= 255:
        raise ValueError("threshold is an alpha from 0 to 255")
    a = {i // 4 for i in range(0, len(a_bytes), 4) if a_bytes[i + 3] > threshold}
    b = {i // 4 for i in range(0, len(b_bytes), 4) if b_bytes[i + 3] > threshold}
    best = (-1.0, 0, 0)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            moved = {(i // width + dy) * width + i % width + dx for i in b if 0 <= i % width + dx < width and 0 <= i // width + dy < height}
            aligned = len(a & moved) / len(a | moved) if a | moved else 1.0
            if (aligned, -(abs(dx) + abs(dy)), -abs(dy), -abs(dx)) > (best[0], -(abs(best[1]) + abs(best[2])), -abs(best[2]), -abs(best[1])):
                best = (aligned, dx, dy)
    return {**mask_overlap(width, height, a, b), "RGBA_L1_Similarity": 1 - sum(abs(x - y) for x, y in zip(a_bytes, b_bytes)) / (len(a_bytes) * 255),
            "Aligned_IoU": best[0], "Alignment_dx": best[1], "Alignment_dy": best[2], "Alignment_L1_Pixels": abs(best[1]) + abs(best[2])}


# 📊 Reference-scoped candidate quality selection (transferred from Ironmate's ironlib/studio_candidate_selection.py).
# Diagnostic oracle against a supplied reference only; no perceptual or unknown-image winner.
IMAGE_QUALITY_DIRECTIONS = {
    "rgb_mae": -1, "rgb_rmse": -1, "balance_score": 1, "iou": 1,
    "dice": 1, "energy_dice": 1, "near_field": 1, "rgba_similarity": 1,
    "aligned_iou": 1, "missing_foreground": -1, "transform_cpu_ms": -1,
}
IMAGE_QUALITY_AXES = ("rgb_mae", "rgb_rmse", "iou", "energy_dice", "near_field")


def image_balance_score(mae: float, rmse: float, mae_weight: float = 0.5) -> float:
    """Weighted 0..100 byte-scale score combining RGB MAE and RMSE."""
    if not _finite_number(mae_weight) or not 0 <= mae_weight <= 1:
        raise ValueError("MAE weight must be finite and within 0..1")
    if any(not math.isfinite(x) or not 0 <= x <= 255 for x in (mae, rmse)):
        raise ValueError("errors must be finite byte-scale values")
    return 100 * (1 - (mae_weight * mae + (1 - mae_weight) * rmse) / 255)


def image_reference_key(image: Any) -> str:
    """Canonical ``{width}x{height}:{sha256}`` identity for an RGBA image."""
    w, h, data = _image(image)
    return f"{w}x{h}:" + hashlib.sha256(data).hexdigest()


def image_diagnostic_row(reference: Any, candidate: Any, index: int, *, mae_weight: float = 0.5) -> dict[str, Any]:
    """Compute explainable error, foreground overlap, alignment, and reversibility diagnostics for one candidate."""
    start = time.process_time_ns()
    w, h, ref_bytes = _image(reference, candidate)
    cand_bytes = bytes(candidate[2])
    errors = image_error(reference, candidate)
    am, bm = image_foreground(reference), image_foreground(candidate)
    shape = mask_overlap(w, h, am, bm, image_edge_energy(reference))
    rgba_sim = 1 - sum(abs(x - y) for x, y in zip(ref_bytes, cand_bytes)) / (w * h * 1020)

    def _mask_proxy(raw: bytes, mask: set[int]) -> tuple[int, int, bytes]:
        buf = bytearray(raw)
        for i in range(w * h):
            buf[i * 4 + 3] = 255 if i in mask else 0
        return (w, h, bytes(buf))

    fg = image_compare(_mask_proxy(ref_bytes, am), _mask_proxy(cand_bytes, bm), radius=2)
    alpha_iou = image_compare(reference, candidate, radius=0)["IoU"]
    dx, dy = fg["Alignment_dx"], fg["Alignment_dy"]
    moved = image_translate(candidate, dx, dy, fill=(255, 255, 255, 255))
    back = image_translate(moved["image"], -dx, -dy, fill=(255, 255, 255, 255))
    row = {
        "index": index, "reference_key": image_reference_key(reference), **errors,
        "balance_score": image_balance_score(errors["rgb_mae"], errors["rgb_rmse"], mae_weight),
        "iou": shape["IoU"], "dice": shape["Dice"], "energy_dice": shape["Energy_Dice"],
        "near_field": shape["Symmetric_Near_Field"], "rgba_similarity": rgba_sim,
        "alpha_iou": alpha_iou, "aligned_iou": fg["Aligned_IoU"],
        "alignment_dx": dx, "alignment_dy": dy,
        "missing_foreground": len(am - bm), "extra_foreground": len(bm - am),
        "registration_clipped_nonfill": moved["clipped_nonfill"],
        "registration_inverse_exact": back["image"][2] == cand_bytes,
        "source_clipped_nonfill": None, "source_inverse_exact": None,
        "transform_cpu_ms": None,
    }
    row["diagnostic_cpu_ms"] = (time.process_time_ns() - start) / 1e6
    return row


def _iq_pool(rows: Sequence[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError("candidate pool must not be empty")
    if len({r["reference_key"] for r in rows}) != 1:
        raise ValueError("compare only candidates with the same reference dimensions and RGBA hash")
    indices = [r["index"] for r in rows]
    if any(type(i) is not int or i < 0 for i in indices) or len(set(indices)) != len(indices):
        raise ValueError("candidate indices must be unique nonnegative integers")


def _iq_value(row: dict[str, Any], metric: str) -> float | None:
    v = row.get(metric)
    if v is None:
        return None
    if not _finite_number(v):
        raise ValueError("metrics must be finite numbers or null")
    return IMAGE_QUALITY_DIRECTIONS[metric] * v


def image_pareto_indices(rows: Sequence[dict[str, Any]], axes: Sequence[str] = IMAGE_QUALITY_AXES) -> dict[str, Any]:
    """Strict dominance frontier on explicit axes; undefined/null metrics are excluded, never zero-filled."""
    _iq_pool(rows)
    if not axes or any(a not in IMAGE_QUALITY_DIRECTIONS for a in axes):
        raise ValueError("unknown or empty Pareto axes")
    complete = [(r["index"], [_iq_value(r, a) for a in axes]) for r in rows]
    valid = [(i, v) for i, v in complete if all(x is not None for x in v)]
    return {
        "axes": list(axes),
        "indices": [i for i, v in valid if not any(
            all(a >= b for a, b in zip(other, v)) and any(a > b for a, b in zip(other, v))
            for j, other in valid if i != j
        )],
        "undefined_indices": [i for i, v in complete if any(x is None for x in v)],
    }


def image_select_quality(
    rows: Sequence[dict[str, Any]],
    objective: str = "balance_score",
    *,
    max_missing_foreground: int | None = None,
    max_source_clipped_nonfill: int | None = None,
) -> dict[str, Any]:
    """Select best candidate by explicit objective plus optional raw-mask/clipping constraints."""
    _iq_pool(rows)
    if objective not in IMAGE_QUALITY_DIRECTIONS:
        raise ValueError("unknown selection objective")
    for limit in (max_missing_foreground, max_source_clipped_nonfill):
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("limits must be nonnegative integers")
    eligible, excluded = [], []
    for row in rows:
        reasons = []
        for field, limit in (("missing_foreground", max_missing_foreground),
                             ("source_clipped_nonfill", max_source_clipped_nonfill)):
            value = row.get(field)
            if limit is not None and (value is None or value > limit):
                reasons.append(field + " unknown or above limit")
        if _iq_value(row, objective) is None:
            reasons.append(objective + " undefined")
        if reasons:
            excluded.append({"index": row["index"], "reasons": reasons})
        else:
            eligible.append(row)

    def order(row: dict[str, Any]) -> tuple[Any, ...]:
        secondary = ((row["rgb_rmse"],) if objective == "rgb_mae" else
                     (row["rgb_mae"],) if objective == "rgb_rmse" else
                     (row["rgb_mae"], row["rgb_rmse"]) if objective == "balance_score" else ())
        return (-_iq_value(row, objective), *secondary, row["index"])

    ranked = sorted(eligible, key=order)
    tied = [r["index"] for r in ranked if _iq_value(r, objective) == _iq_value(ranked[0], objective)] if ranked else []
    return {
        "objective": objective,
        "direction": "max" if IMAGE_QUALITY_DIRECTIONS[objective] == 1 else "min",
        "max_missing_foreground": max_missing_foreground,
        "max_source_clipped_nonfill": max_source_clipped_nonfill,
        "selected_index": ranked[0]["index"] if ranked else None,
        "tied_indices": tied,
        "tie_break": ("legacy MAE/RMSE secondary errors then index"
                      if objective in ("rgb_mae", "rgb_rmse", "balance_score") else "lowest candidate index"),
        "excluded": excluded,
    }


def image_rank_relations(rows: Sequence[dict[str, Any]], left: str = "iou") -> dict[str, dict[str, int]]:
    """Pairwise rank-agreement / reversal counts between ``left`` and every registered quality metric."""
    from itertools import combinations
    _iq_pool(rows)
    result = {}
    for right in IMAGE_QUALITY_DIRECTIONS:
        counts = {"pairs": 0, "undefined": 0, "reversed": 0, "agreed": 0, "tie_or_near_tie": 0}
        for a, b in combinations(rows, 2):
            counts["pairs"] += 1
            values = [_iq_value(r, m) for r, m in ((a, left), (b, left), (a, right), (b, right))]
            if any(v is None for v in values):
                counts["undefined"] += 1
                continue
            product = (values[0] - values[1]) * (values[2] - values[3])
            counts["reversed" if product < -1e-12 else "agreed" if product > 1e-12 else "tie_or_near_tie"] += 1
        result[right] = counts
    return result


# 🗂️ Many images with a status each on one small page (Ironmate's image_digest, first written there): rows and columns are any
# labels (pages x browsers, cases x devices, slides x themes). The input is ``{"schema": "ironmate-image-digest-input/1", "title",
# "rows": [...], "cols": [...], "meta": {"build": "...", "link": "https://..."}, "cells": [{"row", "col", "image": "shots/home.png",
# "status": "pass", "notes": [...]}]}``. Each image becomes a thumbnail in the page itself (a data URI), so the page is one file
# anyone can open; a status only colours and counts, it is never read from the pixels. Nothing here opens a file: the caller hands
# the images over.
IMAGE_DIGEST_SCHEMA = "ironmate-image-digest-input/1"
_DIGEST_MIN_TILE = (16, 32)


def image_thumbnail(image: Any, width: int, height: int) -> tuple[int, int, bytes]:
    """The image as a ``width`` x ``height`` thumbnail: shrunk to ``width`` (its shape kept, up to about 4 x 4 samples a pixel), then
    cut at ``height`` or filled with white below. An image of up to 4096 x 4096 pixels; a thumbnail is for finding one's way, not
    for judging pixels."""
    if (not isinstance(image, (tuple, list)) or len(image) != 3 or type(image[0]) is not int or type(image[1]) is not int or image[0] < 1 or image[1] < 1
            or image[0] * image[1] > 4096 * 4096 or not isinstance(image[2], (bytes, bytearray)) or len(image[2]) != image[0] * image[1] * 4):
        raise ValueError("an image is (width, height, RGBA bytes) of 1 to 16777216 pixels")
    if any(type(v) is not int or not 1 <= v <= 4096 for v in (width, height)):
        raise ValueError("a thumbnail is 1 to 4096 pixels a side")
    from pswlib.rgba import tile

    return tile(*image, width, height)


def image_digest_validate(spec: Any) -> dict[str, Any]:
    """The input checked: ``{"title", "rows", "cols", "cells": [{"row", "col", "status", "image", "notes"}], "meta"}``. Rows and columns
    are distinct labels (1 to 120 characters, no control characters), at most 2000 cells and one a row and column, a status is a
    short lowercase token (``unknown`` when left out), an image a relative name without ``..``, notes at most 6 kept, ``meta.link``
    an https URL."""
    if not isinstance(spec, dict) or spec.get("schema") != IMAGE_DIGEST_SCHEMA:
        raise ValueError(f"expected schema {IMAGE_DIGEST_SCHEMA}")
    label = re.compile(r"[^\x00-\x1f\x7f]{1,120}")
    rows, cols, cells = spec.get("rows"), spec.get("cols"), spec.get("cells")
    for name, values in (("rows", rows), ("cols", cols)):
        if not isinstance(values, list) or not values or not all(isinstance(v, str) and label.fullmatch(v) for v in values) or len(set(values)) != len(values):
            raise ValueError(f"{name} must be distinct nonempty labels")
    if not isinstance(cells, list) or len(cells) > 2000:
        raise ValueError("cells must be a list of at most 2000")
    seen, out = set(), []
    for cell in cells:
        if not isinstance(cell, dict) or cell.get("row") not in rows or cell.get("col") not in cols:
            raise ValueError("each cell needs a listed row and col")
        key = (cell["row"], cell["col"])
        if key in seen:
            raise ValueError(f"two cells for {key}")
        seen.add(key)
        status, image, notes = cell.get("status", "unknown"), cell.get("image"), cell.get("notes", [])
        if not isinstance(status, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,23}", status):
            raise ValueError(f"status must be a short lowercase token: {status!r}")
        if image is not None and (not isinstance(image, str) or not image or image.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", image)
                                  or ".." in re.split(r"[/\\]", image)):
            raise ValueError(f"image must be a relative path inside the input directory: {image!r}")
        if not isinstance(notes, list) or not all(isinstance(n, str) and len(n) <= 200 for n in notes):
            raise ValueError("notes must be short strings")
        out.append({"row": cell["row"], "col": cell["col"], "status": status, "image": image, "notes": notes[:6]})
    meta = spec.get("meta", {})
    if not isinstance(meta, dict) or not all(isinstance(k, str) and isinstance(v, str) and len(v) <= 300 for k, v in meta.items()):
        raise ValueError("meta must map names to short strings")
    if meta.get("link") is not None and not re.fullmatch(r'https://[^\s"<>]+', meta["link"]):
        raise ValueError("meta.link must be an https URL")
    title = spec.get("title", "Image digest")
    if not isinstance(title, str) or not label.fullmatch(title):
        raise ValueError("title must be a short label")
    return {"title": title, "rows": rows, "cols": cols, "cells": out, "meta": meta}


def image_digest_html(data: dict[str, Any], thumbnails: dict[tuple[str, str], bytes], tile: Sequence[int]) -> str:
    """The page: a table of rows x columns, each cell its thumbnail (``thumbnails[row, col]``, PNG bytes of ``tile`` size), status and
    notes; a failing cell is tinted, a cell nobody listed says ``not run``. One file: no script, no outside reference."""
    cells = {(c["row"], c["col"]): c for c in data["cells"]}
    body = []
    for row in data["rows"]:
        tds = [f"<th>{escape(row, quote=False)}</th>"]
        for col in data["cols"]:
            cell = cells.get((row, col))
            if cell is None:
                tds.append('<td class="missing">not run</td>')
                continue
            img = (f'<img src="data:image/png;base64,{base64.b64encode(thumbnails[row, col]).decode("ascii")}" width="{tile[0]}" height="{tile[1]}" alt=""><br>'
                   if (row, col) in thumbnails else "")
            notes = "<br>".join(escape(n, quote=False) for n in cell["notes"])
            tds.append(f'<td class="s-{cell["status"]}">{img}{escape(cell["status"], quote=False)}' + (f"<br><small>{notes}</small>" if notes else "") + "</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    meta = " · ".join(f"{escape(k, quote=False)} {escape(v, quote=False)}" for k, v in data["meta"].items() if k != "link")
    link = data["meta"].get("link")
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(data["title"], quote=False)}</title><style>body{{font:13px {UI_FONT};margin:8px}}'
            "table{border-collapse:collapse}th,td{border:1px solid #ccc;padding:4px;vertical-align:top;text-align:center}"
            "td.s-fail,td.s-error{background:#ffebe9}td.missing{color:#666}small{color:#555}</style>"
            f'<h1>{escape(data["title"], quote=False)}</h1><p>Thumbnails {tile[0]}x{tile[1]} px' + (f" · {meta}" if meta else "")
            + (f' · <a href="{escape(link, quote=True)}">link</a>' if link else "") + ". Thumbnails are for orientation, not pixel review.</p>"
            f'<table><tr><th></th>{"".join(f"<th>{escape(c, quote=False)}</th>" for c in data["cols"])}</tr>{"".join(body)}</table>\n')


def image_digest_markdown(data: dict[str, Any], *, marker: str = "<!-- ironmate-image-digest -->") -> str:
    """The same in a few lines of Markdown, for a pull request comment or a job summary: how many passed, then a row a line with
    what needs a look (``marker`` first, so a later run can find and replace its own comment)."""
    def text(value: str) -> str:
        return re.sub(r"([\\`*_\[\]])", r"\\\1", escape(" ".join(value.split()), quote=False)).replace("|", "&#124;")

    cells = {(c["row"], c["col"]): c for c in data["cells"]}
    meta, link = ", ".join(f"{k} {v}" for k, v in data["meta"].items() if k != "link"), data["meta"].get("link")
    lines = [marker, f'### {data["title"]}', "",
             f'{sum(1 for c in data["cells"] if c["status"] == "pass")}/{len(data["rows"]) * len(data["cols"])} passed' + (f"; {meta}" if meta else "") + "."
             + (f" [Link]({link})" if link else ""), "", "| Row | Passed | Needs a look |", "| --- | --- | --- |"]
    for row in data["rows"]:
        bad = [f"{col} (not run)" if (row, col) not in cells else f'{col} ({", ".join(cells[row, col]["notes"][:2]) or cells[row, col]["status"]})'
               for col in data["cols"] if (row, col) not in cells or cells[row, col]["status"] != "pass"]
        lines.append(f'| {text(row)} | {len(data["cols"]) - len(bad)}/{len(data["cols"])} | {text("; ".join(bad) or "-")} |')
    return "\n".join(lines) + "\n"


def image_digest(spec: Any, images: dict[str, Any], *, max_bytes: int = 1_000_000, tile: Sequence[int] = (64, 128)) -> tuple[str, str, dict[str, Any]]:
    """``(page, summary, info)`` for ``spec``: ``image_digest_html``, ``image_digest_markdown`` and what was done. ``images`` gives each
    cell's image by its name: PNG bytes (``studio_png_decode``: 8 bits, up to 4 MP) or an image already decoded, ``(width, height,
    RGBA bytes)`` up to 4096 x 4096. Thumbnails start at ``tile`` and are halved each way (a quarter of the pixels) until the page is
    at most ``max_bytes`` or they are 16 x 32; ``info`` says the size used and whether it fits."""
    data = image_digest_validate(spec)
    if type(max_bytes) is not int or not 20_000 <= max_bytes <= 20_000_000:
        raise ValueError("max_bytes must be 20000..20000000")
    if (not isinstance(tile, (tuple, list)) or len(tile) != 2 or not all(type(v) is int for v in tile)
            or not (_DIGEST_MIN_TILE[0] <= tile[0] <= 640 and _DIGEST_MIN_TILE[1] <= tile[1] <= 1280)):
        raise ValueError("tile must be within 16..640 x 32..1280 pixels")
    sizes = [tuple(tile)]
    while sizes[-1] != _DIGEST_MIN_TILE:
        sizes.append((max(_DIGEST_MIN_TILE[0], sizes[-1][0] // 2), max(_DIGEST_MIN_TILE[1], sizes[-1][1] // 2)))
    thumbnails: dict[tuple[int, int], dict[tuple[str, str], bytes]] = {size: {} for size in sizes}
    made: dict[str, dict[tuple[int, int], bytes]] = {}
    for cell in data["cells"]:
        name = cell["image"]
        if not name:
            continue
        if name not in images:
            raise ValueError(f"{name}: no such image")
        if name not in made:                                               # the thumbnails are kept, not every full image, across the passes
            source = images[name]
            if isinstance(source, (bytes, bytearray)):
                if len(source) > 32 * 1024 * 1024:
                    raise ValueError(f"{name}: larger than 32MiB")
                source = studio_png_decode(bytes(source))
            made[name] = {size: studio_png_encode(*image_thumbnail(source, *size)) for size in sizes}
        for size in sizes:
            thumbnails[size][cell["row"], cell["col"]] = made[name][size]
    for size in sizes:
        page = image_digest_html(data, thumbnails[size], size)
        if len(page.encode("utf-8")) <= max_bytes or size == _DIGEST_MIN_TILE:
            break
    statuses = [c["status"] for c in data["cells"]]
    return page, image_digest_markdown(data), {
        "schema": "ironmate-image-digest/1", "tile": list(size), "bytes": len(page.encode("utf-8")), "fits": len(page.encode("utf-8")) <= max_bytes,
        "rows": len(data["rows"]), "cols": len(data["cols"]), "passed": statuses.count("pass"), "statuses": {s: statuses.count(s) for s in sorted(set(statuses))}}


# ⬇️ The shared helpers, imported after the definitions above: importing this module first then finishes it before
# pysaiyanweboo (which imports it back for imagestudio.js) asks for its names.
from pysaiyanweboo import (
    UI_FONT,
    _finite_number,
)
from pswlib.pixel_grid import (   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py
    PIXEL_GRID_SCHEMA,
    _pg_decode_image_rows,
    base64_bytes_for_chars,
    base64_length,
)
from pswlib.studio import studio_png_decode, studio_png_encode
