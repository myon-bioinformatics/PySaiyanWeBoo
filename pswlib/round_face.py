"""Round face and gaze avatar: the shared face drawing, its parts, wear, looks and expressions, and the blinking header face, split out of pysaiyanweboo.py (Phase 3 of #711).

``round_face_*`` draws the one round face shown as the header's 🫧, in page blocks and in the sensory face; ``gaze_avatar_html``,
``GAZE_AVATAR_CSS`` and ``GAZE_AVATAR_JS`` are the interactive 🫧 component. ``pysaiyanweboo`` does not re-export these names: callers
import them from ``pswlib.round_face``. The shared helpers stay in pysaiyanweboo, which imports this module only where it draws a face,
builds the gaze-avatar component or lists ``gaze-avatar.js``, so it stays standalone.
"""
from __future__ import annotations

import colorsys
import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from html import escape
from typing import Any


def gaze_avatar_html(*, label: str = "Blink", speaks: str | None = None, lines: Sequence[str] = ()) -> str:
    """Button markup for the gaze-avatar component. The label names the blink action.

    💬 ``speaks`` (#269 idea A) is the id of any element the face talks through — a bubble, a card, a text frame, a plain ``<p>``: no
    particular component. Each press of the face (a tap, a click, Enter or Space) writes the next of ``lines`` (plain text, in turn) into
    the element's ``[data-ui-slot]`` if it has one, or else into the element itself, shows the element if it was ``hidden`` and makes that
    slot ``aria-live="polite"``. Page code can make it say anything else, text or a DOM node, with
    ``face.dispatchEvent(new CustomEvent("ui-gaze-say", {detail}))``. The words appear at once, with no motion."""
    if not isinstance(label, str) or not label.strip():
        raise ValueError("the avatar label must be nonempty text")
    if not isinstance(lines, (list, tuple)) or not all(isinstance(line, str) and line.strip() for line in lines):
        raise ValueError("the avatar lines are a list of nonempty strings")
    if lines and speaks is None:
        raise ValueError("lines need speaks=, the id of the element the face talks through")
    talk = "" if speaks is None else (f' aria-controls="{_element_id(speaks)}" data-ui-gaze-speaks="{speaks}"'
                                      f' data-ui-gaze-lines="{_attr_json(list(lines), compact=False)}"')
    return (f'<button type="button" class="ui-gaze" aria-label="{escape(label, quote=True)}"{talk}>'
            f'<svg viewBox="36 36 188 188" aria-hidden="true" focusable="false">{round_face_shapes(_gaze=True)}</svg></button>')


def round_face_parts() -> tuple[dict[str, Any], ...]:
    """🎨 The parts of the round face (``round_face_shapes``), each with its default color: 頭, 頬, 目 and 口. 🫧 (``gaze_avatar_html``)
    reads them as ``--ui-gaze-<id>`` (⚙️'s 🫧 row paints those, for every 🫧 of the page); a face drawn with ``ids=True`` is
    painted on the ``targets`` (as the sensory face is). One drawing, one set of parts, wherever the face is shown.
    The one definition is ``pysaiyanweboo._chrome_face_parts``, which ⚙️'s 🫧 row reads without importing this module."""
    return _chrome_face_parts()


def round_face_wear() -> tuple[dict[str, Any], ...]:
    """👓 What the round face can wear, each with its emoji, its default color and its drawing (``{c}`` is the color). Lenses sit on
    the eyes (98,112 and 162,112), brows above them, a mustache over the mouth and a beard along the chin. Headwear (an item with ``right``) is drawn full size on the top of the head, where it rises above
    the 260×260 box (``top`` is how far), and is then placed (``round_face_shapes``): by default small on the upper right
    (``right``, a transform), mirrored for the upper left, or pulled down over the eyes (``eyes``)."""
    ring = '<circle cx="98" cy="112" r="23" {lens} stroke="{c}" stroke-width="5"/><circle cx="162" cy="112" r="23" {lens} stroke="{c}" stroke-width="5"/>' \
           '<path d="M 121 112 H 139 M 75 112 L 46 102 M 185 112 L 214 102" fill="none" stroke="{c}" stroke-width="5" stroke-linecap="round"/>'
    return ({"id": "glasses", "label": "👓", "default": "#1f2937", "top": 36, "shapes": ring.replace("{lens}", 'fill="none"')},
            {"id": "sunglasses", "label": "🕶️", "default": "#111827", "top": 36, "shapes": ring.replace("{lens}", 'fill="{c}"')},
            {"id": "brows", "label": "🤨", "default": "#1f2937", "top": 36,
             "shapes": '<path d="M 80 82 Q 98 68 116 82 M 144 82 Q 162 68 180 82" fill="none" stroke="{c}" stroke-width="7" stroke-linecap="round"/>'},
            {"id": "mustache", "label": "🥸", "default": "#44403c", "top": 36,
             "shapes": '<path d="M 130 148 Q 110 134 88 150 Q 110 164 130 152 Q 150 164 172 150 Q 150 134 130 148 Z" fill="{c}"/>'},
            {"id": "beard", "label": "🧔", "default": "#44403c", "top": 36,
             "shapes": '<path d="M 58 150 Q 62 216 130 218 Q 198 216 202 150 Q 180 198 130 198 Q 80 198 58 150 Z" fill="{c}"/>'},
            {"id": "tear", "label": "💧", "default": "#38bdf8", "top": 36,
             "shapes": '<path d="M 90 134 Q 78 154 90 160 Q 102 154 90 134 Z" fill="{c}" stroke="#1f2937" stroke-width="2"/>'},
            {"id": "sweat", "label": "💦", "default": "#38bdf8", "top": 36,
             "shapes": '<path d="M 192 70 Q 178 94 192 100 Q 206 94 192 70 Z" fill="{c}" stroke="#1f2937" stroke-width="2"/>'},
            {"id": "mask", "label": "😷", "default": "#f8fafc", "top": 36,
             "shapes": '<path d="M 46 138 L 84 146 M 214 138 L 176 146" fill="none" stroke="#1f2937" stroke-width="3"/>'
                       '<rect x="84" y="136" width="92" height="56" rx="14" fill="{c}" stroke="#1f2937" stroke-width="3"/>'
                       '<path d="M 96 156 H 164 M 96 172 H 164" fill="none" stroke="#94a3b8" stroke-width="3" stroke-linecap="round"/>'},
            {"id": "heart", "label": "💕", "default": "#e11d48", "top": 36,
             "shapes": '<path d="M 186 176 C 168 162 178 146 186 157 C 194 146 204 162 186 176 Z" fill="{c}" stroke="#1f2937" stroke-width="2"/>'},
            {"id": "monocle", "label": "🧐", "default": "#1f2937", "top": 36,
             "shapes": '<circle cx="162" cy="112" r="25" fill="none" stroke="{c}" stroke-width="5"/>'
                       '<path d="M 182 128 Q 206 150 196 196" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round"/>'},
            {"id": "bowtie", "label": "🤵", "default": "#1f2937", "top": 36, "bottom": 244,
             "shapes": '<path d="M 130 222 L 96 204 V 240 Z M 130 222 L 164 204 V 240 Z" fill="{c}" stroke="#6b7280" stroke-width="3" stroke-linejoin="round"/>'
                       '<circle cx="130" cy="222" r="8" fill="{c}" stroke="#6b7280" stroke-width="3"/>'},
            {"id": "headphones", "label": "🎧", "default": "#1f2937", "top": 20,
             "shapes": '<path d="M 44 126 C 40 12 220 12 216 126" fill="none" stroke="{c}" stroke-width="8" stroke-linecap="round"/>'
                       '<rect x="24" y="108" width="28" height="56" rx="12" fill="{c}" stroke="#6b7280" stroke-width="3"/>'
                       '<rect x="208" y="108" width="28" height="56" rx="12" fill="{c}" stroke="#6b7280" stroke-width="3"/>'},
            {"id": "beret", "label": "🧑‍🎨", "default": "#1f2937", "top": 12,
             "right": "translate(170 52) rotate(20) scale(.62) translate(-130 -58)", "eyes": "translate(0 50)",
             "shapes": '<path d="M 58 62 C 40 20 110 4 150 14 C 206 22 224 52 198 64 C 160 74 96 76 58 62 Z" fill="{c}" stroke="#6b7280" stroke-width="3" '
                       'stroke-linejoin="round"/><path d="M 138 14 L 142 2" fill="none" stroke="{c}" stroke-width="5" stroke-linecap="round"/>'},
            {"id": "hat", "label": "🎩", "default": "#1f2937", "top": -16,
             "right": "translate(182 60) rotate(24) scale(.5) translate(-130 -58)", "eyes": "translate(0 68)",
             "shapes": '<rect x="82" y="-10" width="96" height="66" rx="6" fill="{c}" stroke="#6b7280" stroke-width="3"/>'
                       '<rect x="82" y="34" width="96" height="14" fill="#b91c1c"/>'
                       '<rect x="48" y="48" width="164" height="14" rx="7" fill="{c}" stroke="#6b7280" stroke-width="3"/>'},
            {"id": "cap", "label": "🧢", "default": "#2563eb", "top": 8,
             "right": "translate(180 62) rotate(24) scale(.5) translate(-130 -76)", "eyes": "translate(-14 52)",
             "shapes": '<path d="M 56 76 Q 130 -24 204 76 Z" fill="{c}" stroke="#1f2937" stroke-width="4" stroke-linejoin="round"/>'
                       '<path d="M 150 62 Q 226 56 246 84 L 150 78 Z" fill="{c}" stroke="#1f2937" stroke-width="4" stroke-linejoin="round"/>'},
            {"id": "crown", "label": "👑", "default": "#facc15", "top": 0,
             "right": "translate(182 60) rotate(24) scale(.5) translate(-130 -64)", "eyes": "translate(0 62)",
             "shapes": '<path d="M 72 64 V 14 L 101 40 L 130 6 L 159 40 L 188 14 V 64 Z" fill="{c}" stroke="#1f2937" stroke-width="4" stroke-linejoin="round"/>'},
            {"id": "ribbon", "label": "🎀", "default": "#ec4899", "top": 24, "right": "", "eyes": "translate(-56 58)",
             "shapes": '<path d="M 186 54 L 156 34 V 74 Z M 186 54 L 216 34 V 74 Z" fill="{c}" stroke="#1f2937" stroke-width="4" stroke-linejoin="round"/>'
                       '<circle cx="186" cy="54" r="9" fill="{c}" stroke="#1f2937" stroke-width="4"/>'})


