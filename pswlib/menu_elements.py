"""⋮ HTML Menu Elementsの汎用部品（stdlibのみ、新規依存なし）。

HTML Menu Elements（``<menubar>``・``<menulist>``・``<submenu>``・
``<menuitem>``・``<menuitemcheckbox>``・``<menuitemradio>``）は
WHATWGでStage 3、Chrome 162出荷予定の宣言形であり、対応ブラウザでは
役割・キーボード操作・開閉・配置をブラウザが担う。FirefoxとSafariには
未実装のため、本部品は現行の作法（``<details>``）をフォールバックに残す。

責務分離: 本部品が担うのは「共通操作（⋮）のようなアプリケーションメニュー」
だけである。行き先（☰）のナビゲーションは対象外であり、リンクは受け付けない
（Menu Elements自体もナビゲーション用途を避ける設計で、メニュー内のリンクは
既定スタイルで隠れる）。行き先は既存のnav／pageメニュー部品が正本である。

描画はフォールバック先行である。同じspecから宣言形と ``<details>`` 形の
両方を出し、宣言形は ``hidden`` で始める。``menu_elements_script()`` が
``HTMLMenuListElement`` 等の有無で対応を判定し、対応時のみ宣言形へ切り替える。
JSが無い環境でも ``<details>`` 形がそのまま使える。どちらの形でも操作は
``ui-menu-command`` イベント（detail: ``{key, checked?}``）として届く。

限界: 仕様はStage 3の草案であり、実ブラウザでの開閉・キーボード操作・
見た目は未確認である。細部は今後変わりうる。
"""
from __future__ import annotations

import re
from html import escape
from typing import Any

__all__ = ["fallback_menu_html", "menu_bar_html", "menu_elements_css",
           "menu_elements_html", "menu_elements_script", "menu_validate",
           "native_menu_html"]

_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_COMMAND = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
_ITEM_FIELDS = {
    "item": {"type", "key", "label", "disabled", "command", "commandfor"},
    "checkbox": {"type", "key", "label", "disabled", "checked"},
    "radio": {"type", "key", "label", "disabled", "checked"},
    "separator": {"type"},
    "submenu": {"type", "key", "label", "disabled", "items"},
    "radio-group": {"type", "key", "label", "items"},
}
_MAX_DEPTH = 3
_MAX_ITEMS = 100


def _text(value: Any, name: str, *, limit: int = 100) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit \
            or any(ord(c) < 32 for c in value):
        raise ValueError(f"{name} is text of up to {limit} characters (required)")
    return value


def _key(value: Any, name: str = "key") -> str:
    if not isinstance(value, str) or not _KEY.match(value):
        raise ValueError(f"{name} is a key of letters, digits, _ and -")
    return value


def _flag(item: dict, name: str) -> bool:
    value = item.get(name, False)
    if not isinstance(value, bool):
        raise ValueError(f"{name} is true or false")
    return value


def _validate_items(items: Any, seen: set, depth: int) -> list:
    if not isinstance(items, list) or not 1 <= len(items) <= _MAX_ITEMS:
        raise ValueError(f"items is a list of 1..{_MAX_ITEMS} entries")
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("a menu item is an object with a type")
        if "href" in item:
            raise ValueError("links are navigation, not a menu command; "
                             "use the nav/page menu part for destinations")
        kind = item.get("type", "item")
        if kind not in _ITEM_FIELDS or set(item) - _ITEM_FIELDS[kind]:
            raise ValueError(f"a {kind!r} menu item has "
                             f"{', '.join(sorted(_ITEM_FIELDS.get(kind, ())))}")
        if kind == "separator":
            out.append({"type": "separator"})
            continue
        key = _key(item.get("key"))
        if key in seen:
            raise ValueError(f"duplicate menu key: {key}")
        seen.add(key)
        entry = {"type": kind, "key": key,
                 "label": _text(item.get("label"), "menu label")}
        if kind in ("item", "checkbox", "radio", "submenu"):
            entry["disabled"] = _flag(item, "disabled")
        if kind in ("checkbox", "radio"):
            entry["checked"] = _flag(item, "checked")
        if kind == "item" and ("command" in item or "commandfor" in item):
            command, target = item.get("command"), item.get("commandfor")
            if not isinstance(command, str) or not _COMMAND.match(command) \
                    or not isinstance(target, str) or not _KEY.match(target):
                raise ValueError("command and commandfor come together: "
                                 "a command word and a target id")
            entry["command"], entry["commandfor"] = command, target
        if kind in ("submenu", "radio-group"):
            if depth >= _MAX_DEPTH:
                raise ValueError(f"menus nest at most {_MAX_DEPTH} levels")
            entry["items"] = _validate_items(item.get("items"), seen, depth + 1)
            if kind == "radio-group":
                if any(sub["type"] != "radio" for sub in entry["items"]):
                    raise ValueError("a radio-group holds radio items only")
                if sum(sub["checked"] for sub in entry["items"]) > 1:
                    raise ValueError("a radio-group checks at most one item")
            if kind == "submenu" and any(
                    sub["type"] == "separator" for sub in entry["items"][:1]):
                raise ValueError("a submenu does not start with a separator")
        out.append(entry)
    return out


