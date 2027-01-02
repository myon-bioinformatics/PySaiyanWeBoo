"""🎹 仮想ピアノ鍵盤（stdlibのみ、新規依存なし、外部サンプルなし）。

共通部品の正本。呼び出し側は ``piano_html()`` の断片をページへ置き、共有
``sfx.js`` を配る ``module_base``（``js/sfx.js`` の親）を渡すだけである。
音は Web Audio の単独所有者である共有 ``sfx.js``（#602）の持続音
``Sfx.noteOn()`` だけが作る。押している間は鳴り続け（sustain）、離すと
release の包絡で消える。サステインペダルのチェックを入れると、離した音も
チェックを外すまで残る。

操作は三通りある。ポインタ／タッチはマルチタッチで和音が弾け、押したまま
滑らせるグリッサンドもできる。PCキーボードは ``a w s e d f t g y h u j k``
（白鍵 ``a s d f g h j k``、黒鍵 ``w e t y u``）で弾け、``z``／``x`` で
オクターブが下がる／上がる。鍵盤ボタン自体も通常のボタンであり、
フォーカスして Enter／Space を押している間も鳴る。

限界: 音色はオシレータ合成（基音＋倍音）であり、録音サンプルではない。
音は利用者の操作の中で初めて開く（autoplay なし）。
"""
from __future__ import annotations

import json
import math
from html import escape

from pswlib.shared import (_element_id, _refuse_style_end,
                           _shared_module_import, _spec_text, module_script)

__all__ = ["piano_html", "note_name", "note_frequency", "KEY_MAP"]

# 🎼 半音の名前（♯表記）と黒鍵の位置。MIDI 60 が C4、69 が A4=440Hz。
_NAMES = ("C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B")
_BLACK = frozenset((1, 3, 6, 8, 10))
# ⌨️ PCキーボードの割り当て: キー → 基準 C からの半音数（2オクターブ弱まで）。
KEY_MAP = {"a": 0, "w": 1, "s": 2, "e": 3, "d": 4, "f": 5, "t": 6, "g": 7,
           "y": 8, "h": 9, "u": 10, "j": 11, "k": 12, "o": 13, "l": 14,
           "p": 15, ";": 16, "'": 17}
# 🎚️ オクターブ移動の範囲（基準オクターブからのずれ）。
_SHIFT_MIN, _SHIFT_MAX = -2, 2


def note_name(midi: int) -> str:
    """MIDI 番号の音名。``note_name(60)`` は ``"C4"``、``note_name(61)`` は ``"C♯4"``。"""
    if type(midi) is not int or not 0 <= midi <= 127:
        raise ValueError("midi must be an int from 0 to 127")
    return f"{_NAMES[midi % 12]}{midi // 12 - 1}"


def note_frequency(midi: int) -> float:
    """MIDI 番号の周波数（Hz、A4=440 の平均律）。"""
    note_name(midi)  # 範囲の検査を共有する
    return 440.0 * 2.0 ** ((midi - 69) / 12)


_CSS = """
[data-piano]{box-sizing:border-box;max-width:100%}
[data-piano] .piano-controls{display:flex;flex-wrap:wrap;gap:.6rem 1rem;align-items:center;margin:.4rem 0}
[data-piano] .piano-keys{position:relative;display:flex;height:11rem;touch-action:none;user-select:none;-webkit-user-select:none}
[data-piano] .piano-key{box-sizing:border-box;margin:0;padding:0 0 .35rem;display:flex;align-items:flex-end;justify-content:center;cursor:pointer;font:inherit}
[data-piano] .piano-white{flex:1 1 0;min-inline-size:0;background:#fff;color:#111;border:1px solid #888;border-radius:0 0 6px 6px;z-index:1}
[data-piano] .piano-black{position:absolute;top:0;height:58%;background:#111;color:#fff;border:1px solid #000;border-radius:0 0 5px 5px;z-index:2;font-size:.72rem}
[data-piano] .piano-label{font-size:clamp(.55rem,2.6vw,.9rem);white-space:nowrap}
[data-piano] .piano-black .piano-label{font-size:clamp(.5rem,2.3vw,.72rem)}
[data-piano] .piano-white.is-active{background:#bfdbfe}
[data-piano] .piano-black.is-active{background:#2563eb}
[data-piano] .piano-key:focus-visible{outline:3px solid #2563eb;outline-offset:-3px;z-index:3}
[data-piano].piano-labels-off .piano-label{visibility:hidden}
[data-piano] .piano-status{min-height:1.2em;margin:.3rem 0 0}
""".strip()


