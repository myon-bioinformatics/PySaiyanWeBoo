"""🕶️ AR入口の汎用部品（stdlibのみ、新規依存なし）。

iPhone・iPadのSafariではWebXR（``immersive-ar``）が開かない。実空間に
物を置く経路は、USDZファイルをシステムのARビューア（Quick Look）へ
渡す ``<a rel="ar" href="*.usdz">`` リンクである。Android版Chromeでは
逆にWebXRが開く。本部品はこの分岐だけを担う共通部品であり、同じspec
から入口の一覧を並べ、ブラウザの対応に応じて経路を切り替える。

責務分離: 本部品が担うのは「入口の列挙と経路の判定」だけである。
USDZの生成（Aoi ``mesh3d_scene_to_usdz`` 等）、WebXRセッションの中身
（描画・ヒットテスト・操作）、カメラや周囲の扱いは呼び出し側の責務で
あり、本部品はセッションを開かない。WebXR経路のボタンは
``ui-ar-enter`` イベント（detail: ``{key}``）を出すだけであり、
呼び出し側がそれを受けて ``navigator.xr.requestSession`` を呼ぶ。

描画はフォールバック先行である。JSが無い環境でもUSDZリンクがそのまま
並び、ファイルとして受け取れる。``ar_entry_script()`` が対応を判定し、
``data-ar-mode`` を ``quick-look`` / ``webxr`` / ``download`` のいずれか
へ切り替える:

- ``quick-look``（iPhone・iPad Safari）: ``rel="ar"`` リンクが主役に
  なり、タップでシステムARビューアが開く。WebXRボタンは隠れたまま。
- ``webxr``（Android Chrome等）: WebXRボタンが現れ、USDZリンクは
  ファイル保存用の副経路として残る（``download`` 属性が付く）。
- ``download``（どちらも無い）: USDZリンクはファイル保存として働く。

判定の順序はQuick Look優先である。両方使える環境では、カメラや
セッションをページが抱えないシステムビューア側へ寄せる。

限界: 実機（iPhone SafariのQuick Look、Android ChromeのWebXR）での
起動は未確認である。Quick Lookはリンク内に ``<img>`` を要するため、
画像未指定の項目には既定のアイコン画像を入れる。
"""
from __future__ import annotations

import re
from html import escape
from typing import Any

__all__ = ["ar_entry_css", "ar_entry_html", "ar_entry_route",
           "ar_entry_script", "ar_entry_validate"]

_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_MAX_ITEMS = 100
# Quick Lookは<a rel="ar">の中に<img>を要する。画像未指定時の既定アイコン。
_DEFAULT_IMAGE = ("data:image/svg+xml,"
                  "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E"
                  "%3Ctext x='20' y='27' font-size='22' text-anchor='middle'%3E"
                  "%F0%9F%95%B6%EF%B8%8F%3C/text%3E%3C/svg%3E")


def _text(value: Any, name: str, *, limit: int = 100) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit \
            or any(ord(c) < 32 for c in value):
        raise ValueError(f"{name} is text of up to {limit} characters (required)")
    return value


def _key(value: Any, name: str = "key") -> str:
    if not isinstance(value, str) or not _KEY.match(value):
        raise ValueError(f"{name} is a key of letters, digits, _ and -")
    return value


def _href(value: Any, name: str, *, suffix: str = "") -> str:
    if not isinstance(value, str) or not value or len(value) > 2048 \
            or any(c.isspace() or ord(c) < 32 for c in value) \
            or value.lower().startswith(("javascript:", "data:", "vbscript:")) \
            or "://" in value and not value.startswith("https://"):
        raise ValueError(f"{name} is an HTTPS or relative URL without spaces")
    if suffix and not value.split("?", 1)[0].split("#", 1)[0] \
            .lower().endswith(suffix):
        raise ValueError(f"{name} ends with {suffix}")
    return value


def ar_entry_route(quick_look: bool, webxr: bool) -> str:
    """🕶️ 対応状況から経路名を返す。判定順序の正本（JS側も同じ順序）。

    Quick Look（iPhone・iPad Safari）を優先し、次にWebXR
    （Android Chrome等）、どちらも無ければファイル保存である。
    """
    if not isinstance(quick_look, bool) or not isinstance(webxr, bool):
        raise ValueError("quick_look and webxr are true or false")
    if quick_look:
        return "quick-look"
    if webxr:
        return "webxr"
    return "download"


