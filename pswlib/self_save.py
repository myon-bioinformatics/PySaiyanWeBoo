"""💾 HTML自己保存の汎用部品（stdlibのみ、新規依存なし）。

HTMLファイル1つで表示も保存も完結させる。状態はブラウザ側の
localStorageではなく、HTMLファイル自体へ埋め込んだJSONが正本である。
ファイルを持ち運べば状態も付いてくる。

責務分離:
- 状態の埋め込み・読み取り・差し替え: 本部品の ``embed_state`` /
  ``extract_state`` / ``replace_state`` が担う。埋め込みは
  ``<script type="application/json" data-self-save-state>`` 1個だけであり、
  差し替えは冪等である（何度保存しても増えない）。
- 状態の中身: 呼び出し側が決める。本部品はJSON化できる辞書であることと
  サイズ上限だけを検証し、意味は解釈しない。
- 書き戻し: File System Access API（``showSaveFilePicker``）がある環境
  （Chrome / Edge）では同じHTMLへ書き戻す。無い環境（Firefox / Safari）
  では更新版HTMLのダウンロードへフォールバックする。どちらも
  スクリプト側の分岐であり、サーバー送信は行わない。
- 操作可否: ``self_save_state`` が状態（未変更・変更あり・保存中・
  保存済み・ダウンロードのみ・失敗）から、保存／ダウンロードボタンの
  非活性と理由文を決める正本である。HTML側は初期状態を非活性で出し、
  理由は ``aria-describedby`` でボタンへ結ぶ。
- ファイル変換・EPUB生成は ``pswlib/file_convert.py`` の責務であり、
  本部品は変換しない。文書外枠は ``pswlib/document.py`` が所有する。

限界: 実ブラウザでの書き戻し・ダウンロードと、保存したHTMLを
開き直したときの状態復元は未確認である。書き戻しは利用者が
ファイルを選ぶ操作を伴い、無断で上書きはしない。
"""
from __future__ import annotations

import json
import re
from html import escape
from typing import Any

__all__ = ["embed_state", "extract_state", "replace_state",
           "self_save_css", "self_save_html", "self_save_script",
           "self_save_state", "state_validate"]

_MAX_STATE = 1_000_000
_MARKER = "data-self-save-state"
_BLOCK = re.compile(
    r'<script type="application/json" data-self-save-state>.*?</script>',
    re.DOTALL)
_STATES = ("clean", "dirty", "saving", "saved", "download-only", "error")


def state_validate(state: Any) -> dict[str, Any]:
    """💾 状態がJSON化できる辞書であることとサイズ上限を検証する。"""
    if not isinstance(state, dict):
        raise ValueError("state is a dict")
    try:
        encoded = json.dumps(state, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError) as error:
        raise ValueError("state is JSON-serialisable") from error
    if len(encoded.encode()) > _MAX_STATE:
        raise ValueError(f"state is up to {_MAX_STATE} bytes")
    return state


def _encoded(state: dict[str, Any]) -> str:
    # </script> や <!-- で埋め込みが壊れないよう < を逃がす。
    return json.dumps(state, ensure_ascii=False, sort_keys=True) \
        .replace("<", "\\u003c")


def embed_state(html: str, state: Any) -> str:
    """💾 HTMLへ状態JSONを埋め込む。既存の埋め込みがあれば差し替える。"""
    block = (f'<script type="application/json" {_MARKER}>'
             f'{_encoded(state_validate(state))}</script>')
    if _BLOCK.search(html):
        return _BLOCK.sub(lambda _m: block, html, count=1)
    if "</body>" in html:
        return html.replace("</body>", block + "\n</body>", 1)
    return html + "\n" + block + "\n"


def replace_state(html: str, state: Any) -> str:
    """💾 埋め込み済み状態を差し替える。無ければ埋め込む（冪等）。"""
    return embed_state(html, state)


def extract_state(html: str) -> dict[str, Any] | None:
    """💾 HTMLから埋め込み状態を読む。無ければNoneを返す。"""
    match = _BLOCK.search(html)
    if not match:
        return None
    inner = match.group(0).split(">", 1)[1].rsplit("<", 1)[0]
    state = json.loads(inner)
    return state_validate(state)


