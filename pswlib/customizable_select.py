"""🎛️ 本物の ``<select>`` をCSSだけで装飾する汎用部品（stdlibのみ）。

``appearance: base-select``（Chrome 135以降、Safari 27以降）では、
本物の ``<select>`` のまま閉じたボタン・開いた一覧・各 ``<option>`` を
CSSで装飾でき、``<option>`` の中へアイコンや補足文などのリッチな
内容を入れられる。キーボード操作・フォーム値・検証・支援技術への
意味付けはブラウザの ``<select>`` がそのまま担うため、独自ドロップ
ダウンをJSで再実装しない。

責務分離: 本部品が担うのは「選択肢の列挙と装飾」だけである。選択値の
処理（保存・遷移・再描画）は呼び出し側の責務であり、本部品は
スクリプトを持たず、イベントも出さない。単純な文字列選択肢だけの
用途は既存 ``pswlib.forms.select`` が正本であり、本部品はアイコン・
補足文付きの選択肢と一覧レイアウトが要る場合の追加である。

描画はフォールバック先行である。未対応ブラウザ（Firefox等）では
``<button>`` と ``<selectedcontent>`` は無視され、``<option>`` 内の
タグは文字列へ落ちて、通常の ``<select>`` としてそのまま使える。
そのため各 ``<option>`` には必ず ``value`` を明示し（補足文が値へ
混ざらないため）、装飾はすべて ``@supports (appearance: base-select)``
の中へ閉じ込める。

開く前に描かない: 一覧（``::picker(select)``）のグリッド指定は
``:open`` 側へだけ置く。閉じた状態で一覧のレイアウトが効くと、
開いていない一覧が描かれたり高さを取ったりする環境があるため、
``display: grid`` は ``:open`` を含むセレクタ以外へ書かない。

限界: 実ブラウザ（Chrome・Safari 27）での開閉・見た目・
``<selectedcontent>`` の複製表示は未確認である。``multiple`` や
``size`` 付きのリストボックス形式には ``base-select`` が効かない
ため、本部品はドロップダウン形式だけを扱う。
"""
from __future__ import annotations

import re
from html import escape
from typing import Any

__all__ = ["customizable_select_css", "customizable_select_html",
           "customizable_select_validate"]

_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_MAX_OPTIONS = 200
_MAX_COLUMNS = 4


def _text(value: Any, name: str, *, limit: int = 100) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit \
            or any(ord(c) < 32 for c in value):
        raise ValueError(f"{name} is text of up to {limit} characters (required)")
    return value


def _key(value: Any, name: str = "id") -> str:
    if not isinstance(value, str) or not _KEY.match(value):
        raise ValueError(f"{name} is a key of letters, digits, _ and -")
    return value


def customizable_select_validate(spec: Any) -> dict:
    """🎛️ 装飾selectのspecを検証し、正規化した辞書を返す。

    specは ``{id, label, options, selected?, disabled?, columns?}``。
    optionsの各要素は ``{value, label, icon?, note?, disabled?}`` で
    あり、valueは全体で一意。iconは装飾専用の短い文字列（絵文字等）
    であり、支援技術からは隠す。columnsは開いた一覧の列数（1〜4）
    であり、グリッドは ``:open`` のときだけ効く。
    """
    if not isinstance(spec, dict) \
            or set(spec) - {"id", "label", "options", "selected",
                            "disabled", "columns"}:
        raise ValueError("a customizable select has id, label, options, "
                         "selected, disabled and columns")
    options = spec.get("options")
    if not isinstance(options, list) \
            or not 1 <= len(options) <= _MAX_OPTIONS:
        raise ValueError(f"options is a list of 1..{_MAX_OPTIONS} entries")
    seen: set = set()
    out = []
    for option in options:
        if not isinstance(option, dict) \
                or set(option) - {"value", "label", "icon", "note",
                                  "disabled"}:
            raise ValueError("an option has value, label, icon, note "
                             "and disabled")
        value = _text(option.get("value"), "option value")
        if value in seen:
            raise ValueError(f"duplicate option value: {value}")
        seen.add(value)
        disabled = option.get("disabled", False)
        if not isinstance(disabled, bool):
            raise ValueError("option disabled is true or false")
        out.append({
            "value": value,
            "label": _text(option.get("label"), "option label"),
            "icon": _text(option["icon"], "option icon", limit=16)
                    if "icon" in option else "",
            "note": _text(option["note"], "option note", limit=300)
                    if "note" in option else "",
            "disabled": disabled,
        })
    selected = spec.get("selected")
    if selected is not None and selected not in seen:
        raise ValueError("selected is one of the option values")
    disabled = spec.get("disabled", False)
    if not isinstance(disabled, bool):
        raise ValueError("disabled is true or false")
    columns = spec.get("columns", 1)
    if not isinstance(columns, int) or isinstance(columns, bool) \
            or not 1 <= columns <= _MAX_COLUMNS:
        raise ValueError(f"columns is an integer of 1..{_MAX_COLUMNS}")
    return {"id": _key(spec.get("id")),
            "label": _text(spec.get("label"), "select label"),
            "options": out, "selected": selected,
            "disabled": disabled, "columns": columns}


