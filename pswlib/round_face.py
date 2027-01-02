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


def _round_face_solid_parts(drawn: str, outline: str, head_color: str, rim: str, light: str) -> tuple[str, str]:
    """The single shaded-head geometry, usable with static or browser-time colors."""
    # the light is the same outline drawn again, smaller toward the upper left and lighter: no gradient, so no id for faces to share
    head = ('<ellipse class="ui-face-shadow" cx="130" cy="226" rx="64" ry="8" fill="#000000" opacity="0.2"/>'
            f'<{drawn} class="ui-face-head" {outline} fill="{rim}" stroke="#1f2937" stroke-width="4"/>'
            '<g class="ui-face-light">'
            + "".join(f'<{drawn} {outline} fill="{paint}" transform="translate({x} {y}) scale({scale}) translate(-{x} -{y})"/>'
                      for scale, x, y, paint in ((".9", 108, 100, head_color), (".6", 100, 88, light))) + "</g>")
    gloss = '<ellipse class="ui-face-shine" cx="94" cy="78" rx="26" ry="14" fill="#ffffff" opacity="0.45" transform="rotate(-28 94 78)"/>'
    return head, gloss


def _round_face_browser_tones(head: str) -> tuple[str, str]:
    """The existing gaze browser tones, with the current local head color."""
    return (f"color-mix(in srgb,{head} 76%,black)", f"color-mix(in srgb,{head} 76%,white)")


def _round_face_solid_head(drawn: str, outline: str, head_color: str) -> tuple[str, str]:
    red, green, blue = (int(head_color[at:at + 2], 16) / 255 for at in (1, 3, 5))
    hue, light, sat = colorsys.rgb_to_hls(red, green, blue)
    def tone(level: float) -> str:
        return "#" + "".join(f"{round(part * 255):02x}" for part in colorsys.hls_to_rgb(hue, max(0.0, min(1.0, level)), sat))
    return _round_face_solid_parts(drawn, outline, head_color, tone(light - .16), tone(light + .1))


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


def _round_face_kaomoji_tables() -> dict[str, Any]:
    """Glyphs and accessory positions used by both static and live kaomoji."""
    eye = {"open": "・", "happy": "＾", "closed": "－", "wide": "°", "dots": "･", "oval": "｜", "x": "×", "up": "￣", "side": "￢",
           "hearts": "♡", "stars": "☆", "crying": "T"}
    mouths = {"smile": "ω", "none": " ", "grin": "▽", "flat": "_", "frown": "へ", "open": "o", "small": "。", "wavy": "～", "smirk": "ー",
              "tongue": "ｐ", "teeth": "皿", "zip": "×", "wail": "Д", "kiss": "3"}
    return {"eyes": {**{key: [glyph, glyph] for key, glyph in eye.items()}, "wink": ["・", "＜"]},
            "mouths": mouths, "inside": {"tear": "｡", "sweat": ";"}, "after": {"heart": "♡"},
            "wear": {item["id"]: item["label"] for item in round_face_wear() if item["id"] not in ("tear", "sweat", "heart")}}