def _keys_html(base_midi: int, octaves: int) -> str:
    """白鍵を flex で並べ、黒鍵を白鍵の境目へ絶対配置したボタン列。末尾に次の C を足す。"""
    midis = list(range(base_midi, base_midi + octaves * 12 + 1))
    whites = [m for m in midis if m % 12 not in _BLACK]
    white_index = {m: i for i, m in enumerate(whites)}
    parts = []
    for midi in midis:
        name = note_name(midi)
        label = f'<span class="piano-label" aria-hidden="true">{escape(name)}</span>'
        attrs = (f'type="button" data-midi="{midi}" data-note="{escape(name, quote=True)}" '
                 f'aria-label="{escape(name, quote=True)}" aria-pressed="false"')
        if midi % 12 in _BLACK:
            # 黒鍵は直前の白鍵と次の白鍵の境目に中心を置く。
            before = white_index[midi - 1]
            width = 62.0 / len(whites)
            left = (before + 1) * 100.0 / len(whites) - width / 2
            parts.append(f'<button class="piano-key piano-black" {attrs} '
                         f'style="left:{left:.3f}%;width:{width:.3f}%">{label}</button>')
        else:
            parts.append(f'<button class="piano-key piano-white" {attrs}>{label}</button>')
    return "".join(parts)


