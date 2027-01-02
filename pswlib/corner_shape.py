"""corner-shape: squircle の汎用部品（stdlibのみ、新規依存なし）。

CSS ``corner-shape`` は Chrome 139 と Safari 27.3 で使え、Firefox では
未対応のため通常の丸角（``border-radius``）に戻る。同じ半径では
squircle の角が丸角より小さく見えるため、本部品は丸角用半径と
squircle 用半径を別々に持つことが条件である。

責務分離: 本部品が担うのは「角の形と半径の組」だけである。面の色・
余白・配置は呼び出し側の部品が正本であり、本部品はそれらを決めない。

描画はフォールバック先行である。既定では丸角用半径だけを出し、
``@supports (corner-shape: squircle)`` の中でのみ squircle 用半径へ
切り替える。未対応ブラウザと JS 無効環境では丸角のまま使える。

限界: 実ブラウザでの squircle の見た目と半径の釣り合いは未確認である。
"""
from __future__ import annotations

import re

__all__ = ["corner_shape_css", "corner_shape_validate"]

_LENGTH = re.compile(r"(?:0|(?:\d+(?:\.\d+)?|\.\d+)(?:px|rem|em|%))\Z")
_SELECTOR = re.compile(r"[.#][A-Za-z][A-Za-z0-9_-]*\Z")
_FIELDS = {"selector", "radius", "squircle_radius"}


def _length(value, name):
    if not isinstance(value, str) or not _LENGTH.match(value):
        raise ValueError(f"{name} is a CSS length such as .75rem")
    return value


def corner_shape_validate(spec=None):
    """spec を検証し、正規化した dict を返す。"""
    if spec is None:
        spec = {}
    if not isinstance(spec, dict) or set(spec) - _FIELDS:
        raise ValueError(f"spec has {', '.join(sorted(_FIELDS))}")
    selector = spec.get("selector", ".ui-squircle")
    if not isinstance(selector, str) or not _SELECTOR.match(selector):
        raise ValueError("selector is one class or id selector")
    radius = _length(spec.get("radius", ".75rem"), "radius")
    squircle = _length(spec.get("squircle_radius", "1.5rem"),
                       "squircle_radius")
    return {"selector": selector, "radius": radius,
            "squircle_radius": squircle}


def corner_shape_css(spec=None):
    """丸角フォールバックと squircle 専用半径の CSS を返す。"""
    s = corner_shape_validate(spec)
    sel = s["selector"]
    return (
        f"{sel}{{border-radius:var(--ui-corner-radius,{s['radius']})}}\n"
        f"@supports (corner-shape:squircle){{{sel}{{"
        f"corner-shape:squircle;"
        f"border-radius:var(--ui-corner-radius-squircle,"
        f"{s['squircle_radius']})}}}}\n"
    )