def ar_entry_validate(spec: Any) -> dict:
    """🕶️ AR入口specを検証し、正規化した辞書を返す。

    specは ``{id, label?, items}``。itemsの各要素は
    ``{key, label, usdz?, image?, note?}`` であり、keyは全体で一意。
    usdzはHTTPSまたは相対の ``.usdz`` URLであり、生成済みファイルへの
    リンクを並べる用途である（その場生成のblob URLは呼び出し側が
    hrefを差し替えて使う）。usdzの無い項目はWebXR経路だけの入口になる。
    """
    if not isinstance(spec, dict) \
            or set(spec) - {"id", "label", "items"}:
        raise ValueError("an AR entry has id, label and items")
    items = spec.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= _MAX_ITEMS:
        raise ValueError(f"items is a list of 1..{_MAX_ITEMS} entries")
    seen: set = set()
    out = []
    for item in items:
        if not isinstance(item, dict) \
                or set(item) - {"key", "label", "usdz", "image", "note"}:
            raise ValueError("an AR item has key, label, usdz, image and note")
        key = _key(item.get("key"))
        if key in seen:
            raise ValueError(f"duplicate AR key: {key}")
        seen.add(key)
        entry = {"key": key,
                 "label": _text(item.get("label"), "AR label"),
                 "note": _text(item["note"], "AR note", limit=300)
                 if "note" in item else ""}
        if "usdz" in item:
            entry["usdz"] = _href(item["usdz"], "usdz href", suffix=".usdz")
            image = item.get("image", _DEFAULT_IMAGE)
            entry["image"] = image if image == _DEFAULT_IMAGE \
                else _href(image, "image href")
        elif "image" in item:
            raise ValueError("image belongs to a usdz link (Quick Look needs "
                             "an img inside the rel=ar link)")
        out.append(entry)
    label = spec.get("label", "")
    return {"id": _key(spec.get("id"), "AR entry id"),
            "label": _text(label, "AR entry label") if label else "",
            "items": out}


def ar_entry_html(spec: Any) -> str:
    """🕶️ AR入口の一覧を返す。フォールバック先行で、JS無しでも使える。

    各項目にUSDZリンク（``rel="ar"``、中に ``<img>``）と、隠れた
    WebXRボタンを並べる。``ar_entry_script()`` が対応に応じて
    ``data-ar-mode`` を切り替え、WebXR対応時のみボタンを出す。
    """
    entry = ar_entry_validate(spec)
    rows = []
    for item in entry["items"]:
        key = escape(item["key"], quote=True)
        label = escape(item["label"])
        parts = [f'<li class="ui-ar-item" data-ar-key="{key}">']
        if "usdz" in item:
            parts.append(
                f'<a class="ui-ar-usdz" rel="ar" data-ar-key="{key}" '
                f'href="{escape(item["usdz"], quote=True)}">'
                f'<img src="{escape(item["image"], quote=True)}" alt="" '
                f'width="40" height="40" decoding="async">'
                f'<span>{label}</span></a>')
        parts.append(
            f'<button type="button" class="ui-ar-webxr" data-ar-key="{key}" '
            f'hidden>{label}</button>')
        if item["note"]:
            parts.append(f'<small>{escape(item["note"])}</small>')
        parts.append("</li>")
        rows.append("".join(parts))
    head = f'<p class="ui-ar-label">{escape(entry["label"])}</p>' \
        if entry["label"] else ""
    return (f'<section class="ui-ar-entry" id="{escape(entry["id"], quote=True)}" '
            f'data-ar-mode="fallback">{head}'
            f'<ul class="ui-ar-items">{"".join(rows)}</ul></section>')


def ar_entry_script() -> str:
    """🕶️ 経路判定とWebXRボタンのイベント化を行うスクリプトを返す。

    判定は ``ar_entry_route`` と同じ順序（Quick Look優先）である。
    WebXRボタンは ``ui-ar-enter`` イベント（detail: ``{key}``）を出す
    だけで、セッションは開かない。呼び出し側が受けて開く。
    """
    return """(() => {
  const quickLook = document.createElement("a").relList?.supports?.("ar") === true;
  const apply = (box, mode) => {
    box.dataset.arMode = mode;
    for (const button of box.querySelectorAll(".ui-ar-webxr"))
      button.hidden = mode !== "webxr";
    if (mode !== "quick-look")
      for (const link of box.querySelectorAll(".ui-ar-usdz"))
        link.setAttribute("download", "");
  };
  for (const box of document.querySelectorAll(".ui-ar-entry")) {
    if (box.dataset.arReady) continue;
    box.dataset.arReady = "1";
    box.addEventListener("click", event => {
      const button = event.target.closest(".ui-ar-webxr");
      if (!button || button.hidden) return;
      box.dispatchEvent(new CustomEvent("ui-ar-enter",
        {bubbles: true, detail: {key: button.dataset.arKey}}));
    });
    if (quickLook) { apply(box, "quick-look"); continue; }
    apply(box, "download");
    navigator.xr?.isSessionSupported?.("immersive-ar")
      .then(yes => { if (yes) apply(box, "webxr"); }, () => {});
  }
})();"""


def ar_entry_css() -> str:
    """🕶️ AR入口の最小CSS。経路による主役・副経路の見分けを含む。"""
    return (
        ".ui-ar-items{list-style:none;margin:0;padding:0;display:flex;"
        "flex-wrap:wrap;gap:.75rem}"
        ".ui-ar-item{display:flex;flex-direction:column;gap:.25rem}"
        ".ui-ar-usdz{display:inline-flex;align-items:center;gap:.5rem}"
        ".ui-ar-entry[data-ar-mode=webxr] .ui-ar-usdz{opacity:.75;"
        "font-size:.9em}"
        ".ui-ar-entry [hidden]{display:none!important}"
    )