_SCRIPT = r"""
for (const root of document.querySelectorAll("[data-piano]:not([data-piano-bound])")) {
  root.dataset.pianoBound = "";
  const cfg = JSON.parse(root.dataset.piano);
  const keysBox = root.querySelector("[data-piano-keys]");
  const status = root.querySelector("[data-piano-status]");
  const octaveOut = root.querySelector("[data-piano-octave]");
  const sustainBox = root.querySelector("[data-piano-sustain]");
  const labelsBox = root.querySelector("[data-piano-labels]");
  const volumeInput = root.querySelector("[data-piano-volume]");
  const buttons = new Map([...keysBox.querySelectorAll("[data-midi]")].map((b) => [Number(b.dataset.midi), b]));
  let sfx = null, shift = 0, volume = cfg.volume;
  const held = new Map();       // midi -> {voice, sources:Set} 押されている音
  const sustained = new Map();  // midi -> voice ペダルで残っている音
  const pointers = new Map();   // pointerId -> midi (null while outside the keys)
  const captured = new Set();  // a capture unexpectedly lost is a cancellation even before its event arrives
  const buttonKeys = new Map(); // physical Enter/Space -> midi, even when focus moves
  const freq = (midi) => 440 * Math.pow(2, (midi + shift * 12 - 69) / 12);
  const paint = (midi, on) => {
    const b = buttons.get(midi);
    if (b) { b.classList.toggle("is-active", on); b.setAttribute("aria-pressed", String(on)); }
  };
  const noteOn = (midi, source) => {
    const existing = held.get(midi);
    if (existing) { existing.sources.add(source); return; }
    const sounding = sustained.has(midi);
    if (sounding) {  // ペダルで残っていた音は押し直しで引き継ぐ
      held.set(midi, {voice: sustained.get(midi), sources: new Set([source])});
      sustained.delete(midi);
    } else {
      if (!sfx) { sfx = new Sfx(); }
      sfx.setVolume(volume);
      sfx.init();  // 利用者の操作の中で開く
      const voice = sfx.noteOn({f: freq(midi), type: "triangle", vol: 0.22, wet: 0.18});
      held.set(midi, {voice, sources: new Set([source])});
    }
    paint(midi, true);
    status.textContent = "🎹 " + (buttons.get(midi)?.dataset.note || midi);
    if (!sounding) root.dispatchEvent(new CustomEvent("ui-piano", {bubbles: true, detail: {action: "note-on", midi, shift}}));
  };
  const releaseVoice = (midi, voice) => {
    if (voice) voice.release(0.3);
    paint(midi, false);
    root.dispatchEvent(new CustomEvent("ui-piano", {bubbles: true, detail: {action: "note-off", midi, shift}}));
  };
  const noteOff = (midi, source, cancelled = false) => {
    const entry = held.get(midi);
    if (!entry) return;
    entry.sources.delete(source);
    if (entry.sources.size) return;
    held.delete(midi);
    if (sustainBox.checked && !cancelled) { sustained.set(midi, entry.voice); return; }  // a normal release may sustain
    releaseVoice(midi, entry.voice);
  };
  const releaseCapture = id => {
    try { if (keysBox.hasPointerCapture?.(id)) keysBox.releasePointerCapture(id); } catch { /* capture already gone */ }
  };
  const allOff = () => {
    const notes = [...held].map(([midi, entry]) => [midi, entry.voice]).concat([...sustained]);
    const captures = [...pointers.keys()];
    held.clear(); sustained.clear(); pointers.clear(); captured.clear(); buttonKeys.clear();
    for (const id of captures) releaseCapture(id);
    for (const [midi, voice] of notes) releaseVoice(midi, voice);
  };
  const keyAt = (event) => event.target.closest?.("[data-midi]");
  keysBox.addEventListener("pointerdown", (event) => {
    const button = keyAt(event);
    if (!button) return;
    event.preventDefault();
    const midi = Number(button.dataset.midi);
    pointers.set(event.pointerId, midi);
    try {
      if (keysBox.setPointerCapture) { keysBox.setPointerCapture(event.pointerId); captured.add(event.pointerId); }
    } catch { /* document-level release remains available */ }
    noteOn(midi, "pointer:" + event.pointerId);
  });
  keysBox.addEventListener("pointermove", (event) => {
    if (!pointers.has(event.pointerId)) return;
    const el = document.elementFromPoint(event.clientX, event.clientY)?.closest?.("[data-midi]");
    const midi = el && keysBox.contains(el) ? Number(el.dataset.midi) : null;
    const before = pointers.get(event.pointerId);
    if (midi === before) return;
    if (before !== null) noteOff(before, "pointer:" + event.pointerId);  // glissando
    pointers.set(event.pointerId, midi);
    if (midi !== null) noteOn(midi, "pointer:" + event.pointerId);
  });
  const pointerEnd = (event, cancelled = false) => {
    const id = event.pointerId;
    if (!pointers.has(id)) return;
    const midi = pointers.get(id);
    const lost = captured.delete(id) && !keysBox.hasPointerCapture?.(id);
    pointers.delete(id); // implicit lostpointercapture must not release a second time
    releaseCapture(id);
    if (midi !== null) noteOff(midi, "pointer:" + id, cancelled || lost);
  };
  const pointerCancel = event => pointerEnd(event, true);
  keysBox.addEventListener("pointerup", pointerEnd);
  keysBox.addEventListener("pointercancel", pointerCancel);
  keysBox.addEventListener("lostpointercapture", pointerCancel);
  // A browser that refused capture still delivers a release outside the keys.
  document.addEventListener("pointerup", pointerEnd, true);
  document.addEventListener("pointercancel", pointerCancel, true);
  keysBox.addEventListener("contextmenu", (event) => event.preventDefault());
  const setShift = (next) => {
    const clamped = Math.max(cfg.shiftMin, Math.min(cfg.shiftMax, next));
    if (clamped === shift) return;
    allOff();
    shift = clamped;
    octaveOut.textContent = "C" + (cfg.baseOctave + shift);
    status.textContent = "🎹 " + octaveOut.textContent;
  };
  root.querySelector("[data-piano-down]").addEventListener("click", () => setShift(shift - 1));
  root.querySelector("[data-piano-up]").addEventListener("click", () => setShift(shift + 1));
  sustainBox.addEventListener("change", () => {
    if (sustainBox.checked) return;
    const notes = [...sustained]; sustained.clear();
    for (const [midi, voice] of notes) releaseVoice(midi, voice);  // ペダルを離すと残った音が消える
  });
  labelsBox.addEventListener("change", () => root.classList.toggle("piano-labels-off", !labelsBox.checked));
  volumeInput.addEventListener("input", () => {
    volume = Number(volumeInput.value) / 100;
    if (sfx) sfx.setVolume(volume);
  });
  root.addEventListener("keydown", (event) => {
    if (event.repeat || event.metaKey || event.ctrlKey || event.altKey) return;
    const target = event.target;
    if (target.matches?.("input,select,textarea")) return;
    const key = event.key.toLowerCase();
    if (key === "z") { setShift(shift - 1); return; }
    if (key === "x") { setShift(shift + 1); return; }
    if ((event.key === "Enter" || event.key === " ") && target.matches?.("[data-midi]")) {
      event.preventDefault();
      const buttonKey=event.code||event.key, midi=Number(target.dataset.midi);
      buttonKeys.set(buttonKey,midi);
      noteOn(midi, "button:" + buttonKey);
      return;
    }
    if (key in cfg.keyMap) {
      const midi = cfg.baseMidi + cfg.keyMap[key];
      if (buttons.has(midi)) noteOn(midi, "key:" + key);
    }
  });
  root.addEventListener("keyup", (event) => {
    const buttonKey=event.code||event.key;
    if (buttonKeys.has(buttonKey)) {
      const midi=buttonKeys.get(buttonKey);buttonKeys.delete(buttonKey);
      noteOff(midi,"button:"+buttonKey);
      return;
    }
    const key = event.key.toLowerCase();
    if (key in cfg.keyMap) noteOff(cfg.baseMidi + cfg.keyMap[key], "key:" + key);
  });
  root.addEventListener("focusout", (event) => { if (!root.contains(event.relatedTarget)) allOff(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden) allOff(); });
  document.addEventListener("ui-view-loading", allOff);
  globalThis.addEventListener?.("blur", allOff);
  globalThis.addEventListener?.("pagehide", allOff);
}
""".strip()