def menu_validate(spec: Any) -> dict:
    """⋮ メニューspecを検証し、正規化した辞書を返す。

    specは ``{id, label, aria_label?, items}``。labelはボタンに見える文字
    （例: ``⋮``）であり、aria_labelは読み上げ名（例: ``共通操作``）。
    itemsの各要素は item／checkbox／radio／separator／submenu／
    radio-group のいずれかであり、keyは全体で一意である。
    """
    if not isinstance(spec, dict) or set(spec) - {"id", "label", "aria_label", "items"}:
        raise ValueError("a menu has id, label, aria_label and items")
    label = _text(spec.get("label"), "menu label", limit=20)
    return {"id": _key(spec.get("id"), "menu id"), "label": label,
            "aria_label": _text(spec.get("aria_label", label), "aria_label"),
            "items": _validate_items(spec.get("items"), set(), 1)}


def _native_items(items: list) -> str:
    parts = []
    for item in items:
        kind = item["type"]
        if kind == "separator":
            parts.append("<hr>")
        elif kind == "radio-group":
            parts.append(f"<fieldset><legend>{escape(item['label'])}</legend>"
                         + _native_items(item["items"]) + "</fieldset>")
        elif kind == "submenu":
            disabled = " disabled" if item["disabled"] else ""
            parts.append(f"<submenu><menuitem{disabled}>{escape(item['label'])}"
                         f"</menuitem><menulist>{_native_items(item['items'])}"
                         "</menulist></submenu>")
        else:
            tag = {"item": "menuitem", "checkbox": "menuitemcheckbox",
                   "radio": "menuitemradio"}[kind]
            attrs = f' data-menu-key="{escape(item["key"], quote=True)}"'
            if item["disabled"]:
                attrs += " disabled"
            if item.get("checked"):
                attrs += " defaultchecked"
            if "command" in item:
                attrs += (f' command="{escape(item["command"], quote=True)}"'
                          f' commandfor="{escape(item["commandfor"], quote=True)}"')
            parts.append(f"<{tag}{attrs}>{escape(item['label'])}</{tag}>")
    return "".join(parts)


def native_menu_html(spec: Any) -> str:
    """⋮ 宣言形だけを返す。ボタンが ``command="toggle-popover"`` で開く。"""
    menu = menu_validate(spec)
    key = f"{menu['id']}-menulist"
    return (f'<button type="button" class="ui-menu-button" command="toggle-popover" '
            f'commandfor="{key}" aria-label="{escape(menu["aria_label"], quote=True)}">'
            f'{escape(menu["label"])}</button>'
            f'<menulist id="{key}">{_native_items(menu["items"])}</menulist>')