def round_face_kaomoji(*, expression: str | None = None, eyes: str | None = None, mouth: str | None = None, wear: Sequence[str] = ()) -> str:
    """(・ω・) The round face as a kaomoji: one glyph per eye and for the mouth (the same looks as ``round_face_looks``), in
    brackets. Sweat and a tear go inside the right bracket, a heart after it; other things it wears follow as their emoji."""
    eye_look, mouth_look, _ = _round_face_look(expression, eyes, mouth)
    tables = _round_face_kaomoji_tables()
    left, right = tables["eyes"][eye_look]
    worn = [item for item, _ in _round_face_worn(wear)]
    return ("(" + left + tables["mouths"][mouth_look] + right
            + "".join(glyph for item, glyph in tables["inside"].items() if item in worn) + ")"
            + "".join(glyph for item, glyph in tables["after"].items() if item in worn)
            + "".join(tables["wear"].get(item, "") for item in worn))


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
from pswlib.assets import asset_text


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
  fill:__FACE_RIM__;
}
.ui-gaze .ui-gaze-solid .ui-face-light > :first-child {fill:var(--ui-gaze-head,#fde68a)}
.ui-gaze .ui-gaze-solid .ui-face-light > :last-child {
  fill:__FACE_LIGHT__;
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
""".replace("__FACE_RIM__", _round_face_browser_tones("var(--ui-gaze-head,#fde68a)")[0]).replace(
    "__FACE_LIGHT__", _round_face_browser_tones("var(--ui-gaze-head,#fde68a)")[1]) + "".join(f".ui-gaze .{cls} {{{p['paint']}:var(--ui-gaze-{p['id']},{p['default']})}}\n"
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
    """🙂 The round face as one TOON ``face`` block in the canonical codec's form, defaults omitted.

    The editing counterpart of ``round_face_html``: the same vocabulary (expression, eyes, mouth, cheeks, wear,
    colors, size, label, style, shape, badge), validated by drawing it, written as the TOON a page author pastes
    into a document. ``parse_round_face_toon`` reads exactly this form back, so an editor can round-trip a face
    between controls and TOON text without a second vocabulary."""
    round_face_html(wear=wear, colors=colors, size=96 if size is None else size, label=label, expression=expression,
                    eyes=eyes, mouth=mouth, cheeks=cheeks, style=style, shape=shape, badge=badge)
    from ironlib.json_structure import dump_toon

    block: dict[str, Any] = {"type": "face"}
    for key, value in (("expression", expression), ("eyes", eyes), ("mouth", mouth), ("cheeks", cheeks),
                       ("shape", shape if shape != "round" else None), ("style", style if style != "flat" else None),
                       ("badge", badge or None)):
        if value:
            block[key] = value
    # Match the editor's record order and the ui-toon host's default codec.
    if size is not None:
        block["size"] = size
    if label:
        block["label"] = label
    if wear:
        block["wear"] = list(wear)
    if colors:
        block["colors"] = dict(sorted(colors.items()))
    return dump_toon({"blocks": [block]})


def parse_round_face_toon(text: str) -> dict[str, Any]:
    """Read one face through Ironmate's strict TOON reader; validate only the face schema here."""
    from ironlib.json_structure import parse_toon

    if not isinstance(text, str):
        raise ValueError("round face TOON is text")
    data = parse_toon(text)
    if not isinstance(data, dict) or set(data) != {"blocks"}:
        raise ValueError("round face TOON is one face block")
    blocks = data["blocks"]
    if not isinstance(blocks, list) or len(blocks) != 1 or not isinstance(blocks[0], dict):
        raise ValueError("round face TOON is one face block")
    spec = dict(blocks[0])
    if spec.pop("type", None) != "face":
        raise ValueError("round face TOON is one face block")
    plain = {"expression", "eyes", "mouth", "cheeks", "shape", "style", "badge", "label"}
    if set(spec) - (plain | {"wear", "colors", "size"}):
        raise ValueError("unknown round face field")
    if any(not isinstance(spec[key], str) for key in plain & spec.keys()):
        raise ValueError("round face text fields must be strings")
    wear, colors = spec.get("wear", []), spec.get("colors", {})
    if not isinstance(wear, list) or not all(isinstance(name, str) for name in wear):
        raise ValueError("round face wear must be a list of names")
    if not isinstance(colors, dict) or not all(isinstance(value, str) for value in colors.values()):
        raise ValueError("round face colors must be a map of strings")
    spec["wear"], spec["colors"] = tuple(wear), colors
    round_face_html(**spec)
    return spec


def face_preference_scope(scope: Any) -> str:
    """Local header appearance scope; not a portable manuscript or a QR key."""
    if not isinstance(scope, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", scope):
        raise ValueError("face_preference is a lowercase scope token")
    return scope


def round_face_editor_tables() -> dict[str, Any]:
    """Trusted drawing tables shared by the editor and the opt-in header."""
    looks, worn = round_face_looks(), _round_face_wear_by_id()
    solid = "".join(_round_face_solid_parts("{drawn}", "{outline}", "{head}", *_round_face_browser_tones("{head}")))
    return {"solid": solid, "kaomoji": _round_face_kaomoji_tables(),
              "expressions": {name: list(look) for name, look in round_face_expressions().items()},
              "looks": looks, "heads": {name: head["path"] for name, head in round_face_heads().items()},
              "wear": {item: {key: worn[item].get(key, "") for key in ("shapes", "right", "eyes", "default")}
                       for item in worn},
              "parts": {part["id"]: part["default"] for part in round_face_parts()}}


def round_face_editor_html(*, label: str = "🙂 丸顔編集", show_title: bool = True, preference_scope: str | None = None,
                           appearance_history: bool = False) -> str:
    """🙂 丸顔編集工房: edit the round face with controls and its TOON, kept in step both ways.

    A dedicated studio surface, not the common header: a scoped home face uses this editor as its only appearance source. The editor (expression, eyes, mouth, cheeks, shape, style, wear, part colors, size, label)
    needs room for a preview and the TOON text. The TOON is the source of truth a page author copies into a
    document; editing it re-reads the controls, and a line the face cannot draw is reported, not dropped. The
    preview redraws flat, solid or kaomoji from the same Python tables and shaded-head geometry the static drawing uses.
    TOON editing requires the existing ui-toon host; unavailable conversion reports an error. A host page whose own
    heading names the editor leaves its title out (``show_title``). If preference_scope is provided, accepted appearance
    edits also reach that scope's common header. The label and size remain manuscript-only.
    ``appearance_history`` lends six native controls to the common header. Only accepted appearances enter the shared bounded
    RAM history: neither manuscript label, size, raw TOON nor the header reset itself is retained."""
    looks, worn = round_face_looks(), _round_face_wear_by_id()
    tables = round_face_editor_tables()
    preference = f' data-face-preference="{face_preference_scope(preference_scope)}"' if preference_scope is not None else ""

    def select(key: str, names: Sequence[str], chosen: str = "") -> str:
        options = "".join(f'<option value="{escape(name, quote=True)}"{" selected" if name == chosen else ""}>'
                          f"{escape(name) if name else '(default)'}</option>" for name in names)
        return f'<label>{key} <select class="ui-input" data-face-edit="{key}">{options}</select></label>'

    controls = "".join([select("expression", ["", *round_face_expressions()]), select("eyes", ["", *looks["eyes"]]),
                        select("mouth", ["", *looks["mouth"]]), select("cheeks", ["", *looks["cheeks"]]),
                        select("shape", list(round_face_heads()), "round"), select("style", ["flat", "solid", "kaomoji"], "flat")])
    wear_boxes = "".join(f'<label><input type="checkbox" data-face-wear="{item}"> {worn[item]["label"]} {item}</label>'
                         for item in worn)
    color_inputs = "".join(f'<label>{part["id"]} <input class="ui-input" type="color" data-face-color="{part["id"]}" '
                           f'value="{part["default"]}"></label>' for part in round_face_parts())
    history = ""
    private = " data-chrome-private" if appearance_history else ""
    script = ROUND_FACE_EDITOR_JS
    if appearance_history:
        from pswlib.sources import _js_take
        script = "{\n" + _js_take("input.js", "historyClass") + script[2:]
        history = ('<div class="ui-studio-row" data-face-history>' + "".join(
            f'<button type="button" class="ui-button" data-chrome-history="{act}" disabled>{name}</button>'
            for act, name in (("undo", "1つ戻す"), ("undo-2", "2つ戻す"), ("redo", "1つ進む"),
                              ("redo-2", "2つ進む"), ("hold", "一時保持"), ("restore", "呼び戻す"))) + '</div>')
    return (f'<section class="ui-face-editor" aria-label="{escape(label, quote=True)}" data-tables="{_attr_json(tables)}"{preference}>'
            + (f"<h2>{escape(label)}</h2>" if show_title else "") +
            f'<div data-face-preview role="img" aria-label="{escape(label, quote=True)}">'
            f'<svg viewBox="0 0 260 260" width="200" height="200">{round_face_shapes()}</svg></div>'
            f'<div class="ui-studio-row">{controls}</div>'
            f'<fieldset class="ui-field"><legend>wear</legend><div class="ui-studio-row">{wear_boxes}</div></fieldset>'
            f'<div class="ui-studio-row">{color_inputs}'
            f'<label>size <input class="ui-input" type="number" data-face-edit="size" min="32" max="256" placeholder="96"{private}></label>'
            f'<label>label <input class="ui-input" type="text" data-face-edit="label" maxlength="100"{private}></label></div>'
            f'<label class="ui-field">TOON <textarea class="ui-input" data-face-toon rows="10" cols="48"{private}>{escape(round_face_toon())}</textarea></label>'
            '<button type="button" class="ui-button" data-face-copy>TOONをコピー</button>'
            + ('<button type="button" class="ui-button" data-face-preference-reset>ヘッダを既定に戻す</button>' if preference else "")
            + history + '<p data-face-error aria-live="polite"></p>'
            f"<script>{script}</script></section>")


ROUND_FACE_MODEL_JS = asset_text("round-face-model.js")

ROUND_FACE_EDITOR_JS = "{\n" + ROUND_FACE_MODEL_JS + """
for (const editor of document.querySelectorAll('.ui-face-editor')) {
  if (editor.hasAttribute('data-face-bound')) continue;
  editor.setAttribute('data-face-bound', '');
  const tables = JSON.parse(editor.dataset.tables);
  const preview = editor.querySelector('[data-face-preview] svg');
  const toon = editor.querySelector('[data-face-toon]');
  const error = editor.querySelector('[data-face-error]');
  const field = key => editor.querySelector(`[data-face-edit="${key}"]`);
  // The controls do not encode the order of wear or explicitly supplied default colors.
  // Retain those parts of the last accepted record when an unrelated control changes.
  let acceptedWear = [], acceptedColors = {};
  function spec() {
    const colors = {};
    for (const input of editor.querySelectorAll('[data-face-color]')) {
      const part = input.dataset.faceColor, previous = acceptedColors[part];
      if (previous !== undefined && previous.toLowerCase() === input.value.toLowerCase())
        colors[part] = previous;
      else if (input.value.toLowerCase() !== tables.parts[part].toLowerCase())
        colors[part] = input.value;
    }
    const checked = [...editor.querySelectorAll('[data-face-wear]:checked')].map(box => box.dataset.faceWear);
    const wear = [...acceptedWear.filter(name => checked.includes(name)),
                  ...checked.filter(name => !acceptedWear.includes(name))];
    return {expression: field('expression').value, eyes: field('eyes').value, mouth: field('mouth').value,
            cheeks: field('cheeks').value, shape: field('shape').value, style: field('style').value,
            wear,
            colors, size: field('size').value, label: field('label').value.trim()};
  }
  const draw = face => { preview.innerHTML = roundFaceShapes(face, tables); };
  let lastAppearance = JSON.stringify({blocks: [{type: 'face'}]}), resetAt = -1;
  function appearanceRecord(face) {
    const data = record(face);
    delete data.blocks[0].size;
    delete data.blocks[0].label;
    return data;
  }
  function publish(face, reapply = false) {
    if (!editor.dataset.facePreference) return;
    const data = appearanceRecord(face), next = JSON.stringify(data);
    // A reset wins over an in-flight edit: remember the accepted editor appearance without publishing it.
    if (revision <= resetAt) { lastAppearance = next; return; }
    // An explicit accepted TOON re-entry can restore the reset header, but a manuscript-only edit cannot.
    if (next === lastAppearance && !(reapply && resetAt >= 0)) return;
    lastAppearance = next;
    resetAt = -1;
    document.dispatchEvent(new CustomEvent('ui-header-face', {detail: {scope: editor.dataset.facePreference, data}}));
  }
  editor.querySelector('[data-face-preference-reset]')?.addEventListener('click', () => {
    resetAt = revision;
    document.dispatchEvent(new CustomEvent('ui-header-face', {detail: {scope: editor.dataset.facePreference, data: null}}));
  });
  // The existing ui-toon host runs Ironmate's pinned codec. No local format parser.
  const ask = (op, input) => new Promise((resolve, reject) => {
    if (document.dispatchEvent(new CustomEvent('ui-toon', {cancelable: true, detail: {op, input, resolve, reject}})))
      reject(Error('TOON host unavailable'));
  });
  const keys = FACE_EDITOR_KEYS;
  const copy = editor.querySelector('[data-face-copy]');
  let revision = 0;
  function record(face) {
    const block = {type: 'face'};
    for (const key of keys) {
      if (face[key] && !(key === 'shape' && face[key] === 'round') && !(key === 'style' && face[key] === 'flat'))
        block[key] = key === 'size' ? Number(face[key]) : face[key];
    }
    if (face.wear.length) block.wear = face.wear;
    if (Object.keys(face.colors).length)
      block.colors = Object.fromEntries(Object.keys(face.colors).sort().map(part => [part, face.colors[part]]));
    return {blocks: [block]};
  }
  const editorFace = data => validateRoundFace(data, tables);
  function applyFace(face) {
    draw(face);
    for (const key of keys) field(key).value = face[key];
    for (const box of editor.querySelectorAll('[data-face-wear]')) box.checked = face.wear.includes(box.dataset.faceWear);
    for (const input of editor.querySelectorAll('[data-face-color]'))
      input.value = face.colors[input.dataset.faceColor] || tables.parts[input.dataset.faceColor];
    acceptedWear = face.wear; acceptedColors = face.colors;
  }
  const historyBox = editor.querySelector('[data-face-history]');
  const historyButtons = new Map([...historyBox?.querySelectorAll('button[data-chrome-history]') || []].map(b => [b.dataset.chromeHistory,b]));
  let lastAcceptedAppearance = historyBox ? appearanceRecord(editorFace({blocks:[{type:'face'}]})) : null;
  const History = historyBox ? historyClass(data => appearanceRecord(editorFace(data))) : null;
  let history = History ? new History(lastAcceptedAppearance) : null, held = null;
  let historyPending = null, historyLeaving = false;
  const appearancePublic = () => !editor.closest('[data-chrome-private]');
  const historyActive = () => !!history && appearancePublic() && !historyLeaving && !document.hidden && editor.isConnected &&
    !editor.closest('[hidden],[inert],[aria-hidden=true]') && !copy.disabled;
  function refreshHistory() {
    if (!History) return;
    if (!appearancePublic()) { history = null; held = null; lastAcceptedAppearance = null; }
    else if (!history && !copy.disabled) {
      try { lastAcceptedAppearance = appearanceRecord(editorFace(record(spec()))); history = new History(lastAcceptedAppearance); } catch {}
    }
    const ready = historyActive(), index = history?.index ?? 0, last = (history?.items.length ?? 1) - 1;
    const allowed = {undo:index>=1,'undo-2':index>=2,redo:index<last,'redo-2':index+2<=last,hold:true,restore:held!==null};
    for (const [action, button] of historyButtons) {
      const disabled = !ready || !allowed[action]; if (button.disabled !== disabled) button.disabled = disabled;
    }
  }
  function rememberAppearance(face, baseline = false) {
    if (!History || !appearancePublic()) { refreshHistory(); return; }
    lastAcceptedAppearance = appearanceRecord(face);
    if (!history) history = new History(lastAcceptedAppearance);
    else {
      if (baseline || historyLeaving || document.hidden || !editor.isConnected || editor.closest('[hidden],[inert],[aria-hidden=true]')) {
        history = new History(lastAcceptedAppearance); held = null;
      } else history.commit(lastAcceptedAppearance);
    }
    refreshHistory();
  }
  function leaveHistory() {
    if (!History) return;
    historyLeaving = true;
    if (historyPending === revision) {
      ++revision; historyPending = null; copy.disabled = false;
    }
    history = appearancePublic() && lastAcceptedAppearance ? new History(lastAcceptedAppearance) : null;
    held = null; refreshHistory();
  }
  async function useHistory(action) {
    refreshHistory();
    if (!historyActive() || historyButtons.get(action)?.disabled !== false) return;
    if (action === 'hold') { held = history.current; refreshHistory(); return; }
    const move = action.startsWith('undo') ? 'undo' : 'redo', count = action.endsWith('-2') ? 2 : 1;
    const stack = history, target = action === 'restore' ? held : stack.items[stack.index + (move === 'undo' ? -count : count)];
    const own = ++revision; historyPending = own; copy.disabled = true; refreshHistory();
    try {
      // Preserve the accepted manuscript fields, not a second copy of them.
      // An unaccepted raw edit cannot be replayed while copy is disabled.
      const current = record(editorFace(record(spec()))).blocks[0], block = {...target.blocks[0]};
      for (const key of ['size','label']) if (Object.hasOwn(current,key)) block[key] = current[key];
      const data = {blocks:[block]}, face = editorFace(data), text = await ask('dump',data);
      if (own !== revision || history !== stack || !appearancePublic() || historyLeaving || document.hidden || !editor.isConnected || editor.closest('[hidden],[inert],[aria-hidden=true]')) return;
      if (action !== 'restore') for (let i=0;i<count;i++) history[move]();
      applyFace(face); toon.value = text; publish(face,true);
      error.textContent = ''; copy.disabled = false; rememberAppearance(face);
    } catch (bad) {
      if (own === revision) { error.textContent = 'TOONを生成できません: ' + bad.message; copy.disabled = false; }
    } finally {
      if (historyPending === own) {
        historyPending = null;
        // A detached/hidden view may have no route event; don't leave its old valid copy locked.
        if (own === revision) copy.disabled = false;
      }
      refreshHistory();
    }
  }
  if (historyBox) {
    historyBox.addEventListener('click',event => {
      const button = event.target.closest('button[data-chrome-history]');
      if (historyButtons.get(button?.dataset.chromeHistory) === button) useHistory(button.dataset.chromeHistory);
    });
    document.addEventListener('ui-view-loading', leaveHistory);
    document.addEventListener('ui-chrome-view', () => { historyLeaving = false; refreshHistory(); });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) leaveHistory();
      else { historyLeaving = false; refreshHistory(); }
    });
    addEventListener('pagehide', leaveHistory);
    const observer = new MutationObserver(refreshHistory);
    for (let node=editor;node;node=node.parentElement) observer.observe(node,{attributes:true,
      attributeFilter:['data-chrome-private','hidden','inert','aria-hidden']});
    refreshHistory();
  }
  async function restorePreference(data) {
    if (data == null || revision !== 0) return;
    const own = ++revision;
    copy.disabled = true; refreshHistory();
    try {
      const face = editorFace(data), text = await ask('dump', data);
      if (own !== revision || own <= resetAt) return;
      applyFace(face); toon.value = text;
      lastAppearance = JSON.stringify(appearanceRecord(face));
      rememberAppearance(face, true);
    } catch {} finally { if (own === revision) { copy.disabled = false; refreshHistory(); } }
  }
  if (editor.dataset.facePreference) {
    const read = () => document.dispatchEvent(new CustomEvent('ui-header-face-read',
      {detail: {scope: editor.dataset.facePreference, accept: restorePreference}}));
    document.addEventListener('ui-header-face-ready', event => {
      if (event.detail?.scope === editor.dataset.facePreference) read();
    });
    read();
  }
  async function sync() {
    const own = ++revision;
    copy.disabled = true; refreshHistory();
    try {
      const face = spec(), data = record(face);
      editorFace(data);
      const text = await ask('dump', data);
      if (own !== revision) return;
      draw(face); toon.value = text; publish(face);
      acceptedWear = face.wear; acceptedColors = face.colors;
      error.textContent = ''; copy.disabled = false; rememberAppearance(face);
    } catch (bad) { if (own === revision) { error.textContent = 'TOONを生成できません: ' + bad.message; refreshHistory(); } }
  }
  editor.addEventListener('input', event => { if (event.target !== toon) sync(); });
  toon.addEventListener('input', async () => {
    const own = ++revision;
    copy.disabled = true; refreshHistory();
    try {
      const face = editorFace(await ask('parse', toon.value));
      if (own !== revision) return;
      const reapply = String(face.size) === field('size').value && face.label === field('label').value.trim();
      applyFace(face); publish(face, reapply);
      error.textContent = ''; copy.disabled = false; rememberAppearance(face);
    } catch (bad) { if (own === revision) { error.textContent = 'TOONを読めません: ' + bad.message; refreshHistory(); } }
  });
  editor.querySelector('[data-face-copy]').addEventListener('click', () => navigator.clipboard?.writeText(toon.value));
}
}
"""