def self_save_state(state: str, *, write_back: bool = True) -> dict[str, Any]:
    """💾 状態から保存／ダウンロードの非活性と理由文を決める正本。"""
    if state not in _STATES:
        raise ValueError(f"unknown state: {state}")
    table = {
        "clean": (False, True, False, "変更がないため保存は不要です"),
        "dirty": (True, True, False, "変更をこのHTMLファイルへ保存できます"),
        "saving": (False, False, True, "保存中です"),
        "saved": (False, True, False, "保存済みです"),
        "download-only": (False, True, False,
                          "このブラウザでは同じファイルへ書き戻せないため、"
                          "更新版HTMLをダウンロードしてください"),
        "error": (True, True, False,
                  "保存に失敗しました。ダウンロードで退避できます"),
    }
    can_save, can_download, busy, reason = table[state]
    if not write_back and state in ("dirty", "error"):
        can_save = False
        reason = table["download-only"][3]
    return {"state": state, "can_save": can_save,
            "can_download": can_download, "busy": busy, "reason": reason,
            "write_back": write_back}


def self_save_css() -> str:
    """💾 自己保存コントロールの最小CSS。"""
    return (".ui-self-save{display:flex;gap:.5rem;align-items:center;"
            "flex-wrap:wrap}.ui-self-save [disabled]{opacity:.55}"
            ".ui-self-save-reason{font-size:.9em;opacity:.8}")


def self_save_html(*, filename: str = "document.html",
                   write_back: bool = True) -> str:
    """💾 初期非活性＋理由文付きの保存コントロールHTMLを返す。"""
    info = self_save_state("clean", write_back=write_back)
    name = escape(filename, quote=True)
    return (
        f'<div class="ui-self-save" data-self-save data-filename="{name}">'
        '<button type="button" data-self-save-save disabled '
        'aria-describedby="ui-self-save-reason">このHTMLへ保存</button>'
        '<button type="button" data-self-save-download disabled '
        'aria-describedby="ui-self-save-reason">更新版をダウンロード</button>'
        f'<span class="ui-self-save-reason" id="ui-self-save-reason">'
        f'{escape(info["reason"])}</span></div>')


def self_save_script() -> str:
    """💾 書き戻し／ダウンロード分岐と非活性切り替えのスクリプト。

    状態の取得は呼び出し側が ``ui-self-save-request`` イベントで渡す
    （``detail.state``）。本スクリプトは埋め込みJSONを差し替えた
    HTML全体を組み立て、書き戻せる環境では同じファイルへ書き、
    書き戻せない環境では保存ボタンを非活性にして理由文を出し、
    ダウンロードへ誘導する。外部送信は行わない。
    """
    return """
(() => {
  const root = document.querySelector("[data-self-save]");
  if (!root) return;
  const save = root.querySelector("[data-self-save-save]");
  const download = root.querySelector("[data-self-save-download]");
  const reason = root.querySelector(".ui-self-save-reason");
  const canWriteBack = typeof window.showSaveFilePicker === "function";
  let dirty = false;
  const apply = () => {
    save.disabled = !(dirty && canWriteBack);
    download.disabled = !dirty;
    reason.textContent = !dirty
      ? "変更がないため保存は不要です"
      : canWriteBack
        ? "変更をこのHTMLファイルへ保存できます"
        : "このブラウザでは同じファイルへ書き戻せないため、" +
          "更新版HTMLをダウンロードしてください";
  };
  const requestState = () => new Promise((resolve) => {
    const event = new CustomEvent("ui-self-save-request",
      {detail: {resolve}});
    document.dispatchEvent(event);
  });
  const buildHtml = async () => {
    const state = await requestState();
    const clone = document.documentElement.cloneNode(true);
    let block = clone.querySelector("[data-self-save-state]");
    if (!block) {
      block = document.createElement("script");
      block.type = "application/json";
      block.setAttribute("data-self-save-state", "");
      clone.querySelector("body").appendChild(block);
    }
    block.textContent = JSON.stringify(state).replace(/</g, "\\\\u003c");
    return "<!DOCTYPE html>\\n" + clone.outerHTML + "\\n";
  };
  document.addEventListener("ui-self-save-dirty", () => {
    dirty = true; apply();
  });
  save.addEventListener("click", async () => {
    try {
      const handle = await window.showSaveFilePicker({
        suggestedName: root.dataset.filename || "document.html",
        types: [{description: "HTML",
                 accept: {"text/html": [".html"]}}]});
      const writable = await handle.createWritable();
      await writable.write(await buildHtml());
      await writable.close();
      dirty = false; apply();
      reason.textContent = "保存済みです";
    } catch (error) {
      reason.textContent =
        "保存に失敗しました。ダウンロードで退避できます";
    }
  });
  download.addEventListener("click", async () => {
    const blob = new Blob([await buildHtml()], {type: "text/html"});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = root.dataset.filename || "document.html";
    link.click();
    URL.revokeObjectURL(link.href);
    dirty = false; apply();
    reason.textContent = "保存済みです";
  });
  apply();
})();
""".strip()
