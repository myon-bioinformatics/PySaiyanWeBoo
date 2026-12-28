"""GIF maker and recorder documents and the GIF frame order, split out of pysaiyanweboo.py (#710).

``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.gif``.
"""

from __future__ import annotations

import re
from html import escape
from typing import Any, Sequence

from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib.shared import _element_id, classic_script

def gif_recorder_document(*, title: str = "pysaiyanweboo GIF recorder") -> str:
    """A blank page carrying ``gif.js`` (``window.UiGif``) for a browser driver to build animated GIFs in.

    The driver opens it in a context of its own (no routes, no network), creates ``new UiGif.Recorder({width, height,
    caption})``, sends screenshots as base64 PNG with ``add([...])`` — the browser decodes, fits, zooms and captions
    them on a canvas — and reads the GIF back once with ``encodeBase64({colors, maxBytes, comment})``. Screenshots go
    in once each; pixels never come back. BrowserTestKit's ``evidence_gif.py`` is the reference driver."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    return pagelib.render_document(trusted_html="<main></main>" + classic_script(sourceslib.js_source("gif.js")), title=title, css="")

GIF_ORDERS = {"forward": "▶ 順再生", "reverse": "◀ 逆再生", "pingpong": "🔁 往復"}

def gif_frame_order(n: int, order: str = "forward") -> list[int]:
    """🔁 Frame indices for a playback order (#269 idea B): ``forward`` 0…n−1, ``reverse`` n−1…0, ``pingpong`` 0…n−1 and back n−2…1, so a
    looping GIF never shows an end twice in a row. gif.js's ``frameOrder`` gives the same."""
    if type(n) is not int or n < 0:
        raise ValueError("a frame count is a non-negative integer")
    if order not in GIF_ORDERS:
        raise ValueError(f"a GIF order is one of {', '.join(GIF_ORDERS)}")
    forward = list(range(n))
    return forward[::-1] if order == "reverse" else forward + forward[-2:0:-1] if order == "pingpong" else forward

def gif_maker_html(*, id: str = "gif", sizes: Sequence[str] = ("240x432", "320x240", "480x360", "640x480", "392x704"),
                   size: str = "480x360", delays: Sequence[int] = (200, 400, 600, 1000, 1500), delay: int = 600,
                   filename: str = "gif.gif", order: str = "forward", smear: bool = False, text_labels: bool = False) -> str:
    """🎞 Images → one looping GIF in the page (``text_labels`` adds words to the icon-only controls): 📂 pick images, 📐 a canvas size (``WxH``, the default ones multiples of 8),
    ⏱ a delay in ms, 🏷 the file name as a caption, 💨 a motion-smear transition inside the original delay between different composed frames,
    🔁 the playback ``order`` (▶ forward, ◀ reverse, 🔁 pingpong — #269 idea B),
    👆 a pointer over every frame (none, a finger emoji, an arrow or a callout with its 💬 words — presets of one overlay — or 🖼 the
    visitor's own picture) at X %, Y % of the picture, ▶ make, ⬇ save (``filename``). gif.js's ``UiGif.bindMaker`` binds it (on
    load, when the page carries gif.js — ``gif_maker_document`` does); nothing leaves the browser. Ids are ``{id}-files``,
    ``{id}-size``, ``{id}-delay``, ``{id}-names``, ``{id}-smear``, ``{id}-order``, ``{id}-pointer``, ``{id}-pointer-x``, ``{id}-pointer-y``,
    ``{id}-pointer-label``, ``{id}-pointer-file``, ``{id}-make``, ``{id}-save``, ``{id}-status`` and ``{id}-preview``."""
    key = _element_id(id)
    if type(text_labels) is not bool:
        raise ValueError("text_labels must be a boolean")
    if type(smear) is not bool:
        raise ValueError("smear must be a boolean")
    if order not in GIF_ORDERS:
        raise ValueError(f"a GIF order is one of {', '.join(GIF_ORDERS)}")
    if size not in sizes or delay not in delays or not all(re.fullmatch(r"[1-9]\d{1,3}x[1-9]\d{1,3}", s) for s in sizes):
        raise ValueError("sizes are WxH, delays ms, and the defaults are among them")
    if not all(type(d) is int and 20 <= d <= 60000 for d in delays):
        raise ValueError("a delay is 20..60000 ms")
    option = lambda value, label, chosen: f'<option value="{value}"{" selected" if chosen else ""}>{escape(label)}</option>'
    label = lambda icon, text: f"{icon} {text}" if text_labels else icon
    return (f'<div class="ui-gif-maker" data-ui-gif-maker data-ui-gif-unit="枚" data-ui-gif-empty="📂 画像を選んでください"'
            ' data-ui-gif-pointer-empty="🖼 指し示す画像を選んでください">'
            '<div class="ui-grid" data-ui-gif-workspace><section aria-label="画像と生成条件" data-ui-gif-controls style="min-width:0">'
            f'<div class="ui-studio-row"><label style="min-width:0;max-width:100%">{label("📂", "画像")} <input id="{key}-files" data-ui-gif="files" data-chrome-io="🖼 画像" type="file" accept="image/*" multiple style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div>'
            f'<div class="ui-studio-row"><label>{label("📐", "サイズ")} <select id="{key}-size" data-ui-gif="size" class="ui-input">' + "".join(option(s, s.replace("x", "×") + " px", s == size) for s in sizes)
            + f'</select></label> <label>{label("⏱", "間隔")} <select id="{key}-delay" data-ui-gif="delay" class="ui-input">' + "".join(option(d, f"{d} ms", d == delay) for d in delays)
            + f'</select></label> <label>🏷 <input id="{key}-names" data-ui-gif="names" type="checkbox"> ファイル名</label>'
            f' <label>💨 <input id="{key}-smear" data-ui-gif="smear" type="checkbox"{" checked" if smear else ""}> スミア</label></div>'
            f'<div class="ui-studio-row"><label>{label("🔁", "再生順")} <select id="{key}-order" data-ui-gif="order" class="ui-input">' + "".join(option(o, GIF_ORDERS[o], o == order) for o in GIF_ORDERS)
            + f'</select></label> <label>{label("👆", "ポインタ")} <select id="{key}-pointer" data-ui-gif="pointer" class="ui-input">'
            + "".join(option(k, v, k == "none") for k, v in (("none", "なし"), ("finger", "👆 指"), ("arrow", "↖ 矢印"), ("callout", "💬 吹き出し"), ("custom", "🖼 画像")))
            + f'</select></label> <label>{label("X", "横位置")} <input id="{key}-pointer-x" data-ui-gif="pointer-x" class="ui-input" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("Y", "縦位置")} <input id="{key}-pointer-y" data-ui-gif="pointer-y" class="ui-input" type="number" min="0" max="100" value="50" style="width:5em"> %</label>'
            f' <label>{label("💬", "吹き出し")} <input id="{key}-pointer-label" data-ui-gif="pointer-label" class="ui-input" type="text" maxlength="40" value="ここ" style="width:8em"></label>'
            f' <label style="min-width:0;max-width:100%">{label("🖼", "ポインタ画像")} <input id="{key}-pointer-file" data-ui-gif="pointer-file" data-chrome-io="👆 ポインタ画像" type="file" accept="image/*" style="max-width:{"100%" if text_labels else "calc(100% - 2em)"}"></label></div></section>'
            '<section aria-label="生成結果" data-ui-gif-result style="min-width:0">'
            f'<div class="ui-studio-row"><button id="{key}-make" data-ui-gif="make" type="button" class="ui-button">▶ つくる</button> '
            f'<a id="{key}-save" data-ui-gif="save" data-chrome-io="🎞 GIF" class="ui-button" download="{escape(filename, quote=True)}" hidden>⬇ 保存</a> '
            f'<span id="{key}-status" data-ui-gif="status" role="status"></span></div>'
            f'<img id="{key}-preview" data-ui-gif="preview" alt="🎞 できた GIF" hidden style="max-width:100%;height:auto"></section></div></div>')

def gif_maker_document(*, title: str = "🎞 GIF工房", intro: str = "🖼 画像を選ぶ → ▶ つくる → ⬇ 保存。端末の中だけで作り、画像はどこにも送らず、残しもしない。",
                       css: str | None = None, **maker: Any) -> str:
    """🎞 A page of one ``gif_maker_html`` (``maker`` are its options) with gif.js; ``css`` defaults to ``bundled_css()``."""
    from pswlib import sources as sourceslib  # 📦 #710: browser modules and stylesheets live in pswlib/sources.py
    body = (f'<main class="ui-page"><h1 class="ui-title">{escape(title)}</h1>'
            + (f'<p class="ui-muted">{escape(intro)}</p>' if intro else "")
            + gif_maker_html(**maker) + "</main>" + classic_script(sourceslib.js_source("gif.js")))
    return pagelib.render_document(trusted_html=body, title=title, css=sourceslib.bundled_css() if css is None else css)