def round_face_looks() -> dict[str, dict[str, str]]:
    """👀 The eyes, mouths and cheeks the round face can have, by name; ``open``, ``smile`` and ``round`` cheeks are its own. An eye
    is drawn once per side (``{x}`` is the eye's centre, 98 or 162, with ``{x-14}``-style offsets; ``{e}`` is the eye color), a mouth
    once (``{m}`` is the mouth color). ``wink`` is an open left eye and a ``happy`` right one. ``oval`` is a tall eye filled with the
    eye color; ``none`` leaves the cheeks off."""
    dark, ring = "#1f2937", '<circle cx="{x}" cy="112" r="16" fill="{e}" stroke="#1f2937" stroke-width="3"/>'
    star = " ".join(f"{{x{round((17 if turn % 2 == 0 else 7) * math.sin(turn * math.pi / 5)):+d}}},"
                    f"{112 - round((17 if turn % 2 == 0 else 7) * math.cos(turn * math.pi / 5))}" for turn in range(10))
    line = f'fill="none" stroke="{dark}" stroke-width="5" stroke-linecap="round"'
    mouth = 'fill="none" stroke="{m}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"'
    return {"eyes": {
        "open": "", "wink": "",
        "happy": f'<path d="M {{x-14}} 118 Q {{x}} 98 {{x+14}} 118" {line}/>',
        "closed": f'<path d="M {{x-14}} 110 Q {{x}} 124 {{x+14}} 110" {line}/>',
        "wide": '<circle cx="{x}" cy="112" r="21" fill="{e}" stroke="#1f2937" stroke-width="3"/><circle cx="{x}" cy="112" r="6" fill="#111827"/>',
        "dots": '<circle cx="{x}" cy="112" r="8" fill="#111827"/>',
        "oval": '<ellipse cx="{x}" cy="112" rx="8" ry="16" fill="{e}"/>',
        "x": f'<path d="M {{x-11}} 101 L {{x+11}} 123 M {{x+11}} 101 L {{x-11}} 123" {line}/>',
        "up": ring + '<circle cx="{x+3}" cy="104" r="7" fill="#111827"/>',
        "side": ring + '<circle cx="{x-7}" cy="113" r="7" fill="#111827"/>',
        "hearts": '<path d="M {x} 126 C {x-24} 110 {x-11} 92 {x} 105 C {x+11} 92 {x+24} 110 {x} 126 Z" fill="#e11d48"/>',
        "stars": f'<polygon points="{star}" fill="#facc15" stroke="{dark}" stroke-width="2" stroke-linejoin="round"/>',
        "crying": '<path d="M {x-7} 116 V 198 Q {x} 206 {x+7} 198 V 116 Z" fill="#38bdf8" opacity="0.85"/>'
                  f'<path d="M {{x-14}} 108 Q {{x}} 122 {{x+14}} 108" {line}/>',
    }, "mouth": {
        "smile": "", "none": "",
        "grin": '<path d="M 94 160 Q 130 204 166 160 Z" fill="{m}" stroke="{m}" stroke-width="4" stroke-linejoin="round"/>'
                '<path d="M 104 164 H 156" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>',
        "flat": f'<path d="M 104 170 H 156" {mouth}/>',
        "frown": f'<path d="M 98 178 Q 130 156 162 178" {mouth}/>',
        "open": '<ellipse cx="130" cy="174" rx="12" ry="16" fill="{m}"/>',
        "small": '<circle cx="130" cy="172" r="6" fill="{m}"/>',
        "wavy": f'<path d="M 98 172 q 8 -10 16 0 t 16 0 t 16 0 t 16 0" {mouth}/>',
        "smirk": f'<path d="M 104 172 Q 138 178 160 158" {mouth}/>',
        "tongue": f'<path d="M 98 164 Q 130 184 162 164" {mouth}/><path d="M 118 175 Q 130 206 142 175 Z" fill="#fb7185" stroke="{{m}}" stroke-width="3"/>',
        "teeth": '<rect x="100" y="158" width="60" height="22" rx="9" fill="#ffffff" stroke="{m}" stroke-width="4"/>'
                 '<path d="M 100 169 H 160 M 120 158 V 180 M 140 158 V 180" fill="none" stroke="{m}" stroke-width="2"/>',
        "zip": f'<path d="M 100 170 H 160 M 110 163 V 177 M 122 163 V 177 M 134 163 V 177 M 146 163 V 177" {mouth}/>',
        "wail": '<path d="M 104 190 Q 130 146 156 190 Z" fill="{m}" stroke="{m}" stroke-width="4" stroke-linejoin="round"/>',
        "kiss": f'<path d="M 126 160 q 13 5 0 11 q 13 5 0 11" {mouth}/>',
    }, "cheeks": {"round": "", "none": ""}}


