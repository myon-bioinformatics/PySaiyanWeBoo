"""⏰ ブラウザ内アラーム＋画像ポップアップ（stdlibのみ、新規依存なし）。

共通部品の正本。呼び出し側は ``alarm_html()`` の断片をページへ置くだけで、
分入力→セット→deadline基準カウントダウン→発火ポップアップ（既存シート部品の
マークアップ/クラスを再利用）→スヌーズ/OK が動く。

限界（部品自体にも明記する）: このページの中だけ。タブを閉じると鳴らない。
裏タブでは遅れて鳴ることがある（``visibilitychange`` で期限超過を拾う）。

画像は呼び出し側のものだけを受ける（相対パス / http(s) / 事前圧縮した
base64 ``data:image/...``）。画像ファイル自体は同梱しない。セット時に
プリロードし、発火時に初めて ``src`` を入れるのでGIFは1フレーム目から再生する。
音は既定OFF。鳴らす場合は Web Audio の単独所有者である共有 ``sfx.js``
（#602）を ``module_base`` から import して使う（``sound=True`` には
``module_base`` が必須）。Notification は ``notify=True`` かつ利用者が
許可チェックを明示的に入れたクリックでのみ許可を求める。
"""
from __future__ import annotations

import re
from html import escape

from pswlib.shared import (_attr_json, _door_href, _element_id,
                           _shared_module_import, classic_script, module_script)

__all__ = ["alarm_html", "format_countdown"]

_DATA_IMAGE = re.compile(r"data:image/(?:gif|png|jpeg|webp);base64,[A-Za-z0-9+/]+={0,2}")
_MAX_IMAGE_CHARS = 2_000_000


def format_countdown(seconds: int) -> str:
    """⏱ 残り秒数の表示整形の正本: ``m:ss``（1時間以上は ``h:mm:ss``）。"""
    if type(seconds) is not int or seconds < 0:
        raise ValueError("seconds must be a non-negative int")
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _minutes(value: object, label: str, high: int) -> int:
    if type(value) is not int or not 1 <= value <= high:
        raise ValueError(f"{label} must be an int from 1 to {high}")
    return value


def _text(value: object, label: str, *, required: bool = False) -> str:
    if not isinstance(value, str) or len(value) > 400 or any(ord(c) < 32 for c in value):
        raise ValueError(f"invalid {label}")
    if required and not value.strip():
        raise ValueError(f"invalid {label}")
    return value