def piano_html(*, id: str = "piano", module_base: str, title: str = "🎹 仮想ピアノ",
               octaves: int = 2, base_octave: int = 4, volume: float = 0.7,
               labels: bool = True, nonce: str | None = None) -> str:
    """🎹 弾ける仮想ピアノの断片。``module_base`` は共有 ``sfx.js`` を配る親。

    既定は C4 から 2 オクターブ＋末尾の C6（白鍵 15・黒鍵 10）であり、
    オクターブ移動ボタン／``z``・``x`` で MIDI 0–127 の範囲内、最大 ±2 オクターブまでずらせる。
    音名ラベルはチェックで消せ、音量はスライダー、サステインはチェックで
    ペダルになる。状態変化は ``ui-piano`` イベント
    （``detail.action``: note-on／note-off、``detail.midi``、``detail.shift``）で知らせる。
    同じ音の複数入力は一つに束ね、ペダルで残る音の note-off は実際の解放時に通知する。
    同じページの複数のピアノは同じモジュール文を共有し、各々が一度だけ結ばれる。
    """
    key = _element_id(id)
    _spec_text(title, "title", limit=120, required=True)
    if type(octaves) is not int or not 1 <= octaves <= 3:
        raise ValueError("octaves must be an int from 1 to 3")
    if type(base_octave) is not int or not 1 <= base_octave <= 6:
        raise ValueError("base_octave must be an int from 1 to 6")
    if type(volume) not in (int, float) or not math.isfinite(volume) or not 0 <= volume <= 1:
        raise ValueError("volume must be from 0 to 1")
    if not isinstance(labels, bool):
        raise ValueError("labels must be bool")
    if not isinstance(module_base, str):
        raise ValueError("module paths must be text")
    base_midi = (base_octave + 1) * 12
    config = {"baseMidi": base_midi, "baseOctave": base_octave, "volume": volume,
              "shiftMin": max(_SHIFT_MIN, -base_midi // 12),
              "shiftMax": min(_SHIFT_MAX, (127 - base_midi - octaves * 12) // 12), "keyMap": KEY_MAP}
    source = _shared_module_import(module_base, "sfx.js", ("Sfx",)) + _SCRIPT + "\n"
    labels_class = "" if labels else " piano-labels-off"
    labels_checked = " checked" if labels else ""
    controls = (
        '<div class="piano-controls">'
        '<button type="button" class="ui-button" data-piano-down aria-label="オクターブを下げる">−</button>'
        f'<output data-piano-octave aria-label="基準のオクターブ">C{base_octave}</output>'
        '<button type="button" class="ui-button" data-piano-up aria-label="オクターブを上げる">＋</button>'
        f'<label><input type="checkbox" data-piano-labels{labels_checked}> 音名</label>'
        '<label><input type="checkbox" data-piano-sustain> サステイン</label>'
        f'<label>音量 <input type="range" min="0" max="100" value="{round(volume * 100)}" '
        'data-piano-volume aria-label="音量"></label>'
        '</div>')
    return (
        f"<style>{_refuse_style_end(_CSS)}</style>"
        f'<section id="{key}" class="ui-piano{labels_class}" data-piano="{escape(json.dumps(config), quote=True)}" '
        f'role="group" aria-label="{escape(title, quote=True)}" tabindex="0">'
        f"<strong>{escape(title)}</strong>{controls}"
        f'<div class="piano-keys" data-piano-keys>{_keys_html(base_midi, octaves)}</div>'
        '<p class="piano-status" role="status" data-piano-status></p>'
        "</section>"
        + module_script(source, nonce=nonce))