def round_face_expressions() -> dict[str, tuple[str, str, str]]:
    """😄 Named expressions of the round face: its eyes, its mouth (``round_face_looks``) and the emoji a terminal shows for it."""
    return {"smile": ("open", "smile", "😃"), "happy": ("happy", "grin", "😄"), "calm": ("closed", "smile", "😌"),
            "wink": ("wink", "smile", "😉"), "love": ("hearts", "smile", "😍"), "star": ("stars", "grin", "🤩"),
            "sleepy": ("closed", "small", "😴"), "surprised": ("wide", "open", "😲"), "neutral": ("dots", "flat", "😐"),
            "sad": ("open", "frown", "🙁"), "worried": ("wide", "frown", "😟"), "dizzy": ("x", "wavy", "😵"),
            "eyeroll": ("up", "flat", "🙄"), "smirk": ("side", "smirk", "😏"), "tongue": ("wink", "tongue", "😜"),
            "grimace": ("open", "teeth", "😬"), "silent": ("dots", "none", "😶"), "zipped": ("dots", "zip", "🤐"),
            "cry": ("crying", "wail", "😭"), "kiss": ("wink", "kiss", "😘")}


def round_face_emoji() -> dict[str, tuple[str, tuple[str, ...]]]:
    """🎭 The emoji the round face can draw: its expression and what it wears for each. Which feelings and scenes an emoji suits is
    TaxOntOy's vocabulary (``taxolib.emoji_moods``), not kept here; an emoji missing from this table is shown as text."""
    return {"😃": ("smile", ()),
            "😄": ("happy", ()),
            "😌": ("calm", ()),
            "😉": ("wink", ()),
            "😍": ("love", ()),
            "🤩": ("star", ()),
            "😘": ("kiss", ("heart",)),
            "😴": ("sleepy", ()),
            "😲": ("surprised", ()),
            "😐": ("neutral", ()),
            "🙁": ("sad", ()),
            "😢": ("sad", ("tear",)),
            "😭": ("cry", ()),
            "😟": ("worried", ()),
            "😵": ("dizzy", ()),
            "🙄": ("eyeroll", ()),
            "😏": ("smirk", ()),
            "😜": ("tongue", ()),
            "😬": ("grimace", ()),
            "😶": ("silent", ()),
            "🤐": ("zipped", ()),
            "😅": ("happy", ("sweat",)),
            "😷": ("neutral", ("mask",)),
            "🤓": ("smile", ("glasses",)),
            "😎": ("smile", ("sunglasses",)),
            "🥸": ("smile", ("glasses", "brows", "mustache")),
            "🤠": ("happy", ("hat-full",)),
            "🤴": ("smile", ("crown-full",))}


def _round_face_look(expression: str | None, eyes: str | None, mouth: str | None) -> tuple[str, str, str]:
    """The (eyes, mouth, emoji) of a face: a named expression, with either part named on its own in its place."""
    known, looks = round_face_expressions(), round_face_looks()
    if expression is not None and (not isinstance(expression, str) or expression not in known):
        raise ValueError(f"a round face expression is one of {', '.join(known)}: {expression!r}")
    look = [*known[expression or "smile"]]
    for at, (part, value) in enumerate((("eyes", eyes), ("mouth", mouth))):
        if value is not None:
            if not isinstance(value, str) or value not in looks[part]:
                raise ValueError(f"round face {part} are one of {', '.join(looks[part])}: {value!r}")
            look[at] = value
    return look[0], look[1], next((emoji for a, b, emoji in known.values() if (a, b) == (look[0], look[1])), "😃")


def _round_face_cheeks(cheeks: str | None) -> str:
    """The cheek look: ``round`` (the face's own) or ``none``."""
    looks = round_face_looks()["cheeks"]
    if cheeks is None:
        return "round"
    if not isinstance(cheeks, str) or cheeks not in looks:
        raise ValueError(f"round face cheeks are one of {', '.join(looks)}: {cheeks!r}")
    return cheeks


def round_face_heads() -> dict[str, dict[str, Any]]:
    """🫧 The outlines a face can have, each a path around the same features (eyes at 98,112 and 162,112, the mouth below them) and
    how far it rises (``top``): ``round`` is the round face's own circle, drawn as a circle."""
    return {"round": {"top": 36, "path": ""},
            "blob": {"top": 30, "path": "M 130 42 C 176 34 222 66 218 118 C 232 160 196 214 142 214 C 92 226 40 190 44 138 C 30 92 78 44 130 42 Z"},
            "cloud": {"top": 20, "path": "M 78 212 H 182 A 46 46 0 0 0 208 134 A 50 50 0 0 0 150 62 A 44 44 0 0 0 78 70 A 42 42 0 0 0 52 134 "
                                         "A 46 46 0 0 0 78 212 Z"},
            "flower": {"top": 36, "path": "M 99.2 55.6 A 34 34 0 0 1 160.8 55.6 A 34 34 0 0 1 204.4 99.2 A 34 34 0 0 1 204.4 160.8 A 34 34 0 0 1 160.8 204.4 A 34 34 0 0 1 99.2 204.4 A 34 34 0 0 1 55.6 160.8 A 34 34 0 0 1 55.6 99.2 A 34 34 0 0 1 99.2 55.6 Z"},
            "square": {"top": 36, "path": "M 82 46 H 178 Q 214 46 214 82 V 178 Q 214 214 178 214 H 82 Q 46 214 46 178 V 82 Q 46 46 82 46 Z"},
            "triangle": {"top": 30, "path": "M 130 40 Q 146 40 156 58 L 224 178 Q 238 208 204 212 L 56 212 Q 22 208 36 178 L 104 58 Q 114 40 130 40 Z"},
            "diamond": {"top": 28, "path": "M 130 36 Q 142 36 152 48 L 216 118 Q 226 130 216 142 L 152 212 Q 142 224 130 224 Q 118 224 108 212 "
                                           "L 44 142 Q 34 130 44 118 L 108 48 Q 118 36 130 36 Z"},
            "heart": {"top": 36, "path": "M 130 218 C 56 172 28 120 44 84 C 58 44 112 44 130 80 C 148 44 202 44 216 84 C 232 120 204 172 130 218 Z"},
            "drop": {"top": 20, "path": "M 130 28 C 148 66 212 98 212 138 A 82 82 0 0 1 48 138 C 48 98 112 66 130 28 Z"}}