def _fallback_items(items: list, menu_id: str) -> str:
    parts = []
    for item in items:
        kind = item["type"]
        if kind == "separator":
            parts.append('<li role="separator"><hr></li>')
        elif kind == "radio-group":
            rows = "".join(
                f'<li><label><input type="radio" name="{menu_id}-{item["key"]}" '
                f'data-menu-key="{escape(sub["key"], quote=True)}"'
                f'{" checked" if sub["checked"] else ""}'
                f'{" disabled" if sub["disabled"] else ""}>'
                f'{escape(sub["label"])}</label></li>'
                for sub in item["items"])
            parts.append(f"<li><fieldset><legend>{escape(item['label'])}</legend>"
                         f"<ul>{rows}</ul></fieldset></li>")
        elif kind == "submenu":
            parts.append(
                f'<li><details class="ui-menu-submenu"><summary'
                f'{" aria-disabled=\"true\"" if item["disabled"] else ""}>'
                f'{escape(item["label"])}</summary>'
                f'<ul>{_fallback_items(item["items"], menu_id)}</ul>'
                "</details></li>")
        elif kind == "checkbox":
            parts.append(
                f'<li><label><input type="checkbox" '
                f'data-menu-key="{escape(item["key"], quote=True)}"'
                f'{" checked" if item["checked"] else ""}'
                f'{" disabled" if item["disabled"] else ""}>'
                f'{escape(item["label"])}</label></li>')
        else:
            parts.append(
                f'<li><button type="button" '
                f'data-menu-key="{escape(item["key"], quote=True)}"'
                f'{" disabled" if item["disabled"] else ""}>'
                f'{escape(item["label"])}</button></li>')
    return "".join(parts)


def fallback_menu_html(spec: Any) -> str:
    """⋮ 現行の作法（``<details>``）だけを返す。JSなしでも開閉できる。"""
    menu = menu_validate(spec)
    return (f'<details class="ui-menu-fallback">'
            f'<summary aria-label="{escape(menu["aria_label"], quote=True)}">'
            f'{escape(menu["label"])}</summary>'
            f'<ul>{_fallback_items(menu["items"], menu["id"])}</ul></details>')


def menu_elements_html(spec: Any) -> str:
    """⋮ 両形を包んで返す。フォールバックが先に見え、対応時のみ宣言形へ替わる。"""
    menu = menu_validate(spec)
    return (f'<div class="ui-menu-elements" data-menu-elements '
            f'data-menu-mode="fallback" id="{escape(menu["id"], quote=True)}">'
            f'<div data-menu-native hidden>{native_menu_html(menu)}</div>'
            f'<div data-menu-fallback>{fallback_menu_html(menu)}</div></div>')


def menu_bar_html(spec: Any) -> str:
    """☰ではなく横並びのアプリケーションメニュー。specは ``{id, label, menus}``。

    menusの各要素は ``{label, items}`` であり、宣言形では
    ``<menubar>`` の下の ``<submenu>`` として、フォールバックでは
    横並びの ``<details>`` として描く。
    """
    if not isinstance(spec, dict) or set(spec) - {"id", "label", "menus"}:
        raise ValueError("a menu bar has id, label and menus")
    menus = spec.get("menus")
    if not isinstance(menus, list) or not 1 <= len(menus) <= 12:
        raise ValueError("menus is a list of 1..12 entries")
    seen: set = set()
    groups = []
    for group in menus:
        if not isinstance(group, dict) or set(group) - {"label", "items"}:
            raise ValueError("a menu bar group has label and items")
        groups.append({"label": _text(group.get("label"), "menu label"),
                       "items": _validate_items(group.get("items"), seen, 1)})
    bar_id = _key(spec.get("id"), "menu bar id")
    label = _text(spec.get("label"), "menu bar label")
    native = (f'<menubar aria-label="{escape(label, quote=True)}">' + "".join(
        f"<submenu><menuitem>{escape(group['label'])}</menuitem>"
        f"<menulist>{_native_items(group['items'])}</menulist></submenu>"
        for group in groups) + "</menubar>")
    fallback = '<div class="ui-menu-bar-fallback">' + "".join(
        f'<details class="ui-menu-fallback"><summary>{escape(group["label"])}'
        f'</summary><ul>{_fallback_items(group["items"], bar_id)}</ul></details>'
        for group in groups) + "</div>"
    return (f'<div class="ui-menu-elements" data-menu-elements '
            f'data-menu-mode="fallback" id="{escape(bar_id, quote=True)}">'
            f'<div data-menu-native hidden>{native}</div>'
            f'<div data-menu-fallback>{fallback}</div></div>')