def customizable_select_html(spec: Any) -> str:
    """🎛️ 装飾selectを返す。フォールバック先行で、JS無しで使える。

    先頭の ``<button><selectedcontent></selectedcontent></button>`` が
    閉じた状態の表示を担い、選択中の ``<option>`` の内容が複製される。
    未対応ブラウザではこのボタンは無視され、通常の ``<select>`` に
    なる。各 ``<option>`` の ``value`` は常に明示する。
    """
    entry = customizable_select_validate(spec)
    identity = escape(entry["id"], quote=True)
    rows = []
    for option in entry["options"]:
        parts = []
        if option["icon"]:
            parts.append('<span class="ui-custom-select-icon" '
                         f'aria-hidden="true">{escape(option["icon"])}</span>')
        parts.append('<span class="ui-custom-select-label">'
                     f'{escape(option["label"])}</span>')
        if option["note"]:
            parts.append('<span class="ui-custom-select-note">'
                         f'{escape(option["note"])}</span>')
        rows.append(
            f'<option value="{escape(option["value"], quote=True)}"'
            f'{" selected" if option["value"] == entry["selected"] else ""}'
            f'{" disabled" if option["disabled"] else ""}>'
            f'{"".join(parts)}</option>')
    return (f'<label for="{identity}">{escape(entry["label"])}</label> '
            f'<select class="ui-custom-select" id="{identity}" '
            f'name="{identity}" data-columns="{entry["columns"]}"'
            f'{" disabled" if entry["disabled"] else ""}>'
            '<button type="button"><selectedcontent></selectedcontent>'
            f'</button>{"".join(rows)}</select>')


def customizable_select_css() -> str:
    """🎛️ 装飾selectの最小CSS。装飾は ``@supports`` の中だけに置く。

    一覧のグリッド指定は ``:open`` 側へだけ寄せ、閉じた状態では
    一覧を描かない。閉じたボタン側では補足文（note）を隠し、
    アイコンとラベルだけを見せる。
    """
    columns = "".join(
        f'.ui-custom-select[data-columns="{n}"]:open::picker(select)'
        f'{{grid-template-columns:repeat({n},minmax(0,1fr))}}'
        for n in range(2, _MAX_COLUMNS + 1))
    return (
        ".ui-custom-select{font:inherit}"
        "@supports (appearance:base-select){"
        ".ui-custom-select,.ui-custom-select::picker(select)"
        "{appearance:base-select}"
        ".ui-custom-select::picker-icon{transition:rotate .2s}"
        ".ui-custom-select:open::picker-icon{rotate:180deg}"
        ".ui-custom-select:open::picker(select){display:grid;gap:.25rem;"
        "padding:.25rem}"
        f"{columns}"
        ".ui-custom-select option{display:flex;align-items:center;"
        "gap:.5rem;padding:.4rem .6rem}"
        ".ui-custom-select option::checkmark{order:1;margin-inline-start:auto}"
        ".ui-custom-select .ui-custom-select-note{opacity:.75;"
        "font-size:.9em}"
        ".ui-custom-select selectedcontent .ui-custom-select-note"
        "{display:none}"
        "}"
    )