def _round_face_wear_by_id() -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in round_face_wear()}


def _is_single_emoji(text: Any) -> bool:
    return (isinstance(text, str) and len(text) <= 16
            and sum(unicodedata.category(mark) == "So" and text[max(at - 1, 0)] != "\u200d" for at, mark in enumerate(text)) == 1
            and all(unicodedata.category(mark) in ("So", "Sk", "Mn", "Me", "Cf") for mark in text))


def _round_face_solid_head(drawn: str, outline: str, head_color: str) -> tuple[str, str]:
    red, green, blue = (int(head_color[at:at + 2], 16) / 255 for at in (1, 3, 5))
    hue, light, sat = colorsys.rgb_to_hls(red, green, blue)
    def tone(level: float) -> str:
        return "#" + "".join(f"{round(part * 255):02x}" for part in colorsys.hls_to_rgb(hue, max(0.0, min(1.0, level)), sat))
    # the light is the same outline drawn again, smaller toward the upper left and lighter: no gradient, so no id for faces to share
    head = ('<ellipse class="ui-face-shadow" cx="130" cy="226" rx="64" ry="8" fill="#000000" opacity="0.2"/>'
            f'<{drawn} class="ui-face-head" {outline} fill="{tone(light - .16)}" stroke="#1f2937" stroke-width="4"/>'
            '<g class="ui-face-light">'
            + "".join(f'<{drawn} {outline} fill="{paint}" transform="translate({x} {y}) scale({scale}) translate(-{x} -{y})"/>'
                      for scale, x, y, paint in ((".9", 108, 100, head_color), (".6", 100, 88, tone(light + .1)))) + "</g>")
    gloss = '<ellipse class="ui-face-shine" cx="94" cy="78" rx="26" ry="14" fill="#ffffff" opacity="0.45" transform="rotate(-28 94 78)"/>'
    return head, gloss


def _round_face_kaomoji_html(named: str, size: int, *, expression: str | None, eyes: str | None, mouth: str | None,
                             wear: Sequence[str], colors: Mapping[str, str] | None, shape: str, badge: str) -> str:
    if shape != "round":
        raise ValueError("a kaomoji face takes no shape")
    paint = dict(colors or {})
    if any(part not in ("head", "eyes", "mouth") or not isinstance(value, str) or not _PART_HEX6.fullmatch(value)
           for part, value in paint.items()):
        raise ValueError("a kaomoji face colors head (its ground), eyes and mouth, each #RRGGBB")
    text = round_face_kaomoji(expression=expression, eyes=eyes, mouth=mouth, wear=wear)   # "(" eye mouth eye … ")" …
    def glyph(at: int, part: str) -> str:
        return f'<span style="color:{paint[part]}">{escape(text[at])}</span>' if part in paint else escape(text[at])
    ground = f";background:{paint['head']};padding:.25em .5em;border-radius:1em" if "head" in paint else ""
    return (f'<span class="ui-face" {named} style="display:inline-block;font-size:{size // 4}px;line-height:1;white-space:nowrap{ground}">'
            + "(" + glyph(1, "eyes") + glyph(2, "mouth") + glyph(3, "eyes") + escape(text[4:])
            + (f'<sup class="ui-face-badge" style="font-size:.75em">{escape(badge)}</sup>' if badge else "") + "</span>")


def round_face_kaomoji(*, expression: str | None = None, eyes: str | None = None, mouth: str | None = None, wear: Sequence[str] = ()) -> str:
    """(・ω・) The round face as a kaomoji: one glyph per eye and for the mouth (the same looks as ``round_face_looks``), in
    brackets. Sweat and a tear go inside the right bracket, a heart after it; other things it wears follow as their emoji."""
    eye_look, mouth_look, _ = _round_face_look(expression, eyes, mouth)
    eye = {"open": "・", "happy": "＾", "closed": "－", "wide": "°", "dots": "･", "oval": "｜", "x": "×", "up": "￣", "side": "￢",
           "hearts": "♡", "stars": "☆", "crying": "T"}
    mouths = {"smile": "ω", "none": " ", "grin": "▽", "flat": "_", "frown": "へ", "open": "o", "small": "。", "wavy": "～", "smirk": "ー",
              "tongue": "ｐ", "teeth": "皿", "zip": "×", "wail": "Д", "kiss": "3"}
    left, right = ("・", "＜") if eye_look == "wink" else (eye[eye_look], eye[eye_look])
    worn = [item for item, _ in _round_face_worn(wear)]
    worn_by_id = _round_face_wear_by_id()
    return ("(" + left + mouths[mouth_look] + right + ("｡" if "tear" in worn else "") + (";" if "sweat" in worn else "") + ")"
            + ("♡" if "heart" in worn else "") + "".join(worn_by_id[item]["label"] for item in worn if item not in ("tear", "sweat", "heart")))