def menu_elements_css() -> str:
    """⋮ 両形の最小CSS。色は現行テーマ変数へ寄せ、宣言形の状態疑似クラスも使う。"""
    return (
        ".ui-menu-elements{position:relative;display:inline-block}"
        ".ui-menu-elements [hidden]{display:none!important}"
        ".ui-menu-button{font:inherit;background:none;border:0;cursor:pointer;"
        "padding:.35rem .6rem;border-radius:.5rem;color:inherit}"
        ".ui-menu-elements menulist{background:var(--ui-panel,#fff);color:inherit;"
        "border:1px solid var(--ui-border,#ccc);border-radius:.6rem;padding:.35rem;"
        "min-width:12rem;box-shadow:0 .5rem 1.5rem rgb(0 0 0/.18)}"
        ".ui-menu-elements :is(menuitem,menuitemcheckbox,menuitemradio)"
        "{padding:.4rem .6rem;border-radius:.4rem}"
        ".ui-menu-elements menuitem:open{background:var(--ui-panel,#eee)}"
        ".ui-menu-elements :is(menuitemcheckbox,menuitemradio)::checkmark"
        "{font-weight:700}"
        ".ui-menu-fallback{display:inline-block;position:relative}"
        ".ui-menu-fallback>summary{cursor:pointer;list-style:none;"
        "padding:.35rem .6rem;border-radius:.5rem}"
        ".ui-menu-fallback>ul{position:absolute;z-index:20;margin:.25rem 0 0;"
        "padding:.35rem;list-style:none;min-width:12rem;"
        "background:var(--ui-panel,#fff);border:1px solid var(--ui-border,#ccc);"
        "border-radius:.6rem;box-shadow:0 .5rem 1.5rem rgb(0 0 0/.18)}"
        ".ui-menu-fallback ul{list-style:none;margin:0;padding-left:.8rem}"
        ".ui-menu-fallback button{font:inherit;background:none;border:0;"
        "cursor:pointer;padding:.4rem .6rem;color:inherit;text-align:left;width:100%}"
        ".ui-menu-bar-fallback{display:flex;gap:.25rem}"
    )


_JS = r"""
export function menuElementsSupported() {
  return typeof HTMLMenuListElement !== "undefined"
    && typeof HTMLMenuItemElement !== "undefined";
}
function emit(root, key, checked) {
  const detail = checked === undefined ? {key} : {key, checked};
  root.dispatchEvent(new CustomEvent("ui-menu-command",
    {detail, bubbles: true}));
}
export function bindMenuElements(root = document) {
  const supported = menuElementsSupported();
  for (const box of root.querySelectorAll("[data-menu-elements]")) {
    if (box.dataset.menuBound) continue;
    box.dataset.menuBound = "1";
    const native = box.querySelector("[data-menu-native]");
    const fallback = box.querySelector("[data-menu-fallback]");
    if (supported && native && fallback) {
      native.hidden = false;
      fallback.hidden = true;
      box.dataset.menuMode = "native";
    }
    box.addEventListener("click", (event) => {
      const item = event.target.closest?.("menuitem[data-menu-key],"
        + "button[data-menu-key]");
      if (item && !item.disabled) emit(box, item.dataset.menuKey);
    });
    box.addEventListener("checked", (event) => {
      const item = event.target.closest?.("[data-menu-key]");
      if (item) emit(box, item.dataset.menuKey, Boolean(item.checked));
    });
    box.addEventListener("change", (event) => {
      const item = event.target.closest?.("input[data-menu-key]");
      if (item) emit(box, item.dataset.menuKey, Boolean(item.checked));
    });
  }
  return supported;
}
bindMenuElements();
"""


def menu_elements_script() -> str:
    """対応判定と切替、操作イベントの統一を行う ``<script type="module">`` 断片。

    未対応環境では何も切り替えず、フォールバックがそのまま残る。
    """
    return '<script type="module">' + _JS + "</script>"
