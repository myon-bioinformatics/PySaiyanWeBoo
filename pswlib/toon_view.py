"""📜 カード表示とTOON表示を切り替える汎用部品（stdlibのみ、新規依存なし）。

共通部品の正本。呼び出し側は同じデータをカード表示のHTML断片と
TOON生成元のデータとして渡すだけで、表示切替（カード／TOON）、
TOONテキストの表示、コピー（クリップボード不可時は選択への
フォールバック）が動く。ダッシュボードに限らず、構造化データを
人間向けカードと機械可読なTOONの両方で見せたい画面に使える。

TOON生成は既存のTOONコーデック（``toon_format`` の ``dumps``／
``loads``）へ委ねる。``toon=`` で注入でき、省略時はインストール済み
``toon_format``、次にリポジトリ内の ``vendor/toon_format`` を探す。
生成したTOONは読み戻して元データと一致するか確かめ、一致しない
場合は例外にする（黙って壊れたTOONを出さない）。

fallback-first: JavaScriptが無効でもカード表示とTOON表示の両方が
読める（切替ボタンはJS有効時にだけ効く）。コピーは
``navigator.clipboard`` が使えない環境ではテキスト選択へ落ちる。
表示モードの保存は ``storage_key`` を渡したときだけ行う。
"""
from __future__ import annotations

import os
from html import escape
from typing import Any

from pswlib.shared import _element_id, classic_script

__all__ = ["toon_text", "toon_view_html"]


def _codec(toon: Any | None) -> Any:
    if toon is not None:
        return toon
    try:
        import toon_format
        return toon_format
    except ImportError:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    provider = os.path.join(os.path.dirname(here), "vendor", "toon_format", "__init__.py")
    if os.path.isfile(provider):
        import importlib.util
        import sys
        name = "_pswlib_toon_format"
        module = sys.modules.get(name)
        if module is not None:
            return module
        spec = importlib.util.spec_from_file_location(
            name, provider, submodule_search_locations=[os.path.dirname(provider)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
        return module
    raise RuntimeError("TOON view needs toon_format installed or vendor/toon_format, or pass toon=")


def toon_text(data: Any, *, root: str | None = None, toon: Any | None = None) -> str:
    """📜 データをTOONテキストへ生成する。rootを渡すとそのキー配下に置く。

    生成結果は読み戻して元データと一致するか確かめる。一致しない
    データ（タプル等のTOONで表せない形）はValueErrorにする。
    """
    if root is not None and (not isinstance(root, str) or not root.strip()
                             or any(ord(c) < 32 for c in root)):
        raise ValueError("root must be a non-empty string without control characters")
    document = {root: data} if root is not None else data
    codec = _codec(toon)
    try:
        text = codec.dumps(document)
        same = codec.loads(text) == document
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError(f"data cannot be written as TOON: {error}") from error
    if not same:
        raise ValueError("data does not read back the same from TOON")
    return text


_JS = """
(function () {
  var root = document.currentScript.previousElementSibling;
  if (!root || !root.classList.contains('ui-toon-view')) return;
  var buttons = root.querySelectorAll('[data-toon-view-mode]');
  var panels = {card: root.querySelector('[data-toon-view-panel="card"]'),
                toon: root.querySelector('[data-toon-view-panel="toon"]')};
  var storageKey = root.getAttribute('data-toon-view-storage');
  function show(mode) {
    buttons.forEach(function (button) {
      button.setAttribute('aria-pressed', String(button.getAttribute('data-toon-view-mode') === mode));
    });
    panels.card.hidden = mode !== 'card';
    panels.toon.hidden = mode !== 'toon';
    if (storageKey) { try { localStorage.setItem(storageKey, mode); } catch (error) {} }
  }
  buttons.forEach(function (button) {
    button.addEventListener('click', function () { show(button.getAttribute('data-toon-view-mode')); });
  });
  var initial = root.getAttribute('data-toon-view-initial') || 'card';
  if (storageKey) {
    try {
      var saved = localStorage.getItem(storageKey);
      if (saved === 'card' || saved === 'toon') initial = saved;
    } catch (error) {}
  }
  show(initial);
  var copy = root.querySelector('[data-toon-view-copy]');
  var status = root.querySelector('[data-toon-view-status]');
  if (copy) copy.addEventListener('click', function () {
    var text = panels.toon.querySelector('code').textContent;
    function done(message) { if (status) status.textContent = message; }
    function select() {
      var range = document.createRange();
      range.selectNodeContents(panels.toon.querySelector('code'));
      var selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      done('TOONを選択しました。コピーしてください。');
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done('TOONをコピーしました。'); }, select);
    } else { select(); }
  });
})();
"""


def toon_view_html(card_html: str, data: Any, *, root: str | None = None,
                   toon: Any | None = None, element_id: str = "toon-view",
                   initial: str = "card", storage_key: str | None = None,
                   card_label: str = "カード表示", toon_label: str = "TOON表示",
                   copy_label: str = "TOONをコピー", nonce: str | None = None) -> str:
    """📜 カード表示とTOON表示の切替断片を返す。

    card_htmlは呼び出し側が組み立てた信頼済みHTML断片、dataは同じ
    内容のTOON生成元データ。initialは"card"か"toon"。
    storage_keyを渡すと選択した表示モードをlocalStorageへ保存する。
    """
    if not isinstance(card_html, str) or not card_html.strip():
        raise ValueError("card_html must be a non-empty HTML fragment")
    if initial not in ("card", "toon"):
        raise ValueError('initial must be "card" or "toon"')
    if storage_key is not None and (not isinstance(storage_key, str) or not storage_key.strip()
                                    or any(ord(c) < 32 for c in storage_key)):
        raise ValueError("storage_key must be a non-empty string without control characters")
    for label in (card_label, toon_label, copy_label):
        if not isinstance(label, str) or not label.strip() or any(ord(c) < 32 for c in label):
            raise ValueError("labels must be non-empty strings without control characters")
    ident = _element_id(element_id)
    text = toon_text(data, root=root, toon=toon)
    storage = f' data-toon-view-storage="{escape(storage_key, quote=True)}"' if storage_key else ""
    return (
        f'<section class="ui-toon-view" id="{ident}" data-toon-view-initial="{initial}"{storage}>'
        f'<div class="ui-toon-view-toggle" role="group" aria-label="表示切替">'
        f'<button type="button" data-toon-view-mode="card" aria-pressed="{str(initial == "card").lower()}">'
        f'{escape(card_label)}</button>'
        f'<button type="button" data-toon-view-mode="toon" aria-pressed="{str(initial == "toon").lower()}">'
        f'{escape(toon_label)}</button></div>'
        f'<div data-toon-view-panel="card">{card_html}</div>'
        f'<div data-toon-view-panel="toon">'
        f'<pre class="ui-toon-view-text"><code>{escape(text)}</code></pre>'
        f'<button type="button" data-toon-view-copy>{escape(copy_label)}</button>'
        f'<span role="status" data-toon-view-status></span></div>'
        f'</section>'
        + classic_script(_JS, nonce=nonce)
    )