def round_face_shapes(*, ids: bool = False, colors: Mapping[str, str] | None = None, wear: Sequence[str] = (),
                      expression: str | None = None, eyes: str | None = None, mouth: str | None = None, cheeks: str | None = None,
                      style: str = "flat", shape: str = "round", _gaze: bool = False) -> str:
    """🙂 The round face, the one drawing (SVG shapes in a 260×260 box, centred at 130,130): head, cheeks, eyes with pupils, mouth.
    🫧 wraps it in a small ``<svg>``; the sensory face (``pswlib.sensory_face``) draws it large with ``ids=True``, which gives each
    shape the id its script and its 🎨 targets use. The classes (``ui-face-*``) are the same either way. ``colors`` paints parts
    (``round_face_parts`` ids, each ``#RRGGBB``) in place of their defaults, for a face drawn where no stylesheet reaches it.
    ``wear`` puts ``round_face_wear`` items on it, drawn last in the order given; ``colors`` paints a worn item by its id too.
    Headwear sits small on the upper right; ``hat-left`` puts it on the upper left, ``hat-eyes`` pulls it down over the eyes and
    ``hat-full`` wears it full size on the top of the head (the same for ``cap``, ``crown`` and ``ribbon``).
    ``expression`` (``round_face_expressions``) or ``eyes`` and ``mouth`` (``round_face_looks``) change its look; ``cheeks`` is
    ``round`` or ``none``. Its own look (open eyes, a smile, round cheeks) is the drawing the 🫧 animates and the only one that takes ``ids``."""
    eye_look, mouth_look, _ = _round_face_look(expression, eyes, mouth)
    cheek_look = _round_face_cheeks(cheeks)
    if style not in ("flat", "solid"):
        raise ValueError(f"a drawn round face is flat or solid: {style!r}")
    heads = round_face_heads()
    if not isinstance(shape, str) or shape not in heads:
        raise ValueError(f"a face shape is one of {', '.join(heads)}: {shape!r}")
    if ids and ((eye_look, mouth_look, cheek_look) != ("open", "smile", "round") or style != "flat" or shape != "round"):
        raise ValueError("only the round face's own look takes ids")
    worn = _round_face_wear_by_id()
    placed = _round_face_worn(wear)
    color = {p["id"]: p["default"] for p in round_face_parts()} | {item: worn[item]["default"] for item, _ in placed}
    for part, value in (colors or {}).items():
        if part not in color or not isinstance(value, str) or _PART_HEX6.fullmatch(value) is None:
            raise ValueError(f"a round face part is one of {', '.join(color)} with a #RRGGBB color: {part!r}")
        color[part] = value
    def at(name: str) -> str:
        return f' id="{name}"' if ids else ""
    eyes_open = "".join(f'<circle{at("eye-" + side)} class="ui-face-eye" cx="{x}" cy="112" r="16" fill="{color["eyes"]}" stroke="#1f2937" stroke-width="3"/>'
                   for side, x in (("left", 98), ("right", 162)))
    pupils = "".join(f'<circle{at("pupil-" + side)} class="ui-face-pupil" cx="{x}" cy="112" r="7" fill="#111827"/>'
                     for side, x in (("left", 98), ("right", 162)))
    cheeks = "" if cheek_look == "none" else "".join(
        f'<circle{at("cheek-" + side)} class="ui-face-cheek" cx="{x}" cy="148" r="12" fill="{color["cheeks"]}" opacity="0.25"/>'
        for side, x in (("left", 84), ("right", 176)))
    looks = round_face_looks()

    def eye(look: str, x: int) -> str:
        if look == "open":
            return (f'<circle class="ui-face-eye" cx="{x}" cy="112" r="16" fill="{color["eyes"]}" stroke="#1f2937" stroke-width="3"/>'
                    f'<circle class="ui-face-pupil" cx="{x}" cy="112" r="7" fill="#111827"/>')
        return re.sub(r"\{x([+-]\d+)?\}", lambda offset: str(x + int(offset.group(1) or 0)), looks["eyes"][look]).replace("{e}", color["eyes"])
    eye_shapes = (f'{eyes_open}<g class="ui-face-pupils">{pupils}</g>' if eye_look == "open" else
                  eye("open", 98) + eye("happy", 162) if eye_look == "wink" else eye(eye_look, 98) + eye(eye_look, 162))
    mouth_shapes = (f'<path{at("face-mouth")} class="ui-face-mouth" d="M 98 164 Q 130 184 162 164" fill="none" stroke="{color["mouth"]}" '
                    'stroke-width="4" stroke-linecap="round"/>' if mouth_look == "smile" else
                    "" if mouth_look == "none" else f'<g class="ui-face-mouth">{looks["mouth"][mouth_look].replace("{m}", color["mouth"])}</g>')
    outline = 'cx="130" cy="130" r="88"' if shape == "round" else f'd="{heads[shape]["path"]}" stroke-linejoin="round"'
    drawn = "circle" if shape == "round" else "path"
    head = f'<{drawn}{at("face-head")} class="ui-face-head" {outline} fill="{color["head"]}" stroke="#1f2937" stroke-width="4"/>'
    gloss = ""
    if style == "solid":                                # 🔮 a ball: light from the upper left, a darker rim, a shine and a shadow on the ground
        head, gloss = _round_face_solid_head(drawn, outline, color["head"])
    elif _gaze:   # The same solid head overlay; keep one set of animated eyes and mouth.
        solid, shine = _round_face_solid_head(drawn, outline, color["head"])
        gloss = '<g class="ui-gaze-solid">' + solid + shine + "</g>"
    return (head + gloss
            + cheeks + f'<g class="ui-face-eyes">{eye_shapes}</g>' + mouth_shapes
            + "".join(f'<g class="ui-face-wear" data-wear="{item}"'
                      + {"right": f' transform="{worn[item].get("right", "")}"', "eyes": f' transform="{worn[item].get("eyes", "")}"',
                         "left": f' transform="translate(260 0) scale(-1 1) {worn[item].get("right", "")}"'.replace(' "', '"')}.get(place, "")
                      .replace(' transform=""', "")
                      + ">" + worn[item]["shapes"].replace("{c}", color[item]) + "</g>" for item, place in placed))


def _round_face_worn(wear: Sequence[str]) -> list[tuple[str, str]]:
    """What a ``wear`` list names, as (item id, place): the place is ``""`` for a lens, else ``right`` (the default), ``left``,
    ``eyes`` or ``full``. An unknown name, a place on a lens and an item named twice are refused."""
    worn = _round_face_wear_by_id()
    placed = []
    for name in ([] if isinstance(wear, str) else wear):
        item, dash, place = name.partition("-") if isinstance(name, str) else ("", "", "")
        if item not in worn or bool(dash) != bool(place) or (place not in ("", "left", "right", "eyes", "full") if "right" in worn[item] else place):
            break
        placed.append((item, (place or "right") if "right" in worn[item] else ""))
    if isinstance(wear, str) or len(placed) != len(wear) or len({item for item, _ in placed}) != len(placed):
        raise ValueError(f"a round face wears each of {', '.join(worn)} at most once (headwear may end in -left, -right, -eyes or "
                         f"-full): {wear!r}")
    return placed