def _image_src(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValueError("image_src must be a path, an http(s) address, or a data:image URI")
    if value.startswith("data:"):
        if len(value) > _MAX_IMAGE_CHARS or not _DATA_IMAGE.fullmatch(value):
            raise ValueError("image_src data URI must be base64 gif/png/jpeg/webp within the size limit")
        return value
    return _door_href(value)


DEADLINE_CLOCK_JS = """
/** Shared deadline countdown. A single active scheduler; paused time does not elapse. */
export function deadlineClock({now=Date.now,onTick=()=>{},onExpire=()=>{},
  schedule=(fn)=>setInterval(fn,250),cancel=clearInterval}={}) {
  let deadline=null, timer=null, remainingMs=0;
  const remaining=()=>deadline===null?remainingMs:Math.max(0,deadline-now());
  function unschedule() {
    const handle=timer;
    timer=null;
    if(handle!==null) cancel(handle);
  }
  function tick() {
    if(deadline===null) return;
    const rest=remaining();
    if(rest<=0) {
      deadline=null; remainingMs=0; unschedule();
      onExpire();
    } else onTick(rest);
  }
  function pause() {
    remainingMs=remaining(); deadline=null; unschedule();
    return remainingMs;
  }
  function stop() { pause(); remainingMs=0; }
  function start(ms) {
    if(!Number.isFinite(ms)||ms<0) throw new RangeError("expected nonnegative milliseconds");
    stop();
    deadline=now()+ms;
    timer=schedule(tick);
    tick();
  }
  return {start,stop,pause,tick,remaining,get running(){return deadline!==null;}};
}
export function formatCountdown(seconds) {
  const h=Math.floor(seconds/3600), m=Math.floor(seconds%3600/60), s=seconds%60;
  const mm=h?String(m).padStart(2,"0"):String(m);
  return (h?h+":":"")+mm+":"+String(s).padStart(2,"0");
}
""".strip()


_SCRIPT = """
(() => {
  const root = document.currentScript.closest("[data-ui-alarm]");
  if (!root || root.dataset.uiAlarmBound) return;
  root.dataset.uiAlarmBound = "1";
  const config = JSON.parse(root.dataset.uiAlarm);
  const $ = (name) => root.querySelector(`[data-alarm-${name}]`);
  const minutesInput = $("minutes"), status = $("status"), dialog = $("dialog");
  const startButton = $("start"), cancelButton = $("cancel"), snoozeButton = $("snooze");
  const notifyBox = $("notify"), image = $("image");
  /* __PSWB_DEADLINE_CLOCK__ */
  const emit = (action) => root.dispatchEvent(new CustomEvent("ui-alarm", {bubbles: true, detail: {action}}));
  const stop = () => { clock.stop(); cancelButton.disabled = true; };
  const fire = () => {
    stop(); status.textContent = "⏰ 時間です";
    if (image && config.imageSrc) image.src = config.imageSrc;
    if (notifyBox && notifyBox.checked && "Notification" in window && Notification.permission === "granted") {
      try { new Notification(config.title, {body: config.message}); } catch (e) {}
    }
    if (!dialog.open) dialog.showModal();
    emit("fire");
  };
  const clock = deadlineClock({onTick: (rest) => {
    status.textContent = "⏳ あと " + formatCountdown(Math.ceil(rest / 1000));
  }, onExpire: fire});
  const start = (minutes) => {
    cancelButton.disabled = false;
    if (config.imageSrc) { const preload = new Image(); preload.src = config.imageSrc; }
    clock.start(minutes * 60000);
    emit("start");
  };
  startButton.addEventListener("click", () => {
    const minutes = Number(minutesInput.value);
    if (!Number.isFinite(minutes) || minutes < 1 || minutes > 1440) {
      status.textContent = "分は1〜1440で入れてください"; return;
    }
    start(Math.round(minutes));
  });
  cancelButton.addEventListener("click", () => { stop(); status.textContent = "取り消しました"; emit("cancel"); });
  snoozeButton.addEventListener("click", () => { dialog.close(); start(config.snoozeMinutes); emit("snooze"); });
  dialog.addEventListener("close", () => { if (image) image.removeAttribute("src"); emit("dismiss"); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && clock.running) clock.tick(); });
  if (notifyBox) notifyBox.addEventListener("change", () => {
    if (notifyBox.checked && "Notification" in window && Notification.permission === "default") {
      Notification.requestPermission();
    }
  });
})();
""".strip().replace("/* __PSWB_DEADLINE_CLOCK__ */",
                     DEADLINE_CLOCK_JS.replace("export function ", "function "), 1)


def _sound_script(key: str, module_base: str) -> str:
    """🔊 発火音は共有 ``sfx.js`` の ``Sfx.tone`` だけを使う（#602 の単独所有）。

    セット/チェックの利用者操作の中で ``ready()`` して文脈を開き、
    発火イベントで鳴らす。音が出なくてもポップアップは出す。
    """
    source = _shared_module_import(module_base, "sfx.js", ("Sfx",)) + f"""
const root = document.getElementById({key!r});
const box = root.querySelector("[data-alarm-sound]");
let sfx = null;
const arm = async () => {{
  if (!box.checked) return;
  try {{
    if (!sfx) {{ sfx = new Sfx(); sfx.setVolume(1); }}
    await sfx.ready();
  }} catch (e) {{ /* 音が出なくてもポップアップは出す */ }}
}};
box.addEventListener("change", arm);
root.addEventListener("ui-alarm", (event) => {{
  if (event.detail.action === "start") arm();
  if (event.detail.action === "fire" && box.checked && sfx) {{
    try {{ sfx.tone({{f: 880, type: "sine", dur: 0.4, vol: 0.08, wet: 0}}); }} catch (e) {{}}
  }}
}});
""".strip()
    return module_script(source)


def alarm_html(*, id: str = "alarm", minutes: int = 10, snooze_minutes: int = 5,
               title: str = "⏰ アラーム", message: str = "時間です",
               image_src: str | None = None, image_alt: str = "",
               sound: bool = False, notify: bool = False,
               module_base: str | None = None) -> str:
    """⏰ 分入力＋セット/取り消し＋発火ポップアップの断片。

    発火時は既存シート部品と同じ ``ui-sheet`` 系クラスのモーダル
    ``<dialog>`` を開く。💤 スヌーズは再セット、OK/✖️ は
    ``method="dialog"`` でスクリプトなしでも閉じる。
    状態変化は ``ui-alarm`` イベント（``detail.action``:
    start/cancel/fire/snooze/dismiss）で知らせる。
    ``sound=True`` の発火音は共有 ``sfx.js`` を使うため、
    それを配る ``module_base``（``js/sfx.js`` の親）が必須。
    """
    key = _element_id(id)
    minutes = _minutes(minutes, "minutes", 1440)
    snooze_minutes = _minutes(snooze_minutes, "snooze_minutes", 120)
    title = _text(title, "title", required=True)
    message = _text(message, "message")
    image_alt = _text(image_alt, "image_alt")
    src = _image_src(image_src)
    if type(sound) is not bool or type(notify) is not bool:
        raise ValueError("sound and notify are True or False")
    if sound and module_base is None:
        raise ValueError("sound=True requires module_base serving js/sfx.js")
    if module_base is not None and not sound:
        raise ValueError("module_base is only for sound=True")
    if module_base is not None and not isinstance(module_base, str):
        raise ValueError("module_base must be a local path")
    config = {"snoozeMinutes": snooze_minutes, "title": title, "message": message, "imageSrc": src}
    sound_html = ('<label><input type="checkbox" data-alarm-sound> 音を鳴らす</label>' if sound else "")
    notify_html = ('<label><input type="checkbox" data-alarm-notify> 通知も出す</label>' if notify else "")
    image_html = (f'<img class="ui-alarm-image" data-alarm-image alt="{escape(image_alt, quote=True)}">'
                  if src else "")
    return (
        f'<section class="ui-alarm" id="{key}" data-ui-alarm="{_attr_json(config)}">'
        f'<label>⏰ <input type="number" data-alarm-minutes min="1" max="1440" step="1" value="{minutes}"> 分後</label> '
        '<button type="button" class="ui-button" data-alarm-start>セット</button> '
        '<button type="button" class="ui-button" data-alarm-cancel disabled>取り消し</button> '
        f"{sound_html}{notify_html}"
        '<p data-alarm-status aria-live="polite"></p>'
        '<p class="ui-alarm-note">このページの中だけのアラームです。タブを閉じると鳴りません。'
        '裏タブでは遅れて鳴ることがあります。</p>'
        f'<dialog class="ui-sheet" data-alarm-dialog aria-labelledby="{key}-title">'
        f'<div class="ui-sheet-head"><h2 id="{key}-title">{escape(title)}</h2>'
        '<form method="dialog"><button class="ui-button" aria-label="閉じる" title="閉じる">✖️</button></form></div>'
        f'<div class="ui-sheet-body"><p>{escape(message)}</p>{image_html}'
        f'<p><button type="button" class="ui-button" data-alarm-snooze>💤 {snooze_minutes}分スヌーズ</button> '
        '<form method="dialog"><button class="ui-button">OK</button></form></p>'
        "</div></dialog>"
        + classic_script(_SCRIPT)
        + (_sound_script(key, module_base) if sound else "")
        + "</section>"
    )