def round_face_html(*, wear: Sequence[str] = (), colors: Mapping[str, str] | None = None, size: int = 96, label: str = "",
                    expression: str | None = None, eyes: str | None = None, mouth: str | None = None, cheeks: str | None = None,
                    emoji: str = "", style: str = "flat", shape: str = "round", badge: str = "") -> str:
    """🙂 The round face as one static picture: ``size`` px wide (32..256), taller when it wears something on its head. With a
    ``label`` it is an image with that name; without one it is decoration. ``emoji`` asks for the face of one emoji: an emoji the
    round face can draw (``round_face_emoji``) is drawn, wearing what its entry lists and then ``wear``; any other is shown as
    text in the face's place (every face the platform's font has, but not drawn here: no wear, colors or look goes with it).
    ``style`` is ``flat`` (the drawing), ``solid`` (the same face as a shaded ball with a shine and a ground shadow) or
    ``kaomoji`` (``round_face_kaomoji`` as text; its ``colors`` are ``head`` for a tinted ground behind it and ``eyes`` and ``mouth``
    for those glyphs). ``shape`` gives a drawn face another outline (``round_face_heads``). ``badge`` is one small emoji at the
    lower right of any of them (💤, 💬, 🔔): a sign beside the face, not part of it. ``cheeks`` is ``round`` or ``none``
    (``round_face_looks``)."""
    _round_face_cheeks(cheeks)
    if type(size) is not int or not 32 <= size <= 256:
        raise ValueError("a round face is 32..256 px wide")
    if style not in ("flat", "solid", "kaomoji"):
        raise ValueError(f"a round face style is flat, solid or kaomoji: {style!r}")
    name = _spec_text(label, "face label", limit=100) if label else ""
    named = f'role="img" aria-label="{escape(name, quote=True)}"' if name else 'aria-hidden="true"'
    if badge and not _is_single_emoji(badge):
        raise ValueError("a face badge is one emoji")
    if emoji:
        if expression:
            raise ValueError("a face takes one of emoji and expression")
        drawn = round_face_emoji().get(emoji) if isinstance(emoji, str) else None
        if drawn:
            expression, wear = drawn[0], [*drawn[1], *wear]
        elif wear or colors or eyes or mouth or cheeks or not _is_single_emoji(emoji):
            raise ValueError("a face emoji is one emoji; one the round face cannot draw takes no wear, colors or look")
        else:
            return (f'<span class="ui-face" {named} style="display:inline-block;font-size:{size * 7 // 8}px;line-height:1">{escape(emoji)}'
                    + (f'<span class="ui-face-badge" style="font-size:.375em;margin-left:-.5em;vertical-align:bottom">{escape(badge)}</span>'
                       if badge else "") + "</span>")
    if style == "kaomoji":
        return _round_face_kaomoji_html(named, size, expression=expression, eyes=eyes, mouth=mouth,
                                        wear=wear, colors=colors, shape=shape, badge=badge)
    shapes = round_face_shapes(colors=colors, wear=wear, expression=expression, eyes=eyes, mouth=mouth, cheeks=cheeks,
                               style=style, shape=shape)
    worn, placed = _round_face_wear_by_id(), _round_face_worn(wear)
    top = min([round_face_heads()[shape]["top"]] + [worn[item]["top"] if place in ("full", "") else 8 for item, place in placed
                                                     if place in ("full", "left", "right", "")])
    bottom = max([240 if style == "solid" else 224] + [worn[item].get("bottom", 0) for item, _ in placed])   # the ball's shadow, a bow tie
    return (f'<svg class="ui-face" viewBox="16 {top} 228 {bottom - top}" width="{size}" height="{round(size * (bottom - top) / 228)}" '
            f'{named} focusable="false">{shapes}'
            + (f'<text class="ui-face-badge" x="204" y="{bottom - 12}" font-size="72" text-anchor="middle">{escape(badge)}</text>'
               if badge else "") + "</svg>")


# ⬇️ The shared helpers, imported after the definitions above: importing this module first then finishes it before
# pysaiyanweboo (which imports it back for the gaze-avatar component) asks for its names.
from pswlib.chrome import _CHROME_WORDS, _chrome_face_parts  # noqa: E402
from pswlib.shared import _PART_HEX6, _attr_json, _element_id, _spec_text


GAZE_AVATAR_CSS = """
button.ui-gaze,.ui-front-bar button.ui-gaze {
  display:inline-grid;place-items:center;width:44px;height:44px;padding:0;border:0;
  background:transparent;border-radius:50%;vertical-align:middle;cursor:pointer;
}
.ui-gaze:focus-visible {outline:2px solid currentColor;outline-offset:-2px}
.ui-gaze svg {display:block;width:40px;height:40px}
:root[data-ui-face-style="solid"] .ui-gaze svg {overflow:visible}
.ui-gaze .ui-gaze-solid {display:none}
:root[data-ui-face-style="solid"] .ui-gaze .ui-gaze-solid {display:inline}
:root[data-ui-face-style="solid"] .ui-gaze svg > .ui-face-head {visibility:hidden}
:root[data-ui-face-style="solid"] .ui-gaze .ui-gaze-solid .ui-face-head {
  fill:color-mix(in srgb,var(--ui-gaze-head,#fde68a) 76%,black);
}
.ui-gaze .ui-gaze-solid .ui-face-light > :first-child {fill:var(--ui-gaze-head,#fde68a)}
.ui-gaze .ui-gaze-solid .ui-face-light > :last-child {
  fill:color-mix(in srgb,var(--ui-gaze-head,#fde68a) 76%,white);
}
.ui-gaze .ui-face-pupils {animation:ui-gaze-wander 7s ease-in-out infinite}
.ui-gaze .ui-face-eyes {transform-box:fill-box;transform-origin:center;animation:ui-gaze-blink 4.6s linear infinite}
.ui-gaze[data-looking] .ui-face-pupils {animation:none;transform:translate(var(--gaze-x),var(--gaze-y));transition:transform 110ms ease-out}
@keyframes ui-gaze-wander {
  0%,20%,95%,100% {transform:translate(0,0)} 32%,48% {transform:translate(6px,-2px)} 65%,80% {transform:translate(-6px,2px)}
}
@keyframes ui-gaze-blink {0%,90%,96%,100% {transform:scaleY(1)} 93% {transform:scaleY(.14)}}
@media (prefers-reduced-motion:reduce) {
  .ui-gaze .ui-face-eyes,.ui-gaze .ui-face-pupils,.ui-gaze[data-looking] .ui-face-pupils {animation:none;transform:none;transition:none}
}
""" + "".join(f".ui-gaze .{cls} {{{p['paint']}:var(--ui-gaze-{p['id']},{p['default']})}}\n"
              for p, cls in zip(round_face_parts(), ("ui-face-head", "ui-face-cheek", "ui-face-eye", "ui-face-mouth")))


GAZE_AVATAR_JS = """
for (const face of (typeof document === 'undefined' ? [] : document.querySelectorAll('.ui-gaze'))) {
  if (face.hasAttribute('data-gaze-bound')) continue;
  face.setAttribute('data-gaze-bound', '');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const eyes = face.querySelector('.ui-face-eyes');
  let idleTimer, frame, x, y;
  function rest() {
    cancelAnimationFrame(frame);
    clearTimeout(idleTimer);
    frame = 0;
    delete face.dataset.looking;
  }
  function look() {
    frame = 0;
    const rect = face.getBoundingClientRect();
    const dx = x - rect.left - rect.width / 2;
    const dy = y - rect.top - rect.height / 2;
    const distance = Math.max(22, Math.hypot(dx, dy));
    face.style.setProperty('--gaze-x', (8 * dx / distance).toFixed(2) + 'px');
    face.style.setProperty('--gaze-y', (6 * dy / distance).toFixed(2) + 'px');
    face.dataset.looking = '';
    clearTimeout(idleTimer);
    idleTimer = setTimeout(rest, 1500);
  }
  function point(event) {
    if (reduced.matches || !event.isPrimary) return;
    x = event.clientX;
    y = event.clientY;
    if (!frame) frame = requestAnimationFrame(look);
  }
  document.addEventListener('pointermove', point, {passive:true});
  document.addEventListener('pointerdown', point, {passive:true});
  // A short tap leaves the viewport before its queued gaze frame can run.
  document.documentElement.addEventListener('pointerleave', e => {if (e.pointerType !== 'touch') rest()});
  window.addEventListener('blur', rest);
  reduced.addEventListener('change', rest);
  const target = face.dataset.uiGazeSpeaks ? document.getElementById(face.dataset.uiGazeSpeaks) : null;
  if (target) {
    const slot = target.querySelector('[data-ui-slot]') || target;
    const lines = JSON.parse(face.dataset.uiGazeLines);
    let line = -1;
    if (!slot.hasAttribute('aria-live')) slot.setAttribute('aria-live', 'polite');
    const say = content => {
      slot.replaceChildren(content);
      target.hidden = false;
      face.dataset.speaking = '';
    };
    face.addEventListener('ui-gaze-say', event => say(event.detail));
    face.addEventListener('click', () => {
      if (lines.length) say(lines[line = (line + 1) % lines.length]);
    });
  }
  face.addEventListener('click', () => {
    if (!reduced.matches) eyes.animate([
      {transform:'scaleY(1)'}, {transform:'scaleY(.12)',offset:.4}, {transform:'scaleY(1)'}
    ], 260);
  });
}
"""


def round_face_toon(*, expression: str | None = None, eyes: str | None = None, mouth: str | None = None,
                    cheeks: str | None = None, wear: Sequence[str] = (), colors: Mapping[str, str] | None = None,
                    size: int | None = None, label: str = "", style: str = "flat", shape: str = "round",
                    badge: str = "") -> str:
    """🙂 The round face as one TOON ``face`` block (the Portfolio's ``blocks[1]:`` form), defaults omitted.

    The editing counterpart of ``round_face_html``: the same vocabulary (expression, eyes, mouth, cheeks, wear,
    colors, size, label, style, shape, badge), validated by drawing it, written as the TOON a page author pastes
    into a document. ``parse_round_face_toon`` reads exactly this form back, so an editor can round-trip a face
    between controls and TOON text without a second vocabulary."""
    round_face_html(wear=wear, colors=colors, size=96 if size is None else size, label=label, expression=expression,
                    eyes=eyes, mouth=mouth, cheeks=cheeks, style=style, shape=shape, badge=badge)
    lines = ["blocks[1]:", "  - type: face"]
    for key, value in (("expression", expression), ("eyes", eyes), ("mouth", mouth), ("cheeks", cheeks),
                       ("shape", shape if shape != "round" else None), ("style", style if style != "flat" else None),
                       ("badge", badge or None)):
        if value:
            lines.append(f"    {key}: {value}")
    if wear:
        lines.append(f"    wear[{len(wear)}]: {','.join(wear)}")
    if colors:
        lines.append("    colors:")
        lines += [f'      {part}: "{colors[part]}"' for part in sorted(colors)]
    if size is not None:
        lines.append(f"    size: {size}")
    if label:
        lines.append(f"    label: {label}")
    return "\n".join(lines) + "\n"


def parse_round_face_toon(text: str) -> dict[str, Any]:
    """🙂 Read one TOON ``face`` block (``round_face_toon``'s form) back into its spec dict.

    Only that block form is read: ``blocks[1]:`` holding one ``- type: face`` with the face keys, ``wear[n]:`` a
    comma list and ``colors:`` a nested map. Anything else, an unknown key or a value the face cannot draw is
    refused, so edited TOON fails loudly instead of silently dropping a part of the face."""
    if not isinstance(text, str):
        raise ValueError("round face TOON is text")
    rows = [row.rstrip() for row in text.strip().splitlines() if row.strip()]
    if len(rows) < 2 or rows[0] != "blocks[1]:" or rows[1] != "  - type: face":
        raise ValueError("round face TOON is one blocks[1] face block")
    spec: dict[str, Any] = {"wear": (), "colors": {}}
    plain = {"expression", "eyes", "mouth", "cheeks", "shape", "style", "badge", "label"}
    at = 2
    while at < len(rows):
        row = rows[at]
        wear = re.fullmatch(r"    wear\[(\d+)\]: (.+)", row)
        if wear:
            names = tuple(name.strip() for name in wear.group(2).split(","))
            if int(wear.group(1)) != len(names) or not all(names):
                raise ValueError(f"round face wear count does not match its list: {row!r}")
            spec["wear"] = names
        elif row == "    colors:":
            at += 1
            while at < len(rows) and rows[at].startswith("      "):
                part = re.fullmatch(r'      ([a-z]+): "(#[0-9a-fA-F]{6})"', rows[at])
                if not part:
                    raise ValueError(f"round face colors are part: \"#RRGGBB\": {rows[at]!r}")
                spec["colors"][part.group(1)] = part.group(2)
                at += 1
            at -= 1
        elif row.startswith("    size: "):
            if not row.removeprefix("    size: ").isdigit():
                raise ValueError(f"round face size is a whole number: {row!r}")
            spec["size"] = int(row.removeprefix("    size: "))
        elif ": " in row and row.startswith("    ") and row[4:].split(": ", 1)[0] in plain:
            key, value = row[4:].split(": ", 1)
            spec[key] = value
        else:
            raise ValueError(f"round face TOON has no such line: {row!r}")
        at += 1
    round_face_toon(**{**spec, "colors": spec["colors"] or None})   # the drawing validates every value
    return spec


def round_face_editor_html(*, label: str = "丸顔編集") -> str:
    """🙂 丸顔編集工房: edit the round face with controls and its TOON, kept in step both ways.

    A dedicated studio surface, not the common header: the header's ⚙️ keeps the quick part colors and style for
    every page, while this editor (expression, eyes, mouth, cheeks, shape, style, wear, part colors, size, label)
    needs room for a preview and the TOON text. The TOON is the source of truth a page author copies into a
    document; editing it re-reads the controls, and a line the face cannot draw is reported, not dropped. The
    preview redraws the flat face from the same Python tables (heads, looks, wear) the drawing uses."""
    looks, worn = round_face_looks(), _round_face_wear_by_id()
    tables = {"expressions": {name: list(look) for name, look in round_face_expressions().items()},
              "looks": looks, "heads": {name: head["path"] for name, head in round_face_heads().items()},
              "wear": {item: {key: worn[item].get(key, "") for key in ("shapes", "right", "eyes", "default")}
                       for item in worn},
              "parts": {part["id"]: part["default"] for part in round_face_parts()}}

    def select(key: str, names: Sequence[str], chosen: str = "") -> str:
        options = "".join(f'<option value="{escape(name, quote=True)}"{" selected" if name == chosen else ""}>'
                          f"{escape(name)}</option>" for name in names)
        return f'<label>{key} <select data-face-edit="{key}">{options}</select></label>'

    controls = "".join([select("expression", ["", *round_face_expressions()]), select("eyes", ["", *looks["eyes"]]),
                        select("mouth", ["", *looks["mouth"]]), select("cheeks", ["", *looks["cheeks"]]),
                        select("shape", list(round_face_heads()), "round"), select("style", ["flat", "solid", "kaomoji"], "flat")])
    wear_boxes = "".join(f'<label><input type="checkbox" data-face-wear="{item}"> {worn[item]["label"]} {item}</label>'
                         for item in worn)
    color_inputs = "".join(f'<label>{part["id"]} <input type="color" data-face-color="{part["id"]}" '
                           f'value="{part["default"]}"></label>' for part in round_face_parts())
    return (f'<section class="ui-face-editor" aria-label="{escape(label, quote=True)}" data-tables="{_attr_json(tables)}">'
            f"<h2>🙂 {escape(label)}</h2>"
            f'<div data-face-preview role="img" aria-label="{escape(label, quote=True)}">'
            f'<svg viewBox="0 0 260 260" width="200" height="200">{round_face_shapes()}</svg></div>'
            f"<div>{controls}</div><fieldset><legend>wear</legend>{wear_boxes}</fieldset>"
            f"<div>{color_inputs}"
            '<label>size <input type="number" data-face-edit="size" min="32" max="256" placeholder="96"></label>'
            '<label>label <input type="text" data-face-edit="label" maxlength="100"></label></div>'
            f'<label>TOON <textarea data-face-toon rows="10" cols="48">{escape(round_face_toon())}</textarea></label>'
            '<button type="button" data-face-copy>TOONをコピー</button>'
            '<p data-face-error aria-live="polite"></p>'
            f"<script>{ROUND_FACE_EDITOR_JS}</script></section>")


ROUND_FACE_EDITOR_JS = """
for (const editor of document.querySelectorAll('.ui-face-editor')) {
  if (editor.hasAttribute('data-face-bound')) continue;
  editor.setAttribute('data-face-bound', '');
  const tables = JSON.parse(editor.dataset.tables);
  const preview = editor.querySelector('[data-face-preview] svg');
  const toon = editor.querySelector('[data-face-toon]');
  const error = editor.querySelector('[data-face-error]');
  const field = key => editor.querySelector(`[data-face-edit="${key}"]`);
  function spec() {
    const colors = {};
    for (const input of editor.querySelectorAll('[data-face-color]'))
      if (input.value !== tables.parts[input.dataset.faceColor]) colors[input.dataset.faceColor] = input.value;
    return {expression: field('expression').value, eyes: field('eyes').value, mouth: field('mouth').value,
            cheeks: field('cheeks').value, shape: field('shape').value, style: field('style').value,
            wear: [...editor.querySelectorAll('[data-face-wear]:checked')].map(box => box.dataset.faceWear),
            colors, size: field('size').value, label: field('label').value.trim()};
  }
  function draw(face) {
    const look = tables.expressions[face.expression || 'smile'];
    const eyeLook = face.eyes || look[0], mouthLook = face.mouth || look[1];
    const color = {...tables.parts, ...face.colors};
    for (const item of face.wear) color[item] = color[item] || tables.wear[item].default;
    const eye = (name, x) => name === 'open'
      ? `<circle cx="${x}" cy="112" r="16" fill="${color.eyes}" stroke="#1f2937" stroke-width="3"/><circle cx="${x}" cy="112" r="7" fill="#111827"/>`
      : tables.looks.eyes[name].replace(/\\{x([+-]\\d+)?\\}/g, (_, offset) => x + Number(offset || 0)).replaceAll('{e}', color.eyes);
    const eyes = eyeLook === 'open' ? eye('open', 98) + eye('open', 162)
      : eyeLook === 'wink' ? eye('open', 98) + eye('happy', 162) : eye(eyeLook, 98) + eye(eyeLook, 162);
    const mouth = mouthLook === 'smile'
      ? `<path d="M 98 164 Q 130 184 162 164" fill="none" stroke="${color.mouth}" stroke-width="4" stroke-linecap="round"/>`
      : mouthLook === 'none' ? '' : tables.looks.mouth[mouthLook].replaceAll('{m}', color.mouth);
    const cheeks = face.cheeks === 'none' ? ''
      : [84, 176].map(x => `<circle cx="${x}" cy="148" r="12" fill="${color.cheeks}" opacity="0.25"/>`).join('');
    const head = face.shape === 'round'
      ? `<circle cx="130" cy="130" r="88" fill="${color.head}" stroke="#1f2937" stroke-width="4"/>`
      : `<path d="${tables.heads[face.shape]}" stroke-linejoin="round" fill="${color.head}" stroke="#1f2937" stroke-width="4"/>`;
    const worn = face.wear.map(item => {
      const place = tables.wear[item].right ? ` transform="${tables.wear[item].right}"` : '';
      return `<g${place}>${tables.wear[item].shapes.replaceAll('{c}', color[item])}</g>`;
    }).join('');
    preview.innerHTML = head + cheeks + eyes + mouth + worn;
  }
  function write(face) {
    const lines = ['blocks[1]:', '  - type: face'];
    for (const key of ['expression', 'eyes', 'mouth', 'cheeks'])
      if (face[key]) lines.push(`    ${key}: ${face[key]}`);
    if (face.shape !== 'round') lines.push(`    shape: ${face.shape}`);
    if (face.style !== 'flat') lines.push(`    style: ${face.style}`);
    if (face.wear.length) lines.push(`    wear[${face.wear.length}]: ${face.wear.join(',')}`);
    const parts = Object.keys(face.colors).sort();
    if (parts.length) { lines.push('    colors:'); for (const part of parts) lines.push(`      ${part}: "${face.colors[part]}"`); }
    if (face.size) lines.push(`    size: ${face.size}`);
    if (face.label) lines.push(`    label: ${face.label}`);
    return lines.join('\\n') + '\\n';
  }
  function sync() { const face = spec(); toon.value = write(face); draw(face); error.textContent = ''; }
  editor.addEventListener('input', event => { if (event.target !== toon) sync(); });
  toon.addEventListener('input', () => {
    try {
      const face = {expression: '', eyes: '', mouth: '', cheeks: '', shape: 'round', style: 'flat', wear: [], colors: {}, size: '', label: ''};
      let colors = false;
      for (const row of toon.value.split('\\n')) {
        const wear = row.match(/^    wear\\[\\d+\\]: (.+)$/);
        const color = row.match(/^      ([a-z]+): "(#[0-9a-fA-F]{6})"$/);
        const plain = row.match(/^    (expression|eyes|mouth|cheeks|shape|style|size|label): (.+)$/);
        if (wear) { face.wear = wear[1].split(',').map(name => name.trim()); colors = false; }
        else if (row === '    colors:') colors = true;
        else if (colors && color) face.colors[color[1]] = color[2];
        else if (plain) { face[plain[1]] = plain[2]; colors = false; }
        else if (row.trim() && row !== 'blocks[1]:' && row !== '  - type: face') throw new Error(row);
      }
      for (const key of ['expression', 'eyes', 'mouth', 'cheeks', 'shape', 'style', 'size', 'label']) field(key).value = face[key];
      for (const box of editor.querySelectorAll('[data-face-wear]')) box.checked = face.wear.includes(box.dataset.faceWear);
      for (const input of editor.querySelectorAll('[data-face-color]'))
        input.value = face.colors[input.dataset.faceColor] || tables.parts[input.dataset.faceColor];
      draw(spec()); error.textContent = '';
    } catch (bad) { error.textContent = `TOONを読めません: ${bad.message}`; }
  });
  editor.querySelector('[data-face-copy]').addEventListener('click', () => navigator.clipboard?.writeText(toon.value));
}
"""
